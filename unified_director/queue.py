"""SQLite atomic job claims and fenced leases. Recovery requires idempotent jobs."""
import sqlite3, time, uuid
from contextlib import closing
class Queue:
    def __init__(self,path):
        self.path=str(path)
        with closing(sqlite3.connect(self.path)) as c,c:
            c.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, task TEXT NOT NULL, state TEXT NOT NULL, token TEXT, deadline REAL, attempts INTEGER NOT NULL DEFAULT 0, retryable INTEGER NOT NULL)")
    def enqueue(self,task,retryable=False):
        i=uuid.uuid4().hex
        with closing(sqlite3.connect(self.path)) as c,c:
            c.execute("INSERT INTO jobs(id,task,state,retryable) VALUES(?,?,'queued',?)",(i,task,int(retryable)))
        return i
    def claim(self,lease=30):
        if not 0<lease<=3600: raise ValueError("Invalid lease")
        with closing(sqlite3.connect(self.path)) as c,c:
            c.execute("BEGIN IMMEDIATE")
            now=time.time()
            c.execute("UPDATE jobs SET state=CASE WHEN retryable=1 AND attempts<3 THEN 'queued' ELSE 'blocked' END, token=NULL WHERE state='running' AND deadline<=?",(now,))
            row=c.execute("SELECT id,task FROM jobs WHERE state='queued' ORDER BY rowid LIMIT 1").fetchone()
            if row is None:return None
            token=uuid.uuid4().hex
            c.execute("UPDATE jobs SET state='running',token=?,deadline=?,attempts=attempts+1 WHERE id=?",(token,now+lease,row[0]))
            return (*row,token)
    def heartbeat(self,i,token,lease=30):
        if not 0<lease<=3600: raise ValueError("Invalid lease")
        with closing(sqlite3.connect(self.path)) as c,c:
            now=time.time()
            if c.execute("UPDATE jobs SET deadline=? WHERE id=? AND token=? AND state='running' AND deadline>?",(now+lease,i,token,now)).rowcount!=1: raise PermissionError("Expired or invalid lease")
    def finish(self,i,token):
        with closing(sqlite3.connect(self.path)) as c,c:
            if c.execute("UPDATE jobs SET state='finished',token=NULL WHERE id=? AND token=? AND state='running' AND deadline>?",(i,token,time.time())).rowcount!=1: raise PermissionError("Expired or invalid lease")

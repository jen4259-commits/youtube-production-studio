"""Persistent append-only event ledger. Internal API; not an authentication boundary."""
import sqlite3, json, time
from contextlib import closing

class Ledger:
    def __init__(self,path):
        self.path=str(path)
        with closing(sqlite3.connect(self.path)) as c, c:
            c.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, worker TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL, created REAL NOT NULL)")
    def append(self,worker,kind,payload):
        if not worker.strip() or kind not in {"started","heartbeat","issue","acknowledged","finished","failed","suggestion","forwarded","owner_response"}:
            raise ValueError("Invalid event")
        with closing(sqlite3.connect(self.path)) as c, c:
            return c.execute("INSERT INTO events(worker,kind,payload,created) VALUES(?,?,?,?)",(worker,kind,json.dumps(payload,allow_nan=False),time.time())).lastrowid
    def since(self,cursor=0):
        with closing(sqlite3.connect(self.path)) as c:
            return [{"id":i,"worker":w,"kind":k,"payload":json.loads(p),"created":t} for i,w,k,p,t in c.execute("SELECT id,worker,kind,payload,created FROM events WHERE id>? ORDER BY id",(cursor,))]

"""Durable private studio job queue. No remote writes or new spending.

Single-machine SQLite journal; explicit lease tokens prevent two workers
from claiming the same job. Expired jobs are held for reconciliation.
"""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import time
from uuid import uuid4
import os

KINDS={"fresh_assignment","source_recheck","correction_review","animation_return","private_finishing","editorial_continuation","usd_private_preview"}
STATES={"queued","running","complete","held"}
def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False)
def default_path():
    return Path(os.environ.get("CRUSH3D_OPERATIONS_QUEUE", str(Path.home()/"Library/Application Support/CrUsH-3d/operations/queue.sqlite3"))).expanduser()

class Queue:
    def __init__(self,path=None):
        self.path=Path(path or default_path()).expanduser()
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd=os.open(self.path,os.O_CREAT|os.O_RDWR,0o600)
        os.close(fd)
        self.db=sqlite3.connect(self.path,timeout=10,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(
          id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL,
          priority INTEGER NOT NULL, state TEXT NOT NULL, created REAL NOT NULL,
          attempts INTEGER NOT NULL DEFAULT 0, lease TEXT, expires REAL,
          result TEXT);
        CREATE TABLE IF NOT EXISTS controls(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS journal(seq INTEGER PRIMARY KEY AUTOINCREMENT,
          at REAL NOT NULL,job TEXT NOT NULL,action TEXT NOT NULL);
        """)
    def close(self):self.db.close()
    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
    def event(self,id,action):
        self.db.execute("INSERT INTO journal(at,job,action) VALUES(?,?,?)",(time.time(),id,action))
    def enqueue(self,kind,payload,priority=0):
        if kind not in KINDS or not isinstance(payload,dict) or not 0<=priority<=100:
            raise ValueError("Invalid private job.")
        body=canonical(payload)
        if len(body)>64000:raise ValueError("Job payload too large.")
        identity=hashlib.sha256((kind+"\n"+body).encode()).hexdigest()
        with self.transaction():
            n=self.db.execute("INSERT OR IGNORE INTO jobs(id,kind,payload,priority,state,created) VALUES(?,?,?,?,?,?)",
                   (identity,kind,body,priority,"queued",time.time())).rowcount
            if n:self.event(identity,"queued")
        return identity
    def pause(self,value=True):
        with self.transaction():
            self.db.execute("INSERT OR REPLACE INTO controls VALUES('paused',?)",("yes" if value else "no",))
            self.event("studio","paused" if value else "resumed")
    def recover(self):
        for row in self.db.execute("SELECT id FROM jobs WHERE state='running' AND expires<=?",(time.time(),)).fetchall():
            self.db.execute("UPDATE jobs SET state='held',lease=NULL,expires=NULL,result=? WHERE id=?",
                (canonical({"reason":"Expired lease; reconcile output before retry"}),row["id"]))
            self.event(row["id"],"expired_held")
    def claim(self,lease_seconds=3600,*,kind=None,max_running=None):
        limit=int(os.environ.get("CRUSH3D_QUEUE_CONCURRENCY","1")) if max_running is None else max_running
        if not isinstance(limit,int) or not 1<=limit<=64:raise ValueError("Invalid worker capacity.")
        if kind is not None and kind not in KINDS:raise ValueError("Unknown job kind.")
        if not 30<=lease_seconds<=86400:raise ValueError("Invalid lease duration.")
        with self.transaction():
            self.recover()
            paused=self.db.execute("SELECT value FROM controls WHERE key='paused'").fetchone()
            if paused and paused[0]=="yes":return None
            if self.db.execute("SELECT COUNT(*) FROM jobs WHERE state='running'").fetchone()[0]>=limit:return None
            row=self.db.execute("SELECT * FROM jobs WHERE state='queued' AND (? IS NULL OR kind=?) ORDER BY priority DESC,created,id LIMIT 1",(kind,kind)).fetchone()
            if not row:return None
            token=uuid4().hex
            self.db.execute("UPDATE jobs SET state='running',attempts=attempts+1,lease=?,expires=? WHERE id=?",
                            (token,time.time()+lease_seconds,row["id"]))
            self.event(row["id"],"claimed")
            return {"id":row["id"],"kind":row["kind"],"payload":json.loads(row["payload"]),"lease":token}
    def heartbeat(self,id,token,lease_seconds=3600):
        if not 30<=lease_seconds<=86400:raise ValueError("Invalid lease duration.")
        with self.transaction():
            if self.db.execute("UPDATE jobs SET expires=? WHERE id=? AND state='running' AND lease=? AND expires>?",
                               (time.time()+lease_seconds,id,token,time.time())).rowcount!=1:
                raise ValueError("Expired or mismatched lease.")
    def finish(self,id,token,result,*,complete=False):
        body=canonical(result)
        state="complete" if complete else "held"
        with self.transaction():
            if self.db.execute("UPDATE jobs SET state=?,result=?,lease=NULL,expires=NULL WHERE id=? AND state='running' AND lease=? AND expires>?",
                               (state,body,id,token,time.time())).rowcount!=1:
                raise ValueError("Expired or mismatched lease.")
            self.event(id,state)
    def status(self):
        with self.transaction():
            self.recover()
            rows=self.db.execute("SELECT id,kind,state,priority,attempts,result FROM jobs ORDER BY priority DESC,created").fetchall()
            paused=self.db.execute("SELECT value FROM controls WHERE key='paused'").fetchone()
        return {"paused":bool(paused and paused[0]=="yes"),"jobs":[dict(r) for r in rows],
                "publication_enabled":False,"additional_spending_enabled":False}

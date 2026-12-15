"""Persistent worker-scoped memory, accessed through authenticated actor identity."""
import sqlite3,json,time
from contextlib import closing
class StaffMemory:
    def __init__(self,path):
        self.path=str(path)
        with closing(sqlite3.connect(self.path)) as c,c:
            c.execute("CREATE TABLE IF NOT EXISTS memories(id INTEGER PRIMARY KEY,worker TEXT NOT NULL,content TEXT NOT NULL,created REAL NOT NULL)")
    def append(self,actor,content):
        if actor.role!="worker":raise PermissionError("Worker required")
        data=json.dumps(content,allow_nan=False)
        with closing(sqlite3.connect(self.path)) as c,c:
            c.execute("INSERT INTO memories(worker,content,created) VALUES(?,?,?)",(actor.id,data,time.time()))
    def read(self,actor):
        if actor.role!="worker":raise PermissionError("Worker required")
        with closing(sqlite3.connect(self.path)) as c:
            return [json.loads(r[0]) for r in c.execute("SELECT content FROM memories WHERE worker=? ORDER BY id",(actor.id,))]

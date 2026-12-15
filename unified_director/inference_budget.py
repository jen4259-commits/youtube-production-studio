"""Conservative request budget, not a provider billing meter."""
import sqlite3
from datetime import datetime, timezone

class InferenceBudget:
    def __init__(self,path,limit=8):
        if type(limit) is not int or not 1<=limit<=60:
            raise ValueError("Invalid daily request cap")
        self.path,self.limit=path,limit
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS inference_budget(day TEXT PRIMARY KEY, used INTEGER NOT NULL)")
    def reserve(self):
        day=datetime.now(timezone.utc).date().isoformat()
        with sqlite3.connect(self.path,timeout=10) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO inference_budget VALUES (?,0)",(day,))
            return db.execute("UPDATE inference_budget SET used=used+1 WHERE day=? AND used<?",(day,self.limit)).rowcount==1

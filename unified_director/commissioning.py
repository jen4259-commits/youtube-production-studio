"""Resumable reasoning smoke tests. Responses are not production certification."""
import json,sqlite3,time
class Commissioning:
    def __init__(self,path):
        self.path=path
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS results (worker TEXT, revision TEXT, response TEXT NOT NULL, seconds REAL, PRIMARY KEY(worker,revision))")
    def run(self,roster,ask,revision,limit=8):
        if not revision or not 1<=limit<=60: raise ValueError("Invalid batch")
        results=[]
        with sqlite3.connect(self.path) as db:
            for worker in roster:
                if len(results)>=limit: break
                if db.execute("SELECT 1 FROM results WHERE worker=? AND revision=?",(worker,revision)).fetchone(): continue
                start=time.monotonic()
                response=ask(worker)
                if response.get("state")!="PROPOSAL" or not response.get("text","").strip(): raise ValueError("Invalid response")
                db.execute("INSERT INTO results VALUES (?,?,?,?)",(worker,revision,json.dumps(response),time.monotonic()-start))
                db.commit()
                results.append(worker)
        return results

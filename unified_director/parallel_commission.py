"""Parallel commissioning. Provider must independently enforce quota."""
import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from .artifact_lock import artifact_lock
from .commissioning import Commissioning
from .shared_commission import REVISION

def run(path, configurations, router, provider, *, limit=60, concurrency=4):
    if type(limit) is not int or type(concurrency) is not int or not 1<=concurrency<=min(limit,4) or limit>60:
        raise ValueError("Invalid campaign bounds")
    completed, failures = [], []
    def ask(worker):
        start=time.monotonic()
        response=router.propose(provider,configurations[worker],
            "State your assigned studio responsibility and one verification step. Do not claim completed work.")
        return json.dumps(response,allow_nan=False),time.monotonic()-start
    with artifact_lock(path):
        Commissioning(path)
        with sqlite3.connect(path) as db, ThreadPoolExecutor(max_workers=concurrency) as pool:
            existing={r[0] for r in db.execute("SELECT worker FROM results WHERE revision=?",(REVISION,))}
            remaining=iter([w for w in configurations if w not in existing][:limit])
            active={}
            def fill():
                while not failures and len(active)<concurrency:
                    worker=next(remaining,None)
                    if worker is None: break
                    active[pool.submit(ask,worker)]=worker
            fill()
            while active:
                done,_=wait(active,return_when=FIRST_COMPLETED)
                for future in done:
                    worker=active.pop(future)
                    try:
                        raw,seconds=future.result()
                        db.execute("INSERT INTO results VALUES (?,?,?,?)",(worker,REVISION,raw,seconds))
                        db.commit()
                        completed.append(worker)
                    except Exception as exc:
                        failures.append({"worker":worker,"error":type(exc).__name__})
                fill()
    return {"completed":completed,"failures":failures}

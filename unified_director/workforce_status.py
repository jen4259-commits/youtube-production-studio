"""Read-only workforce commissioning telemetry."""
import json
import sqlite3
from pathlib import Path
from .shared_commission import REVISION

def snapshot(path, configurations):
    with sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True) as db:
        if db.execute("PRAGMA integrity_check").fetchone()!=("ok",):
            raise ValueError("Checkpoint integrity failure")
        rows=dict(db.execute("SELECT worker,response FROM results WHERE revision=?",(REVISION,)))
    staff=[]
    for worker,profile in configurations.items():
        result=json.loads(rows[worker]) if worker in rows else {}
        verified=result.get("state")=="PROPOSAL" and isinstance(result.get("text"),str) and bool(result["text"].strip())
        staff.append({"id":worker,"name":profile["name"],"department":profile["department"],
                      "reasoning_status":"RESPONSE_VERIFIED" if verified else "PENDING",
                      "provider":result.get("provider") if verified else None,
                      "production_status":"UNVERIFIED"})
    return {"registered":len(staff),"reasoning_verified":sum(s["reasoning_status"]=="RESPONSE_VERIFIED" for s in staff),"staff":staff}

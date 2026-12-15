"""Read-only worker status projection from trusted ledger events."""
from .escalation import escalation

def snapshot(events, now, stale_after=30):
    workers={}
    issues={}
    for e in events:
        w=e["worker"]; k=e["kind"]; p=e["payload"]
        s=workers.setdefault(w,{"state":"UNKNOWN","last_seen":None})
        if k in ("started","heartbeat","finished","failed"):
            s["last_seen"]=e["created"]
            if k!="heartbeat": s["state"]={"started":"WORKING","finished":"IDLE","failed":"FAILED"}[k]
        if k=="issue":
            issues[e["id"]]={"worker":w,"created":e["created"],"acknowledged":False}
        if k=="acknowledged" and p.get("issue") in issues:
            issues[p["issue"]]["acknowledged"]=True
    for s in workers.values():
        if s["state"]=="WORKING" and now-s["last_seen"]>stale_after:
            s["state"]="STALE"
        s["warning_light"]=False
    for i in issues.values():
        i["escalation"]=escalation(max(0,now-i["created"]),i["acknowledged"])
        workers[i["worker"]]["warning_light"]=True
    return {"workers":workers,"issues":issues}

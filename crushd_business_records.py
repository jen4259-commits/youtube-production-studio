"""Local business records and draft-only outreach. No account access or payments."""
from __future__ import annotations
from contextlib import closing
from datetime import date
from decimal import Decimal,InvalidOperation
import json
import os
from pathlib import Path
import re
import sqlite3

def money(value):
    try:n=Decimal(str(value))
    except InvalidOperation:raise ValueError("Invalid amount.")
    if not n.is_finite() or n<=0 or n.as_tuple().exponent < -2 or n>100000000:
        raise ValueError("Use positive exact cents, not estimates.")
    return int(n*100)
def local_db(path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(path,os.O_CREAT|os.O_RDWR,0o600);os.close(fd)
    db=sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS ledger(id TEXT PRIMARY KEY, day TEXT NOT NULL, direction TEXT NOT NULL, cents INTEGER NOT NULL, category TEXT NOT NULL, episode TEXT NOT NULL, source TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS leads(id TEXT PRIMARY KEY, organization TEXT NOT NULL, source TEXT NOT NULL, stage TEXT NOT NULL, opt_out INTEGER NOT NULL DEFAULT 0)")
    return db

def import_ledger(path,rows):
    added=0
    with closing(local_db(path)) as db,db:
        for r in rows:
            if r.get("currency")!="USD" or r.get("status")!="actual" or r.get("direction") not in {"income","expense"}:
                raise ValueError("Only actual USD statement entries accepted.")
            if not all(isinstance(r.get(k),str) and r[k].strip() for k in ("id","category","source")):
                raise ValueError("Stable transaction ID, category and statement reference required.")
            values=(r["id"],date.fromisoformat(r["date"]).isoformat(),r["direction"],
                    money(r["amount"]),r["category"],r.get("episode",""),r["source"])
            prior=db.execute("SELECT * FROM ledger WHERE id=?",(r["id"],)).fetchone()
            if prior is not None and prior!=values:raise ValueError("Conflicting transaction ID; reconcile statement.")
            if prior is None:
                db.execute("INSERT INTO ledger VALUES(?,?,?,?,?,?,?)",values);added+=1
    return {"added":added,"payments_sent":0}

def totals(path):
    with closing(local_db(path)) as db:
        rows=db.execute("SELECT substr(day,1,7),direction,SUM(cents) FROM ledger GROUP BY 1,2 ORDER BY 1").fetchall()
    months={}
    for month,direction,cents in rows:
        row=months.setdefault(month,{"income_cents":0,"expense_cents":0})
        row[direction+"_cents"]=cents
    for row in months.values():row["net_cents"]=row["income_cents"]-row["expense_cents"]
    return {"currency":"USD","months":months,"scope":"Imported actual transactions only; not bank reconciliation or tax advice."}

def save_lead(path,record):
    from urllib.parse import urlsplit
    from uuid import uuid4
    name=str(record.get("organization","")).strip()
    url=str(record.get("source","")).strip()
    u=urlsplit(url)
    if not name or u.scheme!="https" or not u.hostname or u.username or u.password:
        raise ValueError("Organization and public source required.")
    ident=str(record.get("id") or uuid4().hex)
    with closing(local_db(path)) as db,db:
        prior=db.execute("SELECT organization,source,opt_out FROM leads WHERE id=?",(ident,)).fetchone()
        if prior and prior[:2]!=(name,url):raise ValueError("Lead identity conflict.")
        blocked=bool(record.get("opt_out") or (prior and prior[2]))
        stage="opted_out" if blocked else "research"
        db.execute("INSERT OR REPLACE INTO leads VALUES(?,?,?,?,?)",(ident,name,url,stage,int(blocked)))
    return {"id":ident,"stage":stage,"outreach_sent":False}

def outreach_draft(path,id):
    with closing(local_db(path)) as db:
        r=db.execute("SELECT organization,opt_out FROM leads WHERE id=?",(id,)).fetchone()
    if not r or r[1]:raise ValueError("Unknown or opted-out organization.")
    return {"subject":"JiN-Xd Productions — potential collaboration",
            "body":f"Hello {r[0]} team,\n\nJiN-Xd Productions develops evidence-led documentaries exploring due process and competing legal perspectives. We'd welcome a conversation about a possible collaboration, with editorial independence protected. May we send additional information?\n\nJiN-Xd Productions",
            "status":"draft_only","outreach_sent":False,"terms_committed":False}

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,default=Path.home()/"Library/Application Support/CrUsH-3d/operations/business.sqlite3")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("totals")
    for cmd in ("import-ledger","save-lead"):
        q=sub.add_parser(cmd);q.add_argument("json_file",type=Path)
    q=sub.add_parser("outreach-draft");q.add_argument("id")
    a=p.parse_args()
    if a.cmd=="totals":result=totals(a.db)
    elif a.cmd=="outreach-draft":result=outreach_draft(a.db,a.id)
    else:
        data=json.loads(a.json_file.read_text())
        result=import_ledger(a.db,data) if a.cmd=="import-ledger" else save_lead(a.db,data)
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=="__main__":main()

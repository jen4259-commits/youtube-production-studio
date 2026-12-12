"""Executable studio control primitives. Preflight is not clearance."""
from __future__ import annotations
import argparse
import csv
import json
import math
import shutil
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from .enterprise_foundation import DEPARTMENTS, DEPENDENCIES, sha256_file

def dependency_order():
    if set(DEPENDENCIES) - set(DEPARTMENTS):
        raise ValueError("Unknown dependency-map key")
    active, done, order = set(), set(), []
    def visit(key):
        if key not in DEPARTMENTS:
            raise ValueError("Unknown dependency")
        if key in active:
            raise ValueError("Department dependency cycle")
        if key in done:
            return
        active.add(key)
        for dep in DEPENDENCIES.get(key, ()):
            visit(dep)
        active.remove(key)
        done.add(key)
        order.append(key)
    for key in DEPARTMENTS:
        visit(key)
    return order

def zero_cost(*, paid_credits, price_cents, license_cleared, runtime_available):
    return (type(paid_credits) is int and type(price_cents) is int
            and paid_credits == price_cents == 0
            and license_cleared is True and runtime_available is True)

def preflight():
    order = dependency_order()
    return {"status":"PREFLIGHT_ONLY", "department_count":len(order),
            "capability_count":sum(map(len,DEPARTMENTS.values())),
            "dependency_order":order, "paid_credits_allowed":False,
            "cloud_compute_verified":False, "publication_authorized":False,
            "disk_free_bytes":shutil.disk_usage(Path.home()).free,
            "tools_present":{n:bool(shutil.which(n)) for n in
             ("ffmpeg","ffprobe","blender","ollama","rclone","rhubarb","mediainfo","exiftool")},
            "departments":{key:"UNVERIFIED" for key in order}}

def aggregate_analytics(path):
    sums = {}
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames != ["episode","views","watch_minutes"]:
            raise ValueError("Only aggregate episode,views,watch_minutes columns permitted")
        for row in reader:
            if None in row or any(v is None for v in row.values()) or not row["episode"].strip():
                raise ValueError("Malformed row")
            views,minutes=int(row["views"]),float(row["watch_minutes"])
            if views<0 or minutes<0 or not math.isfinite(minutes):
                raise ValueError("Invalid metric")
            item=sums.setdefault(row["episode"],[0,0.0])
            item[0]+=views
            item[1]+=minutes
            if not math.isfinite(item[1]):
                raise ValueError("Metric overflow")
    return {k:{"views":v,"watch_minutes":m,"average_minutes":m/v if v else None}
            for k,(v,m) in sums.items()}

def organic_link(url, source, medium, campaign):
    import re
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password:
        raise ValueError("Use a public HTTPS destination")
    tags={"utm_source":source,"utm_medium":medium,"utm_campaign":campaign}
    if not all(isinstance(v,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}",v) for v in tags.values()):
        raise ValueError("Use short campaign slugs, not subscriber identifiers")
    if any(k not in tags for k,v in parse_qsl(p.query,keep_blank_values=True)):
        raise ValueError("Supply a clean destination without other query parameters")
    return urlunsplit((p.scheme,p.netloc,p.path,urlencode(tags),""))

def open_ledger(path):
    db=sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS correspondence (
        id INTEGER PRIMARY KEY, category TEXT NOT NULL, subject TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('DRAFT','REVIEW','CLOSED')),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS catalog (
        sku TEXT PRIMARY KEY, title TEXT NOT NULL, price_cents INTEGER NOT NULL CHECK(price_cents>=0),
        sha256 TEXT NOT NULL CHECK(length(sha256)=64), status TEXT NOT NULL CHECK(status='DRAFT'));
    CREATE TABLE IF NOT EXISTS consent (
        subscriber_id TEXT PRIMARY KEY, opted_in INTEGER NOT NULL CHECK(opted_in IN (0,1)),
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS asset_receipts (
        sha256 TEXT PRIMARY KEY, bytes INTEGER NOT NULL CHECK(bytes>0));
    """)
    return db

def catalog_draft(db,sku,title,price_cents,asset):
    import re
    p=Path(asset)
    if not re.fullmatch(r"[A-Z0-9_-]{1,64}",sku) or not title.strip() or type(price_cents) is not int or price_cents<0:
        raise ValueError("Invalid catalog fields")
    if not p.is_file() or not p.stat().st_size:
        raise ValueError("Missing product asset")
    digest=sha256_file(p)
    with db:
        db.execute("INSERT OR IGNORE INTO asset_receipts VALUES (?,?)",(digest,p.stat().st_size))
        db.execute("INSERT INTO catalog VALUES (?,?,?,?, 'DRAFT')",(sku,title,price_cents,digest))
    return {"sku":sku,"sha256":digest,"status":"DRAFT","publication_authorized":False}

def correspondence_draft(db,category,subject):
    if not category.strip() or not subject.strip():
        raise ValueError("Empty case")
    with db:
        cur=db.execute("INSERT INTO correspondence(category,subject,status) VALUES (?,?,'DRAFT')",(category,subject))
    return cur.lastrowid

def set_consent(db,subscriber_id,opted_in):
    if not subscriber_id.strip() or type(opted_in) is not bool:
        raise ValueError("Explicit consent state required")
    with db:
        db.execute("INSERT INTO consent(subscriber_id,opted_in) VALUES (?,?) ON CONFLICT(subscriber_id) DO UPDATE SET opted_in=excluded.opted_in,updated_at=CURRENT_TIMESTAMP",(subscriber_id,int(opted_in)))

def opted_in(db,subscriber_id):
    row=db.execute("SELECT opted_in FROM consent WHERE subscriber_id=?",(subscriber_id,)).fetchone()
    return bool(row and row[0]==1)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, help="Explicit local SQLite path; no external calls")
    args=parser.parse_args()
    result=preflight()
    if args.ledger:
        args.ledger.parent.mkdir(parents=True,exist_ok=True)
        db=open_ledger(args.ledger)
        db.close()
        result["local_ledger_initialized"]=True
    print(json.dumps(result,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())

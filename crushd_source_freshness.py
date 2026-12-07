"""Track fresh source text across private production stages.

A successful retrieval is NOT a legal-status or factual verification. Never
turn a failed request or a changed text hash into a release authorization.
"""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

def now():
    return datetime.now(timezone.utc).isoformat()

def text_hash(value):
    return hashlib.sha256(" ".join(str(value).split()).encode("utf-8")).hexdigest()

def capture(case_name, records, errors=()):
    rows={}
    for record in records:
        url=record.get("url","")
        if urlsplit(url).scheme not in {"http","https"} or not record.get("content"):
            continue
        full=record.get("content_sha256")
        if not full or not record.get("fetched_at"):
            continue
        rows[url]={"url":url,"title":record.get("title",""),
                   "publisher":record.get("publisher",""),
                   "published_at":record.get("published_at",""),
                   "fetched_at":record["fetched_at"],"content_sha256":full}
    return {"schema_version":1,"case_name":case_name,"captured_at":now(),
            "sources":list(rows.values()),"provider_errors":list(errors),
            "authoritative_coverage_verified":False,"publication_approved":False}

def refresh(snapshot, fetch):
    results=[]
    for row in snapshot.get("sources",[]):
        try:
            src=fetch(row["url"],force=True)
            if not src.content.strip() or not src.fetched_at:
                raise ValueError("No newly retrieved record text")
            stamp=datetime.fromisoformat(src.fetched_at)
            prior=datetime.fromisoformat(row["fetched_at"])
            if stamp < prior or abs((datetime.now(timezone.utc)-stamp).total_seconds())>120:
                raise ValueError("Retrieval timestamp not fresh")
            actual=text_hash(src.content)
            results.append({"url":row["url"],"status":"unchanged" if actual==row["content_sha256"] else "changed",
                            "before":row["content_sha256"],"after":actual,"fetched_at":src.fetched_at})
        except Exception as exc:
            results.append({"url":row["url"],"status":"unavailable","error":str(exc)[:250]})
    stable=bool(results) and not snapshot.get("recovery_incomplete") and all(r["status"]=="unchanged" for r in results)
    return {"checked_at":now(),"case_name":snapshot.get("case_name"),"records":results,
            "status":"retrieved_text_unchanged" if stable else "hold_or_recheck",
            "authoritative_coverage_verified":False,"case_status_verified":False,
            "publication_approved":False}

def write_new(path,data):
    with Path(path).open("x",encoding="utf-8") as f:
        json.dump(data,f,indent=2,ensure_ascii=False)

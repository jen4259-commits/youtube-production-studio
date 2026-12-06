"""Private evidence recovery for Diamond Studio. No publication or paid requests."""
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import re
import shutil
from urllib.parse import urlsplit
from uuid import uuid4
from datetime import datetime,timezone

ALLOWED={".pdf",".mp4",".mov",".webm",".mkv",".m4v",".wav",".mp3",".srt",".txt",".csv",".docx",".png",".jpg",".jpeg"}
VIDEO={".mp4",".mov",".webm",".mkv",".m4v"}
AUDIO={".wav",".mp3"}
RESERVE=15_000_000_000
MAX_PDF=16*1024*1024

def validate_url(url):
    p=urlsplit(url)
    if p.scheme not in {"http","https"} or not p.hostname or p.username or p.password:
        raise ValueError("Enter the original public source page URL.")
    return url

def hash_file(path):
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def case_root(output, title):
    title=str(title).strip()
    if not title or len(title)>350 or "\n" in title:raise ValueError("Enter a case name first.")
    base=Path(output)/"evidence_recovery"
    base.mkdir(parents=True,exist_ok=True)
    folder=base/hashlib.sha256(title.casefold().encode()).hexdigest()[:20]
    folder.mkdir(exist_ok=True)
    return folder

def write_receipt(root, record):
    dest=root/("receipt_"+uuid4().hex[:12]+".json")
    with dest.open("x",encoding="utf-8") as f:json.dump(record,f,ensure_ascii=False,indent=2,default=str)
    return str(dest)

def local_import(output,case,url,paths):
    url=validate_url(url)
    if not paths or len(paths)>20:raise ValueError("Choose 1–20 downloaded evidence files.")
    root=case_root(output,case)
    records=[]
    for raw in paths:
        path=Path(raw).expanduser().resolve(strict=True)
        if not path.is_file() or path.suffix.lower() not in ALLOWED or path.stat().st_size<=0:
            raise ValueError("Unsupported or empty evidence file: "+path.name)
        before=path.stat()
        digest=hash_file(path)
        after=path.stat()
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
            raise ValueError("Evidence changed while hashing: "+path.name)
        records.append({"case":case,"source_url":url,"path":str(path),"sha256":digest,"bytes":after.st_size,
                        "status":"local_reference_imported","rights_reviewed":False,"case_match_reviewed":False,
                        "publication_approved":False,"original_preserved":True})
    receipt=write_receipt(root,{"case":case,"attachments":records,"private_only":True})
    return {"status":"Private evidence imported by reference","details":["Originals left in place. Do not move or delete referenced files.","Case and rights review required."],
            "mediaFiles":[media_row(r) for r in records],"sourceLinks":[{"label":"Open source","url":url}],"reportPath":receipt,
            "publicationApproved":False}

def media_row(record):
    path=Path(record["path"])
    ext=path.suffix.lower()
    return {"path":str(path),"kind":"video" if ext in VIDEO else "audio" if ext in AUDIO else "document",
            "label":path.name,"detail":record["status"]+" · rights unreviewed"}

def search(output,query):
    from research import MuckRockClient
    from released_evidence import selected_request
    if not query.strip():raise ValueError("Enter a case or keyword.")
    rows=MuckRockClient().search(query,rows=10)
    result=[]; errors=[]
    # Inspect at most two ranked records. Other results remain leads.
    for i,row in enumerate(rows):
        ident=row.get("reported_request_id","")
        attachments=[]
        if i<2 and ident:
            try:_,attachments=selected_request(ident)
            except Exception as exc:errors.append("Request "+ident+": "+str(exc)[:180])
        result.append({**row,"attachment_count":len(attachments),"attachments_checked":i<2 and not any(e.startswith("Request "+ident+":") for e in errors),"attachments":attachments})
    result.sort(key=lambda r:(bool(r["attachment_count"]),r["mediatype"]=="done",r["mediatype"]=="partial",r.get("date","")),reverse=True)
    receipt=write_receipt(case_root(output,query),{"case":query,"records":result,"errors":errors,"private_only":True})
    links=[{"label":f'{r["title"]} · {r["mediatype"] or "status unknown"} · '+(str(r["attachment_count"])+" attachment leads" if r["attachments_checked"] else "attachments unconfirmed"),"url":r["url"]} for r in result]
    return {"status":f"{len(rows)} public request leads","details":["Ranked returned sample: checked attachments, completed status, then record dates.","Request dates are not incident dates."],"sourceLinks":links,
            "errors":errors,"reportPath":receipt,"publicationApproved":False}

def fetch_selected(output,case,request_id):
    from released_evidence import selected_request
    from source_research import SourceResearchEngine
    row,leads=selected_request(request_id)
    root=case_root(output,case)
    files=[]; errors=[]; links=[{"label":"MuckRock request — "+row["title"],"url":"https://www.muckrock.com/foi/"+str(request_id)+"/"}]
    with SourceResearchEngine(cache_path=root/"source_cache.sqlite3") as engine:
        for lead in leads:
            url=lead["url"]
            links.append({"label":lead["title"],"url":url})
            # Auto-download small PDFs only. Large video and other files stay
            # available as public links for user-directed recovery.
            if not urlsplit(url).path.lower().endswith(".pdf") or len(files)>=4:continue
            if shutil.disk_usage(root).free<RESERVE+MAX_PDF:
                errors.append("15 GB disk reserve; remaining downloads deferred.");break
            folder=root/("download_"+uuid4().hex[:12]);folder.mkdir()
            try:
                path=engine.download_media(url,folder,"document",max_bytes=MAX_PDF)
                raw=path.read_bytes()
                text,_,metadata=engine._parse_body(raw,"application/pdf",url)
                if text:(folder/"extracted.txt").write_text(text,encoding="utf-8")
                files.append({**lead,"case":case,"source_url":url,"path":str(path),"sha256":hashlib.sha256(raw).hexdigest(),
                              "bytes":len(raw),"status":"private_document_retrieved","page_count":metadata["page_count"],
                              "rights_reviewed":False,"case_match_reviewed":False,"publication_approved":False})
            except Exception as exc:errors.append(lead["title"]+": "+str(exc)[:200])
    receipt=write_receipt(root,{"case":case,"request_id":request_id,"leads":leads,"attachments":files,"errors":errors,"private_only":True})
    return {"status":f"{len(files)} PDFs retrieved · {len(leads)} attachment leads",
            "details":["Video and other large files remain manual links to preserve disk space.","All materials require case and rights review."],
            "mediaFiles":[media_row(r) for r in files],"sourceLinks":links,"errors":errors,"reportPath":receipt,"publicationApproved":False}

def dispatch(args):
    payload=json.loads(args.query)
    if args.action=="evidence_search":return search(args.output,str(payload["case"]))
    if args.action=="evidence_fetch":return fetch_selected(args.output,str(payload["case"]),str(payload["request_id"]))
    if args.action=="evidence_import":return local_import(args.output,str(payload["case"]),str(payload["source_url"]),payload["paths"])
    raise ValueError("Unknown evidence action")

def failed_source_links(errors):
    """Extract only explicit HTTP(S) links from provider failure records."""
    result=[]; seen=set()
    for value in errors.values():
        for raw in re.findall(r'https?://[^\s"<>\]]+',str(value)):
            url=raw.rstrip(".,;)")
            try:validate_url(url)
            except ValueError:continue
            if url in seen:continue
            seen.add(url)
            result.append({"label":"Manual recovery · "+str(urlsplit(url).hostname),"url":url})
            if len(result)>=20:return result
    return result

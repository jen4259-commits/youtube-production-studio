"""Read-only selected-case retrieval. Public access is not editorial clearance."""
from __future__ import annotations
import hashlib
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime, timezone

import requests
from research import reserve_muckrock_read, DocumentCloudClient, MuckRockClient
from source_research import USER_AGENT, RateLimitedError

BASE = "https://www.muckrock.com/api_v2/"
MAX_PDF = 16 * 1024 * 1024
VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}

def _list(endpoint, params):
    # Fixed official endpoints, optional local credentials, no redirect or paging fan-out.
    if endpoint not in {"requests", "communications", "files"}:
        raise ValueError("Unknown MuckRock endpoint")
    client=MuckRockClient()
    if not (client.access_token or (client.username and client.password)):
        from muckrock_sdk import configured_rows
        rows=configured_rows(endpoint,params,limit=params.get("page_size",10))
        if rows is not None:
            return rows
    headers={"Accept":"application/json", "User-Agent":USER_AGENT}
    if client.access_token or (client.username and client.password):
        headers["Authorization"]="Bearer "+client._get_access_token()
    reserve_muckrock_read()
    with requests.get(BASE + endpoint + "/", params={**params, "format":"json"},
                      headers=headers,
                      timeout=(5,15), stream=True, allow_redirects=False) as response:
        if response.status_code == 429:
            raise RateLimitedError("MuckRock API rate-limited; stop this pass.")
        if response.status_code == 401:
            raise RuntimeError("MuckRock requires a valid local access token for "+endpoint+".")
        if response.status_code != 200:
            raise RuntimeError("MuckRock "+endpoint+" HTTP "+str(response.status_code))
        data = bytearray()
        for chunk in response.iter_content(65536):
            data.extend(chunk)
            if len(data) > 2_000_000:
                raise ValueError("API response exceeds size limit")
    result = json.loads(data).get("results")
    if not isinstance(result,list):
        raise ValueError("Invalid API result list")
    return result

def _id(value):
    return str(value) if isinstance(value,(int,str)) and str(value).isdigit() else ""

def _asset(url, domain):
    if not isinstance(url,str): return False
    p=urlsplit(url)
    h=p.hostname or ""
    return p.scheme=="https" and not p.username and not p.password and (h==domain or h.endswith("."+domain))

def request_rank(row):
    state=str(row.get("status","")).lower()
    completed=2 if state=="done" else 1 if state=="partial" else 0
    stamp=row.get("datetime_done") or row.get("datetime_updated") or row.get("datetime_submitted") or ""
    try:
        dt=datetime.fromisoformat(str(stamp).replace("Z","+00:00"))
        if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
        timestamp=dt.timestamp() if dt<=datetime.now(timezone.utc) else 0
    except (ValueError,OverflowError,OSError):timestamp=0
    return (completed,timestamp)

def muckrock_leads(subject, matches):
    """Inspect a bounded sample, preferring completed and recent public requests."""
    result=[]
    requests_rows=_list("requests", {"search":subject,"embargo_status":"public","page_size":10})
    requests_rows=sorted((r for r in requests_rows if isinstance(r,dict)),key=request_rank,reverse=True)
    checked=0
    for row in requests_rows:
        if not isinstance(row,dict) or row.get("embargo_status")!="public": continue
        ident=_id(row.get("id")); title=str(row.get("title") or "")
        if not ident or not matches(subject,title): continue
        checked+=1
        if checked>2:break
        parent="https://www.muckrock.com/foi/"+ident+"/"
        canonical=row.get("absolute_url")
        if isinstance(canonical,str) and canonical.startswith("/foi/"):
            parent="https://www.muckrock.com"+canonical
        comms=_list("communications", {"foia":ident,"response":"true","page_size":20})
        count=0
        for comm in comms[:20]:
            if not isinstance(comm,dict) or _id(comm.get("foia"))!=ident or comm.get("response") is not True: continue
            cid=_id(comm.get("id"))
            ids={_id(i) for i in (comm.get("files") or []) if _id(i)}
            if not cid or not ids: continue
            count+=1
            files=_list("files", {"communication":cid,"page_size":10})
            for file in files[:10]:
                if not isinstance(file,dict) or _id(file.get("id")) not in ids: continue
                url=file.get("ffile")
                if not _asset(url,"muckrock.com"): continue
                if Path(urlsplit(url).path).suffix.lower() not in VIDEO|{".pdf"}: continue
                result.append({"url":url,"title":title+" — "+str(file.get("title") or "response attachment"),
                               "parent":parent,"provider":"MuckRock","request_id":ident,"communication_id":cid,
                               "file_id":_id(file["id"]),"response_date":comm.get("datetime",""),
                               "attachment_date":file.get("datetime",""),"request_status":row.get("status",""),"request_completion_date":row.get("datetime_done",""),"public_response_lead":True})
                if len(result)>=6: return result
            if count>=3: break
        if result:break
    return sorted(result,key=lambda r:(Path(urlsplit(r["url"]).path).suffix.lower() in VIDEO,str(r.get("attachment_date",""))),reverse=True)

def collect(project, subject, matches, engine, work, progress):
    """Download PDFs into unique private subfolders and seed video acquisition."""
    rows=[]; errors=[]; receipts=[]
    for provider, query in (
        ("MuckRock", lambda: muckrock_leads(subject,matches)),
        ("DocumentCloud", lambda: [
            {"url":r["url"],"title":r["title"],"parent":r.get("collection_url",r["url"]),
             "provider":"DocumentCloud","public_response_lead":False}
            for r in DocumentCloudClient().search(subject,rows=3)
            if matches(subject,r["title"]) and _asset(r["url"],"documentcloud.org")
            and urlsplit(r["url"]).path.lower().endswith(".pdf")])):
        try:
            progress("Official API evidence leads · "+provider)
            rows.extend(query())
        except Exception as exc:
            errors.append(provider+": "+str(exc)[:250])
    root=Path(work)/"released_evidence"; root.mkdir(exist_ok=True)
    known={s["url"]:s for s in project.sources}
    seen=set(); pdf_count=0
    for row in rows:
        url=row["url"]
        if url in seen: continue
        seen.add(url)
        ext=Path(urlsplit(url).path).suffix.lower()
        if ext not in VIDEO|{".pdf"}: continue
        receipt={**row,"rights_reviewed":False,"case_match_reviewed":False,"publication_approved":False}
        if ext==".pdf":
            if pdf_count>=4: continue
            pdf_count+=1
            try:
                if shutil.disk_usage(root).free<15_000_000_000+MAX_PDF:
                    raise RuntimeError("Insufficient disk reserve")
                folder=root/hashlib.sha256(url.encode()).hexdigest()[:20]
                folder.mkdir(exist_ok=False)
                path=engine.download_media(url,folder,"document",max_bytes=MAX_PDF)
                raw=path.read_bytes()
                text,_,meta=engine._parse_body(raw,"application/pdf",url)
                receipt.update(status="private_document_retrieved",path=str(path),
                               sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),page_count=meta["page_count"])
                if text:
                    (folder/"extracted.txt").write_text(text,encoding="utf-8")
            except Exception as exc:
                receipt.update(status="retrieval_failed",error=str(exc)[:250])
        else:
            receipt["status"]="video_lead_not_yet_downloaded"
        receipts.append(receipt)
        if receipt["status"]=="retrieval_failed": continue
        source=known.get(url)
        if source is None:
            source=project.add_source(title=row["title"],url=url,publisher=row["provider"],
                                      source_type="public_api_attachment",
                                      notes="Private candidate attachment; verify incident, content and reuse rights.")
            known[url]=source
        source["media_candidates"]=list(dict.fromkeys(source.get("media_candidates",[])+[url]))
        source["public_metadata"]={**source.get("public_metadata",{}),"reported_parent_source":row["parent"],
                                   "reported_attachment_status":receipt["status"]}
        source["private_attachment_receipt"]=receipt
    project.save()
    report={"attachments":receipts,"errors":errors,"private_only":True}
    (root/"receipt.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return report

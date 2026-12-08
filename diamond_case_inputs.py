"""Local-first case inputs. Recovered documents are candidate evidence, not clearance."""
from __future__ import annotations
import hashlib
import json
import re
import sys
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from uuid import uuid4

VIDEO={".mp4",".mov",".mkv",".webm",".m4v"}
TEXT={".pdf",".txt",".md",".csv",".docx"}
MAX_DOC=16*1024*1024

def normalized(s):
    return " ".join(re.findall(r"\w+",str(s).casefold()))

def case_match(subject,text):
    """Require an exact normalized multiword case name; never join on a broad keyword."""
    key=normalized(subject)
    generic={"wrongful arrest","police shooting","police misconduct","body camera","bodycam release","public records","court ruling","police accountability","criminal case","dash cam","dash camera"}
    return key not in generic and len(key.split())>=2 and (" "+key+" ") in (" "+normalized(text)+" ")

def file_hash(path):
    from diamond_evidence_recovery import hash_file
    return hash_file(path)

def scanned_pdf_text(path,cache):
    """Only invoked when the native PDF text layer is empty."""
    if sys.platform!="darwin":return ""
    swift=shutil.which("swift") or "/usr/bin/swift"
    if not Path(swift).is_file():raise RuntimeError("Apple Vision text recognition requires the existing Swift runtime.")
    digest=file_hash(path)
    cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
    destination=cache/(digest+".json")
    if destination.is_file() and destination.stat().st_size<=MAX_DOC:
        try:
            row=json.loads(destination.read_text())
            if row.get("pdf_sha256")==digest and isinstance(row.get("text"),str):
                return row["text"]
        except (OSError,ValueError):pass
    run=subprocess.run([swift,str(Path(__file__).with_name("diamond_pdf_text.swift")),str(path)],
                        capture_output=True,text=True,timeout=240,check=False)
    if run.returncode:raise RuntimeError("Local PDF recognition failed; open the original for manual review.")
    if len(run.stdout)>MAX_DOC:raise ValueError("Recognition output exceeds limit.")
    pages=json.loads(run.stdout)
    if not isinstance(pages,list) or not all(isinstance(p,str) for p in pages):raise ValueError("Invalid recognition output.")
    if not any(p.partition("\n")[2].strip() for p in pages):return ""
    if file_hash(path)!=digest:raise ValueError("PDF changed during recognition.")
    text="Machine-recognized scanned document; verify all quotations and amounts against original.\n"+"\n".join(pages)
    temporary=cache/(digest+"_"+uuid4().hex+".tmp")
    temporary.write_text(json.dumps({"pdf_sha256":digest,"text":text,"method":"apple_vision_unreviewed"},ensure_ascii=False),encoding="utf-8")
    temporary.replace(destination)
    return text

def document_text(path,ocr_cache=None):
    if path.stat().st_size>MAX_DOC:raise ValueError("Document exceeds private extraction limit")
    if path.suffix.lower()==".pdf":
        from source_research import SourceResearchEngine
        text=SourceResearchEngine._parse_body(path.read_bytes(),"application/pdf","")[0]
        if not text.strip() and ocr_cache is not None:
            return scanned_pdf_text(path,ocr_cache)
        return text
    if path.suffix.lower()==".docx":
        import zipfile
        from xml.etree import ElementTree as ET
        with zipfile.ZipFile(path) as z:
            entry=z.getinfo("word/document.xml")
            if entry.file_size>MAX_DOC:raise ValueError("Document XML exceeds extraction limit")
            root=ET.fromstring(z.read(entry))
        return "\n".join(x.text or "" for x in root.iter() if x.tag.endswith("}t"))
    if path.suffix.lower() in {".txt",".md",".csv"}:
        return path.read_text(encoding="utf-8",errors="replace")
    return ""

def blueprint_inventory(library, subject, episode_id=""):
    base=Path(library)/"01_Episodes_Master_EP01-EP100"
    folders=[]
    if base.is_dir():
        for p in sorted(base.glob("EP-*")):
            if not p.is_dir() or p.is_symlink():continue
            m=re.match(r"EP-(\d{1,3})(?:_|$)",p.name)
            if not m:continue
            ep=f"EP-{int(m[1]):02d}"
            if (episode_id and ep==episode_id) or (not episode_id and case_match(subject,p.name.replace("_"," "))):
                folders.append(p)
    if len(folders)!=1:
        return [],[],[],["No unique matching local episode folder; no catalog footage assumed."]
    folder=folders[0]; plans=[]; links=[]; raw=[]
    if not case_match(subject,folder.name.replace("_"," ")):
        return [],[],[],["Episode folder title does not match selected case; no catalog footage assumed."]
    # Prioritize saved editorial cut sheets over generic blueprint drafts.
    entries=sorted(folder.rglob("*"),key=lambda p:("cut_list" not in p.stem.casefold(),str(p)))
    for p in entries:
        if len(plans)>=30:break
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(folder.resolve()):continue
        if p.suffix.lower() not in TEXT or not any(word in str(p.relative_to(folder)).casefold() for word in ("blueprint","script","source","research","evidence","case","transcript","cut_list")):continue
        if p.stat().st_size>MAX_DOC:continue
        try:
            data=document_text(p)
            if not data.strip():continue
            plans.append({"path":str(p),"sha256":file_hash(p),"text":data[:16000]})
            for raw_url in re.findall(r'https?://[^\s<>\]"\']+',data):
                url=raw_url.rstrip(".,;)")
                u=urlsplit(url)
                if u.hostname and not u.username and not u.password and url not in links:links.append(url)
        except (ValueError,OSError,KeyError):continue
        except Exception:continue
    # The V10 assembler recognized both historical raw directory names.
    # Keep case-local boundaries; do not import arbitrary library media.
    seen_paths=set()
    for p in sorted({p for name in ("RAW_CLIPS","06_RAW_CLIPS")
                     for p in (folder/name).rglob("*") if (folder/name).is_dir()}):
        if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(folder.resolve()) and p.suffix.lower() in VIDEO and p.stat().st_size>0:
            if p.resolve() in seen_paths:continue
            seen_paths.add(p.resolve())
            if sys.platform=="darwin" and getattr(p.stat(),"st_blocks",1)==0:
                continue
            source_url=""
            # Bind only an actual blueprint URL whose video ID appears intact
            # in the filename. Do not invent a YouTube URL from a filename.
            for link in links:
                u=urlsplit(link)
                ident=(parse_qs(u.query).get("v") or [""])[0] if u.hostname in {"youtube.com","www.youtube.com","m.youtube.com"} else u.path.strip("/") if u.hostname=="youtu.be" else ""
                if re.fullmatch(r"[A-Za-z0-9_-]{11}",ident) and ident in p.stem:
                    source_url=link;break
            raw.append({"path":str(p.resolve()),"title":p.name,"url":source_url,"origin":"catalog_raw_candidate"})
    return plans,links[:30],raw,[]

def recovery_inputs(output,subject,request_id=""):
    """Read bounded receipt files. Verify bytes before using. Broad-query folders
    are not case identifiers; use exact case text or the producer's selected ID."""
    root=Path(output)/"evidence_recovery"
    docs=[];media=[];issues=[];seen=set()
    receipts=sorted(root.glob("*/receipt_*.json"))[-300:]
    if not receipts:issues.append("No recovery receipts found in "+str(root))
    matched_receipts=0
    for receipt in receipts:
        if receipt.is_symlink() or receipt.stat().st_size>2_000_000:continue
        try:record=json.loads(receipt.read_text())
        except (OSError,ValueError):continue
        if record.get("private_only") is not True:continue
        for item in record.get("attachments",[]):
            if not isinstance(item,dict):continue
            if item.get("status") not in {"local_reference_imported","private_document_retrieved"}:continue
            ident=str(item.get("request_id") or record.get("request_id") or "")
            url=str(item.get("url") or item.get("source_url") or "")
            parsed=urlsplit(url)
            if parsed.scheme not in {"http","https"} or not parsed.hostname or parsed.username or parsed.password:continue
            if request_id and not ident and parsed.hostname in {"muckrock.com","www.muckrock.com"}:
                match=re.match(r"/foi/(\d+)(?:/|$)",parsed.path)
                if match:ident=match[1]
            if request_id and ident!=str(request_id):continue
            matched_receipts+=1
            path=Path(str(item.get("path",""))).expanduser()
            if not path.is_file() or path.is_symlink():
                issues.append("Receipt file missing or symlink: "+path.name);continue
            explicit=bool(request_id and ident==str(request_id))
            named=case_match(subject,item.get("title",""))
            case_named=case_match(subject,record.get("case",""))
            ext=path.suffix.lower()
            if not (explicit or named or case_named) and ext not in TEXT:continue
            try:
                if file_hash(path)!=item.get("sha256"):
                    issues.append("Changed file excluded: "+path.name);continue
                if item["sha256"] in seen:continue
                seen.add(item["sha256"])
                if ext in TEXT:
                    # A scan without a selected request or matching case label
                    # must not generate misleading extraction errors for a
                    # different episode. Only native text may establish a match.
                    selected=explicit or named or case_named
                    text=document_text(path,Path(output)/"evidence_ocr" if selected else None)
                    if not text.strip() and not selected:continue
                    if not text.strip():
                        issues.append("No extractable document text (may be a scanned PDF): "+path.name);continue
                    # A search term like 'wrongful arrest' alone is not a case match.
                    if not (named or case_match(subject,text)):
                        issues.append("Document case name not confirmed: "+path.name);continue
                    docs.append({"url":url,"title":item.get("title") or path.name,"publisher":parsed.hostname,
                                 "content":text[:32000],"path":str(path.resolve()),"sha256":item["sha256"],
                                 "source_type":"recovered_document","request_id":ident,
                                 "extraction_method":"apple_vision_unreviewed" if text.startswith("Machine-recognized scanned document;") else "embedded_text"})
                elif ext in VIDEO and (explicit or named or case_named):
                    media.append({"path":str(path.resolve()),"title":item.get("title") or path.name,
                                  "url":url,"origin":"recovered_video_candidate"})
                else:continue
            except Exception as exc:issues.append(path.name+": "+type(exc).__name__+" (document extraction or checksum check failed)")
            if len(docs)+len(media)>=24:return docs,media,issues
    if receipts and not matched_receipts:issues.append("Recovery receipts exist, but no attachment records matched the selected request ID.")
    return docs,media,issues

def register(project,library,output,subject,episode_id="",request_id=""):
    plans,links,raw,issues=blueprint_inventory(library,subject,episode_id)
    # A matching canonical blueprint provides navigation leads even when the
    # local folder is missing or misnamed. Never import its claims as evidence.
    if re.fullmatch(r"EP-\d{2,3}",str(episode_id)):
        canonical=Path(__file__).resolve().parent/"data"/"episodes"/episode_id/"episode_blueprint.md"
        if canonical.is_file() and not canonical.is_symlink() and canonical.stat().st_size<=1_000_000:
            data=canonical.read_text(encoding="utf-8")
            if data.splitlines() and case_match(subject,data.splitlines()[0]):
                plans.append({"path":str(canonical),"sha256":file_hash(canonical),"text":data[:16000]})
                for candidate in re.findall(r'https?://[^\s<>\]"\']+',data):
                    url=candidate.rstrip(".,;)")
                    u=urlsplit(url)
                    if u.hostname and not u.username and not u.password and url not in links:links.append(url)
                links=links[:30]
    docs,media,errors=recovery_inputs(output,subject,request_id)
    # Plans are navigation hints only. They are never added as evidence text.
    project.case_info["local_blueprints"]=[{k:v for k,v in p.items() if k!="text"} for p in plans]
    project.case_info["local_blueprint_hints"]=[p["text"][:3000] for p in plans[:3]]
    project.case_info["local_input_issues"]=issues+errors
    known={r["url"]:r for r in project.sources}
    for row in docs:
        url=row["url"]
        if url in known and known[url].get("local_document_sha256") not in (None,row["sha256"]):
            # Same landing page can have several different files. Retain them in
            # the receipt inventory, but do not conflate them as one source URL.
            project.case_info["local_input_issues"].append("Distinct document shares source URL; review: "+row["title"])
            continue
        source=known.get(url)
        if source is None:
            source=project.add_source(row["title"],url,publisher=row["publisher"],source_type=row["source_type"],
                                      notes="Checksum-verified local candidate; case, factual and rights review required.")
            known[url]=source
        source.update(local_document_path=row["path"],local_document_sha256=row["sha256"],
                      local_document_ocr_cache=str(Path(output)/"evidence_ocr"),
                      local_document_extraction_method=row.get("extraction_method","embedded_text"))
    for url in links:
        if url not in known:
            known[url]=project.add_source(url,url,notes="Existing episode blueprint URL; unverified navigation lead.")
    if docs:
        project.case_info["local_recovered_documents"]=[{k:v for k,v in r.items() if k!="content"} for r in docs]
    videos=[];seen=set()
    for row in raw+media:
        if row["path"] in seen:continue
        seen.add(row["path"]);videos.append(row)
    project.case_info["local_video_candidates"]=videos
    project.save()
    return {"documents":len(docs),"videos":len(videos),"blueprints":len(plans),"blueprint_links":len(links),
            "issues":project.case_info["local_input_issues"]}

def local_records(project):
    from source_research import ResearchSource
    records=[];sources=[]
    for row in project.sources:
        if not row.get("local_document_path"):continue
        path=Path(row["local_document_path"])
        try:
            if not path.is_file() or file_hash(path)!=row.get("local_document_sha256"):continue
            content=document_text(path,row.get("local_document_ocr_cache"))
        except Exception:continue
        if not content.strip():continue
        source=ResearchSource.from_search_result({"url":row["url"],"title":row["title"],"publisher":row.get("publisher",""),"source_type":"recovered_document"})
        source.content=content[:32000]
        source.metadata["local_document_path"]=str(path)
        source.metadata["extraction_method"]=row.get("local_document_extraction_method","embedded_text")
        sources.append(source)
        records.append({"url":row["url"],"title":row["title"],"publisher":source.publisher,"content":source.content,
                        "image_leads":[],"evidence_kind":"record_attachment","local_document_path":str(path)})
    return sources,records

def prior_records(output,subject):
    """Reuse previously fetched text from matching isolated case workspaces."""
    import sqlite3
    found=[];seen=set()
    for manifest in sorted((Path(output)/"workspaces").glob("case_*/project.json"),reverse=True)[:80]:
        try:
            data=json.loads(manifest.read_text())
            title=data.get("case_info",{}).get("case_name","")
            if not case_match(subject,title):continue
            db=manifest.parent/"research_cache.sqlite3"
            if not db.is_file():continue
            from contextlib import closing
            with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True)) as conn:
                rows=conn.execute("SELECT payload FROM research_sources LIMIT 100").fetchall()
            for (payload,) in rows:
                row=json.loads(payload)
                url=row.get("url","");content=row.get("content","")
                parsed=urlsplit(url)
                if url in seen or not content.strip() or not row.get("fetched_at") or parsed.scheme not in ("http","https") or not parsed.hostname or parsed.username or parsed.password:continue
                if not (case_match(subject,row.get("title","")) or case_match(subject,content)):continue
                found.append(row);seen.add(url)
                if len(found)>=8:return found
        except (OSError,ValueError,sqlite3.Error,TypeError):continue
    return found

def cached_records(project,output,subject):
    from source_research import ResearchSource
    known={s["url"]:s for s in project.sources}
    sources=[];records=[]
    for r in prior_records(output,subject):
        url=r["url"]
        if url not in known:
            known[url]=project.add_source(r.get("title") or url,url,publisher=r.get("publisher",""),
                     source_type="cached_public_record",notes="Previously retrieved case-matched text; editorial review required.")
        if known[url].get("local_document_path"):continue
        source=ResearchSource.from_search_result(r)
        source.content=r["content"][:32000]
        sources.append(source)
        records.append({"url":url,"title":source.title,"publisher":source.publisher,"content":source.content,"image_leads":[],"evidence_kind":"cached_public_record"})
    project.save()
    return sources,records

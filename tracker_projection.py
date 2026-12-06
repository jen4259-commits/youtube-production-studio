"""Generate tracker data locally. Never deploy, expose private records, or edit the source tracker."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit
from datetime import datetime, timezone
from project_manager import Project
from delivery_status import status

def episode_id(project):
    ids=set()
    pattern=r"(?i)\bEP\s*[-_]?\s*(\d{1,3})(?!\d)"
    for text in (project.name, project.case_info.get("episode_id",""),project.case_info.get("episode_name","")):
        for match in re.findall(pattern,str(text)):
            if 1<=int(match)<=200:
                ids.add(int(match))
    # A case name may carry an explicit leading episode label, but a
    # reference to a different episode inside the case title is not an ID.
    match=re.match(pattern,str(project.case_info.get("case_name","")).strip())
    if match and 1<=int(match[1])<=200:
        ids.add(int(match[1]))
    if len(ids)!=1:
        raise ValueError("Project requires one unambiguous EP-01 through EP-200 identity.")
    return f"EP-{ids.pop():02d}"

def private_snapshot(projects):
    rows={}
    for project in projects:
        ident=episode_id(project)
        if ident in rows:
            raise ValueError("Duplicate project identity: "+ident)
        delivery=status(project)
        rows[ident]={"episode_id":ident,"title":project.name,"state":"review_required",
            "master":delivery["master"],"archive":delivery["archive"],
            "shorts_count":len(delivery["shorts"]),"podcast":bool(delivery["podcast"]),
            "destinations":[{"destination":x["destination"],"status":x["status"]} for x in delivery["destinations"]],
            "publication_confirmed":False}
    return {"schema":1,"visibility":"private","generated_at":datetime.now(timezone.utc).isoformat(),
        "episodes":[rows.get(f"EP-{i:02d}",{"episode_id":f"EP-{i:02d}","state":"unconfirmed"}) for i in range(1,201)]}

def public_projection(projects, approved):
    """Publish-safe whitelist only; approved entries need exact public URL and title.
    Local approval is not remote verification. No source links, paths or private receipts leak.
    """
    rows=[]
    seen=set()
    for p in projects:
        ident=episode_id(p)
        if ident in seen:
            raise ValueError("Duplicate episode: "+ident)
        seen.add(ident)
        entry=approved.get(ident)
        if not isinstance(entry,dict) or entry.get("public_reviewed") is not True:
            continue
        if p.case_info.get("publication_hold") or p.case_info.get("private_review_only") or p.public_release_blockers():
            continue
        # Require explicit reviewed public projection data; do not export internal case fields.
        url=str(entry.get("public_video_url",""))
        parts=urlsplit(url)
        if parts.scheme!="https" or parts.hostname not in {"www.youtube.com","youtube.com","youtu.be"} or parts.username or parts.password:
            continue
        if parts.hostname=="youtu.be":
            video=parts.path.strip("/")
        else:
            from urllib.parse import parse_qs
            video=parse_qs(parts.query).get("v",[""])[0] if parts.path=="/watch" else ""
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}",video):
            continue
        title=str(entry.get("public_title","")).strip()
        if not title or len(title)>100 or "<" in title or ">" in title:
            continue
        rows.append({"episode_id":ident,"title":title,"video_url":"https://youtu.be/"+video,
                     "status":"producer_approved_public_link"})
    return {"schema":1,"visibility":"public_projection_review_required","episodes":rows}

def write_new(path,data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(data,ensure_ascii=False,indent=2)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True)
    p.add_argument("--approved-public")
    p.add_argument("projects",nargs="+")
    args=p.parse_args()
    projects=[Project.load(x) for x in args.projects]
    if args.approved_public:
        data=public_projection(projects,json.loads(Path(args.approved_public).read_text()))
    else:
        data=private_snapshot(projects)
    write_new(args.output,data)

if __name__=="__main__":
    main()

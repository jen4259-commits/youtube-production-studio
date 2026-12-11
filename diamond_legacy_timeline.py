"""Recover legacy evidence candidates without executing archived production scripts.
Source identity and editorial relevance remain unverified until checked.
"""
from __future__ import annotations
import ast
import csv
import hashlib
import json
import math
import re
from pathlib import Path

def timestamp(value):
    parts=str(value).strip().split(":")
    if not 1<=len(parts)<=3:raise ValueError("Invalid source timestamp")
    n=0.
    for part in parts:n=n*60+float(part)
    if not math.isfinite(n) or n<0:raise ValueError("Invalid source timestamp")
    return n

def csv_cuts(path):
    result=[]
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        for index,row in enumerate(csv.DictReader(f),1):
            name=(row.get("Source_Clip") or "").strip()
            if not name:continue
            try:
                start=timestamp(row["In_Time"])
                end=timestamp(row["Out_Time"])
                if end<=start:raise ValueError("End before start")
                result.append({"filename":name,"start":start,"duration":end-start,
                               "origin":str(path),"row":index,"host_hint":row.get("Host_Speaker","")})
            except (KeyError,ValueError,TypeError) as exc:
                result.append({"invalid":str(exc),"origin":str(path),"row":index})
    return result

def ep01_cuts(path):
    """Parse literal source excerpts in the exact old surgical builder.
    Never import/run it, evaluate expressions, use dynamic VO cuts, or
    restore old opening, fast-forward, mute, loop, download or publishing logic.
    """
    source=Path(path).read_text(encoding="utf-8")
    tree=ast.parse(source)
    names={}
    for node in ast.walk(tree):
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            target=node.targets[0].id
            if target not in {"bodycam","bystander_news","local_booking"}:continue
            val=node.value
            if isinstance(val,ast.BinOp) and isinstance(val.op,ast.Div) and isinstance(val.right,ast.Constant) and isinstance(val.right.value,str):
                if isinstance(val.left,ast.Name) and val.left.id=="RAW_DIR":
                    names[target]=val.right.value
    if len(names)!=3:raise ValueError("Original EP01 source declarations not found")
    main=next((n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="main"),None)
    if not main:raise ValueError("Original main timeline not found")
    lines=source.splitlines()
    begin=next((i+1 for i,x in enumerate(lines) if "BEAT 3: ACT 1" in x),None)
    if begin is None:raise ValueError("Original act boundary not found")
    result=[]
    for node in sorted((n for n in ast.walk(main) if isinstance(n,ast.Call)),key=lambda n:n.lineno):
        if node.lineno<begin or not isinstance(node.func,ast.Name) or node.func.id!="add_seg" or not node.args:continue
        arg=node.args[0]
        if not isinstance(arg,ast.Name) or arg.id not in names:continue
        kw={k.arg:k.value for k in node.keywords}
        if any(k in kw for k in ("mute","speed","loop","badge_png")):continue
        try:
            start=ast.literal_eval(kw["start"]);duration=ast.literal_eval(kw["duration"])
            if not isinstance(start,(float,int)) or not isinstance(duration,(float,int)):continue
        except (ValueError,TypeError,KeyError):continue
        result.append({"filename":names[arg.id],"start":float(start),"duration":float(duration),"origin":str(path),"row":node.lineno,
                       "host_hint":"RAW_ONLY","requires_visual_review":True})
    return result

def verify_ranges(specs,media):
    names={}
    for row in media:names.setdefault(Path(row["path"]).name,[]).append(row)
    used={};valid=[];issues=[]
    for spec in specs:
        if spec.get("invalid"):
            issues.append(spec);continue
        matches=names.get(spec["filename"],[])
        if len(matches)!=1:
            issues.append({**spec,"invalid":"Source missing or ambiguous"});continue
        row=matches[0]
        path=str(Path(row["path"]).resolve())
        a=float(spec["start"]);b=a+float(spec["duration"])
        limit=min(float(row["duration"]),float(row.get("render_duration",row["duration"])))
        if not math.isfinite(a+b) or a<0 or b<=a or b>limit+.001:
            issues.append({**spec,"invalid":"Source range outside measured duration"});continue
        if any(a<y-.001 and b>x+.001 for x,y in used.get(path,[])):
            issues.append({**spec,"invalid":"Overlapping source range; excluded rather than repeated"});continue
        used.setdefault(path,[]).append((a,b))
        cues=[c for c in row.get("cues",[]) if c["start"]<b and c["end"]>a]
        valid.append({**spec,"path":path,"sha256":row.get("sha256"),"source_start":a,"source_end":b,
                      "source_audio_available":row.get("has_audio"),"audio_policy":"preserve_original_where_present",
                      "transcript_cues":cues,"requires_visual_review":True,"publication_approved":False})
    return valid,issues

def plan(project,media,scripts):
    from diamond_source_map import source_blocks
    variants=[]
    for item in project.case_info.get("local_blueprints",[]):
        p=Path(item["path"])
        if p.suffix.lower()!=".csv" or "cut_list" not in p.stem.lower() or not p.is_file():continue
        try:
            cuts,issues=verify_ranges(csv_cuts(p),media)
            variants.append({"origin":str(p),"cuts":cuts,"issues":issues,"seconds":sum(c["duration"] for c in cuts)})
        except (OSError,ValueError) as exc:variants.append({"origin":str(p),"cuts":[],"issues":[str(exc)],"seconds":0})
    episode=project.case_info.get("catalog_episode_id") or project.case_info.get("episode")
    legacy=Path(scripts)/"rebuild_ep01_v136.py"
    if episode=="EP-01" and legacy.is_file():
        try:
            cuts,issues=verify_ranges(ep01_cuts(legacy),media)
            variants.append({"origin":str(legacy),"cuts":cuts,"issues":issues,"seconds":sum(c["duration"] for c in cuts)})
        except (OSError,ValueError,SyntaxError) as exc:variants.append({"origin":str(legacy),"cuts":[],"issues":[str(exc)],"seconds":0})
    # A static snapshot of the literal RAW_ONLY calls in the recovered V13.6
    # file is retained for installations missing that archival script.
    # Names are exact; no claim is made that the current bytes match old bytes.
    if episode=="EP-01" and not any(v["origin"]==str(legacy) and v["cuts"] for v in variants):
        from diamond_ep01_legacy_ranges import SOURCE, RANGES
        specs=[{"filename":name,"start":start,"duration":duration,"origin":SOURCE,
                "row":line,"host_hint":"RAW_ONLY"} for line,name,start,duration in RANGES]
        cuts,issues=verify_ranges(specs,media)
        variants.append({"origin":SOURCE,"cuts":cuts,"issues":issues,"seconds":sum(c["duration"] for c in cuts)})
    # Keep each historical timeline separate; never concatenate overlapping versions.
    # Prefer the explicit surgical plan for EP01 where recovered; otherwise a
    # complete cut sheet, then a partial cut sheet. All are private candidates.
    selected=next((v for v in variants if (v["origin"]==str(legacy) or "rebuild_ep01_v136.py" in v["origin"]) and v["cuts"]),None)
    if selected is None and variants:
        selected=max(variants,key=lambda v:(bool(v["cuts"]) and not v["issues"],v["seconds"]))
    catalog=[]
    for row in media:
        blocks=source_blocks(row)
        catalog.append({"path":row["path"],"sha256":row.get("sha256"),"duration":row["duration"],
                        "has_audio":row.get("has_audio"),"blocks":blocks,"visual_review_required":True})
    chosen=(selected or {}).get("cuts",[])
    result={"status":"source_candidates_planned" if chosen else "source_catalog_only",
            "case":project.case_info.get("case_name"),"episode":episode,"private_only":True,"publication_approved":False,
            "selected_origin":(selected or {}).get("origin"),"selected_cuts":chosen,
            "planned_source_seconds":sum(c["duration"] for c in chosen),
            "transcribed_source_seconds":sum(c["duration"] for c in chosen if c["transcript_cues"]),
            "known_audio_source_seconds":sum(c["duration"] for c in chosen if c["source_audio_available"] is True),
            "candidate_timelines":variants,"source_catalog":catalog,
            "requires_editorial_review":True,
            "limitations":["Current source hashes pin future use, not equivalence to the original archived bytes.",
                           "Transcript-free footage requires visual inspection; no invented speech or scene facts.",
                           "Original cut-sheet and script ranges are editorial candidates, not a finished episode."]}
    result["plan_sha256"]=hashlib.sha256(json.dumps(result,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return result

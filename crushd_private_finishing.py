"""Private finishing manifest: exact inputs, captions, privacy leads and derivatives.

Never certify an episode or upload a private draft. No paid services.
"""
from __future__ import annotations
import hashlib
import json
import math
import re
from pathlib import Path
from datetime import datetime,timezone
import shutil
import subprocess
from uuid import uuid4
from delivery_tools import sha256,media_info
from subtitles import parse_srt

def stable(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()

SENSITIVE={
    "email":r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    "phone_candidate":r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b",
    "ssn_candidate":r"\b\d{3}-\d{2}-\d{4}\b",
    "street_address_candidate":r"\b\d{1,6}\s+(?:[A-Za-z0-9]+\s+){1,5}(?:street|st\.?|avenue|ave\.?|road|rd\.?|drive|dr\.?|lane|ln\.?|court|ct\.?)\b",
}
def privacy_leads(cues):
    flags=[]
    for n,cue in enumerate(cues,1):
        for kind,pattern in SENSITIVE.items():
            if re.search(pattern,cue["text"],re.I):
                flags.append({"cue":n,"start":cue["start"],"end":cue["end"],"kind":kind})
    return {"caption_flags":flags,"visual_face_plate_review":"required",
            "audio_sensitive_content_review":"required","privacy_cleared":False,
            "note":"Pattern matching only; does not establish absence of sensitive information."}

def dependency_manifest(project):
    assets={a["id"]:a for a in project.assets}
    sources={s["id"]:s for s in project.sources}
    scenes={s["id"]:s for s in project.scenes}
    file_cache={}
    rows=[]
    for index,item in enumerate(project.timeline):
        aid=item.get("asset_id")
        file_record=None
        if aid:
            a=assets[aid];path=Path(a["path"])
            if not path.is_file():raise FileNotFoundError(path)
            if path not in file_cache:file_cache[path]=sha256(path)
            digest=file_cache[path]
            if a.get("sha256") and a["sha256"]!=digest:
                raise ValueError("Timeline asset changed: "+path.name)
            file_record={"asset_id":aid,"sha256":digest,"source_url":a.get("source_url","")}
        s=scenes.get(item.get("scene_id"),{})
        refs=[sources[i] for i in s.get("source_ids",[]) if i in sources]
        row={"index":index,"scene_id":item.get("scene_id"),"timeline":item,
             "file":file_record,"source_ids":[x["id"] for x in refs],
             "source_urls":[x["url"] for x in refs],"scene_sha256":stable(s),"source_metadata_sha256":stable(refs)}
        rows.append(dict(row,fingerprint=stable(row)))
    return {"rows":rows,"timeline_sha256":stable(rows),"publication_approved":False}

def affected(previous,current,changed_urls=()):
    old=previous.get("rows",[]);new=current.get("rows",[])
    changed=set(changed_urls)
    return [r["index"] for r in new if r["index"]>=len(old) or
        r["fingerprint"]!=old[r["index"]]["fingerprint"] or
        ((r.get("file") or {}).get("source_url") in changed) or bool(set(r.get("source_urls",[])) & changed)]

def private_package(project,master,validation,root):
    from delivery_metadata import build_metadata
    from diamond_editorial_integrity import template
    root=Path(root);master=Path(master)
    if project.case_info.get("private_review_only") is not True or project.case_info.get("publication_hold") is not True:
        raise ValueError("Private held project required.")
    if root.exists():raise FileExistsError(root)
    actual=sha256(master)
    if validation.get("sha256")!=actual or validation.get("status") not in {"decoded","decoded_with_review_flags"}:
        raise ValueError("Exact full-decode receipt required.")
    info=media_info(master)
    if abs(info["duration"]-project.total_duration())>1.5:raise ValueError("Duration mismatch.")
    captions=project.root/"captions.srt"
    cues=parse_srt(captions.read_text(encoding="utf-8"))
    if any(not 0<=c["start"]<c["end"]<=info["duration"]+.25 for c in cues):
        raise ValueError("Caption timing exceeds review master.")
    dependencies=dependency_manifest(project)
    root.mkdir(parents=True)
    def save(name,data):
        with (root/name).open("x",encoding="utf-8") as f:json.dump(data,f,indent=2,ensure_ascii=False)
    shutil.copyfile(captions,root/"captions.srt")
    save("dependencies.json",dependencies)
    save("privacy_review.json",privacy_leads(cues))
    save("technical_qc.json",validation)
    from crushd_retention import timeline_map
    retention=timeline_map(project)
    retention["master_sha256"]=actual
    retention["edit_identity_review_required"]=True
    save("retention_edit_map.json",retention)
    from youtube_chapters import build_chapters
    chapter_package=build_chapters(project,info["duration"],actual)
    save("youtube_chapters.json",chapter_package)
    meta=build_metadata(project,chapter_package=chapter_package)
    meta.update(reviewed=False,publication_approved=False)
    save("metadata_draft.json",meta)
    review=template()
    review.update(case_id=str(project.case_info.get("episode","")),render_sha256=actual)
    save("editorial_review_pending.json",review)
    # Derivative plans only from exact master timecodes. Existing reviewed
    # export tools remain the only way to create release-eligible derivatives.
    cuts=[]
    for item in project.timeline:
        if item.get("role")=="video" and item.get("mute_source") is False and float(item["duration"])>=15:
            cuts.append({"start":item["start"],"end":float(item["start"])+min(30,float(item["duration"])),
                         "status":"context_review_required","asset_id":item["asset_id"]})
    save("derivative_plan.json",{"short_candidates":cuts[:8],"trailer":"editorial_selection_required",
            "thumbnail":"approved_nongraphic_visual_required","podcast":"master_caption_and_editorial_review_required",
            "publication_approved":False})
    from studio_engine_bridge import package_finishing_artifacts
    studio_pkg=package_finishing_artifacts(project,root/"captions.srt",root/"studio_engine")
    receipt={"status":"private_finishing_package_ready","checked_at":datetime.now(timezone.utc).isoformat(),
             "master":str(master),"master_sha256":actual,"caption_sha256":sha256(root/"captions.srt"),
             "timeline_sha256":dependencies["timeline_sha256"],"duration_seconds":info["duration"],
             "privacy_cleared":False,"editorial_clearance":False,"publication_approved":False,
             "studio_engine":{
                 "status":studio_pkg["status"],
                 "clear_hud_locked":studio_pkg["clear_hud_locked"],
                 "styled_ass":studio_pkg["caption_qc"]["outputs"]["styled_ass"],
                 "youtube_chapters_seo":studio_pkg["youtube_chapters_seo"]["output_json"],
                 "programmatic_plan":studio_pkg["million_dollar_stack"]["programmatic_plan_path"],
                 "build_receipt":studio_pkg["build_receipt_path"],
             },
             "package":str(root)}
    save("receipt.json",receipt)
    return receipt

"""Add the exact approved opening to an existing private evidence edit, without redownloading."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import shutil
from pathlib import Path
from uuid import uuid4

def shift_evidence(timeline, opening_seconds, evidence_seconds):
    if not math.isfinite(opening_seconds) or opening_seconds<=0:
        raise ValueError("Invalid opening duration.")
    if not math.isfinite(evidence_seconds) or not 0<evidence_seconds<=120:
        raise ValueError("Preview evidence duration must be between 0 and 120 seconds.")
    result=[]
    cursor=0.0
    for item in timeline:
        start=float(item["start"]); duration=float(item["duration"])
        if start>=evidence_seconds:break
        if item.get("role")!="video" or item.get("mute_source") is not False:
            raise ValueError("Expected original-audio evidence clips.")
        if not math.isfinite(start+duration) or duration<=0 or abs(start-cursor)>.01:
            raise ValueError("Evidence sequence has a gap or overlap.")
        duration=min(duration,evidence_seconds-start)
        result.append(dict(item,start=opening_seconds+start,duration=duration))
        cursor=start+duration
    if not result:raise ValueError("No evidence in preview.")
    return result,cursor

def shift_captions(cues, opening_seconds, evidence_seconds):
    return [dict(c,start=c["start"]+opening_seconds,end=c["end"]+opening_seconds)
            for c in cues if 0<=c["start"]<c["end"]<=evidence_seconds]

def preview(path, seconds=60):
    from project_manager import Project
    from jinxd_production import (default_library_root, HOST_MEDIA_RELATIVE,
                                  approved_episode_opening, probe_video, APPROVED_EPISODE_OPENING_ID)
    from render import render_project
    from subtitles import parse_srt,format_time
    from moviepy.video.io.ffmpeg_reader import ffmpeg_parse_infos
    root=Path(path).expanduser().resolve()
    source=Project.load(str(root))
    if not all(source.case_info.get(k) is True for k in ("private_review_only","publication_hold","source_first_edit")):
        raise ValueError("Expected a private evidence edit.")
    if shutil.disk_usage(root).free<15_000_000_000:
        raise RuntimeError("15 GB disk reserve; preview deferred.")
    opening=approved_episode_opening(default_library_root()/HOST_MEDIA_RELATIVE)
    info=probe_video(opening)
    if not info["has_audio"]:raise ValueError("Approved opening has no audio stream.")
    length=min(info["duration"],float(ffmpeg_parse_infos(str(opening))["duration"]))
    timeline,used=shift_evidence(source.timeline,length,float(seconds))
    for asset_id in set(i["asset_id"] for i in timeline):
        a=source.get_asset_by_id(asset_id)
        if not a or not a.get("sha256"):raise ValueError("Evidence source lacks identity hash.")
        with Path(a["path"]).open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=a["sha256"]:
                raise ValueError("Evidence bytes changed: "+Path(a["path"]).name)
    destination=root/"cinematic_previews"/uuid4().hex[:12]
    destination.mkdir(parents=True,exist_ok=False)
    edit=Project(source.name+"_cinematic_preview",str(destination),target_duration=source.target_duration)
    edit.assets=[dict(a) for a in source.assets]
    edit.sources=[dict(s) for s in source.sources]
    edit.case_info=dict(source.case_info,private_review_only=True,publication_hold=True,
                        partial_private_review=True,captions_reviewed=False,opening_pair_id=APPROVED_EPISODE_OPENING_ID)
    a=edit.add_asset("video",str(opening),duration=info["duration"],rights_status="owned",
                     copy_to_project=False,rights_notes="Exact previously approved V5 opening.")
    edit.timeline=[{"asset_id":a["id"],"role":"production_interstitial","start":0.0,
                    "duration":length,"source_start":0.0,"mute_source":False,
                    "embedded_opening_notice":True}]+timeline
    srt=root/"captions.srt"
    cues=shift_captions(parse_srt(srt.read_text(encoding="utf-8")),length,used) if srt.is_file() else []
    if cues:
        with (destination/"captions.srt").open("w",encoding="utf-8") as f:
            for i,c in enumerate(cues,1):
                f.write(f"{i}\n{format_time(c['start'])} --> {format_time(c['end'])}\n{c['text']}\n\n")
    edit.save()
    output=destination/"CINEMATIC_PREVIEW_NOT_FOR_PUBLICATION.mp4"
    print("Rendering approved opening + original-audio evidence; draft captions.",flush=True)
    render_project(edit,str(output),width=960,height=540,fps=24)
    measured=probe_video(output)
    if not measured["has_audio"] or abs(measured["duration"]-edit.total_duration())>1:
        raise ValueError("Preview duration or audio stream validation failed.")
    receipt={"status":"private_preview_rendered","publication_approved":False,
             "opening_id":APPROVED_EPISODE_OPENING_ID,"opening_seconds":length,
             "evidence_seconds":used,"caption_cues":len(cues),"measured":measured,
             "host_bridges":"not_inserted","captions_verified":False,"output":str(output)}
    (destination/"preview_receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    print(json.dumps(receipt,indent=2),flush=True)
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("--seconds",type=float,default=60)
    a=p.parse_args()
    preview(a.project,a.seconds)

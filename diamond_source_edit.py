"""Create the editable evidence sequence before any host writing or render."""
from __future__ import annotations
import json
import math
from pathlib import Path
from urllib.parse import urlsplit

def prepare_source_edit(project, plan, media, destination):
    from project_manager import Project
    from subtitles import format_time, parse_srt
    root=Path(destination)
    if root.exists():raise FileExistsError(str(root))
    if plan.get("private_only") is not True or plan.get("publication_approved") is not False:
        raise ValueError("Expected private source plan.")
    cuts=plan.get("selected_cuts",[])
    if not cuts:return None
    catalog={str(Path(row["path"]).resolve()):row for row in media}
    # Validate the complete sequence before writing a new project.
    reserved={};validated=[]
    for cut in cuts:
        path=str(Path(cut["path"]).resolve())
        row=catalog.get(path)
        if row is None or not Path(path).is_file() or not cut.get("sha256") or cut["sha256"]!=row.get("sha256"):
            raise ValueError("Missing or changed source identity: "+Path(path).name)
        start=float(cut["source_start"]);duration=float(cut["duration"]);end=start+duration
        limit=min(float(row["duration"]),float(row.get("render_duration",row["duration"])))
        if not math.isfinite(start+duration) or start<0 or duration<=0 or end>limit+.001:
            raise ValueError("Source edit exceeds measured bounds.")
        if any(start<b-.001 and end>a+.001 for a,b in reserved.get(path,[])):
            raise ValueError("Repeated source interval in recovered edit.")
        reserved.setdefault(path,[]).append((start,end))
        validated.append((cut,row,path,start,end))
    edit=Project(project.name+"_source_edit",str(root),target_duration=project.target_duration)
    # Only carry identity, never previous delivery/clearance or stale render flags.
    edit.case_info={"case_name":project.case_info.get("case_name",""),"episode":project.case_info.get("episode",""),
                    "private_review_only":True,"publication_hold":True,"managed_newsroom":True,
                    "partial_private_review":True,"captions_reviewed":False,"source_first_edit":True,
                    "source_plan_sha256":plan.get("plan_sha256"),"editorial_review_required":True}
    if project.case_info.get("wardrobe") is not None:
        edit.case_info["wardrobe"]=project.case_info["wardrobe"]
    edit.sources=[dict(s,verified=False) for s in project.sources]
    cursor=0.;assets={};captions=[];chapters=[]
    for index,(cut,row,path,start,end) in enumerate(validated,1):
        duration=end-start
        url=row.get("url","")
        if path not in assets:
            asset=edit.add_asset("video",path,duration=row["duration"],source_url=url,rights_status="unverified",
                                 release_status="private_archive",copy_to_project=False,
                                 attribution=Path(path).name,rights_notes="Historical cut candidate; source, context and rights require review.")
            asset["sha256"]=row["sha256"]
            assets[path]=asset["id"]
        # Unmuted evidence is the default. A stream is not proof of audible speech.
        edit.timeline.append({"asset_id":assets[path],"role":"video","start":cursor,"duration":duration,
                              "source_start":start,"mute_source":False,
                              "hud":{"title":"SOURCE EXCERPT · PRIVATE REVIEW","text":urlsplit(url).hostname or "Source pending review"}})
        for cue in cut.get("transcript_cues",[]):
            left=max(start,float(cue["start"]));right=min(end,float(cue["end"]))
            if right-left>.001 and str(cue["text"]).strip():
                captions.append({"start":cursor+left-start,"end":cursor+right-start,"text":cue["text"]})
        chapters.append({"id":index,"source_path":path,"source_sha256":row["sha256"],
                         "timeline_start":cursor,"duration":duration,"source_start":start,
                         "requires_visual_review":True,"transcript_cue_count":len(cut.get("transcript_cues",[])),
                         "bridge_status":"not_written","source_audio_policy":"preserve"})
        cursor+=duration
    edit.save()
    if captions:
        ordered=sorted(captions,key=lambda c:(c["start"],c["end"]))
        srt="".join(f"{i}\n{format_time(c['start'])} --> {format_time(c['end'])}\n{c['text'].strip()}\n\n" for i,c in enumerate(ordered,1))
        parse_srt(srt)
        (root/"captions.srt").write_text(srt,encoding="utf-8")
    receipt={"status":"editable_source_sequence","private_only":True,"publication_approved":False,
             "project":str(root),"source_seconds":cursor,"chapters":chapters,
             "caption_cue_count":len(captions),"host_bridge_status":"pending",
             "signature_opening_status":"not_inserted_in_evidence_only_edit","render_status":"not_started",
             "limits":"Evidence-only edit; original audio preserved in timeline, not yet decoded or editorially reviewed."}
    (root/"source_edit_receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    return receipt

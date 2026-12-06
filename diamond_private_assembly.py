"""Private evidence-first integration. Never publish or use paid generation."""
from __future__ import annotations
import argparse, hashlib, json, math, shutil
from pathlib import Path
from datetime import datetime
from uuid import uuid4
from project_manager import Project
from jinxd_production import approved_episode_opening, probe_video, select_outro
from diamond_dialogue_polish import selected_roundtable
from diamond_signature_opening import signature_plan
from subtitles import parse_srt, format_time

TARGET_SECONDS = 1800
MIN_ROUGH_SECONDS = 1740

def local_hash(path):
    p=Path(path);s=p.stat()
    if not p.is_file() or getattr(s,"st_flags",0)&0x40000000 or (s.st_size and not getattr(s,"st_blocks",1)):
        raise ValueError("Source unavailable locally: "+p.name)
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def assemble(source, original, host, dest):
    evidence=Project.load(str(source));parent=Project.load(str(original))
    if not all(evidence.case_info.get(k) is True for k in ("source_first_edit","private_review_only","publication_hold")):
        raise ValueError("Expected private source edit.")
    if not all(parent.case_info.get(k) is True for k in ("local_only","private_review_only","publication_hold","local_first_batch")):
        raise ValueError("Expected original private workspace.")
    for k in ("episode","case_name"):
        if not evidence.case_info.get(k) or evidence.case_info[k]!=parent.case_info.get(k):raise ValueError("Case identity mismatch.")
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:raise ValueError("FFmpeg missing.")
    opening=approved_episode_opening(host)
    circle=selected_roundtable(parent)
    if circle is None:raise ValueError("Original roundtable missing.")
    signature=signature_plan(parent,opening,circle,ffmpeg)
    rows=sorted(evidence.timeline,key=lambda i:float(i["start"]))
    if not rows:raise ValueError("Empty evidence timeline.")
    cursor=0.;checked={};ranges={}
    for i in rows:
        a=evidence.get_asset_by_id(i["asset_id"])
        if not a or a["type"]!="video" or i["role"]!="video" or i.get("mute_source") is not False:raise ValueError("Unexpected source item.")
        path=a["path"]
        if path not in checked:checked[path]=(local_hash(path),probe_video(path))
        digest,info=checked[path]
        if digest!=a.get("sha256"):raise ValueError("Source hash changed.")
        t,d,s=map(float,(i["start"],i["duration"],i["source_start"]))
        if not all(map(math.isfinite,(t,d,s))) or abs(t-cursor)>.002 or d<=0 or s<0 or s+d>info["duration"]+.001:raise ValueError("Invalid source window.")
        if any(s<y-.001 and s+d>x+.001 for x,y in ranges.get(path,[])):raise ValueError("Repeated source interval.")
        ranges.setdefault(path,[]).append((s,s+d));cursor+=d
    evidence_seconds=cursor
    if dest.exists():raise FileExistsError(dest)
    review=Project(evidence.name+"_private_assembly",str(dest),target_duration=TARGET_SECONDS)
    review.case_info={**evidence.case_info,"local_only":True,"publication_hold":True,"private_review_only":True,"partial_private_review":True,"signature_split_opening":True,"captions_reviewed":False}
    review.sources=evidence.sources
    cursor=0.;cues=[]
    def host_clip(path,start,end,transcript=(),warning=False,fade=0.):
        nonlocal cursor
        info=probe_video(path);h=local_hash(path)
        if not info["has_audio"] or not 0<=start<end<=info["duration"]+.001:raise ValueError("Invalid host clip.")
        a=review.add_asset("video",str(path),duration=info["duration"],rights_status="owned",copy_to_project=False)
        a["sha256"]=h
        item={"asset_id":a["id"],"role":"production_interstitial","start":cursor,"duration":end-start,"source_start":start,"mute_source":False}
        if warning:item["embedded_opening_notice"]=True
        if fade:item["video_fade_out"]=fade
        review.timeline.append(item)
        for c in transcript:
            if start<=c["start"]<c["end"]<=end:cues.append({"start":cursor+c["start"]-start,"end":cursor+c["end"]-start,"text":c["text"]})
        cursor+=end-start
    for r in signature["segments"]:
        host_clip(r["path"],r["start"],r["end"],r["cues"],r["role"]=="warning",r.get("fade_out",0.))
    opening_end=cursor
    ids={}
    for i in rows:
        old=evidence.get_asset_by_id(i["asset_id"])
        if old["id"] not in ids:
            a=review.add_asset("video",old["path"],duration=old.get("duration"),source_url=old.get("source_url",""),rights_status="unverified",release_status="private_archive",copy_to_project=False)
            a["sha256"]=old["sha256"];ids[old["id"]]=a["id"]
        review.timeline.append({**i,"asset_id":ids[old["id"]],"start":opening_end+float(i["start"]),"mute_source":False})
    if (source/"captions.srt").is_file():
        for c in parse_srt((source/"captions.srt").read_text(encoding="utf-8")):
            if 0<=c["start"]<c["end"]<=evidence_seconds+.002:
                cues.append({"start":opening_end+c["start"],"end":opening_end+c["end"],"text":c["text"]})
    cursor+=evidence_seconds
    outro_status="pending"
    try:
        _,outro=select_outro(host,int(str(evidence.case_info["episode"]).split("-")[-1]),parent.case_info.get("outro_id"))
        if local_hash(outro) in {signature["opening_sha256"],signature["roundtable_sha256"]}:raise ValueError("Repeated intro.")
        host_clip(outro,0.,probe_video(outro)["duration"])
        outro_status="generic_outro_inserted_untranscribed"
    except (OSError,ValueError,KeyError) as exc:outro_status="review_required: "+str(exc)
    review.save()
    ordered=sorted(cues,key=lambda c:(c["start"],c["end"]))
    srt="".join(f"{n}\n{format_time(c['start'])} --> {format_time(c['end'])}\n{c['text'].strip()}\n\n" for n,c in enumerate(ordered,1))
    if srt:parse_srt(srt)
    (dest/"captions.srt").write_text(srt,encoding="utf-8")
    receipt={"status":"private_assembly_ready","project":str(dest),"opening_seconds":opening_end,"source_seconds":evidence_seconds,
        "source_cuts":len(rows),"caption_cue_count":len(ordered),"timeline_seconds":review.total_duration(),"target_seconds":TARGET_SECONDS,
        "remaining_seconds":max(0,TARGET_SECONDS-review.total_duration()),"outro_status":outro_status,"music_status":signature["music_status"],
        "publication_approved":False,"production_enabled":False,"render_status":"not_started",
        "required_editorial_sections":["case-specific Karma introduction","relevant synced host handoffs and analysis","verified victim or affected-person story","additional primary evidence or sourced record explanation","clearly labeled faceless reconstructions where documented facts support them","case outcome and current status with sources","trio recap and subscribe CTA"],
        "reconstruction_policy":"No invented words, events or victim biography; label illustrative scenes; no repeat footage or runtime padding.",
        "completion_gate":"At least approximately 29 minutes, target 30; complete editorial sections and verified captions required. Short private cuts are not completed episodes."}
    return review,receipt

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--render",action="store_true")
    args=p.parse_args()
    root=(Path.home()/"Desktop"/"JiN-Xd_Production_Library").resolve(strict=True)
    studio=root/"08_Diamond_Studio"
    cfg=json.loads((studio/"consolidation_pending.json").read_text())
    batch=studio/"consolidation_batches"/"20261206_143448_68eaa3"
    source=batch/"source_edit"
    original=Path(cfg["existing_output"])/"workspaces"/"case_batch_37a82ec24102"
    dest=studio/"private_assemblies"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    review,receipt=assemble(source,original,Path(cfg["host_media"]),dest)
    report=dest/"assembly_receipt.json"
    def save():report.write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    save()
    print(json.dumps(receipt,indent=2),flush=True)
    if args.render:
        if shutil.disk_usage(studio).free<18_000_000_000:raise ValueError("Insufficient disk reserve for private render.")
        from render import render_project
        from production_validation import validate_render
        output=dest/"PRIVATE_EVIDENCE_ASSEMBLY.mp4"
        print("Rendering private evidence assembly; not a completed episode.",flush=True)
        try:
            render_project(review,str(output),width=960,height=540,fps=24)
            receipt["validation"]=validate_render(output,review.total_duration(),notice_seconds=receipt["opening_seconds"])
            receipt.update(render_status="decoded_private_review",output=str(output))
        except Exception as exc:
            receipt.update(render_status="blocked",error=str(exc));save();raise
        save()
        print(json.dumps(receipt,indent=2),flush=True)
    print("ASSEMBLY REPORT:",report,flush=True)
if __name__=="__main__":main()

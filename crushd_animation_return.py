"""Place reviewed CrUsH-3d speaking shots in a NEW private V13 edit.

Only muted narration visuals can be replaced. Never alter source audio,
opening, closing, narration files, captions, or the original project.
"""
from __future__ import annotations
import argparse
import copy
import json
import math
from pathlib import Path
import re
import shutil
import subprocess

from crushd_animation_handoff import digest, probe

EPS = 0.001
HOSTS = {"karma", "anon", "justice"}

def interval(item):
    a = float(item["start"])
    b = a + float(item["duration"])
    if not math.isfinite(a+b) or a < 0 or b <= a:
        raise ValueError("Invalid timeline interval")
    return a, b

def overlaps(a, b, c, d):
    return min(b,d)-max(a,c) > EPS

def key(row):
    return (row["scene_id"], row["turn"], row["part"], row["speaker"],
            row["script_sha256"], row["audio_sha256"])

def verified_result(folder, project, voice):
    """Require the exact job, current audio, pinned still and visual review."""
    job = json.loads((folder/"job.json").read_text())
    result = json.loads((folder/"result.json").read_text())
    review = json.loads((folder/"visual_review.json").read_text())
    if not re.fullmatch(r"[0-9a-f]{24}", folder.name):
        raise ValueError("Invalid job directory")
    if job.get("job_id") != folder.name or result.get("job_id") != folder.name:
        raise ValueError("Job mismatch")
    if job.get("private_only") is not True or result.get("publication_approved") is not False:
        raise ValueError("Not a private animation")
    if result.get("status") != "rendered_pending_review" or result.get("mute_source_audio") is not True:
        raise ValueError("Unexpected render receipt")
    if key(job) != key(result) or key(job) != key(voice):
        raise ValueError("Stale or mismatched narration")
    selected = (project.case_info.get("wardrobe") or {}).get("selected_set") or {}
    role = voice["speaker"]
    if role not in HOSTS or selected.get("owner_approved") is not True:
        raise ValueError("Missing approved host set")
    if selected["assets"][role]["sha256"] != job["image_sha256"]:
        raise ValueError("Different character reference")
    if not math.isfinite(float(job["duration"])) or abs(float(job["duration"])-voice["duration"]) > EPS:
        raise ValueError("Audio timing mismatch")
    if result.get("video") != "animation.mp4":
        raise ValueError("Unexpected video filename")
    video = folder/"animation.mp4"
    if video.is_symlink() or digest(video) != result["video_sha256"]:
        raise ValueError("Changed animation")
    if (review.get("job_id") != folder.name or
        review.get("video_sha256") != result["video_sha256"] or
        review.get("approved_for_private_edit") is not True or
        not all(review.get(k) is True for k in ("identity","wardrobe","eyeline","lip_sync"))):
        raise ValueError("Animation visual review missing or stale")
    info = probe(video)
    streams = [s for s in info["streams"] if s["codec_type"] == "video"]
    if len(streams) != 1:
        raise ValueError("Expected one video stream")
    # MoviePy reads container duration rounded to centiseconds. Require extra
    # coverage to avoid a black final frame. Never stretch or freeze a clip.
    raw = float(info["format"]["duration"])
    video_duration = float(streams[0].get("duration",raw))
    length = min(raw,video_duration)
    if not math.isfinite(length) or length < voice["duration"] + .01 or length > voice["duration"] + .75:
        raise ValueError("Animation duration does not cover the exact narration")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(video),
                    "-map","0:v:0","-f","null","-"],check=True,timeout=120)
    return video,length,result["video_sha256"]

def replace_window(timeline, start, end, scene_id, asset_id):
    """Pure edit: refuse gaps, overlaps, transitions and unmuted source video."""
    affected = []
    for i,item in enumerate(timeline):
        if item.get("role") in {"narration","voiceover","music","audio","evidence_audio","sfx"}:
            continue
        a,b = interval(item)
        if not overlaps(a,b,start,end):
            continue
        if ((item.get("role") != "video" and not (item.get("role") == "placeholder" and item.get("animation_requested") is True)) or item.get("animation_requested") is False or item.get("scene_id") != scene_id or
            item.get("mute_source") is not True or item.get("illustration_only") or item.get("never_primary_evidence") or item.get("video_fade_out") or
            item.get("video_fade_in")):
            raise ValueError("Protected visual or original audio overlaps narration")
        affected.append((a,b,i,item))
    affected.sort()
    cursor = start
    for a,b,_,_ in affected:
        if abs(max(a,start)-cursor)>EPS:
            raise ValueError("Gap or overlap in narration visuals")
        cursor = min(b,end)
    if abs(cursor-end)>EPS:
        raise ValueError("Incomplete narration visual coverage")
    remove = {i for _,_,i,_ in affected}
    out = [dict(item) for i,item in enumerate(timeline) if i not in remove]
    for a,b,_,item in affected:
        if a < start-EPS:
            out.append(dict(item,duration=start-a))
        if b > end+EPS:
            out.append(dict(item,start=end,duration=b-end,
                            source_start=float(item.get("source_start",0))+end-a))
    out.append({"asset_id":asset_id,"role":"video","scene_id":scene_id,
                "start":start,"duration":end-start,"source_start":0,
                "mute_source":True,"crush3d_host_shot":True})
    return sorted(out,key=lambda item:float(item["start"]))

def assemble(source, shared_root, destination):
    from project_manager import Project
    source,shared_root,destination = map(lambda p:Path(p).expanduser().resolve(),
                                        (source,shared_root,destination))
    if destination.exists():
        raise FileExistsError("Destination must be new")
    original = Project.load(str(source))
    if original.case_info.get("private_review_only") is not True or original.case_info.get("publication_hold") is not True:
        raise ValueError("Only private review projects are accepted")
    if not (source/"captions.srt").is_file():
        raise ValueError("Original captions must exist")
    queue = shared_root/"Director_Queue"
    if not queue.is_dir():
        raise FileNotFoundError("Shared animation queue not found")
    pending = {}
    for path in sorted(queue.glob("*/job.json")):
        if not (path.parent/"visual_review.json").is_file():
            continue
        try:
            job = json.loads(path.read_text())
            pending.setdefault(key(job),[]).append(path.parent)
        except (ValueError,KeyError,TypeError):
            continue
    timeline = copy.deepcopy(original.timeline)
    assets = copy.deepcopy(original.assets)
    report = {"placed":[],"skipped":[],"private_only":True,"publication_approved":False}
    for item in original.timeline:
        if item.get("role") not in {"narration","voiceover"} or item.get("speaker_role") not in HOSTS:
            continue
        label = {k:item.get(k) for k in ("scene_id","turn_number","part_number","speaker_role")}
        try:
            asset = original.get_asset_by_id(item["asset_id"])
            if not asset or asset.get("type")!="audio" or asset.get("speaker_role")!=item["speaker_role"]:
                raise ValueError("Wrong voice asset")
            a,b = interval(item)
            if float(item.get("source_start",0)) != 0:
                raise ValueError("Only exact untrimmed voice parts supported")
            voice = {"scene_id":item["scene_id"],"turn":item["turn_number"],"part":item["part_number"],
                     "speaker":item["speaker_role"],"script_sha256":item["script_sha256"],
                     "audio_sha256":digest(asset["path"]),"duration":b-a}
            candidates = pending.get(key(voice),[])
            if not candidates:
                continue
            if len(candidates)!=1:
                raise ValueError("Ambiguous approved animation")
            clip,length,sha = verified_result(candidates[0],original,voice)
            asset_id = "crush3d_" + candidates[0].name
            if any(x["id"]==asset_id for x in assets):
                raise ValueError("Duplicate animation asset ID")
            new_timeline = replace_window(timeline,a,b,item["scene_id"],asset_id)
            assets.append({"id":asset_id,"type":"video","path":str(clip),"duration":length,
                           "sha256":sha,"rights_status":"unverified","release_status":"private_archive",
                           "redaction_status":"not_reviewed","sensitivity_level":"general",
                           "managed_copy":False,"local_copy_deleted":False,
                           "rights_notes":"AI host performance, private visual review only."})
            timeline = new_timeline
            report["placed"].append(dict(label,job_id=candidates[0].name,start=a,end=b))
        except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as exc:
            report["skipped"].append(dict(label,reason=str(exc)[:300]))
    if not report["placed"]:
        return dict(report,status="no_reviewed_shots_placed")
    edited = Project(original.name+"_crush3d",str(destination),assets=assets,timeline=timeline,
                     script=original.script,case_info=copy.deepcopy(original.case_info),
                     sources=copy.deepcopy(original.sources),scenes=copy.deepcopy(original.scenes),
                     target_duration=original.target_duration,
                     production_audio_timeline=copy.deepcopy(original.production_audio_timeline))
    edited.case_info.update(private_review_only=True,publication_hold=True,
                            publication_approved=False,finalized=False,captions_reviewed=False,
                            drive_archive_status="stale",private_cloud_archive_confirmed=False)
    for k in ("latest_private_review","latest_build_report"):
        edited.case_info.pop(k,None)
    if abs(edited.total_duration()-original.total_duration())>EPS:
        raise ValueError("Timeline length changed")
    # Preserve caption timecodes and pin returned clips locally, independent of sync.
    for asset in edited.assets:
        if asset["id"].startswith("crush3d_") and asset.get("sha256"):
            target = edited.root/"assets"/(asset["id"]+".mp4")
            shutil.copyfile(asset["path"],target)
            if digest(target)!=asset["sha256"]:
                raise ValueError("Animation changed during copy")
            asset.update(path=str(target),managed_copy=True)
    shutil.copyfile(source/"captions.srt",edited.root/"captions.srt")
    edited.save()
    report.update(status="private_animation_edit_saved",project=str(edited.root))
    (edited.root/"animation_import_receipt.json").write_text(json.dumps(report,indent=2))
    return report

def approve(folder):
    """Explicit private visual sign-off after watching the actual shot."""
    folder=Path(folder).expanduser().resolve()
    job=json.loads((folder/"job.json").read_text())
    result=json.loads((folder/"result.json").read_text())
    if job.get("job_id")!=folder.name or result.get("job_id")!=folder.name or key(job)!=key(result):
        raise ValueError("Job or receipt mismatch")
    if result.get("video")!="animation.mp4" or result.get("status")!="rendered_pending_review":
        raise ValueError("Not a completed private shot")
    video=folder/"animation.mp4"
    if video.is_symlink() or digest(video)!=result["video_sha256"]:
        raise ValueError("Changed animation")
    review={"job_id":folder.name,"video_sha256":result["video_sha256"],
            "approved_for_private_edit":True,"identity":True,"wardrobe":True,
            "eyeline":True,"lip_sync":True,"publication_approved":False}
    with (folder/"visual_review.json").open("x") as f:
        json.dump(review,f,indent=2)
    return review

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("assemble")
    q.add_argument("source",type=Path)
    q.add_argument("shared_root",type=Path)
    q.add_argument("destination",type=Path)
    q=sub.add_parser("approve")
    q.add_argument("folder",type=Path)
    q.add_argument("--watched-and-verified",action="store_true",required=True)
    args=p.parse_args()
    result=approve(args.folder) if args.command=="approve" else assemble(args.source,args.shared_root,args.destination)
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()

"""Private reusable signature-opening edit plan from the exact inspected originals."""
from __future__ import annotations
import json
from pathlib import Path
import subprocess
import numpy as np
from legacy_production_bridge import file_hash
from jinxd_production import probe_video
from moviepy.video.io.ffmpeg_reader import ffmpeg_parse_infos

def find_warning_boundary(frames, sample_start=13.0, fps=10):
    # The owner identifies the final part of the approved clip as the warning.
    # Find the contiguous static-card run containing the 20-second reference.
    # Do not guess if it is animated or cannot be distinguished.
    idx=round((20.0-sample_start)*fps)
    if idx>=len(frames):raise ValueError("Missing original warning reference frame.")
    ref=frames[idx].astype(np.float32)
    if ref.mean()>75 or (ref>150).mean()<.002:
        raise ValueError("Final advisory reference is not a recognizable dark text card.")
    delta=np.abs(frames.astype(np.float32)-ref).mean(axis=(1,2,3))
    first=idx
    while first>0 and delta[first-1]<2.2:first-=1
    end=idx
    while end+1<len(delta) and delta[end+1]<2.2:end+=1
    boundary=sample_start+first/fps
    if not 15.43<=boundary<=18.0 or end-first<20:
        raise ValueError("Cannot establish a stable original warning boundary after Justice's line.")
    return boundary

def signature_plan(project, opening, roundtable, ffmpeg):
    inspections=sorted((project.root/"opening_inspections").glob("*/opening_inspection.json"),reverse=True)
    selected=None
    for path in inspections:
        obj=json.loads(path.read_text())
        rows={r["role"]:r for r in obj.get("source_clips",[])}
        if rows.get("approved_opening",{}).get("path")==str(opening) and rows.get("roundtable",{}).get("path")==str(roundtable):
            selected=rows;break
    if not selected:raise ValueError("Exact local opening inspection required before reordering.")
    original=selected["approved_opening"];circle=selected["roundtable"]
    if not original.get("transcript") or not circle.get("transcript"):
        raise ValueError("Opening inspection is missing measured speech cues.")
    cue=circle["transcript"][-1]
    if "bring the law" not in cue["text"].lower():
        raise ValueError("Justice's closing words are not identified in the inspected roundtable.")
    speech_end=float(cue["end"])
    cuts=[float(t) for t in circle.get("scene_changes_seconds",[]) if speech_end<=float(t)<=speech_end+.3]
    if not cuts:raise ValueError("No measured scene cut after Justice's last line.")
    circle_end=min(cuts)
    result=subprocess.run([ffmpeg,"-v","error","-nostdin","-ss","13","-i",str(opening),"-t","8.5","-an","-vf","fps=10,scale=320:180","-pix_fmt","rgb24","-f","rawvideo","-"],capture_output=True,check=True,timeout=90)
    frames=np.frombuffer(result.stdout,dtype=np.uint8).reshape(-1,180,320,3)
    warning_start=find_warning_boundary(frames)
    original_end=min(probe_video(opening)["duration"],float(ffmpeg_parse_infos(str(opening))["duration"]))
    circle_end=min(circle_end,float(ffmpeg_parse_infos(str(roundtable))["duration"]))
    if circle_end<speech_end or warning_start<=0 or original_end-warning_start<3:
        raise ValueError("Opening boundaries cannot preserve the final speech and warning.")
    return {"opening_sha256":file_hash(opening),"roundtable_sha256":file_hash(roundtable),"warning_start":warning_start,"roundtable_end":circle_end,
            "segments":[{"path":str(opening),"start":0.0,"end":warning_start,"cues":original["transcript"],"role":"host_introductions"},
                        {"path":str(roundtable),"start":0.0,"end":circle_end,"cues":circle["transcript"],"role":"roundtable","fade_out":.10},
                        {"path":str(opening),"start":warning_start,"end":original_end,"cues":[],"role":"warning"}],
            "music_status":"Original mixed audio retained; matching clean music stem not established.","editorial_review_required":True}

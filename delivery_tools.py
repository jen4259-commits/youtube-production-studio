"""Verify rendered media and export reviewed vertical teasers locally, never upload."""
from __future__ import annotations
import argparse
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
from zoneinfo import ZoneInfo
from project_manager import Project
from production_fulfillment import inspect_project

def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""): h.update(block)
    return h.hexdigest()

def snapshot(project):
    assets = []
    for a in project.assets:
        if not any(i.get("asset_id") == a["id"] for i in project.timeline): continue
        path = Path(a["path"])
        info = path.stat()
        assets.append({"asset": a, "size":info.st_size,"mtime_ns":info.st_mtime_ns})
    captions = project.root / "captions.srt"
    data = {"scenes":project.scenes,"sources":project.sources,"timeline":project.timeline,
            "assets":assets,"captions":sha256(captions) if captions.is_file() else None}
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def media_info(path):
    executable = shutil.which("ffprobe")
    if not executable: raise ValueError("ffprobe is required.")
    result = subprocess.run([executable,"-v","error","-show_entries","format=duration:stream=codec_type,width,height",
                             "-of","json",str(path)],check=True,capture_output=True,text=True,timeout=30)
    data = json.loads(result.stdout)
    duration = float(data.get("format",{}).get("duration",0))
    streams = data.get("streams",[])
    if not math.isfinite(duration) or duration <= 0 or not {"audio","video"} <= {s.get("codec_type") for s in streams}:
        raise ValueError("Rendered media must contain both audio and video and a valid duration.")
    return {"duration":duration,"streams":streams}

def receipt_path(project): return project.root / "output" / "render_receipt.json"

def write_receipt(project, video):
    info = media_info(video)
    if abs(info["duration"]-project.total_duration()) > 1.5:
        raise ValueError("Rendered duration differs from timeline.")
    record = {"project_snapshot":snapshot(project),"video_sha256":sha256(video),"media":info}
    path = receipt_path(project)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(record,indent=2))
    temp.replace(path)
    return record

def verify_receipt(project, video):
    receipt = json.loads(receipt_path(project).read_text())
    if receipt["project_snapshot"] != snapshot(project) or receipt["video_sha256"] != sha256(video):
        raise ValueError("Final video is stale; render and review the current project.")
    return media_info(video)

def export_teaser(project, schedule, start, end, now=None):
    """Use an explicitly approved excerpt from tomorrow's verified full master."""
    now = now or datetime.now(ZoneInfo("America/Chicago"))
    release = datetime.fromisoformat(schedule["release_at"])
    if release.tzinfo is None or release.astimezone(now.tzinfo).date() != now.date()+timedelta(days=1):
        raise ValueError("Supply a confirmed next-day release time with timezone.")
    if schedule.get("confirmed") is not True or schedule.get("excerpt_reviewed") is not True or schedule.get("project_name") != project.name:
        raise ValueError("The episode and exact excerpt need producer confirmation.")
    if not project.case_info.get("captions_reviewed"): raise ValueError("Review captions before teaser export.")
    blockers = inspect_project(project)["release_blockers"] + project.public_release_blockers()
    if blockers: raise ValueError("; ".join(blockers))
    source = project.root/"output"/"final_video.mp4"
    info = verify_receipt(project,source)
    start,end = float(start),float(end)
    if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end <= info["duration"] and 15 <= end-start <= 60):
        raise ValueError("Select a reviewed 15–60 second excerpt within the final master.")
    if schedule.get("start") != start or schedule.get("end") != end:
        raise ValueError("Excerpt does not match confirmed schedule.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg: raise ValueError("ffmpeg is required.")
    out = project.root/"output"/"shorts"
    out.mkdir(exist_ok=True)
    destination = out/f"preview_{release:%Y%m%d}_{round(start*1000)}_{round(end*1000)}.mp4"
    if destination.exists(): raise FileExistsError(destination)
    # Preserve all evidence and burned-in captions; never crop a landscape source.
    temp = destination.with_suffix(".pending.mp4")
    try:
        subprocess.run([ffmpeg,"-nostdin","-v","error","-n","-ss",str(start),"-i",str(source),"-t",str(end-start),
                        "-vf","scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x0b0e16,setsar=1",
                        "-c:v","libx264","-preset","fast","-crf","18","-c:a","aac","-b:a","192k",
                        "-movflags","+faststart",str(temp)],check=True)
        media_info(temp)
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)
    destination.with_suffix(".json").write_text(json.dumps({"status":"exported_local_review_required","release_at":release.isoformat(),
         "source_sha256":sha256(source),"start":start,"end":end},indent=2))
    return destination

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("schedule")
    a = p.parse_args()
    schedule = json.loads(Path(a.schedule).read_text())
    project = Project.load(a.project)
    print(export_teaser(project,schedule,schedule["start"],schedule["end"]))

if __name__ == "__main__": main()

"""Render private vertical clips from source-bound candidate plans without cropping evidence."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from delivery_tools import media_info, sha256
from subtitles import validate_srt

def export_candidate(directory, candidate):
    if candidate.get("status") != "candidate_private":
        raise ValueError("Only private source-bound candidates are accepted.")
    source = Path(candidate["source_path"]).resolve()
    digest = sha256(source)
    if digest != candidate["source_sha256"]:
        raise ValueError("Source footage changed since planning.")
    start, end = candidate["start_ms"], candidate["end_ms"]
    if type(start) is not int or type(end) is not int:
        raise ValueError("Expected integer millisecond offsets.")
    info = media_info(source)
    if not 0 <= start < end <= round(info["duration"]*1000) or not 15000 <= end-start <= 60000:
        raise ValueError("Candidate is outside source or clip duration bounds.")
    captions = candidate["captions_srt"]
    validate_srt(captions)
    ident = hashlib.sha256(json.dumps(candidate,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    root = Path(directory)
    root.mkdir(parents=True,exist_ok=True)
    dest = root / ident
    duration = (end-start)/1000
    def verify(path):
        record = json.loads((path/"receipt.json").read_text(encoding="utf-8"))
        video = path/"clip.mp4"
        if (record["candidate_sha256"] != ident or record["video_sha256"] != sha256(video)
                or (path/"clip.srt").read_text(encoding="utf-8") != captions):
            raise ValueError("Existing clip package failed checksum verification.")
        actual = media_info(video)
        if abs(actual["duration"]-duration)>1.0 or not any(
            s.get("codec_type")=="video" and s.get("width")==1080 and s.get("height")==1920
            for s in actual["streams"]):
            raise ValueError("Clip duration or dimensions did not match.")
    if dest.exists():
        verify(dest)
        return dest
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:
        raise ValueError("ffmpeg is required.")
    with tempfile.TemporaryDirectory(prefix=".short-",dir=root) as tmp:
        package=Path(tmp)/"package"
        package.mkdir()
        (package/"clip.srt").write_text(captions,encoding="utf-8")
        # Landscape evidence remains entirely visible. Captions fit in the lower portrait area.
        filters=("scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                 "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x0b0e16,setsar=1,"
                 "subtitles=clip.srt:force_style='FontSize=18,Alignment=2,Outline=2,MarginV=32'")
        subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-n","-ss",str(start/1000),
            "-i",str(source),"-t",str(duration),"-map","0:v:0","-map","0:a:0",
            "-vf",filters,"-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p",
            "-c:a","aac","-b:a","192k","-movflags","+faststart","clip.mp4"],
            cwd=package,check=True,timeout=600)
        video=package/"clip.mp4"
        subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],
                       check=True,timeout=300)
        if sha256(source)!=digest:
            raise ValueError("Source changed during export.")
        (package/"receipt.json").write_text(json.dumps({
            "candidate_sha256":ident,"source_sha256":digest,"video_sha256":sha256(video),
            "status":"private_export_review_required","publication_approved":False,
            "platforms":{p:{"status":"not_uploaded","remote_id":None} for p in candidate["platforms"]},
        },indent=2),encoding="utf-8")
        (package/"candidate.json").write_text(json.dumps(candidate,ensure_ascii=False,indent=2),encoding="utf-8")
        verify(package)
        if dest.exists():
            raise FileExistsError(dest)
        os.rename(package,dest)
    return dest

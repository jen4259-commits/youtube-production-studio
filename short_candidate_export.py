"""Render private vertical clips from source-bound candidate plans without cropping evidence."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from delivery_tools import media_info, sha256
from subtitles import validate_srt, parse_srt

def caption_track(package, captions, duration, fps=24):
    """Create timed transparent PNGs; no libass or drawtext dependency."""
    import math
    from PIL import Image, ImageDraw, ImageFont
    cues = parse_srt(captions)
    total = math.ceil(duration * fps)
    windows = []
    for cue in cues:
        a = max(0, math.ceil(cue["start"] * fps))
        b = min(total, math.ceil(cue["end"] * fps))
        if b > a:
            windows.append((a, b, cue["text"]))
    boundaries = sorted({0, total, *(a for a,b,t in windows), *(b for a,b,t in windows)})
    listing = ["ffconcat version 1.0"]
    width, height = 1000, 420
    for i, (a,b) in enumerate(zip(boundaries,boundaries[1:])):
        words = " ".join(t for lo,hi,t in windows if lo <= a < hi).split()
        im = Image.new("RGBA", (width,height))
        draw = ImageDraw.Draw(im)
        for size in range(48, 15, -2):
            font = None
            for name in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "DejaVuSans-Bold.ttf"):
                try:
                    font = ImageFont.truetype(name,size)
                    break
                except OSError:
                    pass
            if font is None:
                font = ImageFont.load_default(size=size)
            lines = []
            line = ""
            for word in words:
                trial = (line + " " + word).strip()
                if line and draw.textlength(trial,font=font) > width-40:
                    lines.append(line)
                    line = word
                else:
                    line = trial
            if line:
                lines.append(line)
            if len(lines)*(size+10) <= height-65 and all(draw.textlength(t,font=font)<=width-40 for t in lines):
                break
        else:
            raise ValueError("Caption exceeds safe portrait layout; review source text.")
        y = 20
        for line in lines:
            draw.text((width/2,y),line,font=font,anchor="mt",fill="white",stroke_width=3,stroke_fill="black")
            y += size+10
        draw.text((width/2,height-35),"JiN-Xd | PRIVATE REVIEW",font=font,anchor="mb",fill="white",stroke_width=2,stroke_fill="black")
        name = f"caption_{i:04d}.png"
        im.save(package/name)
        listing.extend([f"file '{name}'",f"option framerate {fps}",f"duration {(b-a)/fps:.9f}"])
    listing.extend([f"file '{name}'",f"option framerate {fps}"])
    (package/"caption_track.ffconcat").write_text("\n".join(listing)+"\n",encoding="utf-8")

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
        caption_track(package, captions, duration)
        # Fit all evidence; leave a dedicated lower area for captions.
        filters=("[0:v]scale=1080:1400:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                 "pad=1080:1920:(ow-iw)/2:(1400-ih)/2:color=0x0b0e16,setsar=1,fps=24[base];"
                 "[base][1:v]overlay=(W-w)/2:1400:repeatlast=1,format=yuv420p[v]")
        encoders=subprocess.run([ffmpeg,"-hide_banner","-encoders"],capture_output=True,text=True,check=True,timeout=30).stdout
        encoder=["-c:v","libx264","-preset","fast","-crf","20"] if "libx264" in encoders else ["-c:v","h264_videotoolbox","-b:v","6M"]
        subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-n","-ss",str(start/1000),
            "-i",str(source),"-f","concat","-safe","0","-i","caption_track.ffconcat",
            "-t",str(duration),"-filter_complex_threads","1","-filter_complex",filters,
            "-map","[v]","-map","0:a:0",*encoder,"-pix_fmt","yuv420p",
            "-c:a","aac","-b:a","192k","-movflags","+faststart","clip.mp4"],
            cwd=package,check=True,timeout=600)
        for scratch in package.glob("caption_*.png"):
            scratch.unlink()
        (package/"caption_track.ffconcat").unlink()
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

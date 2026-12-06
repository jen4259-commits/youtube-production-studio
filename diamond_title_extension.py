"""Join the local Flow extension to the exact previous signature opening."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from datetime import datetime
from uuid import uuid4

def digest(p):
    s=p.stat()
    if not p.is_file() or getattr(s,"st_flags",0)&0x40000000 or (s.st_size and not getattr(s,"st_blocks",1)):
        raise ValueError("Local media unavailable: "+str(p))
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def probe(p,ffprobe):
    data=json.loads(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration:stream=codec_type","-of","json",str(p)],text=True))
    if not {"audio","video"}<={s["codec_type"] for s in data["streams"]}:raise ValueError("Expected synced audio and video: "+p.name)
    d=float(data["format"]["duration"])
    if not math.isfinite(d) or d<=0:raise ValueError("Invalid duration")
    return d

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extension",type=Path)
    a=parser.parse_args()
    home=Path.home()
    studio=home/"Desktop"/"JiN-Xd_Production_Library"/"08_Diamond_Studio"
    base=studio/"private_assemblies"/"20261206_144228_38c59c"
    data=json.loads((base/"project.json").read_text())
    if data["case_info"].get("publication_hold") is not True:raise ValueError("Expected private project")
    rows=sorted(data["timeline"],key=lambda r:r["start"])
    assets={r["id"]:r for r in data["assets"]}
    opening=rows[:3]
    if len(opening)!=3 or not opening[2].get("embedded_opening_notice") or any(r["role"]!="production_interstitial" for r in opening):raise ValueError("Unexpected approved opening sequence")
    clips=[]
    for r in opening:
        asset=assets[r["asset_id"]]
        p=Path(asset["path"])
        h=digest(p)
        if h!=asset.get("sha256"):raise ValueError("Original opening source changed")
        clips.append((p,float(r["source_start"]),float(r["duration"]),h))
    if clips[0][0]!=clips[2][0] or clips[0][3]!="ff99b29d6b7600bd4e8953f46866a5fe3f9d628dfcf87f756f8f6e9cbd7a5ed2":raise ValueError("Original V5 opening mismatch")
    if a.extension:
        extension=a.extension.expanduser().resolve(strict=True)
    else:
        matches=[p for p in (home/"Downloads").iterdir() if p.is_file() and p.suffix.casefold() in {".mp4",".mov",".m4v",".webm"} and re.fullmatch(r"2ndhalf(?:\d+)?",re.sub(r"[^a-z0-9]","",p.stem.casefold()))]
        if len(matches)!=1:raise ValueError("Expected exactly one Downloads clip named 2ndhalf. Matches: "+", ".join(p.name for p in matches))
        extension=matches[0].resolve()
    ffmpeg=shutil.which("ffmpeg");ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:raise ValueError("FFmpeg and ffprobe required")
    h=digest(extension);duration=probe(extension,ffprobe)
    if not 1<=duration<=45:raise ValueError("Unexpected extension duration; inspect the clip.")
    out=studio/"opening_reviews"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    if shutil.disk_usage(studio).free<16_000_000_000:raise ValueError("Insufficient disk reserve")
    out.mkdir(parents=True)
    saved=out/("2ndhalf_original"+extension.suffix.lower())
    shutil.copy2(extension,saved)
    if digest(saved)!=h:raise ValueError("Extension copy verification failed")
    sequence=[clips[0],clips[1],(saved,0.,duration,h),clips[2]]
    command=[ffmpeg,"-nostdin","-v","error","-n"]
    filters=[];labels=[]
    fade=min(.40,duration/4)
    for i,(p,start,length,sha) in enumerate(sequence):
        measured=probe(p,ffprobe)
        if start<0 or length<=0 or start+length>measured+.05:raise ValueError("Source window out of bounds")
        command += ["-ss",str(start),"-t",str(length),"-i",str(p)]
        vf="scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p,setpts=PTS-STARTPTS"
        if i==2:vf+=f",fade=t=out:st={length-fade:.6f}:d={fade:.6f}"
        filters.append(f"[{i}:v]{vf}[v{i}]")
        filters.append(f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=duration={length:.6f},asetpts=PTS-STARTPTS[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    filters.append("".join(labels)+"concat=n=4:v=1:a=1[v][a]")
    video=out/"THE_OTHER_SIDE_OPENING_REVIEW.mp4"
    command += ["-filter_complex",";".join(filters),"-map","[v]","-map","[a]","-c:v","libx264","-preset","fast","-crf","18","-c:a","aac","-b:a","192k","-movflags","+faststart",str(video)]
    print("Joining original host introductions, circle, Flow title, soft fade and original warning.",flush=True)
    subprocess.run(command,check=True)
    expected=sum(s[2] for s in sequence)
    actual=probe(video,ffprobe)
    if abs(expected-actual)>.3:raise ValueError("Opening duration mismatch")
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    receipt={"status":"private_opening_preview","output":str(video),"duration_seconds":actual,"sha256":digest(video),"title_extension":str(saved),"title_extension_sha256":h,"fade_seconds":fade,"segments":[{"path":str(p),"start":s,"duration":d,"sha256":h} for p,s,d,h in sequence],"publication_approved":False,"active_opening_changed":False,"review_required":["visual continuity at circle join","natural title delivery","music continuity","title legibility","fade into original warning"]}
    (out/"opening_receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    print(json.dumps(receipt,indent=2),flush=True)
    subprocess.run(["open",str(video)],check=True)
if __name__=="__main__":main()

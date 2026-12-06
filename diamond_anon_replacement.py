"""Private continuity audition using the new local Anonymous shot.

Keep the original circle frames; add a short hold with the original audio tail.
Keep original warning and title. No paid services or active opening changes.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import wave
from datetime import datetime
from uuid import uuid4
import numpy as np

RATE=48000
FPS=30

def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def read(p):return json.loads(p.read_text(encoding="utf-8"))

def pcm(p,ffmpeg):
    return np.frombuffer(subprocess.check_output([ffmpeg,"-nostdin","-v","error","-i",str(p),"-vn","-ar",str(RATE),"-ac","2","-f","f32le","-"],timeout=90),dtype="<f4").reshape(-1,2).copy()

def info(p,ffprobe):
    data=json.loads(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration:stream=codec_type","-of","json",str(p)],text=True))
    if not {"audio","video"}<={s["codec_type"] for s in data["streams"]}:raise ValueError("Expected audio and video: "+p.name)
    d=float(data["format"]["duration"])
    if not math.isfinite(d) or d<=0:raise ValueError("Invalid duration")
    return d

def find_anon(home,explicit):
    if explicit:return explicit.expanduser().resolve(strict=True)
    downloads=home/"Downloads"
    files=[p for p in downloads.iterdir() if p.is_file() and p.suffix.lower() in {".mp4",".mov",".m4v",".webm"}]
    key=lambda p:re.sub(r"[^a-z0-9]","",p.stem.lower())
    exact=[p for p in files if re.fullmatch(r"(?:anon|anonymous)dialoguereview(?:\d+)?",key(p))]
    broad=[p for p in files if re.search(r"anon(?:ymous)?.*(?:dialogue|intro|review)|(?:dialogue|intro|review).*anon",p.stem,re.I)]
    candidates=exact or broad
    if len(candidates)==1:return candidates[0].resolve()
    print("Choose the new Anonymous clip in Downloads. Candidates: "+", ".join(p.name for p in candidates[:20]),flush=True)
    value=subprocess.check_output(["osascript","-e",'POSIX path of (choose file with prompt "Choose the new Anonymous introduction video" default location (path to downloads folder))'],text=True).strip()
    return Path(value).resolve(strict=True)

def fit(x,n):
    return np.pad(x[:n],((0,max(0,n-len(x))),(0,0)))

def samples(seconds):return round(seconds*RATE)
def frames(seconds):return round(seconds*FPS)
def audio_window(x,start,end):
    return fit(x[samples(start):samples(end)],samples(end-start))

def edge(x,seconds=.008):
    k=min(samples(seconds),len(x)//2)
    if k:
        x=x.copy()
        ramp=np.linspace(0,1,k,dtype=np.float32)[:,None]
        x[:k]*=ramp;x[-k:]*=ramp[::-1]
    return x

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--anon",type=Path)
    p.add_argument("--law-tail",type=float,default=.30)
    a=p.parse_args()
    if not .10<=a.law_tail<=.55:raise ValueError("Choose a short original audio tail.")
    home=Path.home();studio=home/"Desktop"/"JiN-Xd_Production_Library"/"08_Diamond_Studio"
    receipts=sorted((studio/"opening_reviews").glob("*/opening_receipt.json"))
    if not receipts:raise ValueError("No existing opening preview receipt.")
    receipt_path=receipts[-1];r=read(receipt_path);base=Path(r["output"]).resolve(strict=True)
    if base.parent!=receipt_path.parent.resolve() or r.get("publication_approved") is not False or digest(base)!=r["sha256"]:raise ValueError("Opening receipt mismatch.")
    seg=r["segments"]
    if len(seg)!=4:raise ValueError("Expected four original opening segments.")
    v5=Path(seg[0]["path"]);circle=Path(seg[1]["path"])
    if digest(v5)!=seg[0]["sha256"] or digest(circle)!=seg[1]["sha256"]:raise ValueError("Original host media changed.")
    if seg[0]["sha256"]!="ff99b29d6b7600bd4e8953f46866a5fe3f9d628dfcf87f756f8f6e9cbd7a5ed2":raise ValueError("Not the approved V5.")
    ffmpeg=shutil.which("ffmpeg");ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:raise ValueError("FFmpeg required.")
    anon=find_anon(home,a.anon)
    if anon.suffix.lower() not in {".mp4",".mov",".m4v",".webm"}:raise ValueError("Select a video.")
    anon_duration=info(anon,ffprobe)
    if not 2.5<=anon_duration<=18:raise ValueError("Unexpected individual introduction length.")
    if shutil.disk_usage(studio).free<16_000_000_000:raise ValueError("Insufficient disk reserve.")
    # Use the exact inspected shot cuts and speech cues for the hash-pinned V5.
    # The original Justice speech cue begins before the visual cut. Preserve it
    # with a short J-cut over the new Anonymous shot rather than offset lip sync.
    karma_cut=frames(5.653971)/FPS
    justice_cut=math.ceil(11.453971*FPS)/FPS
    karma_audio_end=4.78
    justice_audio_start=10.67
    opening_end=frames(float(seg[0]["duration"]))/FPS
    circle_end=frames(float(seg[0]["duration"])+float(seg[1]["duration"]))/FPS
    if not 15.43<=opening_end<=18 or not 22<=circle_end<=25:raise ValueError("Unexpected inspected opening boundaries.")
    title_end=frames(sum(float(s["duration"]) for s in seg[:3]))/FPS
    original_circle_duration=float(seg[1]["duration"])
    tail=min(a.law_tail,info(circle,ffprobe)-float(seg[1]["start"])-original_circle_duration-.03)
    tail=math.floor(tail*FPS)/FPS
    if tail<.10:raise ValueError("No extra original circle audio available.")
    pre=frames(justice_cut-justice_audio_start)/FPS
    anon_seconds=math.floor(anon_duration*FPS)/FPS
    out=studio/"opening_continuity_reviews"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    out.mkdir(parents=True)
    saved=out/("ANON_REPLACEMENT_ORIGINAL"+anon.suffix.lower())
    shutil.copy2(anon,saved)
    if digest(saved)!=digest(anon):raise ValueError("Copy verification failed.")
    # Prefer the most recent audio audition for the title if it belongs to this
    # exact opening. Never substitute a different opening or its soundtrack.
    audio_source=base
    for candidate in sorted((studio/"opening_music_reviews").glob("*/music_receipt.json"),reverse=True):
        rr=read(candidate)
        if rr.get("source_opening_sha256")==r["sha256"]:
            pp=Path(rr["output"]).resolve(strict=True)
            if pp.parent==candidate.parent.resolve() and digest(pp)==rr["sha256"]:
                audio_source=pp;break
    original=pcm(base,ffmpeg)
    title_audio=pcm(audio_source,ffmpeg)
    raw_circle=pcm(circle,ffmpeg)
    voice=pcm(saved,ffmpeg)
    bed_path=base.parent/"CONTINUITY_BED_PREVIEW.wav"
    bed=pcm(bed_path,ffmpeg) if bed_path.is_file() else np.zeros((0,2),dtype=np.float32)
    def music_window(start,length):
        if not len(bed):return np.zeros((samples(length),2),dtype=np.float32)
        n=samples(length);ix=(np.arange(n)+samples(start))%len(bed)
        return bed[ix]*.20
    # Preserve the original Karma voice; replace only the old Anon voice.
    first=audio_window(original,0,karma_cut)
    left=samples(karma_audio_end)
    first[left:]=music_window(karma_audio_end,karma_cut-karma_audio_end)[:len(first)-left]
    k=min(samples(.06),len(first)-left)
    if k:
        ramp=np.linspace(0,1,k)[:,None]
        first[left:left+k]=original[left:left+k]*(1-ramp)+first[left:left+k]*ramp
    anon_audio=fit(voice,samples(anon_seconds))
    anon_audio=edge(anon_audio)+music_window(karma_cut,anon_seconds)
    peak=float(np.max(np.abs(anon_audio)))
    if peak>.96:anon_audio*=.96/peak
    # The old Justice audio starts before the shot cut; keep the entire cue.
    j_start=justice_cut-pre
    justice=audio_window(original,j_start,opening_end)
    circle_audio=audio_window(original,opening_end,circle_end)
    # Retain the original circle frames and original speech tail; keep the last
    # picture briefly rather than showing the unwanted next shot.
    extra=audio_window(raw_circle,float(seg[1]["start"])+original_circle_duration,float(seg[1]["start"])+original_circle_duration+tail)
    extra+=music_window(circle_end,tail)
    title_warning=title_audio[samples(circle_end):]
    parts=[first,anon_audio,justice,circle_audio,extra,title_warning]
    # Tiny ramps reduce clicks, never remove speech or change clip length.
    mix=np.concatenate([edge(x,.004) for x in parts])
    mix=np.clip(mix,-.99,.99)
    wav=out/"OPENING_CONTINUITY_MIX.wav"
    with wave.open(str(wav),"wb") as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE)
        f.writeframes((mix*32767).astype("<i2").tobytes())
    # Work at exact 30fps boundaries. Keep title and warning from the existing
    # rendered preview, including their visual fade and original duration.
    command=[ffmpeg,"-nostdin","-v","error","-n","-i",str(base),"-i",str(saved),"-i",str(wav)]
    filters=[
        "[0:v]split=4[k][j][c][t]",
        f"[k]trim=end_frame={frames(karma_cut)},setpts=N/(30*TB)[karma]",
        f"[1:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p,trim=end_frame={frames(anon_seconds)},setpts=N/(30*TB),tpad=stop_mode=clone:stop_duration={pre:.6f}[anon]",
        f"[j]trim=start_frame={frames(justice_cut)}:end_frame={frames(opening_end)},setpts=N/(30*TB)[justice]",
        f"[c]trim=start_frame={frames(opening_end)}:end_frame={frames(circle_end)},setpts=N/(30*TB),tpad=stop_mode=clone:stop_duration={tail:.6f}[circle]",
        f"[t]trim=start_frame={frames(circle_end)},setpts=N/(30*TB)[title]",
        "[karma][anon][justice][circle][title]concat=n=5:v=1:a=0,setpts=N/(30*TB)[video]"
    ]
    output=out/"THE_OTHER_SIDE_CONTINUITY_REVIEW.mp4"
    print("Using replacement:",saved.name,"from",anon.name,flush=True)
    print("Preserving original circle frames; restoring %.2fs of original audio tail."%tail,flush=True)
    subprocess.run(command+["-filter_complex",";".join(filters),"-map","[video]","-map","2:a:0","-c:v","libx264","-preset","fast","-crf","16","-c:a","aac","-b:a","256k","-movflags","+faststart",str(output)],check=True)
    duration=info(output,ffprobe)
    if abs(duration-len(mix)/RATE)>.10:raise ValueError("Output audio/video duration mismatch.")
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(output),"-f","null","-"],check=True)
    report={"status":"private_continuity_preview","output":str(output),"sha256":digest(output),"replacement_source":str(anon),"replacement_saved":str(saved),"replacement_sha256":digest(saved),"duration_seconds":duration,"circle_original_source":str(circle),"circle_frames_preserved":True,"circle_tail_seconds":tail,"justice_preroll_seconds":pre,"title_audio_source":str(audio_source),"music_bed_available":bool(len(bed)),"active_opening_changed":False,"publication_approved":False,"limits":"Inspect new Anon line, book and screen; original Justice pre-roll uses a short hold on Anon. Circle audio tail may include unwanted sound; listen. Mixed music cannot be guaranteed seamless. No active master replaced."}
    (out/"continuity_receipt.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2),flush=True)
    subprocess.run(["open",str(output)],check=True)
if __name__=="__main__":main()

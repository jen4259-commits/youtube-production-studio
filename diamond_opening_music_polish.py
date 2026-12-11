"""Private audio-only audition: reduce restarted score at the Flow splice.
Use a cached local separator when present; otherwise a conservative stereo
center extraction. Never download a model or replace an approved opening.
"""
from __future__ import annotations
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import wave
from datetime import datetime
from uuid import uuid4

import numpy as np

RATE=48000

def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def read(p):
    return json.loads(p.read_text(encoding="utf-8"))

def pcm(p,ffmpeg,start=0,duration=None):
    cmd=[ffmpeg,"-nostdin","-v","error","-ss",str(start),"-i",str(p)]
    if duration is not None:cmd+=["-t",str(duration)]
    cmd+=["-vn","-ar",str(RATE),"-ac","2","-f","f32le","-"]
    return np.frombuffer(subprocess.check_output(cmd,timeout=90),dtype="<f4").reshape(-1,2).copy()

def fit(x,n):
    return np.pad(x[:n],((0,max(0,n-len(x))),(0,0)))

def write_wave(p,x):
    with wave.open(str(p),"wb") as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE)
        f.writeframes((np.clip(x,-.999,.999)*32767).astype("<i2").tobytes())

def rms(x):
    return float(np.sqrt(np.mean(x*x))) if x.size else 0.

def center_dialogue(x):
    """Approximate center extraction; not true vocal separation.
    Preserve consonants and some room sound using a conservative floor."""
    mid=(x[:,0]+x[:,1])*.5
    side=(x[:,0]-x[:,1])*.5
    if rms(side)<max(.0005,.03*rms(mid)):
        raise ValueError("Extension is effectively mono; stereo extraction cannot remove the baked-in score.")
    size=2048;hop=512
    win=np.hanning(size).astype(np.float32)
    m=np.pad(mid,(size,size));s=np.pad(side,(size,size))
    y=np.zeros_like(m);weight=np.zeros_like(m)
    freq=np.fft.rfftfreq(size,1/RATE)
    # Reduce music-rich stereo bins and very low bass while retaining voice.
    low=.35+.65*np.clip((freq-65)/125,0,1)
    high=1-.25*np.clip((freq-8000)/12000,0,1)
    for i in range(0,len(m)-size+1,hop):
        M=np.fft.rfft(m[i:i+size]*win);S=np.fft.rfft(s[i:i+size]*win)
        a=np.abs(M)**2;b=np.abs(S)**2
        # Smooth frequency-bin powers to avoid isolated musical-noise artifacts.
        kernel=np.ones(7)/7
        a=np.convolve(a,kernel,mode="same");b=np.convolve(b,kernel,mode="same")
        mask=np.clip((a-.9*b)/(a+b+1e-10),.14,1.)**.65
        frame=np.fft.irfft(M*mask*low*high,size).astype(np.float32)*win
        y[i:i+size]+=frame;weight[i:i+size]+=win*win
    y=y[size:size+len(x)]/np.maximum(weight[size:size+len(x)],1e-6)
    return np.column_stack((y,y))

def separate(extension,out,ffmpeg):
    # Demucs only through a verified local checkpoint. A local repo prevents
    # Demucs from consulting its remote model registry.
    cache=Path(os.environ.get("TORCH_HOME",str(Path.home()/".cache"/"torch")))/"hub"/"checkpoints"
    cached=sorted(cache.glob("955717e8-*.th")) if cache.is_dir() else []
    if cached:
        try:
            import importlib.util
            if importlib.util.find_spec("demucs") is not None:
                weights=out/"local_model"
                weights.mkdir()
                # LocalRepo accepts a model signature before the checksum suffix.
                os.symlink(cached[0],weights/cached[0].name)
                env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"}
                cmd=[sys.executable,"-m","demucs.separate","--repo",str(weights),"-n","955717e8","--two-stems","vocals","-d","cpu","--shifts","0","-o",str(out/"stems"),str(extension)]
                print("Separating original extension dialogue using cached local model.",flush=True)
                subprocess.run(cmd,check=True,timeout=600,env=env)
                stems=list((out/"stems").glob("*/*/vocals.wav"))
                if len(stems)==1:
                    return pcm(stems[0],ffmpeg),"cached_local_demucs_vocals"
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            print("Cached separator unavailable; trying conservative stereo dialogue extraction.",flush=True)
    return center_dialogue(pcm(extension,ffmpeg)),"approximate_stereo_center_extraction"

def stream_hash(p,ffmpeg):
    return subprocess.check_output([ffmpeg,"-nostdin","-v","error","-i",str(p),"-map","0:v:0","-c:v","copy","-f","hash","-hash","sha256","-"],text=True).strip()

def main():
    studio=Path.home()/"Desktop"/"JiN-Xd_Production_Library"/"08_Diamond_Studio"
    receipts=sorted((studio/"opening_reviews").glob("*/opening_receipt.json"))
    if not receipts:raise ValueError("No completed opening preview.")
    receipt_path=receipts[-1];r=read(receipt_path)
    base=Path(r["output"]).resolve(strict=True)
    if base.parent!=receipt_path.parent.resolve() or r.get("publication_approved") is not False or digest(base)!=r["sha256"]:
        raise ValueError("Opening receipt or media changed.")
    if len(r["segments"])!=4:raise ValueError("Unexpected opening sequence.")
    extension=Path(r["title_extension"]).resolve(strict=True)
    if extension.parent!=base.parent or digest(extension)!=r["title_extension_sha256"]:raise ValueError("Original title extension changed.")
    bed=base.parent/"CONTINUITY_BED_PREVIEW.wav"
    if not bed.is_file():raise ValueError("No continuous music bed from previous preview; locate the clean original score first.")
    ffmpeg=shutil.which("ffmpeg")
    ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:raise ValueError("FFmpeg required.")
    if shutil.disk_usage(studio).free<16_000_000_000:raise ValueError("Insufficient disk reserve.")
    start=sum(float(s["duration"]) for s in r["segments"][:2])
    duration=float(r["segments"][2]["duration"])
    if not 22<=start<=25 or not 1<=duration<=45:raise ValueError("Unexpected title splice.")
    out=studio/"opening_music_reviews"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    out.mkdir(parents=True)
    print("Remixing only the title extension at %.3fs; retaining existing picture and earlier host mix."%start,flush=True)
    try:voice,method=separate(extension,out,ffmpeg)
    except ValueError as exc:
        (out/"blocked.json").write_text(json.dumps({"status":"dialogue_separation_blocked","error":str(exc),"originals_changed":False},indent=2))
        raise
    raw=pcm(base,ffmpeg)
    music=pcm(bed,ffmpeg)
    n=round(duration*RATE);first=round(start*RATE);last=first+n
    if last>len(raw) or last>len(music)+RATE//10:raise ValueError("Music bed does not cover title window.")
    voice=fit(voice,n)
    backing=fit(music[first:last],n)
    if rms(voice)<.005:raise ValueError("Dialogue extraction produced insufficient audio.")
    # Use the same time position in the music bed, never reset at the splice.
    # Moderate speech-driven ducking; smooth envelope without shifting speech.
    block=480
    levels=np.array([rms(voice[i:i+block]) for i in range(0,n,block)])
    gain=.22/(1+3*np.clip(levels/.10,0,2))
    envelope=np.interp(np.arange(n),np.arange(len(gain))*block,gain)
    swell=1+.7*np.clip((np.arange(n)/RATE-max(0,duration-1.6))/.8,0,1)
    fade=np.clip((duration-np.arange(n)/RATE)/max(.05,float(r.get("fade_seconds",.4))),0,1)
    remix=voice+backing*(envelope*swell*fade)[:,None]
    # Protect speech peaks without normalizing the whole existing opening.
    peak=float(np.max(np.abs(remix)))
    if peak>.96:remix*=.96/peak
    # A tiny boundary blend avoids a click without making the restart audible.
    k=min(round(.045*RATE),n//4)
    ramp=np.linspace(0,1,k)[:,None]
    remix[:k]=raw[first:first+k]*(1-ramp)+remix[:k]*ramp
    remix[-k:]=remix[-k:]*(1-ramp)+raw[last-k:last]*ramp
    mixed=raw.copy();mixed[first:last]=remix
    wav=out/"OPENING_REMIX.wav";write_wave(wav,mixed)
    video=out/"THE_OTHER_SIDE_MUSIC_REVIEW.mp4"
    original_picture=stream_hash(base,ffmpeg)
    subprocess.run([ffmpeg,"-nostdin","-v","error","-n","-i",str(base),"-i",str(wav),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","256k","-movflags","+faststart",str(video)],check=True)
    if stream_hash(video,ffmpeg)!=original_picture:raise ValueError("Picture stream changed.")
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    report={"status":"private_audio_audition","output":str(video),"sha256":digest(video),"source_opening":str(base),"source_opening_sha256":r["sha256"],
            "source_receipt":str(receipt_path),"join_seconds":start,"extension_seconds":duration,"picture_packet_hash_unchanged":True,
            "dialogue_method":method,"music_bed_origin":r.get("music_continuity",{}),"music_bed_timeline_continuous":True,
            "original_warning_audio_preserved_in_mix":True,"publication_approved":False,"active_opening_changed":False,
            "limits":"Audition only. A mixed Flow score cannot be guaranteed fully removed; check dialogue clarity, residual music, title sting and the splice by listening. No clean stem is asserted."}
    (out/"music_receipt.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2),flush=True)
    subprocess.run(["open",str(video)],check=True)

if __name__=="__main__":main()

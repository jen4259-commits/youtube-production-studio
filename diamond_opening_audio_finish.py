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
    clean=sorted((studio/"opening_clean_source_reviews").glob("*/clean_source_receipt.json"))
    openings=sorted((studio/"opening_reviews").glob("*/opening_receipt.json"))
    anons=sorted((studio/"opening_continuity_reviews").glob("*/continuity_receipt.json"))
    if not clean or not openings or not anons:
        raise ValueError("Completed direct-source preview and original receipts required.")
    cr=read(clean[-1]);r=read(openings[-1]);ar=read(anons[-1])
    base=Path(cr["output"]).resolve(strict=True)
    if base.parent!=clean[-1].parent.resolve() or cr.get("publication_approved") is not False or digest(base)!=cr["sha256"]:
        raise ValueError("Direct-source preview changed.")
    title=Path(r["title_extension"]).resolve(strict=True)
    anon=Path(ar["replacement_saved"]).resolve(strict=True)
    if digest(title)!=r["title_extension_sha256"] or digest(anon)!=ar["replacement_sha256"]:
        raise ValueError("Source changed.")
    seg=r["segments"]
    if len(seg)!=4 or r.get("publication_approved") is not False:
        raise ValueError("Expected private original opening receipt.")
    ffmpeg=shutil.which("ffmpeg");ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:raise ValueError("FFmpeg required.")
    def duration(path):
        return float(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(path)],text=True))
    def framecount(path):
        data=json.loads(subprocess.check_output([ffprobe,"-v","error","-select_streams","v:0","-show_entries","stream=nb_frames,avg_frame_rate","-of","json",str(path)],text=True))["streams"][0]
        if data["avg_frame_rate"]!="30/1":raise ValueError("Expected approved 30fps preview.")
        return int(data["nb_frames"])
    fps=30
    karma_frames=round(5.40*fps)
    anon_frames=math.floor(duration(anon)*fps)
    justice_start=math.ceil(11.60*fps)/fps
    justice_frames=math.floor((float(seg[3]["start"])-justice_start)*fps)
    preroll_frames=round(float(cr["justice_preroll_seconds"])*fps)
    circle_frames=math.floor(float(seg[1]["duration"])*fps)+round(float(cr["circle_hold_seconds"])*fps)
    title_frames=math.floor(duration(title)*fps)
    warning_frames=math.floor(float(seg[3]["duration"])*fps)
    start_frames=karma_frames+anon_frames+justice_frames+preroll_frames+circle_frames
    expected=start_frames+title_frames+warning_frames
    actual=framecount(base)
    discrepancy=actual-expected
    if abs(discrepancy)>1:
        raise ValueError(f"Timeline frame count mismatch ({expected} expected, {actual} actual); leave approved preview untouched.")
    # The renderer may drop a single terminal frame during concat/mux rounding.
    # Do not change any video frames or move the title start to compensate.
    # Bound the audio repair by the actual picture and retained warning duration.
    if discrepancy:
        print(f"Accepting {discrepancy:+d} frame of concat rounding; preserving all {actual} original picture frames.",flush=True)
    start=start_frames/fps
    end=min(start_frames+title_frames,actual-warning_frames)/fps
    length=end-start
    if length<=0:raise ValueError("Invalid measured title window.")
    first=round(start*RATE);n=round(length*RATE);last=first+n
    bed_path=openings[-1].parent/"CONTINUITY_BED_PREVIEW.wav"
    if not bed_path.is_file():raise ValueError("Original continuity bed unavailable.")
    if shutil.disk_usage(studio).free<1_000_000_000:raise ValueError("Insufficient free space for private audio preview.")
    out=studio/"opening_final_audio_reviews"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    out.mkdir(parents=True)
    print(f"Preserving approved picture exactly. Remixing only the title audio at {start:.3f}s.",flush=True)
    try:voice,method=separate(title,out,ffmpeg)
    except ValueError as exc:
        (out/"blocked.json").write_text(json.dumps({"status":"clean_separation_required","error":str(exc),"picture_changed":False},indent=2))
        raise
    raw=pcm(base,ffmpeg)
    music=pcm(bed_path,ffmpeg)
    if not len(music) or last>len(raw):raise ValueError("Unexpected audio coverage.")
    voice=fit(voice,n)
    backing=music[(np.arange(n)+first)%len(music)]
    if rms(voice)<.005:raise ValueError("Extracted dialogue too quiet.")
    prefix_seconds=float(cr.get("leading_title_duplicate_removed_seconds",0.))
    if prefix_seconds>0:voice[:min(n,round(prefix_seconds*RATE))]=0
    timing_path=clean[-1].parent/"word_timings.json"
    words=read(timing_path).get(str(title),[]) if timing_path.is_file() else []
    welcome=next((w for w in words if w["word"].strip(" .,!?:;").lower()=="welcome"),None)
    gate=np.ones(n,np.float32)
    if welcome:
        lead=max(0,round((float(welcome["start"])-.13)*RATE))
        end=min(n,round((float(welcome["start"])-.03)*RATE))
        gate[:lead]=0
        if end>lead:gate[lead:end]=np.linspace(0,1,end-lead,dtype=np.float32)
        # Preserve the whole phrase, but reduce residual music after speech.
        spoken=[w for w in words if w["start"]>=welcome["start"]-.05]
        if spoken:
            endword=float(spoken[-1]["end"])
            begin=min(n,max(0,round((endword+.18)*RATE)))
            finish=min(n,begin+round(.18*RATE))
            if finish>begin:gate[begin:finish]=np.linspace(1,.12,finish-begin,dtype=np.float32)
            gate[finish:]=.12
    voice*=gate[:,None]
    # Continue the prior bed at its original phase. Begin at the previous
    # circle's .10 gain, then gently swell after the dialogue.
    t=np.arange(n)/RATE
    gain=.10+.03*np.clip(t/.5,0,1)+.12*np.clip((t-max(.5,length-1.6))/.8,0,1)
    fade=np.clip((length-t)/.4,0,1)
    remix=voice+backing*(gain*fade)[:,None]
    peak=float(np.max(np.abs(remix)))
    if peak>.97:remix*=.97/peak
    # No crossfade of duplicated speech. A few milliseconds de-click only.
    k=min(round(.008*RATE),n//4)
    if k:
        ramp=np.linspace(0,1,k,dtype=np.float32)[:,None]
        remix[:k]=raw[first:first+k]*(1-ramp)+remix[:k]*ramp
        remix[-k:]*=1-ramp
    mixed=raw.copy()
    mixed[first:last]=remix
    if not np.array_equal(mixed[:first],raw[:first]) or not np.array_equal(mixed[last:],raw[last:]):
        raise ValueError("Audio outside title window changed.")
    wav=out/"TITLE_MUSIC_CONTINUITY.wav";write_wave(wav,mixed)
    video=out/"THE_OTHER_SIDE_AUDIO_FINISH_REVIEW.mp4"
    picture=stream_hash(base,ffmpeg)
    subprocess.run([ffmpeg,"-nostdin","-v","error","-n","-i",str(base),"-i",str(wav),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","256k","-movflags","+faststart",str(video)],check=True)
    if stream_hash(video,ffmpeg)!=picture or framecount(video)!=actual:raise ValueError("Picture changed.")
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    receipt={"status":"private_audio_finish_preview","output":str(video),"sha256":digest(video),"source":str(base),"source_sha256":cr["sha256"],"picture_stream_unchanged":True,"title_start_seconds":start,"title_end_seconds":start+length,"dialogue_method":method,"welcome_timing_available":bool(welcome),"music_bed":str(bed_path),"music_bed_phase_continuous":True,"audio_outside_title_unchanged_before_aac_encoding":True,"publication_approved":False,"active_opening_changed":False,"limits":"Review the remaining embedded music and dialogue. Stereo extraction is approximate; even local stem separation can leave artifacts. Title effects may be attenuated. No original media replaced."}
    (out/"audio_finish_receipt.json").write_text(json.dumps(receipt,indent=2))
    print(json.dumps(receipt,indent=2),flush=True)
    subprocess.run(["open",str(video)],check=True)

if __name__=="__main__":main()

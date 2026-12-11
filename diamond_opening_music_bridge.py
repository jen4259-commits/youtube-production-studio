"""Private, additive music bridge over the approved picture.
No speech cuts, source separation, retiming, or replacement of earlier previews.
"""
from __future__ import annotations
import hashlib,json,math,shutil,subprocess,wave
from pathlib import Path
from datetime import datetime
from uuid import uuid4
import numpy as np

RATE=48000

def read(p):return json.loads(p.read_text(encoding="utf-8"))
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def pcm(p,ffmpeg):
    return np.frombuffer(subprocess.check_output([ffmpeg,"-nostdin","-v","error","-i",str(p),"-vn","-ar",str(RATE),"-ac","2","-f","f32le","-"],timeout=90),dtype="<f4").reshape(-1,2).copy()
def picture_hash(p,ffmpeg):
    return subprocess.check_output([ffmpeg,"-nostdin","-v","error","-i",str(p),"-map","0:v:0","-c:v","copy","-f","hash","-hash","sha256","-"],text=True).strip()
def rms(x):return float(np.sqrt(np.mean(x*x))) if x.size else 0.
def smoothstep(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def main():
    studio=Path.home()/"Desktop"/"JiN-Xd_Production_Library"/"08_Diamond_Studio"
    receipts=sorted((studio/"opening_final_audio_reviews").glob("*/audio_finish_receipt.json"))
    if not receipts:raise ValueError("No completed audio finish preview.")
    rp=receipts[-1];r=read(rp)
    base=Path(r["output"]).resolve(strict=True)
    if base.parent!=rp.parent.resolve() or r.get("publication_approved") is not False or digest(base)!=r["sha256"]:
        raise ValueError("Previous audio preview changed.")
    approved=Path(r["source"]).resolve(strict=True)
    if digest(approved)!=r["source_sha256"]:raise ValueError("Preferred picture changed.")
    bed=Path(r["music_bed"]).resolve(strict=True)
    if not bed.is_relative_to(studio.resolve()):raise ValueError("Unexpected music bed.")
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:raise ValueError("FFmpeg required.")
    if picture_hash(base,ffmpeg)!=picture_hash(approved,ffmpeg):raise ValueError("Picture stream mismatch.")
    if shutil.disk_usage(studio).free<1_000_000_000:raise ValueError("Insufficient free disk space.")
    original=pcm(base,ffmpeg)
    music=pcm(bed,ffmpeg)
    start=float(r["title_start_seconds"])
    end=float(r["title_end_seconds"])
    if not 15<start<40 or end<=start+1.5 or not len(music):raise ValueError("Unexpected bridge window.")
    # Start underneath the last part of Justice's line; keep the music audible
    # across the entire reported one-second gap, then ease back into the mix.
    left=round((start-.40)*RATE)
    right=round(min(start+2.60,end-.40)*RATE)
    if left<0 or right>len(original):raise ValueError("Unexpected audio coverage.")
    n=right-left;t=np.arange(n)/RATE
    phase=music[(np.arange(n)+left)%len(music)].copy()
    # If this exact phase is itself quiet, use an active contiguous passage of
    # the same bed, with gentle fades. Never replay a voice-containing clip.
    source_mode="existing_bed_phase"
    lo=round(.4*RATE);hi=min(n,round(1.7*RATE))
    if rms(phase[lo:hi])<.035:
        if len(music)<n:raise ValueError("Music bed is too short for a clean bridge.")
        stride=RATE//4
        candidates=range(0,len(music)-n+1,stride)
        best=max(candidates,key=lambda j:rms(music[j+lo:j+hi]))
        phase=music[best:best+n].copy()
        source_mode="active_passage_of_same_bed"
    if rms(phase[lo:hi])<.008:raise ValueError("Music bed is effectively silent; a clean score is needed.")
    # Slow gain envelope, with stronger reinforcement in quiet regions and
    # reduced reinforcement under speech. Measure the bed rather than assume
    # that an arbitrary gain is audible.
    step=4800
    xs=np.arange(0,n,step)
    bed_levels=np.array([rms(phase[max(0,i-step):min(n,i+step)]) for i in xs])
    mix_levels=np.array([rms(original[left+max(0,i-step):left+min(n,i+step)]) for i in xs])
    goal=.052 # about -26 dBFS RMS in the quiet gap
    gains=np.minimum(.85,goal/np.maximum(bed_levels,.018))
    gains*=.25+.75*(1-smoothstep((mix_levels-.035)/.09))
    gain=np.interp(np.arange(n),xs,gains)
    fade_in=smoothstep(t/.38)
    fade_out=smoothstep((n/RATE-t)/.80)
    addition=phase*(gain*fade_in*fade_out)[:,None]
    mixed=original.copy()
    section=original[left:right]
    # Preserve speech; constrain added signal by the headroom of each sample.
    headroom=np.maximum(0,.985-np.abs(section))
    mixed[left:right]=section+np.clip(addition,-headroom,headroom)
    # Report measured short-window levels, including the previously quiet gap.
    first=round(start*RATE)
    stats=[]
    for j in range(10):
        p=first+j*RATE//10;q=p+RATE//10
        stats.append({"seconds":round(p/RATE,3),"before_rms":round(rms(original[p:q]),5),"after_rms":round(rms(mixed[p:q]),5)})
    if not np.array_equal(mixed[:left],original[:left]) or not np.array_equal(mixed[right:],original[right:]):
        raise ValueError("Unexpected change outside bridge.")
    out=studio/"opening_bridge_reviews"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    out.mkdir(parents=True)
    wav=out/"MUSIC_BRIDGE.wav"
    with wave.open(str(wav),"wb") as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE)
        f.writeframes((np.clip(mixed,-.999,.999)*32767).astype("<i2").tobytes())
    video=out/"THE_OTHER_SIDE_MUSIC_BRIDGE_REVIEW.mp4"
    print("Adding music only across %.3f–%.3f seconds; keeping every original picture frame."%(left/RATE,right/RATE),flush=True)
    subprocess.run([ffmpeg,"-nostdin","-v","error","-n","-i",str(base),"-i",str(wav),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","256k","-movflags","+faststart",str(video)],check=True)
    if picture_hash(video,ffmpeg)!=picture_hash(approved,ffmpeg):raise ValueError("Picture changed.")
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    report={"status":"private_music_bridge_audition","output":str(video),"sha256":digest(video),"source_preview":str(base),"source_approved_picture":str(approved),"picture_unchanged":True,"bridge_seconds":[left/RATE,right/RATE],"bed_source_mode":source_mode,"gap_measurements":stats,"publication_approved":False,"active_opening_changed":False,"limits":"Audio levels do not establish musical continuity; the existing bed is not a verified isolated score. Listen for repeated musical phrases, remaining silence or speech leakage. Previous previews retained."}
    (out/"bridge_receipt.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2),flush=True)
    subprocess.run(["open",str(video)],check=True)

if __name__=="__main__":main()

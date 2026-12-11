"""Standalone CrUsH-3d animation entry point; no documentary project required.

Full mode defaults to the whole recording. Mini mode is intended for the
Detective Terminal and caps clips at 30 seconds. No paid services.
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
from uuid import uuid4
from crushd_animation_handoff import atomic_json,digest,probe,run_job

def requested_duration(total, seconds=None, *, mini=False):
    total=float(total)
    value=total if seconds is None else float(seconds)
    if not math.isfinite(total) or not math.isfinite(value) or not 0<value<=total:
        raise ValueError("Choose a positive duration within the recording.")
    if mini and value>30:
        raise ValueError("Detective Terminal mini clips are limited to 30 seconds. Choose an excerpt or use full CrUsH-3d.")
    return value

def prepare(root,image,audio,prompt,seconds=None,*,mini=False):
    image,audio=map(lambda p:Path(p).expanduser().resolve(strict=True),(image,audio))
    if image.suffix.lower() not in {".png",".jpg",".jpeg",".webp"} or not image.is_file():
        raise ValueError("Choose a character or scene reference image.")
    if not prompt.strip():
        raise ValueError("Provide scene direction.")
    info=probe(audio)
    if not any(s["codec_type"]=="audio" for s in info["streams"]):
        raise ValueError("Choose a recording with audio.")
    total=float(info["format"]["duration"])
    duration=requested_duration(total,seconds,mini=mini)
    root=Path(root).expanduser().resolve()
    base=root/("Detective_Mini_Jobs" if mini else "Standalone_Jobs")
    base.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(base).free<2_000_000_000+audio.stat().st_size+image.stat().st_size:
        raise ValueError("Insufficient staging space; inputs preserved.")
    jid=uuid4().hex[:24]
    dest=base/jid
    with tempfile.TemporaryDirectory(prefix=".stage-",dir=base) as temp:
        stage=Path(temp)
        ref=stage/("reference"+image.suffix.lower())
        wav=stage/"voice.wav"
        shutil.copyfile(image,ref)
        command=["ffmpeg","-nostdin","-v","error","-i",str(audio),"-map","0:a:0"]
        if seconds is not None:
            command+=["-t",str(duration)]
        subprocess.run(command+["-ar","16000","-ac","1",str(wav)],check=True)
        actual=float(probe(wav)["format"]["duration"])
        if abs(actual-duration)>.15 or (mini and actual>30.001):
            raise ValueError("Prepared recording duration differs from selection.")
        atomic_json(stage/"job.json",{"schema_version":1,"job_id":jid,
                    "kind":"standalone_animation","mode":"mini" if mini else "full",
                    "episode":None,"scene_id":jid,"turn":1,"part":1,"speaker":"standalone",
                    "script_sha256":digest(wav),"audio_sha256":digest(wav),
                    "image_sha256":digest(ref),"image":ref.name,"audio":wav.name,
                    "duration":actual,"prompt":prompt.strip(),"private_only":True,
                    "publication_approved":False})
        stage.rename(dest)
    return dest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True,type=Path)
    p.add_argument("--image",required=True,type=Path)
    p.add_argument("--audio",required=True,type=Path)
    p.add_argument("--direction",required=True)
    p.add_argument("--seconds",type=float,help="Omit for the entire recording.")
    p.add_argument("--mini",action="store_true",help="Detective Terminal 30-second mode.")
    p.add_argument("--render",action="store_true")
    p.add_argument("--engine",type=Path)
    p.add_argument("--preset",type=Path)
    p.add_argument("--fps",type=float)
    args=p.parse_args()
    if args.render and (args.engine is None or args.preset is None or args.fps is None):
        p.error("Rendering requires the restored engine, approved preset and measured FPS.")
    job=prepare(args.root,args.image,args.audio,args.direction,args.seconds,mini=args.mini)
    print(json.dumps({"job":str(job),"status":"prepared","mode":"mini" if args.mini else "full"},indent=2),flush=True)
    if args.render:
        result=run_job(job,args.engine,args.preset,args.fps,max_seconds=30 if args.mini else None)
        print(json.dumps(result,indent=2),flush=True)
if __name__=="__main__":
    main()

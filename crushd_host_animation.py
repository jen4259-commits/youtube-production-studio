"""Local private host animation with registered wardrobe and existing speech.

Uses the separate Ampixa talkinghead CLI. First use may download model weights.
Never publishes, replaces original media, or treats technical QC as lip-sync approval.
"""
from __future__ import annotations
import argparse
import fcntl
import json
import math
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4
from crushd_wardrobe import choose, verify_set, digest

ROLES=("karma","anon","justice")

def run(args, timeout=900):
    return subprocess.run([str(a) for a in args],check=True,timeout=timeout)

def animator_cli():
    exe=shutil.which("talkinghead")
    if exe:return exe
    uv=shutil.which("uv")
    if uv:
        p=subprocess.run([uv,"tool","dir","--bin"],capture_output=True,text=True,check=True,timeout=30)
        path=Path(p.stdout.strip())/"talkinghead"
        if path.is_file():return str(path)
    raise FileNotFoundError("Install the isolated talkinghead CLI first.")

def animator_python(cli):
    # Use the existing isolated uv tool environment; do not install in the engine venv.
    uv=shutil.which("uv")
    candidates=[Path(cli).resolve().parent/"python"]
    if uv:
        p=subprocess.run([uv,"tool","dir"],capture_output=True,text=True,check=True,timeout=30)
        candidates.append(Path(p.stdout.strip())/"ampixa-talkinghead"/"bin"/"python")
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise FileNotFoundError("Cannot locate installed talkinghead Python environment.")

def expressive_worker(image,wav,output,dest,cli):
    worker=Path(dest)/"expressive_worker.py"
    worker.write_text(
        'from ampixa_talkinghead import Avatar\n'
        'import sys, inspect\n'
        'if __name__ == "__main__":\n'
        '    required = {"emotion", "head_motion", "gestures"}\n'
        '    if not required.issubset(inspect.signature(Avatar.speak).parameters):\n'
        '        raise RuntimeError("Installed API lacks expressive controls")\n'
        '    avatar = Avatar(sys.argv[1])\n'
        '    avatar.speak(sys.argv[2], sys.argv[3], emotion="neutral", head_motion=1.5, gestures="auto")\n',
        encoding="utf-8")
    run([animator_python(cli),worker,image,wav,output])

def measure(path):
    ffprobe=shutil.which("ffprobe")
    if not ffprobe:raise FileNotFoundError("FFprobe missing.")
    result=subprocess.run([ffprobe,"-v","error","-show_streams","-show_format","-of","json",str(path)],
                          capture_output=True,text=True,check=True,timeout=30)
    data=json.loads(result.stdout)
    duration=float(data["format"]["duration"])
    if not math.isfinite(duration) or duration<=0:raise ValueError("Invalid media duration.")
    return {"duration":duration,"video":any(s["codec_type"]=="video" for s in data["streams"]),
            "audio":any(s["codec_type"]=="audio" for s in data["streams"])}

def approved_image(wardrobe,role):
    if role not in ROLES:raise ValueError("Select a single host, never the trio wide image.")
    row=wardrobe.get("selected_set")
    if not row:raise ValueError("No approved wardrobe references.")
    verify_set(row)
    image=Path(row["assets"][role]["path"])
    if image.suffix.lower() not in {".png",".jpg",".jpeg",".webp"}:
        raise ValueError("Animation requires an approved still image.")
    return image

def animate(wardrobe,role,audio,dest,*,expressive=False):
    image=approved_image(wardrobe,role)
    audio=Path(audio).expanduser().resolve()
    if not audio.is_file():raise FileNotFoundError("Host audio missing: "+str(audio))
    source=measure(audio)
    if not source["audio"] or source["duration"]>30:
        raise ValueError("First adapter supports individual speech parts up to 30 seconds.")
    dest=Path(dest)
    if shutil.disk_usage(dest.parent).free<15_000_000_000:
        raise RuntimeError("15 GB disk reserve; animation deferred.")
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:raise FileNotFoundError("FFmpeg missing.")
    cli=animator_cli()
    dest.mkdir(exist_ok=False)
    wav=dest/"speech.wav"
    output=dest/(role+"_AI_SPEAKING_PRIVATE.mp4")
    receipt={"role":role,"wardrobe":wardrobe["selected_set"]["id"],"image_sha256":digest(image),
             "audio_sha256":digest(audio),"source_audio":str(audio),"private_only":True,
             "publication_approved":False,"visual_review_required":True,"lip_sync_review_required":True,
             "status":"started","animation_mode":"expressive_api" if expressive else "basic_cli",
             "expressive_settings":{"emotion":"neutral","head_motion":1.5,"gestures":"auto"} if expressive else None}
    try:
        run([ffmpeg,"-nostdin","-v","error","-n","-i",audio,"-vn","-ac","1","-ar","16000","-c:a","pcm_s16le",wav])
        if expressive:
            expressive_worker(image,wav,output,dest,cli)
        else:
            run([cli,image,wav,"-o",output])
        result=measure(output)
        if not result["video"] or not result["audio"] or abs(result["duration"]-source["duration"])>.35:
            raise ValueError("Animation output stream/duration check failed.")
        run([ffmpeg,"-nostdin","-v","error","-xerror","-i",output,"-map","0:v:0","-map","0:a:0","-f","null","-"])
        receipt.update(status="technical_checks_passed_visual_review_pending",output=str(output),measured=result)
    except Exception as exc:
        receipt.update(status="failed",error=str(exc))
        raise
    finally:
        (dest/"animation_receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    return receipt

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode",default="EP-01")
    p.add_argument("--role",choices=ROLES,required=True)
    p.add_argument("--audio",type=Path,required=True)
    p.add_argument("--expressive",action="store_true",help="Test the installed Python API with neutral expression and speech-driven head gestures.")
    a=p.parse_args()
    root=Path.home()/"JiNXd_Diamond_Diagnostics/Launcher/reports"
    root.mkdir(parents=True,exist_ok=True)
    with (root/"studio_job.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("Production active; animation deferred.")
        out=Path.home()/"Desktop"/("CrUsH-3d_Animation_"+uuid4().hex[:8])
        result=animate(choose(a.episode),a.role,a.audio,out,expressive=a.expressive)
        print(json.dumps(result,indent=2),flush=True)
        subprocess.run(["open",result["output"]],check=False)
if __name__=="__main__":main()

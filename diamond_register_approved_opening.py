"""Register the exact producer-approved private master; inspect local tools."""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, math, os, shutil, subprocess, sys
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4

def digest(path):
    p=Path(path)
    s=p.stat()
    if not p.is_file() or getattr(s,"st_flags",0)&0x40000000 or (s.st_size and not getattr(s,"st_blocks",1)):
        raise ValueError("Local media unavailable: "+p.name)
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def read(p):return json.loads(Path(p).read_text(encoding="utf-8"))

def probe(path):
    ffprobe=shutil.which("ffprobe")
    if not ffprobe:raise ValueError("ffprobe missing.")
    result=json.loads(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration:stream=codec_type,width,height,avg_frame_rate,nb_frames,duration","-of","json",str(path)],text=True))
    streams=result["streams"]
    video=next((s for s in streams if s["codec_type"]=="video"),None)
    audio=next((s for s in streams if s["codec_type"]=="audio"),None)
    if not video or not audio:raise ValueError("Expected synced master.")
    duration=float(result["format"]["duration"])
    if not math.isfinite(duration) or not 25<=duration<=60:raise ValueError("Unexpected opening duration.")
    return {"duration_seconds":duration,"video":video,"audio":audio}

def load_registered(studio):
    studio=Path(studio).resolve(strict=True)
    pointer=studio/"approved_opening.json"
    if not pointer.is_file():return None
    data=read(pointer)
    if data.get("series")!="The Other Side" or data.get("producer_approved") is not True or data.get("publication_approved") is not False:
        raise ValueError("Invalid approved opening registry.")
    p=Path(data["path"]).resolve(strict=True)
    if not p.is_relative_to(studio/"approved_openings") or p.name!="THE_OTHER_SIDE_MASTER.mp4":
        raise ValueError("Unexpected registered master location.")
    if digest(p)!=data["sha256"]:raise ValueError("Registered opening hash changed; do not fall back silently.")
    actual=probe(p)
    if abs(actual["duration_seconds"]-float(data["duration_seconds"]))>.05:raise ValueError("Registered master duration changed.")
    return data

def register(studio):
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:raise ValueError("FFmpeg required.")
    receipts=sorted((studio/"opening_bridge_reviews").glob("*/bridge_receipt.json"))
    if not receipts:raise ValueError("No completed bridge preview; no changes made.")
    rp=receipts[-1];r=read(rp)
    p=Path(r["output"]).resolve(strict=True)
    if p.parent!=rp.parent.resolve() or p.name!="THE_OTHER_SIDE_MUSIC_BRIDGE_REVIEW.mp4" or r.get("status")!="private_music_bridge_audition" or r.get("picture_unchanged") is not True or r.get("publication_approved") is not False:
        raise ValueError("Unexpected preview receipt.")
    h=digest(p)
    if h!=r["sha256"]:raise ValueError("Approved preview hash mismatch.")
    meta=probe(p)
    existing=load_registered(studio)
    if existing:
        if existing["sha256"]!=h:raise ValueError("A different opening is already locked. No automatic replacement.")
        return existing
    if shutil.disk_usage(studio).free<2_000_000_000+p.stat().st_size:raise ValueError("Insufficient disk space for a safe master copy.")
    print("Verifying the approved master with a complete audio/video decode.",flush=True)
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(p),"-f","null","-"],check=True)
    dest=studio/"approved_openings"/h[:16]
    dest.mkdir(parents=True,exist_ok=True)
    master=dest/"THE_OTHER_SIDE_MASTER.mp4"
    if master.exists():
        if digest(master)!=h:raise ValueError("Conflicting master already exists.")
    else:
        with p.open("rb") as src,master.open("xb") as dst:shutil.copyfileobj(src,dst)
    if digest(master)!=h:raise ValueError("Master copy verification failed.")
    data={"series":"The Other Side","studio":"JiN-Xd Productions","producer_approved":True,
          "approved_for_private_assembly":True,"publication_approved":False,"path":str(master),"sha256":h,
          "duration_seconds":meta["duration_seconds"],"metadata":meta,
          "source_receipt":str(rp),"registered_at":datetime.now(timezone.utc).isoformat(),
          "policy":"Preserve exact master. Do not regenerate, remix, retime or substitute without producer approval.",
          "captions_status":"not independently verified"}
    with (studio/"approved_opening.json").open("x",encoding="utf-8") as f:json.dump(data,f,indent=2)
    return load_registered(studio)

def audit(studio):
    cfg=read(studio/"consolidation_pending.json")
    tools={n:shutil.which(n) for n in ("ffmpeg","ffprobe","git","yt-dlp","ollama","rclone","xcrun","swift")}
    modules={n:importlib.util.find_spec(n) is not None for n in ("numpy","moviepy","PIL","requests")}
    runtimes={n:{"path":str(cfg.get(n,"")),"present":bool(cfg.get(n)) and Path(cfg[n]).is_file()} for n in ("python","voice_python","whisper_python")}
    optional_models={}
    if tools["ollama"]:
        try:
            optional_models["ollama_list"]=subprocess.check_output([tools["ollama"],"list"],text=True,stderr=subprocess.STDOUT,timeout=10).strip()
        except (OSError,subprocess.SubprocessError):optional_models["ollama_list"]="Local service not responding; no model downloaded."
    free=shutil.disk_usage(studio).free
    blockers=[]
    for n in ("ffmpeg","ffprobe","git"):
        if not tools[n]:blockers.append("Missing core tool: "+n)
    for n,ok in modules.items():
        if not ok:blockers.append("Missing core Python module: "+n)
    if not runtimes["python"]["present"]:blockers.append("Configured production Python unavailable.")
    if free<18_000_000_000:blockers.append("Below 18 GB free-space reserve for full private rendering.")
    return {"python":sys.executable,"python_version":sys.version.split()[0],"tools":tools,"python_modules":modules,"configured_runtimes":runtimes,"local_models":optional_models,"free_disk_gb":round(free/1e9,2),"render_preflight_blockers":blockers,"note":"Presence checks only; voice synthesis, native app integration, and full episode rendering need separate verification. No downloads or upgrades performed."}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--approve",action="store_true")
    args=ap.parse_args()
    studio=(Path.home()/"Desktop"/"JiN-Xd_Production_Library"/"08_Diamond_Studio").resolve(strict=True)
    master=register(studio) if args.approve else load_registered(studio)
    report={"approved_opening":master,"local_preflight":audit(studio)}
    folder=studio/"production_preflight"
    folder.mkdir(exist_ok=True)
    path=folder/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6]+".json")
    with path.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2),flush=True)
    print("PREFLIGHT REPORT:",path,flush=True)

if __name__=="__main__":main()

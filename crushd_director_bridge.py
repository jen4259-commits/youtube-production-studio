"""Private local director worker for the existing Drive queue; never synthesizes a substitute voice."""
from __future__ import annotations
import argparse, json, math, os, re, shutil, subprocess, tempfile
from pathlib import Path
from crushd_animation_handoff import atomic_json, digest, probe, HOSTS
from crushd_voice_identity import load_role
import hashlib

ROOT = Path(os.environ.get("CRUSH3D_SHARED_ROOT", str(Path.home() / "Library/CloudStorage/GoogleDrive-jen4259@gmail.com/My Drive/CrUsH-3d"))).expanduser()
MASTERS = {"karma":"ef0c8e86d240e997788d5be98580cc9cecd4e6faf6fa295ee8e87879b4e50255", "anon":"57594fdc77643417510575f4995d6a2196edc41b1e8085b8357cc9f7c926e58b", "justice":"c9c20dd8a2f20bcdf4fb34735098b1c63e1e502f3bd92507595c60cd07af53ff"}
RESERVE = 15_000_000_000
HEADROOM = 500_000_000
FIELDS = ("episode", "scene_id", "turn", "part", "speaker", "script_sha256", "audio_sha256", "image_sha256", "duration", "prompt", "voice_identity")

def validate(folder):
    folder = Path(folder)
    if folder.is_symlink() or not re.fullmatch(r"[0-9a-f]{24}", folder.name):
        raise ValueError("Invalid queue directory")
    job = json.loads((folder/"job.json").read_text())
    if job.get("job_id") != folder.name or job.get("schema_version") != 1 or job.get("private_only") is not True:
        raise ValueError("Invalid private queue receipt")
    role = job.get("speaker")
    seconds = float(job["duration"])
    if role not in HOSTS or not math.isfinite(seconds) or not 0 < seconds <= 30:
        raise ValueError("Only directed documentary host clips up to 30 seconds")
    if not job.get("voice_identity"):
        raise ValueError("Legacy job lacks pinned voice identity; regenerate through approved source pipeline")
    identity = {key:job[key] for key in FIELDS}
    if hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24] != folder.name:
        raise ValueError("Job identity mismatch")
    ref, _, voice_id = load_role(role)
    if job["voice_identity"] != voice_id:
        raise ValueError("Voice approval changed; requeue exact narration")
    if digest(ref) != MASTERS[role]:
        raise ValueError(role + " master is not the canonical approved WAV")
    inputs = []
    for key, suffixes in (("image", {".png",".jpg",".jpeg",".webp"}),("audio",{".mp3",".wav",".m4a"})):
        name = job[key]
        path = folder/name
        if Path(name).name != name or path.is_symlink() or path.suffix.lower() not in suffixes or digest(path) != job[key+"_sha256"]:
            raise ValueError("Queued "+key+" changed or is unsafe")
        inputs.append(path)
    return job, *inputs

def run(args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, timeout=900, **kwargs)

def local_render(image, wav, output):
    cli = Path.home()/".local/bin/talkinghead"
    weights = Path.home()/".cache/ampixa_talkinghead/weights"
    if not cli.is_file() or not weights.is_dir() or not any(weights.iterdir()):
        raise RuntimeError("Existing local animator or cached weights unavailable; no installation attempted")
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1")
    run([cli, image, wav, "-o", output], env=env)

def process(folder, renderer=local_render):
    folder = Path(folder)
    if (folder/"result.json").exists():
        raise FileExistsError("Existing result preserved")
    if shutil.disk_usage(Path.home()).free < RESERVE+HEADROOM:
        raise RuntimeError("15 GB render reserve plus 0.5 GB working headroom required")
    job, image, audio = validate(folder)
    lock = folder/"render.lock"
    with lock.open("x") as f:
        f.write("Local director worker; do not remove active lock.")
    try:
        job, image, audio = validate(folder)
        if (folder/"result.json").exists() or (folder/"animation.mp4").exists():
            raise FileExistsError("Existing output preserved")
        attempt = Path(tempfile.mkdtemp(prefix="local_attempt_", dir=folder))
        with tempfile.TemporaryDirectory(prefix="crush-director-") as tmp:
            wav = Path(tmp)/"speech.wav"
            run(["ffmpeg","-nostdin","-v","error","-i",audio,"-vn","-ac","1","-ar","16000",wav])
            duration = float(probe(wav)["format"]["duration"])
            if abs(duration-float(job["duration"])) > .15:
                raise ValueError("Exact input audio timing mismatch")
            raw = attempt/"candidate.mp4"
            renderer(image, wav, raw)
            info = probe(raw)
            streams = [s for s in info["streams"] if s["codec_type"]=="video"]
            if len(streams)!=1:
                raise ValueError("Expected one video stream")
            length = min(float(info["format"]["duration"]),float(streams[0].get("duration", info["format"]["duration"])))
            if not math.isfinite(length) or not float(job["duration"]) <= length <= float(job["duration"])+.75:
                raise ValueError("Animation does not cover exact narration; no padding or stretching")
            run(["ffmpeg","-nostdin","-v","error","-xerror","-i",raw,"-map","0:v:0","-f","null","-"])
            validate(folder)
            dest = folder/"animation.mp4"
            if dest.exists():
                raise FileExistsError("Existing animation preserved")
            shutil.copyfile(raw,attempt/"checked.mp4")
            if digest(raw)!=digest(attempt/"checked.mp4"):
                raise ValueError("Copy hash mismatch")
            (attempt/"checked.mp4").rename(dest)
            result = {k:job[k] for k in ("job_id","scene_id","turn","part","speaker","script_sha256","audio_sha256","voice_identity")}
            result.update(status="rendered_pending_review",video=dest.name,video_sha256=digest(dest),duration=length,
                          mute_source_audio=True,publication_approved=False,backend="local_talkinghead",visual_review_required=True)
            atomic_json(folder/"result.json",result)
            return result
    finally:
        lock.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--shared-root",type=Path,default=Path(os.environ.get("CRUSH3D_SHARED_ROOT",str(ROOT))))
    g=p.add_mutually_exclusive_group()
    g.add_argument("--job")
    g.add_argument("--next",action="store_true")
    a=p.parse_args()
    root=a.shared_root/"Director_Queue"
    if not root.is_dir():
        p.error("Existing Director_Queue unavailable")
    if a.job and not re.fullmatch(r"[0-9a-f]{24}",a.job):
        p.error("Invalid job ID")
    results=[]
    folders=[root/a.job] if a.job else sorted(x.parent for x in root.glob("*/job.json"))
    for folder in folders:
        if (folder/"result.json").exists() or (folder/"render.lock").exists():
            results.append({"job_id":folder.name,"status":"existing_result_or_lock"});continue
        try:
            validate(folder)
            if a.job or a.next:
                try:
                    results.append(process(folder))
                except Exception as exc:
                    results.append({"job_id":folder.name,"status":"blocked","reason":str(exc)[:240]})
                break
            results.append({"job_id":folder.name,"status":"eligible"})
        except Exception as exc:
            results.append({"job_id":folder.name,"status":"blocked","reason":str(exc)[:240]})
            if a.job:break
    print(json.dumps({"jobs":results,"free_bytes":shutil.disk_usage(Path.home()).free,"publication_approved":False},indent=2))
    return 2 if (a.job or a.next) and not any(r["status"]=="rendered_pending_review" for r in results) else 0

if __name__=="__main__":
    raise SystemExit(main())

"""Optional Drive-backed handoff from V13.6 to Crush 3D.

Directed host shots are queued. Existing evidence and production
timelines are never modified by this module. No publishing or paid services.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid

HOSTS = {"karma", "anon", "justice"}
EXCHANGES = {"host_exchange", "competing_perspectives"}
DOCUMENTARY_SHOT_MAX_SECONDS = 30.0

def documentary_shot_requested(scene, seconds):
    """Only bounded, directed host exchanges use the optional animation queue."""
    direction = scene.get("direction") or {}
    mode = direction.get("presentation")
    if mode == "voiceover":
        return False
    return bool(direction and (mode == "animated_host" or scene.get("section_type") in EXCHANGES)
                and duration_allowed(seconds, DOCUMENTARY_SHOT_MAX_SECONDS))

def duration_allowed(seconds, max_seconds=None):
    seconds = float(seconds)
    return math.isfinite(seconds) and seconds > 0 and (
        max_seconds is None or seconds <= max_seconds)

def frame_count(duration, fps):
    if not duration_allowed(duration) or not math.isfinite(fps) or not 1 <= fps <= 60:
        raise ValueError("Invalid measured duration or FPS")
    return 4 * math.ceil(duration * fps / 4) + 1

def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def atomic_json(path, value):
    path = Path(path)
    tmp = path.with_name("." + path.name + "." + uuid.uuid4().hex)
    tmp.write_text(json.dumps(value, indent=2), encoding="utf-8")
    tmp.replace(path)

def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams",
                             "-show_format", "-of", "json", str(path)],
                            capture_output=True, text=True, check=True)
    return json.loads(result.stdout)

def export_jobs(project, parts, shared_root):
    """Copy only owned exact narration and approved reference stills.
    A complete job directory is published atomically after staging.
    """
    root = Path(shared_root).expanduser().resolve() / "Director_Queue"
    root.mkdir(parents=True, exist_ok=True)
    selected = (project.case_info.get("wardrobe") or {}).get("selected_set")
    report = {"status": "queued", "jobs": [], "skipped": [],
              "publication_approved": False}
    if not selected or selected.get("owner_approved") is not True:
        report["status"] = "awaiting_approved_references"
        return report
    from crushd_wardrobe import verify_set
    from production_fulfillment import voice_parts as expected_voice_parts
    verify_set(selected)
    expected = expected_voice_parts(project)
    episode = str(project.case_info.get("catalog_episode_id") or project.case_info.get("episode") or project.name)
    scene_map = {s["id"]: s for s in project.scenes
                 if s.get("direction") and (s.get("section_type") in EXCHANGES or s["direction"].get("presentation") == "animated_host")}
    for part in parts:
        scene = scene_map.get(part["scene_id"])
        if not scene:
            continue
        role = part["speaker"]
        if role not in HOSTS:
            continue
        turn = int(part["turn"])
        dialogue = scene.get("dialogue", [])
        if turn < 1 or turn > len(dialogue) or dialogue[turn-1]["speaker"] != role:
            raise ValueError("Voice and directed dialogue do not match")
        if expected.get((scene["id"], turn, int(part["part"]), role)) != part["script_sha256"]:
            raise ValueError("Voice part does not match the current script")
        duration = float(part["duration"])
        if not documentary_shot_requested(scene, duration):
            report["skipped"].append({"scene": scene["id"], "turn": turn,
                "part": part["part"], "reason": "Not a bounded directed host shot; retain exact audio as voiceover, never truncate"})
            continue
        asset = selected["assets"][role]
        ref = Path(asset["path"])
        audio = Path(part["path"])
        if ref.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            report["skipped"].append({"scene": scene["id"], "turn": turn,
                "reason": "Approved still reference required"})
            continue
        listener = dialogue[turn-2]["speaker"] if turn > 1 else None
        if listener == role:
            listener = None
        prompt = ("Preserve the exact reference face, wardrobe, hair, jewelry, studio, "
                  "and lighting. Natural restrained documentary delivery, accurate lip sync, "
                  "subtle nods and eye movements, stable medium close-up, no camera movement. "
                  + ("Respond naturally toward " + listener + "." if listener else
                     "Maintain the approved camera eyeline."))
        identity = {"episode": episode, "scene_id": scene["id"], "turn": turn,
                    "part": int(part["part"]), "speaker": role,
                    "script_sha256": part["script_sha256"], "audio_sha256": digest(audio),
                    "image_sha256": digest(ref), "duration": duration,
                    "prompt": prompt}
        if part.get("voice_identity"):
            identity["voice_identity"] = part["voice_identity"]
        job_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
        dest = root / job_id
        if not dest.exists():
            with tempfile.TemporaryDirectory(prefix=".stage-", dir=root) as stage:
                p = Path(stage)
                image_name = "reference" + ref.suffix.lower()
                audio_name = "voice" + audio.suffix.lower()
                shutil.copyfile(ref, p / image_name)
                shutil.copyfile(audio, p / audio_name)
                atomic_json(p / "job.json", {**identity, "job_id": job_id,
                            "schema_version": 1, "image": image_name, "audio": audio_name,
                            "private_only": True})
                try:
                    p.rename(dest)
                except OSError:
                    if not dest.is_dir():
                        raise
        report["jobs"].append({"job_id": job_id, "scene_id": scene["id"],
            "turn": turn, "part": int(part["part"]), "directory": str(dest)})
    if not report["jobs"]:
        report["status"] = "no_eligible_short_shots"
    elif report["skipped"]:
        report["status"] = "partially_queued"
    return report

def collect_final_mp4(out, log):
    out = Path(out).resolve()
    saved = []
    for line in Path(log).read_text(errors="replace").splitlines():
        marker = "Video file saved to Path: "
        if marker in line:
            saved.append(Path(line.split(marker, 1)[1].strip()))
    if not saved:
        raise ValueError("No final saved-video marker; all render outputs preserved")
    final = saved[-1].resolve()
    if not final.is_relative_to(out) or final.suffix.lower() != ".mp4" or not final.is_file():
        raise ValueError("Final logged MP4 unavailable; all render outputs preserved")
    return final

def run_job(folder, engine, preset, fps, *, max_seconds=None):
    """Colab worker: render one queued shot with the approved fast preset.
    Do not substitute a different model, trim narration or overwrite a receipt.
    """
    folder, engine, preset = map(lambda p: Path(p).resolve(), (folder, engine, preset))
    job = json.loads((folder / "job.json").read_text())
    if job["schema_version"] != 1 or job["job_id"] != folder.name or job["private_only"] is not True:
        raise ValueError("Invalid job")
    if (folder / "result.json").exists():
        return json.loads((folder / "result.json").read_text())
    standalone = job.get("kind") == "standalone_animation"
    if (job["speaker"] not in HOSTS and not (standalone and job["speaker"] == "standalone")) or not duration_allowed(job["duration"], max_seconds):
        raise ValueError("Unsupported shot or selected runtime limit exceeded")
    if not 1 <= fps <= 60:
        raise ValueError("Use the measured FPS of an approved reference animation")
    def checked_input(key, hash_key):
        name = job[key]
        if Path(name).name != name:
            raise ValueError("Invalid asset filename")
        path = folder / name
        if digest(path) != job[hash_key]:
            raise ValueError("Input changed after queueing")
        return path
    image = checked_input("image", "image_sha256")
    audio = checked_input("audio", "audio_sha256")
    if not (engine / "wgp.py").is_file():
        raise FileNotFoundError("Restore the approved Crush 3D runtime first")
    config = json.loads(preset.read_text())
    if not isinstance(config, dict):
        raise ValueError("Approved preset must be a settings object")
    lock = folder / "render.lock"
    with lock.open("x") as handle:
        handle.write("One worker only; inspect any abandoned lock before retrying.")
    try:
        with tempfile.TemporaryDirectory(prefix="crush3d-") as temp:
            work = Path(temp)
            wav = work / "voice.wav"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(audio),
                            "-ar", "16000", "-ac", "1", str(wav)], check=True)
            duration = float(probe(wav)["format"]["duration"])
            if abs(duration - float(job["duration"])) > 0.15 or not duration_allowed(duration, None if max_seconds is None else max_seconds + .02):
                raise ValueError("Measured audio differs from queued timing")
            frames = frame_count(duration, fps)
            config.update(image_start=str(image), image_refs=[str(image)], audio_guide=str(wav),
                          video_length=frames, sliding_window_size=81, prompt=job["prompt"])
            settings = work / "animation.json"
            atomic_json(settings, config)
            # Persistent attempt directory: never delete GPU output on QA failure.
            attempt = Path(tempfile.mkdtemp(prefix="render_attempt_", dir=folder))
            out = attempt / "output"
            out.mkdir()
            log_path = attempt / "render.log"
            cmd = [sys.executable, str(engine / "wgp.py"), "--process", str(settings),
                   "--profile", "5", "--fp16", "--attention", "sdpa", "--output-dir", str(out)]
            with log_path.open("w") as log:
                subprocess.run(cmd, cwd=engine, stdout=log, stderr=subprocess.STDOUT, check=True)
            final_clip = collect_final_mp4(out, log_path)
            info = probe(final_clip)
            if not any(s["codec_type"] == "video" for s in info["streams"]):
                raise ValueError("No video stream")
            actual = float(info["format"]["duration"])
            if actual < duration or actual > duration + 0.75:
                raise ValueError("Rendered duration does not match dialogue")
            # Keep the original voice in V13; mute duplicate audio during editing.
            dest = folder / "animation.mp4"
            if dest.exists():
                raise FileExistsError("Existing animation preserved")
            tmp = folder / ".animation.pending.mp4"
            shutil.copyfile(final_clip, tmp)
            if digest(tmp) != digest(final_clip):
                raise ValueError("Output copy hash mismatch")
            subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(tmp),"-map","0:v:0","-f","null","-"],check=True)
            tmp.replace(dest)
            result = {"job_id": job["job_id"], "status": "rendered_pending_review",
                      "scene_id": job["scene_id"], "turn": job["turn"], "part": job["part"],
                      "speaker": job["speaker"], "script_sha256": job["script_sha256"],
                      "audio_sha256": job["audio_sha256"], "video": dest.name,
                      "video_sha256": digest(dest), "duration": actual,
                      "mute_source_audio": True, "publication_approved": False}
            atomic_json(folder / "result.json", result)
            return result
    finally:
        lock.unlink(missing_ok=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared-root", required=True, type=Path)
    parser.add_argument("--engine", required=True, type=Path)
    parser.add_argument("--preset", required=True, type=Path)
    parser.add_argument("--fps", required=True, type=float)
    parser.add_argument("--max-jobs", type=int, default=1, help="Bounded sequential queue batch; no paid providers.")
    parser.add_argument("--max-seconds",type=float,help="Optional operator-selected runtime safety bound; no default duration cap.")
    args = parser.parse_args()
    if args.max_seconds is not None and not duration_allowed(args.max_seconds):
        parser.error("--max-seconds must be finite and positive")
    if not 1 <= args.max_jobs <= 100:
        parser.error("--max-jobs must be between 1 and 100")
    attempted = 0
    results = []
    for job in sorted((args.shared_root / "Director_Queue").glob("*/job.json")):
        if job.parent.name.startswith(".") or (job.parent / "render.lock").exists():
            continue
        if (job.parent / "result.json").exists():
            continue
        attempted += 1
        try:
            result = run_job(job.parent, args.engine, args.preset, args.fps,max_seconds=args.max_seconds)
            results.append(result)
        except Exception as exc:
            # Preserve all source inputs; do not silently overwrite failed logs
            # or loop indefinitely on the same GPU failure.
            results.append({"job_id":job.parent.name,"status":"blocked","error":str(exc)[:400]})
            print(json.dumps(results,indent=2),flush=True)
            return 2
        print(json.dumps(result, indent=2),flush=True)
        if attempted >= args.max_jobs:
            break
    print(json.dumps({"attempted":attempted,"results":results,"publication_approved":False},indent=2),flush=True)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

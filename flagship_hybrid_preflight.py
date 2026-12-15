"""CPU-safe hybrid engine preflight and verified media handoff."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

def preflight():
    root = Path(os.environ.get("UNREAL_ROOT", str(Path.home() / "UnrealEngine/5.9.0")))
    editor = next((p for p in root.glob("**/Engine/Binaries/Linux/UnrealEditor") if os.access(p, os.X_OK)), None)
    return {"unreal_editor": str(editor) if editor else None,
            "tools": {n: shutil.which(n) for n in ("blender", "usdcat", "ffmpeg", "ffprobe", "vulkaninfo", "nvidia-smi")},
            "gpu_runtime_verified": False, "paid_compute_authorized": False}

def receipt(path, destination):
    path, destination = Path(path).resolve(), Path(destination).resolve()
    if path == destination or not path.is_file() or not path.stat().st_size:
        raise ValueError("Missing media or invalid receipt destination")
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], timeout=60))
    if float(probe["format"].get("duration", 0)) <= 0 or not any(s.get("codec_type") == "video" for s in probe.get("streams", [])):
        raise ValueError("Invalid video")
    result = {"path": str(path), "sha256": digest.hexdigest(), "duration": float(probe["format"]["duration"]), "status": "MEDIA_VERIFIED", "publication_approved": False}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=destination.parent, delete=False) as f:
        json.dump(result, f, indent=2)
        temp = f.name
    os.replace(temp, destination)
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--media")
    parser.add_argument("--receipt")
    args = parser.parse_args()
    if bool(args.media) != bool(args.receipt):
        parser.error("Provide both --media and --receipt")
    print(json.dumps(receipt(args.media, args.receipt) if args.media else preflight(), indent=2))

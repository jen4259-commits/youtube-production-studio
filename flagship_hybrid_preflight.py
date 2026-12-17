"""CPU-safe hybrid engine preflight and verified media handoff."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

UNREAL_VERSION = "5.9.0"
LIGHTNING_STUDIO = Path("/teamspace/studios/this_studio")
UNREAL_EDITOR_RELATIVE = Path("Engine/Binaries/Linux/UnrealEditor")


def resolve_unreal_editor(*, home=None, studio_root=LIGHTNING_STUDIO, environ=None):
    """Discover an executable without switching compute or starting the editor."""
    env = os.environ if environ is None else environ
    if "UNREAL_ROOT" in env:
        value = env["UNREAL_ROOT"].strip()
        roots = [Path(value).expanduser()] if value else []
    else:
        home = Path.home() if home is None else Path(home)
        roots = [Path(studio_root) / "UnrealEngine" / UNREAL_VERSION,
                 home / "UnrealEngine" / UNREAL_VERSION]
    for root in roots:
        if not root.is_absolute():
            continue
        candidates = [root / "EngineInstall" / UNREAL_EDITOR_RELATIVE,
                      root / UNREAL_EDITOR_RELATIVE]
        if "UNREAL_ROOT" in env:
            candidates.extend(sorted(root.glob("*/Engine/Binaries/Linux/UnrealEditor")))
        for candidate in dict.fromkeys(candidates):
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return candidate
    return None


def preflight():
    editor = resolve_unreal_editor()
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
    parser.add_argument("--unreal-editor", action="store_true", help="Print the executable for the CPU stage launcher")
    args = parser.parse_args()
    if args.unreal_editor:
        if args.media or args.receipt:
            parser.error("--unreal-editor cannot be combined with media verification")
        editor = resolve_unreal_editor()
        if editor is None:
            parser.error("UnrealEditor not found; set UNREAL_ROOT or pass UE to the stage launcher")
        print(editor)
        raise SystemExit(0)
    if bool(args.media) != bool(args.receipt):
        parser.error("Provide both --media and --receipt")
    print(json.dumps(receipt(args.media, args.receipt) if args.media else preflight(), indent=2))

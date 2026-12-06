"""Local podcast derivative from a verified master; never uploads or alters source media."""
from __future__ import annotations
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from delivery_tools import sha256, verify_receipt

def audio_duration(path):
    probe = shutil.which("ffprobe")
    if not probe:
        raise ValueError("ffprobe is required.")
    result = subprocess.run([probe, "-v", "error", "-show_entries",
        "format=duration:stream=codec_type", "-of", "json", str(path)],
        check=True, capture_output=True, text=True, timeout=30)
    data = json.loads(result.stdout)
    duration = float(data.get("format", {}).get("duration", 0))
    if not math.isfinite(duration) or duration <= 0 or {s.get("codec_type") for s in data.get("streams", [])} != {"audio"}:
        raise ValueError("Podcast must contain audio only and a valid duration.")
    return duration

def export_podcast(project, master):
    """Produce an MP3 and checksum receipt; show notes/artwork require editorial approval."""
    master = Path(master).resolve()
    if not project.case_info.get("captions_reviewed"):
        raise ValueError("Review the master captions before preparing podcast derivatives.")
    info = verify_receipt(project, master)
    digest = sha256(master)
    root = project.root / "output" / "podcasts"
    root.mkdir(parents=True, exist_ok=True)
    destination = root / digest
    if destination.exists():
        record = json.loads((destination / "receipt.json").read_text(encoding="utf-8"))
        audio = destination / "episode.mp3"
        if record.get("master_sha256") != digest or record.get("audio_sha256") != sha256(audio):
            raise ValueError("Existing podcast package failed verification; retained unchanged.")
        if abs(audio_duration(audio) - info["duration"]) > 1.5:
            raise ValueError("Existing podcast duration does not match the master.")
        return destination
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ValueError("ffmpeg is required.")
    with tempfile.TemporaryDirectory(prefix=".podcast-", dir=root) as working:
        package = Path(working) / "package"
        package.mkdir()
        audio = package / "episode.mp3"
        subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-n",
            "-i", str(master), "-map", "0:a:0", "-vn", "-c:a", "libmp3lame",
            "-b:a", "192k", "-map_metadata", "-1", str(audio)], check=True)
        duration = audio_duration(audio)
        if abs(duration - info["duration"]) > 1.5 or sha256(master) != digest:
            raise ValueError("Podcast duration or source verification failed.")
        subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", str(audio),
            "-f", "null", "-"], check=True)
        record = {"status": "local_audio_verified_review_required",
                  "master_sha256": digest, "audio_sha256": sha256(audio),
                  "duration_seconds": duration, "title": project.name,
                  "show_notes_reviewed": False, "artwork_reviewed": False,
                  "publication_approved": False, "remote_id": None}
        (package / "receipt.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        if destination.exists():
            raise FileExistsError(destination)
        os.rename(package, destination)
    return destination

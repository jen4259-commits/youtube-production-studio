"""Fail-closed audiovisual artifact validation."""
import json, subprocess, hashlib, math
from pathlib import Path
def validate_media(path, require_video=True, require_audio=True):
    p=Path(path)
    if not p.is_file() or p.is_symlink() or not p.stat().st_size:
        raise ValueError("Missing or invalid artifact")
    result=subprocess.run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(p.resolve())],capture_output=True,check=True,timeout=60)
    data=json.loads(result.stdout)
    duration=float(data["format"]["duration"])
    if not math.isfinite(duration) or duration<=0: raise ValueError("Invalid duration")
    types={s["codec_type"] for s in data["streams"]}
    if require_video and "video" not in types: raise ValueError("Video missing")
    if require_audio and "audio" not in types: raise ValueError("Audio missing")
    with p.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    return {"sha256":digest,"duration":duration,"bytes":p.stat().st_size,"streams":sorted(types)}

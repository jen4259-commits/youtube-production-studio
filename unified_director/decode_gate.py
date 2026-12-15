import hashlib
import json
import math
import subprocess
from pathlib import Path

def verify(path, expected_sha256, tolerance=.05):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or not p.stat().st_size:
        raise ValueError("Missing media")
    def digest():
        with p.open("rb") as f:
            return hashlib.file_digest(f,"sha256").hexdigest()
    if digest()!=expected_sha256:
        raise ValueError("Checksum mismatch")
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_entries","stream=codec_type,start_time,duration,nb_read_frames","-of","json",str(p)],timeout=600))
    streams={s["codec_type"]:s for s in data["streams"] if s["codec_type"] in ("audio","video")}
    if set(streams)!={"audio","video"}:
        raise ValueError("Missing required streams")
    durations=[float(s["duration"]) for s in streams.values()]
    starts=[float(s["start_time"]) for s in streams.values()]
    if not all(math.isfinite(x) for x in durations+starts) or min(durations)<=0:
        raise ValueError("Invalid timing")
    if not math.isfinite(tolerance) or not 0<=tolerance<=.05:
        raise ValueError("Invalid tolerance")
    if abs(durations[0]-durations[1])>tolerance or abs(starts[0]-starts[1])>tolerance:
        raise ValueError("Stream timing mismatch")
    if any(int(s["nb_read_frames"])<=0 for s in streams.values()):
        raise ValueError("Empty stream")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(p),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True,timeout=600)
    if digest()!=expected_sha256:
        raise ValueError("Media changed during validation")
    return {"sha256":expected_sha256,"streams":streams,"full_decode":True,"visual_sync_verified":False}

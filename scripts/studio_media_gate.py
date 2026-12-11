"""Fail-closed media contract for local and mounted-Drive production outputs."""
from __future__ import annotations
import argparse
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile

class MediaRejected(RuntimeError):
    """No valid success receipt can be issued."""

STREAMS = {"video": ("video",), "audio": ("audio",), "av": ("video", "audio")}
STAGES = {"colab": "video", "hud": "video", "drip": "video", "audio": "audio", "master": "av"}

def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for data in iter(lambda: f.read(1024 * 1024), b""):
            h.update(data)
    return h.hexdigest()

def fingerprint(path):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise MediaRejected("missing or nonregular media: " + str(p))
    s = p.stat()
    if s.st_size <= 0:
        raise MediaRejected("empty media")
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def positive(value):
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) and n > 0 else None

def inspect_media(path, kind):
    if kind not in STREAMS:
        raise MediaRejected("unknown stream contract")
    p = Path(path)
    before = fingerprint(p)
    try:
        digest = sha256(p)
        raw = subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p.resolve())],
            check=True, capture_output=True, text=True, timeout=90)
        info = json.loads(raw.stdout)
        duration = positive(info.get("format", {}).get("duration"))
        if duration is None:
            raise MediaRejected("missing or nonpositive container duration")
        selected = []
        for typ in STREAMS[kind]:
            candidates = [s for s in info.get("streams", []) if s.get("codec_type") == typ
                          and not s.get("disposition", {}).get("attached_pic")]
            if not candidates:
                raise MediaRejected("missing required stream: " + typ)
            stream = candidates[0]
            if not stream.get("codec_name") or stream["codec_name"] == "unknown":
                raise MediaRejected("unknown codec")
            if typ == "video" and (not positive(stream.get("width")) or not positive(stream.get("height"))):
                raise MediaRejected("invalid video dimensions")
            if typ == "audio" and (not positive(stream.get("sample_rate")) or not positive(stream.get("channels"))):
                raise MediaRejected("invalid audio stream")
            sd = stream.get("duration")
            if sd not in (None, "N/A") and positive(sd) is None:
                raise MediaRejected("nonpositive stream duration")
            selected.append({"index": int(stream["index"]), "type": typ, "codec": stream["codec_name"]})
        maps = [arg for stream in selected for arg in ("-map", "0:" + str(stream["index"]))]
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "2",
                        "-i", str(p.resolve()), *maps, "-f", "null", "-"],
                       check=True, capture_output=True, timeout=7200)
        if fingerprint(p) != before or not hmac.compare_digest(sha256(p), digest):
            raise MediaRejected("media changed during validation")
        return {"filename": p.name, "kind": kind, "bytes": before[2], "sha256": digest,
                "duration_seconds": duration, "streams": selected}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as e:
        raise MediaRejected("media validation failed: " + str(e)[:500]) from e

def atomic_new_json(path, data):
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise MediaRejected("receipt already exists")
    fd, temp = tempfile.mkstemp(prefix=".media-receipt-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.link(temp, path)
    finally:
        os.unlink(temp)

def issue(stage, path, receipt, *, expected_duration=None):
    if stage not in STAGES:
        raise MediaRejected("unregistered media stage")
    facts = inspect_media(path, STAGES[stage])
    if expected_duration is not None and (positive(expected_duration) is None or abs(facts["duration_seconds"] - expected_duration) > 0.25):
        raise MediaRejected("render duration differs from requested picture lock")
    result = {"schema_version": 1, "stage": stage, "status": "technical_media_verified",
              "publication_approved": False, "media": facts}
    atomic_new_json(receipt, result)
    return result

def verify(stage, path, receipt):
    if stage not in STAGES:
        raise MediaRejected("unregistered media stage")
    try:
        rp = Path(receipt)
        if rp.is_symlink() or not rp.is_file():
            raise MediaRejected("missing receipt")
        data = json.loads(rp.read_text(encoding="utf-8"))
        if (data["schema_version"] != 1 or data["stage"] != stage or
                data["status"] != "technical_media_verified" or data["publication_approved"] is not False):
            raise MediaRejected("invalid receipt contract")
        recorded = data["media"]
        if not re.fullmatch(r"[0-9a-f]{64}", recorded["sha256"]):
            raise MediaRejected("invalid SHA-256")
        actual = inspect_media(path, STAGES[stage])
        if actual != recorded:
            raise MediaRejected("receipt mismatch")
        return data
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise MediaRejected("invalid receipt: " + str(e)[:500]) from e

def run_producer(stage, path, receipt, argv, *, expected_duration=None):
    p, r = Path(path), Path(receipt)
    if stage not in STAGES or not argv:
        raise MediaRejected("stage and producer command required")
    if p.exists() or p.is_symlink() or r.exists() or r.is_symlink():
        raise MediaRejected("fresh output and receipt required")
    # Producer output is not our completion status; only validation grants that.
    with tempfile.TemporaryFile() as log:
        try:
            subprocess.run(argv, check=True, stdout=log, stderr=log, timeout=7200)
        except (OSError, subprocess.SubprocessError) as e:
            raise MediaRejected("producer failed; output retained, no receipt") from e
    return issue(stage, p, r, expected_duration=expected_duration)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("issue", "verify", "run"):
        p = sub.add_parser(action)
        p.add_argument("stage", choices=STAGES)
        p.add_argument("media", type=Path)
        p.add_argument("receipt", type=Path)
        if action == "run":
            p.add_argument("argv", nargs=argparse.REMAINDER)
    a = parser.parse_args()
    try:
        if a.action == "run":
            argv = a.argv[1:] if a.argv[:1] == ["--"] else a.argv
            result = run_producer(a.stage, a.media, a.receipt, argv)
        elif a.action == "issue":
            result = issue(a.stage, a.media, a.receipt)
        else:
            result = verify(a.stage, a.media, a.receipt)
        print(json.dumps(result, indent=2))
        return 0
    except MediaRejected as e:
        print(json.dumps({"status": "blocked", "error": str(e), "publication_approved": False}))
        return 2

if __name__ == "__main__":
    raise SystemExit(main())

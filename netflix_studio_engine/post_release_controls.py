"""Local post-release integrity receipts; no automatic publication or CDN changes."""
from __future__ import annotations
import math
import re
import sqlite3
from pathlib import Path
from .enterprise_foundation import media_proof, sha256_file

def verify_hls(playlist, expected=None):
    """Check a finite, local media playlist and referenced segment bytes.
    Does not certify decode quality, adaptive playback, encryption or live streams.
    """
    p=Path(playlist).resolve(strict=True)
    lines=p.read_text(encoding="utf-8-sig").splitlines()
    if not lines or lines[0].strip()!="#EXTM3U":
        raise ValueError("Not an HLS playlist")
    if "#EXT-X-ENDLIST" not in [s.strip() for s in lines]:
        raise ValueError("Only finalized local media playlists supported")
    segments={}
    pending=None
    duration=0.0
    for raw in lines[1:]:
        line=raw.strip()
        if not line:
            continue
        if line.startswith("#EXTINF:"):
            if pending is not None:
                raise ValueError("Missing segment URI")
            pending=float(line[8:].split(",",1)[0])
            if not math.isfinite(pending) or pending<=0:
                raise ValueError("Invalid segment duration")
        elif line.startswith(("#EXT-X-KEY:", "#EXT-X-MAP:", "#EXT-X-BYTERANGE:", "#EXT-X-STREAM-INF:", "#EXT-X-PART:")):
            raise ValueError("Unsupported playlist feature")
        elif line.startswith("#"):
            continue
        else:
            if pending is None or not re.fullmatch(r"[A-Za-z0-9_.-]+\.(ts|aac|m4s|mp4)",line):
                raise ValueError("Unsupported or unsafe segment URI")
            item=(p.parent/line).resolve(strict=True)
            if item.parent!=p.parent or not item.is_file() or not item.stat().st_size or line in segments:
                raise ValueError("Invalid or repeated local segment")
            segments[line]=sha256_file(item)
            duration+=pending
            pending=None
    if pending is not None or not segments:
        raise ValueError("Incomplete playlist")
    digest=sha256_file(p)
    if expected is not None and (expected.get("playlist_sha256")!=digest or expected.get("segments")!=segments):
        raise ValueError("Release bytes differ from expected receipt")
    return {"status":"LOCAL_INTEGRITY_ONLY","playlist_sha256":digest,"segments":segments,
            "duration_seconds":duration,"playback_verified":False,"publication_authorized":False}

def record_release(db, episode, version, master, minimum_seconds, parent_version=None):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",episode) or not re.fullmatch(r"v[0-9]+(?:\.[0-9]+){0,3}",version):
        raise ValueError("Invalid release identifiers")
    proof=media_proof(master,minimum_seconds)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("""CREATE TABLE IF NOT EXISTS release_versions(
        episode TEXT NOT NULL, version TEXT NOT NULL, sha256 TEXT NOT NULL,
        parent_version TEXT, status TEXT NOT NULL CHECK(status='REVIEW'),
        PRIMARY KEY(episode,version),
        FOREIGN KEY(episode,parent_version) REFERENCES release_versions(episode,version))""")
    with db:
        db.execute("INSERT INTO release_versions VALUES(?,?,?,?,'REVIEW')",
                   (episode,version,proof["sha256"],parent_version))
    return {"episode":episode,"version":version,"parent_version":parent_version,
            "proof":proof,"status":"REVIEW","publication_authorized":False}

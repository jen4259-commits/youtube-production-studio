"""Local, review-only short-form planning from already transcribed source footage."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

PLATFORMS = ("youtube_shorts", "tiktok", "instagram_reels", "facebook_reels")

def _ms(value):
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError("Invalid source timestamp")
    return round(value * 1000)

def _stamp(ms):
    seconds, ms = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"

def clip_captions(cues, start, end):
    """Rebase source cues to a clip; do not invent speech or extend outside it."""
    lo, hi = _ms(start), _ms(end)
    if hi <= lo:
        raise ValueError("Empty clip")
    result = []
    for cue in cues:
        a, b = max(lo, _ms(cue["start"])), min(hi, _ms(cue["end"]))
        text = str(cue["text"]).strip()
        if a < b and text:
            result.append((a-lo, b-lo, text))
    result.sort()
    return "\n\n".join(f"{i}\n{_stamp(a)} --> {_stamp(b)}\n{text}"
                       for i, (a,b,text) in enumerate(result,1)) + ("\n" if result else "")

def plan_candidates(media, selected, episode_title, limit=4):
    """Accept real editorial source windows, not arbitrary percentages of the master."""
    records = {(str(row["path"]), str(row["url"])): row for row in media}
    result = []
    used = {}
    for segment in selected:
        key = (str(segment["path"]), str(segment["url"]))
        row = records.get(key)
        if not row or not row.get("sha256") or not row.get("cues"):
            continue
        start = _ms(segment["source_start"])
        end = start + _ms(segment["duration"])
        if not 15000 <= end-start <= 60000 or end > _ms(row["duration"]):
            continue
        source_hash = row["sha256"]
        if any(start < b and end > a for a,b in used.get(source_hash, [])):
            continue
        captions = clip_captions(row["cues"], start/1000, end/1000)
        if not captions.strip():
            continue
        ident = hashlib.sha256(f"{source_hash}:{start}:{end}".encode()).hexdigest()[:20]
        result.append({
            "id": ident, "source_path": key[0], "source_url": key[1],
            "source_title": row.get("title", ""), "source_sha256": source_hash,
            "start_ms": start, "end_ms": end, "captions_srt": captions,
            "title": f"{episode_title} | Evidence excerpt {len(result)+1}",
            "description": "Source footage excerpt for editorial review. Verify context and attribution before release.",
            "tags": ["JiN-Xd Productions", "case documentary"],
            "platforms": {p: {"status": "not_exported", "remote_id": None} for p in PLATFORMS},
            "caption_reviewed": False, "rights_reviewed": False,
            "editorial_reviewed": False, "status": "candidate_private"
        })
        used.setdefault(source_hash, []).append((start,end))
        if len(result) >= limit:
            break
    return result

def save_candidate_plan(directory, candidates):
    """Versioned by content. No existing file is replaced with different content."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"schema": 1, "private_only": True, "candidates": candidates},
                         ensure_ascii=False, sort_keys=True, indent=2)
    digest = hashlib.sha256(payload.encode()).hexdigest()
    dest = directory / f"short_candidates_{digest[:20]}.json"
    if dest.exists():
        if dest.read_text(encoding="utf-8") != payload:
            raise ValueError("Candidate plan conflicts with existing file")
        return dest
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as f:
        temp = Path(f.name)
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    try:
        try:
            os.link(temp, dest)
        except FileExistsError:
            if dest.read_text(encoding="utf-8") != payload:
                raise ValueError("Candidate plan conflicts with existing file")
    finally:
        temp.unlink(missing_ok=True)
    return dest

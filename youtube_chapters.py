"""Generate YouTube chapter metadata from a verified final edit."""
from __future__ import annotations
import math
import re

def timestamp(seconds):
    n = int(seconds)
    h, rem = divmod(n, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

def build_chapters(project, duration, master_sha256):
    from crushd_retention import timeline_map
    duration = float(duration)
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid master duration")
    if abs(float(project.total_duration()) - duration) > 1.5:
        raise ValueError("Master and timeline duration differ")
    rows = timeline_map(project)["rows"]
    chapters = [(0, "Introduction")]
    seen = set()
    for row in rows:
        kind = row["kind"]
        scene = row.get("scene_id")
        if not scene or scene in seen or kind == "visual_gap":
            continue
        seen.add(scene)
        start = int(row["start"])
        label = re.sub(r"\s+", " ", str(row.get("title") or kind.replace("_", " "))).strip()
        label = label.replace("<", "(").replace(">", ")")[:100]
        if not label or start < 0 or start >= duration:
            continue
        if start == 0:
            chapters[0] = (0, label)
        elif start - chapters[-1][0] >= 10 and duration - start >= 10:
            chapters.append((start, label))
    if len(chapters) < 3 or duration - chapters[-1][0] < 10:
        chapters = []
    lines = [f"{timestamp(t)} {label}" for t, label in chapters]
    block = "\n".join(lines)
    return {"master_sha256": master_sha256, "duration_seconds": duration,
            "chapters": [{"start_seconds": t, "title": label} for t, label in chapters],
            "description_chapters": block,
            "pinned_comment_draft": "Jump to a chapter:\n" + block if block else "",
            "source_index": [r for r in rows if r.get("source_url")],
            "reviewed": False}

def verified_chapters(project):
    from delivery_tools import verify_receipt, sha256
    master = project.root / "output" / "final_video.mp4"
    info = verify_receipt(project, master)
    return build_chapters(project, info["duration"], sha256(master))

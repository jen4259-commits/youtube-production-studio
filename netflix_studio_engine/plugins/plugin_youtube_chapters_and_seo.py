#!/usr/bin/env python3
"""
JiN-Xd Adaptive Plugin: YouTube Chapter Generator + Law&Crime SEO & Debate Trigger Packager
Rules: N57 (Auto YouTube Chapters), N98 (SEO Metadata Packager), L74 (Pinned-Comment Debate Trigger).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

SRT_TIME_RE = re.compile(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->")


def fmt_yt_ts(sec: float) -> str:
    total = int(sec)
    m, s = divmod(total, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def build_chapters_from_srt(srt_path: Path, ep_id: str, case_title: str) -> Dict[str, Any]:
    raw = srt_path.read_text(encoding="utf-8", errors="ignore")
    times = []
    for m in SRT_TIME_RE.finditer(raw):
        h, mn, s, ms = map(int, m.groups())
        times.append(h * 3600 + mn * 60 + s + ms / 1000.0)
    total_dur = max(times) if times else 1800.0

    # Law&Crime 5-Act Documentary Chapter Cadence
    act_defs = [
        (0.0, "Cold Open: The Record & The Stakes"),
        (0.06, "Act 1: What Happened on Camera & Dispatch"),
        (0.28, "Act 2: The Official Narrative vs. The Evidence"),
        (0.54, "Act 3: Governing Law, Policy & Precedent"),
        (0.76, "Act 4: Accountability, Sworn Record & Ruling"),
        (0.92, "Act 5: Aftermath & Every Story Has Another Side"),
    ]
    chapters = [{"timestamp": fmt_yt_ts(total_dur * frac), "label": label} for frac, label in act_defs]
    chapter_block = "\n".join(f"{c['timestamp']} {c['label']}" for c in chapters)

    pinned_comment = (
        f"{ep_id} — {case_title}\n\n"
        "Jury question: Based strictly on the filings, footage, and governing law in this record, "
        "did the official justification hold up—YES or NO, and which exact timestamp sealed it for you?\n\n"
        "Drop the next public-record case you want Karma, Justice, and Anon to pull from the archives. "
        "Every story has another side."
    )

    out_path = srt_path.parent / f"{ep_id}_YOUTUBE_CHAPTERS_AND_SEO.json"
    payload = {
        "status": "PASS",
        "episode_id": ep_id,
        "case_title": case_title,
        "estimated_duration_min": round(total_dur / 60.0, 2),
        "youtube_chapters_text": chapter_block,
        "chapters": chapters,
        "pinned_debate_comment": pinned_comment,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    payload["output_json"] = str(out_path)
    return payload


def main() -> int:
    ap = argparse.ArgumentParser(description="JiN-Xd YouTube Chapters & Law&Crime SEO Plugin")
    ap.add_argument("--srt", required=True)
    ap.add_argument("--ep", required=True)
    ap.add_argument("--title", default="Public Record Case Documentary")
    args = ap.parse_args()
    print(json.dumps(build_chapters_from_srt(Path(args.srt), args.ep.upper(), args.title), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

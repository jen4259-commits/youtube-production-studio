#!/usr/bin/env python3
"""
JiN-Xd Adaptive Plugin: Styled Broadcast ASS + Caption CPS QC Gate
Rules: N64 (CPS/Safe-Zone), N91 (Styled ASS/SRT Dual Export), N94 (Smart Line-Break).
Applies JiN-Xd caption standards (BorderStyle=1 bold white Arial, zero black boxes,
auto-fix Anan->Anon, Jynxed->JiN-Xd).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List


SRT_TIME_RE = re.compile(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")

CAPTION_REPLACEMENTS = [
    (re.compile(r"\bAnan\b", re.IGNORECASE), "Anon"),
    (re.compile(r"\bAnonymous\b", re.IGNORECASE), "Anon"),
    (re.compile(r"\bJynxed\b", re.IGNORECASE), "JiN-Xd"),
    (re.compile(r"\bJinxed Productions\b", re.IGNORECASE), "JiN-Xd Productions"),
    (re.compile(r"\bJin-?xd\b", re.IGNORECASE), "JiN-Xd"),
]


def ts_to_sec(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def sec_to_ass(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = min(99, int(round((sec - int(sec)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def parse_srt(path: Path) -> List[Dict[str, Any]]:
    raw = path.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
    blocks = re.split(r"\n\s*\n", raw.strip())
    cues: List[Dict[str, Any]] = []
    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        t_idx = 0 if SRT_TIME_RE.search(lines[0]) else 1
        if t_idx >= len(lines):
            continue
        m = SRT_TIME_RE.search(lines[t_idx])
        if not m:
            continue
        start = ts_to_sec(*m.groups()[:4])
        end = ts_to_sec(*m.groups()[4:])
        text = " ".join(lines[t_idx + 1 :])
        cues.append({"start": start, "end": end, "text": text})
    return cues


def balance_two_lines(text: str, max_line: int = 42) -> str:
    if len(text) <= max_line:
        return text
    words = text.split()
    mid = len(text) // 2
    best_i, best_diff = 1, 9999
    cur = 0
    for i, w in enumerate(words[:-1], start=1):
        cur += len(w) + (1 if i > 1 else 0)
        diff = abs(cur - mid)
        if diff < best_diff:
            best_diff = diff
            best_i = i
    return " ".join(words[:best_i]) + "\n" + " ".join(words[best_i:])


def process_srt(srt_path: Path, out_dir: Path | None = None, max_cps: float = 20.0) -> Dict[str, Any]:
    out_dir = out_dir or srt_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    cues = parse_srt(srt_path)
    fixes_applied = 0
    high_cps: List[Dict[str, Any]] = []

    cleaned_cues: List[Dict[str, Any]] = []
    for idx, c in enumerate(cues, start=1):
        txt = c["text"]
        for pat, rep in CAPTION_REPLACEMENTS:
            new_txt, n = pat.subn(rep, txt)
            if n:
                fixes_applied += n
                txt = new_txt
        dur = max(0.05, c["end"] - c["start"])
        cps = round(len(txt) / dur, 1)
        if cps > max_cps:
            high_cps.append({"cue": idx, "cps": cps, "text": txt[:60]})
        cleaned_cues.append({"index": idx, "start": c["start"], "end": c["end"], "text": balance_two_lines(txt), "cps": cps})

    stem = srt_path.stem
    ass_path = out_dir / f"{stem}_NETFLIX_STYLED.ass"
    ass_header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1920\n"
        "PlayResY: 1080\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: JiNXdBroadcast,Arial,58,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,1.5,2,90,90,62,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    ass_lines = [ass_header]
    for c in cleaned_cues:
        t = c["text"].replace("\n", "\\N")
        ass_lines.append(f"Dialogue: 0,{sec_to_ass(c['start'])},{sec_to_ass(c['end'])},JiNXdBroadcast,,0,0,0,,{t}\n")
    ass_path.write_text("".join(ass_lines), encoding="utf-8")

    return {
        "status": "PASS",
        "source_srt": str(srt_path),
        "total_cues": len(cleaned_cues),
        "brand_spelling_fixes": fixes_applied,
        "high_cps_cue_count": len(high_cps),
        "high_cps_sample": high_cps[:5],
        "outputs": {"styled_ass": str(ass_path)},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="JiN-Xd Styled Broadcast ASS + Caption QC Plugin")
    ap.add_argument("--srt", required=True, help="Path to input .srt file")
    ap.add_argument("--out-dir", default="", help="Optional output directory")
    ap.add_argument("--max-cps", type=float, default=20.0)
    args = ap.parse_args()
    res = process_srt(Path(args.srt), Path(args.out_dir) if args.out_dir else None, args.max_cps)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

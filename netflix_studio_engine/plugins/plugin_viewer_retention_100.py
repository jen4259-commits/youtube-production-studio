"""JiN-Xd Plugin: Top 100 Enterprise Viewer Retention & Documentary Pacing Engine (Rules 401-500).

Enforces cold-open latency, pattern-interrupt cadence, J/L-cut psychoacoustic configs,
zero premature goodbye cues, Clear-HUD readability, Shorts 9:16 saliency loop readiness,
binge next-episode bridges, and FFmpeg silence/duration retention audits.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

ENGINE_DIR = Path(__file__).resolve().parent.parent
SPEC_PATH = ENGINE_DIR / "RETENTION_100_SPEC.json"

EARLY_GOODBYE_RE = re.compile(
    r"\b(thanks for watching|thank you for watching|see you in the next|see you next time|until next time|peace out|bye everyone|that's all for today)\b",
    re.I,
)
SPOILER_TITLE_RE = re.compile(
    r"\b(sentenced to life|sentenced to death|found guilty|acquitted|million settlement|convicted of murder)\b",
    re.I,
)


def load_retention_spec() -> Dict[str, Any]:
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


def status_summary() -> Dict[str, Any]:
    spec = load_retention_spec()
    rules = spec.get("rules", [])
    counts = Counter(r.get("status", "PENDING") for r in rules)
    return {
        "spec_name": spec.get("spec_name"),
        "rule_range": spec.get("rule_range"),
        "total_rules": len(rules),
        "status_counts": dict(counts),
        "pillars": spec.get("pillars", []),
        "paid_cloud_spend_usd": 0.0,
    }


def build_retention_ffmpeg_filters(mode: str = "master") -> Dict[str, str]:
    """Return hardened FFmpeg filter strings for zero-cost retention finishing."""
    audio_chain = (
        "silenceremove=start_periods=1:start_duration=0.08:start_threshold=-42dB,"
        "highpass=f=80,"
        "equalizer=f=2800:width_type=q:width=1.2:g=2.0,"
        "loudnorm=I=-14.0:TP=-1.0:LRA=7"
    )
    if mode == "short_9x16":
        video_chain = "hqdn3d=1.2:1.2:2.5:2.5,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"
    else:
        video_chain = "hqdn3d=1.2:1.2:2.5:2.5,setsar=1"
    return {
        "mode": mode,
        "audio_filter": audio_chain,
        "video_filter": video_chain,
        "j_cut_overlap_sec": "0.40",
        "l_cut_tail_sec": "0.35",
    }


def audit_script_retention(
    title: str,
    segments: List[Dict[str, Any]],
    chapters: Optional[List[str]] = None,
    has_next_ep_bridge: bool = False,
    clear_hud_blur_radius: int = 0,
    rating_pill: str = "18+ | TV-MA",
) -> Dict[str, Any]:
    """Deterministically score a script/timeline against key R001-R100 retention metrics."""
    chapters = chapters or []
    issues: List[str] = []
    score = 100

    # R031: Spoiler-free title check
    if SPOILER_TITLE_RE.search(title or ""):
        issues.append("R031: Title contains late-case outcome/verdict spoiler; move to Act 4 epilogue.")
        score -= 10

    # R058: Title mobile clamp
    tlen = len((title or "").strip())
    if tlen < 20 or tlen > 100:
        issues.append(f"R058: Title length {tlen} outside 20..100 mobile range (ideal 52-68).")
        score -= 8

    # R001 & R005: Cold-open / bumper duration check
    if segments:
        first_dur = float(segments[0].get("duration_sec", 4.0) or 4.0)
        if first_dur > 16.0:
            issues.append(f"R001/R011: First segment hold {first_dur:.1f}s > 16.0s pattern-interrupt ceiling.")
            score -= 10
    else:
        issues.append("R001: No timeline segments provided for hook audit.")
        score -= 15

    # R011 / R071: Max hold ceiling & early goodbye leaks across non-final segments
    max_hold = 0.0
    total_words = 0
    total_dur = 0.0
    for idx, seg in enumerate(segments):
        dur = float(seg.get("duration_sec", 5.0) or 5.0)
        max_hold = max(max_hold, dur)
        total_dur += dur
        txt = str(seg.get("text") or seg.get("dialogue") or "")
        total_words += len(txt.split())
        if dur > 16.0:
            issues.append(f"R011: Segment {idx+1} hold {dur:.1f}s exceeds 16.0s ceiling.")
            score -= 4
        if idx < max(0, len(segments) - 1) and EARLY_GOODBYE_RE.search(txt):
            issues.append(f"R071: Premature goodbye cue in segment {idx+1} triggers early drop-off.")
            score -= 12

    wpm = round((total_words / (total_dur / 60.0)), 1) if total_dur > 0 else 0.0

    # R054: Chapters check
    if len(chapters) < 5:
        issues.append(f"R054: Only {len(chapters)} chapters; >= 5 timestamp chapters recommended.")
        score -= 8

    # R072 / R096: Next episode bridge
    if not has_next_ep_bridge:
        issues.append("R072/R096: Missing final-15s spoken/visual Next-Episode binge bridge.")
        score -= 10

    # R041 / R048: Clear HUD
    if clear_hud_blur_radius != 0:
        issues.append(f"R041: Clear-HUD blur_radius={clear_hud_blur_radius} must be 0.")
        score -= 10

    score = max(0, min(100, score))
    return {
        "retention_score": score,
        "passes_gate": score >= 75 and clear_hud_blur_radius == 0,
        "title_chars": tlen,
        "segment_count": len(segments),
        "max_shot_hold_sec": round(max_hold, 2),
        "estimated_wpm": wpm,
        "chapter_count": len(chapters),
        "has_next_ep_bridge": bool(has_next_ep_bridge),
        "rating_pill": rating_pill,
        "clear_hud_blur_radius": clear_hud_blur_radius,
        "issues": issues,
    }


def audit_media_retention(video_path: str | Path, write_receipt: bool = True) -> Dict[str, Any]:
    """Probe an MP4 master with ffprobe + silencedetect for real dead-air & technical retention signals."""
    vp = Path(video_path).expanduser().resolve()
    if not vp.is_file():
        return {"status": "MISSING", "path": str(vp), "passes_gate": False}

    env = dict(os.environ)
    env["PATH"] = "/opt/homebrew/opt/ffmpeg-full/bin:/opt/homebrew/bin:/usr/local/bin:" + env.get("PATH", "")
    ffmpeg = shutil.which("ffmpeg", path=env["PATH"])
    ffprobe = shutil.which("ffprobe", path=env["PATH"])

    duration = 0.0
    width = 0
    height = 0
    if ffprobe:
        res = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration:stream=width,height", "-of", "json", str(vp)],
            capture_output=True, text=True, timeout=30, env=env,
        )
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            duration = float(data.get("format", {}).get("duration") or 0.0)
            for st in data.get("streams", []):
                if st.get("width"):
                    width = int(st["width"])
                    height = int(st.get("height") or 0)
                    break

    silence_gaps: List[Dict[str, float]] = []
    leading_silence = 0.0
    if ffmpeg:
        # Analyze up to first 600s for fast real dead-air telemetry
        sres = subprocess.run(
            [ffmpeg, "-t", "600", "-i", str(vp), "-af", "silencedetect=noise=-42dB:d=0.45", "-f", "null", "-"],
            capture_output=True, text=True, timeout=90, env=env,
        )
        cur_start: Optional[float] = None
        for line in (sres.stderr or "").splitlines():
            m1 = re.search(r"silence_start:\s*([0-9.]+)", line)
            m2 = re.search(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", line)
            if m1:
                cur_start = float(m1.group(1))
            elif m2:
                sdur = float(m2.group(2))
                if cur_start is not None and cur_start <= 0.15:
                    leading_silence = max(leading_silence, sdur)
                silence_gaps.append({"start": cur_start or 0.0, "end": float(m2.group(1)), "duration": sdur})
                cur_start = None

    total_dead_air = sum(g["duration"] for g in silence_gaps)
    penalty = 0
    if leading_silence > 0.25:
        penalty += 15
    if len(silence_gaps) > 10:
        penalty += min(25, len(silence_gaps) - 10)
    score = max(0, min(100, 96 - penalty))

    report = {
        "status": "OK",
        "path": str(vp),
        "duration_sec": round(duration, 2),
        "resolution": f"{width}x{height}" if width else "unknown",
        "leading_silence_sec": round(leading_silence, 3),
        "dead_air_gaps_over_450ms": len(silence_gaps),
        "total_dead_air_sec": round(total_dead_air, 2),
        "retention_media_score": score,
        "passes_gate": score >= 75 and leading_silence <= 0.5,
        "audited_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if write_receipt:
        try:
            receipt = vp.with_name("retention_audit.json")
            receipt.write_text(json.dumps(report, indent=2), encoding="utf-8")
            report["receipt_path"] = str(receipt)
        except Exception:
            pass
    return report

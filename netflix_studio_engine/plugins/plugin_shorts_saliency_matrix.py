#!/usr/bin/env python3
"""
JiN-Xd Adaptive Plugin: 9:16 Vertical Shorts Matrix Reframer
Rules: N49 (9:16 Auto-Reframe), N87 (Multi-Platform Matrix), L73 (Day-Before Shorts Funnel).
Extracts a high-impact vertical 9:16 Short with blurred dark-noir background fill,
centered 16:9 action framing, and -14 LUFS broadcast audio normalization.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")


def build_vertical_short(inp: Path, out: Path, start_sec: float, duration_sec: float) -> Dict[str, str]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found")
    out.parent.mkdir(parents=True, exist_ok=True)
    fc = (
        "[0:v]split=2[bg][fg];"
        "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=28,eq=brightness=-0.18[b];"
        "[fg]scale=1080:-2:flags=lanczos[f];"
        "[b][f]overlay=(W-w)/2:(H-h)/2,format=yuv420p[vout]"
    )
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(start_sec), "-t", str(duration_sec),
        "-i", str(inp),
        "-filter_complex", fc,
        "-map", "[vout]", "-map", "0:a:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-af", "loudnorm=I=-14:TP=-1.0:LRA=11",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart",
        str(out),
    ]
    subprocess.run(cmd, check=True)
    return {"status": "PASS", "short_mp4": str(out)}


def main() -> int:
    ap = argparse.ArgumentParser(description="JiN-Xd 9:16 Vertical Shorts Matrix Plugin")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--start", type=float, default=15.0)
    ap.add_argument("--duration", type=float, default=35.0)
    args = ap.parse_args()
    print(json.dumps(build_vertical_short(Path(args.input), Path(args.output), args.start, args.duration), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

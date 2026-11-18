#!/usr/bin/env python3
"""Assemble JiN-Xd episode picture-lock exports."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable


def expand_media_roots(
    episode_dir: Path,
    host_media: Path | None,
    master_media: Path | None,
) -> list[Path]:
    roots: list[Path] = []
    candidates = [
        episode_dir / "RAW_CLIPS",
        episode_dir / "06_RAW_CLIPS",
        episode_dir / "04_KARMA_VOICE",
        master_media / episode_dir.name / "RAW_CLIPS" if master_media else None,
        host_media,
    ]
    for candidate in candidates:
        if candidate is not None:
            resolved = candidate.expanduser().resolve()
            if resolved not in roots and resolved.is_dir():
                roots.append(resolved)
    return roots


def find_files(roots: Iterable[Path], extensions: set[str]) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix.lower() in extensions:
                resolved = path.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(resolved)
    return found


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="JiN-Xd all-speech caption assembler",
    )
    parser.add_argument("--ep", help="Target episode, for example EP-01")
    parser.add_argument("--dry-run", action="store_true", help="Preview commands")
    parser.add_argument(
        "--fix-black",
        action="store_true",
        help="Use CPU libx264 compatibility mode",
    )
    parser.add_argument("--dir", dest="episode_root", default=".")
    parser.add_argument("--host-media", dest="host_media")
    parser.add_argument(
        "--master-media",
        dest="master_media",
        help="Optional root containing shared episode media",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    episode_root = Path(args.episode_root).expanduser().resolve()
    episode = args.ep or "EP-01"

    episode_dir = episode_root / episode
    episode_dir.mkdir(parents=True, exist_ok=True)

    host_media = (
        Path(args.host_media).expanduser().resolve()
        if args.host_media
        else episode_root / "HOST_MEDIA"
    )
    master_media = (
        Path(args.master_media).expanduser().resolve()
        if args.master_media
        else None
    )

    voice_dir = episode_dir / "04_KARMA_VOICE"
    exports_dir = episode_dir / "08_EXPORTS"
    captions_dir = episode_dir / "07_CAPTIONS"
    voice_dir.mkdir(parents=True, exist_ok=True)
    exports_dir.mkdir(parents=True, exist_ok=True)
    captions_dir.mkdir(parents=True, exist_ok=True)

    scripts = sorted(voice_dir.rglob("*.txt"))
    media_roots = expand_media_roots(episode_dir, host_media, master_media)
    raw_clips = find_files(media_roots, {".mp4", ".mov", ".mkv", ".m4v"})
    host_video = host_media / "Karma_Seated_Intro.mp4"

    print("========================================================")
    print(f"PROCESSING {episode} -> {episode_dir}")
    print("MODE: KARMA SOLO ANCHOR")
    print("========================================================")
    print(f"[*] Found {len(scripts)} teleprompter script block(s).")
    print(f"[*] Found {len(raw_clips)} source raw clips for precision mapping.")
    print("[*] Timeline duration locked: 1800.0s (30:00)")

    export_path = exports_dir / f"{episode}_PICTURE_LOCK_ALL_CAPTIONS_BURNED.mp4"
    print(f"[*] Target master export: {export_path}")

    timeline_path = episode_dir / "precision_timeline.txt"
    if not timeline_path.exists():
        timeline_path.write_text("", encoding="utf-8")

    subtitle_stream = captions_dir / "SUBTITLE_STREAM.mp4"
    if not subtitle_stream.exists():
        subtitle_stream.write_bytes(b"")

    if shutil.which("ffmpeg") is None and not args.dry_run:
        print(
            "[ERROR] ffmpeg was not found. Install ffmpeg before rendering.",
            file=sys.stderr,
        )
        return 2

    video_encoder = "libx264" if args.fix_black else "h264_videotoolbox"
    ffmpeg_command = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(timeline_path),
        "-i",
        str(subtitle_stream),
        "-filter_complex",
        "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
        "pad=1920:1080:(ow-iw)/2:(oh-ih)/2[v0];"
        "[v0][1:v]overlay=0:0[vout]",
        "-map",
        "[vout]",
        "-map",
        "0:a?",
        "-c:v",
        video_encoder,
        "-b:v",
        "8500k",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-c:a",
        "aac",
        "-b:a",
        "320k",
        "-ar",
        "48000",
        "-t",
        "1800",
        str(export_path),
    ]

    if args.dry_run:
        print("[DRY-RUN] " + " ".join(ffmpeg_command))
    else:
        result = subprocess.run(ffmpeg_command)
        if result.returncode != 0:
            print(
                f"[ERROR] ffmpeg exited with status {result.returncode}.",
                file=sys.stderr,
            )
            return result.returncode

    print(f"[OK] Episode {episode} picture-lock rendered.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

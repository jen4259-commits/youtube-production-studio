#!/usr/bin/env python3
"""Assemble JiN-Xd episode picture-lock exports."""

from __future__ import annotations

import argparse
import math
import shlex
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


def caption_ffmpeg() -> str:
    """Use an existing libass-capable binary; never silently drop captions."""
    candidates = [shutil.which("ffmpeg"), "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg",
                  "/usr/local/opt/ffmpeg-full/bin/ffmpeg"]
    for candidate in dict.fromkeys(candidates):
        if not candidate or not Path(candidate).is_file():
            continue
        try:
            result = subprocess.run([candidate, "-hide_banner", "-filters"],
                                    capture_output=True, text=True, timeout=10, check=True)
        except (OSError, subprocess.SubprocessError):
            continue
        if any("subtitles" in line.split()[:3] for line in result.stdout.splitlines()):
            return candidate
    raise RuntimeError("No installed FFmpeg supports burned subtitles.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="JiN-Xd all-speech caption assembler")
    parser.add_argument("--ep", help="Target episode, for example EP-01")
    parser.add_argument("--dry-run", action="store_true", help="Preview commands")
    parser.add_argument("--fix-black", action="store_true", help="Use CPU libx264 compatibility mode")
    parser.add_argument("--dir", dest="episode_root", default=".")
    parser.add_argument("--host-media", dest="host_media")
    parser.add_argument("--master-media", dest="master_media")
    parser.add_argument("--duration", type=float, default=1800.0)
    parser.add_argument("--subtitle", dest="subtitle")
    return parser


def validate_episode(episode: str) -> str:
    if len(episode) not in {5, 6}:
        raise ValueError("Episode must use EP-NN or EP-NNN format.")
    if not episode.startswith("EP-") or not episode[3:].isdigit():
        raise ValueError("Episode must use EP-NN or EP-NNN format.")
    return episode


def validate_timeline(timeline_path: Path) -> list[Path]:
    """Validate an ffmpeg concat timeline and return its referenced files."""
    if not timeline_path.is_file():
        raise FileNotFoundError(f"Missing prepared timeline: {timeline_path}")
    if timeline_path.stat().st_size == 0:
        raise ValueError(f"Prepared timeline is empty: {timeline_path}")

    referenced: list[Path] = []
    for line_number, raw_line in enumerate(
        timeline_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            fields = shlex.split(line)
        except ValueError as exc:
            raise ValueError(
                f"Invalid concat timeline syntax at line {line_number}: {exc}"
            ) from exc
        if not fields or fields[0] != "file":
            continue
        if len(fields) != 2:
            raise ValueError(
                f"Invalid concat timeline entry at line {line_number}: {raw_line}"
            )
        source = Path(fields[1]).expanduser()
        if not source.is_absolute():
            source = timeline_path.parent / source
        source = source.resolve()
        if not source.is_file():
            raise FileNotFoundError(
                f"Concat timeline line {line_number} references missing file: {source}"
            )
        referenced.append(source)

    if not referenced:
        raise ValueError(
            f"Prepared timeline contains no file entries: {timeline_path}"
        )
    return referenced


def find_subtitle(
    episode_dir: Path,
    episode_root: Path,
    episode: str,
    explicit_subtitle: str | None,
) -> Path | None:
    if explicit_subtitle:
        path = Path(explicit_subtitle).expanduser().resolve()
        return path if path.is_file() else None

    candidates = [
        episode_dir / "07_CAPTIONS" / "captions.srt",
        episode_dir / "07_CAPTIONS" / "KARMA_CAPTIONS.srt",
        episode_dir / "03_KARMA_CAPTIONS.srt",
        episode_root / "data" / "episodes" / episode / "03_KARMA_CAPTIONS.srt",
        episode_root / "episodes" / episode / "03_KARMA_CAPTIONS.srt",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not math.isfinite(args.duration) or args.duration <= 0 or args.duration > 86400:
        print("[ERROR] --duration must be greater than zero and at most 86400 seconds.", file=sys.stderr)
        return 2
    try:
        episode = validate_episode(args.ep or "EP-01")
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    episode_root = Path(args.episode_root).expanduser().resolve()
    episode_dir = episode_root / episode

    host_media = Path(args.host_media).expanduser().resolve() if args.host_media else episode_root / "HOST_MEDIA"
    master_media = Path(args.master_media).expanduser().resolve() if args.master_media else None

    voice_dir = episode_dir / "04_KARMA_VOICE"
    exports_dir = episode_dir / "08_EXPORTS"
    captions_dir = episode_dir / "07_CAPTIONS"

    scripts = sorted(voice_dir.rglob("*.txt"))
    media_roots = expand_media_roots(episode_dir, host_media, master_media)
    raw_clips = find_files(media_roots, {".mp4", ".mov", ".mkv", ".m4v"})

    print("========================================================")
    print(f"PROCESSING {episode} -> {episode_dir}")
    print("MODE: KARMA SOLO ANCHOR")
    print("========================================================")
    print(f"[*] Found {len(scripts)} teleprompter script block(s).")
    print(f"[*] Found {len(raw_clips)} source raw clips for precision mapping.")
    print(f"[*] Timeline duration locked: {args.duration:.1f}s")

    export_path = exports_dir / f"{episode}_PICTURE_LOCK_ALL_CAPTIONS_BURNED.mp4"
    print(f"[*] Target master export: {export_path}")

    timeline_path = episode_dir / "precision_timeline.txt"
    subtitle = find_subtitle(episode_dir, episode_root, episode, args.subtitle)

    if not args.dry_run:
        try:
            validate_timeline(timeline_path)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 4
        if not raw_clips:
            print(
                "[ERROR] No source video or host-media directory was found.",
                file=sys.stderr,
            )
            return 4
        if args.subtitle and subtitle is None:
            print(f"[ERROR] Subtitle file was not found: {args.subtitle}", file=sys.stderr)
            return 4

        try:
            episode_dir.mkdir(parents=True, exist_ok=True)
            voice_dir.mkdir(parents=True, exist_ok=True)
            exports_dir.mkdir(parents=True, exist_ok=True)
            captions_dir.mkdir(parents=True, exist_ok=True)
        except (OSError, subprocess.SubprocessError) as exc:
            print(f"[ERROR] Could not prepare episode directories: {exc}", file=sys.stderr)
            return 4

    if shutil.which("ffmpeg") is None and not args.dry_run:
        print("[ERROR] ffmpeg was not found. Install ffmpeg before rendering.", file=sys.stderr)
        return 2

    video_encoder = "libx264" if args.fix_black or sys.platform != "darwin" else "h264_videotoolbox"
    ffmpeg_command = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(timeline_path),
    ]
    if subtitle:
        escaped_subtitle = str(subtitle).replace("'", "'\\''")
        ffmpeg_command += [
            "-filter_complex",
            "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
            f"subtitles='{escaped_subtitle}'[vout]",
            "-map", "[vout]", "-map", "0:a?",
        ]
    else:
        ffmpeg_command += [
            "-filter_complex",
            "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2[vout]",
            "-map", "[vout]", "-map", "0:a?",
        ]
    ffmpeg_command += [
        "-c:v", video_encoder, "-b:v", "8500k", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-c:a", "aac", "-b:a", "320k",
        "-ar", "48000", "-t", str(args.duration), str(export_path),
    ]

    if args.dry_run:
        print("[DRY-RUN] " + " ".join(ffmpeg_command))
        print("[PLAN ONLY] No media rendered or verified.")
        return 0

    if subtitle is None:
        print("[ERROR] Caption source required for a captions-burned master.", file=sys.stderr)
        return 4

    if __package__:
        from . import studio_media_gate as gate
    else:
        import studio_media_gate as gate

    receipt = export_path.with_suffix(".media-receipt.json")
    try:
        ffmpeg_command[0] = caption_ffmpeg()
    except RuntimeError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 4
    ffmpeg_command[1] = "-n"
    try:
        gate.run_producer("master", export_path, receipt, ffmpeg_command,
                          expected_duration=args.duration)
        gate.verify("master", export_path, receipt)
    except (gate.MediaRejected, OSError, ValueError) as exc:
        print(f"[ERROR] Unverified render: {exc}", file=sys.stderr)
        return 4
    print(f"[OK] Episode {episode} picture-lock media verified; private review required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

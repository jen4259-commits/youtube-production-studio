"""Local capability discovery for Diamond. No installs, cloud downloads or publishing."""
from __future__ import annotations
import argparse
import importlib.util
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

TOOLS = {
    "ffmpeg": ("-version",),
    "ffprobe": ("-version",),
    "yt-dlp": ("--version",),
    "git": ("--version",),
    "rclone": ("version",),
    "tesseract": ("--version",),
    "pdftotext": ("-v",),
    "magick": ("-version",),
    "swift": ("--version",),
    "ollama": ("--version",),
    "whisper": None,  # Python entry point can abort on duplicate OpenMP runtimes.
    "whisper-cli": ("--help",),
    "espeak-ng": ("--version",),
    "say": None,
    "launchctl": None,
    "caffeinate": None,
}
MODULES = ("PIL", "numpy", "cv2", "faster_whisper", "whisper", "torch",
           "mlx", "mlx_whisper", "moviepy", "pypdf", "reportlab",
           "googleapiclient", "requests", "bs4", "PyQt6")
FILTERS = ("blackdetect", "silencedetect", "ebur128", "loudnorm", "astats",
           "afftdn", "highpass", "lowpass", "acompressor", "alimiter",
           "sidechaincompress", "overlay", "scale", "crop", "drawtext",
           "subtitles", "eq", "colorbalance", "unsharp", "boxblur", "gblur",
           "freezedetect", "silenceremove", "concat", "xfade", "acrossfade")

def probe(argv, timeout=12):
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                           stdin=subprocess.DEVNULL)
        return {"status": "passed" if p.returncode == 0 else "failed",
                "returncode": p.returncode,
                "output": (p.stdout or p.stderr).strip()}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "unavailable", "error": type(exc).__name__, "output": ""}

def module_presence(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, OSError):
        return False

def filter_names(output):
    """Parse FFmpeg filter names by their media signature, independent of flag columns."""
    names = set()
    for line in output.splitlines():
        fields = line.split()
        for i, field in enumerate(fields[1:], 1):
            if re.fullmatch(r"[AVN|]+->[AVN|]+", field) and re.fullmatch(r"[a-zA-Z0-9_]+", fields[i-1]):
                names.add(fields[i-1])
                break
    return names

def audit():
    tools = {}
    for name, args in TOOLS.items():
        path = shutil.which(name)
        item = {"path": path, "status": "missing" if not path else "present_not_executed"}
        if path and args is not None:
            result = probe([path, *args])
            item.update(status=result["status"],
                        version_hint=result["output"].splitlines()[0][:180]
                        if result["output"] else "")
        tools[name] = item
    ffmpeg = tools["ffmpeg"]["path"]
    filters = {}
    encoders = {}
    smoke = {}
    if ffmpeg:
        f = probe([ffmpeg, "-hide_banner", "-filters"])
        names = filter_names(f["output"])
        filters = {name: (name in names if f["status"] == "passed" else None)
                   for name in FILTERS}
        e = probe([ffmpeg, "-hide_banner", "-encoders"])
        names = {m.group(1) for line in e["output"].splitlines()
                 if (m := re.match(r"^\s*[VAS][A-Z.]{5}\s+(\S+)\s", line))}
        encoders = {name: (name in names if e["status"] == "passed" else None)
                    for name in ("h264_videotoolbox", "hevc_videotoolbox", "libx264",
                                 "libx265", "aac", "libmp3lame")}
        for codec in ("libx264", "h264_videotoolbox"):
            if encoders.get(codec):
                result = probe([ffmpeg, "-hide_banner", "-loglevel", "error",
                                "-f", "lavfi", "-i", "color=c=blue:s=320x240:r=24",
                                "-frames:v", "24", "-c:v", codec, "-f", "null", "-"], 20)
                smoke[codec] = result["status"]
        if filters.get("loudnorm") and filters.get("blackdetect"):
            result = probe([ffmpeg, "-hide_banner", "-loglevel", "error",
                            "-f", "lavfi", "-i", "color=c=blue:s=320x240:r=24:d=1",
                            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                            "-vf", "blackdetect", "-af", "loudnorm",
                            "-f", "null", "-"], 20)
            smoke["av_filter_chain"] = result["status"]
    runtime = Path.home() / "Library" / "Application Support" / "JiN-Xd Studio"
    launch_agent = Path.home() / "Library" / "LaunchAgents" / "com.jinxd.studio.diamond.daily.plist"
    loaded = "not_checked"
    if platform.system() == "Darwin" and tools["launchctl"]["path"]:
        r = probe([tools["launchctl"]["path"], "print",
                   "gui/" + str(os.getuid()) + "/com.jinxd.studio.diamond.daily"])
        loaded = "loaded" if r["status"] == "passed" else "not_confirmed"
    return {"system": platform.system(), "architecture": platform.machine(),
            "python": {"executable": sys.executable, "version": platform.python_version(),
                       "sqlite_version": sqlite3.sqlite_version,
                       "modules_present_not_import_tested": {m: module_presence(m) for m in MODULES}},
            "tools": tools, "ffmpeg_filters_advertised": filters,
            "ffmpeg_encoders_advertised": encoders, "synthetic_smoke_tests": smoke,
            "studio_runtime_interpreters": {n: (runtime / n / "bin" / "python").is_file()
                                            for n in ("voice", "whisper")},
            "daily_launch_agent": {"plist_present": launch_agent.is_file(), "service": loaded},
            "free_disk_gb": round(shutil.disk_usage(Path.home()).free / 1e9, 2),
            "live_api_permissions_verified": False, "case_accuracy_verified": False,
            "end_to_end_production_verified": False, "publication_authorized": False,
            "notes": ["Advertised filters and module presence do not prove pipeline integration.",
                      "Smoke tests use generated media only; no source media or accounts accessed.",
                      "Python Whisper is presence-only: use an independently tested transcription runtime; never bypass OpenMP errors.",
                      "No installations, paid services, uploads, or changes to schedules."]}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(audit(), indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()

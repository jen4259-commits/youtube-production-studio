#!/opt/homebrew/bin/python3
"""
16_24_7_live_channel_playout.py — 24/7 Continuous HLS Live TV Channel Builder ($0.00 Local)
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any, Dict, List

_spec = importlib.util.spec_from_file_location(
    "zero_cost_enforcer",
    Path(__file__).resolve().parent / "01_zero_cost_enforcer.py",
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
CloudStorageRouter = _mod.CloudStorageRouter
run_cli = _mod.run_cli


class LiveTVChannelPlayout:
    """Packages all rendered 16:9 masters into a continuous 24/7 HLS streaming channel."""

    def __init__(self, router: CloudStorageRouter) -> None:
        self.masters_dir = router.subdir("08_FINAL_MASTERS")
        self.stream_dir = self.masters_dir / "24_7_hls_channel"
        self.stream_dir.mkdir(parents=True, exist_ok=True)

    def build_channel_playlist(self) -> Dict[str, Any]:
        masters: List[Path] = sorted(self.masters_dir.glob("*_16x9_master.mp4"))
        if not masters:
            return {"status": "no_masters_found", "masters_dir": str(self.masters_dir)}

        concat_file = self.stream_dir / "channel_rotation.txt"
        concat_file.write_text(
            "\n".join([f"file '{m.resolve()}'" for m in masters]),
            encoding="utf-8",
        )

        m3u8_path = self.stream_dir / "live_channel.m3u8"
        seg_pattern = self.stream_dir / "seg_%04d.ts"

        run_cli([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c:v", "libx264", "-crf", "20", "-g", "48", "-sc_threshold", "0",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
            "-hls_time", "6", "-hls_list_size", "0",
            "-hls_segment_filename", str(seg_pattern),
            str(m3u8_path),
        ])

        return {
            "status": "24_7_channel_ready",
            "cost_usd": 0.0,
            "episodes_in_rotation": [m.name for m in masters],
            "hls_playlist_m3u8": str(m3u8_path),
        }


if __name__ == "__main__":
    playout = LiveTVChannelPlayout(CloudStorageRouter())
    print(json.dumps(playout.build_channel_playlist(), indent=2))

#!/opt/homebrew/bin/python3
"""
09_broadcast_social_mastering.py — Broadcast (-24 LKFS), Streaming (-14 LUFS), 9:16 Shorts & QC ($0.00)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict

_spec = importlib.util.spec_from_file_location(
    "zero_cost_enforcer",
    Path(__file__).resolve().parent / "01_zero_cost_enforcer.py",
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
CloudStorageRouter = _mod.CloudStorageRouter
run_cli = _mod.run_cli
safe_slug = _mod.safe_slug


class BroadcastAndSocialMastering:
    """Produces broadcast, streaming, vertical social, thumbnail, .otio, and QC deliverables."""

    def __init__(self, router: CloudStorageRouter) -> None:
        self.masters_dir = router.subdir("08_FINAL_MASTERS")

    def package_deliverables(
        self, episode_slug: str, raw_video: Path, master_wav: Path, srt_path: Path
    ) -> Dict[str, Any]:
        master_16x9 = self.masters_dir / f"{episode_slug}_16x9_master.mp4"
        tv_24lkfs = self.masters_dir / f"{episode_slug}_ATSC_24LKFS_broadcast.mp4"
        short_9x16 = self.masters_dir / f"{episode_slug}_9x16_viral_short.mp4"
        thumb_png = self.masters_dir / f"{episode_slug}_thumb_A.png"
        otio_file = self.masters_dir / f"{episode_slug}_timeline.otio"

        banner = episode_slug.replace("_", " ").upper()
        vf_16x9_text = (
            "drawbox=x=192:y=830:w=1536:h=90:color=0x090d16@0.88:t=fill,"
            "drawbox=x=192:y=830:w=12:h=90:color=0xdc2626:t=fill,"
            f"drawtext=text='JiN-Xd INVESTIGATIVE // {banner}':x=220:y=860:fontsize=30:fontcolor=white"
        )
        vf_16x9_box = (
            "drawbox=x=192:y=830:w=1536:h=90:color=0x090d16@0.88:t=fill,"
            "drawbox=x=192:y=830:w=12:h=90:color=0xdc2626:t=fill"
        )
        res = run_cli(
            [
                "ffmpeg", "-y", "-i", str(raw_video), "-i", str(master_wav),
                "-vf", vf_16x9_text,
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-shortest", str(master_16x9),
            ],
            check=False,
        )
        if res.returncode != 0:
            run_cli([
                "ffmpeg", "-y", "-i", str(raw_video), "-i", str(master_wav),
                "-vf", vf_16x9_box,
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-shortest", str(master_16x9),
            ])

        run_cli([
            "ffmpeg", "-y", "-i", str(master_16x9),
            "-af", "loudnorm=I=-24:TP=-2.0:LRA=7",
            "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "320k", str(tv_24lkfs),
        ])

        run_cli([
            "ffmpeg", "-y", "-i", str(master_16x9), "-t", "58",
            "-vf", "crop=ih*(9/16):ih:(iw-ow)/2:0,scale=1080:1920",
            "-c:a", "copy", str(short_9x16),
        ])

        run_cli(["ffmpeg", "-y", "-ss", "00:00:01", "-i", str(master_16x9), "-vframes", "1", str(thumb_png)], check=False)

        if srt_path.exists():
            shutil.copy2(srt_path, self.masters_dir / f"{episode_slug}_captions.srt")

        otio_doc = {
            "OTIO_SCHEMA": "Timeline.1",
            "name": f"{episode_slug}_Timeline",
            "tracks": {
                "OTIO_SCHEMA": "Stack.1",
                "name": "tracks",
                "children": [{
                    "OTIO_SCHEMA": "Track.1",
                    "name": "V1_Main",
                    "kind": "Video",
                    "children": [{
                        "OTIO_SCHEMA": "Clip.1",
                        "name": episode_slug,
                        "media_reference": {"OTIO_SCHEMA": "ExternalReference.1", "target_url": f"./{master_16x9.name}"},
                    }],
                }],
            },
        }
        otio_file.write_text(json.dumps(otio_doc, indent=2), encoding="utf-8")

        qc = run_cli(
            ["ffmpeg", "-i", str(master_16x9), "-vf", "blackdetect=d=0.5:pix_th=0.10", "-an", "-f", "null", "-"],
            check=False,
        )
        black_drops = len(re.findall(r"black_start:", qc.stderr))
        sha256_sig = hashlib.sha256(master_16x9.read_bytes()).hexdigest()

        report = {
            "episode_slug": episode_slug,
            "cost_usd": 0.0,
            "qc_passed": black_drops == 0 and master_16x9.exists(),
            "black_frame_anomalies": black_drops,
            "c2pa_sha256": sha256_sig,
            "deliverables": {
                "master_16x9": str(master_16x9),
                "broadcast_24lkfs": str(tv_24lkfs),
                "vertical_9x16": str(short_9x16),
                "thumbnail_a": str(thumb_png),
                "otio_timeline": str(otio_file),
            },
        }
        (self.masters_dir / f"{episode_slug}_QC_Provenance.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report


if __name__ == "__main__":
    router = CloudStorageRouter()
    mastering = BroadcastAndSocialMastering(router)
    slug = safe_slug(sys.argv[1]) if len(sys.argv) > 1 else "jin_xd_s01e01"
    raw_v = router.subdir("07_RENDER_STAGING") / slug / f"{slug}_stage_raw.mp4"
    wav_p = router.subdir("02_VOICE_AND_LIPSYNC") / f"{slug}_master_voice.wav"
    srt_p = router.subdir("02_VOICE_AND_LIPSYNC") / f"{slug}_captions.srt"
    if raw_v.exists() and wav_p.exists():
        print(json.dumps(mastering.package_deliverables(slug, raw_v, wav_p, srt_p), indent=2))
    else:
        print(json.dumps({"status": "ready", "waiting_for_stage_files": [str(raw_v), str(wav_p)]}, indent=2))

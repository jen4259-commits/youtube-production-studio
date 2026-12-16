#!/usr/bin/env python3
"""
CrUsH-3D HQ -> Real Production Queue Runner (20261216-PARALLEL-018-1)
Reuses existing crushd_operations_queue.Queue and EP01_COONES_PROGRAMMATIC_PLAN.json
to execute one approved private episode preview (1920x1080 H.264/AAC via ffmpeg)
with full SQLite journal, ffprobe media proof, SHA-256 verification, and $0 spend.
"""
from __future__ import annotations

import argparse
import hashlib
import fcntl
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from crushd_operations_queue import Queue  # noqa: E402

PLAN_PATH = REPO_ROOT / "netflix_studio_engine" / "EP01_COONES_PROGRAMMATIC_PLAN.json"
EXPECTED_VOICE_SHA = "bd67d3768d55e39c33dee414c483677a6ebef93076d768f3c775397757b516c0"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_clear_hud_slate(plan: dict, slate_path: Path) -> None:
    img = Image.new("RGB", (1920, 1080), (5, 7, 14))
    draw = ImageDraw.Draw(img)

    # Obsidian / Sapphire / Rose-Gold Ghost-Glass Clear HUD border (90% title-safe)
    draw.rectangle([96, 54, 1824, 1026], outline=(29, 99, 237), width=3)
    draw.rectangle([104, 62, 1816, 1018], outline=(224, 164, 158), width=1)

    try:
        font_lg = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
        font_md = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except Exception:
        font_lg = font_md = font_sm = ImageFont.load_default()

    draw.text((140, 100), f"{plan['show_title'].upper()}  |  {plan['episode_id']}", fill=(232, 241, 255), font=font_lg)
    draw.text((140, 165), f"ADVISORY: {plan['clear_hud_spec']['opening_advisory_label']}  •  PRIVATE STAGING PREVIEW ONLY", fill=(224, 164, 158), font=font_md)
    draw.line([(140, 220), (1780, 220)], fill=(29, 99, 237), width=2)

    draw.text((140, 255), "DUAL-COLUMN AV PIVOT TIMELINE (REUSED FROM EP01_COONES_PROGRAMMATIC_PLAN.json)", fill=(91, 164, 255), font=font_md)
    y = 315
    for p in plan["dual_column_av_pivots"]:
        line = f"ACT {p['act']}  [{p['minute']}]  {p['pivot_type']}  —  Host: {p['host']}  ({p['hud']})"
        draw.text((160, y), line, fill=(232, 241, 255), font=font_sm)
        y += 58

    draw.line([(140, 640), (1780, 640)], fill=(29, 99, 237), width=2)
    draw.text((140, 675), "PRODUCTION QUEUE & GOVERNANCE VERIFICATION", fill=(91, 164, 255), font=font_md)
    draw.text((160, 725), "Queue Engine: crushd_operations_queue.Queue (SQLite durable lease journal)", fill=(232, 241, 255), font=font_sm)
    draw.text((160, 765), "HQ Bridge: Floor 2 Animation / ToonForge -> Floor 5 Central Command (feature/noctis-worldbuilder-015)", fill=(232, 241, 255), font=font_sm)
    draw.text((160, 805), "Audio Master: RYAN_APPROVED_VOICE_MASTER.wav (Orus Lock CRUSH3D-RYAN-VOICE-ORUS-V1)", fill=(56, 232, 198), font=font_sm)
    draw.text((160, 845), "Appearance Guard: Ryan_Approved.glb BLOCKED (Zero Unapproved Likeness Rendered)  |  Paid Spend: $0.00", fill=(224, 164, 158), font=font_sm)

    # Mandatory Rule 16 burned disclosure (centered with generous padding)
    disclosure = plan["blender_headless_3d_spec"]["mandatory_burned_disclosure"]
    banner_text = f"{disclosure}  •  NOT FOR PUBLIC DISTRIBUTION  •  PAID CLOUD BUDGET: $0.00"
    try:
        font_banner = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 23)
    except Exception:
        font_banner = font_sm
    draw.rectangle([140, 915, 1780, 980], fill=(15, 25, 52), outline=(224, 164, 158), width=2)
    bbox = draw.textbbox((0, 0), banner_text, font=font_banner)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    bx = 140 + (1640 - tw) // 2
    by = 915 + (65 - th) // 2 - bbox[1]
    draw.text((bx, by), banner_text, fill=(245, 199, 192), font=font_banner)

    img.save(slate_path, format="PNG")


def run_private_episode(output_dir: Path, voice_master: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    lock_path = output_dir / ".preview.lock"
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another preview execution is active; no duplicate job started") from exc
        return _run_private_episode_locked(output_dir, voice_master)


def _run_private_episode_locked(output_dir: Path, voice_master: Path) -> dict:
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    plan_sha = sha256_file(PLAN_PATH)
    voice_sha = sha256_file(voice_master)
    if voice_sha != EXPECTED_VOICE_SHA:
        raise RuntimeError(f"Voice master SHA mismatch: {voice_sha}")

    db_path = output_dir / "ep01_production_queue.sqlite3"
    log_path = output_dir / "EP01_COONES_EXECUTION_LOG.json"
    mp4_out = output_dir / "EP01_COONES_PRIVATE_PREVIEW_1080P.mp4"
    if db_path.exists():
        # Never erase an existing lease journal. Only reuse an independently hash-checked complete preview.
        q = Queue(db_path)
        try:
            jobs = q.status()["jobs"]
            if len(jobs) == 1 and jobs[0]["state"] == "complete" and log_path.is_file() and mp4_out.is_file():
                prior = json.loads(log_path.read_text(encoding="utf-8"))
                result = json.loads(jobs[0]["result"])
                if (prior.get("job_id") == jobs[0]["id"] and prior.get("media_proof") == result
                    and result.get("artifact_kind") == "technical_slate_preview"
                    and result.get("plan_sha256") == plan_sha
                    and result.get("output_sha256") == sha256_file(mp4_out)):
                    return prior
        finally:
            q.close()
        raise RuntimeError("Existing preview journal requires reconciliation; use a new isolated output directory")
    if any(p.name != ".preview.lock" for p in output_dir.iterdir()):
        raise RuntimeError("Output directory is not empty; refusing to overwrite artifacts")
    q = Queue(db_path)

    payload = {
        "assignment_id": "20261216-PARALLEL-018-1",
        "episode_id": plan["episode_id"],
        "show_title": plan["show_title"],
        "hq_origin_floor": 2,
        "hq_command_floor": 5,
        "voice_lock": "CRUSH3D-RYAN-VOICE-ORUS-V1",
        "voice_master_sha256": voice_sha,
        "plan_sha256": plan_sha,
        "ryan_appearance_blocked": True,
        "paid_cloud_budget_usd": float(plan["hybrid_offload_router"]["paid_cloud_budget_usd"]),
        "private_only": True,
    }

    job_id = q.enqueue("private_finishing", payload, priority=90)
    claimed = q.claim(lease_seconds=300, kind="private_finishing")
    if not claimed or claimed["id"] != job_id:
        raise RuntimeError("Failed to claim enqueued private_finishing job")

    q.heartbeat(job_id, claimed["lease"], lease_seconds=300)

    slate_png = output_dir / "EP01_COONES_CLEAR_HUD_SLATE.png"
    mp4_out = output_dir / "EP01_COONES_PRIVATE_PREVIEW_1080P.mp4"
    build_clear_hud_slate(plan, slate_png)

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-framerate", "24", "-i", str(slate_png),
        "-i", str(voice_master),
        "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-preset", "veryfast",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        str(mp4_out),
    ]
    ff_proc = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=120)
    if ff_proc.returncode != 0:
        q.finish(job_id, claimed["lease"], {"status": "held", "reason": "ffmpeg failed"})
        q.close()
        raise RuntimeError(f"ffmpeg failed: {ff_proc.stderr[-800:]}")

    ffprobe_cmd = [
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(mp4_out)
    ]
    probe_proc = subprocess.run(ffprobe_cmd, capture_output=True, text=True, timeout=20)
    if probe_proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {probe_proc.stderr}")
    probe_data = json.loads(probe_proc.stdout)

    mp4_sha = sha256_file(mp4_out)
    (output_dir / f"{mp4_out.name}.sha256").write_text(f"{mp4_sha}  {mp4_out.name}\n", encoding="utf-8")

    v_stream = next(s for s in probe_data["streams"] if s["codec_type"] == "video")
    a_stream = next(s for s in probe_data["streams"] if s["codec_type"] == "audio")

    job_result = {
        "episode_id": plan["episode_id"],
        "artifact_kind": "technical_slate_preview",
        "plan_sha256": plan_sha,
        "episode_complete": False,
        "output_file": mp4_out.name,
        "output_bytes": mp4_out.stat().st_size,
        "output_sha256": mp4_sha,
        "video_codec": v_stream["codec_name"],
        "resolution": f"{v_stream['width']}x{v_stream['height']}",
        "audio_codec": a_stream["codec_name"],
        "duration_sec": round(float(probe_data["format"]["duration"]), 3),
        "private_only": True,
        "paid_cloud_spend_usd": 0.0,
    }
    q.finish(job_id, claimed["lease"], job_result, complete=True)

    journal_rows = [dict(r) for r in q.db.execute("SELECT seq, at, job, action FROM journal ORDER BY seq").fetchall()]
    queue_status = q.status()
    q.close()

    log_doc = {
        "assignment_id": "20261216-PARALLEL-018-1",
        "executed_utc": datetime.now(timezone.utc).isoformat(),
        "branch": "feature/noctis-worldbuilder-015",
        "reused_components": [
            "crushd_operations_queue.Queue",
            "netflix_studio_engine/EP01_COONES_PROGRAMMATIC_PLAN.json",
            "RYAN_APPROVED_VOICE_MASTER.wav (Orus Lock)",
        ],
        "job_id": job_id,
        "queue_journal": journal_rows,
        "queue_status": queue_status,
        "media_proof": job_result,
        "governance": {
            "publication_enabled": queue_status["publication_enabled"],
            "additional_spending_enabled": queue_status["additional_spending_enabled"],
            "ryan_appearance_blocked": True,
            "rule_16_disclosure_burned": plan["blender_headless_3d_spec"]["mandatory_burned_disclosure"],
        },
    }
    log_path = output_dir / "EP01_COONES_EXECUTION_LOG.json"
    log_path.write_text(json.dumps(log_doc, indent=2), encoding="utf-8")
    return log_doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Private technical slate preview, NOT a finished episode.")
    parser.add_argument("output", type=Path)
    parser.add_argument("--voice", type=Path, required=True, help="Exact approved Ryan WAV; SHA-256 verified")
    args = parser.parse_args()
    res = run_private_episode(args.output.resolve(), args.voice.resolve())
    print(json.dumps(res["media_proof"], indent=2))

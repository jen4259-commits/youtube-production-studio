#!/usr/bin/env python3
"""
JiN-Xd <-> ToonForge Unified Studio Adapter
Bridges netflix_studio_engine (8-Gate Orchestrator, Clear HUD, Host Identity Lock)
with ToonForge Mac Studio Bridge (Headless Blender Metal Cycles/EEVEE, ProRes/WebM,
Modular /plugins, Priority Batch Render Queue, and Lovable/Vite Web Studio).
Zero paid cloud spend ($0 local Apple Silicon + optional Free Colab T4 fallback).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

BRIDGE_DIR = Path(__file__).resolve().parent
NSE_DIR = BRIDGE_DIR.parent
DESKTOP = Path("/Users/jenniferburdiek/Desktop")
HOST_LIB = Path("/Users/jenniferburdiek/Desktop/JiN-Xd_Production_Library/01_Episodes_Master_EP01-EP100/EP01_COONES_Olin_Pete_Coones_Case_01/COLAB_HANDOFF_EP01_COONES/EP01_COONES_Colab_Bundle")
ENV_PATH = "/opt/homebrew/bin:/usr/local/bin:/Applications/Blender.app/Contents/MacOS:" + os.environ.get("PATH", "")

DEPARTMENT_ROUTING = {
    "host_identity": "Gate 0 — Host Identity & Voice Lock Dept",
    "legal_integrity": "Gate 1 — Legal Integrity (LI01-LI14) & 6 Departments",
    "tracker_sync": "Gate 2A — Tracker & Special Cases Registry Dept",
    "script_retention": "Gate 2B — Law&Crime / Fortune 500 Retention Dept",
    "clear_hud_mastering": "Gate 3 — Netflix Clear-HUD, EBU R128 & Photon QC Dept",
    "department_blueprint": "Gate 4A — 100-System Departmental Blueprint Dept",
    "spec_integrity": "Gate 4B — 300-Rule Studio Spec Integrity Dept",
    "million_dollar_stack": "Gate 5 — 6-Layer Million-Dollar Studio Stack Dept",
    "toonforge_render": "ToonForge — Blender Metal Cycles / FFmpeg / Bridge Dept",
}


def halt_and_escalate(dept_key: str, reason: str, receipt_dir: Path | None = None) -> None:
    """Fail-fast guardrail: halt immediately and route any hiccup to its responsible department."""
    ticket = {
        "status": "HALTED_ESCALATED_TO_DEPARTMENT",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "department": DEPARTMENT_ROUTING.get(dept_key, dept_key),
        "reason": reason,
        "action_required": "Resolve immediately or swap failing tool before resuming production.",
    }
    if receipt_dir:
        receipt_dir.mkdir(parents=True, exist_ok=True)
        (receipt_dir / "DEPARTMENT_ESCALATION_RECEIPT.json").write_text(
            json.dumps(ticket, indent=2), encoding="utf-8"
        )
    print(json.dumps(ticket, indent=2), file=sys.stderr)
    sys.exit(2)


def check_status(strict: bool = False) -> Dict[str, Any]:
    disk = shutil.disk_usage(str(DESKTOP))
    free_gb = round(disk.free / (1024 ** 3), 2)
    bins = {
        name: shutil.which(name, path=ENV_PATH)
        for name in ["blender", "ffmpeg", "ffprobe", "node", "npm", "rhubarb", "ollama"]
    }
    venv_py = BRIDGE_DIR / ".venv_bridge/bin/python"
    web_dist = BRIDGE_DIR / "web_studio_app/dist/index.html"
    plugins = sorted(p.name for p in (BRIDGE_DIR / "plugins").glob("*.py"))
    status = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "bridge_dir": str(BRIDGE_DIR),
        "studio_bridge_py": (BRIDGE_DIR / "studio_bridge.py").exists(),
        "venv_bridge_python": str(venv_py) if venv_py.exists() else None,
        "web_studio_dist_ready": web_dist.exists(),
        "plugins": plugins,
        "binaries": bins,
        "free_ssd_gb": free_gb,
        "ssd_guardrail_ok": free_gb >= 7.5,
        "host_identity_library_exists": HOST_LIB.exists(),
        "paid_cloud_spend_usd": 0.0,
        "render_mode": "local_apple_silicon_metal_blender_and_ffmpeg",
        "studio_rules_locked": 300,
        "gates_enforced": 8,
        "fail_fast_escalation_enabled": True,
    }
    if strict:
        for req in ("blender", "ffmpeg", "ffprobe", "node"):
            if not bins.get(req):
                halt_and_escalate("toonforge_render", f"Missing required high-quality tool binary: {req}")
        if not status["ssd_guardrail_ok"]:
            halt_and_escalate("toonforge_render", f"Free SSD {free_gb} GB below 7.5 GB safety floor")
        if not status["host_identity_library_exists"]:
            halt_and_escalate("host_identity", f"Canonical host identity library missing at {HOST_LIB}")
    return status


def convert_shotlist_to_toonforge_queue(
    shotlist_path: Path,
    output_queue_path: Path,
    audio_dir: str = "",
    preset: str = "netflix",
) -> Dict[str, Any]:
    if not shotlist_path.exists():
        halt_and_escalate("toonforge_render", f"Shotlist missing: {shotlist_path}", output_queue_path.parent)
    raw = json.loads(shotlist_path.read_text(encoding="utf-8"))
    shots: List[Dict[str, Any]] = raw.get("shots", raw if isinstance(raw, list) else [])
    episode_id = raw.get("episode_id", shotlist_path.stem.replace("_COLAB_SHOTLIST", ""))

    queue_jobs: List[Dict[str, Any]] = []
    for idx, shot in enumerate(shots, start=1):
        shot_id = shot.get("shot_id") or shot.get("job_id") or f"{episode_id}_S{idx:03d}"
        speaker = (shot.get("speaker") or shot.get("host") or "karma").strip().lower()
        duration_sec = float(
            shot.get("duration_sec")
            or shot.get("estimated_sec")
            or shot.get("est_sec")
            or shot.get("est_duration_sec")
            or shot.get("target_sec")
            or (float(shot.get("word_count", 0)) / 3.255 if shot.get("word_count") else 12.0)
        )
        text = shot.get("text") or shot.get("dialogue") or ""
        audio_file = shot.get("audio_filename") or f"{shot_id}.wav"
        audio_path = str(Path(audio_dir) / audio_file) if audio_dir else audio_file

        queue_jobs.append({
            "priority": idx,
            "job_id": shot_id,
            "episode_id": episode_id,
            "engine": "toonforge_blender_metal",
            "preset": preset,
            "blender_plugin": str(BRIDGE_DIR / "plugins/render_cinema_shot.py"),
            "host_identity": {
                "speaker": speaker,
                "identity_lock": True,
                "allow_identity_substitution": False,
                "allow_voice_substitution": False,
                "reference_image": shot.get("reference_image") or f"{speaker.upper()}_MASTER.png",
            },
            "audio_stem": audio_path,
            "duration_sec": round(duration_sec, 2),
            "dialogue_preview": text[:160],
            "render_guardrails": {
                "resolution": "1920x1080",
                "fps": 30,
                "color_transform": "AgX - Medium High Contrast",
                "cycles_samples": 32,
                "fixed_threads": 3,
                "ram_budget_gb": 8,
            },
            "compliance": {
                "clear_hud_tint": "0x0B0C12@0.12",
                "clear_hud_rim": "0xFFFFFF@0.30",
                "clear_hud_blur_radius": 0,
                "rule_16_illustration_tag": True,
                "target_lufs": -14.0,
                "studio_rules_locked": 300,
                "min_episode_runtime_min": 26.0,
                "fail_fast_department_escalation": True,
                "departments_enforced": list(DEPARTMENT_ROUTING.values()),
            },
            "status": "QUEUED",
        })

    payload = {
        "schema_version": "toonforge_jinxd_queue_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "episode_id": episode_id,
        "source_shotlist": str(shotlist_path),
        "total_jobs": len(queue_jobs),
        "total_estimated_sec": round(sum(j["duration_sec"] for j in queue_jobs), 2),
        "bridge_endpoint": "http://127.0.0.1:8000",
        "web_studio_url": "http://localhost:5173",
        "jobs": queue_jobs,
    }
    output_queue_path.parent.mkdir(parents=True, exist_ok=True)
    output_queue_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {
        "episode_id": episode_id,
        "output_queue": str(output_queue_path),
        "total_jobs": len(queue_jobs),
        "total_estimated_min": round(payload["total_estimated_sec"] / 60.0, 2),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="JiN-Xd <-> ToonForge Unified Studio Adapter")
    ap.add_argument("--status", action="store_true", help="Print live ToonForge bridge health & binary status")
    ap.add_argument("--convert-shotlist", type=str, help="Path to a JiN-Xd shotlist JSON to convert to ToonForge queue")
    ap.add_argument("--output-queue", type=str, help="Destination path for ToonForge queue JSON")
    ap.add_argument("--audio-dir", type=str, default="", help="Optional local folder containing generated WAV stems")
    args = ap.parse_args()

    if args.status:
        print(json.dumps(check_status(), indent=2))
    if args.convert_shotlist:
        src = Path(args.convert_shotlist)
        dst = Path(args.output_queue) if args.output_queue else src.with_name(src.stem + "_TOONFORGE_QUEUE.json")
        res = convert_shotlist_to_toonforge_queue(src, dst, audio_dir=args.audio_dir)
        print(json.dumps(res, indent=2))
    if not args.status and not args.convert_shotlist:
        print(json.dumps(check_status(), indent=2))


if __name__ == "__main__":
    main()

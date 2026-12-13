#!/opt/homebrew/bin/python3
"""
10_executive_swarm_orchestrator.py — Unified End-to-End Studio Command Orchestrator ($0.00 Local)
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent


def _load_mod(filename: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, BASE_DIR / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m01 = _load_mod("01_zero_cost_enforcer.py", "m01")
m02 = _load_mod("02_showrunner_parser.py", "m02")
m03 = _load_mod("03_wardrobe_hmu_continuity.py", "m03")
m04 = _load_mod("04_true_crime_research_osint.py", "m04")
m06 = _load_mod("06_legal_pio_accountability.py", "m06")
m07 = _load_mod("07_voice_rhubarb_lipsync.py", "m07")
m08 = _load_mod("08_blender_usd_soundstage.py", "m08")
m09 = _load_mod("09_broadcast_social_mastering.py", "m09")


def run_full_studio_pipeline(
    title: str,
    premise_or_transcript: str,
    public_comments: Optional[List[str]] = None,
) -> Dict[str, Any]:
    router = m01.CloudStorageRouter()
    exec_dir = router.subdir("00_EXECUTIVE_COMMAND")
    slug = m01.safe_slug(title)

    # 1. OSINT Timeline & Contradiction Audit
    research = m04.TrueCrimeResearchOSINT(router).build_contradiction_timeline(slug, premise_or_transcript)

    # 2. Showrunner Screenplay & Parsing
    script_res = m02.draft_and_parse_episode(title, premise_or_transcript, router)
    fountain_text = Path(script_res["fountain_path"]).read_text(encoding="utf-8")

    # 3. Wardrobe, Hair & Makeup Continuity
    hmu_res = m03.WardrobeHMUTracker(router).generate_continuity_sheet(slug, script_res["parsed"])

    # 4. Legal E&O Clearance & Audience Accountability
    legal_desk = m06.LegalPIOAccountabilityDesk(router)
    eo_res = legal_desk.run_eo_clearance(slug, fountain_text)
    acc_res = legal_desk.audit_hard_questions(slug, public_comments or [], fountain_text)

    # 5. Multi-Host Voice Synthesis & Lip-Sync
    audio_res = m07.VoiceAndLipSyncEngine(router).build_episode_audio_and_lipsync(slug, script_res["parsed"])

    # 6. Blender 3D Soundstage Render
    stage_res = m08.BlenderSoundstageEngine(router).render_stage_plate(slug, audio_res["total_duration_sec"])

    # 7. Broadcast (-24 LKFS), Streaming (-14 LUFS), 9:16 Vertical & QC
    final_res = m09.BroadcastAndSocialMastering(router).package_deliverables(
        slug,
        Path(stage_res["raw_stage_video"]),
        Path(audio_res["master_wav"]),
        Path(audio_res["srt_path"]),
    )

    summary = {
        "pipeline": "JiN-Xd Autonomous Studio Command",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "cost_usd": 0.0,
        "episode_slug": slug,
        "storage_mode": router.mode,
        "eo_cleared": eo_res["report"]["eo_cleared"],
        "wardrobe_continuity": hmu_res["continuity_path"],
        "research_dossier": research["dossier_path"],
        "public_accountability": acc_res["accountability_path"],
        "final_deliverables": final_res,
    }
    summary_path = exec_dir / f"{slug}_EXECUTIVE_SUMMARY.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    ep_title = sys.argv[1] if len(sys.argv) > 1 else "Harbor Dispatch Discrepancy"
    ep_notes = (
        Path(sys.argv[2]).read_text(encoding="utf-8")
        if len(sys.argv) > 2 and Path(sys.argv[2]).exists()
        else (
            "At 02:14 AM precinct dispatch logged an emergency call three miles from the harbor. "
            "Security cameras at the dock gate recorded the vehicle entering at 02:02 AM."
        )
    )
    out = run_full_studio_pipeline(
        ep_title,
        ep_notes,
        public_comments=["Why was there a 12-minute gap between the camera timestamp and the dispatch log?"],
    )
    print(json.dumps(out, indent=2))

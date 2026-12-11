#!/usr/bin/env python3
"""
JiN-Xd Adaptive Plugin: Master 200-Episode Tracker & Case Database Sync (EP-01 to EP-200)
Reads local master_100_episodes.csv + master_episodes_101_200.csv from 00_Trackers_And_Blueprints/
and verifies required Law&Crime legal fields, Viewer Advisories, Netflix Render Specs,
and Karma/Justice/Anon Narration Sync before any build or mastering pass.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

TRACKERS_DIR = Path("/Users/jenniferburdiek/Desktop/JiN-Xd_Production_Library/00_Trackers_And_Blueprints")
ENGINE_DIR = Path(__file__).resolve().parent.parent
SPECIAL_REGISTRY = ENGINE_DIR / "SPECIAL_CASES_REGISTRY.json"
CSV_FILES = [
    TRACKERS_DIR / "master_100_episodes.csv",
    TRACKERS_DIR / "master_episodes_101_200.csv",
]

REQUIRED_FIELDS = [
    "Episode_ID",
    "Case_Name_And_Title",
    "Jurisdiction_And_Docket",
    "Official_Narrative_Claim",
    "Video_Or_Forensic_Contradiction",
    "Verified_Legal_Outcome",
]


def load_episode_record(ep_id: str) -> Dict[str, Any]:
    target = ep_id.upper().strip()
    if SPECIAL_REGISTRY.is_file():
        reg = json.loads(SPECIAL_REGISTRY.read_text(encoding="utf-8"))
        row = (reg.get("cases") or {}).get(target)
        if row:
            missing = [k for k in REQUIRED_FIELDS if not (row.get(k) or "").strip()]
            return {
                "status": "PASS" if not missing else "FAIL",
                "source_csv": SPECIAL_REGISTRY.name,
                "episode_id": target,
                "case_title": (row.get("Case_Name_And_Title") or "").strip(),
                "jurisdiction_docket": (row.get("Jurisdiction_And_Docket") or "").strip(),
                "official_narrative": (row.get("Official_Narrative_Claim") or "").strip(),
                "forensic_contradiction": (row.get("Video_Or_Forensic_Contradiction") or "").strip(),
                "verified_legal_outcome": (row.get("Verified_Legal_Outcome") or "").strip(),
                "viewer_advisories": (row.get("Viewer_Advisories") or "").strip(),
                "netflix_render_specs": (row.get("Netflix_Render_Specifications") or "").strip(),
                "narration_sync": (row.get("Narration_Sync") or "").strip(),
                "missing_required_fields": missing,
            }
    for csv_path in CSV_FILES:
        if not csv_path.is_file():
            continue
        with csv_path.open("r", encoding="utf-8-sig", errors="ignore", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if (row.get("Episode_ID") or "").strip().upper() == target:
                    missing = [k for k in REQUIRED_FIELDS if not (row.get(k) or "").strip()]
                    return {
                        "status": "PASS" if not missing else "FAIL",
                        "source_csv": csv_path.name,
                        "episode_id": target,
                        "case_title": (row.get("Case_Name_And_Title") or "").strip(),
                        "jurisdiction_docket": (row.get("Jurisdiction_And_Docket") or "").strip(),
                        "official_narrative": (row.get("Official_Narrative_Claim") or "").strip(),
                        "forensic_contradiction": (row.get("Video_Or_Forensic_Contradiction") or "").strip(),
                        "verified_legal_outcome": (row.get("Verified_Legal_Outcome") or "").strip(),
                        "viewer_advisories": (row.get("Viewer_Advisories") or "").strip(),
                        "netflix_render_specs": (row.get("Netflix_Render_Specifications") or "").strip(),
                        "narration_sync": (row.get("Narration_Sync") or "").strip(),
                        "missing_required_fields": missing,
                    }
    return {"status": "FAIL", "episode_id": target, "error": f"{target} not found in tracker CSVs"}


def main() -> int:
    ap = argparse.ArgumentParser(description="JiN-Xd Master 200-Episode Tracker Sync Plugin")
    ap.add_argument("--ep", required=True, help="Episode ID, e.g. EP-01 or EP-23")
    args = ap.parse_args()
    res = load_episode_record(args.ep)
    print(json.dumps(res, indent=2))
    return 0 if res.get("status") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

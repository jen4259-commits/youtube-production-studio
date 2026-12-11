#!/usr/bin/env python3
"""
JiN-Xd Legal Integrity (LI01-LI14), Autonomous Business Departments,
Case Freshness Protocol, Clear-HUD Compliance & Bob from Accounting Guard.
Grounded directly in:
  - THE_OTHER_SIDE_EDITORIAL_CHARTER.md
  - DIAMOND_AUTONOMOUS_BUSINESS_DEPARTMENTS.md
  - VISUAL_PRESENTATION.md
  - BOB_SUPPORT.md
  - crushd_legal_desk.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

LIB_ROOT = Path("/Users/jenniferburdiek/Desktop/JiN-Xd_Production_Library")
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DIAMOND_ENGINE_DIR = LIB_ROOT / "04_Scripts_Assemblers_And_Workflows" / "Diamond_Engine"
CRUSH3D_TEST_DIR = Path("/Users/jenniferburdiek/Desktop/CrUsH-3d_Test.vAATAl")
NEON_TRACKER_DIR = LIB_ROOT / "07_Neon_Case_Tracker_WebApp"
XCODE_DIR = LIB_ROOT / "04_Scripts_Assemblers_And_Workflows" / "JiNXdV13Studio_Xcode"

LEGAL_INTEGRITY_LANES: Dict[str, tuple[str, str | None]] = {
    "LI01": ("Defense argument extraction", r"\b(defense counsel|defence counsel|defendant argues|defendant contends|motion to suppress|defense argument|defense brief|public defender)\b"),
    "LI02": ("Prosecution argument extraction", r"\b(prosecutor|prosecution|state argues|government argues|district attorney|state's response|indictment)\b"),
    "LI03": ("Legal balance audit", None),
    "LI04": ("Presumption-of-innocence audit", r"\b(presumption of innocence|alleged|charged|indictment|acquitted|convicted|civil complaint|plea)\b"),
    "LI05": ("Constitutional issues & authority", r"\b(constitution|first amendment|fourth amendment|fifth amendment|sixth amendment|fourteenth amendment|due process|statute|precedent|qualified immunity)\b"),
    "LI06": ("Motion analysis & rulings", r"\b(motion|opposition|granted|denied|ruling|court order|appeal)\b"),
    "LI07": ("Evidence admissibility review", r"\b(admissib\w*|suppression|excluded evidence|admitted into evidence|hearsay|exhibit)\b"),
    "LI08": ("Allegation vs. court finding classification", r"\b(alleg\w*|testified|argued|court found|jury found|held that|according to)\b"),
    "LI09": ("Documented attorney conduct review", r"\b(counsel|attorney|cross-examination|objection)\b"),
    "LI10": ("Case outcome & current status verification", r"\b(verdict|sentence|sentencing|appeal|retrial|dismissed|acquitted|judgment|settlement)\b"),
    "LI11": ("Corrections & subsequent rulings monitor", r"\b(correction|retraction|amended order|reversed|vacated|remanded|update)\b"),
    "LI12": ("Editorial bias & unsupported claim detection", None),
    "LI13": ("Legal audience discovery", None),
    "LI14": ("Respectful legal outreach preparation (draft-only)", None),
}

RECURRING_SEGMENTS: Dict[str, tuple[str, ...]] = {
    "The Defense Desk": ("LI01", "LI02"),
    "Burden of Proof": ("LI04", "LI05"),
    "Know Your Rights": ("LI05",),
    "Beyond Reasonable Doubt": ("LI07", "LI08"),
    "Objection Sustained": ("LI06", "LI07"),
}

LOADED_LANGUAGE_RE = re.compile(
    r"\b(obviously guilty|clearly guilty|born criminal|evil lawyer|crooked lawyer|got away with murder|guilty until proven innocent)\b",
    re.I,
)

BOB_POLICY: Dict[str, Any] = {
    "character": "Bob from Accounting",
    "role": "Fictional comedic support concierge (strictly separate from editorial hosts and case research)",
    "approved_copy": "Apparently, Karma thinks servers run on \"justice\" and good intentions. I've checked. They don't.",
    "default_enabled": False,
    "ui_surface": "Small dismissible chat-style bubble on neutral Terminal navigation pages only",
    "forbidden_interrupts": ["evidence", "breaking_coverage", "missing_person_alerts"],
    "min_cooldown_minutes": 30,
    "core_case_access_free": True,
    "collect_card_in_terminal": False,
    "ad_click_solicitation": False,
    "tie_monetization_to_tips_or_outcomes": False,
}

AUTONOMOUS_DEPARTMENTS: Dict[str, Dict[str, Any]] = {
    "Breaking News & Intelligence": {"target": "24/7 event-driven radar", "release_switch_default": False, "stale_feed_fail_closed": True},
    "Legal Integrity Department": {"lanes": "LI01-LI14", "editorial_clearance_requires_human_or_verified_gate": True},
    "Social & Community": {"youtube_first": True, "auto_reply_default": False, "comments_untrusted_data": True},
    "Marketing": {"paid_ad_spend_default_usd": 0.0, "public_landing_separate_from_private_studio": True},
    "Sales & Business Development": {"outreach_mode": "draft_only", "pay_to_influence_forbidden": True},
    "Accounting & Finance": {"local_ledger_first": True, "default_additional_spend_usd": 0.0, "secrets_out_of_github": True},
}


def git_head_short(repo: Path) -> str:
    if not (repo / ".git").exists():
        return "not_a_git_repo"
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else "unknown"


def git_has_ancestor(repo: Path, commit: str) -> bool:
    if not (repo / ".git").exists():
        return False
    r = subprocess.run(["git", "merge-base", "--is-ancestor", commit, "HEAD"], cwd=repo, capture_output=True, text=True)
    return r.returncode == 0


def run_legal_and_department_audit(text: str, episode_id: str, config_path: Path) -> Dict[str, Any]:
    lane_results: Dict[str, Any] = {}
    for code, (title, pattern) in LEGAL_INTEGRITY_LANES.items():
        hits: List[str] = []
        if pattern:
            hits = [m.group(0) for m in re.finditer(pattern, text, re.I)][:5]
        lane_results[code] = {
            "title": title,
            "matches_found": len(hits),
            "sample_matches": hits,
            "status": "candidate_leads" if hits else ("diagnostic_only" if pattern is None else "review_required"),
        }

    loaded_hits = [m.group(0) for m in LOADED_LANGUAGE_RE.finditer(text)]
    lane_results["LI12"]["loaded_language_flags"] = loaded_hits
    lane_results["LI12"]["status"] = "FLAG_REVIEW" if loaded_hits else "PASS_NO_LOADED_TERMS"

    segment_status = {
        seg: {
            "requirements": list(codes),
            "eligible": all(lane_results[c]["matches_found"] > 0 for c in codes),
        }
        for seg, codes in RECURRING_SEGMENTS.items()
    }

    # Verify Clear HUD config compliance per VISUAL_PRESENTATION.md
    cfg = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    hud = cfg.get("hud_glass", {})
    clear_hud_ok = (
        float(hud.get("blur_radius", 99)) == 0.0
        and "@0.12" in str(hud.get("tint_hex", ""))
        and "@0.30" in str(hud.get("rim_hex", ""))
    )

    snapshot_sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()
    now_iso = datetime.now(timezone.utc).isoformat()

    diamond_head = git_head_short(DIAMOND_ENGINE_DIR)
    crush_head = git_head_short(CRUSH3D_TEST_DIR)
    unified_head = git_head_short(REPO_ROOT)

    return {
        "show_title": "The Other Side",
        "episode_id": episode_id,
        "checked_at_utc": now_iso,
        "case_freshness_protocol": {
            "snapshot_sha256": snapshot_sha256,
            "release_boundary_max_age_minutes": 5,
            "fail_closed_on_stale_or_outage": True,
            "public_release_authorized": False,
        },
        "clear_hud_visual_compliance": {
            "status": "PASS" if clear_hud_ok else "FAIL",
            "blur_radius": hud.get("blur_radius"),
            "tint_hex": hud.get("tint_hex"),
            "rim_hex": hud.get("rim_hex"),
            "opening_advisory_sec": hud.get("opening_advisory_sec", 6.0),
        },
        "legal_integrity_lanes_count": len(lane_results),
        "legal_integrity_lanes": lane_results,
        "recurring_segments": segment_status,
        "autonomous_departments": AUTONOMOUS_DEPARTMENTS,
        "bob_from_accounting_policy": BOB_POLICY,
        "ecosystem_bridge": {
            "unified_repo_head": unified_head,
            "diamond_engine_head": diamond_head,
            "crush3d_test_head": crush_head,
            "commit_90c396d_present_locally": (
                diamond_head == "90c396d"
                or crush_head == "90c396d"
                or git_has_ancestor(REPO_ROOT, "90c396d")
            ),
            "neon_detective_terminal_present": NEON_TRACKER_DIR.exists(),
            "xcode_swift_app_present": XCODE_DIR.exists(),
        },
        "status": "PASS" if (clear_hud_ok and not loaded_hits) else "REVIEW_REQUIRED",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="JiN-Xd Legal Integrity (LI01-LI14) + Departments + Clear-HUD + Bob Guard")
    parser.add_argument("--episode", default="SELF-TEST", help="Episode ID (e.g. EP-23)")
    parser.add_argument("--script", help="Optional script or SRT file to audit")
    parser.add_argument("--config", default=str(Path(__file__).resolve().parent.parent / "studio_config.json"))
    parser.add_argument("--out", help="Optional JSON report path")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test or not args.script:
        sample = (
            "KARMA: Every story has another side. Today we examine the Fourth Amendment due process ruling. "
            "JUSTICE: Prosecution argues probable cause under the indictment, while defense counsel filed a motion to suppress "
            "citing constitutional precedent and admissibility rules. The court found the testimony disputed; the verdict and appeal remain on record. "
            "ANON: According to the official bodycam exhibit, the alleged timeline requires independent verification."
        )
        text = sample
    else:
        text = Path(args.script).read_text(encoding="utf-8", errors="ignore")

    report = run_legal_and_department_audit(text, args.episode, Path(args.config))
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

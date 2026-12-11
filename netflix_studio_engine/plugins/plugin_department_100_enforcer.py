#!/usr/bin/env python3
"""
JiN-Xd 100-System Departmental Blueprint Enforcer (Rules 1-100)
Enforces:
  - Spec completeness: 35 Legal E&O + 33 Script/Narrative + 32 Broadcast Finishing = 100 rules
  - Rule 53: Lower-Third Character-Count Enforcer (Line 1 <= 42 chars, Line 2 <= 58 chars)
  - Rule 57: Speculation Firewall (flags unattributed mind-reading words)
  - Rule 75: Clear-HUD 90% Safe-Zone Lock (12% tint, 30% hairline, zero blur override)
  - Rule 82: Unintelligible-Audio [inaudible HH:MM:SS] bracket protocol
  - Rule 99: Deterministic BUILD_RECEIPT.json generation
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

ENGINE_DIR = Path(__file__).resolve().parent.parent
SPEC_PATH = ENGINE_DIR / "DEPARTMENT_100_RULES.json"
CONFIG_PATH = ENGINE_DIR / "studio_config.json"

SPECULATION_RE = re.compile(
    r"\b(she panicked|he panicked|he plotted|she plotted|secretly wanted|knew he was guilty|knew she was guilty)\b",
    re.I,
)
BAD_INAUDIBLE_RE = re.compile(r"\[(?:inaudible|unintelligible)\]", re.I)


def enforce_department_100(
    episode_id: str,
    script_text: str = "",
    chyrons: List[tuple[str, str]] | None = None,
    receipt_out: Path | None = None,
) -> Dict[str, Any]:
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    depts = spec.get("departments", [])
    dept_counts = {d["id"]: len(d.get("rules", [])) for d in depts}
    total_rules = sum(dept_counts.values())

    failures: List[str] = []
    warnings: List[str] = []

    if total_rules != 100:
        failures.append(f"Expected 100 departmental rules, found {total_rules}")

    # Rule 75 Clear-HUD check
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {}
    hud = cfg.get("hud_glass", {})
    clear_hud_ok = (
        float(hud.get("blur_radius", 99)) == 0.0
        and "@0.12" in str(hud.get("tint_hex", ""))
        and "@0.30" in str(hud.get("rim_hex", ""))
    )
    if not clear_hud_ok:
        failures.append("Rule 75 Clear-HUD override failed: expected blur_radius=0, tint=@0.12, rim=@0.30")

    # Rule 53 Lower-Third Character-Count Enforcer
    chyron_violations: List[str] = []
    for idx, (l1, l2) in enumerate(chyrons or [], 1):
        if len(l1) > 42:
            chyron_violations.append(f"Chyron #{idx} Line 1 ({len(l1)} chars > 42): {l1}")
        if len(l2) > 58:
            chyron_violations.append(f"Chyron #{idx} Line 2 ({len(l2)} chars > 58): {l2}")
    if chyron_violations:
        failures.extend(chyron_violations)

    # Rule 57 Speculation Firewall
    spec_hits = [m.group(0) for m in SPECULATION_RE.finditer(script_text)]
    if spec_hits:
        warnings.append(f"Rule 57 Speculation Firewall flagged: {spec_hits}")

    # Rule 82 Timestamped [inaudible HH:MM:SS] check
    untimed_inaudible = BAD_INAUDIBLE_RE.findall(script_text)
    if untimed_inaudible:
        warnings.append("Rule 82: Found untimed [inaudible] tag; add timestamp like [inaudible 02:08:19]")

    receipt = {
        "schema": "BUILD_RECEIPT_V1",
        "series": spec.get("series"),
        "episode_id": episode_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "department_rule_counts": dept_counts,
        "total_departmental_rules": total_rules,
        "clear_hud_locked": clear_hud_ok,
        "spec_sha256": hashlib.sha256(SPEC_PATH.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(script_text.encode("utf-8")).hexdigest() if script_text else None,
        "status": "PASS" if not failures else "FAIL",
        "failures": failures,
        "warnings": warnings,
    }
    if receipt_out:
        receipt_out.parent.mkdir(parents=True, exist_ok=True)
        receipt_out.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description="JiN-Xd 100-System Departmental Blueprint Enforcer")
    parser.add_argument("--episode", default="EP-23")
    parser.add_argument("--script", help="Optional script path")
    parser.add_argument("--receipt-out", help="Optional BUILD_RECEIPT.json output path")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    text = Path(args.script).read_text(encoding="utf-8", errors="ignore") if args.script else (
        "KARMA: According to the court docket, the 911 recording at 02:08:19 [inaudible 02:08:19] contradicts the written report."
    )
    sample_chyrons = [("THE OTHER SIDE | EVIDENCE RECORD", "Verified Public Docket & Primary Court Filing")]
    out_p = Path(args.receipt_out) if args.receipt_out else None
    result = enforce_department_100(args.episode, text, sample_chyrons, out_p)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
JiN-Xd Adaptive Plugin: 'The Other Side' Host Voice Bible & Identity Reference Lock
Enforces crush_production_toolkit/HOST_VOICE_BIBLE.json strictly:
- Show Title: 'The Other Side' (JiN-Xd Productions)
- Canonical Hosts ONLY: Karma, Justice, Anon (zero voice/identity substitution)
- Verifies Approved Master Host Identity Library on disk
- Checks script for canonical sign-off ('Every story has another side.') & zero forbidden spellings ('Anonymous', 'Anan')
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

DEFAULT_BIBLE = Path("/Users/jenniferburdiek/Desktop/JiN-Xd_Production_Library/crush_production_toolkit/HOST_VOICE_BIBLE.json")


def verify_host_identity_lock(bible_path: Path = DEFAULT_BIBLE, script_path: Path | None = None) -> Dict[str, Any]:
    failures: List[str] = []
    warnings: List[str] = []

    if not bible_path.is_file():
        return {"status": "FAIL", "failures": [f"Missing HOST_VOICE_BIBLE.json at {bible_path}"]}

    bible = json.loads(bible_path.read_text(encoding="utf-8"))
    show_title = bible.get("show_title", "")
    if show_title != "The Other Side":
        failures.append(f"Unexpected show_title: {show_title!r} (expected 'The Other Side')")

    lock = bible.get("voice_and_caption_lock", {})
    if lock.get("allow_voice_substitution", True):
        failures.append("Voice substitution MUST be false in HOST_VOICE_BIBLE.json")
    if lock.get("allow_identity_substitution", True):
        failures.append("Identity substitution MUST be false in HOST_VOICE_BIBLE.json")

    hosts = bible.get("hosts", {})
    required_hosts = ["karma", "justice", "anon"]
    missing_hosts = [h for h in required_hosts if h not in hosts]
    if missing_hosts:
        failures.append(f"Missing canonical hosts in Voice Bible: {missing_hosts}")

    master_lib = Path(lock.get("canonical_master_library", ""))
    master_lib_exists = master_lib.is_dir()
    master_files: List[str] = []
    if master_lib_exists:
        master_files = sorted(p.name for p in master_lib.rglob("*") if p.is_file() and not p.name.startswith("."))
        joined = " ".join(master_files).lower()
        for h in ("karma", "justice", "anon"):
            if h not in joined:
                warnings.append(f"No filename containing '{h}' found directly inside {master_lib}")
    else:
        warnings.append(f"Canonical master library path not present on disk: {master_lib}")

    script_checks: Dict[str, Any] = {}
    if script_path and script_path.is_file():
        txt = script_path.read_text(encoding="utf-8", errors="ignore")
        signoff = bible.get("broadcast_standard", {}).get("closing_signoff", "Every story has another side.")
        has_signoff = signoff.lower() in txt.lower()
        forbidden = re.findall(r"\b(Anonymous|Anan)\b", txt, re.IGNORECASE)
        script_checks = {
            "script": str(script_path),
            "has_closing_signoff": has_signoff,
            "forbidden_host_spellings": forbidden,
        }
        if not has_signoff:
            warnings.append(f"Script missing Karma closing sign-off: {signoff!r}")
        if forbidden:
            failures.append(f"Script contains forbidden host spellings: {sorted(set(forbidden))}")

    return {
        "status": "PASS" if not failures else "FAIL",
        "show_title": show_title,
        "studio": bible.get("studio"),
        "canonical_hosts": [hosts[h].get("spelling", h) for h in required_hosts if h in hosts],
        "voice_engine": lock.get("voice_engine"),
        "voice_substitution_blocked": not lock.get("allow_voice_substitution", True),
        "identity_substitution_blocked": not lock.get("allow_identity_substitution", True),
        "canonical_master_library": str(master_lib),
        "canonical_master_library_found": master_lib_exists,
        "canonical_reference_asset_count": len(master_files),
        "script_checks": script_checks,
        "failures": failures,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="JiN-Xd 'The Other Side' Host Voice Bible & Identity Lock")
    ap.add_argument("--bible", default=str(DEFAULT_BIBLE))
    ap.add_argument("--script", default="")
    args = ap.parse_args()
    res = verify_host_identity_lock(Path(args.bible), Path(args.script) if args.script else None)
    print(json.dumps(res, indent=2))
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

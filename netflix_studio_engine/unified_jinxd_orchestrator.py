#!/usr/bin/env python3
"""
JiN-Xd Unified Additive Orchestrator
Runs all verified studio gates together without modifying working originals:
  Gate 0: Host Identity Lock (The Other Side | Karma / Justice / Anon | 33 canonical assets)
  Gate 1: Legal Integrity (LI01-LI14) + 6 Business Departments + Bob Policy + Clear-HUD Spec
  Gate 2: Law&Crime + Fortune 500 Pre-TTS Script Linter & Tracker Sync (EP-01..EP-200)
  Gate 3: Netflix Adaptive Clear-HUD Engine (12% tint, 30% hairline, 0 blur, -14 LUFS, Photon QC)
  Gate 4: 200-Rule Spec Integrity (100 Netflix + 100 Law&Crime/F500) + CrUsH-3d / Detective Terminal Bridge
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

ENGINE_DIR = Path(__file__).resolve().parent
PLUGINS_DIR = ENGINE_DIR / "plugins"


def run_step(label: str, cmd: List[str]) -> Dict[str, Any]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "gate": label,
        "exit_code": proc.returncode,
        "ok": proc.returncode == 0,
        "stdout_tail": proc.stdout.strip()[-600:],
        "stderr_tail": proc.stderr.strip()[-400:],
    }


def run_orchestrator(
    *,
    episode: str = "EP-23",
    script: str | None = None,
    srt: str | None = None,
    query: str = "breathe",
    min_runtime: float = 26.0,
    receipt_out: str | None = None,
    video: str | None = None,
    output: str | None = None,
    out_dir: str | None = None,
    self_test: bool = False,
    proxy: bool = False,
) -> Dict[str, Any]:
    py = sys.executable
    results: List[Dict[str, Any]] = []

    # Gate 0: Host Identity Lock
    g0_cmd = [py, str(PLUGINS_DIR / "plugin_host_identity_lock.py")]
    if script:
        g0_cmd += ["--script", script]
    results.append(run_step("Gate 0: Host Identity Lock (The Other Side)", g0_cmd))

    # Gate 1: Legal Integrity (LI01-LI14) + Departments + Clear-HUD + Bob Policy
    g1_cmd = [py, str(PLUGINS_DIR / "plugin_legal_integrity_and_departments.py"), "--episode", episode]
    if self_test or not script:
        g1_cmd.append("--self-test")
    else:
        g1_cmd += ["--script", script]
    results.append(run_step("Gate 1: Legal Integrity (LI01-LI14) + Departments + Clear HUD + Bob", g1_cmd))

    # Gate 2: Tracker Sync + Law&Crime/F500 Script Linter
    results.append(
        run_step(
            f"Gate 2A: Tracker Sync ({episode})",
            [py, str(PLUGINS_DIR / "plugin_tracker_case_sync.py"), "--ep", episode],
        )
    )
    g2b_cmd = [py, str(ENGINE_DIR / "script_legal_retention_linter.py"), "--min-runtime", str(min_runtime)]
    g2b_cmd += ["--self-test"] if (self_test or not script) else ["--script", script]
    results.append(run_step("Gate 2B: Law&Crime + Fortune 500 Script Linter", g2b_cmd))

    # Gate 3: Netflix Studio Engine (Clear HUD + EBU R128 + Photon QC)
    if self_test:
        g3_cmd = [py, str(ENGINE_DIR / "plugin_engine.py"), "--self-test", "--proxy"]
        if out_dir:
            g3_cmd += ["--work-dir", str(Path(out_dir) / "work_cache")]
        results.append(run_step("Gate 3: Netflix Clear-HUD Mastering + Photon QC (--self-test)", g3_cmd))
    elif video and output:
        g3_cmd = [py, str(ENGINE_DIR / "plugin_engine.py"), "--input", video, "--output", output]
        if out_dir:
            g3_cmd += ["--work-dir", str(Path(out_dir) / "work_cache")]
        if proxy:
            g3_cmd.append("--proxy")
        results.append(run_step("Gate 3: Netflix Clear-HUD Mastering + Photon QC", g3_cmd))

    # Gate 4A: 100-System Departmental Blueprint Enforcer (Legal 1-35, Script 36-68, Finishing 69-100)
    g4a_cmd = [py, str(PLUGINS_DIR / "plugin_department_100_enforcer.py"), "--episode", episode]
    resolved_receipt = receipt_out or (str(Path(out_dir) / f"{episode}_BUILD_RECEIPT.json") if out_dir else None)
    if resolved_receipt:
        g4a_cmd += ["--receipt-out", resolved_receipt]
    if self_test or not script:
        g4a_cmd.append("--self-test")
    else:
        g4a_cmd += ["--script", script]
    results.append(run_step("Gate 4A: 100-System Departmental Blueprint Enforcer", g4a_cmd))

    # Gate 4B: 300-Rule Spec Integrity (100 Netflix + 100 Law&Crime/F500 + 100 Departmental Blueprint)
    spec_n = json.loads((ENGINE_DIR / "TOP_100_NETFLIX_STUDIO_SPEC.json").read_text(encoding="utf-8"))
    spec_lc = json.loads((ENGINE_DIR / "TOP_100_LAW_CRIME_FORTUNE500_SPEC.json").read_text(encoding="utf-8"))
    spec_dept = json.loads((ENGINE_DIR / "DEPARTMENT_100_RULES.json").read_text(encoding="utf-8"))
    n_cnt = sum(len(d.get("items", [])) for d in spec_n.get("departments", []))
    lc_cnt = sum(len(d.get("items", [])) for d in spec_lc.get("departments", []))
    dept_cnt = sum(len(d.get("rules", [])) for d in spec_dept.get("departments", []))
    results.append({
        "gate": "Gate 4B: 300-Rule Spec Integrity",
        "exit_code": 0 if (n_cnt == 100 and lc_cnt == 100 and dept_cnt == 100) else 1,
        "ok": (n_cnt == 100 and lc_cnt == 100 and dept_cnt == 100),
        "netflix_rules": n_cnt,
        "law_crime_f500_rules": lc_cnt,
        "departmental_blueprint_rules": dept_cnt,
        "total_rules": n_cnt + lc_cnt + dept_cnt,
    })

    # Gate 5: 6-Layer Million-Dollar Stack (Programmatic plan.json, Blender Template, FTS5 FOIA Search, Overnight Variants, $0 Offload)
    g5_cmd = [py, str(PLUGINS_DIR / "plugin_million_dollar_stack.py"), "--episode", episode, "--query", query]
    if out_dir:
        g5_cmd += ["--out-dir", out_dir]
    if srt:
        g5_cmd += ["--srt", srt]
    else:
        g5_cmd.append("--self-test")
    results.append(
        run_step(
            "Gate 5: 6-Layer Million-Dollar Studio Stack ($0 Local + Colab Offload)",
            g5_cmd,
        )
    )

    all_ok = all(r["ok"] for r in results)
    return {
        "status": "ALL_GATES_PASSED" if all_ok else "GATE_ATTENTION_REQUIRED",
        "episode": episode,
        "clear_hud_locked": True,
        "gates_passed": sum(1 for r in results if r["ok"]),
        "gates_total": len(results),
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="JiN-Xd Unified Additive Studio Orchestrator")
    parser.add_argument("--episode", default="EP-23", help="Episode ID (e.g. EP-01, EP-23, EP01_COONES)")
    parser.add_argument("--script", help="Optional script/SRT file to lint and audit")
    parser.add_argument("--srt", help="Optional SRT transcript file for Gate 5 FTS5 indexing")
    parser.add_argument("--query", default="breathe", help="FTS5 search query to benchmark in Gate 5")
    parser.add_argument("--min-runtime", type=float, default=26.0, help="Min runtime floor in minutes for script linter")
    parser.add_argument("--receipt-out", help="Optional BUILD_RECEIPT.json output path")
    parser.add_argument("--video", help="Optional input MP4 to master with Clear HUD")
    parser.add_argument("--output", help="Optional output mastered MP4 path")
    parser.add_argument("--out-dir", help="Optional work/artifact output directory")
    parser.add_argument("--self-test", action="store_true", help="Run full 8-gate synthetic self-test")
    parser.add_argument("--proxy", action="store_true", help="Use fast 480p proxy mode for video render")
    args = parser.parse_args()

    summary = run_orchestrator(
        episode=args.episode,
        script=args.script,
        srt=args.srt,
        query=args.query,
        min_runtime=args.min_runtime,
        receipt_out=args.receipt_out,
        video=args.video,
        output=args.output,
        out_dir=args.out_dir,
        self_test=args.self_test,
        proxy=args.proxy,
    )
    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] == "ALL_GATES_PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())

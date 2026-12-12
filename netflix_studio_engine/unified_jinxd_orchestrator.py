#!/usr/bin/env python3
"""
JiN-Xd Unified Additive Orchestrator
Runs all verified studio gates together without modifying working originals:
  Gate 0: Host Identity Lock (The Other Side | Karma / Justice / Anon | 33 canonical assets)
  Gate 1: Legal Integrity (LI01-LI14) + 6 Business Departments + Bob Policy + Clear-HUD Spec
  Gate 2: Law&Crime + Fortune 500 Pre-TTS Script Linter & Tracker Sync (EP-01..EP-200)
  Gate 3: Netflix Adaptive Clear-HUD Engine (12% tint, 30% hairline, 0 blur, -14 LUFS, Photon QC)
  Gate 4: 400-Rule Spec Integrity (300 Core + 100 Cloud-5TB) + CrUsH-3d / Detective Terminal Bridge
  Gate 5: 6-Layer Million-Dollar Studio Stack ($0 Local + Colab Offload)
  Gate 6: 5 TB Cloud-Primary Ephemeral Tier & Freshness Guard
"""
from __future__ import annotations

import argparse
import json
import math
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
    retention_manifest: str | None = None,
) -> Dict[str, Any]:
    py = sys.executable
    results: List[Dict[str, Any]] = []
    if not self_test:
        required = {"script": script, "srt": srt, "video": video, "retention_manifest": retention_manifest}
        missing = [key for key, value in required.items() if not value or not Path(value).is_file()]
        if not output:
            missing.append("output")
        elif video and Path(output).resolve() == Path(video).resolve():
            missing.append("distinct output path")
        elif Path(output).exists() or Path(str(output) + ".sha256.json").exists():
            missing.append("fresh output and receipt paths (use a new revision)")
        if proxy:
            missing.append("non-proxy master")
        if not math.isfinite(min_runtime) or min_runtime <= 0:
            missing.append("positive runtime floor")
        if missing:
            return {"status": "GATE_ATTENTION_REQUIRED", "episode": episode,
                    "mode": "production", "missing": missing, "results": [],
                    "gates_passed": 0, "gates_total": 0}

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

    # Gate 4B: 600-Rule Spec Integrity (300 Core + 100 Cloud-5TB + 100 Viewer Retention + 100 CrUsH-3D Assets)
    spec_n = json.loads((ENGINE_DIR / "TOP_100_NETFLIX_STUDIO_SPEC.json").read_text(encoding="utf-8"))
    spec_lc = json.loads((ENGINE_DIR / "TOP_100_LAW_CRIME_FORTUNE500_SPEC.json").read_text(encoding="utf-8"))
    spec_dept = json.loads((ENGINE_DIR / "DEPARTMENT_100_RULES.json").read_text(encoding="utf-8"))
    spec_cloud = json.loads((ENGINE_DIR / "CLOUD_100_ENHANCEMENTS_SPEC.json").read_text(encoding="utf-8"))
    spec_ret = json.loads((ENGINE_DIR / "RETENTION_100_SPEC.json").read_text(encoding="utf-8"))
    spec_crush = json.loads((ENGINE_DIR / "CRUSH3D_100_ASSETS_AND_PLUGINS_SPEC.json").read_text(encoding="utf-8"))
    n_cnt = sum(len(d.get("items", [])) for d in spec_n.get("departments", []))
    lc_cnt = sum(len(d.get("items", [])) for d in spec_lc.get("departments", []))
    dept_cnt = sum(len(d.get("rules", [])) for d in spec_dept.get("departments", []))
    cloud_cnt = sum(len(d.get("items", [])) for d in spec_cloud.get("departments", []))
    ret_cnt = len(spec_ret.get("rules", []))
    crush_cnt = len(spec_crush.get("items", []))
    core_ok = n_cnt == 100 and lc_cnt == 100 and dept_cnt == 100
    all_600_ok = core_ok and cloud_cnt == 100 and ret_cnt == 100 and crush_cnt == 100
    results.append({
        "gate": "Gate 4B: 600-Rule Spec Integrity (300 Core + 100 Cloud-5TB + 100 Retention + 100 CrUsH-3D)",
        "exit_code": 0 if all_600_ok else 1,
        "ok": all_600_ok,
        "netflix_rules": n_cnt,
        "law_crime_f500_rules": lc_cnt,
        "departmental_blueprint_rules": dept_cnt,
        "cloud_enhancement_rules": cloud_cnt,
        "viewer_retention_rules": ret_cnt,
        "crush3d_asset_plugin_rules": crush_cnt,
        "core_rules": n_cnt + lc_cnt + dept_cnt,
        "total_rules": n_cnt + lc_cnt + dept_cnt + cloud_cnt + ret_cnt + crush_cnt,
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

    # Gate 6: 5 TB Cloud-Primary Asset Tier & Freshness Guard
    g6_mode = "self-test" if self_test else "status"
    results.append(
        run_step(
            "Gate 6: 5 TB Cloud-Primary Asset Tier & Freshness Guard",
            [py, str(PLUGINS_DIR / "plugin_cloud_5tb_tier.py"), g6_mode],
        )
    )

    # Gate 7: Top 100 Viewer Retention & CrUsH-3D 100 Assets Registry Check
    from netflix_studio_engine.plugins.plugin_viewer_retention_100 import audit_script_retention, status_summary as ret_summary
    from netflix_studio_engine.plugins.plugin_crush3d_animation_100 import status_summary as crush_summary
    if self_test:
        ret_probe = audit_script_retention(
            f"{episode}: Unsealed Docket Contradictions on Record",
            [{"duration_sec": 3.0, "text": "At 2:14 a.m., dispatch logs conflict with report."}, {"duration_sec": 8.0, "text": "Here is what court records confirm next."}],
            chapters=["00:00 Hook", "01:00 Claim", "05:00 Footage", "12:00 Docket", "20:00 What Remains Unverified"],
            has_next_ep_bridge=True,
            clear_hud_blur_radius=0,
        )
    else:
        try:
            manifest = json.loads(Path(retention_manifest).read_text(encoding="utf-8"))
            segments = manifest["segments"]
            chapters = manifest["chapters"]
            if not isinstance(segments, list) or not segments or not isinstance(chapters, list) or not chapters:
                raise ValueError("Empty production timeline")
            if not all(math.isfinite(float(seg["duration_sec"])) and float(seg["duration_sec"]) > 0 for seg in segments):
                raise ValueError("Invalid segment durations")
            if sum(float(seg["duration_sec"]) for seg in segments) < min_runtime * 60:
                raise ValueError("Production timeline shorter than runtime floor")
            from netflix_studio_engine.enterprise_foundation import sha256_file
            if manifest["script_sha256"] != sha256_file(script) or manifest["srt_sha256"] != sha256_file(srt) or manifest["input_video_sha256"] != sha256_file(video):
                raise ValueError("Timeline does not match episode inputs")
            ret_probe = audit_script_retention(
                manifest["title"], segments, chapters=chapters,
                has_next_ep_bridge=manifest.get("has_next_ep_bridge") is True,
                clear_hud_blur_radius=manifest["clear_hud_blur_radius"],
            )
        except Exception as exc:
            ret_probe = {"passes_gate": False, "retention_score": 0, "error": str(exc)}
    rs = ret_summary()
    cs = crush_summary()
    g7_ok = bool(ret_probe["passes_gate"] and rs["total_rules"] == 100 and cs["total_assets_and_plugins"] == 100)
    results.append({
        "gate": "Gate 7: Viewer Retention (100) & CrUsH-3D Assets/Plugins (100) Verification",
        "exit_code": 0 if g7_ok else 1,
        "ok": g7_ok,
        "retention_probe_score": ret_probe["retention_score"],
        "mode": "synthetic" if self_test else "production",
        "error": ret_probe.get("error"),
        "retention_rules": rs["total_rules"],
        "crush3d_assets_plugins": cs["total_assets_and_plugins"],
    })

    if not self_test:
        try:
            from netflix_studio_engine.enterprise_foundation import write_media_receipt
            if not all(r["ok"] for r in results):
                raise ValueError("Earlier checks failed; media proof not issued")
            proof = write_media_receipt(output, str(output) + ".sha256.json", min_runtime * 60)
            results.append({"gate": "Gate 8: actual master media proof", "ok": True, "proof": proof})
        except Exception as exc:
            results.append({"gate": "Gate 8: actual master media proof", "ok": False, "error": str(exc)})
    all_ok = all(r["ok"] for r in results)
    return {
        "status": (("SELF_TEST_PASSED" if self_test else "PRODUCTION_CHECKS_PASSED") if all_ok else "GATE_ATTENTION_REQUIRED"),
        "mode": "self_test" if self_test else "production",
        "publication_authorized": False,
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
    parser.add_argument("--retention-manifest", help="Actual episode timeline JSON with input SHA-256 bindings")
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
        retention_manifest=args.retention_manifest,
    )
    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] in {"SELF_TEST_PASSED", "PRODUCTION_CHECKS_PASSED"} else 1


if __name__ == "__main__":
    sys.exit(main())

#!/opt/homebrew/bin/python3
"""
Principal Systems Architect & Lead QA Engineer — Studio Audit & Live End-to-End Wiring Verification
Merges exact SHA-256 file deduplication, AST function-level duplicate ranking, multi-language stub/paid-key
scanning, local CLI inventory, smoke-test .fountain generation, and live E2E FFmpeg mastering.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_DIR = Path("/Users/jenniferburdiek/Desktop/Studio_Command")
NETFLIX_ENGINE_DIR = Path(
    "/Users/jenniferburdiek/Desktop/JiN-Xd_Production_Library/"
    "04_Scripts_Assemblers_And_Workflows/netflix_studio_engine"
)
CLOUD_SUITE = Path.home() / "5TB_Executive_Suite"

CANONICAL_PRIORITY = [
    "studio_orchestrator.py",
    "studio_departments.py",
    "genre_engine.py",
    "horror_look_fx.py",
    "setup_executive_suite.sh",
    "audit_and_wire_studio.py",
]

REQUIRED_LOCAL_TOOLS = [
    "python3",
    "ffmpeg",
    "ffprobe",
    "exiftool",
    "mediainfo",
    "git",
    "rclone",
    "ollama",
]
OPTIONAL_STUDIO_TOOLS = [
    "blender",
    "rhubarb",
    "deface",
    "whisper-cli",
]

DUP_NAME_PATTERN = re.compile(r"(\.bak$|\.before_|_old\b|_v1\b|_v12|_copy|duplicate)", re.I)
STUB_PATTERNS = [
    re.compile(r"\bTODO:\b|\bTODO\b"),
    re.compile(r"\bFIXME\b"),
    re.compile(r"\bPLACEHOLDER\b"),
    re.compile(r"\bNotImplementedError\b"),
    re.compile(r"pass\s*#.*stub"),
    re.compile(r"return\s+None\s*#.*mock"),
]
PAID_SDK_PATTERN = re.compile(
    r"\b(import\s+openai|from\s+openai|import\s+anthropic|from\s+anthropic|"
    r"elevenlabs|runwayml|api\.dev\.runwayml|replicate|heygen|synthesia|"
    r"sk-[a-zA-Z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})\b"
)

if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

from studio_departments import (
    AudioMasteringEngine,
    AutonomousDPRigEngine,
    CloudStorageRouter,
    GenreSignatureEngine,
    MetadataScrubber,
    WardrobeHMUTracker,
    compile_executive_dashboard,
    load_netflix_plugins,
    parse_fountain_script,
    resolve_tool,
)


def resolve_quarantine_dir() -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if CLOUD_SUITE.exists() and os.access(CLOUD_SUITE, os.W_OK):
        return CLOUD_SUITE / "10_ARCHIVE_VAULT" / f"dedup_quarantine_{stamp}"
    return REPO_DIR / "5TB_Cloud_Staging" / "10_ARCHIVE_VAULT" / f"dedup_quarantine_{stamp}"


def check_cli_binaries() -> Dict[str, Any]:
    active: Dict[str, str] = {}
    missing_required: List[str] = []
    missing_optional: List[str] = []
    for tool in REQUIRED_LOCAL_TOOLS + OPTIONAL_STUDIO_TOOLS:
        path = resolve_tool(tool)
        if path:
            active[tool] = path
        elif tool in REQUIRED_LOCAL_TOOLS:
            missing_required.append(tool)
        else:
            missing_optional.append(tool)
    return {
        "active": active,
        "missing_required": missing_required,
        "missing_optional": missing_optional,
    }


def scan_directory(target_dir: Path) -> Dict[str, Any]:
    seen_hashes: Dict[str, Path] = {}
    function_registry: Dict[str, List[Tuple[Path, int]]] = {}
    stubs_found: List[Dict[str, Any]] = []
    paid_found: List[Dict[str, Any]] = []
    syntax_errors: List[Dict[str, Any]] = []
    duplicates_to_quarantine: List[Tuple[Path, str]] = []
    duplicate_functions: List[Dict[str, Any]] = []
    scanned_files = 0

    skip_parts = {".git", "node_modules", "__pycache__", ".work_cache", "5TB_Cloud_Staging", "dedup_quarantine"}

    for p in sorted(target_dir.rglob("*")):
        if any(part.startswith(".venv") or part in skip_parts or part.startswith("dedup_quarantine_") for part in p.parts):
            continue
        if not p.is_file():
            continue
        rel = str(p.relative_to(target_dir))
        if DUP_NAME_PATTERN.search(p.name):
            duplicates_to_quarantine.append((p, "Backup/duplicate filename pattern"))
            continue
        if p.suffix not in {".py", ".js", ".ts", ".tsx", ".mjs", ".sh"}:
            continue

        scanned_files += 1
        content = p.read_text(encoding="utf-8", errors="ignore")

        # Exact SHA-256 duplicate file detection
        file_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if file_hash in seen_hashes:
            existing = seen_hashes[file_hash]
            if existing.name in CANONICAL_PRIORITY:
                duplicates_to_quarantine.append((p, f"Exact SHA-256 duplicate of {existing.name}"))
            else:
                duplicates_to_quarantine.append((existing, f"Exact SHA-256 duplicate of {p.name}"))
                seen_hashes[file_hash] = p
            continue
        seen_hashes[file_hash] = p

        # Placeholder / Stub / Paid-Key pattern check (skip auditor & enforcer regex definitions)
        is_auditor = p.name in {"audit_and_wire_studio.py", "01_zero_cost_enforcer.py"}
        if not is_auditor:
            for lineno, line in enumerate(content.splitlines(), start=1):
                for pat in STUB_PATTERNS:
                    if pat.search(line):
                        stubs_found.append({"file": rel, "line": lineno, "text": line.strip()[:100]})
                        break
                if PAID_SDK_PATTERN.search(line):
                    paid_found.append({"file": rel, "line": lineno, "text": line.strip()[:100]})

        # Python AST empty-body & function-level duplicate check
        if p.suffix == ".py":
            try:
                tree = ast.parse(content)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        body = [
                            n
                            for n in node.body
                            if not (
                                isinstance(n, ast.Expr)
                                and isinstance(n.value, ast.Constant)
                                and isinstance(n.value.value, str)
                            )
                        ]
                        if len(body) == 1 and isinstance(body[0], ast.Pass):
                            stubs_found.append({"file": rel, "line": node.lineno, "text": f"Empty stub: def {node.name}()"})
                        func_len = (node.end_lineno or node.lineno) - node.lineno + 1
                        function_registry.setdefault(node.name, []).append((p, func_len))
            except SyntaxError as exc:
                syntax_errors.append({"file": rel, "line": exc.lineno or 1, "error": exc.msg})

    # Rank duplicate Python functions across files
    for func_name, occurrences in function_registry.items():
        if len(occurrences) > 1 and not func_name.startswith("__"):
            occurrences.sort(key=lambda item: (0 if item[0].name in CANONICAL_PRIORITY else 1, -item[1]))
            winner = occurrences[0]
            for loser in occurrences[1:]:
                if loser[0] != winner[0]:
                    duplicate_functions.append({
                        "function": func_name,
                        "winner": f"{winner[0].name} ({winner[1]} lines)",
                        "weaker": f"{loser[0].name} ({loser[1]} lines)",
                    })

    return {
        "root": str(target_dir),
        "scanned_files": scanned_files,
        "duplicates_to_quarantine": duplicates_to_quarantine,
        "duplicate_functions": duplicate_functions,
        "stubs": stubs_found,
        "paid_sdk_violations": paid_found,
        "syntax_errors": syntax_errors,
    }


def quarantine_duplicates(duplicates: List[Tuple[Path, str]]) -> List[Dict[str, str]]:
    if not duplicates:
        return []
    qdir = resolve_quarantine_dir()
    qdir.mkdir(parents=True, exist_ok=True)
    moved = []
    for fpath, reason in duplicates:
        if fpath.exists():
            dest = qdir / fpath.name
            shutil.move(str(fpath), str(dest))
            moved.append({"file": fpath.name, "reason": reason, "destination": str(dest)})
    return moved


def run_live_e2e_smoke_test() -> Dict[str, Any]:
    router = CloudStorageRouter()
    incoming_dir = REPO_DIR / "incoming_scripts"
    incoming_dir.mkdir(parents=True, exist_ok=True)
    smoke_fountain = incoming_dir / "_smoke_test_ep00.fountain"
    smoke_fountain.write_text(
        "Title: SMOKE TEST\n"
        "Genre: Documentary\n\n"
        "INT. STUDIO - DAY 1\n\n"
        "[[CAST_STATE: HOST_A(wardrobe=\"suit_black\", hair=\"clean\", makeup=\"broadcast\")]]\n\n"
        "HOST A\n"
        "(firm)\n"
        "[[CAM: CAM_1 | LENS: 50mm]] System verification test line.\n",
        encoding="utf-8",
    )

    parsed = parse_fountain_script(smoke_fountain.read_text(encoding="utf-8"))
    wardrobe_state = WardrobeHMUTracker(router.subdir("04_WARDROBE_HMU")).build_continuity(parsed, shoot_day="DAY_01")
    genre_engine = GenreSignatureEngine()
    all_genres = [genre_engine.resolve(g)["genre"] for g in ["Comedy", "Horror", "Documentary", "Noir", "Sci-Fi"]]
    active_genre = genre_engine.resolve(parsed["metadata"].get("genre", "Documentary"))
    dp_rigs = AutonomousDPRigEngine().plan_rigs(parsed, active_genre["genre"])

    voice_dir = router.subdir("02_VOICE_AND_LIPSYNC")
    masters_dir = router.subdir("08_FINAL_MASTERS")
    audio_engine = AudioMasteringEngine()
    first_beat = parsed["scenes"][0]["dialogue"][0]
    raw_wav = voice_dir / "smoke_raw_voice.wav"
    mastered_wav = voice_dir / "smoke_mastered_24lkfs.wav"
    audio_engine.synthesize_test_dialogue(first_beat["text"], first_beat["character"], raw_wav)
    audio_report = audio_engine.master_loudness(raw_wav, mastered_wav, target_lkfs=active_genre["target_lkfs"])

    master_mp4 = masters_dir / "smoke_verified_master.mp4"
    master_report = MetadataScrubber().render_and_scrub_master(
        audio_wav=mastered_wav,
        out_mp4=master_mp4,
        vf_filter=active_genre["ffmpeg_vf"],
        duration_sec=audio_report["duration_sec"],
    )

    plugin_report = load_netflix_plugins()
    dashboard = compile_executive_dashboard(
        router=router,
        parsed_script=parsed,
        wardrobe_state=wardrobe_state,
        genre_spec=active_genre,
        dp_rigs=dp_rigs,
        audio_report=audio_report,
        master_report=master_report,
        plugin_report=plugin_report,
    )

    return {
        "smoke_fountain": str(smoke_fountain),
        "genres_verified": all_genres,
        "scene_count": parsed["scene_count"],
        "dialogue_beats": parsed["dialogue_beat_count"],
        "wardrobe_characters": wardrobe_state["character_count"],
        "dp_rigs_count": len(dp_rigs),
        "audio_duration_sec": audio_report["duration_sec"],
        "audio_target_lkfs": audio_report["target_lkfs"],
        "master_mp4": master_report["output_mp4"],
        "master_codec": master_report["video_codec"],
        "master_size_bytes": master_report["size_bytes"],
        "metadata_clean": master_report["metadata_clean"],
        "netflix_plugins_status": plugin_report["status"],
        "dashboard_manifest": dashboard["manifest_path"],
    }


def main() -> int:
    cli_report = check_cli_binaries()
    targets = [REPO_DIR]
    if NETFLIX_ENGINE_DIR.exists():
        targets.append(NETFLIX_ENGINE_DIR)

    audits = []
    all_dupes: List[Tuple[Path, str]] = []
    for t in targets:
        res = scan_directory(t)
        all_dupes.extend(res["duplicates_to_quarantine"])
        res["duplicates_to_quarantine"] = [
            {"file": str(fp), "reason": r} for fp, r in res["duplicates_to_quarantine"]
        ]
        audits.append(res)

    quarantined = quarantine_duplicates(all_dupes)
    e2e = run_live_e2e_smoke_test()

    total_stubs = sum(len(a["stubs"]) for a in audits)
    total_paid = sum(len(a["paid_sdk_violations"]) for a in audits)
    total_syntax = sum(len(a["syntax_errors"]) for a in audits)

    passed = (
        len(all_dupes) == 0
        and total_stubs == 0
        and total_paid == 0
        and total_syntax == 0
        and e2e["metadata_clean"] is True
        and e2e["master_size_bytes"] > 0
        and e2e["netflix_plugins_status"] == "ALL_CONNECTED"
    )

    report = {
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if passed else "FAIL",
        "paid_cloud_spend_usd": 0.0,
        "summary": {
            "duplicate_files_found": len(all_dupes),
            "quarantined_count": len(quarantined),
            "total_stubs": total_stubs,
            "total_paid_sdk_violations": total_paid,
            "total_syntax_errors": total_syntax,
            "active_modules_wired_pct": 100.0 if passed else 0.0,
        },
        "cli_inventory": cli_report,
        "directory_audits": audits,
        "quarantined_items": quarantined,
        "live_e2e_verification": e2e,
    }
    (REPO_DIR / "STUDIO_AUDIT_REPORT.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

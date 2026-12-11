"""Resolve episode assignments without treating stored claims as verified evidence."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

CATALOG_DIR = "01_Episodes_Master_EP01-EP100"
REPO_ROOT = Path(__file__).resolve().parent

def normalize_episode(value):
    match = re.fullmatch(r"(?:EP-)?(\d{1,3})", value.strip(), re.I)
    if not match or not 1 <= int(match[1]) <= 200:
        raise ValueError("Choose an episode ID from EP-01 to EP-200.")
    return f"EP-{int(match[1]):02d}"

def resolve(episode, library, repo_root=REPO_ROOT):
    episode = normalize_episode(episode)
    bases = [Path(library) / CATALOG_DIR, Path(library) / "01_Episodes_Master_EP101-EP200"]
    folders = []
    for path in sorted(p for base in bases for p in base.glob("EP-*")):
        if not path.is_dir() or path.is_symlink():
            continue
        match = re.match(r"EP-(\d{1,3})(?:_|$)", path.name)
        if match and 1 <= int(match[1]) <= 200 and normalize_episode(match[1]) == episode:
            folders.append(path.name)
    blueprint = Path(repo_root) / "data" / "episodes" / episode / "episode_blueprint.md"
    title = ""
    if blueprint.is_file() and not blueprint.is_symlink() and blueprint.stat().st_size <= 1_000_000:
        with blueprint.open(encoding="utf-8") as stream:
            heading = stream.readline().strip()
        match = re.fullmatch(r"#\s+" + re.escape(episode) + r"\s+[—–-]\s+(.+)", heading)
        if match:
            title = match[1]
    status = ("ambiguous_assignment" if len(folders)>1 else
              "assignment_present" if folders or title else "assignment_missing")
    return {"episode": episode, "status": status, "local_folders": folders,
            "blueprint_title": title, "local_raw_media_required": False,
            "case_evidence_verified": False, "publication_enabled": False,
            "paid_services_enabled": False}

def batch_arguments(assignment, case, plan_only=False):
    if assignment["status"] != "assignment_present":
        raise ValueError("Assignment missing or ambiguous; resolve its identity before starting.")
    case = (case or "").strip()
    if not case or len(case)>250 or "\n" in case or "\r" in case:
        raise ValueError("Supply the exact case or subject with --case; descriptive folder titles may be truncated.")
    def normalized(value):
        return " ".join(re.findall(r"[^\W_]+", value.casefold()))
    identity = normalized(assignment["blueprint_title"] or " ".join(assignment["local_folders"]))
    if len(normalized(case).split()) < 2 or " " + normalized(case) + " " not in " " + identity + " ":
        raise ValueError("The supplied case does not match the assignment title; reconcile the catalog first.")
    args = ["--episode", assignment["episode"], "--case", case, "--fresh-assignment"]
    if plan_only:
        args.append("--plan-only")
    return args

def start(assignment, case, plan_only=False):
    args = batch_arguments(assignment, case, plan_only)
    return subprocess.call([sys.executable, str(REPO_ROOT / "diamond_batch_production.py"), *args], cwd=REPO_ROOT)

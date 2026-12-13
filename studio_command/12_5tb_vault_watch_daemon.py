#!/opt/homebrew/bin/python3
"""
12_5tb_vault_watch_daemon.py — Autonomous 5 TB Vault Drop-Folder & Deduplication Daemon ($0.00)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import time
from pathlib import Path
from typing import Dict

BASE_DIR = Path(__file__).resolve().parent


def _load_mod(filename: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, BASE_DIR / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m01 = _load_mod("01_zero_cost_enforcer.py", "m01")
m10 = _load_mod("10_executive_swarm_orchestrator.py", "m10")


def deduplicate_vault_folder(target_dir: Path) -> Dict[str, int]:
    seen: Dict[str, Path] = {}
    linked = 0
    for item in sorted(target_dir.rglob("*")):
        if not item.is_file() or item.is_symlink():
            continue
        digest = hashlib.sha256(item.read_bytes()).hexdigest()
        if digest in seen:
            item.unlink()
            item.symlink_to(seen[digest])
            linked += 1
        else:
            seen[digest] = item
    return {"unique_assets": len(seen), "duplicates_linked": linked}


def wait_until_copied(path: Path, timeout_sec: int = 20) -> bool:
    last_size = -1
    for _ in range(timeout_sec):
        if not path.exists():
            return False
        curr = path.stat().st_size
        if curr > 0 and curr == last_size:
            return True
        last_size = curr
        time.sleep(1)
    return path.exists() and path.stat().st_size > 0


def watch_vault_loop(poll_sec: int = 3) -> None:
    router = m01.CloudStorageRouter()
    intake_dir = router.subdir("00_EXECUTIVE_COMMAND") / "01_drop_intake"
    done_dir = router.subdir("10_ARCHIVE_VAULT") / "processed_intake"
    assets_dir = router.subdir("03_3D_ASSETS_USD")

    intake_dir.mkdir(parents=True, exist_ok=True)
    done_dir.mkdir(parents=True, exist_ok=True)

    print(f"[5TB Vault Watcher] Monitoring {intake_dir} ($0.00 Local Compute)...")
    while True:
        for file_path in sorted(intake_dir.iterdir()):
            if file_path.name.startswith(".") or file_path.suffix.lower() not in (".txt", ".fountain"):
                continue
            if not wait_until_copied(file_path):
                continue

            raw_text = file_path.read_text(encoding="utf-8", errors="ignore").strip()
            archived = done_dir / f"{int(time.time())}_{file_path.name}"
            shutil.move(str(file_path), str(archived))

            if raw_text:
                title = file_path.stem.replace("_", " ").title()
                print(f"[5TB Vault Watcher] Auto-producing: {title}")
                m10.run_full_studio_pipeline(title, raw_text)
                dedup = deduplicate_vault_folder(assets_dir)
                print(f"[5TB Vault Watcher] Asset Vault Deduplication: {json.dumps(dedup)}")

        time.sleep(poll_sec)


if __name__ == "__main__":
    watch_vault_loop()

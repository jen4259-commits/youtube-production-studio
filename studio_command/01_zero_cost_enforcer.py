#!/opt/homebrew/bin/python3
"""
01_zero_cost_enforcer.py — $0.00 Cost Guardrail, Paid-API Blocker & 5 TB Vault Storage Router
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List

from studio_departments import (
    CANONICAL_PRODUCTION_HOSTS,
    FIVE_TB_DRIVE_VAULT,
    CloudStorageRouter,
)

PAID_API_ENV_VARS = [
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "ELEVENLABS_API_KEY",
    "RUNWAYML_API_SECRET",
    "REPLICATE_API_TOKEN",
    "HEYGEN_API_KEY",
    "SYNTHESIA_API_KEY",
]

PAID_SDK_PATTERN = re.compile(
    r"\b(openai|anthropic|elevenlabs|runwayml|replicate|heygen|synthesia|"
    r"sk-[a-zA-Z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})\b"
)


def enforce_zero_cost_env() -> Dict[str, Any]:
    """Scrubs paid cloud API keys from the active process environment to enforce $0.00 spend."""
    scrubbed: List[str] = []
    for var in PAID_API_ENV_VARS:
        if var in os.environ:
            os.environ.pop(var, None)
            scrubbed.append(var)
    return {
        "paid_cloud_spend_usd": 0.0,
        "scrubbed_env_vars": scrubbed,
        "canonical_hosts_locked": sorted(CANONICAL_PRODUCTION_HOSTS),
        "vault_root_id": FIVE_TB_DRIVE_VAULT["root_folder_id"],
    }


def verify_source_zero_cost(file_path: Path) -> List[Dict[str, Any]]:
    """Checks a source file for accidental paid SDK imports or API keys."""
    violations: List[Dict[str, Any]] = []
    if not file_path.exists() or file_path.name == "01_zero_cost_enforcer.py":
        return violations
    for lineno, line in enumerate(file_path.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
        if PAID_SDK_PATTERN.search(line):
            violations.append({"file": str(file_path), "line": lineno, "text": line.strip()[:100]})
    return violations


from studio_departments import resolve_tool, run_cli

BLENDER_BIN = resolve_tool("blender") or "/opt/homebrew/bin/blender"


def safe_slug(text: str, max_len: int = 64) -> str:
    """Converts an episode title into a clean, filesystem-safe lowercase slug."""
    slug = re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")
    return (slug or "untitled_episode")[:max_len]


def query_local_llm(prompt: str, model: str = "llama3.2", max_tokens: int = 1100) -> str:
    """Queries local Ollama CLI at $0.00; returns empty string if Ollama is not installed locally."""
    ollama_bin = resolve_tool("ollama")
    if not ollama_bin:
        return ""
    try:
        proc = run_cli([ollama_bin, "run", model, prompt], check=False)
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except Exception:
        return ""


if __name__ == "__main__":
    import json

    print(json.dumps(enforce_zero_cost_env(), indent=2))

"""Shared commissioning records; preserve existing provider receipts."""
import sqlite3
import json
import time
from .artifact_lock import artifact_lock
from .commissioning import Commissioning

REVISION = "staff-identity-v1"

def run_shared(path, configurations, router, provider, *, limit=8):
    with artifact_lock(path):
        return Commissioning(path).run(
            configurations,
            lambda worker: router.propose(provider, configurations[worker],
                "State your assigned studio responsibility and one verification step. Do not claim completed work."),
            REVISION, limit=limit)

def import_cloudflare(path, source, configurations):
    """Import validated proposals without replacing existing checkpoints."""
    with artifact_lock(path):
        Commissioning(path)
        from pathlib import Path
        with sqlite3.connect(Path(source).resolve().as_uri()+"?mode=ro",uri=True) as src:
            if src.execute("PRAGMA integrity_check").fetchone()!=("ok",):
                raise ValueError("Source integrity failure")
            rows=src.execute("SELECT worker,response,seconds FROM results WHERE revision=?",
                ("cloudflare:@cf/meta/llama-3.1-8b-instruct:identity-v1",)).fetchall()
        count=0
        with sqlite3.connect(path) as dst:
            for worker,raw,seconds in rows:
                response=json.loads(raw)
                if worker not in configurations or response.get("provider")!="cloudflare" or response.get("state")!="PROPOSAL" or not response.get("text","").strip():
                    raise ValueError("Invalid source receipt")
                count+=dst.execute("INSERT OR IGNORE INTO results VALUES (?,?,?,?)",
                    (worker,REVISION,raw,seconds)).rowcount
        return count

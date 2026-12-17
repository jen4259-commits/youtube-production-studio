"""Persistent, fail-closed production checkpoints and compute budget estimates."""
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

def save_checkpoint(destination, stage, inputs, outputs):
    destination = Path(destination).resolve()
    paths = [Path(p).resolve() for p in [*inputs, *outputs]]
    if not outputs or destination in paths or any(not p.is_file() or not p.stat().st_size for p in paths):
        raise ValueError("Checkpoint requires existing nonempty artifacts")
    data = {"stage": stage, "inputs": {str(Path(p).resolve()): sha256(p) for p in inputs},
            "outputs": {str(Path(p).resolve()): sha256(p) for p in outputs},
            "publication_approved": False}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=destination.parent, delete=False) as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
        tmp = f.name
    os.replace(tmp, destination)
    return data

def can_resume(destination, stage):
    try:
        data = json.loads(Path(destination).read_text())
        return (data["stage"] == stage and bool(data["outputs"]) and
                all(Path(p).is_file() and sha256(p) == digest
                    for group in ("inputs", "outputs") for p, digest in data[group].items()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False

def estimate_gpu(rate, seconds, remaining_budget, authorized=False):
    values = (rate, seconds, remaining_budget)
    if any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Invalid compute budget")
    cost = rate * seconds / 3600
    return {"estimated_cost": cost, "within_budget": cost <= remaining_budget,
            "eligible_for_manual_review": bool(authorized and cost <= remaining_budget),
            "auto_purchase": False, "auto_activate": False}

"""Director intake prototype. Never executes or publishes media."""
import argparse
import json
import re
import sqlite3
import uuid
from pathlib import Path

RULES = {
    "cloud_first": True, "paid_budget_usd": 0,
    "automatic_local_fallback": False, "publication_hold": True,
    "verified_artifacts_required": True, "preserve_approved_assets": True,
}
DIVISIONS = {
    "true_crime": (r"true crime|court case|bodycam|criminal case|the other side", ["primary sources", "due process", "approved host voices", "independent legal review"]),
    "animation": (r"cartoon|animated|animation", ["character continuity", "dialogue synchronization"]),
    "cinema": (r"movie|feature film|cinema", ["4K 24fps target", "cinematic continuity"]),
    "gaming": (r"game|mmorpg|playable", ["playability tests", "asset license review"]),
    "tv_series": (r"tv series|television series|season|sitcom", ["series bible", "episode continuity"]),
}
def route(command):
    match = re.match(r"^jinx[\s,:]+(.+)$", command.strip(), re.I | re.S)
    if not match:
        return {"status": "NOT_ACTIVATED"}
    brief = match.group(1).strip()
    matches = [key for key, (pattern, _) in DIVISIONS.items()
               if re.search(r"\b(?:" + pattern + r")\b", brief, re.I)]
    if len(matches) != 1:
        return {"status": "NEEDS_DIRECTION", "candidates": matches}
    division = matches[0]
    return {"status": "BLOCKED_PENDING_EXECUTOR", "division": division,
            "brief": brief, "rules": dict(RULES),
            "division_rules": DIVISIONS[division][1],
            "department_rules": "PENDING_VERIFIED_REGISTRY",
            "execution_authorized": False}

def submit(command, database):
    result = route(command)
    if result["status"] != "BLOCKED_PENDING_EXECUTOR":
        return result
    result["job_id"] = str(uuid.uuid4())
    database = Path(database)
    database.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        conn.execute("INSERT INTO jobs VALUES (?, ?)", (result["job_id"], json.dumps(result)))
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command")
    parser.add_argument("--db", default=str(Path.home() / "CrUsH-3D/state/director.sqlite3"))
    args = parser.parse_args()
    print(json.dumps(submit(args.command, args.db), indent=2))

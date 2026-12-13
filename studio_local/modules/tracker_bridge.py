"""Bridge connecting studio_local and Studio Command Center to the JiN-Xd 200-case tracker."""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

STUDIO_BASE = Path.home() / "Desktop" / "studio_local"
LIBRARY_ROOT = Path.home() / "Desktop" / "JiN-Xd_Production_Library"
TRACKERS_DIR = LIBRARY_ROOT / "00_Trackers_And_Blueprints"
BLUEPRINTS_DIR = TRACKERS_DIR / "Blueprint"
WEBAPP_DIR = LIBRARY_ROOT / "07_Neon_Case_Tracker_WebApp"
DATA_JS_PATH = WEBAPP_DIR / "data.js"
BUILD_TRACKER_SCRIPT = WEBAPP_DIR / "build_tracker_data.py"
SCRIPTS_WORKFLOW_DIR = LIBRARY_ROOT / "04_Scripts_Assemblers_And_Workflows"
TREND_ENGINE_SCRIPT = SCRIPTS_WORKFLOW_DIR / "trend_keyword_engine.py"
BUZZ_PICKER_SCRIPT = SCRIPTS_WORKFLOW_DIR / "daily_buzz_and_lawandcrime.py"
UPLOADED_JSON = LIBRARY_ROOT / "05_Renders_Captions_And_Upload_Ready" / "youtube_uploaded.json"
HOST_BIBLE_PATH = LIBRARY_ROOT / "crush_production_toolkit" / "HOST_VOICE_BIBLE.json"
DAILY_BRIEF_PATH = TRACKERS_DIR / "daily_production_brief.json"
TRENDS_JSON_PATH = TRACKERS_DIR / "daily_trending_keywords.json"
COMMAND_DB_PATH = STUDIO_BASE / "audit" / "local_command.db"
SNAPSHOT_PATH = STUDIO_BASE / "audit" / "tracker_snapshot.json"


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def normalize_ep_id(raw: str | None) -> str | None:
    """Normalize episode references like 'ep 1', 'EP01', or 'EP-101' to 'EP-XX'."""
    if not raw:
        return None
    m = re.search(r"\b(?:ep(?:isode)?[\s_-]*)?(\d{1,3})\b", raw.strip(), re.I)
    if not m:
        return None
    num = int(m.group(1))
    if num <= 0 or num > 999:
        return None
    return f"EP-{num:02d}" if num < 100 else f"EP-{num}"


def _load_data_js_payload() -> dict[str, Any]:
    if DATA_JS_PATH.is_file():
        try:
            text = DATA_JS_PATH.read_text(encoding="utf-8")
            if "=" in text:
                json_part = text.split("=", 1)[1].strip().rstrip(";")
                return json.loads(json_part)
        except Exception:
            pass
    return _fallback_csv_payload()


def _fallback_csv_payload() -> dict[str, Any]:
    uploaded = _read_json(UPLOADED_JSON, {})
    cases: list[dict[str, Any]] = []
    csv_files = [TRACKERS_DIR / "master_100_episodes.csv"]
    csv_files.extend(sorted(TRACKERS_DIR.glob("master_*episodes*.csv")))
    seen: set[str] = set()
    for csv_path in csv_files:
        if not csv_path.is_file():
            continue
        with csv_path.open("r", newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                ep = (row.get("Episode_ID") or "").strip().upper()
                if not ep or ep in seen:
                    continue
                seen.add(ep)
                yt_id = (uploaded.get(ep) or {}).get("video_id", "") if isinstance(uploaded, dict) else ""
                urls = []
                for val in row.values():
                    if not val:
                        continue
                    for u in re.findall(r"https?://[^\s\"'<>)]+", val):
                        u_clean = u.rstrip(".,;:")
                        if u_clean not in urls:
                            urls.append(u_clean)
                cases.append(
                    {
                        "id": ep,
                        "volume": (row.get("Volume") or "").strip(),
                        "title": (row.get("Case_Name_And_Title") or "").strip(),
                        "jurisdiction": (row.get("Jurisdiction_And_Docket") or "").strip(),
                        "claim": (row.get("Official_Narrative_Claim") or "").strip(),
                        "contradiction": (row.get("Video_Or_Forensic_Contradiction") or "").strip(),
                        "outcome": (row.get("Verified_Legal_Outcome") or "").strip(),
                        "advisory": (row.get("Viewer_Advisories") or "").strip(),
                        "categories": [],
                        "status": "Posted" if yt_id else "Queued",
                        "youtube_id": yt_id,
                        "source_videos": urls[:6],
                    }
                )
    return {"generated_utc": "", "cases": cases, "trends": {}, "live_leads": []}


def _index_episode_folders() -> dict[str, str]:
    folders: dict[str, str] = {}
    for root_name in ("01_Episodes_Master_EP01-EP100", "01_Episodes_Master_EP101-EP200"):
        root = LIBRARY_ROOT / root_name
        if not root.is_dir():
            continue
        for entry in root.iterdir():
            if not entry.is_dir():
                continue
            m = re.match(r"^(EP-\d+)", entry.name, re.I)
            if m:
                ep = normalize_ep_id(m.group(1))
                if ep:
                    folders[ep] = str(entry)
    return folders


def _load_recent_runs(limit: int = 12) -> list[dict[str, str]]:
    if not COMMAND_DB_PATH.is_file():
        return []
    try:
        conn = sqlite3.connect(COMMAND_DB_PATH)
        rows = conn.execute(
            "SELECT ts, ep, dept, status, note FROM log ORDER BY rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
        conn.close()
        return [
            {
                "ts": str(r[0] or ""),
                "ep": str(r[1] or ""),
                "dept": str(r[2] or ""),
                "status": str(r[3] or ""),
                "note": str(r[4] or "")[:240],
            }
            for r in rows
        ]
    except Exception:
        return []


def load_bible() -> dict[str, Any]:
    """Load the locked Show Bible summary for The Other Side."""
    raw = _read_json(HOST_BIBLE_PATH, {})
    hosts_raw = raw.get("hosts", {}) if isinstance(raw, dict) else {}
    hosts = []
    for key in ("karma", "justice", "anon"):
        h = hosts_raw.get(key, {})
        if h:
            hosts.append(
                {
                    "name": h.get("spelling", key.title()),
                    "role": h.get("role", ""),
                    "perspective": h.get("perspective", ""),
                }
            )
    guardrails = raw.get("editorial_and_privacy_guardrails", {}) if isinstance(raw, dict) else {}
    broadcast = raw.get("broadcast_standard", {}) if isinstance(raw, dict) else {}
    return {
        "show_title": raw.get("show_title", "The Other Side"),
        "studio": raw.get("studio", "JiN-Xd Productions"),
        "version": raw.get("version", ""),
        "closing_signoff": broadcast.get("closing_signoff", "Every story has another side."),
        "hosts": hosts,
        "guardrails": [f"{k}: {v}" for k, v in guardrails.items()],
    }


def _load_release_status() -> dict[str, Any]:
    """Query non-interactive YouTube OAuth and social autopost readiness."""
    py = "/opt/homebrew/bin/python3"
    script = STUDIO_BASE / "modules" / "release_bridge.py"
    if not script.is_file():
        return {
            "youtube_auth_ok": False,
            "youtube_auth_message": "Release bridge unavailable",
            "social_scheduler_configured": False,
        }
    try:
        res = subprocess.run([py, str(script), "--status"], capture_output=True, text=True, timeout=10)
        if res.returncode == 0 and res.stdout.strip():
            return json.loads(res.stdout)
    except Exception:
        pass
    return {
        "youtube_auth_ok": False,
        "youtube_auth_message": "Unable to verify YouTube OAuth",
        "social_scheduler_configured": False,
    }


def build_snapshot() -> dict[str, Any]:
    """Assemble the unified JiN-Xd tracker, trend, Show Bible, and run-log snapshot."""
    payload = _load_data_js_payload()
    uploaded = _read_json(UPLOADED_JSON, {})
    daily_brief = _read_json(DAILY_BRIEF_PATH, {})
    trends_file = _read_json(TRENDS_JSON_PATH, {})
    ep_folders = _index_episode_folders()

    raw_cases = payload.get("cases", [])
    enriched_cases: list[dict[str, Any]] = []
    posted = ready = queued = 0
    for c in raw_cases:
        ep = str(c.get("id", "")).upper()
        status = str(c.get("status", "Queued"))
        if status == "Posted":
            posted += 1
        elif status == "Ready":
            ready += 1
        else:
            queued += 1

        bp_file = BLUEPRINTS_DIR / f"{ep}_Editorial_Blueprint.md"
        if not bp_file.is_file() and re.match(r"^EP-(\d)$", ep):
            num = int(ep.split("-")[1])
            bp_file = BLUEPRINTS_DIR / f"EP-{num:02d}_Editorial_Blueprint.md"

        up_meta = uploaded.get(ep, {}) if isinstance(uploaded, dict) else {}
        enriched_cases.append(
            {
                "id": ep,
                "volume": str(c.get("volume", "")),
                "title": str(c.get("title", "")),
                "jurisdiction": str(c.get("jurisdiction", "")),
                "claim": str(c.get("claim", "")),
                "contradiction": str(c.get("contradiction", "")),
                "outcome": str(c.get("outcome", "")),
                "advisory": str(c.get("advisory", "")),
                "categories": list(c.get("categories") or []),
                "status": status,
                "youtube_id": str(c.get("youtube_id", "")),
                "youtube_url": str(up_meta.get("url", "")) if isinstance(up_meta, dict) else "",
                "source_videos": list(c.get("source_videos") or []),
                "blueprint_path": str(bp_file) if bp_file.is_file() else "",
                "folder_path": ep_folders.get(ep, ""),
            }
        )

    trends_src = payload.get("trends") or trends_file or {}
    active_kws = [
        {
            "keyword": str(k.get("keyword", "")),
            "score": int(k.get("score", 0) or 0),
            "trend": str(k.get("trend", "")),
        }
        for k in (trends_src.get("active_keywords") or [])[:12]
        if isinstance(k, dict) and k.get("keyword")
    ]

    top_buzz = daily_brief.get("top_buzzword_episode") if isinstance(daily_brief, dict) else None
    shorts_leads = daily_brief.get("law_and_crime_short_candidates", []) if isinstance(daily_brief, dict) else []

    return {
        "generated_utc": str(payload.get("generated_utc", "")),
        "trends_updated_local": str(trends_src.get("updated_local", "") or daily_brief.get("generated_local", "")).strip(),
        "webapp_index_path": str(WEBAPP_DIR / "index.html") if (WEBAPP_DIR / "index.html").is_file() else "",
        "summary": {
            "total": len(enriched_cases),
            "posted": posted,
            "ready": ready,
            "queued": queued,
        },
        "top_buzzword": top_buzz or {},
        "active_keywords": active_kws,
        "live_leads": list(payload.get("live_leads") or [])[:8],
        "shorts_leads": shorts_leads[:5],
        "bible": load_bible(),
        "recent_runs": _load_recent_runs(),
        "cases": enriched_cases,
    }


def export_snapshot() -> dict[str, Any]:
    """Write the tracker snapshot JSON for SwiftUI and return the snapshot dict."""
    snap = build_snapshot()
    snap["release_status"] = _load_release_status()
    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_PATH.write_text(json.dumps(snap, indent=2), encoding="utf-8")
    return snap


def refresh_tracker(with_trends: bool = False) -> dict[str, Any]:
    """Optionally refresh RSS trends and buzzword picker, rebuild data.js, and export snapshot."""
    py = sys.executable or "/opt/homebrew/bin/python3"
    if with_trends:
        if TREND_ENGINE_SCRIPT.is_file():
            subprocess.run([py, str(TREND_ENGINE_SCRIPT)], check=False, timeout=45)
        if BUZZ_PICKER_SCRIPT.is_file():
            subprocess.run([py, str(BUZZ_PICKER_SCRIPT)], check=False, timeout=50)
    if BUILD_TRACKER_SCRIPT.is_file():
        subprocess.run([py, str(BUILD_TRACKER_SCRIPT)], check=False, timeout=30)
    return export_snapshot()


def get_case(ep_id: str) -> dict[str, Any] | None:
    """Look up a single episode from the tracker snapshot by EP-XX ID."""
    norm = normalize_ep_id(ep_id)
    if not norm:
        return None
    snap = build_snapshot()
    for c in snap["cases"]:
        if c["id"] == norm:
            return c
    return None


def find_cases(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Find matching cases by EP ID, title, jurisdiction, claim, or category."""
    snap = build_snapshot()
    q = (query or "").strip()
    if not q:
        return snap["cases"][:limit]

    ep = normalize_ep_id(q)
    if ep:
        for c in snap["cases"]:
            if c["id"] == ep:
                return [c]

    tokens = [t for t in re.findall(r"[a-z0-9]{3,}", q.lower()) if t not in {"episode", "case", "tracker", "jinx", "jinxd", "the", "and", "about", "what", "tell"}]
    scored: list[tuple[int, dict[str, Any]]] = []
    for c in snap["cases"]:
        blob = " ".join(
            [
                c["id"],
                c["title"],
                c["jurisdiction"],
                c["claim"],
                c["contradiction"],
                " ".join(c["categories"]),
            ]
        ).lower()
        hits = sum(1 for tok in tokens if tok in blob)
        if hits > 0:
            scored.append((hits, c))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [c for _, c in scored[:limit]]


def detect_episode_in_text(text: str) -> str | None:
    """Detect an explicit episode reference or buzzword pick request in conversation text."""
    if not text:
        return None
    for m in re.finditer(r"\b(?:ep(?:isode)?[\s_-]*#?(\d{1,3}))\b", text, re.I):
        norm = f"EP-{int(m.group(1)):02d}" if int(m.group(1)) < 100 else f"EP-{int(m.group(1))}"
        if get_case(norm):
            return norm
    if any(k in text.lower() for k in ("top buzzword", "buzzword case", "buzzword pick")):
        snap = build_snapshot()
        ep = (snap.get("top_buzzword") or {}).get("ep_id")
        if ep:
            return str(ep)
    return None


def build_case_brief(ep_id: str, extra_notes: str = "") -> str:
    """Assemble a rich production brief grounded in the tracker record and Show Bible."""
    case = get_case(ep_id)
    if not case:
        return extra_notes.strip() or f"Production brief for {ep_id}"

    snap = build_snapshot()
    bible = snap["bible"]
    hosts_desc = "; ".join(f"{h['name']} ({h['role']})" for h in bible.get("hosts", []))
    kws = [k["keyword"] for k in snap.get("active_keywords", [])[:6]]

    parts = [
        f"TRACKER CASE {case['id']} ({case['volume']} | Status: {case['status']}): {case['title']}",
        f"Jurisdiction: {case['jurisdiction']}",
        f"Official Narrative Claim: {case['claim']}",
        f"Video/Forensic Contradiction: {case['contradiction']}",
        f"Verified Legal Outcome: {case['outcome']}",
        f"Advisories: {case['advisory']}",
        f"Show Format: {bible.get('show_title', 'The Other Side')} by {bible.get('studio', 'JiN-Xd Productions')} — Roundtable hosts: {hosts_desc}. Sign-off: '{bible.get('closing_signoff', 'Every story has another side.')}'",
        "Guardrails: Present documented counter-context fairly, preserve presumption of innocence, cite only verified dockets/records, protect minor/PII privacy.",
    ]
    if kws:
        parts.append(f"Active Buzzwords: {', '.join(kws)}")
    if case.get("source_videos"):
        parts.append(f"Source Links: {' | '.join(case['source_videos'][:3])}")

    bp_path = case.get("blueprint_path")
    if bp_path and Path(bp_path).is_file():
        bp_excerpt = Path(bp_path).read_text(encoding="utf-8", errors="ignore")[:1200].strip()
        if bp_excerpt:
            parts.append(f"Editorial Blueprint Excerpt:\n{bp_excerpt}")

    if extra_notes.strip():
        parts.append(f"Creator Notes: {extra_notes.strip()}")
    return "\n".join(parts)


def format_director_context(user_text: str = "") -> str:
    """Return a concise tracker + Show Bible context block for AI Director replies."""
    snap = build_snapshot()
    s = snap["summary"]
    bible = snap["bible"]
    hosts_str = ", ".join(h["name"] for h in bible.get("hosts", []))
    top = snap.get("top_buzzword") or {}
    top_str = f"{top.get('ep_id', 'None')} ({top.get('title', '')})" if top else "None"
    kws_str = ", ".join(f"{k['keyword']}({k['score']})" for k in snap.get("active_keywords", [])[:6])
    next_queued = [f"{c['id']}: {c['title']}" for c in snap["cases"] if c["status"] == "Queued"][:4]

    lines = [
        f"JiN-Xd Tracker: {s['total']} total cases ({s['posted']} Posted, {s['ready']} Ready, {s['queued']} Queued).",
        f"Show Bible: '{bible.get('show_title', 'The Other Side')}' | Hosts: {hosts_str} | Sign-off: '{bible.get('closing_signoff', '')}'",
        f"Top Buzzword Pick: {top_str} | Rising Keywords: {kws_str}",
        f"Next Queued Episodes: {' ; '.join(next_queued)}",
    ]

    matches = find_cases(user_text, limit=2) if user_text.strip() else []
    for c in matches:
        lines.append(
            f"Matched Case {c['id']} [{c['status']}]: {c['title']} | {c['jurisdiction']} | "
            f"Contradiction: {c['contradiction'][:180]} | Outcome: {c['outcome'][:140]}"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="JiN-Xd Tracker Bridge CLI")
    parser.add_argument("--export", action="store_true", help="Export tracker_snapshot.json")
    parser.add_argument("--refresh", action="store_true", help="Rebuild data.js and export snapshot")
    parser.add_argument("--refresh-trends", action="store_true", help="Refresh live trends, rebuild data.js, and export snapshot")
    args = parser.parse_args()

    if args.refresh_trends:
        snap = refresh_tracker(with_trends=True)
    elif args.refresh:
        snap = refresh_tracker(with_trends=False)
    else:
        snap = export_snapshot()

    print(
        f"[TRACKER BRIDGE OK] total={snap['summary']['total']} "
        f"posted={snap['summary']['posted']} ready={snap['summary']['ready']} "
        f"queued={snap['summary']['queued']} top_buzz={snap['top_buzzword'].get('ep_id', 'N/A')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Evidence-led expansion requests; never fabricate footage or count planned media."""
import math

MIN_EPISODE = 1800
MIN_RAW = 600

def raw_seconds(media):
    unique = {}
    for row in media:
        if row.get("generated") or row.get("illustration_only"):
            continue
        key = row.get("sha256")
        if not key:
            continue
        try:
            seconds = float(row.get("render_duration", row["duration"]))
        except (ValueError, TypeError, KeyError):
            continue
        if math.isfinite(seconds) and seconds > 0:
            unique[key] = max(unique.get(key, 0), seconds)
    return sum(unique.values())

def expansion(media, measured_seconds=None):
    raw = raw_seconds(media)
    measured = None if measured_seconds is None else float(measured_seconds)
    if measured is not None and (not math.isfinite(measured) or measured < 0):
        raise ValueError("Invalid measured runtime")
    reasons = []
    if raw < MIN_RAW:
        reasons.append("raw_footage_under_10_minutes")
    if measured is not None and measured < MIN_EPISODE:
        reasons.append("episode_under_30_minutes")
    return {"required": bool(reasons), "reasons": reasons,
            "raw_candidate_seconds": raw, "minimum_raw_seconds": MIN_RAW,
            "measured_episode_seconds": measured, "minimum_episode_seconds": MIN_EPISODE,
            "runtime_gap_seconds": None if measured is None else max(0, MIN_EPISODE-measured),
            "work_orders": [
                {"department": "research", "task": "Acquire distinct case-matched primary footage and records"},
                {"department": "roundtable", "task": "Source-linked Karma, Anon and Justice discussion, subject to episode cast restrictions"},
                {"department": "crush3d", "task": "Short approved-host animation and labeled explanatory graphics; no invented evidence"},
                {"department": "editorial", "task": "New supported human-impact, legal context and competing accounts; no repeated facts or filler"}
            ] if reasons else [], "publication_approved": False}

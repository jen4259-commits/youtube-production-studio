"""Newsroom event intake and conservative public-case projection.

This is an internal queue, not a live-feed connector or automatic publisher.
"""
from __future__ import annotations
from datetime import datetime, timezone
from urllib.parse import urlsplit

EVENT_TYPES = {"breaking", "broadcast_started", "bodycam_release", "cold_case_update",
               "missing_person_alert", "resolved_alert", "correction", "retraction",
               "rights_change", "sensitive_world_event"}
HOLD_EVENTS = {"resolved_alert", "correction", "retraction", "rights_change", "sensitive_world_event"}
URGENT_EVENTS = HOLD_EVENTS | {"breaking", "missing_person_alert", "broadcast_started"}

def ingest_event(state, event):
    """Route a normalized feed event to review; repeat IDs are idempotent."""
    required = ("event_id", "kind", "source_url", "case_id")
    if any(not isinstance(event.get(k), str) or not event[k].strip() for k in required):
        raise ValueError("Event requires stable ID, kind, source URL and case ID.")
    kind = event["kind"]
    if kind not in EVENT_TYPES:
        raise ValueError("Unknown newsroom event type.")
    parsed = urlsplit(event["source_url"])
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Source must be an HTTPS public reference.")
    events = state.setdefault("events", {})
    if event["event_id"] in events:
        return events[event["event_id"]]
    cases = state.setdefault("cases", {})
    case_id = event["case_id"]
    case = cases.setdefault(case_id, {"case_id": case_id, "hold": False, "publication_items": []})
    record = {
        "event_id": event["event_id"], "kind": kind, "case_id": case_id,
        "source_url": event["source_url"],
        "received_at": datetime.now(timezone.utc).isoformat(),
        "priority": "interrupt" if kind in URGENT_EVENTS else "routine",
        "review_status": "unverified",
        "actions": ["verify_source_and_status", "review_editorial_context"],
    }
    if kind == "broadcast_started":
        record["actions"].append("verify_live_status_and_embedding_permission")
    if kind == "missing_person_alert":
        record["actions"].append("verify_current_official_poster_and_reporting_channel")
    if kind in HOLD_EVENTS:
        case["hold"] = True
        case["hold_reason"] = kind
        record["actions"].extend(["suspend_scheduled_publication", "review_public_case_visibility",
                                  "review_related_shorts_episodes_and_podcast"])
        # Record required actions, never claim a remote takedown happened.
        for item in case.get("publication_items", []):
            if item.get("status") in {"scheduled", "published"}:
                item["review_required"] = True
                item["requested_action"] = "hold_or_correct"
    events[event["event_id"]] = record
    return record

def public_case(case):
    """Expose only individually reviewed, explicitly public fields; default deny."""
    if case.get("hold") or case.get("public_review") != "approved":
        return None
    allowed = ("case_id", "public_title", "public_summary", "public_status",
               "public_updated_at", "official_reporting_url")
    result = {k: case[k] for k in allowed if k in case}
    result["sources"] = [
        {k: s[k] for k in ("title", "url", "publisher") if k in s}
        for s in case.get("sources", []) if s.get("public_review") == "approved"
    ]
    return result

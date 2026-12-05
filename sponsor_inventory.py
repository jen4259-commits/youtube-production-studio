"""Reviewed direct-sponsor inventory for neutral Terminal pages.

No ad network, tracking, billing or remote actions. Default deny.
"""
from datetime import datetime
from urllib.parse import urlsplit

PLACEMENTS = {"home", "archive_index", "mini_studio_home", "sponsor_directory"}
SUPPRESS = ("breaking", "missing_person", "sensitive", "dismissed_session")

def https_url(value):
    if not isinstance(value, str):
        return False
    try:
        p = urlsplit(value)
        return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password
    except ValueError:
        return False

def business_links(config):
    labels = {"advertise_url": "Advertise with JiN-Xd", "sponsor_url": "Become a Sponsor",
              "support_url": "Support Our Work", "directory_url": "Sponsor Directory"}
    if not config.get("enabled"):
        return []
    return [{"label": label, "url": config[key]} for key, label in labels.items()
            if https_url(config.get(key))]

def eligible_ads(config, context, campaigns, now):
    if not config.get("enabled") or context.get("view") not in PLACEMENTS:
        return []
    if any(context.get(flag) for flag in SUPPRESS):
        return []
    if now.tzinfo is None:
        raise ValueError("Campaign clock requires a timezone")
    results = []
    for c in campaigns:
        if (c.get("review_status") != "approved" or c.get("contract_status") != "active"
            or c.get("payment_status") != "confirmed" or not c.get("campaign_id")
            or context["view"] not in c.get("placements", [])
            or not https_url(c.get("destination_url")) or not c.get("sponsor_name")):
            continue
        try:
            start, end = (datetime.fromisoformat(c[key]) for key in ("starts_at", "ends_at"))
            if not start <= now < end:
                continue
        except (KeyError, TypeError, ValueError):
            continue
        results.append({"campaign_id": c["campaign_id"], "label": "Sponsored",
                        "sponsor_name": str(c["sponsor_name"])[:100],
                        "headline": str(c.get("headline", ""))[:140],
                        "destination_url": c["destination_url"]})
    return results

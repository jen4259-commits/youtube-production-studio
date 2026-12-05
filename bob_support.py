"""Optional, nonblocking Bob from Accounting support prompts.

Pure presentation policy; no payments, tracking, advertising requests or network I/O.
"""
from urllib.parse import urlsplit

MESSAGES = (
    "Apparently, Karma thinks servers run on \"justice\" and good intentions. I've checked. They don't.",
    "The evidence is free. Unfortunately, the storage bill isn't.",
    "I asked the budget to plead the Fifth. It declined.",
    "Just checking in. No subscription required, no interrogation scheduled.",
)
SAFE_VIEWS = {"home", "archive_index", "mini_studio_home", "support"}
MIN_INTERVAL_SECONDS = 1800

def support_prompt(config, context, now_seconds):
    """Return a dismissible support card only on appropriate, non-sensitive pages."""
    if not config.get("enabled") or context.get("view") not in SAFE_VIEWS:
        return None
    if any(context.get(k) for k in ("breaking", "missing_person", "sensitive", "dismissed_session")):
        return None
    last = context.get("last_shown_seconds")
    if last is not None and now_seconds - last < MIN_INTERVAL_SECONDS:
        return None
    url = str(config.get("support_url", "")).strip()
    parsed = urlsplit(url)
    if not (parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password):
        return None
    index = int(context.get("rotation_index", 0)) % len(MESSAGES)
    return {
        "title": "Bob from Accounting",
        "message": MESSAGES[index],
        "label": "Support JiN-Xd",
        "url": url,
        "disclosure": "Optional support for production and operating costs. Access remains free.",
        "dismissible": True,
        "sponsored": False,
    }

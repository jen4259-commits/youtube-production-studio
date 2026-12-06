"""CRUSH-d presentation identity; legacy storage and service IDs stay stable."""
from __future__ import annotations

ENGINE_NAME = "CRUSH-d"
STUDIO_NAME = "CRUSH-d Studio"
COMPANY_NAME = "JiN-Xd Productions"
TAGLINE = "Crushed, but never destroyed."
SECONDARY_TAGLINE = "Born under pressure. Built to create."
PALETTE = {
    "black": "#101017",
    "platinum": "#E8E3F4",
    "purple": "#BCA0E8",
    "blue": "#89BFFF",
    "frosted_glass": "#D5D9E8",
}

def identity():
    return {
        "engine": ENGINE_NAME,
        "studio": STUDIO_NAME,
        "company": COMPANY_NAME,
        "pronunciation": "Crushed",
        "tagline": TAGLINE,
        "secondary_tagline": SECONDARY_TAGLINE,
        "palette": dict(PALETTE),
        "motifs": ["crushed diamonds", "subtle butterflies", "frosted glass"],
        "legacy_compatibility": {
            "cli": "diamond_cli.py",
            "service_id": "com.jinxd.studio.diamond.daily",
            "existing_storage_paths_unchanged": True,
        },
    }

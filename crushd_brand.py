"""CrUsH-3d presentation identity; legacy storage and service IDs stay stable."""
from __future__ import annotations

ENGINE_NAME = "CrUsH-3d"
STUDIO_NAME = "CrUsH-3d Studio"
COMPANY_NAME = "JiN-Xd Productions"
TAGLINE = "Born under pressure. Built without limits."
SECONDARY_TAGLINE = "Crushed, but never destroyed."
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
        "motifs": ["faceted purple diamond", "scattered diamond fragments", "frosted glass"],
        "wordmark": {"main": "CrUsH", "suffix": "-3d", "main_finish": "metallic platinum", "suffix_color": PALETTE["purple"]},
        "descriptor": "AUTONOMOUS CREATIVE ENGINE",
        "personal_accent": "optional subtle butterfly, outside primary logo",
        "legacy_compatibility": {
            "cli": "diamond_cli.py",
            "service_id": "com.jinxd.studio.diamond.daily",
            "existing_storage_paths_unchanged": True,
        },
    }

#!/opt/homebrew/bin/python3
"""
03_wardrobe_hmu_continuity.py — Daily Wardrobe, Hair, Makeup & Prop Continuity Tracker ($0.00 Local)
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

_spec = importlib.util.spec_from_file_location(
    "zero_cost_enforcer",
    Path(__file__).resolve().parent / "01_zero_cost_enforcer.py",
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
CANONICAL_PRODUCTION_HOSTS = _mod.CANONICAL_PRODUCTION_HOSTS
CloudStorageRouter = _mod.CloudStorageRouter


class WardrobeHMUTracker:
    """Tracks per-character wardrobe, hair, makeup, and props across scenes."""

    DEFAULT_PROFILES: Dict[str, Dict[str, str]] = {
        "KARMA": {
            "wardrobe": "Charcoal tailored blazer over matte black turtleneck",
            "hair": "Sleek shoulder-length dark wave, center-left part",
            "makeup": "Broadcast matte neutral, subtle smoked liner",
            "props": "Silver forensic stylus, leather case dossier",
        },
        "JUSTICE": {
            "wardrobe": "Navy structured courtroom jacket, crisp white collar",
            "hair": "Clean cropped executive fade",
            "makeup": "Anti-glare HD studio matte finish",
            "props": "Annotated court docket folder",
        },
        "ANON": {
            "wardrobe": "Dark slate hoodie under utility overshirt, matte visor",
            "hair": "Concealed under structured hood",
            "makeup": "Minimal matte anti-reflection finish",
            "props": "Encrypted tablet terminal",
        },
    }

    def __init__(self, router: CloudStorageRouter) -> None:
        self.hmu_dir = router.subdir("04_WARDROBE_HMU")

    def generate_continuity_sheet(
        self, episode_slug: str, parsed_script: Dict[str, Any]
    ) -> Dict[str, Any]:
        sheet: Dict[str, Any] = {
            "episode_slug": episode_slug,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "cost_usd": 0.0,
            "scenes": [],
        }
        for sc in parsed_script.get("scenes", []):
            active_chars = sorted(
                {d["character"] for d in sc.get("dialogue", [])}
            ) or sorted(list(CANONICAL_PRODUCTION_HOSTS))

            cast_looks = {
                char: self.DEFAULT_PROFILES.get(char, self.DEFAULT_PROFILES["KARMA"])
                for char in active_chars
            }
            sheet["scenes"].append(
                {
                    "scene_number": sc.get("scene_number", 1),
                    "heading": sc.get("heading", "INT. STUDIO STAGE - NIGHT"),
                    "continuity_locked": True,
                    "cast_looks": cast_looks,
                }
            )

        out_path = self.hmu_dir / f"{episode_slug}_wardrobe_hmu_continuity.json"
        out_path.write_text(json.dumps(sheet, indent=2), encoding="utf-8")
        return {"continuity_path": str(out_path), "sheet": sheet}


if __name__ == "__main__":
    router = CloudStorageRouter()
    tracker = WardrobeHMUTracker(router)

    sample_parsed = {
        "scenes": [
            {
                "scene_number": 1,
                "heading": "INT. INVESTIGATIVE COMMAND STAGE - NIGHT",
                "dialogue": [
                    {"character": "KARMA"},
                    {"character": "JUSTICE"},
                    {"character": "ANON"},
                ],
            }
        ]
    }
    ep_slug = sys.argv[1] if len(sys.argv) > 1 else "jin_xd_s01e01"
    result = tracker.generate_continuity_sheet(ep_slug, sample_parsed)
    print(json.dumps(result, indent=2))

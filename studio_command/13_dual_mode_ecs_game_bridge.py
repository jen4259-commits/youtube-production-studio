#!/opt/homebrew/bin/python3
"""
13_dual_mode_ecs_game_bridge.py — Dual-Mode Open-World Game Packager vs. Soundstage Bridge ($0.00)
"""
from __future__ import annotations

import importlib.util
import json
import sys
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
safe_slug = _mod.safe_slug


class DualModeGameCinemaBridge:
    """Exports standalone playable game builds (Mode 1) or 3D soundstage manifests (Mode 2)."""

    def __init__(self, router: CloudStorageRouter) -> None:
        self.world_dir = router.subdir("03_3D_ASSETS_USD")

    def export_standalone_game(self, game_title: str, grid_size: int = 5) -> Dict[str, Any]:
        slug = safe_slug(game_title)
        build_dir = self.world_dir / f"{slug}_standalone_game"
        build_dir.mkdir(parents=True, exist_ok=True)

        entities = [
            {"id": "player_01", "role": "PLAYER", "pos": [0.0, 2.0, 6.0], "size": [1.0, 1.8, 1.0]},
        ]
        for idx, host in enumerate(sorted(CANONICAL_PRODUCTION_HOSTS)):
            entities.append({
                "id": host.lower(),
                "role": "NPC_GOAP",
                "pos": [(idx - 1) * 3.0, 2.0, -2.0],
                "size": [1.0, 1.8, 1.0],
            })

        level_json = build_dir / "world_ecs.json"
        level_json.write_text(
            json.dumps({"engine": "JiNXd_ECS_1.0", "mode": "GAME_ONLY", "grid_size": grid_size, "entities": entities}, indent=2),
            encoding="utf-8",
        )

        manifest_json = build_dir / "soundstage_manifest.json"
        manifest_json.write_text(
            json.dumps(
                {
                    "title": game_title,
                    "mode": "STANDALONE_GAME_AND_SOUNDSTAGE",
                    "world_ecs": str(level_json),
                    "entity_count": len(entities),
                    "royalty_usd": 0.0,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        return {
            "mode": "STANDALONE_GAME",
            "build_dir": str(build_dir),
            "world_ecs": str(level_json),
            "manifest": str(manifest_json),
            "royalty_usd": 0.0,
        }


if __name__ == "__main__":
    router = CloudStorageRouter()
    bridge = DualModeGameCinemaBridge(router)
    title = sys.argv[1] if len(sys.argv) > 1 else "Harbor Sector Open World"
    print(json.dumps(bridge.export_standalone_game(title), indent=2))

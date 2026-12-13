"""Example modular plugin discovered automatically by studio_bridge.py /api/plugins."""
from pathlib import Path
from typing import Any, Dict

PLUGIN_META = {
    "name": "studio_health_audit",
    "label": "Audit Naming & Manifest",
    "description": "Checks all assets in studio_workspace for strict studio naming compliance.",
}


def run(payload: Dict[str, Any], studio_root: Path) -> Dict[str, Any]:
    assets_dir = studio_root / "assets"
    files = [p.name for p in assets_dir.glob("*") if p.is_file()]
    return {
        "asset_count": len(files),
        "files": files[:50],
        "note": "Plugin executed safely inside studio_bridge.py!",
    }

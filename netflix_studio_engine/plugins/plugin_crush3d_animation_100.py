"""JiN-Xd Plugin: CrUsH-3D Top 100 Zero-Cost Assets, Blender 5.3 Add-ons, Cameras & Voice Rigs (Rules 501-600)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

ENGINE_DIR = Path(__file__).resolve().parent.parent
SPEC_PATH = ENGINE_DIR / "CRUSH3D_100_ASSETS_AND_PLUGINS_SPEC.json"

CORE_CAMERA_ANGLES = [
    "wide",
    "medium",
    "close",
    "over_shoulder",
    "low_angle",
    "high_angle",
    "dolly_in",
    "orbit",
]

CORE_SETS = [
    "studio",
    "courtroom",
    "interrogation",
    "dispatch",
    "cozy",
    "garden",
    "space",
]

CORE_ACTIONS = [
    "talk",
    "wave",
    "dance",
    "excited",
    "point",
    "think",
    "listen",
    "turn_camera",
]


def load_assets_spec() -> Dict[str, Any]:
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


def status_summary() -> Dict[str, Any]:
    spec = load_assets_spec()
    items = spec.get("items", [])
    counts = Counter(i.get("status", "UNKNOWN") for i in items)
    return {
        "spec_name": spec.get("spec_name"),
        "rule_range": spec.get("rule_range"),
        "total_assets_and_plugins": len(items),
        "status_counts": dict(counts),
        "camera_angles": CORE_CAMERA_ANGLES,
        "sets": CORE_SETS,
        "actions": CORE_ACTIONS,
        "target_blender": spec.get("target_blender", "5.3.1"),
        "paid_cloud_spend_usd": 0.0,
    }


def detect_blender_binary() -> str:
    env_path = "/opt/homebrew/bin:/usr/local/bin:/Applications/Blender.app/Contents/MacOS:" + os.environ.get("PATH", "")
    return (
        shutil.which("blender", path=env_path)
        or ("/Applications/Blender.app/Contents/MacOS/Blender" if Path("/Applications/Blender.app/Contents/MacOS/Blender").is_file() else "")
    )


def generate_blender_enable_script(target_dir: str | Path) -> Path:
    """Write a clean headless Blender 5.x add-on initializer + shader/camera tester into target_dir."""
    out_dir = Path(target_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    script = out_dir / "setup_blender_53_addons.py"
    builtins = [
        item["module"]
        for item in load_assets_spec().get("items", [])
        if item.get("status") == "BLENDER_53_BUILTIN" and not item["module"].startswith("crush3d.")
    ]
    code = f'''"""Enable JiN-Xd / CrUsH-3D core Blender 5.3.1 built-in add-ons cleanly."""
import json
import addon_utils
import bpy

BUILTINS = {json.dumps(builtins, indent=2)}
results = {{"enabled": [], "missing_or_core": []}}
for mod in BUILTINS:
    try:
        addon_utils.enable(mod, default_set=True, persistent=True)
        results["enabled"].append(mod)
    except Exception as exc:
        results["missing_or_core"].append(f"{{mod}}: {{exc}}")

try:
    bpy.ops.wm.save_userpref()
except Exception:
    pass
print("CRUSH3D_BLENDER_ADDONS:", json.dumps(results))
'''
    script.write_text(code, encoding="utf-8")
    return script


def stage_crush3d_vault_pack(cloud_root: str | Path) -> Dict[str, Any]:
    """Write the 100-item catalog, camera/set registry, and Blender setup script into the 5 TB Cloud Vault."""
    vault_dir = Path(cloud_root) / "Tools_And_Enhancements" / "Blender_Plugins_And_Assets"
    vault_dir.mkdir(parents=True, exist_ok=True)
    spec = load_assets_spec()
    (vault_dir / "CRUSH3D_100_ASSETS_AND_PLUGINS_SPEC.json").write_text(
        json.dumps(spec, indent=2), encoding="utf-8"
    )
    script = generate_blender_enable_script(vault_dir)
    blender_bin = detect_blender_binary()
    enabled_probe = {"blender_found": bool(blender_bin), "blender_path": blender_bin}
    return {
        "status": "STAGED_IN_5TB",
        "vault_dir": str(vault_dir),
        "setup_script": str(script),
        "summary": status_summary(),
        "blender_probe": enabled_probe,
    }

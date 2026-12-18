"""Index existing assets without downloading or silently approving licenses."""
import json
from pathlib import Path
from flagship_checkpoints import sha256

FORMATS = {".usd", ".usda", ".usdc", ".usdz", ".glb", ".gltf", ".fbx", ".blend", ".mtlx", ".vdb", ".exr", ".uasset", ".wav"}

def catalog(root):
    root = Path(root).resolve()
    records = []
    # Filter names before sorting or probing filesystem metadata.
    candidates = (path for path in root.rglob("*") if path.suffix.lower() in FORMATS)
    for path in sorted(candidates):
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            continue
        sidecar = path.with_name(path.name + ".license.json")
        metadata = {}
        if sidecar.is_file() and not sidecar.is_symlink():
            try:
                metadata = json.loads(sidecar.read_text())
                if not isinstance(metadata, dict):
                    metadata = {}
            except (OSError, ValueError):
                pass
        records.append({"path": str(path.relative_to(root)), "format": path.suffix.lower(),
                        "bytes": path.stat().st_size, "sha256": sha256(path),
                        "license_claim": metadata.get("license"), "source": metadata.get("source"),
                        "rights_status": "REVIEW_REQUIRED", "identity_approved": False})
    return records

#!/opt/homebrew/bin/python3
"""
05_forensics_ocr_geo.py — Native macOS Vision OCR, Media Forensics & 3D Geo-Mapper ($0.00 Local)
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

_spec = importlib.util.spec_from_file_location(
    "zero_cost_enforcer",
    Path(__file__).resolve().parent / "01_zero_cost_enforcer.py",
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
CloudStorageRouter = _mod.CloudStorageRouter
run_cli = _mod.run_cli
safe_slug = _mod.safe_slug


class ForensicsOCRGeoEngine:
    """Runs offline macOS Vision OCR, media authenticity checks, and 3D scene coordinate mapping."""

    def __init__(self, router: CloudStorageRouter) -> None:
        self.vault_dir = router.subdir("01_SCRIPTS_AND_BIBLE")

    def ocr_evidence_image(self, image_path: Path) -> str:
        if not image_path.exists():
            return ""
        swift_code = (
            "import Cocoa\nimport Vision\n"
            f'let url = URL(fileURLWithPath: "{image_path}")\n'
            "guard let img = NSImage(contentsOf: url), "
            "let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(1) }\n"
            "let req = VNRecognizeTextRequest(); req.recognitionLevel = .accurate\n"
            "try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])\n"
            "for o in req.results ?? [] { if let t = o.topCandidates(1).first { print(t.string) } }"
        )
        res = run_cli(["swift", "-e", swift_code], check=False)
        return res.stdout.strip()

    def audit_media_integrity(self, media_path: Path) -> Dict[str, Any]:
        if not media_path.exists():
            return {"file": str(media_path), "error": "File not found"}
        probe = run_cli(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(media_path)],
            check=False,
        )
        fmt = json.loads(probe.stdout or "{}").get("format", {})
        tags = fmt.get("tags", {})
        encoder = tags.get("encoder", "Unknown")
        created = tags.get("creation_time", "Missing")
        warnings: List[str] = []

        if any(sig in encoder for sig in ("Lavf", "HandBrake", "Adobe")):
            warnings.append(f"Re-encoded signature detected ({encoder}); verify chain of custody.")
        if created == "Missing":
            warnings.append("Original creation_time metadata stripped or absent.")

        return {
            "file": media_path.name,
            "duration_sec": fmt.get("duration"),
            "creation_time": created,
            "encoder": encoder,
            "is_original_camera_file": len(warnings) == 0,
            "warnings": warnings,
        }

    def map_locations_to_3d_stage(self, episode_slug: str, locations: List[Dict[str, str]]) -> Dict[str, Any]:
        pins: List[Dict[str, Any]] = []
        for loc in locations:
            q = urllib.parse.quote(loc["address"])
            url = f"https://nominatim.openstreetmap.org/search?q={q}&format=json&limit=1"
            req = urllib.request.Request(url, headers={"User-Agent": "JiNXdForensicGeo/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    hits = json.loads(resp.read().decode("utf-8"))
                    if hits:
                        pins.append({
                            "label": loc["label"],
                            "address": loc["address"],
                            "lat": float(hits[0]["lat"]),
                            "lon": float(hits[0]["lon"]),
                        })
            except Exception:
                continue

        if pins:
            o_lat, o_lon = pins[0]["lat"], pins[0]["lon"]
            for p in pins:
                p["stage_x_meters"] = round((p["lon"] - o_lon) * 111320 * math.cos(math.radians(o_lat)), 2)
                p["stage_z_meters"] = round((p["lat"] - o_lat) * 110540, 2)

        geo_payload = {"episode_slug": episode_slug, "cost_usd": 0.0, "pins": pins}
        out_path = self.vault_dir / f"{episode_slug}_geo_map.json"
        out_path.write_text(json.dumps(geo_payload, indent=2), encoding="utf-8")
        return {"geo_map_path": str(out_path), "geo_data": geo_payload}


if __name__ == "__main__":
    router = CloudStorageRouter()
    engine = ForensicsOCRGeoEngine(router)
    slug = safe_slug(sys.argv[1]) if len(sys.argv) > 1 else "jin_xd_s01e01"
    sample_locs = [
        {"label": "Harbor Gate", "address": "Navy Pier, Chicago, IL"},
        {"label": "Precinct 18", "address": "1160 N Larrabee St, Chicago, IL"},
    ]
    print(json.dumps(engine.map_locations_to_3d_stage(slug, sample_locs), indent=2))

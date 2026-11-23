from dataclasses import dataclass, field
from pathlib import Path
import json
import math
import shutil
import os
from typing import List, Dict, Any


@dataclass
class Project:
    name: str
    base_dir: str
    assets: List[Dict[str, Any]] = field(default_factory=list)
    timeline: List[Dict[str, Any]] = field(default_factory=list)
    script: str = ""

    def __post_init__(self):
        self.root = Path(self.base_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "assets").mkdir(parents=True, exist_ok=True)

    def _copy_asset_to_project(self, source_path: str) -> str:
        src = Path(source_path)
        if not src.is_file():
            raise FileNotFoundError(f"File not found: {source_path}")

        dest_dir = self.root / "assets"
        candidate = dest_dir / src.name
        index = 1

        while candidate.exists():
            candidate = dest_dir / f"{src.stem}_{index}{src.suffix}"
            index += 1

        shutil.copy2(str(src), str(candidate))
        return str(candidate)

    def add_asset(self, asset_type: str, path: str, duration: float = None) -> Dict[str, Any]:
        stored_path = self._copy_asset_to_project(path)
        asset = {
            "id": f"{asset_type}_{len(self.assets) + 1}",
            "type": asset_type,
            "path": stored_path,
            "duration": duration,
        }
        self.assets.append(asset)
        return asset

    def add_timeline_item(self, asset_id: str, start: float, duration: float, role: str | None = None):
        asset = self.get_asset_by_id(asset_id)
        if asset is None:
            raise ValueError(f"Unknown asset: {asset_id}")
        try:
            start = float(start)
            duration = float(duration)
        except (TypeError, ValueError) as exc:
            raise ValueError("Timeline start and duration must be finite numbers.") from exc
        if not math.isfinite(start) or not math.isfinite(duration):
            raise ValueError("Timeline start and duration must be finite numbers.")
        if start < 0:
            raise ValueError("Timeline start must be zero or greater.")
        if duration <= 0:
            raise ValueError("Timeline duration must be greater than zero.")

        if role is None and asset["type"] == "audio":
            role = "narration"

        self.timeline.append({
            "asset_id": asset_id,
            "start": start,
            "duration": duration,
            "role": role or "video",
        })

    def remove_timeline_item(self, index: int):
        if 0 <= index < len(self.timeline):
            del self.timeline[index]

    def save(self, file_name: str = "project.json"):
        payload = {
            "project_name": self.name,
            "assets": self.assets,
            "timeline": self.timeline,
            "script": self.script,
        }
        destination = self.root / file_name
        temporary = destination.with_name(f".{destination.name}.tmp")
        try:
            with open(temporary, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, allow_nan=False)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

    @classmethod
    def load(cls, base_dir: str, file_name: str = "project.json"):
        path = Path(base_dir) / file_name
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("Project file must contain a JSON object.")
        assets = data.get("assets", [])
        timeline = data.get("timeline", [])
        if not isinstance(assets, list) or not isinstance(timeline, list):
            raise ValueError("Project assets and timeline must be lists.")

        return cls(
            name=data.get("project_name", "untitled_project"),
            base_dir=base_dir,
            assets=assets,
            timeline=timeline,
            script=data.get("script", ""),
        )

    def get_asset_by_id(self, asset_id: str):
        for asset in self.assets:
            if asset["id"] == asset_id:
                return asset
        return None

    def total_duration(self) -> float:
        if not self.timeline:
            return 0.0
        try:
            duration = max(
                float(item["start"]) + float(item["duration"])
                for item in self.timeline
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Timeline entries must contain numeric start and duration values.") from exc
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("Timeline duration must be finite and non-negative.")
        return duration

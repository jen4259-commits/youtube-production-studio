from __future__ import annotations
from dataclasses import dataclass, field
import math
from pathlib import Path
import json
import os
import shutil
from typing import List, Dict, Any
from urllib.parse import urlparse


PROJECT_SCHEMA_VERSION = 2
ASSET_RIGHTS_STATUSES = {
    "unverified",
    "owned",
    "licensed",
    "public_domain",
    "authorized",
    "not_cleared",
}


@dataclass
class Project:
    name: str
    base_dir: str
    assets: List[Dict[str, Any]] = field(default_factory=list)
    timeline: List[Dict[str, Any]] = field(default_factory=list)
    script: str = ""
    case_info: Dict[str, Any] = field(default_factory=dict)
    sources: List[Dict[str, Any]] = field(default_factory=list)
    scenes: List[Dict[str, Any]] = field(default_factory=list)
    target_duration: float = 1800.0

    def __post_init__(self):
        self.root = Path(self.base_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "assets").mkdir(parents=True, exist_ok=True)
        self.target_duration = max(0.0, float(self.target_duration))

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

    def add_asset(
        self,
        asset_type: str,
        path: str,
        duration: float = None,
        source_url: str = "",
        rights_status: str = "unverified",
        rights_notes: str = "",
        attribution: str = "",
    ) -> Dict[str, Any]:
        if rights_status not in ASSET_RIGHTS_STATUSES:
            raise ValueError(f"Unknown rights status: {rights_status}")

        stored_path = self._copy_asset_to_project(path)
        asset = {
            "id": f"{asset_type}_{len(self.assets) + 1}",
            "type": asset_type,
            "path": stored_path,
            "duration": duration,
            "source_url": source_url.strip(),
            "rights_status": rights_status,
            "rights_notes": rights_notes.strip(),
            "attribution": attribution.strip(),
            "managed_copy": True,
            "local_copy_deleted": False,
        }
        self.assets.append(asset)
        return asset

    def add_source(
        self,
        title: str,
        url: str,
        publisher: str = "",
        source_type: str = "general",
        notes: str = "",
        verified: bool = False,
    ) -> Dict[str, Any]:
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Source URL must be an absolute HTTP or HTTPS URL.")

        source = {
            "id": f"source_{len(self.sources) + 1}",
            "title": title.strip() or parsed.netloc,
            "url": url.strip(),
            "publisher": publisher.strip(),
            "source_type": source_type.strip() or "general",
            "notes": notes.strip(),
            "verified": bool(verified),
        }
        self.sources.append(source)
        return source

    def add_scene(
        self,
        title: str,
        duration: float,
        narration: str = "",
        cue: str = "",
        asset_id: str | None = None,
        source_ids: List[str] | None = None,
        notes: str = "",
    ) -> Dict[str, Any]:
        scene_duration = float(duration)
        if scene_duration <= 0:
            raise ValueError("Scene duration must be greater than zero.")
        if asset_id and self.get_asset_by_id(asset_id) is None:
            raise ValueError(f"Unknown asset: {asset_id}")

        known_sources = {source["id"] for source in self.sources}
        selected_sources = list(source_ids or [])
        unknown_sources = set(selected_sources) - known_sources
        if unknown_sources:
            raise ValueError(f"Unknown source(s): {', '.join(sorted(unknown_sources))}")

        scene = {
            "id": f"scene_{len(self.scenes) + 1}",
            "title": title.strip() or f"Scene {len(self.scenes) + 1}",
            "duration": scene_duration,
            "narration": narration.strip(),
            "cue": cue.strip(),
            "asset_id": asset_id,
            "source_ids": selected_sources,
            "notes": notes.strip(),
        }
        self.scenes.append(scene)
        self.script = "\n\n".join(
            item["narration"] for item in self.scenes if item["narration"]
        )
        return scene

    def remove_scene(self, index: int):
        if 0 <= index < len(self.scenes):
            del self.scenes[index]
            self.script = "\n\n".join(
                item["narration"] for item in self.scenes if item["narration"]
            )

    def update_case_info(self, **fields):
        self.case_info.update({key: value for key, value in fields.items()})

    def cleanup_working_assets(self) -> List[str]:
        """Delete only app-managed copies under this project's assets directory."""
        assets_dir = (self.root / "assets").resolve()
        deleted = []

        for asset in self.assets:
            if not asset.get("managed_copy") or asset.get("local_copy_deleted"):
                continue
            path = Path(asset.get("path", ""))
            try:
                resolved = path.resolve(strict=False)
                resolved.relative_to(assets_dir)
            except (OSError, ValueError):
                continue

            if resolved.is_file():
                resolved.unlink()
                deleted.append(str(resolved))
                asset["local_copy_deleted"] = True

        return deleted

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

    def build_scene_timeline(self) -> List[Dict[str, Any]]:
        """Create a visual timeline from scenes, using labeled placeholders for missing media."""
        audio_items = [
            dict(item)
            for item in self.timeline
            if (self.get_asset_by_id(item.get("asset_id")) or {}).get("type") == "audio"
        ]
        timeline = []
        cursor = 0.0
        missing_scenes = []
        cleared_rights = {"owned", "licensed", "public_domain", "authorized"}

        for scene in self.scenes:
            duration = float(scene.get("duration", 0))
            if not math.isfinite(duration) or duration <= 0:
                raise ValueError(f"Scene {scene.get('id', '')} has an invalid duration.")
            asset_id = scene.get("asset_id")
            asset = self.get_asset_by_id(asset_id) if asset_id else None
            usable_asset = (
                asset
                and asset.get("type") in {"video", "image"}
                and asset.get("rights_status") in cleared_rights
                and not asset.get("local_copy_deleted")
                and Path(asset.get("path", "")).is_file()
            )
            if not usable_asset:
                asset_id = ""
                missing_scenes.append(scene["id"])

            timeline.append({
                "scene_id": scene["id"],
                "asset_id": asset_id or "",
                "start": cursor,
                "duration": duration,
                "role": "video" if asset_id else "placeholder",
            })
            cursor += duration

        timeline.extend(audio_items)
        self.timeline = timeline
        return missing_scenes

    def remove_timeline_item(self, index: int):
        if 0 <= index < len(self.timeline):
            del self.timeline[index]

    def save(self, file_name: str = "project.json"):
        payload = {
            "schema_version": PROJECT_SCHEMA_VERSION,
            "project_name": self.name,
            "assets": self.assets,
            "timeline": self.timeline,
            "script": self.script,
            "case_info": self.case_info,
            "sources": self.sources,
            "scenes": self.scenes,
            "target_duration": self.target_duration,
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
            raise ValueError(f"Invalid project file: {path}")
        assets = data.get("assets", [])
        timeline = data.get("timeline", [])
        if not isinstance(assets, list) or not isinstance(timeline, list):
            raise ValueError("Project assets and timeline must be lists.")

        version = data.get("schema_version", 1)
        if not isinstance(version, int) or version < 1:
            raise ValueError(f"Invalid project schema version in {path}")
        if version > PROJECT_SCHEMA_VERSION:
            raise ValueError(
                f"Project schema version {version} is newer than supported version "
                f"{PROJECT_SCHEMA_VERSION}."
            )

        return cls(
            name=data.get("project_name", "untitled_project"),
            base_dir=base_dir,
            assets=assets,
            timeline=timeline,
            script=data.get("script", ""),
            case_info=data.get("case_info", {}),
            sources=data.get("sources", []),
            scenes=data.get("scenes", []),
            target_duration=data.get("target_duration", 1800.0),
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

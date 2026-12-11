from __future__ import annotations
from dataclasses import dataclass, field
import math
from pathlib import Path
import json
import os
import shutil
from typing import List, Dict, Any
from urllib.parse import urlparse


PROJECT_SCHEMA_VERSION = 3
ASSET_RIGHTS_STATUSES = {
    "unverified",
    "owned",
    "licensed",
    "public_domain",
    "authorized",
    "not_cleared",
}
NARRATION_SPEAKERS = {"karma", "anon", "justice"}
AUDIO_SPEAKER_ROLES = NARRATION_SPEAKERS | {"evidence", "music"}
VOICEOVER_ROLES = {"narration", "voiceover"}
SCENE_SECTION_TYPES = {
    "host_exchange", "case_breakdown", "evidence_pause", "victim_tribute", "why_watch_hook", "recognition", "badge_impact", "channel_context", "closing_resources",
    "law_enforcement_perspective", "defense_perspective", "legal_analysis", "public_questions", "competing_perspectives",
    "ripple_effect", "evidence_exchange",
}
PUBLIC_RELEASE_STATUSES = {
    "unreviewed", "public_safe", "redaction_required", "private_archive",
}
REDACTION_STATUSES = {"not_reviewed", "not_required", "required", "applied"}


def normalize_dialogue_turns(dialogue):
    if not isinstance(dialogue, list):
        raise ValueError("Dialogue must be a list of speaker/text turns.")
    turns = []
    for turn in dialogue:
        if not isinstance(turn, dict):
            raise ValueError("Each dialogue turn must include a speaker and text.")
        speaker = str(turn.get("speaker", "")).strip().lower()
        text = str(turn.get("text", "")).strip()
        if speaker not in NARRATION_SPEAKERS:
            raise ValueError(
                "Dialogue speakers must be Karma, Anon, or Justice."
            )
        if not text:
            raise ValueError(f"{speaker.title()}'s dialogue turn cannot be empty.")
        turns.append({"speaker": speaker, "text": text})
    if not turns:
        raise ValueError("Add at least one dialogue turn.")
    return turns


def parse_dialogue_text(text: str):
    turns = []
    speaker_names = {
        "karma": "karma",
        "anon": "anon",
        "justice": "justice",
    }
    for line_number, line in enumerate(str(text).splitlines(), start=1):
        if not line.strip():
            continue
        if ":" not in line:
            raise ValueError(
                f"Dialogue line {line_number} must start with Karma:, Anon:, or Justice:."
            )
        speaker, words = line.split(":", 1)
        role = speaker_names.get(speaker.strip().lower())
        if role is None:
            raise ValueError(
                f"Dialogue line {line_number} uses an unapproved speaker. "
                "Only Karma, Anon, and Justice are allowed."
            )
        turns.append({"speaker": role, "text": words.strip()})
    return normalize_dialogue_turns(turns) if turns else []


def scene_script_text(scene: Dict[str, Any]) -> str:
    dialogue = scene.get("dialogue") or []
    if dialogue:
        return "\n".join(
            f"{turn['speaker'].title()}: {turn['text']}" for turn in dialogue
        )
    return str(scene.get("narration", ""))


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
    production_audio_timeline: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self):
        self.root = Path(self.base_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "assets").mkdir(parents=True, exist_ok=True)
        self.target_duration = max(0.0, float(self.target_duration))

    def _invalidate_drive_archive(self):
        if self.case_info.get("drive_archive_status") == "verified":
            self.case_info["drive_archive_status"] = "stale"
            self.case_info["private_cloud_archive_confirmed"] = False
            self.case_info["finalized"] = False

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
        duration: float | None = None,
        source_url: str = "",
        rights_status: str = "unverified",
        rights_notes: str = "",
        attribution: str = "",
        copy_to_project: bool = True,
        speaker_role: str | None = None,
        release_status: str = "unreviewed",
        redaction_status: str = "not_reviewed",
        sensitivity_level: str = "unreviewed",
    ) -> Dict[str, Any]:
        if rights_status not in ASSET_RIGHTS_STATUSES:
            raise ValueError(f"Unknown rights status: {rights_status}")
        if asset_type == "audio" and speaker_role is not None and speaker_role not in AUDIO_SPEAKER_ROLES:
            raise ValueError(
                "Audio must be identified as Karma, Anon, Justice, evidence, or music."
            )
        if asset_type != "audio" and speaker_role is not None:
            raise ValueError("Speaker roles can only be assigned to audio assets.")
        if release_status not in PUBLIC_RELEASE_STATUSES:
            raise ValueError(f"Unknown public-release status: {release_status}")
        if redaction_status not in REDACTION_STATUSES:
            raise ValueError(f"Unknown redaction status: {redaction_status}")
        if sensitivity_level not in {"unreviewed", "general", "sensitive", "graphic"}:
            raise ValueError(f"Unknown sensitivity level: {sensitivity_level}")
        if release_status == "redaction_required" and redaction_status != "required":
            raise ValueError("A redaction-required asset must be marked redaction-required.")

        source = Path(path).expanduser()
        if not source.is_file():
            raise FileNotFoundError(f"File not found: {path}")
        stored_path = (
            self._copy_asset_to_project(str(source))
            if copy_to_project
            else str(source.resolve())
        )
        asset = {
            "id": f"{asset_type}_{len(self.assets) + 1}",
            "type": asset_type,
            "path": stored_path,
            "duration": duration,
            "source_url": source_url.strip(),
            "rights_status": rights_status,
            "rights_notes": rights_notes.strip(),
            "attribution": attribution.strip(),
            "managed_copy": copy_to_project,
            "local_copy_deleted": False,
            "speaker_role": speaker_role,
            "release_status": release_status,
            "redaction_status": redaction_status,
            "sensitivity_level": sensitivity_level,
        }
        self.assets.append(asset)
        self._invalidate_drive_archive()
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
        self._invalidate_drive_archive()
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
        gap_mode: bool = False,
        dialogue: List[Dict[str, str]] | None = None,
        section_type: str = "case_breakdown",
        source_start: float = 0.0,
    ) -> Dict[str, Any]:
        scene_duration = float(duration)
        source_start = float(source_start)
        if not math.isfinite(source_start) or source_start < 0:
            raise ValueError("Scene source start must be finite and nonnegative.")
        if not math.isfinite(scene_duration) or scene_duration <= 0:
            raise ValueError("Scene duration must be greater than zero.")
        if asset_id and self.get_asset_by_id(asset_id) is None:
            raise ValueError(f"Unknown asset: {asset_id}")

        known_sources = {source["id"] for source in self.sources}
        selected_sources = list(source_ids or [])
        unknown_sources = set(selected_sources) - known_sources
        if unknown_sources:
            raise ValueError(f"Unknown source(s): {', '.join(sorted(unknown_sources))}")
        if gap_mode and not any(
            source["id"] in selected_sources and source.get("verified")
            for source in self.sources
        ):
            raise ValueError(
                "Anonymous-silhouette gap mode requires at least one selected, verified source."
            )
        selected_dialogue = normalize_dialogue_turns(dialogue) if dialogue is not None else []
        section_type = str(section_type).strip().lower()
        if section_type not in SCENE_SECTION_TYPES:
            raise ValueError(
                "Unknown scene type; choose a supported editorial segment."
            )

        scene = {
            "id": f"scene_{len(self.scenes) + 1}",
            "title": title.strip() or f"Scene {len(self.scenes) + 1}",
            "duration": scene_duration,
            "narration": narration.strip(),
            "cue": cue.strip(),
            "asset_id": asset_id,
            "source_ids": selected_sources,
            "notes": notes.strip(),
            "gap_mode": bool(gap_mode),
            "dialogue": selected_dialogue,
            "section_type": section_type,
            "source_start": source_start,
        }
        self.scenes.append(scene)
        self.case_info["captions_reviewed"] = False
        self._invalidate_drive_archive()
        self.production_audio_timeline = []
        self.script = "\n\n".join(
            scene_script_text(item) for item in self.scenes if scene_script_text(item)
        )
        return scene

    def remove_scene(self, index: int):
        if 0 <= index < len(self.scenes):
            del self.scenes[index]
            self.case_info["captions_reviewed"] = False
            self._invalidate_drive_archive()
            self.script = "\n\n".join(
                scene_script_text(item) for item in self.scenes if scene_script_text(item)
            )

    def update_case_info(self, **fields):
        if any(self.case_info.get(key) != value for key, value in fields.items()):
            self._invalidate_drive_archive()
        self.case_info.update({key: value for key, value in fields.items()})

    def _has_verified_scene_source(self, scene: Dict[str, Any]) -> bool:
        selected_ids = set(scene.get("source_ids", []))
        return any(
            source.get("id") in selected_ids and source.get("verified")
            for source in self.sources
        )

    def cleanup_working_assets(self) -> List[str]:
        """Delete only app-managed copies under this project's assets directory."""
        if any(
            asset.get("managed_copy") and not asset.get("local_copy_deleted")
            for asset in self.assets
        ) and self.case_info.get("drive_archive_status") != "verified":
            raise ValueError(
                "Working assets cannot be deleted until a Google Drive archive "
                "has been verified."
            )
        if (
            any(
                asset.get("release_status") == "private_archive"
                and asset.get("managed_copy")
                and not asset.get("local_copy_deleted")
                for asset in self.assets
            )
            and not self.case_info.get("private_cloud_archive_confirmed")
        ):
            raise ValueError(
                "Private archive assets cannot be cleaned up until their cloud backup "
                "is confirmed."
            )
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

    def add_timeline_item(self, asset_id: str, start: float, duration: float, role: str | None = None, source_start: float = 0.0):
        asset = self.get_asset_by_id(asset_id)
        if asset is None:
            raise ValueError(f"Unknown asset: {asset_id}")
        try:
            start = float(start)
            duration = float(duration)
            source_start = float(source_start)
        except (TypeError, ValueError) as exc:
            raise ValueError("Timeline start and duration must be finite numbers.") from exc
        if not math.isfinite(start) or not math.isfinite(duration):
            raise ValueError("Timeline start and duration must be finite numbers.")
        if start < 0:
            raise ValueError("Timeline start must be zero or greater.")
        if duration <= 0:
            raise ValueError("Timeline duration must be greater than zero.")
        if not math.isfinite(source_start) or source_start < 0:
            raise ValueError("Source start must be finite and nonnegative.")

        if role is None and asset["type"] == "audio":
            role = (
                "narration"
                if asset.get("speaker_role") in NARRATION_SPEAKERS
                else "evidence_audio"
                if asset.get("speaker_role") == "evidence"
                else "music"
                if asset.get("speaker_role") == "music"
                else "audio_unclassified"
            )

        self.timeline.append({
            "asset_id": asset_id,
            "start": start,
            "duration": duration,
            "source_start": source_start,
            "role": role or "video",
            "speaker_role": asset.get("speaker_role"),
        })
        self.production_audio_timeline = []
        self.case_info["captions_reviewed"] = False
        self._invalidate_drive_archive()

    def build_scene_timeline(self) -> List[Dict[str, Any]]:
        """Create a visual timeline from scenes, using labeled placeholders for missing media."""
        self.production_audio_timeline = []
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
            if scene.get("gap_mode") and not self._has_verified_scene_source(scene):
                raise ValueError(
                    f"Gap-mode scene {scene.get('id', '')} needs a selected verified source."
                )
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
                "source_start": float(scene.get("source_start", 0.0)) if asset_id else 0.0,
                "role": (
                    "video" if asset_id
                    else "gap_mode" if scene.get("gap_mode")
                    else "placeholder"
                ),
                "hud": (
                    {
                        "title": "AI RECONSTRUCTION",
                        "text": "Anonymous silhouette, not a depiction",
                    }
                    if scene.get("gap_mode") and not asset_id
                    else {}
                ),
            })
            cursor += duration

        timeline.extend(audio_items)
        self.timeline = timeline
        self.case_info["captions_reviewed"] = False
        self._invalidate_drive_archive()
        return missing_scenes

    def build_jinxd_timeline(self, plan: Dict[str, Any]) -> List[str]:
        """Build the V13.6 sequence and place pauses around synced host clips."""
        expected_opening = ("00_karma_intro_2 sides.mp4", "justicehandoff.mp4")
        sequence = plan.get("sequence", [])
        opening_position = plan.get("opening_position", 0)
        if opening_position not in (0, 1):
            raise ValueError("Invalid host opening position.")
        v5 = plan.get("opening_pair_id") == "jinxd_v5_diamond"
        signature = v5 or plan.get("opening_pair_id") == "ep18_original_signature"
        if v5 and (opening_position != 0 or plan.get("opening_notice_seconds", 0)):
            raise ValueError("V5 must start the episode and already includes the advisory.")
        opening_count = 1 if signature else 2
        recognition_position = opening_position + opening_count
        if opening_position == 1:
            by_id = {scene["id"]: scene for scene in self.scenes}
            if len(sequence) <= recognition_position or sequence[0].get("kind") != "scene" or sequence[recognition_position].get("kind") != "scene":
                raise ValueError("Cold open and recognition must surround the host opening.")
            if by_id.get(sequence[0].get("scene_id"), {}).get("section_type") != "why_watch_hook":
                raise ValueError("The episode must start with its Why Watch hook.")
            if by_id.get(sequence[recognition_position].get("scene_id"), {}).get("section_type") not in {"recognition", "victim_tribute"}:
                raise ValueError("Recognition must follow the host opening.")
        opening = sequence[opening_position:opening_position + opening_count]
        valid_segments = len(opening) == opening_count and all(item.get("kind") == "segment" for item in opening)
        explicit_roles = tuple(item.get("opening_role") for item in opening)
        legacy_names = tuple(Path(item.get("path", "")).name for item in opening)
        role_match = (explicit_roles == ("signature_intro",) and legacy_names == (("JINXD_Episode_Opening_V5_Diamond.mp4" if v5 else "JINXD_MASTER_INTRO_APPROVED.mp4"),)) if signature else (bool(plan.get("opening_pair_id")) and explicit_roles == ("karma_intro", "justice_handoff"))
        if not valid_segments or not (role_match or (not signature and explicit_roles == (None, None) and legacy_names == expected_opening)):
            raise ValueError(
                "The V13.6 opening must cut directly from Karma's intro to Justice's handoff."
            )

        scene_by_id = {scene["id"]: scene for scene in self.scenes}
        if not self.production_audio_timeline:
            self.production_audio_timeline = [
                dict(item)
                for item in self.timeline
                if (self.get_asset_by_id(item.get("asset_id")) or {}).get("type") == "audio"
            ]
        audio_items = [dict(item) for item in self.production_audio_timeline]
        timeline = []
        missing_scenes = []
        scene_cursor = 0.0
        insertion_boundaries = []
        scene_starts = {}
        notice_duration = float(plan.get("opening_notice_seconds", 0))
        if notice_duration:
            if not math.isfinite(notice_duration) or not 5 <= notice_duration <= 10:
                raise ValueError("Opening notice must be between five and ten seconds.")
            timeline.append({"start": 0.0, "duration": notice_duration, "role": "opening_notice"})
            insertion_boundaries.append((0.0, notice_duration))

        for entry_index, entry in enumerate(plan["sequence"]):
            if entry["kind"] == "segment":
                asset = self._production_asset_for_path(entry["path"])
                if asset is None:
                    raise ValueError(f"V13.6 clip was not registered: {entry['path']}")
                duration = float(plan["segments"][entry["path"]]["duration"])
                insertion_boundaries.append((scene_cursor, duration))
                timeline.append({
                    "asset_id": asset["id"],
                    "start": 0.0,
                    "duration": duration,
                    "role": "production_interstitial",
                    **(
                        {"handoff_part": "signature_intro", **({"embedded_opening_notice": True} if v5 else {})}
                        if signature and entry_index == opening_position
                        else {"speaker_role": "karma", "handoff_part": "intro"}
                        if not signature and entry_index == opening_position
                        else {"speaker_role": "justice", "handoff_part": "camera_handoff"}
                        if not signature and entry_index == opening_position + 1
                        else {}
                    ),
                })
                continue

            scene = scene_by_id.get(entry["scene_id"])
            if scene is None:
                raise ValueError(f"V13.6 plan references unknown scene: {entry['scene_id']}")
            if scene.get("gap_mode") and not self._has_verified_scene_source(scene):
                raise ValueError(
                    f"Gap-mode scene {scene['id']} needs a selected verified source."
                )
            duration = float(scene.get("duration", 0))
            if not math.isfinite(duration) or duration <= 0:
                raise ValueError(f"Scene {scene['id']} has an invalid duration.")
            scene_starts[scene["id"]] = scene_cursor

            broll = entry.get("broll")
            asset = self.get_asset_by_id(scene.get("asset_id"))
            evidence_usable = bool(asset and asset.get("type") in {"video", "image"}
                and asset.get("rights_status") in {"owned", "licensed", "public_domain", "authorized"}
                and not asset.get("local_copy_deleted") and Path(asset.get("path", "")).is_file())
            if not evidence_usable and broll and not scene.get("gap_mode"):
                asset = self._production_asset_for_path(broll["path"])
            usable_asset = (
                asset
                and asset.get("type") in {"video", "image"}
                and asset.get("rights_status") in {
                    "owned", "licensed", "public_domain", "authorized",
                }
                and not asset.get("local_copy_deleted")
                and Path(asset.get("path", "")).is_file()
            )
            if not usable_asset:
                asset_id = ""
                missing_scenes.append(scene["id"])
            else:
                asset_id = asset["id"]

            timeline.append({
                "scene_id": scene["id"],
                "asset_id": asset_id,
                "start": 0.0,
                "duration": duration,
                "source_start": float(scene.get("source_start", 0.0)) if evidence_usable and asset_id else 0.0,
                "role": (
                    "video" if asset_id
                    else "gap_mode" if scene.get("gap_mode")
                    else "placeholder"
                ),
                "hud": (
                    {
                        "title": "AI RECONSTRUCTION",
                        "text": "Anonymous silhouette, not a depiction",
                    }
                    if scene.get("gap_mode") and not asset_id
                    else dict(entry.get("hud") or {})
                ),
            })
            scene_cursor += duration

        cursor = 0.0
        for item in timeline:
            item["start"] = cursor
            cursor += float(item["duration"])

        boundaries = sorted(insertion_boundaries)
        for item in audio_items:
            start = float(item["start"])
            duration = float(item["duration"])
            if item.get("role") not in VOICEOVER_ROLES:
                item["start"] = start + notice_duration
                timeline.append(item)
                continue

            end = start + duration
            cuts = sorted({point for point, _ in boundaries if start < point < end})
            chunk_start = start
            applied_offset = sum(
                inserted_duration
                for point, inserted_duration in boundaries
                if point <= start
            )
            for cut in cuts + [end]:
                chunk_duration = cut - chunk_start
                if chunk_duration > 0:
                    timeline.append({
                        **item,
                        "start": chunk_start + applied_offset,
                        "duration": chunk_duration,
                        "source_start": float(item.get("source_start", 0.0)) + chunk_start - start,
                    })
                if cut < end:
                    applied_offset += sum(
                        inserted_duration
                        for point, inserted_duration in boundaries
                        if point == cut
                    )
                chunk_start = cut

        self.timeline = sorted(timeline, key=lambda item: (item["start"], item["role"]))
        self.case_info["captions_reviewed"] = False
        self._invalidate_drive_archive()
        self.case_info["jinxd_footage_reviewed"] = False
        return missing_scenes

    def _production_asset_for_path(self, path: str):
        resolved = str(Path(path).resolve())
        return next(
            (
                asset for asset in self.assets
                if asset.get("type") == "video"
                and not asset.get("local_copy_deleted")
                and str(Path(asset.get("path", "")).resolve()) == resolved
            ),
            None,
        )

    def remove_timeline_item(self, index: int):
        if 0 <= index < len(self.timeline):
            del self.timeline[index]
            self.case_info["captions_reviewed"] = False
            self._invalidate_drive_archive()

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
            "production_audio_timeline": self.production_audio_timeline,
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
            production_audio_timeline=data.get("production_audio_timeline", []),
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

    def public_release_blockers(self) -> List[str]:
        blockers = []
        if self.case_info.get("private_review_only") or self.case_info.get("publication_hold"):
            blockers.append("Private research review is not a release master.")
        seen = set()
        for item in self.timeline:
            asset = self.get_asset_by_id(item.get("asset_id")) if item.get("asset_id") else None
            if not asset or asset["id"] in seen:
                continue
            seen.add(asset["id"])
            status = asset.get("release_status", "unreviewed")
            if status != "public_safe":
                blockers.append(
                    f"{Path(asset.get('path', asset['id'])).name}: release status is {status}"
                )
            if asset.get("redaction_status") in {"required", "not_reviewed"}:
                blockers.append(
                    f"{Path(asset.get('path', asset['id'])).name}: redaction is "
                    f"{asset.get('redaction_status')}"
                )
        return blockers

    def set_asset_release_review(
        self,
        asset_id: str,
        release_status: str,
        redaction_status: str,
    ):
        asset = self.get_asset_by_id(asset_id)
        if asset is None:
            raise ValueError(f"Unknown asset: {asset_id}")
        if release_status not in PUBLIC_RELEASE_STATUSES:
            raise ValueError(f"Unknown public-release status: {release_status}")
        if redaction_status not in REDACTION_STATUSES:
            raise ValueError(f"Unknown redaction status: {redaction_status}")
        if release_status == "redaction_required" and redaction_status != "required":
            raise ValueError(
                "An asset requiring redaction must have redaction status 'required'."
            )
        asset["release_status"] = release_status
        asset["redaction_status"] = redaction_status
        self._invalidate_drive_archive()

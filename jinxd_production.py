from __future__ import annotations

import json
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path


HOST_MEDIA_RELATIVE = Path(
    "03_Host_Media_Intros_Outros_And_BRoll"
) / "01_Host_Media_And_Intros" / "HOST_MEDIA"
BROLL_RELATIVE = Path(
    "03_Host_Media_Intros_Outros_And_BRoll"
) / "03_Raw_Clips_And_BRoll" / "b roll reusable"

SIGNATURE_OPENING = "JINXD_MASTER_INTRO_APPROVED.mp4"
SIGNATURE_OPENING_ID = "ep18_original_signature"
APPROVED_EPISODE_OPENING = "JINXD_Episode_Opening_V5_Diamond.mp4"
APPROVED_EPISODE_OPENING_ID = "jinxd_v5_diamond"
APPROVED_EPISODE_OPENING_SHA256 = "ff99b29d6b7600bd4e8953f46866a5fe3f9d628dfcf87f756f8f6e9cbd7a5ed2"

OPENING_CLIPS = (
    "00_karma_intro_2 sides.mp4",
    "justicehandoff.mp4",
)
CLOSING_CLIPS = (
    "karma_briefing_terminal_tracker.mp4",
    "00_detective_terminal_ad_break_v136.mp4",
    "10_trio_warm_outro.mp4",
)
BREAKIN_CLIPS = (
    "breakin_karma_timeline.mp4",
    "breakin_karma_alt_blazer.mp4",
    "breakin_anon_contradiction.mp4",
    "breakin_anon_alt_desk.mp4",
    "breakin_justice_standard.mp4",
    "breakin_justice_alt_blazer.mp4",
    "breakin_trio_pause.mp4",
)
EXCLUDED_BROLL_PREFIXES = ("90_", "91_", "92_")
TOPIC_FOLDERS = {
    "01_Police_Cruisers_And_Lights": (
        3,
        ("police", "officer", "deputy", "trooper", "sheriff", "patrol",
         "cruiser", "arrest", "bodycam", "body cam", "k-9", "k9", "pursuit",
         "siren", "pd", "precinct", "interrogation"),
    ),
    "02_Courthouse_And_Legal_Records": (
        3,
        ("court", "courthouse", "judge", "hearing", "trial", "verdict",
         "sentencing", "docket", "lawsuit", "complaint", "indictment",
         "attorney", "prosecutor", "appeal", "settlement", "deposition"),
    ),
    "03_Crime_Scene_And_Evidence": (
        2,
        ("evidence", "forensic", "crime scene", "weapon", "gun", "firearm",
         "shooting", "911", "dispatch", "fraud", "corruption", "investigation",
         "detective", "cctv", "footage"),
    ),
    "04_Dark_Atmosphere_And_Transitions": (
        1,
        ("jail", "prison", "inmate", "detention", "cell", "custody",
         "interrogation", "booking", "confinement", "corridor", "hallway"),
    ),
    "05_Traffic_Stops_And_Night_Roads": (
        3,
        ("traffic stop", "dui", "dwi", "breathalyzer", "sobriety", "dashcam",
         "highway", "freeway", "roadside", "speeding", "pulled over", "driver",
         "vehicle"),
    ),
    "06_Case_Specific_Arson_Fire": (
        4,
        ("arson", "house fire", "flames", "burned", "burnt", "firefighter", "smoke"),
    ),
    "07_Case_Specific_CCTV_And_Home": (
        4,
        ("cctv", "ring camera", "security camera", "surveillance", "driveway",
         "home invasion", "burglary", "break-in", "porch", "residential"),
    ),
    "08_Rural_Forest_And_Water_Cases": (
        4,
        ("woods", "forest", "river", "pond", "lake", "creek", "rural", "trail",
         "wilderness", "camping", "cabin"),
    ),
}


class ProductionMediaError(ValueError):
    pass


def default_library_root() -> Path:
    configured = os.environ.get("JINXD_LIBRARY_ROOT", "").strip()
    if configured:
        return Path(configured).expanduser()
    return Path.home() / "Desktop" / "JiN-Xd_Production_Library"


def _ffprobe_path() -> str:
    executable = shutil.which("ffprobe")
    if not executable:
        raise ProductionMediaError(
            "ffprobe is required for V13.6 media validation. Install FFmpeg and restart the app."
        )
    return executable


def probe_video(path: str | Path) -> dict:
    media_path = Path(path)
    if not media_path.is_file():
        raise ProductionMediaError(f"V13.6 media file not found: {media_path}")
    try:
        result = subprocess.run(
            [
                _ffprobe_path(), "-v", "error", "-show_entries",
                "format=duration:stream=codec_type,width,height",
                "-of", "json", str(media_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
        data = json.loads(result.stdout)
        video = next(
            (stream for stream in data.get("streams", [])
             if stream.get("codec_type") == "video"),
            None,
        )
        duration = float(data.get("format", {}).get("duration", 0))
        if not video or duration <= 0:
            raise ProductionMediaError(f"Not a playable video: {media_path}")
        return {
            "duration": duration,
            "width": int(video.get("width", 0)),
            "height": int(video.get("height", 0)),
            "has_audio": any(
                stream.get("codec_type") == "audio"
                for stream in data.get("streams", [])
            ),
        }
    except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError) as exc:
        if isinstance(exc, ProductionMediaError):
            raise
        raise ProductionMediaError(f"Could not inspect video {media_path}: {exc}") from exc


def is_landscape_16x9(path: str | Path) -> bool:
    try:
        video = probe_video(path)
        return video["width"] > video["height"] and video["width"] >= 1280
    except ProductionMediaError:
        return False


def _episode_number(project) -> int:
    candidates = (
        project.name,
        str(project.case_info.get("episode", "")),
        str(project.case_info.get("case_id", "")),
    )
    for candidate in candidates:
        match = re.search(r"\bEP[-_ ]?0*(\d+)\b", candidate, re.IGNORECASE)
        if match:
            return max(1, int(match.group(1)))
    return 1


def _scene_text(scene: dict, case_info: dict) -> str:
    values = [
        str(scene.get(key, ""))
        for key in ("title", "narration", "cue", "notes")
    ]
    # Match the actual scene, not the whole case or its production instructions.
    # Otherwise the same case-wide keywords can cause unrelated footage to win.
    values.extend(str(turn.get("text", "")) for turn in scene.get("dialogue", [])
                  if isinstance(turn, dict))
    return " ".join(values).lower()


def _match_scene_broll(
    scene_text: str,
    broll_root: Path,
    rotation: int,
) -> dict | None:
    candidates = []
    for folder_name, (weight, keywords) in TOPIC_FOLDERS.items():
        if folder_name.startswith(EXCLUDED_BROLL_PREFIXES):
            continue
        folder = broll_root / folder_name
        hits = [keyword for keyword in keywords if keyword in scene_text]
        if not hits or not folder.is_dir():
            continue
        score = len(hits) * weight
        clips = sorted(
            path for path in folder.iterdir()
            if path.is_file() and path.suffix.lower() in {".mp4", ".mov"}
        )
        if clips:
            candidates.append((score, folder_name, hits, clips))

    candidates.sort(key=lambda result: (-result[0], result[1]))
    for score, folder_name, hits, clips in candidates:
        offset = rotation % len(clips)
        rotated = clips[offset:] + clips[:offset]
        for clip in rotated:
            if is_landscape_16x9(clip):
                return {
                    "path": str(clip),
                    "folder": folder_name,
                    "matched_keywords": hits[:5],
                    "score": score,
                }
    return None


def approved_episode_opening(host_root: Path):
    """Only the exact owner-approved V5 file, including its embedded advisory."""
    path = host_root / APPROVED_EPISODE_OPENING
    if not path.is_file() or not path.resolve().is_relative_to(host_root.resolve()):
        raise ProductionMediaError("Install the approved V5 diamond opening: " + str(path))
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != APPROVED_EPISODE_OPENING_SHA256:
        raise ProductionMediaError("V5 opening differs from the approved original; restore the exact file.")
    return path.resolve()


def select_opening_pair(host_root: Path, episode_number: int, requested_id=None):
    """Use explicitly approved matching takes; never guess host identity from filenames."""
    if requested_id == APPROVED_EPISODE_OPENING_ID or (not requested_id and (host_root / APPROVED_EPISODE_OPENING).is_file()):
        return APPROVED_EPISODE_OPENING_ID, (approved_episode_opening(host_root),)
    signature = host_root / SIGNATURE_OPENING
    if requested_id == SIGNATURE_OPENING_ID or (not requested_id and signature.is_file()):
        if not signature.is_file():
            raise ProductionMediaError("Install the approved original EP-18 signature opening first: " + str(signature))
        if not signature.resolve().is_relative_to(host_root.resolve()):
            raise ProductionMediaError("Signature opening must remain inside the host library.")
        return SIGNATURE_OPENING_ID, (signature.resolve(),)
    manifest = host_root / "opening_pairs.json"
    if not manifest.is_file():
        if requested_id:
            raise ProductionMediaError("Opening pair requested but opening_pairs.json is missing.")
        return "legacy", tuple(host_root / name for name in OPENING_CLIPS)
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        pairs = data["pairs"]
        if not isinstance(pairs, list):
            raise ValueError("pairs must be a list")
        approved = []
        seen = set()
        for pair in pairs:
            if not isinstance(pair, dict) or pair.get("approved") is not True:
                continue
            pair_id = str(pair["id"]).strip()
            if not pair_id or pair_id in seen:
                raise ValueError("Opening pair IDs must be nonempty and unique")
            seen.add(pair_id)
            paths = []
            for role in ("karma_intro", "justice_handoff"):
                rel = Path(pair[role])
                candidate = (host_root / rel).resolve()
                if rel.is_absolute() or not candidate.is_relative_to(host_root.resolve()):
                    raise ValueError("Opening paths must stay inside the host library")
                if not candidate.is_file():
                    raise ValueError(f"Approved opening clip missing: {rel}")
                paths.append(candidate)
            if paths[0] == paths[1]:
                raise ValueError("An opening pair needs two distinct clips")
            approved.append((pair_id, tuple(paths)))
        if not approved:
            raise ValueError("No approved opening pairs")
        if requested_id:
            for pair in approved:
                if pair[0] == requested_id:
                    return pair
            raise ValueError(f"Unknown or unapproved opening pair: {requested_id}")
        return approved[(episode_number - 1) % len(approved)]
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ProductionMediaError(f"Invalid opening-pair manifest: {exc}") from exc


def validate_episode_hook(scenes):
    """The sourced, episode-specific hook is the first editorial scene."""
    hooks = [scene for scene in scenes if scene.get("section_type") == "why_watch_hook"]
    if len(hooks) != 1 or not scenes or scenes[0] is not hooks[0]:
        raise ProductionMediaError("Add exactly one episode-specific Why Watch hook as the first blueprint scene.")
    hook = hooks[0]
    try:
        duration = float(hook.get("duration", 0))
    except (TypeError, ValueError) as exc:
        raise ProductionMediaError("Why Watch hook duration must be numeric.") from exc
    if not 28 <= duration <= 32:
        raise ProductionMediaError("Why Watch hook must run about 30 seconds (28–32 seconds). Adjust narration and timing.")
    if not hook.get("source_ids"):
        raise ProductionMediaError("Why Watch hook needs linked case evidence.")
    return hook


def validate_recognition(scenes):
    """Recognition is a dedicated sourced editorial beat before the investigation."""
    if len(scenes) < 2 or scenes[1].get("section_type") not in {"recognition", "victim_tribute"}:
        raise ProductionMediaError("Add a recognition segment immediately after the Why Watch hook in the blueprint.")
    if not scenes[1].get("source_ids"):
        raise ProductionMediaError("The recognition segment must link to supporting sources.")
    return scenes[1]


def select_outro(host_root: Path, episode_number: int, requested_id=None):
    manifest = host_root / "outros.json"
    if not manifest.is_file():
        if requested_id:
            raise ProductionMediaError("Outro selection requires outros.json.")
        return "legacy", host_root / CLOSING_CLIPS[-1]
    try:
        records = json.loads(manifest.read_text(encoding="utf-8"))["outros"]
        if not isinstance(records, list):
            raise ValueError("outros must be a list")
        approved = []
        seen = set()
        for entry in records:
            if not isinstance(entry, dict) or entry.get("approved") is not True:
                continue
            key = str(entry["id"]).strip()
            relative = Path(entry["path"])
            path = (host_root / relative).resolve()
            if not key or key in seen:
                raise ValueError("Outro IDs must be nonempty and unique")
            if relative.is_absolute() or not path.is_relative_to(host_root.resolve()) or not path.is_file():
                raise ValueError(f"Invalid or missing outro: {relative}")
            seen.add(key)
            approved.append((key, path))
        if not approved:
            raise ValueError("No approved outros")
        if requested_id:
            for record in approved:
                if record[0] == requested_id:
                    return record
            raise ValueError(f"Unknown or unapproved outro: {requested_id}")
        return approved[(episode_number - 1) % len(approved)]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ProductionMediaError(f"Invalid outro manifest: {exc}") from exc


def build_episode_plan(project, library_root: str | Path) -> dict:
    root = Path(library_root).expanduser().resolve()
    host_root = root / HOST_MEDIA_RELATIVE
    broll_root = root / BROLL_RELATIVE
    if not host_root.is_dir():
        raise ProductionMediaError(f"V13.6 host-media folder not found: {host_root}")
    if not broll_root.is_dir():
        raise ProductionMediaError(f"V13.6 B-roll folder not found: {broll_root}")

    validate_episode_hook(project.scenes)
    validate_recognition(project.scenes)
    episode_number = _episode_number(project)
    pair_id, opening_paths = select_opening_pair(
        host_root, episode_number, project.case_info.get("opening_pair_id")
    )
    outro_id, outro_path = select_outro(host_root, episode_number, project.case_info.get("outro_id"))
    closing_paths = [host_root / name for name in CLOSING_CLIPS[:-1]] + [outro_path]
    segment_paths = list(opening_paths) + closing_paths
    segments = {}
    for path in segment_paths:
        info = probe_video(path)
        segments[str(path)] = {
            "path": str(path),
            "duration": info["duration"],
            "has_audio": info["has_audio"],
            "width": info["width"],
            "height": info["height"],
        }
    for path in segment_paths:
        clip = segments[str(path)]
        if not clip["has_audio"]:
            raise ProductionMediaError(
                f"Required synced V13.6 host clip has no audio stream: {clip['path']}"
            )

    scenes = []
    unmatched_scenes = []
    for index, scene in enumerate(project.scenes):
        asset = project.get_asset_by_id(scene.get("asset_id")) if scene.get("asset_id") else None
        has_evidence = bool(asset and asset.get("type") in {"video", "image"}
            and asset.get("rights_status") in {"owned", "licensed", "public_domain", "authorized"}
            and not asset.get("local_copy_deleted") and Path(asset.get("path", "")).is_file())
        match = None if scene.get("gap_mode") or has_evidence else _match_scene_broll(
                _scene_text(scene, project.case_info),
                broll_root,
                rotation=episode_number - 1 + index,
            )
        if match is None:
            if not scene.get("gap_mode") and not has_evidence:
                unmatched_scenes.append(scene.get("title", scene.get("id", "Scene")))
        scenes.append({
            "scene_id": scene["id"],
            "broll": match,
            "gap_mode": bool(scene.get("gap_mode")),
            "hud": {
                "title": (
                    "ILLUSTRATIVE B-ROLL" if match
                    else str(scene.get("title", "Case file")).strip()
                ),
                "text": str(scene.get("cue", "")).strip(),
            },
        })

    sequence = [
        {"kind": "scene", **scenes[0]},
        *([{"kind": "segment", "path": str(opening_paths[0]), "opening_role": "signature_intro"}]
          if pair_id in {SIGNATURE_OPENING_ID, APPROVED_EPISODE_OPENING_ID} else [
              {"kind": "segment", "path": str(opening_paths[0]), "opening_role": "karma_intro"},
              {"kind": "segment", "path": str(opening_paths[1]), "opening_role": "justice_handoff"},
          ]),
        {"kind": "scene", **scenes[1]},
    ]
    if pair_id == APPROVED_EPISODE_OPENING_ID:
        sequence = [{"kind": "segment", "path": str(opening_paths[0]), "opening_role": "signature_intro"},
                    {"kind": "scene", **scenes[0]}, {"kind": "scene", **scenes[1]}]
    # Host analysis belongs to the case-specific blueprint, not a clock or a
    # rotating generic clip. Preserve its exact authored scene order.
    sequence.extend({"kind": "scene", **scene_plan} for scene_plan in scenes[2:])
    sequence.extend(
        {"kind": "segment", "path": str(path)}
        for path in closing_paths
    )

    all_breakins = [host_root / name for name in BREAKIN_CLIPS]
    missing_breakins = [str(path) for path in all_breakins if not path.is_file()]
    return {
        "version": "13.6",
        "episode_number": episode_number,
        "opening_pair_id": pair_id,
        "opening_position": 0 if pair_id == APPROVED_EPISODE_OPENING_ID else 1,
        "opening_notice_seconds": 0.0 if pair_id == APPROVED_EPISODE_OPENING_ID else 6.0,
        "outro_id": outro_id,
        "scenes": scenes,
        "library_root": str(root),
        "sequence": sequence,
        "segments": segments,
        "unmatched_scenes": unmatched_scenes,
        "missing_breakins": missing_breakins,
        "chapter_break_count": 0,  # No timer-driven insertions.
    }

"""Storyboards are work orders, not completed episodes. No paid APIs or rights inference."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess

from project_manager import Project
from narration import split_tts_text
from subtitles import build_project_subtitles

CLEARED = {"owned", "licensed", "public_domain", "authorized"}
VOICE_ROLES = {"narration", "voiceover"}
VISUAL_ROLES = {"video", "placeholder", "gap_mode", "production_interstitial", "opening_notice"}

def digest(text):
    safe = re.sub(r"\s*///\s*", " … ", text).strip()
    safe = re.sub(r"\bJiN-Xd\b", "Jinxed", safe, flags=re.IGNORECASE)
    return hashlib.sha256(safe.encode("utf-8")).hexdigest()

def voice_parts(project):
    return {(scene["id"], t, p, turn["speaker"]): digest(text)
            for scene in project.scenes for t, turn in enumerate(scene.get("dialogue") or [], 1)
            for p, text in enumerate(split_tts_text(turn["text"]), 1)}

def cleared(a):
    return bool(a and a.get("rights_status") in CLEARED and not a.get("local_copy_deleted")
                and Path(a.get("path") or "").is_file())

def flexible_private_runtime(project):
    info = project.case_info
    return info.get("private_review_only") is True and info.get("publication_hold") is True

def runtime_floor(project):
    # Private cuts follow available evidence; duration remains exact for media QC.
    if flexible_private_runtime(project):
        return 0
    return 0 if (project.case_info.get("urgent_short_report_approved") is True
                 and str(project.case_info.get("urgent_short_report_reason", "")).strip()) else 1800

def inspect_project(project):
    sources = {s["id"]: s for s in project.sources}
    expected = voice_parts(project)
    actual = set()
    for item in project.production_audio_timeline or project.timeline:
        if item.get("role") not in VOICE_ROLES:
            continue
        key = tuple(item.get(k) for k in ("scene_id", "turn_number", "part_number", "speaker_role"))
        asset = project.get_asset_by_id(item.get("asset_id"))
        if (key in expected and cleared(asset) and asset.get("type") == "audio"
                and asset.get("speaker_role") == key[3] and item.get("script_sha256") == expected[key]):
            actual.add(key)
    rows = []
    for scene in project.scenes:
        sid = scene["id"]
        pic = next((i for i in project.timeline if i.get("scene_id") == sid and i.get("role") in VISUAL_ROLES), {})
        asset = project.get_asset_by_id(pic.get("asset_id"))
        visual = pic.get("role") == "video" and cleared(asset) and asset.get("type") in {"image", "video"}
        if visual and asset["type"] == "video" and asset.get("duration") is not None:
            visual = float(pic.get("source_start", 0)) + float(pic["duration"]) <= float(asset["duration"]) + .05
        linked = [sources[k] for k in scene.get("source_ids", []) if k in sources]
        missing = [{"turn": k[1], "part": k[2], "speaker": k[3], "script_sha256": h}
                   for k,h in expected.items() if k[0] == sid and k not in actual]
        rows.append({"scene_id": sid, "title": scene.get("title"), "cue": scene.get("cue"),
                     "planned_seconds": scene["duration"], "visual_ready": bool(visual),
                     "source_urls": [s["url"] for s in linked],
                     "source_reviewed": bool(linked) and all(s.get("verified") for s in linked),
                     "media_leads_unverified": list(dict.fromkeys(x for s in linked for x in s.get("media_candidates", []))),
                     "missing_voice_parts": missing, "has_dialogue": any(k[0] == sid for k in expected)})
    duration = sum(float(s["duration"]) for s in project.scenes)
    from staged_documentary import estimate_seconds
    spoken_estimate = sum(estimate_seconds(s.get("dialogue") or []) for s in project.scenes)
    blockers = []
    if not rows: blockers.append("No editorial scenes.")
    if duration < runtime_floor(project): blockers.append(f"{duration/60:.1f} planned minutes; expand with sourced material or approve a concise urgent report.")
    if any(not r["source_urls"] for r in rows): blockers.append("Scene source links missing.")
    if any(not r["visual_ready"] for r in rows): blockers.append("Cleared scene visuals missing.")
    if any(r["missing_voice_parts"] or not r["has_dialogue"] for r in rows): blockers.append("Exact approved host narration missing.")
    release = list(blockers)
    if any(not r["source_reviewed"] for r in rows): release.append("Source records need verification.")
    if project.case_info.get("publication_hold"): release.append("Newsroom hold active.")
    return {"status": "draft_incomplete" if blockers else "assets_aligned_review_required",
            "planned_seconds": duration, "estimated_spoken_seconds": spoken_estimate,
            "preview_blockers": blockers, "release_blockers": release, "scenes": rows}

def write_report(project):
    report = inspect_project(project)
    path = project.root / "production_fulfillment.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)
    # A new draft receives a new unapproved manifest template; never overwrite reviewed work.
    key = hashlib.sha256(json.dumps(report["scenes"], sort_keys=True).encode()).hexdigest()[:12]
    template = project.root / f"asset_manifest_{key}.json"
    if not template.exists():
        visuals = [{"scene_id": r["scene_id"], "type":"video", "path":"",
                    "download_url":"", "media_leads_unverified":r["media_leads_unverified"],
                    "source_start":0,"rights_status":"unverified","reviewed":False}
                   for r in report["scenes"] if not r["visual_ready"]]
        voices = [{"scene_id": k[0], "turn":k[1],"part":k[2],"speaker":k[3],"script_sha256":h,
                   "path":"","rights_status":"unverified","approved_voice":False}
                  for k,h in voice_parts(project).items()]
        with template.open("x", encoding="utf-8") as stream:
            json.dump({"approved":False,"visuals":visuals,"voices":voices},stream,indent=2)
    return report

def probe(path, kind):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe: raise ValueError("Install FFmpeg/ffprobe to measure source media.")
    p = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True, timeout=30)
    data = json.loads(p.stdout)
    if not any(s.get("codec_type") == kind for s in data.get("streams", [])):
        raise ValueError(f"No {kind} stream: {path}")
    duration = float(data.get("format", {}).get("duration", 0))
    if not math.isfinite(duration) or duration <= 0: raise ValueError(f"Invalid duration: {path}")
    return duration

def manifest_media_path(project, record, directory, kind):
    """Resolve an approved local asset or explicitly authorized direct public download."""
    value = str(record.get("path") or "").strip()
    url = str(record.get("download_url") or "").strip()
    if value:
        path = Path(value).expanduser()
        return (Path(directory) / path).resolve()
    if kind not in {"video","image"} or not url or record.get("download_authorized") is not True:
        raise ValueError("Provide a local file, or a reviewed direct visual URL with download_authorized=true.")
    if not str(record.get("rights_notes") or "").strip():
        raise ValueError("Record the license or authorization for a direct download.")
    from source_research import SourceResearchEngine
    destination = project.root / "authorized_downloads" / hashlib.sha256(url.encode()).hexdigest()[:20]
    destination.mkdir(parents=True, exist_ok=True)
    existing = [p for p in destination.iterdir() if p.is_file() and not p.name.startswith(".")]
    if len(existing) == 1:
        return existing[0]
    if existing:
        raise ValueError("Multiple cached downloads; select the exact file.")
    limit = 256 * 1024 * 1024
    if shutil.disk_usage(project.root).free < 2 * limit:
        raise ValueError("Not enough free temporary disk space for download.")
    with SourceResearchEngine(cache_path=str(project.root / "research_cache.sqlite3")) as engine:
        return engine.download_media(url, destination, kind, max_bytes=limit)

def apply_manifest(project, manifest, directory):
    """Link producer-reviewed files, or explicitly authorized direct visual downloads.
    Exact script hashes are required for voices. No automatic rights inference."""
    if manifest.get("approved") is not True: raise ValueError("Manifest needs producer approval.")
    scenes = {s["id"]: s for s in project.scenes}
    expected = voice_parts(project)
    visuals, voices = {}, {}
    for m in manifest.get("visuals", []):
        sid = m["scene_id"]
        if sid not in scenes or sid in visuals or m.get("reviewed") is not True or m.get("rights_status") not in CLEARED:
            raise ValueError(f"Unknown, duplicate or unreviewed visual: {sid}")
        kind = m["type"]
        if kind not in {"video","image"}: raise ValueError("Visual must be image or video.")
        path = manifest_media_path(project, m, directory, kind)
        if not path.is_file(): raise FileNotFoundError(path)
        if kind == "image":
            from PIL import Image
            with Image.open(path) as img: img.verify()
            duration = None
        elif kind == "video": duration = probe(path, "video")
        else: raise ValueError("Visual must be image or video.")
        offset = float(m.get("source_start", 0))
        if not math.isfinite(offset) or offset < 0: raise ValueError("Invalid source start.")
        visuals[sid] = m, path, duration, offset
    for m in manifest.get("voices", []):
        k = (m["scene_id"], m["turn"], m["part"], m["speaker"])
        if (k not in expected or k in voices or expected[k] != m.get("script_sha256")
            or m.get("approved_voice") is not True or m.get("rights_status") not in CLEARED):
            raise ValueError(f"Voice identity/rights or exact script mismatch: {k}")
        path = manifest_media_path(project, m, directory, "audio")
        if not path.is_file(): raise FileNotFoundError(path)
        voices[k] = m, path, probe(path, "audio")
    if voices and set(voices) != set(expected): raise ValueError("Supply all exact voice parts together.")
    durations = {sid: max(float(scene["duration"]), sum(v[2] for k,v in voices.items() if k[0] == sid))
                 for sid, scene in scenes.items()}
    for sid, (m,path,length,offset) in visuals.items():
        if length is not None and offset + durations[sid] > length + .05:
            raise ValueError(f"Visual too short for measured scene {sid}. Use a longer reviewed clip.")
    # Apply only after validation.
    for sid,(m,path,length,offset) in visuals.items():
        a = project.add_asset(m["type"], str(path), duration=length, rights_status=m["rights_status"],
                              rights_notes=m.get("rights_notes") or "Producer-reviewed manifest.", source_url=m.get("source_url") or m.get("download_url",""),
                              attribution=m.get("attribution",""), copy_to_project=False)
        scenes[sid].update(asset_id=a["id"], source_start=offset, gap_mode=False)
    if voices:
        project.timeline = [i for i in (project.production_audio_timeline or project.timeline)
                            if i.get("role") not in VOICE_ROLES and
                            (project.get_asset_by_id(i.get("asset_id")) or {}).get("type") == "audio"]
        for sid, scene in scenes.items(): scene["duration"] = durations[sid]
    elif project.production_audio_timeline:
        project.timeline = list(project.production_audio_timeline)
    project.build_scene_timeline()
    if voices:
        cursor = 0.0
        for scene in project.scenes:
            start = cursor
            for k in sorted(k for k in voices if k[0] == scene["id"]):
                m,path,length = voices[k]
                a = project.add_asset("audio", str(path), duration=length, rights_status=m["rights_status"],
                                      speaker_role=k[3], copy_to_project=False, rights_notes="Approved exact script voice.")
                project.timeline.append({"asset_id":a["id"], "start":start, "duration":length, "source_start":0.0,
                    "role":"narration","scene_id":k[0],"turn_number":k[1],"part_number":k[2],
                    "speaker_role":k[3],"script_sha256":expected[k]})
                start += length
            cursor += float(scene["duration"])
    project.case_info.pop("jinxd_production_version", None)
    project.case_info.update(managed_newsroom=True, captions_reviewed=False)
    project.save()
    build_project_subtitles(project, str(project.root))
    return write_report(project)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("--manifest")
    args = p.parse_args()
    project = Project.load(args.project)
    if args.manifest:
        path = Path(args.manifest).expanduser().resolve()
        report = apply_manifest(project, json.loads(path.read_text()), path.parent)
    else:
        report = write_report(project)
    print(json.dumps(report, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()

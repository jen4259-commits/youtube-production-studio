#!/usr/bin/env python3
"""
JiN-Xd 5 TB Cloud-Primary Tier & Ephemeral Single-Episode Orchestrator ($0 Local + Cloud Drive)
Enforces:
  - 5 TB Google Drive as the primary store for heavy assets, tools, and enhancements
  - On-demand single-episode ephemeral pull -> produce -> SHA-256 archive -> local reclaim
  - Zero stale caching of mutable legal fields (mutable_legal_ttl_sec = 0)
  - Confidential source metadata scrubbing (FFmpeg -map_metadata -1)
  - Fail-closed Colab GPU render verification (ffprobe + SHA-256)
  - Strict zero-cost / publication_approved=False defaults
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ENGINE_DIR = Path(__file__).resolve().parent.parent
PREFERRED_CLOUD_MARKER = "GoogleDrive-jen4259@gmail.com"

CLOUD_SUBDIRS: Tuple[str, ...] = (
    "Tools_And_Enhancements",
    "Tools_And_Enhancements/bin",
    "Tools_And_Enhancements/py_packages",
    "Tools_And_Enhancements/luts",
    "Tools_And_Enhancements/materialx",
    "Tools_And_Enhancements/openusd",
    "Case_Exhibits",
    "Episode_Masters",
    "Ep_Staging_Manifests",
    "Studio_Specs",
    "Studio_Specs/Integration_Receipts",
    "colab_queue",
    "colab_finished",
    "colab_failed",
)

MUTABLE_LEGAL_KEYS = frozenset({
    "legal_status",
    "disposition",
    "verdict",
    "charges",
    "sentence",
    "appeals",
    "appeal_status",
    "retrial_status",
    "expungement_status",
    "latest_docket_update",
    "legal_outcome",
})


def _safe_episode_id(episode_id: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(episode_id or "").strip()).strip("._-")
    if not cleaned:
        raise ValueError("Valid non-empty episode_id is required.")
    return cleaned.upper()


def sha256_file(path: Path) -> str:
    """Compute SHA-256 digest of a file using streaming 1 MB chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _find_bin(name: str, extra_dirs: Iterable[Path] = ()) -> Optional[str]:
    search_parts = [str(p) for p in extra_dirs if p and p.is_dir()]
    search_parts.extend(["/opt/homebrew/bin", "/usr/local/bin"])
    current = os.environ.get("PATH", "")
    merged = os.pathsep.join([*search_parts, current]) if current else os.pathsep.join(search_parts)
    return shutil.which(name, path=merged)


def resolve_cloud_5tb_root() -> Optional[Path]:
    """Locate the mounted 5 TB Cloud Drive root, preferring jen4259@gmail.com or JINXD_CLOUD_5TB_ROOT."""
    env_override = os.environ.get("JINXD_CLOUD_5TB_ROOT", "").strip()
    if env_override:
        return Path(env_override).expanduser().resolve()

    candidates = sorted(
        Path(p) for p in glob.glob(str(Path.home() / "Library/CloudStorage/GoogleDrive-*/My Drive/JiNXd_Studio_5TB"))
    )
    if not candidates:
        return None
    for cand in candidates:
        if PREFERRED_CLOUD_MARKER in str(cand):
            return cand
    return candidates[0]


def ensure_cloud_5tb_layout(cloud_root: Path | str | None = None) -> Optional[Path]:
    """Ensure the 5 TB cloud directory structure exists without downloading existing files."""
    root = Path(cloud_root).expanduser().resolve() if cloud_root else resolve_cloud_5tb_root()
    if root is None:
        return None
    if not root.exists():
        # Refuse to silently create a fake tree on local disk when CloudStorage drive itself is unmounted
        parent = root.parent
        if "Library/CloudStorage" in str(root) and not parent.exists():
            return None
        root.mkdir(parents=True, exist_ok=True)
    for rel in CLOUD_SUBDIRS:
        (root / rel).mkdir(parents=True, exist_ok=True)
    return root


def cloud_tool_env(base_env: Optional[Dict[str, str]] = None, cloud_root: Path | str | None = None) -> Dict[str, str]:
    """Return environment mapping with 5 TB Cloud Drive bin/py_packages prepended for on-demand tool execution."""
    env = dict(os.environ if base_env is None else base_env)
    root = Path(cloud_root).expanduser().resolve() if cloud_root else resolve_cloud_5tb_root()
    path_prefix = ["/opt/homebrew/bin", "/usr/local/bin"]
    if root is not None:
        env["JINXD_CLOUD_5TB_ROOT"] = str(root)
        cloud_bin = root / "Tools_And_Enhancements" / "bin"
        cloud_py = root / "Tools_And_Enhancements" / "py_packages"
        if cloud_bin.is_dir():
            path_prefix.insert(0, str(cloud_bin))
        if cloud_py.is_dir():
            existing_pp = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = f"{cloud_py}{os.pathsep}{existing_pp}" if existing_pp else str(cloud_py)
    existing_path = env.get("PATH", "")
    env["PATH"] = f"{os.pathsep.join(path_prefix)}{os.pathsep}{existing_path}" if existing_path else os.pathsep.join(path_prefix)
    return env


def resolve_tool(name: str, cloud_root: Path | str | None = None) -> Optional[str]:
    """Resolve a CLI binary checking 5 TB Tools_And_Enhancements/bin before local Homebrew/system paths."""
    root = Path(cloud_root).expanduser().resolve() if cloud_root else resolve_cloud_5tb_root()
    extra = [root / "Tools_And_Enhancements" / "bin"] if root is not None else []
    return _find_bin(name, extra_dirs=extra)


def partition_episode_legal_state(manifest_data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Separate immutable exhibits from mutable legal status fields.
    Strips mutable legal claims from pulled staging payloads so they require live T-0 verification.
    """
    cleaned = json.loads(json.dumps(manifest_data))
    quarantined: Dict[str, Any] = {}

    case_info = cleaned.get("case_info")
    if isinstance(case_info, dict):
        for key in list(case_info.keys()):
            if key in MUTABLE_LEGAL_KEYS:
                quarantined[f"case_info.{key}"] = case_info.pop(key)
        case_info["mutable_legal_ttl_sec"] = 0
        case_info["requires_live_legal_refresh"] = True
        case_info["private_review_only"] = True
        case_info["publication_hold"] = True

    cleaned["fresh_legal_gate"] = {
        "mutable_legal_ttl_sec": 0,
        "requires_live_refresh": True,
        "quarantined_fields": sorted(quarantined.keys()),
        "cleared_at_utc": None,
    }
    return cleaned, quarantined


def pull_episode_for_production(
    episode_id: str,
    staging_root: Path | str,
    *,
    cloud_root: Path | str | None = None,
) -> Dict[str, Any]:
    """
    Pull one episode's immutable exhibits from 5 TB Cloud Case_Exhibits/<EP> into ephemeral staging.
    Never caches mutable legal dispositions; enforces publication_hold=True.
    """
    ep = _safe_episode_id(episode_id)
    root = ensure_cloud_5tb_layout(cloud_root)
    if root is None:
        remote = os.environ.get("CRUSH3D_VAULT_REMOTE", "").rstrip("/")
        if not remote or not shutil.which("rclone"):
            raise RuntimeError("Configure a mounted vault or CRUSH3D_VAULT_REMOTE with rclone.")
        source = f"{remote}/Case_Exhibits/{ep}"
        with tempfile.TemporaryDirectory(prefix="vault-pull-") as temporary:
            local_root = Path(temporary)
            incoming = local_root / "Case_Exhibits" / ep
            incoming.mkdir(parents=True)
            subprocess.run(["rclone", "copy", source, str(incoming), "--checksum"], check=True, timeout=3600)
            if not any(p.is_file() for p in incoming.rglob("*")):
                raise FileNotFoundError(f"No exhibits retrieved for {ep}")
            receipt = pull_episode_for_production(ep, staging_root, cloud_root=local_root)
            receipt["cloud_source"] = source
            receipt["transport"] = "rclone_read_only"
            (Path(receipt["ephemeral_staging_dir"]) / "EPHEMERAL_PULL_RECEIPT.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            return receipt

    cloud_ep_dir = root / "Case_Exhibits" / ep
    if not cloud_ep_dir.is_dir():
        raise FileNotFoundError(f"Cloud episode folder not found: {cloud_ep_dir}")

    stage_dir = Path(staging_root).expanduser().resolve() / ep
    stage_dir.mkdir(parents=True, exist_ok=True)

    pulled_files: List[Dict[str, Any]] = []
    quarantined_legal_keys: List[str] = []

    for src in sorted(cloud_ep_dir.rglob("*")):
        if src.is_dir() or src.name == ".DS_Store":
            continue
        rel = src.relative_to(cloud_ep_dir)
        dst = stage_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        digest = sha256_file(dst)
        if dst.name == "project.json":
            raw_json = json.loads(dst.read_text(encoding="utf-8"))
            clean_json, q_fields = partition_episode_legal_state(raw_json)
            quarantined_legal_keys.extend(sorted(q_fields.keys()))
            dst.write_text(json.dumps(clean_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            digest = sha256_file(dst)
        pulled_files.append({"relative_path": str(rel), "size_bytes": dst.stat().st_size, "sha256": digest})

    receipt = {
        "schema": "JINXD_EPHEMERAL_PULL_V1",
        "episode_id": ep,
        "pulled_at_utc": datetime.now(timezone.utc).isoformat(),
        "cloud_source": str(cloud_ep_dir),
        "ephemeral_staging_dir": str(stage_dir),
        "files_pulled": len(pulled_files),
        "files": pulled_files,
        "mutable_legal_ttl_sec": 0,
        "requires_live_legal_refresh": True,
        "quarantined_legal_keys": quarantined_legal_keys,
        "publication_approved": False,
        "private_review_only": True,
    }
    (stage_dir / "EPHEMERAL_PULL_RECEIPT.json").write_text(
        json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    manifest_copy = root / "Ep_Staging_Manifests" / f"{ep}_latest_pull.json"
    manifest_copy.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return receipt


def archive_and_reclaim_episode(
    episode_id: str,
    staging_dir: Path | str,
    master_files: Iterable[Path | str],
    *,
    cloud_root: Path | str | None = None,
    reclaim_local: bool = True,
) -> Dict[str, Any]:
    """
    Copy finished artifacts to 5 TB Episode_Masters/<EP>, verify SHA-256 digests fail-closed,
    enforce publication_approved=False, and optionally reclaim ephemeral local staging space.
    """
    ep = _safe_episode_id(episode_id)
    root = ensure_cloud_5tb_layout(cloud_root)
    if root is None:
        raise RuntimeError("5 TB Cloud Drive root unavailable; refusing to reclaim local files.")

    stage_path = Path(staging_dir).expanduser().resolve()
    dest_dir = root / "Episode_Masters" / ep
    dest_dir.mkdir(parents=True, exist_ok=True)

    archived: List[Dict[str, Any]] = []
    for item in master_files:
        src = Path(item).expanduser().resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Master artifact missing before cloud archive: {src}")
        src_sha = sha256_file(src)
        dst = dest_dir / src.name
        shutil.copy2(src, dst)
        dst_sha = sha256_file(dst)
        if dst_sha != src_sha:
            raise RuntimeError(f"FAIL-CLOSED SHA-256 mismatch archiving {src.name}: {src_sha} != {dst_sha}")
        archived.append({"filename": src.name, "cloud_path": str(dst), "sha256": dst_sha, "size_bytes": dst.stat().st_size})

    if not archived:
        raise ValueError("At least one master artifact is required for fail-closed cloud archive.")

    reclaimed = False
    if reclaim_local and stage_path.exists():
        # Guard against accidentally deleting repo root, home, or CloudStorage root itself
        if stage_path in {Path.home().resolve(), root.resolve(), ENGINE_DIR.parent.resolve(), Path("/")}:
            raise ValueError(f"Refusing unsafe reclaim on protected directory: {stage_path}")
        shutil.rmtree(stage_path)
        reclaimed = not stage_path.exists()

    receipt = {
        "schema": "JINXD_CLOUD_ARCHIVE_V1",
        "episode_id": ep,
        "archived_at_utc": datetime.now(timezone.utc).isoformat(),
        "cloud_master_dir": str(dest_dir),
        "archived_files": archived,
        "local_staging_reclaimed": reclaimed,
        "publication_approved": False,
        "private_review_only": True,
        "zero_cost_only": True,
    }
    (dest_dir / "CLOUD_ARCHIVE_RECEIPT.json").write_text(
        json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return receipt


def scrub_media_metadata(src_media: Path | str, dst_media: Path | str) -> Dict[str, Any]:
    """Strip confidential container metadata (author/GPS/device/encoder tags) using FFmpeg -map_metadata -1 (D028)."""
    src = Path(src_media).expanduser().resolve()
    dst = Path(dst_media).expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Source media not found for metadata scrub: {src}")
    ffmpeg_bin = resolve_tool("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg binary required for confidential source metadata scrub.")

    dst.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src), "-map", "0", "-map_metadata", "-1",
            "-fflags", "+bitexact", "-c", "copy", str(dst),
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not dst.is_file() or dst.stat().st_size <= 0:
        raise RuntimeError(f"Metadata scrub failed: {proc.stderr[-1000:]}")
    return {
        "status": "SCRUBBED",
        "source_sha256": sha256_file(src),
        "output": str(dst),
        "output_sha256": sha256_file(dst),
        "size_bytes": dst.stat().st_size,
    }


def generate_contact_sheet(
    video_path: Path | str,
    out_png: Path | str,
    *,
    cols: int = 4,
    rows: int = 3,
    tile_width: int = 320,
) -> Dict[str, Any]:
    """Render a compact tiled contact-sheet PNG across the timeline for rapid visual QA (#381)."""
    vid = Path(video_path).expanduser().resolve()
    png = Path(out_png).expanduser().resolve()
    if not vid.is_file():
        raise FileNotFoundError(f"Video not found for contact sheet: {vid}")
    ffmpeg_bin = resolve_tool("ffmpeg")
    ffprobe_bin = resolve_tool("ffprobe")
    if not ffmpeg_bin or not ffprobe_bin:
        raise RuntimeError("ffmpeg and ffprobe required for contact-sheet generation.")

    probe = subprocess.run(
        [ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(vid)],
        capture_output=True, text=True, check=True,
    )
    dur = max(0.5, float(json.loads(probe.stdout).get("format", {}).get("duration", 1.0) or 1.0))
    total_frames = max(1, cols * rows)
    sample_fps = max(0.2, min(10.0, total_frames / dur))

    png.parent.mkdir(parents=True, exist_ok=True)
    vf = f"fps={sample_fps:.4f},scale={tile_width}:-1:flags=lanczos,tile={cols}x{rows}"
    subprocess.run(
        [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error", "-i", str(vid), "-frames:v", "1", "-vf", vf, str(png)],
        capture_output=True, text=True, check=True,
    )
    return {
        "status": "CONTACT_SHEET_READY",
        "output_png": str(png),
        "grid": f"{cols}x{rows}",
        "duration_sec": round(dur, 3),
        "sha256": sha256_file(png),
    }


def stage_colab_gpu_job(
    episode_id: str,
    job_payload: Dict[str, Any],
    *,
    cloud_root: Path | str | None = None,
) -> Path:
    """Queue a $0 Colab GPU render job into JiNXd_Studio_5TB/colab_queue."""
    ep = _safe_episode_id(episode_id)
    root = ensure_cloud_5tb_layout(cloud_root)
    if root is None:
        raise RuntimeError("5 TB Cloud Drive root not available for Colab queue.")
    job = {
        **job_payload,
        "episode_id": ep,
        "queued_at_utc": datetime.now(timezone.utc).isoformat(),
        "paid_cloud_spend_usd": 0.0,
        "publication_approved": False,
    }
    job_path = root / "colab_queue" / f"{ep}_job.json"
    job_path.write_text(json.dumps(job, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return job_path


def verify_colab_render(receipt_json_path: Path | str, min_bytes: int = 65536) -> Dict[str, Any]:
    """Fail-closed Colab render verification using ffprobe stream validation and SHA-256 match."""
    receipt = json.loads(Path(receipt_json_path).read_text(encoding="utf-8"))
    media_path = Path(str(receipt.get("output_media_path", ""))).expanduser()
    expected_sha = str(receipt.get("output_sha256", "")).strip().lower()
    if not expected_sha:
        raise RuntimeError(f"FAIL-CLOSED: Missing output_sha256 in {receipt_json_path}")
    if not media_path.is_file() or media_path.stat().st_size < min_bytes:
        raise RuntimeError(f"FAIL-CLOSED: Missing or undersized media {media_path}")
    ffprobe_bin = resolve_tool("ffprobe")
    if not ffprobe_bin:
        raise RuntimeError("FAIL-CLOSED: ffprobe binary unavailable.")

    probe = subprocess.run(
        [ffprobe_bin, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,width,height:format=duration", "-of", "json", str(media_path)],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(probe.stdout or "{}")
    streams = info.get("streams", [])
    dur = float(info.get("format", {}).get("duration", 0.0) or 0.0)
    if not streams or dur <= 0.1:
        raise RuntimeError(f"FAIL-CLOSED: No playable video stream in {media_path}")
    actual_sha = sha256_file(media_path).lower()
    if actual_sha != expected_sha:
        raise RuntimeError(f"FAIL-CLOSED: SHA-256 mismatch! Expected {expected_sha}, got {actual_sha}")
    return {"status": "VERIFIED_MEDIA_AND_CHECKSUM", "sha256": actual_sha, "duration_sec": dur, "stream": streams[0]}


def sync_specs_to_5tb(cloud_root: Path | str | None = None, engine_dir: Path | str | None = None) -> Dict[str, Any]:
    """Sync unified specs, 400-rule tracker, and cloud tool/policy manifests into JiNXd_Studio_5TB/Studio_Specs."""
    root = ensure_cloud_5tb_layout(cloud_root)
    if root is None:
        return {"status": "cloud_5tb_unavailable", "synced": []}

    eng = Path(engine_dir).resolve() if engine_dir else ENGINE_DIR
    repo_root = eng.parent
    synced: List[str] = []
    for fn in (
        "CLOUD_100_ENHANCEMENTS_SPEC.json",
        "RETENTION_100_SPEC.json",
        "CRUSH3D_100_ASSETS_AND_PLUGINS_SPEC.json",
        "TOP_100_NETFLIX_STUDIO_SPEC.json",
        "TOP_100_LAW_CRIME_FORTUNE500_SPEC.json",
        "DEPARTMENT_100_RULES.json",
        "IMPLEMENTATION_TRACKER.json",
        "studio_config.json",
    ):
        src = eng / fn
        if src.is_file():
            dst = root / "Studio_Specs" / fn
            shutil.copy2(src, dst)
            synced.append(str(dst))

    try:
        from netflix_studio_engine.plugins.plugin_crush3d_animation_100 import stage_crush3d_vault_pack
        crush_res = stage_crush3d_vault_pack(root)
        synced.append(crush_res["setup_script"])
    except Exception:
        pass

    policy = {
        "schema": "JINXD_CLOUD_5TB_PRIMARY_POLICY_V1",
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "storage_mode": "cloud_5tb_primary_ephemeral_local",
        "cloud_5tb_root": str(root),
        "repo_root": str(repo_root),
        "keep_heavy_assets_local": False,
        "ephemeral_single_episode_staging": True,
        "reclaim_local_after_verified_archive": True,
        "mutable_legal_ttl_sec": 0,
        "zero_cost_only": True,
        "publication_approved": False,
    }
    policy_path = root / "Studio_Specs" / "cloud_storage_policy.json"
    policy_path.write_text(json.dumps(policy, indent=2) + "\n", encoding="utf-8")
    synced.append(str(policy_path))

    enh_manifest = {
        "schema": "JINXD_CLOUD_TOOLS_AND_ENHANCEMENTS_V1",
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "cloud_bin_dir": str(root / "Tools_And_Enhancements" / "bin"),
        "cloud_py_packages_dir": str(root / "Tools_And_Enhancements" / "py_packages"),
        "cloud_luts_dir": str(root / "Tools_And_Enhancements" / "luts"),
        "cloud_materialx_dir": str(root / "Tools_And_Enhancements" / "materialx"),
        "cloud_openusd_dir": str(root / "Tools_And_Enhancements" / "openusd"),
        "spec_file": str(root / "Studio_Specs" / "CLOUD_100_ENHANCEMENTS_SPEC.json"),
    }
    enh_path = root / "Tools_And_Enhancements" / "enhancements_manifest.json"
    enh_path.write_text(json.dumps(enh_manifest, indent=2) + "\n", encoding="utf-8")
    synced.append(str(enh_path))

    return {"status": "SYNCED_TO_5TB", "cloud_root": str(root), "synced_count": len(synced), "synced": synced}


def _query_gdrive_quota() -> Optional[Dict[str, Any]]:
    """Query Google Drive storage quota via sandboxed gdrive CLI when available."""
    gdrive_bin = _find_bin("gdrive")
    if not gdrive_bin:
        return None
    env = dict(os.environ)
    env.setdefault("AGY_ACCOUNT", "jen4259@gmail.com")
    try:
        proc = subprocess.run([gdrive_bin, "readonly", "quota"], env=env, capture_output=True, text=True, timeout=6)
        if proc.returncode != 0:
            return None
        used = re.search(r"Used:\s*([0-9.]+)\s*([KMGT]?B)", proc.stdout)
        limit = re.search(r"Limit:\s*([0-9.]+)\s*([KMGT]?B)", proc.stdout)
        if not used or not limit:
            return None
        return {"used": f"{used.group(1)} {used.group(2)}", "limit": f"{limit.group(1)} {limit.group(2)}"}
    except (OSError, subprocess.SubprocessError):
        return None


def cloud_tier_status(
    cloud_root: Path | str | None = None,
    *,
    include_remote_quota: bool = False,
) -> Dict[str, Any]:
    """Inspect 5 TB Cloud Drive mount, local cache volume headroom, cloud tool vault, and rule counts."""
    root = Path(cloud_root).expanduser().resolve() if cloud_root else resolve_cloud_5tb_root()
    mounted = root is not None and root.is_dir()
    local_cache_vol = None
    cloud_bins: List[str] = []
    if mounted:
        du = shutil.disk_usage(root)
        local_cache_vol = {"total_bytes": du.total, "free_bytes": du.free, "free_gb": round(du.free / 1e9, 2)}
        bin_dir = root / "Tools_And_Enhancements" / "bin"
        if bin_dir.is_dir():
            cloud_bins = sorted(p.name for p in bin_dir.iterdir() if p.is_file())

    remote_quota = _query_gdrive_quota() if (mounted and include_remote_quota) else None

    spec_path = ENGINE_DIR / "CLOUD_100_ENHANCEMENTS_SPEC.json"
    cloud_rule_count = 0
    if spec_path.is_file():
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        cloud_rule_count = sum(len(d.get("items", [])) for d in spec.get("departments", []))

    return {
        "status": "PASS" if mounted else "WARN_UNMOUNTED",
        "mode": "cloud_5tb_primary_ephemeral_local",
        "cloud_root": str(root) if root else None,
        "mounted": mounted,
        "local_cache_volume": local_cache_vol,
        "remote_cloud_quota": remote_quota,
        "cloud_tools_count": len(cloud_bins),
        "cloud_tools": cloud_bins,
        "cloud_enhancement_rules": cloud_rule_count,
        "mutable_legal_ttl_sec": 0,
        "zero_cost_only": True,
        "publication_approved": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="JiN-Xd 5 TB Cloud-Primary Asset & Enhancement Tier")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("provision-sync")
    sub.add_parser("self-test")
    args = parser.parse_args()

    if args.cmd == "status":
        print(json.dumps(cloud_tier_status(include_remote_quota=True), indent=2))
        return 0
    if args.cmd == "provision-sync":
        print(json.dumps(sync_specs_to_5tb(), indent=2))
        return 0

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        troot = Path(tmp)
        cloud_root = troot / "JiNXd_Studio_5TB"
        ensure_cloud_5tb_layout(cloud_root)
        ep_src = cloud_root / "Case_Exhibits" / "EP-207"
        ep_src.mkdir(parents=True, exist_ok=True)
        (ep_src / "project.json").write_text(json.dumps({
            "case_info": {"episode": "EP-207", "case_name": "Self Test", "verdict": "stale_cached_claim"},
            "assets": [{"id": "a1", "sha256": "abc"}],
        }), encoding="utf-8")
        pull_res = pull_episode_for_production("EP-207", troot / "local_stage", cloud_root=cloud_root)
        master = troot / "local_stage" / "EP-207" / "MASTER.txt"
        master.write_text("ok", encoding="utf-8")
        arch_res = archive_and_reclaim_episode("EP-207", troot / "local_stage" / "EP-207", [master], cloud_root=cloud_root, reclaim_local=True)
        print(json.dumps({"status": "PASS", "pull": pull_res["files_pulled"], "quarantined": pull_res["quarantined_legal_keys"], "reclaimed": arch_res["local_staging_reclaimed"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

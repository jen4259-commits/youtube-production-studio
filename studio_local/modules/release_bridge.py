#!/opt/homebrew/bin/python3
"""Bridge connecting Studio Command Center to cloud-first Colab builds, YouTube release, and social autopost."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

os.environ["PATH"] = (
    "/opt/homebrew/opt/ffmpeg-full/bin:/opt/homebrew/bin:/usr/local/bin:"
    + os.path.expanduser("~/.local/bin")
    + ":"
    + os.environ.get("PATH", "")
)

STUDIO_BASE = Path.home() / "Desktop" / "studio_local"
LIB_ROOT = Path.home() / "Desktop" / "JiN-Xd_Production_Library"
SCRIPTS_DIR = LIB_ROOT / "04_Scripts_Assemblers_And_Workflows"
TOOLKIT_DIR = LIB_ROOT / "crush_production_toolkit"
TOKEN_PATH = Path.home() / "Library" / "Application Support" / "JiN-Xd Studio" / "youtube_token.json"
DEFAULT_CHANNEL_ID = os.environ.get("JINXD_EXPECTED_CHANNEL_ID", "UCfIVSuxw-tz7ivklmKM87Sw")
DEFAULT_ARCHIVE_REMOTE = os.environ.get("JINXD_ARCHIVE_REMOTE", "gdrive5tb:JiN-Xd_Production_Library")
CLOUD_REMOTE_ROOT = "gdrive5tb:studio_5tb_workspace"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


def _resolve_client_secrets() -> Path | None:
    preferred = SCRIPTS_DIR / "youtube_client_secrets.json"
    if preferred.is_file():
        return preferred
    matches = sorted(SCRIPTS_DIR.glob("client_secret_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0] if matches else None


def check_youtube_auth() -> tuple[bool, str]:
    """Check whether youtube_token.json is valid or refreshable without opening a browser."""
    if not TOKEN_PATH.is_file():
        return False, "No YouTube token found (re-auth required)"
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
        if creds.valid:
            return True, "YouTube OAuth active"
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
            return True, "YouTube OAuth refreshed"
        return False, "YouTube token invalid (re-auth required)"
    except Exception as exc:
        msg = str(exc)
        if "invalid_grant" in msg or "expired or revoked" in msg:
            return False, "YouTube OAuth expired/revoked — click Re-Auth YT"
        return False, f"YouTube OAuth check failed: {msg[:90]}"


def reauth_youtube() -> int:
    """Run interactive Google OAuth in browser and save refreshed youtube_token.json."""
    secrets = _resolve_client_secrets()
    if not secrets:
        print(f"[ERROR] No OAuth client_secret_*.json found in {SCRIPTS_DIR}")
        return 1
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    print(f"[YT AUTH] Opening browser OAuth using {secrets.name}...")
    flow = InstalledAppFlow.from_client_secrets_file(str(secrets), SCOPES)
    creds = flow.run_local_server(port=0)
    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    yt = build("youtube", "v3", credentials=creds)
    items = yt.channels().list(part="snippet", mine=True).execute().get("items", [])
    if items:
        ch = items[0]
        print(f"[YT AUTH OK] Signed in as: {ch['snippet']['title']} ({ch['id']})")
    else:
        print("[YT AUTH OK] Token saved.")
    _refresh_tracker_snapshot()
    return 0


def check_social_configured() -> bool:
    cfg = TOOLKIT_DIR / "social_config.json"
    return cfg.is_file() and bool(os.environ.get("JINXD_SCHEDULER_KEY", "").strip())


def get_release_status() -> dict[str, Any]:
    yt_ok, yt_msg = check_youtube_auth()
    return {
        "youtube_auth_ok": yt_ok,
        "youtube_auth_message": yt_msg,
        "channel_id": DEFAULT_CHANNEL_ID,
        "archive_remote": DEFAULT_ARCHIVE_REMOTE,
        "client_secrets_found": _resolve_client_secrets() is not None,
        "social_scheduler_configured": check_social_configured(),
    }


def _refresh_tracker_snapshot() -> None:
    bridge = STUDIO_BASE / "modules" / "tracker_bridge.py"
    venv_py = STUDIO_BASE / ".venv" / "bin" / "python"
    py = str(venv_py if venv_py.is_file() else Path(sys.executable))
    if bridge.is_file():
        subprocess.run([py, str(bridge), "--refresh"], check=False)


def _resolve_ep_dir(ep_id: str) -> Path | None:
    for root_name in ("01_Episodes_Master_EP01-EP100", "01_Episodes_Master_EP101-EP200", "episodes"):
        root = LIB_ROOT / root_name
        if not root.is_dir():
            continue
        for d in sorted(root.iterdir()):
            if d.is_dir() and d.name.upper().startswith(ep_id.upper() + "_"):
                return d
    return None


def cloud_build_episode(ep_id: str, notes: str = "") -> int:
    """Bypass local 32-min source checks: stage assets to 5TB Drive and dispatch Colab GPU render job."""
    ep = ep_id.upper().strip()
    ep_dir = _resolve_ep_dir(ep)
    if ep_dir:
        raw_dir = ep_dir / "RAW_CLIPS"
        if raw_dir.is_dir():
            print(f"[CLOUD STAGE] Syncing {ep} RAW_CLIPS -> {CLOUD_REMOTE_ROOT}/assets/{ep}/...")
            subprocess.run(
                ["rclone", "copy", str(raw_dir), f"{CLOUD_REMOTE_ROOT}/assets/{ep}", "--update", "--transfers", "4"],
                check=False,
            )

    sys.path.insert(0, str(STUDIO_BASE))
    import studio_director

    job_id = studio_director.execute_autonomous_production(
        notes,
        config={"cloud_first": True, "bypass_local_source_check": True},
        voice_announce=False,
        episode_id=ep,
    )
    print(f"[CLOUD DISPATCHED] {job_id} queued on gdrive5tb:studio_5tb_workspace/render_queue/")
    return 0


def local_build_episode(ep_id: str) -> int:
    """Fallback local V13 hardened episode builder (requires >= 32m RAW_CLIPS or http URLs)."""
    ep = ep_id.upper().strip()
    ep_dir = _resolve_ep_dir(ep)
    master = (ep_dir / "FINAL_OUTPUT" / f"{ep}_Final_Master.mp4") if ep_dir else None
    if master and master.is_file() and master.stat().st_size > 10_000_000:
        print(f"[BUILD] Master already exists: {master}")
    else:
        builder = SCRIPTS_DIR / "jinxd_construction_agent_v13_hardened.py"
        if not builder.is_file():
            print(f"[ERROR] Missing episode builder: {builder}")
            return 1
        print(f"[BUILD] Running V13 hardened local builder for {ep}...")
        env = os.environ.copy()
        env["JINXD_TTS_PROVIDER"] = env.get("JINXD_TTS_PROVIDER", "auto")
        res = subprocess.run([sys.executable, str(builder), "--ep", ep, "--live", "--quality", "1080p"], env=env)
        if res.returncode != 0:
            print(f"[BUILD FAILED] Exit code {res.returncode}")
            return res.returncode

    shorts_kit = SCRIPTS_DIR / "build_day_before_shorts_kit.py"
    if shorts_kit.is_file():
        print(f"[SHORTS] Generating Shorts kit for {ep}...")
        subprocess.run([sys.executable, str(shorts_kit), "--ep", ep], check=False)

    _refresh_tracker_snapshot()
    print(f"[BUILD COMPLETE] {ep} ready.")
    return 0


def release_episode(ep_id: str) -> int:
    ep = ep_id.upper().strip()
    yt_ok, yt_msg = check_youtube_auth()
    if not yt_ok:
        print(f"[YT AUTH NEEDED] {yt_msg}")
        rc = reauth_youtube()
        if rc != 0:
            return rc

    verifier = SCRIPTS_DIR / "jinxd_verified_release.py"
    if not verifier.is_file():
        print(f"[ERROR] Missing verified release runner: {verifier}")
        return 1

    cmd = [
        sys.executable,
        str(verifier),
        "--ep",
        ep,
        "--release",
        "publish",
        "--shorts",
        "--remote",
        DEFAULT_ARCHIVE_REMOTE,
        "--channel-id",
        DEFAULT_CHANNEL_ID,
    ]
    print(f"[RELEASE] Starting verified YouTube & Shorts release for {ep}...")
    res = subprocess.run(cmd)
    _refresh_tracker_snapshot()
    return res.returncode


def social_autopost(ep_id: str) -> int:
    ep = ep_id.upper().strip()
    bridge = TOOLKIT_DIR / "crush_social_bridge.py"
    if not bridge.is_file():
        print(f"[ERROR] Missing social bridge: {bridge}")
        return 1
    res = subprocess.run([sys.executable, str(bridge), "--ep", ep])
    return res.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="JiN-Xd Cloud-First Release & Social Bridge")
    parser.add_argument("--status", action="store_true", help="Print YouTube auth & social readiness JSON")
    parser.add_argument("--reauth-youtube", action="store_true", help="Refresh YouTube OAuth token via browser")
    parser.add_argument("--cloud-build-ep", default="", help="Stage assets & dispatch EP-XX to Colab cloud queue")
    parser.add_argument("--build-ep", default="", help="Default build entrypoint (routes to cloud-build-ep)")
    parser.add_argument("--local-build-ep", default="", help="Run local V13 builder for EP-XX")
    parser.add_argument("--release-ep", default="", help="Run verified Drive archive + YouTube release for EP-XX")
    parser.add_argument("--social-ep", default="", help="Run Rumble & Shorts social bridge for EP-XX")
    args = parser.parse_args()

    if args.status:
        print(json.dumps(get_release_status(), indent=2))
        return 0
    if args.reauth_youtube:
        return reauth_youtube()
    if args.cloud_build_ep:
        return cloud_build_episode(args.cloud_build_ep)
    if args.build_ep:
        return cloud_build_episode(args.build_ep)
    if args.local_build_ep:
        return local_build_episode(args.local_build_ep)
    if args.release_ep:
        return release_episode(args.release_ep)
    if args.social_ep:
        return social_autopost(args.social_ep)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

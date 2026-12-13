"""Two-way sync between local studio_local and 5TB Google Drive Colab workspace."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

os.environ["PATH"] = (
    "/opt/homebrew/opt/ffmpeg-full/bin:/opt/homebrew/bin:/usr/local/bin:"
    + os.path.expanduser("~/.local/bin")
    + ":"
    + os.environ.get("PATH", "")
)

REMOTE_ROOT = "gdrive5tb:studio_5tb_workspace"
LOCAL_ROOT = os.path.expanduser("~/Desktop/studio_local")
LIB_ROOT = Path.home() / "Desktop" / "JiN-Xd_Production_Library"


def rclone_copy(src: str, dst: str) -> None:
    """Copy updated files via rclone without deleting existing remote/local assets."""
    subprocess.run(["rclone", "copy", src, dst, "--update", "--transfers", "4"], check=False)


def _promote_cloud_renders_to_library() -> int:
    """Copy completed EP-XX cloud renders into their FINAL_OUTPUT folder for verified release."""
    dl_dir = Path(LOCAL_ROOT) / "cloud_downloads"
    if not dl_dir.is_dir():
        return 0
    promoted = 0
    for mp4 in sorted(dl_dir.glob("*_Final_Master.mp4")):
        if mp4.stat().st_size < 100_000:
            continue
        m = re.match(r"^(EP-\d+)", mp4.name, re.I)
        if not m:
            continue
        ep_id = m.group(1).upper()
        for root_name in ("01_Episodes_Master_EP01-EP100", "01_Episodes_Master_EP101-EP200"):
            root = LIB_ROOT / root_name
            if not root.is_dir():
                continue
            for ep_dir in root.iterdir():
                if ep_dir.is_dir() and ep_dir.name.upper().startswith(ep_id + "_"):
                    final_dir = ep_dir / "FINAL_OUTPUT"
                    final_dir.mkdir(parents=True, exist_ok=True)
                    dest = final_dir / f"{ep_id}_Final_Master.mp4"
                    if not dest.is_file() or dest.stat().st_size != mp4.stat().st_size:
                        shutil.copy2(mp4, dest)
                        print(f"[SYNC PROMOTED] {mp4.name} -> {dest}")
                        promoted += 1
                    srt = dl_dir / mp4.name.replace("_Final_Master.mp4", ".srt")
                    if srt.is_file():
                        shutil.copy2(srt, final_dir / f"{ep_id}_Final_Master.srt")
                    break
    return promoted


def run_two_way_sync() -> None:
    """Sync Mac queue/scripts to 5TB Drive and pull completed Colab renders back."""
    print("[SYNC] Syncing Mac <-> 5TB Cloud Workspace...")
    rclone_copy(os.path.join(LOCAL_ROOT, "render_queue"), f"{REMOTE_ROOT}/render_queue")
    rclone_copy(os.path.join(LOCAL_ROOT, "scripts"), f"{REMOTE_ROOT}/scripts")
    rclone_copy(f"{REMOTE_ROOT}/renders_4k", os.path.join(LOCAL_ROOT, "cloud_downloads"))
    rclone_copy(f"{REMOTE_ROOT}/comfyui_out", os.path.join(LOCAL_ROOT, "cloud_downloads"))
    rclone_copy(f"{REMOTE_ROOT}/subtitles", os.path.join(LOCAL_ROOT, "cloud_downloads"))
    promoted = _promote_cloud_renders_to_library()
    if promoted:
        bridge = Path(LOCAL_ROOT) / "modules" / "tracker_bridge.py"
        venv_py = Path(LOCAL_ROOT) / ".venv" / "bin" / "python"
        if bridge.is_file() and venv_py.is_file():
            subprocess.run([str(venv_py), str(bridge), "--refresh"], check=False)
    print("[SYNC] Complete.")


if __name__ == "__main__":
    run_two_way_sync()

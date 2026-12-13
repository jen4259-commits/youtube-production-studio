import hashlib
import os
import subprocess


def run_cloud_03(
    vault_dir: str = "/content/5tb_workspace",
    video_in: str = "",
    video_out: str = "/content/5tb_workspace/protected_master.mp4",
) -> str:
    manifest = os.path.join(vault_dir, "cloud_5tb_manifest.sha256")
    with open(manifest, "w") as out:
        for root, _, files in os.walk(vault_dir):
            for name in sorted(files):
                p = os.path.join(root, name)
                with open(p, "rb") as f:
                    out.write(f"{hashlib.sha256(f.read()).hexdigest()}  {p}\n")
    if video_in and os.path.exists(video_in):
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                video_in,
                "-vf",
                "drawtext=text='5TB-CLOUD-MASTER':fontcolor=white@0.10:fontsize=20:x=40:y=40",
                "-c:a",
                "copy",
                video_out,
            ],
            check=True,
        )
    return manifest


if __name__ == "__main__":
    print("Cloud 5TB Security & Watermark ready.")

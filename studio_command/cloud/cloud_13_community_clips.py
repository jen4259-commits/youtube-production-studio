import subprocess


def run_cloud_13(
    master_mp4: str,
    start_sec: str = "00:00:15",
    duration_sec: str = "58",
    out_short: str = "/content/5tb_workspace/social/vertical_short_9x16.mp4",
) -> str:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            start_sec,
            "-t",
            duration_sec,
            "-i",
            master_mp4,
            "-vf",
            "crop=ih*9/16:ih,scale=1080:1920",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-c:a",
            "aac",
            out_short,
        ],
        check=True,
    )
    return out_short


if __name__ == "__main__":
    print("Cloud 9:16 Vertical Short Auto-Cropper ready.")

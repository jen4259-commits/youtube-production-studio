import hashlib
import os
import subprocess


def run_local_03(directory: str = ".", watermark_mp4: str = "") -> str:
    with open("local_checksums.sha256", "w") as out:
        for root, _, files in os.walk(directory):
            for name in sorted(files):
                path = os.path.join(root, name)
                with open(path, "rb") as f:
                    out.write(f"{hashlib.sha256(f.read()).hexdigest()}  {path}\n")
    if watermark_mp4 and os.path.exists(watermark_mp4):
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                watermark_mp4,
                "-vf",
                "drawtext=text='LOCAL-SCREENER':fontcolor=white@0.15:fontsize=18:x=w-tw-20:y=h-th-20",
                "-c:a",
                "copy",
                "local_watermarked.mp4",
            ],
            check=True,
        )
    return "local_checksums.sha256"


if __name__ == "__main__":
    print(run_local_03())

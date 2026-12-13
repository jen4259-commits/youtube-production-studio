import json
import os
import subprocess


def run_local_15(video_path: str = "local_watermarked.mp4") -> dict:
    qc = {"status": "PENDING_VIDEO"}
    if os.path.exists(video_path):
        res = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration,bit_rate",
                "-of",
                "json",
                video_path,
            ],
            capture_output=True,
            text=True,
        )
        qc = json.loads(res.stdout)
    report = {"cost_usd": 0.00, "paid_api_calls": 0, "qc": qc}
    with open("local_audit.json", "w") as f:
        json.dump(report, f, indent=2)
    return report


if __name__ == "__main__":
    print(run_local_15())

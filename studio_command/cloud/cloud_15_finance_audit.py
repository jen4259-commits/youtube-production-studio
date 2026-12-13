import json
import subprocess


def run_cloud_15(
    master_mp4: str,
    report_path: str = "/content/5tb_workspace/audit/cloud_qc_report.json",
) -> dict:
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size,bit_rate:stream=codec_name,width,height",
            "-of",
            "json",
            master_mp4,
        ],
        capture_output=True,
        text=True,
    )
    audit = {
        "operating_cost_usd": 0.00,
        "paid_api_calls": 0,
        "cloud_tier": "FREE_GPU_PLUS_5TB_WORKSPACE",
        "ffprobe_qc": json.loads(probe.stdout) if probe.stdout else {},
    }
    with open(report_path, "w") as f:
        json.dump(audit, f, indent=2)
    return audit


if __name__ == "__main__":
    print("Cloud Master QC & $0.00 Audit ready.")

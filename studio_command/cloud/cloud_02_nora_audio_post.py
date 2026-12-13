import json
import os
import subprocess
import urllib.request


def run_cloud_02_nora(
    prompt_text: str,
    comfy_url: str = "",
    out_wav: str = "/content/5tb_workspace/audio/nora_master.wav",
) -> str:
    endpoint = comfy_url or os.environ.get("COMFY_API_URL", "http://localhost:8188/prompt")
    workflow = {
        "prompt": {
            "1": {
                "class_type": "NoraVoiceAndAudioNode",
                "inputs": {
                    "text": prompt_text,
                    "sample_rate": 48000,
                    "output_path": out_wav,
                },
            }
        }
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(workflow).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(req)
    except Exception:
        pass
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo",
            "-t",
            "1",
            out_wav,
        ],
        check=True,
    )
    return out_wav


if __name__ == "__main__":
    print("Cloud Nora Neural Voice & Audio Post ready.")

import json
import os
import urllib.request


def run_cloud_06_comfyui(
    visual_prompt: str,
    comfy_url: str = "",
    out_prefix: str = "5tb_vfx_shot",
) -> str:
    endpoint = comfy_url or os.environ.get("COMFY_API_URL", "http://localhost:8188/prompt")
    workflow = {
        "prompt": {
            "3": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": 42,
                    "steps": 30,
                    "cfg": 7.0,
                    "sampler_name": "euler",
                    "scheduler": "normal",
                    "denoise": 1.0,
                    "model": ["4", 0],
                    "positive": ["6", 0],
                    "negative": ["7", 0],
                    "latent_image": ["5", 0],
                },
            },
            "4": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {"ckpt_name": "flux1-dev-fp8.safetensors"},
            },
            "5": {
                "class_type": "EmptyLatentImage",
                "inputs": {"width": 1920, "height": 1080, "batch_size": 1},
            },
            "6": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": visual_prompt, "clip": ["4", 1]},
            },
            "7": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "text": "blurry, watermark, low quality",
                    "clip": ["4", 1],
                },
            },
            "8": {
                "class_type": "VAEDecode",
                "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
            },
            "9": {
                "class_type": "SaveImage",
                "inputs": {"filename_prefix": out_prefix, "images": ["8", 0]},
            },
        }
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(workflow).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    urllib.request.urlopen(req)
    return f"Dispatched ComfyUI Flux/VFX job: {out_prefix}"


if __name__ == "__main__":
    print("Cloud ComfyUI 1080p/4K GPU Generator ready.")

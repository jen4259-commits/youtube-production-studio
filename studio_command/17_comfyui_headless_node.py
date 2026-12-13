#!/opt/homebrew/bin/python3
"""
17_comfyui_headless_node.py — Headless Local ComfyUI Exhibit & Colorscript Generator ($0.00 Local)
"""
from __future__ import annotations

import importlib.util
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict

_spec = importlib.util.spec_from_file_location(
    "zero_cost_enforcer",
    Path(__file__).resolve().parent / "01_zero_cost_enforcer.py",
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
CloudStorageRouter = _mod.CloudStorageRouter
safe_slug = _mod.safe_slug

COMFY_LOCAL_URL = "http://127.0.0.1:8188"


class ComfyUIHeadlessNode:
    """Dispatches deterministic locked-seed image workflows to local ComfyUI on port 8188."""

    def __init__(self, router: CloudStorageRouter) -> None:
        self.assets_dir = router.subdir("03_3D_ASSETS_USD")

    def build_workflow_graph(
        self, prompt: str, prefix: str, seed: int = 1024, checkpoint: str = "sd_xl_base_1.0.safetensors"
    ) -> Dict[str, Any]:
        return {
            "3": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": seed,
                    "steps": 20,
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
            "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": checkpoint}},
            "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 576, "batch_size": 1}},
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
            "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "blurry, watermark, deformed, lowres", "clip": ["4", 1]}},
            "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
            "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": prefix, "images": ["8", 0]}},
        }

    def queue_exhibit_render(self, title: str, visual_prompt: str, seed: int = 1024) -> Dict[str, Any]:
        slug = safe_slug(title)
        graph = self.build_workflow_graph(visual_prompt, prefix=f"exhibit_{slug}", seed=seed)
        payload = json.dumps({"prompt": graph}).encode("utf-8")
        req = urllib.request.Request(
            f"{COMFY_LOCAL_URL}/prompt",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return {
                    "status": "queued_in_local_comfyui",
                    "prompt_id": data.get("prompt_id"),
                    "seed": seed,
                    "cost_usd": 0.0,
                }
        except Exception as err:
            fallback_manifest = self.assets_dir / f"{slug}_comfy_graph.json"
            fallback_manifest.write_text(json.dumps(graph, indent=2), encoding="utf-8")
            return {
                "status": "comfyui_offline_graph_saved",
                "saved_graph": str(fallback_manifest),
                "detail": str(err),
                "cost_usd": 0.0,
            }


if __name__ == "__main__":
    node = ComfyUIHeadlessNode(CloudStorageRouter())
    ep_title = sys.argv[1] if len(sys.argv) > 1 else "Harbor Gate Evidence"
    prompt_txt = sys.argv[2] if len(sys.argv) > 2 else "moody courtroom evidence folder on oak desk, 35mm cinema lighting"
    print(json.dumps(node.queue_exhibit_render(ep_title, prompt_txt), indent=2))

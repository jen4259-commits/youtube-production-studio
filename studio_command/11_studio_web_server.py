#!/opt/homebrew/bin/python3
"""
11_studio_web_server.py — Local FastAPI Control Server & Media Streamer (:8001, $0.00 Loopback Bus)
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
STUDIO_PIN = os.environ.get("STUDIO_PIN", "jinxd2026")


def _load_mod(filename: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, BASE_DIR / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m01 = _load_mod("01_zero_cost_enforcer.py", "m01")
m10 = _load_mod("10_executive_swarm_orchestrator.py", "m10")

router_storage = m01.CloudStorageRouter()
MASTERS_DIR = router_storage.subdir("08_FINAL_MASTERS")
EXEC_DIR = router_storage.subdir("00_EXECUTIVE_COMMAND")

app = FastAPI(title="JiN-Xd Studio Command Bus (:8001)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

app.mount("/masters", StaticFiles(directory=str(MASTERS_DIR)), name="masters")
app.mount("/executive", StaticFiles(directory=str(EXEC_DIR)), name="executive")


class EpisodeTrigger(BaseModel):
    title: str
    premise_or_transcript: str
    public_comments: Optional[List[str]] = None


@app.get("/status")
async def studio_status() -> Dict[str, Any]:
    return {
        "engine": "JiN-Xd Autonomous Studio Command (:8001)",
        **router_storage.health_report(),
    }


@app.post("/produce")
async def trigger_episode(
    req: EpisodeTrigger,
    background_tasks: BackgroundTasks,
    x_studio_pin: Optional[str] = Header(default=None, alias="X-Studio-Pin"),
) -> Dict[str, Any]:
    if x_studio_pin != STUDIO_PIN:
        raise HTTPException(status_code=401, detail="Invalid X-Studio-Pin")
    slug = m01.safe_slug(req.title)
    background_tasks.add_task(
        m10.run_full_studio_pipeline,
        req.title,
        req.premise_or_transcript,
        req.public_comments or [],
    )
    return {
        "status": "dispatched",
        "episode_slug": slug,
        "cost_usd": 0.0,
        "masters_folder": str(MASTERS_DIR),
    }


@app.get("/masters-list")
async def list_delivered_masters() -> Dict[str, Any]:
    files = sorted([f.name for f in MASTERS_DIR.iterdir() if f.is_file()])
    return {
        "count": len(files),
        "files": [{"name": name, "url": f"/masters/{name}"} for name in files],
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001)

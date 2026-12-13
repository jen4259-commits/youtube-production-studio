#!/usr/bin/env python3
"""
ToonForge Mac Studio Bridge (studio_bridge.py)
Hardened Local-First FastAPI + WebSocket Companion for Apple Silicon Macs.
Connects Lovable.dev / Local Web Studio (http://localhost:8000) to:
- Mac Filesystem + Strict Naming Convention & SHA-256 Manifest
- Headless Blender 4.x/5.x (Cycles Metal GPU + EEVEE + SVG-to-3D + OpenUSD)
- FFmpeg Assembly (PNG Sequences, ProRes 4444/WebM Alpha, -14 LUFS, Contact Sheets, Burn-in Timecode)
- Rhubarb Lip-Sync & Whisper / faster-whisper Transcript Hooks
- Watchdog Auto-Importer, Caffeinate Sleep Lock, osascript Notifications, 8GB/16GB Memory Guardrails
- Local Ollama & ComfyUI Webhooks, Procedural PBR Texture Synthesis, Modular /plugins Registry
- Crash-Resumable Priority Batch Render Queue, Production Bible ZIP & Standalone HTML Player Exporter
"""
from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import uuid
import wave
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
import numpy as np
import psutil
from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from PIL import Image
from pydantic import BaseModel, Field
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

# ---------------------------------------------------------------------------
# 1. Studio Workspace Layout & Hardened Configuration
# ---------------------------------------------------------------------------
STUDIO_ROOT = Path(os.environ.get("STUDIO_ROOT", Path.cwd() / "studio_workspace")).resolve()
DIRS = {
    "projects": STUDIO_ROOT / "projects",
    "assets": STUDIO_ROOT / "assets",
    "proxies": STUDIO_ROOT / "proxies",
    "watch_import": STUDIO_ROOT / "watch_import",
    "renders": STUDIO_ROOT / "renders",
    "frames": STUDIO_ROOT / "frames",
    "audio": STUDIO_ROOT / "audio",
    "plugins": Path(__file__).resolve().parent / "plugins",
    "backups": STUDIO_ROOT / "backups",
    "exports": STUDIO_ROOT / "exports",
}
for d in DIRS.values():
    d.mkdir(parents=True, exist_ok=True)

MANIFEST_PATH = STUDIO_ROOT / "manifest.json"
QUEUE_PATH = STUDIO_ROOT / "render_queue.json"
TELEMETRY_PATH = STUDIO_ROOT / "telemetry.jsonl"
SYNC_MIRROR_DIR = os.environ.get("STUDIO_SYNC_MIRROR", "")

#Strict Studio Naming Convention: PROJ_SEQ_SHOT_DEPT_VER.ext
NAMING_REGEX = re.compile(
    r"^[A-Z0-9]{2,8}_[A-Z0-9]{2,8}_SH[0-9]{3,4}_(MODEL|RIG|ANIM|FX|LIGHT|COMP|AUDIO|RENDER)_v[0-9]{3}\.[a-zA-Z0-9]+$"
)

COMFYUI_URL = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_studio_path(rel_or_abs: str, base: Path = STUDIO_ROOT) -> Path:
    """Prevents directory traversal outside STUDIO_ROOT."""
    candidate = Path(rel_or_abs)
    resolved = candidate.resolve() if candidate.is_absolute() else (base / candidate).resolve()
    if resolved != STUDIO_ROOT and STUDIO_ROOT not in resolved.parents:
        raise HTTPException(status_code=403, detail="Path escapes STUDIO_ROOT jail.")
    return resolved


def find_binary(candidates: List[str], env_var: str = "") -> Optional[str]:
    if env_var and os.environ.get(env_var) and os.path.isfile(os.environ[env_var]):
        return os.environ[env_var]
    for c in candidates:
        if os.path.isfile(c):
            return c
        found = shutil.which(c)
        if found:
            return found
    return None


def get_tool_paths() -> Dict[str, Optional[str]]:
    return {
        "blender": find_binary(
            [
                "/Applications/Blender.app/Contents/MacOS/Blender",
                "blender",
            ],
            "BLENDER_BIN",
        ),
        "ffmpeg": find_binary(["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "ffmpeg"], "FFMPEG_BIN"),
        "ffprobe": find_binary(["/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe", "ffprobe"]),
        "rhubarb": find_binary(["/opt/homebrew/bin/rhubarb", str(STUDIO_ROOT / "bin/rhubarb"), "rhubarb"], "RHUBARB_BIN"),
        "whisper_cli": find_binary(["/opt/homebrew/bin/whisper-cli", "whisper-cli", "whisper-cpp"], "WHISPER_BIN"),
        "usdcat": find_binary(["/opt/homebrew/bin/usdcat", "usdcat"]),
        "usdzip": find_binary(["/opt/homebrew/bin/usdzip", "usdzip"]),
        "realesrgan": find_binary(["/opt/homebrew/bin/realesrgan-ncnn-vulkan", "realesrgan-ncnn-vulkan", "waifu2x-ncnn-vulkan"]),
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def notify_macos(title: str, message: str) -> None:
    """macOS Notification Center alert via osascript (no shell injection)."""
    if sys.platform != "darwin":
        return
    clean_t = title.replace('"', "'")[:80]
    clean_m = message.replace('"', "'")[:180]
    script = f'display notification "{clean_m}" with title "{clean_t}" sound name "Glass"'
    subprocess.run(["osascript", "-e", script], check=False, capture_output=True)


def run_caffeinated(argv: List[str], timeout: int = 3600) -> subprocess.CompletedProcess:
    """Wraps heavy Mac subprocesses in caffeinate -dimsu so Apple Silicon never sleeps."""
    cmd = ["caffeinate", "-dimsu", *argv] if sys.platform == "darwin" and shutil.which("caffeinate") else argv
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def get_system_guardrails() -> Dict[str, Any]:
    vm = psutil.virtual_memory()
    disk = shutil.disk_usage(STUDIO_ROOT)
    total_gb = round(vm.total / (1024**3), 2)
    avail_gb = round(vm.available / (1024**3), 2)
    free_disk_gb = round(disk.free / (1024**3), 2)
    cpu_pct = psutil.cpu_percent(interval=0.1)

    # Guardrail profile for 8GB / 16GB Macs
    low_ram_mode = total_gb <= 9.0 or avail_gb < 2.2
    pressure = "critical" if avail_gb < 1.1 else ("elevated" if avail_gb < 2.4 else "nominal")
    return {
        "total_ram_gb": total_gb,
        "available_ram_gb": avail_gb,
        "ram_used_percent": vm.percent,
        "free_disk_gb": free_disk_gb,
        "cpu_percent": cpu_pct,
        "memory_pressure": pressure,
        "low_ram_guardrail": low_ram_mode,
        "recommended_blender_threads": 3 if low_ram_mode else max(4, (os.cpu_count() or 6) - 2),
        "recommended_max_resolution": [1920, 1080] if low_ram_mode else [3840, 2160],
    }


def log_telemetry(event: str, duration_ms: float, meta: Optional[Dict[str, Any]] = None) -> None:
    entry = {
        "ts": now_iso(),
        "event": event,
        "duration_ms": round(duration_ms, 2),
        "ram_used_pct": psutil.virtual_memory().percent,
        "meta": meta or {},
    }
    with TELEMETRY_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


# ---------------------------------------------------------------------------
# 2. Manifest Tracker & WebSocket Hub
# ---------------------------------------------------------------------------
manifest_lock = threading.Lock()


def load_manifest() -> Dict[str, Any]:
    if MANIFEST_PATH.is_file():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"assets": {}, "updated_at": now_iso()}


def register_asset_in_manifest(
    path: Path,
    kind: str,
    color_space: str = "sRGB",
    proxy_path: Optional[Path] = None,
) -> Dict[str, Any]:
    rel = str(path.relative_to(STUDIO_ROOT))
    digest = sha256_file(path)
    record = {
        "path": rel,
        "filename": path.name,
        "kind": kind,
        "sha256": digest,
        "size_bytes": path.stat().st_size,
        "color_space": color_space,
        "proxy_path": str(proxy_path.relative_to(STUDIO_ROOT)) if proxy_path and proxy_path.exists() else None,
        "naming_compliant": bool(NAMING_REGEX.match(path.name)),
        "updated_at": now_iso(),
    }
    with manifest_lock:
        m = load_manifest()
        m["assets"][rel] = record
        m["updated_at"] = now_iso()
        tmp = MANIFEST_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(m, indent=2), encoding="utf-8")
        tmp.replace(MANIFEST_PATH)
    return record


class WebSocketHub:
    def __init__(self) -> None:
        self.clients: List[WebSocket] = []
        self.loop: Optional[asyncio.AbstractEventLoop] = None

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.clients:
            self.clients.remove(ws)

    async def broadcast(self, event: str, payload: Dict[str, Any]) -> None:
        dead: List[WebSocket] = []
        msg = json.dumps({"event": event, "payload": payload, "ts": now_iso()})
        for ws in list(self.clients):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    def broadcast_threadsafe(self, event: str, payload: Dict[str, Any]) -> None:
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.broadcast(event, payload), self.loop)


ws_hub = WebSocketHub()


class StudioWatchHandler(FileSystemEventHandler):
    """Watchdog handler auto-importing new models/textures dropped into watch_import."""

    SUPPORTED = {".glb", ".gltf", ".usd", ".usdz", ".usda", ".png", ".jpg", ".jpeg", ".wav", ".mp3", ".svg", ".blend"}

    def on_created(self, event) -> None:
        if event.is_directory:
            return
        src = Path(event.src_path)
        if src.suffix.lower() not in self.SUPPORTED or src.name.startswith("."):
            return
        time.sleep(0.25)  # wait for file write flush
        if not src.exists():
            return
        dest = DIRS["assets"] / src.name
        if dest.exists():
            dest = DIRS["assets"] / f"{src.stem}_{int(time.time())}{src.suffix}"
        shutil.copy2(src, dest)
        rec = register_asset_in_manifest(dest, kind=dest.suffix.lstrip("."))
        ws_hub.broadcast_threadsafe("watch_import", rec)


# ---------------------------------------------------------------------------
# 3. Crash-Resumable Priority Batch Render Queue
# ---------------------------------------------------------------------------
queue_lock = threading.Lock()
queue_worker_event = threading.Event()


def load_queue() -> List[Dict[str, Any]]:
    if QUEUE_PATH.is_file():
        return json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
    return []


def save_queue(items: List[Dict[str, Any]]) -> None:
    tmp = QUEUE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, indent=2), encoding="utf-8")
    tmp.replace(QUEUE_PATH)


def recover_interrupted_jobs() -> None:
    with queue_lock:
        items = load_queue()
        changed = False
        for item in items:
            if item.get("status") == "running":
                item["status"] = "queued"
                item["recovered_after_crash"] = True
                changed = True
        if changed:
            save_queue(items)


def execute_render_job(job: Dict[str, Any]) -> Dict[str, Any]:
    t0 = time.perf_counter()
    guard = get_system_guardrails()
    if guard["memory_pressure"] == "critical":
        raise RuntimeError("Critical macOS memory pressure (<1.1 GB free). Close heavy apps before rendering.")

    tools = get_tool_paths()
    kind = job["kind"]
    params = job["params"]

    if kind == "blender_render":
        blender = tools["blender"]
        if not blender:
            raise RuntimeError("Blender CLI not found on Mac.")
        blend_path = safe_studio_path(params["blend_file"])
        out_dir = DIRS["renders"] / job["id"]
        out_dir.mkdir(parents=True, exist_ok=True)
        py_script = out_dir / "bridge_render.py"

        # Auto-unload Ollama models to free unified Apple Silicon RAM
        try:
            httpx.post(f"{OLLAMA_URL}/api/generate", json={"model": params.get("unload_model", "qwen3"), "keep_alive": 0}, timeout=1.5)
        except Exception:
            pass

        width, height = params.get("resolution", guard["recommended_max_resolution"])
        if guard["low_ram_guardrail"] and width > 1920:
            width, height = 1920, 1080  # 8GB Mac thermal & OOM safety clamp

        passes = params.get("passes", ["beauty"])
        engine = params.get("engine", "CYCLES_METAL")
        samples = int(params.get("samples", 24 if guard["low_ram_guardrail"] else 64))
        fps = int(params.get("fps", 24))

        script_code = f"""
import bpy
scene = bpy.context.scene
scene.render.resolution_x = {int(width)}
scene.render.resolution_y = {int(height)}
scene.render.resolution_percentage = 100
scene.render.fps = {fps}
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = {json.dumps(str(out_dir / 'frame_'))}
if {json.dumps(engine)} == 'CYCLES_METAL':
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == 'METAL')
    scene.cycles.device = 'GPU'
    scene.cycles.samples = {samples}
    scene.cycles.use_denoising = True
else:
    engines = {{e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items}}
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else 'BLENDER_EEVEE'

vl = bpy.context.view_layer
if 'depth' in {json.dumps(passes)}: vl.use_pass_z = True
if 'normal' in {json.dumps(passes)}: vl.use_pass_normal = True

if {json.dumps(bool(params.get('still', False)))}:
    scene.render.filepath = {json.dumps(str(out_dir / 'still.png'))}
    bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
"""
        py_script.write_text(script_code, encoding="utf-8")
        threads = str(guard["recommended_blender_threads"])
        proc = run_caffeinated([blender, "-b", str(blend_path), "-t", threads, "--python-exit-code", "1", "-P", str(py_script)])
        if proc.returncode != 0:
            raise RuntimeError(f"Blender failed: {proc.stderr[-600:] or proc.stdout[-600:]}")
        notify_macos("ToonForge Mac Bridge", f"Blender render complete: {job['id']}")
        log_telemetry("blender_render", (time.perf_counter() - t0) * 1000, {"job_id": job["id"], "engine": engine})
        return {"output_dir": str(out_dir.relative_to(STUDIO_ROOT))}

    raise RuntimeError(f"Unknown queue job kind: {kind}")


def queue_worker_loop() -> None:
    while True:
        job_to_run: Optional[Dict[str, Any]] = None
        with queue_lock:
            items = load_queue()
            queued = [j for j in items if j.get("status") == "queued"]
            queued.sort(key=lambda x: (-int(x.get("priority", 5)), x.get("created_at", "")))
            if queued:
                job_to_run = queued[0]
                job_to_run["status"] = "running"
                job_to_run["started_at"] = now_iso()
                save_queue(items)

        if not job_to_run:
            queue_worker_event.wait(timeout=2.0)
            queue_worker_event.clear()
            continue

        ws_hub.broadcast_threadsafe("queue_update", job_to_run)
        try:
            result = execute_render_job(job_to_run)
            with queue_lock:
                items = load_queue()
                for it in items:
                    if it["id"] == job_to_run["id"]:
                        it["status"] = "done"
                        it["finished_at"] = now_iso()
                        it["result"] = result
                        job_to_run = it
                save_queue(items)
        except Exception as exc:
            with queue_lock:
                items = load_queue()
                for it in items:
                    if it["id"] == job_to_run["id"]:
                        it["status"] = "error"
                        it["finished_at"] = now_iso()
                        it["error"] = str(exc)
                        job_to_run = it
                save_queue(items)
        ws_hub.broadcast_threadsafe("queue_update", job_to_run)


# ---------------------------------------------------------------------------
# 4. FastAPI Lifecycle & App
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(_app: FastAPI):
    ws_hub.loop = asyncio.get_running_loop()
    recover_interrupted_jobs()
    observer = Observer()
    observer.schedule(StudioWatchHandler(), str(DIRS["watch_import"]), recursive=False)
    observer.start()
    worker = threading.Thread(target=queue_worker_loop, daemon=True)
    worker.start()
    try:
        yield
    finally:
        observer.stop()
        observer.join(timeout=2)


app = FastAPI(title="ToonForge Mac Studio Bridge", version="1.0.0", lifespan=lifespan)

# Hardened CORS allowing Lovable.dev, Vercel, Cloudflare Pages, and Localhost
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:8080",
        "http://127.0.0.1:5173",
        "https://lovable.dev",
    ],
    allow_origin_regex=r"^https://([a-zA-Z0-9-]+\.)*(lovable\.app|lovableproject\.com|vercel\.app|pages\.dev)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# 5. Request Schemas
# ---------------------------------------------------------------------------
class ProjectSaveReq(BaseModel):
    project_id: str
    shot_status: str = "BLOCKING"  # QUEUED | BLOCKING | SPLINING | LIGHTING | FINAL
    data: Dict[str, Any]


class NamingCheckReq(BaseModel):
    filename: str


class VideoAssembleReq(BaseModel):
    frames_dir: str
    output_name: str = "output.mp4"
    fps: int = 24
    resolution: str = "1080p"  # 4k | 1080p | 9:16 | 1:1
    codec: str = "h264"        # h264 | hevc | prores4444 | webm_alpha
    audio_path: Optional[str] = None
    normalize_lufs: bool = True
    burn_in_text: Optional[str] = None


class EnqueueBlenderReq(BaseModel):
    blend_file: str
    engine: str = "CYCLES_METAL"
    samples: int = 24
    fps: int = 24
    resolution: List[int] = Field(default_factory=lambda: [1920, 1080])
    passes: List[str] = Field(default_factory=lambda: ["beauty"])
    still: bool = False
    priority: int = 5


class SvgExtrudeReq(BaseModel):
    svg_content: str
    name: str = "logo_3d"
    extrude_depth: float = 0.08
    bevel_depth: float = 0.015


class OllamaReq(BaseModel):
    model: str = "qwen3:4b"
    prompt: str
    system: str = "You are a Pixar/ILM technical director assistant. Return clean structured output."


class ComfyReq(BaseModel):
    workflow: Dict[str, Any]


class PortableHtmlReq(BaseModel):
    title: str = "ToonForge Portable 3D Player"
    glb_asset_path: str


# ---------------------------------------------------------------------------
# 6. Core Health, Guardrails, Naming & Manifest Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def api_health() -> Dict[str, Any]:
    return {
        "status": "online",
        "studio_root": str(STUDIO_ROOT),
        "tools": get_tool_paths(),
        "guardrails": get_system_guardrails(),
        "time": now_iso(),
    }


@app.post("/api/naming/validate")
def api_validate_naming(req: NamingCheckReq) -> Dict[str, Any]:
    ok = bool(NAMING_REGEX.match(req.filename))
    return {
        "filename": req.filename,
        "valid": ok,
        "expected_pattern": "PROJ_SEQ_SHOT_DEPT_VER.ext (e.g. FILM_SQ01_SH010_ANIM_v001.glb)",
    }


@app.get("/api/manifest")
def api_get_manifest() -> Dict[str, Any]:
    return load_manifest()


@app.post("/api/assets/upload")
async def api_upload_asset(file: UploadFile = File(...), color_space: str = "sRGB") -> Dict[str, Any]:
    safe_name = Path(file.filename or f"asset_{uuid.uuid4().hex[:6]}.bin").name
    dest = DIRS["assets"] / safe_name
    raw = await file.read()
    dest.write_bytes(raw)
    rec = register_asset_in_manifest(dest, kind=dest.suffix.lstrip("."), color_space=color_space)
    return rec


@app.get("/api/files/{subpath:path}")
def api_serve_file(subpath: str):
    target = safe_studio_path(subpath)
    if not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(target)


# ---------------------------------------------------------------------------
# 7. Project Serialization, Snapshots & Backup / Mirroring
# ---------------------------------------------------------------------------
@app.post("/api/projects/save")
def api_save_project(req: ProjectSaveReq) -> Dict[str, Any]:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", req.project_id)
    proj_dir = DIRS["projects"] / safe_id
    proj_dir.mkdir(parents=True, exist_ok=True)
    snap_dir = proj_dir / "snapshots"
    snap_dir.mkdir(exist_ok=True)

    payload = {
        "project_id": safe_id,
        "shot_status": req.shot_status,
        "updated_at": now_iso(),
        "data": req.data,
    }
    main_file = proj_dir / "project.json"
    tmp = proj_dir / "project.tmp"
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(main_file)

    snap_file = snap_dir / f"snap_{int(time.time())}.json"
    snap_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"saved": str(main_file.relative_to(STUDIO_ROOT)), "snapshot": snap_file.name}


@app.post("/api/backup/milestone")
def api_milestone_backup(message: str = "Milestone save") -> Dict[str, Any]:
    results: Dict[str, Any] = {"timestamp": now_iso()}
    if (STUDIO_ROOT / ".git").exists() and shutil.which("git"):
        subprocess.run(["git", "-C", str(STUDIO_ROOT), "add", "-A"], check=False)
        proc = subprocess.run(["git", "-C", str(STUDIO_ROOT), "commit", "-m", message], capture_output=True, text=True)
        results["git_commit"] = proc.stdout.strip() or proc.stderr.strip()
    if SYNC_MIRROR_DIR:
        mirror = Path(SYNC_MIRROR_DIR).expanduser()
        mirror.mkdir(parents=True, exist_ok=True)
        dest = mirror / f"ToonForge_Backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        shutil.copytree(DIRS["projects"], dest / "projects", dirs_exist_ok=True)
        shutil.copytree(DIRS["renders"], dest / "renders", dirs_exist_ok=True)
        results["sync_mirror"] = str(dest)
    return results


# ---------------------------------------------------------------------------
# 8. Audio, Rhubarb Lip-Sync, Whisper Transcript & -14 LUFS Normalization
# ---------------------------------------------------------------------------
@app.post("/api/audio/lipsync")
async def api_audio_lipsync(file: UploadFile = File(...), fps: int = 24) -> Dict[str, Any]:
    wav_path = DIRS["audio"] / f"sync_{uuid.uuid4().hex[:8]}.wav"
    raw_in = DIRS["audio"] / f"raw_{uuid.uuid4().hex[:8]}_{Path(file.filename or 'in.wav').name}"
    raw_in.write_bytes(await file.read())

    ffmpeg = get_tool_paths()["ffmpeg"]
    if ffmpeg and raw_in.suffix.lower() != ".wav":
        subprocess.run([ffmpeg, "-nostdin", "-y", "-v", "error", "-i", str(raw_in), "-ar", "24000", "-ac", "1", str(wav_path)], check=True)
    else:
        wav_path = raw_in

    rhubarb = get_tool_paths()["rhubarb"]
    if rhubarb:
        cue_json = wav_path.with_suffix(".rhubarb.json")
        subprocess.run([rhubarb, "-f", "json", "-o", str(cue_json), str(wav_path)], check=True)
        cues = json.loads(cue_json.read_text(encoding="utf-8")).get("mouthCues", [])
        return {"method": "rhubarb_cli", "mouthCues": cues}

    # Pure-Python fallback envelope visemes if Rhubarb binary is absent
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
    samples = struct.unpack(f"<{len(frames) // 2}h", frames)
    hop = max(1, sr // fps)
    cues = []
    for f_idx in range(0, len(samples), hop):
        chunk = samples[f_idx : f_idx + hop]
        rms = math.sqrt(sum(s * s for s in chunk) / max(1, len(chunk))) / 32768.0
        code = "X" if rms < 0.03 else ("B" if rms < 0.14 else ("C" if rms < 0.3 else "D"))
        t0 = round(f_idx / sr, 3)
        cues.append({"start": t0, "end": round(t0 + 1 / fps, 3), "value": code})
    return {"method": "python_envelope_fallback", "mouthCues": cues}


@app.post("/api/audio/transcribe")
async def api_audio_transcribe(file: UploadFile = File(...)) -> Dict[str, Any]:
    in_path = DIRS["audio"] / f"tr_{uuid.uuid4().hex[:8]}_{Path(file.filename or 'audio.wav').name}"
    in_path.write_bytes(await file.read())
    whisper_cli = get_tool_paths()["whisper_cli"]
    if whisper_cli:
        proc = subprocess.run([whisper_cli, "-f", str(in_path), "-oj"], capture_output=True, text=True)
        return {"engine": "whisper.cpp", "stdout": proc.stdout, "stderr": proc.stderr}
    try:
        from faster_whisper import WhisperModel  # type: ignore
        model = WhisperModel("base.en", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(in_path))
        return {"engine": "faster-whisper", "segments": [{"start": s.start, "end": s.end, "text": s.text} for s in segments]}
    except ImportError:
        return {"engine": "unavailable", "detail": "Install faster-whisper or whisper-cpp (`brew install whisper-cpp`) to enable local transcription."}


# ---------------------------------------------------------------------------
# 9. Video Assembly, Contact Sheet, Real-ESRGAN Upscaling & OpenUSD
# ---------------------------------------------------------------------------
@app.post("/api/video/assemble")
def api_assemble_video(req: VideoAssembleReq) -> Dict[str, Any]:
    t0 = time.perf_counter()
    ffmpeg = get_tool_paths()["ffmpeg"]
    if not ffmpeg:
        raise HTTPException(status_code=500, detail="ffmpeg not found (`brew install ffmpeg`)")

    frames_dir = safe_studio_path(req.frames_dir)
    out_file = DIRS["renders"] / Path(req.output_name).name

    res_map = {"4k": "3840:2160", "1080p": "1920:1080", "9:16": "1080:1920", "1:1": "1080:1080"}
    target_wh = res_map.get(req.resolution, "1920:1080")
    vf_parts = [f"scale={target_wh}:force_original_aspect_ratio=decrease,pad={target_wh}:(ow-iw)/2:(oh-ih)/2,setsar=1"]

    if req.burn_in_text:
        safe_txt = req.burn_in_text.replace(":", r"\:").replace("'", "")
        vf_parts.append(f"drawtext=text='{safe_txt} | Frame %{{n}}':x=24:y=24:fontsize=24:fontcolor=white:box=1:boxcolor=black@0.6")

    args = [ffmpeg, "-nostdin", "-y", "-framerate", str(req.fps), "-i", str(frames_dir / "frame_%04d.png")]

    if req.audio_path:
        aud = safe_studio_path(req.audio_path)
        args += ["-i", str(aud)]
        if req.normalize_lufs:
            args += ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11"]
        args += ["-c:a", "aac", "-b:a", "192k", "-shortest"]

    args += ["-vf", ",".join(vf_parts)]
    if req.codec == "prores4444":
        args += ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
    elif req.codec == "webm_alpha":
        args += ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p"]
    elif req.codec == "hevc":
        args += ["-c:v", "hevc_videotoolbox" if sys.platform == "darwin" else "libx265", "-pix_fmt", "yuv420p"]
    else:
        args += ["-c:v", "h264_videotoolbox" if sys.platform == "darwin" else "libx264", "-b:v", "8M", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]

    args.append(str(out_file))
    proc = run_caffeinated(args)
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=proc.stderr[-500:])

    rec = register_asset_in_manifest(out_file, kind="video", color_space="Rec.709")
    log_telemetry("video_assemble", (time.perf_counter() - t0) * 1000, {"codec": req.codec})
    notify_macos("ToonForge Video Export", f"Finished {out_file.name}")
    return rec


@app.post("/api/video/contact-sheet")
def api_contact_sheet(video_rel_path: str, cols: int = 4, rows: int = 4) -> Dict[str, Any]:
    ffmpeg = get_tool_paths()["ffmpeg"]
    if not ffmpeg:
        raise HTTPException(status_code=500, detail="ffmpeg missing")
    vid = safe_studio_path(video_rel_path)
    out = DIRS["exports"] / f"{vid.stem}_contact_sheet.jpg"
    subprocess.run(
        [ffmpeg, "-nostdin", "-y", "-i", str(vid), "-vf", f"select=not(mod(n\\,12)),scale=480:-1,tile={cols}x{rows}", "-frames:v", "1", str(out)],
        check=True,
    )
    return {"contact_sheet": str(out.relative_to(STUDIO_ROOT))}


@app.post("/api/video/upscale")
def api_upscale(image_rel_path: str, scale: int = 2) -> Dict[str, Any]:
    tool = get_tool_paths()["realesrgan"]
    src = safe_studio_path(image_rel_path)
    out = DIRS["exports"] / f"{src.stem}_x{scale}.png"
    if not tool:
        return {"status": "skipped", "detail": "Real-ESRGAN CLI not installed; install realesrgan-ncnn-vulkan to enable local AI upscaling."}
    run_caffeinated([tool, "-i", str(src), "-o", str(out), "-s", str(scale)])
    return {"upscaled": str(out.relative_to(STUDIO_ROOT))}


@app.post("/api/usd/package")
def api_usd_package(source_rel_path: str) -> Dict[str, Any]:
    src = safe_studio_path(source_rel_path)
    tools = get_tool_paths()
    out_usdz = DIRS["exports"] / f"{src.stem}.usdz"
    if tools["usdzip"] and src.suffix.lower() in {".usd", ".usda", ".usdc"}:
        subprocess.run([tools["usdzip"], str(out_usdz), str(src)], check=True)
        return {"usdz": str(out_usdz.relative_to(STUDIO_ROOT))}
    if tools["blender"]:
        script = DIRS["exports"] / f"usd_{uuid.uuid4().hex[:6]}.py"
        script.write_text(
            f"import bpy\nbpy.ops.wm.read_factory_settings(use_empty=True)\n"
            f"if {json.dumps(src.suffix.lower())} in ('.glb', '.gltf'): bpy.ops.import_scene.gltf(filepath={json.dumps(str(src))})\n"
            f"bpy.ops.wm.usd_export(filepath={json.dumps(str(out_usdz))})\n",
            encoding="utf-8",
        )
        subprocess.run([tools["blender"], "-b", "-P", str(script)], check=True)
        return {"usdz": str(out_usdz.relative_to(STUDIO_ROOT))}
    raise HTTPException(status_code=400, detail="Requires usdzip or Blender CLI for OpenUSD conversion.")


# ---------------------------------------------------------------------------
# 10. Blender Queue, SVG-to-3D Extrusion, Procedural PBR, Ollama & ComfyUI
# ---------------------------------------------------------------------------
@app.get("/api/queue")
def api_list_queue() -> List[Dict[str, Any]]:
    with queue_lock:
        return load_queue()


@app.post("/api/queue/enqueue")
def api_enqueue_blender(req: EnqueueBlenderReq) -> Dict[str, Any]:
    safe_studio_path(req.blend_file)  # verify inside studio root
    job = {
        "id": f"job_{uuid.uuid4().hex[:8]}",
        "kind": "blender_render",
        "priority": req.priority,
        "status": "queued",
        "created_at": now_iso(),
        "params": req.model_dump(),
    }
    with queue_lock:
        items = load_queue()
        items.append(job)
        save_queue(items)
    queue_worker_event.set()
    return job


@app.post("/api/blender/extrude-svg")
def api_extrude_svg(req: SvgExtrudeReq) -> Dict[str, Any]:
    blender = get_tool_paths()["blender"]
    if not blender:
        raise HTTPException(status_code=500, detail="Blender CLI missing.")
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", req.name)
    svg_file = DIRS["exports"] / f"{safe_name}.svg"
    glb_file = DIRS["assets"] / f"{safe_name}.glb"
    svg_file.write_text(req.svg_content, encoding="utf-8")

    py_script = DIRS["exports"] / f"svg_{safe_name}.py"
    py_script.write_text(
        f"""
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    bpy.ops.preferences.addon_enable(module="io_curve_svg")
except Exception:
    pass
bpy.ops.import_curve.svg(filepath={json.dumps(str(svg_file))})
for obj in bpy.context.scene.objects:
    if obj.type == 'CURVE':
        obj.data.extrude = {float(req.extrude_depth)}
        obj.data.bevel_depth = {float(req.bevel_depth)}
bpy.ops.export_scene.gltf(filepath={json.dumps(str(glb_file))}, export_format='GLB')
""",
        encoding="utf-8",
    )
    subprocess.run([blender, "-b", "--python-exit-code", "1", "-P", str(py_script)], check=True)
    return register_asset_in_manifest(glb_file, kind="glb")


@app.post("/api/textures/pbr-from-image")
async def api_synthesize_pbr(file: UploadFile = File(...), strength: float = 2.5) -> Dict[str, Any]:
    """Synthesizes Diffuse, Sobel Tangent Normal Map, and Roughness Map from one image."""
    stem = Path(file.filename or "tex").stem
    diff_path = DIRS["assets"] / f"{stem}_diffuse.png"
    norm_path = DIRS["assets"] / f"{stem}_normal.png"
    rough_path = DIRS["assets"] / f"{stem}_roughness.png"

    raw = await file.read()
    tmp = DIRS["assets"] / f"src_{uuid.uuid4().hex[:6]}.bin"
    tmp.write_bytes(raw)
    img = Image.open(tmp).convert("RGB")
    img.save(diff_path)
    tmp.unlink(missing_ok=True)

    gray = np.asarray(img.convert("L"), dtype=np.float32) / 255.0
    dx = np.gradient(gray, axis=1) * strength
    dy = np.gradient(gray, axis=0) * strength
    dz = np.ones_like(gray)
    norm_len = np.sqrt(dx * dx + dy * dy + dz * dz)
    nx = ((-dx / norm_len) * 0.5 + 0.5) * 255.0
    ny = ((-dy / norm_len) * 0.5 + 0.5) * 255.0
    nz = ((dz / norm_len) * 0.5 + 0.5) * 255.0
    normal_rgb = np.stack([nx, ny, nz], axis=-1).clip(0, 255).astype(np.uint8)
    Image.fromarray(normal_rgb, "RGB").save(norm_path)

    rough = ((1.0 - gray * 0.65) * 255.0).clip(20, 245).astype(np.uint8)
    Image.fromarray(rough, "L").save(rough_path)

    return {
        "diffuse": register_asset_in_manifest(diff_path, "texture", "sRGB"),
        "normal": register_asset_in_manifest(norm_path, "texture", "Linear"),
        "roughness": register_asset_in_manifest(rough_path, "texture", "Linear"),
    }


@app.post("/api/ai/ollama/generate")
async def api_ollama_proxy(req: OllamaReq) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            f"{OLLAMA_URL}/api/generate",
            json={"model": req.model, "prompt": req.prompt, "system": req.system, "stream": False},
        )
        return resp.json()


@app.post("/api/ai/comfyui/prompt")
async def api_comfyui_proxy(req: ComfyReq) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(f"{COMFYUI_URL}/prompt", json={"prompt": req.workflow})
        return resp.json()


# ---------------------------------------------------------------------------
# 11. Modular /plugins Registry, Production Bible ZIP & Standalone HTML Player
# ---------------------------------------------------------------------------
@app.get("/api/plugins")
def api_list_plugins() -> List[Dict[str, Any]]:
    found = []
    for py_file in sorted(DIRS["plugins"].glob("*.py")):
        if py_file.name.startswith("_"):
            continue
        spec = importlib.util.spec_from_file_location(py_file.stem, py_file)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(mod)
                meta = getattr(mod, "PLUGIN_META", {"name": py_file.stem, "label": py_file.stem, "description": ""})
                found.append({"id": py_file.stem, **meta})
            except Exception as exc:
                found.append({"id": py_file.stem, "label": py_file.stem, "error": str(exc)})
    return found


@app.post("/api/plugins/{plugin_id}/run")
def api_run_plugin(plugin_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", plugin_id)
    py_file = DIRS["plugins"] / f"{safe_id}.py"
    if not py_file.is_file():
        raise HTTPException(status_code=404, detail="Plugin not found")
    spec = importlib.util.spec_from_file_location(safe_id, py_file)
    if not spec or not spec.loader:
        raise HTTPException(status_code=500, detail="Plugin load failed")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "run"):
        raise HTTPException(status_code=400, detail="Plugin missing run(payload, studio_root)")
    return {"plugin": safe_id, "result": mod.run(payload, STUDIO_ROOT)}


@app.get("/api/telemetry")
def api_get_telemetry() -> List[Dict[str, Any]]:
    if not TELEMETRY_PATH.is_file():
        return []
    lines = TELEMETRY_PATH.read_text(encoding="utf-8").splitlines()[-100:]
    return [json.loads(line) for line in lines if line.strip()]


@app.post("/api/export/production-bible")
def api_export_production_bible() -> FileResponse:
    zip_path = DIRS["exports"] / f"Production_Bible_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        if MANIFEST_PATH.is_file():
            zf.write(MANIFEST_PATH, "manifest.json")
        if QUEUE_PATH.is_file():
            zf.write(QUEUE_PATH, "render_queue.json")
        for folder_name in ("projects", "renders"):
            root_dir = DIRS[folder_name]
            for file_path in root_dir.rglob("*"):
                if file_path.is_file():
                    zf.write(file_path, f"{folder_name}/{file_path.relative_to(root_dir)}")
    return FileResponse(zip_path, media_type="application/zip", filename=zip_path.name)


@app.post("/api/export/portable-player")
def api_export_portable_player(req: PortableHtmlReq) -> HTMLResponse:
    glb = safe_studio_path(req.glb_asset_path)
    import base64
    b64 = base64.b64encode(glb.read_bytes()).decode("ascii")
    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{req.title}</title>
<style>html,body{{margin:0;height:100%;background:#090a10;overflow:hidden}}</style></head>
<body>
<script type="module">
import * as THREE from 'https://esm.sh/three@0.172.0';
import {{ OrbitControls }} from 'https://esm.sh/three@0.172.0/examples/jsm/controls/OrbitControls.js';
import {{ GLTFLoader }} from 'https://esm.sh/three@0.172.0/examples/jsm/loaders/GLTFLoader.js';
const renderer = new THREE.WebGLRenderer({{antialias:true}});
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color('#0b0f19');
const cam = new THREE.PerspectiveCamera(45, innerWidth/innerHeight, 0.1, 100); cam.position.set(0, 1.5, 4);
const controls = new OrbitControls(cam, renderer.domElement);
scene.add(new THREE.HemisphereLight('#ffffff', '#1e293b', 1.2));
const dl = new THREE.DirectionalLight('#fff5e6', 2.2); dl.position.set(3,5,4); scene.add(dl);
const bytes = Uint8Array.from(atob("{b64}"), c => c.charCodeAt(0));
new GLTFLoader().parse(bytes.buffer, '', (gltf) => {{ scene.add(gltf.scene); }});
addEventListener('resize', () => {{ cam.aspect = innerWidth/innerHeight; cam.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); }});
(function anim(){{ requestAnimationFrame(anim); controls.update(); renderer.render(scene, cam); }})();
</script></body></html>"""
    out = DIRS["exports"] / f"{glb.stem}_portable_player.html"
    out.write_text(html, encoding="utf-8")
    return HTMLResponse(html)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws_hub.connect(ws)
    try:
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text(json.dumps({"event": "pong", "ts": now_iso()}))
    except WebSocketDisconnect:
        ws_hub.disconnect(ws)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("studio_bridge:app", host="127.0.0.1", port=8000, reload=False)

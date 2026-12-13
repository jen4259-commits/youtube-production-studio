# === PASTE INTO A GOOGLE COLAB CELL (AUTO-HEAL + CLOUD VIDEO RENDERER) ===
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request

WORKSPACE = "/content/5tb_workspace"
LIB_DRIVE = "/content/drive/MyDrive/JiN-Xd_Production_Library"
WATCH_QUEUE = True
POLL_SECONDS = 20
s = chr(47)


def ensure_workspace_and_tools():
    try:
        from google.colab import drive
        if not os.path.exists("/content/drive/MyDrive"):
            drive.mount("/content/drive")
        drive_ws = "/content/drive/MyDrive/studio_5tb_workspace"
        os.makedirs(drive_ws, exist_ok=True)
        if not os.path.exists(WORKSPACE):
            os.symlink(drive_ws, WORKSPACE)
    except Exception:
        os.makedirs(WORKSPACE, exist_ok=True)

    for d in [
        "scripts", "audio", "legal", "subtitles", "assets", "render_queue",
        "render_queue/completed", "renders_4k", "press", "social",
        "audit", "comfyui_out",
    ]:
        os.makedirs(os.path.join(WORKSPACE, d), exist_ok=True)

    if not shutil.which("ffmpeg") or not os.path.exists("/usr/local/bin/ollama"):
        print("[AUTO-HEAL] Installing FFmpeg, rclone, and Ollama...")
        subprocess.run(
            "apt-get update -qq && apt-get install -y -qq ffmpeg rclone zstd curl git wget",
            shell=True,
            check=False,
        )
        if not os.path.exists("/usr/local/bin/ollama"):
            subprocess.run(f"curl -fsSL https:{s}{s}ollama.com{s}install.sh | sh", shell=True, check=False)

    subprocess.run("pip install -q edge-tts openai-whisper", shell=True, check=False)

    try:
        urllib.request.urlopen(f"http:{s}{s}127.0.0.1:11434", timeout=2)
    except Exception:
        print("[AUTO-HEAL] Starting Ollama server & checking qwen2.5:14b...")
        subprocess.Popen(["/usr/local/bin/ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(5)
        subprocess.run(["/usr/local/bin/ollama", "pull", "qwen2.5:14b"], check=False)


def _find_drive_raw_clips(ep_case_id: str, ep_id: str) -> list:
    candidates = []
    if ep_case_id:
        for base_dir in (
            f"{LIB_DRIVE}/01_Episodes_Master_EP01-EP100",
            f"{LIB_DRIVE}/01_Episodes_Master_EP101-EP200",
            f"{WORKSPACE}/assets",
        ):
            if os.path.isdir(base_dir):
                for entry in sorted(os.listdir(base_dir)):
                    if entry.upper().startswith(ep_case_id.upper()):
                        rc = os.path.join(base_dir, entry, "RAW_CLIPS")
                        if os.path.isdir(rc):
                            candidates.extend(sorted(glob.glob(os.path.join(rc, "*.mp4"))))
                        direct = os.path.join(base_dir, entry)
                        if not candidates and os.path.isdir(direct):
                            candidates.extend(sorted(glob.glob(os.path.join(direct, "*.mp4"))))
    staged = os.path.join(WORKSPACE, "assets", ep_case_id or ep_id)
    if not candidates and os.path.isdir(staged):
        candidates.extend(sorted(glob.glob(os.path.join(staged, "*.mp4"))))
    return [c for c in candidates if os.path.isfile(c) and os.path.getsize(c) > 50_000]


def _pick_video_encoder() -> list:
    enc = subprocess.run(["ffmpeg", "-encoders"], capture_output=True, text=True).stdout
    if "h264_nvenc" in enc:
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "21"]
    return ["-c:v", "libx264", "-preset", "fast", "-crf", "20"]


def _probe_has_audio(path: str) -> bool:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
        capture_output=True,
        text=True,
    )
    return "audio" in res.stdout


def process_job(job_path: str):
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)

    ep_id = job.get("episode_id") or os.path.basename(job_path).replace("_cloud_gpu_job.json", "")
    case_id = str(job.get("tracker_case_id") or "").strip().upper()
    if not case_id:
        m = re.match(r"^(EP-\d+)", ep_id, re.I)
        case_id = m.group(1).upper() if m else ""
    title = job.get("title", ep_id)
    genre = job.get("format", "Film")
    visual = job.get("comfyui_visual_prompt", "")
    dialogue = job.get("nora_dialogue", "")
    cast_name = ", ".join(job.get("hosts", [])) or job.get("cast_character", "Lead")
    done_marker = os.path.join(WORKSPACE, "render_queue", "completed", f"{ep_id}.done.json")

    print(f"\n[CLOUD RENDER PICKUP] {title} ({ep_id})")
    with open(f"{WORKSPACE}/cloud_command_state.json", "w", encoding="utf-8") as f:
        json.dump(
            {"episode": ep_id, "status": "RENDERING_CLOUD_VIDEO", "ts": datetime.datetime.now(datetime.timezone.utc).isoformat()},
            f,
            indent=2,
        )

    # 1. Script & Narration Text
    script_out = f"{WORKSPACE}/scripts/{ep_id.lower().replace(' ', '_')}_cloud.fountain"
    try:
        req = urllib.request.Request(
            f"http:{s}{s}127.0.0.1:11434{s}api{s}generate",
            data=json.dumps(
                {
                    "model": "qwen2.5:14b",
                    "prompt": f"Write a concise documentary script outline for {title} ({genre}). Context: {visual}\nDetails: {dialogue}",
                    "stream": False,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        script_txt = json.loads(urllib.request.urlopen(req, timeout=180).read().decode())["response"]
        with open(script_out, "w", encoding="utf-8") as f:
            f.write(script_txt)
    except Exception as exc:
        print(f"[WARN] Ollama script skipped: {exc}")

    # 2. Generate Neural Voice Intro (Karma / Andrew) via edge-tts
    intro_wav = f"{WORKSPACE}/audio/{ep_id}_cloud_intro.wav"
    intro_mp3 = f"{WORKSPACE}/audio/{ep_id}_cloud_intro.mp3"
    spoken = f"JiN-Xd Productions presents The Other Side: {title}. {dialogue[:320]}"
    tts_res = subprocess.run(
        ["edge-tts", "--voice", "en-US-AvaMultilingualNeural", "--text", spoken, "--write-media", intro_mp3],
        capture_output=True,
    )
    if tts_res.returncode == 0 and os.path.exists(intro_mp3):
        subprocess.run(["ffmpeg", "-y", "-i", intro_mp3, "-ar", "48000", "-ac", "2", intro_wav], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "3", intro_wav], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 3. Cloud GPU Video Assembly -> renders_4k/<ep_id>_Final_Master.mp4
    out_mp4 = f"{WORKSPACE}/renders_4k/{ep_id}_Final_Master.mp4"
    vcodec = _pick_video_encoder()
    raw_clips = _find_drive_raw_clips(case_id, ep_id)
    work_dir = f"/tmp/cloud_build_{ep_id}"
    shutil.rmtree(work_dir, ignore_errors=True)
    os.makedirs(work_dir, exist_ok=True)

    segments = []
    # Build narrated title slate segment over intro_wav
    slate_mp4 = os.path.join(work_dir, "00_slate.mp4")
    dur_res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", intro_wav],
        capture_output=True,
        text=True,
    )
    intro_dur = max(4.0, float(dur_res.stdout.strip() or 5.0))
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x110e1c:s=1920x1080:r=24:d={intro_dur:.2f}",
            "-i", intro_wav,
            "-vf", "drawbox=x=80:y=470:w=1760:h=140:color=black@0.55:t=fill",
            *vcodec, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest", slate_mp4,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    segments.append(slate_mp4)

    for idx, clip in enumerate(raw_clips, 1):
        norm_mp4 = os.path.join(work_dir, f"{idx:02d}_{os.path.basename(clip)}.mp4")
        has_aud = _probe_has_audio(clip)
        cmd = ["ffmpeg", "-y", "-i", clip]
        if not has_aud:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        cmd += [
            "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=24,format=yuv420p",
            *vcodec, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        ]
        if not has_aud:
            cmd.append("-shortest")
        cmd.append(norm_mp4)
        print(f"  [GPU ENCODE] Clip {idx}/{len(raw_clips)}: {os.path.basename(clip)}")
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        segments.append(norm_mp4)

    concat_list = os.path.join(work_dir, "concat.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for seg in segments:
            f.write("file '" + seg.replace("'", "'\\''") + "'\n")

    raw_merged = os.path.join(work_dir, "merged.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", raw_merged],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 4. Generate Whisper Subtitles + Loudnorm Final Master
    srt_out = f"{WORKSPACE}/subtitles/{ep_id}.srt"
    w_res = subprocess.run(
        ["whisper", raw_merged, "--model", "small", "--language", "en", "--output_format", "srt", "--output_dir", f"{WORKSPACE}/subtitles"],
        capture_output=True,
        text=True,
    )
    merged_srt = f"{WORKSPACE}/subtitles/merged.srt"
    if os.path.exists(merged_srt):
        shutil.move(merged_srt, srt_out)

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", raw_merged,
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            out_mp4,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    shutil.rmtree(work_dir, ignore_errors=True)

    # 5. Legal, Talent, Press, Audit & Completion Marker
    with open(f"{WORKSPACE}/legal/chain_of_title.json", "w", encoding="utf-8") as f:
        json.dump({"project": title, "owner": "Jennifer Burdiek", "cost_usd": 0.0, "status": "CLEARED"}, f, indent=2)
    with open(f"{WORKSPACE}/talent_registry.json", "w", encoding="utf-8") as f:
        json.dump({"character": cast_name, "voice": "edge_tts_neural"}, f, indent=2)
    with open(f"{WORKSPACE}/press/epk.json", "w", encoding="utf-8") as f:
        json.dump({"show": title, "genre": genre, "render": os.path.basename(out_mp4), "status": "CLOUD_RENDER_READY"}, f, indent=2)
    with open(f"{WORKSPACE}/audit/cloud_qc_report.json", "w", encoding="utf-8") as f:
        json.dump({"episode": ep_id, "output_mp4": out_mp4, "raw_clips_used": len(raw_clips), "cost_usd": 0.0}, f, indent=2)

    with open(done_marker, "w", encoding="utf-8") as f:
        json.dump(
            {
                "episode_id": ep_id,
                "tracker_case_id": case_id,
                "output_mp4": out_mp4,
                "raw_clips_used": len(raw_clips),
                "completed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            },
            f,
            indent=2,
        )
    with open(f"{WORKSPACE}/cloud_command_state.json", "w", encoding="utf-8") as f:
        json.dump({"episode": ep_id, "status": "RENDER_COMPLETE", "output_mp4": out_mp4, "ts": datetime.datetime.now(datetime.timezone.utc).isoformat()}, f, indent=2)
    print(f"[CLOUD DONE] Rendered -> {out_mp4} ({len(raw_clips)} clips)")


def run_pending_queue() -> int:
    jobs = sorted(glob.glob(f"{WORKSPACE}/render_queue/*_cloud_gpu_job.json"), key=os.path.getmtime)
    ran = 0
    for job_path in jobs:
        with open(job_path, encoding="utf-8") as f:
            ep_id = json.load(f).get("episode_id") or os.path.basename(job_path).replace("_cloud_gpu_job.json", "")
        if os.path.exists(os.path.join(WORKSPACE, "render_queue", "completed", f"{ep_id}.done.json")):
            continue
        process_job(job_path)
        ran += 1
    return ran


ensure_workspace_and_tools()
print("[CLOUD RENDERER READY] Scanning render_queue oldest-to-newest...")
while True:
    count = run_pending_queue()
    if not WATCH_QUEUE:
        print(f"[QUEUE COMPLETE] Processed {count} job(s).")
        break
    time.sleep(POLL_SECONDS)

#!/usr/bin/env python3
"""
JiN-Xd Netflix-Grade Adaptive Studio Plugin Engine
Zero-dependency Python 3 + FFmpeg/FFprobe production mastering & QC orchestrator.
Supports Apple VideoToolbox + libx264 fallback, SHA-256 resumable checkpoints,
two-pass EBU R128 mastering, Netflix color/grain/deband finishing, optical
frosted-glass HUD compositing, IMF stem packaging, and Photon-style QC gating.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")


def find_bin(name: str) -> str:
    cloud_override = os.environ.get("JINXD_CLOUD_5TB_ROOT", "").strip()
    cloud_bins: List[str] = []
    if cloud_override:
        cand = Path(cloud_override).expanduser() / "Tools_And_Enhancements" / "bin"
        if cand.is_dir():
            cloud_bins.append(str(cand))
    else:
        for hit in sorted(Path.home().glob("Library/CloudStorage/GoogleDrive-*/My Drive/JiNXd_Studio_5TB/Tools_And_Enhancements/bin")):
            if hit.is_dir():
                cloud_bins.append(str(hit))
    search_path = os.pathsep.join([*cloud_bins, os.environ.get("PATH", "")]) if cloud_bins else os.environ.get("PATH", "")
    path = shutil.which(name, path=search_path)
    if not path:
        raise RuntimeError(f"Required binary not found on PATH: {name}")
    return path


def run_cmd(cmd: List[str], check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed (exit {proc.returncode}): {' '.join(cmd)}\nSTDERR:\n{proc.stderr[-2000:]}"
        )
    return proc


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def stage_cache_key(stage: str, inputs: List[str], cfg: Dict[str, Any]) -> str:
    payload = json.dumps({"stage": stage, "inputs": inputs, "cfg": cfg}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


@dataclass
class PipelineContext:
    input_path: Path
    output_path: Path
    work_dir: Path
    config: Dict[str, Any]
    proxy_mode: bool = False
    ffmpeg: str = field(default_factory=lambda: find_bin("ffmpeg"))
    ffprobe: str = field(default_factory=lambda: find_bin("ffprobe"))
    state: Dict[str, Any] = field(default_factory=dict)
    artifacts: Dict[str, str] = field(default_factory=dict)
    qc_report: Dict[str, Any] = field(default_factory=dict)
    timings: Dict[str, float] = field(default_factory=dict)

    def checkpoint_path(self, stage: str, key: str, ext: str) -> Path:
        return self.work_dir / f"{stage}_{key}{ext}"


class PluginRegistry:
    def __init__(self) -> None:
        self._plugins: Dict[str, Callable[[PipelineContext], None]] = {}

    def register(self, name: str) -> Callable:
        def decorator(fn: Callable[[PipelineContext], None]) -> Callable[[PipelineContext], None]:
            self._plugins[name] = fn
            return fn
        return decorator

    def execute(self, ctx: PipelineContext) -> None:
        enabled = ctx.config.get("enabled_plugins", [])
        for name in enabled:
            if name not in self._plugins:
                raise KeyError(f"Plugin not registered: {name}")
            t0 = time.perf_counter()
            self._plugins[name](ctx)
            ctx.timings[name] = round(time.perf_counter() - t0, 3)


REGISTRY = PluginRegistry()


@REGISTRY.register("hardware_adaptive")
def plugin_hardware_adaptive(ctx: PipelineContext) -> None:
    guard = ctx.config["hardware_guard"]
    disk = shutil.disk_usage(ctx.work_dir)
    free_gb = round(disk.free / (1024 ** 3), 2)
    if free_gb < guard["min_free_ssd_gb"]:
        raise RuntimeError(
            f"Disk-pressure guard triggered: {free_gb} GB free < {guard['min_free_ssd_gb']} GB floor"
        )

    enc_probe = run_cmd([ctx.ffmpeg, "-hide_banner", "-encoders"], check=True).stdout
    has_vt = "h264_videotoolbox" in enc_probe

    # Live smoke-test VideoToolbox in case sandbox blocks Metal/VT session
    encoder = guard["fallback_encoder"]
    if guard.get("prefer_videotoolbox", True) and has_vt:
        vt_test = run_cmd(
            [
                ctx.ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=black:s=160x90:d=0.1",
                "-c:v", "h264_videotoolbox", "-f", "null", "-",
            ],
            check=False,
        )
        if vt_test.returncode == 0:
            encoder = "h264_videotoolbox"

    threads = min(os.cpu_count() or 2, int(guard["max_ffmpeg_threads"]))
    ctx.state["hardware"] = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "free_ssd_gb": free_gb,
        "selected_encoder": encoder,
        "threads": threads,
        "proxy_mode": ctx.proxy_mode,
    }


@REGISTRY.register("broadcast_audio_master")
def plugin_broadcast_audio_master(ctx: PipelineContext) -> None:
    acfg = ctx.config["audio_master"]
    key = stage_cache_key("audio_master", [str(ctx.input_path), str(ctx.input_path.stat().st_mtime)], acfg)
    out_wav = ctx.checkpoint_path("audio_master", key, ".wav")
    if out_wav.exists() and out_wav.stat().st_size > 1024:
        ctx.artifacts["master_audio_wav"] = str(out_wav)
        ctx.state["audio_master_cached"] = True
        return

    pre_chain = (
        f"highpass=f={acfg['highpass_hz']},"
        f"acompressor=threshold=-18dB:ratio=3.2:attack=8:release=120:makeup=2,"
        f"alimiter=limit=-1.2dB:attack=5:release=50"
    )
    # Pass 1: EBU R128 measurement
    pass1 = run_cmd(
        [
            ctx.ffmpeg, "-y", "-hide_banner",
            "-i", str(ctx.input_path),
            "-vn",
            "-af", f"{pre_chain},loudnorm=I={acfg['target_lufs']}:TP={acfg['true_peak_dbtp']}:LRA={acfg['lra']}:print_format=json",
            "-f", "null", "-",
        ],
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", pass1.stderr, re.DOTALL)
    if not m:
        raise RuntimeError("Failed to parse EBU R128 Pass 1 JSON metrics.")
    stats = json.loads(m.group(0))

    # Pass 2: Dual-pass linear mastering + continuous subtle room-tone floor
    loudnorm_p2 = (
        f"loudnorm=I={acfg['target_lufs']}:TP={acfg['true_peak_dbtp']}:LRA={acfg['lra']}:"
        f"measured_I={stats['input_i']}:measured_LRA={stats['input_lra']}:"
        f"measured_TP={stats['input_tp']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    # Mix ultra-subtle -54dB pink room-tone under speech so digital dead-silence never occurs
    filter_complex = (
        f"[0:a]{pre_chain},{loudnorm_p2},aresample={acfg['sample_rate']}[voice];"
        f"anoisesrc=color=pink:amplitude=0.0012:sample_rate={acfg['sample_rate']}[rt];"
        f"[voice][rt]amix=inputs=2:duration=first:normalize=0:dropout_transition=0,"
        f"alimiter=limit=-1.0dB[aout]"
    )
    run_cmd(
        [
            ctx.ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-threads", str(ctx.state["hardware"]["threads"]),
            "-i", str(ctx.input_path),
            "-filter_complex", filter_complex,
            "-map", "[aout]",
            "-c:a", "pcm_s24le",
            "-ac", str(acfg["channels"]),
            str(out_wav),
        ],
        check=True,
    )
    ctx.artifacts["master_audio_wav"] = str(out_wav)
    ctx.state["audio_pass1_stats"] = stats
    ctx.state["audio_master_cached"] = False


@REGISTRY.register("netflix_color_grade")
def plugin_netflix_color_grade(ctx: PipelineContext) -> None:
    vcfg = ctx.config["video_master"]
    height = ctx.config["hardware_guard"]["proxy_height"] if ctx.proxy_mode else vcfg["height"]
    width = int(round(height * 16 / 9)) // 2 * 2

    vf_parts = [
        f"fps={vcfg['fps']}",
        f"scale={width}:{height}:flags=lanczos",
        f"gradfun=strength={vcfg['deband_strength']}:radius=16",
        # Cinema shadow toe + highlight rolloff S-curve
        "curves=master='0/0.02 0.25/0.23 0.5/0.51 0.78/0.82 1/0.96'",
        # Subtle luma-weighted film grain
        f"noise=alls={vcfg['film_grain_strength']}:allf=t+u",
        "vignette=PI/6",
        "format=yuv420p",
    ]
    if vcfg.get("temporal_deflicker", False):
        vf_parts.insert(3, "hqdn3d=1.2:1.2:2.5:2.5")
    lut_path = vcfg.get("lut_3d_path", "").strip()
    if lut_path and Path(lut_path).exists():
        vf_parts.insert(3, f"lut3d=file='{lut_path}'")

    ctx.state["video_vf_chain"] = vf_parts
    ctx.state["target_dimensions"] = {"width": width, "height": height}


@REGISTRY.register("clear_hud")
@REGISTRY.register("frosted_glass_hud")
def plugin_frosted_glass_hud(ctx: PipelineContext) -> None:
    hcfg = ctx.config["hud_glass"]
    dims = ctx.state["target_dimensions"]
    w, h = dims["width"], dims["height"]
    scale = h / 1080.0

    base_vf = ",".join(ctx.state["video_vf_chain"])
    if not hcfg.get("enabled", True):
        ctx.state["final_filter_complex"] = f"[0:v]{base_vf}[vout]"
        return

    margin_x = max(16, int(hcfg["margin_x"] * scale))
    box_w = w - 2 * margin_x
    box_h = max(28, int(hcfg["height"] * scale))
    y_off = max(12, int(hcfg["y_offset"] * scale))
    blur_cfg = float(hcfg.get("blur_radius", 0))
    border_t = max(1, int(hcfg.get("border_thickness", 1)))

    if blur_cfg <= 0:
        # VISUAL_PRESENTATION.md Clear HUD: 12% tint, 30% opacity 1px hairline edge, zero blur, zero opaque boxes
        fc = (
            f"[0:v]{base_vf},"
            f"drawbox=x={margin_x}:y={y_off}:w={box_w}:h={box_h}:color={hcfg['tint_hex']}:t=fill,"
            f"drawbox=x={margin_x}:y={y_off}:w={box_w}:h={box_h}:color={hcfg['rim_hex']}:t={border_t}[vout]"
        )
        ctx.state["hud_mode"] = "clear_hud_zero_blur_12pct_tint_30pct_hairline"
    else:
        blur = max(2, int(blur_cfg * scale))
        fc = (
            f"[0:v]{base_vf},split=2[bg][fg];"
            f"[fg]crop={box_w}:{box_h}:{margin_x}:{y_off},"
            f"gblur=sigma={blur},"
            f"drawbox=x=0:y=0:w=iw:h=ih:color={hcfg['tint_hex']}:t=fill,"
            f"drawbox=x=0:y=0:w=iw:h=ih:color={hcfg['rim_hex']}:t={border_t}[glass];"
            f"[bg][glass]overlay={margin_x}:{y_off}:shortest=1[vout]"
        )
        ctx.state["hud_mode"] = f"frosted_hud_blur_{blur}"
    ctx.state["final_filter_complex"] = fc


@REGISTRY.register("imf_stem_packager")
def plugin_imf_stem_packager(ctx: PipelineContext) -> None:
    vcfg = ctx.config["video_master"]
    acfg = ctx.config["audio_master"]
    hw = ctx.state["hardware"]
    encoder = hw["selected_encoder"]
    master_wav = ctx.artifacts["master_audio_wav"]

    ctx.output_path.parent.mkdir(parents=True, exist_ok=True)

    enc_args = (
        ["-c:v", "h264_videotoolbox", "-b:v", vcfg["video_bitrate"], "-maxrate", vcfg["maxrate"], "-bufsize", vcfg["bufsize"], "-allow_sw", "1"]
        if encoder == "h264_videotoolbox"
        else ["-c:v", "libx264", "-preset", "medium", "-crf", str(vcfg["crf_fallback"]), "-maxrate", vcfg["maxrate"], "-bufsize", vcfg["bufsize"]]
    )

    metadata_args = ["-map_metadata", "-1", "-fflags", "+bitexact"] if vcfg.get("scrub_metadata", True) else []
    cmd = [
        ctx.ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-threads", str(hw["threads"]),
        "-i", str(ctx.input_path),
        "-i", str(master_wav),
        "-filter_complex", ctx.state["final_filter_complex"],
        "-map", "[vout]",
        "-map", "1:a",
        *enc_args,
        "-pix_fmt", vcfg["pix_fmt"],
        "-color_range", vcfg["color_range"],
        "-color_primaries", vcfg["color_primaries"],
        "-color_trc", vcfg["color_trc"],
        "-colorspace", vcfg["colorspace"],
        "-c:a", "aac", "-b:a", acfg["audio_bitrate"], "-ar", str(acfg["sample_rate"]),
        *metadata_args,
        "-movflags", "+faststart",
        str(ctx.output_path),
    ]
    run_cmd(cmd, check=True)
    ctx.artifacts["master_video_mp4"] = str(ctx.output_path)

    # IMF-style modular stems (video-only + podcast MP3 master)
    if acfg.get("export_imf_stems", True):
        stems_dir = ctx.output_path.parent / "imf_stems"
        stems_dir.mkdir(exist_ok=True)
        video_stem = stems_dir / f"{ctx.output_path.stem}_VIDEO_ONLY.mp4"
        podcast_mp3 = stems_dir / f"{ctx.output_path.stem}_PODCAST_14LUFS.mp3"
        run_cmd(
            [ctx.ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(ctx.output_path), "-an", "-c:v", "copy", str(video_stem)],
            check=True,
        )
        run_cmd(
            [ctx.ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(master_wav), "-c:a", "libmp3lame", "-b:a", "192k", str(podcast_mp3)],
            check=True,
        )
        ctx.artifacts["imf_video_stem"] = str(video_stem)
        ctx.artifacts["podcast_mp3_stem"] = str(podcast_mp3)


@REGISTRY.register("photon_qc_gate")
def plugin_photon_qc_gate(ctx: PipelineContext) -> None:
    qcfg = ctx.config["qc_gate"]
    target = Path(ctx.artifacts["master_video_mp4"])

    probe = json.loads(
        run_cmd(
            [ctx.ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(target)],
            check=True,
        ).stdout
    )
    streams = probe.get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    duration = float(probe.get("format", {}).get("duration", 0.0))

    # Black-frame + freeze-frame + EBU R128 loudness (+ optional mono phase telemetry)
    qc_proc = run_cmd(
        [
            ctx.ffmpeg, "-hide_banner", "-i", str(target),
            "-vf", "blackdetect=d=0.5:pix_th=0.10,freezedetect=n=-60dB:d=2.0",
            "-af", "ebur128=peak=true",
            "-f", "null", "-",
        ],
        check=True,
    )
    stderr = qc_proc.stderr
    black_durs = [float(x) for x in re.findall(r"black_duration:([0-9.]+)", stderr)]
    freeze_durs = [float(x) for x in re.findall(r"freeze_duration:\s*([0-9.]+)", stderr)]
    lufs_matches = re.findall(r"I:\s*(-?[0-9.]+)\s*LUFS", stderr)
    measured_lufs = float(lufs_matches[-1]) if lufs_matches else None

    mono_phase_warnings = 0
    if qcfg.get("check_mono_phase", True) and a_streams:
        ph_proc = run_cmd(
            [
                ctx.ffmpeg, "-hide_banner", "-i", str(target), "-vn",
                "-af", "aphasemeter=video=0:ph=0.0:duration=2.0", "-f", "null", "-",
            ],
            check=False,
        )
        mono_phase_warnings = len(re.findall(r"mono_phase_start", ph_proc.stderr or ""))

    failures: List[str] = []
    if qcfg["require_video_stream"] and not v_streams:
        failures.append("Missing video stream")
    if qcfg["require_audio_stream"] and not a_streams:
        failures.append("Missing audio stream")
    if duration < qcfg["min_duration_sec"]:
        failures.append(f"Duration {duration:.2f}s below floor {qcfg['min_duration_sec']}s")
    max_black = max(black_durs) if black_durs else 0.0
    max_freeze = max(freeze_durs) if freeze_durs else 0.0
    if max_black > qcfg["max_black_sec"]:
        failures.append(f"Black stretch {max_black:.2f}s exceeds {qcfg['max_black_sec']}s")
    if max_freeze > qcfg["max_freeze_sec"]:
        failures.append(f"Freeze stretch {max_freeze:.2f}s exceeds {qcfg['max_freeze_sec']}s")
    if measured_lufs is not None:
        target_lufs = ctx.config["audio_master"]["target_lufs"]
        if abs(measured_lufs - target_lufs) > qcfg["lufs_tolerance"]:
            failures.append(f"Loudness {measured_lufs} LUFS out of tolerance vs {target_lufs} LUFS")

    ctx.qc_report = {
        "status": "PASS" if not failures else "FAIL",
        "failures": failures,
        "duration_sec": round(duration, 3),
        "video_codec": v_streams[0].get("codec_name") if v_streams else None,
        "resolution": f"{v_streams[0].get('width')}x{v_streams[0].get('height')}" if v_streams else None,
        "color_space": v_streams[0].get("color_space") if v_streams else None,
        "audio_codec": a_streams[0].get("codec_name") if a_streams else None,
        "measured_lufs": measured_lufs,
        "mono_phase_warnings": mono_phase_warnings,
        "max_black_sec": max_black,
        "max_freeze_sec": max_freeze,
        "sha256": sha256_file(target),
        "size_bytes": target.stat().st_size,
    }

    manifest_path = target.parent / f"{target.stem}_MASTER_SHIP_MANIFEST.json"
    manifest = {
        "studio": ctx.config["studio"],
        "engine_version": ctx.config["engine_version"],
        "storage_tier": ctx.config.get("storage_tier", {"mode": "cloud_5tb_primary_ephemeral_local"}),
        "hardware": ctx.state["hardware"],
        "artifacts": ctx.artifacts,
        "qc_report": ctx.qc_report,
        "stage_timings_sec": ctx.timings,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    ctx.artifacts["master_ship_manifest"] = str(manifest_path)

    if failures:
        raise RuntimeError(f"Photon QC Gate FAILED: {failures}")


def generate_self_test_clip(path: Path, ffmpeg: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    run_cmd(
        [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=4",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=4",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            str(path),
        ],
        check=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="JiN-Xd Netflix-Grade Adaptive Studio Plugin Engine")
    parser.add_argument("--config", default=str(Path(__file__).with_name("studio_config.json")))
    parser.add_argument("--input", help="Input episode/clip path")
    parser.add_argument("--output", help="Output mastered MP4 path")
    parser.add_argument("--work-dir", default=str(Path(__file__).with_name(".work_cache")))
    parser.add_argument("--proxy", action="store_true", help="Fast 480p proxy preview mode")
    parser.add_argument("--self-test", action="store_true", help="Generate synthetic clip and run full pipeline")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    work_dir = Path(args.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    if args.self_test:
        in_path = work_dir / "self_test_input.mp4"
        out_path = work_dir / "self_test_output" / "SELF_TEST_NETFLIX_MASTER.mp4"
        generate_self_test_clip(in_path, find_bin("ffmpeg"))
    else:
        if not args.input or not args.output:
            parser.error("Provide --input and --output, or run --self-test")
        in_path = Path(args.input)
        out_path = Path(args.output)

    ctx = PipelineContext(
        input_path=in_path,
        output_path=out_path,
        work_dir=work_dir,
        config=cfg,
        proxy_mode=args.proxy,
    )
    REGISTRY.execute(ctx)
    print(json.dumps({"status": "SHIP_READY", "qc": ctx.qc_report, "hardware": ctx.state["hardware"], "artifacts": ctx.artifacts, "timings_sec": ctx.timings}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

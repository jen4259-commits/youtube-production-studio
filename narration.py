from __future__ import annotations
from pathlib import Path
import csv
import re
import wave
import sounddevice as sd


CAPCUT_MAX_CHARACTERS = 480


def split_tts_text(text: str, max_characters: int = CAPCUT_MAX_CHARACTERS) -> list[str]:
    """Split narration at word boundaries into CapCut-safe text chunks."""
    if max_characters < 1:
        raise ValueError("Text chunk limit must be positive.")
    remaining = str(text or "").strip()
    chunks = []
    while remaining:
        if len(remaining) <= max_characters:
            chunks.append(remaining)
            break
        boundary = remaining.rfind(" ", 0, max_characters + 1)
        if boundary <= 0:
            boundary = max_characters
        chunk = remaining[:boundary].strip()
        if not chunk:
            raise ValueError("Could not split narration into non-empty chunks.")
        chunks.append(chunk)
        remaining = remaining[boundary:].strip()
    return chunks


def export_capcut_scripts(scenes, output_dir: str) -> list[dict]:
    """Write numbered TTS text chunks and a scene/timing manifest for CapCut."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    manifest = []
    script_index = 0
    scene_start = 0.0

    for scene_index, scene in enumerate(scenes, 1):
        narration = str(scene.get("narration", "")).strip()
        parts = split_tts_text(narration)
        for part_index, part in enumerate(parts, 1):
            script_index += 1
            safe_text = re.sub(r"\s*///\s*", " … ", part).strip()
            if len(safe_text) > 500:
                raise ValueError(
                    f"Scene {scene_index} narration chunk exceeds CapCut's 500-character limit."
                )
            filename = f"scene_{scene_index:03d}_part_{part_index:02d}.txt"
            (destination / filename).write_text(safe_text, encoding="utf-8")
            manifest.append({
                "scene_number": scene_index,
                "part_number": part_index,
                "filename": filename,
                "scene_title": str(scene.get("title", "")),
                "target_start_seconds": round(scene_start, 2),
                "target_scene_seconds": scene.get("duration", ""),
                "narration_characters": len(safe_text),
            })
        scene_start += float(scene.get("duration", 0) or 0)

    with (destination / "scene_manifest.csv").open("w", encoding="utf-8", newline="") as output:
        fields = [
            "scene_number",
            "part_number",
            "filename",
            "scene_title",
            "target_start_seconds",
            "target_scene_seconds",
            "narration_characters",
        ]
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(manifest)

    instructions = (
        "CapCut narration workflow\n"
        "1. Open each numbered .txt file and generate one TTS audio clip from its text.\n"
        "2. Keep the matching base filename when exporting audio, for example "
        "scene_001_part_01.wav.\n"
        "3. Import all exported audio clips together using the app's Import CapCut scene clips button.\n"
        "4. The app measures each clip, places it at its scene position, and extends a scene if "
        "its voice takes longer than the planned duration. Review sync and evidence pauses.\n"
        "Each text is limited to 500 characters. The ellipsis represents a narration pause.\n"
        "The manifest lists scene order and planned scene durations; actual TTS duration varies "
        "by voice and speaking rate, so audio is measured after import.\n"
    )
    (destination / "CAPCUT_INSTRUCTIONS.txt").write_text(instructions, encoding="utf-8")
    return manifest


def record_narration(output_path: str, duration_seconds: float = 30, sample_rate: int = 44100, channels: int = 1):
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    print(f"Recording {duration_seconds} seconds...")
    recording = sd.rec(
        int(duration_seconds * sample_rate),
        samplerate=sample_rate,
        channels=channels,
        dtype="int16",
    )
    sd.wait()

    with wave.open(str(output), "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(recording.tobytes())

    return str(output)

from __future__ import annotations
from pathlib import Path
import csv
import re
import wave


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
    """Write speaker-isolated TTS chunks and a scene/timing manifest for CapCut."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    manifest = []
    scene_start = 0.0

    for scene_index, scene in enumerate(scenes, 1):
        dialogue = scene.get("dialogue") or []
        turns = (
            [(str(turn.get("speaker", "")).lower(), str(turn.get("text", "")))
             for turn in dialogue]
            if dialogue
            else [("", str(scene.get("narration", "")))]
        )
        weights = [max(1, len(text.strip())) for _, text in turns]
        total_weight = sum(weights)
        turn_cursor = 0.0
        scene_duration = float(scene.get("duration", 0) or 0)
        for turn_index, (speaker, text) in enumerate(turns, 1):
            if speaker and speaker not in {"karma", "anon", "justice"}:
                raise ValueError(
                    f"Scene {scene_index} uses an unsupported narrator: {speaker}."
                )
            parts = split_tts_text(text)
            for part_index, part in enumerate(parts, 1):
                safe_text = re.sub(r"\s*///\s*", " … ", part).strip()
                safe_text = re.sub(r"\bJiN-Xd\b", "Jinxed", safe_text, flags=re.IGNORECASE)
                if len(safe_text) > 500:
                    raise ValueError(
                        f"Scene {scene_index} narration chunk exceeds CapCut's 500-character limit."
                    )
                if speaker:
                    filename = (
                        f"scene_{scene_index:03d}_turn_{turn_index:02d}_"
                        f"{speaker}_part_{part_index:02d}.txt"
                    )
                else:
                    filename = f"scene_{scene_index:03d}_part_{part_index:02d}.txt"
                (destination / filename).write_text(safe_text, encoding="utf-8")
                manifest.append({
                    "scene_number": scene_index,
                    "turn_number": turn_index if speaker else "",
                    "speaker": speaker,
                    "part_number": part_index,
                    "filename": filename,
                    "scene_title": str(scene.get("title", "")),
                    "target_start_seconds": round(
                        scene_start + scene_duration * turn_cursor / total_weight,
                        2,
                    ),
                    "target_scene_seconds": scene.get("duration", ""),
                    "narration_characters": len(safe_text),
                })
            turn_cursor += weights[turn_index - 1]
        scene_start += float(scene.get("duration", 0) or 0)

    with (destination / "scene_manifest.csv").open("w", encoding="utf-8", newline="") as output:
        fields = [
            "scene_number",
            "turn_number",
            "speaker",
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
        "1. Generate one TTS clip per .txt file, using only Karma, Anon, or Justice for host dialogue.\n"
        "2. Keep each matching filename when exporting, for example "
        "scene_001_turn_02_anon_part_01.wav.\n"
        "3. Import all exported audio clips together using the app's Import CapCut scene clips button.\n"
        "4. The app measures each clip and places each speaker turn in order. Review sync, "
        "pronunciation, captions, and evidence pauses.\n"
        "Use the same speaker for every turn whose filename contains that speaker. `JiN-Xd` "
        "is written that way in captions and pronounced `Jinxed` in TTS text.\n"
        "Each text is limited to 500 characters. The ellipsis represents a narration pause.\n"
        "The manifest lists scene order and planned scene durations; actual TTS duration varies "
        "by voice and speaking rate, so audio is measured after import.\n"
    )
    (destination / "CAPCUT_INSTRUCTIONS.txt").write_text(instructions, encoding="utf-8")
    return manifest


def record_narration(output_path: str, duration_seconds: float = 30, sample_rate: int = 44100, channels: int = 1):
    # Only microphone recording needs a live audio device; text and render
    # workflows must also work on headless test runners.
    import sounddevice as sd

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

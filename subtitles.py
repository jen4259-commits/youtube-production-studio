from __future__ import annotations
from pathlib import Path


def build_subtitles(scene_texts, output_dir: str):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    entries = []
    start_time = 0.0

    for text_or_scene in scene_texts:
        if isinstance(text_or_scene, dict):
            text = str(text_or_scene.get("text") or text_or_scene.get("narration") or "").strip()
            duration = float(text_or_scene.get("duration", 0) or 0)
        else:
            text = str(text_or_scene).strip()
            duration = 4.0

        end_time = start_time + max(0.0, duration)
        if text and end_time > start_time:
            entries.append({
                "index": len(entries) + 1,
                "start": format_time(start_time),
                "end": format_time(end_time),
                "text": text,
            })
        start_time = end_time

    file_path = output_path / "captions.srt"
    with open(file_path, "w", encoding="utf-8") as f:
        for item in entries:
            f.write(f"{item['index']}\n{item['start']} --> {item['end']}\n{item['text']}\n\n")

    return str(file_path)


def format_time(seconds: float) -> str:
    total = int(seconds * 1000)
    hours = total // 3600000
    minutes = (total % 3600000) // 60000
    secs = (total % 60000) // 1000
    ms = total % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"

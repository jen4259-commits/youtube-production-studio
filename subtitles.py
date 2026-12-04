from __future__ import annotations
from pathlib import Path
import re


_NAME_FIXES = (
    (re.compile(r"\bAnan\b", re.IGNORECASE), "Anon"),
    (re.compile(r"\bJynxed\b|\bJinxed\b", re.IGNORECASE), "JiN-Xd"),
    (re.compile(r"\bJeremy\s+DeWitt\b", re.IGNORECASE), "Jeremy Dewitte"),
)


def normalize_caption_text(text: str) -> str:
    normalized = str(text)
    for pattern, replacement in _NAME_FIXES:
        normalized = pattern.sub(replacement, normalized)
    return normalized


def validate_srt(content: str):
    blocks = [block for block in content.strip().split("\n\n") if block.strip()]
    if not blocks:
        raise ValueError("Caption file is empty.")

    timestamp = re.compile(
        r"^(\d{2}):(\d{2}):(\d{2}),(\d{3}) --> "
        r"(\d{2}):(\d{2}):(\d{2}),(\d{3})$"
    )

    def milliseconds(hours, minutes, seconds, millis):
        return (
            int(hours) * 3_600_000 + int(minutes) * 60_000
            + int(seconds) * 1_000 + int(millis)
        )

    for index, block in enumerate(blocks, start=1):
        lines = block.splitlines()
        if len(lines) < 3 or lines[0].strip() != str(index):
            raise ValueError(f"Caption block {index} has an invalid sequence number or no text.")
        match = timestamp.fullmatch(lines[1].strip())
        if not match:
            raise ValueError(f"Caption block {index} has an invalid timestamp.")
        start = milliseconds(*match.groups()[:4])
        end = milliseconds(*match.groups()[4:])
        if end <= start:
            raise ValueError(f"Caption block {index} ends before it starts.")
        if not "\n".join(lines[2:]).strip():
            raise ValueError(f"Caption block {index} has no caption text.")


def _time_seconds(value: str) -> float:
    hours, minutes, remainder = value.split(":")
    seconds, milliseconds = remainder.split(",")
    return (
        int(hours) * 3600 + int(minutes) * 60 + int(seconds)
        + int(milliseconds) / 1000
    )


def parse_srt(content: str) -> list[dict]:
    content = content.replace("\r\n", "\n").replace("\r", "\n").strip()
    validate_srt(content)
    cues = []
    for block in content.split("\n\n"):
        lines = block.splitlines()
        start, end = lines[1].split(" --> ")
        cues.append({
            "start": _time_seconds(start),
            "end": _time_seconds(end),
            "text": "\n".join(lines[2:]),
        })
    return cues


def _caption_chunks(text: str, max_characters: int = 78) -> list[str]:
    words = text.split()
    chunks = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_characters:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = word
    if current:
        chunks.append(current)
    return chunks


def _caption_lines(text: str, max_characters: int = 39) -> str:
    words = text.split()
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_characters:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return "\n".join(lines)


def build_subtitles(scene_texts, output_dir: str):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    entries = []
    start_time = 0.0

    for text_or_scene in scene_texts:
        if isinstance(text_or_scene, dict):
            duration = float(text_or_scene.get("duration", 0) or 0)
            dialogue = text_or_scene.get("dialogue") or []
            start_time = float(text_or_scene.get("timeline_start", start_time) or 0)
        else:
            duration = 4.0
            dialogue = []

        end_time = start_time + max(0.0, duration)
        if dialogue and end_time > start_time:
            weights = [max(1, len(str(turn.get("text", "")).strip())) for turn in dialogue]
            total_weight = sum(weights)
            turn_start = start_time
            for turn, weight in zip(dialogue, weights):
                turn_end = turn_start + duration * weight / total_weight
                text = normalize_caption_text(str(turn.get("text", "")).strip())
                speaker = str(turn.get("speaker", "")).strip().title()
                full_text = f"{speaker}: {text}"
                chunks = _caption_chunks(full_text)
                chunk_weights = [max(1, len(chunk)) for chunk in chunks]
                total_chunk_weight = sum(chunk_weights)
                chunk_start = turn_start
                for chunk, chunk_weight in zip(chunks, chunk_weights):
                    chunk_end = chunk_start + (turn_end - turn_start) * chunk_weight / total_chunk_weight
                    entries.append({
                        "index": len(entries) + 1,
                        "start": format_time(chunk_start),
                        "end": format_time(chunk_end),
                        "text": _caption_lines(chunk),
                    })
                    chunk_start = chunk_end
                turn_start = turn_end
        else:
            text = (
                str(text_or_scene.get("text") or text_or_scene.get("narration") or "").strip()
                if isinstance(text_or_scene, dict)
                else str(text_or_scene).strip()
            )
            text = normalize_caption_text(text)
            chunks = _caption_chunks(text)
            chunk_weights = [max(1, len(chunk)) for chunk in chunks]
            total_chunk_weight = sum(chunk_weights)
            chunk_start = start_time
            for chunk, chunk_weight in zip(chunks, chunk_weights):
                chunk_end = chunk_start + (end_time - start_time) * chunk_weight / total_chunk_weight
                entries.append({
                    "index": len(entries) + 1,
                    "start": format_time(chunk_start),
                    "end": format_time(chunk_end),
                    "text": _caption_lines(chunk),
                })
                chunk_start = chunk_end
        start_time = end_time

    file_path = output_path / "captions.srt"
    with open(file_path, "w", encoding="utf-8") as f:
        for item in entries:
            f.write(f"{item['index']}\n{item['start']} --> {item['end']}\n{item['text']}\n\n")

    return str(file_path)


def build_project_subtitles(project, output_dir: str):
    scene_starts = {}
    for item in project.timeline:
        scene_id = item.get("scene_id")
        if scene_id and scene_id not in scene_starts:
            scene_starts[scene_id] = float(item.get("start", 0) or 0)
    scenes = []
    for scene in project.scenes:
        timed_scene = dict(scene)
        if scene.get("id") in scene_starts:
            timed_scene["timeline_start"] = scene_starts[scene["id"]]
        scenes.append(timed_scene)
    return build_subtitles(scenes, output_dir)


def format_time(seconds: float) -> str:
    total = int(seconds * 1000)
    hours = total // 3600000
    minutes = (total % 3600000) // 60000
    secs = (total % 60000) // 1000
    ms = total % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"

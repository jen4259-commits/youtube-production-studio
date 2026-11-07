from pathlib import Path


def build_subtitles(scene_texts, output_dir: str):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    entries = []
    start_time = 0.0

    for idx, text in enumerate(scene_texts, 1):
        end_time = start_time + 4.0
        entries.append({
            "index": idx,
            "start": format_time(start_time),
            "end": format_time(end_time),
            "text": text.strip(),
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

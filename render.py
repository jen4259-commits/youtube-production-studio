from __future__ import annotations
from pathlib import Path
import math
import numpy as np
from moviepy.editor import (
    AudioFileClip,
    ColorClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
)
from PIL import Image, ImageDraw, ImageFont

VOICEOVER_ROLES = {"narration", "voiceover"}
DUCK_LEVEL = 0.15


def _range(item, total_duration):
    start = float(item["start"])
    duration = float(item["duration"])
    if start >= total_duration:
        return start, 0.0
    return start, min(duration, max(0.0, total_duration - start))


def _narration_intervals(project):
    total_duration = project.total_duration()
    intervals = []
    for item in project.timeline:
        asset_id = item.get("asset_id")
        asset = project.get_asset_by_id(asset_id) if asset_id else None
        if asset is None:
            continue
        if asset["type"] == "audio" and item.get("role") in VOICEOVER_ROLES:
            start, duration = _range(item, total_duration)
            if duration > 0:
                intervals.append((start, start + duration))
    return intervals


def _ducked_audio(source_audio, timeline_start, duration, narration_intervals, duck_level, audio_clips):
    end = timeline_start + duration
    points = {timeline_start, end}

    for ns, ne in narration_intervals:
        if ns < end and ne > timeline_start:
            points.add(max(timeline_start, ns))
            points.add(min(end, ne))

    points = sorted(points)

    for seg_start, seg_end in zip(points, points[1:]):
        seg_len = seg_end - seg_start
        if seg_len <= 0:
            continue

        middle = (seg_start + seg_end) / 2
        narration_active = any(ns <= middle < ne for ns, ne in narration_intervals)

        volume = duck_level if narration_active else 1.0

        src_start = max(0.0, seg_start - timeline_start)
        src_end = min(source_audio.duration, seg_end - timeline_start)

        if src_end <= src_start:
            continue

        clip = (
            source_audio
            .subclip(src_start, src_end)
            .volumex(volume)
            .set_start(seg_start)
        )
        audio_clips.append(clip)


def _brand_mark(duration, width):
    image_width, image_height = 300, 66
    image = Image.new("RGBA", (image_width, image_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (0, 0, image_width - 1, image_height - 1),
        radius=12,
        fill=(0, 0, 0, 150),
        outline=(255, 255, 255, 210),
        width=2,
    )
    try:
        font = ImageFont.truetype("Arial.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
    draw.text((18, 17), "JiN:X'd", fill=(255, 255, 255, 255), font=font)
    clip = ImageClip(np.array(image)).set_duration(duration)
    return clip.set_position((max(12, width - image_width - 24), 24))


def _placeholder_frame(scene, width, height):
    image = Image.new("RGB", (width, height), (22, 26, 34))
    draw = ImageDraw.Draw(image)
    try:
        title_font = ImageFont.truetype("Arial.ttf", max(24, width // 24))
        body_font = ImageFont.truetype("Arial.ttf", max(18, width // 48))
    except OSError:
        title_font = ImageFont.load_default()
        body_font = ImageFont.load_default()

    draw.rectangle((0, 0, width - 1, height - 1), outline=(238, 190, 90), width=5)
    label = "FOOTAGE NEEDED - PLACEHOLDER"
    label_bounds = draw.textbbox((0, 0), label, font=body_font)
    draw.text(
        ((width - (label_bounds[2] - label_bounds[0])) / 2, height * 0.34),
        label,
        fill=(255, 210, 115),
        font=body_font,
    )

    title = str(scene.get("title", "Unassigned scene"))
    title_bounds = draw.textbbox((0, 0), title, font=title_font)
    draw.text(
        ((width - (title_bounds[2] - title_bounds[0])) / 2, height * 0.44),
        title,
        fill=(255, 255, 255),
        font=title_font,
    )

    cue = str(scene.get("cue", "")).strip()
    if cue:
        max_width = width * 0.78
        words = cue.split()
        lines = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if draw.textbbox((0, 0), candidate, font=body_font)[2] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        line_height = max(24, height // 24)
        top = height * 0.56
        for line in lines[:3]:
            bounds = draw.textbbox((0, 0), line, font=body_font)
            draw.text(
                ((width - (bounds[2] - bounds[0])) / 2, top),
                line,
                fill=(205, 213, 224),
                font=body_font,
            )
            top += line_height

    return np.array(image)


def render_project(project, output_path: str, width: int = 1920, height: int = 1080, fps: int = 30):
    output = Path(output_path)
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError("Render width and height must be positive integers.")
    if not isinstance(fps, (int, float)) or not math.isfinite(float(fps)) or fps <= 0:
        raise ValueError("Render fps must be finite and greater than zero.")
    output.parent.mkdir(parents=True, exist_ok=True)

    total_duration = project.total_duration()
    if total_duration <= 0:
        raise ValueError("Timeline is empty or has zero duration.")

    narration_intervals = _narration_intervals(project)

    video_clips = []
    audio_clips = []
    opened = []

    for item in project.timeline:
        asset_id = item.get("asset_id")
        asset = project.get_asset_by_id(asset_id) if asset_id else None
        start, duration = _range(item, total_duration)
        if duration <= 0:
            continue
        if item.get("role") == "placeholder":
            scene = next(
                (
                    candidate for candidate in project.scenes
                    if candidate.get("id") == item.get("scene_id")
                ),
                {},
            )
            visual = ImageClip(_placeholder_frame(scene, width, height))
            video_clips.append(
                visual.set_duration(duration).set_start(start).set_position("center")
            )
            continue
        if asset is None:
            continue

        asset_path = Path(asset["path"])
        if not asset_path.exists():
            raise FileNotFoundError(f"Media file not found: {asset_path}")

        asset_type = asset["type"]
        role = item.get("role", "video")

        if asset_type == "video":
            source = VideoFileClip(str(asset_path))
            opened.append(source)

            clip_duration = min(source.duration, duration)
            visual = source.subclip(0, clip_duration).without_audio().set_start(start)
            video_clips.append(visual)

            if source.audio is not None:
                _ducked_audio(
                    source_audio=source.audio,
                    timeline_start=start,
                    duration=clip_duration,
                    narration_intervals=narration_intervals,
                    duck_level=DUCK_LEVEL,
                    audio_clips=audio_clips,
                )

        elif asset_type == "image":
            with Image.open(asset_path) as source_image:
                source_image = source_image.convert("RGBA")
                scale = min(width / source_image.width, height / source_image.height)
                resized = source_image.resize(
                    (
                        max(1, round(source_image.width * scale)),
                        max(1, round(source_image.height * scale)),
                    ),
                    Image.Resampling.LANCZOS,
                )
                image = ImageClip(np.array(resized)).set_duration(duration)
            image = image.set_start(start).set_position(("center", "center"))
            video_clips.append(image)

        elif asset_type == "audio":
            source = AudioFileClip(str(asset_path))
            opened.append(source)

            clip_duration = min(source.duration, duration)

            if role in VOICEOVER_ROLES:
                clip = source.subclip(0, clip_duration).set_start(start)
                audio_clips.append(clip)
            else:
                _ducked_audio(
                    source_audio=source,
                    timeline_start=start,
                    duration=clip_duration,
                    narration_intervals=narration_intervals,
                    duck_level=DUCK_LEVEL,
                    audio_clips=audio_clips,
                )

    if not video_clips:
        raise ValueError("No media in the timeline.")

    background = ColorClip(size=(width, height), color=(0, 0, 0), duration=total_duration)
    video_clips.insert(0, background)
    video_clips.append(_brand_mark(total_duration, width))

    final_video = CompositeVideoClip(video_clips, size=(width, height), bg_color=(0, 0, 0))
    if audio_clips:
        final_audio = CompositeAudioClip(audio_clips).set_duration(total_duration)
        final_video = final_video.set_audio(final_audio)

    try:
        final_video.write_videofile(
            str(output),
            fps=fps,
            codec="libx264",
            audio_codec="aac",
            temp_audiofile=str(output.with_suffix(".temp-audio.m4a")),
            remove_temp=True,
        )
    finally:
        final_video.close()
        for clip in opened:
            try:
                clip.close()
            except Exception:
                pass

    return str(output)

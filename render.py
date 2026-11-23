from pathlib import Path
import math
from moviepy.editor import (
    AudioFileClip,
    ColorClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
)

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
        asset = project.get_asset_by_id(item["asset_id"])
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
        asset = project.get_asset_by_id(item["asset_id"])
        if asset is None:
            continue

        asset_path = Path(asset["path"])
        if not asset_path.exists():
            raise FileNotFoundError(f"Media file not found: {asset_path}")

        start, duration = _range(item, total_duration)
        if duration <= 0:
            continue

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
                    duck_level=0.0,
                    audio_clips=audio_clips,
                )

        elif asset_type == "image":
            image = ImageClip(str(asset_path)).set_duration(duration)
            scale = min(width / image.w, height / image.h)
            image = image.resize(scale)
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

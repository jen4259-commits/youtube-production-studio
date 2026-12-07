from __future__ import annotations
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# MoviePy 1.0.3's Pillow resize backend uses the legacy ANTIALIAS name.
# Pillow >= 10 removed it; LANCZOS is the same resampling filter.
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from moviepy.editor import (
    AudioFileClip,
    ColorClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
)
from jinxd_production import HOST_MEDIA_RELATIVE, default_library_root
from subtitles import parse_srt

VOICEOVER_ROLES = {"narration", "voiceover"}
DUCK_LEVEL = 0.15
DUCK_ATTACK_SECONDS = 0.12
DUCK_RELEASE_SECONDS = 0.25
APPROVED_NARRATION_SPEAKERS = {"karma", "anon", "justice"}


def _read_clip_duration(clip, path, media_kind):
    try:
        try:
            duration = float(clip.duration)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{media_kind} has an invalid duration: {path}") from exc
    finally:
        clip.close()
    if not math.isfinite(duration) or duration < 0:
        raise ValueError(f"{media_kind} has an invalid duration: {path}")
    return duration


def _validate_voice_sync(project):
    for item in project.timeline:
        asset_id = item.get("asset_id")
        asset = project.get_asset_by_id(asset_id) if asset_id else None
        if asset and asset.get("type") == "audio" and item.get("role") in VOICEOVER_ROLES:
            speaker = item.get("speaker_role") or asset.get("speaker_role")
            if speaker not in APPROVED_NARRATION_SPEAKERS:
                raise ValueError(
                    "Host narration must be assigned to Karma, Anon, or Justice. "
                    "Classify the audio track before rendering."
                )

    narration = _narration_intervals(project)
    ordered = sorted(narration)
    for previous, following in zip(ordered, ordered[1:]):
        if following[0] < previous[1] - 0.001:
            raise ValueError("Voice-sync check failed: host narration tracks overlap.")
    host_video = []
    total_duration = project.total_duration()
    for item in project.timeline:
        asset_id = item.get("asset_id")
        asset = project.get_asset_by_id(asset_id) if asset_id else None
        if not asset:
            continue
        if asset.get("type") != "video":
            continue
        path = Path(asset.get("path", ""))
        name = path.name.lower()
        is_host_clip = (
            item.get("role") == "production_interstitial"
            or path.parent.name.upper() == "HOST_MEDIA"
            or name.startswith((
                "00_karma_intro_2 sides".lower(),
                "justicehandoff",
                "breakin_",
                "karma_briefing_terminal_tracker",
                "00_detective_terminal_ad_break_v136",
                "10_trio_warm_outro",
            ))
        )
        if is_host_clip:
            start, duration = _range(item, total_duration)
            if duration <= 0:
                continue
            if not path.is_file():
                raise FileNotFoundError(f"Media file not found: {path}")
            source = VideoFileClip(str(path))
            source_duration = _read_clip_duration(source, path, "Host video")
            _, duration = _source_window(item, source_duration, duration)
            if duration > 0:
                host_video.append((start, start + duration))

    for voice_start, voice_end in narration:
        if any(voice_start < host_end and voice_end > host_start
               for host_start, host_end in host_video):
            raise ValueError(
                "Voice-sync check failed: narration overlaps an on-camera host clip. "
                "Use the clip's synced audio or move narration outside that interval."
            )


def _range(item, total_duration):
    if not isinstance(item, dict) or "start" not in item or "duration" not in item:
        raise ValueError("Timeline items must include start and duration values.")
    try:
        start = float(item["start"])
        duration = float(item["duration"])
        total_duration = float(total_duration)
    except (TypeError, ValueError) as exc:
        raise ValueError("Timeline start and duration must be finite numbers.") from exc
    if (
        not math.isfinite(start)
        or not math.isfinite(duration)
        or not math.isfinite(total_duration)
    ):
        raise ValueError("Timeline start and duration must be finite numbers.")
    if start < 0 or duration < 0 or total_duration < 0:
        raise ValueError("Timeline start and duration must not be negative.")
    if start >= total_duration:
        return start, 0.0
    return start, min(duration, max(0.0, total_duration - start))


def _source_window(item, source_duration, requested_duration, path=None):
    """Resolve source time independently from the timeline position."""
    offset = float(item.get("source_start", 0.0))
    length = float(source_duration)
    requested = float(requested_duration)
    if not all(math.isfinite(v) for v in (offset, length, requested)):
        raise ValueError("Source clip timing must be finite.")
    if offset < 0 or length < 0 or requested < 0:
        raise ValueError("Source clip timing cannot be negative.")
    if offset >= length and requested > 0:
        raise ValueError("Source clip start is outside the available media.")
    if offset > 0 and requested > length - offset + 0.001:
        raise ValueError(f"Requested source clip extends beyond the available media. {Path(path).name if path else ''}: offset={offset:.6f}s requested={requested:.6f}s available={length:.6f}s")
    return offset, min(requested, max(0.0, length - offset))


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
            path = Path(asset.get("path", ""))
            if not path.is_file():
                raise FileNotFoundError(f"Narration audio not found: {path}")
            source_audio = AudioFileClip(str(path))
            source_duration = _read_clip_duration(source_audio, path, "Narration audio")
            _, duration = _source_window(item, source_duration, duration)
            if duration > 0:
                intervals.append((start, start + duration))
    return intervals


def _duck_gain(t, intervals, duck_level=DUCK_LEVEL):
    """Smooth attack/release envelope, taking the strongest active duck."""
    times = np.asarray(t, dtype=float)
    gain = np.ones_like(times, dtype=float)
    for start, end in intervals:
        attack = np.clip((times - (start - DUCK_ATTACK_SECONDS)) / DUCK_ATTACK_SECONDS, 0, 1)
        release = np.clip((end + DUCK_RELEASE_SECONDS - times) / DUCK_RELEASE_SECONDS, 0, 1)
        amount = np.minimum(attack, release)
        gain = np.minimum(gain, 1.0 - (1.0 - duck_level) * amount)
    return gain


def _ducked_audio(source_audio, timeline_start, duration, narration_intervals, duck_level, audio_clips):
    duration = min(duration, source_audio.duration)
    if duration <= 0:
        return
    clip = source_audio.subclip(0, duration)
    relevant = [(a, b) for a, b in narration_intervals
                if a - DUCK_ATTACK_SECONDS < timeline_start + duration
                and b + DUCK_RELEASE_SECONDS > timeline_start]

    def mix(get_frame, t):
        samples = np.asarray(get_frame(t))
        gain = _duck_gain(np.asarray(t) + timeline_start, relevant, duck_level)
        if np.ndim(gain) and samples.ndim > np.ndim(gain):
            gain = np.expand_dims(gain, -1)
        return samples * gain

    audio_clips.append(clip.fl(mix, keep_duration=True).set_start(timeline_start))


def _brand_mark(duration, width):
    """Small translucent wordmark, never a black card."""
    image_width = max(90, round(width * .13))
    image_height = max(24, round(image_width * .22))
    image = Image.new("RGBA", (image_width, image_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = _hud_font(max(12, round(image_height * .6)), bold=True)
    draw.text((image_width / 2, image_height / 2), "JiN-Xd", anchor="mm",
              fill=(255, 255, 255, 192), font=font, stroke_width=1, stroke_fill=(0, 0, 0, 160))
    return ImageClip(np.array(image)).set_duration(duration).set_position(
        (max(8, width - image_width - round(width * .015)), round(width * .012)))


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


def _silhouette_frame(project, scene, width, height):
    verified_source_ids = {
        source.get("id")
        for source in project.sources
        if source.get("verified")
    }
    if not verified_source_ids.intersection(scene.get("source_ids", [])):
        raise ValueError(
            "Anonymous-silhouette gap mode requires a selected verified source."
        )

    library_root = Path(
        project.case_info.get("jinxd_library_root") or default_library_root()
    ).expanduser()
    badge_path = (
        library_root / HOST_MEDIA_RELATIVE / "V2_AI_Reconstruction_Glass_Badge.png"
    )
    if not badge_path.is_file():
        raise FileNotFoundError(
            f"V13.6 reconstruction badge not found: {badge_path}"
        )

    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        blend = y / max(1, height - 1)
        color = (
            int(12 + 8 * blend),
            int(20 + 10 * blend),
            int(31 + 13 * blend),
        )
        for x in range(width):
            pixels[x, y] = color

    draw = ImageDraw.Draw(image)
    center_x = width // 2
    head_radius = max(28, round(height * 0.12))
    head_top = round(height * 0.19)
    draw.ellipse(
        (
            center_x - head_radius,
            head_top,
            center_x + head_radius,
            head_top + head_radius * 2,
        ),
        fill=(4, 8, 14),
    )
    shoulder_top = head_top + head_radius * 2 - round(height * 0.03)
    draw.ellipse(
        (
            center_x - round(width * 0.22),
            shoulder_top,
            center_x + round(width * 0.22),
            height + round(height * 0.13),
        ),
        fill=(4, 8, 14),
    )
    label = "ANONYMOUS SILHOUETTE · NOT CASE FOOTAGE"
    try:
        font = ImageFont.truetype("Arial Bold.ttf", max(14, round(height * 0.026)))
    except OSError:
        font = ImageFont.load_default()
    draw.text(
        (round(width * 0.04), round(height * 0.82)),
        label,
        fill=(225, 233, 242),
        font=font,
    )

    with Image.open(badge_path) as source_badge:
        badge = source_badge.convert("RGBA")
        badge.thumbnail((round(width * 0.24), round(height * 0.16)), Image.Resampling.LANCZOS)
        image_rgba = image.convert("RGBA")
        image_rgba.alpha_composite(
            badge,
            (width - badge.width - round(width * 0.04), round(height * 0.04)),
        )
    return np.asarray(image_rgba.convert("RGB"))


def _hud_font(size, bold=False):
    names = ("Arial Bold.ttf", "DejaVuSans-Bold.ttf") if bold else ("Arial.ttf", "DejaVuSans.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _hud_fit(draw, value, font, width):
    """Fit by measured pixel width, not an arbitrary character count."""
    value = " ".join(str(value).split())
    if draw.textlength(value, font=font) <= width:
        return value
    while value and draw.textlength(value + "…", font=font) > width:
        value = value[:-1]
    return value.rstrip() + "…" if value else ""


def _opening_notice_frame(width, height):
    """Black/blue/white JiN-Xd house advisory, not an official classification."""
    image = Image.new("RGB", (width, height), (0, 0, 0))
    draw = ImageDraw.Draw(image)
    scale = height / 1080
    lines = [
        ("WARNING", .22, 76, True, (57, 159, 255)),
        ("18+  |  MATURE AUDIENCES", .36, 48, True, (255, 255, 255)),
        ("May contain disturbing evidence and strong language.", .51, 32, False, (255, 255, 255)),
        ("Legal commentary is not legal advice.", .60, 32, False, (255, 255, 255)),
        ("Reenactments, where used, are labeled.", .69, 32, False, (255, 255, 255)),
        ("JiN-Xd editorial advisory • not an official rating", .83, 22, False, (255, 255, 255)),
    ]
    for line, y, size, bold, color in lines:
        font = _hud_font(max(10, round(size * scale)), bold=bold)
        draw.text((width / 2, height * y), _hud_fit(draw, line, font, int(width * .90)),
                  font=font, anchor="mm", fill=color)
    return np.asarray(image)


def _glass_hud_frame(frame, title: str, text: str, pointer=None):
    """Clear compact glass label; preserve the underlying image without blur."""
    height, width = frame.shape[:2]
    scale = height / 1080.0
    left = max(4, round(44 * scale))
    top = max(4, round(36 * scale))
    available = min(round(620 * scale), width - 2 * left)
    if available <= 0:
        return frame
    image = Image.fromarray(frame).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    title_font = _hud_font(max(10, round(24 * scale)), bold=True)
    body_font = _hud_font(max(9, round(18 * scale)))
    pad = max(4, round(12 * scale))
    title = _hud_fit(draw, title, title_font, max(1, available - 2 * pad))
    text = _hud_fit(draw, text, body_font, max(1, available - 2 * pad))
    label_width = min(available, math.ceil(max(draw.textlength(title, font=title_font),
                      draw.textlength(text, font=body_font))) + 2 * pad)
    label_height = max(20, round((76 if text else 46) * scale))
    right, bottom = left + label_width, top + label_height
    # Only 12% background tint and 30% outline opacity; never blur evidence.
    draw.rounded_rectangle((left, top, right, bottom), radius=max(3, round(8 * scale)),
                           fill=(10, 18, 28, 30), outline=(220, 242, 255, 76),
                           width=max(1, round(scale)))
    stroke = max(1, round(1.6 * scale))
    draw.text((left + pad, top + pad), title, font=title_font, fill=(255, 255, 255, 255),
              stroke_width=stroke, stroke_fill=(0, 0, 0, 220))
    if text:
        draw.text((left + pad, top + round(39 * scale)), text, font=body_font,
                  fill=(227, 237, 245, 255), stroke_width=stroke, stroke_fill=(0, 0, 0, 220))
    # Never infer evidence coordinates. Only render a manually reviewed pointer.
    if isinstance(pointer, dict) and pointer.get("reviewed") is True:
        try:
            x, y = float(pointer["x"]), float(pointer["y"])
            if not (0.07 <= x <= 0.93 and 0.07 <= y <= 0.93):
                raise ValueError("pointer outside safe region")
            tip = (round(x * width), round(y * height))
            length = max(10, round(34 * scale))
            start = (tip[0] - length, tip[1] - length)
            line_width = max(1, round(2.5 * scale))
            draw.line([start, tip], fill=(255, 255, 255, 255), width=line_width)
            wing = max(4, round(10 * scale))
            draw.line([(tip[0] - wing, tip[1]), tip, (tip[0], tip[1] - wing)],
                      fill=(255, 255, 255, 245), width=line_width)
        except (KeyError, TypeError, ValueError, OverflowError):
            pass
    return np.asarray(Image.alpha_composite(image, overlay).convert("RGB"))


def _with_glass_hud(clip, hud):
    if not isinstance(hud, dict) or not hud.get("title"):
        return clip
    title = str(hud["title"])
    text = str(hud.get("text", ""))
    pointer = hud.get("pointer")
    return clip.fl_image(lambda frame: _glass_hud_frame(frame, title, text, pointer))


def _caption_overlay(frame, time_seconds: float, cues: list[dict]):
    active = [
        cue for cue in cues
        if cue["start"] <= time_seconds < cue["end"]
    ]
    if not active:
        return frame

    height, width = frame.shape[:2]
    scale = height / 1080.0
    font_size = max(20, round(38 * scale))
    font = None
    for font_path in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "Arial Bold.ttf",
        "Arial.ttf",
        "DejaVuSans-Bold.ttf",
    ):
        try:
            font = ImageFont.truetype(font_path, font_size)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()

    image = Image.fromarray(frame).convert("RGBA")
    text_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(text_layer)
    max_width = round(width * 0.84)
    lines = []
    for cue in active:
        for source_line in cue["text"].splitlines():
            words = source_line.split()
            current = ""
            for word in words:
                candidate = f"{current} {word}".strip()
                if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
                    current = candidate
                else:
                    if current:
                        lines.append(current)
                    current = word
            if current:
                lines.append(current)

    line_height = max(font_size + round(8 * scale), round(44 * scale))
    if not lines:return frame
    top = max(round(height*.08),round(height*.90)-len(lines)*line_height)
    stroke_width = max(1, round(2 * scale))
    pad=max(5,round(height*.012))
    if top+len(lines)*line_height+pad>height:
        raise ValueError("Caption text exceeds safe frame area.")
    panel_width=min(width-2*pad,max(draw.textbbox((0,0),line,font=font,stroke_width=stroke_width)[2] for line in lines)+4*pad)
    left=(width-panel_width)//2
    draw.rounded_rectangle((left,top-pad,left+panel_width,top+len(lines)*line_height+pad),
                           radius=pad,fill=(0,0,0,255))
    for line in lines:
        bounds = draw.textbbox((0, 0), line, font=font, stroke_width=stroke_width)
        x = max(0, (width - (bounds[2] - bounds[0])) // 2)
        draw.text(
            (x + 1, top + 2),
            line,
            font=font,
            fill=(0, 0, 0, 150),
            stroke_width=stroke_width,
            stroke_fill=(0, 0, 0, 190),
        )
        draw.text(
            (x, top),
            line,
            font=font,
            fill=(255, 255, 255, 245),
            stroke_width=stroke_width,
            stroke_fill=(0, 0, 0, 220),
        )
        top += line_height

    image.alpha_composite(text_layer)
    return np.asarray(image.convert("RGB"))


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

    _validate_voice_sync(project)
    narration_intervals = _narration_intervals(project)
    captions_path = project.root / "captions.srt"
    caption_cues = (
        parse_srt(captions_path.read_text(encoding="utf-8"))
        if captions_path.is_file()
        else []
    )

    video_clips = []
    audio_clips = []
    opened = []

    for item in project.timeline:
        asset_id = item.get("asset_id")
        asset = project.get_asset_by_id(asset_id) if asset_id else None
        start, duration = _range(item, total_duration)
        if duration <= 0:
            continue
        if item.get("role") == "opening_notice":
            frame = _opening_notice_frame(width, height)
            video_clips.append(ImageClip(frame).set_duration(duration).set_start(start))
            continue
        if item.get("role") in {"placeholder", "gap_mode"}:
            scene = next(
                (
                    candidate for candidate in project.scenes
                    if candidate.get("id") == item.get("scene_id")
                ),
                {},
            )
            frame = (
                _silhouette_frame(project, scene, width, height)
                if item.get("role") == "gap_mode"
                else _placeholder_frame(scene, width, height)
            )
            visual = _with_glass_hud(ImageClip(frame), item.get("hud"))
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
            source = VideoFileClip(str(asset_path), audio=not item.get("mute_source", False))
            opened.append(source)

            offset, clip_duration = _source_window(item, source.duration, duration, asset_path)
            visual = (
                source.subclip(offset, offset + clip_duration)
                .without_audio()
                .resize(min(width / source.w, height / source.h))
                .set_position("center")
                .set_start(start)
            )
            if item.get("video_fade_out"):
                from moviepy.video.fx.fadeout import fadeout
                visual = fadeout(visual,min(float(item["video_fade_out"]),clip_duration))
            visual = _with_glass_hud(visual, item.get("hud"))
            video_clips.append(visual)

            if source.audio is not None and not item.get("mute_source", False):
                if role == "production_interstitial":
                    audio_clips.append(
                        source.audio.subclip(offset, offset + clip_duration).set_start(start)
                    )
                else:
                    _ducked_audio(
                        source_audio=source.audio.subclip(offset, offset + clip_duration),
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
            if item.get("hud", {}).get("title") == "HOST ANIMATION PENDING":
                image = _with_glass_hud(image, item["hud"])
            video_clips.append(image)

        elif asset_type == "audio":
            source = AudioFileClip(str(asset_path))
            opened.append(source)

            offset, clip_duration = _source_window(item, source.duration, duration)

            if role in VOICEOVER_ROLES:
                clip = source.subclip(offset, offset + clip_duration).set_start(start)
                audio_clips.append(clip)
            else:
                _ducked_audio(
                    source_audio=source.subclip(offset, offset + clip_duration),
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
    notice_end = max((float(i["start"]) + float(i["duration"]) for i in project.timeline
                      if i.get("role") == "opening_notice" or i.get("embedded_opening_notice")), default=0.0)
    if total_duration > notice_end:
        video_clips.append(_brand_mark(total_duration - notice_end, width).set_start(notice_end))
        if project.case_info.get("private_review_only"):
            mark = Image.new("RGBA",(width,max(30,round(height*.055))),(0,0,0,0))
            draw = ImageDraw.Draw(mark)
            label = "PARTIAL PRIVATE REVIEW · NOT FOR PUBLICATION" if project.case_info.get("partial_private_review") else "PRIVATE RESEARCH REVIEW · NOT FOR PUBLICATION"
            draw.text((width//2,mark.height//2),label,anchor="mm",font=_hud_font(max(12,round(height*.022)),bold=True),fill=(255,255,255,220),stroke_width=1,stroke_fill=(0,0,0,180))
            video_clips.append(ImageClip(np.array(mark)).set_duration(total_duration-notice_end).set_start(notice_end).set_position(("center",round(height*.06))))

    final_video = CompositeVideoClip(video_clips, size=(width, height), bg_color=(0, 0, 0))
    if caption_cues:
        notice_intervals=[(float(i["start"]),float(i["start"])+float(i["duration"])) for i in project.timeline if i.get("role")=="opening_notice" or i.get("embedded_opening_notice")]
        def captions_visible(t):
            if project.case_info.get("signature_split_opening"):
                return not any(a<=t<b for a,b in notice_intervals)
            return t>=notice_end
        final_video = final_video.fl(
            lambda get_frame, time_seconds: _caption_overlay(
                get_frame(time_seconds), time_seconds, caption_cues
            ) if captions_visible(time_seconds) else get_frame(time_seconds)
        )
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

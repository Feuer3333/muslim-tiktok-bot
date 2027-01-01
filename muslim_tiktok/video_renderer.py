"""High-craft 9:16 vertical TikTok video renderer using Pillow + PyAV (H.264/AAC).

Renders 1080x1920 vertical videos optimized for TikTok retention:
  - TikTok UI Safe-Zone typography (nothing blocked by right-side icons or bottom captions)
  - Subtle animated Islamic 8-pointed star geometry & floating golden light particles
  - High-contrast hook, verified Quran verse card with citation badge, step-by-step takeaways
  - Word-by-word active caption highlighting + top retention progress bar
  - Zero external FFmpeg binary dependency (uses PyAV's bundled libx264 & aac encoders)
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import av
from PIL import Image, ImageDraw, ImageFont

from .config import Settings
from .script_generator import VideoScript
from .voiceover import AudioAsset

THEMES: dict[str, dict[str, tuple[int, int, int]]] = {
    "emerald": {
        "bg_top": (6, 28, 26),
        "bg_mid": (10, 48, 42),
        "bg_bottom": (4, 16, 18),
        "accent": (232, 193, 112),  # Warm gold
        "accent_soft": (45, 130, 110),
        "text": (246, 248, 247),
        "muted": (176, 202, 196),
        "card_bg": (9, 34, 32),
    },
    "midnight": {
        "bg_top": (8, 13, 30),
        "bg_mid": (16, 27, 56),
        "bg_bottom": (5, 9, 20),
        "accent": (240, 201, 125),
        "accent_soft": (72, 106, 175),
        "text": (245, 247, 252),
        "muted": (172, 186, 214),
        "card_bg": (13, 21, 44),
    },
    "gold": {
        "bg_top": (24, 18, 11),
        "bg_mid": (46, 33, 18),
        "bg_bottom": (14, 11, 8),
        "accent": (246, 206, 118),
        "accent_soft": (166, 118, 52),
        "text": (252, 249, 242),
        "muted": (214, 195, 165),
        "card_bg": (34, 25, 14),
    },
    "dawn": {
        "bg_top": (19, 17, 36),
        "bg_mid": (52, 34, 58),
        "bg_bottom": (16, 14, 26),
        "accent": (247, 197, 138),
        "accent_soft": (148, 86, 116),
        "text": (252, 246, 244),
        "muted": (208, 188, 198),
        "card_bg": (30, 22, 42),
    },
}

FONT_CANDIDATES = {
    "sans_bold": (
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ),
    "sans_regular": (
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ),
    "serif_bold": (
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "C:/Windows/Fonts/georgiab.ttf",
        "C:/Windows/Fonts/timesbd.ttf",
        "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    ),
    "serif_italic": (
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "C:/Windows/Fonts/georgiai.ttf",
        "C:/Windows/Fonts/timesi.ttf",
        "C:/Windows/Fonts/georgia.ttf",
        "/System/Library/Fonts/Supplemental/Georgia Italic.ttf",
    ),
}


def _load_font(style: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES.get(style, ()):
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


@dataclass
class Scene:
    kind: str  # "hook" | "verse" | "body" | "cta"
    text: str
    start_sec: float
    end_sec: float
    label: str = ""
    sublabel: str = ""


def build_timeline(script: VideoScript, total_duration: float | None = None) -> tuple[list[Scene], float]:
    """Allocate balanced screen timing proportional to word count for readable retention."""
    raw_items: list[tuple[str, str, str, str, float]] = [
        ("hook", script.hook, script.category.upper(), "STOP & BREATHE", 1.15),
        ("verse", f"“{script.verse_text}”", script.verse_ref, "VERIFIED QURAN REMINDER", 1.45),
    ]
    n_body = len(script.body_segments)
    for idx, seg in enumerate(script.body_segments, start=1):
        raw_items.append(("body", seg, f"STEP {idx:02d} / {n_body:02d}", script.category.upper(), 1.1))
    raw_items.append(("cta", script.cta, "SAVE & SHARE THE KHAYR", "", 1.15))

    # Weight each scene by word count (with minimum readable floor)
    weights = [max(len(item[1].split()), 6) * item[4] for item in raw_items]
    natural_duration = max(18.0, min(42.0, sum(w * 0.27 for w in weights)))
    final_duration = total_duration if total_duration and total_duration >= 12.0 else natural_duration

    total_weight = sum(weights)
    scenes: list[Scene] = []
    cursor = 0.0
    for (kind, text, label, sublabel, _), w in zip(raw_items, weights):
        dur = (w / total_weight) * final_duration
        scenes.append(
            Scene(
                kind=kind,
                text=text,
                start_sec=cursor,
                end_sec=cursor + dur,
                label=label,
                sublabel=sublabel,
            )
        )
        cursor += dur
    if scenes:
        scenes[-1].end_sec = final_duration
    return scenes, final_duration


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _create_base_background(width: int, height: int, theme: dict[str, tuple[int, int, int]]) -> Image.Image:
    """Create vertical gradient backdrop with subtle top/center ambient glow."""
    # Render a fast 1px-wide gradient column and stretch across width
    col = Image.new("RGB", (1, height))
    px = col.load()
    mid_y = int(height * 0.42)
    for y in range(height):
        if y <= mid_y:
            t = y / max(mid_y, 1)
            c = _lerp_color(theme["bg_top"], theme["bg_mid"], t)
        else:
            t = (y - mid_y) / max(height - mid_y, 1)
            c = _lerp_color(theme["bg_mid"], theme["bg_bottom"], t)
        px[0, y] = c
    bg = col.resize((width, height), Image.Resampling.BILINEAR)

    # Soft vignette & subtle Islamic archway frame overlay
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    accent = theme["accent"]

    # Delicate inner vertical border frame (safe-zone elegance)
    margin = int(width * 0.045)
    draw.rounded_rectangle(
        [margin, margin + 40, width - margin, height - margin - 40],
        radius=42,
        outline=(accent[0], accent[1], accent[2], 42),
        width=2,
    )
    return Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")


def _draw_islamic_star(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radius: float,
    angle_rad: float,
    color_rgba: tuple[int, int, int, int],
) -> None:
    """Draw a subtle Rub el Hizb (two overlapping rotated squares) geometric emblem."""
    for offset in (0.0, math.pi / 4.0):
        pts = []
        for k in range(4):
            a = angle_rad + offset + k * (math.pi / 2.0)
            pts.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))
        draw.polygon(pts, outline=color_rgba, width=2)


def _wrap_words(
    words: Sequence[str],
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    draw: ImageDraw.ImageDraw,
) -> list[list[tuple[int, str]]]:
    """Wrap words into lines while preserving each word's global index for highlighting."""
    lines: list[list[tuple[int, str]]] = []
    current_line: list[tuple[int, str]] = []
    current_str = ""
    for idx, word in enumerate(words):
        candidate = f"{current_str} {word}".strip()
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width or not current_line:
            current_line.append((idx, word))
            current_str = candidate
        else:
            lines.append(current_line)
            current_line = [(idx, word)]
            current_str = word
    if current_line:
        lines.append(current_line)
    return lines


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    cx: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill_rgba: tuple[int, int, int, int],
    outline_rgba: tuple[int, int, int, int],
    text_rgba: tuple[int, int, int, int],
    pad_x: int = 34,
    pad_y: int = 16,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x0 = cx - tw // 2 - pad_x
    x1 = cx + tw // 2 + pad_x
    y0 = y
    y1 = y + th + pad_y * 2
    draw.rounded_rectangle([x0, y0, x1, y1], radius=(y1 - y0) // 2, fill=fill_rgba, outline=outline_rgba, width=2)
    draw.text((cx - tw // 2, y0 + pad_y - bbox[1]), text, font=font, fill=text_rgba)
    return y1


def _render_frame(
    base_bg: Image.Image,
    script: VideoScript,
    scene: Scene,
    t: float,
    total_duration: float,
    theme: dict[str, tuple[int, int, int]],
    particles: list[tuple[float, float, float, float]],
    fonts: dict[str, ImageFont.FreeTypeFont | ImageFont.ImageFont],
    brand_handle: str,
) -> Image.Image:
    width, height = base_bg.size
    frame = base_bg.convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    accent = theme["accent"]
    accent_soft = theme["accent_soft"]
    text_col = theme["text"]
    muted = theme["muted"]
    card_bg = theme["card_bg"]

    # 1. Animated geometric Islamic emblem & calm floating golden dust particles
    _draw_islamic_star(
        draw,
        cx=width * 0.5,
        cy=height * 0.23,
        radius=width * 0.24,
        angle_rad=t * 0.08,
        color_rgba=(accent[0], accent[1], accent[2], 24),
    )
    _draw_islamic_star(
        draw,
        cx=width * 0.5,
        cy=height * 0.23,
        radius=width * 0.16,
        angle_rad=-t * 0.12,
        color_rgba=(accent[0], accent[1], accent[2], 18),
    )

    for px_norm, py_norm, speed, radius in particles:
        py = ((py_norm - t * speed) % 1.0) * height
        px = (px_norm + 0.015 * math.sin(t * 0.9 + py_norm * 10.0)) * width
        alpha = int(38 + 28 * math.sin(t * 2.0 + px_norm * 20.0))
        r = radius * (width / 1080.0)
        draw.ellipse([px - r, py - r, px + r, py + r], fill=(accent[0], accent[1], accent[2], max(12, alpha)))

    # 2. Top retention progress bar
    bar_margin = int(width * 0.08)
    bar_y = int(height * 0.065)
    bar_w = width - 2 * bar_margin
    bar_h = max(6, int(height * 0.0045))
    progress = max(0.0, min(1.0, t / max(total_duration, 0.1)))
    draw.rounded_rectangle(
        [bar_margin, bar_y, bar_margin + bar_w, bar_y + bar_h],
        radius=bar_h // 2,
        fill=(255, 255, 255, 40),
    )
    draw.rounded_rectangle(
        [bar_margin, bar_y, bar_margin + max(bar_h, int(bar_w * progress)), bar_y + bar_h],
        radius=bar_h // 2,
        fill=(accent[0], accent[1], accent[2], 235),
    )

    # 3. Scene fade-in/out & active word progress
    scene_dur = max(scene.end_sec - scene.start_sec, 0.1)
    local_t = max(0.0, t - scene.start_sec)
    fade_in = min(1.0, local_t / 0.25)
    fade_out = min(1.0, max(0.0, (scene.end_sec - t) / 0.2))
    alpha_factor = max(0.0, min(1.0, min(fade_in, fade_out)))
    text_alpha = int(255 * alpha_factor)

    # TikTok safe-zone center (slightly left of absolute right icons, centered visually)
    cx = width // 2
    max_text_w = int(width * 0.78)

    # Top category/step pill
    pill_y = int(height * 0.17)
    _draw_pill(
        draw,
        cx=cx,
        y=pill_y,
        text=scene.label,
        font=fonts["badge"],
        fill_rgba=(accent_soft[0], accent_soft[1], accent_soft[2], int(110 * alpha_factor)),
        outline_rgba=(accent[0], accent[1], accent[2], int(190 * alpha_factor)),
        text_rgba=(accent[0], accent[1], accent[2], text_alpha),
        pad_x=int(width * 0.032),
        pad_y=int(height * 0.008),
    )

    # Word-by-word highlighting logic
    words = scene.text.split()
    active_word_idx = min(len(words) - 1, int((local_t / scene_dur) * len(words) * 1.08))

    if scene.kind == "verse":
        main_font = fonts["verse"]
    elif scene.kind == "hook":
        main_font = fonts["hook"]
    else:
        main_font = fonts["body"]

    lines = _wrap_words(words, main_font, max_text_w, draw)
    line_sample = draw.textbbox((0, 0), "Ag", font=main_font)
    line_h = int((line_sample[3] - line_sample[1]) * 1.42)
    total_text_h = len(lines) * line_h
    block_top = int(height * 0.45) - total_text_h // 2

    # Card container for Quranic verse or CTA
    if scene.kind in ("verse", "cta"):
        pad_x = int(width * 0.055)
        pad_y = int(height * 0.038)
        card_x0 = int(width * 0.075)
        card_x1 = width - card_x0
        card_y0 = block_top - pad_y
        card_y1 = block_top + total_text_h + pad_y
        draw.rounded_rectangle(
            [card_x0, card_y0, card_x1, card_y1],
            radius=36,
            fill=(card_bg[0], card_bg[1], card_bg[2], int(195 * alpha_factor)),
            outline=(accent[0], accent[1], accent[2], int(160 * alpha_factor)),
            width=3,
        )
        if scene.sublabel:
            sub_bbox = draw.textbbox((0, 0), scene.sublabel, font=fonts["small"])
            sw = sub_bbox[2] - sub_bbox[0]
            draw.text(
                (cx - sw // 2, card_y0 - int(height * 0.032)),
                scene.sublabel,
                font=fonts["small"],
                fill=(muted[0], muted[1], muted[2], int(215 * alpha_factor)),
            )

    # Render wrapped lines with per-word highlight
    space_w = draw.textbbox((0, 0), " ", font=main_font)[2] + int(width * 0.004)
    sample_box = draw.textbbox((0, 0), "Agy", font=main_font)
    glyph_top_off = sample_box[1]
    glyph_bot_off = sample_box[3]
    for line_idx, line_words in enumerate(lines):
        word_widths = [draw.textbbox((0, 0), w, font=main_font)[2] for _, w in line_words]
        line_w = sum(word_widths) + space_w * max(0, len(line_words) - 1)
        x_cursor = cx - line_w // 2
        y_cursor = block_top + line_idx * line_h

        for (w_idx, word), ww in zip(line_words, word_widths):
            is_active = w_idx == active_word_idx
            is_spoken = w_idx < active_word_idx

            if is_active:
                # Gold highlight pill behind the currently spoken word (TikTok karaoke feel)
                pad_wx = int(width * 0.008)
                pad_wy = int(height * 0.0045)
                draw.rounded_rectangle(
                    [
                        x_cursor - pad_wx,
                        y_cursor + glyph_top_off - pad_wy,
                        x_cursor + ww + pad_wx,
                        y_cursor + glyph_bot_off + pad_wy,
                    ],
                    radius=14,
                    fill=(accent[0], accent[1], accent[2], int(235 * alpha_factor)),
                )
                word_fill = (12, 22, 22, text_alpha)
            elif is_spoken:
                word_fill = (text_col[0], text_col[1], text_col[2], text_alpha)
            else:
                word_fill = (text_col[0], text_col[1], text_col[2], int(165 * alpha_factor))

            # Subtle dark shadow for contrast
            if not is_active:
                draw.text((x_cursor + 2, y_cursor + 3), word, font=main_font, fill=(0, 0, 0, int(130 * alpha_factor)))
            draw.text((x_cursor, y_cursor), word, font=main_font, fill=word_fill)
            x_cursor += ww + space_w

    # 4. Persistent subtle verse badge & brand watermark above TikTok bottom UI safe zone
    footer_y = int(height * 0.745)
    ref_line = f"{script.verse_ref}  •  {brand_handle}"
    ref_bbox = draw.textbbox((0, 0), ref_line, font=fonts["small"])
    rw = ref_bbox[2] - ref_bbox[0]
    draw.text(
        (cx - rw // 2, footer_y),
        ref_line,
        font=fonts["small"],
        fill=(muted[0], muted[1], muted[2], 195),
    )

    # Subtle transparent AI-assisted disclosure inside safe zone
    ai_note = "AI-assisted reminder • Verified Quran citation"
    ai_bbox = draw.textbbox((0, 0), ai_note, font=fonts["tiny"])
    aw = ai_bbox[2] - ai_bbox[0]
    draw.text(
        (cx - aw // 2, footer_y + int(height * 0.026)),
        ai_note,
        font=fonts["tiny"],
        fill=(muted[0], muted[1], muted[2], 125),
    )

    return Image.alpha_composite(frame, overlay).convert("RGB")


def render_tiktok_video(
    script: VideoScript,
    audio_asset: AudioAsset,
    out_mp4: Path,
    settings: Settings,
) -> Path:
    """Render a vertical 9:16 H.264/AAC MP4 ready for TikTok Content Posting API."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    width = settings.video_width
    height = settings.video_height
    fps = settings.video_fps

    theme = THEMES.get(script.theme, THEMES["emerald"])
    scenes, duration = build_timeline(script, total_duration=audio_asset.duration_sec)
    total_frames = int(math.ceil(duration * fps))

    scale = width / 1080.0
    fonts = {
        "hook": _load_font("sans_bold", max(28, int(68 * scale))),
        "body": _load_font("sans_bold", max(26, int(58 * scale))),
        "verse": _load_font("serif_italic", max(26, int(54 * scale))),
        "badge": _load_font("sans_bold", max(16, int(30 * scale))),
        "small": _load_font("sans_regular", max(14, int(28 * scale))),
        "tiny": _load_font("sans_regular", max(12, int(21 * scale))),
    }

    base_bg = _create_base_background(width, height, theme)
    rng = random.Random(hash(script.topic_id) & 0xFFFFFFFF)
    particles = [
        (rng.uniform(0.08, 0.92), rng.uniform(0.0, 1.0), rng.uniform(0.012, 0.032), rng.uniform(3.0, 8.5))
        for _ in range(28)
    ]

    with av.open(str(out_mp4), mode="w", format="mp4", options={"movflags": "+faststart"}) as output:
        video_stream = output.add_stream("libx264", rate=fps)
        video_stream.width = width
        video_stream.height = height
        video_stream.pix_fmt = "yuv420p"
        video_stream.options = {"preset": "veryfast", "crf": "23"}

        audio_stream = output.add_stream("aac", rate=44100)
        audio_stream.bit_rate = 128000

        # 1. Encode video frames
        scene_idx = 0
        next_pct = 25
        for frame_i in range(total_frames):
            t = frame_i / float(fps)
            while scene_idx + 1 < len(scenes) and t >= scenes[scene_idx].end_sec:
                scene_idx += 1
            pil_img = _render_frame(
                base_bg=base_bg,
                script=script,
                scene=scenes[scene_idx],
                t=t,
                total_duration=duration,
                theme=theme,
                particles=particles,
                fonts=fonts,
                brand_handle=settings.brand_handle,
            )
            av_frame = av.VideoFrame.from_image(pil_img)
            for packet in video_stream.encode(av_frame):
                output.mux(packet)
            pct = int(((frame_i + 1) / max(total_frames, 1)) * 100)
            if pct >= next_pct:
                print(f"[Video] Rendering {pct}%...", flush=True)
                next_pct += 25

        for packet in video_stream.encode():
            output.mux(packet)

        # 2. Transcode & mux audio track to AAC 44.1kHz stereo
        resampler = av.audio.resampler.AudioResampler(format="fltp", layout="stereo", rate=44100)
        with av.open(str(audio_asset.path)) as in_audio:
            max_samples = int(duration * 44100)
            written_samples = 0
            for a_frame in in_audio.decode(audio=0):
                for resampled in resampler.resample(a_frame):
                    if written_samples >= max_samples:
                        break
                    resampled.pts = None
                    for packet in audio_stream.encode(resampled):
                        output.mux(packet)
                    written_samples += resampled.samples
                if written_samples >= max_samples:
                    break
        for packet in audio_stream.encode():
            output.mux(packet)

    return out_mp4

"""Cinematic 9:16 emotional Islamic TikTok video renderer (Pillow + PyAV H.264/AAC).

Visual upgrades aligned with 2026-2027 viral Muslim TikTok trends:
  - Atmospheric late-night backdrop: twilight sky gradient, glowing crescent moon,
    twinkling stars, layered misty mountains + tranquil masjid dome & minarets silhouette,
    soft diagonal night-rain streaks, drifting golden embers, and warm breathing spotlight.
  - True millisecond-accurate audio-to-scene synchronization via AudioAsset.beat_timings.
  - Dedicated Arabic + English Quran Recitation & Native Arabic Dhikr cards with
    cross-platform RTL Arabic shaping (native libraqm on Linux, arabic-reshaper + python-bidi
    on Windows) and gentle live audio-wave bars during Qari recitation.
  - 48 kHz / 192 kbps AAC audio export so Qari Tajweed remains crystal clear on TikTok.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import av
from PIL import Image, ImageDraw, ImageFont, features as pil_features

from .config import Settings
from .script_generator import ScriptBeat, VideoScript
from .voiceover import AudioAsset

THEMES: dict[str, dict[str, tuple[int, int, int]]] = {
    "emerald": {
        "bg_top": (4, 15, 19),
        "bg_mid": (9, 38, 36),
        "bg_bottom": (3, 10, 13),
        "horizon": (5, 18, 18),
        "accent": (238, 199, 118),
        "accent_bright": (252, 228, 166),
        "accent_soft": (38, 112, 96),
        "text": (246, 249, 248),
        "muted": (175, 202, 196),
        "card_bg": (7, 26, 26),
    },
    "midnight": {
        "bg_top": (5, 9, 24),
        "bg_mid": (15, 27, 58),
        "bg_bottom": (4, 7, 17),
        "horizon": (6, 11, 28),
        "accent": (242, 204, 128),
        "accent_bright": (254, 232, 175),
        "accent_soft": (62, 94, 164),
        "text": (246, 248, 253),
        "muted": (174, 189, 218),
        "card_bg": (10, 18, 40),
    },
    "gold": {
        "bg_top": (18, 13, 8),
        "bg_mid": (44, 30, 16),
        "bg_bottom": (10, 8, 6),
        "horizon": (20, 14, 9),
        "accent": (248, 208, 120),
        "accent_bright": (255, 234, 176),
        "accent_soft": (152, 106, 46),
        "text": (252, 249, 242),
        "muted": (214, 194, 162),
        "card_bg": (28, 20, 12),
    },
    "dawn": {
        "bg_top": (14, 13, 30),
        "bg_mid": (48, 30, 56),
        "bg_bottom": (12, 11, 22),
        "horizon": (18, 14, 32),
        "accent": (248, 198, 138),
        "accent_bright": (255, 228, 186),
        "accent_soft": (136, 76, 110),
        "text": (252, 246, 245),
        "muted": (210, 188, 200),
        "card_bg": (26, 19, 38),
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
    "arabic": (
        "C:/Windows/Fonts/trado.ttf",
        "C:/Windows/Fonts/tradobdo.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/GeezaPro.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ),
}

HAS_RAQM = bool(pil_features.check("raqm"))


def _load_font(style: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES.get(style, ()):
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def shape_arabic_text(text: str) -> tuple[str, dict[str, str]]:
    """Shape Arabic script cleanly on both Linux (libraqm) and Windows (arabic_reshaper + bidi)."""
    if HAS_RAQM:
        return text, {"direction": "rtl"}
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped), {}
    except ImportError:
        return text, {}


@dataclass
class Scene:
    kind: str  # "hook" | "quran" | "body" | "dhikr_intro" | "arabic_dhikr" | "cta"
    text_en: str
    text_ar: str
    start_sec: float
    speech_end_sec: float
    end_sec: float
    label: str = ""
    sublabel: str = ""


def build_timeline(script: VideoScript, audio_asset: AudioAsset | None = None) -> tuple[list[Scene], float]:
    """Use exact audio beat timestamps when available, or estimate cleanly for custom audio."""
    if audio_asset and audio_asset.beat_timings:
        scenes = [
            Scene(
                kind=bt.beat.kind,
                text_en=bt.beat.display_en,
                text_ar=bt.beat.display_ar,
                start_sec=bt.start_sec,
                speech_end_sec=bt.speech_end_sec,
                end_sec=bt.end_sec,
                label=bt.beat.label,
                sublabel=bt.beat.sublabel,
            )
            for bt in audio_asset.beat_timings
        ]
        return scenes, audio_asset.duration_sec

    beats: list[ScriptBeat] = script.beats
    weights = [max(len((b.display_en or b.display_ar).split()), 6) * (1.5 if b.kind == "quran" else 1.1) for b in beats]
    natural = max(20.0, min(46.0, sum(w * 0.28 for w in weights)))
    total_dur = audio_asset.duration_sec if audio_asset and audio_asset.duration_sec >= 12.0 else natural
    total_w = sum(weights) or 1.0

    scenes = []
    cursor = 0.0
    for b, w in zip(beats, weights):
        dur = (w / total_w) * total_dur
        scenes.append(
            Scene(
                kind=b.kind,
                text_en=b.display_en,
                text_ar=b.display_ar,
                start_sec=cursor,
                speech_end_sec=cursor + dur * 0.88,
                end_sec=cursor + dur,
                label=b.label,
                sublabel=b.sublabel,
            )
        )
        cursor += dur
    if scenes:
        scenes[-1].end_sec = total_dur
    return scenes, total_dur


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _create_cinematic_backdrop(
    width: int,
    height: int,
    theme: dict[str, tuple[int, int, int]],
    theme_name: str = "emerald",
) -> Image.Image:
    """Create an atmospheric backdrop adapted to the episode mood (twilight moon vs warm dawn/gold)."""
    col = Image.new("RGB", (1, height))
    px = col.load()
    mid_y = int(height * 0.48)
    for y in range(height):
        if y <= mid_y:
            c = _lerp_color(theme["bg_top"], theme["bg_mid"], y / max(mid_y, 1))
        else:
            c = _lerp_color(theme["bg_mid"], theme["bg_bottom"], (y - mid_y) / max(height - mid_y, 1))
        px[0, y] = c
    bg = col.resize((width, height), Image.Resampling.BILINEAR).convert("RGBA")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    accent = theme["accent"]
    horizon = theme["horizon"]
    is_night_theme = theme_name in ("midnight", "emerald")

    # 1. Soft dark top/bottom atmospheric cinema framing
    for step in range(28):
        a = max(0, int(90 * (1.0 - step / 28.0) ** 2))
        band_h = max(4, int(height * 0.008))
        draw.rectangle([0, step * band_h, width, (step + 1) * band_h], fill=(0, 0, 0, a))
        draw.rectangle([0, height - (step + 1) * band_h, width, height - step * band_h], fill=(0, 0, 0, a))

    # 2. Sky celestial motif: crescent moon on night themes, warm sunbeam aura on dawn/gold themes
    if is_night_theme:
        moon_cx = int(width * 0.78)
        moon_cy = int(height * 0.125)
        for r_norm, alpha in [(0.30, 8), (0.21, 14), (0.14, 22), (0.085, 34)]:
            r = int(width * r_norm)
            draw.ellipse([moon_cx - r, moon_cy - r, moon_cx + r, moon_cy + r], fill=(accent[0], accent[1], accent[2], alpha))

        mr = int(width * 0.044)
        moon_mask = Image.new("L", (width, height), 0)
        md = ImageDraw.Draw(moon_mask)
        md.ellipse([moon_cx - mr, moon_cy - mr, moon_cx + mr, moon_cy + mr], fill=255)
        cr = int(mr * 0.85)
        md.ellipse(
            [
                moon_cx - int(mr * 0.36) - cr,
                moon_cy - int(mr * 0.24) - cr,
                moon_cx - int(mr * 0.36) + cr,
                moon_cy - int(mr * 0.24) + cr,
            ],
            fill=0,
        )
        moon_layer = Image.new(
            "RGBA",
            (width, height),
            (theme["accent_bright"][0], theme["accent_bright"][1], theme["accent_bright"][2], 235),
        )
        overlay.paste(moon_layer, (0, 0), moon_mask)
    else:
        # Warm uplifting sunrise/golden-hour radiance at top center
        sun_cx, sun_cy = width // 2, int(height * 0.12)
        for r_norm, alpha in [(0.52, 8), (0.36, 13), (0.22, 18), (0.11, 24)]:
            r = int(width * r_norm)
            draw.ellipse([sun_cx - r, sun_cy - r, sun_cx + r, sun_cy + r], fill=(accent[0], accent[1], accent[2], alpha))

    # Central soft aura behind text for depth & emotion
    cx, cy = width // 2, int(height * 0.46)
    for r_norm, alpha in [(0.56, 10), (0.40, 15), (0.26, 20)]:
        r = int(width * r_norm)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(theme["accent_soft"][0], theme["accent_soft"][1], theme["accent_soft"][2], alpha))

    # Warm horizon backlight behind the Masjid dome so the silhouette glows cinematically
    dome_cx = width // 2
    dome_y = int(height * 0.86)
    for r_norm, alpha in [(0.44, 14), (0.30, 22), (0.18, 30)]:
        rx = int(width * r_norm)
        ry = int(height * r_norm * 0.24)
        draw.ellipse([dome_cx - rx, dome_y - ry, dome_cx + rx, dome_y + ry], fill=(accent[0], accent[1], accent[2], alpha))

    # 3. Distant misty twilight hills & peaceful Masjid silhouette along bottom horizon
    base_y = int(height * 0.845)
    hill1 = [(0, height), (0, base_y + 20)]
    for x in range(0, width + 40, 40):
        hy = base_y - int(height * 0.025 * math.sin(x / width * math.pi * 1.4)) - int(height * 0.012 * math.cos(x / width * math.pi * 3.1))
        hill1.append((x, hy))
    hill1.append((width, height))
    draw.polygon(hill1, fill=(horizon[0] + 6, horizon[1] + 10, horizon[2] + 10, 165))

    dome_r = int(width * 0.13)
    sil_col = (horizon[0], horizon[1], horizon[2], 235)
    draw.pieslice([dome_cx - dome_r, dome_y - dome_r, dome_cx + dome_r, dome_y + dome_r], 180, 360, fill=sil_col)
    for side in (-1, 1):
        sr = int(width * 0.068)
        sx = dome_cx + side * int(width * 0.16)
        draw.pieslice([sx - sr, dome_y - sr + 16, sx + sr, dome_y + sr + 16], 180, 360, fill=sil_col)
        mx = dome_cx + side * int(width * 0.27)
        mw = int(width * 0.016)
        mh = int(height * 0.11)
        draw.rectangle([mx - mw, dome_y - mh, mx + mw, height], fill=sil_col)
        draw.polygon([(mx - mw - 4, dome_y - mh), (mx + mw + 4, dome_y - mh), (mx, dome_y - mh - int(height * 0.032))], fill=sil_col)
    draw.rectangle([0, dome_y, width, height], fill=sil_col)
    draw.rectangle([0, dome_y - 2, width, dome_y + 1], fill=(accent[0], accent[1], accent[2], 38))

    return Image.alpha_composite(bg, overlay).convert("RGB")


def _wrap_words(
    words: Sequence[str],
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    draw: ImageDraw.ImageDraw,
    extra_space: int = 0,
) -> list[list[tuple[int, str]]]:
    lines: list[list[tuple[int, str]]] = []
    current_line: list[tuple[int, str]] = []
    current_str = ""
    for idx, word in enumerate(words):
        candidate = f"{current_str} {word}".strip()
        bbox = draw.textbbox((0, 0), candidate, font=font)
        est_w = (bbox[2] - bbox[0]) + extra_space * len(current_line)
        if est_w <= max_width or not current_line:
            current_line.append((idx, word))
            current_str = candidate
        else:
            lines.append(current_line)
            current_line = [(idx, word)]
            current_str = word
    if current_line:
        lines.append(current_line)
    return lines


def _wrap_arabic_lines(
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    draw: ImageDraw.ImageDraw,
) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur: list[str] = []
    for w in words:
        cand = " ".join(cur + [w])
        shaped, kwargs = shape_arabic_text(cand)
        bbox = draw.textbbox((0, 0), shaped, font=font, **kwargs)
        if (bbox[2] - bbox[0]) <= max_width or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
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
    pad_x: int,
    pad_y: int,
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


def _draw_audio_wave(
    draw: ImageDraw.ImageDraw,
    cx: int,
    y: int,
    t: float,
    active: bool,
    color_rgba: tuple[int, int, int, int],
    scale: float,
) -> None:
    """Subtle breathing audio equalizer bars shown during Qari recitation & Arabic Dhikr."""
    bars = 15
    spacing = int(16 * scale)
    bar_w = max(3, int(6 * scale))
    start_x = cx - ((bars - 1) * spacing) // 2
    for i in range(bars):
        dist_center = abs(i - bars // 2) / float(bars // 2)
        envelope = max(0.22, 1.0 - dist_center * 0.72)
        if active:
            wave_h = (0.35 + 0.65 * abs(math.sin(t * 5.2 + i * 0.68))) * envelope * 42.0 * scale
        else:
            wave_h = 6.0 * scale * envelope
        bh = max(4, int(wave_h))
        bx = start_x + i * spacing
        draw.rounded_rectangle([bx - bar_w // 2, y - bh // 2, bx + bar_w // 2, y + bh // 2], radius=bar_w // 2, fill=color_rgba)


def _render_frame(
    base_bg: Image.Image,
    script: VideoScript,
    scene: Scene,
    t: float,
    total_duration: float,
    theme: dict[str, tuple[int, int, int]],
    stars: list[tuple[float, float, float, float]],
    rain_drops: list[tuple[float, float, float, float]],
    embers: list[tuple[float, float, float, float]],
    fonts: dict[str, ImageFont.FreeTypeFont | ImageFont.ImageFont],
    brand_handle: str,
) -> Image.Image:
    width, height = base_bg.size
    scale = width / 1080.0
    frame = base_bg.convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    accent = theme["accent"]
    accent_bright = theme["accent_bright"]
    accent_soft = theme["accent_soft"]
    text_col = theme["text"]
    muted = theme["muted"]
    card_bg = theme["card_bg"]

    # 1. Twinkling stars in upper twilight sky
    for sx_n, sy_n, phase, r_base in stars:
        twinkle = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 1.9 + phase))
        a = int(165 * twinkle)
        sx, sy = sx_n * width, sy_n * height
        r = r_base * scale
        draw.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(accent_bright[0], accent_bright[1], accent_bright[2], a))

    # 2. Soft diagonal night-rain streaks (moody cinematic atmosphere)
    for rx_n, ry_n, speed, length in rain_drops:
        ry = ((ry_n + t * speed) % 1.05) * height
        rx = ((rx_n - t * speed * 0.14) % 1.0) * width
        l_px = length * scale
        draw.line([(rx, ry), (rx - l_px * 0.18, ry + l_px)], fill=(210, 230, 232, 22), width=max(1, int(1.5 * scale)))

    # 3. Slowly rising warm golden light embers
    for ex_n, ey_n, speed, rad in embers:
        ey = ((ey_n - t * speed) % 1.0) * height
        ex = (ex_n + 0.016 * math.sin(t * 0.8 + ey_n * 9.0)) * width
        a = int(45 + 35 * math.sin(t * 1.7 + ex_n * 18.0))
        r = rad * scale
        draw.ellipse([ex - r, ey - r, ex + r, ey + r], fill=(accent[0], accent[1], accent[2], max(14, a)))

    # 4. Subtle top retention progress bar
    bar_margin = int(width * 0.08)
    bar_y = int(height * 0.055)
    bar_w = width - 2 * bar_margin
    bar_h = max(5, int(height * 0.004))
    progress = max(0.0, min(1.0, t / max(total_duration, 0.1)))
    draw.rounded_rectangle([bar_margin, bar_y, bar_margin + bar_w, bar_y + bar_h], radius=bar_h // 2, fill=(255, 255, 255, 34))
    draw.rounded_rectangle(
        [bar_margin, bar_y, bar_margin + max(bar_h, int(bar_w * progress)), bar_y + bar_h],
        radius=bar_h // 2,
        fill=(accent[0], accent[1], accent[2], 230),
    )

    # 5. Smooth emotional cross-fade (380ms fade in, 260ms fade out)
    local_t = max(0.0, t - scene.start_sec)
    fade_in = min(1.0, local_t / 0.38)
    fade_out = min(1.0, max(0.0, (scene.end_sec - t) / 0.26))
    alpha_f = max(0.0, min(1.0, min(fade_in, fade_out)))
    text_alpha = int(255 * alpha_f)
    # Gentle upward drift on entrance (18px -> 0px) for filmic polish
    drift_y = int((1.0 - fade_in) * 18 * scale)

    cx = width // 2
    max_text_w = int(width * 0.80)

    # Top episode / reference pill inside safe zone
    pill_y = int(height * 0.165)
    _draw_pill(
        draw,
        cx=cx,
        y=pill_y,
        text=scene.label,
        font=fonts["badge"],
        fill_rgba=(accent_soft[0], accent_soft[1], accent_soft[2], int(105 * alpha_f)),
        outline_rgba=(accent[0], accent[1], accent[2], int(195 * alpha_f)),
        text_rgba=(accent_bright[0], accent_bright[1], accent_bright[2], text_alpha),
        pad_x=int(width * 0.034),
        pad_y=int(height * 0.008),
    )

    # 6. Scene-specific emotional typography layout
    is_speaking = t <= scene.speech_end_sec

    if scene.kind in ("quran", "arabic_dhikr") and scene.text_ar:
        # Bilingual Arabic + English Mushaf/Dhikr Card (viral Quran TikTok aesthetic!)
        ar_font = fonts["arabic"]
        tr_font = fonts["translation"]
        ar_lines = _wrap_arabic_lines(scene.text_ar, ar_font, int(width * 0.74), draw)
        tr_words = scene.text_en.split()
        tr_lines = _wrap_words(tr_words, tr_font, int(width * 0.74), draw)

        ar_sample = draw.textbbox((0, 0), "اللَّهِ", font=ar_font)
        ar_line_h = int(max(40 * scale, (ar_sample[3] - ar_sample[1]) * 1.62))
        tr_sample = draw.textbbox((0, 0), "Ag", font=tr_font)
        tr_line_h = int((tr_sample[3] - tr_sample[1]) * 1.48)

        ar_block_h = len(ar_lines) * ar_line_h
        tr_block_h = len(tr_lines) * tr_line_h
        divider_gap = int(height * 0.034)
        wave_gap = int(height * 0.036)
        inner_h = ar_block_h + divider_gap + tr_block_h + wave_gap

        card_pad_y = int(height * 0.038)
        content_top = int(height * 0.455) - inner_h // 2 + drift_y
        card_x0 = int(width * 0.075)
        card_x1 = width - card_x0
        card_y0 = content_top - card_pad_y
        card_y1 = content_top + inner_h + card_pad_y

        # Translucent dark velvet glass card with warm gold border
        draw.rounded_rectangle(
            [card_x0, card_y0, card_x1, card_y1],
            radius=int(36 * scale),
            fill=(card_bg[0], card_bg[1], card_bg[2], int(205 * alpha_f)),
            outline=(accent[0], accent[1], accent[2], int(175 * alpha_f)),
            width=max(2, int(3 * scale)),
        )

        if scene.sublabel:
            sb = draw.textbbox((0, 0), scene.sublabel, font=fonts["small"])
            sw = sb[2] - sb[0]
            draw.text(
                (cx - sw // 2, card_y0 - int(height * 0.034)),
                scene.sublabel,
                font=fonts["small"],
                fill=(muted[0], muted[1], muted[2], int(225 * alpha_f)),
            )

        # Render glowing Arabic lines (RTL shaped!)
        y_cur = content_top
        for ar_line in ar_lines:
            shaped, rtl_kwargs = shape_arabic_text(ar_line)
            bb = draw.textbbox((0, 0), shaped, font=ar_font, **rtl_kwargs)
            lw = bb[2] - bb[0]
            tx = cx - lw // 2
            # Soft shadow for readability after TikTok video compression
            draw.text((tx + 2, y_cur + 3), shaped, font=ar_font, fill=(0, 0, 0, int(155 * alpha_f)), **rtl_kwargs)
            draw.text(
                (tx, y_cur),
                shaped,
                font=ar_font,
                fill=(accent_bright[0], accent_bright[1], accent_bright[2], text_alpha),
                **rtl_kwargs,
            )
            y_cur += ar_line_h

        # Ornamental golden divider line with center diamond
        div_y = y_cur + divider_gap // 2 - int(6 * scale)
        div_half = int(width * 0.19)
        draw.line([(cx - div_half, div_y), (cx - int(14 * scale), div_y)], fill=(accent[0], accent[1], accent[2], int(140 * alpha_f)), width=2)
        draw.line([(cx + int(14 * scale), div_y), (cx + div_half, div_y)], fill=(accent[0], accent[1], accent[2], int(140 * alpha_f)), width=2)
        dm = int(6 * scale)
        draw.polygon([(cx, div_y - dm), (cx + dm, div_y), (cx, div_y + dm), (cx - dm, div_y)], fill=(accent[0], accent[1], accent[2], int(210 * alpha_f)))

        # Render English translation gently underneath
        y_tr = y_cur + divider_gap
        for tr_line_words in tr_lines:
            line_str = " ".join(w for _, w in tr_line_words)
            bb = draw.textbbox((0, 0), line_str, font=tr_font)
            lw = bb[2] - bb[0]
            draw.text((cx - lw // 2 + 2, y_tr + 2), line_str, font=tr_font, fill=(0, 0, 0, int(130 * alpha_f)))
            draw.text((cx - lw // 2, y_tr), line_str, font=tr_font, fill=(text_col[0], text_col[1], text_col[2], int(240 * alpha_f)))
            y_tr += tr_line_h

        # Live breathing acoustic bars while Qari or Arabic voice speaks!
        _draw_audio_wave(
            draw,
            cx=cx,
            y=y_tr + wave_gap // 2,
            t=t,
            active=is_speaking,
            color_rgba=(accent[0], accent[1], accent[2], int(205 * alpha_f)),
            scale=scale,
        )

    else:
        # Emotional English Hook / Reflection / CTA with synced word-by-word glow
        main_font = fonts["hook"] if scene.kind == "hook" else fonts["body"]
        words = scene.text_en.split()
        speech_dur = max(scene.speech_end_sec - scene.start_sec, 0.2)
        if words:
            progress_words = min(1.0, max(0.0, local_t / speech_dur))
            active_word_idx = min(len(words) - 1, int(progress_words * len(words)))
        else:
            active_word_idx = -1

        extra_sp = int(width * 0.004)
        lines = _wrap_words(words, main_font, max_text_w, draw, extra_space=extra_sp)
        sample_box = draw.textbbox((0, 0), "Agy", font=main_font)
        glyph_top = sample_box[1]
        glyph_bot = sample_box[3]
        line_h = int((glyph_bot - glyph_top) * 1.46)
        total_text_h = len(lines) * line_h
        block_top = int(height * 0.445) - total_text_h // 2 + drift_y

        if scene.kind == "cta":
            pad_y = int(height * 0.036)
            card_x0 = int(width * 0.075)
            draw.rounded_rectangle(
                [card_x0, block_top - pad_y, width - card_x0, block_top + total_text_h + pad_y],
                radius=int(34 * scale),
                fill=(card_bg[0], card_bg[1], card_bg[2], int(185 * alpha_f)),
                outline=(accent[0], accent[1], accent[2], int(145 * alpha_f)),
                width=max(2, int(2.5 * scale)),
            )

        space_w = draw.textbbox((0, 0), " ", font=main_font)[2] + extra_sp
        for line_idx, line_words in enumerate(lines):
            word_widths = [draw.textbbox((0, 0), w, font=main_font)[2] for _, w in line_words]
            line_w = sum(word_widths) + space_w * max(0, len(line_words) - 1)
            x_cur = cx - line_w // 2
            y_cur = block_top + line_idx * line_h

            for (w_idx, word), ww in zip(line_words, word_widths):
                is_active = is_speaking and w_idx == active_word_idx
                is_spoken = (not is_speaking) or (w_idx < active_word_idx)

                if is_active:
                    pad_wx = int(width * 0.008)
                    pad_wy = int(height * 0.0045)
                    draw.rounded_rectangle(
                        [
                            x_cur - pad_wx,
                            y_cur + glyph_top - pad_wy,
                            x_cur + ww + pad_wx,
                            y_cur + glyph_bot + pad_wy,
                        ],
                        radius=int(14 * scale),
                        fill=(accent[0], accent[1], accent[2], int(235 * alpha_f)),
                    )
                    word_fill = (10, 18, 18, text_alpha)
                elif is_spoken:
                    word_fill = (text_col[0], text_col[1], text_col[2], text_alpha)
                else:
                    word_fill = (text_col[0], text_col[1], text_col[2], int(148 * alpha_f))

                if not is_active:
                    draw.text((x_cur + 2, y_cur + 3), word, font=main_font, fill=(0, 0, 0, int(155 * alpha_f)))
                draw.text((x_cur, y_cur), word, font=main_font, fill=word_fill)
                x_cur += ww + space_w

    # 7. Persistent footer inside TikTok safe zone (above bottom caption & username area)
    footer_y = int(height * 0.745)
    ref_line = f"{script.verse_ref}  •  {brand_handle}"
    ref_bb = draw.textbbox((0, 0), ref_line, font=fonts["small"])
    draw.text((cx - (ref_bb[2] - ref_bb[0]) // 2, footer_y), ref_line, font=fonts["small"], fill=(muted[0], muted[1], muted[2], 210))

    ai_note = "AI-assisted reminder • Authentic Quran recitation"
    ai_bb = draw.textbbox((0, 0), ai_note, font=fonts["tiny"])
    draw.text(
        (cx - (ai_bb[2] - ai_bb[0]) // 2, footer_y + int(height * 0.025)),
        ai_note,
        font=fonts["tiny"],
        fill=(muted[0], muted[1], muted[2], 130),
    )

    return Image.alpha_composite(frame, overlay).convert("RGB")


def render_tiktok_video(
    script: VideoScript,
    audio_asset: AudioAsset,
    out_mp4: Path,
    settings: Settings,
) -> Path:
    """Render a cinematic 9:16 H.264/AAC MP4 synced to multi-voice audio."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    width = settings.video_width
    height = settings.video_height
    fps = settings.video_fps

    theme = THEMES.get(script.theme, THEMES["emerald"])
    scenes, duration = build_timeline(script, audio_asset=audio_asset)
    total_frames = int(math.ceil(duration * fps))

    scale = width / 1080.0
    fonts = {
        "hook": _load_font("sans_bold", max(26, int(62 * scale))),
        "body": _load_font("sans_bold", max(24, int(56 * scale))),
        "arabic": _load_font("arabic", max(26, int(58 * scale))),
        "translation": _load_font("serif_italic", max(20, int(38 * scale))),
        "badge": _load_font("sans_bold", max(15, int(28 * scale))),
        "small": _load_font("sans_regular", max(14, int(27 * scale))),
        "tiny": _load_font("sans_regular", max(12, int(20 * scale))),
    }

    base_bg = _create_cinematic_backdrop(width, height, theme, theme_name=script.theme)
    rng = random.Random(hash(script.topic_id) & 0xFFFFFFFF)
    is_night_theme = script.theme in ("midnight", "emerald")
    stars = (
        [(rng.uniform(0.05, 0.95), rng.uniform(0.06, 0.34), rng.uniform(0, 6.28), rng.uniform(1.6, 3.8)) for _ in range(32)]
        if is_night_theme
        else [(rng.uniform(0.08, 0.92), rng.uniform(0.08, 0.28), rng.uniform(0, 6.28), rng.uniform(1.4, 2.8)) for _ in range(12)]
    )
    rain_drops = (
        [(rng.uniform(0.0, 1.0), rng.uniform(0.0, 1.0), rng.uniform(0.18, 0.34), rng.uniform(28, 54)) for _ in range(28)]
        if is_night_theme
        else []
    )
    embers = [(rng.uniform(0.08, 0.92), rng.uniform(0.0, 1.0), rng.uniform(0.012, 0.028), rng.uniform(2.5, 6.5)) for _ in range(26)]

    with av.open(str(out_mp4), mode="w", format="mp4", options={"movflags": "+faststart"}) as output:
        video_stream = output.add_stream("libx264", rate=fps)
        video_stream.width = width
        video_stream.height = height
        video_stream.pix_fmt = "yuv420p"
        video_stream.options = {"preset": "veryfast", "crf": "21"}

        audio_stream = output.add_stream("aac", rate=48000)
        audio_stream.bit_rate = 192000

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
                stars=stars,
                rain_drops=rain_drops,
                embers=embers,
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

        # High-quality 48kHz stereo AAC muxing (preserves Qari Tajweed detail)
        resampler = av.audio.resampler.AudioResampler(format="fltp", layout="stereo", rate=48000)
        with av.open(str(audio_asset.path)) as in_audio:
            max_samples = int(duration * 48000)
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

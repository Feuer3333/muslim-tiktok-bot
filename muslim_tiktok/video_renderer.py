"""Viral-Grade 9:16 Cinematic Islamic TikTok Renderer (Pillow + PyAV H.264/AAC).

v3 Viral Retention Engine:
  - Dynamic Scene Cuts on EVERY Beat:
      * Real 9:16 slow-motion Pexels / custom B-roll MP4 clips when available
      * Built-in 6-Scene Atmospheric Engine with smooth Ken Burns zoom & pan
        (never static — visuals shift every 3–5 seconds!)
  - Kinetic 3–5 Word TikTok Captions (CapCut Pro Style):
      * Replaces dense 18-word paragraphs with bold, punchy 3–5 word phrase chunks
      * Pop-in entrance glide + active golden highlight pill + dark cinema outline
        for instant readability over any video or backdrop
  - Opening 0.5s Pattern-Interrupt Golden Glow Flash (stops the thumb in <1.5s)
  - Dedicated Glowing Arabic Mushaf + English Translation Velvet Cards for Qari
    recitations and Native Arabic Dhikr with cross-platform RTL shaping & live audio wave
  - 48 kHz / 192 kbps AAC audio export for crisp Tajweed & voice clarity
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import av
from PIL import Image, ImageDraw, ImageFont, features as pil_features

from .broll import VideoClipSampler, apply_ken_burns, create_scene_backdrop, fetch_pexels_broll_clips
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
        "text": (248, 250, 249),
        "muted": (182, 208, 202),
        "card_bg": (7, 24, 24),
    },
    "midnight": {
        "bg_top": (5, 9, 24),
        "bg_mid": (15, 27, 58),
        "bg_bottom": (4, 7, 17),
        "horizon": (6, 11, 28),
        "accent": (242, 204, 128),
        "accent_bright": (254, 232, 175),
        "accent_soft": (62, 94, 164),
        "text": (248, 250, 254),
        "muted": (180, 195, 224),
        "card_bg": (10, 17, 38),
    },
    "gold": {
        "bg_top": (18, 13, 8),
        "bg_mid": (46, 31, 16),
        "bg_bottom": (10, 8, 6),
        "horizon": (20, 14, 9),
        "accent": (248, 208, 120),
        "accent_bright": (255, 235, 180),
        "accent_soft": (152, 106, 46),
        "text": (253, 250, 244),
        "muted": (218, 198, 168),
        "card_bg": (28, 19, 11),
    },
    "dawn": {
        "bg_top": (14, 13, 30),
        "bg_mid": (50, 31, 58),
        "bg_bottom": (12, 11, 22),
        "horizon": (18, 14, 32),
        "accent": (248, 198, 138),
        "accent_bright": (255, 230, 190),
        "accent_soft": (136, 76, 110),
        "text": (253, 247, 246),
        "muted": (214, 192, 204),
        "card_bg": (25, 18, 36),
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


def chunk_kinetic_phrases(words: Sequence[str], max_words: int = 4) -> list[list[str]]:
    """Split a spoken sentence into punchy 3-5 word kinetic TikTok phrase chunks.

    Naturally breaks on punctuation (., ?, !, —) so each flash feels intentional and emotional.
    """
    chunks: list[list[str]] = []
    cur: list[str] = []
    for word in words:
        cur.append(word)
        ends_clause = word.endswith((".", "!", "?", ":", ";", "—"))
        ends_comma = word.endswith(",") and len(cur) >= 3
        if len(cur) >= max_words or ends_clause or ends_comma:
            chunks.append(cur)
            cur = []
    if cur:
        # Avoid awkward lone 1-word orphan at the very end if previous chunk is short
        if len(cur) == 1 and chunks and len(chunks[-1]) <= max_words:
            chunks[-1].extend(cur)
        else:
            chunks.append(cur)
    return chunks or [[]]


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
    variant_idx: int = 0


def build_timeline(script: VideoScript, audio_asset: AudioAsset | None = None) -> tuple[list[Scene], float]:
    """Use exact audio beat timestamps when available, assigning a distinct visual scene per beat."""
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
                variant_idx=i,
            )
            for i, bt in enumerate(audio_asset.beat_timings)
        ]
        return scenes, audio_asset.duration_sec

    beats: list[ScriptBeat] = script.beats
    weights = [max(len((b.display_en or b.display_ar).split()), 6) * (1.45 if b.kind == "quran" else 1.05) for b in beats]
    natural = max(20.0, min(42.0, sum(w * 0.26 for w in weights)))
    total_dur = audio_asset.duration_sec if audio_asset and audio_asset.duration_sec >= 12.0 else natural
    total_w = sum(weights) or 1.0

    scenes = []
    cursor = 0.0
    for i, (b, w) in enumerate(zip(beats, weights)):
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
                variant_idx=i,
            )
        )
        cursor += dur
    if scenes:
        scenes[-1].end_sec = total_dur
    return scenes, total_dur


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


def _draw_stroked_text(
    draw: ImageDraw.ImageDraw,
    pos: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    stroke_alpha: int,
    stroke_px: int = 3,
    **kwargs: str,
) -> None:
    """Render high-contrast text with crisp dark outline + soft drop shadow (legible over bright B-roll)."""
    x, y = pos
    shadow_col = (0, 0, 0, stroke_alpha)
    draw.text((x + stroke_px, y + stroke_px + 1), text, font=font, fill=shadow_col, **kwargs)
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        draw.text((x + dx * max(1, stroke_px // 2), y + dy * max(1, stroke_px // 2)), text, font=font, fill=(0, 0, 0, int(stroke_alpha * 0.7)), **kwargs)
    draw.text((x, y), text, font=font, fill=fill, **kwargs)


def _draw_audio_wave(
    draw: ImageDraw.ImageDraw,
    cx: int,
    y: int,
    t: float,
    active: bool,
    color_rgba: tuple[int, int, int, int],
    scale: float,
) -> None:
    bars = 17
    spacing = int(15 * scale)
    bar_w = max(3, int(6 * scale))
    start_x = cx - ((bars - 1) * spacing) // 2
    for i in range(bars):
        dist_center = abs(i - bars // 2) / float(bars // 2)
        envelope = max(0.22, 1.0 - dist_center * 0.72)
        if active:
            wave_h = (0.35 + 0.65 * abs(math.sin(t * 5.6 + i * 0.65))) * envelope * 44.0 * scale
        else:
            wave_h = 6.0 * scale * envelope
        bh = max(4, int(wave_h))
        bx = start_x + i * spacing
        draw.rounded_rectangle([bx - bar_w // 2, y - bh // 2, bx + bar_w // 2, y + bh // 2], radius=bar_w // 2, fill=color_rgba)


def _render_frame(
    frame_bg: Image.Image,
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
    using_real_broll: bool = False,
    pure_qari: bool = False,
) -> Image.Image:
    width, height = frame_bg.size
    scale = width / 1080.0
    frame = frame_bg.convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    accent = theme["accent"]
    accent_bright = theme["accent_bright"]
    accent_soft = theme["accent_soft"]
    text_col = theme["text"]
    muted = theme["muted"]
    card_bg = theme["card_bg"]

    # 1. Atmospheric particles (subtle over real B-roll, richer over procedural scenes)
    particle_mult = 0.45 if using_real_broll else 1.0
    for sx_n, sy_n, phase, r_base in stars:
        twinkle = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 1.9 + phase))
        a = int(155 * twinkle * particle_mult)
        if a > 8:
            sx, sy = sx_n * width, sy_n * height
            r = r_base * scale
            draw.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(accent_bright[0], accent_bright[1], accent_bright[2], a))

    for rx_n, ry_n, speed, length in rain_drops:
        ry = ((ry_n + t * speed) % 1.05) * height
        rx = ((rx_n - t * speed * 0.14) % 1.0) * width
        l_px = length * scale
        draw.line([(rx, ry), (rx - l_px * 0.18, ry + l_px)], fill=(210, 230, 232, int(24 * particle_mult)), width=max(1, int(1.5 * scale)))

    for ex_n, ey_n, speed, rad in embers:
        ey = ((ey_n - t * speed) % 1.0) * height
        ex = (ex_n + 0.016 * math.sin(t * 0.8 + ey_n * 9.0)) * width
        a = int((45 + 35 * math.sin(t * 1.7 + ex_n * 18.0)) * particle_mult)
        if a > 8:
            r = rad * scale
            draw.ellipse([ex - r, ey - r, ex + r, ey + r], fill=(accent[0], accent[1], accent[2], a))

    # 2. Opening 0.45s Pattern-Interrupt Subtle Golden Sheen (drawn behind text)
    if t < 0.45:
        flash_alpha = int(28 * (1.0 - t / 0.45) ** 2)
        draw.rectangle([0, 0, width, height], fill=(accent_bright[0], accent_bright[1], accent_bright[2], flash_alpha))

    # 3. Top retention progress bar
    bar_margin = int(width * 0.08)
    bar_y = int(height * 0.055)
    bar_w = width - 2 * bar_margin
    bar_h = max(5, int(height * 0.0042))
    progress = max(0.0, min(1.0, t / max(total_duration, 0.1)))
    draw.rounded_rectangle([bar_margin, bar_y, bar_margin + bar_w, bar_y + bar_h], radius=bar_h // 2, fill=(255, 255, 255, 42))
    draw.rounded_rectangle(
        [bar_margin, bar_y, bar_margin + max(bar_h, int(bar_w * progress)), bar_y + bar_h],
        radius=bar_h // 2,
        fill=(accent[0], accent[1], accent[2], 240),
    )

    # 4. Smooth cinematic scene cross-fade (280ms in, 200ms out)
    # The opening scene (t=0) starts at 100% opacity on Frame 0 so TikTok scrollers & covers never look blank/faded!
    local_t = max(0.0, t - scene.start_sec)
    is_opening_scene = scene.kind == "hook" or scene.start_sec <= 0.01
    fade_in = 1.0 if is_opening_scene else min(1.0, local_t / 0.28)
    fade_out = min(1.0, max(0.0, (scene.end_sec - t) / 0.20))
    alpha_f = max(0.0, min(1.0, min(fade_in, fade_out)))
    text_alpha = int(255 * alpha_f)
    drift_y = int((1.0 - fade_in) * 16 * scale)

    cx = width // 2
    is_speaking = t <= scene.speech_end_sec

    # Top episode / Surah pill
    pill_y = int(height * 0.165)
    _draw_pill(
        draw,
        cx=cx,
        y=pill_y,
        text=scene.label,
        font=fonts["badge"],
        fill_rgba=(card_bg[0], card_bg[1], card_bg[2], int(165 * alpha_f)),
        outline_rgba=(accent[0], accent[1], accent[2], int(210 * alpha_f)),
        text_rgba=(accent_bright[0], accent_bright[1], accent_bright[2], text_alpha),
        pad_x=int(width * 0.034),
        pad_y=int(height * 0.008),
    )

    # 5. Scene typography: Bilingual Velvet Card (Quran/Arabic) vs Kinetic 3-5 Word Captions (English)
    if scene.kind in ("quran", "arabic_dhikr") and scene.text_ar:
        is_long_ayah = len(scene.text_ar.split()) >= 15 or len(scene.text_en.split()) >= 26
        ar_font = fonts.get("arabic_compact", fonts["arabic"]) if is_long_ayah else fonts["arabic"]
        tr_font = fonts.get("translation_compact", fonts["translation"]) if is_long_ayah else fonts["translation"]
        ar_lines = _wrap_arabic_lines(scene.text_ar, ar_font, int(width * 0.78), draw)
        tr_words = scene.text_en.split()
        tr_lines = _wrap_words(tr_words, tr_font, int(width * 0.78), draw)

        ar_sample = draw.textbbox((0, 0), "اللَّهِ", font=ar_font)
        ar_line_h = int(max(36 * scale, (ar_sample[3] - ar_sample[1]) * (1.46 if is_long_ayah else 1.62)))
        tr_sample = draw.textbbox((0, 0), "Ag", font=tr_font)
        tr_line_h = int((tr_sample[3] - tr_sample[1]) * (1.36 if is_long_ayah else 1.48))

        ar_block_h = len(ar_lines) * ar_line_h
        tr_block_h = len(tr_lines) * tr_line_h
        divider_gap = int(height * 0.034)
        wave_gap = int(height * 0.036)
        inner_h = ar_block_h + divider_gap + tr_block_h + wave_gap

        card_pad_y = int(height * 0.038)
        # Shift card slightly lower when an opening Quran-first hook sits above it
        has_long_hook_above = bool(scene.sublabel and len(scene.sublabel) > 36)
        card_center_y = int(height * (0.525 if has_long_hook_above else 0.455))
        content_top = card_center_y - inner_h // 2 + drift_y
        card_x0 = int(width * 0.075)
        card_x1 = width - card_x0
        card_y0 = content_top - card_pad_y
        card_y1 = content_top + inner_h + card_pad_y

        draw.rounded_rectangle(
            [card_x0, card_y0, card_x1, card_y1],
            radius=int(36 * scale),
            fill=(card_bg[0], card_bg[1], card_bg[2], int(222 * alpha_f)),
            outline=(accent[0], accent[1], accent[2], int(190 * alpha_f)),
            width=max(2, int(3 * scale)),
        )

        if scene.sublabel:
            if has_long_hook_above:
                # Bold multi-line scroll-stopper hook above the Quran card (Quran-First mode!)
                hook_font = fonts["translation"]
                hook_words = scene.sublabel.split()
                hook_lines = _wrap_words(hook_words, hook_font, int(width * 0.84), draw)
                hb_sample = draw.textbbox((0, 0), "Ag", font=hook_font)
                hook_lh = int((hb_sample[3] - hb_sample[1]) * 1.32)
                hook_total_h = len(hook_lines) * hook_lh
                y_hk = max(pill_y + int(height * 0.042), card_y0 - hook_total_h - int(height * 0.026))
                for hk_line in hook_lines:
                    line_str = " ".join(w for _, w in hk_line)
                    bb = draw.textbbox((0, 0), line_str, font=hook_font)
                    lw = bb[2] - bb[0]
                    _draw_stroked_text(
                        draw,
                        (cx - lw // 2, y_hk),
                        line_str,
                        font=hook_font,
                        fill=(255, 255, 255, text_alpha),
                        stroke_alpha=int(215 * alpha_f),
                        stroke_px=max(2, int(3 * scale)),
                    )
                    y_hk += hook_lh
            else:
                sb = draw.textbbox((0, 0), scene.sublabel, font=fonts["small"])
                sw = sb[2] - sb[0]
                _draw_stroked_text(
                    draw,
                    (cx - sw // 2, card_y0 - int(height * 0.035)),
                    scene.sublabel,
                    font=fonts["small"],
                    fill=(accent_bright[0], accent_bright[1], accent_bright[2], int(235 * alpha_f)),
                    stroke_alpha=int(160 * alpha_f),
                    stroke_px=2,
                )

        y_cur = content_top
        for ar_line in ar_lines:
            shaped, rtl_kwargs = shape_arabic_text(ar_line)
            bb = draw.textbbox((0, 0), shaped, font=ar_font, **rtl_kwargs)
            lw = bb[2] - bb[0]
            _draw_stroked_text(
                draw,
                (cx - lw // 2, y_cur),
                shaped,
                font=ar_font,
                fill=(accent_bright[0], accent_bright[1], accent_bright[2], text_alpha),
                stroke_alpha=int(165 * alpha_f),
                stroke_px=2,
                **rtl_kwargs,
            )
            y_cur += ar_line_h

        div_y = y_cur + divider_gap // 2 - int(6 * scale)
        div_half = int(width * 0.19)
        draw.line([(cx - div_half, div_y), (cx - int(14 * scale), div_y)], fill=(accent[0], accent[1], accent[2], int(150 * alpha_f)), width=2)
        draw.line([(cx + int(14 * scale), div_y), (cx + div_half, div_y)], fill=(accent[0], accent[1], accent[2], int(150 * alpha_f)), width=2)
        dm = int(6 * scale)
        draw.polygon([(cx, div_y - dm), (cx + dm, div_y), (cx, div_y + dm), (cx - dm, div_y)], fill=(accent[0], accent[1], accent[2], int(220 * alpha_f)))

        y_tr = y_cur + divider_gap
        for tr_line_words in tr_lines:
            line_str = " ".join(w for _, w in tr_line_words)
            bb = draw.textbbox((0, 0), line_str, font=tr_font)
            lw = bb[2] - bb[0]
            _draw_stroked_text(
                draw,
                (cx - lw // 2, y_tr),
                line_str,
                font=tr_font,
                fill=(text_col[0], text_col[1], text_col[2], int(245 * alpha_f)),
                stroke_alpha=int(140 * alpha_f),
                stroke_px=2,
            )
            y_tr += tr_line_h

        _draw_audio_wave(
            draw,
            cx=cx,
            y=y_tr + wave_gap // 2,
            t=t,
            active=is_speaking,
            color_rgba=(accent[0], accent[1], accent[2], int(215 * alpha_f)),
            scale=scale,
        )

    else:
        # HOOK & PURE-QARI: Show the COMPLETE sentence cleanly (zero fragmented cuts!).
        # Normal TTS BODY/CTA: Break cleanly on natural clauses (5-8 words max) synced to narrator.
        main_font = fonts["hook"] if scene.kind == "hook" else fonts["kinetic"]
        all_words = scene.text_en.split()
        if pure_qari or scene.kind == "hook" or len(all_words) <= 9:
            chunks = [list(all_words)]
        else:
            chunks = chunk_kinetic_phrases(all_words, max_words=7)
        speech_dur = max(scene.speech_end_sec - scene.start_sec, 0.25)

        chunk_weights = [max(sum(len(w) for w in ch), 8) for ch in chunks]
        total_cw = sum(chunk_weights) or 1
        chunk_idx = len(chunks) - 1
        chunk_start_rel = 0.0
        chunk_dur = speech_dur
        acc = 0.0
        for ci, cw in enumerate(chunk_weights):
            cd = (cw / total_cw) * speech_dur
            if local_t < acc + cd or ci == len(chunks) - 1:
                chunk_idx = ci
                chunk_start_rel = acc
                chunk_dur = max(cd, 0.15)
                break
            acc += cd

        active_chunk = chunks[chunk_idx]
        chunk_local_t = max(0.0, local_t - chunk_start_rel)
        # Instant readability on Frame 0 for Hook (no fade-in delay!), crisp 140ms pop for subsequent chunks
        if scene.kind == "hook" and chunk_idx == 0:
            pop_in = 1.0
            pop_alpha = int(255 * fade_out)
            pop_y = 0
        else:
            pop_in = min(1.0, chunk_local_t / 0.14)
            pop_alpha = int(text_alpha * pop_in)
            pop_y = int((1.0 - pop_in) * 18 * scale)

        if active_chunk and not pure_qari:
            active_w_in_chunk = min(len(active_chunk) - 1, int((chunk_local_t / chunk_dur) * len(active_chunk)))
        else:
            active_w_in_chunk = -1

        extra_sp = int(width * 0.005)
        max_text_w = int(width * 0.82)
        lines = _wrap_words(active_chunk, main_font, max_text_w, draw, extra_space=extra_sp)
        sample_box = draw.textbbox((0, 0), "Agy", font=main_font)
        glyph_top = sample_box[1]
        glyph_bot = sample_box[3]
        line_h = int((glyph_bot - glyph_top) * 1.48)
        total_text_h = len(lines) * line_h
        block_top = int(height * 0.455) - total_text_h // 2 + pop_y

        # Subtle dark backdrop pill behind CTA chunk for extra clarity
        if scene.kind == "cta":
            pad_y = int(height * 0.032)
            card_x0 = int(width * 0.08)
            draw.rounded_rectangle(
                [card_x0, block_top - pad_y, width - card_x0, block_top + total_text_h + pad_y],
                radius=int(32 * scale),
                fill=(card_bg[0], card_bg[1], card_bg[2], int(180 * alpha_f)),
                outline=(accent[0], accent[1], accent[2], int(155 * alpha_f)),
                width=max(2, int(2.5 * scale)),
            )

        space_w = draw.textbbox((0, 0), " ", font=main_font)[2] + extra_sp
        for line_idx, line_words in enumerate(lines):
            word_widths = [draw.textbbox((0, 0), w, font=main_font)[2] for _, w in line_words]
            line_w = sum(word_widths) + space_w * max(0, len(line_words) - 1)
            x_cur = cx - line_w // 2
            y_cur = block_top + line_idx * line_h

            for (w_idx, word), ww in zip(line_words, word_widths):
                is_active = (not pure_qari) and is_speaking and w_idx == active_w_in_chunk
                if is_active:
                    pad_wx = int(width * 0.011)
                    pad_wy = int(height * 0.005)
                    draw.rounded_rectangle(
                        [
                            x_cur - pad_wx,
                            y_cur + glyph_top - pad_wy,
                            x_cur + ww + pad_wx,
                            y_cur + glyph_bot + pad_wy,
                        ],
                        radius=int(16 * scale),
                        fill=(accent[0], accent[1], accent[2], int(242 * pop_in * alpha_f)),
                    )
                    draw.text((x_cur, y_cur), word, font=main_font, fill=(10, 18, 18, pop_alpha))
                else:
                    # In Pure-Qari mode, highlight Allah / YOUR / Lord in warm gold for editorial polish
                    clean_w = word.strip(".,!?;:\"'").lower()
                    is_gold_emphasis = pure_qari and clean_w in ("allah", "allah's", "your", "lord", "creator", "mercy", "ease", "peace")
                    fill_rgb = accent_bright if is_gold_emphasis else text_col
                    _draw_stroked_text(
                        draw,
                        (x_cur, y_cur),
                        word,
                        font=main_font,
                        fill=(fill_rgb[0], fill_rgb[1], fill_rgb[2], pop_alpha),
                        stroke_alpha=int(195 * pop_in * alpha_f),
                        stroke_px=max(2, int(3 * scale)),
                    )
                x_cur += ww + space_w

        # In Pure-Qari mode, show live golden audio waveform under English slides so viewers feel the Qari recitation
        if pure_qari:
            _draw_audio_wave(
                draw,
                cx=cx,
                y=block_top + total_text_h + int(height * 0.048),
                t=t,
                active=True,
                color_rgba=(accent[0], accent[1], accent[2], int(220 * alpha_f)),
                scale=scale,
            )
        elif scene.kind == "hook" and scene.sublabel:
            sb = draw.textbbox((0, 0), scene.sublabel, font=fonts["small"])
            _draw_stroked_text(
                draw,
                (cx - (sb[2] - sb[0]) // 2, block_top + total_text_h + int(height * 0.036)),
                scene.sublabel,
                font=fonts["small"],
                fill=(accent_bright[0], accent_bright[1], accent_bright[2], int(215 * alpha_f)),
                stroke_alpha=int(150 * alpha_f),
                stroke_px=2,
            )

    # 6. Persistent brand & verified-source footer inside TikTok safe zone
    footer_y = int(height * 0.745)
    ref_line = f"{script.verse_ref}  •  {brand_handle}"
    ref_bb = draw.textbbox((0, 0), ref_line, font=fonts["small"])
    _draw_stroked_text(
        draw,
        (cx - (ref_bb[2] - ref_bb[0]) // 2, footer_y),
        ref_line,
        font=fonts["small"],
        fill=(muted[0], muted[1], muted[2], 225),
        stroke_alpha=145,
        stroke_px=2,
    )

    ai_note = (
        "Verified Quran.com recitation"
        if pure_qari
        else "AI-assisted reminder • Verified Quran.com recitation"
    )
    ai_bb = draw.textbbox((0, 0), ai_note, font=fonts["tiny"])
    _draw_stroked_text(
        draw,
        (cx - (ai_bb[2] - ai_bb[0]) // 2, footer_y + int(height * 0.025)),
        ai_note,
        font=fonts["tiny"],
        fill=(muted[0], muted[1], muted[2], 145),
        stroke_alpha=110,
        stroke_px=1,
    )

    return Image.alpha_composite(frame, overlay).convert("RGB")


def render_tiktok_video(
    script: VideoScript,
    audio_asset: AudioAsset,
    out_mp4: Path,
    settings: Settings,
) -> Path:
    """Render a viral-grade 9:16 H.264/AAC MP4 with scene cuts, Ken Burns / B-roll & kinetic captions."""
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
        "kinetic": _load_font("sans_bold", max(26, int(60 * scale))),
        "arabic": _load_font("arabic", max(26, int(58 * scale))),
        "arabic_compact": _load_font("arabic", max(22, int(46 * scale))),
        "translation": _load_font("serif_italic", max(20, int(38 * scale))),
        "translation_compact": _load_font("serif_italic", max(17, int(32 * scale))),
        "badge": _load_font("sans_bold", max(15, int(28 * scale))),
        "small": _load_font("sans_regular", max(14, int(27 * scale))),
        "tiny": _load_font("sans_regular", max(12, int(20 * scale))),
    }

    # Respect BROLL_MODE ("cinematic" = always unified 6-scene Ken Burns; "auto"/"video" = real B-roll if available)
    broll_paths = (
        []
        if settings.broll_mode == "cinematic"
        else fetch_pexels_broll_clips(script.theme, count=min(len(scenes), 5), settings=settings)
    )
    samplers: list[VideoClipSampler] = []
    procedural_scenes: list[Image.Image] = []

    if broll_paths:
        print(f"[Video] Using {len(broll_paths)} real cinematic B-roll video clips!", flush=True)
        for p in broll_paths:
            try:
                samplers.append(VideoClipSampler(p, width, height, tint_rgb=theme["bg_top"], dim_alpha=152))
            except Exception:
                continue

    using_real_broll = len(samplers) > 0
    if not using_real_broll:
        print("[Video] Preparing 6-scene Ken Burns cinematic engine...", flush=True)
        procedural_scenes = [
            create_scene_backdrop(width, height, theme, theme_name=script.theme, scene_variant=v)
            for v in range(6)
        ]

    rng = random.Random(hash(script.topic_id) & 0xFFFFFFFF)
    is_night_theme = script.theme in ("midnight", "emerald")
    stars = (
        [(rng.uniform(0.05, 0.95), rng.uniform(0.06, 0.34), rng.uniform(0, 6.28), rng.uniform(1.6, 3.8)) for _ in range(28)]
        if is_night_theme
        else [(rng.uniform(0.08, 0.92), rng.uniform(0.08, 0.28), rng.uniform(0, 6.28), rng.uniform(1.4, 2.8)) for _ in range(10)]
    )
    rain_drops = (
        [(rng.uniform(0.0, 1.0), rng.uniform(0.0, 1.0), rng.uniform(0.18, 0.34), rng.uniform(28, 54)) for _ in range(24)]
        if is_night_theme
        else []
    )
    embers = [(rng.uniform(0.08, 0.92), rng.uniform(0.0, 1.0), rng.uniform(0.012, 0.028), rng.uniform(2.5, 6.5)) for _ in range(24)]

    try:
        with av.open(str(out_mp4), mode="w", format="mp4", options={"movflags": "+faststart"}) as output:
            video_stream = output.add_stream("libx264", rate=fps)
            video_stream.width = width
            video_stream.height = height
            video_stream.pix_fmt = "yuv420p"
            video_stream.options = {"preset": "veryfast", "crf": "24", "maxrate": "4500k", "bufsize": "9000k"}

            audio_stream = output.add_stream("aac", rate=48000)
            audio_stream.bit_rate = 192000

            scene_idx = 0
            next_pct = 25
            prev_frame_bg: Image.Image | None = None
            last_scene_idx = -1

            for frame_i in range(total_frames):
                t = frame_i / float(fps)
                while scene_idx + 1 < len(scenes) and t >= scenes[scene_idx].end_sec:
                    scene_idx += 1
                sc = scenes[scene_idx]
                sc_dur = max(sc.end_sec - sc.start_sec, 0.1)
                sc_prog = max(0.0, min(1.0, (t - sc.start_sec) / sc_dur))

                # Pick active backdrop (cuts cleanly to a fresh shot on every beat!)
                if using_real_broll:
                    sampler = samplers[sc.variant_idx % len(samplers)]
                    cur_bg = sampler.next_frame()
                else:
                    oversized = procedural_scenes[sc.variant_idx % len(procedural_scenes)]
                    cur_bg = apply_ken_burns(oversized, width, height, progress=sc_prog, variant=sc.variant_idx)

                # Smooth 220ms cinema crossfade across beat scene cuts
                if last_scene_idx != -1 and scene_idx != last_scene_idx:
                    prev_frame_bg = prev_frame_bg  # kept from previous frame
                cut_t = t - sc.start_sec
                if prev_frame_bg is not None and scene_idx > 0 and cut_t < 0.22:
                    blend_alpha = max(0.0, min(1.0, cut_t / 0.22))
                    display_bg = Image.blend(prev_frame_bg, cur_bg, blend_alpha)
                else:
                    display_bg = cur_bg
                    prev_frame_bg = cur_bg
                last_scene_idx = scene_idx

                pil_img = _render_frame(
                    frame_bg=display_bg,
                    script=script,
                    scene=sc,
                    t=t,
                    total_duration=duration,
                    theme=theme,
                    stars=stars,
                    rain_drops=rain_drops,
                    embers=embers,
                    fonts=fonts,
                    brand_handle=settings.brand_handle,
                    using_real_broll=using_real_broll,
                    pure_qari=audio_asset.provider.startswith("pure_qari:"),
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
    finally:
        for s in samplers:
            s.close()

    return out_mp4

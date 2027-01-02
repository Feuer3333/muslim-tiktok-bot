"""Cinematic B-Roll Video Fetcher (Pexels 9:16 + local assets) & 6-Scene Atmospheric Backdrop Engine.

Supports three seamless layers of visual richness:
  1. Custom local B-roll videos placed in `assets/broll/*.mp4`
  2. Automatic FREE Pexels 9:16 portrait slow-motion video clips when `PEXELS_API_KEY` is set
     (cached locally in `state/broll_cache/` so every beat cuts to a fresh real video shot!)
  3. Built-in 6-Scene Procedural Cinematic Engine (works 100% offline with ZERO API keys):
     Cycles across 6 distinct atmospheric compositions (Twilight Masjid, Misty Mountain Dawn,
     Moonlit Ocean Reflection, Golden Islamic Archway, Starry Desert Dunes, Volumetric Light Rays)
     with smooth Ken Burns zoom so visuals never feel static!
"""

from __future__ import annotations

import json
import math
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import av
from PIL import Image, ImageDraw

from .config import Settings

# Curated, peaceful, dark-luxury halal aesthetic B-roll search queries per theme
THEME_BROLL_QUERIES: dict[str, tuple[str, ...]] = {
    "emerald": (
        "rain window night",
        "dark forest mist",
        "mosque night lights",
        "ocean night moonlight",
        "night sky stars",
    ),
    "midnight": (
        "night sky stars",
        "rain drops dark",
        "moonlight ocean water",
        "mosque night lights",
        "dark clouds night",
    ),
    "gold": (
        "lantern dark night",
        "mosque silhouette sunset",
        "candle light dark",
        "desert night stars",
        "twilight clouds dark",
    ),
    "dawn": (
        "twilight sky dark",
        "mosque night lights",
        "rain window night",
        "calm lake twilight",
        "dark clouds sunset",
    ),
}


def _download_file(url: str, dest: Path, timeout: int = 30) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "SakinaDeenBot/3.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if len(data) > 50_000:
            dest.write_bytes(data)
            return True
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
    return False


def _fetch_pixabay_clips(
    theme: str,
    count: int,
    settings: Settings,
    cache_dir: Path,
    existing: list[Path],
) -> list[Path]:
    """Fetch & cache royalty-free cinematic nature/mosque MP4 clips via Pixabay Video API."""
    if not settings.pixabay_api_key:
        return existing

    queries = THEME_BROLL_QUERIES.get(theme, THEME_BROLL_QUERIES["emerald"])
    clips = list(existing)
    seen_ids = {p.stem for p in existing}

    for query in queries:
        if len(clips) >= count:
            break
        # Pixabay works best with crisp 2-word queries
        short_q = " ".join(query.split()[:2])
        params = urllib.parse.urlencode(
            {"key": settings.pixabay_api_key, "q": short_q, "per_page": 5, "safesearch": "true"}
        )
        url = f"https://pixabay.com/api/videos/?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": "SakinaDeenBot/3.0"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue

        for hit in data.get("hits", []):
            if len(clips) >= count:
                break
            if (hit.get("duration") or 0) < 6:
                continue
            vid_id = f"pixabay_{hit.get('id')}"
            if vid_id in seen_ids:
                continue
            videos = hit.get("videos", {})
            chosen = videos.get("large") or videos.get("medium") or videos.get("small")
            if not chosen or not chosen.get("url"):
                continue
            dest = cache_dir / f"{vid_id}.mp4"
            if _download_file(chosen["url"], dest):
                clips.append(dest)
                seen_ids.add(vid_id)
                print(f"[B-Roll] Downloaded Pixabay clip: {vid_id} ({short_q})", flush=True)

    return clips


def fetch_pexels_broll_clips(
    theme: str,
    count: int,
    settings: Settings,
) -> list[Path]:
    """Fetch & cache cinematic B-roll MP4 clips (local assets/broll -> Pixabay API -> Pexels API)."""
    # 1. Check user's own custom B-roll folder first (`assets/broll/*.mp4`)
    local_dir = Path("assets/broll")
    if local_dir.is_dir():
        custom_clips = sorted(local_dir.glob("*.mp4"))
        if custom_clips:
            return custom_clips[: max(count, len(custom_clips))]

    if not settings.pixabay_api_key and not settings.pexels_api_key:
        return []

    cache_dir = settings.state_dir / "broll_cache" / theme
    cache_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(p for p in cache_dir.glob("*.mp4") if p.stat().st_size > 50_000)
    if len(existing) >= count:
        return existing[:count]

    # 2. Try Pixabay Video API (instant free key at https://pixabay.com/api/docs/)
    clips = _fetch_pixabay_clips(theme, count, settings, cache_dir, existing)
    if len(clips) >= count or not settings.pexels_api_key:
        return clips[:count]

    # 3. Try Pexels Video API if configured
    queries = THEME_BROLL_QUERIES.get(theme, THEME_BROLL_QUERIES["emerald"])
    seen_ids = {p.stem for p in clips}

    for query in queries:
        if len(clips) >= count:
            break
        params = urllib.parse.urlencode({"query": query, "orientation": "portrait", "per_page": 4, "size": "medium"})
        url = f"https://api.pexels.com/videos/search?{params}"
        req = urllib.request.Request(
            url,
            headers={"Authorization": settings.pexels_api_key, "User-Agent": "SakinaDeenBot/3.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue

        for vid in data.get("videos", []):
            if len(clips) >= count:
                break
            vid_id = f"pexels_{vid.get('id')}"
            if vid_id in seen_ids:
                continue
            files = [
                f for f in vid.get("video_files", [])
                if f.get("file_type") == "video/mp4" and (f.get("height") or 0) >= 720
            ]
            if not files:
                continue
            # Prefer crisp 1080p or 720p portrait file (avoid huge 4K downloads that slow rendering)
            files.sort(key=lambda f: abs((f.get("height") or 1280) - 1280))
            chosen = files[0]
            dest = cache_dir / f"{vid_id}.mp4"
            if _download_file(chosen["link"], dest):
                clips.append(dest)
                seen_ids.add(vid_id)
                print(f"[B-Roll] Downloaded Pexels clip: {vid_id} ({query})", flush=True)

    return clips


class VideoClipSampler:
    """Efficient sequential frame sampler that center-crops and cinema-grades real B-roll MP4 clips."""

    def __init__(self, mp4_path: Path, width: int, height: int, tint_rgb: tuple[int, int, int], dim_alpha: int = 152):
        self.mp4_path = mp4_path
        self.width = width
        self.height = height
        self.tint_rgb = tint_rgb
        self.dim_alpha = dim_alpha
        self._effective_dim_alpha: int | None = None
        self._container = av.open(str(mp4_path))
        self._stream = self._container.streams.video[0]
        self._stream.thread_type = "AUTO"
        self._decoder = self._container.decode(video=0)
        self._last_frame: Image.Image | None = None

    def next_frame(self) -> Image.Image:
        try:
            frame = next(self._decoder)
        except StopIteration:
            # Loop clip seamlessly if scene outlasts clip duration
            self._container.seek(0)
            self._decoder = self._container.decode(video=0)
            try:
                frame = next(self._decoder)
            except StopIteration:
                if self._last_frame is not None:
                    return self._last_frame
                return Image.new("RGB", (self.width, self.height), self.tint_rgb)

        img = frame.to_image().convert("RGB")
        # Aspect-fill center crop to 9:16 target resolution
        src_w, src_h = img.size
        scale = max(self.width / max(src_w, 1), self.height / max(src_h, 1))
        new_w, new_h = int(math.ceil(src_w * scale)), int(math.ceil(src_h * scale))
        if (new_w, new_h) != (src_w, src_h):
            img = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
        left = max(0, (new_w - self.width) // 2)
        top = max(0, (new_h - self.height) // 2)
        img = img.crop((left, top, left + self.width, top + self.height))

        # Auto-calibrate darkening veil on first frame: bright daytime shots get a deeper veil
        # so white/gold typography ALWAYS pops with luxury contrast on Frame 0!
        if self._effective_dim_alpha is None:
            thumb = img.resize((16, 16), Image.Resampling.BILINEAR).convert("L")
            avg_luma = sum(thumb.getdata()) / 256.0
            if avg_luma > 135:
                self._effective_dim_alpha = min(214, self.dim_alpha + 56)
            elif avg_luma > 95:
                self._effective_dim_alpha = min(195, self.dim_alpha + 34)
            else:
                self._effective_dim_alpha = self.dim_alpha

        veil = Image.new("RGBA", (self.width, self.height), (*self.tint_rgb, self._effective_dim_alpha))
        graded = Image.alpha_composite(img.convert("RGBA"), veil).convert("RGB")
        self._last_frame = graded
        return graded

    def close(self) -> None:
        try:
            self._container.close()
        except Exception:
            pass


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def create_scene_backdrop(
    width: int,
    height: int,
    theme: dict[str, tuple[int, int, int]],
    theme_name: str,
    scene_variant: int,
) -> Image.Image:
    """Create 6 visually distinct cinematic scenes so EVERY beat cuts to a fresh visual composition.

    Variants:
      0: Crescent Moon / Dawn Glow + Masjid Dome & Twin Minarets
      1: Layered Misty Mountain Peaks + Volumetric Sun/Moon Light Rays
      2: Calm Shimmering Ocean Horizon + Reflected Moonlight/Sunset Path
      3: Sacred Islamic Pointed Archway Silhouette + Hanging Warm Lantern Glow
      4: Sweeping Desert Dunes Silhouette + Deep Horizon Glow
      5: Atmospheric Sky Clouds + Soft Radiant Light Beams
    """
    # Render slightly oversized (1.10x) so Ken Burns zoom/pan stays razor sharp without blur!
    w = int(width * 1.10)
    h = int(height * 1.10)
    col = Image.new("RGB", (1, h))
    px = col.load()
    mid_y = int(h * (0.44 + 0.04 * (scene_variant % 3)))
    for y in range(h):
        if y <= mid_y:
            c = _lerp_color(theme["bg_top"], theme["bg_mid"], y / max(mid_y, 1))
        else:
            c = _lerp_color(theme["bg_mid"], theme["bg_bottom"], (y - mid_y) / max(h - mid_y, 1))
        px[0, y] = c
    bg = col.resize((w, h), Image.Resampling.BILINEAR).convert("RGBA")

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    accent = theme["accent"]
    accent_bright = theme["accent_bright"]
    accent_soft = theme["accent_soft"]
    horizon = theme["horizon"]
    is_night = theme_name in ("midnight", "emerald")
    v = scene_variant % 6

    # Top/bottom soft cinema framing
    for step in range(24):
        a = max(0, int(85 * (1.0 - step / 24.0) ** 2))
        bh = max(4, int(h * 0.008))
        draw.rectangle([0, step * bh, w, (step + 1) * bh], fill=(0, 0, 0, a))
        draw.rectangle([0, h - (step + 1) * bh, w, h - step * bh], fill=(0, 0, 0, a))

    # Central reading aura
    cx, cy = w // 2, int(h * 0.47)
    for rn, al in [(0.52, 9), (0.36, 14), (0.22, 18)]:
        r = int(w * rn)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(accent_soft[0], accent_soft[1], accent_soft[2], al))

    if v == 0:
        # Scene 0: Crescent Moon / Dawn Aura + Tranquil Masjid Silhouette
        if is_night:
            mx, my = int(w * 0.77), int(h * 0.14)
            for rn, al in [(0.26, 8), (0.17, 15), (0.09, 28)]:
                r = int(w * rn)
                draw.ellipse([mx - r, my - r, mx + r, my + r], fill=(accent[0], accent[1], accent[2], al))
            mr = int(w * 0.042)
            mask = Image.new("L", (w, h), 0)
            md = ImageDraw.Draw(mask)
            md.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=255)
            cr = int(mr * 0.85)
            md.ellipse([mx - int(mr * 0.35) - cr, my - int(mr * 0.24) - cr, mx - int(mr * 0.35) + cr, my - int(mr * 0.24) + cr], fill=0)
            overlay.paste(Image.new("RGBA", (w, h), (*accent_bright, 230)), (0, 0), mask)
        else:
            for rn, al in [(0.48, 9), (0.32, 14), (0.18, 22)]:
                r = int(w * rn)
                draw.ellipse([cx - r, int(h * 0.14) - r, cx + r, int(h * 0.14) + r], fill=(accent[0], accent[1], accent[2], al))

        dome_y = int(h * 0.85)
        for rn, al in [(0.42, 14), (0.28, 22), (0.16, 30)]:
            draw.ellipse([cx - int(w * rn), dome_y - int(h * rn * 0.22), cx + int(w * rn), dome_y + int(h * rn * 0.22)], fill=(accent[0], accent[1], accent[2], al))
        sil = (*horizon, 235)
        dr = int(w * 0.13)
        draw.pieslice([cx - dr, dome_y - dr, cx + dr, dome_y + dr], 180, 360, fill=sil)
        for side in (-1, 1):
            sr = int(w * 0.065)
            sx = cx + side * int(w * 0.16)
            draw.pieslice([sx - sr, dome_y - sr + 16, sx + sr, dome_y + sr + 16], 180, 360, fill=sil)
            mx2 = cx + side * int(w * 0.28)
            mw, mh = int(w * 0.015), int(h * 0.105)
            draw.rectangle([mx2 - mw, dome_y - mh, mx2 + mw, h], fill=sil)
            draw.polygon([(mx2 - mw - 4, dome_y - mh), (mx2 + mw + 4, dome_y - mh), (mx2, dome_y - mh - int(h * 0.03))], fill=sil)
        draw.rectangle([0, dome_y, w, h], fill=sil)

    elif v == 1:
        # Scene 1: Volumetric Diagonal Light Beams + Layered Misty Mountain Range
        for i in range(5):
            bx = int(w * (0.15 + i * 0.18))
            beam = [(bx, 0), (bx + int(w * 0.12), 0), (bx - int(w * 0.18), h), (bx - int(w * 0.34), h)]
            draw.polygon(beam, fill=(accent[0], accent[1], accent[2], 9 + (i % 2) * 5))
        # 3 layered misty mountain ridges
        for layer_idx, (base_f, amp_f, freq, alpha) in enumerate([(0.77, 0.075, 2.2, 130), (0.82, 0.055, 3.1, 185), (0.87, 0.035, 1.8, 240)]):
            pts = [(0, h)]
            for x in range(0, w + 32, 32):
                nx = x / float(w)
                y_m = int(h * base_f - h * amp_f * abs(math.sin(nx * math.pi * freq + layer_idx * 1.4)))
                pts.append((x, y_m))
            pts.append((w, h))
            c = _lerp_color(theme["bg_mid"], horizon, 0.45 + layer_idx * 0.25)
            draw.polygon(pts, fill=(*c, alpha))

    elif v == 2:
        # Scene 2: Calm Moonlit / Sunset Ocean Horizon + Shimmering Light Reflection Path
        hor_y = int(h * 0.72)
        for rn, al in [(0.36, 16), (0.24, 24), (0.13, 36)]:
            draw.ellipse([cx - int(w * rn), hor_y - int(w * rn * 0.45), cx + int(w * rn), hor_y + int(w * rn * 0.45)], fill=(accent[0], accent[1], accent[2], al))
        draw.rectangle([0, hor_y, w, h], fill=(*horizon, 225))
        # Shimmering horizontal water reflection ripples
        for row in range(26):
            ry = hor_y + int((row / 26.0) ** 1.25 * (h - hor_y))
            rw = int(w * (0.22 * (1.0 - row / 30.0) + 0.03))
            offset = int(math.sin(row * 1.9) * w * 0.015)
            alpha = max(14, int(110 * (1.0 - row / 28.0)))
            draw.rounded_rectangle([cx - rw + offset, ry, cx + rw + offset, ry + max(2, int(h * 0.003))], radius=2, fill=(accent_bright[0], accent_bright[1], accent_bright[2], alpha))

    elif v == 3:
        # Scene 3: Grand Islamic Sanctuary Archway Silhouette + Twin Hanging Warm Lanterns
        for lx_f, ly_f in ((0.20, 0.24), (0.80, 0.27)):
            lx, ly = int(w * lx_f), int(h * ly_f)
            draw.line([(lx, 0), (lx, ly)], fill=(accent[0], accent[1], accent[2], 125), width=max(2, int(w * 0.003)))
            for rn, al in [(0.19, 10), (0.12, 18), (0.06, 32), (0.028, 70)]:
                r = int(w * rn)
                draw.ellipse([lx - r, ly - r, lx + r, ly + r], fill=(accent[0], accent[1], accent[2], al))
            lw, lh = int(w * 0.019), int(h * 0.023)
            draw.polygon([(lx, ly - lh), (lx + lw, ly), (lx, ly + lh), (lx - lw, ly)], fill=(*accent_bright, 225))
        # Subtle pointed Islamic arch frame around outer edges
        arch_col = (*accent, 52)
        margin = int(w * 0.07)
        draw.rounded_rectangle([margin, int(h * 0.08), w - margin, int(h * 0.92)], radius=int(w * 0.38), outline=arch_col, width=max(2, int(w * 0.004)))
        draw.rounded_rectangle([margin + 18, int(h * 0.095), w - margin - 18, int(h * 0.905)], radius=int(w * 0.36), outline=(*accent, 26), width=2)

    elif v == 4:
        # Scene 4: Peaceful Rolling Desert Dunes Silhouette + Warm Horizon Glow
        hor_y = int(h * 0.78)
        for rn, al in [(0.50, 12), (0.34, 18), (0.20, 26)]:
            draw.ellipse([cx - int(w * rn), hor_y - int(h * rn * 0.25), cx + int(w * rn), hor_y + int(h * rn * 0.25)], fill=(accent[0], accent[1], accent[2], al))
        for d_idx, (bf, amp, phase, al) in enumerate([(0.77, 0.045, 0.4, 145), (0.83, 0.038, 2.2, 200), (0.88, 0.028, 4.1, 245)]):
            pts = [(0, h)]
            for x in range(0, w + 32, 32):
                nx = x / float(w)
                dy = int(h * bf + h * amp * math.sin(nx * math.pi * 1.6 + phase))
                pts.append((x, dy))
            pts.append((w, h))
            c = _lerp_color(theme["bg_mid"], horizon, 0.5 + d_idx * 0.22)
            draw.polygon(pts, fill=(*c, al))

    else:
        # Scene 5: Soft Atmospheric Clouds + Golden Heavenly Sunbeams
        for i in range(6):
            cx_c = int(w * (0.12 + i * 0.16))
            cy_c = int(h * (0.22 + (i % 3) * 0.08))
            rx, ry = int(w * 0.26), int(h * 0.055)
            draw.ellipse([cx_c - rx, cy_c - ry, cx_c + rx, cy_c + ry], fill=(accent_soft[0], accent_soft[1], accent_soft[2], 22))
        for angle_off in (-0.28, -0.10, 0.08, 0.26):
            top_x = cx + int(w * angle_off * 0.4)
            bot_x = cx + int(w * angle_off * 1.7)
            spread = int(w * 0.11)
            draw.polygon([(top_x - spread // 3, 0), (top_x + spread // 3, 0), (bot_x + spread, h), (bot_x - spread, h)], fill=(accent[0], accent[1], accent[2], 12))

    return Image.alpha_composite(bg, overlay).convert("RGB")


def apply_ken_burns(oversized_bg: Image.Image, target_w: int, target_h: int, progress: float, variant: int) -> Image.Image:
    """Apply smooth cinematic Ken Burns zoom & gentle pan across a scene (0.0 -> 1.0)."""
    ow, oh = oversized_bg.size
    # Alternate zoom-in (1.00 -> 1.08) and gentle zoom-out (1.08 -> 1.00) across cuts!
    p = max(0.0, min(1.0, progress))
    zoom = (1.0 + 0.08 * p) if (variant % 2 == 0) else (1.08 - 0.08 * p)
    crop_w = max(1, int(ow / zoom))
    crop_h = max(1, int(oh / zoom))

    pan_dir = 1 if (variant % 3 == 0) else -1
    max_dx = max(0, ow - crop_w)
    max_dy = max(0, oh - crop_h)
    x0 = int(max_dx * (0.5 + 0.22 * pan_dir * (p - 0.5)))
    y0 = int(max_dy * (0.5 - 0.18 * (p - 0.5)))
    x0 = max(0, min(max_dx, x0))
    y0 = max(0, min(max_dy, y0))

    cropped = oversized_bg.crop((x0, y0, x0 + crop_w, y0 + crop_h))
    return cropped.resize((target_w, target_h), Image.Resampling.BILINEAR)

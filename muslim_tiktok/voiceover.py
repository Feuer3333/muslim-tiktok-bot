"""Audio & Voiceover generator for Muslim TikTok videos.

Supports:
  1. ElevenLabs TTS API (if ELEVENLABS_API_KEY is configured)
  2. OpenAI TTS API (if OPENAI_API_KEY is configured)
  3. Custom user audio file (e.g. halal acapella / recorded narration)
  4. Built-in gentle natural rain/breeze ambient WAV fallback (no musical instruments)
"""

from __future__ import annotations

import json
import math
import random
import struct
import urllib.error
import urllib.request
import wave
from dataclasses import dataclass
from pathlib import Path

from .config import Settings


@dataclass
class AudioAsset:
    path: Path
    duration_sec: float
    provider: str  # "elevenlabs" | "openai_tts" | "custom" | "ambient_fallback"


def _probe_audio_duration(audio_path: Path) -> float:
    """Measure audio duration using PyAV (supports wav, mp3, m4a, etc.)."""
    import av

    with av.open(str(audio_path)) as container:
        if container.duration is not None:
            return float(container.duration) / float(av.time_base)
        stream = container.streams.audio[0]
        if stream.duration and stream.time_base:
            return float(stream.duration * stream.time_base)
        # Fallback: decode frames
        total_samples = 0
        sample_rate = stream.rate or 44100
        for frame in container.decode(audio=0):
            total_samples += frame.samples
        return total_samples / float(sample_rate)


def _generate_openai_tts(text: str, out_path: Path, settings: Settings) -> AudioAsset | None:
    if not settings.openai_api_key:
        return None
    payload = json.dumps(
        {
            "model": "gpt-4o-mini-tts",
            "voice": settings.openai_tts_voice,
            "input": text,
            "response_format": "wav",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/audio/speech",
        data=payload,
        headers={
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            out_path.write_bytes(resp.read())
        duration = _probe_audio_duration(out_path)
        return AudioAsset(path=out_path, duration_sec=max(duration, 10.0), provider="openai_tts")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None


def _generate_elevenlabs_tts(text: str, out_path: Path, settings: Settings) -> AudioAsset | None:
    if not settings.elevenlabs_api_key:
        return None
    mp3_path = out_path.with_suffix(".mp3")
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{settings.elevenlabs_voice_id}"
    payload = json.dumps(
        {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.65, "similarity_boost": 0.75},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": settings.elevenlabs_api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            mp3_path.write_bytes(resp.read())
        duration = _probe_audio_duration(mp3_path)
        return AudioAsset(path=mp3_path, duration_sec=max(duration, 10.0), provider="elevenlabs")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None


def generate_calm_rain_ambient_wav(out_path: Path, duration_sec: float = 24.0, sample_rate: int = 24000) -> AudioAsset:
    """Synthesize a soft, instrument-free natural night-rain / breeze ambient WAV.

    Uses filtered pink/brown noise so videos remain culturally appropriate
    (no musical instruments) even when running completely offline without a TTS key.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n_samples = int(duration_sec * sample_rate)
    rng = random.Random(42)

    # One-pole low-pass filtered noise (soft rain / gentle wind texture)
    state1 = 0.0
    state2 = 0.0
    alpha = 0.08
    fade_samples = int(min(1.5, duration_sec * 0.15) * sample_rate)

    frames = bytearray(n_samples * 2)
    for i in range(n_samples):
        white = rng.uniform(-1.0, 1.0)
        state1 = state1 + alpha * (white - state1)
        state2 = state2 + (alpha * 0.5) * (state1 - state2)
        # Subtle natural swell
        swell = 0.85 + 0.15 * math.sin(2.0 * math.pi * i / (sample_rate * 7.0))
        sample = state2 * 0.28 * swell

        # Smooth fade in & fade out
        if i < fade_samples:
            sample *= i / float(max(fade_samples, 1))
        elif i > n_samples - fade_samples:
            sample *= (n_samples - i) / float(max(fade_samples, 1))

        clamped = max(-0.95, min(0.95, sample))
        struct.pack_into("<h", frames, i * 2, int(clamped * 32767))

    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))

    return AudioAsset(path=out_path, duration_sec=duration_sec, provider="ambient_fallback")


def build_audio_track(
    narration_text: str,
    out_path: Path,
    settings: Settings,
    custom_audio: Path | None = None,
    target_duration_sec: float = 24.0,
) -> AudioAsset:
    """Resolve the best available audio track for the video."""
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if custom_audio and custom_audio.is_file():
        return AudioAsset(
            path=custom_audio,
            duration_sec=_probe_audio_duration(custom_audio),
            provider="custom",
        )

    asset = _generate_elevenlabs_tts(narration_text, out_path, settings)
    if asset:
        return asset

    asset = _generate_openai_tts(narration_text, out_path, settings)
    if asset:
        return asset

    return generate_calm_rain_ambient_wav(out_path, duration_sec=target_duration_sec)

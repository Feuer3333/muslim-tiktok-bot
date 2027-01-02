"""Multi-voice emotional audio engine (Emotional English + Real Qari + Native Arabic).

Routes each ScriptBeat to the right authentic voice:
  - lang == "en"    -> Emotional English narrator (ElevenLabs / OpenAI / Edge Neural TTS)
  - lang == "quran" -> REAL Qari recitation MP3 from EveryAyah.com (e.g. Sheikh Yasser Ad-Dussary
                       or Mishary Alafasy), with native Arabic TTS fallback if offline
  - lang == "ar"    -> NATIVE Arabic neural voice (ar-SA-HamedNeural) reading voweled Arabic script
                       (ZERO English-accented Arabic!)

Stitches all clips into a normalized 48 kHz master WAV with exact per-beat
timestamps so every video scene syncs to the exact millisecond of speech,
optionally layered over a subtle, instrument-free night-rain atmosphere.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import urllib.error
import urllib.request
import wave
from array import array
from dataclasses import dataclass, field
from pathlib import Path

import av

from .config import Settings
from .script_generator import ScriptBeat, VideoScript

MASTER_SAMPLE_RATE = 48000


@dataclass
class BeatTiming:
    """Exact millisecond-accurate window for a ScriptBeat in the master audio."""

    beat: ScriptBeat
    start_sec: float
    speech_end_sec: float
    end_sec: float
    provider: str


@dataclass
class AudioAsset:
    path: Path
    duration_sec: float
    provider: str
    beat_timings: list[BeatTiming] = field(default_factory=list)


def _decode_to_pcm48k_mono(audio_path: Path) -> array:
    """Decode any audio file (MP3, WAV, M4A) via PyAV to 48kHz signed 16-bit mono PCM."""
    resampler = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=MASTER_SAMPLE_RATE)
    pcm = array("h")
    with av.open(str(audio_path)) as container:
        for frame in container.decode(audio=0):
            for out_frame in resampler.resample(frame):
                raw = bytes(out_frame.planes[0])
                chunk = array("h")
                chunk.frombytes(raw[: out_frame.samples * 2])
                pcm.extend(chunk)
        # Flush resampler
        for out_frame in resampler.resample(None):
            raw = bytes(out_frame.planes[0])
            chunk = array("h")
            chunk.frombytes(raw[: out_frame.samples * 2])
            pcm.extend(chunk)
    return pcm


def _trim_silence(pcm: array, threshold: int = 180, pad_samples: int = 2400) -> array:
    """Trim excessive leading/trailing silence while keeping soft natural breath."""
    n = len(pcm)
    if n == 0:
        return pcm
    start = 0
    while start < n and abs(pcm[start]) < threshold:
        start += 1
    end = n - 1
    while end > start and abs(pcm[end]) < threshold:
        end -= 1
    if start >= end:
        return pcm
    start = max(0, start - pad_samples)
    end = min(n, end + pad_samples)
    return pcm[start:end]


def _normalize_pcm(pcm: array, target_rms: float = 4200.0, peak_limit: int = 27000) -> array:
    """Normalize loudness smoothly so English, Qari, and Arabic voices sit at balanced levels."""
    n = len(pcm)
    if n == 0:
        return pcm
    sum_sq = 0.0
    max_abs = 1
    step = max(1, n // 20000)  # Fast subsample RMS estimation
    count = 0
    for i in range(0, n, step):
        v = pcm[i]
        sum_sq += v * v
        av_v = abs(v)
        if av_v > max_abs:
            max_abs = av_v
        count += 1
    rms = math.sqrt(sum_sq / max(count, 1))
    if rms < 30.0:
        return pcm

    gain = target_rms / rms
    if max_abs * gain > peak_limit:
        gain = peak_limit / float(max_abs)
    gain = min(gain, 4.0)

    out = array("h", (max(-32767, min(32767, int(s * gain))) for s in pcm))

    # 15ms micro-fade at edges to prevent clicks between stitched voices
    fade = min(int(MASTER_SAMPLE_RATE * 0.015), len(out) // 4)
    for i in range(fade):
        factor = i / float(max(fade, 1))
        out[i] = int(out[i] * factor)
        out[len(out) - 1 - i] = int(out[len(out) - 1 - i] * factor)
    return out


def _probe_audio_duration(audio_path: Path) -> float:
    with av.open(str(audio_path)) as container:
        if container.duration is not None:
            return float(container.duration) / float(av.time_base)
        stream = container.streams.audio[0]
        if stream.duration and stream.time_base:
            return float(stream.duration * stream.time_base)
        total = 0
        rate = stream.rate or MASTER_SAMPLE_RATE
        for frame in container.decode(audio=0):
            total += frame.samples
        return total / float(rate)


def _download_everyayah_mp3(
    surah: int,
    ayah: int,
    reciter: str,
    cache_dir: Path,
    timeout: int = 12,
) -> Path | None:
    """Download & cache an authentic single-ayah Qari MP3 from EveryAyah.com."""
    reciter_dir = cache_dir / reciter
    reciter_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{surah:03d}{ayah:03d}.mp3"
    local_file = reciter_dir / filename
    if local_file.is_file() and local_file.stat().st_size > 2048:
        return local_file

    url = f"https://everyayah.com/data/{reciter}/{filename}"
    req = urllib.request.Request(url, headers={"User-Agent": "MuslimTikTokBot/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if len(data) > 2048:
            local_file.write_bytes(data)
            return local_file
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    return None


def _synthesize_quran_qari_pcm(
    ayahs: list[tuple[int, int]],
    settings: Settings,
) -> tuple[array | None, str]:
    """Fetch & stitch authentic Qari recitation audio for one or more Quran ayahs."""
    cache_dir = settings.state_dir / "quran_cache"
    reciters_to_try = [settings.quran_reciter]
    if "Alafasy_128kbps" not in reciters_to_try:
        reciters_to_try.append("Alafasy_128kbps")

    for reciter in reciters_to_try:
        combined = array("h")
        ok = True
        for idx, (surah, ayah) in enumerate(ayahs):
            mp3 = _download_everyayah_mp3(surah, ayah, reciter, cache_dir)
            if mp3 is None:
                ok = False
                break
            pcm = _trim_silence(_decode_to_pcm48k_mono(mp3), pad_samples=3600)
            combined.extend(pcm)
            if idx + 1 < len(ayahs):
                # Soft 0.25s breath between consecutive ayahs
                combined.extend(array("h", [0]) * int(MASTER_SAMPLE_RATE * 0.25))
        if ok and len(combined) > MASTER_SAMPLE_RATE:
            return _normalize_pcm(combined, target_rms=4600.0), f"qari:{reciter}"
    return None, ""


BACKUP_ENGLISH_VOICES = (
    "en-GB-RyanNeural",
    "en-US-AndrewNeural",
    "en-GB-ThomasNeural",
    "en-US-GuyNeural",
)
BACKUP_ARABIC_VOICES = (
    "ar-SA-HamedNeural",
    "ar-AE-HamdanNeural",
    "ar-EG-ShakirNeural",
)


def _sanitize_tts_text(text: str) -> str:
    """Clean typography characters that occasionally trigger Edge TTS NoAudioReceived errors."""
    cleaned = (
        text.replace("...", ",")
        .replace("…", ",")
        .replace("—", ", ")
        .replace("–", ", ")
        .replace("“", '"')
        .replace("”", '"')
        .replace("’", "'")
        .replace("‘", "'")
    )
    return " ".join(cleaned.split()).strip()


def _synthesize_edge_tts_file(
    text: str,
    out_mp3: Path,
    voice: str,
    rate: str = "-10%",
    pitch: str = "+0Hz",
    backup_voices: tuple[str, ...] = (),
) -> tuple[bool, str]:
    """Synthesize speech via Microsoft Edge Neural TTS with automatic retries and backup voices."""
    try:
        import edge_tts
    except ImportError:
        return False, ""

    import time

    spoken = _sanitize_tts_text(text)
    if not spoken:
        return False, ""

    # Build ordered attempt plan: (voice, rate, pitch)
    attempts: list[tuple[str, str, str]] = []
    if pitch and pitch != "+0Hz":
        attempts.append((voice, rate, pitch))
    attempts.append((voice, rate, "+0Hz"))
    attempts.append((voice, "+0%", "+0Hz"))
    for bv in backup_voices:
        if bv != voice:
            attempts.append((bv, rate, "+0Hz"))
            attempts.append((bv, "+0%", "+0Hz"))

    async def _run_once(v: str, r: str, p: str) -> None:
        kwargs: dict[str, str] = {"text": spoken, "voice": v, "rate": r}
        if p and p != "+0Hz":
            kwargs["pitch"] = p
        communicate = edge_tts.Communicate(**kwargs)
        await communicate.save(str(out_mp3))

    for attempt_idx, (v, r, p) in enumerate(attempts):
        if attempt_idx > 0:
            time.sleep(min(1.2, 0.35 * attempt_idx))
        try:
            if out_mp3.exists():
                out_mp3.unlink()
            asyncio.run(_run_once(v, r, p))
            if out_mp3.is_file() and out_mp3.stat().st_size > 1024:
                return True, f"edge_tts:{v}"
        except Exception as exc:
            print(f"[Audio] Retry {attempt_idx + 1}/{len(attempts)} ({v}, rate={r}): {exc}", flush=True)
            continue
    return False, ""


def _synthesize_openai_tts_file(text: str, out_wav: Path, settings: Settings) -> bool:
    if not settings.openai_api_key:
        return False
    payload = json.dumps(
        {
            "model": "gpt-4o-mini-tts",
            "voice": settings.openai_tts_voice,
            "input": text,
            "instructions": "Speak warmly, softly, slowly, and with deep heartfelt emotion like a late-night reflection.",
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
            out_wav.write_bytes(resp.read())
        return out_wav.is_file() and out_wav.stat().st_size > 1024
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _synthesize_elevenlabs_tts_file(text: str, out_mp3: Path, settings: Settings) -> bool:
    if not settings.elevenlabs_api_key:
        return False
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{settings.elevenlabs_voice_id}"
    payload = json.dumps(
        {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.48, "similarity_boost": 0.78, "style": 0.35},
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
            out_mp3.write_bytes(resp.read())
        return out_mp3.is_file() and out_mp3.stat().st_size > 1024
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _is_audible(pcm: array) -> bool:
    """Confirm decoded PCM actually contains audible speech (not dead silence)."""
    if len(pcm) < int(MASTER_SAMPLE_RATE * 0.25):
        return False
    step = max(1, len(pcm) // 4000)
    peak = max((abs(pcm[i]) for i in range(0, len(pcm), step)), default=0)
    return peak >= 250


def _synthesize_beat_pcm(
    beat: ScriptBeat,
    idx: int,
    work_dir: Path,
    settings: Settings,
) -> tuple[array, str]:
    """Produce normalized 48kHz mono PCM for a single ScriptBeat using the right language voice."""
    # 1. Authentic Quran Recitation (real Qari first, native Arabic TTS fallback)
    if beat.lang == "quran":
        if beat.quran_ayahs:
            qari_pcm, provider = _synthesize_quran_qari_pcm(beat.quran_ayahs, settings)
            if qari_pcm is not None and _is_audible(qari_pcm):
                return qari_pcm, provider
        ar_mp3 = work_dir / f"beat_{idx:02d}_ar_quran.mp3"
        ok, prov = _synthesize_edge_tts_file(
            beat.display_ar or beat.spoken_text,
            ar_mp3,
            voice=settings.arabic_tts_voice,
            rate=settings.arabic_tts_rate,
            backup_voices=BACKUP_ARABIC_VOICES,
        )
        if ok:
            pcm = _normalize_pcm(_trim_silence(_decode_to_pcm48k_mono(ar_mp3)))
            if _is_audible(pcm):
                return pcm, prov

    # 2. Native Arabic Dhikr / Dua (ALWAYS native Arabic voice, never English accent!)
    elif beat.lang == "ar":
        ar_mp3 = work_dir / f"beat_{idx:02d}_ar.mp3"
        ok, prov = _synthesize_edge_tts_file(
            beat.spoken_text,
            ar_mp3,
            voice=settings.arabic_tts_voice,
            rate=settings.arabic_tts_rate,
            backup_voices=BACKUP_ARABIC_VOICES,
        )
        if ok:
            pcm = _normalize_pcm(_trim_silence(_decode_to_pcm48k_mono(ar_mp3)), target_rms=4400.0)
            if _is_audible(pcm):
                return pcm, prov

    # 3. Emotional English Narration
    else:
        el_mp3 = work_dir / f"beat_{idx:02d}_el.mp3"
        if _synthesize_elevenlabs_tts_file(beat.spoken_text, el_mp3, settings):
            pcm = _normalize_pcm(_trim_silence(_decode_to_pcm48k_mono(el_mp3)))
            if _is_audible(pcm):
                return pcm, "elevenlabs"

        oa_wav = work_dir / f"beat_{idx:02d}_oa.wav"
        if _synthesize_openai_tts_file(beat.spoken_text, oa_wav, settings):
            pcm = _normalize_pcm(_trim_silence(_decode_to_pcm48k_mono(oa_wav)))
            if _is_audible(pcm):
                return pcm, "openai_tts"

        en_mp3 = work_dir / f"beat_{idx:02d}_en.mp3"
        ok, prov = _synthesize_edge_tts_file(
            beat.spoken_text,
            en_mp3,
            voice=settings.edge_tts_voice,
            rate=settings.edge_tts_rate,
            pitch=settings.edge_tts_pitch,
            backup_voices=BACKUP_ENGLISH_VOICES,
        )
        if ok:
            pcm = _normalize_pcm(_trim_silence(_decode_to_pcm48k_mono(en_mp3)))
            if _is_audible(pcm):
                return pcm, prov

    # Offline fallback: silent placeholder timed naturally to reading speed (rain bed fills softly)
    print(f"[Audio] WARNING: Beat {idx + 1} ({beat.lang}) fell back to silent ambient.", flush=True)
    words = max(len((beat.display_en or beat.display_ar).split()), 5)
    est_sec = max(2.8, min(7.5, words * 0.34))
    return array("h", [0]) * int(est_sec * MASTER_SAMPLE_RATE), "ambient_fallback"


def _mix_soft_night_rain(master_pcm: array, quran_windows: list[tuple[int, int]]) -> array:
    """Layer a delicate, instrument-free night-rain atmosphere under the master voice track.

    Automatically ducks quieter during Quran recitation so the Qari stays pure and front-and-center.
    """
    n = len(master_pcm)
    if n == 0:
        return master_pcm

    rng = random.Random(945)
    state1 = 0.0
    state2 = 0.0
    alpha = 0.06
    fade_in = min(int(MASTER_SAMPLE_RATE * 0.15), n // 8)
    fade_out = min(int(MASTER_SAMPLE_RATE * 0.8), n // 5)

    out = array("h", [0]) * n
    for i in range(n):
        white = rng.uniform(-1.0, 1.0)
        state1 += alpha * (white - state1)
        state2 += (alpha * 0.45) * (state1 - state2)
        swell = 0.88 + 0.12 * math.sin(2.0 * math.pi * i / (MASTER_SAMPLE_RATE * 8.0))

        # Check if inside Quran recitation window -> duck rain very softly
        rain_gain = 1450.0
        for q_start, q_end in quran_windows:
            if q_start <= i <= q_end:
                rain_gain = 520.0
                break

        env = 1.0
        if i < fade_in:
            env = i / float(max(fade_in, 1))
        elif i > n - fade_out:
            env = (n - i) / float(max(fade_out, 1))

        rain_sample = int(state2 * rain_gain * swell * env)
        mixed = master_pcm[i] + rain_sample
        out[i] = max(-32767, min(32767, mixed))
    return out


def _write_wav_48k_mono(pcm: array, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(MASTER_SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def generate_calm_rain_ambient_wav(out_path: Path, duration_sec: float = 24.0) -> AudioAsset:
    """Standalone soft night-rain ambient WAV fallback."""
    silent = array("h", [0]) * int(duration_sec * MASTER_SAMPLE_RATE)
    rain = _mix_soft_night_rain(silent, quran_windows=[])
    _write_wav_48k_mono(rain, out_path)
    return AudioAsset(path=out_path, duration_sec=duration_sec, provider="ambient_fallback")


# Continuous real Quranic passages for --pure-qari mode (16-29s of uninterrupted emotional Qari recitation)
PURE_QARI_PASSAGES: dict[str, list[tuple[int, int]]] = {
    "anxiety_ease_94_5": [(94, 1), (94, 2), (94, 3), (94, 4), (94, 5), (94, 6), (94, 7), (94, 8)],
    "exams_and_tasks_20_25": [(20, 25), (20, 26), (20, 27), (20, 28)],
    "remembering_allah_2_152": [(2, 152), (2, 153)],
    "fajr_discipline_29_69": [(29, 69)],
    "parents_barakah_17_24": [(17, 23), (17, 24)],
    "feeling_behind_93_3": [(93, 1), (93, 2), (93, 3), (93, 4), (93, 5)],
    "trust_when_lost_65_3": [(65, 3)],
    "returning_to_allah_39_53": [(39, 53)],
    "digital_peace_13_28": [(13, 28), (13, 29)],
    "gratitude_multiplier_14_7": [(14, 7)],
    "kind_speech_17_53": [(17, 53)],
    "dua_not_wasted_40_60": [(2, 186)],
}


def _build_pure_qari_audio_track(
    script: VideoScript,
    out_path: Path,
    settings: Settings,
) -> AudioAsset:
    """Build a 100% authentic Qari-only soundtrack (ZERO AI TTS voice!) with evenly paced visual beat timings."""
    passages = PURE_QARI_PASSAGES.get(script.topic_id) or list(script.quran_ayahs)
    print(
        f"[Audio] Pure-Qari Mode (ZERO AI voice): fetching real recitation for {len(passages)} ayah(s)...",
        flush=True,
    )
    qari_pcm, qari_provider = _synthesize_quran_qari_pcm(passages, settings)
    if qari_pcm is None:
        # Offline fallback: calm rain bed for 20s
        qari_pcm = array("h", [0]) * int(20.0 * MASTER_SAMPLE_RATE)
        qari_provider = "ambient_fallback"
    else:
        # Trim leading silence tightly so Qari recitation hits at 0:00.00!
        qari_pcm = _trim_silence(qari_pcm, threshold=220, pad_samples=480)
        # Soft 0.7s rain resonance tail at the end
        qari_pcm.extend(array("h", [0]) * int(0.7 * MASTER_SAMPLE_RATE))

    total_samples = len(qari_pcm)
    if settings.enable_ambient_rain:
        qari_pcm = _mix_soft_night_rain(qari_pcm, quran_windows=[(0, total_samples)])

    _write_wav_48k_mono(qari_pcm, out_path)
    total_duration = total_samples / float(MASTER_SAMPLE_RATE)

    # Distribute visual beats gracefully across the continuous Qari recitation
    weights: list[float] = []
    for b in script.beats:
        if b.kind == "hook":
            weights.append(1.15)
        elif b.kind == "quran":
            weights.append(2.20)
        elif b.kind == "arabic_dhikr":
            weights.append(1.25)
        else:
            weights.append(1.05)

    total_w = sum(weights) or 1.0
    timings: list[BeatTiming] = []
    cursor = 0.0
    provider_label = f"pure_qari:{qari_provider.replace('qari:', '')}"
    for idx, (beat, w) in enumerate(zip(script.beats, weights)):
        seg_dur = (w / total_w) * total_duration
        end_sec = total_duration if idx == len(script.beats) - 1 else cursor + seg_dur
        timings.append(
            BeatTiming(
                beat=beat,
                start_sec=cursor,
                speech_end_sec=end_sec,
                end_sec=end_sec,
                provider=provider_label,
            )
        )
        cursor = end_sec

    print(f"[Audio] Pure-Qari Ready ({total_duration:.1f}s) | Voice: {provider_label}", flush=True)
    return AudioAsset(
        path=out_path,
        duration_sec=total_duration,
        provider=provider_label,
        beat_timings=timings,
    )


def build_audio_track_for_script(
    script: VideoScript,
    out_path: Path,
    settings: Settings,
    custom_audio: Path | None = None,
) -> AudioAsset:
    """Build synchronized multi-voice master audio track with exact beat timestamps."""
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if custom_audio and custom_audio.is_file():
        return AudioAsset(
            path=custom_audio,
            duration_sec=_probe_audio_duration(custom_audio),
            provider="custom",
            beat_timings=[],
        )

    if settings.pure_qari_mode:
        return _build_pure_qari_audio_track(script=script, out_path=out_path, settings=settings)

    clips_dir = out_path.parent / "voice_clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    # Zero dead silence at 0:00.00! Immediate audio hook stops 0:01 TikTok swipes.
    master = array("h")

    timings: list[BeatTiming] = []
    quran_windows: list[tuple[int, int]] = []
    providers_used: list[str] = []

    print(f"[Audio] Building {len(script.beats)} synchronized emotional beats...", flush=True)
    for idx, beat in enumerate(script.beats):
        start_sample = len(master)
        start_sec = start_sample / float(MASTER_SAMPLE_RATE)

        pcm, provider = _synthesize_beat_pcm(beat, idx, clips_dir, settings)
        if idx == 0:
            # Trim Beat 0 leading silence tightly (10ms) so audio hits instantaneously on Frame 0
            pcm = _trim_silence(pcm, threshold=220, pad_samples=480)
        if provider not in providers_used:
            providers_used.append(provider)
        print(
            f"[Audio] Beat {idx + 1}/{len(script.beats)} ({beat.lang}) -> {provider} ({len(pcm) / MASTER_SAMPLE_RATE:.1f}s)",
            flush=True,
        )

        master.extend(pcm)
        speech_end_sample = len(master)
        speech_end_sec = speech_end_sample / float(MASTER_SAMPLE_RATE)

        pause_samples = int(max(0.2, beat.pause_after_sec) * MASTER_SAMPLE_RATE)
        master.extend(array("h", [0]) * pause_samples)
        end_sample = len(master)
        end_sec = end_sample / float(MASTER_SAMPLE_RATE)

        if beat.lang == "quran":
            quran_windows.append((start_sample, end_sample))

        timings.append(
            BeatTiming(
                beat=beat,
                start_sec=start_sec,
                speech_end_sec=speech_end_sec,
                end_sec=end_sec,
                provider=provider,
            )
        )

    # Ensure Beat 0 visually begins at t=0.0s so frame 0 isn't blank
    if timings:
        timings[0].start_sec = 0.0

    if settings.enable_ambient_rain:
        master = _mix_soft_night_rain(master, quran_windows=quran_windows)

    _write_wav_48k_mono(master, out_path)
    total_duration = len(master) / float(MASTER_SAMPLE_RATE)
    provider_summary = " + ".join(providers_used) if providers_used else "ambient_fallback"
    print(f"[Audio] Ready ({total_duration:.1f}s) | Voices: {provider_summary}", flush=True)

    return AudioAsset(
        path=out_path,
        duration_sec=total_duration,
        provider=provider_summary,
        beat_timings=timings,
    )

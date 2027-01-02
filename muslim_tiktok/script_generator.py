"""Script generation & structured beat builder (English + Qari Recitation + Native Arabic).

Never lets an English TTS voice pronounce Arabic! Every video script is composed
of typed `ScriptBeat` items:
  - kind="hook"         (lang="en")    -> emotional English narrator
  - kind="quran"        (lang="quran") -> real EveryAyah Qari recitation + Arabic/English card
  - kind="body"         (lang="en")    -> heartfelt short English reflections
  - kind="dhikr_intro"  (lang="en")    -> soft English lead-in
  - kind="arabic_dhikr" (lang="ar")    -> NATIVE Arabic neural voice (ar-SA-HamedNeural)
  - kind="cta"          (lang="en")    -> warm save/share closing
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings
from .content_library import CURATED_TOPICS, ContentTopic, get_topic_by_id


@dataclass
class ScriptBeat:
    """Single audio-visual scene beat with exact language routing."""

    kind: str  # "hook" | "quran" | "body" | "dhikr_intro" | "arabic_dhikr" | "cta"
    lang: str  # "en" | "quran" | "ar"
    display_en: str
    spoken_text: str
    display_ar: str = ""
    label: str = ""
    sublabel: str = ""
    pause_after_sec: float = 0.35
    quran_ayahs: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class VideoScript:
    """Complete emotional multi-voice script passed to voiceover, renderer, and uploader."""

    topic_id: str
    episode: str
    category: str
    theme: str
    hook: str
    verse_arabic: str
    verse_text: str
    verse_ref: str
    quran_ayahs: list[tuple[int, int]]
    body_segments: list[str]
    dhikr_intro_en: str
    dhikr_arabic: str
    dhikr_translation: str
    cta: str
    caption: str
    hashtags: list[str]
    beats: list[ScriptBeat] = field(default_factory=list)
    source_verified: bool = True
    generated_with_ai: bool = False
    created_at: str = ""

    @property
    def full_narration(self) -> str:
        parts = [b.spoken_text or b.display_en for b in self.beats]
        return " ".join(p.strip() for p in parts if p.strip())

    @property
    def tiktok_title(self) -> str:
        tags = " ".join(self.hashtags)
        title = f"{self.caption} {tags}".strip()
        return title[:2200]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["full_narration"] = self.full_narration
        data["tiktok_title"] = self.tiktok_title
        return data


def _strip_html_tags(text: str) -> str:
    out: list[str] = []
    in_tag = False
    for ch in text:
        if ch == "<":
            in_tag = True
        elif ch == ">":
            in_tag = False
        elif not in_tag:
            out.append(ch)
    return " ".join("".join(out).split())


def fetch_verified_quran_verse(verse_key: str, translation_id: int = 20, timeout: int = 8) -> str | None:
    """Optional live check against public Quran.com v4 API (Saheeh International = 20)."""
    url = f"https://api.quran.com/api/v4/verses/by_key/{verse_key}?translations={translation_id}"
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "MuslimTikTokBot/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        translations = payload.get("verse", {}).get("translations", [])
        if translations:
            cleaned = _strip_html_tags(translations[0].get("text", "")).strip()
            return cleaned or None
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return None
    return None


def pick_next_topic(state_dir: Path, topic_id: str | None = None) -> ContentTopic:
    """Select an explicit topic or rotate cleanly through unused topics."""
    if topic_id:
        return get_topic_by_id(topic_id)

    history_file = state_dir / "used_topics.json"
    used: list[str] = []
    if history_file.is_file():
        try:
            used = json.loads(history_file.read_text(encoding="utf-8"))
        except ValueError:
            used = []

    for topic in CURATED_TOPICS:
        if topic.id not in used:
            return topic
    return CURATED_TOPICS[0]


def mark_topic_used(state_dir: Path, topic_id: str) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    history_file = state_dir / "used_topics.json"
    used: list[str] = []
    if history_file.is_file():
        try:
            used = json.loads(history_file.read_text(encoding="utf-8"))
        except ValueError:
            used = []
    if len(used) >= len(CURATED_TOPICS):
        used = []
    if topic_id not in used:
        used.append(topic_id)
    history_file.write_text(json.dumps(used, indent=2), encoding="utf-8")


def _enhance_with_openai(topic: ContentTopic, settings: Settings) -> dict[str, Any] | None:
    if not settings.openai_api_key:
        return None

    system_prompt = (
        "You write deeply emotional, heartfelt, authentic English TikTok & Instagram Reels scripts for Muslims. "
        "Match the topic's natural mood (do NOT force 'late-night' or 'midnight' unless the topic is explicitly about night). "
        "NEVER include Romanized Arabic words inside the English spoken lines (no 'wudu', 'dhikr', 'rizq', 'barakah', 'fajr', 'dua', 'khayr', 'sabr', 'tawakkul' — use pure natural English like 'prayer', 'blessings', 'remembrance', 'provision', 'patience' so the English voice pronounces every word cleanly; Arabic is voiced separately by a native Arabic speaker). "
        "NEVER alter Quranic verses, NEVER invent or quote Hadith, and NEVER issue Fiqh/halal/haram rulings. "
        "Return strict JSON with keys: "
        "hook (1 intimate second-person line, max 16 words), "
        "body_segments (array of 3 poetic heartfelt English lines, max 16 words each), "
        "cta (1 warm save/share line), caption (short English caption)."
    )
    user_prompt = (
        f"Category: {topic.category} ({topic.episode})\n"
        f"Fixed Verified Verse ({topic.verse_ref}): \"{topic.verse_text}\"\n"
        f"Reference emotional hook: {topic.hook}\n"
        f"Reference body: {list(topic.body_segments)}\n"
        "Write an even more moving, authentic, conversational variation in pure English."
    )
    body = json.dumps(
        {
            "model": settings.openai_model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.75,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parsed = json.loads(data["choices"][0]["message"]["content"])
        if (
            isinstance(parsed.get("hook"), str)
            and isinstance(parsed.get("body_segments"), list)
            and len(parsed["body_segments"]) >= 2
            and isinstance(parsed.get("cta"), str)
            and isinstance(parsed.get("caption"), str)
        ):
            return parsed
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, IndexError):
        return None
    return None


def _enhance_with_gemini(topic: ContentTopic, settings: Settings) -> dict[str, Any] | None:
    if not settings.gemini_api_key:
        return None

    prompt = (
        "Write a deeply emotional, heartfelt, authentic English TikTok & Instagram Reels script for Muslims. "
        "Match the topic's natural mood (do NOT force 'late-night' or 'midnight' unless the topic is explicitly about night). "
        "NEVER include Romanized Arabic words inside the English spoken lines (no 'wudu', 'dhikr', 'rizq', 'barakah', 'fajr', 'dua', 'khayr', 'sabr', 'tawakkul' — Arabic is voiced separately by a native Arabic speaker). "
        "NEVER alter Quranic verses, NEVER invent Hadith quotes, and NEVER issue Fiqh rulings. "
        f"Category: {topic.category}. Fixed Verified Verse ({topic.verse_ref}): \"{topic.verse_text}\". "
        f"Reference hook: {topic.hook}. Reference lines: {list(topic.body_segments)}. "
        "Return ONLY valid JSON with keys: hook (string), body_segments (array of 3 short poetic strings), "
        "cta (string), caption (string)."
    )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
        f"?key={settings.gemini_api_key}"
    )
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.75},
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parsed = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
        if (
            isinstance(parsed.get("hook"), str)
            and isinstance(parsed.get("body_segments"), list)
            and len(parsed["body_segments"]) >= 2
            and isinstance(parsed.get("cta"), str)
            and isinstance(parsed.get("caption"), str)
        ):
            return parsed
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, IndexError):
        return None
    return None


def build_beats(
    episode: str,
    category: str,
    hook: str,
    verse_arabic: str,
    verse_text: str,
    verse_ref: str,
    quran_ayahs: list[tuple[int, int]],
    body_segments: list[str],
    dhikr_intro_en: str,
    dhikr_arabic: str,
    dhikr_translation: str,
    cta: str,
    tight_mode: bool = True,
    open_with_quran: bool = False,
) -> list[ScriptBeat]:
    """Assemble high-retention emotional beat sequence with strict English / Qari / Arabic voice routing.

    In `tight_mode=True` (default, 15-20s TikTok breakout sweet spot):
      - Keeps 1 razor-sharp emotional reflection line after the Qari drop (cuts 39s -> ~17s!)
      - Ends directly on the native Arabic Dhikr climax with an on-screen Save/Ameen cue
    In `open_with_quran=True` (`--quran-first`):
      - Opens IMMEDIATELY at 0:00.0 with real Qari recitation while showing the English scroll-stopper
        hook right above the Arabic Quran verse card (stops 0:01 AI-voice swipe-aways!)
    """
    if open_with_quran:
        beats: list[ScriptBeat] = [
            ScriptBeat(
                kind="quran",
                lang="quran",
                display_en=f"“{verse_text}”",
                display_ar=verse_arabic,
                spoken_text=verse_arabic,
                label=verse_ref,
                sublabel=hook,
                pause_after_sec=0.25,
                quran_ayahs=list(quran_ayahs),
            ),
        ]
    else:
        beats = [
            ScriptBeat(
                kind="hook",
                lang="en",
                display_en=hook,
                spoken_text=hook,
                label=f"{category.upper()}  •  {episode}",
                sublabel="STAY FOR THE RECITATION",
                pause_after_sec=0.22,
            ),
            ScriptBeat(
                kind="quran",
                lang="quran",
                display_en=f"“{verse_text}”",
                display_ar=verse_arabic,
                spoken_text=verse_arabic,
                label=verse_ref,
                sublabel="LISTEN WITH YOUR HEART",
                pause_after_sec=0.25,
                quran_ayahs=list(quran_ayahs),
            ),
        ]

    selected_body = body_segments[:3] if tight_mode else body_segments
    for seg in selected_body:
        beats.append(
            ScriptBeat(
                kind="body",
                lang="en",
                display_en=seg,
                spoken_text=seg,
                label=f"{category.upper()}  •  {episode}",
                pause_after_sec=0.22,
            )
        )

    if not tight_mode and dhikr_intro_en.strip():
        beats.append(
            ScriptBeat(
                kind="dhikr_intro",
                lang="en",
                display_en=dhikr_intro_en,
                spoken_text=dhikr_intro_en,
                label="PAUSE & REMEMBER",
                pause_after_sec=0.22,
            )
        )

    if dhikr_arabic.strip():
        beats.append(
            ScriptBeat(
                kind="arabic_dhikr",
                lang="ar",
                display_en=f"“{dhikr_translation}”",
                display_ar=dhikr_arabic,
                spoken_text=dhikr_arabic,
                label="SAY IT WITH YOUR HEART",
                sublabel="SAVE THIS • TYPE AMEEN",
                pause_after_sec=0.35 if tight_mode else 0.40,
            )
        )

    if not tight_mode:
        beats.append(
            ScriptBeat(
                kind="cta",
                lang="en",
                display_en=cta,
                spoken_text=cta,
                label="SAVE & SHARE THE KHAYR",
                pause_after_sec=0.28,
            )
        )
    return beats


def generate_script(
    settings: Settings,
    topic_id: str | None = None,
    use_ai: bool = True,
    verify_live_quran: bool = False,
) -> VideoScript:
    """Build and verify an emotional English + Arabic TikTok script."""
    from .verifier import verify_script_integrity

    topic = pick_next_topic(settings.state_dir, topic_id=topic_id)
    verse_text = topic.verse_text

    if verify_live_quran:
        live_verse = fetch_verified_quran_verse(topic.quran_verse_key)
        if live_verse:
            verse_text = live_verse

    hook = topic.hook
    body_segments = list(topic.body_segments)
    cta = topic.cta
    caption = topic.caption
    ai_used = False

    if use_ai:
        ai_variation = _enhance_with_openai(topic, settings) or _enhance_with_gemini(topic, settings)
        if ai_variation:
            hook = ai_variation["hook"].strip()
            body_segments = [str(s).strip() for s in ai_variation["body_segments"] if str(s).strip()][:4]
            cta = ai_variation["cta"].strip()
            caption = ai_variation["caption"].strip()
            ai_used = True

    beats = build_beats(
        episode=topic.episode,
        category=topic.category,
        hook=hook,
        verse_arabic=topic.verse_arabic,
        verse_text=verse_text,
        verse_ref=topic.verse_ref,
        quran_ayahs=list(topic.quran_ayahs),
        body_segments=body_segments,
        dhikr_intro_en=topic.dhikr_intro_en,
        dhikr_arabic=topic.dhikr_arabic,
        dhikr_translation=topic.dhikr_translation,
        cta=cta,
        tight_mode=settings.viral_tight_mode,
        open_with_quran=settings.open_with_quran,
    )

    script = VideoScript(
        topic_id=topic.id,
        episode=topic.episode,
        category=topic.category,
        theme=topic.theme,
        hook=hook,
        verse_arabic=topic.verse_arabic,
        verse_text=verse_text,
        verse_ref=topic.verse_ref,
        quran_ayahs=list(topic.quran_ayahs),
        body_segments=body_segments,
        dhikr_intro_en=topic.dhikr_intro_en,
        dhikr_arabic=topic.dhikr_arabic,
        dhikr_translation=topic.dhikr_translation,
        cta=cta,
        caption=caption,
        hashtags=list(topic.hashtags),
        beats=beats,
        source_verified=True,
        generated_with_ai=ai_used,
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    # Automatic Anti-Hallucination & Quran.com Arabic Verification Guard
    require_online = bool(verify_live_quran or settings.strict_verified)
    check = verify_script_integrity(
        script=script,
        original_topic=topic,
        state_dir=settings.state_dir,
        require_online_check=require_online,
    )
    if check.verified_online:
        print(
            f"[Verify] Quran.com OK -> {check.verse_ref} ({', '.join(check.matched_ayahs)}) verified verbatim.",
            flush=True,
        )
    return script

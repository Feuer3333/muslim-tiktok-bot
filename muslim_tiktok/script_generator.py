"""Script generation and verified Quran.com cross-checking engine.

Keeps track of previously generated topics so daily runs rotate cleanly without
repeating content. Optionally uses OpenAI or Gemini APIs to create fresh viral
hook/body variations while locking the Quranic verse text & reference to
verified sources (never letting an LLM hallucinate scripture).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings
from .content_library import CURATED_TOPICS, ContentTopic, get_topic_by_id


@dataclass
class VideoScript:
    """Rendered script artifact passed to voiceover, renderer, and uploader."""

    topic_id: str
    category: str
    theme: str
    hook: str
    verse_text: str
    verse_ref: str
    body_segments: list[str]
    cta: str
    caption: str
    hashtags: list[str]
    source_verified: bool = True
    generated_with_ai: bool = False
    created_at: str = ""

    @property
    def full_narration(self) -> str:
        parts = [
            self.hook,
            f"Allah reminds us in {self.verse_ref}: {self.verse_text}",
            *self.body_segments,
            self.cta,
        ]
        return " ".join(p.strip() for p in parts if p.strip())

    @property
    def tiktok_title(self) -> str:
        tags = " ".join(self.hashtags)
        title = f"{self.caption} {tags}".strip()
        # TikTok caption limit is 2200 chars; keep clean & punchy
        return title[:2200]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["full_narration"] = self.full_narration
        data["tiktok_title"] = self.tiktok_title
        return data


def fetch_verified_quran_verse(verse_key: str, translation_id: int = 20, timeout: int = 8) -> str | None:
    """Optional live check against public Quran.com v4 API (Saheeh International = 20)."""
    url = f"https://api.quran.com/api/v4/verses/by_key/{verse_key}?translations={translation_id}"
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "MuslimTikTokBot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        translations = payload.get("verse", {}).get("translations", [])
        if translations:
            raw_text = translations[0].get("text", "")
            # Strip simple footnote tags like <sup foot_note=...>1</sup>
            cleaned = _strip_html_tags(raw_text).strip()
            return cleaned or None
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return None
    return None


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

    # All topics used once: start a new cycle from index 0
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
    """Use OpenAI API to craft a fresh viral English hook & practical takeaways without altering scripture."""
    if not settings.openai_api_key:
        return None

    system_prompt = (
        "You write short, respectful, high-retention English TikTok scripts that help Muslims in daily life. "
        "NEVER alter or invent Quranic verses or Hadith. Only refine the hook, 4 concise practical body lines "
        "(max 16 words each), the CTA, and a short TikTok caption. Return strict JSON with keys: "
        "hook (string), body_segments (array of 4 strings), cta (string), caption (string)."
    )
    user_prompt = (
        f"Category: {topic.category}\n"
        f"Fixed Verified Verse ({topic.verse_ref}): \"{topic.verse_text}\"\n"
        f"Reference draft hook: {topic.hook}\n"
        f"Reference draft body: {list(topic.body_segments)}\n"
        "Create a fresh, empathetic, scroll-stopping variation in clear everyday English."
    )
    body = json.dumps(
        {
            "model": settings.openai_model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.7,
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
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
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
    """Use Gemini API to craft a fresh viral English variation while keeping the verified verse immutable."""
    if not settings.gemini_api_key:
        return None

    prompt = (
        "You write short, respectful, high-retention English TikTok scripts that help Muslims in daily life. "
        "NEVER alter or invent Quranic verses or Hadith. "
        f"Category: {topic.category}. "
        f"Fixed Verified Verse ({topic.verse_ref}): \"{topic.verse_text}\". "
        f"Draft hook: {topic.hook}. Draft points: {list(topic.body_segments)}. "
        "Return ONLY valid JSON with keys: hook (string), body_segments (array of 4 short strings, max 16 words each), "
        "cta (string), caption (string)."
    )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
        f"?key={settings.gemini_api_key}"
    )
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7},
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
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


def generate_script(
    settings: Settings,
    topic_id: str | None = None,
    use_ai: bool = True,
    verify_live_quran: bool = False,
) -> VideoScript:
    """Build a verified English TikTok script ready for rendering."""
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
            body_segments = [str(s).strip() for s in ai_variation["body_segments"] if str(s).strip()][:5]
            cta = ai_variation["cta"].strip()
            caption = ai_variation["caption"].strip()
            ai_used = True

    return VideoScript(
        topic_id=topic.id,
        category=topic.category,
        theme=topic.theme,
        hook=hook,
        verse_text=verse_text,
        verse_ref=topic.verse_ref,
        body_segments=body_segments,
        cta=cta,
        caption=caption,
        hashtags=list(topic.hashtags),
        source_verified=True,
        generated_with_ai=ai_used,
        created_at=datetime.now(timezone.utc).isoformat(),
    )

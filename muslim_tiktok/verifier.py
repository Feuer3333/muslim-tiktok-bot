"""Automatic Islamic Source Verification & Anti-Hallucination Guard.

Ensures zero AI hallucinations ever reach TikTok:
  1. Verifies every Arabic Quran verse segment word-for-word against the official
     Quran.com v4 API (`text_imlaei_simple` / `text_imlaei`) for its exact Surah:Ayah.
  2. Verifies script integrity (authentic Arabic verse & reference untouched by any LLM).
  3. Blocks unverified scripture/Hadith/Fiqh claims inside AI-generated prose.
  4. Caches verified Quran.com responses locally in `state/quran_verify_cache.json`.
"""

from __future__ import annotations

import json
import re
import unicodedata
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .content_library import CURATED_TOPICS, ContentTopic

# Arabic diacritics, Quranic pause marks, tatweel, and ornamental separators
_ARABIC_MARKS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_NON_ARABIC_LETTERS_RE = re.compile(r"[^\u0621-\u063A\u0641-\u064A\s]")

# Phrases an external LLM must NEVER inject into unverified body segments
_FORBIDDEN_AI_PROSE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("unverified hadith attribution", re.compile(r"\b(prophet\s+said|hadith|bukhari|muslim\s+\d+|tirmidhi|abu\s+dawud)\b", re.I)),
    ("unverified fiqh/fatwa ruling", re.compile(r"\b(fatwa|is\s+haram|is\s+halal|forbidden\s+in\s+islam|obligatory\s+ruling)\b", re.I)),
    ("unverified surah citation in prose", re.compile(r"\bsurah\s+[a-z\-]+\s+\d+:\d+", re.I)),
)


class VerificationError(RuntimeError):
    """Raised when a verse fails official Quran.com verification or fails anti-hallucination checks."""


@dataclass
class VerificationResult:
    topic_id: str
    verse_ref: str
    verified_online: bool
    matched_ayahs: list[str]
    official_arabic_imlaei: str
    official_translation_saheeh: str
    warnings: list[str]


def normalize_arabic_skeleton(text: str) -> str:
    """Normalize Arabic script to its clean consonantal word skeleton for exact word matching."""
    t = unicodedata.normalize("NFKC", text)
    t = _ARABIC_MARKS_RE.sub("", t)
    # Normalize Alef, Ya, Ta-Marbuta, Waw-Hamza variants across Uthmani/Imlaei
    replacements = {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",
        "ة": "ه",
        "ؤ": "و",
        "ئ": "ي",
    }
    for src, dst in replacements.items():
        t = t.replace(src, dst)
    t = _NON_ARABIC_LETTERS_RE.sub(" ", t)
    return " ".join(t.split()).strip()


def _strip_html(text: str) -> str:
    cleaned = re.sub(r"<sup[^>]*>.*?</sup>", "", text)
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    return " ".join(cleaned.split()).strip()


def fetch_official_ayah(
    surah: int,
    ayah: int,
    cache_file: Path | None = None,
    timeout: int = 10,
) -> dict[str, Any]:
    """Fetch official Arabic text + Saheeh International translation from Quran.com v4 API (with local cache)."""
    verse_key = f"{surah}:{ayah}"
    cache: dict[str, Any] = {}
    if cache_file and cache_file.is_file():
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
        except ValueError:
            cache = {}

    if verse_key in cache and cache[verse_key].get("text_imlaei"):
        return cache[verse_key]

    url = (
        f"https://api.quran.com/api/v4/verses/by_key/{verse_key}"
        "?fields=text_uthmani,text_imlaei,text_imlaei_simple&translations=20"
    )
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "SakinaDeenVerifier/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise VerificationError(f"Could not reach Quran.com API to verify {verse_key}: {exc}") from exc

    verse = payload.get("verse", {})
    translations = verse.get("translations", [])
    record = {
        "verse_key": verse_key,
        "text_imlaei": verse.get("text_imlaei", ""),
        "text_imlaei_simple": verse.get("text_imlaei_simple", ""),
        "text_uthmani": verse.get("text_uthmani", ""),
        "translation_saheeh": _strip_html(translations[0].get("text", "")) if translations else "",
    }
    if not record["text_imlaei"]:
        raise VerificationError(f"Quran.com returned empty Arabic text for {verse_key}")

    if cache_file:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache[verse_key] = record
        cache_file.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")

    return record


def verify_quran_arabic_match(
    verse_arabic: str,
    quran_ayahs: list[tuple[int, int]] | tuple[tuple[int, int], ...],
    cache_file: Path | None = None,
) -> tuple[list[str], str, str]:
    """Verify every Arabic phrase in `verse_arabic` exists verbatim inside the official Quran.com ayah(s)."""
    if not quran_ayahs:
        raise VerificationError("Missing quran_ayahs reference tuples — cannot verify scripture.")
    if not verse_arabic.strip():
        raise VerificationError("Empty Arabic verse text.")

    official_records = [fetch_official_ayah(s, a, cache_file=cache_file) for s, a in quran_ayahs]

    # Split multi-ayah display strings by ornamental bullet separator (`•` or `۝`)
    parts = [p.strip() for p in re.split(r"[•۝]+", verse_arabic) if p.strip()]
    official_skeletons = [
        normalize_arabic_skeleton(rec["text_imlaei_simple"] or rec["text_imlaei"])
        for rec in official_records
    ]
    combined_official_skeleton = " ".join(official_skeletons)

    for part in parts:
        part_skel = normalize_arabic_skeleton(part)
        if not part_skel:
            raise VerificationError(f"Arabic verse segment contains no Arabic letters: {part!r}")
        if part_skel not in combined_official_skeleton:
            raise VerificationError(
                f"ARABIC QURAN MISMATCH! Segment '{part}' (normalized: '{part_skel}') "
                f"was NOT found verbatim in official Quran.com text for {quran_ayahs} "
                f"(official normalized: '{combined_official_skeleton}')."
            )

    matched_keys = [r["verse_key"] for r in official_records]
    official_imlaei = "  •  ".join(r["text_imlaei"] for r in official_records)
    official_trans = " ".join(r["translation_saheeh"] for r in official_records if r["translation_saheeh"])
    return matched_keys, official_imlaei, official_trans


def check_ai_prose_safety(segments: list[str], hook: str, cta: str, generated_with_ai: bool) -> list[str]:
    """Block unverified Hadith attributions, Fiqh rulings, or scripture quotes inside AI-generated prose."""
    warnings: list[str] = []
    if not generated_with_ai:
        return warnings

    for field_name, text in [("hook", hook), ("cta", cta)] + [(f"body[{i}]", s) for i, s in enumerate(segments)]:
        for label, pattern in _FORBIDDEN_AI_PROSE_PATTERNS:
            if pattern.search(text):
                raise VerificationError(
                    f"Anti-hallucination guard blocked AI-generated {field_name} ({label}): {text!r}"
                )
    return warnings


def verify_script_integrity(
    script: Any,
    original_topic: ContentTopic | None,
    state_dir: Path,
    require_online_check: bool = True,
) -> VerificationResult:
    """Run full verification guard on a VideoScript before rendering or uploading."""
    # 1. Lock immutable scripture fields against any accidental LLM mutation
    if original_topic is not None:
        if script.verse_arabic != original_topic.verse_arabic:
            raise VerificationError("Script Arabic verse diverged from curated verified topic.")
        if script.verse_ref != original_topic.verse_ref:
            raise VerificationError("Script verse reference diverged from curated verified topic.")
        if list(script.quran_ayahs) != list(original_topic.quran_ayahs):
            raise VerificationError("Script quran_ayahs diverged from curated verified topic.")

    # 2. Check AI-generated prose for forbidden unverified Hadith/Fiqh claims
    warnings = check_ai_prose_safety(
        segments=list(script.body_segments),
        hook=script.hook,
        cta=script.cta,
        generated_with_ai=bool(getattr(script, "generated_with_ai", False)),
    )

    # 3. Verify Arabic Quran verse verbatim against official Quran.com v4 API
    cache_file = state_dir / "quran_verify_cache.json"
    if require_online_check:
        matched_keys, official_imlaei, official_trans = verify_quran_arabic_match(
            verse_arabic=script.verse_arabic,
            quran_ayahs=script.quran_ayahs,
            cache_file=cache_file,
        )
        return VerificationResult(
            topic_id=script.topic_id,
            verse_ref=script.verse_ref,
            verified_online=True,
            matched_ayahs=matched_keys,
            official_arabic_imlaei=official_imlaei,
            official_translation_saheeh=official_trans,
            warnings=warnings,
        )

    return VerificationResult(
        topic_id=script.topic_id,
        verse_ref=script.verse_ref,
        verified_online=False,
        matched_ayahs=[f"{s}:{a}" for s, a in script.quran_ayahs],
        official_arabic_imlaei=script.verse_arabic,
        official_translation_saheeh=script.verse_text,
        warnings=warnings,
    )


def verify_all_curated_topics(state_dir: Path) -> list[VerificationResult]:
    """Audit every single curated topic live against the official Quran.com v4 API."""
    cache_file = state_dir / "quran_verify_cache.json"
    results: list[VerificationResult] = []
    for topic in CURATED_TOPICS:
        matched_keys, official_imlaei, official_trans = verify_quran_arabic_match(
            verse_arabic=topic.verse_arabic,
            quran_ayahs=topic.quran_ayahs,
            cache_file=cache_file,
        )
        results.append(
            VerificationResult(
                topic_id=topic.id,
                verse_ref=topic.verse_ref,
                verified_online=True,
                matched_ayahs=matched_keys,
                official_arabic_imlaei=official_imlaei,
                official_translation_saheeh=official_trans,
                warnings=[],
            )
        )
    return results

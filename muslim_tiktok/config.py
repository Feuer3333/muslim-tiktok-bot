"""Configuration loader for Muslim TikTok Automation pipeline."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def load_dotenv(env_path: Path | None = None) -> None:
    """Load key=value pairs from a local .env file without overriding existing env vars."""
    path = env_path or Path(".env")
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass
class Settings:
    """Runtime settings loaded from environment variables and .env."""

    # TikTok Developer App credentials (https://developers.tiktok.com)
    tiktok_client_key: str = ""
    tiktok_client_secret: str = ""
    tiktok_redirect_uri: str = "https://feuer3333.github.io/muslim-tiktok-bot/callback.html"
    tiktok_token_file: Path = field(default_factory=lambda: Path("state/tiktok_tokens.json"))

    # Posting behavior: "draft" (Inbox / video.upload) or "direct" (Direct Post / video.publish)
    tiktok_post_mode: str = "draft"
    # Privacy level for Direct Post: SELF_ONLY (required before TikTok audit) or PUBLIC_TO_EVERYONE
    tiktok_privacy_level: str = "SELF_ONLY"
    # Always disclose AI-generated content per TikTok policy
    tiktok_is_aigc: bool = True

    # Emotional English narrator (exact warm, deep, reflective voice from Video 1!)
    edge_tts_voice: str = "en-GB-RyanNeural"
    edge_tts_rate: str = "-10%"
    edge_tts_pitch: str = "+0Hz"

    # Native Arabic narrator for Dhikr/Duas (NEVER reads Arabic with English accent!)
    arabic_tts_voice: str = "ar-SA-HamedNeural"
    arabic_tts_rate: str = "-12%"

    # Authentic Quran Qari recitation from EveryAyah.com (e.g. Yasser_Ad-Dussary_128kbps, Alafasy_128kbps)
    quran_reciter: str = "Yasser_Ad-Dussary_128kbps"
    enable_ambient_rain: bool = True
    # Automatically verify Arabic Quran verses live against Quran.com v4 API & block AI hallucinations
    strict_verified: bool = True

    # Viral retention mode: keeps full heartfelt content (~25-30s, all reflection lines)
    # while ending directly on the emotional Arabic Dhikr climax (no drop-off spoken outro!)
    viral_tight_mode: bool = True

    # Quran-First mode (optional A/B test via --quran-first): opens at 0:00 with real Qari recitation
    open_with_quran: bool = False

    # Pure-Qari viral mode (--pure-qari / PURE_QARI_MODE=true):
    # 100% continuous real Qari recitation + rain (ZERO AI TTS voice!) with bold English editorial slides
    pure_qari_mode: bool = False

    # B-roll mode: "auto" (uses Pixabay/Pexels/local if available, else 6-scene Ken Burns),
    # "cinematic" (always crisp unified 6-scene Ken Burns aesthetic), or "video" (real B-roll)
    broll_mode: str = "auto"

    # Optional Instagram Reels Publishing API (Meta Instagram Platform)
    # Simplest mode ("instagram"): Instagram Login token from Meta for Developers (NO Facebook Page needed!)
    instagram_access_token: str = ""
    instagram_user_id: str = ""  # Optional: auto-discovered via /me when blank
    instagram_auth_mode: str = "instagram"  # "instagram" (graph.instagram.com) or "facebook" (graph.facebook.com)
    instagram_share_to_feed: bool = True

    # Optional FREE B-Roll Video API keys (Pixabay is instant & free: https://pixabay.com/api/docs/)
    pixabay_api_key: str = ""
    pexels_api_key: str = ""

    # Optional paid AI providers for script variation & voiceover
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_tts_voice: str = "onyx"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "pNInz6obpgDQGcFmaJgB"  # Adam (deep calm voice)

    # Video rendering settings
    output_dir: Path = field(default_factory=lambda: Path("output"))
    state_dir: Path = field(default_factory=lambda: Path("state"))
    video_width: int = 1080
    video_height: int = 1920
    video_fps: int = 30
    brand_handle: str = "@sakina_deen_content"

    @classmethod
    def from_env(cls, env_path: Path | None = None) -> "Settings":
        load_dotenv(env_path)
        return cls(
            tiktok_client_key=os.getenv("TIKTOK_CLIENT_KEY", ""),
            tiktok_client_secret=os.getenv("TIKTOK_CLIENT_SECRET", ""),
            tiktok_redirect_uri=os.getenv(
                "TIKTOK_REDIRECT_URI",
                "https://feuer3333.github.io/muslim-tiktok-bot/callback.html",
            ),
            tiktok_token_file=Path(os.getenv("TIKTOK_TOKEN_FILE", "state/tiktok_tokens.json")),
            tiktok_post_mode=os.getenv("TIKTOK_POST_MODE", "draft").lower(),
            tiktok_privacy_level=os.getenv("TIKTOK_PRIVACY_LEVEL", "SELF_ONLY"),
            tiktok_is_aigc=os.getenv("TIKTOK_IS_AIGC", "true").lower() in ("1", "true", "yes"),
            edge_tts_voice=os.getenv("EDGE_TTS_VOICE", "en-GB-RyanNeural"),
            edge_tts_rate=os.getenv("EDGE_TTS_RATE", "-10%"),
            edge_tts_pitch=os.getenv("EDGE_TTS_PITCH", "+0Hz"),
            arabic_tts_voice=os.getenv("ARABIC_TTS_VOICE", "ar-SA-HamedNeural"),
            arabic_tts_rate=os.getenv("ARABIC_TTS_RATE", "-12%"),
            quran_reciter=os.getenv("QURAN_RECITER", "Yasser_Ad-Dussary_128kbps"),
            enable_ambient_rain=os.getenv("ENABLE_AMBIENT_RAIN", "true").lower() in ("1", "true", "yes"),
            strict_verified=os.getenv("STRICT_VERIFIED", "true").lower() in ("1", "true", "yes"),
            viral_tight_mode=os.getenv("VIRAL_TIGHT_MODE", "true").lower() in ("1", "true", "yes"),
            open_with_quran=os.getenv("OPEN_WITH_QURAN", "false").lower() in ("1", "true", "yes"),
            pure_qari_mode=os.getenv("PURE_QARI_MODE", "false").lower() in ("1", "true", "yes"),
            broll_mode=os.getenv("BROLL_MODE", "auto").lower(),
            instagram_access_token=os.getenv("INSTAGRAM_ACCESS_TOKEN", ""),
            instagram_user_id=os.getenv("INSTAGRAM_USER_ID", ""),
            instagram_auth_mode=os.getenv("INSTAGRAM_AUTH_MODE", "instagram").lower(),
            instagram_share_to_feed=os.getenv("INSTAGRAM_SHARE_TO_FEED", "true").lower() in ("1", "true", "yes"),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", ""),
            pexels_api_key=os.getenv("PEXELS_API_KEY", ""),
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            openai_tts_voice=os.getenv("OPENAI_TTS_VOICE", "onyx"),
            gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            elevenlabs_api_key=os.getenv("ELEVENLABS_API_KEY", ""),
            elevenlabs_voice_id=os.getenv("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB"),
            output_dir=Path(os.getenv("OUTPUT_DIR", "output")),
            state_dir=Path(os.getenv("STATE_DIR", "state")),
            video_width=int(os.getenv("VIDEO_WIDTH", "1080")),
            video_height=int(os.getenv("VIDEO_HEIGHT", "1920")),
            video_fps=int(os.getenv("VIDEO_FPS", "30")),
            brand_handle=os.getenv("BRAND_HANDLE", "@sakina_deen_content"),
        )

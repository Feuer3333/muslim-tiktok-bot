"""CLI orchestrator for Muslim TikTok Automation (generation + TikTok API v2)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings
from .content_library import CURATED_TOPICS
from .instagram_api import InstagramClient
from .oauth_server import run_oauth_login_flow
from .script_generator import generate_script, mark_topic_used
from .tiktok_api import TikTokClient
from .video_renderer import render_tiktok_video
from .voiceover import build_audio_track_for_script


def generate_video_bundle(
    settings: Settings,
    topic_id: str | None = None,
    use_ai: bool = True,
    verify_quran: bool = False,
    custom_audio: Path | None = None,
) -> dict[str, Any]:
    """Generate a complete vertical video package (script.json + multi-voice audio + 9:16 MP4)."""
    script = generate_script(
        settings=settings,
        topic_id=topic_id,
        use_ai=use_ai,
        verify_live_quran=verify_quran,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    slug = f"{stamp}_{script.topic_id}"
    out_dir = settings.output_dir / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    audio_path = out_dir / "master_audio.wav"
    audio_asset = build_audio_track_for_script(
        script=script,
        out_path=audio_path,
        settings=settings,
        custom_audio=custom_audio,
    )

    mp4_path = out_dir / f"{script.topic_id}.mp4"
    render_tiktok_video(script=script, audio_asset=audio_asset, out_mp4=mp4_path, settings=settings)

    metadata = {
        "video_path": str(mp4_path.resolve()),
        "audio_path": str(audio_asset.path.resolve()),
        "audio_provider": audio_asset.provider,
        "duration_sec": round(audio_asset.duration_sec, 2),
        "file_size_bytes": mp4_path.stat().st_size,
        "script": script.to_dict(),
    }
    meta_path = out_dir / "metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    return metadata


def upload_video_bundle(
    settings: Settings,
    video_path: Path,
    title: str,
    mode: str | None = None,
    privacy_level: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Upload a rendered MP4 using TikTok Content Posting API v2."""
    client = TikTokClient(settings)
    post_mode = (mode or settings.tiktok_post_mode).lower()

    if post_mode == "direct":
        return client.post_video_direct(
            video_path=video_path,
            title=title,
            privacy_level=privacy_level,
            is_aigc=settings.tiktok_is_aigc,
            dry_run=dry_run,
        )
    if post_mode == "draft":
        return client.upload_video_draft(video_path=video_path, dry_run=dry_run)
    raise ValueError(f"Unsupported TIKTOK_POST_MODE '{post_mode}'. Use 'draft' or 'direct'.")


def publish_instagram_bundle(
    settings: Settings,
    video_path: Path,
    caption: str,
    video_url: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Publish a rendered 9:16 MP4 directly as an Instagram Reel via official Meta API."""
    client = InstagramClient(settings)
    return client.publish_reel(
        video_path=video_path,
        caption=caption,
        video_url=video_url,
        share_to_feed=settings.instagram_share_to_feed,
        dry_run=dry_run,
    )


def _format_viral_caption(meta: dict[str, Any]) -> str:
    sc = meta.get("script", {})
    caption = str(sc.get("caption", "")).strip()
    hashtags = " ".join(sc.get("hashtags", [])[:5])
    verse_ref = str(sc.get("verse_ref", "")).strip()
    return f"{caption} Type 'Ameen' if this reached you at the right time. ({verse_ref})\n\n{hashtags}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="muslim-tiktok-bot",
        description="Automated English Islamic vertical video generator + official TikTok & Instagram Reels publisher.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list-topics", help="List all verified English Islamic viral video topics.")
    sub.add_parser("verify-all", help="Audit all curated Arabic Quran verses live against official Quran.com v4 API.")
    sub.add_parser("ig-check", help="Verify your Instagram Access Token and display your connected IG account ID.")
    sub.add_parser("ig-refresh", help="Refresh your 60-day Instagram long-lived access token.")

    gen = sub.add_parser("generate", help="Generate a 9:16 video locally without uploading.")
    gen.add_argument("--topic", default=None, help="Explicit topic ID (default: auto-rotate next unused topic).")
    gen.add_argument("--no-ai", action="store_true", help="Use curated verified script directly without OpenAI/Gemini.")
    gen.add_argument("--verify-quran", action="store_true", help="Cross-check verse text live via Quran.com API.")
    gen.add_argument("--audio-file", type=Path, default=None, help="Optional custom voiceover/nasheed audio file.")
    gen.add_argument("--quran-first", action="store_true", help="Start at 0:00 with real Qari recitation + English hook on screen.")

    for auth_cmd in ("auth", "auth-server"):
        auth = sub.add_parser(auth_cmd, help="Connect your TikTok account via OAuth 2.0.")
        auth.add_argument(
            "--scopes",
            default="user.info.basic,video.upload",
            help="Comma-separated TikTok scopes (default: user.info.basic,video.upload; add ,video.publish for Direct Post).",
        )

    up = sub.add_parser("upload", help="Upload an existing MP4 to TikTok via Content Posting API v2.")
    up.add_argument("--video", type=Path, required=True, help="Path to MP4 file.")
    up.add_argument("--title", default="Daily Islamic Reminder #Islam #MuslimTikTok", help="Caption (Direct Post).")
    up.add_argument("--mode", choices=("draft", "direct"), default=None, help="Upload mode (draft or direct).")
    up.add_argument("--privacy", default=None, help="Direct Post privacy (SELF_ONLY, PUBLIC_TO_EVERYONE, etc.).")
    up.add_argument("--dry-run", action="store_true", help="Print API payload without sending to TikTok.")

    ig_up = sub.add_parser("ig-upload", help="Publish an existing 9:16 MP4 directly as an Instagram Reel.")
    ig_up.add_argument("--video", type=Path, required=True, help="Path to local MP4 file.")
    ig_up.add_argument(
        "--caption",
        default="Take a breath and remember Allah today. Type 'Ameen' if this reached you at the right time.\n\n#islam #quran #islamicreminders #muslimreels #tawakkul",
        help="Instagram Reel caption + hashtags.",
    )
    ig_up.add_argument("--video-url", default=None, help="Optional already-public HTTPS MP4 URL (skips auto staging).")
    ig_up.add_argument("--dry-run", action="store_true", help="Print Instagram API payload without publishing.")

    daily = sub.add_parser("run-daily", help="Generate today's video and publish to TikTok, Instagram Reels, or both.")
    daily.add_argument("--topic", default=None, help="Optional topic override.")
    daily.add_argument("--no-ai", action="store_true", help="Skip external LLM variation.")
    daily.add_argument("--verify-quran", action="store_true", help="Cross-check verse via Quran.com API.")
    daily.add_argument("--audio-file", type=Path, default=None, help="Optional custom audio file.")
    daily.add_argument("--quran-first", action="store_true", help="Start at 0:00 with real Qari recitation + English hook on screen.")
    daily.add_argument(
        "--platform",
        choices=("tiktok", "instagram", "both"),
        default="tiktok",
        help="Target platform(s): tiktok (default), instagram, or both.",
    )
    daily.add_argument("--mode", choices=("draft", "direct"), default=None, help="Override TIKTOK_POST_MODE.")
    daily.add_argument("--privacy", default=None, help="Override TIKTOK_PRIVACY_LEVEL.")
    daily.add_argument("--video-url", default=None, help="Optional public HTTPS URL for Instagram Reel.")
    daily.add_argument("--dry-run", action="store_true", help="Generate real video, simulate API uploads.")

    return parser


def _print_copy_paste_caption(meta: dict[str, Any]) -> None:
    """Print a ready-to-paste viral caption with comment trigger for Draft posting."""
    suggested = _format_viral_caption(meta)
    print("\n" + "=" * 66)
    print("COPY-PASTE CAPTION (for TikTok Drafts / Reels & more comments):")
    print("-" * 66)
    print(suggested)
    print("=" * 66 + "\n", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = Settings.from_env()

    if getattr(args, "quran_first", False):
        settings.open_with_quran = True

    if args.command == "list-topics":
        for i, topic in enumerate(CURATED_TOPICS, start=1):
            print(f"{i:02d}. {topic.id:<26} | {topic.category:<26} | {topic.verse_ref}")
        return 0

    if args.command == "verify-all":
        from .verifier import verify_all_curated_topics

        results = verify_all_curated_topics(settings.state_dir)
        for i, res in enumerate(results, start=1):
            print(f"{i:02d}. VERIFIED [OK] | {res.topic_id:<26} | {res.verse_ref:<26} | Ayahs: {', '.join(res.matched_ayahs)}")
        print(f"\nAll {len(results)} topics verified verbatim against official Quran.com v4 API.")
        return 0

    if args.command == "ig-check":
        info = InstagramClient(settings).get_account_info()
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    if args.command == "ig-refresh":
        refreshed = InstagramClient(settings).refresh_long_lived_token()
        print(json.dumps(refreshed, indent=2, ensure_ascii=False))
        return 0

    if args.command in ("auth", "auth-server"):
        scopes = tuple(s.strip() for s in args.scopes.split(",") if s.strip())
        run_oauth_login_flow(settings, scopes=scopes)
        return 0

    if args.command == "generate":
        meta = generate_video_bundle(
            settings=settings,
            topic_id=args.topic,
            use_ai=not args.no_ai,
            verify_quran=args.verify_quran,
            custom_audio=args.audio_file,
        )
        print(json.dumps(meta, indent=2, ensure_ascii=False))
        _print_copy_paste_caption(meta)
        return 0

    if args.command == "upload":
        res = upload_video_bundle(
            settings=settings,
            video_path=args.video,
            title=args.title,
            mode=args.mode,
            privacy_level=args.privacy,
            dry_run=args.dry_run,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.command == "ig-upload":
        res = publish_instagram_bundle(
            settings=settings,
            video_path=args.video,
            caption=args.caption,
            video_url=args.video_url,
            dry_run=args.dry_run,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.command == "run-daily":
        meta = generate_video_bundle(
            settings=settings,
            topic_id=args.topic,
            use_ai=not args.no_ai,
            verify_quran=args.verify_quran,
            custom_audio=args.audio_file,
        )
        result: dict[str, Any] = {"generated": meta}
        video_path = Path(meta["video_path"])

        if args.platform in ("tiktok", "both"):
            result["tiktok_upload"] = upload_video_bundle(
                settings=settings,
                video_path=video_path,
                title=meta["script"]["tiktok_title"],
                mode=args.mode,
                privacy_level=args.privacy,
                dry_run=args.dry_run,
            )

        if args.platform in ("instagram", "both"):
            result["instagram_publish"] = publish_instagram_bundle(
                settings=settings,
                video_path=video_path,
                caption=_format_viral_caption(meta),
                video_url=args.video_url,
                dry_run=args.dry_run,
            )

        if not args.dry_run:
            mark_topic_used(settings.state_dir, meta["script"]["topic_id"])
        print(json.dumps(result, indent=2, ensure_ascii=False))
        _print_copy_paste_caption(meta)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

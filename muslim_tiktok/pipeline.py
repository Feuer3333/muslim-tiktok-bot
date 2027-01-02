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


def _ig_uploaded_file(state_dir: Path) -> Path:
    return state_dir / "ig_uploaded.json"


def _load_ig_uploaded(state_dir: Path) -> set[str]:
    path = _ig_uploaded_file(state_dir)
    if not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return set(str(x) for x in data) if isinstance(data, list) else set()
    except ValueError:
        return set()


def _mark_ig_uploaded(state_dir: Path, slug: str) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    uploaded = _load_ig_uploaded(state_dir)
    uploaded.add(slug)
    _ig_uploaded_file(state_dir).write_text(json.dumps(sorted(uploaded), indent=2), encoding="utf-8")


def _discover_output_bundles(output_dir: Path) -> list[dict[str, Any]]:
    """Scan output/*/ for rendered MP4 videos and their matching metadata.json."""
    if not output_dir.is_dir():
        return []
    bundles: list[dict[str, Any]] = []
    for folder in sorted(output_dir.iterdir()):
        if not folder.is_dir():
            continue
        mp4s = sorted(folder.glob("*.mp4"))
        if not mp4s:
            continue
        mp4 = mp4s[0]
        meta_path = folder / "metadata.json"
        meta: dict[str, Any] = {}
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except ValueError:
                meta = {}
        topic_id = str(meta.get("script", {}).get("topic_id") or mp4.stem)
        duration = meta.get("duration_sec", 0.0)
        caption = (
            _format_viral_caption(meta)
            if meta.get("script")
            else "Take a breath and remember Allah today. Type 'Ameen' if this reached you at the right time.\n\n#islam #quran #islamicreminders #muslimreels #tawakkul"
        )
        bundles.append(
            {
                "slug": folder.name,
                "topic_id": topic_id,
                "duration_sec": duration,
                "video_path": mp4,
                "caption": caption,
                "verse_ref": str(meta.get("script", {}).get("verse_ref") or ""),
            }
        )
    return bundles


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
    sub.add_parser("ig-list", help="List all rendered local MP4 videos in output/ and show Instagram upload status.")

    ig_sync = sub.add_parser(
        "ig-sync",
        help="Publish already-rendered videos from output/ to Instagram Reels with exact captions & duplicate protection.",
    )
    ig_sync.add_argument(
        "--only",
        default=None,
        help="Comma-separated numbers from ig-list to upload (e.g. --only 1,3,5).",
    )
    ig_sync.add_argument(
        "--latest-per-topic",
        action="store_true",
        help="Upload only the newest rendered version of each unique topic (skips earlier retries).",
    )
    ig_sync.add_argument("--limit", type=int, default=0, help="Max number of Reels to publish in this run (0 = no limit).")
    ig_sync.add_argument("--delay", type=int, default=15, help="Seconds to wait between Reels (default: 15).")
    ig_sync.add_argument("--dry-run", action="store_true", help="Preview which videos would be posted without publishing.")

    gen = sub.add_parser("generate", help="Generate a 9:16 video locally without uploading.")
    gen.add_argument("--topic", default=None, help="Explicit topic ID (default: auto-rotate next unused topic).")
    gen.add_argument("--no-ai", action="store_true", help="Use curated verified script directly without OpenAI/Gemini.")
    gen.add_argument("--verify-quran", action="store_true", help="Cross-check verse text live via Quran.com API.")
    gen.add_argument("--audio-file", type=Path, default=None, help="Optional custom voiceover/nasheed audio file.")
    gen.add_argument("--quran-first", action="store_true", help="Start at 0:00 with real Qari recitation + English hook on screen.")
    gen.add_argument("--pure-qari", action="store_true", help="100% real Qari recitation + rain (ZERO AI TTS voice!) with bold English editorial slides.")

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
    daily.add_argument("--pure-qari", action="store_true", help="100% real Qari recitation + rain (ZERO AI TTS voice!) with bold English editorial slides.")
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
    if getattr(args, "pure_qari", False):
        settings.pure_qari_mode = True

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

    if args.command == "ig-list":
        bundles = _discover_output_bundles(settings.output_dir)
        uploaded = _load_ig_uploaded(settings.state_dir)
        if not bundles:
            print(f"No rendered videos found in {settings.output_dir.resolve()}.")
            return 0
        for idx, b in enumerate(bundles, start=1):
            status = "UPLOADED" if b["slug"] in uploaded else "NEW     "
            print(
                f"{idx:02d}. [{status}] | {b['slug']:<42} | {b['duration_sec']:>5.1f}s | {b['verse_ref']}"
            )
        return 0

    if args.command == "ig-sync":
        import time

        bundles = _discover_output_bundles(settings.output_dir)
        uploaded = _load_ig_uploaded(settings.state_dir)
        if not bundles:
            print(f"No rendered videos found in {settings.output_dir.resolve()}.")
            return 0

        if args.only:
            chosen_indices = {int(x.strip()) for x in args.only.split(",") if x.strip().isdigit()}
            selected = [b for idx, b in enumerate(bundles, start=1) if idx in chosen_indices]
        else:
            if args.latest_per_topic:
                latest_by_topic: dict[str, dict[str, Any]] = {}
                for b in bundles:
                    latest_by_topic[b["topic_id"]] = b
                selected = list(latest_by_topic.values())
            else:
                selected = bundles
            selected = [b for b in selected if b["slug"] not in uploaded]

        if args.limit and args.limit > 0:
            selected = selected[: args.limit]

        if not selected:
            print("Nothing new to upload to Instagram Reels (all selected videos are already uploaded).")
            return 0

        results: list[dict[str, Any]] = []
        for pos, b in enumerate(selected, start=1):
            print(f"\n[IG Sync {pos}/{len(selected)}] Publishing {b['slug']} ({b['duration_sec']:.1f}s)...", flush=True)
            res = publish_instagram_bundle(
                settings=settings,
                video_path=b["video_path"],
                caption=b["caption"],
                dry_run=args.dry_run,
            )
            results.append({"slug": b["slug"], "topic_id": b["topic_id"], "result": res})
            if not args.dry_run:
                _mark_ig_uploaded(settings.state_dir, b["slug"])
            if pos < len(selected) and not args.dry_run and args.delay > 0:
                print(f"[IG Sync] Waiting {args.delay}s before next Reel...", flush=True)
                time.sleep(args.delay)

        print(json.dumps(results, indent=2, ensure_ascii=False))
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
                _mark_ig_uploaded(settings.state_dir, video_path.parent.name)

        if not args.dry_run:
            mark_topic_used(settings.state_dir, meta["script"]["topic_id"])
        print(json.dumps(result, indent=2, ensure_ascii=False))
        _print_copy_paste_caption(meta)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

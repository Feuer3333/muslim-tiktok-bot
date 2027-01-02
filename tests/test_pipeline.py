"""Unit and end-to-end tests for Muslim TikTok Automation pipeline."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import av

from muslim_tiktok.config import Settings
from muslim_tiktok.content_library import CURATED_TOPICS
from muslim_tiktok.pipeline import generate_video_bundle, upload_video_bundle
from muslim_tiktok.script_generator import generate_script, mark_topic_used, pick_next_topic
from muslim_tiktok.tiktok_api import (
    DIRECT_INIT_URL,
    INBOX_INIT_URL,
    TikTokAPIError,
    TikTokClient,
    compute_upload_chunks,
)


class TestMuslimTikTokPipeline(unittest.TestCase):
    def test_all_curated_topics_have_verified_refs_and_arabic_segments(self) -> None:
        import re

        self.assertGreaterEqual(len(CURATED_TOPICS), 8)
        forbidden_english_tts_terms = (
            "wudu",
            "dhikr",
            "rizq",
            "barakah",
            "fajr",
            "dua",
            "duas",
            "khayr",
            "sabr",
            "tawakkul",
            "istighfar",
        )
        for topic in CURATED_TOPICS:
            self.assertTrue(topic.hook.strip())
            self.assertTrue(topic.verse_arabic.strip())
            self.assertTrue(topic.verse_text.strip())
            self.assertTrue(topic.quran_ayahs)
            self.assertTrue(topic.dhikr_arabic.strip())
            self.assertTrue(topic.dhikr_translation.strip())
            self.assertIn("Surah", topic.verse_ref)
            self.assertIn(":", topic.quran_verse_key)
            self.assertGreaterEqual(len(topic.body_segments), 3)
            self.assertGreaterEqual(len(topic.hashtags), 4)
            spoken_en = " ".join([topic.hook, *topic.body_segments, topic.dhikr_intro_en, topic.cta]).lower()
            for term in forbidden_english_tts_terms:
                self.assertIsNone(
                    re.search(rf"\b{term}\b", spoken_en),
                    f"Topic '{topic.id}' contains Romanized Arabic term '{term}' in spoken English!",
                )

    def test_script_beats_route_arabic_and_quran_separately_from_english(self) -> None:
        with TemporaryDirectory() as tmp:
            settings = Settings(state_dir=Path(tmp))
            script = generate_script(settings, topic_id="anxiety_ease_94_5", use_ai=False)
            langs = [b.lang for b in script.beats]
            self.assertIn("en", langs)
            self.assertIn("quran", langs)
            self.assertIn("ar", langs)
            # Ensure Arabic beats carry genuine Arabic script, never English-only
            for beat in script.beats:
                if beat.lang in ("quran", "ar"):
                    self.assertTrue(any("\u0600" <= ch <= "\u06ff" for ch in beat.display_ar))

    def test_topic_rotation_cycles_without_duplicates(self) -> None:
        with TemporaryDirectory() as tmp:
            state_dir = Path(tmp)
            seen = []
            for _ in range(len(CURATED_TOPICS)):
                t = pick_next_topic(state_dir)
                seen.append(t.id)
                mark_topic_used(state_dir, t.id)
            self.assertEqual(len(seen), len(set(seen)))
            # Wraps back to first topic after full cycle
            self.assertEqual(pick_next_topic(state_dir).id, CURATED_TOPICS[0].id)

    def test_chunk_plan_single_and_multi_chunk(self) -> None:
        small = compute_upload_chunks(5 * 1024 * 1024)
        self.assertEqual(small.total_chunk_count, 1)
        self.assertEqual(small.chunk_size, 5 * 1024 * 1024)
        self.assertEqual(small.ranges, [(0, 5 * 1024 * 1024 - 1)])

        large_size = 18 * 1024 * 1024  # 18 MB -> 3 chunks of 5MB, final chunk 8MB
        large = compute_upload_chunks(large_size)
        self.assertEqual(large.total_chunk_count, 3)
        self.assertEqual(large.ranges[0], (0, 5 * 1024 * 1024 - 1))
        self.assertEqual(large.ranges[-1][1], large_size - 1)

    def test_direct_post_sets_is_aigc_and_validates_privacy(self) -> None:
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_mp4 = tmp_path / "sample.mp4"
            fake_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 1024)

            settings = Settings(
                tiktok_client_key="test_key",
                tiktok_client_secret="test_secret",
                tiktok_post_mode="direct",
                tiktok_privacy_level="PUBLIC_TO_EVERYONE",
                tiktok_is_aigc=True,
                tiktok_token_file=tmp_path / "tokens.json",
            )
            client = TikTokClient(settings)

            # Dry run checks payload structure and is_aigc=True
            dry = client.post_video_direct(fake_mp4, title="Peace #Islam", dry_run=True)
            self.assertEqual(dry["endpoint"], DIRECT_INIT_URL)
            self.assertTrue(dry["payload"]["post_info"]["is_aigc"])
            self.assertEqual(dry["payload"]["post_info"]["privacy_level"], "PUBLIC_TO_EVERYONE")

            # Live mocked call rejects disallowed privacy level before init
            with patch.object(client, "get_valid_access_token", return_value="fake_tok"), patch.object(
                client,
                "query_creator_info",
                return_value={"privacy_level_options": ["SELF_ONLY"]},
            ):
                with self.assertRaises(TikTokAPIError) as ctx:
                    client.post_video_direct(fake_mp4, title="Peace", privacy_level="PUBLIC_TO_EVERYONE")
                self.assertEqual(ctx.exception.code, "privacy_level_option_mismatch")

    def test_end_to_end_video_render_and_dry_run_upload(self) -> None:
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Use compact resolution & low fps in unit test for fast CI verification
            settings = Settings(
                output_dir=tmp_path / "output",
                state_dir=tmp_path / "state",
                video_width=360,
                video_height=640,
                video_fps=8,
                tiktok_post_mode="draft",
            )
            meta = generate_video_bundle(settings, topic_id="anxiety_ease_94_5", use_ai=False)
            mp4 = Path(meta["video_path"])
            self.assertTrue(mp4.is_file())
            self.assertGreater(mp4.stat().st_size, 20_000)

            # Verify valid MP4 with both H.264 video & AAC audio streams using PyAV
            with av.open(str(mp4)) as container:
                self.assertEqual(len(container.streams.video), 1)
                self.assertEqual(len(container.streams.audio), 1)
                v = container.streams.video[0]
                self.assertEqual((v.width, v.height), (360, 640))

            dry = upload_video_bundle(
                settings,
                video_path=mp4,
                title=meta["script"]["tiktok_title"],
                mode="draft",
                dry_run=True,
            )
            self.assertTrue(dry["dry_run"])
            self.assertEqual(dry["endpoint"], INBOX_INIT_URL)
            self.assertEqual(dry["payload"]["source_info"]["video_size"], mp4.stat().st_size)

    def test_oauth_url_generation_web_and_desktop_modes(self) -> None:
        from muslim_tiktok.oauth_server import extract_code_from_input

        # Web HTTPS redirect -> no PKCE parameters
        web_settings = Settings(
            tiktok_client_key="my_client_key",
            tiktok_redirect_uri="https://feuer3333.github.io/muslim-tiktok-bot/callback.html",
        )
        web_auth = TikTokClient(web_settings).build_authorization_url()
        self.assertIn("client_key=my_client_key", web_auth["url"])
        self.assertNotIn("code_challenge", web_auth["url"])
        self.assertEqual(web_auth["code_verifier"], "")

        # Desktop loopback redirect -> hex SHA256 PKCE
        desk_settings = Settings(
            tiktok_client_key="my_client_key",
            tiktok_redirect_uri="http://127.0.0.1:8765/callback/",
        )
        desk_auth = TikTokClient(desk_settings).build_authorization_url()
        self.assertIn("code_challenge_method=S256", desk_auth["url"])
        self.assertTrue(desk_auth["code_verifier"])

        # Code extraction works for both raw codes and full callback URLs
        self.assertEqual(
            extract_code_from_input("https://feuer3333.github.io/muslim-tiktok-bot/callback.html?code=abc123&state=xyz"),
            "abc123",
        )
        self.assertEqual(extract_code_from_input("abc123"), "abc123")

    def test_tts_text_sanitization_removes_problematic_punctuation(self) -> None:
        from muslim_tiktok.voiceover import _sanitize_tts_text

        cleaned = _sanitize_tts_text("Don’t scroll... Allah sees you — always.")
        self.assertNotIn("...", cleaned)
        self.assertNotIn("—", cleaned)
        self.assertIn("Don't scroll,", cleaned)

    def test_verifier_blocks_altered_quran_and_ai_hallucinations(self) -> None:
        from muslim_tiktok.verifier import VerificationError, check_ai_prose_safety, verify_quran_arabic_match

        # 1. Fake/hallucinated Arabic word must be rejected against official Quran.com 94:5
        with TemporaryDirectory() as tmp:
            cache_file = Path(tmp) / "cache.json"
            cache_file.write_text(
                json.dumps(
                    {
                        "94:5": {
                            "verse_key": "94:5",
                            "text_imlaei": "فَإِنَّ مَعَ الْعُسْرِ يُسْرًا",
                            "text_imlaei_simple": "فان مع العسر يسرا",
                            "text_uthmani": "فَإِنَّ مَعَ ٱلْعُسْرِ يُسْرًا",
                            "translation_saheeh": "For indeed, with hardship will be ease.",
                        }
                    }
                ),
                encoding="utf-8",
            )
            # Authentic verse passes
            keys, _, _ = verify_quran_arabic_match("فَإِنَّ مَعَ الْعُسْرِ يُسْرًا", [(94, 5)], cache_file=cache_file)
            self.assertEqual(keys, ["94:5"])

            # Hallucinated/corrupted Arabic word MUST raise VerificationError
            with self.assertRaises(VerificationError):
                verify_quran_arabic_match("فَإِنَّ مَعَ الْعُسْرِ كَلِمَةٌ خَاطِئَةٌ", [(94, 5)], cache_file=cache_file)

        # 2. Unverified Hadith attribution or Fiqh ruling inside AI prose MUST be blocked
        with self.assertRaises(VerificationError):
            check_ai_prose_safety(
                segments=["Remember the Prophet said something unverified here."],
                hook="Pause for a second.",
                cta="Share this.",
                generated_with_ai=True,
            )
        with self.assertRaises(VerificationError):
            check_ai_prose_safety(
                segments=["Doing this action is haram according to a fatwa."],
                hook="Pause for a second.",
                cta="Share this.",
                generated_with_ai=True,
            )

    def test_kinetic_phrase_chunking_and_scene_variants(self) -> None:
        from muslim_tiktok.broll import apply_ken_burns, create_scene_backdrop
        from muslim_tiktok.video_renderer import THEMES, chunk_kinetic_phrases

        chunks = chunk_kinetic_phrases("Don't scroll. If your chest feels heavy right now, pause and listen.".split(), max_words=4)
        self.assertGreaterEqual(len(chunks), 3)
        self.assertEqual(" ".join(chunks[0]), "Don't scroll.")
        for variant in range(6):
            over = create_scene_backdrop(180, 320, THEMES["gold"], "gold", variant)
            kb = apply_ken_burns(over, 180, 320, progress=0.5, variant=variant)
            self.assertEqual(kb.size, (180, 320))

    def test_instagram_reels_dry_run_and_publish_flow(self) -> None:
        from muslim_tiktok.instagram_api import InstagramClient

        with TemporaryDirectory() as tmp:
            fake_mp4 = Path(tmp) / "reel.mp4"
            fake_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 2048)

            settings = Settings(
                instagram_access_token="IGAA_test_token",
                instagram_user_id="17841400000001",
                instagram_auth_mode="instagram",
            )
            client = InstagramClient(settings)

            # 1. Dry-run builds exact Meta graph.instagram.com REELS container payload
            dry = client.publish_reel(video_path=fake_mp4, caption="Peace #islam", dry_run=True)
            self.assertTrue(dry["dry_run"])
            self.assertEqual(dry["platform"], "instagram")
            self.assertIn("graph.instagram.com", dry["container_endpoint"])
            self.assertEqual(dry["payload"]["media_type"], "REELS")

            # 2. Mocked live publish: stage -> create container -> poll FINISHED -> publish
            with patch(
                "muslim_tiktok.instagram_api.stage_video_to_temp_https_url",
                return_value="https://tmpfiles.org/dl/123/reel.mp4",
            ), patch(
                "muslim_tiktok.instagram_api._http_json",
                side_effect=[
                    {"id": "container_999"},
                    {"status_code": "FINISHED"},
                    {"id": "media_777"},
                ],
            ):
                live = client.publish_reel(video_path=fake_mp4, caption="Peace #islam", dry_run=False)
                self.assertEqual(live["status"], "PUBLISHED")
                self.assertEqual(live["container_id"], "container_999")
                self.assertEqual(live["media_id"], "media_777")

    def test_pure_qari_mode_uses_zero_tts_and_renders_valid_mp4(self) -> None:
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            settings = Settings(
                output_dir=tmp_path / "output",
                state_dir=tmp_path / "state",
                video_width=360,
                video_height=640,
                video_fps=8,
                pure_qari_mode=True,
                broll_mode="cinematic",
            )
            meta = generate_video_bundle(settings, topic_id="feeling_behind_93_3", use_ai=False)
            self.assertTrue(meta["audio_provider"].startswith("pure_qari:"))
            self.assertGreater(meta["duration_sec"], 10.0)
            mp4 = Path(meta["video_path"])
            self.assertTrue(mp4.is_file())
            self.assertGreater(mp4.stat().st_size, 20_000)


if __name__ == "__main__":
    unittest.main()

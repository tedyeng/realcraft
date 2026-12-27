"""Offline unit tests for shared publish helpers and Instagram Reels publishing (Phase 1)."""

import io
import json
import stat
import struct
import subprocess
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import argparse
from contextlib import redirect_stderr, redirect_stdout

from PIL import Image

from reelcraft.instagram.auth import (
    get_valid_ig_session,
    infer_auth_mode_from_token,
    load_ig_token,
    refresh_ig_token,
    save_ig_token,
    verify_ig_account,
)
from reelcraft.instagram.cli import (
    MANDATORY_IG_PUBLIC_WARNING,
    cmd_ig_auth,
    cmd_ig_upload,
    publish_rendered_editions_ig,
)
from reelcraft.instagram.draft import (
    build_ig_publish_draft,
    clean_caption_for_ig,
    generate_ig_ai_copy,
    parse_ig_reels_section,
)
from reelcraft.instagram.history import (
    find_duplicate_ig_upload,
    load_ig_publish_history,
    record_ig_upload_step,
)
from reelcraft.instagram.metadata import (
    MAX_CAPTION_LEN,
    build_ig_transcode_command,
    compute_cover_strip_timestamps,
    count_hashtags,
    generate_cover_strip,
    needs_ig_upload_optimization,
    optimized_upload_cache_path,
    parse_thumb_offset_ms,
    resolve_ig_video_path,
    select_ig_transcode_profile,
    validate_ig_upload_request,
)
from reelcraft.instagram.uploader import (
    CONTAINER_TTL_SEC,
    load_session_checkpoint,
    save_session_checkpoint,
    session_checkpoint_path,
    upload_and_publish_reel,
    wait_for_container_processing,
)
from reelcraft.models import EditionSpec, FADE_IN_SEC, FADE_OUT_SEC, ThemeProject
from reelcraft.publish_common import (
    NoRedirectHandler,
    build_no_redirect_opener,
    compute_file_fingerprint,
    probe_mp4_faststart,
    probe_video_details,
    redact_secret,
)


class _FakeHTTPResponse:
    def __init__(self, body: str, status: int = 200):
        self._body = body.encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class _FakeOpener:
    def __init__(self, handler):
        self._handler = handler
        self.calls = 0

    def open(self, req, timeout=20):
        self.calls += 1
        if callable(self._handler):
            return self._handler(req, timeout=timeout)
        if isinstance(self._handler, BaseException):
            raise self._handler
        return self._handler


def _http_error(url: str, code: int, body: str) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(url, code, f"HTTP {code}", hdrs=None, fp=io.BytesIO(body.encode("utf-8")))


def _mp4_box(box_type: bytes, payload: bytes, *, largesize: bool = False) -> bytes:
    if largesize:
        return struct.pack(">I4sQ", 1, box_type, 16 + len(payload)) + payload
    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


def _make_reel_project(output_dir: Path, stem: str = "demo_reel") -> ThemeProject:
    return ThemeProject(
        theme_id="demo_reel",
        source_dir=output_dir,
        title_main="Demo Reel",
        title_sub="DEMO REEL",
        outro_text="FIN",
        output_dir=output_dir,
        music_dir=None,
        format_mode="reel",
        editions={"short": EditionSpec(name="直式版", output_stem=stem, clips=[])},
    )


class TestPublishCommon(unittest.TestCase):
    def test_redact_secret_plain_and_urlencoded(self):
        secret = "EAAabc+123/xyz="
        text = f"error token={secret} encoded=EAAabc%2B123%2Fxyz%3D ok"
        redacted = redact_secret(text, secret, None, "")
        self.assertNotIn(secret, redacted)
        self.assertNotIn("EAAabc%2B123%2Fxyz%3D", redacted)
        self.assertEqual(redacted.count("***REDACTED***"), 2)

    def test_probe_mp4_faststart_cases(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fast = root / "fast.mp4"
            fast.write_bytes(_mp4_box(b"ftyp", b"isom") + _mp4_box(b"moov", b"0123") + _mp4_box(b"mdat", b"5678"))
            self.assertTrue(probe_mp4_faststart(fast))

            slow = root / "slow.mp4"
            slow.write_bytes(_mp4_box(b"ftyp", b"isom") + _mp4_box(b"mdat", b"5678") + _mp4_box(b"moov", b"0123"))
            self.assertFalse(probe_mp4_faststart(slow))

            large = root / "large.mp4"
            large.write_bytes(
                _mp4_box(b"ftyp", b"isom", largesize=True)
                + _mp4_box(b"moov", b"0123", largesize=True)
                + _mp4_box(b"mdat", b"5678")
            )
            self.assertTrue(probe_mp4_faststart(large))

            not_mp4 = root / "plain.txt"
            not_mp4.write_bytes(b"hello world")
            self.assertIsNone(probe_mp4_faststart(not_mp4))
            self.assertIsNone(probe_mp4_faststart(root / "missing.mp4"))

    def test_probe_video_details_extended_and_bitrate_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            mp4 = Path(td) / "clip.mp4"
            mp4.write_bytes(_mp4_box(b"ftyp", b"isom") + _mp4_box(b"moov", b"abcd") + _mp4_box(b"mdat", b"efgh"))

            ffprobe_payload = {
                "streams": [
                    {
                        "codec_type": "video",
                        "codec_name": "HEVC",
                        "width": 3840,
                        "height": 2160,
                        "pix_fmt": "yuv420p",
                        "r_frame_rate": "60/1",
                        "duration": "23.5",
                        "side_data_list": [{"rotation": -90}],
                    },
                    {"codec_type": "audio", "codec_name": "aac"},
                ],
                "format": {"duration": "23.5", "size": "53053606", "bit_rate": "18307499"},
            }
            fake_proc = subprocess.CompletedProcess(args=["ffprobe"], returncode=0, stdout=json.dumps(ffprobe_payload))
            with patch("reelcraft.publish_common.subprocess.run", return_value=fake_proc):
                details = probe_video_details(mp4)

            self.assertEqual(details["width"], 2160)
            self.assertEqual(details["height"], 3840)
            self.assertAlmostEqual(details["duration"], 23.5)
            self.assertTrue(details["has_audio"])
            self.assertEqual(details["video_codec"], "hevc")
            self.assertEqual(details["audio_codec"], "aac")
            self.assertEqual(details["pix_fmt"], "yuv420p")
            self.assertEqual(details["bit_rate"], 18307499)
            self.assertEqual(details["file_size"], 53053606)
            self.assertAlmostEqual(details["fps"], 60.0)
            self.assertTrue(details["has_faststart"])


class TestInstagramAuth(unittest.TestCase):
    def test_infer_auth_mode(self):
        self.assertEqual(infer_auth_mode_from_token("EAA123"), "facebook_login")
        self.assertEqual(infer_auth_mode_from_token("IGAA123"), "instagram_login")

    def test_save_and_load_suat_token_permissions_and_null_expiry(self):
        with tempfile.TemporaryDirectory() as td:
            token_path = Path(td) / "instagram" / "token.json"
            saved = save_ig_token(
                token_path,
                {
                    "access_token": "EAA_SECRET_TOKEN",
                    "auth_mode": "facebook_login",
                    "graph_base_url": "https://graph.facebook.com",
                    "user_id": "17841401892490183",
                    "username": "tedyeng",
                    "obtained_at": "2026-12-27T01:53:40+00:00",
                    "expires_at": None,
                },
            )
            self.assertEqual(saved["token_type"], "suat")
            self.assertIsNone(saved["expires_at"])
            self.assertEqual(stat.S_IMODE(token_path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(token_path.parent.stat().st_mode), 0o700)

            loaded = load_ig_token(token_path)
            self.assertEqual(loaded["user_id"], "17841401892490183")
            self.assertEqual(loaded["graph_base_url"], "https://graph.facebook.com")

    def test_verify_ig_account_uses_mode_specific_endpoint(self):
        seen_urls = []

        def fake_urlopen(req, timeout=20):
            seen_urls.append((req.full_url, req.get_header("Authorization")))
            if "/me?" in req.full_url:
                return _FakeHTTPResponse(json.dumps({"user_id": "999", "username": "ig_user"}))
            return _FakeHTTPResponse(json.dumps({"id": "17841401892490183", "username": "tedyeng", "media_count": 42}))

        fake_opener = _FakeOpener(fake_urlopen)
        with patch("reelcraft.instagram.auth.build_no_redirect_opener", return_value=fake_opener):
            fb = verify_ig_account("EAA_TOK", auth_mode="facebook_login", user_id="17841401892490183")
            ig = verify_ig_account("IGAA_TOK", auth_mode="instagram_login")

        self.assertEqual(fb, {"user_id": "17841401892490183", "username": "tedyeng", "media_count": 42})
        self.assertEqual(ig, {"user_id": "999", "username": "ig_user"})
        self.assertIn("graph.facebook.com/v22.0/17841401892490183?", seen_urls[0][0])
        self.assertNotIn("/me?", seen_urls[0][0])
        self.assertEqual(seen_urls[0][1], "Bearer EAA_TOK")
        self.assertIn("graph.instagram.com/v22.0/me?", seen_urls[1][0])
        self.assertEqual(seen_urls[1][1], "Bearer IGAA_TOK")

        with self.assertRaises(ValueError):
            verify_ig_account("EAA_TOK", auth_mode="facebook_login", user_id=None)

    def test_get_valid_ig_session_refresh_rules(self):
        now = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "token.json"

            # 1) facebook_login / expires_at=None never calls refresh
            save_ig_token(p, {
                "access_token": "EAA_SUAT",
                "auth_mode": "facebook_login",
                "user_id": "178414",
                "expires_at": None,
            })
            with patch("reelcraft.instagram.auth.build_no_redirect_opener") as mock_http:
                sess = get_valid_ig_session(p, force_refresh=True, now_utc=now)
            self.assertEqual(sess["access_token"], "EAA_SUAT")
            mock_http.assert_not_called()

            # 2) instagram_login with >= 7d remaining skips refresh
            save_ig_token(p, {
                "access_token": "IGAA_OLD",
                "auth_mode": "instagram_login",
                "user_id": "999",
                "obtained_at": (now - timedelta(days=10)).isoformat(),
                "expires_at": (now + timedelta(days=30)).isoformat(),
            })
            with patch("reelcraft.instagram.auth.build_no_redirect_opener") as mock_http:
                sess = get_valid_ig_session(p, now_utc=now)
            self.assertEqual(sess["access_token"], "IGAA_OLD")
            mock_http.assert_not_called()

            # 3) instagram_login < 7d left but obtained < 24h ago skips refresh
            save_ig_token(p, {
                "access_token": "IGAA_YOUNG",
                "auth_mode": "instagram_login",
                "user_id": "999",
                "obtained_at": (now - timedelta(hours=6)).isoformat(),
                "expires_at": (now + timedelta(days=3)).isoformat(),
            })
            with patch("reelcraft.instagram.auth.build_no_redirect_opener") as mock_http:
                sess = get_valid_ig_session(p, now_utc=now)
            self.assertEqual(sess["access_token"], "IGAA_YOUNG")
            mock_http.assert_not_called()

            # 4) instagram_login < 7d left and obtained >= 24h ago auto-refreshes & saves
            save_ig_token(p, {
                "access_token": "IGAA_DUE",
                "auth_mode": "instagram_login",
                "user_id": "999",
                "obtained_at": (now - timedelta(days=55)).isoformat(),
                "expires_at": (now + timedelta(days=5)).isoformat(),
            })
            opener_due = _FakeOpener(_FakeHTTPResponse(json.dumps({"access_token": "IGAA_NEW", "expires_in": 5184000})))
            with patch("reelcraft.instagram.auth.build_no_redirect_opener", return_value=opener_due):
                sess = get_valid_ig_session(p, now_utc=now)
            self.assertEqual(sess["access_token"], "IGAA_NEW")
            self.assertEqual(load_ig_token(p)["access_token"], "IGAA_NEW")
            self.assertEqual(opener_due.calls, 1)

            # 5) instagram_login already expired raises
            save_ig_token(p, {
                "access_token": "IGAA_EXP",
                "auth_mode": "instagram_login",
                "user_id": "999",
                "obtained_at": (now - timedelta(days=61)).isoformat(),
                "expires_at": (now - timedelta(hours=1)).isoformat(),
            })
            with self.assertRaises(RuntimeError):
                get_valid_ig_session(p, now_utc=now)

    def test_refresh_error_redacts_query_token(self):
        secret = "IGAA_SUPER_SECRET_TOKEN_XYZ"
        now = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)
        token_data = {
            "access_token": secret,
            "auth_mode": "instagram_login",
            "user_id": "999",
            "obtained_at": (now - timedelta(days=10)).isoformat(),
            "expires_at": (now + timedelta(days=2)).isoformat(),
        }
        err_url = f"https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token={secret}"
        with patch(
            "reelcraft.instagram.auth.build_no_redirect_opener",
            return_value=_FakeOpener(_http_error(err_url, 400, f"bad token {secret}")),
        ):
            with self.assertRaises(RuntimeError) as ctx:
                refresh_ig_token(token_data, now_utc=now)
        self.assertNotIn(secret, str(ctx.exception))
        self.assertIn("***REDACTED***", str(ctx.exception))

    def test_cmd_ig_auth_instagram_login_sets_expiry_and_allows_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            tok_path = Path(td) / "token.json"
            ns = argparse.Namespace(
                token_path=tok_path,
                verify_only=False,
                refresh=False,
                token="IGAA_IMPORTED_TOKEN",
                auth_mode=None,
                graph_base_url=None,
                user_id=None,
                expires_in_days=None,
            )
            with patch(
                "reelcraft.instagram.cli.verify_ig_account",
                return_value={"user_id": "999", "username": "ig_demo"},
            ), redirect_stdout(io.StringIO()):
                cmd_ig_auth(ns)

            saved = load_ig_token(tok_path)
            self.assertEqual(saved["auth_mode"], "instagram_login")
            self.assertIsNotNone(saved["expires_at"])
            obt_dt = datetime.fromisoformat(saved["obtained_at"])
            exp_dt = datetime.fromisoformat(saved["expires_at"])
            delta_days = (exp_dt - obt_dt).total_seconds() / 86400.0
            self.assertAlmostEqual(delta_days, 60.0, places=2)

            # After 25h, manual force_refresh must call refresh_ig_token()
            later = obt_dt + timedelta(hours=25)
            with patch(
                "reelcraft.instagram.auth.refresh_ig_token",
                return_value={**saved, "access_token": "IGAA_REFRESHED", "obtained_at": later.isoformat()},
            ) as mock_ref:
                sess = get_valid_ig_session(tok_path, force_refresh=True, now_utc=later)
            mock_ref.assert_called_once()
            self.assertEqual(sess["access_token"], "IGAA_REFRESHED")

            # Legacy instagram_login token with expires_at=None still refreshes on force_refresh=True
            save_ig_token(tok_path, {
                "access_token": "IGAA_LEGACY",
                "auth_mode": "instagram_login",
                "user_id": "999",
                "obtained_at": obt_dt.isoformat(),
                "expires_at": None,
            })
            with patch(
                "reelcraft.instagram.auth.refresh_ig_token",
                return_value={
                    **saved,
                    "access_token": "IGAA_LEGACY_NEW",
                    "obtained_at": later.isoformat(),
                    "expires_at": (later + timedelta(days=60)).isoformat(),
                },
            ) as mock_ref2:
                sess2 = get_valid_ig_session(tok_path, force_refresh=True, now_utc=later)
            mock_ref2.assert_called_once()
            self.assertEqual(sess2["access_token"], "IGAA_LEGACY_NEW")


class TestInstagramMetadata(unittest.TestCase):
    def test_resolve_ig_video_path_defaults_to_1080p_with_4k_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            proj = _make_reel_project(out, "trip_reel")
            p_4k = out / "trip_reel_4K.mp4"
            p_1080 = out / "trip_reel_1080p.mp4"
            p_4k.write_bytes(b"4k")

            # Missing _1080p -> falls back to _4K with warning
            path, warn = resolve_ig_video_path(proj, "short")
            self.assertEqual(path, p_4k)
            self.assertIsNotNone(warn)

            # Present _1080p -> defaults cleanly to _1080p without warning
            p_1080.write_bytes(b"1080")
            path, warn = resolve_ig_video_path(proj, "short")
            self.assertEqual(path, p_1080)
            self.assertIsNone(warn)

            # Explicit prefer_4k -> selects _4K
            path, warn = resolve_ig_video_path(proj, "short", prefer_4k=True)
            self.assertEqual(path, p_4k)
            self.assertIsNone(warn)

            # Explicit video_path overrides everything
            custom = out / "custom.mp4"
            path, warn = resolve_ig_video_path(proj, "short", video_path=custom)
            self.assertEqual(path, custom)
            self.assertIsNone(warn)

    def test_parse_thumb_offset_ms(self):
        self.assertEqual(parse_thumb_offset_ms(None, 23.0), 3000)
        self.assertEqual(parse_thumb_offset_ms(None, 2.0), 1500)
        self.assertEqual(parse_thumb_offset_ms("4.5s", 23.0), 4500)
        self.assertEqual(parse_thumb_offset_ms("4500ms", 23.0), 4500)
        self.assertEqual(parse_thumb_offset_ms("4500", 23.0), 4500)
        with self.assertRaises(ValueError):
            parse_thumb_offset_ms("-100", 23.0)
        with self.assertRaises(ValueError):
            parse_thumb_offset_ms("23.0s", 23.0)
        with self.assertRaises(ValueError):
            parse_thumb_offset_ms("not-a-number", 23.0)

    def test_validate_ig_upload_request_warnings_and_errors(self):
        with tempfile.TemporaryDirectory() as td:
            v4k = Path(td) / "demo_4K.mp4"
            v4k.write_bytes(b"x")
            probe_4k = {
                "width": 2160,
                "height": 3840,
                "duration": 23.2,
                "has_audio": True,
                "video_codec": "hevc",
                "audio_codec": "aac",
                "pix_fmt": "yuv420p",
                "bit_rate": 45_500_000,
                "file_size": 350 * 1024 * 1024,
                "fps": 60.0,
                "has_faststart": False,
            }
            many_tags = " ".join(f"#t{i}" for i in range(32))
            with patch("reelcraft.instagram.metadata.probe_video_details", return_value=probe_4k):
                res = validate_ig_upload_request({"video_path": v4k, "caption": many_tags})
            self.assertTrue(res["ok"])
            self.assertEqual(res["thumb_offset_ms"], 3000)
            self.assertEqual(count_hashtags(many_tags), 32)
            joined_w = "\n".join(res["warnings"])
            self.assertIn("2160px", joined_w)
            self.assertIn("45.5 Mbps", joined_w)
            self.assertIn("350.0 MB", joined_w)
            self.assertIn("moov", joined_w)
            self.assertIn("32 個", joined_w)

            # Blocking errors: _PREVIEW, landscape, duration < 3s, caption > 2200
            prev = Path(td) / "demo_PREVIEW.mp4"
            prev.write_bytes(b"x")
            bad_probe = {
                "width": 3840,
                "height": 2160,
                "duration": 2.0,
                "has_audio": True,
                "video_codec": "h264",
                "audio_codec": "aac",
                "pix_fmt": "yuv420p",
                "bit_rate": 10_000_000,
                "file_size": 1024,
                "fps": 30.0,
                "has_faststart": True,
            }
            with patch("reelcraft.instagram.metadata.probe_video_details", return_value=bad_probe):
                bad_res = validate_ig_upload_request({"video_path": prev, "caption": "a" * (MAX_CAPTION_LEN + 1)})
            self.assertFalse(bad_res["ok"])
            self.assertEqual(len(bad_res["errors"]), 4)

    def test_cover_strip_timestamps_and_generation(self):
        ts_long = compute_cover_strip_timestamps(30.0, count=6)
        self.assertEqual(len(ts_long), 6)
        self.assertGreaterEqual(ts_long[0], FADE_IN_SEC)
        self.assertLessEqual(ts_long[-1], 30.0 - FADE_OUT_SEC)

        ts_short = compute_cover_strip_timestamps(3.2, count=6)
        self.assertLessEqual(len(ts_short), 3)
        self.assertTrue(all(0.0 <= t < 3.2 for t in ts_short))

        def fake_extract(video_path, ts, out_path):
            Image.new("RGB", (108, 192), (int(ts * 5) % 255, 100, 140)).save(out_path, format="JPEG")

        with tempfile.TemporaryDirectory() as td:
            out_jpg = Path(td) / "strip.jpg"
            src = Path(td) / "reel_1080p.mp4"
            src.write_bytes(b"mp4")
            with patch("reelcraft.instagram.metadata._extract_frame_jpg", side_effect=fake_extract):
                result_path = generate_cover_strip(src, 23.0, output_path=out_jpg, count=6, tile_width=120)
            self.assertEqual(result_path, out_jpg)
            self.assertTrue(out_jpg.is_file())
            with Image.open(out_jpg) as strip:
                self.assertGreater(strip.width, 6 * 120)
                self.assertGreater(strip.height, 200)


class TestInstagramHistory(unittest.TestCase):
    def test_record_duplicate_and_corrupt_backup(self):
        with tempfile.TemporaryDirectory() as td:
            hp = Path(td) / "instagram" / "publish_history.json"
            vp = Path(td) / "demo_1080p.mp4"
            vp.write_bytes(b"video")

            record_ig_upload_step(
                hp,
                theme_id="demo_reel",
                edition="short",
                file_fingerprint="5:abc",
                video_path=vp,
                media_id="M123",
                container_id="C456",
                caption="hello #travel",
                thumb_offset_ms=3000,
                permalink="https://www.instagram.com/reel/ABC/",
                username="tedyeng",
            )
            self.assertEqual(stat.S_IMODE(hp.stat().st_mode), 0o600)
            dup = find_duplicate_ig_upload(hp, theme_id="demo_reel", edition="short", file_fingerprint="5:abc")
            self.assertIsNotNone(dup)
            self.assertEqual(dup["media_id"], "M123")
            self.assertEqual(dup["permalink"], "https://www.instagram.com/reel/ABC/")

            hp.write_text("{corrupt json", encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                recovered = load_ig_publish_history(hp)
            self.assertEqual(recovered["records"], {})
            self.assertTrue(hp.with_name("publish_history.json.bak").is_file())


class TestInstagramUploader(unittest.TestCase):
    def _session(self) -> dict:
        return {
            "access_token": "EAA_LIVE_SECRET",
            "auth_mode": "facebook_login",
            "graph_base_url": "https://graph.facebook.com",
            "user_id": "17841401892490183",
            "username": "tedyeng",
        }

    def test_checkpoint_ttl_and_metadata_invalidation(self):
        with tempfile.TemporaryDirectory() as td:
            vp = Path(td) / "v.mp4"
            vp.write_bytes(b"abcdef")
            ckpt = session_checkpoint_path(vp, session_dir=Path(td))
            now = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)

            save_session_checkpoint(
                ckpt,
                container_id="C1",
                upload_uri="https://rupload.facebook.com/ig-api-upload/v27.0/C1",
                file_fingerprint="fp1",
                metadata_hash="mh1",
                video_path=vp,
                created_at=now,
            )
            # Valid within TTL
            self.assertIsNotNone(
                load_session_checkpoint(ckpt, file_fingerprint="fp1", metadata_hash="mh1", now_utc=now + timedelta(hours=1))
            )
            # Invalidated after 20h TTL
            self.assertIsNone(
                load_session_checkpoint(
                    ckpt,
                    file_fingerprint="fp1",
                    metadata_hash="mh1",
                    now_utc=now + timedelta(seconds=CONTAINER_TTL_SEC + 1),
                )
            )
            self.assertFalse(ckpt.exists())

            # Invalidated on metadata_hash mismatch
            save_session_checkpoint(
                ckpt,
                container_id="C2",
                upload_uri="https://rupload.facebook.com/ig-api-upload/v27.0/C2",
                file_fingerprint="fp1",
                metadata_hash="mh1",
                video_path=vp,
                created_at=now,
            )
            self.assertIsNone(
                load_session_checkpoint(ckpt, file_fingerprint="fp1", metadata_hash="mh2", now_utc=now)
            )
            self.assertFalse(ckpt.exists())

    def test_full_4_step_upload_with_resume_and_best_effort_permalink(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            vp = root / "reel_1080p.mp4"
            vp.write_bytes(b"0123456789" * 10)  # 100 bytes
            events = []
            published_order = []

            def fake_urlopen(req, timeout=30):
                url = req.full_url
                method = req.get_method()
                events.append((method, url, req.get_header("Content-length"), req.get_header("Offset")))
                if url.endswith("/media") and method == "POST":
                    body = json.loads(req.data.decode("utf-8"))
                    self.assertEqual(body["upload_type"], "resumable")
                    self.assertEqual(body["media_type"], "REELS")
                    return _FakeHTTPResponse(json.dumps({
                        "id": "C_NEW",
                        "uri": "https://rupload.facebook.com/ig-api-upload/v27.0/C_NEW",
                    }))
                if "rupload.facebook.com" in url and method == "GET":
                    return _FakeHTTPResponse(json.dumps({"offset": 40}))
                if "rupload.facebook.com" in url and method == "POST":
                    # Consume streaming iterable to ensure bytes match remaining 60 bytes
                    payload = b"".join(req.data)
                    self.assertEqual(len(payload), 60)
                    return _FakeHTTPResponse(json.dumps({"success": True}))
                if "fields=status_code,status" in url:
                    count = sum(1 for m, u, _, _ in events if "fields=status_code,status" in u)
                    sc = "IN_PROGRESS" if count == 1 else "FINISHED"
                    return _FakeHTTPResponse(json.dumps({"id": "C_NEW", "status_code": sc}))
                if url.endswith("/media_publish") and method == "POST":
                    return _FakeHTTPResponse(json.dumps({"id": "M_FINAL"}))
                if "fields=id,permalink" in url:
                    published_order.append("permalink_called")
                    raise _http_error(url, 500, "temporary error")
                raise AssertionError(f"Unexpected request: {method} {url}")

            # Pre-seed a valid checkpoint so resume path is exercised
            from reelcraft.publish_common import compute_file_fingerprint, compute_metadata_hash
            fp = compute_file_fingerprint(vp)
            mh = compute_metadata_hash({
                "media_type": "REELS",
                "upload_type": "resumable",
                "caption": "cap",
                "thumb_offset": 3000,
                "share_to_feed": True,
            })
            ckpt = session_checkpoint_path(vp, session_dir=root / "sess")
            save_session_checkpoint(
                ckpt,
                container_id="C_OLD",
                upload_uri="https://rupload.facebook.com/ig-api-upload/v27.0/C_OLD",
                file_fingerprint=fp,
                metadata_hash=mh,
                video_path=vp,
            )

            with patch("reelcraft.instagram.uploader.build_no_redirect_opener", return_value=_FakeOpener(fake_urlopen)), \
                 patch("reelcraft.instagram.uploader.time.sleep"):
                res = upload_and_publish_reel(
                    vp,
                    caption="cap",
                    thumb_offset_ms=3000,
                    session=self._session(),
                    session_dir=root / "sess",
                    chunk_size=16,
                    poll_interval=0.1,
                    on_published=lambda mid, cid: published_order.append(f"saved:{mid}:{cid}"),
                )

            self.assertEqual(res["media_id"], "M_FINAL")
            self.assertIsNone(res["permalink"])
            self.assertEqual(published_order, ["saved:M_FINAL:C_OLD", "permalink_called"])
            self.assertFalse(ckpt.exists())
            rupload_post = next(e for e in events if "rupload.facebook.com" in e[1] and e[0] == "POST")
            self.assertEqual(rupload_post[2], "60")
            self.assertEqual(rupload_post[3], "40")

    def test_wait_for_container_processing_error_and_timeout(self):
        with patch(
            "reelcraft.instagram.uploader.build_no_redirect_opener",
            return_value=_FakeOpener(_FakeHTTPResponse(json.dumps({"id": "C_ERR", "status_code": "ERROR", "status": "bad codec"}))),
        ):
            with self.assertRaises(RuntimeError) as ctx:
                wait_for_container_processing("C_ERR", self._session(), timeout_sec=10, poll_interval=0.1)
            self.assertIn("ERROR", str(ctx.exception))

        with patch(
            "reelcraft.instagram.uploader.build_no_redirect_opener",
            return_value=_FakeOpener(_FakeHTTPResponse(json.dumps({"id": "C_SLOW", "status_code": "IN_PROGRESS"}))),
        ), patch("reelcraft.instagram.uploader.time.sleep"):
            with self.assertRaises(TimeoutError) as ctx:
                wait_for_container_processing("C_SLOW", self._session(), timeout_sec=0.0, poll_interval=0.1)
            self.assertIn("C_SLOW", str(ctx.exception))

    def test_security_no_redirect_and_upload_uri_host_allowlist(self):
        opener = build_no_redirect_opener()
        self.assertTrue(any(isinstance(h, NoRedirectHandler) for h in opener.handlers))

        # 302 redirect surfaces as HTTPError -> RuntimeError rather than following off-origin
        redir_err = _http_error("https://graph.facebook.com/v22.0/178414", 302, "redirect")
        with patch("reelcraft.instagram.auth.build_no_redirect_opener", return_value=_FakeOpener(redir_err)):
            with self.assertRaises(RuntimeError) as ctx:
                verify_ig_account("EAA_SECRET", auth_mode="facebook_login", user_id="178414")
        self.assertIn("302", str(ctx.exception))

        # Untrusted upload_uri hosts rejected on checkpoint save and invalidated on load
        with tempfile.TemporaryDirectory() as td:
            vp = Path(td) / "v.mp4"
            vp.write_bytes(b"abcdef")
            ckpt = session_checkpoint_path(vp, session_dir=Path(td))
            for bad_uri in (
                "https://evil.com/ig-api-upload/v27.0/C1",
                "https://evilfacebook.com/ig-api-upload/v27.0/C1",
                "http://rupload.facebook.com/ig-api-upload/v27.0/C1",
            ):
                with self.assertRaises(ValueError):
                    save_session_checkpoint(
                        ckpt,
                        container_id="C1",
                        upload_uri=bad_uri,
                        file_fingerprint="fp1",
                        metadata_hash="mh1",
                        video_path=vp,
                    )

            # Tampered checkpoint file on disk with untrusted host is invalidated and deleted
            ckpt.write_text(json.dumps({
                "container_id": "C_BAD",
                "upload_uri": "https://evilfacebook.com/steal",
                "file_fingerprint": "fp1",
                "metadata_hash": "mh1",
                "video_path": str(vp.resolve()),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }), encoding="utf-8")
            self.assertIsNone(load_session_checkpoint(ckpt, file_fingerprint="fp1", metadata_hash="mh1"))
            self.assertFalse(ckpt.exists())


class TestInstagramDraft(unittest.TestCase):
    def test_parse_ig_reels_section_prefers_native_over_yt_shorts(self):
        with tempfile.TemporaryDirectory() as td:
            doc = Path(td) / "demo.md"
            doc.write_text(
                "### Instagram Reels 文案\n"
                "```text\n"
                "藏在東京的千年秘境\n\n"
                "#東京深大寺 #Jindaiji\n"
                "```\n\n"
                "### YouTube Shorts 標題與說明\n"
                "```text\n"
                "YT 標題 #Shorts\n"
                "```\n",
                encoding="utf-8",
            )
            extracted = parse_ig_reels_section(doc)
            self.assertIsNotNone(extracted)
            self.assertIn("藏在東京的千年秘境", extracted)
            self.assertNotIn("#Shorts", extracted)

    def test_clean_caption_strips_yt_chapters_urls_shorts_and_enforces_limits(self):
        raw = (
            "精彩開場 Hook\n"
            "完整影片看這裡 https://youtu.be/abc123\n"
            "記得按讚訂閱開啟小鈴鐺！\n"
            "章節時間軸：\n"
            "00:00 開場\n"
            "00:15 高光\n\n"
            + ("內容段落。" * 350)
            + "\n"
            + " ".join(f"#tag{i}" for i in range(35))
            + " #Shorts"
        )
        cleaned, tags = clean_caption_for_ig(raw)
        self.assertNotIn("00:00", cleaned)
        self.assertNotIn("https://", cleaned)
        self.assertNotIn("訂閱", cleaned)
        self.assertNotIn("#Shorts", cleaned)
        self.assertNotIn("#shorts", cleaned.lower())
        self.assertLessEqual(len(cleaned), MAX_CAPTION_LEN)
        self.assertEqual(len(tags), 30)

    def test_generate_ig_ai_copy_fail_fast_and_prompt(self):
        with tempfile.TemporaryDirectory() as td:
            proj = _make_reel_project(Path(td), "demo")
            with patch("reelcraft.instagram.draft.resolve_gemini_api_key", return_value=None):
                with self.assertRaises(RuntimeError):
                    generate_ig_ai_copy(proj, "short", base_caption="ref")

            captured_prompt = {}

            def fake_gemini(parts, **kwargs):
                self.assertIsInstance(parts, list)
                self.assertIn("text", parts[0])
                captured_prompt["text"] = parts[0]["text"]
                return {
                    "caption": "第一句超強 Hook\n\n第二段旅遊散步。",
                    "hashtags": [f"t{i}" for i in range(33)] + ["Shorts"],
                }

            with patch("reelcraft.instagram.draft.resolve_gemini_api_key", return_value="KEY"), \
                 patch("reelcraft.instagram.draft.call_gemini_json", side_effect=fake_gemini):
                out = generate_ig_ai_copy(proj, "short", base_caption="ref")
            self.assertIn("Instagram Reels", captured_prompt["text"])
            self.assertIn("Hook", captured_prompt["text"])
            self.assertIn("#Shorts", captured_prompt["text"])
            self.assertEqual(len(out["hashtags"]), 30)
            self.assertNotIn("shorts", [t.lower() for t in out["hashtags"]])


class TestInstagramCLI(unittest.TestCase):
    def test_dry_run_auto_generates_cover_strip_and_opt_out(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "demo_1080p.mp4"
            v.write_bytes(b"mp4")
            probe = {
                "width": 1080, "height": 1920, "duration": 20.0, "has_audio": True,
                "video_codec": "h264", "audio_codec": "aac", "pix_fmt": "yuv420p",
                "bit_rate": 18_000_000, "file_size": 1024, "fps": 60.0, "has_faststart": True,
            }
            strip_out = Path(td) / "strip.jpg"
            buf = io.StringIO()
            with patch("reelcraft.instagram.metadata.probe_video_details", return_value=probe), \
                 patch("reelcraft.instagram.cli.generate_cover_strip", return_value=strip_out) as mock_strip, \
                 redirect_stdout(buf):
                publish_rendered_editions_ig(None, [("short", v)], title="Hello IG", dry_run=True)
            mock_strip.assert_called_once()
            self.assertIn(MANDATORY_IG_PUBLIC_WARNING, buf.getvalue())

            with patch("reelcraft.instagram.metadata.probe_video_details", return_value=probe), \
                 patch("reelcraft.instagram.cli.generate_cover_strip") as mock_strip2, \
                 redirect_stdout(io.StringIO()):
                publish_rendered_editions_ig(None, [("short", v)], title="Hello IG", dry_run=True, no_preview_thumbs=True)
            mock_strip2.assert_not_called()

    def test_ig_blocks_private_privacy_and_publish_at(self):
        ns = argparse.Namespace(
            privacy="private", publish_at=None, schedule_interval=None,
            theme_id=None, video=Path("/tmp/x.mp4"), edition=None, draft=None,
        )
        with self.assertRaises(ValueError):
            cmd_ig_upload(ns)

        ns2 = argparse.Namespace(
            privacy=None, publish_at="2027-01-01T18:00:00+08:00", schedule_interval=None,
            theme_id=None, video=Path("/tmp/x.mp4"), edition=None, draft=None,
        )
        with self.assertRaises(ValueError):
            cmd_ig_upload(ns2)

    def test_confirmation_refusal_never_publishes(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "demo_1080p.mp4"
            v.write_bytes(b"mp4")
            hp = Path(td) / "history.json"
            tp = Path(td) / "token.json"
            save_ig_token(tp, {"access_token": "EAA_X", "auth_mode": "facebook_login", "user_id": "178414", "expires_at": None})
            probe = {
                "width": 1080, "height": 1920, "duration": 20.0, "has_audio": True,
                "video_codec": "h264", "audio_codec": "aac", "pix_fmt": "yuv420p",
                "bit_rate": 18_000_000, "file_size": 1024, "fps": 60.0, "has_faststart": True,
            }
            with patch("reelcraft.instagram.metadata.probe_video_details", return_value=probe), \
                 patch("reelcraft.instagram.cli.upload_and_publish_reel") as mock_pub, \
                 patch("builtins.input", return_value="n"), \
                 redirect_stdout(io.StringIO()):
                res = publish_rendered_editions_ig(
                    None, [("short", v)], title="Test", assume_yes=False, token_path=tp, history_path=hp,
                )
            self.assertEqual(res, [])
            mock_pub.assert_not_called()

    def test_auto_optimize_detection_command_and_original_fingerprint(self):
        small_ok = {
            "width": 1080, "height": 1920, "duration": 30.0, "has_audio": True,
            "video_codec": "h264", "audio_codec": "aac", "pix_fmt": "yuv420p",
            "bit_rate": 7_000_000, "file_size": 27 * 1024 * 1024, "has_faststart": True,
        }
        self.assertFalse(needs_ig_upload_optimization(small_ok)[0])

        large_high = {
            "width": 1080, "height": 1920, "duration": 45.0, "has_audio": True,
            "video_codec": "h264", "audio_codec": "aac", "pix_fmt": "yuv420p",
            "bit_rate": 18_000_000, "file_size": 95 * 1024 * 1024, "has_faststart": True,
        }
        should_opt, reasons = needs_ig_upload_optimization(large_high)
        self.assertTrue(should_opt)
        self.assertTrue(any("MB" in r for r in reasons))
        self.assertTrue(any("Mbps" in r for r in reasons))

        cmd = build_ig_transcode_command(Path("/in.mp4"), large_high, Path("/out.mp4"))
        self.assertIn("4.1", cmd)
        self.assertIn("fps=30", cmd)
        self.assertIn("+faststart", cmd)
        self.assertIn("yuv420p", cmd)

        cmd_short = build_ig_transcode_command(Path("/in.mp4"), dict(large_high, duration=30.0), Path("/out.mp4"))
        self.assertIn("4.2", cmd_short)
        self.assertNotIn("fps=30", cmd_short)

        # Verify publish_rendered_editions_ig uploads temp optimized file while keying history to original path
        with tempfile.TemporaryDirectory() as td:
            orig = Path(td) / "big_1080p.mp4"
            orig.write_bytes(b"original-video-bytes")
            hp = Path(td) / "history.json"
            tp = Path(td) / "token.json"
            save_ig_token(tp, {"access_token": "EAA_X", "auth_mode": "facebook_login", "user_id": "178414", "expires_at": None})

            uploaded_paths = []

            def fake_transcode(src, probe, dst):
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(b"opt-bytes")
                return dst

            def fake_upload(vpath, **kwargs):
                uploaded_paths.append(Path(vpath))
                if kwargs.get("on_published"):
                    kwargs["on_published"]("M_OPT", "C_OPT")
                return {"media_id": "M_OPT", "container_id": "C_OPT", "permalink": "https://ig.test/r"}

            with patch("reelcraft.instagram.metadata.probe_video_details", return_value=large_high), \
                 patch("reelcraft.instagram.cli.transcode_for_ig_upload", side_effect=fake_transcode) as mock_tc, \
                 patch("reelcraft.instagram.cli.upload_and_publish_reel", side_effect=fake_upload), \
                 redirect_stdout(io.StringIO()):
                publish_rendered_editions_ig(
                    None,
                    [("short", orig)],
                    title="Big Reel",
                    assume_yes=True,
                    token_path=tp,
                    history_path=hp,
                    optimized_cache_dir=Path(td) / "opt_cache",
                    session_dir=Path(td) / "sess",
                )
            mock_tc.assert_called_once()
            self.assertNotEqual(uploaded_paths[0], orig)
            self.assertFalse(uploaded_paths[0].exists())
            hist = load_ig_publish_history(hp)
            rec = next(iter(hist["records"].values()))
            self.assertEqual(rec["video_path"], str(orig.resolve()))

    def test_auto_optimize_retry_reuses_cached_file_and_checkpoint(self):
        probe_big = {
            "width": 1080, "height": 1920, "duration": 30.0, "fps": 60.0, "has_audio": True,
            "video_codec": "h264", "audio_codec": "aac", "pix_fmt": "yuv420p",
            "bit_rate": 18_000_000, "file_size": 50 * 1024 * 1024, "has_faststart": True,
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = root / "big_1080p.mp4"
            orig.write_bytes(b"original-video-bytes-for-retry")
            hp = root / "history.json"
            tp = root / "token.json"
            opt_dir = root / "opt_cache"
            sess_dir = root / "sess"
            save_ig_token(tp, {"access_token": "EAA_X", "auth_mode": "facebook_login", "user_id": "178414", "expires_at": None})

            expected_opt = optimized_upload_cache_path(
                orig, compute_file_fingerprint(orig), "1080p60", cache_dir=opt_dir,
            )
            transcode_calls = []
            rupload_events = []

            def fake_transcode(src, probe, dst):
                transcode_calls.append(Path(dst))
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(b"0123456789" * 10)  # 100 bytes
                return dst

            attempt = {"n": 0}

            def fake_http(req, timeout=30):
                url = req.full_url
                method = req.get_method()
                if url.endswith("/media") and method == "POST":
                    return _FakeHTTPResponse(json.dumps({
                        "id": "C_RETRY",
                        "uri": "https://rupload.facebook.com/ig-api-upload/v27.0/C_RETRY",
                    }))
                if "rupload.facebook.com" in url and method == "GET":
                    rupload_events.append("get_offset")
                    return _FakeHTTPResponse(json.dumps({"offset": 40}))
                if "rupload.facebook.com" in url and method == "POST":
                    attempt["n"] += 1
                    rupload_events.append((attempt["n"], req.get_header("Offset"), req.get_header("Content-length")))
                    if attempt["n"] == 1:
                        raise _http_error(url, 503, "transient failure")
                    _ = b"".join(req.data)
                    return _FakeHTTPResponse(json.dumps({"success": True}))
                if "fields=status_code,status" in url:
                    return _FakeHTTPResponse(json.dumps({"id": "C_RETRY", "status_code": "FINISHED"}))
                if url.endswith("/media_publish") and method == "POST":
                    return _FakeHTTPResponse(json.dumps({"id": "M_RETRY_OK"}))
                if "fields=id,permalink" in url:
                    return _FakeHTTPResponse(json.dumps({"id": "M_RETRY_OK", "permalink": "https://ig.test/r/ok"}))
                raise AssertionError(f"Unexpected: {method} {url}")

            # First attempt fails transiently after transcode & container init
            with patch("reelcraft.instagram.metadata.probe_video_details", return_value=probe_big), \
                 patch("reelcraft.instagram.cli.transcode_for_ig_upload", side_effect=fake_transcode), \
                 patch("reelcraft.instagram.uploader.build_no_redirect_opener", return_value=_FakeOpener(fake_http)), \
                 redirect_stdout(io.StringIO()):
                with self.assertRaises(RuntimeError):
                    publish_rendered_editions_ig(
                        None, [("short", orig)], title="Retry Reel", assume_yes=True,
                        token_path=tp, history_path=hp, optimized_cache_dir=opt_dir, session_dir=sess_dir,
                    )

            self.assertEqual(len(transcode_calls), 1)
            self.assertEqual(transcode_calls[0], expected_opt)
            self.assertTrue(expected_opt.is_file())
            ckpt = session_checkpoint_path(expected_opt, session_dir=sess_dir)
            self.assertTrue(ckpt.is_file())

            # Second attempt reuses cached MP4 & checkpoint (no re-transcode, resumes at offset 40)
            with patch("reelcraft.instagram.metadata.probe_video_details", return_value=probe_big), \
                 patch("reelcraft.instagram.cli.transcode_for_ig_upload", side_effect=fake_transcode), \
                 patch("reelcraft.instagram.uploader.build_no_redirect_opener", return_value=_FakeOpener(fake_http)), \
                 redirect_stdout(io.StringIO()):
                res = publish_rendered_editions_ig(
                    None, [("short", orig)], title="Retry Reel", assume_yes=True,
                    token_path=tp, history_path=hp, optimized_cache_dir=opt_dir, session_dir=sess_dir,
                )

            self.assertEqual(len(transcode_calls), 1)
            self.assertIn("get_offset", rupload_events)
            self.assertIn((2, "40", "60"), rupload_events)
            self.assertEqual(res[0]["media_id"], "M_RETRY_OK")
            self.assertFalse(expected_opt.exists())
            self.assertFalse(ckpt.exists())

    def test_duration_adaptive_3_tier_transcode_ladder(self):
        # Profile selection
        self.assertEqual(select_ig_transcode_profile(23.0)["label"], "1080p60")
        self.assertEqual(select_ig_transcode_profile(44.0)["label"], "1080p30")
        self.assertEqual(select_ig_transcode_profile(50.6)["label"], "720p30")

        # Triggers even when file size is small if duration/fps/width exceeds tier
        p_44s_60fps = {
            "width": 1080, "height": 1920, "duration": 44.0, "fps": 60.0, "has_audio": True,
            "video_codec": "h264", "audio_codec": "aac", "pix_fmt": "yuv420p",
            "bit_rate": 4_000_000, "file_size": 20 * 1024 * 1024, "has_faststart": True,
        }
        opt_44, reasons_44 = needs_ig_upload_optimization(p_44s_60fps)
        self.assertTrue(opt_44)
        self.assertTrue(any("30fps" in r for r in reasons_44))
        cmd_44 = build_ig_transcode_command(Path("/in.mp4"), p_44s_60fps, Path("/out.mp4"))
        self.assertIn("fps=30", cmd_44)
        self.assertIn("4.1", cmd_44)

        p_50s_1080p30 = {
            "width": 1080, "height": 1920, "duration": 50.6, "fps": 30.0, "has_audio": True,
            "video_codec": "h264", "audio_codec": "aac", "pix_fmt": "yuv420p",
            "bit_rate": 2_200_000, "file_size": 13 * 1024 * 1024, "has_faststart": True,
        }
        opt_50, reasons_50 = needs_ig_upload_optimization(p_50s_1080p30)
        self.assertTrue(opt_50)
        self.assertTrue(any("720p30" in r for r in reasons_50))

        p_50s_60fps = dict(p_50s_1080p30, fps=60.0)
        cmd_50 = build_ig_transcode_command(Path("/in.mp4"), p_50s_60fps, Path("/out.mp4"))
        self.assertIn("scale=720:1280:flags=lanczos,fps=30", cmd_50)
        self.assertIn("3.1", cmd_50)

        # Already compliant clips do NOT trigger transcode
        p_30s_ok = dict(p_44s_60fps, duration=30.0)
        self.assertFalse(needs_ig_upload_optimization(p_30s_ok)[0])

        p_50s_720p30_ok = {
            "width": 720, "height": 1280, "duration": 50.6, "fps": 30.0, "has_audio": True,
            "video_codec": "h264", "audio_codec": "aac", "pix_fmt": "yuv420p",
            "bit_rate": 2_500_000, "file_size": 15 * 1024 * 1024, "has_faststart": True,
        }
        self.assertFalse(needs_ig_upload_optimization(p_50s_720p30_ok)[0])

    def test_build_ig_draft_converts_yt_theme_doc_when_no_ig_section(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = _make_reel_project(root, "yt_only")
            themes_dir = root / "docs" / "themes"
            themes_dir.mkdir(parents=True)
            (themes_dir / "demo_reel.md").write_text(
                "### 標題建議\n"
                "```text\n"
                "東京秋日散步 #Shorts\n"
                "```\n"
                "### 說明欄\n"
                "```text\n"
                "穿越黃金銀杏隧道，感受微涼秋風。\n"
                "完整版看這裡 https://youtu.be/xyz\n"
                "章節時間軸：\n"
                "00:00 開場\n"
                "00:12 銀杏道\n\n"
                "#東京 #銀杏 #Shorts\n"
                "```\n",
                encoding="utf-8",
            )
            with patch("reelcraft.instagram.draft.REPO_ROOT", root):
                draft = build_ig_publish_draft(proj, "short", use_ai=False)

            self.assertEqual(draft["source"], "theme_doc_converted")
            self.assertIn("東京秋日散步", draft["caption"])
            self.assertIn("穿越黃金銀杏隧道", draft["caption"])
            self.assertNotIn("00:00", draft["caption"])
            self.assertNotIn("https://", draft["caption"])
            self.assertNotIn("#shorts", draft["caption"].lower())
            self.assertIn("東京", draft["hashtags"])
            self.assertIn("銀杏", draft["hashtags"])

    def test_build_ig_draft_ai_includes_timeline_context(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = _make_reel_project(root, "demo_tl")
            (root / "docs" / "themes").mkdir(parents=True)
            (root / "docs" / "themes" / "demo_reel_timeline.md").write_text(
                "00:04 明治神宮外苑 銀杏大道\n", encoding="utf-8",
            )
            seen = {}

            def fake_ai(p, ed, *, base_caption="", model=""):
                seen["ctx"] = base_caption
                return {"caption": "ok #tokyo", "hashtags": ["tokyo"]}

            with patch("reelcraft.instagram.draft.REPO_ROOT", root), \
                 patch("reelcraft.instagram.draft.generate_ig_ai_copy", side_effect=fake_ai):
                draft = build_ig_publish_draft(proj, "short", use_ai=True)
            self.assertIn("明治神宮外苑", seen["ctx"])
            self.assertEqual(draft["source"], "project_title_fallback+ai")


if __name__ == "__main__":
    unittest.main()

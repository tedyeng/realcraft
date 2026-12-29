"""Offline unit tests for ReelCraft YouTube Data API v3 publishing pipeline (Phase 1 MVP)."""

import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from reelcraft.models import EditionSpec, ThemeProject, ThumbnailSpec, YouTubePublishSpec, clip
from reelcraft.timeline import (
    extract_chapters_from_description,
    filter_valid_youtube_chapters,
    validate_youtube_chapters,
)
from reelcraft.youtube import (
    DEFAULT_YOUTUBE_SCOPES,
    NoRedirectHandler,
    build_authorization_url,
    build_no_redirect_opener,
    build_video_resource_body,
    compute_file_fingerprint,
    compute_metadata_hash,
    compute_tags_char_length,
    exchange_code_for_tokens,
    generate_pkce_pair,
    get_valid_access_token,
    get_video_status,
    load_client_secrets,
    main as publish_main,
    refresh_access_token,
    resolve_edition_thumbnail,
    resolve_upload_metadata,
    run_oauth_loopback_flow,
    update_video_metadata,
    upload_thumbnail,
    upload_video_resumable,
    validate_rfc3339_future,
    validate_upload_request,
    wait_for_video_processing,
    write_secure_json,
)
from reelcraft.youtube.uploader import load_session_checkpoint, save_session_checkpoint, session_checkpoint_path


def _json_response(payload: dict, status: int = 200, headers: dict | None = None):
    raw = json.dumps(payload).encode("utf-8")
    resp = io.BytesIO(raw)
    resp.status = status
    resp.headers = headers or {}
    resp.__enter__ = lambda s: s
    resp.__exit__ = lambda s, *a: None
    return resp


def _http_error(url: str, code: int, body: str = "", headers: dict | None = None) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        url,
        code,
        f"HTTP {code}",
        headers or {},
        io.BytesIO(body.encode("utf-8")),
    )


class TestYouTubeChaptersAndMetadata(unittest.TestCase):
    def test_extract_and_validate_chapters_variants(self):
        desc = (
            "旅程紀錄\n"
            "0:00 序幕\n"
            "00:15 第一章\n"
            "0:01:05 第二章\n"
            "00:02:10 終章\n"
        )
        chapters = extract_chapters_from_description(desc)
        self.assertEqual(len(chapters), 4)
        self.assertEqual(validate_youtube_chapters(chapters, total_dur=150.0), [])

        # Missing 00:00, <3 chapters, duplicate, decreasing, <10s, exceeding total_dur, short tail
        issues = validate_youtube_chapters(["00:05 A", "00:05 B"], total_dur=10.0)
        self.assertTrue(any("至少需要 3 個" in m for m in issues))
        self.assertTrue(any("00:00" in m for m in issues))
        self.assertTrue(any("重複" in m for m in issues))
        self.assertTrue(any("不足 10 秒" in m for m in issues))

        order_issues = validate_youtube_chapters(["00:00 A", "00:30 B", "00:20 C"], total_dur=25.0)
        self.assertTrue(any("未遞增" in m for m in issues + order_issues))
        self.assertTrue(any("超過影片總長度" in m for m in order_issues))

        tail_issues = validate_youtube_chapters(["00:00 A", "00:20 B", "00:40 C"], total_dur=45.0)
        self.assertTrue(any("最後一個章節" in m for m in tail_issues))

    def test_filter_valid_youtube_chapters_and_auto_attach(self):
        raw = [
            "00:00 序幕",
            "00:04 太近的章節",
            "00:12 第一站",
            "00:18 太近的章節二",
            "00:28 第二站",
            "00:46 距片尾不足10秒",
        ]
        filtered = filter_valid_youtube_chapters(raw, total_dur=50.0)
        self.assertEqual(filtered, ["00:00 序幕", "00:12 第一站", "00:28 第二站"])
        self.assertEqual(validate_youtube_chapters(filtered, total_dur=50.0), [])
        self.assertEqual(filter_valid_youtube_chapters(["00:00 A", "00:12 B"], total_dur=40.0), [])

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ed = EditionSpec(
                name="AutoCh",
                output_stem="autoch",
                clips=[
                    clip("a.mp4", 0.0, 15.0, caption=("布拉格  |  PRAGUE", 2.0)),
                    clip("b.mp4", 0.0, 15.0, caption=("哈修塔特  |  HALLSTATT", 2.0)),
                    clip("c.mp4", 0.0, 20.0, caption=("維也納  |  VIENNA", 2.0)),
                ],
                youtube=YouTubePublishSpec(
                    title="Auto Chapters Test",
                    description="旅程精華說明\n\n#旅遊 #4K",
                    tags=["旅遊"],
                ),
            )
            proj = ThemeProject(
                theme_id="auto_ch_test_nonexistent_doc",
                source_dir=root,
                output_dir=root,
                title_main="奧捷德之旅",
                title_sub="",
                outro_text="",
                editions={"short": ed},
            )
            meta = resolve_upload_metadata(project=proj, ed_key="short", docs_themes_dir=root)
            self.assertIn("⏱ 章節時間軸 (Chapters)", meta["description"])
            self.assertIn("00:00 奧捷德之旅", meta["description"])
            self.assertIn("00:15 哈修塔特", meta["description"])
            self.assertIn("00:30 維也納", meta["description"])
            self.assertLess(meta["description"].index("⏱ 章節時間軸"), meta["description"].index("#旅遊 #4K"))

    def test_tags_char_length_quotes_and_commas(self):
        tags = ["白馬", "Hakuba Pond", "4K"]
        # "白馬,\"Hakuba Pond\",4K" -> 2 + 1 + 13 + 1 + 2 = 19
        self.assertEqual(compute_tags_char_length(tags), 19)

    def test_validate_upload_request_preview_shorts_and_limits(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            preview_mp4 = root / "trip_PREVIEW.mp4"
            preview_mp4.write_bytes(b"0" * 1024)
            bad_thumb = root / "big.jpg"
            bad_thumb.write_bytes(b"x" * (2 * 1024 * 1024 + 10))

            meta = {
                "video_path": preview_mp4,
                "thumbnail_path": bad_thumb,
                "title": "Bad <Title> " + ("A" * 100),
                "description": "00:00 Start\n00:05 TooSoon",
                "tags": ["a b" for _ in range(100)],
                "privacy_status": "public",
                "publish_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            }
            rep = validate_upload_request(
                meta,
                allow_preview=False,
                probe_fn=lambda _: {"width": 1280, "height": 720, "duration": 30.0, "has_audio": False},
            )
            joined_err = "\n".join(rep["errors"])
            self.assertIn("預覽", joined_err)
            self.assertIn("720p", joined_err)
            self.assertIn("100", joined_err)
            self.assertIn("<", joined_err)
            self.assertIn("500", joined_err)
            self.assertIn("private", joined_err)
            self.assertIn("2 MB", joined_err)
            self.assertTrue(any("音軌" in w for w in rep["warnings"]))
            self.assertTrue(any("章節預檢" in w for w in rep["warnings"]))

            # Vertical 120s Shorts warning + missing #Shorts hint
            vert_mp4 = root / "reel_4K.mp4"
            vert_mp4.write_bytes(b"0" * 1024)
            short_rep = validate_upload_request(
                {
                    "video_path": vert_mp4,
                    "thumbnail_path": None,
                    "title": "直式測試",
                    "description": "",
                    "tags": [],
                    "privacy_status": "private",
                    "publish_at": None,
                },
                allow_preview=False,
                probe_fn=lambda _: {"width": 2160, "height": 3840, "duration": 120.0, "has_audio": True},
            )
            self.assertEqual(short_rep["errors"], [])
            self.assertTrue(short_rep["is_shorts"])
            self.assertTrue(any("Content ID" in w for w in short_rep["warnings"]))
            self.assertTrue(any("#Shorts" in w for w in short_rep["warnings"]))

            # 180.0s boundary warning
            boundary_rep = validate_upload_request(
                {
                    "video_path": vert_mp4,
                    "thumbnail_path": None,
                    "title": "邊界測試 #Shorts",
                    "description": "",
                    "tags": [],
                    "privacy_status": "private",
                    "publish_at": None,
                },
                probe_fn=lambda _: {"width": 2160, "height": 3840, "duration": 180.0, "has_audio": True},
            )
            self.assertTrue(any("3 分鐘上限邊界" in w for w in boundary_rep["warnings"]))

    def test_validate_rfc3339_future_and_metadata_priority(self):
        now = datetime(2026, 12, 24, 10, 0, tzinfo=timezone.utc)
        self.assertGreater(validate_rfc3339_future("2026-12-25T10:00:00Z", now_utc=now), now)
        with self.assertRaises(ValueError):
            validate_rfc3339_future("2026-12-25T10:00:00", now_utc=now)  # missing tz
        with self.assertRaises(ValueError):
            validate_rfc3339_future("2026-12-23T10:00:00Z", now_utc=now)  # past

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            draft_path = root / "draft.json"
            draft_path.write_text(json.dumps({"title": "Draft Title", "tags": ["d1"]}), encoding="utf-8")
            proj = ThemeProject(
                theme_id="yt_meta",
                source_dir=root,
                music_dir=None,
                output_dir=root,
                title_main="主標題",
                title_sub="",
                outro_text="",
                editions={
                    "short": EditionSpec(
                        name="電影版",
                        output_stem="film",
                        clips=[clip("a.mp4", 0.0, 2.0)],
                        youtube=YouTubePublishSpec(title="Spec Title", tags=["s1"]),
                    )
                },
                thumbnails=[
                    ThumbnailSpec("thumb_short.jpg", "a.mp4", 0.0, False, "", "", "", "", edition="short")
                ],
            )
            self.assertEqual(resolve_edition_thumbnail(proj, "short"), root / "thumb_short.jpg")

            # Draft overrides spec; CLI overrides draft
            m_draft = resolve_upload_metadata(project=proj, ed_key="short", draft_path=draft_path)
            self.assertEqual(m_draft["title"], "Draft Title")
            self.assertEqual(m_draft["tags"], ["d1"])
            self.assertEqual(m_draft["thumbnail_path"], root / "thumb_short.jpg")

            m_cli = resolve_upload_metadata(project=proj, ed_key="short", draft_path=draft_path, title="CLI Title")
            self.assertEqual(m_cli["title"], "CLI Title")

            # Phase 1 fallback when neither spec, draft, nor CLI title exists
            proj.editions["short"].youtube = None
            m_fb = resolve_upload_metadata(project=proj, ed_key="short")
            self.assertEqual(m_fb["title"], "主標題 — 電影版")
            body = build_video_resource_body(m_fb)
            self.assertEqual(body["status"]["privacyStatus"], "private")


class TestYouTubeOAuth(unittest.TestCase):
    def test_load_client_secrets_rejects_web_client_and_checks_permissions(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            web_json = root / "web.json"
            web_json.write_text(json.dumps({"web": {"client_id": "id", "client_secret": "sec"}}), encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                load_client_secrets(web_json)
            self.assertIn("Desktop app", str(ctx.exception))

            inst_json = root / "client_secret.json"
            write_secure_json(inst_json, {"installed": {"client_id": "cid", "client_secret": "csec"}})
            if os.name != "nt":
                mode = stat.S_IMODE(inst_json.stat().st_mode)
                self.assertEqual(mode, 0o600)
            loaded = load_client_secrets(inst_json)
            self.assertEqual(loaded["client_id"], "cid")
            self.assertEqual(loaded["client_secret"], "csec")

    def test_pkce_auth_url_and_token_exchange_refresh(self):
        verifier, challenge = generate_pkce_pair()
        self.assertGreater(len(verifier), 40)
        self.assertNotIn("=", challenge)

        url = build_authorization_url("CID", "http://127.0.0.1:9999/oauth2callback", "ST1", challenge)
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertEqual(qs["access_type"], ["offline"])
        self.assertEqual(qs["prompt"], ["consent"])
        self.assertEqual(qs["code_challenge_method"], ["S256"])
        self.assertEqual(qs["scope"], [" ".join(DEFAULT_YOUTUBE_SCOPES)])
        self.assertEqual(DEFAULT_YOUTUBE_SCOPES, ("https://www.googleapis.com/auth/youtube",))

        posted_forms = []

        def fake_urlopen(req, timeout=30.0):
            posted_forms.append(urllib.parse.parse_qs(req.data.decode("utf-8")))
            return _json_response({"access_token": "tok_new", "expires_in": 3600})

        cs = {"client_id": "CID", "client_secret": "CSEC", "token_uri": "https://oauth2.googleapis.com/token"}
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            exchange_code_for_tokens("CODE1", "http://127.0.0.1:1234/oauth2callback", verifier, cs)
            refreshed = refresh_access_token({"refresh_token": "RT_OLD"}, cs)

        self.assertEqual(posted_forms[0]["client_secret"], ["CSEC"])
        self.assertEqual(posted_forms[0]["code_verifier"], [verifier])
        self.assertEqual(posted_forms[1]["client_secret"], ["CSEC"])
        self.assertEqual(refreshed["access_token"], "tok_new")
        self.assertEqual(refreshed["refresh_token"], "RT_OLD")

        # invalid_grant error message includes 7-day Testing hint
        with patch("urllib.request.urlopen", side_effect=_http_error("https://oauth2.googleapis.com/token", 400, '{"error":"invalid_grant"}')):
            with self.assertRaises(RuntimeError) as ctx:
                refresh_access_token({"refresh_token": "RT_OLD"}, cs)
        self.assertIn("In production", str(ctx.exception))

        # get_valid_access_token refreshes expired token and persists securely
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            secret_path = root / "client_secret.json"
            token_path = root / "token.json"
            write_secure_json(secret_path, {"installed": {"client_id": "CID", "client_secret": "CSEC"}})
            write_secure_json(token_path, {"access_token": "OLD", "refresh_token": "RT", "expires_at": time.time() - 10})
            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                tok, data = get_valid_access_token(token_path, secret_path)
            self.assertEqual(tok, "tok_new")
            self.assertEqual(data["refresh_token"], "RT")

    def test_loopback_flow_ignores_favicon_and_validates_state(self):
        captured_url = {}

        def fake_browser(auth_url: str):
            captured_url["url"] = auth_url
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(auth_url).query)
            redirect_uri = qs["redirect_uri"][0]
            state = qs["state"][0]
            parsed = urllib.parse.urlparse(redirect_uri)

            def _hit_server():
                time.sleep(0.05)
                # /favicon.ico must be ignored (404) without aborting callback wait
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{parsed.port}/favicon.ico", timeout=3)
                except urllib.error.HTTPError as err:
                    err.close()
                with urllib.request.urlopen(f"{redirect_uri}?code=AUTH_OK&state={state}", timeout=3) as resp:
                    resp.read()

            threading.Thread(target=_hit_server, daemon=True).start()

        exchanged = {}

        def fake_exchange(code, redirect_uri, verifier, cs):
            exchanged["code"] = code
            exchanged["cs"] = cs
            return {"access_token": "A1", "refresh_token": "R1", "expires_in": 3600}

        tok = run_oauth_loopback_flow(
            {"client_id": "CID", "client_secret": "CSEC"},
            timeout_sec=10.0,
            open_browser_fn=fake_browser,
            token_exchange_fn=fake_exchange,
        )
        self.assertEqual(tok["access_token"], "A1")
        self.assertEqual(tok["refresh_token"], "R1")
        self.assertEqual(exchanged["code"], "AUTH_OK")


class TestResumableUploaderAndUpdates(unittest.TestCase):
    def test_no_redirect_handler_blocks_308_redirects(self):
        handler = NoRedirectHandler()
        self.assertIsNone(handler.http_error_308(None, None, 308, "Resume", {}))
        self.assertIsNone(handler.redirect_request(None, None, 308, "Resume", {}, "https://evil.example"))
        opener = build_no_redirect_opener()
        self.assertTrue(any(isinstance(h, NoRedirectHandler) for h in opener.handlers))

    def test_chunked_upload_308_503_401_410_and_checkpoint_invalidation(self):
        chunk = 256 * 1024
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video = root / "video.mp4"
            # 3 chunks (768 KiB)
            video.write_bytes(b"A" * chunk + b"B" * chunk + b"C" * chunk)
            sess_dir = root / "sessions"
            body = {"snippet": {"title": "Test"}, "status": {"privacyStatus": "private"}}

            # Pre-verify fingerprint handles <= 2 MiB and > 2 MiB
            fp_small = compute_file_fingerprint(video)
            self.assertTrue(fp_small.startswith(f"{chunk * 3}:"))

            calls = []
            refresh_calls = []

            def get_token(force_refresh: bool = False) -> str:
                refresh_calls.append(force_refresh)
                return "TOK_FRESH" if force_refresh else "TOK_INIT"

            class _FakeOpener:
                def __init__(self):
                    self.step = 0

                def open(self, req, timeout=120.0):
                    calls.append((req.get_method(), req.full_url, req.get_header("Content-range"), req.get_header("Authorization")))
                    self.step += 1
                    # 1: init session
                    if self.step == 1:
                        return _json_response({}, status=200, headers={"Location": "https://upload.example/s1"})
                    # 2: chunk 0 -> 308 bytes=0-(chunk-1)
                    if self.step == 2:
                        raise _http_error(req.full_url, 308, headers={"Range": f"bytes=0-{chunk - 1}"})
                    # 3: chunk 1 -> 503 transient
                    if self.step == 3:
                        raise _http_error(req.full_url, 503, "backend error")
                    # 4: offset query -> 308 still at chunk 1
                    if self.step == 4:
                        return self._raise_308(req.full_url, chunk - 1)
                    # 5: chunk 1 -> 401 expired token
                    if self.step == 5:
                        raise _http_error(req.full_url, 401, "unauthorized")
                    # 6: offset query after refresh -> 308 still at chunk 1
                    if self.step == 6:
                        return self._raise_308(req.full_url, chunk - 1)
                    # 7: chunk 1 retry with TOK_FRESH -> 308 without Range (verify 0 handled!) -> wait: give bytes=0-(2*chunk-1)
                    if self.step == 7:
                        self.assert_fresh = req.get_header("Authorization")
                        return self._raise_308(req.full_url, chunk * 2 - 1)
                    # 8: chunk 2 -> 200 completed
                    if self.step == 8:
                        return _json_response({"id": "VID_OK"})
                    raise AssertionError(f"Unexpected call {self.step}: {req.full_url}")

                @staticmethod
                def _raise_308(url: str, end_byte: int):
                    raise _http_error(url, 308, headers={"Range": f"bytes=0-{end_byte}"})

            fake_op = _FakeOpener()
            res = upload_video_resumable(
                video,
                body,
                get_token,
                chunk_size=chunk,
                session_dir=sess_dir,
                opener=fake_op,
                sleep_fn=lambda _: None,
            )
            self.assertEqual(res["id"], "VID_OK")
            self.assertIn(True, refresh_calls)
            self.assertEqual(fake_op.assert_fresh, "Bearer TOK_FRESH")
            self.assertFalse(session_checkpoint_path(video, sess_dir).exists())

            # Test double-401 aborts immediately (no infinite loop)
            class _Always401:
                def __init__(self):
                    self.n = 0

                def open(self, req, timeout=120.0):
                    self.n += 1
                    if self.n == 1:
                        return _json_response({}, headers={"Location": "https://upload.example/s401"})
                    if self.n == 2:
                        raise _http_error(req.full_url, 401, "expired")
                    if self.n == 3:
                        raise _http_error(req.full_url, 308, headers={"Range": "bytes=0-262143"})
                    raise _http_error(req.full_url, 401, "still revoked")

            with self.assertRaises(RuntimeError) as ctx:
                upload_video_resumable(video, body, get_token, chunk_size=chunk, session_dir=sess_dir, opener=_Always401())
            self.assertIn("401", str(ctx.exception))

            # Test 410 Gone rebuilds session cleanly
            class _Gone410:
                def __init__(self):
                    self.n = 0

                def open(self, req, timeout=120.0):
                    self.n += 1
                    if self.n == 1:
                        return _json_response({}, headers={"Location": "https://upload.example/old"})
                    if self.n == 2:
                        raise _http_error(req.full_url, 410, "gone")
                    if self.n == 3:
                        return _json_response({}, headers={"Location": "https://upload.example/new"})
                    return _json_response({"id": "VID_REBUILT"})

            rebuilt = upload_video_resumable(
                video, body, get_token, chunk_size=chunk * 3, session_dir=root / "sessions_410", opener=_Gone410()
            )
            self.assertEqual(rebuilt["id"], "VID_REBUILT")

            # Test 403 quotaExceeded fails fast without retrying
            class _QuotaOpener:
                def open(self, req, timeout=120.0):
                    raise _http_error(req.full_url, 403, '{"error":{"errors":[{"reason":"quotaExceeded"}]}}')

            with self.assertRaises(RuntimeError) as qctx:
                upload_video_resumable(video, body, get_token, chunk_size=chunk, session_dir=root / "sessions_quota", opener=_QuotaOpener())
            self.assertIn("quotaExceeded", str(qctx.exception))

            # Test stale metadata_hash invalidates checkpoint
            ckpt = session_checkpoint_path(video, sess_dir)
            save_session_checkpoint(
                ckpt,
                upload_uri="https://upload.example/stale",
                file_fingerprint=fp_small,
                metadata_hash="old_hash",
                video_path=video,
            )
            self.assertIsNone(
                load_session_checkpoint(ckpt, file_fingerprint=fp_small, metadata_hash=compute_metadata_hash(body))
            )
            self.assertFalse(ckpt.exists())

    def test_shorts_processing_poll_and_thumbnail_upload(self):
        class _PollOpener:
            def __init__(self, final_status: str):
                self.states = ["processing", final_status]
                self.idx = 0

            def open(self, req, timeout=30.0):
                st = self.states[min(self.idx, len(self.states) - 1)]
                self.idx += 1
                return _json_response({"items": [{"id": "V1", "processingDetails": {"processingStatus": st}}]})

        ok_info = wait_for_video_processing(
            "V1",
            lambda force_refresh=False: "TOK",
            poll_interval=1.0,
            timeout_sec=10.0,
            opener=_PollOpener("succeeded"),
            sleep_fn=lambda _: None,
        )
        self.assertEqual(ok_info["processingDetails"]["processingStatus"], "succeeded")

        for term in ("failed", "terminated"):
            with self.assertRaises(RuntimeError):
                wait_for_video_processing(
                    "V1",
                    lambda force_refresh=False: "TOK",
                    poll_interval=1.0,
                    timeout_sec=10.0,
                    opener=_PollOpener(term),
                    sleep_fn=lambda _: None,
                )

        with tempfile.TemporaryDirectory() as td:
            thumb = Path(td) / "cover.jpg"
            thumb.write_bytes(b"\xff\xd8\xff\xe0thumb")
            captured = []

            class _ThumbOpener:
                def open(self, req, timeout=60.0):
                    captured.append((req.get_method(), req.full_url, req.get_header("Content-type")))
                    return _json_response({"items": [{"default": {"url": "https://img.example/t.jpg"}}]})

            upload_thumbnail("V1", thumb, lambda force_refresh=False: "TOK", opener=_ThumbOpener())
            self.assertEqual(captured[0][0], "POST")
            self.assertIn("thumbnails/set", captured[0][1])
            self.assertEqual(captured[0][2], "image/jpeg")

    def test_update_read_modify_write_whitelist_and_thumbnail_only_skip(self):
        requests_log = []

        class _RmwOpener:
            def open(self, req, timeout=60.0):
                body = json.loads(req.data.decode("utf-8")) if req.data else None
                requests_log.append((req.get_method(), req.full_url, body))
                if req.get_method() == "GET":
                    return _json_response({
                        "items": [{
                            "id": "V42",
                            "snippet": {
                                "title": "Old",
                                "description": "Keep Desc",
                                "tags": ["keep"],
                                "categoryId": "19",
                                "channelId": "UC_READONLY",  # must be stripped
                            },
                            "status": {
                                "privacyStatus": "private",
                                "publishAt": "2027-01-01T00:00:00Z",
                                "uploadStatus": "processed",  # must be stripped
                            },
                        }]
                    })
                return _json_response({"id": "V42"})

        # 1) Title-only update preserves description/tags/categoryId, strips read-only, omits status part
        update_video_metadata("V42", lambda force_refresh=False: "TOK", title="New Title", opener=_RmwOpener())
        self.assertEqual(len(requests_log), 2)
        put_url, put_body = requests_log[1][1], requests_log[1][2]
        self.assertIn("part=snippet", put_url)
        self.assertNotIn("status", put_url)
        self.assertEqual(put_body["snippet"]["title"], "New Title")
        self.assertEqual(put_body["snippet"]["description"], "Keep Desc")
        self.assertEqual(put_body["snippet"]["tags"], ["keep"])
        self.assertEqual(put_body["snippet"]["categoryId"], "19")
        self.assertNotIn("channelId", put_body["snippet"])

        # 2) Switching to public strips stale publishAt and read-only uploadStatus
        requests_log.clear()
        update_video_metadata("V42", lambda force_refresh=False: "TOK", privacy_status="public", opener=_RmwOpener())
        put_body = requests_log[1][2]
        self.assertEqual(put_body["status"]["privacyStatus"], "public")
        self.assertNotIn("publishAt", put_body["status"])
        self.assertNotIn("uploadStatus", put_body["status"])

        # 3) Thumbnail-only update skips videos.list and videos.update completely
        with tempfile.TemporaryDirectory() as td:
            thumb = Path(td) / "t.png"
            thumb.write_bytes(b"\x89PNG\r\n\x1a\n")
            thumb_calls = []

            class _OnlyThumbOpener:
                def open(self, req, timeout=60.0):
                    thumb_calls.append(req.full_url)
                    return _json_response({"items": []})

            res = update_video_metadata("V42", lambda force_refresh=False: "TOK", thumbnail_path=thumb, opener=_OnlyThumbOpener())
            self.assertFalse(res["metadata_updated"])
            self.assertEqual(len(thumb_calls), 1)
            self.assertIn("thumbnails/set", thumb_calls[0])

        # get_video_status sanity check
        st = get_video_status("V42", lambda force_refresh=False: "TOK", opener=_RmwOpener())
        self.assertEqual(st["id"], "V42")

    def test_cli_dry_run_makes_no_http_calls_and_help_works_from_tmp(self):
        with tempfile.TemporaryDirectory() as td:
            video = Path(td) / "film_4K.mp4"
            video.write_bytes(b"0" * 1024)
            stdout_buf = io.StringIO()
            with patch("reelcraft.youtube.metadata.probe_video_details", return_value={"width": 3840, "height": 2160, "duration": 60.0, "has_audio": True}), \
                 patch("urllib.request.urlopen") as mock_http, \
                 redirect_stdout(stdout_buf):
                publish_main(["upload", "--video", str(video), "--title", "DryRun Film", "--dry-run"])
            mock_http.assert_not_called()
            self.assertIn("[DRY RUN]", stdout_buf.getvalue())
            self.assertIn("DryRun Film", stdout_buf.getvalue())

        res = subprocess.run(
            [sys.executable, "-m", "reelcraft", "publish", "--help"],
            cwd=tempfile.gettempdir(),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        for cmd in ("auth", "draft", "upload", "status", "update"):
            self.assertIn(cmd, res.stdout)


class TestYouTubeDraftAndHistory(unittest.TestCase):
    def test_parse_real_theme_docs_patterns_a_b_c_and_timeline_edition_isolation(self):
        from reelcraft.cli import _load_theme_project
        from reelcraft.youtube import build_publish_draft, parse_theme_publish_doc

        # Pattern A (multi-edition fenced blocks) + edition-scoped timeline isolation
        doc_short = parse_theme_publish_doc("hakuba_happo_2026", "short")
        self.assertIn("電影版", doc_short["title"])
        self.assertIn("00:14 八方纜車", doc_short["description"])  # NOT overwritten by D timeline!
        self.assertNotIn("00:28 第一章 · 白馬八方駅", doc_short["description"])

        doc_a = parse_theme_publish_doc("hakuba_happo_2026", "A")
        self.assertIn("微電影", doc_a["title"])
        self.assertIn("01:05 八方尾根自然研究路", doc_a["description"])

        doc_b = parse_theme_publish_doc("hakuba_happo_2026", "B")
        self.assertIn("雙樂章", doc_b["title"])

        doc_c = parse_theme_publish_doc("hakuba_happo_2026", "C")
        self.assertIn("完整收藏版", doc_c["title"])

        doc_d = parse_theme_publish_doc("hakuba_happo_2026", "D")
        self.assertIn("典藏版", doc_d["title"])
        # D matches hakuba_happo_2026_timeline.md (`D`)
        self.assertIn("07:16 第四章 · 白馬八方池", doc_d["description"])

        # Pattern B (separate subsections + explicit CSV tags)
        doc_ip = parse_theme_publish_doc("imperial_palace_run_2026", "short")
        self.assertIn("皇居 5 公里", doc_ip["title"])
        self.assertIn("新手皇居跑步實用小貼士", doc_ip["description"])
        self.assertIn("東京皇居跑步", doc_ip["tags"])

        # Pattern C (inline YouTube Shorts bullet format)
        doc_reel = parse_theme_publish_doc("showa_kinen_2026_reel", "short", is_vertical=True)
        self.assertIn("#Shorts", doc_reel["title"])
        self.assertIn("國營昭和記念公園", doc_reel["description"])
        self.assertIn("昭和記念公園", doc_reel["tags"])

        # Vertical project with only *_timeline.md (no <id>.md)
        matcha_proj = _load_theme_project("matcha_mochi_taro_basque_2026_reel")
        matcha_draft = build_publish_draft(matcha_proj, "short", use_ai=False)
        self.assertEqual(matcha_draft["theme_id"], "matcha_mochi_taro_basque_2026_reel")
        self.assertTrue(matcha_draft["title"])
        self.assertEqual(matcha_draft["privacy_status"], "private")

    def test_generate_ai_publish_copy_and_missing_key_fail_fast(self):
        from reelcraft.youtube import build_publish_draft, generate_ai_publish_copy

        proj = ThemeProject(
            theme_id="ai_draft_test",
            source_dir=Path("."),
            music_dir=None,
            output_dir=Path("."),
            title_main="霧雨古剎",
            title_sub="NAGANO",
            outro_text="OCT 2026",
            editions={
                "short": EditionSpec(
                    name="電影版",
                    output_stem="ai_film",
                    clips=[clip("a.mp4", 0.0, 12.0, caption=("隨神門  |  GATE", 3.0))],
                )
            },
        )
        with patch("reelcraft.youtube.draft.resolve_gemini_api_key", return_value=None):
            with self.assertRaises(RuntimeError) as ctx:
                generate_ai_publish_copy(proj, "short")
        self.assertIn("GEMINI_API_KEY", str(ctx.exception))

        fake_ai = {
            "title": "AI <潔淨標題>",
            "description": "00:00 霧雨古剎\n精彩紀錄 #長野",
            "tags": ["長野", "古剎", "4K 60fps"],
        }
        with patch("reelcraft.youtube.draft.resolve_gemini_api_key", return_value="KEY"), \
             patch("reelcraft.youtube.draft.call_gemini_json", return_value=fake_ai):
            draft = build_publish_draft(proj, "short", use_ai=True, docs_themes_dir=Path("/nonexistent"))
        self.assertEqual(draft["title"], "AI 潔淨標題")
        self.assertIn("#長野", draft["description"])
        self.assertIn("4K 60fps", draft["tags"])

    def test_playlists_pagination_matching_create_and_insert(self):
        from reelcraft.youtube import add_video_to_playlist, create_playlist, find_playlist_by_name, list_my_playlists

        req_log = []

        class _PlaylistOpener:
            def open(self, req, timeout=30.0):
                body = json.loads(req.data.decode("utf-8")) if req.data else None
                req_log.append((req.get_method(), req.full_url, body))
                if req.get_method() == "GET" and "pageToken=PAGE2" not in req.full_url:
                    return _json_response({
                        "items": [{"id": "PL1", "snippet": {"title": "2026 日本賞楓"}}],
                        "nextPageToken": "PAGE2",
                    })
                if req.get_method() == "GET":
                    return _json_response({
                        "items": [{"id": "PL2", "snippet": {"title": "Tokyo Shorts"}}],
                    })
                if "playlistItems" in req.full_url:
                    return _json_response({"id": "PLI_1"})
                return _json_response({"id": "PL_NEW", "snippet": {"title": body["snippet"]["title"]}})

        get_tok = lambda force_refresh=False: "TOK"  # noqa: E731
        opener = _PlaylistOpener()
        all_pls = list_my_playlists(get_tok, opener=opener)
        self.assertEqual(len(all_pls), 2)
        self.assertEqual(find_playlist_by_name(all_pls, "tokyo shorts")["id"], "PL2")
        self.assertEqual(find_playlist_by_name(all_pls, "PL1")["id"], "PL1")

        created = create_playlist("New List", get_tok, privacy_status="unlisted", opener=opener)
        self.assertEqual(created["id"], "PL_NEW")
        added = add_video_to_playlist("PL2", "VID99", get_tok, opener=opener)
        self.assertEqual(added["id"], "PLI_1")
        self.assertEqual(req_log[-1][2]["snippet"]["resourceId"]["videoId"], "VID99")

    def test_large_fingerprint_and_partial_success_duplicate_guard(self):
        from contextlib import redirect_stderr
        from reelcraft.youtube import find_duplicate_upload, record_upload_step

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            big = root / "big_4K.mp4"
            big.write_bytes(b"H" * (1024 * 1024) + b"M" * (512 * 1024) + b"T" * (1024 * 1024))
            fp = compute_file_fingerprint(big)
            self.assertTrue(fp.startswith(f"{big.stat().st_size}:"))

            history_path = root / "publish_history.json"
            record_upload_step(
                history_path,
                theme_id="hakuba",
                edition="short",
                file_fingerprint=fp,
                video_path=big,
                video_id="VID_PARTIAL",
                title="Test Film",
                privacy_status="private",
                video_uploaded=True,
                thumbnail_set=False,
                playlist_added=False,
            )
            found = find_duplicate_upload(history_path, theme_id="hakuba", edition="short", file_fingerprint=fp)
            self.assertIsNotNone(found)
            self.assertEqual(found["video_id"], "VID_PARTIAL")
            self.assertFalse(found["thumbnail_set"])

            # Simulate upload CLI failing during thumbnail step after video upload succeeded
            thumb = root / "cover.jpg"
            thumb.write_bytes(b"\xff\xd8\xff\xe0jpg")
            fresh_video = root / "fresh_4K.mp4"
            fresh_video.write_bytes(b"Z" * 2048)
            fresh_hist = root / "hist2.json"

            thumb_err_buf = io.StringIO()
            with patch("reelcraft.youtube.metadata.probe_video_details", return_value={"width": 3840, "height": 2160, "duration": 60.0, "has_audio": True}), \
                 patch("reelcraft.youtube.cli.get_valid_access_token", return_value=("TOK", {})), \
                 patch("reelcraft.youtube.cli.fetch_authenticated_channel", return_value={"id": "UC1", "title": "MyCh"}), \
                 patch("reelcraft.youtube.cli.upload_video_resumable", return_value={"id": "VID_SAVED"}), \
                 patch("reelcraft.youtube.cli.upload_thumbnail", side_effect=RuntimeError("thumb failed")), \
                 redirect_stderr(thumb_err_buf):
                with self.assertRaises(SystemExit) as thumb_ex:
                    publish_main([
                        "upload", "--video", str(fresh_video), "--title", "PartialTest",
                        "--thumbnail", str(thumb), "--yes", "--history-path", str(fresh_hist),
                    ])
            self.assertEqual(thumb_ex.exception.code, 1)
            self.assertIn("thumb failed", thumb_err_buf.getvalue())

            fresh_fp = compute_file_fingerprint(fresh_video)
            saved = find_duplicate_upload(fresh_hist, theme_id=None, edition=None, file_fingerprint=fresh_fp)
            self.assertIsNotNone(saved)
            self.assertEqual(saved["video_id"], "VID_SAVED")
            self.assertFalse(saved["thumbnail_set"])

            # Second upload without --force must be blocked
            err_buf = io.StringIO()
            with patch("reelcraft.youtube.metadata.probe_video_details", return_value={"width": 3840, "height": 2160, "duration": 60.0, "has_audio": True}), \
                 patch("reelcraft.youtube.cli.upload_video_resumable") as mock_up, \
                 redirect_stderr(err_buf):
                with self.assertRaises(SystemExit) as sysex:
                    publish_main([
                        "upload", "--video", str(fresh_video), "--title", "PartialTest",
                        "--yes", "--history-path", str(fresh_hist),
                    ])
            self.assertEqual(sysex.exception.code, 1)
            mock_up.assert_not_called()
            self.assertIn("VID_SAVED", err_buf.getvalue())

            # With --force it proceeds
            with patch("reelcraft.youtube.metadata.probe_video_details", return_value={"width": 3840, "height": 2160, "duration": 60.0, "has_audio": True}), \
                 patch("reelcraft.youtube.cli.get_valid_access_token", return_value=("TOK", {})), \
                 patch("reelcraft.youtube.cli.fetch_authenticated_channel", return_value={"id": "UC1", "title": "MyCh"}), \
                 patch("reelcraft.youtube.cli.upload_video_resumable", return_value={"id": "VID_FORCED"}) as mock_up2:
                publish_main([
                    "upload", "--video", str(fresh_video), "--title", "PartialTest",
                    "--yes", "--force", "--history-path", str(fresh_hist),
                ])
            mock_up2.assert_called_once()


class TestYouTubeBatchAndRenderIntegration(unittest.TestCase):
    def test_staggered_publish_times_and_cross_links(self):
        from datetime import datetime, timezone
        from reelcraft.youtube import (
            append_cross_links_to_description,
            compute_staggered_publish_times,
        )

        ref_now = datetime(2026, 12, 24, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(
            compute_staggered_publish_times("2027-01-01T18:00:00+08:00", 0, 24.0, now_utc=ref_now),
            [],
        )
        times = compute_staggered_publish_times("2027-01-01T18:00:00+08:00", 3, 24.0, now_utc=ref_now)
        self.assertEqual(
            times,
            [
                "2027-01-01T18:00:00+08:00",
                "2027-01-02T18:00:00+08:00",
                "2027-01-03T18:00:00+08:00",
            ],
        )
        with self.assertRaises(ValueError):
            compute_staggered_publish_times("2026-01-01T00:00:00+08:00", 2, 24.0, now_utc=ref_now)
        with self.assertRaises(ValueError):
            compute_staggered_publish_times("2027-01-01T18:00:00+08:00", 2, 0.0, now_utc=ref_now)

        base_desc = "00:00 開場\n這是一段說明\n\n#白馬 #旅遊"
        items = [("short", "電影版", "VID_S"), ("A", "微電影", "VID_A")]
        linked = append_cross_links_to_description(base_desc, "short", items)
        self.assertIn("🎬 本系列其他版本", linked)
        self.assertIn("・微電影：https://youtu.be/VID_A", linked)
        self.assertNotIn("VID_S", linked)
        self.assertLess(linked.index("🎬 本系列其他版本"), linked.index("#白馬 #旅遊"))
        # Idempotent on rerun
        self.assertEqual(append_cross_links_to_description(linked, "short", items), linked)
        # Trims to YouTube 5000-char description limit
        long_desc = "x" * 5000
        self.assertLessEqual(len(append_cross_links_to_description(long_desc, "short", items)), 5000)

    def test_multi_edition_batch_dry_run_and_validation(self):
        from dataclasses import replace
        from reelcraft.cli import _load_theme_project

        orig_proj = _load_theme_project("hakuba_happo_2026")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for k in ("short", "A"):
                (root / f"{orig_proj.editions[k].output_stem}_4K.mp4").write_bytes(b"0" * 2048)
            for spec in orig_proj.thumbnails:
                (root / spec.output_filename).write_bytes(b"\xff\xd8\xff\xe0jpg")
            proj = replace(orig_proj, output_dir=root)

            stdout_buf = io.StringIO()
            with patch("reelcraft.cli._load_theme_project", return_value=proj), \
                 patch(
                     "reelcraft.youtube.metadata.probe_video_details",
                     return_value={"width": 3840, "height": 2160, "duration": 120.0, "has_audio": True},
                 ), \
                 patch("urllib.request.urlopen") as mock_http, \
                 redirect_stdout(stdout_buf):
                publish_main([
                    "upload", "hakuba_happo_2026",
                    "--edition", "short,A",
                    "--publish-at", "2027-05-01T18:00:00+08:00",
                    "--schedule-interval", "24",
                    "--dry-run",
                ])
            mock_http.assert_not_called()
            out = stdout_buf.getvalue()
            self.assertIn("2027-05-01T18:00:00+08:00", out)
            self.assertIn("2027-05-02T18:00:00+08:00", out)
            self.assertIn("--- edition: short ---", out)
            self.assertIn("--- edition: A ---", out)

            # --schedule-interval without --publish-at fails fast
            with patch("reelcraft.cli._load_theme_project", return_value=proj):
                with self.assertRaises(SystemExit) as ex1:
                    publish_main(["upload", "hakuba_happo_2026", "--edition", "short,A", "--schedule-interval", "24"])
                self.assertEqual(ex1.exception.code, 1)

            # Single --video rejected in multi-edition batch mode
            with patch("reelcraft.cli._load_theme_project", return_value=proj):
                with self.assertRaises(SystemExit) as ex2:
                    publish_main(["upload", "hakuba_happo_2026", "--edition", "short,A", "--video", str(root / "x.mp4")])
                self.assertIn("多版本批次上傳", str(ex2.exception.code))

            # Invalid edition key rejected
            with patch("reelcraft.cli._load_theme_project", return_value=proj):
                with self.assertRaises(SystemExit) as ex3:
                    publish_main(["upload", "hakuba_happo_2026", "--edition", "short,MISSING"])
                self.assertNotEqual(ex3.exception.code, 0)

    def test_multi_edition_batch_upload_with_cross_link_and_upfront_dup_guard(self):
        from contextlib import redirect_stderr
        from reelcraft.youtube import publish_rendered_editions, record_upload_step

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            v_short = root / "film_short_4K.mp4"
            v_a = root / "film_a_4K.mp4"
            v_short.write_bytes(b"S" * 1024)
            v_a.write_bytes(b"A" * 1024)
            proj = ThemeProject(
                theme_id="batch_test",
                source_dir=root,
                music_dir=None,
                output_dir=root,
                title_main="Batch Film",
                title_sub="TEST",
                outro_text="2026",
                editions={
                    "short": EditionSpec(name="電影版", output_stem="film_short", clips=[clip("a.mp4", 0.0, 10.0)]),
                    "A": EditionSpec(name="微電影", output_stem="film_a", clips=[clip("b.mp4", 0.0, 10.0)]),
                },
            )
            hist_path = root / "publish_history.json"
            record_upload_step(
                hist_path,
                theme_id="batch_test",
                edition="A",
                file_fingerprint=compute_file_fingerprint(v_a),
                video_path=v_a,
                video_id="VID_DUP_A",
                title="Dup A",
                privacy_status="private",
            )

            # Upfront duplicate guard must block before uploading `short`
            err_buf = io.StringIO()
            with patch(
                "reelcraft.youtube.metadata.probe_video_details",
                return_value={"width": 3840, "height": 2160, "duration": 60.0, "has_audio": True},
            ), patch("reelcraft.youtube.cli.upload_video_resumable") as mock_up, redirect_stderr(err_buf):
                with self.assertRaises(SystemExit) as sysex:
                    publish_rendered_editions(
                        proj,
                        [("short", v_short), ("A", v_a)],
                        assume_yes=True,
                        history_path=hist_path,
                    )
            self.assertEqual(sysex.exception.code, 1)
            mock_up.assert_not_called()
            self.assertIn("VID_DUP_A", err_buf.getvalue())

            # Full batch upload with staggered schedule + cross-link
            fresh_hist = root / "fresh_history.json"
            uploaded_bodies = []
            ids = iter(["VID_SHORT", "VID_A"])

            def _fake_upload(video_path, resource_body, get_token):
                uploaded_bodies.append((Path(video_path).name, resource_body))
                return {"id": next(ids)}

            update_calls = []

            def _fake_update(video_id, get_token, **kwargs):
                update_calls.append((video_id, kwargs))
                return {"id": video_id, "metadata_updated": True}

            with patch(
                "reelcraft.youtube.metadata.probe_video_details",
                return_value={"width": 3840, "height": 2160, "duration": 60.0, "has_audio": True},
            ), patch("reelcraft.youtube.cli.get_valid_access_token", return_value=("TOK", {})), \
                 patch("reelcraft.youtube.cli.fetch_authenticated_channel", return_value={"id": "UC1", "title": "MyCh"}), \
                 patch("reelcraft.youtube.cli.upload_video_resumable", side_effect=_fake_upload), \
                 patch("reelcraft.youtube.cli.update_video_metadata", side_effect=_fake_update):
                results = publish_rendered_editions(
                    proj,
                    [("short", v_short), ("A", v_a)],
                    publish_at="2027-06-01T18:00:00+08:00",
                    schedule_interval=24.0,
                    cross_link=True,
                    assume_yes=True,
                    history_path=fresh_hist,
                )

            self.assertEqual([r["id"] for r in results], ["VID_SHORT", "VID_A"])
            self.assertEqual(uploaded_bodies[0][1]["status"]["privacyStatus"], "private")
            self.assertEqual(uploaded_bodies[0][1]["status"]["publishAt"], "2027-06-01T18:00:00+08:00")
            self.assertEqual(uploaded_bodies[1][1]["status"]["publishAt"], "2027-06-02T18:00:00+08:00")
            self.assertEqual(len(update_calls), 2)
            self.assertIn("https://youtu.be/VID_A", update_calls[0][1]["description"])
            self.assertIn("https://youtu.be/VID_SHORT", update_calls[1][1]["description"])

    def test_run_theme_cli_publish_guards_and_order(self):
        from reelcraft.cli import run_theme_cli

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = ThemeProject(
                theme_id="render_pub_test",
                source_dir=root,
                music_dir=None,
                output_dir=root,
                title_main="Render Pub",
                title_sub="TEST",
                outro_text="2026",
                editions={
                    "short": EditionSpec(name="電影版", output_stem="render_pub_short", clips=[clip("a.mp4", 0.0, 10.0)]),
                },
            )

            # --preview --publish blocked without --allow-preview
            with patch("reelcraft.cli.render_edition") as mock_render:
                with self.assertRaises(SystemExit):
                    run_theme_cli(proj, ["--edition", "short", "--preview", "--publish"])
                mock_render.assert_not_called()

            # --schedule-interval without --publish-at blocked before render
            with patch("reelcraft.cli.render_edition") as mock_render:
                with self.assertRaises(SystemExit):
                    run_theme_cli(proj, ["--edition", "short", "--publish", "--schedule-interval", "12"])
                mock_render.assert_not_called()

            # Thumbnails run BEFORE publish_rendered_editions, and 4K master path is passed (not _720p.mp4 share path)
            call_order = []
            captured_targets = []

            def _fake_render(project, ed_key, **kwargs):
                call_order.append("render")
                return root / "render_pub_short_720p.mp4"

            def _fake_thumbs(project):
                call_order.append("thumbnails")

            def _fake_publish(project, targets, **kwargs):
                call_order.append("publish")
                captured_targets.extend(targets)
                self.assertTrue(kwargs["dry_run"])
                return []

            with patch("reelcraft.cli.render_edition", side_effect=_fake_render), \
                 patch("reelcraft.cli.render_thumbnails", side_effect=_fake_thumbs), \
                 patch("reelcraft.youtube.cli.publish_rendered_editions", side_effect=_fake_publish):
                run_theme_cli(proj, ["--edition", "short", "--thumbnails", "--publish", "--dry-run"])

            self.assertEqual(call_order, ["render", "thumbnails", "publish"])
            self.assertEqual(captured_targets, [("short", root / "render_pub_short_4K.mp4")])

    def test_run_theme_cli_comma_editions_and_publish_passthrough(self):
        from reelcraft.cli import run_theme_cli

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = ThemeProject(
                theme_id="render_multi_pub_test",
                source_dir=root,
                music_dir=None,
                output_dir=root,
                title_main="Render Multi Pub",
                title_sub="TEST",
                outro_text="2026",
                editions={
                    "short": EditionSpec(name="電影版", output_stem="render_multi_short", clips=[clip("a.mp4", 0.0, 10.0)]),
                    "A": EditionSpec(name="微電影", output_stem="render_multi_a", clips=[clip("b.mp4", 0.0, 10.0)]),
                },
            )

            call_order = []
            captured_targets = []
            captured_kwargs = {}

            def _fake_render(project, ed_key, **kwargs):
                call_order.append(f"render:{ed_key}")
                return root / f"{project.editions[ed_key].output_stem}_720p.mp4"

            def _fake_thumbs(project):
                call_order.append("thumbnails")

            def _fake_publish(project, targets, **kwargs):
                call_order.append("publish")
                captured_targets.extend(targets)
                captured_kwargs.update(kwargs)
                return []

            with patch("reelcraft.cli.render_edition", side_effect=_fake_render), \
                 patch("reelcraft.cli.render_thumbnails", side_effect=_fake_thumbs), \
                 patch("reelcraft.youtube.cli.publish_rendered_editions", side_effect=_fake_publish):
                run_theme_cli(
                    proj,
                    [
                        "--edition", "short,A",
                        "--thumbnails",
                        "--publish",
                        "--publish-at", "2027-06-01T18:00:00+08:00",
                        "--schedule-interval", "24",
                        "--playlist", "MyList",
                        "--create-playlist",
                        "--cross-link",
                        "--force",
                        "--yes",
                    ],
                )

            self.assertEqual(call_order, ["render:short", "render:A", "thumbnails", "publish"])
            self.assertEqual(
                captured_targets,
                [
                    ("short", root / "render_multi_short_4K.mp4"),
                    ("A", root / "render_multi_a_4K.mp4"),
                ],
            )
            self.assertTrue(captured_kwargs["create_playlist_flag"])
            self.assertTrue(captured_kwargs["force"])
            self.assertTrue(captured_kwargs["cross_link"])
            self.assertEqual(captured_kwargs["playlist"], "MyList")
            self.assertEqual(captured_kwargs["schedule_interval"], 24.0)
            self.assertTrue(captured_kwargs["assume_yes"])

            # Invalid edition inside comma list must fail before rendering
            with patch("reelcraft.cli.render_edition") as mock_render:
                with self.assertRaises(SystemExit):
                    run_theme_cli(proj, ["--edition", "short,MISSING"])
                mock_render.assert_not_called()


class TestYouTubeReviewFixes(unittest.TestCase):
    def test_uploader_offset_401_refresh_init_401_error_https_deadline_and_update_validation(self):
        from reelcraft.youtube.uploader import _create_resumable_session

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video = root / "clip.mp4"
            video.write_bytes(b"A" * 1024)
            body = {"snippet": {"title": "T"}, "status": {"privacyStatus": "private"}}

            # 1) 503 -> offset query returns 401 -> refresh token -> 308 -> upload completes
            class _503Then401Opener:
                def __init__(self, fail_with_network: bool = False):
                    self.stage = 0
                    self.fail_with_network = fail_with_network

                def open(self, req, timeout=120.0):
                    if req.get_method() == "POST":
                        return _json_response({}, status=200, headers={"Location": "https://upload.example/s1"})
                    self.stage += 1
                    if self.stage == 1:
                        if self.fail_with_network:
                            raise urllib.error.URLError("temp drop")
                        raise _http_error(req.full_url, 503, "unavailable")
                    if self.stage == 2:
                        # Offset query gets 401 on stale token
                        raise _http_error(req.full_url, 401, "expired")
                    if self.stage == 3:
                        # Offset query after refresh returns resume at 0
                        raise _http_error(req.full_url, 308, "", headers={})
                    return _json_response({"id": "VID_AFTER_REFRESH"})

            for net_err in (False, True):
                refresh_calls = []

                def _get_tok(force_refresh=False, _calls=refresh_calls):
                    if force_refresh:
                        _calls.append(True)
                        return "TOK_FRESH"
                    return "TOK_OLD"

                res = upload_video_resumable(
                    video,
                    body,
                    _get_tok,
                    chunk_size=256 * 1024,
                    session_dir=root / f"sess_{int(net_err)}",
                    opener=_503Then401Opener(fail_with_network=net_err),
                    sleep_fn=lambda _: None,
                )
                self.assertEqual(res["id"], "VID_AFTER_REFRESH")
                self.assertEqual(len(refresh_calls), 1)

            # 2) _init_session 401 -> refresh -> 403 quotaExceeded raises structured RuntimeError
            class _Init401ThenQuotaOpener:
                def __init__(self):
                    self.calls = 0

                def open(self, req, timeout=120.0):
                    self.calls += 1
                    if self.calls == 1:
                        raise _http_error(req.full_url, 401, "expired")
                    raise _http_error(req.full_url, 403, '{"error":{"errors":[{"reason":"quotaExceeded"}]}}')

            with self.assertRaises(RuntimeError) as qctx:
                upload_video_resumable(
                    video,
                    body,
                    lambda force_refresh=False: "TOK2" if force_refresh else "TOK1",
                    chunk_size=256 * 1024,
                    session_dir=root / "sess_init_quota",
                    opener=_Init401ThenQuotaOpener(),
                )
            self.assertIn("quotaExceeded", str(qctx.exception))

            # 3) Non-HTTPS upload_uri rejected in _create_resumable_session and discarded in load_session_checkpoint
            class _HttpLocOpener:
                def open(self, req, timeout=120.0):
                    return _json_response({}, status=200, headers={"Location": "http://insecure.example/up"})

            with self.assertRaises(ValueError):
                _create_resumable_session(_HttpLocOpener(), body, 1024, "TOK", 10.0)

            bad_ckpt = session_checkpoint_path(video, root / "sess_bad_uri")
            save_session_checkpoint(
                bad_ckpt,
                upload_uri="http://insecure.example/stale",
                file_fingerprint=compute_file_fingerprint(video),
                metadata_hash=compute_metadata_hash(body),
                video_path=video,
            )
            self.assertIsNone(
                load_session_checkpoint(
                    bad_ckpt,
                    file_fingerprint=compute_file_fingerprint(video),
                    metadata_hash=compute_metadata_hash(body),
                )
            )
            self.assertFalse(bad_ckpt.exists())

        # 4) wait_for_video_processing accounts for HTTP latency via monotonic_fn
        clock_vals = iter([0.0, 12.0])  # Request alone exceeded timeout_sec=10.0
        slept = []

        class _AlwaysProcessingOpener:
            def open(self, req, timeout=30.0):
                return _json_response({"items": [{"id": "V1", "processingDetails": {"processingStatus": "processing"}}]})

        with self.assertRaises(TimeoutError):
            wait_for_video_processing(
                "V1",
                lambda force_refresh=False: "TOK",
                poll_interval=5.0,
                timeout_sec=10.0,
                opener=_AlwaysProcessingOpener(),
                sleep_fn=slept.append,
                monotonic_fn=lambda: next(clock_vals),
            )
        self.assertEqual(slept, [])

        # 5) update_video_metadata validates snippet & privacy before PUT
        put_called = []

        class _ValOpener:
            def open(self, req, timeout=60.0):
                if req.get_method() == "PUT":
                    put_called.append(True)
                return _json_response({
                    "items": [{
                        "id": "V42",
                        "snippet": {"title": "OK", "description": "OK", "tags": ["ok"], "categoryId": "19"},
                        "status": {"privacyStatus": "private"},
                    }]
                })

        tok_fn = lambda force_refresh=False: "TOK"  # noqa: E731
        for bad_kwargs in (
            {"privacy_status": "friends_only"},
            {"title": "X" * 101},
            {"title": "Bad <Title>"},
            {"description": "D" * 5001},
            {"description": "Bad <desc>"},
            {"tags": ["a" * 260, "b" * 260]},
        ):
            with self.assertRaises(ValueError):
                update_video_metadata("V42", tok_fn, opener=_ValOpener(), **bad_kwargs)
        self.assertEqual(put_called, [])

    def test_auth_dir_permissions_https_uris_and_loopback_rejects_bad_state_without_aborting(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shared_dir = root / "shared"
            shared_dir.mkdir(mode=0o755)
            if os.name != "nt":
                os.chmod(shared_dir, 0o755)
            shared_file = shared_dir / "token.json"
            write_secure_json(shared_file, {"ok": True})
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(shared_dir.stat().st_mode), 0o755)
                self.assertEqual(stat.S_IMODE(shared_file.stat().st_mode), 0o600)

            new_dir = root / "brand_new" / "sub"
            new_file = new_dir / "token.json"
            write_secure_json(new_file, {"ok": True})
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(new_dir.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(new_file.stat().st_mode), 0o600)

            http_secret = root / "http_secret.json"
            http_secret.write_text(
                json.dumps({
                    "installed": {
                        "client_id": "cid",
                        "client_secret": "csec",
                        "auth_uri": "http://accounts.example/auth",
                        "token_uri": "https://oauth2.googleapis.com/token",
                    }
                }),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_client_secrets(http_secret)
            with self.assertRaises(ValueError):
                build_authorization_url("CID", "http://127.0.0.1:1/oauth2callback", "S", "C", auth_uri="http://evil.example/a")

        statuses = []
        hit_threads = []

        def fake_browser(auth_url: str):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(auth_url).query)
            redirect_uri = qs["redirect_uri"][0]
            state = qs["state"][0]

            def _hit():
                time.sleep(0.05)
                for q in (
                    "code=BAD&state=WRONG",
                    f"state={state}",
                    f"code=GOOD_CODE&state={state}",
                ):
                    try:
                        with urllib.request.urlopen(f"{redirect_uri}?{q}", timeout=3) as resp:
                            statuses.append(resp.status)
                            resp.read()
                    except urllib.error.HTTPError as err:
                        statuses.append(err.code)
                        err.close()

            t = threading.Thread(target=_hit, daemon=True)
            t.start()
            hit_threads.append(t)

        tok = run_oauth_loopback_flow(
            {"client_id": "CID", "client_secret": "CSEC"},
            timeout_sec=10.0,
            open_browser_fn=fake_browser,
            token_exchange_fn=lambda code, redirect_uri, verifier, cs: {
                "access_token": f"AT_{code}",
                "refresh_token": "RT",
                "expires_in": 3600,
            },
        )
        for t in hit_threads:
            t.join(timeout=3)
        self.assertEqual(statuses, [400, 400, 200])
        self.assertEqual(tok["access_token"], "AT_GOOD_CODE")

    def test_metadata_history_cli_and_cross_link_error_aggregation(self):
        from contextlib import redirect_stderr
        from reelcraft.cli import run_theme_cli
        from reelcraft.youtube import append_cross_links_to_description, load_publish_history, publish_rendered_editions

        # 1) Lowercase 'z' accepted in RFC 3339
        now = datetime(2026, 12, 24, 10, 0, tzinfo=timezone.utc)
        self.assertGreater(validate_rfc3339_future("2026-12-25T10:00:00z", now_utc=now), now)

        # 2) Angle brackets in description rejected
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            vid = root / "film_4K.mp4"
            vid.write_bytes(b"0" * 1024)
            rep = validate_upload_request(
                {
                    "video_path": vid,
                    "thumbnail_path": None,
                    "title": "OK Title",
                    "description": "Arrow -> bad > char",
                    "tags": [],
                    "privacy_status": "private",
                    "publish_at": None,
                },
                probe_fn=lambda _: {"width": 3840, "height": 2160, "duration": 60.0, "has_audio": True},
            )
            self.assertTrue(any("description" in e for e in rep["errors"]))

            # 3) Over-limit cross-link trims body, preserves complete URL and hashtag block, stays idempotent
            items = [("short", "電影版", "VID_S"), ("A", "微電影", "VID_A")]
            long_desc = ("長篇遊記內容 " * 800).strip() + "\n\n#白馬 #旅遊"
            linked = append_cross_links_to_description(long_desc, "short", items)
            self.assertLessEqual(len(linked), 5000)
            self.assertIn("・微電影：https://youtu.be/VID_A", linked)
            self.assertTrue(linked.endswith("#白馬 #旅遊"))
            self.assertEqual(append_cross_links_to_description(linked, "short", items), linked)

            # 4) Corrupt publish_history.json backed up to .bak with warning
            hist_path = root / "publish_history.json"
            hist_path.write_text("{broken json", encoding="utf-8")
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                loaded = load_publish_history(hist_path)
            self.assertEqual(loaded, {"schema_version": 1, "records": {}})
            self.assertTrue((root / "publish_history.json.bak").is_file())
            self.assertIn(".bak", err_buf.getvalue())

            # 5) _cmd_update treats PUBLIC (from draft) case-insensitively
            draft_path = root / "upd_draft.json"
            draft_path.write_text(json.dumps({"privacy_status": "PUBLIC"}), encoding="utf-8")
            out_buf = io.StringIO()
            with patch("builtins.input", return_value="n"), \
                 patch("reelcraft.youtube.cli.update_video_metadata") as mock_upd, \
                 redirect_stdout(out_buf):
                publish_main(["update", "VID_PUB", "--from-draft", str(draft_path)])
            mock_upd.assert_not_called()
            self.assertIn("已取消更新", out_buf.getvalue())

            # 6) cross_link aggregates errors without skipping remaining sibling editions
            v_short = root / "s_4K.mp4"
            v_a = root / "a_4K.mp4"
            v_short.write_bytes(b"S" * 1024)
            v_a.write_bytes(b"A" * 1024)
            proj = ThemeProject(
                theme_id="xl_err_test",
                source_dir=root,
                music_dir=None,
                output_dir=root,
                title_main="XL Film",
                title_sub="TEST",
                outro_text="2026",
                editions={
                    "short": EditionSpec(name="電影版", output_stem="s", clips=[clip("a.mp4", 0.0, 10.0)]),
                    "A": EditionSpec(name="微電影", output_stem="a", clips=[clip("b.mp4", 0.0, 10.0)]),
                },
            )
            attempted = []
            ids = iter(["VID_S1", "VID_A1"])

            def _partial_update(video_id, get_token, **kwargs):
                attempted.append(video_id)
                if video_id == "VID_S1":
                    raise RuntimeError("boom on first")
                return {"id": video_id, "metadata_updated": True}

            xl_err_buf = io.StringIO()
            with patch(
                "reelcraft.youtube.metadata.probe_video_details",
                return_value={"width": 3840, "height": 2160, "duration": 60.0, "has_audio": True},
            ), patch("reelcraft.youtube.cli.get_valid_access_token", return_value=("TOK", {})), \
                 patch("reelcraft.youtube.cli.fetch_authenticated_channel", return_value={"id": "UC1", "title": "MyCh"}), \
                 patch("reelcraft.youtube.cli.upload_video_resumable", side_effect=lambda *a, **k: {"id": next(ids)}), \
                 patch("reelcraft.youtube.cli.update_video_metadata", side_effect=_partial_update), \
                 redirect_stderr(xl_err_buf):
                with self.assertRaises(RuntimeError) as ctx:
                    publish_rendered_editions(
                        proj,
                        [("short", v_short), ("A", v_a)],
                        cross_link=True,
                        assume_yes=True,
                        history_path=root / "xl_hist.json",
                    )
            self.assertEqual(attempted, ["VID_S1", "VID_A1"])
            self.assertIn("VID_S1", str(ctx.exception))
            self.assertIn("boom on first", xl_err_buf.getvalue())

            # 7) --only-thumbnails --publish warns on stderr and skips publish
            warn_buf = io.StringIO()
            with patch("reelcraft.cli.render_thumbnails") as mock_th, \
                 patch("reelcraft.youtube.cli.publish_rendered_editions") as mock_pub, \
                 redirect_stderr(warn_buf):
                run_theme_cli(proj, ["--only-thumbnails", "--publish"])
            mock_th.assert_called_once()
            mock_pub.assert_not_called()
            self.assertIn("--only-thumbnails", warn_buf.getvalue())


if __name__ == "__main__":
    unittest.main()

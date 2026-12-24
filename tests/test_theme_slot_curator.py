import importlib.util
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import theme_slot_curator as curator


def _make_sample_analysis(n_clips: int = 6, is_vertical: bool = False, sheets_count: int = 1) -> dict:
    w, h = (2160, 3840) if is_vertical else (3840, 2160)
    videos = []
    for i in range(1, n_clips + 1):
        videos.append({
            "filename": f"IMG_{5400 + i}.MOV",
            "filepath": f"/tmp/source/IMG_{5400 + i}.MOV",
            "creation_epoch": 1700000000.0 + i * 60.0,
            "creation_time_iso": f"2026-10-30 10:{i:02d}:00",
            "is_hdr": (i % 2 == 1),
            "width": w,
            "height": h,
            "segments": [{
                "candidate_id": i,
                "start": 1.0,
                "end": 4.5,
                "duration": 3.5,
                "lane": "action_focus" if i >= 4 else "scenic_stable",
                "stability_score": 88.0,
                "visual_score": 80.0,
                "composite_score": 84.0,
                "audio_score": 10.0,
            }],
        })
    per = max(1, (n_clips + sheets_count - 1) // sheets_count)
    manifest = []
    for s in range(sheets_count):
        cids = list(range(s * per + 1, min(n_clips, (s + 1) * per) + 1))
        if cids:
            manifest.append({"sheet_file": f"contact_sheet_{s + 1:02d}.jpg", "candidate_ids": cids})
    return {
        "source_dir": "/tmp/source",
        "target_fps": 60,
        "contact_sheets": manifest,
        "videos": videos,
    }


class TestValidationAndGuards(unittest.TestCase):
    def test_ambient_normalization_prevents_500x_explosion(self):
        self.assertEqual(curator.normalize_ambient(None), (None, False))
        self.assertEqual(curator.normalize_ambient(True), (None, False))
        self.assertEqual(curator.normalize_ambient(0), (None, True))
        self.assertEqual(curator.normalize_ambient(-0.5), (None, True))
        self.assertEqual(curator.normalize_ambient(40), (0.40, False))
        self.assertEqual(curator.normalize_ambient(0.01), (0.05, False))
        self.assertEqual(curator.normalize_ambient(0.35), (0.35, False))
        self.assertEqual(curator.normalize_ambient(999), (None, False))
        self.assertEqual(curator.normalize_ambient("loud"), (None, False))

    def test_sanitize_theme_id_blocks_path_traversal(self):
        self.assertEqual(curator.sanitize_theme_id("../../etc/passwd"), "etc_passwd")
        self.assertEqual(curator.sanitize_theme_id("戶隱神社 / 霧雨神木"), "戶隱神社_霧雨神木")
        self.assertEqual(curator.sanitize_theme_id("   "), "custom_theme")

    def test_timeline_safe_zone_defers_intro_caption_and_blocks_outro_caption(self):
        data = _make_sample_analysis(n_clips=6, is_vertical=False)
        inv = curator.load_candidate_inventory(data)
        raw = {
            "title_main": '戶隱 "霧雨" 測試',
            "title_sub": "TOGAKUSHI",
            "outro_text": "NAGANO 2026",
            "slots": [
                {
                    "slot_id": "s1",
                    "slot_name": "霧雨序幕",
                    "slot_transition": "fade",
                    "rationale": "開場",
                    "picks": [
                        # Out-of-order intentionally to verify chronological sort
                        {"candidate_id": 3, "role_note": "隨神門", "caption": None},
                        {"candidate_id": 1, "role_note": "鳥居", "caption": "隨神門  |  GATE"},
                        {"candidate_id": 2, "role_note": "步道", "caption": None},
                        # Duplicate & invalid IDs must be stripped
                        {"candidate_id": 1, "role_note": "重複"},
                        {"candidate_id": 999, "role_note": "不存在"},
                    ],
                },
                {
                    "slot_id": "empty_slot",
                    "slot_name": "全無效槽位",
                    "picks": [{"candidate_id": 888, "role_note": "無效"}],
                },
                {
                    "slot_id": "s2",
                    "slot_name": "職人切麵",
                    "slot_transition": "fadeblack",
                    "rationale": "手作",
                    "picks": [
                        {"candidate_id": 4, "role_note": "桿麵", "recommend_ambient": 40, "caption": "手打蕎麥  |  SOBA"},
                        {"candidate_id": 5, "role_note": "切麵"},
                        {"candidate_id": 6, "role_note": "收尾", "caption": "不該出現在末鏡"},
                    ],
                },
            ],
        }
        norm = curator.validate_and_normalize_curation(raw, inv, format_mode="landscape")
        self.assertEqual(len(norm["slots"]), 2)  # empty_slot dropped

        s1_picks = norm["slots"][0]["picks"]
        self.assertEqual([p["candidate_id"] for p in s1_picks], [1, 2, 3])
        # Clip #1 (0.0-3.5s) and Clip #2 (3.0-6.5s) both start < 5.6s; caption defers to Clip #3 (6.0-9.5s)!
        self.assertIsNone(s1_picks[0]["caption"])
        self.assertIsNone(s1_picks[1]["caption"])
        self.assertEqual(s1_picks[2]["caption"], ("隨神門  |  GATE", 2.7))

        # Deterministic transitions
        self.assertEqual(s1_picks[0]["trans"], "none")
        self.assertEqual(s1_picks[1]["trans"], "fade")

        s2_picks = norm["slots"][1]["picks"]
        self.assertEqual(s2_picks[0]["trans"], "fadeblack")
        self.assertEqual(s2_picks[0]["trans_dur"], 0.8)
        self.assertEqual(s2_picks[0]["ambient"], 0.40)  # 40 normalized to 0.40
        # Consecutive action_focus clips inside slot 2 hard-cut
        self.assertEqual(s2_picks[1]["trans"], "none")
        # Last clip must never carry a caption
        self.assertIsNone(s2_picks[-1]["caption"])

        # Draft Python code compiles and loads a valid ThemeProject
        src = curator.render_draft_project_py("test_trip", Path("/tmp/source"), "landscape", norm, inv)
        compile(src, "<draft>", "exec")
        with tempfile.TemporaryDirectory() as td:
            draft_path = Path(td) / "test_trip_draft.py"
            draft_path.write_text(src, encoding="utf-8")
            spec = importlib.util.spec_from_file_location("test_trip_draft", draft_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.assertEqual(mod.PROJECT.theme_id, "test_trip")
            self.assertEqual(len(mod.PROJECT.editions["short"].clips), 6)


class TestGeminiClientAndBatching(unittest.TestCase):
    def _write_dummy_sheets(self, directory: Path, count: int, add_stale: bool = False):
        for i in range(1, count + 1):
            Image.new("RGB", (640, 360), (40 * (i % 5), 80, 120)).save(directory / f"contact_sheet_{i:02d}.jpg", "JPEG")
        if add_stale:
            Image.new("RGB", (640, 360), (255, 0, 0)).save(directory / "contact_sheet_99.jpg", "JPEG")

    def test_single_batch_uses_header_key_and_ignores_unlisted_stale_jpg(self):
        with tempfile.TemporaryDirectory() as td:
            cs_dir = Path(td)
            self._write_dummy_sheets(cs_dir, count=2, add_stale=True)
            data = _make_sample_analysis(n_clips=4, sheets_count=2)

            captured_reqs = []

            def fake_urlopen(req, timeout=90):
                captured_reqs.append(req)
                payload = {
                    "candidates": [{
                        "content": {
                            "parts": [{
                                "text": "```json\n" + json.dumps({
                                    "title_main": "測試",
                                    "title_sub": "TEST",
                                    "outro_text": "2026",
                                    "slots": [{
                                        "slot_id": "s1",
                                        "slot_name": "開場",
                                        "picks": [{"candidate_id": 1, "role_note": "好鏡頭"}],
                                    }],
                                    "rejected_notable": [{"candidate_id": 2, "reason": "穿幫"}],
                                }) + "\n```"
                            }]
                        }
                    }]
                }
                resp = io.BytesIO(json.dumps(payload).encode("utf-8"))
                resp.__enter__ = lambda s: s
                resp.__exit__ = lambda s, *a: None
                return resp

            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                norm, _ = curator.curate_slots_with_gemini(
                    analysis_data=data,
                    contact_sheet_dir=cs_dir,
                    theme="霧雨神社",
                    format_mode="landscape",
                    target_duration=70.0,
                    api_key="SECRET_TEST_KEY",
                    sleep_fn=lambda _: None,
                )

            self.assertEqual(len(captured_reqs), 1)
            req = captured_reqs[0]
            self.assertNotIn("SECRET_TEST_KEY", req.full_url)
            self.assertEqual(req.get_header("X-goog-api-key"), "SECRET_TEST_KEY")
            body = json.loads(req.data.decode("utf-8"))
            inline_imgs = [p for p in body["contents"][0]["parts"] if "inline_data" in p]
            self.assertEqual(len(inline_imgs), 2)  # stale contact_sheet_99.jpg NOT sent
            self.assertEqual(norm["total_clips"], 1)

    def test_six_sheets_triggers_two_pass_batching_and_retries_429(self):
        with tempfile.TemporaryDirectory() as td:
            cs_dir = Path(td)
            self._write_dummy_sheets(cs_dir, count=6)
            data = _make_sample_analysis(n_clips=12, sheets_count=6)

            call_count = {"n": 0}

            def fake_urlopen(req, timeout=90):
                call_count["n"] += 1
                if call_count["n"] == 1:
                    raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
                body = json.loads(req.data.decode("utf-8"))
                has_images = any("inline_data" in p for p in body["contents"][0]["parts"])
                if has_images:
                    out = {
                        "kept_candidates": [{"candidate_id": 1, "visual_summary": "大景"}],
                        "rejected_candidates": [{"candidate_id": 2, "reason": "重複"}],
                    }
                else:
                    out = {
                        "title_main": "多批測試",
                        "title_sub": "BATCH",
                        "outro_text": "2026",
                        "slots": [{
                            "slot_id": "main",
                            "slot_name": "主景",
                            "picks": [{"candidate_id": 1, "role_note": "精華"}],
                        }],
                        "rejected_notable": [{"candidate_id": 2, "reason": "重複"}],
                    }
                payload = {"candidates": [{"content": {"parts": [{"text": json.dumps(out)}]}}]}
                resp = io.BytesIO(json.dumps(payload).encode("utf-8"))
                resp.__enter__ = lambda s: s
                resp.__exit__ = lambda s, *a: None
                return resp

            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                norm, _ = curator.curate_slots_with_gemini(
                    analysis_data=data,
                    contact_sheet_dir=cs_dir,
                    theme="長途旅程",
                    format_mode="landscape",
                    target_duration=70.0,
                    api_key="KEY123",
                    sleep_fn=lambda _: None,
                )

            # 1 failed 429 + 2 Pass-1 batches (4+2 sheets) + 1 Pass-2 synthesis = 4 calls
            self.assertEqual(call_count["n"], 4)
            self.assertEqual(norm["total_clips"], 1)

    def test_overwrite_guard_protects_non_draft_project_file(self):
        with tempfile.TemporaryDirectory() as td:
            prod_file = Path(td) / "togakushi_2026.py"
            prod_file.write_text("# production", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                curator.guard_output_project_path(prod_file, overwrite=False)
            # Allowed when overwrite=True or when filename ends with _draft.py
            curator.guard_output_project_path(prod_file, overwrite=True)
            draft_file = Path(td) / "togakushi_2026_draft.py"
            draft_file.write_text("# draft", encoding="utf-8")
            curator.guard_output_project_path(draft_file, overwrite=False)

    def test_phase1_theme_fails_fast_without_api_key(self):
        import os
        import subprocess
        import sys

        env = dict(os.environ)
        env.pop("GEMINI_API_KEY", None)
        env["REELCRAFT_ENV_FILE"] = "/nonexistent_dir_should_not_exist/.env"
        res = subprocess.run(
            [
                sys.executable, "auto_highlight_edit.py",
                "--phase", "1",
                "--source", "/nonexistent_dir_should_not_be_scanned",
                "--theme", "霧雨神社與手打蕎麥",
            ],
            capture_output=True, text=True, env=env,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("GEMINI_API_KEY", res.stderr)

    def test_call_gemini_json_none_or_empty_model_uses_default_and_fallback(self):
        requested_urls = []

        def fake_urlopen(req, timeout=90):
            requested_urls.append(req.full_url)
            if len(requested_urls) == 1:
                raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)
            payload = {"candidates": [{"content": {"parts": [{"text": json.dumps({"ok": True})}]}}]}
            resp = io.BytesIO(json.dumps(payload).encode("utf-8"))
            resp.__enter__ = lambda s: s
            resp.__exit__ = lambda s, *a: None
            return resp

        for blank_model in (None, "", "   "):
            requested_urls.clear()
            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                out = curator.call_gemini_json(
                    [{"text": "ping"}],
                    api_key="KEY123",
                    model=blank_model,
                    sleep_fn=lambda _: None,
                )
            self.assertEqual(out, {"ok": True})
            self.assertEqual(len(requested_urls), 2)
            self.assertIn(f"/{curator.DEFAULT_VLM_MODEL}:generateContent", requested_urls[0])
            expected_fb = next(m for m in curator.FALLBACK_VLM_MODELS if m != curator.DEFAULT_VLM_MODEL)
            self.assertIn(f"/{expected_fb}:generateContent", requested_urls[1])

    def test_auto_highlight_edit_theme_uses_default_vlm_model_and_respects_override(self):
        import auto_highlight_edit

        with tempfile.TemporaryDirectory() as td:
            src_dir = Path(td) / "clips"
            src_dir.mkdir()
            json_out = Path(td) / "analysis.json"
            cs_dir = Path(td) / "sheets"

            with patch.object(curator, "resolve_gemini_api_key", return_value="TEST_KEY"), \
                 patch.object(auto_highlight_edit, "run_phase1") as mock_phase1, \
                 patch.object(curator, "run_curation_pipeline") as mock_curate:
                auto_highlight_edit.main([
                    "--phase", "1",
                    "--source", str(src_dir),
                    "--theme", "靜謐古剎",
                    "--json", str(json_out),
                    "--contact-sheet", str(cs_dir),
                ])
                mock_phase1.assert_called_once()
                mock_curate.assert_called_once()
                self.assertEqual(mock_curate.call_args.kwargs["vlm_model"], curator.DEFAULT_VLM_MODEL)

                mock_curate.reset_mock()
                auto_highlight_edit.main([
                    "--phase", "1",
                    "--source", str(src_dir),
                    "--theme", "靜謐古剎",
                    "--vlm-model", "gemini-2.5-pro",
                    "--json", str(json_out),
                    "--contact-sheet", str(cs_dir),
                ])
                self.assertEqual(mock_curate.call_args.kwargs["vlm_model"], "gemini-2.5-pro")

    def test_call_gemini_json_rejects_non_dict_payload(self):
        def fake_urlopen(req, timeout=90):
            payload = {"candidates": [{"content": {"parts": [{"text": json.dumps([1, 2, 3])}]}}]}
            resp = io.BytesIO(json.dumps(payload).encode("utf-8"))
            resp.__enter__ = lambda s: s
            resp.__exit__ = lambda s, *a: None
            return resp

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            with self.assertRaises(RuntimeError) as ctx:
                curator.call_gemini_json([{"text": "ping"}], api_key="KEY", sleep_fn=lambda _: None)
        self.assertIn("非 JSON 物件", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

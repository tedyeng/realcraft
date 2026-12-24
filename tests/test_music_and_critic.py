import io
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from cinematic_render_engine import EditionSpec, ThemeProject, clip
import music_catalog as mc
import theme_slot_curator as curator
import video_critic as vc


class TestMusicCatalogAndPreflight(unittest.TestCase):
    def test_classify_poetic_calm_with_natural_tail(self):
        sr = 8000
        t = np.linspace(0, 30.0, 30 * sr, endpoint=False, dtype=np.float32)
        # Gentle 440Hz + 660Hz chord that softly decays over the last 5 seconds
        env = np.ones_like(t) * 0.12
        decay_idx = int(25.0 * sr)
        env[decay_idx:] *= np.linspace(1.0, 0.002, t.size - decay_idx, dtype=np.float32)
        wave = env * (0.7 * np.sin(2 * math.pi * 440.0 * t) + 0.3 * np.sin(2 * math.pi * 660.0 * t))

        res = mc.classify_bgm_waveform(wave, sr=sr)
        self.assertEqual(res["mood_category"], "poetic_calm")
        self.assertTrue(res["has_natural_tail"])
        self.assertLess(abs(res["second_half_surge_db"]), 2.5)

    def test_classify_detects_second_half_surge_and_energetic_beats(self):
        sr = 8000
        dur = 24
        n = dur * sr
        t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)

        # Case A: Soft first half -> +9dB second half surge
        surge_wave = 0.08 * np.sin(2 * math.pi * 330.0 * t)
        surge_wave[n // 2:] *= 3.2
        res_surge = mc.classify_bgm_waveform(surge_wave, sr=sr)
        self.assertGreaterEqual(res_surge["second_half_surge_db"], 6.0)
        self.assertEqual(res_surge["mood_category"], "epic_cinematic")

        # Case B: Sharp 120 BPM kick-drum pulses (every 0.5s)
        beat_wave = np.zeros(n, dtype=np.float32)
        step = sr // 2
        pulse_len = int(0.06 * sr)
        pt = np.linspace(0, 0.06, pulse_len, endpoint=False, dtype=np.float32)
        kick = 0.85 * np.sin(2 * math.pi * 65.0 * pt) * np.exp(-35.0 * pt)
        for pos in range(0, n - pulse_len, step):
            beat_wave[pos: pos + pulse_len] += kick
        res_beat = mc.classify_bgm_waveform(beat_wave, sr=sr)
        self.assertEqual(res_beat["mood_category"], "energetic_beat")
        self.assertGreaterEqual(res_beat["percussive_flux"], 5.2)

    def test_rank_bgm_candidates_excludes_used_and_prefers_matching_tail(self):
        tracks = [
            {
                "relpath": "used_folder/Lost In Japan 210518.wav",
                "filename": "Lost In Japan 210518.wav",
                "duration": 61.0,
                "natural_end_sec": 60.0,
                "has_natural_tail": True,
                "mood_category": "poetic_calm",
                "second_half_surge_db": 0.0,
                "percussive_flux": 1.5,
                "estimated_bpm": 82.0,
                "mean_db": -14.0,
            },
            {
                "relpath": "piano/Elegant Piano Short.wav",
                "filename": "Elegant Piano Short.wav",
                "duration": 61.8,
                "natural_end_sec": 60.5,
                "has_natural_tail": True,
                "mood_category": "poetic_calm",
                "second_half_surge_db": 1.2,
                "percussive_flux": 1.8,
                "estimated_bpm": 78.0,
                "mean_db": -13.5,
            },
            {
                "relpath": "edm/Heavy Club Beat.wav",
                "filename": "Heavy Club Beat.wav",
                "duration": 62.0,
                "natural_end_sec": 62.0,
                "has_natural_tail": False,
                "mood_category": "energetic_beat",
                "second_half_surge_db": 8.0,
                "percussive_flux": 9.5,
                "estimated_bpm": 128.0,
                "mean_db": -7.5,
            },
        ]
        ranked = mc.rank_bgm_candidates(
            tracks,
            target_mood="poetic_calm",
            target_duration=60.0,
            exclude_tracks=["Lost In Japan"],
        )
        self.assertEqual(len(ranked), 2)
        self.assertEqual(ranked[0]["filename"], "Elegant Piano Short.wav")
        self.assertGreater(ranked[0]["match_score"], ranked[1]["match_score"])

    def test_preflight_warns_on_voice_to_scenic_fade_and_uniform_cadence(self):
        proj = ThemeProject(
            theme_id="unit_preflight",
            source_dir=Path("/nonexistent_source"),
            music_dir=None,
            title_main="預檢測試",
            title_sub="TEST",
            outro_text="2026",
            format_mode="reel",
            editions={
                "short": EditionSpec(
                    name="測試",
                    output_stem="test",
                    clips=[
                        clip("A.MOV", 0.0, 3.0),
                        clip("B.MOV", 0.0, 3.0, trans="fade", ambient=2.2, duck_bgm=True),
                        clip("C.MOV", 0.0, 3.0, trans="fade"),
                        clip("D.MOV", 0.0, 3.0),
                        clip("E.MOV", 0.0, 3.0),
                        clip("F.MOV", 0.0, 3.0),
                    ],
                )
            },
        )
        report = mc.preflight_check_edition(proj, "short")
        types = {f["type"] for f in report["findings"]}
        self.assertIn("uniform_cadence", types)
        self.assertIn("cross_topic_dissolve", types)

    def test_preflight_warns_on_same_file_and_similar_framing_jump_cuts(self):
        import subprocess
        import cv2
        import numpy as np

        # 1. Static same-file jump cut check (gap=0 allowed; gap>=0.25s warned)
        proj_static = ThemeProject(
            theme_id="unit_jump_static",
            source_dir=Path("/nonexistent_source"),
            music_dir=None,
            title_main="跳剪測試",
            title_sub="TEST",
            outro_text="2026",
            format_mode="landscape",
            editions={
                "short": EditionSpec(
                    name="測試",
                    output_stem="jump_static",
                    clips=[
                        clip("A.MOV", 0.0, 3.0),
                        clip("A.MOV", 3.0, 3.0),  # gap=0.0 -> continuous split, no warning
                        clip("A.MOV", 9.0, 3.0),  # gap=3.0 -> must warn same_file_jump_cut
                    ],
                )
            },
        )
        rep_static = mc.preflight_check_edition(proj_static, "short")
        sf_hits = [f for f in rep_static["findings"] if f["type"] == "same_file_jump_cut"]
        self.assertEqual(len(sf_hits), 1)
        self.assertEqual(sf_hits[0]["clip_index"], 3)

        # 2. Synthetic video framing-similarity check (different filenames, same framing vs different framing)
        def write_solid_pattern_mp4(path: Path, frame_bgr: np.ndarray, frames: int = 12):
            h, w = frame_bgr.shape[:2]
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", "12", "-i", "pipe:0",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            assert proc.stdin is not None
            for _ in range(frames):
                proc.stdin.write(frame_bgr.tobytes())
            proc.stdin.close()
            self.assertEqual(proc.wait(), 0)

        with tempfile.TemporaryDirectory() as td:
            src_dir = Path(td)
            rng = np.random.default_rng(7)
            base = np.full((90, 160, 3), 50, dtype=np.uint8)
            for _ in range(25):
                x, y = int(rng.integers(5, 145)), int(rng.integers(5, 75))
                cv2.rectangle(base, (x, y), (x + 12, y + 12), (200, 210, 220), -1)

            cam2 = base.copy()
            # Small foreground change -> still nearly identical framing (SSIM >> 0.72)
            cv2.circle(cam2, (80, 45), 6, (20, 20, 240), -1)

            # Completely different high-contrast vertical stripes
            cam3 = np.zeros((90, 160, 3), dtype=np.uint8)
            for x in range(0, 160, 16):
                cam3[:, x : x + 8] = (240, 240, 240)

            write_solid_pattern_mp4(src_dir / "cam1.mp4", base)
            write_solid_pattern_mp4(src_dir / "cam2.mp4", cam2)
            write_solid_pattern_mp4(src_dir / "cam3.mp4", cam3)

            proj_vis = ThemeProject(
                theme_id="unit_jump_vis",
                source_dir=src_dir,
                music_dir=None,
                title_main="構圖測試",
                title_sub="TEST",
                outro_text="2026",
                format_mode="landscape",
                editions={
                    "short": EditionSpec(
                        name="測試",
                        output_stem="jump_vis",
                        clips=[
                            clip("cam1.mp4", 0.0, 1.0),
                            clip("cam2.mp4", 0.0, 1.0),                      # -> MUST warn similar_framing_jump_cut
                            clip("cam3.mp4", 0.0, 1.0),                      # -> different framing, no warning
                            clip("cam1.mp4", 0.0, 1.0),                      # -> different from cam3, no warning
                            clip("cam2.mp4", 0.0, 1.0, trans="fadeblack"),   # -> fadeblack suppresses warning
                        ],
                    )
                },
            )
            rep_vis = mc.preflight_check_edition(proj_vis, "short")
            sim_hits = [f for f in rep_vis["findings"] if f["type"] == "similar_framing_jump_cut"]
            self.assertEqual([h["clip_index"] for h in sim_hits], [2])


class TestCuratorCrossTopicHardCut(unittest.TestCase):
    def test_default_slot_transition_is_hard_cut_and_scenic_to_action_hard_cuts(self):
        inv = {
            1: {"candidate_id": 1, "filename": "A.MOV", "filepath": "/tmp/A.MOV", "creation_epoch": 100.0, "creation_time_iso": "", "is_hdr": False, "width": 2160, "height": 3840, "start": 0.0, "end": 3.0, "duration": 3.0, "lane": "scenic_stable", "stability_score": 90, "visual_score": 90, "composite_score": 90, "audio_score": 0},
            2: {"candidate_id": 2, "filename": "B.MOV", "filepath": "/tmp/B.MOV", "creation_epoch": 200.0, "creation_time_iso": "", "is_hdr": False, "width": 2160, "height": 3840, "start": 0.0, "end": 3.0, "duration": 3.0, "lane": "audio_moment", "stability_score": 85, "visual_score": 90, "composite_score": 88, "audio_score": 90},
            3: {"candidate_id": 3, "filename": "C.MOV", "filepath": "/tmp/C.MOV", "creation_epoch": 300.0, "creation_time_iso": "", "is_hdr": False, "width": 2160, "height": 3840, "start": 0.0, "end": 3.0, "duration": 3.0, "lane": "scenic_stable", "stability_score": 92, "visual_score": 90, "composite_score": 91, "audio_score": 0},
        }
        raw = {
            "title_main": "硬切測試",
            "slots": [
                {"slot_id": "s1", "slot_name": "開場與對話", "picks": [{"candidate_id": 1}, {"candidate_id": 2}]},
                {"slot_id": "s2", "slot_name": "下一章", "picks": [{"candidate_id": 3}]},
            ],
        }
        norm = curator.validate_and_normalize_curation(raw, inv, format_mode="reel")
        # Scenic -> audio_moment within slot 1 must hard-cut
        self.assertEqual(norm["slots"][0]["picks"][1]["trans"], "none")
        # Default slot 2 boundary (omitted slot_transition) must hard-cut
        self.assertEqual(norm["slots"][1]["picks"][0]["trans"], "none")


class TestVideoCriticLifecycleAndVerification(unittest.TestCase):
    def test_dotenv_parser_and_placeholder_guard(self):
        with tempfile.TemporaryDirectory() as td:
            env_p = Path(td) / ".env"
            env_p.write_text('# comment\nGEMINI_API_KEY="your_gemini_api_key_here"\n', encoding="utf-8")
            with patch.dict("os.environ", {}, clear=False):
                import os as _os
                _os.environ.pop("GEMINI_API_KEY", None)
                self.assertEqual(curator.resolve_gemini_api_key(dotenv_path=env_p), "")
                env_p.write_text('export GEMINI_API_KEY="AIzaSy_REAL_TEST_123" # inline comment\n', encoding="utf-8")
                self.assertEqual(curator.resolve_gemini_api_key(dotenv_path=env_p), "AIzaSy_REAL_TEST_123")

    def test_select_reviewable_video_prefers_preview_or_share_over_4k(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            f_4k = d / "kurashiki_4K.mp4"
            f_720 = d / "kurashiki_720p.mp4"
            f_4k.write_bytes(b"0" * 1024)
            f_720.write_bytes(b"0" * 512)
            self.assertEqual(vc.select_reviewable_video_path(f_4k), f_720)

    def test_review_uploads_polls_reviews_verifies_and_always_deletes_cloud_file(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            vid = d / "sample_PREVIEW.mp4"
            vid.write_bytes(b"FAKE_MP4_BYTES")
            out_dir = d / "tmp"

            proj = ThemeProject(
                theme_id="reel_test",
                source_dir=d,
                music_dir=None,
                title_main="倉敷測試",
                title_sub="TEST",
                outro_text="2026",
                format_mode="reel",
                editions={"short": EditionSpec(name="short", output_stem="sample", clips=[])},
            )

            calls = []

            class DummyResp:
                def __init__(self, body_bytes: bytes, headers=None):
                    self._buf = io.BytesIO(body_bytes)
                    self.headers = headers or {}

                def read(self):
                    return self._buf.read()

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

            def fake_urlopen(req, timeout=90):
                calls.append((req.get_method(), req.full_url, dict(req.header_items())))
                url = req.full_url
                method = req.get_method()
                if method == "POST" and url == vc.GEMINI_UPLOAD_URL:
                    return DummyResp(b"", headers={"X-Goog-Upload-URL": "https://upload.example/session123"})
                if method == "POST" and url == "https://upload.example/session123":
                    return DummyResp(json.dumps({
                        "file": {"name": "files/abc123", "uri": "https://generativelanguage.googleapis.com/v1beta/files/abc123", "state": "PROCESSING"}
                    }).encode("utf-8"))
                if method == "GET" and url.endswith("/files/abc123"):
                    return DummyResp(json.dumps({
                        "file": {"name": "files/abc123", "uri": "https://generativelanguage.googleapis.com/v1beta/files/abc123", "state": "ACTIVE"}
                    }).encode("utf-8"))
                if method == "POST" and ":generateContent" in url:
                    critic_out = {
                        "overall_score": 8.8,
                        "ready_for_4k": False,
                        "summary": "節奏輕快，僅需確認字卡與切點",
                        "strengths": ["首尾白鵝呼應極佳"],
                        "issues": [
                            {
                                "timestamp_sec": 27.0,
                                "category": "overlay_legibility",
                                "severity": "medium",
                                "description": "第三張字卡疑似掉到底部 15%",
                                "suggested_fix": "拉回與前兩張一致高度",
                            }
                        ],
                    }
                    payload = {"candidates": [{"content": {"parts": [{"text": json.dumps(critic_out)}]}}]}
                    return DummyResp(json.dumps(payload).encode("utf-8"))
                if method == "DELETE" and url.endswith("/files/abc123"):
                    return DummyResp(b"{}")
                raise AssertionError(f"Unexpected HTTP call: {method} {url}")

            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                out_json, out_md, verified = vc.review_rendered_video(
                    video_path=vid,
                    title="倉敷測試",
                    format_mode="reel",
                    project=proj,
                    out_dir=out_dir,
                    api_key="SECRET_CRITIC_KEY",
                    sleep_fn=lambda _: None,
                )

            # Verify no API key leaked into URLs and cloud file was deleted at the end
            for _, url, _ in calls:
                self.assertNotIn("SECRET_CRITIC_KEY", url)
            self.assertEqual(calls[-1][0], "DELETE")
            self.assertTrue(calls[-1][1].endswith("/files/abc123"))

            # Verify anti-hallucination local verification note caught fixed caption_y_ratio!
            self.assertTrue(out_json.exists())
            self.assertTrue(out_md.exists())
            self.assertEqual(len(verified["issues"]), 1)
            self.assertIn("caption_y_ratio=0.655", verified["issues"][0]["local_verification"])

    def test_delete_gemini_file_warns_to_stderr_on_failure(self):
        import io
        import urllib.error
        from contextlib import redirect_stderr

        buf = io.StringIO()
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")), \
             redirect_stderr(buf):
            vc.delete_gemini_file("files/test123", api_key="KEY")
        self.assertIn("刪除 Gemini 雲端暫存影片失敗 (files/test123)", buf.getvalue())

    def test_verify_overlay_issue_handles_zero_bar_h(self):
        from reelcraft.models import EditionSpec, ThemeProject

        proj = ThemeProject(
            theme_id="fullbleed_check",
            source_dir=Path("."),
            music_dir=None,
            output_dir=Path("."),
            title_main="橫式滿版測試",
            title_sub="",
            outro_text="",
            format_mode="landscape",
            bar_h=0,
            editions={"short": EditionSpec(name="Short", output_stem="v", clips=[])},
        )
        note = vc.verify_overlay_issue(Path("/nonexistent.mp4"), 5.0, project=proj)
        self.assertIn("bar_h=0", note)
        self.assertNotIn("底部遮幅黑邊內", note)

    def test_preflight_respects_zero_trans_dur_and_preserves_order(self):
        from reelcraft.models import EditionSpec, ThemeProject, clip

        with tempfile.TemporaryDirectory() as td:
            src_dir = Path(td)
            proj = ThemeProject(
                theme_id="pf_order",
                source_dir=src_dir,
                music_dir=None,
                output_dir=src_dir,
                title_main="預檢測試",
                title_sub="",
                outro_text="",
                scene_xfade_sec=0.5,
                editions={
                    "short": EditionSpec(
                        name="Short",
                        output_stem="pf",
                        clips=[
                            clip("a.jpg", 0.0, 3.0),
                            clip("b.jpg", 0.0, 4.0, trans="fade", trans_dur=0.0),
                            clip("c.jpg", 0.0, 2.5, trans="fade"),
                        ],
                    )
                },
            )
            rep = mc.preflight_check_edition(proj, "short")
            # 3.0 + 4.0 - 0.0 + 2.5 - 0.5 = 9.0 (trans_dur=0.0 must NOT fallback to 0.5)
            self.assertAlmostEqual(rep["estimated_duration"], 9.0, places=2)


if __name__ == "__main__":
    unittest.main()

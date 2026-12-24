import unittest
import numpy as np
import cv2

import auto_highlight_edit as ahe


class TestRecallScoringPrimitives(unittest.TestCase):
    def test_smooth_pan_scores_higher_than_random_shake(self):
        n = 20
        # Smooth constant pan: steady border_mag, zero border_jerk
        pan_mags = np.full(n, 0.012, dtype=np.float64)
        pan_jerks = np.zeros(n, dtype=np.float64)
        pan_stab = ahe.compute_recall_camera_stability(pan_mags, pan_jerks)

        # Random camera shake: same magnitude but high border_jerk
        shake_mags = np.full(n, 0.012, dtype=np.float64)
        shake_jerks = np.full(n, 0.018, dtype=np.float64)
        shake_stab = ahe.compute_recall_camera_stability(shake_mags, shake_jerks)

        self.assertGreater(float(np.mean(pan_stab)), 80.0)
        self.assertLess(float(np.mean(shake_stab)), 45.0)
        self.assertGreater(float(np.mean(pan_stab)), float(np.mean(shake_stab)) + 35.0)

    def test_border_static_with_center_motion_triggers_foreground_activity(self):
        h, w = 90, 160
        flow = np.zeros((h, w, 2), dtype=np.float32)
        # Steady border (0 motion), strong localized motion in center ROI (e.g., soba hands)
        flow[25:65, 45:115, 0] = 2.5
        flow[25:65, 45:115, 1] = 0.8

        border_mag, border_jerk, fg_act, border_vec = ahe.compute_flow_border_and_center(
            flow, flow_w=w, prev_border_vec=np.zeros(2, dtype=np.float64)
        )
        self.assertAlmostEqual(border_mag, 0.0, places=5)
        self.assertAlmostEqual(border_jerk, 0.0, places=5)
        self.assertGreater(fg_act, 60.0)
        self.assertAlmostEqual(float(np.linalg.norm(border_vec)), 0.0, places=5)

    def test_shallow_dof_bokeh_scores_higher_than_uniform_blur(self):
        # Create a 240x320 image with sharp checkerboard subject in center tile, smooth bokeh outside
        bokeh = np.full((240, 320), 120, dtype=np.uint8)
        for r in range(60, 120):
            for c in range(80, 160):
                bokeh[r, c] = 220 if ((r // 3 + c // 3) % 2 == 0) else 30

        uniform_blur = cv2.GaussianBlur(bokeh, (15, 15), 4.0)

        bokeh_sharp = ahe.compute_top_quartile_sharpness(bokeh)
        blur_sharp = ahe.compute_top_quartile_sharpness(uniform_blur)
        self.assertGreater(bokeh_sharp, 70.0)
        self.assertGreater(bokeh_sharp, blur_sharp + 25.0)

    def test_exposure_guard_penalizes_overexposed_and_black_frames(self):
        normal = np.full((120, 160), 128, dtype=np.uint8)
        overexposed = np.full((120, 160), 252, dtype=np.uint8)
        black = np.full((120, 160), 4, dtype=np.uint8)

        self.assertAlmostEqual(ahe.compute_exposure_guard(normal), 1.0, places=4)
        self.assertLess(ahe.compute_exposure_guard(overexposed), 0.6)
        self.assertLess(ahe.compute_exposure_guard(black), 0.6)

    def test_align_series_length_handles_short_long_and_empty(self):
        short = ahe.align_series_length(np.array([10.0, 20.0]), 4)
        self.assertEqual(len(short), 4)
        self.assertEqual(short[-1], 20.0)

        trimmed = ahe.align_series_length(np.array([1.0, 2.0, 3.0, 4.0, 5.0]), 3)
        self.assertEqual(len(trimmed), 3)
        self.assertEqual(trimmed[-1], 3.0)

        empty = ahe.align_series_length(np.array([]), 5)
        self.assertEqual(len(empty), 5)
        self.assertTrue(np.all(empty == 0.0))


class TestSelectRecallHighlights(unittest.TestCase):
    def _make_base_arrays(self, duration: float, fps: float = 4.0):
        n = int(round(duration * fps))
        return {
            "camera_stability": np.full(n, 88.0, dtype=np.float64),
            "subject_sharpness": np.full(n, 78.0, dtype=np.float64),
            "exposure_guard": np.ones(n, dtype=np.float64),
            "foreground_activity": np.zeros(n, dtype=np.float64),
            "audio_prominence": np.zeros(n, dtype=np.float64),
            "visual": np.full(n, 40.0, dtype=np.float64),
            "color": np.zeros(n, dtype=np.float64),  # zero saturation (fog/snow)
        }

    def test_static_silent_low_saturation_clip_has_no_false_act_or_aud_labels(self):
        duration = 20.0
        arr = self._make_base_arrays(duration)
        # Tiny sensor noise below activation thresholds
        arr["foreground_activity"][:] = 4.0
        arr["audio_prominence"][:] = 5.0

        picks = ahe.select_recall_highlights(
            duration=duration,
            camera_stability=arr["camera_stability"],
            subject_sharpness=arr["subject_sharpness"],
            exposure_guard=arr["exposure_guard"],
            foreground_activity=arr["foreground_activity"],
            audio_prominence=arr["audio_prominence"],
            visual=arr["visual"],
            color=arr["color"],
            window_sec=3.5,
        )
        self.assertGreaterEqual(len(picks), 2)
        self.assertLessEqual(len(picks), 3)
        # All lanes must be scenic_stable — no false [ACT] or [AUD]
        for p in picks:
            self.assertEqual(p.lane, "scenic_stable")
            self.assertGreaterEqual(p.composite_score, 70.0)  # zero saturation did not penalize

    def test_action_focus_and_audio_moment_are_captured_when_above_threshold(self):
        duration = 24.0
        arr = self._make_base_arrays(duration)
        # Window around 10s-14s has strong soba hand motion
        arr["foreground_activity"][40:56] = 72.0
        # Window around 18s-21.5s has clean acoustic event
        arr["audio_prominence"][72:86] = 68.0

        picks = ahe.select_recall_highlights(
            duration=duration,
            camera_stability=arr["camera_stability"],
            subject_sharpness=arr["subject_sharpness"],
            exposure_guard=arr["exposure_guard"],
            foreground_activity=arr["foreground_activity"],
            audio_prominence=arr["audio_prominence"],
            visual=arr["visual"],
            color=arr["color"],
            window_sec=3.5,
        )
        lanes = {p.lane for p in picks}
        self.assertIn("scenic_stable", lanes)
        self.assertIn("action_focus", lanes)
        self.assertIn("audio_moment", lanes)
        # Segments must be sorted by start and non-overlapping with >= 2.0s gap
        for a, b in zip(picks, picks[1:]):
            self.assertGreaterEqual(b.start, a.end + 1.99)

    def test_head_and_tail_half_second_spikes_are_masked(self):
        duration = 12.0
        arr = self._make_base_arrays(duration)
        # Inject shutter click + shake in first 0.5s (indices 0..1) and last 0.5s (indices 46..47)
        arr["audio_prominence"][0:2] = 98.0
        arr["audio_prominence"][46:48] = 98.0
        arr["camera_stability"][0:2] = 5.0
        arr["camera_stability"][46:48] = 5.0

        picks = ahe.select_recall_highlights(
            duration=duration,
            camera_stability=arr["camera_stability"],
            subject_sharpness=arr["subject_sharpness"],
            exposure_guard=arr["exposure_guard"],
            foreground_activity=arr["foreground_activity"],
            audio_prominence=arr["audio_prominence"],
            visual=arr["visual"],
            color=arr["color"],
            window_sec=3.5,
        )
        self.assertTrue(len(picks) >= 1)
        for p in picks:
            self.assertGreaterEqual(p.start, 0.5)
            self.assertLessEqual(p.end, duration - 0.5 + 1e-6)
            self.assertNotEqual(p.lane, "audio_moment")

    def test_legacy_select_highlights_backward_compatible(self):
        duration = 10.0
        n = 40
        stab = np.full(n, 85.0)
        vis = np.full(n, 70.0)
        sharp = np.full(n, 75.0)
        col = np.full(n, 65.0)
        picks = ahe.select_highlights(duration, stab, vis, sharp, col)
        self.assertEqual(len(picks), 1)
        self.assertEqual(picks[0].lane, "default")
        self.assertEqual(picks[0].audio_score, 0.0)
        self.assertEqual(picks[0].candidate_id, 0)


class TestAudioAndContactSheetHelpers(unittest.TestCase):
    def test_constant_wind_noise_does_not_trigger_audio_prominence(self):
        # Constant loud wind noise (0.35 RMS across entire clip)
        wind = np.full(60, 0.35, dtype=np.float64)
        prom = ahe.compute_audio_prominence_from_rms(wind, fps=4.0)
        self.assertLess(float(np.max(prom)), 5.0)

    def test_distinct_audio_event_triggers_prominence_and_masks_edges(self):
        rms = np.full(60, 0.02, dtype=np.float64)
        # Edge shutter clicks at start and end
        rms[0:2] = 0.40
        rms[58:60] = 0.40
        # Genuine mid-clip acoustic event (e.g. soba chopping / laughter)
        rms[24:32] = 0.18
        prom = ahe.compute_audio_prominence_from_rms(rms, fps=4.0)
        self.assertEqual(float(prom[0]), 0.0)
        self.assertEqual(float(prom[-1]), 0.0)
        self.assertGreater(float(np.mean(prom[24:32])), 80.0)

    def test_vertical_and_landscape_filmstrip_headers_never_overflow(self):
        seg = ahe.SegmentPick(
            start=11.0, end=14.5, duration=3.5,
            stability_score=92.4, visual_score=84.1,
            sharpness_score=84.1, color_score=31.0,
            composite_score=88.9, candidate_id=99, lane="action_focus",
        )
        long_name = "DJI_20261030100822_0015_D.MP4"
        for is_vertical, tile_w in [(True, 160 * 3 + 4), (False, 240 * 3 + 4)]:
            label, font_scale = ahe.format_filmstrip_header_label(99, long_name, seg, is_vertical)
            (tw, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)
            self.assertLess(tw, tile_w - 8, f"Header overflowed for is_vertical={is_vertical}: {tw} >= {tile_w - 8}")

    def test_run_phase1_skips_corrupt_video_and_continues(self):
        import concurrent.futures
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            src_dir = td_path / "src"
            src_dir.mkdir()
            bad_vid = src_dir / "bad.mp4"
            good_vid = src_dir / "good.mp4"
            bad_vid.write_bytes(b"corrupt")
            good_vid.write_bytes(b"valid")
            out_json = td_path / "out.json"

            def fake_analyze(args_tuple):
                vf = args_tuple[0]
                if vf.name == "bad.mp4":
                    raise RuntimeError("corrupt video stream")
                return ahe.VideoAnalysis(
                    filename=vf.name,
                    filepath=str(vf),
                    creation_time_raw="2026-10-01T00:00:00Z",
                    creation_time_iso="2026-10-01 09:00:00",
                    creation_epoch=1790812800.0,
                    duration=5.0,
                    width=1920,
                    height=1080,
                    rotation=0,
                    fps=60.0,
                    codec="hevc",
                    pix_fmt="yuv420p",
                    color_space="bt709",
                    color_transfer="bt709",
                    color_primaries="bt709",
                    is_hdr=False,
                    hdr_label="Rec.709 (SDR)",
                    has_audio=True,
                    segments=[
                        ahe.SegmentPick(
                            start=0.5, end=4.0, duration=3.5,
                            stability_score=90.0, visual_score=80.0,
                            sharpness_score=80.0, color_score=70.0,
                            composite_score=86.0, lane="scenic_stable",
                        )
                    ],
                )

            with patch.object(ahe.concurrent.futures, "ProcessPoolExecutor", concurrent.futures.ThreadPoolExecutor), \
                 patch.object(ahe, "analyze_single_video", side_effect=fake_analyze):
                ahe.run_phase1(src_dir, out_json, recall_pool=True)

            payload = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["total_source_videos"], 1)
            self.assertEqual(payload["videos"][0]["filename"], "good.mp4")


if __name__ == "__main__":
    unittest.main()

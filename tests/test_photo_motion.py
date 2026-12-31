"""Offline unit and integration tests for ReelCraft photo_motion, cache interlace/bwdif, and multi-track preflight."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image, ImageDraw

from reelcraft.cache import (
    BWDIF_FILTER,
    _INTERLACE_MODE_CACHE,
    build_clip_cache_key,
    build_clip_vf,
    build_video_seek_args,
    probe_interlace_mode,
    should_deinterlace,
)
from reelcraft.models import CACHE_SCHEMA_VERSION, EditionSpec, FFMPEG_BIN, ThemeProject, clip
from reelcraft.music import preflight_check_edition
from reelcraft.photo_motion import (
    DetectionBox,
    SafeBox,
    TIER1_MOTIONS,
    build_safe_union_box,
    detect_person_boxes_batch,
    filter_detections,
    interpolate_window_bounds,
    prepare_edition_photo_clips,
    render_photo_motion_frame,
    smoothstep,
    solve_safe_corridor_windows,
    verify_plan_zero_crop,
    window_contains,
)


def _make_border_marker_image(path: Path, size: tuple[int, int]) -> Path:
    """Create a synthetic photo with bright distinct border bars so any crop is trivially detectable."""
    w, h = size
    im = Image.new("RGB", (w, h), (60, 80, 100))
    d = ImageDraw.Draw(im)
    # Top=red, bottom=green, left=blue, right=yellow
    t = max(8, min(w, h) // 30)
    d.rectangle([0, 0, w - 1, t], fill=(255, 0, 0))
    d.rectangle([0, h - 1 - t, w - 1, h - 1], fill=(0, 255, 0))
    d.rectangle([0, 0, t, h - 1], fill=(0, 0, 255))
    d.rectangle([w - 1 - t, 0, w - 1, h - 1], fill=(255, 255, 0))
    # Subtle inner diagonal pattern so motion delta is clearly non-zero
    for i in range(0, w, max(16, w // 12)):
        d.line([(i, t + 4), (max(t + 4, i - h // 3), h - t - 4)], fill=(140, 165, 190), width=4)
    im.save(path, format="JPEG", quality=95)
    return path


class TestPhotoMotionGeometry(unittest.TestCase):
    def test_smoothstep_endpoints_and_monotonic(self):
        self.assertEqual(smoothstep(0.0), 0.0)
        self.assertAlmostEqual(smoothstep(0.5), 0.5, places=6)
        self.assertEqual(smoothstep(1.0), 1.0)
        vals = [smoothstep(i / 20.0) for i in range(21)]
        for a, b in zip(vals, vals[1:]):
            self.assertLessEqual(a, b)
        self.assertEqual(smoothstep(-1.0), 0.0)
        self.assertEqual(smoothstep(2.0), 1.0)

    def test_invalid_safe_boxes_raise(self):
        with self.assertRaises(ValueError):
            build_safe_union_box([], manual_safe_boxes=[(0.5, 0.2, 0.5, 0.8)])
        with self.assertRaises(ValueError):
            build_safe_union_box([], manual_safe_boxes=[(0.1, 0.1, 1.2, 0.8)])
        with self.assertRaises(ValueError):
            build_safe_union_box([], manual_safe_boxes=[(-0.05, 0.1, 0.4, 0.8)])

    def test_box_relative_padding_and_face_only_and_noise_filter(self):
        body = DetectionBox(SafeBox(0.30, 0.30, 0.50, 0.70), kind="body", confidence=0.90)  # bw=0.20, bh=0.40
        face_only = DetectionBox(SafeBox(0.60, 0.40, 0.70, 0.50), kind="face", confidence=0.88)  # bw=0.10, bh=0.10
        low_conf = DetectionBox(SafeBox(0.01, 0.01, 0.20, 0.20), kind="body", confidence=0.30)
        tiny_bg = DetectionBox(SafeBox(0.95, 0.02, 0.965, 0.035), kind="body", confidence=0.95)  # < 2% both dims

        kept = filter_detections([body, face_only, low_conf, tiny_bg])
        self.assertEqual(len(kept), 2)

        u_body = build_safe_union_box([body])
        assert u_body is not None
        self.assertAlmostEqual(u_body.x0, 0.30 - 0.20 * 0.06, places=4)
        self.assertAlmostEqual(u_body.x1, 0.50 + 0.20 * 0.06, places=4)
        self.assertAlmostEqual(u_body.y0, 0.30 - 0.40 * 0.10, places=4)
        self.assertAlmostEqual(u_body.y1, 0.70 + 0.40 * 0.05, places=4)

        u_face = build_safe_union_box([face_only])
        assert u_face is not None
        self.assertAlmostEqual(u_face.x0, 0.60 - 0.10 * 0.18, places=4)
        self.assertAlmostEqual(u_face.x1, 0.70 + 0.10 * 0.18, places=4)
        self.assertAlmostEqual(u_face.y0, 0.40 - 0.10 * 0.25, places=4)
        self.assertAlmostEqual(u_face.y1, 0.50 + 0.10 * 0.35, places=4)

        # Tiny distant passerby alone yields None so landscapes stay Tier 1
        self.assertIsNone(build_safe_union_box([tiny_bg, low_conf]))

    def test_tier1_window_bounds_convex_invariant_3x2_and_4x3(self):
        cases = [
            (4288, 2848, SafeBox(0.05, 0.25, 0.35, 0.80)),  # 3:2 left-edge person
            (4288, 2848, SafeBox(0.60, 0.20, 0.95, 0.78)),  # 3:2 right-edge person
            (4608, 3456, SafeBox(0.20, 0.28, 0.75, 0.75)),  # 4:3 centered group
            (4000, 3000, SafeBox(0.08, 0.40, 0.45, 0.86)),  # 4:3 lower-left person
        ]
        for sw, sh, sb in cases:
            for m in TIER1_MOTIONS:
                plan = solve_safe_corridor_windows(sw, sh, 3840, 2160, safe_box=sb, motion=m, person_safe=True)
                self.assertEqual(plan.tier, "tier1", f"expected tier1 for {(sw, sh, sb, m)}")
                self.assertTrue(verify_plan_zero_crop(plan, samples=(0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)), f"clip fail {(sw, sh, sb, m)}")
                assert plan.safe_union_px is not None
                for p in (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0):
                    win = interpolate_window_bounds(plan.w0, plan.w1, smoothstep(p))
                    self.assertTrue(window_contains(win, plan.safe_union_px, tol=1.5))

    def test_scale_interpolation_bug_vs_window_bounds_regression(self):
        """Prove linear interpolation on scale s curves inward and clips an edge-touching box, while window bounds do not."""
        target_w, target_h = 1000.0, 562.5
        # w0: large window anchored at left edge x0=0, w=1000
        # w1: zoomed window anchored at right edge x1=1000, w=500 -> x0=500
        w0 = (0.0, 0.0, 1000.0, 562.5)
        w1 = (500.0, 0.0, 1000.0, 281.25)
        # Edge-touching box right on the convex hull of x0(t): at t=0.5 linear x0=250.0
        box = (250.0, 0.0, 750.0, 200.0)
        win_mid = interpolate_window_bounds(w0, w1, 0.5)
        self.assertTrue(window_contains(win_mid, box, tol=1e-6))

        # Naive scale interpolation s(0.5) = 0.5*(1.0 + 2.0) = 1.5 -> w = 666.67 (strictly smaller than linear 750.0)
        s0 = target_w / (w0[2] - w0[0])
        s1 = target_w / (w1[2] - w1[0])
        s_mid = 0.5 * (s0 + s1)
        w_naive = target_w / s_mid
        self.assertLess(w_naive, win_mid[2] - win_mid[0])
        # Anchored to same right edge x1=1000, naive window starts at 333.33 -> CLIPS x0=250.0!
        naive_x0 = 1000.0 - w_naive
        self.assertGreater(naive_x0, box[0])

    def test_tier2_fallback_for_tight_4x3_portrait_and_diptych(self):
        # 4:3 tight full-body height > 92% of h_max (= 2592 -> 0.92*2592/3456 = 0.69)
        tight_4x3 = SafeBox(0.30, 0.10, 0.70, 0.90)  # height=0.80 * 3456 = 2764 > 0.92 * 2592
        p_card = solve_safe_corridor_windows(4608, 3456, 3840, 2160, safe_box=tight_4x3, motion="auto", person_safe=True)
        self.assertEqual(p_card.tier, "tier2_card")

        # Portrait 3:4 with person_safe
        p_port = solve_safe_corridor_windows(3000, 4000, 3840, 2160, safe_box=None, motion="auto", person_safe=True)
        self.assertEqual(p_port.tier, "tier2_card")

        # Explicit diptych_mate
        p_dip = solve_safe_corridor_windows(4288, 2848, 3840, 2160, safe_box=None, motion="auto", diptych_mate="/tmp/b.jpg")
        self.assertEqual(p_dip.tier, "tier2_diptych")

    def test_tier1_pan_tilt_travel_capped_and_zero_crop(self):
        cases = [
            (4000, 3000, SafeBox(0.30, 0.32, 0.68, 0.72)),  # 4:3
            (4288, 2848, SafeBox(0.28, 0.30, 0.66, 0.70)),  # 3:2
        ]
        amt = 0.04
        for sw, sh, sb in cases:
            for m in ("pan_lr", "tilt_up", "tilt_down", "drift_diag"):
                plan = solve_safe_corridor_windows(
                    sw, sh, 3840, 2160,
                    safe_box=sb,
                    motion=m,
                    motion_ease="linear",
                    motion_amount=amt,
                    person_safe=True,
                )
                self.assertEqual(plan.tier, "tier1", f"expected tier1 for {(sw, sh, m)}")
                self.assertLessEqual(abs(plan.w1[0] - plan.w0[0]), amt * sw + 1e-2, f"dx exceeded for {(sw, sh, m)}")
                self.assertLessEqual(abs(plan.w1[1] - plan.w0[1]), amt * sh + 1e-2, f"dy exceeded for {(sw, sh, m)}")
                self.assertTrue(verify_plan_zero_crop(plan), f"zero-crop failed for {(sw, sh, m)}")


class TestPhotoMotionRenderAndCache(unittest.TestCase):
    def test_tier2_card_and_diptych_zero_crop_and_breathing_delta(self):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            p1 = _make_border_marker_image(tdir / "left.jpg", (900, 1200))
            p2 = _make_border_marker_image(tdir / "right.jpg", (1200, 900))
            rgb1 = np.asarray(Image.open(p1).convert("RGB"))
            rgb2 = np.asarray(Image.open(p2).convert("RGB"))

            for tw, th in ((640, 360), (1280, 720)):
                plan_card = solve_safe_corridor_windows(900, 1200, tw, th, person_safe=True, card_theme="alpine_slate")
                f0 = render_photo_motion_frame(plan_card, rgb1, 0.0)
                f1 = render_photo_motion_frame(plan_card, rgb1, 1.0)
                self.assertEqual(f0.shape, (th, tw, 3))
                self.assertGreater(float(np.mean(np.abs(f1.astype(np.float32) - f0.astype(np.float32)))), 0.1)
                # Verify all four bright border marker colors remain present in both start and end frames
                for fr in (f0, f1):
                    r, g, b = fr[:, :, 0], fr[:, :, 1], fr[:, :, 2]
                    self.assertGreater(int(np.sum((r > 210) & (g < 50) & (b < 50))), 20, "top red border missing")
                    self.assertGreater(int(np.sum((g > 210) & (r < 50) & (b < 50))), 20, "bottom green border missing")
                    self.assertGreater(int(np.sum((b > 210) & (r < 50) & (g < 50))), 20, "left blue border missing")
                    self.assertGreater(int(np.sum((r > 210) & (g > 210) & (b < 50))), 20, "right yellow border missing")

                plan_dip = solve_safe_corridor_windows(900, 1200, tw, th, diptych_mate=str(p2), card_theme="warm_slate")
                d0 = render_photo_motion_frame(plan_dip, rgb1, 0.0, mate_rgb=rgb2)
                d1 = render_photo_motion_frame(plan_dip, rgb1, 1.0, mate_rgb=rgb2)
                self.assertEqual(d0.shape, (th, tw, 3))
                self.assertGreater(float(np.mean(np.abs(d1.astype(np.float32) - d0.astype(np.float32)))), 0.1)

    def test_atomic_cache_and_prepare_edition_non_repeating_no_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            cache_json = tdir / "person_boxes_cache.json"
            imgs = [_make_border_marker_image(tdir / f"p{i}.jpg", (1600, 1200)) for i in range(4)]

            # First call writes atomically (opencv fallback for speed & determinism)
            det1, eng1 = detect_person_boxes_batch(imgs, cache_path=cache_json, force_engine="opencv_fallback")
            self.assertEqual(eng1, "opencv_fallback")
            self.assertTrue(cache_json.is_file())
            parsed = json.loads(cache_json.read_text(encoding="utf-8"))
            self.assertEqual(len(parsed), 4)

            # Second call hits cache without calling _detect_with_opencv_single
            with mock.patch("reelcraft.photo_motion._detect_with_opencv_single") as m_det:
                det2, eng2 = detect_person_boxes_batch(imgs, cache_path=cache_json, force_engine="opencv_fallback")
                m_det.assert_not_called()
            self.assertEqual(eng2, "opencv_fallback")
            self.assertEqual(set(det1.keys()), set(det2.keys()))

            # prepare_edition_photo_clips runs batch once, avoids repeating adjacent motion, does not mutate input
            orig_clips = [clip(p.name, 0.0, 3.0, person_safe=True, motion="auto") for p in imgs]
            snapshot = [dict(c) for c in orig_clips]
            with mock.patch("reelcraft.photo_motion.detect_person_boxes_batch", wraps=detect_person_boxes_batch) as m_batch:
                prepared = prepare_edition_photo_clips(orig_clips, tdir, target_w=1280, target_h=720, cache_path=cache_json, force_engine="opencv_fallback")
                self.assertEqual(m_batch.call_count, 1)

            self.assertEqual(orig_clips, snapshot)
            resolved_motions = [p["_resolved_motion"] for p in prepared]
            for a, b in zip(resolved_motions, resolved_motions[1:]):
                self.assertNotEqual(a, b)

    def test_cache_key_backward_compat_and_pm_differentiation(self):
        legacy_item = clip("01.MOV", 1.0, 3.0, hdr=True)
        expected_legacy = {
            "v": CACHE_SCHEMA_VERSION,
            "f": "01.MOV", "s": 1.0, "d": 3.0,
            "h": True, "z": False, "bs": 1.0,
            "cd": False, "cu": False, "cl": False, "cr": False,
            "ex": None, "w": 3840, "ht": 2160, "fps": 60,
        }
        expected_hash = hashlib.md5(json.dumps(expected_legacy, sort_keys=True).encode("utf-8")).hexdigest()[:16]
        kd, hk = build_clip_cache_key(legacy_item)
        self.assertEqual(hk, expected_hash)
        self.assertNotIn("pm", kd)
        self.assertNotIn("deint", kd)

        # Adding deint changes hash
        kd_deint, hk_deint = build_clip_cache_key(legacy_item, need_deinterlace=True)
        self.assertTrue(kd_deint["deint"])
        self.assertNotEqual(hk_deint, expected_hash)

        # Active photo_motion differentiates engine, resolved motion, safe_union, and diptych_mate fingerprint
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            p1 = _make_border_marker_image(tdir / "a.jpg", (1200, 900))
            p2 = _make_border_marker_image(tdir / "b.jpg", (1200, 900))
            base_it = clip(str(p1), 0.0, 3.0, person_safe=True, motion="auto")
            base_it["_resolved_motion"] = "push_in"
            base_it["_vision_engine"] = "apple_vision"
            base_it["_resolved_safe_union"] = (0.1, 0.2, 0.5, 0.8)

            it_cv = {**base_it, "_vision_engine": "opencv_fallback"}
            it_pan = {**base_it, "_resolved_motion": "pan_lr"}
            it_su = {**base_it, "_resolved_safe_union": (0.12, 0.2, 0.5, 0.8)}
            it_mate = {**base_it, "diptych_mate": str(p2), "_resolved_diptych_mate": str(p2)}

            _, h_base = build_clip_cache_key(base_it)
            _, h_cv = build_clip_cache_key(it_cv)
            _, h_pan = build_clip_cache_key(it_pan)
            _, h_su = build_clip_cache_key(it_su)
            _, h_mate = build_clip_cache_key(it_mate)

            self.assertEqual(len({h_base, h_cv, h_pan, h_su, h_mate}), 5)

    def test_interlace_probe_cache_bwdif_and_mts_two_stage_seek(self):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            prog = tdir / "prog.mp4"
            inter = tdir / "inter.mts"
            subprocess.run(
                [FFMPEG_BIN, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(prog)],
                check=True,
            )
            subprocess.run(
                [
                    FFMPEG_BIN, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=1",
                    "-vf", "interlace=lowpass=1:scan=tff", "-flags", "+ilme+ildct", "-c:v", "mpeg2video", "-pix_fmt", "yuv420p", str(inter),
                ],
                check=True,
            )

            _INTERLACE_MODE_CACHE.clear()
            with mock.patch("reelcraft.cache.subprocess.run", wraps=subprocess.run) as m_run:
                self.assertEqual(probe_interlace_mode(prog), "progressive")
                self.assertEqual(probe_interlace_mode(prog), "progressive")
                self.assertEqual(m_run.call_count, 1)

            self.assertIn(probe_interlace_mode(inter), {"tt", "tb"})
            self.assertTrue(should_deinterlace(inter, "auto"))
            self.assertFalse(should_deinterlace(inter, "never"))
            self.assertTrue(should_deinterlace(prog, "always"))
            self.assertFalse(should_deinterlace(prog, "auto"))

            it = clip(str(inter), 2.5, 3.0)
            vf_deint = build_clip_vf(it, 640, 360, 30, need_deinterlace=True)
            self.assertTrue(vf_deint.startswith(BWDIF_FILTER))
            vf_prog = build_clip_vf(it, 640, 360, 30, need_deinterlace=False)
            self.assertNotIn("bwdif", vf_prog)

            # Two-stage seek for .mts with start > 0
            seek_mts = build_video_seek_args(inter, 2.5, 3.0, need_deinterlace=True)
            self.assertEqual(seek_mts, ["-ss", "2.000", "-i", str(inter), "-ss", "0.500", "-t", "3.000"])
            seek_mp4 = build_video_seek_args(prog, 2.5, 3.0, need_deinterlace=False)
            self.assertEqual(seek_mp4, ["-ss", "2.500", "-t", "3.000", "-i", str(prog)])

    def test_preflight_person_safe_bar_h_and_multitrack_bgm(self):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            p_img = _make_border_marker_image(tdir / "group.jpg", (1600, 1067))
            m1 = tdir / "t1.wav"
            m2 = tdir / "t2.wav"
            m1.write_bytes(b"0")
            m2.write_bytes(b"0")

            proj = ThemeProject(
                theme_id="pm_test",
                source_dir=tdir,
                music_dir=tdir,
                output_dir=tdir / "out",
                title_main="Test",
                title_sub="Sub",
                outro_text="End",
                format_mode="landscape",
                bar_h=276,
                editions={
                    "short": EditionSpec(
                        name="test",
                        output_stem="pm-test",
                        clips=[clip(p_img.name, 0.0, 3.0, person_safe=True, safe_boxes=[(0.25, 0.12, 0.75, 0.65)])],
                        bgm_tracks=["t1.wav", "t2.wav"],
                        bgm_mode="two_chapter",
                    )
                },
            )
            fake_profiles = [
                {
                    "filename": "t1.wav",
                    "mood_category": "poetic_calm",
                    "duration": 100.0,
                    "natural_end_sec": 98.0,
                    "second_half_surge_db": 1.2,
                    "percussive_flux": 0.1,
                    "sub_bass_ratio": 0.1,
                },
                {
                    "filename": "t2.wav",
                    "mood_category": "energetic_beat",
                    "duration": 120.0,
                    "natural_end_sec": 115.0,
                    "second_half_surge_db": 7.4,
                    "percussive_flux": 0.8,
                    "sub_bass_ratio": 0.7,
                },
            ]
            with mock.patch("reelcraft.music.analyze_bgm_track", side_effect=fake_profiles), mock.patch(
                "reelcraft.photo_motion._detect_with_opencv_single", return_value=[]
            ):
                rep = preflight_check_edition(proj, "short")

            self.assertEqual(len(rep["bgm_profiles"]), 2)
            self.assertEqual(rep["bgm_profile"]["filename"], "t1.wav")
            types = {f["type"] for f in rep["findings"]}
            self.assertIn("bar_h_person_overlap", types)
            self.assertIn("bgm_mood_mismatch", types)
            self.assertIn("bgm_second_half_surge", types)
            self.assertIn("photo_motion_summary", rep)


if __name__ == "__main__":
    unittest.main()

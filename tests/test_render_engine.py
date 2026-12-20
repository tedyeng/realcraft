import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

import auto_highlight_edit
import cinematic_render_engine as engine
import reelcraft.cli as cli
from reelcraft.cache import (
    build_clip_cache_key,
    build_clip_vf,
    get_cached_clip,
    resolve_lut_path,
)
from reelcraft.models import (
    BAR_H,
    CACHE_SCHEMA_VERSION,
    EditionSpec,
    ThemeProject,
    beats,
    clip,
)
from reelcraft.overlays import save_tight_overlay_png
from reelcraft.thumbnails import build_thumbnail_gradient_overlay
from reelcraft.timeline import compute_timeline_plan, format_youtube_chapters
from reelcraft.audio import build_dynamic_audio_filters


def _reference_thumbnail_gradient(width: int, height: int, is_vertical: bool) -> np.ndarray:
    """Original nested-loop pixel formula for regression comparison."""
    arr = np.zeros((height, width, 4), dtype=np.uint8)
    if is_vertical:
        for y in range(height):
            ny = y / height
            a_bot = max(0.0, (ny - 0.54) / 0.46) ** 1.25 * 225
            a_top = max(0.0, (0.24 - ny) / 0.24) ** 1.6 * 110
            a = int(min(228, max(a_bot, a_top)))
            if a > 0:
                arr[y, :, :] = (10, 12, 16, a)
    else:
        for y in range(height):
            ny = y / height
            for x in range(width):
                nx = x / width
                a_bot = max(0.0, (ny - 0.42) / 0.58) ** 1.35 * 195
                a_left = max(0.0, (0.62 - nx) / 0.62) ** 1.6 * 125
                a_top = max(0.0, (0.20 - ny) / 0.20) ** 1.5 * 70
                a = int(min(215, max(a_bot, a_left * 0.85) + a_top * 0.5))
                if a > 0:
                    arr[y, x, :] = (8, 12, 18, a)
    return arr


class TestRenderEngineCore(unittest.TestCase):
    def test_beats_conversion_and_xfade_compensate(self):
        self.assertEqual(beats(4, bpm=120.0), 2.0)
        self.assertEqual(beats(5, bpm=110.0), 2.73)
        self.assertEqual(beats(4, bpm=120.0, xfade_compensate=0.5), 2.5)

    def test_theme_project_defaults_landscape_vs_reel(self):
        ed = EditionSpec(name="Short", output_stem="out", clips=[clip("a.mov", 0.0, 3.0)])
        land = ThemeProject(
            theme_id="t_land",
            source_dir=Path("."),
            title_main="主標",
            title_sub="SUB",
            outro_text="END",
            editions={"short": ed},
            format_mode="landscape",
        )
        reel = ThemeProject(
            theme_id="t_reel",
            source_dir=Path("."),
            title_main="主標",
            title_sub="SUB",
            outro_text="END",
            editions={"short": ed},
            format_mode="reel",
        )
        self.assertFalse(land.is_vertical)
        self.assertEqual((land.target_width, land.target_height), (3840, 2160))
        self.assertEqual(land.bar_h, BAR_H)
        self.assertEqual(land.scene_xfade_sec, 0.5)

        self.assertTrue(reel.is_vertical)
        self.assertEqual((reel.target_width, reel.target_height), (2160, 3840))
        self.assertEqual(reel.bar_h, 0)
        self.assertEqual(reel.scene_xfade_sec, 0.30)

    def test_compute_timeline_plan_blocks_xfade_beat_anchor_and_chapters(self):
        clips = [
            clip("01.mov", 0.0, 4.0, caption=("第一章  |  INTRO", 2.5)),
            clip("02.mov", 0.0, 3.0, trans="none"),  # hard cut -> same block 0
            clip("03.mov", 0.0, 5.0, trans="fade", beat_anchor=12.0, caption=("第二章 手作  |  CRAFT", 3.0)),
            clip("04.mov", 0.0, 4.0, trans="fadeblack", trans_dur=0.8),
        ]
        plan = compute_timeline_plan(
            clips=clips,
            durations=[4.0, 3.0, 5.0, 4.0],
            scene_xfade_sec=0.5,
            default_bgm_start=1.0,
            chapter2_keyword="第二章",
        )
        self.assertEqual(len(plan["blocks"]), 3)
        self.assertEqual(plan["blocks"][0]["clip_indices"], [0, 1])
        self.assertEqual(plan["blocks"][1]["trans"], "fade")
        self.assertEqual(plan["blocks"][2]["trans_dur"], 0.8)

        # Clip #3 starts at 4.0 + 3.0 - 0.5 = 6.5s
        ev3 = plan["clip_events"][2]
        self.assertAlmostEqual(ev3["timeline_start"], 6.5)
        self.assertAlmostEqual(ev3["timeline_end"], 11.5)
        # beat_anchor=12.0 - 6.5 = 5.5
        self.assertAlmostEqual(plan["eff_bgm_start"], 5.5)
        self.assertAlmostEqual(plan["chapter2_start"], 6.5)
        # Total = 4 + 3 + 5 - 0.5 + 4 - 0.8 = 14.7s
        self.assertAlmostEqual(plan["total_dur"], 14.7)
        self.assertEqual(plan["caption_events"], [("第一章  |  INTRO", 0.25, 2.5), ("第二章 手作  |  CRAFT", 6.75, 3.0)])

        # Negative beat_anchor delta clamps safely to 0.0
        plan_clamp = compute_timeline_plan(
            clips=[clip("01.mov", 0.0, 6.0), clip("02.mov", 0.0, 4.0, trans="fade", beat_anchor=2.0)],
            durations=[6.0, 4.0],
            scene_xfade_sec=0.5,
        )
        self.assertEqual(plan_clamp["eff_bgm_start"], 0.0)

        with self.assertRaises(ValueError):
            compute_timeline_plan([], [], 0.5)
        with self.assertRaises(ValueError):
            compute_timeline_plan([clip("a.mov", 0.0, 1.0)], [1.0, 2.0], 0.5)

    def test_build_dynamic_audio_filters_mute_ambient_and_duck(self):
        ed = EditionSpec(
            name="AudioTest",
            output_stem="aud",
            clips=[],
            ambient_volume="0.08",
            bgm_duck_ratio=0.65,
        )
        events = [
            {"timeline_start": 0.0, "timeline_end": 3.0, "item": clip("a.mov", 0, 3, mute=True)},
            {"timeline_start": 3.0, "timeline_end": 7.0, "item": clip("b.mov", 0, 4, ambient=0.40)},
            {"timeline_start": 7.0, "timeline_end": 10.0, "item": clip("c.mov", 0, 3, ambient=0.30, duck_bgm=False)},
        ]
        amb_f, mus_f = build_dynamic_audio_filters(ed, events)
        self.assertIn("volume=0.0:enable='between(t,0.000,3.000)'", amb_f)
        self.assertIn("volume=5.0000:enable='between(t,3.000,7.000)'", amb_f)
        self.assertIn("volume=3.7500:enable='between(t,7.000,10.000)'", amb_f)
        self.assertIn("volume=0.650:enable='between(t,3.000,7.000)'", mus_f)
        self.assertNotIn("7.000,10.000", mus_f)

    def test_build_dynamic_audio_filters_ramped_ducking_and_subtitles(self):
        from reelcraft.overlays import create_dialogue_subtitle_png

        ed = EditionSpec(
            name="RampTest",
            output_stem="ramp",
            clips=[],
            ambient_volume="0.10",
            bgm_duck_ratio=0.22,
            audio_ramp_sec=0.50,
            subtitles=[("他在釣魚啊。", 3.2, 1.8)],
        )
        events = [
            {"timeline_start": 0.0, "timeline_end": 3.0, "item": clip("a.mov", 0, 3, mute=True)},
            {"timeline_start": 3.0, "timeline_end": 7.0, "item": clip("b.mov", 0, 4, ambient=2.40, duck_bgm=True)},
            {"timeline_start": 7.0, "timeline_end": 11.0, "item": clip("c.mov", 0, 4, ambient=3.80, duck_bgm=0.35)},
        ]
        amb_f, mus_f = build_dynamic_audio_filters(ed, events)
        self.assertIn("eval=frame", amb_f)
        self.assertIn("equalizer=", amb_f)
        self.assertIn("acompressor=", amb_f)
        self.assertIn("alimiter=", amb_f)
        self.assertIn("eval=frame", mus_f)
        self.assertIn("0.220", mus_f)
        self.assertIn("0.350", mus_f)

        with tempfile.TemporaryDirectory() as td:
            sub_png = Path(td) / "sub.png"
            ox, oy = create_dialogue_subtitle_png(sub_png, "他在釣魚啊。", bar_h=120, width=1280, height=720)
            self.assertEqual(ox % 2, 0)
            self.assertEqual(oy % 2, 0)
            with Image.open(sub_png) as im:
                self.assertEqual(im.mode, "RGBA")
                self.assertGreater(im.size[0], 40)
                self.assertGreater(im.size[1], 16)

    def test_format_youtube_chapters_rounding_dedup_and_subtitle_strip(self):
        ed = EditionSpec(name="Ch", output_stem="ch", clips=[])
        proj = ThemeProject(
            theme_id="ch",
            source_dir=Path("."),
            title_main="白馬八方池",
            title_sub="HAKUBA",
            outro_text="2026",
            editions={"short": ed},
        )
        caps = [
            ("序幕  |  OPENING", 0.25, 2.0),   # rounds to 00:00 -> deduplicated against title
            ("八方尾根纜車  |  GONDOLA", 12.6, 3.0),  # rounds to 00:13
            ("重複時間碼  |  DUP", 13.4, 2.0),        # rounds to 00:13 -> deduplicated
            ("第一展望台  |  DECK", 65.2, 3.0),       # 01:05
        ]
        chapters = format_youtube_chapters(proj, caps)
        self.assertEqual(chapters, ["00:00 白馬八方池", "00:13 八方尾根纜車", "01:05 第一展望台"])

    def test_save_tight_overlay_png_even_alignment_and_empty_guard(self):
        with tempfile.TemporaryDirectory() as td:
            out_empty = Path(td) / "empty.png"
            blank = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
            ox, oy = save_tight_overlay_png(blank, out_empty, tight=True)
            self.assertEqual((ox, oy), (0, 0))
            with Image.open(out_empty) as im_empty:
                self.assertEqual(im_empty.size, (16, 16))

            out_crop = Path(td) / "crop.png"
            canvas = Image.new("RGBA", (200, 120), (0, 0, 0, 0))
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([31, 25, 81, 61], fill=(255, 255, 255, 255))
            cx, cy = save_tight_overlay_png(canvas, out_crop, pad=5, tight=True)
            self.assertEqual(cx % 2, 0)
            self.assertEqual(cy % 2, 0)
            with Image.open(out_crop) as im_crop:
                cw, ch = im_crop.size
            self.assertEqual(cw % 2, 0)
            self.assertEqual(ch % 2, 0)
            self.assertLess(cw, 200)

    def test_vectorized_thumbnail_gradient_matches_reference_and_is_fast(self):
        for is_vert in (False, True):
            w, h = (90, 160) if is_vert else (160, 90)
            expected = _reference_thumbnail_gradient(w, h, is_vertical=is_vert)
            actual_im = build_thumbnail_gradient_overlay(w, h, is_vertical=is_vert)
            self.assertEqual(actual_im.mode, "RGBA")
            self.assertEqual(actual_im.size, (w, h))
            actual = np.array(actual_im)
            self.assertEqual(actual.dtype, np.uint8)
            max_diff = int(np.max(np.abs(actual.astype(np.int16) - expected.astype(np.int16))))
            self.assertLessEqual(max_diff, 1)

        t0 = time.perf_counter()
        land_im = build_thumbnail_gradient_overlay(1920, 1080, is_vertical=False)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertEqual(land_im.size, (1920, 1080))
        self.assertLess(elapsed_ms, 50.0)

        vert_im = build_thumbnail_gradient_overlay(1080, 1920, is_vertical=True)
        self.assertEqual(vert_im.size, (1080, 1920))

    def test_cache_schema_version_and_cube_lut_support(self):
        c_plain = clip("a.mov", 1.0, 4.0, hdr=True)
        k_dict, h_plain = build_clip_cache_key(c_plain, 3840, 2160, 60)
        self.assertEqual(k_dict["v"], CACHE_SCHEMA_VERSION)
        self.assertNotIn("lut", k_dict)
        vf_plain = build_clip_vf(c_plain, 3840, 2160, 60)
        self.assertNotIn("lut3d", vf_plain)

        with tempfile.TemporaryDirectory() as td:
            lut_file = Path(td) / "sony_slog3.cube"
            lut_file.write_text("TITLE \"Test\"\nLUT_3D_SIZE 2\n", encoding="utf-8")

            resolved = resolve_lut_path(str(lut_file))
            self.assertEqual(resolved, lut_file.resolve())

            k_lut_dict, h_lut = build_clip_cache_key(c_plain, 3840, 2160, 60, lut_path=resolved)
            self.assertIn("lut", k_lut_dict)
            self.assertNotEqual(h_plain, h_lut)

            vf_lut = build_clip_vf(c_plain, 3840, 2160, 60, lut_path=resolved)
            self.assertIn("lut3d=file='", vf_lut)
            self.assertIn(lut_file.name, vf_lut)
            self.assertLess(vf_lut.index("lut3d=file='"), vf_lut.index("format=yuv420p"))

            # Non-HDR 10-bit Log clip must apply lut3d BEFORE format=yuv420p
            c_slog3 = clip("sony.mp4", 0.0, 4.0, hdr=False)
            vf_slog3_plain = build_clip_vf(c_slog3, 3840, 2160, 60)
            self.assertTrue(vf_slog3_plain.startswith("format=yuv420p,"))
            vf_slog3_lut = build_clip_vf(c_slog3, 3840, 2160, 60, lut_path=resolved)
            self.assertIn("lut3d=file='", vf_slog3_lut)
            self.assertLess(vf_slog3_lut.index("lut3d=file='"), vf_slog3_lut.index("format=yuv420p"))

            # Per-clip lut="" overrides project-level default_lut without failing on nonexistent global LUT
            cache_dir = Path(td) / "cache"
            cache_dir.mkdir()
            _, expected_h = build_clip_cache_key(clip("a.mov", 0.0, 3.0, lut=""), 3840, 2160, 60, lut_path=None)
            cached_stub = cache_dir / f"clip_{expected_h}.mov"
            cached_stub.write_bytes(b"x" * 12000)
            with patch("reelcraft.cache.probe_stream_info", return_value=(3.0, True)):
                out_path, out_dur = get_cached_clip(
                    source_dir=Path(td),
                    cache_dir=cache_dir,
                    item=clip("a.mov", 0.0, 3.0, lut=""),
                    default_lut="nonexistent_global_lut.cube",
                )
            self.assertEqual(out_path, cached_stub)
            self.assertEqual(out_dur, 3.0)

            # Fail-fast when specified LUT path does not exist
            with self.assertRaises(FileNotFoundError):
                get_cached_clip(
                    source_dir=Path(td),
                    cache_dir=Path(td) / "cache",
                    item=clip("a.mov", 0.0, 3.0, lut="nonexistent_lut_xyz.cube"),
                )

    def test_backwards_compat_reexports_match_package(self):
        self.assertIs(engine.EditionSpec, EditionSpec)
        self.assertIs(engine.ThemeProject, ThemeProject)
        self.assertIs(engine.beats, beats)
        self.assertIs(engine.clip, clip)
        self.assertIs(engine.compute_timeline_plan, compute_timeline_plan)

    def test_auto_highlight_edit_phase2_delegates_to_render_edition(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            src_dir = td_path / "src"
            src_dir.mkdir()
            (src_dir / "C001.MP4").write_bytes(b"")
            json_path = td_path / "phase1.json"
            json_path.write_text(
                json.dumps({
                    "source_dir": str(src_dir),
                    "target_fps": 60,
                    "videos": [{
                        "filename": "C001.MP4",
                        "filepath": str(src_dir / "C001.MP4"),
                        "is_hdr": True,
                        "segments": [{"start": 1.0, "duration": 3.5}],
                    }],
                }),
                encoding="utf-8",
            )
            out_mp4 = td_path / "out" / "my_highlight.mp4"
            with patch("reelcraft.renderer.render_edition") as mock_render:
                auto_highlight_edit.run_phase2(
                    json_path=json_path,
                    output_path=out_mp4,
                    cinematic=True,
                    title_main="測試之旅",
                    title_sub="TEST",
                    format_mode="reel",
                )
            mock_render.assert_called_once()
            proj_arg, ed_key = mock_render.call_args.args
            self.assertEqual(ed_key, "phase2")
            self.assertEqual(proj_arg.format_mode, "reel")
            self.assertEqual(proj_arg.title_main, "測試之旅")
            self.assertEqual(len(proj_arg.editions["phase2"].clips), 1)
            self.assertTrue(proj_arg.editions["phase2"].clips[0]["hdr"])

    def test_unified_cli_help_and_dispatch(self):
        res = subprocess.run(
            [sys.executable, "-m", "reelcraft", "--help"],
            capture_output=True, text=True,
        )
        self.assertEqual(res.returncode, 0)
        for subcmd in ("scan", "music", "preflight", "render", "review", "gpx"):
            self.assertIn(subcmd, res.stdout)

        with patch("music_catalog.main") as mock_music:
            cli.main(["music", "--query-mood", "poetic_calm"])
            mock_music.assert_called_once_with(["--query-mood", "poetic_calm"])

        with patch("reelcraft.cli.run_theme_cli") as mock_run:
            cli.main(["preflight", "togakushi_2026", "--edition", "short"])
            mock_run.assert_called_once()
            proj_arg, argv_arg = mock_run.call_args.args
            self.assertEqual(proj_arg.theme_id, "togakushi_2026")
            self.assertEqual(argv_arg, ["--preflight", "--edition", "short"])

        res_render_theme_help = subprocess.run(
            [sys.executable, "-m", "reelcraft", "render", "togakushi_2026", "--help"],
            capture_output=True, text=True,
        )
        self.assertEqual(res_render_theme_help.returncode, 0)
        for flag in ("--edition", "--preview", "--review", "--thumbnails"):
            self.assertIn(flag, res_render_theme_help.stdout)

        res_render_help = subprocess.run(
            [sys.executable, "-m", "reelcraft", "render", "--help"],
            capture_output=True, text=True,
        )
        self.assertEqual(res_render_help.returncode, 0)
        self.assertIn("usage: reelcraft render", res_render_help.stdout)

        res_preflight_help = subprocess.run(
            [sys.executable, "-m", "reelcraft", "preflight", "--help"],
            capture_output=True, text=True,
        )
        self.assertEqual(res_preflight_help.returncode, 0)
        self.assertIn("usage: reelcraft preflight", res_preflight_help.stdout)

    def test_render_edition_skips_empty_title_outro_and_zero_dim_overlays(self):
        import reelcraft.renderer as renderer_mod

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            src_dir = td_path / "src"
            src_dir.mkdir()
            out_dir = td_path / "out"
            cached_clip = td_path / "c01.mov"
            cached_clip.write_bytes(b"0" * 16000)

            ed = EditionSpec(name="Plain", output_stem="plain", clips=[clip("C001.MP4", 0.0, 3.5)])
            proj = ThemeProject(
                theme_id="plain_test",
                source_dir=src_dir,
                title_main="",
                title_sub="",
                outro_text="",
                editions={"short": ed},
                music_dir=None,
                output_dir=out_dir,
                intro_dim_alpha=0.0,
                auto_contrast=True,
            )

            recorded_cmds = []

            def fake_subproc(cmd, **kwargs):
                recorded_cmds.append(cmd)
                # Touch the final output file so shutil.move succeeds
                Path(cmd[-1]).write_bytes(b"mp4")
                return subprocess.CompletedProcess(cmd, 0)

            with patch.object(renderer_mod, "get_cached_clip", return_value=(cached_clip, 3.5)), \
                 patch.object(renderer_mod, "subprocess") as mock_subproc, \
                 patch.object(renderer_mod, "create_main_title_png") as mock_title, \
                 patch.object(renderer_mod, "create_outro_png") as mock_outro:
                mock_subproc.run.side_effect = fake_subproc
                renderer_mod.render_edition(proj, "short", keep_cache=True, preview=True)

            mock_title.assert_not_called()
            mock_outro.assert_not_called()
            self.assertGreaterEqual(len(recorded_cmds), 1)
            fc_idx = recorded_cmds[0].index("-filter_complex") + 1
            fc = recorded_cmds[0][fc_idx]
            self.assertNotIn("dim_bg", fc)
            self.assertNotIn("t_anim", fc)
            self.assertNotIn("outro_anim", fc)

    def test_create_main_title_png_localized_scrim_alpha(self):
        from reelcraft.overlays import create_main_title_png

        with tempfile.TemporaryDirectory() as td:
            p_no = Path(td) / "title_no_scrim.png"
            p_sc = Path(td) / "title_scrim.png"
            create_main_title_png(p_no, "狗殷勤 · 平菁街賞櫻", "GOUYINQIN TRAIL", width=720, height=1280, tight_crop=False, scrim_alpha=0.0)
            create_main_title_png(p_sc, "狗殷勤 · 平菁街賞櫻", "GOUYINQIN TRAIL", width=720, height=1280, tight_crop=False, scrim_alpha=0.32)
            with Image.open(p_no) as im_no, Image.open(p_sc) as im_sc:
                a_no = np.array(im_no.convert("RGBA"))[:, :, 3]
                a_sc = np.array(im_sc.convert("RGBA"))[:, :, 3]
            # Localized scrim adds translucent dark pixels across the center title band without filling the top corner
            self.assertGreater(int(np.sum(a_sc > 0)), int(np.sum(a_no > 0)) * 2)
            self.assertEqual(int(a_sc[10, 10]), 0)
            cy = int(1280 * 0.42)
            self.assertGreater(int(np.mean(a_sc[cy - 20 : cy + 20, 200:520])), int(np.mean(a_no[cy - 20 : cy + 20, 200:520])))

    def test_still_image_thumbnail_and_cached_clip_with_absolute_path(self):
        from reelcraft.models import ThumbnailSpec
        from reelcraft.thumbnails import render_thumbnails
        from reelcraft.cache import probe_stream_info

        with tempfile.TemporaryDirectory() as td:
            photo_dir = Path(td) / "photos_ro"
            out_dir = Path(td) / "out"
            cache_dir = Path(td) / "cache"
            photo_dir.mkdir()
            jpg_path = photo_dir / "hero_sakura.jpg"
            im = Image.new("RGB", (640, 420), (210, 175, 190))
            draw = ImageDraw.Draw(im)
            draw.rectangle([120, 80, 520, 320], fill=(245, 220, 232))
            im.save(jpg_path, format="JPEG", quality=92)
            before_files = set(p.name for p in photo_dir.iterdir())

            # 1. Thumbnail from absolute still-image path writes nothing into photo_dir
            proj = ThemeProject(
                theme_id="still_test",
                source_dir=Path(td) / "empty_video_dir",
                title_main="東北關東・追櫻紀",
                title_sub="TEST",
                outro_text="2024",
                output_dir=out_dir,
                editions={"short": EditionSpec(name="S", output_stem="s", clips=[])},
                thumbnails=[
                    ThumbnailSpec(
                        output_filename="thumb_still.jpg",
                        src_file=str(jpg_path),
                        timestamp=0.0,
                        hdr=False,
                        badge="TEST BADGE",
                        main_title="花見山・粉櫻花海",
                        sub_title="測試副標題",
                        en_footer="HANAMIYAMA 2024",
                    )
                ],
            )
            render_thumbnails(proj)
            self.assertTrue((out_dir / "thumb_still.jpg").is_file())
            self.assertEqual(set(p.name for p in photo_dir.iterdir()), before_files)

            # 2. Still-image clip with sub-pixel Ken Burns zoom=True produces stereo silent .mov of exact duration
            c_still = clip(str(jpg_path), 0.0, 1.5, hdr=False, zoom=True)
            c_still_static = clip(str(jpg_path), 0.0, 1.5, hdr=False, zoom=False)
            kd_z, hk_z = build_clip_cache_key(c_still, target_w=320, target_h=180, target_fps=30)
            kd_s, hk_s = build_clip_cache_key(c_still_static, target_w=320, target_h=180, target_fps=30)
            self.assertEqual(kd_z.get("still_mode"), "subpixel_v2")
            self.assertNotEqual(hk_z, hk_s)

            out_mov, actual_dur = get_cached_clip(
                source_dir=Path(td) / "empty_video_dir",
                cache_dir=cache_dir,
                item=c_still,
                target_w=320,
                target_h=180,
                target_fps=30,
            )
            self.assertTrue(out_mov.is_file())
            probed_dur, has_audio = probe_stream_info(out_mov)
            self.assertTrue(has_audio)
            self.assertAlmostEqual(actual_dur, 1.5, delta=0.15)
            self.assertAlmostEqual(probed_dur, 1.5, delta=0.15)
            # Confirm frame-to-frame zoom actually moves smoothly (first != last)
            raw_frames = subprocess.run(
                [
                    "ffmpeg", "-v", "error", "-i", str(out_mov),
                    "-vf", "select='eq(n,0)+eq(n,44)'", "-fps_mode", "passthrough",
                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
                ],
                capture_output=True, check=True,
            ).stdout
            f_bytes = 320 * 180 * 3
            self.assertGreaterEqual(len(raw_frames), f_bytes * 2)
            f0 = np.frombuffer(raw_frames[:f_bytes], dtype=np.uint8)
            f1 = np.frombuffer(raw_frames[f_bytes : f_bytes * 2], dtype=np.uint8)
            self.assertGreater(float(np.mean(np.abs(f1.astype(np.float32) - f0.astype(np.float32)))), 0.2)
            self.assertEqual(set(p.name for p in photo_dir.iterdir()), before_files)
            self.assertEqual(list(cache_dir.glob("still_*.png")), [])

    def test_video_stabilize_reduces_shake_and_isolates_cache_key(self):
        import cv2
        from reelcraft.cache import probe_stream_info

        with tempfile.TemporaryDirectory() as td:
            src_dir = Path(td) / "src"
            cache_dir = Path(td) / "cache"
            src_dir.mkdir()
            shaky_mp4 = src_dir / "shaky.mp4"

            # Build a synthetic high-texture scene with ±6px alternating jitter + stereo audio
            rng = np.random.default_rng(42)
            base_h, base_w = 240, 380
            canvas = np.full((base_h, base_w, 3), 60, dtype=np.uint8)
            for _ in range(90):
                x = int(rng.integers(20, base_w - 20))
                y = int(rng.integers(20, base_h - 20))
                c = tuple(int(v) for v in rng.integers(140, 255, size=3))
                cv2.rectangle(canvas, (x, y), (x + 10, y + 10), c, -1)

            w, h, fps, n_frames = 320, 180, 30, 36
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "pipe:0",
                "-f", "lavfi", "-t", f"{n_frames / fps:.3f}", "-i", "sine=frequency=440:sample_rate=48000",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(shaky_mp4),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            assert proc.stdin is not None
            for i in range(n_frames):
                ox = 30 + (6 if i % 2 == 0 else -6)
                oy = 30 + (5 if (i // 2) % 2 == 0 else -5)
                proc.stdin.write(canvas[oy : oy + h, ox : ox + w].tobytes())
            proc.stdin.close()
            self.assertEqual(proc.wait(), 0)

            c_raw = clip("shaky.mp4", 0.0, 1.2, hdr=False, stabilize=False)
            c_stab = clip("shaky.mp4", 0.0, 1.2, hdr=False, stabilize=True)
            kd_r, hk_r = build_clip_cache_key(c_raw, target_w=w, target_h=h, target_fps=fps)
            kd_s, hk_s = build_clip_cache_key(c_stab, target_w=w, target_h=h, target_fps=fps)
            self.assertNotIn("stab", kd_r)
            self.assertTrue(kd_s.get("stab"))
            self.assertNotEqual(hk_r, hk_s)

            raw_mov, raw_dur = get_cached_clip(src_dir, cache_dir, c_raw, target_w=w, target_h=h, target_fps=fps)
            stab_mov, stab_dur = get_cached_clip(src_dir, cache_dir, c_stab, target_w=w, target_h=h, target_fps=fps)
            self.assertTrue(stab_mov.is_file())
            self.assertEqual(list(cache_dir.glob("*_prestab.mov")), [])
            _, has_audio = probe_stream_info(stab_mov)
            self.assertTrue(has_audio)
            self.assertAlmostEqual(stab_dur, raw_dur, delta=0.12)

            def mean_frame_diff(path: Path) -> float:
                raw_b = subprocess.run(
                    ["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                    capture_output=True, check=True,
                ).stdout
                fsize = w * h
                nf = len(raw_b) // fsize
                arr = np.frombuffer(raw_b[: nf * fsize], dtype=np.uint8).reshape((nf, h, w)).astype(np.float32)
                return float(np.mean(np.abs(np.diff(arr[:, 16:-16, 16:-16], axis=0))))

            self.assertLess(mean_frame_diff(stab_mov), mean_frame_diff(raw_mov) * 0.70)


if __name__ == "__main__":
    unittest.main()

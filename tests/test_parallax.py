import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from PIL import Image

from reelcraft.cache import probe_stream_info
from reelcraft.models import REPO_ROOT, EditionSpec, FFMPEG_BIN, ThemeProject, clip
from reelcraft.parallax import (
    build_parallax_site,
    load_parallax_config,
    main as parallax_main,
    resolve_default_parallax_output,
)
from reelcraft.parallax_assets import (
    build_horizontal_wipe_from_vertical,
    chroma_key_green_to_rgba,
    chroma_key_magenta_to_rgba,
    key_blue_sky_to_rgba,
)
from reelcraft.renderer import render_edition


class ParallaxAssetsAndSiteTests(unittest.TestCase):
    def test_chroma_key_magenta_removes_key_and_preserves_warm_foliage(self):
        rgb = np.full((64, 64, 3), (255, 0, 255), dtype=np.uint8)
        rgb[20:44, 20:44] = (210, 62, 28)  # warm red-orange maple leaf
        rgba = chroma_key_magenta_to_rgba(rgb, min_speck_area=4)

        self.assertEqual(rgba.shape, (64, 64, 4))
        self.assertEqual(int(rgba[2, 2, 3]), 0)
        self.assertEqual(int(rgba[32, 32, 3]), 255)
        self.assertGreater(int(rgba[32, 32, 0]), int(rgba[32, 32, 1]))
        self.assertGreater(int(rgba[32, 32, 1]), int(rgba[32, 32, 2]))

    def test_chroma_key_green_removes_key_and_preserves_pink_sakura(self):
        rgb = np.full((64, 64, 3), (0, 255, 0), dtype=np.uint8)
        rgb[18:46, 18:46] = (242, 188, 206)  # pale pink sakura petal
        rgba = chroma_key_green_to_rgba(rgb, min_speck_area=4)

        self.assertEqual(rgba.shape, (64, 64, 4))
        self.assertEqual(int(rgba[2, 2, 3]), 0)
        self.assertEqual(int(rgba[32, 32, 3]), 255)
        self.assertGreater(int(rgba[32, 32, 0]), int(rgba[32, 32, 1]))
        self.assertGreater(int(rgba[32, 32, 2]), int(rgba[32, 32, 1]))

    def test_key_blue_sky_removes_sky_and_preserves_golden_leaf(self):
        rgb = np.full((64, 64, 3), (64, 118, 196), dtype=np.uint8)
        rgb[16:48, 16:48] = (224, 178, 42)  # sunlit ginkgo gold
        rgba = key_blue_sky_to_rgba(rgb, min_speck_area=4)

        self.assertEqual(rgba.shape, (64, 64, 4))
        self.assertEqual(int(rgba[2, 2, 3]), 0)
        self.assertEqual(int(rgba[32, 32, 3]), 255)

    def test_build_horizontal_wipe_from_vertical_produces_seamless_full_width_band(self):
        vertical = np.zeros((160, 120, 4), dtype=np.uint8)
        vertical[:, 35:85, :3] = (92, 62, 40)
        vertical[:, 35:85, 3] = 255

        horiz = build_horizontal_wipe_from_vertical(vertical, width=320, height=180, band_height=80, blend_px=40)
        self.assertEqual(horiz.shape, (180, 320, 4))
        center_row = horiz[90, :, 3]
        self.assertTrue(np.all(center_row > 220))
        self.assertEqual(int(horiz[5, 160, 3]), 0)

    def test_build_parallax_site_from_hakuba_config_and_hygiene(self):
        cfg_path = REPO_ROOT / "projects" / "hakuba_sanzan_parallax.json"
        cfg = load_parallax_config(cfg_path)
        self.assertEqual(len(cfg["scenes"]), 5)

        with tempfile.TemporaryDirectory() as tmp:
            site_dir = Path(tmp) / "site"
            build_parallax_site(cfg_path, site_dir)

            index_html = (site_dir / "index.html").read_text(encoding="utf-8")
            styles_css = (site_dir / "styles.css").read_text(encoding="utf-8")
            app_js = (site_dir / "app.js").read_text(encoding="utf-8")

            for sc_id in ("scene-1", "scene-2", "scene-3", "scene-4", "scene-5"):
                self.assertIn(f'id="{sc_id}"', index_html)
            self.assertIn("data-jump-p", index_html)
            self.assertIn("PARALLAX_CONFIG", index_html)
            self.assertIn("evaluateWipes", app_js)
            self.assertIn("is-cinema", app_js)
            self.assertIn("body.is-cinema", styles_css)
            self.assertIn("viewport-fit=cover", index_html)
            self.assertIn("--scroll-height-vh: 1100", index_html)
            self.assertIn('<picture class="layer-picture">', index_html)
            self.assertIn('media="(max-width: 900px), (max-height: 540px)"', index_html)
            self.assertIn('srcset="assets/layers/s1-scene-1600.webp"', index_html)
            self.assertIn('loading="lazy"', index_html)
            self.assertIn("overflow-x: clip;", styles_css)
            self.assertIn("108lvh", styles_css)
            self.assertIn("isTouchInput", app_js)
            self.assertIn('id="stage-canvas"', index_html)
            self.assertIn("is-mobile-canvas", styles_css)
            self.assertIn("renderCanvas", app_js)
            self.assertIn("findWipeEscapeTarget", app_js)
            self.assertTrue((site_dir / "assets" / "layers" / "s1-scene-1600.webp").is_file())

            # Enforce design hygiene constraints (zero pure black/white, zero em/en-dashes)
            for content in (index_html, styles_css):
                lower = content.lower()
                self.assertNotIn("#000000", lower)
                self.assertNotIn("#ffffff", lower)
                self.assertNotIn("—", content)
                self.assertNotIn("–", content)

    def test_build_parallax_site_from_hakuba_happo_config_and_hygiene(self):
        cfg_path = REPO_ROOT / "projects" / "hakuba_happo_parallax.json"
        cfg = load_parallax_config(cfg_path)
        self.assertEqual(len(cfg["scenes"]), 5)

        with tempfile.TemporaryDirectory() as tmp:
            site_dir = Path(tmp) / "site"
            build_parallax_site(cfg_path, site_dir)

            index_html = (site_dir / "index.html").read_text(encoding="utf-8")
            styles_css = (site_dir / "styles.css").read_text(encoding="utf-8")

            for sc_id in ("scene-1", "scene-2", "scene-3", "scene-4", "scene-5"):
                self.assertIn(f'id="{sc_id}"', index_html)
            self.assertIn("白馬八方池", index_html)

            for content in (index_html, styles_css):
                lower = content.lower()
                self.assertNotIn("#000000", lower)
                self.assertNotIn("#ffffff", lower)
                self.assertNotIn("—", content)
                self.assertNotIn("–", content)

    def test_parallax_cli_contrast_and_recorder_help(self):
        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "card.png"
            arr = np.full((80, 120, 3), (12, 22, 32), dtype=np.uint8)
            Image.fromarray(arr, mode="RGB").save(img_path)

            buf = io.StringIO()
            with redirect_stdout(buf):
                parallax_main([
                    "contrast",
                    "--image", str(img_path),
                    "--box", "10,10,110,70",
                    "--text-rgb", "244,240,232",
                ])
            parsed = json.loads(buf.getvalue().strip())
            self.assertTrue(parsed["passed"])

        rec_help = subprocess.run(
            ["node", str(REPO_ROOT / "tools" / "record_parallax.mjs"), "--help"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("--resolution", rec_help.stdout)
        self.assertIn("--clean-ui", rec_help.stdout)

    def test_resolve_default_parallax_output(self):
        import os
        from unittest.mock import patch

        site = Path("/tmp/showcase/hakuba-happo-parallax")
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("VIDEO_OUTPUT_DIR", None)
            out_default = resolve_default_parallax_output(site)
            self.assertEqual(out_default, Path.home() / "Movies" / "hakuba-happo-parallax_4k.mp4")

            out_cfg = resolve_default_parallax_output(
                site, config={"project_id": "hakuba_happo_parallax"}, resolution="1080p"
            )
            self.assertEqual(out_cfg, Path.home() / "Movies" / "hakuba_happo_parallax_1080p.mp4")

            out_prev = resolve_default_parallax_output(
                site, config={"project_id": "hakuba_happo_parallax"}, resolution="720p", preview=True
            )
            self.assertEqual(out_prev, Path.home() / "Movies" / "hakuba_happo_parallax_PREVIEW.mp4")

        with patch.dict(os.environ, {"VIDEO_OUTPUT_DIR": "/tmp/custom_movies"}):
            out_env = resolve_default_parallax_output(site)
            self.assertEqual(out_env, Path("/tmp/custom_movies/hakuba-happo-parallax_4k.mp4"))

            out_cli = resolve_default_parallax_output(site, output_dir=Path("/tmp/cli_movies"))
            self.assertEqual(out_cli, Path("/tmp/cli_movies/hakuba-happo-parallax_4k.mp4"))

    def test_parallax_cli_key_supports_green_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            src_png = Path(tmp) / "sakura_green.png"
            out_png = Path(tmp) / "sakura_keyed.png"
            rgb = np.full((64, 64, 3), (0, 255, 0), dtype=np.uint8)
            rgb[16:48, 16:48] = (242, 188, 206)
            Image.fromarray(rgb, mode="RGB").save(src_png)

            buf = io.StringIO()
            with redirect_stdout(buf):
                parallax_main([
                    "key",
                    "--src", str(src_png),
                    "--out", str(out_png),
                    "--mode", "green",
                    "--width", "64",
                    "--height", "64",
                ])
            self.assertTrue(out_png.is_file())
            with Image.open(out_png) as keyed:
                arr = np.asarray(keyed.convert("RGBA"))
            self.assertEqual(int(arr[2, 2, 3]), 0)
            self.assertEqual(int(arr[32, 32, 3]), 255)

    def test_showcase_app_js_matches_parallax_template(self):
        tmpl_js = (REPO_ROOT / "reelcraft" / "parallax_template" / "app.js").read_text(encoding="utf-8")
        showcase_root = REPO_ROOT / "showcase"
        found = sorted(showcase_root.glob("*-parallax/app.js"))
        self.assertGreaterEqual(len(found), 3)
        for app_path in found:
            self.assertEqual(
                app_path.read_text(encoding="utf-8"),
                tmpl_js,
                f"{app_path.relative_to(REPO_ROOT)} drifted from reelcraft/parallax_template/app.js",
            )


class CustomIntroIntegrationTests(unittest.TestCase):
    def _make_synth_clip(self, out_path: Path, dur: float, with_audio: bool, size: str = "1280x720") -> None:
        cmd = [
            FFMPEG_BIN, "-y", "-v", "error",
            "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration={dur:.2f}",
        ]
        if with_audio:
            cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={dur:.2f}"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p"]
        if with_audio:
            cmd += ["-c:a", "aac", "-b:a", "128k"]
        else:
            cmd += ["-an"]
        cmd.append(str(out_path))
        subprocess.run(cmd, check=True)

    def test_render_edition_prepends_custom_intro_video_silent_and_with_audio(self):
        for intro_has_audio in (False, True):
            with self.subTest(intro_has_audio=intro_has_audio):
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_dir = Path(tmp)
                    src_dir = tmp_dir / "src"
                    out_dir = tmp_dir / "out"
                    src_dir.mkdir()
                    out_dir.mkdir()

                    main_clip = src_dir / "clip01.mp4"
                    intro_clip = tmp_dir / "intro.mp4"
                    self._make_synth_clip(main_clip, dur=1.5, with_audio=True)
                    self._make_synth_clip(intro_clip, dur=1.2, with_audio=intro_has_audio)

                    ed = EditionSpec(
                        name="Test Intro Edition",
                        output_stem="test_intro",
                        clips=[clip("clip01.mp4", 0.0, 1.5)],
                        custom_intro_video=intro_clip,
                        custom_intro_trans="fadeblack",
                        custom_intro_trans_dur=0.40,
                    )
                    proj = ThemeProject(
                        theme_id="test_intro",
                        source_dir=src_dir,
                        output_dir=out_dir,
                        music_dir=None,
                        title_main="測試片頭",
                        title_sub="2.5D Intro",
                        outro_text="",
                        outro_dur_sec=0.0,
                        bar_h=0,
                        editions={"short": ed},
                    )
                    rendered = render_edition(proj, "short", keep_cache=False, preview=True, sync_doc=False)
                    self.assertTrue(rendered.exists())
                    dur, has_audio = probe_stream_info(rendered)
                    self.assertTrue(has_audio)
                    # 1.2s + 1.5s - 0.4s xfade = 2.3s
                    self.assertAlmostEqual(dur, 2.3, delta=0.35)


if __name__ == "__main__":
    unittest.main()

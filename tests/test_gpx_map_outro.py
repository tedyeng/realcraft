import json
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta, timezone
from pathlib import Path

import numpy as np

import gpx_map_outro as gpx_mod
from gpx_map_outro import (
    BUILTIN_PRESETS,
    GpxLandmark,
    GpxOutroConfig,
    build_static_overlays,
    parse_and_resample_gpx,
)


def _write_synthetic_gpx(path: Path) -> None:
    """Create a valid Garmin GPX file with 20 trackpoints (~1.5 km loop, HR, CAD, ELE)."""
    pts = []
    # Small loop around (35.68, 139.75) with one cad=0 pause point
    coords = [
        (35.6800, 139.7500, 20.0, 145, 172),
        (35.6805, 139.7510, 22.0, 148, 174),
        (35.6810, 139.7520, 25.0, 150, 175),
        (35.6815, 139.7530, 27.0, 152, 0),    # pause point (cad == 0)
        (35.6820, 139.7535, 30.0, 154, 176),
        (35.6825, 139.7530, 33.0, 155, 176),
        (35.6830, 139.7520, 35.0, 156, 178),
        (35.6825, 139.7510, 32.0, 154, 175),
        (35.6818, 139.7502, 28.0, 151, 174),
        (35.6810, 139.7498, 25.0, 149, 173),
        (35.6804, 139.7499, 22.0, 147, 172),
        (35.68005, 139.75002, 20.5, 146, 170),  # < 30m from start -> auto-closes
    ]
    for i, (lat, lon, ele, hr, cad) in enumerate(coords):
        sec = i * 25
        mm, ss = divmod(sec, 60)
        pts.append(
            f"""      <trkpt lat="{lat}" lon="{lon}">
        <ele>{ele}</ele>
        <time>2026-11-10T01:{mm:02d}:{ss:02d}Z</time>
        <extensions>
          <ns3:TrackPointExtension>
            <ns3:hr>{hr}</ns3:hr>
            <ns3:cad>{cad}</ns3:cad>
          </ns3:TrackPointExtension>
        </extensions>
      </trkpt>"""
        )

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<gpx version="1.1" creator="ReelCraftTest"\n'
        '     xmlns="http://www.topografix.com/GPX/1/1"\n'
        '     xmlns:ns3="http://www.garmin.com/xmlschemas/TrackPointExtension/v1">\n'
        "  <trk><name>Test Loop</name><trkseg>\n"
        + "\n".join(pts)
        + "\n  </trkseg></trk>\n</gpx>\n"
    )
    path.write_text(xml, encoding="utf-8")


class TestGpxMapOutro(unittest.TestCase):
    def test_no_hardcoded_personal_path_remains(self):
        src = Path(gpx_mod.__file__).read_text(encoding="utf-8")
        self.assertNotIn("/Users/tedyeng", src)
        self.assertFalse(hasattr(gpx_mod, "DEFAULT_GPX"))

    def test_builtin_presets_and_json_config_loading(self):
        self.assertIn("imperial_palace", BUILTIN_PRESETS)
        self.assertIn("neihu_heart", BUILTIN_PRESETS)
        self.assertEqual(BUILTIN_PRESETS["imperial_palace"].tz_offset_hours, 9)
        self.assertEqual(BUILTIN_PRESETS["imperial_palace"].metrics_mode, "run")
        self.assertEqual(BUILTIN_PRESETS["neihu_heart"].tz_offset_hours, 8)
        self.assertEqual(BUILTIN_PRESETS["neihu_heart"].metrics_mode, "hike")

        custom_dict = {
            "preset_id": "mount_takao",
            "eyebrow": "MOUNT TAKAO TRAIL",
            "title": "高尾山 · 縱走軌跡",
            "subtitle": "INARIYAMA RIDGE  |  SUMMIT 599M",
            "start_badge": "TRAILHEAD",
            "start_name": "高尾山口駅",
            "start_align": "left",
            "zoom": 14,
            "tz_offset_hours": 9,
            "tz_label": "JST",
            "metrics_mode": "hike",
            "badge_text": "TAKAO SUMMIT COMPLETED",
            "outro_text": "MOUNT TAKAO, TOKYO  ·  2026",
            "landmarks": [
                {"lat": 35.625, "lon": 139.243, "label": "高尾山頂 599m", "ox": 0, "oy": -40, "align": "center"}
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "takao.json"
            cfg_path.write_text(json.dumps(custom_dict, ensure_ascii=False), encoding="utf-8")
            cfg = GpxOutroConfig.from_json(cfg_path)

        self.assertEqual(cfg.preset_id, "mount_takao")
        self.assertEqual(cfg.zoom, 14)
        self.assertEqual(cfg.hold_sec, gpx_mod.HOLD_SEC)
        self.assertEqual(len(cfg.landmarks), 1)
        self.assertIsInstance(cfg.landmarks[0], GpxLandmark)
        self.assertEqual(cfg.landmarks[0].label, "高尾山頂 599m")

        hakuba_json = Path(__file__).resolve().parent.parent / "projects" / "hakuba_happo_2026_gpx.json"
        hakuba_cfg = GpxOutroConfig.from_json(hakuba_json)
        self.assertEqual(hakuba_cfg.preset_id, "hakuba_happo_2026")
        self.assertEqual(hakuba_cfg.hold_sec, 8.0)
        self.assertEqual(hakuba_cfg.bar_h, 276)
        self.assertEqual(hakuba_cfg.metrics_mode, "hike")
        self.assertEqual(hakuba_cfg.tz_offset_hours, 9)
        self.assertEqual(len(hakuba_cfg.landmarks), 4)

        bad_dict = dict(custom_dict, metrics_mode="swim")
        with self.assertRaises(ValueError):
            GpxOutroConfig.from_dict(bad_dict)

    def test_parse_and_resample_gpx_stats_and_timezone(self):
        with tempfile.TemporaryDirectory() as td:
            gpx_path = Path(td) / "test.gpx"
            _write_synthetic_gpx(gpx_path)

            summary_jst = parse_and_resample_gpx(gpx_path, n_samples=60, tz_offset_hours=9)
            summary_cst = parse_and_resample_gpx(gpx_path, n_samples=60, tz_offset_hours=8)

            self.assertEqual(summary_jst.points_resampled.shape, (60, 2))
            self.assertEqual(summary_jst.cum_dist_km.shape, (60,))
            self.assertGreater(summary_jst.dist_km, 0.8)
            self.assertAlmostEqual(summary_jst.elapsed_sec, 11 * 25.0)
            # One cad=0 segment (25s) excluded from moving_sec
            self.assertAlmostEqual(summary_jst.moving_sec, 10 * 25.0)
            self.assertGreater(summary_jst.elev_gain_m, 0.0)
            self.assertEqual(summary_jst.max_ele_m, 35.0)
            self.assertGreater(summary_jst.avg_hr, 145.0)
            # Loop closed back near start
            self.assertAlmostEqual(summary_jst.points_resampled[-1, 0], summary_jst.points_resampled[0, 0], places=4)

            # Timezone verification: 01:00Z -> 10:00 JST (+9) vs 09:00 CST (+8)
            self.assertEqual(summary_jst.start_local.utcoffset(), timedelta(hours=9))
            self.assertEqual(summary_jst.start_local.hour, 10)
            self.assertEqual(summary_jst.start_jst.hour, 10)
            self.assertEqual(summary_cst.start_local.utcoffset(), timedelta(hours=8))
            self.assertEqual(summary_cst.start_local.hour, 9)

    def test_build_static_overlays_with_custom_config_offline(self):
        with tempfile.TemporaryDirectory() as td:
            gpx_path = Path(td) / "test.gpx"
            _write_synthetic_gpx(gpx_path)
            summary = parse_and_resample_gpx(gpx_path, n_samples=40, tz_offset_hours=8)
            pts_xy = np.column_stack([
                np.linspace(1800.0, 2900.0, 40),
                np.linspace(600.0, 1400.0, 40),
            ]).astype(np.float32)

            cfg = GpxOutroConfig(
                preset_id="custom_hike",
                eyebrow="CUSTOM RIDGE",
                title="自訂山徑 · 軌跡",
                subtitle="CUSTOM SUBTITLE",
                start_badge="START",
                start_name="登山口",
                start_align="left",
                tz_offset_hours=8,
                tz_label="CST",
                metrics_mode="hike",
                landmarks=[GpxLandmark(35.682, 139.752, "三角點", 20, -20, "left")],
            )
            base_rgba, stats_rgba, outro_rgba = build_static_overlays(
                summary,
                pts_xy,
                lambda lat, lon: (2400.0, 1000.0),
                config=cfg,
            )
            self.assertEqual(base_rgba.shape, (2160, 3840, 4))
            self.assertEqual(stats_rgba.shape, (2160, 3840, 4))
            self.assertEqual(outro_rgba.shape, (2160, 3840, 4))
            self.assertGreater(int(base_rgba[:, :, 3].max()), 0)
            self.assertGreater(int(stats_rgba[:, :, 3].max()), 0)
            self.assertGreater(int(outro_rgba[:, :, 3].max()), 0)

    def test_right_aligned_start_leader_uses_custom_accent_soft_rgb(self):
        with tempfile.TemporaryDirectory() as td:
            gpx_path = Path(td) / "test.gpx"
            _write_synthetic_gpx(gpx_path)
            summary = parse_and_resample_gpx(gpx_path, n_samples=20, tz_offset_hours=9)
            pts_xy = np.column_stack([
                np.linspace(2200.0, 2600.0, 20),
                np.linspace(900.0, 1200.0, 20),
            ]).astype(np.float32)

            custom_soft = (12, 220, 180)
            cfg = GpxOutroConfig(
                preset_id="custom_right",
                eyebrow="CUSTOM RIGHT",
                title="右側起點 · 測試",
                subtitle="SUB",
                start_badge="START",
                start_name="起點",
                start_align="right",
                accent_rgb=(0, 180, 140),
                accent_soft_rgb=custom_soft,
            )
            base_rgba, _, _ = build_static_overlays(
                summary,
                pts_xy,
                lambda lat, lon: (2400.0, 1000.0),
                config=cfg,
            )
            # Leader line is drawn horizontally at y=sy (900) from sx-76 to sx-26 (x=2124..2174)
            sx, sy = int(pts_xy[0, 0]), int(pts_xy[0, 1])
            line_slice = base_rgba[sy, sx - 60 : sx - 40]
            self.assertTrue(np.any(line_slice[:, 3] > 0))
            nonzero = line_slice[line_slice[:, 3] > 0]
            self.assertTrue(np.all(nonzero[:, :3] == np.array(custom_soft, dtype=np.uint8)))

    def test_cli_requires_gpx_and_shows_config_option(self):
        res_help = subprocess.run([sys.executable, "gpx_map_outro.py", "--help"], capture_output=True, text=True)
        self.assertEqual(res_help.returncode, 0)
        self.assertIn("--gpx", res_help.stdout)
        self.assertIn("--config", res_help.stdout)

        res_missing = subprocess.run([sys.executable, "gpx_map_outro.py"], capture_output=True, text=True)
        self.assertNotEqual(res_missing.returncode, 0)
        self.assertIn("--gpx", res_missing.stderr)

    def test_walk_point_to_point_finish_pin_and_open_route(self):
        with tempfile.TemporaryDirectory() as td:
            gpx_path = Path(td) / "walk.gpx"
            coords = [
                (25.0983, 121.5394, 14.0, 90),
                (25.1000, 121.5367, 13.8, 86),
                (25.1005, 121.5334, 12.0, 84),
                (25.0995, 121.5298, 10.0, 83),
                (25.0999, 121.5264, 8.8, 82),
                (25.0986, 121.5242, 11.0, 85),
                (25.0967, 121.5252, 9.0, 84),
                (25.0947, 121.5258, 11.0, 83),
                (25.0932, 121.5265, 11.0, 84),
                (25.0928, 121.5259, 12.2, 85),
            ]
            pts = []
            for i, (lat, lon, ele, hr) in enumerate(coords):
                mm, ss = divmod(i * 300, 60)
                hh, mm = divmod(mm, 60)
                pts.append(
                    f"""      <trkpt lat="{lat}" lon="{lon}">
        <ele>{ele}</ele>
        <time>2026-12-06T{3 + hh:02d}:{mm:02d}:{ss:02d}Z</time>
        <extensions><ns3:TrackPointExtension><ns3:hr>{hr}</ns3:hr></ns3:TrackPointExtension></extensions>
      </trkpt>"""
                )
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<gpx version="1.1" creator="ReelCraftTest"\n'
                '     xmlns="http://www.topografix.com/GPX/1/1"\n'
                '     xmlns:ns3="http://www.garmin.com/xmlschemas/TrackPointExtension/v1">\n'
                "  <trk><name>Point to Point Walk</name><trkseg>\n"
                + "\n".join(pts)
                + "\n  </trkseg></trk>\n</gpx>\n"
            )
            gpx_path.write_text(xml, encoding="utf-8")

            summary = parse_and_resample_gpx(gpx_path, n_samples=30, tz_offset_hours=8)
            self.assertGreater(
                gpx_mod.haversine_m(
                    float(summary.points_resampled[0, 0]),
                    float(summary.points_resampled[0, 1]),
                    float(summary.points_resampled[-1, 0]),
                    float(summary.points_resampled[-1, 1]),
                ),
                50.0,
            )

            cfg = GpxOutroConfig(
                preset_id="walk_test",
                eyebrow="RIVERSIDE WALK",
                title="雙溪散步 · 軌跡",
                subtitle="START -> FINISH",
                start_badge="START",
                start_name="雙溪公園",
                start_align="right",
                finish_badge="FINISH",
                finish_name="牛排午餐",
                finish_align="left",
                tz_offset_hours=8,
                tz_label="CST",
                metrics_mode="walk",
                route_card_value="SHUANGXI",
                route_card_unit="WALK",
            )
            pts_xy = np.column_stack([
                np.linspace(2900.0, 2100.0, 30),
                np.linspace(700.0, 1450.0, 30),
            ]).astype(np.float32)
            base_rgba, stats_rgba, _ = build_static_overlays(
                summary,
                pts_xy,
                lambda lat, lon: (2400.0, 1000.0),
                config=cfg,
            )
            # Finish pin + leader line drawn near pts_xy[-1] (x=2100, y=1450)
            fx, fy = int(pts_xy[-1, 0]), int(pts_xy[-1, 1])
            self.assertTrue(np.any(base_rgba[fy, fx + 35 : fx + 75, 3] > 0))
            self.assertGreater(int(stats_rgba[:, :, 3].max()), 0)

    def test_parse_gpx_1_0_and_all_zero_cadence_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            gpx_path = Path(td) / "gpx10_zero_cad.gpx"
            pts = []
            for i in range(12):
                lat = 25.0900 + i * 0.0005
                lon = 121.5700 + i * 0.0004
                pts.append(
                    f"""      <trkpt lat="{lat:.5f}" lon="{lon:.5f}">
        <ele>{100 + i * 2}</ele>
        <time>2026-11-10T02:00:{i * 5:02d}Z</time>
        <extensions><cad>0</cad></extensions>
      </trkpt>"""
                )
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<gpx version="1.0" xmlns="http://www.topografix.com/GPX/1/0">\n'
                "  <trk><trkseg>\n" + "\n".join(pts) + "\n  </trkseg></trk>\n</gpx>\n"
            )
            gpx_path.write_text(xml, encoding="utf-8")

            summary = parse_and_resample_gpx(gpx_path, n_samples=20, tz_offset_hours=8)
            self.assertEqual(summary.points_resampled.shape, (20, 2))
            self.assertGreater(summary.dist_km, 0.5)
            self.assertNotAlmostEqual(
                float(summary.points_resampled[0, 0]),
                float(summary.points_resampled[-1, 0]),
                places=4,
            )

    def test_build_4k_dark_map_rejects_excessive_tile_count(self):
        # Points spanning ~1e-8 deg produce huge scale or huge span at high zoom;
        # wide-span points at zoom 16 require thousands of tiles -> must fail fast.
        wide_pts = np.array([[25.0, 121.0], [26.0, 122.0]], dtype=np.float64)
        with self.assertRaises(RuntimeError) as ctx:
            gpx_mod.build_4k_dark_map(wide_pts, zoom=16)
        self.assertIn("圖磚數量過大", str(ctx.exception))

    def test_fetch_tile_retries_and_writes_atomically(self):
        import io
        from PIL import Image
        from unittest.mock import patch

        buf = io.BytesIO()
        Image.new("RGB", (256, 256), (30, 40, 50)).save(buf, format="PNG")
        png_bytes = buf.getvalue()

        attempts = {"n": 0}

        class _FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return png_bytes

        def fake_urlopen(req, timeout=15):
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise OSError("transient network error")
            return _FakeResp()

        with tempfile.TemporaryDirectory() as td:
            cache_dir = Path(td)
            with patch.object(gpx_mod, "TILE_CACHE_DIR", cache_dir), \
                 patch.object(gpx_mod.urllib.request, "urlopen", side_effect=fake_urlopen), \
                 patch.object(gpx_mod.time, "sleep"):
                tx, ty, im = gpx_mod.fetch_tile((15, 100, 200, "esri_dark_gray"))
            self.assertEqual((tx, ty), (100, 200))
            self.assertEqual(im.size, (256, 256))
            self.assertEqual(attempts["n"], 2)
            self.assertTrue((cache_dir / "esri_dark_gray_z15_100_200.png").is_file())
            self.assertEqual(list(cache_dir.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()

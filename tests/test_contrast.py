import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from reelcraft.contrast import (
    audit_image_boxes,
    audit_region_contrast,
    contrast_ratio,
    relative_luminance,
)


class ContrastAuditorTests(unittest.TestCase):
    def test_luminance_and_contrast_extremes(self):
        lum_black = float(relative_luminance(np.array([0, 0, 0])))
        lum_white = float(relative_luminance(np.array([255, 255, 255])))
        self.assertAlmostEqual(lum_black, 0.0, places=6)
        self.assertAlmostEqual(lum_white, 1.0, places=6)
        self.assertAlmostEqual(contrast_ratio(lum_black, lum_white), 21.0, places=4)
        self.assertAlmostEqual(contrast_ratio(0.25, 0.25), 1.0, places=6)

    def test_high_contrast_solid_region_passes(self):
        img = np.full((120, 200, 3), (14, 24, 34), dtype=np.uint8)
        res = audit_region_contrast(img, (20, 20, 180, 100), (244, 240, 232))
        self.assertTrue(res["passed"])
        self.assertGreater(res["median"], 12.0)
        self.assertGreater(res["p15"], 12.0)
        self.assertLess(res["bg_std"], 0.01)

    def test_low_contrast_region_fails(self):
        img = np.full((120, 200, 3), (180, 180, 180), dtype=np.uint8)
        res = audit_region_contrast(img, (10, 10, 190, 110), (240, 240, 240))
        self.assertFalse(res["passed"])
        self.assertTrue(any("median" in r for r in res["reasons"]))

    def test_high_variance_checkerboard_fails_bg_std(self):
        img = np.zeros((120, 200, 3), dtype=np.uint8)
        img[:, ::2] = (245, 245, 245)
        img[:, 1::2] = (15, 15, 15)
        res = audit_region_contrast(img, (0, 0, 200, 120), (220, 120, 40), large_text=True)
        self.assertFalse(res["passed"])
        self.assertTrue(any("bg_std" in r for r in res["reasons"]))

    def test_audit_image_boxes_reads_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.png"
            arr = np.full((100, 160, 3), (17, 27, 38), dtype=np.uint8)
            Image.fromarray(arr, mode="RGB").save(p)
            out = audit_image_boxes(
                p,
                [{"label": "card", "box": (10, 10, 150, 90), "text_rgb": (244, 240, 232)}],
            )
            self.assertEqual(len(out), 1)
            self.assertTrue(out[0]["passed"])
            self.assertEqual(out[0]["label"], "card")


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Pre-convert the 5 bt2020c Eastern Canada 2018 timelapses to clean Rec.709 3840x2160 intermediates."""
from __future__ import annotations

import subprocess
from pathlib import Path

TL_ROOT = Path("/Users/tedyeng/Videos/Timelapse/2018")
OUT_DIR = Path("tmp/selected_photos_eastern_canada_2018/timelapses")

# (src_name, dst_name, start_sec, dur_sec)
SPECS = [
    ("09-26_加東賞楓_多倫多天際線縮時_X-T2.mp4", "tl_01_toronto_xt2_opening.mp4", 6.0, 12.0),
    ("09-26_加東賞楓_多倫多天際線縮時_GR.mp4", "tl_02_toronto_gr.mp4", 2.0, 8.0),
    ("09-26_加東賞楓_多倫多天際線縮時_X-T2.mp4", "tl_03_toronto_xt2_night.mp4", 18.0, 9.0),
    ("09-27_加東賞楓_尼加拉瀑布縮時.mp4", "tl_04_niagara_night.mp4", 0.5, 8.0),
    ("09-29_加東賞楓_芳堤娜城堡縮時.mp4", "tl_05_frontenac_levis.mp4", 8.0, 11.0),
    ("10-01_加東賞楓_芳堤娜城堡縮時.mp4", "tl_06_frontenac_bastion.mp4", 4.0, 10.0),
]


def convert_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for src_name, dst_name, start_s, dur_s in SPECS:
        src = TL_ROOT / src_name
        dst = OUT_DIR / dst_name
        if dst.is_file() and dst.stat().st_size > 100_000:
            print(f"CACHED: {dst_name}", flush=True)
            continue
        if not src.is_file():
            print(f"SKIP missing: {src}", flush=True)
            continue
        print(f"Converting {src_name} [{start_s:.1f}s + {dur_s:.1f}s] -> {dst_name} ...", flush=True)
        vf = (
            "setparams=colorspace=bt2020nc,"
            "scale=3840:2160:flags=lanczos,"
            "format=yuv420p"
        )
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start_s:.2f}",
            "-t", f"{dur_s:.2f}",
            "-i", str(src),
            "-map", "0:v:0", "-an",
            "-vf", vf,
            "-c:v", "hevc_videotoolbox", "-b:v", "35M", "-tag:v", "hvc1",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-r", "30000/1001",
            str(dst),
        ], check=True)
        print(f"  DONE: {dst} ({dst.stat().st_size / 1e6:.1f} MB)", flush=True)


if __name__ == "__main__":
    convert_all()

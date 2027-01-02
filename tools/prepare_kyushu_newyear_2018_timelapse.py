#!/usr/bin/env python3
"""Pre-convert the bt2020c Kyushu New Year 2018 Kinrin Lake timelapse to Rec.709 4K."""
from __future__ import annotations

import subprocess
from pathlib import Path

TL_ROOT = Path("/Users/tedyeng/Videos/Timelapse/2018")
OUT_DIR = Path("tmp/selected_photos_kyushu_newyear_2018/timelapses")

SPECS = [
    ("02-24_金麟湖縮時.mp4", "tl_kinrin_lake.mp4", 0.0, 7.1),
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

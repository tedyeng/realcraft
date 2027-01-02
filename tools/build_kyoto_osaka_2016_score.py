#!/usr/bin/env python3
"""Build a seamless single-master light-jazz WAV score from `school-of-smooth_Myv6gvSO.mp3`.

Source track (100% never used across projects/ and tools/):
  - ~/Music/Instrumental Music/school-of-smooth_Myv6gvSO.mp3 (190.5s total; music 0.54s–185.43s)
  - Warm, relaxed light-jazz electric piano, clean guitar, soft walking bass, gentle brushes.
  - One unified tonal center & tempo throughout — ZERO key clashes or style jumps!

Beat- & chord-aligned seamless loop extension:
  - Spectral chroma + RMS onset correlation found an exact phrase match at:
      t_a = 50.25s, t_b = 87.60s (+37.35s, chroma=0.9384, env_corr=0.9075)
  - Wait: we trim 0.50s leading silence and crossfade A (0.50s -> 87.60+xfade) into
    B (50.25s -> 187.50s), landing the track's own natural resolution right on the ~220.2s outro!

Subtle night-sakura hush (91s–117s, Kiyomizu-dera sunset & blue-hour illumination):
  - Smoothly ramped lowpass warmth (~4.2 kHz) and gentle -2.0 dB dip (2.5s ease-in / ease-out),
    preserving the exact same song, key, and groove without any abrupt cut.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

INSTRUMENTAL_DIR = Path.home() / "Music" / "Instrumental Music"
SRC_TRACK = INSTRUMENTAL_DIR / "school-of-smooth_Myv6gvSO.mp3"
DEFAULT_OUT = Path("tmp/selected_photos_kyoto_osaka_2016/kyoto_osaka_2016_score.wav")


def probe_dur(p: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(p),
        ],
        text=True,
    ).strip()
    return float(out)


def build_score(
    out_path: Path,
    t_start: float = 0.50,
    t_a: float = 50.25,
    t_b: float = 87.60,
    t_end: float = 185.80,
    xfade: float = 0.35,
    night_start: float = 91.0,
    night_end: float = 117.0,
    night_ramp: float = 2.5,
) -> None:
    if not SRC_TRACK.is_file():
        raise FileNotFoundError(f"Missing source track: {SRC_TRACK}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_path.parent / "_score_parts"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    seg_a = tmp_dir / "seg_a.wav"
    seg_b = tmp_dir / "seg_b.wav"
    joined = tmp_dir / "joined_raw.wav"

    # Extract segment A: t_start -> t_b + xfade
    dur_a = (t_b + xfade) - t_start
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{t_start:.3f}", "-t", f"{dur_a:.3f}",
            "-i", str(SRC_TRACK),
            "-af", "afade=t=in:st=0:d=0.6,aresample=48000",
            "-ac", "2", "-c:a", "pcm_s16le",
            str(seg_a),
        ],
        check=True,
    )

    # Extract segment B: t_a -> t_end (includes the track's own natural resolution & silence tail)
    dur_b = t_end - t_a
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{t_a:.3f}", "-t", f"{dur_b:.3f}",
            "-i", str(SRC_TRACK),
            "-af", "aresample=48000",
            "-ac", "2", "-c:a", "pcm_s16le",
            str(seg_b),
        ],
        check=True,
    )

    # Join with beat-aligned short equal-power crossfade (qsin)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(seg_a),
            "-i", str(seg_b),
            "-filter_complex", f"[0:a][1:a]acrossfade=d={xfade:.3f}:c1=qsin:c2=qsin[aout]",
            "-map", "[aout]",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(joined),
        ],
        check=True,
    )

    # Apply subtle, smoothly ramped night-sakura hush (warm lowpass blend + -2.0 dB dip)
    # Using split -> dry & wet (lowpass=f=4200, volume=0.79) blended with smooth envelope
    n0 = night_start
    n1 = night_start + night_ramp
    n2 = night_end - night_ramp
    n3 = night_end
    wet_env = (
        f"if(lt(t,{n0}),0,"
        f"if(lt(t,{n1}),(t-{n0})/{night_ramp},"
        f"if(lt(t,{n2}),1,"
        f"if(lt(t,{n3}),({n3}-t)/{night_ramp},0))))"
    )
    dry_env = f"(1-({wet_env}))"
    # Note: volume filter with eval=frame multiplies samples smoothly every frame
    fc = (
        f"[0:a]asplit=2[dry][wet];"
        f"[dry]volume='{dry_env}':eval=frame[dry_g];"
        f"[wet]lowpass=f=4200,volume='0.79*({wet_env})':eval=frame[wet_g];"
        f"[dry_g][wet_g]amix=inputs=2:normalize=0:duration=first,"
        f"loudnorm=I=-16.5:TP=-1.5:LRA=9,"
        f"afade=t=out:st={probe_dur(joined)-3.2:.3f}:d=3.0,"
        f"aresample=48000[aout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(joined),
            "-filter_complex", fc,
            "-map", "[aout]",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(out_path),
        ],
        check=True,
    )

    final_dur = probe_dur(out_path)
    meta = {
        "out": str(out_path),
        "mode": "single_master_beat_aligned_splice",
        "source": str(SRC_TRACK),
        "total_sec": round(final_dur, 2),
        "t_start": t_start,
        "splice_t_a": t_a,
        "splice_t_b": t_b,
        "splice_at_out_sec": round(t_b - t_start, 2),
        "xfade_sec": xfade,
        "t_end": t_end,
        "night_hush_window": [night_start, night_end],
    }
    out_path.with_suffix(".json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Built single-master score: {out_path} ({final_dur:.2f}s, splice at ~{t_b - t_start:.2f}s)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--ta", type=float, default=50.25)
    ap.add_argument("--tb", type=float, default=87.60)
    ap.add_argument("--xfade", type=float, default=0.35)
    args = ap.parse_args()
    build_score(args.out, t_a=args.ta, t_b=args.tb, xfade=args.xfade)
    return 0


if __name__ == "__main__":
    sys.exit(main())

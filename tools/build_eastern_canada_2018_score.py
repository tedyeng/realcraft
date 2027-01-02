#!/usr/bin/env python3
"""Build a unified Warm Acoustic Autumn 6-chapter WAV score + smooth water ambient mix.

Every source track is strictly longer than its timeline segment (ZERO looping or mid-scene restarts!):
  - Ch 01 Toronto (00:00.00 -> t_ch2 - 0.35s):
      `audiojungle-26423410-inspiring-indie-folk/1. Inspiring Folk - Main version.mp3` (167.1s)
  - Ch 02 Niagara Falls (t_ch2 + 0.35s -> t_ch3 - 0.35s):
      `audiojungle-10631243-this-amazing-world/This Amazing World 1.wav` (249.5s)
      + smooth -2.0 dB BGM ducking during Niagara water windows (1.0s ramp)
  - Ch 03 Old Quebec (t_ch3 + 0.35s -> t_ch4 - 0.35s):
      `audiojungle-19194476-the-folk/The Folk.wav` (129.3s)
  - Ch 04 Maple Highways, Orchards & Canyons (t_ch4 + 0.35s -> t_ch5 - 0.35s):
      `audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/Inspiring and Uplifting Acoustic Travel Upbeat Background_01.WAV` (131.1s)
      + smooth -2.0 dB BGM ducking during Canyon Sainte-Anne water windows (1.0s ramp)
  - Ch 05a Montreal Basilicas & Candlelight (t_ch5 + 0.35s -> t_ch5b - 0.30s):
      `Emotional Inspiring Cello & Piano/Emotional Inspiring Cello & Piano Intro Version.wav` (64.5s)
  - Ch 05b Jean-Talon Market, Winery & Mont-Tremblant (t_ch5b + 0.25s -> t_ch6 - 0.35s):
      `audiojungle-19681308-be-inspired/Be Inspired 2.wav` (153.4s)
  - Ch 06 Thousand Islands, Kingston & Finale (t_ch6 + 0.35s -> total_dur):
      `audiojungle-27233304-emotional-elegant-inspiring-music/Emotional Elegant Piano and Strings Main.wav` (101.1s)
      (tail-aligned so the resolving chord lands gently at ~t_finale_end = 08:15.6)

Water ambient texture:
  - Extracts real live audio from the 5 Niagara / Canyon Sainte-Anne clips
  - Filters & levels to -34 LUFS gentle atmospheric bed with 1.0s qsin fade-in and fade-out
  - Mixed cleanly beneath the smoothly ducked BGM

Transitions:
  - Breathing silence gaps (0.65–0.70s) aligned to fadeblack chapter cards
  - Soft autumn-breeze stereo bridges (-28 dB, 3.2s bell envelope) across chapter transitions
  - Unified EQ + loudnorm I=-16.0 TP=-1.5 LRA=9 + gentle room glue reverb on master bus
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

AJ_DIR = Path.home() / "Music" / "audiojungle"
VIDEO_ROOT = Path.home() / "Videos" / "Life" / "2018" / "加東賞楓"

SRC_CH1_TORONTO = (
    AJ_DIR / "audiojungle-26423410-inspiring-indie-folk" / "1. Inspiring Folk - Main version.mp3"
)
SRC_CH2_NIAGARA = (
    AJ_DIR / "audiojungle-10631243-this-amazing-world" / "This Amazing World 1.wav"
)
SRC_CH3_QUEBEC = AJ_DIR / "audiojungle-19194476-the-folk" / "The Folk.wav"
SRC_CH4_MAPLE = (
    AJ_DIR
    / "audiojungle-19693768-inspiring-and-uplifting-acoustic-travel"
    / "Inspiring and Uplifting Acoustic Travel Upbeat Background_01.WAV"
)
SRC_CH5A_BASILICA = (
    AJ_DIR
    / "Emotional Inspiring Cello & Piano"
    / "Emotional Inspiring Cello & Piano Intro Version.wav"
)
SRC_CH5B_TREMBLANT = AJ_DIR / "audiojungle-19681308-be-inspired" / "Be Inspired 2.wav"
SRC_CH6_FINALE = (
    AJ_DIR
    / "audiojungle-27233304-emotional-elegant-inspiring-music"
    / "Emotional Elegant Piano and Strings Main.wav"
)

DEFAULT_OUT = Path("tmp/selected_photos_eastern_canada_2018/eastern_canada_2018_score.wav")

UNIFIED_EQ = "highpass=f=35,lowshelf=g=-1.5:f=110:t=s,highshelf=g=-1.8:f=8500:t=s"
LOUDNORM = "loudnorm=I=-16.0:TP=-1.5:LRA=9"
GLUE_REVERB = "aecho=0.85:0.88:28|54:0.09|0.045"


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


def _duck_expr(windows: list[tuple[float, float]], depth: float = 0.794, ramp: float = 1.0) -> str:
    """Build smooth FFmpeg volume expression dipping BGM by ~-2.0 dB (0.794) with 1.0s ramps."""
    if not windows:
        return "1.0"
    parts = []
    for a, b in windows:
        fi_end = a + ramp
        fo_start = b - ramp
        if fo_start <= fi_end:
            mid = 0.5 * (a + b)
            half = max(0.05, 0.5 * (b - a))
            parts.append(
                f"if(between(t,{a:.3f},{b:.3f}),"
                f"{depth:.4f}+{(1.0 - depth):.4f}*abs(t-{mid:.3f})/{half:.3f},1.0)"
            )
        else:
            parts.append(
                f"if(between(t,{a:.3f},{b:.3f}),"
                f"if(lt(t,{fi_end:.3f}),1.0-{(1.0 - depth):.4f}*(t-{a:.3f})/{ramp:.3f},"
                f"if(gt(t,{fo_start:.3f}),{depth:.4f}+{(1.0 - depth):.4f}*(t-{fo_start:.3f})/{ramp:.3f},"
                f"{depth:.4f})),1.0)"
            )
    return "*".join(parts)


def make_breeze_bridge(dst: Path, dur: float = 3.2, seed: int = 42, vol_db: float = -28.0) -> None:
    half = dur / 2.0
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"anoisesrc=color=pink:amplitude=0.35:sample_rate=48000:duration={dur:.2f}:seed={seed}",
            "-af",
            (
                f"highpass=f=180,lowpass=f=950,"
                f"pan=stereo|c0=0.9*c0|c1=0.85*c0,"
                f"afade=t=in:st=0:d={half:.2f}:curve=qsin,"
                f"afade=t=out:st={half:.2f}:d={half:.2f}:curve=qsin,"
                f"volume={vol_db:.1f}dB,aresample=48000"
            ),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(dst),
        ],
        check=True,
    )


def _render_segment(
    src: Path,
    target_dur: float,
    dst: Path,
    *,
    fade_in: float = 1.6,
    fade_out: float = 2.4,
    tail_align: bool = False,
    duck_windows_local: list[tuple[float, float]] | None = None,
) -> None:
    """Render a single clean segment with NO looping (strictly trims source)."""
    src_dur = probe_dur(src)
    if target_dur > src_dur:
        raise ValueError(
            f"Source {src.name} ({src_dur:.1f}s) is shorter than target segment ({target_dur:.1f}s)!"
        )
    ss = max(0.0, src_dur - target_dur) if tail_align else 0.0
    af_parts = [
        f"afade=t=in:st=0:d={fade_in:.2f}:curve=qsin",
        f"afade=t=out:st={max(0.0, target_dur - fade_out):.3f}:d={fade_out:.2f}:curve=qsin",
    ]
    if duck_windows_local:
        expr = _duck_expr(duck_windows_local, depth=0.794, ramp=1.0)
        af_parts.append(f"volume='{expr}':eval=frame")
    af_parts.extend([UNIFIED_EQ, LOUDNORM, "aresample=48000"])
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{ss:.3f}",
            "-t",
            f"{target_dur:.3f}",
            "-i",
            str(src),
            "-af",
            ",".join(af_parts),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(dst),
        ],
        check=True,
    )


def _extract_water_bed(src_rel: str, ss: float, dur: float, dst: Path) -> bool:
    src = VIDEO_ROOT / src_rel
    if not src.is_file():
        print(f"  WARN missing water clip for ambient texture: {src}", flush=True)
        return False
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{ss:.2f}",
            "-t",
            f"{dur:.2f}",
            "-i",
            str(src),
            "-map",
            "0:a:0",
            "-vn",
            "-af",
            (
                "aformat=sample_rates=48000:channel_layouts=stereo,"
                "highpass=f=120,lowpass=f=5200,"
                "loudnorm=I=-24.0:TP=-2.0:LRA=7,volume=-10dB,"
                f"afade=t=in:st=0:d=1.00:curve=qsin,"
                f"afade=t=out:st={max(0.0, dur - 1.00):.2f}:d=1.00:curve=qsin,"
                "aresample=48000"
            ),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(dst),
        ],
        check=True,
    )
    return True


def _extract_joined_water_bed(
    clip1: tuple[str, float, float],
    clip2: tuple[str, float, float],
    dst: Path,
) -> bool:
    p1 = VIDEO_ROOT / clip1[0]
    p2 = VIDEO_ROOT / clip2[0]
    if not (p1.is_file() and p2.is_file()):
        print(f"  WARN missing joined water clips: {p1.name}, {p2.name}", flush=True)
        return False
    total = clip1[2] + clip2[2]
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{clip1[1]:.2f}",
            "-t",
            f"{clip1[2]:.2f}",
            "-i",
            str(p1),
            "-ss",
            f"{clip2[1]:.2f}",
            "-t",
            f"{clip2[2]:.2f}",
            "-i",
            str(p2),
            "-filter_complex",
            (
                "[0:a:0]aformat=sample_rates=48000:channel_layouts=stereo[w0];"
                "[1:a:0]aformat=sample_rates=48000:channel_layouts=stereo[w1];"
                "[w0][w1]concat=n=2:v=0:a=1,"
                "highpass=f=120,lowpass=f=5200,"
                "loudnorm=I=-24.0:TP=-2.0:LRA=7,volume=-10dB,"
                f"afade=t=in:st=0:d=1.00:curve=qsin,"
                f"afade=t=out:st={max(0.0, total - 1.00):.2f}:d=1.00:curve=qsin,"
                "aresample=48000[wout]"
            ),
            "-map",
            "[wout]",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(dst),
        ],
        check=True,
    )
    return True


def build_score(
    out_path: Path,
    t_ch2: float = 72.54,
    t_ch3: float = 142.55,
    t_ch4: float = 232.40,
    t_ch5: float = 318.95,
    t_ch5b: float = 350.85,
    t_ch6: float = 418.68,
    t_finale_end: float = 495.59,
    total_dur: float = 501.59,
) -> None:
    sources = (
        SRC_CH1_TORONTO,
        SRC_CH2_NIAGARA,
        SRC_CH3_QUEBEC,
        SRC_CH4_MAPLE,
        SRC_CH5A_BASILICA,
        SRC_CH5B_TREMBLANT,
        SRC_CH6_FINALE,
    )
    for p in sources:
        if not p.is_file():
            raise FileNotFoundError(f"Missing audio asset: {p}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_path.parent / "_score_parts_v2"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # Exact chapter-aligned segment windows (0.65–0.70s breathing silence at chapter black cards)
    m1_s, m1_e = 0.0, t_ch2 - 0.35
    m2_s, m2_e = t_ch2 + 0.35, t_ch3 - 0.35
    m3_s, m3_e = t_ch3 + 0.35, t_ch4 - 0.35
    m4_s, m4_e = t_ch4 + 0.35, t_ch5 - 0.35
    m5a_s, m5a_e = t_ch5 + 0.35, t_ch5b - 0.30
    m5b_s, m5b_e = t_ch5b + 0.25, t_ch6 - 0.35
    m6_s = t_ch6 + 0.35
    # Tail-align Ch 06 so its natural resolving final chord settles around 08:16 (t_finale_end)
    m6_dur = min(probe_dur(SRC_CH6_FINALE), max(t_finale_end - m6_s + 5.0, total_dur - m6_s))

    # Exact water ambient timeline windows (from docs/themes/eastern-canada-autumn-2018_timeline.md)
    niagara_duck_global = [(86.84, 97.24), (100.74, 106.14)]
    canyon_duck_global = [(282.60, 287.40), (290.90, 295.70)]
    niagara_duck_local = [(a - m2_s, b - m2_s) for a, b in niagara_duck_global]
    canyon_duck_local = [(a - m4_s, b - m4_s) for a, b in canyon_duck_global]

    p1 = tmp_dir / "v2_ch1_toronto.wav"
    p2 = tmp_dir / "v2_ch2_niagara.wav"
    p3 = tmp_dir / "v2_ch3_quebec.wav"
    p4 = tmp_dir / "v2_ch4_maple.wav"
    p5a = tmp_dir / "v2_ch5a_basilica.wav"
    p5b = tmp_dir / "v2_ch5b_tremblant.wav"
    p6 = tmp_dir / "v2_ch6_finale.wav"

    _render_segment(SRC_CH1_TORONTO, m1_e - m1_s, p1, fade_in=1.2, fade_out=2.4)
    _render_segment(
        SRC_CH2_NIAGARA,
        m2_e - m2_s,
        p2,
        fade_in=1.8,
        fade_out=2.4,
        duck_windows_local=niagara_duck_local,
    )
    _render_segment(SRC_CH3_QUEBEC, m3_e - m3_s, p3, fade_in=1.8, fade_out=2.4)
    _render_segment(
        SRC_CH4_MAPLE,
        m4_e - m4_s,
        p4,
        fade_in=1.8,
        fade_out=2.4,
        duck_windows_local=canyon_duck_local,
    )
    _render_segment(SRC_CH5A_BASILICA, m5a_e - m5a_s, p5a, fade_in=1.6, fade_out=2.0)
    _render_segment(SRC_CH5B_TREMBLANT, m5b_e - m5b_s, p5b, fade_in=1.6, fade_out=2.4)
    _render_segment(
        SRC_CH6_FINALE,
        m6_dur,
        p6,
        fade_in=2.0,
        fade_out=4.2,
        tail_align=True,
    )

    # Smooth 1.0s fade-in/out water ambient layers (gentle -34 LUFS bed)
    water_layers: list[tuple[Path, float]] = []
    w_n1 = tmp_dir / "v2_water_niagara_1.wav"
    if _extract_joined_water_bed(("09-27/C0006.MP4", 6.0, 5.4), ("09-27/C0007.MP4", 2.0, 5.0), w_n1):
        water_layers.append((w_n1, 86.84))
    w_n2 = tmp_dir / "v2_water_niagara_2.wav"
    if _extract_water_bed("09-27/C0011.MP4", 12.0, 5.4, w_n2):
        water_layers.append((w_n2, 100.74))
    w_c1 = tmp_dir / "v2_water_canyon_1.wav"
    if _extract_water_bed("10-01/C0031.MP4", 3.0, 4.8, w_c1):
        water_layers.append((w_c1, 282.60))
    w_c2 = tmp_dir / "v2_water_canyon_2.wav"
    if _extract_water_bed("10-01/C0038.MP4", 2.0, 4.8, w_c2):
        water_layers.append((w_c2, 290.90))

    # Soft autumn-breeze bridges across all 5 fadeblack chapter boundaries
    breezes: list[tuple[Path, float]] = []
    for idx, tc in enumerate((t_ch2, t_ch3, t_ch4, t_ch5, t_ch6)):
        bp = tmp_dir / f"v2_breeze_{idx}.wav"
        make_breeze_bridge(bp, dur=3.2, seed=200 + idx * 19, vol_db=-28.0)
        breezes.append((bp, max(0.0, tc - 1.6)))

    music_tracks = [
        (p1, m1_s),
        (p2, m2_s),
        (p3, m3_s),
        (p4, m4_s),
        (p5a, m5a_s),
        (p5b, m5b_s),
        (p6, m6_s),
    ]

    inputs: list[str] = []
    filter_parts: list[str] = []
    mix_labels: list[str] = []

    idx_counter = 0
    for path, start_s in music_tracks:
        inputs.extend(["-i", str(path)])
        ms = int(round(start_s * 1000))
        lbl = f"[m{idx_counter}]"
        filter_parts.append(f"[{idx_counter}:a]adelay={ms}|{ms},apad=whole_dur={total_dur:.3f}{lbl}")
        mix_labels.append(lbl)
        idx_counter += 1

    for wi, (path, start_s) in enumerate(water_layers):
        inputs.extend(["-i", str(path)])
        ms = int(round(start_s * 1000))
        lbl = f"[w{wi}]"
        filter_parts.append(f"[{idx_counter}:a]adelay={ms}|{ms},apad=whole_dur={total_dur:.3f}{lbl}")
        mix_labels.append(lbl)
        idx_counter += 1

    for bi, (path, start_s) in enumerate(breezes):
        inputs.extend(["-i", str(path)])
        ms = int(round(start_s * 1000))
        lbl = f"[b{bi}]"
        filter_parts.append(f"[{idx_counter}:a]adelay={ms}|{ms},apad=whole_dur={total_dur:.3f}{lbl}")
        mix_labels.append(lbl)
        idx_counter += 1

    n_mix = len(mix_labels)
    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={n_mix}:normalize=0:dropout_transition=0,"
        f"{GLUE_REVERB},"
        f"atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"alimiter=limit=0.92[aout]"
    )

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[aout]",
            "-ac",
            "2",
            "-ar",
            "48000",
            "-c:a",
            "pcm_s16le",
            str(out_path),
        ],
        check=True,
    )
    print(f"Wrote unified warm acoustic score v2: {out_path} ({total_dur:.2f}s)", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--total", type=float, default=501.59)
    args = ap.parse_args()
    build_score(args.out, total_dur=args.total)


if __name__ == "__main__":
    main()

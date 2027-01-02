#!/usr/bin/env python3
"""Build a silky 2-movement WAV score for 2018 Kyushu New Year documentary (v3).

Follows travel-video-edit SKILL section 3.7 (breathing gap, ambient bridge, unified EQ/LUFS/glue reverb):
  - Movement I  (00:00 -> t_act4_5 - 0.50s, Acts I-IV: Hakata / Dazaifu / Mojiko / OPAM / Beppu):
      ~/Music/Instrumental Music/long-nights_MJXpfUS_.mp3 (196.9s, calm winter acoustic guitar)
  - Movement II (t_act4_5 + 0.50s -> total_dur, Act V: Yufuin no Mori / Yufuin / Kinrin Lake / Finale):
      ~/Music/audiojungle/audiojungle-27233304-emotional-elegant-inspiring-music/
      Emotional Elegant Piano and Strings Main.wav (101.1s, gentle piano & strings with natural tail)

Critical filter order fix (v3):
  Always apply `{UNIFIED_EQ},{LOUDNORM}` BEFORE `afade` and breathing `volume` dips!
  Otherwise FFmpeg's dynamic loudnorm boosts fade-in/fade-out tails back up and causes abrupt jumps.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

AJ_DIR = Path.home() / "Music" / "audiojungle"
INST_DIR = Path.home() / "Music" / "Instrumental Music"

SRC_MOV1 = INST_DIR / "long-nights_MJXpfUS_.mp3"
SRC_MOV2 = AJ_DIR / "audiojungle-27233304-emotional-elegant-inspiring-music" / "Emotional Elegant Piano and Strings Main.wav"
SFX_CHIMES = INST_DIR / "jg-032316-sfx-wind-chimes-1 (1).mp3"

DEFAULT_OUT = Path("tmp/selected_photos_kyushu_newyear_2018/kyushu_newyear_2018_score.wav")

UNIFIED_EQ = "highpass=f=35,lowshelf=g=-1.5:f=110:t=s,highshelf=g=-1.8:f=8500:t=s"
LOUDNORM = "loudnorm=I=-16.0:TP=-1.5:LRA=9"
GLUE_REVERB = "aecho=0.85:0.88:28|54:0.09|0.045"


def probe_dur(p: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(p),
        ],
        text=True,
    ).strip()
    return float(out)


def volume_dip_expr(center: float, half_w: float = 0.55, depth: float = 0.69) -> str:
    """Smooth ~ -3.2 dB breathing dip at intra-movement city transitions."""
    a = center - half_w
    b = center + half_w
    return (
        f"if(between(t,{a:.2f},{b:.2f}),"
        f"{depth:.3f}+{(1.0 - depth):.3f}*abs(t-{center:.2f})/{half_w:.2f},1.0)"
    )


def make_breeze_bridge(dst: Path, dur: float = 3.6, seed: int = 2018, vol_db: float = -26.5) -> None:
    half = dur / 2.0
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi",
        "-i", f"anoisesrc=color=pink:amplitude=0.35:sample_rate=48000:duration={dur:.2f}:seed={seed}",
        "-af", (
            "highpass=f=180,lowpass=f=950,"
            "pan=stereo|c0=0.9*c0|c1=0.85*c0,"
            f"afade=t=in:st=0:d={half:.2f}:curve=qsin,"
            f"afade=t=out:st={half:.2f}:d={half:.2f}:curve=qsin,"
            f"volume={vol_db:.1f}dB,aresample=48000"
        ),
        "-ac", "2", "-c:a", "pcm_s16le", str(dst),
    ], check=True)


def build_score(
    out_path: Path,
    t_act1_2: float,
    t_act2_3: float,
    t_act3_4: float,
    t_act4_5: float,
    total_dur: float,
) -> None:
    for p in (SRC_MOV1, SRC_MOV2):
        if not p.is_file():
            raise FileNotFoundError(f"Missing audio asset: {p}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_path.parent / "_score_parts_v3"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    gap_half = 0.50  # 1.00s genuine music breathing silence at Yufuin transition
    m1_end = min(probe_dur(SRC_MOV1), t_act4_5 - gap_half)
    m2_start = t_act4_5 + gap_half
    m2_dur = min(probe_dur(SRC_MOV2), total_dur - m2_start)

    assert m1_end >= (t_act4_5 - gap_half) - 0.1, f"Mov1 too short: {m1_end} vs {t_act4_5 - gap_half}"
    assert m2_dur >= (total_dur - m2_start) - 0.1, f"Mov2 too short: {m2_dur} vs {total_dur - m2_start}"

    # 1. Movement I: warm winter acoustic guitar (Acts I-IV: Hakata, Dazaifu, Mojiko, OPAM, Beppu)
    #    IMPORTANT: EQ + loudnorm FIRST, then afade & breathing dips so loudnorm cannot fight fades!
    p1 = tmp_dir / "m1_long_nights.wav"
    dip1 = volume_dip_expr(t_act1_2, half_w=0.55, depth=0.69)
    dip2 = volume_dip_expr(t_act2_3, half_w=0.55, depth=0.69)
    dip3 = volume_dip_expr(t_act3_4, half_w=0.55, depth=0.69)
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(SRC_MOV1),
        "-t", f"{m1_end:.3f}",
        "-af", (
            f"{UNIFIED_EQ},{LOUDNORM},aresample=48000,"
            "afade=t=in:st=0:d=1.60:curve=qsin,"
            f"afade=t=out:st={max(0.5, m1_end - 3.60):.3f}:d=3.60:curve=exp,"
            f"volume='{dip1}':eval=frame,"
            f"volume='{dip2}':eval=frame,"
            f"volume='{dip3}':eval=frame"
        ),
        "-ac", "2", "-c:a", "pcm_s16le", str(p1),
    ], check=True)

    # 2. Movement II: gentle piano & strings (Act V: Yufuin no Mori, Yufuin, Kinrin Lake & Finale)
    #    IMPORTANT: EQ + loudnorm FIRST, then slow 3.20s tri fade-in and 5.20s exp fade-out!
    p2 = tmp_dir / "m2_piano_strings.wav"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(SRC_MOV2),
        "-t", f"{m2_dur:.3f}",
        "-af", (
            f"{UNIFIED_EQ},{LOUDNORM},aresample=48000,"
            "afade=t=in:st=0:d=3.20:curve=tri,"
            f"afade=t=out:st={max(0.5, m2_dur - 5.20):.3f}:d=5.20:curve=exp"
        ),
        "-ac", "2", "-c:a", "pcm_s16le", str(p2),
    ], check=True)

    # 3. Soft winter-breeze ambient bridge across the 1.00s breathing gap at Yufuin transition
    breeze = tmp_dir / "breeze_yufuin.wav"
    make_breeze_bridge(breeze, dur=3.6, seed=2018, vol_db=-26.5)

    inputs = ["-i", str(p1), "-i", str(p2), "-i", str(breeze)]
    mix_labels = ["[a0]", "[a1]", "[a2]"]
    filter_parts = [
        "[0:a]adelay=0|0[a0]",
        f"[1:a]adelay={int(round(m2_start * 1000))}|{int(round(m2_start * 1000))}[a1]",
        f"[2:a]adelay={int(round((t_act4_5 - 1.8) * 1000))}|{int(round((t_act4_5 - 1.8) * 1000))}[a2]",
    ]

    if SFX_CHIMES.is_file():
        chime_wav = tmp_dir / "chime_yufuin.wav"
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(SFX_CHIMES), "-t", "3.0",
            "-af", (
                "highpass=f=300,lowpass=f=7000,"
                "afade=t=in:st=0:d=0.45:curve=qsin,"
                "afade=t=out:st=1.4:d=1.6:curve=qsin,"
                "volume=-25.0dB,aresample=48000"
            ),
            "-ac", "2", "-c:a", "pcm_s16le", str(chime_wav),
        ], check=True)
        inputs.extend(["-i", str(chime_wav)])
        mix_labels.append("[a3]")
        filter_parts.append(
            f"[3:a]adelay={int(round((t_act4_5 - 0.5) * 1000))}|{int(round((t_act4_5 - 0.5) * 1000))}[a3]"
        )

    n_mix = len(mix_labels)
    fc = ";".join(filter_parts) + (
        f";{''.join(mix_labels)}amix=inputs={n_mix}:normalize=0:duration=longest,"
        f"{GLUE_REVERB},alimiter=limit=0.92,aresample=48000[out]"
    )

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", fc,
        "-map", "[out]",
        "-t", f"{total_dur:.3f}",
        "-ac", "2", "-c:a", "pcm_s16le",
        str(out_path),
    ], check=True)
    print(
        f"BUILT V3 SCORE: {out_path} ({total_dur:.2f}s | "
        f"m1=0.00->{m1_end:.2f}s | gap=1.00s | m2={m2_start:.2f}->{m2_start + m2_dur:.2f}s ({m2_dur:.2f}s))"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--t-act1-2", type=float, required=True)
    parser.add_argument("--t-act2-3", type=float, required=True)
    parser.add_argument("--t-act3-4", type=float, required=True)
    parser.add_argument("--t-act4-5", type=float, required=True)
    parser.add_argument("--total-dur", type=float, required=True)
    args = parser.parse_args()
    build_score(
        out_path=args.out,
        t_act1_2=args.t_act1_2,
        t_act2_3=args.t_act2_3,
        t_act3_4=args.t_act3_4,
        t_act4_5=args.t_act4_5,
        total_dur=args.total_dur,
    )


if __name__ == "__main__":
    main()

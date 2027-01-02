#!/usr/bin/env python3
"""Build a cohesive 3-movement WAV score with breathing gaps, ambient bridges, EQ & glue reverb.

Exact timeline alignment to fadeblack (0.90s) chapter transitions in projects/kansai_autumn_2016.py:
  - t_act1_2 =  61.40s  (Kyoto Takao  -> Mt. Hiei / Hiyoshi Taisha)
  - t_mov1_2 = 109.65s  (Hiyoshi      -> Nara Park Deer / Todai-ji)     [Mov I  -> Mov II]
  - t_act3_4 = 151.95s  (Dotonbori    -> Osaka Cafe & Ginkgo)
  - t_mov2_3 = 187.25s  (Osaka Stn    -> Kobe Arboretum & Finale)       [Mov II -> Mov III]
  - total    = 241.00s  (video ends at ~238.95s incl. 6.00s outro hold)

Audio craftsmanship (v4):
  1. Breathing gaps between movements (NO beat clash!):
     - Mov I ends at 109.35s (2.4s qsin fade-out), 0.65s music breathing gap
     - Mov II runs 110.00s - 186.90s (1.8s fade-in, 2.6s qsin fade-out), 0.75s music breathing gap
     - Mov III runs 187.65s - 241.00s (2.2s fade-in, tail-aligned to Romantic's natural ending chord)
  2. Ambient autumn breeze bridge (band-pass filtered stereo pink noise, -27 dB, 3.2-3.4s bell envelope)
     placed across all 4 fadeblack chapter boundaries, plus subtle wind chimes (-25 dB) at temple boundaries.
  3. Unified EQ (highpass 35Hz, gentle lowshelf -1.5dB@110Hz, highshelf -1.8dB@8.5kHz) +
     loudness matching (loudnorm I=-16.0 TP=-1.5 LRA=9) + consistent subtle room reverb glue on master bus.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

AJ_DIR = Path.home() / "Music" / "audiojungle"
INST_DIR = Path.home() / "Music" / "Instrumental Music"

SRC_GUITAR_CALM = INST_DIR / "my-thoughts-are-with-you_zkNYWzHd.mp3"
SRC_ACOUSTIC = INST_DIR / "acoustic-loop-10_zyj2_N4u.mp3"
SRC_PIANO = AJ_DIR / "romantic-2025-01-16-01-05-12-utc" / "Romantic.wav"
SFX_CHIMES = INST_DIR / "jg-032316-sfx-wind-chimes-1 (1).mp3"

DEFAULT_OUT = Path("tmp/selected_photos_kansai_autumn_2016/kansai_autumn_2016_score.wav")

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


def volume_dip_expr(center: float, half_w: float = 0.45, depth: float = 0.71) -> str:
    """Smooth linear breathing dip (~ -3.0 dB at center)."""
    a = center - half_w
    b = center + half_w
    return (
        f"if(between(t,{a:.2f},{b:.2f}),"
        f"{depth:.3f}+{(1.0 - depth):.3f}*abs(t-{center:.2f})/{half_w:.2f},1.0)"
    )


def make_breeze_bridge(dst: Path, dur: float = 3.4, seed: int = 42, vol_db: float = -27.0) -> None:
    """Synthesize a soft stereo autumn-leaf breeze bed (no harsh hiss)."""
    half = dur / 2.0
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi",
        "-i", f"anoisesrc=color=pink:amplitude=0.35:sample_rate=48000:duration={dur:.2f}:seed={seed}",
        "-af", (
            f"highpass=f=180,lowpass=f=950,"
            f"pan=stereo|c0=0.9*c0|c1=0.85*c0,"
            f"afade=t=in:st=0:d={half:.2f}:curve=qsin,"
            f"afade=t=out:st={half:.2f}:d={half:.2f}:curve=qsin,"
            f"volume={vol_db:.1f}dB,aresample=48000"
        ),
        "-ac", "2", "-c:a", "pcm_s16le", str(dst),
    ], check=True)


def build_score(
    out_path: Path,
    t_act1_2: float = 61.40,
    t_mov1_2: float = 109.65,
    t_act3_4: float = 151.95,
    t_mov2_3: float = 187.25,
    total_dur: float = 241.00,
) -> None:
    for p in (SRC_GUITAR_CALM, SRC_ACOUSTIC, SRC_PIANO, SFX_CHIMES):
        if not p.is_file():
            raise FileNotFoundError(f"Missing audio asset: {p}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_path.parent / "_score_parts"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # Exact segment windows with genuine breathing silence at song changes
    m1_end = t_mov1_2 - 0.30          # 109.35s
    m2_start = t_mov1_2 + 0.35        # 110.00s (0.65s gap)
    m2_end = t_mov2_3 - 0.35          # 186.90s
    m3_start = t_mov2_3 + 0.40        # 187.65s (0.75s gap)
    m2_dur = m2_end - m2_start        # 76.90s
    m3_dur = total_dur - m3_start     # 53.35s

    # 1. Movement I: Calm fingerstyle guitar (Takao & Mt. Hiei)
    p1 = tmp_dir / "v4_m1_guitar_calm.wav"
    dip1 = volume_dip_expr(t_act1_2, half_w=0.45, depth=0.71)
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(SRC_GUITAR_CALM),
        "-t", f"{m1_end:.3f}",
        "-af", (
            f"afade=t=in:st=0:d=1.6:curve=qsin,"
            f"afade=t=out:st={m1_end - 2.40:.3f}:d=2.40:curve=qsin,"
            f"volume='{dip1}':eval=frame,"
            f"{UNIFIED_EQ},{LOUDNORM},aresample=48000"
        ),
        "-ac", "2", "-c:a", "pcm_s16le", str(p1),
    ], check=True)

    # 2. Movement II: Warm Acoustic Guitar (Nara & Osaka daily)
    p2 = tmp_dir / "v4_m2_acoustic.wav"
    m2_local_dip = t_act3_4 - m2_start
    dip2 = volume_dip_expr(m2_local_dip, half_w=0.45, depth=0.71)
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(SRC_ACOUSTIC),
        "-i", str(SRC_ACOUSTIC),
        "-filter_complex", (
            f"[0:a][1:a]acrossfade=d=2.5:c1=qsin:c2=qsin,"
            f"atrim=0:{m2_dur:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=1.80:curve=qsin,"
            f"afade=t=out:st={m2_dur - 2.60:.3f}:d=2.60:curve=qsin,"
            f"volume='{dip2}':eval=frame,"
            f"{UNIFIED_EQ},{LOUDNORM},aresample=48000[aout]"
        ),
        "-map", "[aout]", "-ac", "2", "-c:a", "pcm_s16le", str(p2),
    ], check=True)

    # 3. Movement III: Romantic solo piano, tail-aligned to natural ending chord & reverb
    piano_src_dur = probe_dur(SRC_PIANO)
    piano_end = min(piano_src_dur, 126.80)
    piano_start = max(0.0, piano_end - m3_dur)
    p3 = tmp_dir / "v4_m3_piano.wav"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{piano_start:.3f}", "-t", f"{piano_end - piano_start:.3f}",
        "-i", str(SRC_PIANO),
        "-af", (
            f"afade=t=in:st=0:d=2.20:curve=qsin,"
            f"{UNIFIED_EQ},{LOUDNORM},aresample=48000"
        ),
        "-ac", "2", "-c:a", "pcm_s16le", str(p3),
    ], check=True)

    # 4. Ambient breeze bridges at all 4 fadeblack chapter transitions
    breezes = []
    for idx, (tc, dur, seed) in enumerate([
        (t_act1_2, 3.2, 11),
        (t_mov1_2, 3.4, 23),
        (t_act3_4, 3.2, 37),
        (t_mov2_3, 3.4, 53),
    ]):
        bp = tmp_dir / f"v4_breeze_{idx}.wav"
        make_breeze_bridge(bp, dur=dur, seed=seed, vol_db=-27.0)
        breezes.append((bp, max(0, int(round((tc - dur / 2.0) * 1000)))))

    # Assemble master bed: base silence + delayed movements + breeze bridges + subtle temple wind chimes + glue reverb
    inputs = ["-i", str(p1), "-i", str(p2), "-i", str(p3), "-i", str(SFX_CHIMES)]
    for bp, _ in breezes:
        inputs += ["-i", str(bp)]

    m2_ms = int(round(m2_start * 1000))
    m3_ms = int(round(m3_start * 1000))
    ch1_ms = max(0, int(round((t_act1_2 - 0.6) * 1000)))
    ch2_ms = max(0, int(round((t_mov1_2 - 0.6) * 1000)))

    fc_parts = [
        f"anullsrc=channel_layout=stereo:sample_rate=48000:d={total_dur:.2f}[bed]",
        f"[0:a]aresample=48000[m1]",
        f"[1:a]adelay={m2_ms}|{m2_ms},aresample=48000[m2]",
        f"[2:a]adelay={m3_ms}|{m3_ms},aresample=48000[m3]",
        f"[3:a]atrim=0:4.6,afade=t=in:st=0:d=0.5,afade=t=out:st=2.6:d=2.0,volume=-25dB,aresample=48000,asplit=2[cs1][cs2]",
        f"[cs1]adelay={ch1_ms}|{ch1_ms}[ch1]",
        f"[cs2]adelay={ch2_ms}|{ch2_ms}[ch2]",
    ]
    mix_labels = ["[bed]", "[m1]", "[m2]", "[m3]", "[ch1]", "[ch2]"]
    for idx, (_, delay_ms) in enumerate(breezes):
        in_i = 4 + idx
        lbl = f"br{idx}"
        fc_parts.append(f"[{in_i}:a]adelay={delay_ms}|{delay_ms},aresample=48000[{lbl}]")
        mix_labels.append(f"[{lbl}]")

    fc_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        f"{GLUE_REVERB},alimiter=limit=0.95[aout]"
    )

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", "[aout]",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_path),
    ], check=True)

    final_dur = probe_dur(out_path)
    meta = {
        "out": str(out_path),
        "total_sec": round(final_dur, 2),
        "movements": [
            {"name": "Calm Fingerstyle Guitar (Takao & Mt. Hiei)", "range_sec": [0.0, round(m1_end, 2)]},
            {"name": "Breathing Gap + Breeze + Chimes #1", "range_sec": [round(m1_end, 2), round(m2_start, 2)]},
            {"name": "Acoustic Guitar (Nara & Osaka Daily)", "range_sec": [round(m2_start, 2), round(m2_end, 2)]},
            {"name": "Breathing Gap + Breeze #2", "range_sec": [round(m2_end, 2), round(m3_start, 2)]},
            {"name": "Romantic Piano (Kobe & Tennoji Finale)", "range_sec": [round(m3_start, 2), round(final_dur, 2)]},
        ],
        "chapter_fadeblack_midpoints_sec": {
            "act1_to_act2": t_act1_2,
            "mov1_to_mov2": t_mov1_2,
            "act3_to_act4": t_act3_4,
            "mov2_to_mov3": t_mov2_3,
        },
        "piano_tail_start_sec": round(piano_start, 2),
        "eq": UNIFIED_EQ,
        "loudnorm": LOUDNORM,
        "glue_reverb": GLUE_REVERB,
    }
    out_path.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Built v4 score {out_path} ({final_dur:.2f}s) | m1_end={m1_end:.2f} m2={m2_start:.2f}-{m2_end:.2f} m3_start={m3_start:.2f} piano_start={piano_start:.2f}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    build_score(args.out)


if __name__ == "__main__":
    main()

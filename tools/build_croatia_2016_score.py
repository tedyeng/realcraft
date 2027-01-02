#!/usr/bin/env python3
"""Build a unified, normalized 4-movement WAV score from 100% never-used AudioJungle tracks.

Tracks (all verified unused across every project on origin/main):
  1. Movement I–II (Dubrovnik + Run on the Wall + Half Marathon + GPX):
     audiojungle-17372429-upbeat-music/wav/Energetic Upbeat Music (long version).wav (160.8s)
  2. Movement III (Split & Plitvice Lakes National Park):
     ~/Music/Instrumental Music/propizio-chitarra_fyhsorr_.mp3 (175.9s)
  3. Movement IV (Zagreb, Ljubljana, Caves & Lake Bled):
     audiojungle-17141823-epic-three/Epic Three.wav (136.7s)
  4. Movement V (Lake Bled Timelapses & Imperial Vienna Finale):
     audiojungle-23124941-schubert-serenade/Schubert Serenade.wav (348.4s, natural end ~344.5s)
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

MUSIC_DIR = Path.home() / "Music" / "audiojungle"
INSTRUMENTAL_DIR = Path.home() / "Music" / "Instrumental Music"
DEFAULT_OUT = Path("tmp/selected_photos_croatia_slovenia_vienna_2016/croatia_2016_score.wav")

TRACKS = [
    ("upbeat_dubrovnik", MUSIC_DIR / "audiojungle-17372429-upbeat-music/wav/Energetic Upbeat Music (long version).wav"),
    ("guitar_split_plitvice", INSTRUMENTAL_DIR / "propizio-chitarra_fyhsorr_.mp3"),
    ("epic_three", MUSIC_DIR / "audiojungle-17141823-epic-three/Epic Three.wav"),
    ("schubert", MUSIC_DIR / "audiojungle-23124941-schubert-serenade/Schubert Serenade.wav"),
]


def probe_dur(p: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(p)],
        text=True,
    ).strip()
    return float(out)


def build_score(
    out_path: Path,
    durs: tuple[float, float, float, float],
    crossfade: float = 3.0,
) -> None:
    for label, p in TRACKS:
        if not p.is_file():
            raise FileNotFoundError(f"Missing track [{label}]: {p}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_path.parent / "_score_parts"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    part_paths = []
    # For the final track (Schubert Serenade, 348.4s), trim from the tail so it ends on its natural cadence at 344.5s!
    schubert_total = probe_dur(TRACKS[3][1])
    schubert_end = min(schubert_total, 345.0)
    schubert_dur = durs[3]
    schubert_start = max(0.0, schubert_end - schubert_dur)

    configs = [
        (TRACKS[0][0], TRACKS[0][1], 0.0, durs[0] + crossfade),
        (TRACKS[1][0], TRACKS[1][1], 0.0, durs[1] + crossfade),
        (TRACKS[2][0], TRACKS[2][1], 0.0, durs[2] + crossfade),
        (TRACKS[3][0], TRACKS[3][1], schubert_start, schubert_dur),
    ]

    for idx, (label, src, start, dur) in enumerate(configs):
        dst = tmp_dir / f"{idx}_{label}.wav"
        src_dur = probe_dur(src)
        actual_dur = min(dur, max(5.0, src_dur - start))
        # Gentle fade-in for trimmed Schubert start so it enters seamlessly
        af_parts = []
        if idx == 3 and start > 1.0:
            af_parts.append("afade=t=in:st=0:d=3.0")
        af_parts.append("loudnorm=I=-15.5:TP=-1.5:LRA=11")
        af_parts.append("aresample=48000")
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start:.3f}", "-t", f"{actual_dur:.3f}",
            "-i", str(src),
            "-af", ",".join(af_parts),
            "-ac", "2", "-c:a", "pcm_s16le",
            str(dst),
        ]
        subprocess.run(cmd, check=True)
        part_paths.append(dst)
        print(f"  part {idx} [{label}]: start={start:.1f}s dur={actual_dur:.1f}s (src={src_dur:.1f}s)")

    # Chain acrossfade across all 4 movements
    inputs = []
    for p in part_paths:
        inputs += ["-i", str(p)]
    fc = (
        f"[0:a][1:a]acrossfade=d={crossfade}:c1=tri:c2=tri[a01];"
        f"[a01][2:a]acrossfade=d={crossfade}:c1=tri:c2=tri[a012];"
        f"[a012][3:a]acrossfade=d={crossfade}:c1=tri:c2=tri[aout]"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", fc,
        "-map", "[aout]",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_path),
    ]
    subprocess.run(cmd, check=True)
    final_dur = probe_dur(out_path)
    meta = {
        "out": str(out_path),
        "total_sec": round(final_dur, 2),
        "crossfade_sec": crossfade,
        "movements": [
            {"label": c[0], "file": str(c[1]), "start": round(c[2], 2), "dur": round(c[3], 2)}
            for c in configs
        ],
    }
    (out_path.with_suffix(".json")).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Built unified score: {out_path} ({final_dur:.2f}s)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--d1", type=float, default=140.0, help="Movement 1+2 duration (Dubrovnik + HM)")
    ap.add_argument("--d2", type=float, default=130.0, help="Movement 3 duration (Split + Plitvice)")
    ap.add_argument("--d3", type=float, default=120.0, help="Movement 4 duration (Zagreb/Ljubljana/Caves/Bled)")
    ap.add_argument("--d4", type=float, default=110.0, help="Movement 5 duration (Bled TL + Vienna Finale)")
    ap.add_argument("--crossfade", type=float, default=1.2)
    args = ap.parse_args()
    build_score(args.out, (args.d1, args.d2, args.d3, args.d4), crossfade=args.crossfade)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Audio beat detection, music bed generation, and dynamic mixing filters for ReelCraft."""

import subprocess
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from reelcraft.models import EditionSpec, FFMPEG_BIN, ThemeProject, beats


def detect_bgm_beats(project: ThemeProject, ed_key: str, max_sec: float = 90.0):
    """對指定版本的配樂進行音訊能量包絡（Onset Envelope）分析，自動列出顯著鼓點與重拍秒數供 beat_anchor 對拍使用。"""
    ed = project.editions[ed_key]
    if not project.music_dir or not ed.bgm_tracks:
        print(f"[提示] 版本 {ed_key} 未設定配樂。")
        return
    track_path = project.music_dir / ed.bgm_tracks[0]
    if not track_path.exists():
        print(f"[錯誤] 找不到配樂檔案：{track_path}")
        return

    sr = 22050
    cmd = [
        FFMPEG_BIN, "-v", "error", "-t", f"{max_sec:.1f}",
        "-i", str(track_path), "-ac", "1", "-ar", str(sr),
        "-f", "s16le", "-",
    ]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if len(samples) < sr:
        print("[提示] 配樂長度過短，無法分析鼓點。")
        return

    hop = int(sr * 0.02)  # 20ms (50Hz)
    n_frames = len(samples) // hop
    frames = samples[: n_frames * hop].reshape((n_frames, hop))
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-9)
    onset = np.maximum(0.0, np.diff(rms, prepend=rms[0]))
    kernel = np.hanning(5)
    kernel /= kernel.sum()
    onset_smooth = np.convolve(onset, kernel, mode="same")

    # 估計全域 BPM (80 ~ 160 BPM)
    ac = np.correlate(onset_smooth - onset_smooth.mean(), onset_smooth - onset_smooth.mean(), mode="full")
    ac = ac[len(ac) // 2 :]
    min_lag, max_lag = int(round(60.0 / 160.0 / 0.02)), int(round(60.0 / 75.0 / 0.02))
    best_lag = min_lag + int(np.argmax(ac[min_lag : min(max_lag, len(ac))]))
    est_bpm = round(60.0 / (best_lag * 0.02), 1)

    thresh = float(np.percentile(onset_smooth, 82))
    p95 = float(np.percentile(onset_smooth, 95))
    min_dist = int(round(0.42 / 0.02))  # 最小間距 0.42s
    peaks = []
    last_idx = -min_dist
    for idx in range(2, len(onset_smooth) - 2):
        val = float(onset_smooth[idx])
        if val >= thresh and val >= onset_smooth[idx - 1] and val >= onset_smooth[idx + 1]:
            if idx - last_idx >= min_dist:
                peaks.append((idx * 0.02, val))
                last_idx = idx
            elif peaks and val > peaks[-1][1]:
                peaks[-1] = (idx * 0.02, val)
                last_idx = idx

    print("\n" + "=" * 78)
    print(f"  🎵 配樂鼓點／重拍自動偵測：{track_path.name}")
    print(f"  預估曲速：約 {est_bpm} BPM（建議拍長參考：4拍={beats(4, est_bpm):.2f}s, 5拍={beats(5, est_bpm):.2f}s, 8拍={beats(8, est_bpm):.2f}s）")
    print("=" * 78)
    print(f"{'#':>3} | {'配樂時間碼':<12} | {'秒數 (beat_anchor)':<18} | {'強度':<10}")
    print("-" * 78)
    for i, (ts, val) in enumerate(peaks[:45], start=1):
        mm = int(ts // 60)
        ss = ts - mm * 60
        star = "★★★ 主強拍" if val >= p95 else "★ 節拍點"
        print(f"{i:>3} | {mm:02d}:{ss:05.2f}     | {ts:>8.2f}s          | {star}")
    print("=" * 78 + "\n")


def build_music_bed(
    music_dir: Path,
    ed: EditionSpec,
    total_dur: float,
    out_wav: Path,
    chapter2_start: float = 132.0,
    fade_in_sec: float = 1.0,
    fade_out_sec: float = 3.0,
    bgm_start_override: Optional[float] = None,
):
    track_paths = [music_dir / rel for rel in ed.bgm_tracks]
    fade_st = max(0.0, total_dur - fade_out_sec)
    eff_bgm_start = bgm_start_override if bgm_start_override is not None else ed.bgm_start
    gain_filter = "loudnorm=I=-16:TP=-1.5:LRA=11" if ed.bgm_loudnorm else "volume=-2.5dB"

    if ed.bgm_mode == "single" or len(track_paths) == 1:
        ss_args = ["-ss", f"{eff_bgm_start:.3f}"] if eff_bgm_start > 0 else []
        fc = (
            f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,"
            f"atrim=0:{total_dur:.3f},{gain_filter},"
            f"afade=t=in:st=0:d={fade_in_sec:.2f},afade=t=out:st={fade_st:.3f}:d={fade_out_sec:.2f}[aout]"
        )
        subprocess.run([FFMPEG_BIN, "-y", "-v", "error", *ss_args, "-i", str(track_paths[0]), "-filter_complex", fc, "-map", "[aout]", str(out_wav)], check=True)

    elif ed.bgm_mode == "two_chapter" and len(track_paths) >= 2:
        p1_dur = min(131.0, chapter2_start - 1.5)
        p1_fade = max(0.0, p1_dur - 2.5)
        gap_dur = 5.0
        rem_dur = max(10.0, total_dur - p1_dur - gap_dur)
        inputs = []
        for tp in track_paths:
            inputs += ["-i", str(tp)]

        if len(track_paths) == 2:
            m2_chain = f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=0:{rem_dur:.3f},afade=t=in:st=0:d=1.5[m2];"
        else:
            m2_chain = (
                "[1:a]aformat=sample_rates=48000:channel_layouts=stereo[m2a];"
                "[2:a]aformat=sample_rates=48000:channel_layouts=stereo[m2b];"
                f"[m2a][m2b]acrossfade=d=3.0:c1=tri:c2=tri,apad,atrim=0:{rem_dur:.3f},afade=t=in:st=0:d=1.5[m2];"
            )
        fc = (
            f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{p1_dur:.3f},"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={p1_fade:.3f}:d=2.5[m1];"
            f"aevalsrc=0:c=stereo:s=48000:d={gap_dur:.3f}[sil];"
            + m2_chain +
            "[m1][sil][m2]concat=n=3:v=0:a=1,apad,"
            f"atrim=0:{total_dur:.3f},{gain_filter},"
            f"afade=t=out:st={fade_st:.3f}:d=3.2[aout]"
        )
        subprocess.run([FFMPEG_BIN, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[aout]", str(out_wav)], check=True)

    else:
        inputs = []
        norm_lines = []
        for i, tp in enumerate(track_paths):
            if i == 0 and eff_bgm_start > 0:
                inputs += ["-ss", f"{eff_bgm_start:.3f}", "-i", str(tp)]
            else:
                inputs += ["-i", str(tp)]
            norm_lines.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo[a{i}]")
        prev = "[a0]"
        xf_lines = []
        for i in range(1, len(track_paths)):
            out_lbl = f"[ax{i}]" if i < len(track_paths) - 1 else "[achain]"
            xf_lines.append(f"{prev}[a{i}]acrossfade=d=2.5:c1=tri:c2=tri{out_lbl}")
            prev = out_lbl
        tail = (
            f"{prev}apad,atrim=0:{total_dur:.3f},{gain_filter},"
            f"afade=t=in:st=0:d={fade_in_sec:.2f},afade=t=out:st={fade_st:.3f}:d={fade_out_sec:.2f}[aout]"
        )
        fc = ";".join(norm_lines + xf_lines + [tail])
        subprocess.run([FFMPEG_BIN, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[aout]", str(out_wav)], check=True)


def build_dynamic_audio_filters(ed: EditionSpec, clip_events: List[dict]) -> Tuple[str, str]:
    """根據各分鏡之 ambient / mute / duck_bgm 設定，建立不破壞視訊快取的動態環境音與配樂閃避濾鏡鏈。"""
    base_amb = max(0.001, float(ed.ambient_volume))
    ramp = max(0.0, float(getattr(ed, "audio_ramp_sec", 0.0)))
    amb_chain = [f"[0:a]highpass=f=150,volume={base_amb:.4f}"]
    mus_chain = ["[1:a]aformat=sample_rates=48000:channel_layouts=stereo"]

    for ev in clip_events:
        c_item = ev["item"]
        st, et = ev["timeline_start"], ev["timeline_end"]
        is_mute = bool(c_item.get("mute", False))
        custom_amb = c_item.get("ambient")
        duck = c_item.get("duck_bgm")

        if is_mute:
            amb_chain.append(f"volume=0.0:enable='between(t,{st:.3f},{et:.3f})'")
        elif custom_amb is not None:
            ratio = max(0.0, float(custom_amb)) / base_amb
            if ramp > 0.0:
                span = max(0.05, et - st)
                fi = min(0.35, span / 3.0)
                fo = min(0.50, span / 3.0)
                amb_expr = (
                    f"if(between(t,{st:.3f},{et:.3f}),"
                    f"{ratio:.4f}*min(1,(t-{st:.3f})/{fi:.3f})*min(1,({et:.3f}-t)/{fo:.3f}),1)"
                )
                amb_chain.append(f"volume='{amb_expr}':eval=frame")
            else:
                amb_chain.append(f"volume={ratio:.4f}:enable='between(t,{st:.3f},{et:.3f})'")
            if duck is None and float(custom_amb) >= 0.25:
                duck = True

        if duck is not None and duck is not False:
            duck_ratio = (
                max(0.01, min(1.0, float(duck)))
                if (isinstance(duck, (int, float)) and not isinstance(duck, bool))
                else float(ed.bgm_duck_ratio)
            )
            if ramp > 0.0:
                rs = max(0.0, st - ramp)
                re = et + ramp
                mus_expr = (
                    f"if(lt(t,{rs:.3f}),1,"
                    f"if(lt(t,{st:.3f}),1-(1-{duck_ratio:.3f})*(t-{rs:.3f})/{max(0.001, st - rs):.3f},"
                    f"if(lte(t,{et:.3f}),{duck_ratio:.3f},"
                    f"if(lt(t,{re:.3f}),{duck_ratio:.3f}+(1-{duck_ratio:.3f})*(t-{et:.3f})/{ramp:.3f},1))))"
                )
                mus_chain.append(f"volume='{mus_expr}':eval=frame")
            else:
                mus_chain.append(f"volume={duck_ratio:.3f}:enable='between(t,{st:.3f},{et:.3f})'")

    if ramp > 0.0:
        amb_chain.append(
            "equalizer=f=2800:t=q:w=1.2:g=2.5,"
            "acompressor=threshold=-28dB:ratio=3.5:attack=10:release=150:makeup=2,"
            "alimiter=limit=0.90:attack=5:release=50"
        )

    return ",".join(amb_chain) + "[amb]", ",".join(mus_chain) + "[mus]"

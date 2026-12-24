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
    lag_slice = ac[min_lag : min(max_lag, len(ac))]
    if lag_slice.size > 0:
        best_lag = min_lag + int(np.argmax(lag_slice))
        est_bpm = round(60.0 / (best_lag * 0.02), 1)
    else:
        est_bpm = 100.0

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
    fade_out_curve: str = "tri",
):
    track_paths = [music_dir / rel for rel in ed.bgm_tracks]
    fade_st = max(0.0, total_dur - fade_out_sec)
    eff_bgm_start = bgm_start_override if bgm_start_override is not None else ed.bgm_start
    gain_filter = "loudnorm=I=-16:TP=-1.5:LRA=11" if ed.bgm_loudnorm else "volume=-2.5dB"
    curve_arg = f":curve={fade_out_curve}" if fade_out_curve and fade_out_curve != "tri" else ""
    fade_out_expr = f"afade=t=out:st={fade_st:.3f}:d={fade_out_sec:.2f}{curve_arg}"

    if ed.bgm_mode == "single" or len(track_paths) == 1:
        ss_args = ["-ss", f"{eff_bgm_start:.3f}"] if eff_bgm_start > 0 else []
        fc = (
            f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,"
            f"atrim=0:{total_dur:.3f},{gain_filter},"
            f"afade=t=in:st=0:d={fade_in_sec:.2f},{fade_out_expr}[aout]"
        )
        subprocess.run([FFMPEG_BIN, "-y", "-v", "error", *ss_args, "-i", str(track_paths[0]), "-filter_complex", fc, "-map", "[aout]", str(out_wav)], check=True)

    elif ed.bgm_mode == "two_chapter" and len(track_paths) >= 2:
        raw_p1 = (chapter2_start - 1.5) if chapter2_start > 3.0 else (total_dur * 0.5 - 1.5)
        p1_dur = max(3.0, min(131.0, raw_p1))
        p1_fade_dur = min(2.5, p1_dur * 0.5)
        p1_fade = max(0.0, p1_dur - p1_fade_dur)
        gap_dur = 5.0
        rem_dur = max(10.0, total_dur - p1_dur - gap_dur)
        inputs = []
        for idx, tp in enumerate(track_paths):
            if idx == 0 and eff_bgm_start > 0:
                inputs += ["-ss", f"{eff_bgm_start:.3f}", "-i", str(tp)]
            else:
                inputs += ["-i", str(tp)]

        ch2_norm_lines = []
        for idx in range(1, len(track_paths)):
            ch2_norm_lines.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[m2_{idx}]")
        if len(track_paths) == 2:
            m2_chain = (
                f"{ch2_norm_lines[0]};"
                f"[m2_1]apad,atrim=0:{rem_dur:.3f},afade=t=in:st=0:d=1.5[m2];"
            )
        else:
            xf_parts = []
            prev_m2 = "[m2_1]"
            for idx in range(2, len(track_paths)):
                out_lbl = f"[m2x_{idx}]" if idx < len(track_paths) - 1 else "[m2_joined]"
                xf_parts.append(f"{prev_m2}[m2_{idx}]acrossfade=d=3.0:c1=tri:c2=tri{out_lbl}")
                prev_m2 = out_lbl
            m2_chain = (
                ";".join(ch2_norm_lines + xf_parts)
                + f";{prev_m2}apad,atrim=0:{rem_dur:.3f},afade=t=in:st=0:d=1.5[m2];"
            )
        fc = (
            f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=0:{p1_dur:.3f},"
            f"afade=t=in:st=0:d={min(fade_in_sec, p1_dur * 0.5):.2f},afade=t=out:st={p1_fade:.3f}:d={p1_fade_dur:.2f}[m1];"
            f"aevalsrc=0:c=stereo:s=48000:d={gap_dur:.3f}[sil];"
            + m2_chain +
            "[m1][sil][m2]concat=n=3:v=0:a=1,apad,"
            f"atrim=0:{total_dur:.3f},{gain_filter},"
            f"{fade_out_expr}[aout]"
        )
        subprocess.run([FFMPEG_BIN, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[aout]", str(out_wav)], check=True)

    else:
        inputs = []
        norm_lines = []
        try:
            from reelcraft.music import analyze_bgm_track
        except Exception:
            analyze_bgm_track = None

        for i, tp in enumerate(track_paths):
            offset_i = eff_bgm_start if (i == 0 and eff_bgm_start > 0) else 0.0
            if offset_i > 0:
                inputs += ["-ss", f"{offset_i:.3f}", "-i", str(tp)]
            else:
                inputs += ["-i", str(tp)]
            trim_suffix = ""
            if i < len(track_paths) - 1 and analyze_bgm_track is not None:
                try:
                    info = analyze_bgm_track(tp, music_root=music_dir)
                    nat_end = float(info.get("natural_end_sec") or 0.0)
                    full_dur = float(info.get("duration") or 0.0)
                    if info.get("has_natural_tail") and nat_end + 0.8 < full_dur - 0.5:
                        trim_dur = max(5.0, nat_end + 0.8 - offset_i)
                        trim_suffix = f",atrim=0:{trim_dur:.3f},asetpts=PTS-STARTPTS"
                except Exception:
                    pass
            norm_lines.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo{trim_suffix}[a{i}]")
        prev = "[a0]"
        xf_lines = []
        for i in range(1, len(track_paths)):
            out_lbl = f"[ax{i}]" if i < len(track_paths) - 1 else "[achain]"
            xf_lines.append(f"{prev}[a{i}]acrossfade=d=3.0:c1=tri:c2=tri{out_lbl}")
            prev = out_lbl
        tail = (
            f"{prev}apad,atrim=0:{total_dur:.3f},{gain_filter},"
            f"afade=t=in:st=0:d={fade_in_sec:.2f},{fade_out_expr}[aout]"
        )
        fc = ";".join(norm_lines + xf_lines + [tail])
        subprocess.run([FFMPEG_BIN, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[aout]", str(out_wav)], check=True)


def build_dynamic_audio_filters(ed: EditionSpec, clip_events: List[dict]) -> Tuple[str, str]:
    """根據各分鏡之 ambient / mute / duck_bgm 設定，建立不破壞視訊快取的動態環境音與配樂閃避濾鏡鏈。"""
    base_amb = max(0.001, float(ed.ambient_volume))
    ramp = max(0.0, float(getattr(ed, "audio_ramp_sec", 0.0)))
    amb_chain = [f"[0:a]highpass=f=150,volume={base_amb:.4f}"]
    mus_chain = ["[1:a]aformat=sample_rates=48000:channel_layouts=stereo"]

    parsed_events = []
    for ev in clip_events:
        c_item = ev["item"]
        st, et = float(ev["timeline_start"]), float(ev["timeline_end"])
        is_mute = bool(c_item.get("mute", False))
        custom_amb = c_item.get("ambient")
        amb_ratio = None if (is_mute or custom_amb is None) else max(0.0, float(custom_amb)) / base_amb
        eff_duck = (
            True
            if (not is_mute and custom_amb is not None and c_item.get("duck_bgm") is None and float(custom_amb) >= 0.25)
            else c_item.get("duck_bgm")
        )
        if eff_duck is not None and eff_duck is not False:
            duck_ratio: Optional[float] = (
                max(0.01, min(1.0, float(eff_duck)))
                if (isinstance(eff_duck, (int, float)) and not isinstance(eff_duck, bool))
                else float(ed.bgm_duck_ratio)
            )
        else:
            duck_ratio = None
        parsed_events.append((st, et, is_mute, amb_ratio, duck_ratio))

    n_ev = len(parsed_events)
    for i, (st, et, is_mute, amb_ratio, duck_ratio) in enumerate(parsed_events):
        if is_mute:
            amb_chain.append(f"volume=0.0:enable='between(t,{st:.3f},{et:.3f})'")
        elif amb_ratio is not None:
            if ramp > 0.0:
                prev_contig_amb = (
                    i > 0
                    and st <= parsed_events[i - 1][1] + 0.05
                    and parsed_events[i - 1][3] is not None
                )
                next_contig_amb = (
                    i + 1 < n_ev
                    and parsed_events[i + 1][0] <= et + 0.05
                    and parsed_events[i + 1][3] is not None
                )
                eff_st = max(st, parsed_events[i - 1][1]) if prev_contig_amb else st
                span = max(0.05, et - eff_st)
                if prev_contig_amb:
                    in_val = 0.5 * (float(parsed_events[i - 1][3]) + amb_ratio)
                    fi = min(0.18, span / 4.0)
                else:
                    in_val = 1.0
                    fi = min(0.35, span / 3.0)
                if next_contig_amb:
                    out_val = 0.5 * (amb_ratio + float(parsed_events[i + 1][3]))
                    fo = min(0.18, span / 4.0)
                    active_cond = f"gte(t,{eff_st:.3f})*lt(t,{et:.3f})"
                else:
                    out_val = 1.0
                    fo = min(0.50, span / 3.0)
                    active_cond = f"between(t,{eff_st:.3f},{et:.3f})"

                fi_den = max(0.001, fi)
                fo_den = max(0.001, fo)
                t_in_end = eff_st + fi
                t_out_start = et - fo
                in_expr = f"{in_val:.4f}+({amb_ratio - in_val:.4f})*(t-{eff_st:.3f})/{fi_den:.3f}"
                out_expr = f"{out_val:.4f}+({amb_ratio - out_val:.4f})*({et:.3f}-t)/{fo_den:.3f}"
                inner_expr = (
                    f"if(lte(t,{t_in_end:.3f}),{in_expr},"
                    f"if(gt(t,{t_out_start:.3f}),{out_expr},{amb_ratio:.4f}))"
                )
                amb_expr = f"if({active_cond},{inner_expr},1)"
                assert amb_expr.count("(") == amb_expr.count(")"), f"Unbalanced amb_expr: {amb_expr}"
                amb_chain.append(f"volume='{amb_expr}':eval=frame")
            else:
                amb_chain.append(f"volume={amb_ratio:.4f}:enable='between(t,{st:.3f},{et:.3f})'")

        if duck_ratio is not None:
            if ramp > 0.0:
                prev_contig_duck = (
                    i > 0
                    and st <= parsed_events[i - 1][1] + 0.05
                    and parsed_events[i - 1][4] is not None
                )
                next_contig_duck = (
                    i + 1 < n_ev
                    and parsed_events[i + 1][0] <= et + 0.05
                    and parsed_events[i + 1][4] is not None
                )
                eff_st = max(st, parsed_events[i - 1][1]) if prev_contig_duck else st
                span = max(0.05, et - eff_st)

                if prev_contig_duck:
                    prev_duck = float(parsed_events[i - 1][4])
                    pre_branch = f"if(lt(t,{eff_st:.3f}),1,"
                    if abs(duck_ratio - prev_duck) > 1e-4:
                        g_in = min(0.20, span / 4.0)
                        t_g_end = eff_st + g_in
                        mid_entry = (
                            f"if(lt(t,{t_g_end:.3f}),"
                            f"{prev_duck:.3f}+({duck_ratio - prev_duck:.3f})*(t-{eff_st:.3f})/{max(0.001, g_in):.3f},"
                        )
                        close_parens = "))"
                    else:
                        mid_entry = ""
                        close_parens = ")"
                else:
                    rs = max(0.0, eff_st - ramp)
                    pre_branch = (
                        f"if(lt(t,{rs:.3f}),1,"
                        f"if(lt(t,{eff_st:.3f}),1-(1-{duck_ratio:.3f})*(t-{rs:.3f})/{max(0.001, eff_st - rs):.3f},"
                    )
                    mid_entry = ""
                    close_parens = "))"

                if next_contig_duck:
                    plateau_and_tail = f"if(lt(t,{et:.3f}),{duck_ratio:.3f},1)"
                else:
                    re = et + ramp
                    plateau_and_tail = (
                        f"if(lte(t,{et:.3f}),{duck_ratio:.3f},"
                        f"if(lt(t,{re:.3f}),{duck_ratio:.3f}+(1-{duck_ratio:.3f})*(t-{et:.3f})/{ramp:.3f},1))"
                    )

                mus_expr = pre_branch + mid_entry + plateau_and_tail + close_parens
                assert mus_expr.count("(") == mus_expr.count(")"), f"Unbalanced mus_expr: {mus_expr}"
                mus_chain.append(f"volume='{mus_expr}':eval=frame")
            else:
                mus_chain.append(f"volume={duck_ratio:.3f}:enable='between(t,{st:.3f},{et:.3f})'")

    if ramp > 0.0:
        amb_chain.append(
            "equalizer=f=2800:t=q:w=1.2:g=3.0,"
            "acompressor=threshold=-22dB:ratio=2.8:attack=8:release=140:makeup=1.5,"
            "alimiter=limit=0.95:attack=5:release=50"
        )

    return ",".join(amb_chain) + "[amb]", ",".join(mus_chain) + "[mus]"

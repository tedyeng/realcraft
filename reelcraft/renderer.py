"""4K/preview edition rendering pipeline for ReelCraft."""

import concurrent.futures
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Tuple

from reelcraft.audio import build_dynamic_audio_filters, build_music_bed
from reelcraft.cache import (
    get_cached_clip,
    measure_region_luma,
    probe_stream_info,
    resolve_lut_path,
)
from reelcraft.models import FFMPEG_BIN, REPO_ROOT, ThemeProject, use_software_encode, video_encoder_args
from reelcraft.overlays import (
    create_dialogue_subtitle_png,
    create_lower_left_caption_png,
    create_main_title_png,
    create_outro_png,
)
from reelcraft.photo_motion import prepare_edition_photo_clips
from reelcraft.timeline import (
    compute_timeline_plan,
    format_youtube_chapters,
    sync_theme_timeline_doc,
)


def render_edition(
    project: ThemeProject,
    ed_key: str,
    keep_cache: bool = True,
    preview: bool = False,
    sync_doc: bool = False,
):
    ed = project.editions[ed_key]
    project.output_dir.mkdir(parents=True, exist_ok=True)
    is_vertical = project.is_vertical

    if preview:
        target_w, target_h = (720, 1280) if is_vertical else (1280, 720)
        target_fps = 30
        scale_ratio = target_h / project.target_height
        bar_h = (int(round(project.bar_h * scale_ratio)) // 2) * 2
        grain_strength = 0
        out_main = project.output_dir / f"{ed.output_stem}_PREVIEW.mp4"
        out_share = None
        cache_dir = REPO_ROOT / ".clip_cache" / project.theme_id / "preview"
        mode_tag = "⚡ 快速預覽模式 (Preview)"
    else:
        target_w = project.target_width
        target_h = project.target_height
        target_fps = project.target_fps
        bar_h = project.bar_h
        grain_strength = project.grain_strength
        out_main = project.output_dir / f"{ed.output_stem}_4K.mp4"
        out_share = project.output_dir / (f"{ed.output_stem}_1080p.mp4" if is_vertical else f"{ed.output_stem}_720p.mp4")
        cache_dir = REPO_ROOT / ".clip_cache" / project.theme_id
        mode_tag = "🎬 4K 旗艦算圖模式"

    scene_xfade_sec = project.scene_xfade_sec
    fade_in_sec = project.fade_in_sec
    fade_out_sec = project.fade_out_sec
    intro_dim_alpha = project.intro_dim_alpha

    # Fail-fast: validate any configured .cube LUT paths and BGM tracks before launching worker threads
    for item in ed.clips:
        eff_lut = item.get("lut") if item.get("lut") is not None else project.lut
        resolve_lut_path(eff_lut)

    if ed.bgm_tracks:
        if project.music_dir is None:
            print(
                f"[提示] 版本 {ed_key} 已設定 {len(ed.bgm_tracks)} 首配樂，但 music_dir 為 None"
                "（例如啟用 --no-music），將略過背景音樂並保留 100% 原始環境音。",
                flush=True,
            )
        else:
            missing_bgm = [rel for rel in ed.bgm_tracks if not (project.music_dir / rel).is_file()]
            if missing_bgm:
                raise FileNotFoundError(
                    f"找不到設定的配樂檔案（music_dir={project.music_dir}）：{', '.join(missing_bgm)}"
                )

    print("\n================================================================================")
    print(f"開始執行【{ed.name}】[{mode_tag}]（{target_w}x{target_h} @ {target_fps}fps）：共 {len(ed.clips)} 段分鏡...")
    print("================================================================================")

    # 啟動 worker pool 前先集中執行批次人物偵測並依序解析 motion='auto' 為相鄰不重複向量
    prepared_clips = prepare_edition_photo_clips(
        ed.clips,
        project.source_dir,
        target_w=target_w,
        target_h=target_h,
    )
    tasks = [(i, item) for i, item in enumerate(prepared_clips, start=1)]
    pre_map = {}

    def worker(args_tuple):
        idx, item = args_tuple
        cp, adur = get_cached_clip(
            project.source_dir, cache_dir, item, target_w, target_h, target_fps, default_lut=project.lut
        )
        print(f"  [{ed_key} {idx:02d}/{len(ed.clips):02d}] 就緒: {item['file']} ({item['start']:.1f}-{item['start']+item['dur']:.1f}s -> {adur:.2f}s)", flush=True)
        return idx, cp, adur, item

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        for idx, cp, adur, item in ex.map(worker, tasks):
            pre_map[idx] = (cp, adur, item)

    ordered = [pre_map[i] for i in range(1, len(ed.clips) + 1)]
    plan = compute_timeline_plan(
        clips=[item for _, _, item in ordered],
        durations=[adur for _, adur, _ in ordered],
        scene_xfade_sec=scene_xfade_sec,
        default_bgm_start=ed.bgm_start,
        chapter2_keyword=ed.chapter2_keyword,
    )
    for ba in plan["beat_anchors"]:
        print(
            f"  [自動對拍] 鏡頭 #{ba['index']:02d} ({ba['file']}) 切入點 {ba['clip_start']:.2f}s "
            f"已對齊配樂鼓點 {ba['anchor_bgm']:.2f}s -> 自動設定 bgm_start={ba['bgm_start']:.2f}s"
        )

    caption_events = plan["caption_events"]
    clip_timeline_events = plan["clip_events"]
    chapter2_start = plan["chapter2_start"]
    eff_bgm_start = plan["eff_bgm_start"]

    work_dir = Path(tempfile.mkdtemp(prefix=f"cine_{project.theme_id}_{ed_key}_"))
    try:
        block_files: List[Tuple[Path, float, str, float]] = []
        for b_idx, blk in enumerate(plan["blocks"]):
            blk_clips = [ordered[idx] for idx in blk["clip_indices"]]
            if len(blk_clips) == 1:
                b_file, b_dur = blk_clips[0][0], blk_clips[0][1]
            else:
                b_file = work_dir / f"block_{b_idx:02d}.mov"
                concat_txt = work_dir / f"concat_{b_idx:02d}.txt"
                concat_lines = [
                    "file '" + str(p).replace("'", "'\\''") + "'"
                    for p, _, _ in blk_clips
                ]
                concat_txt.write_text("\n".join(concat_lines), encoding="utf-8")
                subprocess.run([FFMPEG_BIN, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(b_file)], check=True)
                b_dur, _ = probe_stream_info(b_file)

            block_files.append((b_file, b_dur, blk["trans"], blk["trans_dur"]))

        total_dur = block_files[0][1] + sum(d - td for _, d, _, td in block_files[1:])
        print(f"【{ed.name}】已合併為 {len(block_files)} 個場景區塊，精準總片長：{int(total_dur//60):02d}:{total_dur%60:04.1f} ({total_dur:.2f}s)")
        for cap_text, cap_st, cap_dur in caption_events:
            print(f"  [小標] {int(cap_st//60):02d}:{cap_st%60:04.1f} ({cap_dur:.1f}s) -> {cap_text}")

        black_hold_sec = max(0.0, float(getattr(project, "outro_black_hold_sec", 0.0) or 0.0))
        outro_dur = project.outro_dur_sec
        has_custom_intro = bool(getattr(ed, "custom_intro_video", None) and Path(ed.custom_intro_video).exists())
        has_custom_outro = bool(ed.custom_outro_video and Path(ed.custom_outro_video).exists())
        skip_title_for_intro = bool(has_custom_intro and getattr(ed, "custom_intro_skip_title", True))
        has_title = (not skip_title_for_intro) and bool(project.title_main or project.title_sub)
        has_text_outro = (not has_custom_outro) and bool(project.outro_text)
        use_black_outro_hold = has_text_outro and (black_hold_sec > 0.0)
        final_dur = total_dur + (black_hold_sec if use_black_outro_hold else 0.0)
        outro_st = total_dur if use_black_outro_hold else max(0.0, total_dur - outro_dur)

        # M4: 局部背景亮度自動感知與動態壓暗保護
        if project.auto_contrast and ordered:
            box_roi = (0.12, 0.30, 0.88, 0.54) if is_vertical else (0.18, 0.36, 0.82, 0.62)
            if has_title:
                first_cp, first_dur, _ = ordered[0]
                y_mean_in, y_p85_in = measure_region_luma(first_cp, min(1.5, first_dur * 0.4), box_roi)
                if y_p85_in > 155.0 or y_mean_in > 115.0:
                    rec_dim = min(0.50, round(0.25 + max(0.0, (y_p85_in - 140.0) / 105.0) * 0.25, 2))
                    if rec_dim > intro_dim_alpha:
                        print(
                            f"  [智慧對比] 偵測到片頭標題區背景偏亮 (Y_mean={y_mean_in:.0f}, Y_p85={y_p85_in:.0f})，"
                            f"自動提高片頭壓暗比例：{intro_dim_alpha:.2f} -> {rec_dim:.2f}"
                        )
                        intro_dim_alpha = rec_dim

            if has_text_outro and not use_black_outro_hold:
                last_cp, last_dur, _ = ordered[-1]
                y_mean_out, y_p85_out = measure_region_luma(last_cp, max(0.0, last_dur - outro_dur * 0.65), box_roi)
                if y_p85_out > 155.0 or y_mean_out > 115.0:
                    rec_fade_out = round(outro_dur + 1.10, 2)
                    if rec_fade_out > fade_out_sec:
                        print(
                            f"  [智慧對比] 偵測到片尾落款區背景偏亮 (Y_mean={y_mean_out:.0f}, Y_p85={y_p85_out:.0f})，"
                            f"自動提早片尾壓暗淡出：{fade_out_sec:.2f}s -> {rec_fade_out:.2f}s"
                        )
                        fade_out_sec = rec_fade_out

        has_intro_dim = (intro_dim_alpha > 0.0) and has_title

        # M3: 緊密邊界框字卡生成 (Tight Bounding-Box Overlay) + 支援多樣化片頭樣板 (title_style)
        title_png = work_dir / "main_title.png"
        title_ox, title_oy = (0, 0)
        if has_title:
            title_ox, title_oy = create_main_title_png(
                title_png, project.title_main, project.title_sub,
                width=target_w, height=target_h, tight_crop=True,
                style=project.title_style,
                badge=project.title_badge,
                stats=project.title_stats,
                watermark=project.title_watermark,
                seal=project.title_seal,
                accent_rgba=project.title_accent_rgba,
                bar_h=bar_h,
                scrim_alpha=project.title_scrim_alpha,
                y_ratio=project.title_y_ratio,
            )
        title_end = project.title_fade_out_start + project.title_fade_out_sec
        title_loop_dur = title_end + 0.5
        dim_fo_start = (
            project.intro_dim_fade_out_start
            if project.intro_dim_fade_out_start is not None
            else project.title_fade_out_start
        )
        dim_fo_sec = (
            project.intro_dim_fade_out_sec
            if project.intro_dim_fade_out_sec is not None
            else project.title_fade_out_sec
        )
        dim_dur = dim_fo_start + dim_fo_sec + 0.3

        cap_pngs = []
        for c_i, (cap_text, cap_st, cap_dur) in enumerate(caption_events):
            cp = work_dir / f"cap_{c_i:02d}.png"
            cap_ox, cap_oy = create_lower_left_caption_png(
                cp, cap_text, bar_h=bar_h, width=target_w, height=target_h,
                x_ratio=project.caption_x_ratio, y_ratio=project.caption_y_ratio,
                font_scale=project.caption_font_scale, tight_crop=True,
                bg_alpha=project.caption_bg_alpha,
            )
            cap_pngs.append((cp, cap_st, cap_dur, cap_ox, cap_oy))

        sub_pngs = []
        for s_i, (sub_text, sub_st, sub_dur) in enumerate(getattr(ed, "subtitles", []) or []):
            sp = work_dir / f"sub_{s_i:02d}.png"
            sub_ox, sub_oy = create_dialogue_subtitle_png(
                sp, sub_text, bar_h=bar_h, width=target_w, height=target_h, tight_crop=True,
            )
            sub_pngs.append((sp, float(sub_st), float(sub_dur), sub_ox, sub_oy))

        outro_png = work_dir / "outro.png"
        outro_ox, outro_oy = (0, 0)
        if has_text_outro:
            outro_ox, outro_oy = create_outro_png(
                outro_png, project.outro_text,
                width=target_w, height=target_h,
                font_scale=getattr(project, "outro_font_scale", 1.0),
                tight_crop=True,
            )

        inputs = []
        in_i = 0
        for b_file, _, _, _ in block_files:
            inputs += ["-i", str(b_file)]
            in_i += 1

        title_in = None
        if has_title:
            title_in = in_i
            inputs += ["-framerate", str(target_fps), "-loop", "1", "-t", f"{title_loop_dur:.2f}", "-i", str(title_png)]
            in_i += 1

        cap_inputs = []
        for cp, cap_st, cap_dur, cap_ox, cap_oy in cap_pngs:
            inputs += ["-framerate", str(target_fps), "-loop", "1", "-t", f"{cap_dur + 0.5:.2f}", "-i", str(cp)]
            cap_inputs.append((in_i, cap_st, cap_dur, cap_ox, cap_oy))
            in_i += 1

        sub_inputs = []
        for sp, sub_st, sub_dur, sub_ox, sub_oy in sub_pngs:
            inputs += ["-framerate", str(target_fps), "-loop", "1", "-t", f"{sub_dur + 0.3:.2f}", "-i", str(sp)]
            sub_inputs.append((in_i, sub_st, sub_dur, sub_ox, sub_oy))
            in_i += 1

        outro_in = None
        if has_text_outro:
            outro_in = in_i
            inputs += ["-framerate", str(target_fps), "-loop", "1", "-t", f"{outro_dur + 0.5:.2f}", "-i", str(outro_png)]
            in_i += 1

        filter_lines = []
        nb = len(block_files)
        for bi in range(nb):
            filter_lines.append(f"[{bi}:v]settb=1/60000,fps={target_fps}[bv{bi}]")

        if nb == 1:
            v_merged, a_merged = "[bv0]", "[0:a]"
        else:
            offset = block_files[0][1] - block_files[1][3]
            prev_v = "[bv0]"
            for bi in range(1, nb):
                tr = block_files[bi][2]
                td = block_files[bi][3]
                out_v = f"[xv{bi}]" if bi < nb - 1 else "[v_merged]"
                filter_lines.append(f"{prev_v}[bv{bi}]xfade=transition={tr}:duration={td:.2f}:offset={offset:.3f}{out_v}")
                prev_v = out_v
                if bi < nb - 1:
                    offset += block_files[bi][1] - block_files[bi + 1][3]

            prev_a = "[0:a]"
            for bi in range(1, nb):
                td = block_files[bi][3]
                out_a = f"[xa{bi}]" if bi < nb - 1 else "[a_merged]"
                filter_lines.append(f"{prev_a}[{bi}:a]acrossfade=d={td:.2f}:c1=tri:c2=tri{out_a}")
                prev_a = out_a
            v_merged, a_merged = "[v_merged]", "[a_merged]"

        fade_out_st = max(0.0, total_dur - fade_out_sec)
        base_filters = [f"{v_merged}{project.color_grade}"]
        if grain_strength > 0:
            base_filters.append(f"noise=alls={grain_strength}:allf=t+u")
        if bar_h > 0:
            bottom_y = target_h - bar_h
            base_filters.append(f"drawbox=x=0:y=0:w={target_w}:h={bar_h}:color=black:t=fill")
            base_filters.append(f"drawbox=x=0:y={bottom_y}:w={target_w}:h={bar_h}:color=black:t=fill")
        if not has_custom_intro:
            base_filters.append(f"fade=t=in:st=0:d={fade_in_sec:.2f}")
        if not has_custom_outro:
            base_filters.append(f"fade=t=out:st={fade_out_st:.3f}:d={fade_out_sec:.2f}")
            if use_black_outro_hold:
                base_filters.append(f"tpad=stop_mode=add:stop_duration={black_hold_sec:.2f}:color=black")
        base_filters[-1] = f"{base_filters[-1]}[v_base]"
        filter_lines.append(",".join(base_filters))

        prev_ov = "[v_base]"
        if has_intro_dim:
            filter_lines.append(
                f"color=c=black@{intro_dim_alpha:.2f}:s={target_w}x{target_h}:r={target_fps}:d={dim_dur:.2f},"
                f"format=rgba,fade=t=out:st={dim_fo_start:.2f}:d={dim_fo_sec:.2f}:alpha=1[dim_bg]"
            )
            filter_lines.append(f"{prev_ov}[dim_bg]overlay=0:0:shortest=0:eof_action=pass[v_dimmed]")
            prev_ov = "[v_dimmed]"

        if has_title:
            filter_lines.append(
                f"[{title_in}:v]format=rgba,"
                f"fade=t=in:st={project.title_start_sec:.2f}:d={project.title_fade_in_sec:.2f}:alpha=1,"
                f"fade=t=out:st={project.title_fade_out_start:.2f}:d={project.title_fade_out_sec:.2f}:alpha=1[t_anim]"
            )
            filter_lines.append(f"{prev_ov}[t_anim]overlay={title_ox}:{title_oy}:shortest=0:eof_action=pass[v_t0]")
            prev_ov = "[v_t0]"

        for c_i, (c_in, cap_st, cap_dur, cap_ox, cap_oy) in enumerate(cap_inputs):
            out_ov = f"[v_c{c_i + 1}]"
            fade_in_cap = 0.30 if is_vertical else 0.45
            fade_out_d = 0.40 if is_vertical else 0.60
            fade_out_cap = max(0.4, cap_dur - fade_out_d)
            filter_lines.append(
                f"[{c_in}:v]format=rgba,fade=t=in:st=0:d={fade_in_cap:.2f}:alpha=1,"
                f"fade=t=out:st={fade_out_cap:.2f}:d={fade_out_d:.2f}:alpha=1,setpts=PTS+{cap_st:.3f}/TB[cap_anim_{c_i}]"
            )
            filter_lines.append(f"{prev_ov}[cap_anim_{c_i}]overlay={cap_ox}:{cap_oy}:enable='between(t,{cap_st:.3f},{cap_st + cap_dur:.3f})':eof_action=pass{out_ov}")
            prev_ov = out_ov

        for s_i, (s_in, sub_st, sub_dur, sub_ox, sub_oy) in enumerate(sub_inputs):
            out_ov = f"[v_s{s_i + 1}]"
            fade_sub = min(0.18, max(0.05, sub_dur * 0.25))
            fade_out_sub = max(0.1, sub_dur - fade_sub)
            filter_lines.append(
                f"[{s_in}:v]format=rgba,fade=t=in:st=0:d={fade_sub:.2f}:alpha=1,"
                f"fade=t=out:st={fade_out_sub:.2f}:d={fade_sub:.2f}:alpha=1,setpts=PTS+{sub_st:.3f}/TB[sub_anim_{s_i}]"
            )
            filter_lines.append(f"{prev_ov}[sub_anim_{s_i}]overlay={sub_ox}:{sub_oy}:enable='between(t,{sub_st:.3f},{sub_st + sub_dur:.3f})':eof_action=pass{out_ov}")
            prev_ov = out_ov

        af_parts = []
        if not has_custom_intro:
            af_parts.append(f"afade=t=in:st=0:d={fade_in_sec:.2f}")
        if not has_custom_outro:
            af_parts.append(f"afade=t=out:st={fade_out_st:.3f}:d={fade_out_sec:.2f}")
            if use_black_outro_hold:
                af_parts.append(f"apad=pad_dur={black_hold_sec:.2f}")
        af_chain = ",".join(af_parts) if af_parts else "anull"

        if has_custom_outro:
            filter_lines.append(f"{prev_ov}format=yuv420p[vout]")
            filter_lines.append(f"{a_merged}{af_chain}[aout]")
        elif has_text_outro:
            outro_fi = project.outro_fade_in_sec
            outro_fo = project.outro_fade_out_sec
            filter_lines.append(
                f"[{outro_in}:v]format=rgba,fade=t=in:st=0:d={outro_fi:.2f}:alpha=1,"
                f"fade=t=out:st={max(0.3, outro_dur - outro_fo):.2f}:d={outro_fo:.2f}:alpha=1,setpts=PTS+{outro_st:.3f}/TB[outro_anim]"
            )
            filter_lines.append(f"{prev_ov}[outro_anim]overlay={outro_ox}:{outro_oy}:enable='between(t,{outro_st:.3f},{final_dur:.3f})':eof_action=pass,format=yuv420p[vout]")
            filter_lines.append(f"{a_merged}{af_chain}[aout]")
        else:
            filter_lines.append(f"{prev_ov}format=yuv420p[vout]")
            filter_lines.append(f"{a_merged}{af_chain}[aout]")

        use_bgm = (
            project.music_dir is not None
            and project.music_dir.exists()
            and len(ed.bgm_tracks) > 0
            and all((project.music_dir / rel).exists() for rel in ed.bgm_tracks)
        )

        def _audio_output_args(is_intermediate: bool) -> List[str]:
            if is_intermediate:
                return ["-c:a", "pcm_s16le"]
            return ["-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart"]

        raw_is_intermediate = has_custom_intro or has_custom_outro or use_bgm
        raw_ext = "mov" if raw_is_intermediate else "mp4"
        raw_out = work_dir / f"raw_{ed_key}.{raw_ext}"
        v_codec_args = video_encoder_args(bitrate="5M" if preview else "45M", preview=preview)
        subprocess.run([
            FFMPEG_BIN, "-y", "-v", "error", "-stats",
            *inputs,
            "-filter_complex", ";".join(filter_lines),
            "-map", "[vout]", "-map", "[aout]",
            *v_codec_args,
            "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            *_audio_output_args(raw_is_intermediate), str(raw_out),
        ], check=True)

        def _xfade_join_videos(
            first_path: Path,
            second_path: Path,
            out_path: Path,
            trans: str,
            trans_dur: float,
            *,
            scale_first: bool = False,
            scale_second: bool = False,
            bars_on_first: bool = False,
            is_intermediate: bool = False,
            log_tag: str = "",
            custom_name: str = "",
        ) -> Tuple[float, float, float]:
            dur0, has_a0 = probe_stream_info(first_path)
            dur1, has_a1 = probe_stream_info(second_path)
            xf_dur = min(
                float(trans_dur),
                max(0.05, dur0 * 0.4),
                max(0.05, dur1 * 0.4),
            )
            xf_off = max(0.0, dur0 - xf_dur)
            print(
                f"[{log_tag}] 以 {xf_dur:.2f}s {trans} 無縫接軌：{custom_name} -> 總長 {dur0 + dur1 - xf_dur:.2f}s",
                flush=True,
            )

            join_inputs = ["-i", str(first_path), "-i", str(second_path)]
            next_idx = 2
            a0_ref = "[0:a]"
            if not has_a0:
                join_inputs += ["-f", "lavfi", "-t", f"{dur0:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
                a0_ref = f"[{next_idx}:a]"
                next_idx += 1
            a1_ref = "[1:a]"
            if not has_a1:
                join_inputs += ["-f", "lavfi", "-t", f"{dur1:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
                a1_ref = f"[{next_idx}:a]"

            bar_vf = (
                f",drawbox=x=0:y=0:w={target_w}:h={bar_h}:color=black:t=fill,"
                f"drawbox=x=0:y={target_h - bar_h}:w={target_w}:h={bar_h}:color=black:t=fill"
                if bar_h > 0
                else ""
            )
            scale_vf = f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,crop={target_w}:{target_h},"
            v0_prefix = scale_vf if scale_first else ""
            v1_prefix = scale_vf if scale_second else ""
            v0_bars = bar_vf if bars_on_first else ""
            xf_fc = (
                f"[0:v]{v0_prefix}settb=1/60000,fps={target_fps},setsar=1{v0_bars},format=yuv420p[v0];"
                f"[1:v]{v1_prefix}settb=1/60000,fps={target_fps},setsar=1,format=yuv420p[v1];"
                f"[v0][v1]xfade=transition={trans}:duration={xf_dur:.2f}:offset={xf_off:.3f},format=yuv420p[vout];"
                f"{a0_ref}aformat=sample_rates=48000:channel_layouts=stereo[a0];"
                f"{a1_ref}aformat=sample_rates=48000:channel_layouts=stereo[a1];"
                f"[a0][a1]acrossfade=d={xf_dur:.2f}:c1=tri:c2=tri[aout]"
            )
            subprocess.run([
                FFMPEG_BIN, "-y", "-v", "error", "-stats",
                *join_inputs,
                "-filter_complex", xf_fc,
                "-map", "[vout]", "-map", "[aout]",
                *v_codec_args,
                "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                *_audio_output_args(is_intermediate), str(out_path),
            ], check=True)
            merged_dur, _ = probe_stream_info(out_path)
            return merged_dur, dur0, xf_dur

        if has_custom_intro:
            intro_v_path = Path(ed.custom_intro_video)
            intro_is_intermediate = has_custom_outro or use_bgm
            intro_ext = "mov" if intro_is_intermediate else "mp4"
            merged_intro_raw = work_dir / f"raw_with_intro_{ed_key}.{intro_ext}"
            total_dur, intro_v_dur, intro_xf_dur = _xfade_join_videos(
                intro_v_path,
                raw_out,
                merged_intro_raw,
                ed.custom_intro_trans,
                ed.custom_intro_trans_dur,
                scale_first=True,
                bars_on_first=True,
                is_intermediate=intro_is_intermediate,
                log_tag="片頭銜接",
                custom_name=intro_v_path.name,
            )
            raw_out = merged_intro_raw

            intro_shift = max(0.0, intro_v_dur - intro_xf_dur)
            for ev in clip_timeline_events:
                ev["timeline_start"] += intro_shift
                ev["timeline_end"] += intro_shift
            caption_events = [(cap_t, cap_st + intro_shift, cap_d) for cap_t, cap_st, cap_d in caption_events]
            chapter2_start += intro_shift
            if plan["beat_anchors"]:
                last_ba = plan["beat_anchors"][-1]
                eff_bgm_start = round(max(0.0, float(last_ba["anchor_bgm"]) - (float(last_ba["clip_start"]) + intro_shift)), 3)

        if has_custom_outro:
            outro_v_path = Path(ed.custom_outro_video)
            outro_is_intermediate = use_bgm
            outro_ext = "mov" if outro_is_intermediate else "mp4"
            merged_raw = work_dir / f"raw_with_outro_{ed_key}.{outro_ext}"
            total_dur, _, _ = _xfade_join_videos(
                raw_out,
                outro_v_path,
                merged_raw,
                ed.custom_outro_trans,
                ed.custom_outro_trans_dur,
                scale_second=True,
                is_intermediate=outro_is_intermediate,
                log_tag="片尾銜接",
                custom_name=outro_v_path.name,
            )
            raw_out = merged_raw

        if use_black_outro_hold and not has_custom_intro and not has_custom_outro:
            total_dur = final_dur

        if use_bgm:
            music_bed = work_dir / f"music_bed_{ed_key}.wav"
            bgm_fi = 0.25 if is_vertical else 1.0
            bgm_fo = (
                ed.bgm_fade_out_sec
                if ed.bgm_fade_out_sec is not None
                else (1.6 if has_custom_outro else (2.0 if is_vertical else 3.0))
            )
            build_music_bed(
                project.music_dir, ed, total_dur, music_bed,
                chapter2_start=chapter2_start, fade_in_sec=bgm_fi, fade_out_sec=bgm_fo,
                bgm_start_override=eff_bgm_start,
                fade_out_curve=ed.bgm_fade_out_curve,
            )

            amb_filter, mus_filter = build_dynamic_audio_filters(ed, clip_timeline_events)
            subprocess.run([
                FFMPEG_BIN, "-y", "-v", "error",
                "-i", str(raw_out), "-i", str(music_bed),
                "-filter_complex",
                f"{amb_filter};{mus_filter};"
                "[amb][mus]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]",
                "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
                "-movflags", "+faststart", str(out_main),
            ], check=True)
        else:
            print("[資訊] 未提供背景音樂（或已設定不使用配樂），保留 100% 原始現場環境音輸出。", flush=True)
            shutil.move(str(raw_out), str(out_main))

        chapters = format_youtube_chapters(project, caption_events)
        if len(chapters) > 1:
            print("\n  📌 自動生成 YouTube 章節（Chapters）：")
            for ch_line in chapters:
                print(f"     {ch_line}")
            print()

        if sync_doc:
            sync_theme_timeline_doc(project, ed_key, total_dur, clip_timeline_events, caption_events, eff_bgm_start)

        if preview:
            print(f"[完成] ⚡ 快速預覽版已輸出：{out_main}", flush=True)
            return out_main

        print(f"[完成] 4K 旗艦版已輸出：{out_main}", flush=True)

        if is_vertical:
            share_scale = "scale=1080:1920:flags=lanczos"
            share_bv, share_ba, share_label = "18M", "256k", "1080p Reels 直傳版"
        else:
            share_scale = "scale=1280:720:flags=lanczos"
            share_bv, share_ba, share_label = "6M", "192k", "720p 分享版"

        share_hwaccel = [] if use_software_encode() else ["-hwaccel", "videotoolbox"]
        share_vcodec = video_encoder_args(bitrate=share_bv, preview=True)
        subprocess.run([
            FFMPEG_BIN, "-y", "-v", "error", *share_hwaccel,
            "-i", str(out_main), "-vf", share_scale,
            *share_vcodec, "-pix_fmt", "yuv420p",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", share_ba, "-ar", "48000",
            "-movflags", "+faststart", str(out_share),
        ], check=True)
        print(f"[完成] {share_label}已輸出：{out_share}", flush=True)
        return out_share
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if not keep_cache and cache_dir.exists():
            shutil.rmtree(cache_dir, ignore_errors=True)

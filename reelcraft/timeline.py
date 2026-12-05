"""Pure timeline planning, YouTube chapter formatting, and markdown doc sync."""

from typing import List, Tuple

from reelcraft.models import REPO_ROOT, ThemeProject


def compute_timeline_plan(
    clips: List[dict],
    durations: List[float],
    scene_xfade_sec: float,
    default_bgm_start: float = 0.0,
    chapter2_keyword: str = "第二章",
) -> dict:
    """純函式計算場景硬切區塊分組、時間軸游標、beat_anchor 反推起點、小標事件與第二章節切點。"""
    if len(clips) != len(durations):
        raise ValueError(f"clips ({len(clips)}) 與 durations ({len(durations)}) 長度必須一致")
    if not clips:
        raise ValueError("clips 不可為空")

    blocks: List[dict] = []
    cur_indices: List[int] = []
    cur_trans = "none"
    cur_trans_dur = float(scene_xfade_sec)

    for idx, (item, _dur) in enumerate(zip(clips, durations)):
        if not cur_indices:
            cur_indices = [idx]
            cur_trans = "none"
            cur_trans_dur = float(scene_xfade_sec)
        elif item.get("trans", "none") == "none":
            cur_indices.append(idx)
        else:
            blocks.append({"trans": cur_trans, "trans_dur": cur_trans_dur, "clip_indices": cur_indices})
            cur_indices = [idx]
            cur_trans = item["trans"]
            cur_trans_dur = float(item["trans_dur"]) if item.get("trans_dur") is not None else float(scene_xfade_sec)

    if cur_indices:
        blocks.append({"trans": cur_trans, "trans_dur": cur_trans_dur, "clip_indices": cur_indices})

    clip_events: List[dict] = []
    caption_events: List[Tuple[str, float, float]] = []
    beat_anchors: List[dict] = []
    timeline_cursor = 0.0
    chapter2_start = 132.0
    eff_bgm_start = float(default_bgm_start)
    clip_seq_idx = 0

    for b_idx, blk in enumerate(blocks):
        if b_idx > 0:
            timeline_cursor -= blk["trans_dur"]
        for c_pos in blk["clip_indices"]:
            c_item = clips[c_pos]
            c_dur = float(durations[c_pos])
            clip_seq_idx += 1
            clip_st = timeline_cursor
            clip_et = timeline_cursor + c_dur
            clip_events.append({
                "index": clip_seq_idx,
                "file": c_item["file"],
                "dur": c_dur,
                "timeline_start": clip_st,
                "timeline_end": clip_et,
                "item": c_item,
            })
            if c_item.get("beat_anchor") is not None:
                anchor_bgm = float(c_item["beat_anchor"])
                eff_bgm_start = round(max(0.0, anchor_bgm - clip_st), 3)
                beat_anchors.append({
                    "index": clip_seq_idx,
                    "file": c_item["file"],
                    "clip_start": clip_st,
                    "anchor_bgm": anchor_bgm,
                    "bgm_start": eff_bgm_start,
                })
            if c_item.get("caption"):
                cap_text, cap_dur = c_item["caption"]
                caption_events.append((cap_text, timeline_cursor + 0.25, cap_dur))
                if chapter2_keyword and chapter2_keyword in cap_text:
                    chapter2_start = timeline_cursor
            timeline_cursor += c_dur

    return {
        "blocks": blocks,
        "clip_events": clip_events,
        "caption_events": caption_events,
        "beat_anchors": beat_anchors,
        "chapter2_start": chapter2_start,
        "eff_bgm_start": eff_bgm_start,
        "total_dur": timeline_cursor,
    }


def format_youtube_chapters(project: ThemeProject, caption_events: List[Tuple[str, float, float]]) -> List[str]:
    """根據實際算圖之小標切入時間自動產生精準到秒的 YouTube 自動章節（Chapters）清單。"""
    lines = [f"00:00 {project.title_main}"]
    seen_ts = {"00:00"}
    for cap_text, cap_st, _ in caption_events:
        sec_total = max(0, int(round(cap_st)))
        mm = sec_total // 60
        ss = sec_total % 60
        ts_str = f"{mm:02d}:{ss:02d}"
        clean_title = cap_text.split("|")[0].strip()
        if ts_str not in seen_ts:
            lines.append(f"{ts_str} {clean_title}")
            seen_ts.add(ts_str)
    return lines


def sync_theme_timeline_doc(
    project: ThemeProject,
    ed_key: str,
    total_dur: float,
    clip_events: List[dict],
    caption_events: List[Tuple[str, float, float]],
    eff_bgm_start: float,
):
    """將最新分鏡時間軸與 YouTube 自動章節同步輸出至 docs/themes/<theme_id>_timeline.md。"""
    ed = project.editions[ed_key]
    docs_dir = REPO_ROOT / "docs" / "themes"
    docs_dir.mkdir(parents=True, exist_ok=True)
    out_md = docs_dir / f"{project.theme_id}_timeline.md"

    chapters = format_youtube_chapters(project, caption_events)
    md_lines = [
        f"# {project.title_main} — 自動生成分鏡時間軸與 YouTube 章節 (`{ed_key}`)",
        "",
        f"- **版本名稱**：{ed.name}",
        f"- **精準總片長**：`{int(total_dur // 60):02d}:{total_dur % 60:05.2f}` (`{total_dur:.2f}s`)",
        f"- **配樂起點 (`bgm_start`)**：`{eff_bgm_start:.2f}s`",
        "",
        "## 📌 YouTube 自動章節（Chapters）",
        "```text",
        *chapters,
        "```",
        "",
        "## 🎬 分鏡時間軸明細",
        "| # | 時間軸區間 | 素材檔名 | 原始截取區間 | 片長 | 轉場 | 原音設定 | 地點小標 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for ev in clip_events:
        c = ev["item"]
        st, et = ev["timeline_start"], ev["timeline_end"]
        t_range = f"`{int(st // 60):02d}:{st % 60:05.2f} - {int(et // 60):02d}:{et % 60:05.2f}`"
        s_range = f"`{c['start']:.2f}s - {c['start'] + c['dur']:.2f}s`"
        tr_str = c["trans"] if c["trans"] != "none" else "硬切"
        if c.get("mute"):
            amb_str = "靜音 (0.0)"
        elif c.get("ambient") is not None:
            amb_str = f"ASMR ({c['ambient']})"
        else:
            amb_str = f"預設 ({ed.ambient_volume})"
        cap_str = c["caption"][0] if c.get("caption") else "—"
        md_lines.append(
            f"| {ev['index']:02d} | {t_range} | `{c['file']}` | {s_range} | `{ev['dur']:.2f}s` | {tr_str} | {amb_str} | {cap_str} |"
        )
    out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"[文件同步] 已更新精準分鏡時間軸與 YouTube 章節檔：{out_md}")

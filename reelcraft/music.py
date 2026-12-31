#!/usr/bin/env python3
"""
配樂曲庫聲學體檢與分鏡算圖前預檢工具 (music_catalog.py)
功能：
  1. 掃描配樂資料夾（預設 ~/Music/audiojungle），以 8kHz 單聲道高速提取每首曲目的：
     - BPM 估計、整體響度 (mean_db)、低頻鼓點佔比 (sub_bass_ratio)、瞬態節奏衝擊度 (percussive_flux)
     - 後半段能量暴衝值 (second_half_surge_db)：自動抓出「前奏溫柔、後半變 EDM 重拍」的地雷曲
     - 自然收尾和弦檢測 (has_natural_tail, natural_end_sec)：供影片總長精準對齊尾音和弦
     - 自動情緒分類：poetic_calm / acoustic_folk / epic_cinematic / energetic_beat
  2. 提供曲庫查詢與智慧推薦（支援排除已使用曲目、依目標秒數優先匹配自然收尾曲目）。
  3. 提供算圖前分鏡預檢 (preflight_check_edition)：
     - 鏡頭頭尾 0.6s 拉焦失焦排雷（4x4 前 25% Laplacian 清晰度比對）
     - 人聲原音電平不足與句尾斷句預警（尾端 0.35s 能量未回落檢測）
     - 人聲特寫與風景跨場疊化（fade）殘影預警、固定秒數輪播感檢測、配樂風格衝突預警
"""

import argparse
import concurrent.futures
import json
import math
import subprocess
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import cv2
import numpy as np

from reelcraft.cache import should_deinterlace
from reelcraft.media import (
    AUDIO_EXTENSIONS,
    IMAGE_SUFFIXES,
    sample_gray_frame,
    top_quartile_sharpness,
)
from reelcraft.models import FFMPEG_BIN
from reelcraft.photo_motion import (
    is_photo_motion_active,
    prepare_edition_photo_clips,
    verify_plan_zero_crop,
)

ANALYSIS_SR = 8000

MOOD_LABELS = {
    "poetic_calm": "詩意慢板（純鋼琴／弦樂／微風空靈，無重鼓點）",
    "acoustic_folk": "輕快民謠（木吉他／自然律動，適合日常與 Reels）",
    "epic_cinematic": "史詩壯闊（動態起伏大、情緒推升明顯）",
    "energetic_beat": "強拍動感（明顯重低音或電子鼓點，慎用於靜謐古街風景）",
}


def classify_bgm_waveform(samples: np.ndarray, sr: int = ANALYSIS_SR) -> dict:
    """對單聲道浮點音訊陣列進行聲學特徵提取與曲風情緒分類（純 NumPy，便於單元測試）。"""
    if samples.size == 0 or sr <= 0:
        return {
            "duration": 0.0,
            "mean_db": -90.0,
            "sub_bass_ratio": 0.0,
            "percussive_flux": 0.0,
            "second_half_surge_db": 0.0,
            "has_natural_tail": False,
            "natural_end_sec": 0.0,
            "estimated_bpm": 0.0,
            "mood_category": "poetic_calm",
        }

    x = samples.astype(np.float32, copy=False)
    duration = round(float(x.size) / float(sr), 2)
    total_power = float(np.mean(x * x)) + 1e-12
    mean_db = round(20.0 * math.log10(math.sqrt(total_power)), 1)

    # 1. 低頻能量佔比（約 < 130Hz 移動平均低通）
    lp_win = max(3, int(round(sr / 130.0)))
    kernel = np.ones(lp_win, dtype=np.float32) / float(lp_win)
    low_band = np.convolve(x, kernel, mode="same")
    sub_bass_ratio = round(min(1.0, float(np.mean(low_band * low_band)) / total_power), 3)

    # 2. 50Hz 能量包絡與瞬態打擊通量 (percussive_flux) + BPM 自相關估計
    hop = max(1, sr // 50)
    n_frames = x.size // hop
    if n_frames >= 8:
        framed = x[: n_frames * hop].reshape(n_frames, hop)
        frame_rms = np.sqrt(np.mean(framed * framed, axis=1) + 1e-12)
        env_db = 20.0 * np.log10(frame_rms)
        pos_diff = np.maximum(0.0, env_db[1:] - env_db[:-1])
        # 50Hz 包絡下，90~150 BPM 鼓點約佔每 20~33 幀中的 1~2 幀 (3%~6%)，取 P97 捕捉真實重拍瞬態攻擊
        percussive_flux = round(float(np.percentile(pos_diff, 97)), 2)

        # 60 ~ 160 BPM 區間自相關峰值
        fps_env = float(sr) / float(hop)
        min_lag = max(2, int(round(fps_env * 60.0 / 160.0)))
        max_lag = min(pos_diff.size // 2, int(round(fps_env * 60.0 / 60.0)))
        if max_lag > min_lag + 2 and float(np.std(pos_diff)) > 1e-4:
            centered = pos_diff - float(np.mean(pos_diff))
            ac = np.correlate(centered, centered, mode="full")[centered.size - 1:]
            best_lag = min_lag + int(np.argmax(ac[min_lag: max_lag + 1]))
            estimated_bpm = round(60.0 * fps_env / float(best_lag), 1)
        else:
            estimated_bpm = 80.0
    else:
        percussive_flux = 0.0
        estimated_bpm = 80.0

    # 3. 前段 vs 後半段能量暴衝檢測（抓出前半輕柔、後半變 EDM 的曲目）
    if duration >= 12.0:
        i1_s, i1_e = int(0.10 * x.size), int(0.40 * x.size)
        i2_s, i2_e = int(0.50 * x.size), int(0.88 * x.size)
        db1 = 20.0 * math.log10(math.sqrt(float(np.mean(x[i1_s:i1_e] ** 2)) + 1e-12))
        db2 = 20.0 * math.log10(math.sqrt(float(np.mean(x[i2_s:i2_e] ** 2)) + 1e-12))
        second_half_surge_db = round(db2 - db1, 1)
    else:
        second_half_surge_db = 0.0

    # 4. 尾音自然收束與實際結束秒數
    win_half = max(1, sr // 2)
    n_half = x.size // win_half
    natural_end_sec = duration
    if n_half >= 4:
        w_arr = x[: n_half * win_half].reshape(n_half, win_half)
        w_db = 20.0 * np.log10(np.sqrt(np.mean(w_arr * w_arr, axis=1) + 1e-12))
        active_thresh = max(-42.0, mean_db - 24.0)
        active_idx = np.where(w_db > active_thresh)[0]
        if active_idx.size > 0:
            natural_end_sec = round(min(duration, (int(active_idx[-1]) + 1) * 0.5), 2)

    tail_len = min(x.size, int(2.0 * sr))
    tail_db = 20.0 * math.log10(math.sqrt(float(np.mean(x[-tail_len:] ** 2)) + 1e-12))
    has_natural_tail = bool(duration >= 15.0 and (tail_db <= mean_db - 8.5))

    # 5. 確定性情緒分類
    if percussive_flux >= 5.5 or (sub_bass_ratio >= 0.48 and percussive_flux >= 4.0):
        mood = "energetic_beat"
    elif second_half_surge_db >= 5.5:
        mood = "epic_cinematic"
    elif mean_db <= -11.5 and percussive_flux < 3.8:
        mood = "poetic_calm"
    else:
        mood = "acoustic_folk"

    return {
        "duration": duration,
        "mean_db": mean_db,
        "sub_bass_ratio": sub_bass_ratio,
        "percussive_flux": percussive_flux,
        "second_half_surge_db": second_half_surge_db,
        "has_natural_tail": has_natural_tail,
        "natural_end_sec": natural_end_sec,
        "estimated_bpm": estimated_bpm,
        "mood_category": mood,
    }


def analyze_bgm_track(track_path: Path, music_root: Optional[Path] = None) -> dict:
    """透過 FFmpeg 解碼單首配樂至 8kHz mono 並回傳完整聲學指標。"""
    cmd = [
        FFMPEG_BIN, "-v", "error", "-i", str(track_path),
        "-vn", "-ac", "1", "-ar", str(ANALYSIS_SR), "-f", "f32le", "-",
    ]
    raw = subprocess.check_output(cmd)
    samples = np.frombuffer(raw, dtype=np.float32)
    metrics = classify_bgm_waveform(samples, sr=ANALYSIS_SR)
    rel = str(track_path.relative_to(music_root)) if music_root and track_path.is_relative_to(music_root) else track_path.name
    return {
        "relpath": rel,
        "filename": track_path.name,
        **metrics,
    }


def scan_music_directory(music_dir: Path, max_workers: int = 6) -> dict:
    """平行掃描配樂目錄下所有音訊檔（若同名同時有 .wav 與 .mp3 則優先保留無損 .wav）。"""
    if not music_dir.exists():
        raise FileNotFoundError(f"找不到配樂目錄：{music_dir}")

    candidates_by_stem: Dict[Tuple[str, str], Path] = {}
    for p in sorted(music_dir.rglob("*")):
        if not p.is_file() or p.name.startswith("._"):
            continue
        ext = p.suffix.lower()
        if ext not in AUDIO_EXTENSIONS:
            continue
        key = (str(p.parent), p.stem.lower())
        existing = candidates_by_stem.get(key)
        if existing is None or (existing.suffix.lower() != ".wav" and ext == ".wav"):
            candidates_by_stem[key] = p

    files = sorted(candidates_by_stem.values())
    tracks: List[dict] = []

    def _job(fp: Path) -> Optional[dict]:
        try:
            return analyze_bgm_track(fp, music_root=music_dir)
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        for res in ex.map(_job, files):
            if res is not None and res["duration"] >= 8.0:
                tracks.append(res)

    tracks.sort(key=lambda t: (t["mood_category"], t["relpath"]))
    return {
        "music_dir": str(music_dir),
        "total_tracks": len(tracks),
        "tracks": tracks,
    }


def rank_bgm_candidates(
    tracks: List[dict],
    target_mood: str = "poetic_calm",
    target_duration: float = 60.0,
    exclude_tracks: Iterable[str] = (),
    top_k: int = 8,
) -> List[dict]:
    """依目標情緒、目標片長與排除清單智慧排序推薦配樂（優先挑選剛好自然收尾於目標片長附近的曲目）。"""
    excl_lower = {s.strip().lower() for s in exclude_tracks if s and s.strip()}
    scored: List[Tuple[float, dict]] = []

    for tr in tracks:
        rel_l = tr["relpath"].lower()
        name_l = tr["filename"].lower()
        if rel_l in excl_lower or name_l in excl_lower or any(ex in rel_l for ex in excl_lower):
            continue
        if tr["duration"] < target_duration * 0.85:
            continue

        score = 0.0
        if tr["mood_category"] == target_mood:
            score += 45.0
        elif target_mood == "poetic_calm" and tr["mood_category"] == "acoustic_folk":
            score += 18.0
        elif target_mood == "acoustic_folk" and tr["mood_category"] == "poetic_calm":
            score += 20.0
        elif tr["mood_category"] == "energetic_beat" and target_mood == "poetic_calm":
            score -= 50.0

        # 獎勵自然收尾秒數與目標片長高度吻合（免除高潮硬淡出）
        end_gap = abs(float(tr.get("natural_end_sec", tr["duration"])) - target_duration)
        if end_gap <= 3.5 and tr.get("has_natural_tail"):
            score += 30.0 - end_gap * 3.0
        elif end_gap <= 10.0 and tr.get("has_natural_tail"):
            score += 15.0 - end_gap
        elif tr.get("has_natural_tail"):
            score += 5.0

        # 詩意風景模式嚴懲後半段 EDM 暴衝與高瞬態重拍
        if target_mood == "poetic_calm":
            score -= max(0.0, float(tr.get("second_half_surge_db", 0.0)) - 2.5) * 4.0
            score -= float(tr.get("percussive_flux", 0.0)) * 3.5

        scored.append((round(score, 2), tr))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    results = []
    for sc, tr in scored[:top_k]:
        item = dict(tr)
        item["match_score"] = sc
        results.append(item)
    return results


def compute_frame_similarity(img_a: np.ndarray, img_b: np.ndarray) -> float:
    """以輕量縮圖 SSIM 計算兩張灰階影格的構圖相似度（0.0–1.0），供偵測同機位換檔跳剪。"""
    if img_a is None or img_b is None or img_a.size == 0 or img_b.size == 0:
        return 0.0
    h, w = img_a.shape[:2]
    size = (72, 128) if h > w else (128, 72)
    a = cv2.resize(img_a, size, interpolation=cv2.INTER_AREA).astype(np.float64)
    b = cv2.resize(img_b, size, interpolation=cv2.INTER_AREA).astype(np.float64)

    c1 = (0.01 * 255.0) ** 2
    c2 = (0.03 * 255.0) ** 2
    mu_a = cv2.GaussianBlur(a, (7, 7), 1.5)
    mu_b = cv2.GaussianBlur(b, (7, 7), 1.5)
    mu_a2 = mu_a * mu_a
    mu_b2 = mu_b * mu_b
    mu_ab = mu_a * mu_b
    sig_a2 = cv2.GaussianBlur(a * a, (7, 7), 1.5) - mu_a2
    sig_b2 = cv2.GaussianBlur(b * b, (7, 7), 1.5) - mu_b2
    sig_ab = cv2.GaussianBlur(a * b, (7, 7), 1.5) - mu_ab

    num = (2.0 * mu_ab + c1) * (2.0 * sig_ab + c2)
    den = (mu_a2 + mu_b2 + c1) * (sig_a2 + sig_b2 + c2)
    ssim_map = num / np.maximum(den, 1e-12)
    return float(max(0.0, min(1.0, float(np.mean(ssim_map)))))


def _inspect_clip_edges(
    video_path: Path, start: float, dur: float
) -> Tuple[Optional[str], Optional[np.ndarray], Optional[np.ndarray]]:
    """單次抽樣分鏡首/中/尾灰階影格，回傳 (焦點異常訊息, 首幀灰階, 尾幀灰階)。"""
    if not video_path.exists() or dur <= 0.0:
        return None, None, None
    f_head = sample_gray_frame(video_path, start + min(0.12, dur * 0.20))
    f_tail = sample_gray_frame(video_path, start + max(0.0, dur - min(0.18, dur * 0.20)))
    if dur < 1.6 or f_head is None or f_tail is None:
        return None, f_head, f_tail

    f_mid = sample_gray_frame(video_path, start + dur * 0.50)
    if f_mid is None:
        return None, f_head, f_tail

    s_head = top_quartile_sharpness(f_head)
    s_mid = top_quartile_sharpness(f_mid)
    s_tail = top_quartile_sharpness(f_tail)
    if s_mid < 25.0:
        return None, f_head, f_tail

    notes = []
    if s_head < 650.0 and s_head < s_mid * 0.48:
        notes.append(f"開頭疑似拉焦模糊 (head={s_head:.0f} vs mid={s_mid:.0f})，建議將 start 往後微調 0.5~0.8s")
    if s_tail < 650.0 and s_tail < s_mid * 0.45:
        notes.append(f"尾端疑似失焦晃動 (tail={s_tail:.0f} vs mid={s_mid:.0f})，建議縮短 dur 0.3~0.6s")
    return ("；".join(notes) if notes else None), f_head, f_tail


def check_clip_focus_edges(video_path: Path, start: float, dur: float) -> Optional[str]:
    """檢測分鏡開頭 0.15s 與結尾前 0.15s 是否相較中段出現明顯對焦拉風箱模糊。"""
    focus_msg, _, _ = _inspect_clip_edges(video_path, start, dur)
    return focus_msg


def check_clip_voice_and_cut(video_path: Path, start: float, dur: float, ambient_gain: float) -> List[str]:
    """檢測保留人聲片段之音量是否過小，以及結尾 0.30s 是否仍在說話（斷句風險）。"""
    warnings: List[str] = []
    if not video_path.exists() or dur < 1.0:
        return warnings
    cmd = [
        FFMPEG_BIN, "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}",
        "-i", str(video_path), "-vn", "-ac", "1", "-ar", str(ANALYSIS_SR), "-f", "f32le", "-",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0 or not res.stdout:
        return warnings
    samples = np.frombuffer(res.stdout, dtype=np.float32)
    if samples.size < ANALYSIS_SR // 2:
        return warnings

    rms = math.sqrt(float(np.mean(samples * samples)) + 1e-12)
    raw_db = 20.0 * math.log10(rms)
    gain_db = 20.0 * math.log10(max(0.01, ambient_gain))
    eff_db = raw_db + gain_db

    if eff_db < -23.5:
        rec_gain = round(min(3.5, max(1.2, 10.0 ** ((-19.5 - raw_db) / 20.0))), 2)
        warnings.append(
            f"人聲增益後電平偏低 ({eff_db:.1f} dB，原始 {raw_db:.1f} dB)，建議提高 ambient={rec_gain:.2f} 並搭配 bgm_duck_ratio=0.18~0.25"
        )

    # 尾端 0.30s 斷句檢測：若尾端能量仍接近片段說話峰值（差距 < 3.5 dB 且高於 -32 dB），提醒可能話沒講完就被切斷
    tail_n = min(samples.size // 3, int(0.30 * ANALYSIS_SR))
    if tail_n >= 400:
        win = int(0.25 * ANALYSIS_SR)
        n_w = samples.size // win
        if n_w >= 4:
            w_arr = samples[: n_w * win].reshape(n_w, win)
            w_db = 20.0 * np.log10(np.sqrt(np.mean(w_arr * w_arr, axis=1) + 1e-12))
            p85_db = float(np.percentile(w_db, 85))
            tail_db = 20.0 * math.log10(math.sqrt(float(np.mean(samples[-tail_n:] ** 2)) + 1e-12))
            if p85_db > -33.0 and tail_db >= p85_db - 3.2:
                warnings.append(
                    f"尾端 0.3s 音量仍高 ({tail_db:.1f} dB vs 峰值 {p85_db:.1f} dB)，疑似出現「講話斷句」，建議微調起訖點收在句尾或笑聲後"
                )
    return warnings


def preflight_check_edition(project, ed_key: str) -> dict:
    """在正式算圖前，對指定版本進行快速靜態＋抽樣預檢（失焦、同檔跳剪、同機位構圖跳剪、人聲電平與斷句、跨場疊影、節奏均質化、配樂衝突）。"""
    ed = project.editions[ed_key]
    clips = ed.clips
    findings: List[dict] = []

    # 1. 固定秒數簡報輪播感檢測
    durs = [float(c["dur"]) for c in clips]
    if len(durs) >= 6 and float(np.std(durs)) < 0.35:
        findings.append({
            "clip_index": 0,
            "severity": "info",
            "type": "uniform_cadence",
            "message": f"全片 {len(durs)} 鏡長度過於平均 (std={np.std(durs):.2f}s)，建議將過場縮至 2.5~3.2s、高光與收尾拉長至 4.8~6.8s 增加呼吸感",
        })

    # 2. 逐鏡檢查跨場疊影、拉焦模糊、同檔／同機位跳剪、人聲斷句、人物零裁切與自動去交錯
    est_total = 0.0
    xfade_default = float(project.scene_xfade_sec or (0.30 if project.is_vertical else 0.50))

    # 集中批次前處理靜態照片人物偵測與運鏡解析（快取命中時 < 2s）
    prepared_clips: List[dict] = []
    tier_counts = {"tier1": 0, "tier2_card": 0, "tier2_diptych": 0}
    bwdif_clips: List[str] = []
    try:
        prepared_clips = prepare_edition_photo_clips(
            clips,
            project.source_dir,
            target_w=project.target_width,
            target_h=project.target_height,
        )
    except ValueError as exc:
        findings.append({
            "clip_index": 0,
            "severity": "warn",
            "type": "invalid_safe_boxes",
            "message": f"safe_boxes 設定無效：{exc}",
        })
        prepared_clips = [dict(c) for c in clips]

    for idx, pc in enumerate(prepared_clips, start=1):
        plan = pc.get("_resolved_plan")
        if plan is not None:
            if plan.tier in tier_counts:
                tier_counts[plan.tier] += 1
            if not verify_plan_zero_crop(plan, samples=(0.0, 0.5, 1.0)):
                findings.append({
                    "clip_index": idx,
                    "severity": "warn",
                    "type": "person_crop_risk",
                    "message": f"鏡頭 #{idx:02d} ({pc['file']}) 運鏡取樣點未完全包覆保護框 B_safe，建議改用 floating_card 或調整 safe_boxes",
                })
            if plan.tier == "tier1" and project.bar_h > 0 and plan.safe_union_px is not None:
                # Check if letterbox bars overlap safe_union_px mapped into target canvas
                bar_ratio = float(project.bar_h) / float(max(1, project.target_height))
                for p in (0.0, 0.5, 1.0):
                    tau = p * p * (3.0 - 2.0 * p) if plan.ease == "smoothstep" else p
                    wy0 = plan.w0[1] + (plan.w1[1] - plan.w0[1]) * tau
                    wy1 = plan.w0[3] + (plan.w1[3] - plan.w0[3]) * tau
                    wh = max(1e-3, wy1 - wy0)
                    sy0 = (plan.safe_union_px[1] - wy0) / wh
                    sy1 = (plan.safe_union_px[3] - wy0) / wh
                    if sy0 < bar_ratio or sy1 > (1.0 - bar_ratio):
                        findings.append({
                            "clip_index": idx,
                            "severity": "warn",
                            "type": "bar_h_person_overlap",
                            "message": (
                                f"鏡頭 #{idx:02d} ({pc['file']}) 電影黑邊 bar_h={project.bar_h}px "
                                "可能壓迫人物保護框，建議將 bar_h 設為 0 或改用 Tier 2 懸浮畫框"
                            ),
                        })
                        break
        elif is_photo_motion_active(pc) and pc.get("safe_boxes"):
            # Individual validation if batch aborted earlier
            try:
                prepare_edition_photo_clips([pc], project.source_dir, target_w=project.target_width, target_h=project.target_height)
            except ValueError as exc:
                findings.append({
                    "clip_index": idx,
                    "severity": "warn",
                    "type": "invalid_safe_boxes",
                    "message": f"鏡頭 #{idx:02d} ({pc['file']}) safe_boxes 無效：{exc}",
                })

    clip_meta = []
    for idx, c in enumerate(prepared_clips, start=1):
        dur = float(c["dur"])
        amb = c.get("ambient")
        is_voice = amb is not None and float(amb) >= 0.45
        raw_file = Path(c["file"])
        src_path = raw_file if raw_file.is_absolute() else (project.source_dir / c["file"])
        is_still = src_path.suffix.lower() in IMAGE_SUFFIXES
        if not is_still and src_path.is_file() and should_deinterlace(src_path, str(c.get("deinterlace", "auto"))):
            bwdif_clips.append(f"#{idx:02d} {c['file']}")
        clip_meta.append((idx, c, src_path, is_still, is_voice, amb, dur))

    def _probe_single_clip(item):
        _, c, src_path, is_still, is_voice, amb, dur = item
        if is_still:
            return None, None, None, []
        focus_msg, head_gray, tail_gray = _inspect_clip_edges(src_path, float(c["start"]), dur)
        voice_msgs = (
            check_clip_voice_and_cut(src_path, float(c["start"]), dur, float(amb))
            if is_voice
            else []
        )
        return focus_msg, head_gray, tail_gray, voice_msgs

    if len(clip_meta) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(clip_meta))) as ex:
            probe_results = list(ex.map(_probe_single_clip, clip_meta))
    else:
        probe_results = [_probe_single_clip(it) for it in clip_meta]

    prev_tail_gray: Optional[np.ndarray] = None
    prev_is_still = True
    for (idx, c, src_path, is_still, is_voice, amb, dur), (
        focus_msg,
        curr_head_gray,
        curr_tail_gray,
        voice_msgs,
    ) in zip(clip_meta, probe_results):
        trans = c.get("trans", "none")
        raw_td = c.get("trans_dur")
        td = 0.0 if trans == "none" else (float(raw_td) if raw_td is not None else xfade_default)
        if idx > 1:
            est_total = max(0.0, est_total - td)
        est_total += dur

        prev_c = clips[idx - 2] if idx > 1 else None
        prev_amb = prev_c.get("ambient") if prev_c is not None else None
        was_voice = prev_amb is not None and float(prev_amb) >= 0.45

        if idx > 1 and trans == "fade" and (is_voice != was_voice):
            findings.append({
                "clip_index": idx,
                "severity": "warn",
                "type": "cross_topic_dissolve",
                "message": f"鏡頭 #{idx:02d} ({c['file']}) 於人聲特寫與空景切換處使用 fade，易產生「半透明人臉疊在風景上」殘影，建議改用 trans='none' 硬切",
            })

        # 2a. 同檔非連續跳剪檢測（gap < 0.25s 視為無縫拆段調整音軌，不告警）
        if idx > 1 and prev_c is not None and not is_still and not prev_is_still and str(c["file"]) == str(prev_c["file"]):
            gap = abs(float(c["start"]) - (float(prev_c["start"]) + float(prev_c["dur"])))
            if gap >= 0.25:
                findings.append({
                    "clip_index": idx,
                    "severity": "warn",
                    "type": "same_file_jump_cut",
                    "message": (
                        f"鏡頭 #{idx - 1:02d} -> #{idx:02d} ({c['file']}) 同一支素材跳切 {gap:.2f}s，"
                        "易產生瞬移跳剪感；建議改留單一連續鏡頭，或於中間插入不同景別／照片遮蓋"
                    ),
                })

        if focus_msg:
            findings.append({
                "clip_index": idx,
                "severity": "warn",
                "type": "focus_edge",
                "message": f"鏡頭 #{idx:02d} ({c['file']} {c['start']:.1f}-{c['start']+dur:.1f}s)：{focus_msg}",
            })

        # 2b. 不同檔名但同機位構圖跳剪檢測（尾幀 vs 首幀 SSIM >= 0.72）
        if (
            idx > 1
            and prev_c is not None
            and not is_still
            and not prev_is_still
            and str(c["file"]) != str(prev_c["file"])
            and trans != "fadeblack"
            and prev_tail_gray is not None
            and curr_head_gray is not None
        ):
            sim = compute_frame_similarity(prev_tail_gray, curr_head_gray)
            if sim >= 0.72:
                findings.append({
                    "clip_index": idx,
                    "severity": "warn",
                    "type": "similar_framing_jump_cut",
                    "message": (
                        f"鏡頭 #{idx - 1:02d} ({prev_c['file']}) -> #{idx:02d} ({c['file']}) 構圖相似度達 {sim:.2f} (>= 0.72)，"
                        "疑似同機位連拍跳剪；建議擇一保留或切換景別／插入過場照片"
                    ),
                })

        for v_msg in voice_msgs:
            findings.append({
                "clip_index": idx,
                "severity": "warn",
                "type": "voice_check",
                "message": f"鏡頭 #{idx:02d} ({c['file']})：{v_msg}",
            })

        prev_tail_gray = curr_tail_gray
        prev_is_still = is_still

    # 3. 配樂風格與尾音對齊檢查（涵蓋 ed.bgm_tracks 全部曲目，含 two_chapter 第二首）
    bgm_profiles: List[dict] = []
    if project.music_dir and ed.bgm_tracks:
        for t_idx, rel_bgm in enumerate(ed.bgm_tracks):
            bgm_path = project.music_dir / rel_bgm
            if not bgm_path.exists():
                continue
            prof = analyze_bgm_track(bgm_path, music_root=project.music_dir)
            bgm_profiles.append(prof)
            is_closing = t_idx == len(ed.bgm_tracks) - 1
            track_label = f"第 {t_idx + 1} 首 `{prof['filename']}`"
            if not project.is_vertical and prof["mood_category"] == "energetic_beat":
                findings.append({
                    "clip_index": 0,
                    "severity": "warn",
                    "type": "bgm_mood_mismatch",
                    "message": (
                        f"配樂{track_label} 屬於強重拍/電音節奏 (flux={prof['percussive_flux']}, bass={prof['sub_bass_ratio']})，"
                        "若本片為詩意古街或自然風景紀錄，建議改用 poetic_calm / acoustic_folk 曲風避免視聽割裂"
                    ),
                })
            if not project.is_vertical and prof["second_half_surge_db"] >= 5.5 and (
                (len(ed.bgm_tracks) > 1 and is_closing) or est_total >= prof["duration"] * 0.45
            ):
                findings.append({
                    "clip_index": 0,
                    "severity": "warn",
                    "type": "bgm_second_half_surge",
                    "message": (
                        f"配樂{track_label} 後半段能量暴衝 +{prof['second_half_surge_db']:.1f} dB，"
                        "尾聲收尾時可能出現突兀重拍高潮"
                    ),
                })

    bgm_info = bgm_profiles[0] if bgm_profiles else None

    report = {
        "theme_id": project.theme_id,
        "edition": ed_key,
        "estimated_duration": round(est_total, 2),
        "bgm_profile": bgm_info,
        "bgm_profiles": bgm_profiles,
        "photo_motion_summary": tier_counts,
        "bwdif_clips": bwdif_clips,
        "findings": findings,
    }

    print(f"\n[算圖前預檢 Preflight] {project.title_main} ({ed_key}，預估片長 {est_total:.1f}s)")
    if sum(tier_counts.values()) > 0:
        print(
            f"  🖼️ 靜態照片運鏡分流：Tier1滿版={tier_counts['tier1']} | "
            f"Tier2懸浮畫框={tier_counts['tier2_card']} | Tier2雙拼={tier_counts['tier2_diptych']}"
        )
    if bwdif_clips:
        print(f"  🎞️ 自動 bwdif 去交錯：{len(bwdif_clips)} 鏡（{', '.join(bwdif_clips[:6])}{'...' if len(bwdif_clips) > 6 else ''}）")
    for t_idx, prof in enumerate(bgm_profiles, start=1):
        print(
            f"  🎵 配樂體檢 #{t_idx}：{prof['filename']} | 分類={prof['mood_category']} | "
            f"長度={prof['duration']:.1f}s (自然尾音={prof['natural_end_sec']:.1f}s, "
            f"後半能量差={prof['second_half_surge_db']:+.1f}dB)"
        )
    if not findings:
        print("  ✅ 通過所有預檢項目（無頭尾失焦、無人物裁切風險、無跨場人臉疊影、無人聲斷句或配樂衝突）！")
    else:
        for f in findings:
            icon = "⚠️" if f["severity"] == "warn" else "ℹ️"
            print(f"  {icon} [{f['type']}] {f['message']}")
    return report


def main(argv: Optional[List[str]] = None):
    parser = argparse.ArgumentParser(description="配樂曲庫聲學體檢與智慧推薦工具")
    parser.add_argument("--music-dir", type=Path, default=Path.home() / "Music" / "audiojungle", help="配樂資料夾路徑")
    parser.add_argument("--out-json", type=Path, default=Path("tmp/music_catalog.json"), help="輸出曲庫索引 JSON 路徑")
    parser.add_argument("--rescan", action="store_true", help="強制重新掃描所有音訊檔（預設若 JSON 已存在則直接讀取查詢）")
    parser.add_argument("--query-mood", choices=list(MOOD_LABELS.keys()), default=None, help="依目標氛圍查詢推薦配樂")
    parser.add_argument("--target-duration", type=float, default=60.0, help="目標影片秒數（預設 60s）")
    parser.add_argument("--exclude", action="append", default=[], help="要排除的已使用曲名關鍵字（可重複指定）")
    args = parser.parse_args(argv)

    out_json = args.out_json.expanduser()
    if out_json.exists() and not args.rescan:
        catalog = json.loads(out_json.read_text(encoding="utf-8"))
    else:
        catalog = scan_music_directory(args.music_dir.expanduser())
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[完成] 已掃描 {catalog['total_tracks']} 首配樂並儲存至：{out_json}")

    if args.query_mood:
        picks = rank_bgm_candidates(
            catalog.get("tracks", []),
            target_mood=args.query_mood,
            target_duration=args.target_duration,
            exclude_tracks=args.exclude,
        )
        print(f"\n🎯 推薦配樂（目標氛圍：{args.query_mood} — {MOOD_LABELS[args.query_mood]}，目標片長：{args.target_duration:.0f}s）：")
        for idx, p in enumerate(picks, start=1):
            tail_tag = "✓自然尾音" if p.get("has_natural_tail") else "無明顯尾音"
            print(
                f"  {idx}. [{p['match_score']:5.1f}分] {p['relpath']}\n"
                f"     長度={p['duration']:.1f}s (收尾={p['natural_end_sec']:.1f}s, {tail_tag}) | "
                f"BPM≈{p['estimated_bpm']:.0f} | 響度={p['mean_db']:.1f}dB | 後半起伏={p['second_half_surge_db']:+.1f}dB"
            )


if __name__ == "__main__":
    main()

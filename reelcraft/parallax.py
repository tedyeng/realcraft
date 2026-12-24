"""Data-driven 2.5D parallax microsite generator, music-synced recorder, and CLI."""

import argparse
import html
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from reelcraft.contrast import audit_image_boxes
from reelcraft.models import REPO_ROOT
from reelcraft.parallax_assets import chroma_key_file, generate_mobile_layer_variant

TEMPLATE_DIR = Path(__file__).resolve().parent / "parallax_template"
RECORDER_SCRIPT = REPO_ROOT / "tools" / "record_parallax.mjs"


def load_parallax_config(config_path: Path) -> dict:
    """Load and validate a parallax project JSON specification."""
    cfg_path = Path(config_path)
    if not cfg_path.is_file():
        raise FileNotFoundError(f"找不到視差專案設定檔：{cfg_path}")
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data.get("scenes"):
        raise ValueError(f"無效的視差專案設定檔（缺少 scenes）：{cfg_path}")
    return data


def _esc(val: object) -> str:
    return html.escape(str(val or ""), quote=True)


def _mobile_variant_rel(rel: str) -> Optional[str]:
    if rel.endswith("-3840.webp"):
        return rel[: -len("-3840.webp")] + "-1600.webp"
    return None


def _collect_referenced_asset_rels(cfg: dict) -> List[str]:
    rel_paths: List[str] = []
    for sc in cfg["scenes"]:
        for layer in sc.get("layers", []):
            rel_paths.append(layer["src"])
    for wipe in cfg.get("wipes", []):
        if wipe.get("type") == "wings":
            rel_paths.extend([wipe["leftSrc"], wipe["rightSrc"]])
        else:
            rel_paths.append(wipe["src"])
    for item in (cfg.get("exif_dialog") or {}).get("items", []):
        rel_paths.append(item["thumb"])
    return rel_paths


def _render_responsive_img(
    *,
    src: str,
    available_mobile: Set[str],
    img_id: Optional[str] = None,
    img_class: Optional[str] = None,
    alt: str = "",
    extra_attrs: str = "",
    indent: str = "        ",
) -> str:
    mob_rel = _mobile_variant_rel(src)
    id_attr = f' id="{_esc(img_id)}"' if img_id else ""
    cls_attr = f' class="{_esc(img_class)}"' if img_class else ""
    aria_hidden = "" if alt else ' aria-hidden="true"'
    extra = f" {extra_attrs.strip()}" if extra_attrs.strip() else ""
    img_tag = (
        f'<img{id_attr}{cls_attr} src="{_esc(src)}" alt="{_esc(alt)}"'
        f'{aria_hidden} width="3840" height="2160"{extra} />'
    )
    if mob_rel and mob_rel in available_mobile:
        return "\n".join(
            [
                f'{indent}<picture class="layer-picture">',
                f'{indent}  <source media="(max-width: 900px), (max-height: 540px)" srcset="{_esc(mob_rel)}" type="image/webp" />',
                f'{indent}  {img_tag}',
                f'{indent}</picture>',
            ]
        )
    return f"{indent}{img_tag}"


def _render_scenes_html(cfg: dict, available_mobile: Optional[Set[str]] = None) -> str:
    mob_set = available_mobile or set()
    lines: List[str] = []
    brand_title = _esc(cfg.get("brand_title", ""))
    for idx, sc in enumerate(cfg["scenes"]):
        cls = "scene is-active" if idx == 0 else "scene"
        lines.append(f'      <section id="{_esc(sc["id"])}" class="{cls}" aria-label="{_esc(sc.get("aria", ""))}">')
        title_inserted = False
        extra_attrs = 'fetchpriority="high" decoding="async"' if idx == 0 else 'decoding="async"'
        for layer in sc.get("layers", []):
            role = layer.get("role", "scene")
            l_cls = f"layer layer--{role}"
            alt = str(layer.get("alt", "") or "")
            lines.append(
                _render_responsive_img(
                    src=layer["src"],
                    available_mobile=mob_set,
                    img_id=layer["id"],
                    img_class=l_cls,
                    alt=alt,
                    extra_attrs=extra_attrs,
                    indent="        ",
                )
            )
            if idx == 0 and role == "scene" and not title_inserted:
                lines.append('        <div id="cover-title-wrap" class="cover-title-wrap" aria-hidden="false">')
                lines.append(f'          <h1 id="cover-title" class="cover-title">{brand_title}</h1>')
                lines.append("        </div>")
                title_inserted = True
        lines.append("      </section>")
    return "\n".join(lines)


def _render_wipes_html(cfg: dict, available_mobile: Optional[Set[str]] = None) -> str:
    mob_set = available_mobile or set()
    lines: List[str] = []
    for wipe in cfg.get("wipes", []):
        if wipe.get("type") == "wings":
            lines.append(
                f'      <div id="{_esc(wipe["leftId"])}" class="wipe-layer wipe-wing wipe-wing--left" aria-hidden="true">'
            )
            lines.append(
                _render_responsive_img(
                    src=wipe["leftSrc"],
                    available_mobile=mob_set,
                    alt="",
                    extra_attrs='decoding="async"',
                    indent="        ",
                )
            )
            lines.append("      </div>")
            lines.append(
                f'      <div id="{_esc(wipe["rightId"])}" class="wipe-layer wipe-wing wipe-wing--right" aria-hidden="true">'
            )
            lines.append(
                _render_responsive_img(
                    src=wipe["rightSrc"],
                    available_mobile=mob_set,
                    alt="",
                    extra_attrs='decoding="async"',
                    indent="        ",
                )
            )
            lines.append("      </div>")
        else:
            lines.append(f'      <div id="{_esc(wipe["id"])}" class="wipe-layer" aria-hidden="true">')
            lines.append(
                _render_responsive_img(
                    src=wipe["src"],
                    available_mobile=mob_set,
                    alt="",
                    extra_attrs='decoding="async"',
                    indent="        ",
                )
            )
            lines.append("      </div>")
    return "\n".join(lines)


def _render_copies_html(cfg: dict) -> str:
    lines: List[str] = []
    scenes = cfg["scenes"]
    cta_label = _esc(cfg.get("finale_cta_label", "探索影像索引"))
    back_label = _esc(cfg.get("back_to_start_label", "回到起點"))

    for idx, sc in enumerate(scenes):
        copy = sc.get("copy")
        if not copy:
            continue
        pos = _esc(copy.get("position", "top-left"))
        theme = _esc(copy.get("theme", "dark"))
        cls = f"beat-copy beat-copy--{pos} beat-copy--{theme}"
        lines.append(f'      <article id="{_esc(copy["id"])}" class="{cls}" aria-hidden="true">')
        lines.append(f'        <h2>{_esc(copy.get("title", ""))}</h2>')
        lines.append(f'        <p>{_esc(copy.get("body", ""))}</p>')
        if idx == len(scenes) - 1:
            lines.append('        <div class="finale-actions">')
            if cfg.get("exif_dialog"):
                lines.append(
                    f'          <button type="button" class="action-btn action-btn--dawn" data-dialog="dialog-exif">{cta_label}</button>'
                )
            lines.append(
                f'          <button type="button" id="back-to-start" class="action-btn action-btn--ghost-light">{back_label}</button>'
            )
            lines.append("        </div>")
        lines.append("      </article>")
    return "\n".join(lines)


def _render_dialogs_html(cfg: dict, available_mobile: Optional[Set[str]] = None) -> str:
    mob_set = available_mobile or set()
    blocks: List[str] = []
    exif = cfg.get("exif_dialog")
    if exif:
        items_html: List[str] = []
        for item in exif.get("items", []):
            thumb_src = item["thumb"]
            mob_rel = _mobile_variant_rel(thumb_src)
            if mob_rel and mob_rel in mob_set:
                thumb_src = mob_rel
            items_html.append(
                "\n".join(
                    [
                        f'        <button type="button" class="exif-item" data-jump-p="{float(item["jump_p"]):.3f}">',
                        f'          <img class="exif-thumb" src="{_esc(thumb_src)}" alt="{_esc(item.get("thumb_alt", ""))}" width="160" height="90" loading="lazy" decoding="async" />',
                        '          <span class="exif-meta">',
                        f'            <span class="exif-time">{_esc(item.get("time", ""))}</span>',
                        f'            <span class="exif-desc">{_esc(item.get("desc", ""))}</span>',
                        "          </span>",
                        '          <span class="exif-jump">前往此景</span>',
                        "        </button>",
                    ]
                )
            )
        blocks.append(
            "\n".join(
                [
                    '  <dialog id="dialog-exif" class="story-dialog" aria-labelledby="dialog-exif-title">',
                    '    <div class="story-dialog__card">',
                    '      <div class="story-dialog__head">',
                    f'        <h2 id="dialog-exif-title">{_esc(exif.get("title", "拍攝紀實"))}</h2>',
                    '        <button type="button" class="dialog-close" data-close-dialog aria-label="關閉視窗">關閉</button>',
                    "      </div>",
                    f'      <p class="story-dialog__lead">{_esc(exif.get("lead", ""))}</p>',
                    '      <div class="exif-index">',
                    "\n".join(items_html),
                    "      </div>",
                    "    </div>",
                    "  </dialog>",
                ]
            )
        )

    notes = cfg.get("notes_dialog")
    if notes:
        li_html = [
            f'        <li><strong>{_esc(it.get("label", ""))}</strong>: {_esc(it.get("text", ""))}</li>'
            for it in notes.get("items", [])
        ]
        blocks.append(
            "\n".join(
                [
                    '  <dialog id="dialog-notes" class="story-dialog" aria-labelledby="dialog-notes-title">',
                    '    <div class="story-dialog__card">',
                    '      <div class="story-dialog__head">',
                    f'        <h2 id="dialog-notes-title">{_esc(notes.get("title", "賞景筆記"))}</h2>',
                    '        <button type="button" class="dialog-close" data-close-dialog aria-label="關閉視窗">關閉</button>',
                    "      </div>",
                    f'      <p class="story-dialog__lead">{_esc(notes.get("lead", ""))}</p>',
                    '      <ul class="notes-list">',
                    "\n".join(li_html),
                    "      </ul>",
                    "    </div>",
                    "  </dialog>",
                ]
            )
        )
    return "\n\n".join(blocks)


def _resolve_candidate_assets_dir(cfg: dict, assets_src_dir: Optional[Path]) -> Optional[Path]:
    candidate_src = assets_src_dir
    if candidate_src is None and cfg.get("default_assets_dir"):
        default_dir = REPO_ROOT / cfg["default_assets_dir"]
        if default_dir.is_dir():
            candidate_src = default_dir
    if candidate_src is None or not candidate_src.is_dir():
        return None
    return candidate_src


def _find_source_asset(candidate_src: Path, rel: str) -> Optional[Path]:
    src_direct = candidate_src / Path(rel).name
    if src_direct.is_file():
        return src_direct
    src_rel = candidate_src / rel
    if src_rel.is_file():
        return src_rel
    return None


def _stage_referenced_assets(cfg: dict, out_dir: Path, assets_src_dir: Optional[Path], symlink_assets: bool) -> int:
    rel_paths = _collect_referenced_asset_rels(cfg)
    candidate_src = _resolve_candidate_assets_dir(cfg, assets_src_dir)
    if candidate_src is None:
        return 0

    staged = 0
    seen = set()
    for rel in rel_paths:
        if rel in seen:
            continue
        seen.add(rel)
        dst = out_dir / rel
        if dst.exists():
            continue
        src_direct = _find_source_asset(candidate_src, rel)
        if src_direct is None or src_direct.resolve() == dst.resolve():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if symlink_assets:
            os.symlink(src_direct.resolve(), dst)
        else:
            shutil.copy2(src_direct, dst)
        staged += 1
    return staged


def _ensure_mobile_variants(
    rel_paths: List[str],
    out_dir: Path,
    candidate_src: Optional[Path],
    symlink_assets: bool,
) -> Set[str]:
    available_mobile: Set[str] = set()
    seen: Set[str] = set()
    for rel in rel_paths:
        if rel in seen:
            continue
        seen.add(rel)
        mob_rel = _mobile_variant_rel(rel)
        if not mob_rel:
            continue
        src_3840 = out_dir / rel
        dst_1600 = out_dir / mob_rel

        if dst_1600.is_file() and (not src_3840.is_file() or dst_1600.stat().st_mtime >= src_3840.stat().st_mtime):
            available_mobile.add(mob_rel)
            continue

        prebuilt = _find_source_asset(candidate_src, mob_rel) if candidate_src is not None else None
        if prebuilt is not None and prebuilt.resolve() != dst_1600.resolve():
            if not src_3840.is_file() or prebuilt.stat().st_mtime >= src_3840.stat().st_mtime:
                dst_1600.parent.mkdir(parents=True, exist_ok=True)
                if dst_1600.exists() or dst_1600.is_symlink():
                    dst_1600.unlink()
                if symlink_assets:
                    os.symlink(prebuilt.resolve(), dst_1600)
                else:
                    shutil.copy2(prebuilt, dst_1600)
                available_mobile.add(mob_rel)
                continue

        if src_3840.is_file():
            generate_mobile_layer_variant(src_3840, dst_1600)
            available_mobile.add(mob_rel)

    return available_mobile


def build_parallax_site(
    config_path: Path,
    out_dir: Path,
    *,
    assets_src_dir: Optional[Path] = None,
    symlink_assets: bool = False,
) -> Path:
    """Render a complete static 2.5D parallax microsite from a declarative JSON config."""
    cfg = load_parallax_config(config_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    _stage_referenced_assets(cfg, out_dir, assets_src_dir=assets_src_dir, symlink_assets=symlink_assets)
    candidate_src = _resolve_candidate_assets_dir(cfg, assets_src_dir)
    available_mobile = _ensure_mobile_variants(
        _collect_referenced_asset_rels(cfg),
        out_dir,
        candidate_src=candidate_src,
        symlink_assets=symlink_assets,
    )

    header_actions = []
    for act in cfg.get("header_actions", []):
        variant = _esc(act.get("variant", "nav-primary"))
        header_actions.append(
            f'      <button type="button" class="action-btn action-btn--{variant}" data-dialog="{_esc(act["dialog"])}">{_esc(act["label"])}</button>'
        )

    rail_dots = []
    for sc in cfg["scenes"]:
        r_label = _esc(sc.get("rail_label") or sc.get("aria") or sc["id"])
        t_p = float(sc.get("target_p", 0.0))
        rail_dots.append(
            f'    <button type="button" class="chapter-dot" data-target-p="{t_p:.3f}" aria-label="前往{r_label}" title="{r_label}"></button>'
        )

    theme_vars = cfg.get("theme", {})
    theme_style_tag = ""
    if isinstance(theme_vars, dict) and theme_vars:
        css_pairs = "; ".join(f"{k}: {v}" for k, v in theme_vars.items())
        theme_style_tag = f"\n  <style>:root {{ {css_pairs}; }}</style>"

    runtime_cfg = {
        **(cfg.get("config") or {}),
        "scenes": cfg["scenes"],
        "wipes": cfg.get("wipes", []),
    }
    config_json = json.dumps(runtime_cfg, ensure_ascii=False).replace("</", "<\\/")

    tmpl = (TEMPLATE_DIR / "index.html.tmpl").read_text(encoding="utf-8")
    replacements: Dict[str, str] = {
        "__LANG__": _esc(cfg.get("lang", "zh-Hant")),
        "__PAGE_TITLE__": _esc(cfg.get("title", cfg.get("brand_title", "ReelCraft Parallax"))),
        "__PAGE_DESCRIPTION__": _esc(cfg.get("description", "")),
        "__THEME_STYLE_TAG__": theme_style_tag,
        "__BRAND_TITLE__": _esc(cfg.get("brand_title", "")),
        "__LOADER_NOTE__": _esc(cfg.get("loader_note", "正在載入 4K 層次影像")),
        "__HOME_ARIA__": _esc(cfg.get("home_aria", "回到起點")),
        "__STAGE_ARIA__": _esc(cfg.get("stage_aria", "2.5D 視差攝影故事")),
        "__HEADER_ACTIONS_HTML__": "\n".join(header_actions),
        "__CHAPTER_RAIL_HTML__": "\n".join(rail_dots),
        "__SCENES_HTML__": _render_scenes_html(cfg, available_mobile),
        "__WIPES_HTML__": _render_wipes_html(cfg, available_mobile),
        "__COPIES_HTML__": _render_copies_html(cfg),
        "__SCROLL_HEIGHT_VH__": str(int(cfg.get("scroll_height_vh", 1100))),
        "__DIALOGS_HTML__": _render_dialogs_html(cfg, available_mobile),
        "__PARALLAX_CONFIG_JSON__": config_json,
    }
    rendered_html = tmpl
    for token, value in replacements.items():
        rendered_html = rendered_html.replace(token, value)

    (out_dir / "index.html").write_text(rendered_html, encoding="utf-8")
    shutil.copy2(TEMPLATE_DIR / "styles.css", out_dir / "styles.css")
    shutil.copy2(TEMPLATE_DIR / "app.js", out_dir / "app.js")
    return out_dir


def resolve_parallax_bgm(
    bgm: Optional[str],
    music_dir: Optional[Path] = None,
    duration_hint: float = 29.0,
) -> Tuple[Optional[Path], Optional[float]]:
    """Resolve explicit/auto BGM track and return `(bgm_path, suggested_duration_sec)`."""
    if bgm is None:
        return None, None
    bgm_norm = bgm.strip()
    if bgm_norm.lower() in ("", "none", "null", "false"):
        return None, None

    eff_music_dir = (music_dir or (Path.home() / "Music" / "audiojungle")).expanduser()
    if bgm_norm.lower() == "auto":
        from reelcraft.music import rank_bgm_candidates, scan_music_directory

        catalog = scan_music_directory(eff_music_dir)
        ranked = rank_bgm_candidates(
            catalog["tracks"],
            target_mood="poetic_calm",
            target_duration=duration_hint,
            top_k=1,
        )
        if not ranked:
            return None, None
        best = ranked[0]
        chosen = eff_music_dir / best["relpath"]
        rec_dur = round(float(best["natural_end_sec"]) + 1.0, 2) if best.get("has_natural_tail") else None
        return chosen, rec_dur

    candidate = Path(bgm_norm).expanduser()
    if not candidate.is_file():
        candidate = eff_music_dir / bgm_norm
    if not candidate.is_file():
        raise FileNotFoundError(f"找不到指定的配樂檔案：{bgm}")

    try:
        from reelcraft.music import analyze_bgm_track

        info = analyze_bgm_track(candidate)
        rec_dur = round(float(info["natural_end_sec"]) + 1.0, 2) if info.get("has_natural_tail") else None
        return candidate, rec_dur
    except Exception:
        return candidate, None


def resolve_default_parallax_output(
    site_dir: Path,
    *,
    config: Optional[dict] = None,
    resolution: str = "4k",
    preview: bool = False,
    output_dir: Optional[Path] = None,
) -> Path:
    """Resolve the default output MP4 path under `~/Movies` (or `VIDEO_OUTPUT_DIR` / `--output-dir`)."""
    base_dir = (
        Path(output_dir).expanduser()
        if output_dir is not None
        else Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))).expanduser()
    )
    stem = (config.get("project_id") if isinstance(config, dict) else None) or Path(site_dir).resolve().name
    suffix = "_PREVIEW.mp4" if preview else f"_{resolution}.mp4"
    return base_dir / f"{stem}{suffix}"


def record_parallax_video(
    site_dir: Path,
    out_mp4: Optional[Path] = None,
    *,
    bgm_path: Optional[Path] = None,
    duration: float = 29.0,
    resolution: str = "4k",
    fps: Optional[int] = None,
    keyframes: Optional[List[List[float]]] = None,
    clean_ui: bool = False,
    software: bool = False,
) -> Path:
    """Invoke `tools/record_parallax.mjs` to render a music-synced MP4 from a parallax site."""
    if not RECORDER_SCRIPT.is_file():
        raise FileNotFoundError(f"找不到錄影腳本：{RECORDER_SCRIPT}")
    site_dir = Path(site_dir)
    if not (site_dir / "index.html").is_file():
        raise FileNotFoundError(f"網站目錄缺少 index.html：{site_dir}")

    if out_mp4 is None:
        eff_out_mp4 = resolve_default_parallax_output(
            site_dir,
            resolution=resolution,
            preview=(resolution == "720p" and fps == 30),
        )
    else:
        eff_out_mp4 = Path(out_mp4).expanduser()

    cmd = [
        "node",
        str(RECORDER_SCRIPT),
        "--site",
        str(site_dir),
        "--out",
        str(eff_out_mp4),
        "--duration",
        f"{float(duration):.2f}",
        "--resolution",
        resolution,
    ]
    if bgm_path is not None:
        cmd.extend(["--bgm", str(bgm_path)])
    if fps is not None:
        cmd.extend(["--fps", str(int(fps))])
    if clean_ui:
        cmd.append("--clean-ui")
    if software:
        cmd.append("--software")

    tmp_kf_path: Optional[Path] = None
    try:
        if keyframes is not None:
            fd, raw_path = tempfile.mkstemp(prefix="reelcraft_kf_", suffix=".json")
            os.close(fd)
            tmp_kf_path = Path(raw_path)
            tmp_kf_path.write_text(json.dumps(keyframes), encoding="utf-8")
            cmd.extend(["--keyframes", str(tmp_kf_path)])

        subprocess.run(cmd, check=True)
    finally:
        if tmp_kf_path is not None and tmp_kf_path.exists():
            tmp_kf_path.unlink()

    return eff_out_mp4


def main(argv: Optional[List[str]] = None):
    parser = argparse.ArgumentParser(
        prog="reelcraft parallax",
        description="ReelCraft 2.5D 視差微網站建構、4K60 錄影、去背與 WCAG 對比預檢工具",
    )
    sub = parser.add_subparsers(dest="action", required=True)

    p_build = sub.add_parser("build", help="由 JSON 設定檔生成靜態 2.5D 視差網站")
    p_build.add_argument("config", type=Path, help="視差專案 JSON 設定檔（例如 projects/hakuba_sanzan_parallax.json）")
    p_build.add_argument("--out", type=Path, required=True, help="輸出網站目錄")
    p_build.add_argument("--assets-dir", type=Path, default=None, help="既有圖層 WebP/PNG 來源目錄")
    p_build.add_argument("--symlink-assets", action="store_true", help="使用符號連結匯入圖層以節省磁碟空間")

    p_rec = sub.add_parser("record", help="以 Playwright + FFmpeg 錄製視差網站並混入配樂")
    p_rec.add_argument("--site", type=Path, required=True, help="已建置的視差網站目錄")
    p_rec.add_argument("--out", type=Path, default=None, help="輸出 MP4 路徑（省略時預設輸出至 ~/Movies/<project_id>_<res>.mp4，支援 VIDEO_OUTPUT_DIR）")
    p_rec.add_argument("--output-dir", type=Path, default=None, help="省略 --out 時之自訂輸出資料夾（預設：~/Movies 或 VIDEO_OUTPUT_DIR）")
    p_rec.add_argument("--bgm", type=str, default=None, help="配樂檔路徑、'auto'（從曲庫推薦）或 'none'")
    p_rec.add_argument("--music-dir", type=Path, default=None, help="自訂配樂庫根目錄")
    p_rec.add_argument("--resolution", choices=["720p", "1080p", "4k"], default="4k", help="輸出解析度")
    p_rec.add_argument("--preview", action="store_true", help="快速預覽模式（等同 --resolution 720p --fps 30）")
    p_rec.add_argument("--duration", type=float, default=None, help="總片長秒數（若未指定則依配樂自然尾音對齊或 29.0s）")
    p_rec.add_argument("--fps", type=int, default=None, help="影格率")
    p_rec.add_argument("--keyframes", type=Path, default=None, help="自訂關鍵影格 JSON 檔")
    p_rec.add_argument("--config", type=Path, default=None, help="從專案 JSON 載入預設 keyframes 與配樂設定")
    p_rec.add_argument("--clean-ui", action="store_true", help="電影潔淨錄影模式（隱藏角落按鈕、進度點與結尾行動鈕）")
    p_rec.add_argument("--software", action="store_true", help="使用 libx264 軟體編碼")

    p_key = sub.add_parser("key", help="執行洋紅 #FF00FF、純綠 #00FF00 或藍天前景色鍵去背與溢色修邊")
    p_key.add_argument("--src", type=Path, required=True, help="來源圖片路徑")
    p_key.add_argument("--out", type=Path, required=True, help="輸出 RGBA WebP/PNG 路徑")
    p_key.add_argument("--mode", choices=["magenta", "green", "bluesky"], default="magenta", help="去背模式")
    p_key.add_argument("--width", type=int, default=3840)
    p_key.add_argument("--height", type=int, default=2160)
    p_key.add_argument("--bleed", type=str, default="", help="透明底色溢出補償 r,g,b（例如 14,18,16）")

    p_con = sub.add_parser("contrast", help="執行圖片局部 WCAG 2.1 像素對比預檢")
    p_con.add_argument("--image", type=Path, required=True, help="截圖或底圖路徑")
    p_con.add_argument("--box", type=str, required=True, help="像素邊界框 x0,y0,x1,y1")
    p_con.add_argument("--text-rgb", type=str, required=True, help="文字 RGB r,g,b")
    p_con.add_argument("--large-text", action="store_true", help="套用大字體門檻（>= 3.0）")

    args = parser.parse_args(argv)

    if args.action == "build":
        out = build_parallax_site(
            args.config,
            args.out,
            assets_src_dir=args.assets_dir,
            symlink_assets=args.symlink_assets,
        )
        print(f"[完成] 2.5D 視差網站已建置於：{out}")
        return

    if args.action == "record":
        res_mode = "720p" if args.preview else args.resolution
        fps_val = 30 if args.preview and args.fps is None else args.fps
        kf_data = None
        bgm_spec = args.bgm
        dur_hint = args.duration or 29.0
        cfg_loaded: Optional[dict] = None

        if args.config:
            cfg_loaded = load_parallax_config(args.config)
            rec_cfg = cfg_loaded.get("recording") or {}
            kf_data = rec_cfg.get("keyframes")
            if args.duration is None and rec_cfg.get("duration"):
                dur_hint = float(rec_cfg["duration"])
            if bgm_spec is None and rec_cfg.get("bgm_hint"):
                bgm_spec = str(rec_cfg["bgm_hint"])

        if args.keyframes:
            raw_kf = json.loads(args.keyframes.read_text(encoding="utf-8"))
            kf_data = raw_kf if isinstance(raw_kf, list) else raw_kf.get("keyframes")

        bgm_path, rec_dur = resolve_parallax_bgm(bgm_spec, music_dir=args.music_dir, duration_hint=dur_hint)
        eff_dur = float(args.duration) if args.duration is not None else (rec_dur or dur_hint)
        if bgm_path:
            print(f"[配樂對齊] {bgm_path.name} -> 錄製片長 {eff_dur:.2f}s")

        target_out = (
            args.out.expanduser()
            if args.out is not None
            else resolve_default_parallax_output(
                args.site,
                config=cfg_loaded,
                resolution=res_mode,
                preview=args.preview,
                output_dir=args.output_dir,
            )
        )

        out = record_parallax_video(
            args.site,
            target_out,
            bgm_path=bgm_path,
            duration=eff_dur,
            resolution=res_mode,
            fps=fps_val,
            keyframes=kf_data,
            clean_ui=args.clean_ui,
            software=args.software,
        )
        print(f"[完成] 視差影片已輸出：{out}")
        return

    if args.action == "key":
        bleed_rgb = None
        if args.bleed.strip():
            parts = [int(v.strip()) for v in args.bleed.split(",")]
            if len(parts) != 3:
                raise SystemExit("[錯誤] `--bleed` 必須為 r,g,b 三個整數。")
            bleed_rgb = (parts[0], parts[1], parts[2])
        out = chroma_key_file(
            args.src,
            args.out,
            mode=args.mode,
            width=args.width,
            height=args.height,
            bleed_rgb=bleed_rgb,
        )
        print(f"[完成] 去背圖層已輸出：{out}")
        return

    if args.action == "contrast":
        box = tuple(int(v.strip()) for v in args.box.split(","))
        text_rgb = tuple(int(v.strip()) for v in args.text_rgb.split(","))
        if len(box) != 4 or len(text_rgb) != 3:
            raise SystemExit("[錯誤] `--box` 須為 4 個整數、`--text-rgb` 須為 3 個整數。")
        results = audit_image_boxes(
            args.image,
            [{"label": "CLI", "box": box, "text_rgb": text_rgb, "large_text": args.large_text}],
        )
        res = results[0]
        print(json.dumps(res, ensure_ascii=False))
        if not res["passed"]:
            raise SystemExit(2)

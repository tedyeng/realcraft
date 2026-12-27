"""Unified CLI and per-theme CLI runner for ReelCraft."""

import argparse
import importlib.util
import sys
from pathlib import Path
from typing import List, Optional

from reelcraft.audio import detect_bgm_beats
from reelcraft.models import REPO_ROOT, ThemeProject
from reelcraft.renderer import render_edition
from reelcraft.thumbnails import render_thumbnails


def _parse_theme_editions(project: ThemeProject, raw_edition: str) -> List[str]:
    text = raw_edition.strip()
    if text.lower() == "all":
        return list(project.editions.keys())

    avail = ", ".join(project.editions.keys())
    keys: List[str] = []
    seen = set()
    for part in text.split(","):
        k = part.strip()
        if not k:
            continue
        if k not in project.editions:
            raise SystemExit(f"[錯誤] 主題 {project.theme_id} 不存在版本 {k!r}（可用：{avail}、all）")
        if k not in seen:
            keys.append(k)
            seen.add(k)
    if not keys:
        raise SystemExit(f"[錯誤] `--edition` 未指定任何有效版本（可用：{avail}、all）")
    return keys


def run_theme_cli(project: ThemeProject, argv: Optional[List[str]] = None):
    default_ed = "short" if "short" in project.editions else next(iter(project.editions.keys()))
    parser = argparse.ArgumentParser(description=f"影片主題算圖引擎：{project.title_main}")
    parser.add_argument("--edition", type=str, default=default_ed, help=f"要算圖的版本（預設：{default_ed}；支援逗號分隔如 short,A 或 all）")
    parser.add_argument("--output-dir", type=Path, default=None, help=f"自訂輸出資料夾路徑 (預設：{project.output_dir})")
    parser.add_argument("--source-dir", type=Path, default=None, help=f"自訂原始素材資料夾路徑 (預設：{project.source_dir})")
    parser.add_argument("--music-dir", type=str, default=None, help=f"自訂配樂庫資料夾路徑，若傳入 'none' 則不使用背景音樂 (預設：{project.music_dir})")
    parser.add_argument("--no-music", action="store_true", help="不使用背景音樂，100%% 保留原始影片環境音")
    parser.add_argument("--preview", "--draft", dest="preview", action="store_true", help="⚡ 快速預覽模式（以 720p 30fps 免底片顆粒極速算圖，供對拍與字幕確認）")
    parser.add_argument("--preflight", action="store_true", help="🔍 算圖前快速預檢（檢查頭尾拉焦失焦、人聲電平與斷句、跨場疊影與配樂風格衝突，不執行算圖）")
    parser.add_argument("--review", action="store_true", help="🎬 算圖後自動呼叫 Gemini 多模態審片並執行本地抽幀／音訊防幻覺核實（建議搭配 --preview）")
    parser.add_argument("--detect-beats", action="store_true", help="🎵 自動分析並列出指定版本配樂的顯著鼓點與重拍秒數（供 beat_anchor 設定）")
    parser.add_argument("--sync-doc", action="store_true", help="📝 算圖完成後自動將精準分鏡時間軸與 YouTube Chapters 寫入 docs/themes/<id>_timeline.md")
    parser.add_argument("--thumbnails", action="store_true", help="產出該主題縮圖（橫式 1920x1080 YouTube 縮圖／直式 1080x1920 Reels 封面）")
    parser.add_argument("--only-thumbnails", action="store_true", help="僅產出縮圖／封面，不進行影片算圖")
    parser.add_argument("--clean-cache", action="store_true", help="算圖完成後清除中繼片段快取")
    parser.add_argument("--publish", action="store_true", help="算圖完成後自動進入發布流程（reelcraft publish）")
    parser.add_argument("--platform", choices=["yt", "ig", "all"], default="yt", help="搭配 --publish 指定目標平台（預設 yt；all 自動僅送 9:16 至 IG）")
    parser.add_argument("--prefer-4k", action="store_true", help="搭配 --publish --platform ig/all 強制選用 _4K.mp4（預設 _1080p.mp4）")
    parser.add_argument("--prefer-1080p", action="store_true", help="搭配 --publish --platform ig/all 顯式選用 _1080p.mp4（預設行為）")
    parser.add_argument("--thumb-offset", type=str, default=None, help="搭配 --publish --platform ig/all 指定 IG 封面時間（如 4.5s、4500ms）")
    parser.add_argument("--preview-thumbs", action="store_true", help="搭配 --publish --platform ig/all 產出候選封面條 JPG")
    parser.add_argument("--no-preview-thumbs", action="store_true", help="搭配 --publish --dry-run 略過自動產出 IG 候選封面條 JPG")
    parser.add_argument("--dry-run", action="store_true", help="搭配 --publish 僅執行發布預檢並印出 Payload")
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default=None, help="搭配 --publish 指定隱私狀態（預設 private）")
    parser.add_argument("--publish-at", type=str, default=None, help="搭配 --publish 指定排程發布時間（RFC 3339）")
    parser.add_argument("--schedule-interval", type=float, default=None, help="搭配 --publish 與多版本指定錯開排程間隔小時數")
    parser.add_argument("--playlist", type=str, default=None, help="搭配 --publish 指定加入之播放清單名稱或 ID")
    parser.add_argument("--create-playlist", action="store_true", help="搭配 --publish 找不到指定播放清單時自動建立")
    parser.add_argument("--cross-link", action="store_true", help="搭配 --publish 與多版本於說明欄自動互連其他版本連結")
    parser.add_argument("--allow-preview", action="store_true", help="允許搭配 --preview --publish 上傳預覽片")
    parser.add_argument("--force", action="store_true", help="搭配 --publish 忽略防重複上傳紀錄強制重新上傳")
    parser.add_argument("--yes", "-y", action="store_true", help="搭配 --publish 跳過上傳前互動確認")
    args = parser.parse_args(argv)

    if args.publish and args.preview and not args.allow_preview:
        raise SystemExit(
            "[錯誤] 禁止搭配 `--preview` 直接 `--publish` 上傳預覽片；"
            "請移除 `--preview` 產出正式 4K 版，或明確加上 `--allow-preview`。"
        )
    if args.publish and args.schedule_interval is not None and not args.publish_at:
        raise SystemExit("[錯誤] `--schedule-interval` 必須搭配 `--publish-at` 起始時間使用。")

    if args.review:
        from reelcraft.curator import resolve_gemini_api_key
        if not resolve_gemini_api_key():
            raise SystemExit("[錯誤] 啟用 `--review` 需要在專案 `.env` 或環境變數設定有效的 `GEMINI_API_KEY`。")

    if args.output_dir is not None:
        project.output_dir = args.output_dir.expanduser()
    if args.source_dir is not None:
        project.source_dir = args.source_dir.expanduser()
    if args.no_music or (args.music_dir is not None and args.music_dir.strip().lower() in ("", "none", "null", "false")):
        project.music_dir = None
    elif args.music_dir is not None:
        project.music_dir = Path(args.music_dir).expanduser()

    keys = _parse_theme_editions(project, args.edition)

    if args.preflight:
        from reelcraft.music import preflight_check_edition
        for k in keys:
            preflight_check_edition(project, k)
        return

    if args.detect_beats:
        for k in keys:
            detect_bgm_beats(project, k)
        return

    if args.only_thumbnails:
        if args.publish:
            print("⚠️  已指定 `--only-thumbnails`，本次僅產出縮圖並略過 `--publish` 上傳流程。", file=sys.stderr)
        render_thumbnails(project)
        return

    rendered_targets = []
    for i, k in enumerate(keys):
        keep = True if (i < len(keys) - 1 or not args.clean_cache) else False
        eff_sync_doc = bool(args.sync_doc or args.review)
        rendered_path = render_edition(project, k, keep_cache=keep, preview=args.preview, sync_doc=eff_sync_doc)
        if rendered_path is not None:
            publish_video_path = (
                rendered_path
                if args.preview
                else (project.output_dir / f"{project.editions[k].output_stem}_4K.mp4")
            )
            rendered_targets.append((k, publish_video_path))
        if args.review and rendered_path is not None:
            from reelcraft.critic import review_rendered_video
            timeline_md = REPO_ROOT / "docs" / "themes" / f"{project.theme_id}_timeline.md"
            review_rendered_video(
                video_path=rendered_path,
                title=project.title_main,
                format_mode=project.format_mode,
                timeline_md_path=timeline_md if timeline_md.exists() else None,
                project=project,
            )

    if args.thumbnails:
        render_thumbnails(project)

    if args.publish and rendered_targets:
        from reelcraft.youtube.cli import publish_rendered_editions

        pub_kwargs = dict(
            privacy_status=args.privacy,
            publish_at=args.publish_at,
            schedule_interval=args.schedule_interval,
            playlist=args.playlist,
            create_playlist_flag=args.create_playlist,
            cross_link=args.cross_link,
            allow_preview=args.allow_preview,
            dry_run=args.dry_run,
            assume_yes=args.yes,
            force=args.force,
        )
        if args.platform != "yt":
            pub_kwargs["platform"] = args.platform
        if args.prefer_4k:
            pub_kwargs["prefer_4k"] = True
        if args.thumb_offset is not None:
            pub_kwargs["thumb_offset"] = args.thumb_offset
        if args.preview_thumbs:
            pub_kwargs["preview_thumbs"] = True
        if args.no_preview_thumbs:
            pub_kwargs["no_preview_thumbs"] = True
        publish_rendered_editions(project, rendered_targets, **pub_kwargs)


def _ensure_repo_on_sys_path():
    repo_str = str(REPO_ROOT)
    if repo_str not in sys.path:
        sys.path.insert(0, repo_str)


def _load_theme_project(theme_id: str) -> ThemeProject:
    """動態載入 projects/<theme_id>.py 並回傳其 PROJECT 物件。"""
    clean_id = theme_id.strip()
    if clean_id.startswith("projects/"):
        clean_id = clean_id[len("projects/"):]
    if clean_id.endswith(".py"):
        clean_id = clean_id[:-3]

    projects_dir = REPO_ROOT / "projects"
    candidate = (projects_dir / f"{clean_id}.py").resolve()
    if candidate.parent != projects_dir.resolve() or not candidate.is_file():
        avail = sorted(p.stem for p in projects_dir.glob("*.py") if p.stem != "theme_template")
        raise SystemExit(
            f"[錯誤] 找不到主題設定檔：projects/{clean_id}.py\n"
            f"可用主題 ID：{', '.join(avail)}"
        )

    _ensure_repo_on_sys_path()
    spec = importlib.util.spec_from_file_location(f"reelcraft_project_{clean_id}", candidate)
    if spec is None or spec.loader is None:
        raise SystemExit(f"[錯誤] 無法載入主題模組：{candidate}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    project = getattr(mod, "PROJECT", None)
    if not isinstance(project, ThemeProject):
        raise SystemExit(f"[錯誤] {candidate} 未定義有效的 ThemeProject 實例 `PROJECT`。")
    return project


def main(argv: Optional[List[str]] = None):
    parser = argparse.ArgumentParser(
        prog="reelcraft",
        description="ReelCraft 統一命令列工具（挑片掃描 / 配樂體檢 / 預檢 / 算圖 / 審片 / GPX 地圖 / 2.5D 視差 / YouTube 發布）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("scan", add_help=False, help="階段一多路高召回挑片與 --theme 策展（reelcraft.scanner）")
    sub.add_parser("music", add_help=False, help="配樂曲庫聲學體檢與氛圍查詢（reelcraft.music）")
    sub.add_parser("preflight", add_help=False, help="算圖前品質預檢（動態載入 projects/<theme_id>.py）")
    sub.add_parser("render", add_help=False, help="執行主題算圖、縮圖或鼓點分析（動態載入 projects/<theme_id>.py）")
    sub.add_parser("review", add_help=False, help="Gemini 多模態成片審片與防幻覺核實（reelcraft.critic）")
    sub.add_parser("gpx", add_help=False, help="Garmin GPX 4K 軌跡地圖片尾生成器（reelcraft.gpx）")
    sub.add_parser("parallax", add_help=False, help="4K 2.5D 視差微網站建構、錄影、去背與 WCAG 對比預檢")
    sub.add_parser("publish", add_help=False, help="多平台發布工具：YouTube Data API v3 / Instagram Reels（--platform yt|ig|all）")

    args, rest = parser.parse_known_args(argv)

    if args.command == "scan":
        from reelcraft import scanner
        scanner.main(rest)
    elif args.command == "music":
        from reelcraft import music
        music.main(rest)
    elif args.command == "preflight":
        if not rest or rest[0] in ("-h", "--help"):
            print(
                "usage: reelcraft preflight <theme_id> [--edition {short,A,B,C,all}] "
                "[--source-dir DIR] [--music-dir DIR]\n\n"
                "載入 projects/<theme_id>.py 並執行算圖前品質預檢；執行 "
                "`reelcraft preflight <theme_id> --help` 可檢視完整選項。"
            )
            return
        project = _load_theme_project(rest[0])
        tail = rest[1:]
        if any(a in ("-h", "--help") for a in tail):
            run_theme_cli(project, tail)
        else:
            clean_rest = [a for a in tail if a != "--preflight"]
            run_theme_cli(project, ["--preflight", *clean_rest])
    elif args.command == "render":
        if not rest or rest[0] in ("-h", "--help"):
            print(
                "usage: reelcraft render <theme_id> [--edition ...] [--preview] [--review] "
                "[--thumbnails] [--only-thumbnails] [--sync-doc] [--detect-beats] [--clean-cache] [--publish]\n\n"
                "載入 projects/<theme_id>.py 並執行算圖；執行 "
                "`reelcraft render <theme_id> --help` 可檢視該主題之完整版本與算圖選項。"
            )
            return
        project = _load_theme_project(rest[0])
        run_theme_cli(project, rest[1:])
    elif args.command == "review":
        from reelcraft import critic
        critic.main(rest)
    elif args.command == "gpx":
        from reelcraft import gpx
        gpx.main(rest)
    elif args.command == "parallax":
        from reelcraft import parallax
        parallax.main(rest)
    elif args.command == "publish":
        from reelcraft import youtube
        youtube.main(rest)

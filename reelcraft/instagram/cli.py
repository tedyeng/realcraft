"""CLI helpers and standalone entrypoint for Instagram Reels publishing."""

import argparse
import getpass
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from reelcraft.curator import DEFAULT_VLM_MODEL
from reelcraft.instagram.auth import (
    DEFAULT_GRAPH_BASE_URLS,
    VALID_AUTH_MODES,
    get_valid_ig_session,
    infer_auth_mode_from_token,
    resolve_ig_token_path,
    save_ig_token,
    verify_ig_account,
)
from reelcraft.instagram.draft import (
    build_ig_publish_draft,
    clean_caption_for_ig,
    default_ig_draft_path,
    resolve_ig_caption_from_project,
)
from reelcraft.instagram.history import (
    find_duplicate_ig_upload,
    record_ig_upload_step,
    resolve_ig_history_path,
)
from reelcraft.instagram.metadata import (
    DEFAULT_OPTIMIZED_CACHE_DIR,
    generate_cover_strip,
    needs_ig_upload_optimization,
    optimized_upload_cache_path,
    resolve_ig_video_path,
    select_ig_transcode_profile,
    transcode_for_ig_upload,
    validate_ig_upload_request,
)
from reelcraft.instagram.uploader import (
    DEFAULT_SESSION_CACHE_DIR,
    fetch_media_permalink,
    get_container_status,
    upload_and_publish_reel,
)
from reelcraft.models import ThemeProject
from reelcraft.publish_common import (
    compute_file_fingerprint,
    confirm_action,
    redact_secret,
)

MANDATORY_IG_PUBLIC_WARNING = (
    "⚠️  Instagram 無 private 草稿或排程狀態；確認後將立即公開且無法透過 API 事後編輯！"
)


def _validate_ig_disallowed_yt_flags(args: argparse.Namespace) -> None:
    privacy = getattr(args, "privacy", None)
    if privacy is not None and str(privacy).strip().lower() != "public":
        raise ValueError(
            f"Instagram 不支援 `--privacy {privacy}`；Instagram Reels 發布後將立即公開（無 private/unlisted 草稿）。"
        )
    if getattr(args, "publish_at", None):
        raise ValueError("Instagram Graph API 不支援原生排程發布（`--publish-at`）。")
    if getattr(args, "schedule_interval", None) is not None:
        raise ValueError("Instagram Graph API 不支援錯開排程（`--schedule-interval`）。")


def _load_ig_draft_json(draft_path: Path) -> dict:
    path = Path(draft_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"找不到 Instagram 草稿檔：{path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Instagram 草稿檔必須為 JSON 物件：{path}")
    return data


def _resolve_caption_for_upload(
    *,
    project: Optional[ThemeProject],
    ed_key: Optional[str],
    draft: dict,
    description: Optional[str],
    title: Optional[str],
) -> str:
    if description is not None:
        return str(description)
    if draft.get("caption") is not None:
        return str(draft["caption"])
    if draft.get("description") is not None:
        cleaned, _ = clean_caption_for_ig(str(draft["description"]))
        return cleaned
    if project is not None and ed_key is not None:
        caption, _, source = resolve_ig_caption_from_project(project, ed_key)
        if source != "project_title_fallback":
            return caption
        if title is not None:
            return str(title)
        return caption
    if title is not None:
        return str(title)
    if project is not None:
        return f"{project.title_main}\n{project.title_sub}".strip()
    return ""


def _print_ig_upload_summary(meta: dict, report: dict) -> None:
    video_path = Path(meta["video_path"])
    size_mb = (video_path.stat().st_size / (1024.0 * 1024.0)) if video_path.is_file() else 0.0
    probe = report.get("probe") or {}
    thumb_ms = report.get("thumb_offset_ms")
    thumb_label = f"{thumb_ms / 1000.0:.1f}s ({thumb_ms}ms)" if thumb_ms is not None else "（未決定）"
    codec_info = f"{probe.get('video_codec') or '?'} / {probe.get('audio_codec') or '?'}"
    bitrate_bps = probe.get("bit_rate")
    br_label = f"{bitrate_bps / 1_000_000:.1f} Mbps" if isinstance(bitrate_bps, int) else "?"
    faststart_val = probe.get("has_faststart")
    fs_label = "faststart" if faststart_val is True else ("非 faststart" if faststart_val is False else "?")

    print("\n" + "=" * 72)
    print("  📸 Instagram Reels 上傳預檢摘要")
    print("=" * 72)
    print(f"  {MANDATORY_IG_PUBLIC_WARNING}")
    print(
        f"  檔案：{video_path} ({size_mb:.1f} MB | {probe.get('width', '?')}x{probe.get('height', '?')} "
        f"| {probe.get('duration', 0):.1f}s | {codec_info} | {br_label} | {fs_label})"
    )
    print(f"  封面時間（thumb_offset）：{thumb_label}")
    print("  文案（caption）：")
    for line in str(meta.get("caption") or "").splitlines() or ["（空白）"]:
        print(f"    {line}")
    print("=" * 72)


def _print_ig_duplicate_and_abort(dup: dict) -> None:
    print(
        f"[已攔截重複發布] 先前已發布 media_id={dup.get('media_id')}"
        + (f" ({dup.get('permalink')})" if dup.get("permalink") else ""),
        file=sys.stderr,
    )
    print("如確定要強制重新發布至 Instagram，請明確加上 `--force`。", file=sys.stderr)


def cmd_ig_auth(args: argparse.Namespace) -> None:
    token_path = resolve_ig_token_path(getattr(args, "token_path", None))
    verify_only = bool(getattr(args, "verify_only", False))
    do_refresh = bool(getattr(args, "refresh", False))

    if verify_only or do_refresh:
        session = get_valid_ig_session(token_path, force_refresh=do_refresh)
        info = verify_ig_account(
            session["access_token"],
            auth_mode=session["auth_mode"],
            graph_base_url=session["graph_base_url"],
            user_id=session.get("user_id"),
        )
        print(f"[驗證成功] Instagram 帳號：@{info.get('username') or '?'} (ID: {info.get('user_id')})")
        print(f"  模式：{session['auth_mode']} | Host：{session['graph_base_url']} | 到期：{session.get('expires_at') or '永不過期 (SUAT)'}")
        return

    raw_token = str(getattr(args, "token", None) or "").strip()
    if not raw_token:
        raw_token = getpass.getpass("請貼上 Instagram / Meta Access Token（輸入不會顯示）: ").strip()
    if not raw_token:
        raise ValueError("Access Token 不可為空。")

    auth_mode = str(getattr(args, "auth_mode", None) or "").strip().lower() or infer_auth_mode_from_token(raw_token)
    if auth_mode not in VALID_AUTH_MODES:
        raise ValueError(f"不支援的 `--auth-mode`：{auth_mode!r}（可用：{', '.join(VALID_AUTH_MODES)}）。")

    graph_base_url = str(getattr(args, "graph_base_url", None) or DEFAULT_GRAPH_BASE_URLS[auth_mode]).strip().rstrip("/")
    user_id = str(getattr(args, "user_id", None) or "").strip() or None

    info = verify_ig_account(
        raw_token,
        auth_mode=auth_mode,
        graph_base_url=graph_base_url,
        user_id=user_id,
    )
    now_dt = datetime.now(timezone.utc)
    expires_at: Optional[str] = None
    if auth_mode == "instagram_login":
        raw_days = getattr(args, "expires_in_days", None)
        days = 60.0 if raw_days is None else float(raw_days)
        if days <= 0:
            raise ValueError(f"`--expires-in-days` 必須大於 0（收到：{raw_days!r}）。")
        expires_at = (now_dt + timedelta(days=days)).isoformat()
    payload = {
        "access_token": raw_token,
        "token_type": "suat" if auth_mode == "facebook_login" and raw_token.startswith("EAA") else "bearer",
        "auth_mode": auth_mode,
        "graph_base_url": graph_base_url,
        "user_id": str(info["user_id"]),
        "username": str(info.get("username") or "") or None,
        "obtained_at": now_dt.isoformat(),
        "expires_at": expires_at,
    }
    saved = save_ig_token(token_path, payload)
    print(f"[授權成功] Token 已安全儲存至：{token_path}（權限 0600，prefix={raw_token[:4]}...）")
    print(f"[帳號確認] @{saved.get('username') or '?'} (ID: {saved.get('user_id')})")
    print(f"  模式：{saved['auth_mode']} | Host：{saved['graph_base_url']}")


def cmd_ig_draft(args: argparse.Namespace) -> None:
    from reelcraft.cli import _load_theme_project

    project = _load_theme_project(args.theme_id)
    ed_key = args.edition or ("short" if "short" in project.editions else next(iter(project.editions.keys())))
    if ed_key not in project.editions:
        avail = ", ".join(project.editions.keys())
        raise SystemExit(f"[錯誤] 主題 {project.theme_id} 不存在版本 {ed_key!r}（可用：{avail}）")

    draft = build_ig_publish_draft(
        project,
        ed_key,
        use_ai=bool(getattr(args, "ai", False)),
        model=getattr(args, "vlm_model", DEFAULT_VLM_MODEL),
        prefer_4k=bool(getattr(args, "prefer_4k", False)),
    )
    out_path = Path(args.out).expanduser() if getattr(args, "out", None) else default_ig_draft_path(project.theme_id, ed_key)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"[完成] Instagram 發布草稿已寫入：{out_path}")
    print(f"  來源：{draft['source']}")
    print(f"  影片：{draft['video_path']}")
    print(f"  Hashtags：{len(draft['hashtags'])} 個 | 文案長度：{len(draft['caption'])} 字元")


def publish_rendered_editions_ig(
    project: Optional[ThemeProject],
    rendered_targets: List[Tuple[Optional[str], Path]],
    *,
    draft_path: Optional[Path] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    thumb_offset: Optional[str] = None,
    preview_thumbs: bool = False,
    no_preview_thumbs: bool = False,
    prefer_4k: bool = False,
    allow_preview: bool = False,
    dry_run: bool = False,
    assume_yes: bool = False,
    force: bool = False,
    wait_processing_timeout: float = 300.0,
    poll_interval: float = 5.0,
    token_path: Optional[Path] = None,
    history_path: Optional[Path] = None,
    fallback_warnings: Optional[Dict[str, str]] = None,
    auto_optimize: bool = True,
    optimized_cache_dir: Optional[Path] = None,
    session_dir: Optional[Path] = None,
) -> List[dict]:
    """Validate, optionally generate cover strips, confirm, and publish one or more Reels to Instagram."""
    if not rendered_targets:
        return []

    is_single = len(rendered_targets) == 1
    draft = _load_ig_draft_json(draft_path) if (is_single and draft_path is not None) else {}
    warn_map = fallback_warnings or {}

    prepared: List[Tuple[dict, dict]] = []
    all_errors: List[str] = []
    for ed_key, video_path in rendered_targets:
        caption = _resolve_caption_for_upload(
            project=project,
            ed_key=ed_key,
            draft=draft,
            description=description if is_single else None,
            title=title if is_single else None,
        )
        raw_offset = thumb_offset
        if raw_offset is None and is_single:
            raw_offset = draft.get("thumb_offset_ms") if draft.get("thumb_offset_ms") is not None else draft.get("thumb_offset")
        share_to_feed = bool(draft.get("share_to_feed", True)) if is_single else True
        meta = {
            "theme_id": project.theme_id if project is not None else draft.get("theme_id"),
            "edition": ed_key if ed_key is not None else draft.get("edition"),
            "video_path": Path(video_path).expanduser(),
            "caption": caption,
            "thumb_offset": raw_offset,
            "share_to_feed": share_to_feed,
            "video_resolution_warning": warn_map.get(ed_key or ""),
        }
        report = validate_ig_upload_request(meta, allow_preview=allow_preview)
        label = ed_key or Path(video_path).name
        for warn in report["warnings"]:
            print(f"⚠️  [IG:{label}] {warn}", flush=True)
        for err in report["errors"]:
            all_errors.append(f"[IG:{label}] {err}")
        prepared.append((meta, report))

    if all_errors:
        for err in all_errors:
            print(f"[預檢錯誤] {err}", file=sys.stderr)
        raise SystemExit(1)

    should_gen_strip = (dry_run and not no_preview_thumbs) or preview_thumbs
    for meta, report in prepared:
        _print_ig_upload_summary(meta, report)
        if auto_optimize and report.get("probe") is not None:
            should_opt, reasons = needs_ig_upload_optimization(report["probe"])
            if should_opt:
                prof = select_ig_transcode_profile(float(report["probe"].get("duration") or 0.0))
                target_mb = int(prof["target_bytes"]) // (1024 * 1024)
                print(
                    f"  ⚡ 將於正式上傳前自動輕量轉檔（{prof['label']} / 目標 <= {target_mb} MB H.264 High@L{prof['level']} +faststart；原因：{', '.join(reasons)}）",
                    flush=True,
                )
        if should_gen_strip and report.get("probe") is not None:
            dur = float(report["probe"]["duration"])
            strip_path = generate_cover_strip(meta["video_path"], dur)
            print(f"  🖼️  候選封面條已產出：{strip_path}（挑選後請以 `--thumb-offset <秒數>s` 指定）", flush=True)

    if dry_run:
        print(f"\n[DRY RUN] Instagram 未進行 API 授權或實際上傳（共 {len(prepared)} 支）。Payload 如下：")
        for meta, report in prepared:
            payload = {
                "media_type": "REELS",
                "upload_type": "resumable",
                "caption": meta["caption"],
                "thumb_offset": report["thumb_offset_ms"],
                "share_to_feed": meta["share_to_feed"],
            }
            if not is_single:
                print(f"\n--- edition: {meta.get('edition')} ---")
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        return []

    eff_history_path = resolve_ig_history_path(history_path)
    fingerprints = [compute_file_fingerprint(meta["video_path"]) for meta, _ in prepared]
    if not force:
        duplicates = []
        for (meta, _), fp in zip(prepared, fingerprints):
            dup = find_duplicate_ig_upload(
                eff_history_path,
                theme_id=meta.get("theme_id"),
                edition=meta.get("edition"),
                file_fingerprint=fp,
            )
            if dup is not None:
                duplicates.append((meta.get("edition"), dup))
        if duplicates:
            for ed_k, dup in duplicates:
                print(f"[版本：{ed_k}]", file=sys.stderr)
                _print_ig_duplicate_and_abort(dup)
            raise SystemExit(1)

    eff_token_path = resolve_ig_token_path(token_path)
    session = get_valid_ig_session(eff_token_path)
    print(
        f"  目標 Instagram 帳號：@{session.get('username') or '?'} (ID: {session.get('user_id')})",
        flush=True,
    )
    prompt = (
        "確認立即公開發布至 Instagram？"
        if is_single
        else f"確認立即公開發布共 {len(prepared)} 支 Reels 至 Instagram？"
    )
    if not confirm_action(prompt, assume_yes=assume_yes):
        print("已取消 Instagram 發布。")
        return []

    eff_opt_dir = Path(optimized_cache_dir).expanduser() if optimized_cache_dir is not None else DEFAULT_OPTIMIZED_CACHE_DIR
    eff_session_dir = Path(session_dir).expanduser() if session_dir is not None else DEFAULT_SESSION_CACHE_DIR

    results: List[dict] = []
    for (meta, report), fp in zip(prepared, fingerprints):
        thumb_ms = int(report["thumb_offset_ms"])
        caption = str(meta["caption"])

        def _on_published(media_id: str, container_id: str, _meta=meta, _fp=fp, _thumb_ms=thumb_ms, _cap=caption) -> None:
            record_ig_upload_step(
                eff_history_path,
                theme_id=_meta.get("theme_id"),
                edition=_meta.get("edition"),
                file_fingerprint=_fp,
                video_path=_meta["video_path"],
                media_id=media_id,
                container_id=container_id,
                caption=_cap,
                thumb_offset_ms=_thumb_ms,
                username=session.get("username"),
            )

        probe = report.get("probe") or {}
        should_opt, reasons = needs_ig_upload_optimization(probe) if (auto_optimize and probe) else (False, [])
        if should_opt:
            prof = select_ig_transcode_profile(float(probe.get("duration") or 0.0))
            opt_path = optimized_upload_cache_path(
                meta["video_path"],
                fp,
                str(prof["label"]),
                cache_dir=eff_opt_dir,
            )
            if opt_path.is_file() and opt_path.stat().st_size > 0:
                opt_mb = opt_path.stat().st_size / (1024.0 * 1024.0)
                print(
                    f"  ♻️  重用既有的自動優化快取檔：{opt_path.name} ({opt_mb:.1f} MB)，支援斷點續傳",
                    flush=True,
                )
            else:
                print(
                    f"  ⚡ 自動輕量優化中（{', '.join(reasons)}）→ 壓製快取 {prof['label']} H.264 High@L{prof['level']} +faststart...",
                    flush=True,
                )
                transcode_for_ig_upload(meta["video_path"], probe, opt_path)
                opt_mb = opt_path.stat().st_size / (1024.0 * 1024.0)
                print(f"  ✅ 快取上傳檔就緒：{opt_mb:.1f} MB（不更動原始檔案）", flush=True)
            res = upload_and_publish_reel(
                opt_path,
                caption=caption,
                thumb_offset_ms=thumb_ms,
                session=session,
                share_to_feed=bool(meta["share_to_feed"]),
                session_dir=eff_session_dir,
                wait_processing_timeout=wait_processing_timeout,
                poll_interval=poll_interval,
                on_published=_on_published,
            )
            opt_path.unlink(missing_ok=True)
        else:
            res = upload_and_publish_reel(
                meta["video_path"],
                caption=caption,
                thumb_offset_ms=thumb_ms,
                session=session,
                share_to_feed=bool(meta["share_to_feed"]),
                session_dir=eff_session_dir,
                wait_processing_timeout=wait_processing_timeout,
                poll_interval=poll_interval,
                on_published=_on_published,
            )
        # Update permalink/shortcode if fetched successfully after initial record write
        if res.get("permalink") or res.get("shortcode"):
            record_ig_upload_step(
                eff_history_path,
                theme_id=meta.get("theme_id"),
                edition=meta.get("edition"),
                file_fingerprint=fp,
                video_path=meta["video_path"],
                media_id=res["media_id"],
                container_id=res["container_id"],
                caption=caption,
                thumb_offset_ms=thumb_ms,
                permalink=res.get("permalink"),
                shortcode=res.get("shortcode"),
                username=session.get("username"),
            )
        print("\n[Instagram Reels 發布完成]", flush=True)
        print(f"  🎬 Media ID：{res['media_id']}", flush=True)
        if res.get("permalink"):
            print(f"  🔗 觀看連結：{res['permalink']}", flush=True)
        results.append(res)
    return results


def cmd_ig_upload(args: argparse.Namespace) -> None:
    from reelcraft.cli import _load_theme_project
    from reelcraft.youtube.cli import _parse_editions_arg

    _validate_ig_disallowed_yt_flags(args)

    prefer_4k = bool(getattr(args, "prefer_4k", False))
    project: Optional[ThemeProject] = None
    targets: List[Tuple[Optional[str], Path]] = []
    warn_map: Dict[str, str] = {}

    if getattr(args, "theme_id", None):
        project = _load_theme_project(args.theme_id)
        ed_keys = _parse_editions_arg(project, getattr(args, "edition", None))
        if len(ed_keys) > 1 and any(
            getattr(args, attr, None) is not None
            for attr in ("video", "draft", "title", "description_file")
        ):
            raise SystemExit(
                "[錯誤] 多版本批次上傳不支援單一 `--video`、`--draft`、`--title` 或 `--description-file`。"
            )
        for k in ed_keys:
            v_path, warn = resolve_ig_video_path(
                project,
                k,
                video_path=getattr(args, "video", None) if len(ed_keys) == 1 else None,
                prefer_4k=prefer_4k,
            )
            targets.append((k, v_path))
            if warn:
                warn_map[k] = warn
    elif getattr(args, "video", None) is not None:
        targets.append((getattr(args, "edition", None), Path(args.video).expanduser()))
    elif getattr(args, "draft", None) is not None:
        draft_data = _load_ig_draft_json(args.draft)
        if not draft_data.get("video_path"):
            raise SystemExit("[錯誤] 草稿檔未包含 `video_path`，請同時指定 `--video <path>`。")
        targets.append((draft_data.get("edition"), Path(str(draft_data["video_path"])).expanduser()))
    else:
        raise SystemExit("[錯誤] 請指定 `<theme_id>`，或至少提供 `--video <path>`。")

    description: Optional[str] = None
    if getattr(args, "description_file", None) is not None:
        description = Path(args.description_file).expanduser().read_text(encoding="utf-8")

    raw_poll = getattr(args, "poll_interval", None)
    eff_poll = 5.0 if raw_poll is None else float(raw_poll)

    publish_rendered_editions_ig(
        project,
        targets,
        draft_path=getattr(args, "draft", None),
        title=getattr(args, "title", None),
        description=description,
        thumb_offset=getattr(args, "thumb_offset", None),
        preview_thumbs=bool(getattr(args, "preview_thumbs", False)),
        no_preview_thumbs=bool(getattr(args, "no_preview_thumbs", False)),
        prefer_4k=prefer_4k,
        allow_preview=bool(getattr(args, "allow_preview", False)),
        dry_run=bool(getattr(args, "dry_run", False)),
        assume_yes=bool(getattr(args, "yes", False)),
        force=bool(getattr(args, "force", False)),
        wait_processing_timeout=float(getattr(args, "wait_processing_timeout", 300.0)),
        poll_interval=eff_poll,
        token_path=getattr(args, "token_path", None),
        history_path=getattr(args, "history_path", None),
        fallback_warnings=warn_map,
        auto_optimize=not bool(getattr(args, "no_auto_optimize", False)),
    )


def cmd_ig_status(args: argparse.Namespace) -> None:
    token_path = resolve_ig_token_path(getattr(args, "token_path", None))
    session = get_valid_ig_session(token_path)
    target_id = str(args.video_id).strip()
    try:
        info = get_container_status(target_id, session)
        if "status_code" in info:
            print(f"Instagram ID：{target_id}")
            print(f"轉檔狀態：{info.get('status_code', '?')}")
            if info.get("status"):
                print(f"狀態說明：{info['status']}")
            return
    except RuntimeError:
        pass

    media = fetch_media_permalink(target_id, session)
    print(f"Instagram Media ID：{media.get('id', target_id)}")
    print(f"類型：{media.get('media_type', '?')}")
    if media.get("permalink"):
        print(f"觀看連結：{media['permalink']}")
    if media.get("timestamp"):
        print(f"發布時間：{media['timestamp']}")


def add_ig_auth_arguments(parser: argparse.ArgumentParser, *, prefix: str = "") -> None:
    """Register shared Instagram auth flags on `publish auth` parsers."""
    parser.add_argument("--token", type=str, default=None, help=f"{prefix}Access Token（未提供時採隱藏互動輸入）")
    parser.add_argument("--user-id", type=str, default=None, help=f"{prefix}Instagram User ID（facebook_login 模式必填）")
    parser.add_argument("--auth-mode", choices=VALID_AUTH_MODES, default=None, help=f"{prefix}授權模式（依前綴自動推斷）")
    parser.add_argument("--graph-base-url", type=str, default=None, help=f"{prefix}覆寫 Graph API Host（須為 https://）")
    parser.add_argument("--expires-in-days", type=float, default=None, help=f"{prefix}instagram_login Token 效期天數（預設 60）")
    parser.add_argument("--verify-only", action="store_true", help=f"{prefix}僅驗證既有 token.json")
    parser.add_argument("--refresh", action="store_true", help=f"{prefix}手動觸發 instagram_login Token 續期")


def add_ig_resolution_arguments(
    parser: argparse.ArgumentParser,
    *,
    prefix: str = "",
    help_suffix: str = "",
) -> None:
    """Register mutually exclusive `--prefer-4k` / `--prefer-1080p` flags."""
    grp = parser.add_mutually_exclusive_group()
    grp.add_argument(
        "--prefer-4k",
        action="store_true",
        help=f"{prefix}{help_suffix}強制選用 _4K.mp4（預設選用實測相容的 _1080p.mp4）",
    )
    grp.add_argument(
        "--prefer-1080p",
        action="store_true",
        help=f"{prefix}{help_suffix}顯式選用 _1080p.mp4（預設行為）",
    )


def add_ig_upload_arguments(
    parser: argparse.ArgumentParser,
    *,
    prefix: str = "",
    help_suffix: str = "",
) -> None:
    """Register shared Instagram upload flags on CLI parsers."""
    parser.add_argument("--thumb-offset", type=str, default=None, help=f"{prefix}{help_suffix}封面時間（如 4.5s、4500ms 或 4500；預設 3000ms）")
    parser.add_argument("--preview-thumbs", action="store_true", help=f"{prefix}{help_suffix}非 dry-run 時亦產出候選封面條 JPG")
    parser.add_argument("--no-preview-thumbs", action="store_true", help=f"{prefix}{help_suffix}dry-run 時略過自動產出候選封面條 JPG")
    add_ig_resolution_arguments(parser, prefix=prefix, help_suffix=help_suffix)
    parser.add_argument("--no-auto-optimize", action="store_true", help=f"{prefix}{help_suffix}停用 >28MB / >12Mbps 自動壓製輕量快取檔")


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m reelcraft.instagram.cli",
        description="Instagram Reels 發布工具（auth / draft / upload / status）",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_auth = sub.add_parser("auth", help="匯入、驗證或續期 Instagram / Meta Token")
    add_ig_auth_arguments(p_auth)
    p_auth.add_argument("--token-path", type=Path, default=None, help="token.json 儲存路徑")

    p_draft = sub.add_parser("draft", help="產出 Instagram Reels 專屬文案草稿 JSON")
    p_draft.add_argument("theme_id", type=str, help="主題專案 ID")
    p_draft.add_argument("--edition", type=str, default=None, help="版本鍵名")
    p_draft.add_argument("--ai", action="store_true", help="使用專屬 IG Reels Gemini Prompt 生成文案")
    p_draft.add_argument("--vlm-model", type=str, default=DEFAULT_VLM_MODEL, help=f"Gemini 模型名稱（預設 {DEFAULT_VLM_MODEL}）")
    add_ig_resolution_arguments(p_draft)
    p_draft.add_argument("--out", type=Path, default=None, help="輸出 JSON 路徑")

    p_up = sub.add_parser("upload", help="預檢並以 4 步驟 resumable upload 發布 Instagram Reels")
    p_up.add_argument("theme_id", nargs="?", default=None, help="主題專案 ID")
    p_up.add_argument("--edition", type=str, default=None, help="版本鍵名（支援逗號分隔或 all）")
    p_up.add_argument("--video", type=Path, default=None, help="直接指定影片 MP4 路徑")
    p_up.add_argument("--draft", type=Path, default=None, help="IG 草稿 JSON 路徑")
    p_up.add_argument("--title", type=str, default=None, help="備用標題/短文案")
    p_up.add_argument("--description-file", type=Path, default=None, help="從文字檔讀取 caption")
    add_ig_upload_arguments(p_up)
    p_up.add_argument("--privacy", type=str, default=None, help="僅供阻擋誤傳 private/unlisted（IG 無草稿模式）")
    p_up.add_argument("--publish-at", type=str, default=None, help="僅供阻擋誤傳（IG 無排程模式）")
    p_up.add_argument("--schedule-interval", type=float, default=None, help="僅供阻擋誤傳（IG 無排程模式）")
    p_up.add_argument("--allow-preview", action="store_true", help="允許上傳 _PREVIEW 檔案")
    p_up.add_argument("--dry-run", action="store_true", help="僅預檢並預設產出候選封面條 JPG，不上傳")
    p_up.add_argument("--yes", "-y", action="store_true", help="跳過立即公開確認提示")
    p_up.add_argument("--force", action="store_true", help="忽略防重複紀錄強制發布")
    p_up.add_argument("--wait-processing-timeout", type=float, default=300.0, help="轉檔輪詢逾時秒數（預設 300）")
    p_up.add_argument("--poll-interval", type=float, default=None, help="轉檔輪詢間隔秒數（IG 預設 5）")
    p_up.add_argument("--token-path", type=Path, default=None, help="token.json 讀取路徑")
    p_up.add_argument("--history-path", type=Path, default=None, help="publish_history.json 路徑")

    p_st = sub.add_parser("status", help="查詢 Instagram 容器或已發布 Reels 狀態")
    p_st.add_argument("video_id", type=str, help="Container ID 或 Media ID")
    p_st.add_argument("--token-path", type=Path, default=None, help="token.json 讀取路徑")

    args = parser.parse_args(argv)
    try:
        if args.subcommand == "auth":
            cmd_ig_auth(args)
        elif args.subcommand == "draft":
            cmd_ig_draft(args)
        elif args.subcommand == "upload":
            cmd_ig_upload(args)
        elif args.subcommand == "status":
            cmd_ig_status(args)
    except (FileNotFoundError, LookupError, RuntimeError, TimeoutError, ValueError) as exc:
        safe_msg = redact_secret(str(exc), getattr(args, "token", None))
        print(f"[錯誤] {safe_msg}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

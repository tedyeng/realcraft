"""CLI entrypoint for `reelcraft publish {auth,draft,upload,status,update}`."""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from reelcraft.curator import DEFAULT_VLM_MODEL
from reelcraft.youtube.auth import (
    DEFAULT_YOUTUBE_SCOPES,
    fetch_authenticated_channel,
    get_valid_access_token,
    load_client_secrets,
    resolve_client_secret_path,
    resolve_token_path,
    run_oauth_loopback_flow,
    write_secure_json,
)
from reelcraft.youtube.draft import build_publish_draft, default_draft_path
from reelcraft.youtube.history import (
    add_video_to_playlist,
    create_playlist,
    find_duplicate_upload,
    find_playlist_by_name,
    list_my_playlists,
    record_upload_step,
    resolve_history_path,
)
from reelcraft.youtube.metadata import (
    VALID_PRIVACY_STATUSES,
    build_video_resource_body,
    load_draft_json,
    parse_tags_arg,
    resolve_upload_metadata,
    validate_upload_request,
)
from reelcraft.youtube.uploader import (
    compute_file_fingerprint,
    get_video_status,
    update_video_metadata,
    upload_thumbnail,
    upload_video_resumable,
    wait_for_video_processing,
)


def _make_token_getter(token_path: Path, client_secret_path: Path):
    def _get(force_refresh: bool = False) -> str:
        tok, _ = get_valid_access_token(token_path, client_secret_path, force_refresh=force_refresh)
        return tok

    return _get


def _confirm_action(prompt: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    try:
        ans = input(f"{prompt} [y/N]: ").strip().lower()
    except EOFError:
        return False
    return ans in ("y", "yes")


def _print_video_links(video_id: str) -> None:
    print(f"  🎬 Video ID：{video_id}", flush=True)
    print(f"  🔗 觀看連結：https://youtu.be/{video_id}", flush=True)
    print(f"  🛠️ Studio 編輯：https://studio.youtube.com/video/{video_id}/edit", flush=True)


def _cmd_auth(args: argparse.Namespace) -> None:
    secret_path = resolve_client_secret_path(args.client_secret)
    token_path = resolve_token_path(args.token_path)
    client_secrets = load_client_secrets(secret_path)
    token_data = run_oauth_loopback_flow(
        client_secrets,
        scopes=DEFAULT_YOUTUBE_SCOPES,
        timeout_sec=args.timeout,
    )
    write_secure_json(token_path, token_data)
    channel = fetch_authenticated_channel(token_data["access_token"])
    print(f"[授權成功] Token 已安全儲存至：{token_path}（權限 0600）")
    print(f"[頻道確認] {channel['title']} (ID: {channel['id']})")
    if channel.get("custom_url"):
        print(f"[頻道代碼] {channel['custom_url']}")


def _cmd_draft(args: argparse.Namespace) -> None:
    from reelcraft.cli import _load_theme_project

    project = _load_theme_project(args.theme_id)
    ed_key = args.edition or ("short" if "short" in project.editions else next(iter(project.editions.keys())))
    if ed_key not in project.editions:
        avail = ", ".join(project.editions.keys())
        raise SystemExit(f"[錯誤] 主題 {project.theme_id} 不存在版本 {ed_key!r}（可用：{avail}）")

    draft = build_publish_draft(
        project,
        ed_key,
        use_ai=args.ai,
        model=args.vlm_model,
    )
    out_path = Path(args.out).expanduser() if args.out else default_draft_path(project.theme_id, ed_key)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Preview validation warnings without failing if video is not rendered yet
    preview_meta = dict(draft)
    preview_meta["video_path"] = Path(draft["video_path"])
    preview_meta["thumbnail_path"] = Path(draft["thumbnail_path"]) if draft.get("thumbnail_path") else None
    report = validate_upload_request(preview_meta, allow_preview=True)
    print(f"[完成] 發布草稿已寫入：{out_path}")
    print(f"  標題：{draft['title']}")
    print(f"  標籤：{len(draft['tags'])} 個")
    print(f"  縮圖：{draft['thumbnail_path'] or '（未指定）'}")
    for warn in report["warnings"]:
        print(f"⚠️  {warn}")
    for err in report["errors"]:
        if "找不到要上傳的影片檔案" in err:
            print(f"ℹ️  {err}（算圖後即可上傳）")
        else:
            print(f"⚠️  {err}")
    print(f"[下一步] 編輯確認後執行：.venv/bin/reelcraft publish upload {project.theme_id} --edition {ed_key} --draft {out_path} --dry-run")


def _resolve_or_create_playlist(
    playlist_name: str,
    get_token,
    *,
    create_playlist_flag: bool,
    assume_yes: bool,
    privacy_status: str,
    cache: Optional[List[dict]] = None,
) -> Tuple[Optional[str], List[dict]]:
    playlists = cache if cache is not None else list_my_playlists(get_token)
    matched = find_playlist_by_name(playlists, playlist_name)
    if matched is not None:
        return str(matched.get("id") or ""), playlists

    should_create = create_playlist_flag or _confirm_action(
        f"找不到播放清單「{playlist_name}」，是否立即建立（privacy={privacy_status}）？",
        assume_yes=False,
    )
    if not should_create:
        print(f"⚠️  未建立播放清單「{playlist_name}」，已略過加入播放清單步驟。", flush=True)
        return None, playlists

    created = create_playlist(playlist_name, get_token, privacy_status=privacy_status)
    playlists.append(created)
    print(f"[播放清單已建立] {playlist_name} (ID: {created.get('id')})", flush=True)
    return str(created.get("id") or ""), playlists


def _print_duplicate_and_abort(dup: dict) -> None:
    print(f"[防重複攔截] 偵測到相同檔案已上傳過：Video ID {dup.get('video_id')}", file=sys.stderr)
    print(f"  觀看連結：{dup.get('url')}", file=sys.stderr)
    print(
        f"  步驟狀態：video_uploaded={dup.get('video_uploaded')}, "
        f"thumbnail_set={dup.get('thumbnail_set')}, playlist_added={dup.get('playlist_added')}",
        file=sys.stderr,
    )
    print(
        f"  建議改用：.venv/bin/reelcraft publish update {dup.get('video_id')}（或加 --force 強制重傳）",
        file=sys.stderr,
    )


def _upload_single_prepared(
    meta: dict,
    report: dict,
    *,
    get_token,
    history_path: Path,
    fingerprint: Optional[str],
    create_playlist_flag: bool,
    assume_yes: bool,
    wait_processing_timeout: float,
    poll_interval: float,
    playlists_cache: Optional[List[dict]] = None,
) -> Tuple[dict, Optional[List[dict]]]:
    resource_body = build_video_resource_body(meta)
    video_path: Path = meta["video_path"]
    is_shorts = bool(report["is_shorts"])
    eff_fp = fingerprint or compute_file_fingerprint(video_path)

    result = upload_video_resumable(video_path, resource_body, get_token)
    video_id = str(result.get("id") or "")
    if not video_id:
        raise RuntimeError(f"上傳完成但 API 未回傳 video id：{result}")

    # Persist video_id immediately and print URLs before polling/thumbnail/playlist steps
    record_upload_step(
        history_path,
        theme_id=meta.get("theme_id"),
        edition=meta.get("edition"),
        file_fingerprint=eff_fp,
        video_path=video_path,
        video_id=video_id,
        title=meta["title"],
        privacy_status=meta["privacy_status"],
        publish_at=meta.get("publish_at"),
        playlist=meta.get("playlist"),
        video_uploaded=True,
        thumbnail_set=False,
        playlist_added=False,
    )
    print("\n[影片上傳完成]")
    _print_video_links(video_id)

    thumb_path: Optional[Path] = meta.get("thumbnail_path")
    if thumb_path is not None:
        if is_shorts:
            print(
                f"[Shorts 縮圖] 等待 YouTube 轉檔完成（最多 {wait_processing_timeout:.0f}s，每 {poll_interval:.0f}s 查詢一次）...",
                flush=True,
            )
            wait_for_video_processing(
                video_id,
                get_token,
                poll_interval=poll_interval,
                timeout_sec=wait_processing_timeout,
            )
        upload_thumbnail(video_id, thumb_path, get_token)
        record_upload_step(
            history_path,
            theme_id=meta.get("theme_id"),
            edition=meta.get("edition"),
            file_fingerprint=eff_fp,
            video_path=video_path,
            video_id=video_id,
            title=meta["title"],
            privacy_status=meta["privacy_status"],
            publish_at=meta.get("publish_at"),
            playlist=meta.get("playlist"),
            video_uploaded=True,
            thumbnail_set=True,
        )
        print(f"[縮圖上傳完成] {thumb_path.name}", flush=True)

    playlist_name: Optional[str] = meta.get("playlist")
    if playlist_name:
        pl_id, playlists_cache = _resolve_or_create_playlist(
            playlist_name,
            get_token,
            create_playlist_flag=create_playlist_flag,
            assume_yes=assume_yes,
            privacy_status=meta["privacy_status"] if not meta.get("publish_at") else "private",
            cache=playlists_cache,
        )
        if pl_id:
            add_video_to_playlist(pl_id, video_id, get_token)
            record_upload_step(
                history_path,
                theme_id=meta.get("theme_id"),
                edition=meta.get("edition"),
                file_fingerprint=eff_fp,
                video_path=video_path,
                video_id=video_id,
                title=meta["title"],
                privacy_status=meta["privacy_status"],
                publish_at=meta.get("publish_at"),
                playlist=playlist_name,
                video_uploaded=True,
                playlist_added=True,
            )
            print(f"[已加入播放清單] {playlist_name} ({pl_id})", flush=True)

    return {"id": video_id, "meta": meta}, playlists_cache


def _print_upload_summary(meta: dict, report: dict) -> None:
    video_path: Path = meta["video_path"]
    size_mb = video_path.stat().st_size / (1024.0 * 1024.0)
    probe = report["probe"] or {}
    is_shorts = bool(report["is_shorts"])
    kind_label = "YouTube Shorts (9:16)" if is_shorts else "橫式影片 (16:9 / 一般)"

    print("\n" + "=" * 72)
    print("  📤 YouTube 上傳預檢摘要")
    print("=" * 72)
    print(f"  檔案：{video_path} ({size_mb:.1f} MB | {probe.get('width', '?')}x{probe.get('height', '?')} | {probe.get('duration', 0):.1f}s)")
    print(f"  類型：{kind_label}")
    print(f"  標題：{meta['title']}")
    print(f"  隱私：{meta['privacy_status']}" + (f"（排程：{meta['publish_at']}）" if meta.get("publish_at") else ""))
    print(f"  縮圖：{meta['thumbnail_path'] or '（未指定）'}")
    print(f"  播放清單：{meta.get('playlist') or '（未指定）'}")
    print(f"  標籤：{', '.join(meta['tags']) if meta['tags'] else '（無）'}")
    print("=" * 72)


def _cmd_upload(args: argparse.Namespace) -> None:
    from reelcraft.cli import _load_theme_project

    project = None
    ed_key: Optional[str] = args.edition
    if args.theme_id:
        project = _load_theme_project(args.theme_id)
        if ed_key is None:
            ed_key = "short" if "short" in project.editions else next(iter(project.editions.keys()))
        if ed_key not in project.editions:
            avail = ", ".join(project.editions.keys())
            raise SystemExit(f"[錯誤] 主題 {project.theme_id} 不存在版本 {ed_key!r}（可用：{avail}）")
    elif args.video is None and args.draft is None:
        raise SystemExit("[錯誤] 請指定 `<theme_id>`，或至少提供 `--video <path>`。")

    description: Optional[str] = None
    if args.description_file is not None:
        description = Path(args.description_file).expanduser().read_text(encoding="utf-8")

    meta = resolve_upload_metadata(
        project=project,
        ed_key=ed_key,
        video_path=args.video,
        draft_path=args.draft,
        title=args.title,
        description=description,
        tags=parse_tags_arg(args.tags),
        thumbnail_path=args.thumbnail,
        category_id=args.category_id,
        privacy_status=args.privacy,
        publish_at=args.publish_at,
        playlist=args.playlist,
    )

    report = validate_upload_request(meta, allow_preview=args.allow_preview)
    for warn in report["warnings"]:
        print(f"⚠️  {warn}", flush=True)
    if report["errors"]:
        for err in report["errors"]:
            print(f"[預檢錯誤] {err}", file=sys.stderr)
        raise SystemExit(1)

    _print_upload_summary(meta, report)

    if args.dry_run:
        resource_body = build_video_resource_body(meta)
        print("\n[DRY RUN] 未進行 OAuth 授權或實際上傳。API Payload 如下：")
        print(json.dumps(resource_body, ensure_ascii=False, indent=2))
        return

    history_path = resolve_history_path(args.history_path)
    fingerprint = compute_file_fingerprint(meta["video_path"])
    if not args.force:
        dup = find_duplicate_upload(
            history_path,
            theme_id=meta.get("theme_id"),
            edition=meta.get("edition"),
            file_fingerprint=fingerprint,
        )
        if dup is not None:
            _print_duplicate_and_abort(dup)
            raise SystemExit(1)

    secret_path = resolve_client_secret_path(args.client_secret)
    token_path = resolve_token_path(args.token_path)
    get_token = _make_token_getter(token_path, secret_path)
    channel = fetch_authenticated_channel(get_token(force_refresh=False))
    print(f"  目標頻道：{channel['title']} (ID: {channel['id']})", flush=True)

    if not _confirm_action("確認開始上傳至此頻道？", assume_yes=args.yes):
        print("已取消上傳。")
        return

    _upload_single_prepared(
        meta,
        report,
        get_token=get_token,
        history_path=history_path,
        fingerprint=fingerprint,
        create_playlist_flag=args.create_playlist,
        assume_yes=args.yes,
        wait_processing_timeout=args.wait_processing_timeout,
        poll_interval=args.poll_interval,
    )


def _cmd_status(args: argparse.Namespace) -> None:
    secret_path = resolve_client_secret_path(args.client_secret)
    token_path = resolve_token_path(args.token_path)
    get_token = _make_token_getter(token_path, secret_path)
    info = get_video_status(args.video_id, get_token)
    snippet = info.get("snippet") or {}
    status = info.get("status") or {}
    proc = info.get("processingDetails") or {}

    print(f"影片標題：{snippet.get('title', '')}")
    _print_video_links(args.video_id)
    print(f"隱私狀態：{status.get('privacyStatus', '?')}" + (f" | 排程：{status['publishAt']}" if status.get("publishAt") else ""))
    print(f"上傳狀態：{status.get('uploadStatus', '?')}")
    print(f"轉檔狀態：{proc.get('processingStatus', '?')}" + (f" ({proc['processingFailureReason']})" if proc.get("processingFailureReason") else ""))
    prog = proc.get("processingProgress") or {}
    if prog:
        print(f"轉檔進度：{json.dumps(prog, ensure_ascii=False)}")


def _cmd_update(args: argparse.Namespace) -> None:
    draft: Dict[str, object] = load_draft_json(args.from_draft) if args.from_draft is not None else {}

    title = args.title if args.title is not None else draft.get("title")
    description: Optional[str] = None
    if args.description_file is not None:
        description = Path(args.description_file).expanduser().read_text(encoding="utf-8")
    elif draft.get("description") is not None:
        description = str(draft["description"])

    tags = parse_tags_arg(args.tags) if args.tags is not None else (
        [str(t).strip() for t in draft["tags"] if str(t).strip()]
        if isinstance(draft.get("tags"), list)
        else None
    )
    thumbnail = Path(args.thumbnail).expanduser() if args.thumbnail is not None else (
        Path(str(draft["thumbnail_path"])).expanduser() if draft.get("thumbnail_path") else None
    )
    privacy = args.privacy if args.privacy is not None else draft.get("privacy_status")
    publish_at = args.publish_at if args.publish_at is not None else draft.get("publish_at")

    if privacy == "public" and not _confirm_action(f"確認將影片 {args.video_id} 設為公開 (public)？", assume_yes=args.yes):
        print("已取消更新。")
        return

    secret_path = resolve_client_secret_path(args.client_secret)
    token_path = resolve_token_path(args.token_path)
    get_token = _make_token_getter(token_path, secret_path)

    res = update_video_metadata(
        args.video_id,
        get_token,
        title=str(title) if title is not None else None,
        description=description,
        tags=tags,
        privacy_status=str(privacy) if privacy is not None else None,
        publish_at=str(publish_at) if publish_at is not None else None,
        thumbnail_path=thumbnail,
    )
    print(f"[更新完成] Video ID：{args.video_id}（metadata_updated={res['metadata_updated']}）")
    if "thumbnail" in res:
        print(f"[縮圖已更新] {thumbnail}")
    _print_video_links(args.video_id)


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        prog="reelcraft publish",
        description="YouTube Data API v3 發布工具（OAuth PKCE / 草稿生成 / 16 MB 分塊續傳 / 播放清單 / 狀態查詢 / 更新）",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_auth = sub.add_parser("auth", help="執行一次性 OAuth 2.0 PKCE 授權並驗證頻道")
    p_auth.add_argument("--client-secret", type=Path, default=None, help="Desktop App client_secret.json 路徑")
    p_auth.add_argument("--token-path", type=Path, default=None, help="token.json 儲存路徑")
    p_auth.add_argument("--timeout", type=float, default=180.0, help="等待瀏覽器授權回呼逾時秒數（預設 180）")

    p_draft = sub.add_parser("draft", help="解析主題文件／時間軸（或搭配 --ai）產出可編輯發布草稿 JSON")
    p_draft.add_argument("theme_id", type=str, help="主題專案 ID（projects/<theme_id>.py）")
    p_draft.add_argument("--edition", type=str, default=None, help="主題版本鍵名（例如 short, A, B, C）")
    p_draft.add_argument("--ai", action="store_true", help="使用 Gemini 生成標題、說明與標籤草稿")
    p_draft.add_argument("--vlm-model", type=str, default=DEFAULT_VLM_MODEL, help=f"Gemini 模型名稱（預設 {DEFAULT_VLM_MODEL}）")
    p_draft.add_argument("--out", type=Path, default=None, help="草稿 JSON 輸出路徑（預設 tmp/publish_<theme_id>_<ed>.json）")

    p_up = sub.add_parser("upload", help="執行預檢並以 16 MB 串流續傳上傳影片與縮圖")
    p_up.add_argument("theme_id", nargs="?", default=None, help="主題專案 ID（projects/<theme_id>.py；搭配 --video 時可省略）")
    p_up.add_argument("--edition", type=str, default=None, help="主題版本鍵名（例如 short, A, B, C）")
    p_up.add_argument("--video", type=Path, default=None, help="指定要上傳的 MP4 檔案路徑")
    p_up.add_argument("--draft", type=Path, default=None, help="發布草稿 JSON 檔案路徑")
    p_up.add_argument("--title", type=str, default=None, help="覆寫影片標題")
    p_up.add_argument("--description-file", type=Path, default=None, help="從文字檔讀取影片說明欄內容")
    p_up.add_argument("--tags", type=str, default=None, help="以逗號分隔的標籤清單")
    p_up.add_argument("--thumbnail", type=Path, default=None, help="指定自訂縮圖 JPEG/PNG 路徑")
    p_up.add_argument("--category-id", type=str, default=None, help="YouTube 分類 ID（預設 19 Travel & Events）")
    p_up.add_argument("--privacy", choices=VALID_PRIVACY_STATUSES, default=None, help="隱私狀態（預設 private）")
    p_up.add_argument("--publish-at", type=str, default=None, help="排程發布時間（RFC 3339 未來時間，隱私須為 private）")
    p_up.add_argument("--playlist", type=str, default=None, help="上傳後加入指定名稱或 ID 之播放清單")
    p_up.add_argument("--create-playlist", action="store_true", help="找不到指定播放清單時自動建立")
    p_up.add_argument("--allow-preview", action="store_true", help="允許上傳 _PREVIEW 或 720p 檔案")
    p_up.add_argument("--dry-run", action="store_true", help="僅執行預檢並印出 API Payload，不呼叫 OAuth 或上傳")
    p_up.add_argument("--yes", "-y", action="store_true", help="跳過上傳前互動確認")
    p_up.add_argument("--force", action="store_true", help="忽略防重複上傳紀錄強制重新上傳")
    p_up.add_argument("--wait-processing-timeout", type=float, default=300.0, help="Shorts 縮圖等待轉檔上限秒數（預設 300）")
    p_up.add_argument("--poll-interval", type=float, default=8.0, help="Shorts 轉檔輪詢間隔秒數（預設 8）")
    p_up.add_argument("--client-secret", type=Path, default=None, help="Desktop App client_secret.json 路徑")
    p_up.add_argument("--token-path", type=Path, default=None, help="token.json 讀取路徑")
    p_up.add_argument("--history-path", type=Path, default=None, help="publish_history.json 路徑")

    p_st = sub.add_parser("status", help="查詢已上傳影片之轉檔與發布狀態")
    p_st.add_argument("video_id", type=str, help="YouTube 影片 ID")
    p_st.add_argument("--client-secret", type=Path, default=None, help="Desktop App client_secret.json 路徑")
    p_st.add_argument("--token-path", type=Path, default=None, help="token.json 讀取路徑")

    p_upd = sub.add_parser("update", help="不重傳影片，以 Read-Modify-Write 更新中繼資料或縮圖")
    p_upd.add_argument("video_id", type=str, help="YouTube 影片 ID")
    p_upd.add_argument("--from-draft", type=Path, default=None, help="從發布草稿 JSON 讀取欲更新欄位")
    p_upd.add_argument("--title", type=str, default=None, help="更新標題")
    p_upd.add_argument("--description-file", type=Path, default=None, help="從文字檔更新說明欄")
    p_upd.add_argument("--tags", type=str, default=None, help="以逗號分隔的新標籤清單")
    p_upd.add_argument("--thumbnail", type=Path, default=None, help="更新自訂縮圖 JPEG/PNG 路徑")
    p_upd.add_argument("--privacy", choices=VALID_PRIVACY_STATUSES, default=None, help="更新隱私狀態")
    p_upd.add_argument("--publish-at", type=str, default=None, help="設定或更新排程發布時間（RFC 3339 未來時間，隱私會設為 private）")
    p_upd.add_argument("--yes", "-y", action="store_true", help="跳過公開確認提示")
    p_upd.add_argument("--client-secret", type=Path, default=None, help="Desktop App client_secret.json 路徑")
    p_upd.add_argument("--token-path", type=Path, default=None, help="token.json 讀取路徑")

    args = parser.parse_args(argv)
    try:
        if args.subcommand == "auth":
            _cmd_auth(args)
        elif args.subcommand == "draft":
            _cmd_draft(args)
        elif args.subcommand == "upload":
            _cmd_upload(args)
        elif args.subcommand == "status":
            _cmd_status(args)
        elif args.subcommand == "update":
            _cmd_update(args)
    except (FileNotFoundError, LookupError, RuntimeError, TimeoutError, ValueError) as exc:
        print(f"[錯誤] {exc}", file=sys.stderr)
        sys.exit(1)

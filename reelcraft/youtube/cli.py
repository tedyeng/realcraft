"""CLI entrypoint for `reelcraft publish {auth,draft,upload,status,update}` and batch render integration."""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from reelcraft.curator import DEFAULT_VLM_MODEL
from reelcraft.models import ThemeProject
from reelcraft.publish_common import confirm_action as _confirm_action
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
    append_cross_links_to_description,
    build_video_resource_body,
    compute_staggered_publish_times,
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


def _parse_editions_arg(project, raw_edition: Optional[str]) -> List[str]:
    if raw_edition is None:
        return ["short"] if "short" in project.editions else [next(iter(project.editions.keys()))]
    text = raw_edition.strip()
    if text.lower() == "all":
        return list(project.editions.keys())

    keys: List[str] = []
    seen = set()
    for part in text.split(","):
        k = part.strip()
        if not k:
            continue
        if k not in project.editions:
            avail = ", ".join(project.editions.keys())
            raise SystemExit(f"[錯誤] 主題 {project.theme_id} 不存在版本 {k!r}（可用：{avail}）")
        if k not in seen:
            keys.append(k)
            seen.add(k)
    if not keys:
        avail = ", ".join(project.editions.keys())
        raise SystemExit(f"[錯誤] `--edition` 未指定任何有效版本（可用：{avail}）")
    return keys


def _resolve_batch_publish_times(
    count: int,
    publish_at: Optional[str],
    schedule_interval: Optional[float],
) -> List[Optional[str]]:
    if schedule_interval is not None and not publish_at:
        raise ValueError("--schedule-interval 必須搭配 --publish-at 起始時間使用。")
    if not publish_at:
        return [None] * count
    if count > 1 and schedule_interval is not None:
        return compute_staggered_publish_times(publish_at, count, schedule_interval)
    return [publish_at] * count


def publish_rendered_editions(
    project,
    rendered_targets: List[Tuple[str, Path]],
    *,
    draft_path: Optional[Path] = None,
    privacy_status: Optional[str] = None,
    publish_at: Optional[str] = None,
    schedule_interval: Optional[float] = None,
    playlist: Optional[str] = None,
    create_playlist_flag: bool = False,
    cross_link: bool = False,
    allow_preview: bool = False,
    dry_run: bool = False,
    assume_yes: bool = False,
    force: bool = False,
    wait_processing_timeout: float = 300.0,
    poll_interval: Optional[float] = None,
    client_secret: Optional[Path] = None,
    token_path: Optional[Path] = None,
    history_path: Optional[Path] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    tags: Optional[List[str]] = None,
    thumbnail_path: Optional[Path] = None,
    category_id: Optional[str] = None,
    platform: str = "yt",
    prefer_4k: bool = False,
    thumb_offset: Optional[str] = None,
    preview_thumbs: bool = False,
    no_preview_thumbs: bool = False,
    auto_optimize: bool = True,
) -> List[dict]:
    """Validate, schedule, upload, and optionally cross-link one or more rendered editions."""
    if not rendered_targets:
        return []

    eff_platform = str(platform or "yt").strip().lower()
    if eff_platform not in ("yt", "ig", "all"):
        raise ValueError(f"不支援的平台：{platform!r}（可用：yt、ig、all）。")

    if eff_platform == "ig":
        if privacy_status is not None and str(privacy_status).strip().lower() != "public":
            raise ValueError(
                f"Instagram 不支援 `--privacy {privacy_status}`；Instagram Reels 發布後將立即公開（無 private/unlisted 草稿）。"
            )
        if publish_at:
            raise ValueError("Instagram Graph API 不支援原生排程發布（`--publish-at`）。")
        if schedule_interval is not None:
            raise ValueError("Instagram Graph API 不支援錯開排程（`--schedule-interval`）。")
        from reelcraft.instagram.cli import publish_rendered_editions_ig
        from reelcraft.instagram.metadata import resolve_ig_video_path

        ig_targets: List[Tuple[Optional[str], Path]] = []
        warn_map: Dict[str, str] = {}
        for ed_k, v_path in rendered_targets:
            if project is not None and ed_k in project.editions:
                ig_path, warn = resolve_ig_video_path(project, ed_k, prefer_4k=prefer_4k)
                ig_targets.append((ed_k, ig_path))
                if warn:
                    warn_map[ed_k] = warn
            else:
                ig_targets.append((ed_k, v_path))
        return publish_rendered_editions_ig(
            project,
            ig_targets,
            draft_path=draft_path,
            title=title,
            description=description,
            thumb_offset=thumb_offset,
            preview_thumbs=preview_thumbs,
            no_preview_thumbs=no_preview_thumbs,
            prefer_4k=prefer_4k,
            allow_preview=allow_preview,
            dry_run=dry_run,
            assume_yes=assume_yes,
            force=force,
            wait_processing_timeout=wait_processing_timeout,
            poll_interval=5.0 if poll_interval is None else float(poll_interval),
            token_path=token_path,
            history_path=history_path,
            fallback_warnings=warn_map,
            auto_optimize=auto_optimize,
        )

    if eff_platform == "all":
        return _publish_all_platforms(
            project,
            rendered_targets,
            privacy_status=privacy_status,
            publish_at=publish_at,
            schedule_interval=schedule_interval,
            playlist=playlist,
            create_playlist_flag=create_playlist_flag,
            cross_link=cross_link,
            allow_preview=allow_preview,
            dry_run=dry_run,
            assume_yes=assume_yes,
            force=force,
            wait_processing_timeout=wait_processing_timeout,
            poll_interval=poll_interval,
            client_secret=client_secret,
            title=title,
            description=description,
            tags=tags,
            thumbnail_path=thumbnail_path,
            category_id=category_id,
            prefer_4k=prefer_4k,
            thumb_offset=thumb_offset,
            preview_thumbs=preview_thumbs,
            no_preview_thumbs=no_preview_thumbs,
        )

    yt_poll_interval = 8.0 if poll_interval is None else float(poll_interval)

    publish_times = _resolve_batch_publish_times(len(rendered_targets), publish_at, schedule_interval)
    is_single = len(rendered_targets) == 1

    prepared: List[Tuple[dict, dict]] = []
    all_errors: List[str] = []
    for (ed_key, video_path), item_publish_at in zip(rendered_targets, publish_times):
        eff_privacy = privacy_status if privacy_status is not None else ("private" if item_publish_at else None)
        meta = resolve_upload_metadata(
            project=project,
            ed_key=ed_key,
            video_path=video_path,
            draft_path=draft_path if is_single else None,
            title=title if is_single else None,
            description=description if is_single else None,
            tags=tags,
            thumbnail_path=thumbnail_path if is_single else None,
            category_id=category_id,
            privacy_status=eff_privacy,
            publish_at=item_publish_at,
            playlist=playlist,
        )
        report = validate_upload_request(meta, allow_preview=allow_preview)
        for warn in report["warnings"]:
            print(f"⚠️  [{ed_key}] {warn}", flush=True)
        for err in report["errors"]:
            all_errors.append(f"[{ed_key}] {err}")
        prepared.append((meta, report))

    if all_errors:
        for err in all_errors:
            print(f"[預檢錯誤] {err}", file=sys.stderr)
        raise SystemExit(1)

    for meta, report in prepared:
        _print_upload_summary(meta, report)

    if dry_run:
        print(f"\n[DRY RUN] 未進行 OAuth 授權或實際上傳（共 {len(prepared)} 個版本）。API Payload 如下：")
        for meta, _ in prepared:
            resource_body = build_video_resource_body(meta)
            if not is_single:
                print(f"\n--- edition: {meta.get('edition')} ---")
            print(json.dumps(resource_body, ensure_ascii=False, indent=2))
        return []

    eff_history_path = resolve_history_path(history_path)
    fingerprints = [compute_file_fingerprint(meta["video_path"]) for meta, _ in prepared]
    if not force:
        duplicates = []
        for (meta, _), fp in zip(prepared, fingerprints):
            dup = find_duplicate_upload(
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
                _print_duplicate_and_abort(dup)
            raise SystemExit(1)

    secret_path = resolve_client_secret_path(client_secret)
    tok_path = resolve_token_path(token_path)
    get_token = _make_token_getter(tok_path, secret_path)
    channel = fetch_authenticated_channel(get_token(force_refresh=False))
    print(f"  目標頻道：{channel['title']} (ID: {channel['id']})", flush=True)

    confirm_prompt = (
        "確認開始上傳至此頻道？"
        if is_single
        else f"確認開始批次上傳共 {len(prepared)} 個版本至此頻道？"
    )
    if not _confirm_action(confirm_prompt, assume_yes=assume_yes):
        print("已取消上傳。")
        return []

    uploaded_batch: List[dict] = []
    playlists_cache: Optional[List[dict]] = None
    for (meta, report), fp in zip(prepared, fingerprints):
        uploaded_item, playlists_cache = _upload_single_prepared(
            meta,
            report,
            get_token=get_token,
            history_path=eff_history_path,
            fingerprint=fp,
            create_playlist_flag=create_playlist_flag,
            assume_yes=assume_yes,
            wait_processing_timeout=wait_processing_timeout,
            poll_interval=yt_poll_interval,
            playlists_cache=playlists_cache,
        )
        uploaded_batch.append(uploaded_item)

    if cross_link and len(uploaded_batch) >= 2:
        uploaded_items = [
            (
                str(item["meta"]["edition"]),
                project.editions[str(item["meta"]["edition"])].name
                if project is not None and str(item["meta"]["edition"]) in project.editions
                else str(item["meta"]["edition"]),
                str(item["id"]),
            )
            for item in uploaded_batch
        ]
        print("\n[說明欄互連] 開始以 Read-Modify-Write 更新各版本跨版本連結...", flush=True)
        cross_link_errors: List[Tuple[str, str, str]] = []
        for item in uploaded_batch:
            ed_k = str(item["meta"]["edition"])
            old_desc = str(item["meta"].get("description") or "")
            new_desc = append_cross_links_to_description(old_desc, ed_k, uploaded_items)
            if new_desc != old_desc:
                try:
                    update_video_metadata(item["id"], get_token, description=new_desc)
                    item["meta"]["description"] = new_desc
                    print(f"  [互連已更新] {ed_k} -> {item['id']}", flush=True)
                except Exception as exc:
                    print(f"⚠️  [互連失敗] {ed_k} ({item['id']})：{exc}", file=sys.stderr, flush=True)
                    cross_link_errors.append((ed_k, str(item["id"]), str(exc)))
        if cross_link_errors:
            details = "; ".join(f"{ed_k} ({vid}): {msg}" for ed_k, vid, msg in cross_link_errors)
            raise RuntimeError(f"部分版本說明欄互連更新失敗：{details}")

    return uploaded_batch


def _filter_vertical_ig_targets(
    project: Optional[ThemeProject],
    rendered_targets: List[Tuple[str, Path]],
    *,
    prefer_4k: bool = False,
) -> Tuple[List[Tuple[Optional[str], Path]], Dict[str, str]]:
    """Select only vertical (`height > width`) targets for Instagram under `--platform all`."""
    from reelcraft.instagram.metadata import resolve_ig_video_path
    from reelcraft.publish_common import probe_video_details

    ig_targets: List[Tuple[Optional[str], Path]] = []
    warn_map: Dict[str, str] = {}
    for ed_k, yt_path in rendered_targets:
        if project is not None and ed_k in project.editions:
            ig_path, warn = resolve_ig_video_path(project, ed_k, prefer_4k=prefer_4k)
        else:
            ig_path, warn = yt_path, None

        probe_target = ig_path if ig_path.is_file() else yt_path
        if not probe_target.is_file():
            # Let platform preflight report missing file if vertical project, otherwise skip safely
            if project is not None and project.is_vertical:
                ig_targets.append((ed_k, ig_path))
                if warn:
                    warn_map[ed_k] = warn
            else:
                print(
                    f"ℹ️  版別 {ed_k} 找不到檔案 ({probe_target})，--platform all 略過 Instagram 檢查。",
                    flush=True,
                )
            continue

        try:
            probe = probe_video_details(probe_target)
        except Exception as exc:
            print(f"⚠️  版別 {ed_k} 探測比例失敗 ({exc})，--platform all 略過 Instagram。", file=sys.stderr, flush=True)
            continue

        w = int(probe.get("width") or 0)
        h = int(probe.get("height") or 0)
        if h > w:
            ig_targets.append((ed_k, ig_path))
            if warn:
                warn_map[ed_k] = warn
        else:
            print(
                f"ℹ️  版別 {ed_k}（{w}x{h}）為橫式／方形影片，--platform all 自動略過 Instagram 上傳。",
                flush=True,
            )
    return ig_targets, warn_map


def _format_retry_cmd(platform: str, project: Optional[ThemeProject], targets: List[Tuple[Optional[str], Path]]) -> str:
    ed_keys = [str(k) for k, _ in targets if k]
    if project is not None and ed_keys:
        ed_arg = ",".join(ed_keys)
        return f"reelcraft publish upload {project.theme_id} --platform {platform} --edition {ed_arg}"
    if targets:
        return f"reelcraft publish upload --platform {platform} --video {targets[0][1]}"
    return f"reelcraft publish upload --platform {platform}"


def _publish_all_platforms(
    project: Optional[ThemeProject],
    rendered_targets: List[Tuple[str, Path]],
    *,
    privacy_status: Optional[str] = None,
    publish_at: Optional[str] = None,
    schedule_interval: Optional[float] = None,
    playlist: Optional[str] = None,
    create_playlist_flag: bool = False,
    cross_link: bool = False,
    allow_preview: bool = False,
    dry_run: bool = False,
    assume_yes: bool = False,
    force: bool = False,
    wait_processing_timeout: float = 300.0,
    poll_interval: Optional[float] = None,
    client_secret: Optional[Path] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    tags: Optional[List[str]] = None,
    thumbnail_path: Optional[Path] = None,
    category_id: Optional[str] = None,
    prefer_4k: bool = False,
    thumb_offset: Optional[str] = None,
    preview_thumbs: bool = False,
    no_preview_thumbs: bool = False,
    auto_optimize: bool = True,
) -> List[dict]:
    """Run YouTube and Instagram publish pipelines independently with 9:16 filtering and partial-failure isolation."""
    from reelcraft.instagram.cli import publish_rendered_editions_ig

    if privacy_status is not None or publish_at is not None or schedule_interval is not None:
        print(
            "⚠️  `--privacy` / `--publish-at` / `--schedule-interval` 僅套用至 YouTube；"
            "Instagram Reels 無草稿與排程模式，確認後將立即公開發布。",
            file=sys.stderr,
            flush=True,
        )

    ig_targets, warn_map = _filter_vertical_ig_targets(project, rendered_targets, prefer_4k=prefer_4k)
    yt_poll = 8.0 if poll_interval is None else float(poll_interval)
    ig_poll = 5.0 if poll_interval is None else float(poll_interval)

    failures: List[Tuple[str, str, str]] = []
    combined: List[dict] = []

    try:
        yt_res = publish_rendered_editions(
            project,
            rendered_targets,
            privacy_status=privacy_status,
            publish_at=publish_at,
            schedule_interval=schedule_interval,
            playlist=playlist,
            create_playlist_flag=create_playlist_flag,
            cross_link=cross_link,
            allow_preview=allow_preview,
            dry_run=dry_run,
            assume_yes=assume_yes,
            force=force,
            wait_processing_timeout=wait_processing_timeout,
            poll_interval=yt_poll,
            client_secret=client_secret,
            title=title,
            description=description,
            tags=tags,
            thumbnail_path=thumbnail_path,
            category_id=category_id,
            platform="yt",
        )
        combined.extend(yt_res)
    except (SystemExit, Exception) as exc:
        if isinstance(exc, SystemExit) and exc.code in (None, 0):
            pass
        else:
            msg = f"exit={exc.code}" if isinstance(exc, SystemExit) else str(exc)
            failures.append(("yt", msg, _format_retry_cmd("yt", project, rendered_targets)))

    if ig_targets:
        try:
            ig_res = publish_rendered_editions_ig(
                project,
                ig_targets,
                title=title,
                description=description,
                thumb_offset=thumb_offset,
                preview_thumbs=preview_thumbs,
                no_preview_thumbs=no_preview_thumbs,
                prefer_4k=prefer_4k,
                allow_preview=allow_preview,
                dry_run=dry_run,
                assume_yes=assume_yes,
                force=force,
                wait_processing_timeout=wait_processing_timeout,
                poll_interval=ig_poll,
                fallback_warnings=warn_map,
                auto_optimize=auto_optimize,
            )
            combined.extend(ig_res)
        except (SystemExit, Exception) as exc:
            if isinstance(exc, SystemExit) and exc.code in (None, 0):
                pass
            else:
                msg = f"exit={exc.code}" if isinstance(exc, SystemExit) else str(exc)
                failures.append(("ig", msg, _format_retry_cmd("ig", project, ig_targets)))

    if failures:
        print("\n[部分失敗摘要] 以下平台發布失敗（已成功之平台紀錄均已保留）：", file=sys.stderr)
        for plat, msg, retry_cmd in failures:
            print(f"  - {plat.upper()}: {msg}", file=sys.stderr)
            print(f"    重試指令：{retry_cmd}", file=sys.stderr)
        raise SystemExit(1)

    return combined


def _cmd_upload(args: argparse.Namespace) -> None:
    from reelcraft.cli import _load_theme_project

    platform = str(getattr(args, "platform", "yt") or "yt").strip().lower()
    if platform == "ig":
        from reelcraft.instagram.cli import cmd_ig_upload

        cmd_ig_upload(args)
        return

    if platform == "all":
        if args.draft is not None or args.token_path is not None or args.history_path is not None:
            raise ValueError(
                "`--platform all` 不支援單一 `--draft`、`--token-path` 或 `--history-path`（因 YT 與 IG 格式／路徑各自獨立）；"
                "請改用各平台預設路徑，或分別以 `--platform yt` / `--platform ig` 指定。"
            )
        if args.schedule_interval is not None and not args.publish_at:
            raise ValueError("--schedule-interval 必須搭配 --publish-at 起始時間使用。")
        project = None
        targets: List[Tuple[str, Path]] = []
        if args.theme_id:
            project = _load_theme_project(args.theme_id)
            ed_keys = _parse_editions_arg(project, args.edition)
            if len(ed_keys) > 1 and any(
                getattr(args, attr, None) is not None
                for attr in ("video", "title", "description_file", "thumbnail")
            ):
                raise SystemExit(
                    "[錯誤] 多版本批次上傳不支援單一 `--video`、`--title`、`--description-file` 或 `--thumbnail`。"
                )
            for k in ed_keys:
                v_path = Path(args.video).expanduser() if (args.video is not None and len(ed_keys) == 1) else (
                    project.output_dir / f"{project.editions[k].output_stem}_4K.mp4"
                )
                targets.append((k, v_path))
        elif args.video is not None:
            targets.append((args.edition or "_standalone", Path(args.video).expanduser()))
        else:
            raise SystemExit("[錯誤] 請指定 `<theme_id>`，或至少提供 `--video <path>`。")

        description: Optional[str] = None
        if args.description_file is not None:
            description = Path(args.description_file).expanduser().read_text(encoding="utf-8")

        publish_rendered_editions(
            project,
            targets,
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
            wait_processing_timeout=args.wait_processing_timeout,
            poll_interval=args.poll_interval,
            client_secret=args.client_secret,
            title=args.title,
            description=description,
            tags=parse_tags_arg(args.tags),
            thumbnail_path=args.thumbnail,
            category_id=args.category_id,
            platform="all",
            prefer_4k=bool(getattr(args, "prefer_4k", False)),
            thumb_offset=getattr(args, "thumb_offset", None),
            preview_thumbs=bool(getattr(args, "preview_thumbs", False)),
            no_preview_thumbs=bool(getattr(args, "no_preview_thumbs", False)),
            auto_optimize=not bool(getattr(args, "no_auto_optimize", False)),
        )
        return

    if args.schedule_interval is not None and not args.publish_at:
        raise ValueError("--schedule-interval 必須搭配 --publish-at 起始時間使用。")

    project = None
    ed_key: Optional[str] = args.edition
    if args.theme_id:
        project = _load_theme_project(args.theme_id)
        ed_keys = _parse_editions_arg(project, args.edition)
        if len(ed_keys) > 1:
            if (
                args.video is not None
                or args.draft is not None
                or args.title is not None
                or args.description_file is not None
                or args.thumbnail is not None
            ):
                raise SystemExit(
                    "[錯誤] 多版本批次上傳不支援單一 `--video`、`--draft`、`--title`、`--description-file` 或 `--thumbnail`。"
                )
            targets = [
                (k, project.output_dir / f"{project.editions[k].output_stem}_4K.mp4")
                for k in ed_keys
            ]
            publish_rendered_editions(
                project,
                targets,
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
                wait_processing_timeout=args.wait_processing_timeout,
                poll_interval=args.poll_interval,
                client_secret=args.client_secret,
                token_path=args.token_path,
                history_path=args.history_path,
                tags=parse_tags_arg(args.tags),
                category_id=args.category_id,
            )
            return
        ed_key = ed_keys[0]
    elif args.video is None and args.draft is None:
        raise SystemExit("[錯誤] 請指定 `<theme_id>`，或至少提供 `--video <path>`。")

    description: Optional[str] = None
    if args.description_file is not None:
        description = Path(args.description_file).expanduser().read_text(encoding="utf-8")

    eff_privacy = args.privacy if args.privacy is not None else ("private" if args.publish_at else None)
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
        privacy_status=eff_privacy,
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

    eff_poll_interval = 8.0 if args.poll_interval is None else float(args.poll_interval)
    _upload_single_prepared(
        meta,
        report,
        get_token=get_token,
        history_path=history_path,
        fingerprint=fingerprint,
        create_playlist_flag=args.create_playlist,
        assume_yes=args.yes,
        wait_processing_timeout=args.wait_processing_timeout,
        poll_interval=eff_poll_interval,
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

    if privacy is not None and str(privacy).strip().lower() == "public" and not _confirm_action(
        f"確認將影片 {args.video_id} 設為公開 (public)？", assume_yes=args.yes
    ):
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
        description="多平台發布工具（YouTube Data API v3 / Instagram Reels Graph API；--platform yt|ig|all）",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_auth = sub.add_parser("auth", help="執行授權或匯入 Token 並驗證帳號（yt / ig）")
    p_auth.add_argument("--platform", choices=("yt", "ig", "all"), default="yt", help="目標平台（預設 yt；auth 不支援 all）")
    p_auth.add_argument("--client-secret", type=Path, default=None, help="YouTube Desktop App client_secret.json 路徑")
    p_auth.add_argument("--token-path", type=Path, default=None, help="token.json 儲存路徑")
    p_auth.add_argument("--timeout", type=float, default=180.0, help="等待 YouTube 瀏覽器授權回呼逾時秒數（預設 180）")
    p_auth.add_argument("--token", type=str, default=None, help="[IG] Access Token（未提供時採隱藏互動輸入）")
    p_auth.add_argument("--user-id", type=str, default=None, help="[IG] Instagram User ID（facebook_login 模式必填）")
    p_auth.add_argument("--auth-mode", choices=("facebook_login", "instagram_login"), default=None, help="[IG] 授權模式（依前綴自動推斷）")
    p_auth.add_argument("--graph-base-url", type=str, default=None, help="[IG] 覆寫 Graph API Host（須為 https://）")
    p_auth.add_argument("--verify-only", action="store_true", help="[IG] 僅驗證既有 token.json")
    p_auth.add_argument("--refresh", action="store_true", help="[IG] 手動觸發 instagram_login Token 續期")

    p_draft = sub.add_parser("draft", help="解析主題文件／時間軸（或搭配 --ai）產出可編輯發布草稿 JSON")
    p_draft.add_argument("--platform", choices=("yt", "ig", "all"), default="yt", help="目標平台（預設 yt；draft 不支援 all）")
    p_draft.add_argument("theme_id", type=str, help="主題專案 ID（projects/<theme_id>.py）")
    p_draft.add_argument("--edition", type=str, default=None, help="主題版本鍵名（例如 short, A, B, C）")
    p_draft.add_argument("--ai", action="store_true", help="使用 Gemini 生成平台專屬文案草稿")
    p_draft.add_argument("--vlm-model", type=str, default=DEFAULT_VLM_MODEL, help=f"Gemini 模型名稱（預設 {DEFAULT_VLM_MODEL}）")
    p_draft.add_argument("--prefer-4k", action="store_true", help="[IG] 草稿指向 _4K.mp4")
    p_draft.add_argument("--out", type=Path, default=None, help="草稿 JSON 輸出路徑")

    p_up = sub.add_parser("upload", help="執行預檢並上傳至 YouTube / Instagram Reels（支援 --platform all）")
    p_up.add_argument("--platform", choices=("yt", "ig", "all"), default="yt", help="目標平台（預設 yt；all 自動僅送 9:16 至 IG）")
    p_up.add_argument("theme_id", nargs="?", default=None, help="主題專案 ID（projects/<theme_id>.py；搭配 --video 時可省略）")
    p_up.add_argument("--edition", type=str, default=None, help="主題版本鍵名（支援逗號分隔多版本如 short,A 或 all）")
    p_up.add_argument("--video", type=Path, default=None, help="指定要上傳的 MP4 檔案路徑")
    p_up.add_argument("--draft", type=Path, default=None, help="發布草稿 JSON 檔案路徑")
    p_up.add_argument("--title", type=str, default=None, help="覆寫影片標題（IG 為備用短文案）")
    p_up.add_argument("--description-file", type=Path, default=None, help="從文字檔讀取說明欄／caption 內容")
    p_up.add_argument("--tags", type=str, default=None, help="[YT] 以逗號分隔的標籤清單")
    p_up.add_argument("--thumbnail", type=Path, default=None, help="[YT] 指定自訂縮圖 JPEG/PNG 路徑")
    p_up.add_argument("--category-id", type=str, default=None, help="[YT] YouTube 分類 ID（預設 19 Travel & Events）")
    p_up.add_argument("--privacy", choices=VALID_PRIVACY_STATUSES, default=None, help="[YT] 隱私狀態（預設 private；IG 無草稿模式）")
    p_up.add_argument("--publish-at", type=str, default=None, help="[YT] 排程發布時間（RFC 3339 未來時間，隱私須為 private）")
    p_up.add_argument("--schedule-interval", type=float, default=None, help="[YT] 多版本批次上傳錯開排程間隔小時數（須搭配 --publish-at）")
    p_up.add_argument("--playlist", type=str, default=None, help="[YT] 上傳後加入指定名稱或 ID 之播放清單")
    p_up.add_argument("--create-playlist", action="store_true", help="[YT] 找不到指定播放清單時自動建立")
    p_up.add_argument("--cross-link", action="store_true", help="[YT] 多版本批次上傳完畢後，以 Read-Modify-Write 在說明欄自動互連其他版本連結")
    p_up.add_argument("--thumb-offset", type=str, default=None, help="[IG] 封面時間（如 4.5s、4500ms 或 4500；預設 3000ms）")
    p_up.add_argument("--preview-thumbs", action="store_true", help="[IG] 非 dry-run 時亦產出候選封面條 JPG")
    p_up.add_argument("--no-preview-thumbs", action="store_true", help="[IG] dry-run 時略過自動產出候選封面條 JPG")
    p_up.add_argument("--prefer-4k", action="store_true", help="[IG] 強制選用 _4K.mp4（預設選用實測相容的 _1080p.mp4）")
    p_up.add_argument("--prefer-1080p", action="store_true", help="[IG] 顯式選用 _1080p.mp4（預設行為）")
    p_up.add_argument("--no-auto-optimize", action="store_true", help="[IG] 停用 >28MB / >12Mbps 自動壓製輕量暫存檔")
    p_up.add_argument("--allow-preview", action="store_true", help="允許上傳 _PREVIEW 或 720p 檔案")
    p_up.add_argument("--dry-run", action="store_true", help="僅執行預檢並印出 API Payload（IG 預設自動產出候選封面條 JPG），不上傳")
    p_up.add_argument("--yes", "-y", action="store_true", help="跳過上傳前互動確認")
    p_up.add_argument("--force", action="store_true", help="忽略防重複上傳紀錄強制重新上傳")
    p_up.add_argument("--wait-processing-timeout", type=float, default=300.0, help="轉檔輪詢上限秒數（預設 300）")
    p_up.add_argument("--poll-interval", type=float, default=None, help="轉檔輪詢間隔秒數（預設 YT=8、IG=5）")
    p_up.add_argument("--client-secret", type=Path, default=None, help="[YT] Desktop App client_secret.json 路徑")
    p_up.add_argument("--token-path", type=Path, default=None, help="token.json 讀取路徑")
    p_up.add_argument("--history-path", type=Path, default=None, help="publish_history.json 路徑")

    p_st = sub.add_parser("status", help="查詢已上傳影片／IG 容器轉檔與發布狀態")
    p_st.add_argument("--platform", choices=("yt", "ig", "all"), default="yt", help="目標平台（預設 yt；status 不支援 all）")
    p_st.add_argument("video_id", type=str, help="YouTube 影片 ID 或 Instagram Container/Media ID")
    p_st.add_argument("--client-secret", type=Path, default=None, help="[YT] Desktop App client_secret.json 路徑")
    p_st.add_argument("--token-path", type=Path, default=None, help="token.json 讀取路徑")

    p_upd = sub.add_parser("update", help="[YT] 不重傳影片，以 Read-Modify-Write 更新中繼資料或縮圖")
    p_upd.add_argument("--platform", choices=("yt", "ig", "all"), default="yt", help="目標平台（僅支援 yt）")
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
        platform = str(getattr(args, "platform", "yt") or "yt").strip().lower()
        if args.subcommand == "auth":
            if platform == "all":
                raise ValueError("`publish auth` 不支援 `--platform all`，請指定 `--platform yt` 或 `--platform ig`。")
            if platform == "ig":
                from reelcraft.instagram.cli import cmd_ig_auth

                cmd_ig_auth(args)
            else:
                _cmd_auth(args)
        elif args.subcommand == "draft":
            if platform == "all":
                raise ValueError("`publish draft` 不支援 `--platform all`，請指定 `--platform yt` 或 `--platform ig`。")
            if platform == "ig":
                from reelcraft.instagram.cli import cmd_ig_draft

                cmd_ig_draft(args)
            else:
                _cmd_draft(args)
        elif args.subcommand == "upload":
            _cmd_upload(args)
        elif args.subcommand == "status":
            if platform == "all":
                raise ValueError("`publish status` 不支援 `--platform all`，請指定 `--platform yt` 或 `--platform ig`。")
            if platform == "ig":
                from reelcraft.instagram.cli import cmd_ig_status

                cmd_ig_status(args)
            else:
                _cmd_status(args)
        elif args.subcommand == "update":
            if platform == "ig":
                raise ValueError("Instagram Graph API 不支援修改已發布 Reels 的文案或封面，無法使用 `publish update --platform ig`。")
            if platform == "all":
                raise ValueError("`publish update` 僅支援 `--platform yt`（Instagram API 不支援事後編輯）。")
            _cmd_update(args)
    except (FileNotFoundError, LookupError, RuntimeError, TimeoutError, ValueError) as exc:
        print(f"[錯誤] {exc}", file=sys.stderr)
        sys.exit(1)

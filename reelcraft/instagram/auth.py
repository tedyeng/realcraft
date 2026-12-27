"""Instagram Graph API token storage, account verification, and auto-refresh helpers."""

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional

from reelcraft.publish_common import (
    build_no_redirect_opener,
    redact_secret,
    resolve_config_path,
    validate_https_url,
    write_secure_json,
)

IG_GRAPH_API_VERSION = "v22.0"
DEFAULT_AUTH_MODE = "facebook_login"
VALID_AUTH_MODES = ("facebook_login", "instagram_login")
DEFAULT_GRAPH_BASE_URLS: Dict[str, str] = {
    "facebook_login": "https://graph.facebook.com",
    "instagram_login": "https://graph.instagram.com",
}
IG_REFRESH_TOKEN_URL = "https://graph.instagram.com/refresh_access_token"

DEFAULT_CONFIG_DIR = Path.home() / ".config" / "reelcraft" / "instagram"
DEFAULT_TOKEN_PATH = DEFAULT_CONFIG_DIR / "token.json"

AUTO_REFRESH_THRESHOLD_SEC = 7 * 24 * 3600
MIN_TOKEN_AGE_FOR_REFRESH_SEC = 24 * 3600


def infer_auth_mode_from_token(token: str) -> str:
    """Infer Meta auth mode from token prefix (`EAA...` -> facebook_login, `IG...` -> instagram_login)."""
    cleaned = str(token or "").strip()
    if cleaned.startswith("EAA"):
        return "facebook_login"
    if cleaned.startswith("IG"):
        return "instagram_login"
    return DEFAULT_AUTH_MODE


def resolve_ig_token_path(cli_path: Optional[Path] = None) -> Path:
    """Resolve Instagram token.json path (CLI -> env -> .env -> ~/.config/reelcraft/instagram/)."""
    return resolve_config_path(cli_path, "REELCRAFT_IG_TOKEN_PATH", DEFAULT_TOKEN_PATH)


def _parse_iso_utc(raw: Optional[str], label: str) -> Optional[datetime]:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    normalized = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"{label} 不是合法 ISO 8601 時間字串（收到：{raw!r}）：{exc}") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _normalize_token_data(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("Instagram token.json 必須為 JSON 物件。")
    token = str(raw.get("access_token") or "").strip()
    if not token:
        raise ValueError("Instagram token.json 缺少有效的 `access_token`。")

    auth_mode = str(raw.get("auth_mode") or "").strip().lower() or infer_auth_mode_from_token(token)
    if auth_mode not in VALID_AUTH_MODES:
        raise ValueError(f"不支援的 auth_mode：{auth_mode!r}（可用：{', '.join(VALID_AUTH_MODES)}）。")

    raw_base = str(raw.get("graph_base_url") or DEFAULT_GRAPH_BASE_URLS[auth_mode]).strip().rstrip("/")
    graph_base_url = validate_https_url(raw_base, "graph_base_url").rstrip("/")

    # Validate ISO format if present while permitting expires_at=None for never-expiring SUAT tokens.
    expires_at_raw = raw.get("expires_at")
    if expires_at_raw is not None:
        _parse_iso_utc(str(expires_at_raw), "expires_at")
    obtained_at_raw = raw.get("obtained_at")
    if obtained_at_raw is not None:
        _parse_iso_utc(str(obtained_at_raw), "obtained_at")

    return {
        "access_token": token,
        "token_type": str(raw.get("token_type") or ("suat" if auth_mode == "facebook_login" and expires_at_raw is None else "bearer")),
        "auth_mode": auth_mode,
        "graph_base_url": graph_base_url,
        "user_id": str(raw.get("user_id") or "").strip() or None,
        "username": str(raw.get("username") or "").strip() or None,
        "obtained_at": str(obtained_at_raw).strip() if obtained_at_raw else None,
        "expires_at": str(expires_at_raw).strip() if expires_at_raw else None,
    }


def load_ig_token(token_path: Path) -> dict:
    """Load and validate Instagram credentials from `token.json`."""
    path = Path(token_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(
            f"找不到 Instagram 憑證檔：{path}\n"
            "請參考 docs/08-instagram-api-setup.md 設定並執行 `reelcraft publish auth --platform ig` 匯入 Token。"
        )
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Instagram 憑證檔 JSON 格式無效 ({path})：{exc}") from exc
    return _normalize_token_data(raw)


def save_ig_token(token_path: Path, token_data: dict) -> dict:
    """Validate and atomically persist Instagram `token.json` with POSIX `0600` permissions."""
    normalized = _normalize_token_data(token_data)
    write_secure_json(token_path, normalized)
    return normalized


def _http_get_json(url: str, *, access_token: str, use_bearer_header: bool = True, timeout: float = 20.0) -> dict:
    validated_url = validate_https_url(url, "Instagram API URL")
    headers = {"Accept": "application/json"}
    if use_bearer_header:
        headers["Authorization"] = f"Bearer {access_token}"
    req = urllib.request.Request(validated_url, method="GET", headers=headers)
    try:
        with build_no_redirect_opener().open(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        try:
            err_body = exc.read().decode("utf-8", errors="replace").strip()
        finally:
            exc.close()
        safe_url = redact_secret(validated_url, access_token)
        safe_err = redact_secret(err_body, access_token)
        raise RuntimeError(f"Instagram API 錯誤 HTTP {exc.code} ({safe_url})：{safe_err}") from None
    except urllib.error.URLError as exc:
        safe_reason = redact_secret(str(exc.reason), access_token)
        safe_url = redact_secret(validated_url, access_token)
        raise RuntimeError(f"無法連線至 Instagram API ({safe_url})：{safe_reason}") from None

    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        safe_body = redact_secret(body, access_token)
        raise RuntimeError(f"Instagram API 回應非有效 JSON：{safe_body[:300]}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"Instagram API 回應格式異常：{type(data).__name__}")
    return data


def verify_ig_account(
    access_token: str,
    *,
    auth_mode: str = DEFAULT_AUTH_MODE,
    graph_base_url: Optional[str] = None,
    user_id: Optional[str] = None,
    timeout: float = 20.0,
) -> Dict[str, object]:
    """Verify token and fetch Instagram account identity using the mode-appropriate Graph endpoint.

    - `facebook_login` (`graph.facebook.com` + SUAT): calls `GET /{user_id}?fields=id,username,media_count`
      because `/me` returns the System User instead of the Instagram account.
    - `instagram_login` (`graph.instagram.com`): calls `GET /me?fields=user_id,username`.
    """
    token = str(access_token or "").strip()
    if not token:
        raise ValueError("access_token 不可為空。")
    mode = str(auth_mode or DEFAULT_AUTH_MODE).strip().lower()
    if mode not in VALID_AUTH_MODES:
        raise ValueError(f"不支援的 auth_mode：{auth_mode!r}")

    base = validate_https_url(
        (graph_base_url or DEFAULT_GRAPH_BASE_URLS[mode]).strip().rstrip("/"),
        "graph_base_url",
    ).rstrip("/")

    if mode == "facebook_login":
        uid = str(user_id or "").strip()
        if not uid:
            raise ValueError("`facebook_login` 模式驗證需要提供 Instagram `user_id`（因 `/me` 回傳的是 System User）。")
        url = f"{base}/{IG_GRAPH_API_VERSION}/{urllib.parse.quote(uid, safe='')}?fields=id,username,media_count"
        data = _http_get_json(url, access_token=token, use_bearer_header=True, timeout=timeout)
        return {
            "user_id": str(data.get("id") or uid),
            "username": str(data.get("username") or ""),
            "media_count": data.get("media_count"),
        }

    url = f"{base}/{IG_GRAPH_API_VERSION}/me?fields=user_id,username"
    data = _http_get_json(url, access_token=token, use_bearer_header=True, timeout=timeout)
    return {
        "user_id": str(data.get("user_id") or data.get("id") or ""),
        "username": str(data.get("username") or ""),
    }


def refresh_ig_token(
    token_data: dict,
    *,
    now_utc: Optional[datetime] = None,
    timeout: float = 20.0,
) -> dict:
    """Refresh an `instagram_login` long-lived token (requires age >= 24h; query param per Meta spec)."""
    data = _normalize_token_data(token_data)
    if data["auth_mode"] != "instagram_login":
        raise ValueError(
            "僅 `instagram_login` 長效權杖支援 `refresh_access_token`；"
            "`facebook_login` SUAT 為永不過期權杖（`expires_at: null`），若需更新請至 Meta 後台重新核發或使用 `fb_exchange_token`。"
        )

    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    obtained_dt = _parse_iso_utc(data.get("obtained_at"), "obtained_at")
    if obtained_dt is not None:
        age_sec = (now - obtained_dt).total_seconds()
        if age_sec < MIN_TOKEN_AGE_FOR_REFRESH_SEC:
            remaining_h = (MIN_TOKEN_AGE_FOR_REFRESH_SEC - age_sec) / 3600.0
            raise RuntimeError(
                f"Meta 限制建立未滿 24 小時的權杖無法續期（尚需約 {remaining_h:.1f} 小時）。"
            )

    query = urllib.parse.urlencode({
        "grant_type": "ig_refresh_token",
        "access_token": data["access_token"],
    })
    url = f"{IG_REFRESH_TOKEN_URL}?{query}"
    resp = _http_get_json(url, access_token=data["access_token"], use_bearer_header=False, timeout=timeout)

    new_token = str(resp.get("access_token") or "").strip()
    if not new_token:
        raise RuntimeError("Instagram refresh_access_token 未回傳新的 `access_token`。")
    expires_in = int(resp.get("expires_in") or (60 * 24 * 3600))
    updated = dict(data)
    updated["access_token"] = new_token
    updated["token_type"] = str(resp.get("token_type") or data.get("token_type") or "bearer")
    updated["obtained_at"] = now.isoformat()
    updated["expires_at"] = (now + timedelta(seconds=expires_in)).isoformat()
    return updated


def get_valid_ig_session(
    token_path: Path,
    *,
    force_refresh: bool = False,
    now_utc: Optional[datetime] = None,
) -> dict:
    """Load Instagram session token, auto-refreshing `instagram_login` tokens when < 7 days left and >= 24h old."""
    token_data = load_ig_token(token_path)
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)

    if token_data["auth_mode"] == "facebook_login":
        if force_refresh:
            print(
                "ℹ️  目前憑證為 `facebook_login` / 永不過期權杖（`expires_at: null`），無需呼叫 Instagram `refresh_access_token`。",
                file=sys.stderr,
            )
        return token_data

    expires_dt = _parse_iso_utc(token_data["expires_at"], "expires_at")
    if expires_dt is None:
        if not force_refresh:
            return token_data
        needs_refresh = True
    else:
        remaining_sec = (expires_dt - now).total_seconds()
        if remaining_sec <= 0:
            raise RuntimeError(
                f"Instagram 長效權杖已於 {token_data['expires_at']} 過期；請至 Meta 後台重新產生 Token 並執行 `reelcraft publish auth --platform ig`。"
            )
        needs_refresh = force_refresh or (remaining_sec < AUTO_REFRESH_THRESHOLD_SEC)

    if not needs_refresh:
        return token_data

    obtained_dt = _parse_iso_utc(token_data.get("obtained_at"), "obtained_at")
    if obtained_dt is not None and (now - obtained_dt).total_seconds() < MIN_TOKEN_AGE_FOR_REFRESH_SEC:
        print(
            "⚠️  Instagram 權杖建立未滿 24 小時，依 Meta 限制略過續期並繼續使用現有權杖。",
            file=sys.stderr,
        )
        return token_data

    refreshed = refresh_ig_token(token_data, now_utc=now)
    return save_ig_token(token_path, refreshed)

"""Pure-stdlib OAuth 2.0 (RFC 8252 PKCE + state loopback) and token storage for YouTube Data API v3."""

import base64
import hashlib
import http.server
import json
import os
import secrets
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Callable, Dict, Optional, Sequence, Tuple

from reelcraft.curator import parse_dotenv_file
from reelcraft.models import REPO_ROOT

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
YT_CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
DEFAULT_YOUTUBE_SCOPES: Tuple[str, ...] = ("https://www.googleapis.com/auth/youtube",)
CALLBACK_PATH = "/oauth2callback"

DEFAULT_CONFIG_DIR = Path.home() / ".config" / "reelcraft" / "youtube"
DEFAULT_CLIENT_SECRET_PATH = DEFAULT_CONFIG_DIR / "client_secret.json"
DEFAULT_TOKEN_PATH = DEFAULT_CONFIG_DIR / "token.json"

_EXPIRY_SAFETY_MARGIN_SEC = 60.0


def _resolve_config_path(
    cli_path: Optional[Path],
    env_var: str,
    default_path: Path,
) -> Path:
    if cli_path is not None:
        return Path(cli_path).expanduser()
    env_val = os.environ.get(env_var, "").strip()
    if env_val:
        return Path(env_val).expanduser()
    dotenv_vals = parse_dotenv_file(REPO_ROOT / ".env")
    dotenv_val = dotenv_vals.get(env_var, "").strip()
    if dotenv_val:
        return Path(dotenv_val).expanduser()
    return default_path.expanduser()


def resolve_client_secret_path(cli_path: Optional[Path] = None) -> Path:
    """Resolve OAuth client_secret.json path (CLI -> env -> .env -> ~/.config/reelcraft/youtube/)."""
    return _resolve_config_path(cli_path, "REELCRAFT_YT_CLIENT_SECRET", DEFAULT_CLIENT_SECRET_PATH)


def resolve_token_path(cli_path: Optional[Path] = None) -> Path:
    """Resolve OAuth token.json path (CLI -> env -> .env -> ~/.config/reelcraft/youtube/)."""
    return _resolve_config_path(cli_path, "REELCRAFT_YT_TOKEN_PATH", DEFAULT_TOKEN_PATH)


def _validate_https_url(url: str, label: str) -> str:
    cleaned = str(url or "").strip()
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise ValueError(f"{label} 必須使用 https:// URL（收到：{url!r}）。")
    return cleaned


def _is_within_managed_root(parent: Path) -> bool:
    try:
        resolved = parent.resolve()
    except OSError:
        return False
    managed_roots = (
        (Path.home() / ".config" / "reelcraft").resolve(),
        (Path.home() / ".cache" / "reelcraft").resolve(),
    )
    return any(resolved == root or root in resolved.parents for root in managed_roots)


def write_secure_json(path: Path, payload: dict) -> None:
    """Atomically write JSON with restrictive POSIX permissions (0600 file; 0700 only for new or ReelCraft-managed dirs)."""
    target = Path(path).expanduser()
    parent_existed = target.parent.exists()
    target.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt" and (not parent_existed or _is_within_managed_root(target.parent)):
        os.chmod(target.parent, 0o700)

    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        if os.name != "nt":
            os.chmod(tmp_path, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_path, target)
        if os.name != "nt":
            os.chmod(target, 0o600)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def load_client_secrets(path: Path) -> Dict[str, str]:
    """Load and validate a Google Desktop App OAuth client_secret.json file."""
    secret_path = Path(path).expanduser()
    if not secret_path.is_file():
        raise FileNotFoundError(
            f"找不到 Google OAuth 憑證檔：{secret_path}\n"
            "請參考 docs/07-youtube-api-setup.md 建立 Desktop App OAuth Client ID 並放置於該路徑。"
        )
    try:
        raw = json.loads(secret_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"OAuth 憑證檔 JSON 格式無效 ({secret_path})：{exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError(f"OAuth 憑證檔必須為 JSON 物件：{secret_path}")
    if "installed" not in raw:
        if "web" in raw:
            raise ValueError(
                f"偵測到 Web Application 類型 OAuth 憑證 ({secret_path})；"
                "請改在 Google Cloud Console 建立「Desktop app（電腦版應用程式）」憑證。"
            )
        raise ValueError(f"OAuth 憑證檔缺少 'installed' 區段：{secret_path}")

    installed = raw["installed"]
    if not isinstance(installed, dict):
        raise ValueError(f"OAuth 憑證檔 'installed' 區段格式無效：{secret_path}")

    client_id = str(installed.get("client_id") or "").strip()
    client_secret = str(installed.get("client_secret") or "").strip()
    if not client_id or not client_secret:
        raise ValueError(f"OAuth 憑證檔缺少 client_id 或 client_secret：{secret_path}")

    auth_uri = _validate_https_url(str(installed.get("auth_uri") or GOOGLE_AUTH_URL), "auth_uri")
    token_uri = _validate_https_url(str(installed.get("token_uri") or GOOGLE_TOKEN_URL), "token_uri")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "auth_uri": auth_uri,
        "token_uri": token_uri,
    }


def generate_pkce_pair() -> Tuple[str, str]:
    """Generate RFC 7636 PKCE (code_verifier, S256 code_challenge)."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def build_authorization_url(
    client_id: str,
    redirect_uri: str,
    state: str,
    code_challenge: str,
    scopes: Sequence[str] = DEFAULT_YOUTUBE_SCOPES,
    auth_uri: str = GOOGLE_AUTH_URL,
) -> str:
    """Build Google OAuth 2.0 authorization URL guaranteeing offline refresh_token issuance."""
    safe_auth_uri = _validate_https_url(auth_uri, "auth_uri")
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{safe_auth_uri}?{urllib.parse.urlencode(params)}"


def _read_http_error_body(err: urllib.error.HTTPError) -> str:
    try:
        return err.read().decode("utf-8", errors="replace").strip()
    finally:
        try:
            err.close()
        except Exception:
            pass


def _post_token_form(token_uri: str, form_data: Dict[str, str], timeout_sec: float = 30.0) -> dict:
    safe_token_uri = _validate_https_url(token_uri, "token_uri")
    encoded = urllib.parse.urlencode(form_data).encode("utf-8")
    req = urllib.request.Request(
        safe_token_uri,
        data=encoded,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = _read_http_error_body(err)
        if "invalid_grant" in detail:
            raise RuntimeError(
                "OAuth Token 已失效或被撤銷（invalid_grant）。請重新執行 `reelcraft publish auth`；"
                "若每 7 天過期，請在 Google Cloud Console 將 OAuth 同意畫面從 Testing 切換為 In production。"
            ) from None
        raise RuntimeError(f"Google OAuth Token 請求失敗 (HTTP {err.code})：{detail[:400]}") from None
    if not isinstance(payload, dict) or not payload.get("access_token"):
        raise RuntimeError(f"Google OAuth Token 回應格式異常：{payload}")
    return payload


def exchange_code_for_tokens(
    code: str,
    redirect_uri: str,
    code_verifier: str,
    client_secrets: Dict[str, str],
    *,
    timeout_sec: float = 30.0,
) -> dict:
    """Exchange authorization code for access_token and refresh_token (includes client_secret)."""
    return _post_token_form(
        client_secrets.get("token_uri") or GOOGLE_TOKEN_URL,
        {
            "code": code,
            "client_id": client_secrets["client_id"],
            "client_secret": client_secrets["client_secret"],
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
            "grant_type": "authorization_code",
        },
        timeout_sec=timeout_sec,
    )


def refresh_access_token(
    token_data: dict,
    client_secrets: Dict[str, str],
    *,
    timeout_sec: float = 30.0,
) -> dict:
    """Refresh access_token using refresh_token, preserving existing refresh_token if omitted."""
    refresh_tok = str(token_data.get("refresh_token") or "").strip()
    if not refresh_tok:
        raise RuntimeError("找不到 refresh_token，請重新執行 `reelcraft publish auth`。")

    resp = _post_token_form(
        client_secrets.get("token_uri") or GOOGLE_TOKEN_URL,
        {
            "refresh_token": refresh_tok,
            "client_id": client_secrets["client_id"],
            "client_secret": client_secrets["client_secret"],
            "grant_type": "refresh_token",
        },
        timeout_sec=timeout_sec,
    )
    updated = dict(token_data)
    updated["access_token"] = resp["access_token"]
    updated["token_type"] = resp.get("token_type", updated.get("token_type", "Bearer"))
    updated["expires_at"] = time.time() + int(resp.get("expires_in", 3600))
    if resp.get("refresh_token"):
        updated["refresh_token"] = resp["refresh_token"]
    if resp.get("scope"):
        updated["scopes"] = str(resp["scope"]).split()
    return updated


def run_oauth_loopback_flow(
    client_secrets: Dict[str, str],
    *,
    scopes: Sequence[str] = DEFAULT_YOUTUBE_SCOPES,
    timeout_sec: float = 180.0,
    open_browser_fn: Callable[[str], object] = webbrowser.open,
    token_exchange_fn: Optional[Callable[..., dict]] = None,
) -> dict:
    """Run RFC 8252 loopback OAuth 2.0 flow with PKCE S256 and CSRF state verification."""
    verifier, challenge = generate_pkce_pair()
    expected_state = secrets.token_urlsafe(32)
    callback_result: Dict[str, str] = {}

    class _CallbackHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != CALLBACK_PATH:
                self.send_response(404)
                self.end_headers()
                return
            qs = urllib.parse.parse_qs(parsed.query)
            returned_state = (qs.get("state") or [""])[0]
            if not secrets.compare_digest(returned_state, expected_state):
                body = "Invalid or missing OAuth state parameter."
                status_code = 400
            elif "error" in qs:
                callback_result["error"] = qs["error"][0]
                body = "Authorization failed. You may close this browser tab."
                status_code = 400
            else:
                code = (qs.get("code") or [""])[0]
                if not code:
                    body = "Missing OAuth authorization code."
                    status_code = 400
                else:
                    callback_result["code"] = code
                    callback_result["state"] = returned_state
                    body = "ReelCraft YouTube authorization received. You may close this browser tab."
                    status_code = 200
            encoded = f"<html><body><h2>{body}</h2></body></html>".encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    server = http.server.HTTPServer(("127.0.0.1", 0), _CallbackHandler)
    try:
        port = server.server_address[1]
        redirect_uri = f"http://127.0.0.1:{port}{CALLBACK_PATH}"
        auth_url = build_authorization_url(
            client_id=client_secrets["client_id"],
            redirect_uri=redirect_uri,
            state=expected_state,
            code_challenge=challenge,
            scopes=scopes,
            auth_uri=client_secrets.get("auth_uri") or GOOGLE_AUTH_URL,
        )
        print(f"請在瀏覽器完成 YouTube 授權（若未自動開啟請手動複製網址）：\n{auth_url}\n", flush=True)
        try:
            open_browser_fn(auth_url)
        except Exception:
            pass

        deadline = time.monotonic() + float(timeout_sec)
        while not callback_result:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"等待 YouTube OAuth 授權回呼逾時 (>{timeout_sec:.0f}s)。")
            server.timeout = min(1.0, remaining)
            server.handle_request()
    finally:
        server.server_close()

    if "error" in callback_result:
        raise RuntimeError(f"Google OAuth 授權被拒絕或失敗：{callback_result['error']}")
    returned_state = callback_result.get("state", "")
    if not secrets.compare_digest(returned_state, expected_state):
        raise RuntimeError("OAuth state 驗證失敗（疑似 CSRF 或過期回呼），已中止授權。")
    code = callback_result.get("code", "")
    if not code:
        raise RuntimeError("OAuth 回呼缺少授權碼 (code)。")

    exchanger = token_exchange_fn or exchange_code_for_tokens
    resp = exchanger(code, redirect_uri, verifier, client_secrets)
    token_payload = {
        "access_token": resp["access_token"],
        "refresh_token": resp.get("refresh_token", ""),
        "token_type": resp.get("token_type", "Bearer"),
        "expires_at": time.time() + int(resp.get("expires_in", 3600)),
        "scopes": list(scopes),
    }
    return token_payload


def get_valid_access_token(
    token_path: Path,
    client_secret_path: Path,
    *,
    force_refresh: bool = False,
) -> Tuple[str, dict]:
    """Load saved OAuth token, refreshing and persisting atomically when expired or forced."""
    tok_path = Path(token_path).expanduser()
    if not tok_path.is_file():
        raise FileNotFoundError(
            f"找不到 YouTube OAuth Token 檔：{tok_path}\n"
            "請先執行 `reelcraft publish auth` 完成一次性授權。"
        )
    try:
        token_data = json.loads(tok_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"YouTube Token 檔 JSON 格式無效 ({tok_path})：{exc}") from exc

    if not isinstance(token_data, dict):
        raise ValueError(f"YouTube Token 檔格式無效：{tok_path}")

    expires_at = float(token_data.get("expires_at") or 0.0)
    needs_refresh = force_refresh or not token_data.get("access_token") or (time.time() >= expires_at - _EXPIRY_SAFETY_MARGIN_SEC)
    if needs_refresh:
        client_secrets = load_client_secrets(client_secret_path)
        token_data = refresh_access_token(token_data, client_secrets)
        write_secure_json(tok_path, token_data)

    return str(token_data["access_token"]), token_data


def fetch_authenticated_channel(access_token: str, timeout_sec: float = 30.0) -> Dict[str, str]:
    """Fetch the YouTube channel associated with the authenticated OAuth token."""
    url = f"{YT_CHANNELS_URL}?part=snippet&mine=true"
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = _read_http_error_body(err)
        raise RuntimeError(f"查詢授權頻道失敗 (HTTP {err.code})：{detail[:400]}") from None

    items = payload.get("items") or []
    if not items:
        raise RuntimeError("此 Google 帳號尚未建立或連結任何 YouTube 頻道。")
    ch = items[0]
    snippet = ch.get("snippet") or {}
    return {
        "id": str(ch.get("id") or ""),
        "title": str(snippet.get("title") or ""),
        "custom_url": str(snippet.get("customUrl") or ""),
    }

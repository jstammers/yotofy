"""Yoto OAuth2 Authorization Code + PKCE flow with local token cache."""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import secrets
import time
import urllib.parse
import webbrowser
from typing import TYPE_CHECKING, Any

import httpx

from yotofy.yoto.errors import YotoAuthError

if TYPE_CHECKING:
    from pathlib import Path

_AUTHORIZE_URL = "https://login.yotoplay.com/authorize"
_TOKEN_URL = "https://login.yotoplay.com/oauth/token"
_REDIRECT_URI = "http://127.0.0.1:8787/callback"
_AUDIENCE = "https://api.yotoplay.com"
_SCOPES = "family:library:view user:content:manage offline_access"
_CALLBACK_PORT = 8787


def _pkce_pair() -> tuple[str, str]:
    """Return (code_verifier, code_challenge) for PKCE."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


class _CallbackHandler(http.server.BaseHTTPRequestHandler):
    """Minimal HTTP handler that captures the OAuth callback code."""

    code: str | None = None
    error: str | None = None

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        params = dict(urllib.parse.parse_qsl(parsed.query))
        _CallbackHandler.code = params.get("code")
        _CallbackHandler.error = params.get("error")

        if _CallbackHandler.error:
            body = f"<h1>Error: {_CallbackHandler.error}</h1>".encode()
        else:
            body = b"<h1>Authorized! You may close this tab.</h1>"

        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        pass  # suppress server access log


def login(client_id: str, token_cache_path: Path) -> None:
    """Open a browser for Yoto login and cache the resulting tokens."""
    code_verifier, code_challenge = _pkce_pair()

    params: dict[str, str] = {
        "audience": _AUDIENCE,
        "scope": _SCOPES,
        "response_type": "code",
        "client_id": client_id,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "redirect_uri": _REDIRECT_URI,
    }
    auth_url = f"{_AUTHORIZE_URL}?{urllib.parse.urlencode(params)}"

    _CallbackHandler.code = None
    _CallbackHandler.error = None

    server = http.server.HTTPServer(("127.0.0.1", _CALLBACK_PORT), _CallbackHandler)
    server.timeout = 120

    print("\nOpening browser for Yoto login…")
    print(f"If it doesn't open automatically, visit:\n  {auth_url}\n")
    webbrowser.open(auth_url)

    while _CallbackHandler.code is None and _CallbackHandler.error is None:
        server.handle_request()
    server.server_close()

    if _CallbackHandler.error:
        raise YotoAuthError(f"Authorization failed: {_CallbackHandler.error}")
    if not _CallbackHandler.code:
        raise YotoAuthError("No authorization code received.")

    with httpx.Client() as client:
        resp = client.post(
            _TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "code_verifier": code_verifier,
                "code": _CallbackHandler.code,
                "redirect_uri": _REDIRECT_URI,
            },
        )

    if resp.status_code != 200:
        raise YotoAuthError(f"Token exchange failed ({resp.status_code}): {resp.text}")

    tokens: dict[str, Any] = resp.json()
    tokens["expires_at"] = time.time() + tokens.get("expires_in", 3600)
    _save_tokens(token_cache_path, tokens)
    print("Authorized. Tokens cached.")


def get_token(client_id: str, token_cache_path: Path) -> str:
    """Return a valid access token, refreshing if necessary."""
    tokens = _load_tokens(token_cache_path)
    if tokens is None:
        raise YotoAuthError("Not logged in. Run `yotofy login` first.")

    if tokens.get("expires_at", 0) - time.time() < 60:
        tokens = _refresh(client_id, tokens["refresh_token"])
        _save_tokens(token_cache_path, tokens)

    return str(tokens["access_token"])


def _refresh(client_id: str, refresh_token: str) -> dict[str, Any]:
    with httpx.Client() as client:
        resp = client.post(
            _TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": client_id,
                "refresh_token": refresh_token,
            },
        )
    if resp.status_code != 200:
        raise YotoAuthError(f"Token refresh failed: {resp.text}")
    data: dict[str, Any] = resp.json()
    data["expires_at"] = time.time() + data.get("expires_in", 3600)
    return data


def _save_tokens(path: Path, tokens: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(tokens))
    path.chmod(0o600)


def _load_tokens(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text())

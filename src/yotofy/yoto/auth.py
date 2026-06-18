"""Yoto OAuth2 Device Authorization Flow with local token cache."""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

import httpx

from yotofy.yoto.errors import YotoAuthError

_AUTH_BASE = "https://accounts.yotoplay.com"
_TOKEN_URL = f"{_AUTH_BASE}/oauth2/token"
_DEVICE_AUTH_URL = f"{_AUTH_BASE}/oauth2/device/code"
_DEFAULT_POLL_INTERVAL = 5


def login(client_id: str, token_cache_path: Path) -> None:
    """Run the device authorization flow and cache the resulting tokens."""
    with httpx.Client() as client:
        resp = client.post(
            _DEVICE_AUTH_URL,
            data={"client_id": client_id, "scope": "openid profile offline_access"},
        )
        resp.raise_for_status()
        device = resp.json()

    print(f"\nGo to: {device['verification_uri_complete']}")
    print(f"Code:  {device['user_code']}\n")
    print("Waiting for authorization…")

    expires_at = time.time() + device["expires_in"]
    interval = device.get("interval", _DEFAULT_POLL_INTERVAL)

    while time.time() < expires_at:
        time.sleep(interval)
        tokens = _poll_token(client_id, device["device_code"])
        if tokens:
            _save_tokens(token_cache_path, tokens)
            print("Authorized. Tokens cached.")
            return

    raise YotoAuthError("Device authorization timed out.")


def get_token(client_id: str, token_cache_path: Path) -> str:
    """Return a valid access token, refreshing if necessary."""
    tokens = _load_tokens(token_cache_path)
    if tokens is None:
        raise YotoAuthError("Not logged in. Run `yotofy login` first.")

    if tokens.get("expires_at", 0) - time.time() < 60:
        tokens = _refresh(client_id, tokens["refresh_token"])
        _save_tokens(token_cache_path, tokens)

    return str(tokens["access_token"])


def _poll_token(client_id: str, device_code: str) -> dict[str, Any] | None:
    with httpx.Client() as client:
        resp = client.post(
            _TOKEN_URL,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": client_id,
                "device_code": device_code,
            },
        )
    if resp.status_code == 200:
        data = resp.json()
        data["expires_at"] = time.time() + data.get("expires_in", 3600)
        return data
    return None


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
    data = resp.json()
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

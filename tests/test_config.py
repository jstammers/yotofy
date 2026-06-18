"""Tests for Settings loading (TOML + env override)."""

from __future__ import annotations

import textwrap
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

from yotofy.config import Settings, _load_toml


def test_load_toml(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text(
        textwrap.dedent("""\
        [spotify]
        client_id = "sp_id"
        client_secret = "sp_secret"

        [yoto]
        client_id = "yo_id"
    """)
    )
    data = _load_toml(config)
    assert data["spotify"]["client_id"] == "sp_id"
    assert data["yoto"]["client_id"] == "yo_id"


def test_settings_load_from_toml(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text(
        textwrap.dedent("""\
        [spotify]
        client_id = "sp_id"
        client_secret = "sp_secret"

        [yoto]
        client_id = "yo_id"
    """)
    )
    settings = Settings.load(config)
    assert settings.spotify.client_id == "sp_id"
    assert settings.yoto.client_id == "yo_id"
    assert settings.spotify.client_secret.get_secret_value() == "sp_secret"


def test_settings_defaults_when_no_file(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.toml"
    settings = Settings.load(missing)
    assert settings.spotify.client_id == ""
    assert settings.yoto.client_id == ""


def test_env_overrides_toml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = tmp_path / "config.toml"
    config.write_text('[spotify]\nclient_id = "from_toml"\n')
    monkeypatch.setenv("YOTOFY_SPOTIFY__CLIENT_ID", "from_env")
    settings = Settings.load(config)
    assert settings.spotify.client_id == "from_env"


def test_token_cache_path(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    assert settings.token_cache_path == tmp_path / "tokens.json"

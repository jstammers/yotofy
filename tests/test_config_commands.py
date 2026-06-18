"""Tests for `yotofy config get`, `config set`, and `config edit` commands."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

from typer.testing import CliRunner

from yotofy.cli import app

runner = CliRunner()


def _config_flag(path: Path) -> list[str]:
    return ["--config", str(path)]


class TestConfigGet:
    def test_get_all_shows_all_keys(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        cfg.write_text('[spotify]\nclient_id = "sp_id"\n[yoto]\nclient_id = "yo_id"\n')
        result = runner.invoke(app, ["config", "get", *_config_flag(cfg)])
        assert result.exit_code == 0
        assert "spotify.client_id = sp_id" in result.stdout
        assert "yoto.client_id = yo_id" in result.stdout

    def test_get_single_key(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        cfg.write_text('[spotify]\nclient_id = "abc"\n')
        result = runner.invoke(
            app, ["config", "get", "spotify.client_id", *_config_flag(cfg)]
        )
        assert result.exit_code == 0
        assert "spotify.client_id = abc" in result.stdout

    def test_get_unset_key(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        cfg.write_text("")
        result = runner.invoke(
            app, ["config", "get", "yoto.client_id", *_config_flag(cfg)]
        )
        assert result.exit_code == 0
        assert "(not set)" in result.stdout

    def test_get_masks_secret_by_default(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        cfg.write_text('[spotify]\nclient_secret = "supersecret"\n')
        result = runner.invoke(
            app, ["config", "get", "spotify.client_secret", *_config_flag(cfg)]
        )
        assert result.exit_code == 0
        assert "supersecret" not in result.stdout
        assert "***" in result.stdout

    def test_get_reveals_secret_with_flag(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        cfg.write_text('[spotify]\nclient_secret = "supersecret"\n')
        result = runner.invoke(
            app,
            [
                "config",
                "get",
                "spotify.client_secret",
                "--show-secrets",
                *_config_flag(cfg),
            ],
        )
        assert result.exit_code == 0
        assert "supersecret" in result.stdout

    def test_get_unknown_key_exits_nonzero(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        cfg.write_text("")
        result = runner.invoke(
            app, ["config", "get", "unknown.key", *_config_flag(cfg)]
        )
        assert result.exit_code != 0

    def test_get_missing_file_shows_not_set(self, tmp_path: Path) -> None:
        cfg = tmp_path / "missing.toml"
        result = runner.invoke(
            app, ["config", "get", "spotify.client_id", *_config_flag(cfg)]
        )
        assert result.exit_code == 0
        assert "(not set)" in result.stdout


class TestConfigSet:
    def test_set_creates_file(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        result = runner.invoke(
            app, ["config", "set", "spotify.client_id", "my_id", *_config_flag(cfg)]
        )
        assert result.exit_code == 0
        assert cfg.exists()
        content = cfg.read_text()
        assert "my_id" in content

    def test_set_updates_existing_key(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        cfg.write_text('[spotify]\nclient_id = "old"\n')
        runner.invoke(
            app, ["config", "set", "spotify.client_id", "new_id", *_config_flag(cfg)]
        )
        from yotofy.config import get_config_value

        assert get_config_value(cfg, "spotify.client_id") == "new_id"

    def test_set_preserves_other_keys(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        cfg.write_text('[spotify]\nclient_id = "sp"\nclient_secret = "secret"\n')
        runner.invoke(
            app, ["config", "set", "yoto.client_id", "yo", *_config_flag(cfg)]
        )
        from yotofy.config import get_config_value

        assert get_config_value(cfg, "spotify.client_id") == "sp"
        assert get_config_value(cfg, "yoto.client_id") == "yo"

    def test_set_unknown_key_exits_nonzero(self, tmp_path: Path) -> None:
        cfg = tmp_path / "config.toml"
        result = runner.invoke(
            app, ["config", "set", "bad.key", "val", *_config_flag(cfg)]
        )
        assert result.exit_code != 0

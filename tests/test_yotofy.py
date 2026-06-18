"""Tests for yotofy."""

from typer.testing import CliRunner

from yotofy import __version__
from yotofy.cli import app

runner = CliRunner()


def test_version() -> None:
    """Test that version is defined."""
    assert __version__ is not None
    assert isinstance(__version__, str)


def test_cli_version() -> None:
    """Test CLI version command."""
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_cli_help() -> None:
    """Top-level --help exits cleanly and mentions the three commands."""
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "login" in result.stdout
    assert "export" in result.stdout
    assert "status" in result.stdout


def test_cli_export_requires_argument() -> None:
    """export without a playlist name should fail with a usage error."""
    result = runner.invoke(app, ["export"])
    assert result.exit_code != 0


def test_cli_export_unknown_source(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """export with an unknown --source should exit with an error."""
    config = tmp_path / "config.toml"
    config.write_text("")
    result = runner.invoke(
        app, ["export", "My Playlist", "--source", "bogus", "--config", str(config)]
    )
    assert result.exit_code != 0

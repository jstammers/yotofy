"""Command-line interface for yotofy."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from yotofy import __version__

app = typer.Typer(
    name="yotofy",
    help="Export a Spotify playlist to your Yoto account.",
    add_completion=False,
)

config_app = typer.Typer(name="config", help="Get, set, or edit yotofy configuration.")
app.add_typer(config_app)


def version_callback(value: bool) -> None:
    if value:
        typer.echo(f"yotofy version: {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            "-v",
            help="Show version and exit.",
            callback=version_callback,
            is_eager=True,
        ),
    ] = None,
) -> None:
    """Export a Spotify playlist to your Yoto account."""


@app.command()
def login(
    config: Annotated[
        Path | None,
        typer.Option("--config", help="Path to config.toml", envvar="YOTOFY_CONFIG"),
    ] = None,
) -> None:
    """Authenticate with your Yoto account using the device authorization flow."""
    from yotofy.config import Settings
    from yotofy.yoto import auth

    settings = Settings.load(config)
    if not settings.yoto.client_id:
        typer.echo(
            "Error: yoto.client_id is not set. "
            "Add it to your config.toml or set YOTOFY_YOTO__CLIENT_ID.",
            err=True,
        )
        raise typer.Exit(1)
    auth.login(settings.yoto.client_id, settings.token_cache_path)


@app.command()
def export(
    playlist_name: Annotated[
        str, typer.Argument(help="Name of the Spotify playlist to export.")
    ],
    source: Annotated[
        str,
        typer.Option("--source", help="Audio source backend: 'spotdl' or 'local'."),
    ] = "spotdl",
    from_folder: Annotated[
        Path | None,
        typer.Option(
            "--from-folder",
            help="Path to local audio folder (required for --source local).",
        ),
    ] = None,
    workdir: Annotated[
        Path | None,
        typer.Option("--workdir", help="Working directory for downloaded audio files."),
    ] = None,
    config: Annotated[
        Path | None,
        typer.Option("--config", help="Path to config.toml", envvar="YOTOFY_CONFIG"),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run", help="Fetch and list tracks without downloading or uploading."
        ),
    ] = False,
) -> None:
    """Export a Spotify playlist to a new Yoto MYO playlist."""
    import asyncio

    from yotofy.config import Settings
    from yotofy.pipeline import export_playlist
    from yotofy.yoto import auth
    from yotofy.yoto.client import YotoClient

    settings = Settings.load(config)
    audio_source = _build_source(source, from_folder, settings)

    def token_provider() -> str:
        return auth.get_token(settings.yoto.client_id, settings.token_cache_path)

    yoto_client = YotoClient(token_provider)
    work = workdir or (settings.data_dir / "downloads")
    asyncio.run(
        export_playlist(playlist_name, audio_source, yoto_client, work, dry_run=dry_run)
    )


@app.command()
def status(
    config: Annotated[
        Path | None,
        typer.Option("--config", help="Path to config.toml", envvar="YOTOFY_CONFIG"),
    ] = None,
) -> None:
    """Show current configuration and authentication status."""
    import json
    import time

    from yotofy.config import Settings

    settings = Settings.load(config)

    typer.echo(f"Config data dir:     {settings.data_dir}")
    typer.echo(f"Token cache:         {settings.token_cache_path}")
    typer.echo(
        f"Spotify client_id:   {'set' if settings.spotify.client_id else 'NOT SET'}"
    )
    typer.echo(
        f"Yoto client_id:      {'set' if settings.yoto.client_id else 'NOT SET'}"
    )

    if settings.token_cache_path.exists():
        tokens = json.loads(settings.token_cache_path.read_text())
        remaining = int(tokens.get("expires_at", 0) - time.time())
        if remaining > 0:
            typer.echo(f"Yoto token:          valid ({remaining}s remaining)")
        else:
            typer.echo("Yoto token:          EXPIRED (run `yotofy login`)")
    else:
        typer.echo("Yoto token:          not found (run `yotofy login`)")


@config_app.command("get")
def config_get(
    key: Annotated[
        str | None,
        typer.Argument(
            help="Config key to read, e.g. 'spotify.client_id'. Omit to show all."
        ),
    ] = None,
    config: Annotated[
        Path | None,
        typer.Option("--config", help="Path to config.toml", envvar="YOTOFY_CONFIG"),
    ] = None,
    show_secrets: Annotated[
        bool,
        typer.Option("--show-secrets", help="Print secret values in plain text."),
    ] = False,
) -> None:
    """Print one or all config values from the TOML file."""
    from yotofy.config import (
        _SECRET_KEYS,
        KNOWN_KEYS,
        get_config_value,
        get_default_config_path,
    )

    path = config or get_default_config_path()

    if key:
        try:
            value = get_config_value(path, key)
        except ValueError as e:
            typer.echo(f"Error: {e}", err=True)
            raise typer.Exit(1) from e
        if value is None:
            typer.echo(f"{key} = (not set)")
        elif key in _SECRET_KEYS and not show_secrets:
            typer.echo(f"{key} = ***")
        else:
            typer.echo(f"{key} = {value}")
    else:
        for k in KNOWN_KEYS:
            value = get_config_value(path, k)
            if value is None:
                typer.echo(f"{k} = (not set)")
            elif k in _SECRET_KEYS and not show_secrets:
                typer.echo(f"{k} = ***")
            else:
                typer.echo(f"{k} = {value}")


@config_app.command("set")
def config_set(
    key: Annotated[str, typer.Argument(help="Config key, e.g. 'spotify.client_id'.")],
    value: Annotated[str, typer.Argument(help="Value to write.")],
    config: Annotated[
        Path | None,
        typer.Option("--config", help="Path to config.toml", envvar="YOTOFY_CONFIG"),
    ] = None,
) -> None:
    """Write a value to the config file, creating it if needed."""
    from yotofy.config import get_default_config_path, set_config_value

    path = config or get_default_config_path()
    try:
        set_config_value(path, key, value)
    except ValueError as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"Set {key} in {path}")


@config_app.command("edit")
def config_edit(
    config: Annotated[
        Path | None,
        typer.Option("--config", help="Path to config.toml", envvar="YOTOFY_CONFIG"),
    ] = None,
) -> None:
    """Open the config file in your $EDITOR (creates it from the template if absent)."""
    import shutil

    from yotofy.config import get_default_config_path

    path = config or get_default_config_path()

    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        example = Path(__file__).parents[3] / "config.example.toml"
        if example.exists():
            shutil.copy(example, path)
        else:
            path.write_text(
                '[spotify]\nclient_id = ""\nclient_secret = ""\n\n'
                '[yoto]\nclient_id = ""\n'
            )
        typer.echo(f"Created {path}")

    typer.launch(str(path))


def _build_source(source: str, from_folder: Path | None, settings):  # type: ignore[no-untyped-def]
    if source == "local":
        from yotofy.sources.local_source import LocalSource

        if from_folder is None:
            typer.echo(
                "Error: --from-folder is required when using --source local.", err=True
            )
            raise typer.Exit(1)
        return LocalSource(from_folder)

    if source == "spotdl":
        from yotofy.sources.spotdl_source import SpotDLSource

        client_id = settings.spotify.client_id
        client_secret = settings.spotify.client_secret.get_secret_value()
        if not client_id or not client_secret:
            typer.echo(
                "Error: spotify.client_id and spotify.client_secret are required "
                "for spotdl source.\nSet them in config.toml or via "
                "YOTOFY_SPOTIFY__CLIENT_ID / YOTOFY_SPOTIFY__CLIENT_SECRET.",
                err=True,
            )
            raise typer.Exit(1)
        return SpotDLSource(client_id, client_secret)

    typer.echo(
        f"Error: unknown source '{source}'. Choose 'spotdl' or 'local'.", err=True
    )
    raise typer.Exit(1)


if __name__ == "__main__":
    app()

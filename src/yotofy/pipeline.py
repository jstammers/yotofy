"""Orchestration layer: fetch → download → upload → create Yoto content."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

if TYPE_CHECKING:
    from pathlib import Path

    from yotofy.models import DownloadedTrack, Playlist
    from yotofy.sources.base import AudioSource
    from yotofy.yoto.client import TranscodeResult


class YotoClientProtocol(Protocol):
    async def upload_audio(self, path: Path) -> TranscodeResult: ...
    async def create_content(
        self, title: str, results: list[TranscodeResult], cover_sha: str | None = None
    ) -> str: ...
    async def upload_cover_image(self, image_url: str) -> str | None: ...


_console = Console()


async def export_playlist(
    name: str,
    source: AudioSource,
    yoto_client: YotoClientProtocol,
    workdir: Path,
    *,
    dry_run: bool = False,
) -> str | None:
    """Run the full export pipeline.

    Returns the Yoto content id on success, or None when dry_run=True.
    """
    workdir.mkdir(parents=True, exist_ok=True)

    _console.print(f"[bold]Fetching playlist:[/bold] {name}")
    playlist: Playlist = source.fetch_playlist(name)
    _console.print(f"Found [green]{len(playlist.tracks)}[/green] tracks.")

    for track in playlist.tracks:
        _console.print(f"  • {track.title} — {track.artist}")

    if dry_run:
        _console.print("[yellow]Dry run — skipping download and upload.[/yellow]")
        return None

    _console.print("\n[bold]Downloading audio…[/bold]")
    downloaded: list[DownloadedTrack] = source.download(playlist, workdir)
    _console.print(f"Downloaded {len(downloaded)} files.")

    results: list[TranscodeResult] = []
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=_console,
        transient=True,
    ) as progress:
        task = progress.add_task("Uploading…", total=len(downloaded))
        for dt in downloaded:
            progress.update(task, description=f"Uploading {dt.path.name}…")
            result = await yoto_client.upload_audio(dt.path)
            result.track = dt
            results.append(result)
            progress.advance(task)

    _console.print(f"[green]Uploaded {len(results)} tracks.[/green]")

    cover_sha: str | None = None
    if playlist.cover_url:
        _console.print("Uploading cover image…")
        cover_sha = await yoto_client.upload_cover_image(playlist.cover_url)

    _console.print("[bold]Creating Yoto playlist…[/bold]")
    content_id = await yoto_client.create_content(playlist.name, results, cover_sha)
    _console.print(f"[green]Done![/green] Content id: [bold]{content_id}[/bold]")
    return content_id

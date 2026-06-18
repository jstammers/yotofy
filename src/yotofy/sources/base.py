"""AudioSource protocol and DownloadedTrack result type."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from pathlib import Path

    from yotofy.models import DownloadedTrack, Playlist


class AudioSource(Protocol):
    def fetch_playlist(self, name: str) -> Playlist:
        """Resolve a playlist by name and return its metadata."""
        ...

    def download(self, playlist: Playlist, dest: Path) -> list[DownloadedTrack]:
        """Download audio files for every track into *dest*."""
        ...

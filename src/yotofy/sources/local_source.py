"""Local-folder AudioSource: wraps existing audio files without any download."""

from __future__ import annotations

from typing import TYPE_CHECKING

from yotofy.models import DownloadedTrack, Playlist, Track

if TYPE_CHECKING:
    from pathlib import Path

_AUDIO_EXTENSIONS = {".mp3", ".flac", ".m4a", ".ogg", ".wav", ".aac"}


class LocalSource:
    """Maps a local folder of audio files into DownloadedTrack objects.

    fetch_playlist() returns a Playlist whose track titles are derived from filenames.
    download() is a no-op — files are already present.
    """

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def fetch_playlist(self, name: str) -> Playlist:
        """Build a Playlist from the audio files in *self._folder*."""
        audio_files = sorted(
            f for f in self._folder.iterdir() if f.suffix.lower() in _AUDIO_EXTENSIONS
        )
        if not audio_files:
            raise ValueError(f"No audio files found in {self._folder}")

        tracks = [Track(title=f.stem, artist="") for f in audio_files]
        return Playlist(name=name, tracks=tracks)

    def download(self, playlist: Playlist, dest: Path) -> list[DownloadedTrack]:  # noqa: ARG002
        """Return DownloadedTrack wrappers for the existing files (no copying)."""
        audio_files = sorted(
            f for f in self._folder.iterdir() if f.suffix.lower() in _AUDIO_EXTENSIONS
        )
        return [
            DownloadedTrack(
                path=f,
                track=Track(title=f.stem, artist=""),
            )
            for f in audio_files
        ]

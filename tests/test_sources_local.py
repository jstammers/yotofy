"""Tests for LocalSource: maps a folder of audio files to DownloadedTrack objects."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

import pytest

from yotofy.sources.local_source import LocalSource


def _write_audio_files(folder: Path, names: list[str]) -> list[Path]:
    files = []
    for name in names:
        f = folder / name
        f.write_bytes(b"\x00")
        files.append(f)
    return files


def test_fetch_playlist_returns_tracks_for_each_file(tmp_path: Path) -> None:
    _write_audio_files(tmp_path, ["song_a.mp3", "song_b.flac", "song_c.m4a"])
    source = LocalSource(tmp_path)
    playlist = source.fetch_playlist("My Playlist")

    assert playlist.name == "My Playlist"
    assert len(playlist.tracks) == 3
    titles = {t.title for t in playlist.tracks}
    assert titles == {"song_a", "song_b", "song_c"}


def test_fetch_playlist_ignores_non_audio_files(tmp_path: Path) -> None:
    _write_audio_files(tmp_path, ["track.mp3", "cover.jpg", "notes.txt"])
    source = LocalSource(tmp_path)
    playlist = source.fetch_playlist("P")

    assert len(playlist.tracks) == 1
    assert playlist.tracks[0].title == "track"


def test_fetch_playlist_raises_on_empty_folder(tmp_path: Path) -> None:
    source = LocalSource(tmp_path)
    with pytest.raises(ValueError, match="No audio files found"):
        source.fetch_playlist("Empty")


def test_download_returns_downloaded_tracks(tmp_path: Path) -> None:
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    _write_audio_files(audio_dir, ["a.mp3", "b.mp3"])
    source = LocalSource(audio_dir)

    from yotofy.models import Playlist

    playlist = Playlist(name="Test")
    downloaded = source.download(playlist, tmp_path / "dest")

    assert len(downloaded) == 2
    paths = {dt.path.name for dt in downloaded}
    assert paths == {"a.mp3", "b.mp3"}

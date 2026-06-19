"""Tests for export_playlist pipeline orchestration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

from yotofy.models import DownloadedTrack, Playlist, Track
from yotofy.pipeline import export_playlist
from yotofy.yoto.client import TranscodeResult


def _make_playlist(n: int = 2) -> Playlist:
    tracks = [Track(title=f"Track {i}", artist=f"Artist {i}") for i in range(n)]
    return Playlist(name="Test Playlist", tracks=tracks)


def _make_downloaded(tmp_path: Path, n: int = 2) -> list[DownloadedTrack]:
    files = []
    for i in range(n):
        f = tmp_path / f"track_{i}.mp3"
        f.write_bytes(b"\x00")
        files.append(
            DownloadedTrack(
                path=f, track=Track(title=f"Track {i}", artist=f"Artist {i}")
            )
        )
    return files


class FakeSource:
    def __init__(self, playlist: Playlist, downloaded: list[DownloadedTrack]) -> None:
        self._playlist = playlist
        self._downloaded = downloaded

    def fetch_playlist(self, name: str) -> Playlist:
        return self._playlist

    def download(self, playlist: Playlist, dest: Path) -> list[DownloadedTrack]:
        return self._downloaded


class FakeYotoClient:
    def __init__(self) -> None:
        self.uploaded: list[Path] = []
        self.created: list[dict[str, Any]] = []

    async def upload_audio(self, path: Path) -> TranscodeResult:
        self.uploaded.append(path)
        return TranscodeResult(
            sha256=f"sha_{path.stem}",
            duration_ms=1000,
            file_size=100,
            format="aac",
            channels="stereo",
            track=None,
        )

    async def create_content(
        self, title: str, results: list[TranscodeResult], cover_sha: str | None = None
    ) -> str:
        self.created.append(
            {"title": title, "results": results, "cover_sha": cover_sha}
        )
        return "content-id-1"

    async def upload_cover_image(self, image_url: str) -> str | None:
        return None


async def test_dry_run_skips_upload(tmp_path: Path) -> None:
    playlist = _make_playlist(3)
    source = FakeSource(playlist, [])
    yoto = FakeYotoClient()

    result = await export_playlist(
        "Test Playlist", source, yoto, tmp_path, dry_run=True
    )

    assert result is None
    assert yoto.uploaded == []
    assert yoto.created == []


async def test_full_pipeline_uploads_and_creates(tmp_path: Path) -> None:
    playlist = _make_playlist(2)
    downloaded = _make_downloaded(tmp_path, 2)
    source = FakeSource(playlist, downloaded)
    yoto = FakeYotoClient()

    content_id = await export_playlist("Test Playlist", source, yoto, tmp_path)

    assert content_id == "content-id-1"
    assert len(yoto.uploaded) == 2
    assert len(yoto.created) == 1
    assert yoto.created[0]["title"] == "Test Playlist"
    assert len(yoto.created[0]["results"]) == 2


async def test_pipeline_passes_sha_to_content(tmp_path: Path) -> None:
    playlist = _make_playlist(1)
    downloaded = _make_downloaded(tmp_path, 1)
    source = FakeSource(playlist, downloaded)
    yoto = FakeYotoClient()

    await export_playlist("Test Playlist", source, yoto, tmp_path)

    results = yoto.created[0]["results"]
    assert results[0].sha256 == f"sha_{downloaded[0].path.stem}"

"""Tests for YotoClient: upload URL → PUT → transcode poll → POST /content."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from yotofy.yoto.client import TranscodeResult, YotoClient
from yotofy.yoto.errors import YotoAPIError, YotoTranscodeTimeout

if TYPE_CHECKING:
    from pathlib import Path


def _resp(status_code: int, json_data: dict | None = None, text: str = "") -> MagicMock:
    m = MagicMock(status_code=status_code, text=text)
    if json_data is not None:
        m.json.return_value = json_data
    return m


@pytest.fixture()
def client() -> YotoClient:
    return YotoClient(token_provider=lambda: "test-token")


@pytest.fixture()
def audio_file(tmp_path: Path) -> Path:
    f = tmp_path / "track.mp3"
    f.write_bytes(b"\xff\xfb" + b"\x00" * 100)
    return f


class TestUploadAudio:
    async def test_successful_upload(
        self, client: YotoClient, audio_file: Path
    ) -> None:
        upload_json = {
            "upload": {"uploadUrl": "https://s3.example.com/put", "uploadId": "uid-123"}
        }
        transcode_json = {
            "transcode": {
                "transcodedSha256": "abc123",
                "transcodedInfo": {
                    "duration": 180000,
                    "fileSize": 5000000,
                    "format": "aac",
                    "channels": "stereo",
                },
            }
        }
        get_responses = [
            _resp(200, upload_json),  # get upload URL
            _resp(200, {"transcode": {}}),  # poll — not ready
            _resp(200, transcode_json),  # poll — ready
        ]
        get_iter = iter(get_responses)

        m = AsyncMock()
        m.__aenter__ = AsyncMock(return_value=m)
        m.__aexit__ = AsyncMock(return_value=False)
        m.get = AsyncMock(side_effect=lambda *_, **__: next(get_iter))
        m.put = AsyncMock(return_value=_resp(200))

        with (
            patch("yotofy.yoto.client.httpx.AsyncClient", return_value=m),
            patch("yotofy.yoto.client.asyncio.sleep"),
        ):
            result = await client.upload_audio(audio_file)

        assert result.sha256 == "abc123"
        assert result.duration_ms == 180000
        assert result.format == "aac"

    async def test_transcode_timeout(
        self, client: YotoClient, audio_file: Path
    ) -> None:
        upload_json = {
            "upload": {"uploadUrl": "https://s3.example.com/put", "uploadId": "uid-1"}
        }
        not_ready = _resp(200, {"transcode": {}})
        get_responses = [_resp(200, upload_json)] + [not_ready] * 110
        get_iter = iter(get_responses)

        m = AsyncMock()
        m.__aenter__ = AsyncMock(return_value=m)
        m.__aexit__ = AsyncMock(return_value=False)
        m.get = AsyncMock(side_effect=lambda *_, **__: next(get_iter))
        m.put = AsyncMock(return_value=_resp(200))

        with (
            patch("yotofy.yoto.client.httpx.AsyncClient", return_value=m),
            patch("yotofy.yoto.client.asyncio.sleep"),
            patch("yotofy.yoto.client._TRANSCODE_MAX_ATTEMPTS", 2),
            pytest.raises(YotoTranscodeTimeout),
        ):
            await client.upload_audio(audio_file)

    async def test_api_error_on_upload_url(
        self, client: YotoClient, audio_file: Path
    ) -> None:
        m = AsyncMock()
        m.__aenter__ = AsyncMock(return_value=m)
        m.__aexit__ = AsyncMock(return_value=False)
        m.get = AsyncMock(return_value=_resp(401, text="Unauthorized"))

        with (
            patch("yotofy.yoto.client.httpx.AsyncClient", return_value=m),
            pytest.raises(YotoAPIError) as exc_info,
        ):
            await client.upload_audio(audio_file)
        assert exc_info.value.status_code == 401


class TestCreateContent:
    async def test_chapter_per_track(self, client: YotoClient) -> None:
        results = [
            TranscodeResult(
                sha256="sha_a",
                duration_ms=120000,
                file_size=1000,
                format="aac",
                channels="stereo",
                track=None,
            ),
            TranscodeResult(
                sha256="sha_b",
                duration_ms=180000,
                file_size=2000,
                format="aac",
                channels="stereo",
                track=None,
            ),
        ]

        captured: dict = {}

        post_resp = _resp(200, {"contentId": "cid-42"})

        async def post_side(url: str, json=None, **kwargs):  # type: ignore[no-untyped-def]
            captured["body"] = json
            return post_resp

        m = AsyncMock()
        m.__aenter__ = AsyncMock(return_value=m)
        m.__aexit__ = AsyncMock(return_value=False)
        m.post = AsyncMock(side_effect=post_side)

        with patch("yotofy.yoto.client.httpx.AsyncClient", return_value=m):
            content_id = await client.create_content("My Playlist", results)

        assert content_id == "cid-42"
        body = captured["body"]
        assert body["title"] == "My Playlist"
        chapters = body["content"]["chapters"]
        assert len(chapters) == 2
        assert chapters[0]["tracks"][0]["trackUrl"] == "yoto:#sha_a"
        assert chapters[1]["tracks"][0]["trackUrl"] == "yoto:#sha_b"
        assert "metadata" in body
        assert body["metadata"]["media"]["duration"] == 300000

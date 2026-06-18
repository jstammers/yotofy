"""Tests for YotoClient: upload URL → PUT → transcode poll → POST /content."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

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
    def test_successful_upload(self, client: YotoClient, audio_file: Path) -> None:
        upload_json = {
            "upload": {"uploadUrl": "https://s3.example.com/put", "uploadId": "uid-123"}
        }
        transcode_json = {
            "transcodedSha256": "abc123",
            "duration": 180000,
            "fileSize": 5000000,
            "format": "mp3",
            "channels": 2,
        }
        get_responses = [
            _resp(200, upload_json),  # get upload URL
            _resp(200, {}),  # poll — not ready
            _resp(200, transcode_json),  # poll — ready
        ]
        get_iter = iter(get_responses)

        m = MagicMock()
        m.__enter__ = lambda s: s
        m.__exit__ = MagicMock(return_value=False)
        m.get = MagicMock(side_effect=lambda *_, **__: next(get_iter))
        m.put = MagicMock(return_value=_resp(200))

        with (
            patch("yotofy.yoto.client.httpx.Client", return_value=m),
            patch("yotofy.yoto.client.time.sleep"),
        ):
            result = client.upload_audio(audio_file)

        assert result.sha256 == "abc123"
        assert result.duration_ms == 180000
        assert result.format == "mp3"

    def test_transcode_timeout(self, client: YotoClient, audio_file: Path) -> None:
        upload_json = {
            "upload": {"uploadUrl": "https://s3.example.com/put", "uploadId": "uid-1"}
        }
        upload_url_resp = _resp(200, upload_json)
        not_ready = _resp(200, {})
        get_responses = [upload_url_resp, not_ready, not_ready] + [not_ready] * 100
        get_iter = iter(get_responses)

        m = MagicMock()
        m.__enter__ = lambda s: s
        m.__exit__ = MagicMock(return_value=False)
        m.get = MagicMock(side_effect=lambda *_, **__: next(get_iter))
        m.put = MagicMock(return_value=_resp(200))

        with (
            patch("yotofy.yoto.client.httpx.Client", return_value=m),
            patch("yotofy.yoto.client.time.sleep"),
            patch("yotofy.yoto.client._TRANSCODE_MAX_ATTEMPTS", 2),
            pytest.raises(YotoTranscodeTimeout),
        ):
            client.upload_audio(audio_file)

    def test_api_error_on_upload_url(
        self, client: YotoClient, audio_file: Path
    ) -> None:
        m = MagicMock()
        m.__enter__ = lambda s: s
        m.__exit__ = MagicMock(return_value=False)
        m.get = MagicMock(return_value=_resp(401, text="Unauthorized"))

        with (
            patch("yotofy.yoto.client.httpx.Client", return_value=m),
            pytest.raises(YotoAPIError) as exc_info,
        ):
            client.upload_audio(audio_file)
        assert exc_info.value.status_code == 401


class TestCreateContent:
    def test_chapter_per_track(self, client: YotoClient) -> None:
        results = [
            TranscodeResult(
                sha256="sha_a",
                duration_ms=120000,
                file_size=1000,
                format="mp3",
                channels=2,
                track=None,
            ),
            TranscodeResult(
                sha256="sha_b",
                duration_ms=180000,
                file_size=2000,
                format="mp3",
                channels=2,
                track=None,
            ),
        ]

        captured: dict = {}

        post_resp = _resp(200, {"contentId": "cid-42"})

        def post_side(url: str, json=None, **kwargs):  # type: ignore[no-untyped-def]
            captured["body"] = json
            return post_resp

        m = MagicMock()
        m.__enter__ = lambda s: s
        m.__exit__ = MagicMock(return_value=False)
        m.post = MagicMock(side_effect=post_side)

        with patch("yotofy.yoto.client.httpx.Client", return_value=m):
            content_id = client.create_content("My Playlist", results)

        assert content_id == "cid-42"
        body = captured["body"]
        assert body["title"] == "My Playlist"
        assert len(body["chapters"]) == 2
        assert body["chapters"][0]["tracks"][0]["trackUrl"] == "yoto:#sha_a"
        assert body["chapters"][1]["tracks"][0]["trackUrl"] == "yoto:#sha_b"

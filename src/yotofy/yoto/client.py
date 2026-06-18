"""Yoto REST API client: upload, transcode-poll, and content creation."""

from __future__ import annotations

import mimetypes
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

import httpx

from yotofy.yoto.errors import YotoAPIError, YotoTranscodeTimeout, YotoUploadError

_API_BASE = "https://api.yotoplay.com"
_UPLOAD_URL_ENDPOINT = f"{_API_BASE}/media/transcode/audio/uploadUrl"
_TRANSCODE_STATUS_ENDPOINT = f"{_API_BASE}/media/upload/{{upload_id}}/transcoded"
_CONTENT_ENDPOINT = f"{_API_BASE}/content"
_COVER_UPLOAD_ENDPOINT = f"{_API_BASE}/media/upload/image"

_TRANSCODE_POLL_DELAY = 0.5  # seconds
_TRANSCODE_MAX_ATTEMPTS = 60


@dataclass
class TranscodeResult:
    sha256: str
    duration_ms: int
    file_size: int
    format: str
    channels: int
    track: Any  # DownloadedTrack kept loosely typed to avoid circular import


class YotoClient:
    def __init__(self, token_provider: Callable[[], str]) -> None:
        self._token = token_provider

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token()}"}

    def upload_audio(self, path: Path) -> TranscodeResult:
        """Upload a local audio file and wait for Yoto to transcode it."""
        # Step 1: get upload URL
        with httpx.Client() as client:
            resp = client.get(_UPLOAD_URL_ENDPOINT, headers=self._headers())
        _raise_for_status(resp)
        upload_info = resp.json()["upload"]
        upload_url: str = upload_info["uploadUrl"]
        upload_id: str = upload_info["uploadId"]

        # Step 2: PUT the audio bytes
        content_type = mimetypes.guess_type(path.name)[0] or "audio/mpeg"
        audio_bytes = path.read_bytes()
        with httpx.Client() as client:
            put_resp = client.put(
                upload_url,
                content=audio_bytes,
                headers={"Content-Type": content_type},
            )
        if put_resp.status_code not in (200, 204):
            raise YotoUploadError(
                f"Audio PUT failed ({put_resp.status_code}): {put_resp.text}"
            )

        # Step 3: poll for transcoding completion
        status_url = _TRANSCODE_STATUS_ENDPOINT.format(upload_id=upload_id)
        for _ in range(_TRANSCODE_MAX_ATTEMPTS):
            time.sleep(_TRANSCODE_POLL_DELAY)
            with httpx.Client() as client:
                poll = client.get(
                    f"{status_url}?loudnorm=false", headers=self._headers()
                )
            _raise_for_status(poll)
            data = poll.json()
            if "transcodedSha256" in data:
                return TranscodeResult(
                    sha256=data["transcodedSha256"],
                    duration_ms=int(data.get("duration", 0)),
                    file_size=int(data.get("fileSize", 0)),
                    format=data.get("format", ""),
                    channels=int(data.get("channels", 1)),
                    track=None,
                )

        raise YotoTranscodeTimeout(f"Transcoding timed out for upload {upload_id}")

    def create_content(
        self,
        title: str,
        results: list[TranscodeResult],
        cover_sha: str | None = None,
    ) -> str:
        """Create a MYO playlist content item and return the content id."""
        chapters = []
        for i, result in enumerate(results):
            track_meta = result.track
            display_title = (
                f"{track_meta.track.title} — {track_meta.track.artist}"
                if track_meta
                else f"Track {i + 1}"
            )
            chapters.append(
                {
                    "title": display_title,
                    "tracks": [
                        {
                            "trackUrl": f"yoto:#{result.sha256}",
                            "duration": result.duration_ms,
                            "fileSize": result.file_size,
                            "format": result.format,
                            "channels": result.channels,
                        }
                    ],
                }
            )

        body: dict[str, Any] = {"title": title, "chapters": chapters}
        if cover_sha:
            body["coverArtSha256"] = cover_sha

        with httpx.Client() as client:
            resp = client.post(
                _CONTENT_ENDPOINT,
                json=body,
                headers=self._headers(),
            )
        _raise_for_status(resp)
        return str(resp.json().get("contentId", ""))

    def upload_cover_image(self, image_url: str) -> str | None:
        """Download a cover image URL and upload it to Yoto, returning its sha256."""
        try:
            with httpx.Client(follow_redirects=True) as client:
                img_resp = client.get(image_url)
            if img_resp.status_code != 200:
                return None
            content_type = img_resp.headers.get("content-type", "image/jpeg")
            with httpx.Client() as client:
                up = client.post(
                    _COVER_UPLOAD_ENDPOINT,
                    content=img_resp.content,
                    headers={**self._headers(), "Content-Type": content_type},
                )
            if up.status_code in (200, 201):
                return up.json().get("sha256")
        except Exception:
            pass
        return None


def _raise_for_status(resp: httpx.Response) -> None:
    if resp.status_code >= 400:
        raise YotoAPIError(resp.status_code, resp.text)

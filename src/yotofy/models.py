"""Shared data models for tracks and playlists."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass
class Track:
    title: str
    artist: str
    album: str = ""
    duration_ms: int = 0
    cover_url: str = ""
    spotify_id: str = ""


@dataclass
class Playlist:
    name: str
    tracks: list[Track] = field(default_factory=list)
    cover_url: str = ""
    spotify_url: str = ""


@dataclass
class DownloadedTrack:
    path: Path
    track: Track

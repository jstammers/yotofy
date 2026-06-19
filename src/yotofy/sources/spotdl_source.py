"""spotDL-backed AudioSource: fetches Spotify metadata, downloads from YouTube Music."""

from __future__ import annotations

import os
import subprocess
import sys
from typing import TYPE_CHECKING

from yotofy.models import DownloadedTrack, Playlist, Track

if TYPE_CHECKING:
    from pathlib import Path


class SpotDLSource:
    """Downloads audio via spotDL (requires Spotify API credentials in env)."""

    def __init__(self, spotify_client_id: str, spotify_client_secret: str) -> None:
        self._client_id = spotify_client_id
        self._client_secret = spotify_client_secret

    def fetch_playlist(self, name: str) -> Playlist:
        """Search the authenticated user's Spotify library for a playlist by name.

        Returns a Playlist with track metadata (no audio downloaded yet).
        Raises ValueError when no matching playlist is found.
        """
        sp = self._spotipy_client()
        results = sp.current_user_playlists(limit=50)
        while results:
            for item in results["items"]:
                if item["name"].lower() == name.lower():
                    return self._load_playlist(sp, item)
            results = sp.next(results) if results["next"] else None

        raise ValueError(f"Playlist '{name}' not found in your Spotify library.")

    def download(self, playlist: Playlist, dest: Path) -> list[DownloadedTrack]:
        """Download audio for every track in *playlist* into *dest* using spotDL."""
        dest.mkdir(parents=True, exist_ok=True)

        playlist_url = playlist.spotify_url or None
        if not playlist_url:
            raise RuntimeError(
                "Playlist has no Spotify URL attached. Use fetch_playlist() first."
            )

        cmd = [
            sys.executable,
            "-m",
            "spotdl",
            "--client-id",
            self._client_id,
            "--client-secret",
            self._client_secret,
            "download",
            playlist_url,
            "--output",
            str(dest),
            "--format",
            "mp3",
            "--overwrite",
            "skip",
        ]
        env = {
            **os.environ,
            "SPOTIPY_CLIENT_ID": self._client_id,
            "SPOTIPY_CLIENT_SECRET": self._client_secret,
        }
        result = subprocess.run(cmd, check=False, env=env)
        if result.returncode != 0:
            raise RuntimeError(f"spotDL exited with code {result.returncode}")

        audio_files = sorted(dest.glob("**/*.mp3")) + sorted(dest.glob("**/*.flac"))
        return [
            DownloadedTrack(path=f, track=Track(title=f.stem, artist=""))
            for f in audio_files
        ]

    def _spotipy_client(self):  # type: ignore[return]
        try:
            import spotipy
            from spotipy.oauth2 import SpotifyOAuth
        except ImportError as e:
            raise ImportError("spotipy is required: pip install spotdl") from e

        return spotipy.Spotify(
            auth_manager=SpotifyOAuth(
                client_id=self._client_id,
                client_secret=self._client_secret,
                redirect_uri="http://127.0.0.1:8080/callback",
                scope="playlist-read-private playlist-read-collaborative",
            )
        )

    def _load_playlist(self, sp, item: dict) -> Playlist:  # type: ignore[return]
        playlist = Playlist(
            name=item["name"],
            cover_url=(item["images"][0]["url"] if item.get("images") else ""),
        )
        playlist.spotify_url = item["external_urls"]["spotify"]

        tracks_resp = sp.playlist_tracks(item["id"])
        while tracks_resp:
            for entry in tracks_resp["items"]:
                t = entry.get("track")
                if not t:
                    continue
                playlist.tracks.append(
                    Track(
                        title=t["name"],
                        artist=", ".join(a["name"] for a in t["artists"]),
                        album=t["album"]["name"],
                        duration_ms=t["duration_ms"],
                        cover_url=(
                            t["album"]["images"][0]["url"]
                            if t["album"].get("images")
                            else ""
                        ),
                        spotify_id=t["id"],
                    )
                )
            tracks_resp = sp.next(tracks_resp) if tracks_resp["next"] else None

        return playlist

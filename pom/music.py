"""Turn a pasted music link into something the player knows how to play.

Supported:
- YouTube videos, shorts, live streams and playlists (shown as the visual)
- Spotify tracks, albums, playlists, episodes, shows and artists (embedded player)
- Direct audio files (.mp3, .ogg, .wav, .m4a, ...)
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from urllib.parse import parse_qs, urlparse

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtube-nocookie.com",
    "youtube-nocookie.com",
}
SPOTIFY_TYPES = ("track", "album", "playlist", "episode", "show", "artist")
AUDIO_EXTENSIONS = (".mp3", ".ogg", ".oga", ".wav", ".m4a", ".aac", ".flac", ".opus", ".webm")

_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_SPOTIFY_ID = re.compile(r"^[A-Za-z0-9]{22}$")


@dataclass(frozen=True)
class MusicSource:
    kind: str  # "youtube" | "spotify" | "audio"
    label: str
    video_id: str | None = None
    playlist_id: str | None = None
    start: int = 0
    spotify_uri: str | None = None
    url: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class MusicLinkError(ValueError):
    pass


def _parse_start(value: str | None) -> int:
    """YouTube 't'/'start' values look like '90', '90s' or '1h2m3s'."""
    if not value:
        return 0
    if value.isdigit():
        return int(value)
    match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", value)
    if not match or not any(match.groups()):
        return 0
    h, m, s = (int(g or 0) for g in match.groups())
    return h * 3600 + m * 60 + s


def _youtube(url) -> MusicSource:
    host = url.netloc.lower()
    query = parse_qs(url.query)
    parts = [p for p in url.path.split("/") if p]

    video_id = None
    if host == "youtu.be" and parts:
        video_id = parts[0]
    elif query.get("v"):
        video_id = query["v"][0]
    elif len(parts) >= 2 and parts[0] in {"embed", "shorts", "live", "v"}:
        video_id = parts[1]

    playlist_id = query.get("list", [None])[0]
    start = _parse_start((query.get("t") or query.get("start") or [None])[0])

    if video_id and not _YT_ID.match(video_id):
        video_id = None
    if not video_id and not playlist_id:
        raise MusicLinkError("That YouTube link doesn't point to a video or playlist.")

    label = f"YouTube video {video_id}" if video_id else "YouTube playlist"
    if video_id and playlist_id:
        label = f"YouTube playlist (starting at {video_id})"
    return MusicSource(kind="youtube", label=label, video_id=video_id, playlist_id=playlist_id, start=start)


def _spotify(kind: str, item_id: str) -> MusicSource:
    if kind not in SPOTIFY_TYPES or not _SPOTIFY_ID.match(item_id):
        raise MusicLinkError("That Spotify link isn't a track, album, playlist, episode, show or artist.")
    return MusicSource(kind="spotify", label=f"Spotify {kind}", spotify_uri=f"spotify:{kind}:{item_id}")


def parse_music_link(raw: str) -> MusicSource:
    """Parse a pasted link. Raises MusicLinkError with a friendly message."""
    text = (raw or "").strip()
    if not text:
        raise MusicLinkError("Paste a link first.")

    # spotify:track:ID style URIs
    if text.startswith("spotify:"):
        bits = text.split(":")
        if len(bits) == 3:
            return _spotify(bits[1], bits[2])
        raise MusicLinkError("That Spotify URI isn't one I recognise.")

    if not re.match(r"^https?://", text, re.I):
        text = "https://" + text
    url = urlparse(text)
    host = url.netloc.lower().split(":")[0]

    if host in YOUTUBE_HOSTS:
        return _youtube(url._replace(netloc=host))

    if host in {"open.spotify.com", "play.spotify.com"}:
        parts = [p for p in url.path.split("/") if p]
        if parts and parts[0].startswith("intl-"):
            parts = parts[1:]
        if parts and parts[0] == "embed":
            parts = parts[1:]
        if len(parts) >= 2:
            return _spotify(parts[0], parts[1])
        raise MusicLinkError("That Spotify link doesn't point to a song, album or playlist.")

    if host == "spotify.link":
        raise MusicLinkError(
            "Short spotify.link links can't be read. In Spotify use Share → Copy link to get an open.spotify.com link."
        )

    if url.scheme in {"http", "https"} and url.path.lower().endswith(AUDIO_EXTENSIONS):
        name = url.path.rsplit("/", 1)[-1] or "audio file"
        return MusicSource(kind="audio", label=name, url=text)

    raise MusicLinkError(
        "I couldn't tell what kind of link that is. Use a YouTube or Spotify link, "
        "or a direct link to an audio file ending in .mp3, .ogg, .wav or .m4a."
    )

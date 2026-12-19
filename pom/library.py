"""Your own songs.

Two ways to add them:
1. Put audio files in the repo's `static/music/` folder (they stay forever).
2. Upload in the app's Music box (saved to `static/music/uploads/`; on Streamlit Cloud these
   disappear when the app restarts, so use option 1 for songs you want to keep).

Streamlit serves the `static/` folder at `app/static/...` (enableStaticServing in config.toml).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

MUSIC_DIR = Path(__file__).resolve().parent.parent / "static" / "music"
UPLOAD_DIR = MUSIC_DIR / "uploads"
AUDIO_EXTENSIONS = {".mp3", ".ogg", ".oga", ".wav", ".m4a", ".aac", ".flac", ".opus", ".webm"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


def _url(path: Path, music_dir: Path = MUSIC_DIR) -> str:
    rel = path.relative_to(music_dir.parent).as_posix()
    return f"app/static/{rel}"


def list_songs(music_dir: Path = MUSIC_DIR) -> list[dict]:
    """Every audio file in static/music (including uploads), sorted by name."""
    if not music_dir.is_dir():
        return []
    songs = []
    for path in sorted(music_dir.rglob("*"), key=lambda p: p.name.lower()):
        if path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS:
            songs.append({"name": path.stem.replace("_", " "), "file": path.name, "url": _url(path, music_dir)})
    return songs


def safe_name(filename: str) -> str:
    """Keep only the file's own name, with a tidy stem and a lower-case extension."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    path = Path(name)
    ext = path.suffix.lower() if re.fullmatch(r"\.[A-Za-z0-9]{1,5}", path.suffix) else ""
    stem = path.stem if ext else name
    stem = re.sub(r"[^A-Za-z0-9 _-]+", "", stem).strip().replace(" ", "_")[:60] or "song"
    return stem + ext


def save_upload(filename: str, data: bytes) -> dict:
    """Save an uploaded song and return its library entry."""
    name = safe_name(filename)
    if Path(name).suffix.lower() not in AUDIO_EXTENSIONS:
        raise ValueError("That file isn't an audio file I can play (use .mp3, .m4a, .wav or .ogg).")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("That file is over 50 MB.")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(data).hexdigest()[:8]
    path = UPLOAD_DIR / f"{Path(name).stem}_{digest}{Path(name).suffix.lower()}"
    if not path.exists():
        path.write_bytes(data)
    return {"name": Path(name).stem.replace("_", " "), "file": path.name, "url": _url(path)}


def song_path(url: str, music_dir: Path = MUSIC_DIR) -> Path | None:
    """The file behind a song url, if it's inside the music folder."""
    if not url.startswith("app/static/"):
        return None
    path = (music_dir.parent / url.removeprefix("app/static/")).resolve()
    if not path.is_relative_to(music_dir.resolve()) or not path.is_file():
        return None
    return path


def delete_song(url: str, music_dir: Path = MUSIC_DIR) -> str | None:
    """Delete a song file. Returns its path in the repo (e.g. static/music/x.mp3) if it's a
    committed song (not an upload), so the caller can also remove it from GitHub."""
    path = song_path(url, music_dir)
    if path is None:
        raise ValueError("That song isn't in your music folder any more.")
    in_uploads = path.is_relative_to((music_dir / "uploads").resolve())
    path.unlink()
    if in_uploads:
        return None
    return "static/" + path.relative_to(music_dir.resolve().parent).as_posix()

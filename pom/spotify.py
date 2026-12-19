"""Optional: read what's playing on your Spotify account, to show its album cover.

Read-only: the app only asks Spotify for "what's playing right now" and the list of
your playlists. It can't change your playback, playlists or account. Uses the Authorization Code flow from the Streamlit
server. Needs these secrets (Streamlit Cloud → App settings → Secrets, or
.streamlit/secrets.toml locally; never commit them):

    [spotify]
    client_id = "..."
    client_secret = "..."
    redirect_uri = "https://<your-app>.streamlit.app/"
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import requests

AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API_URL = "https://api.spotify.com/v1"
SCOPES = "user-read-currently-playing playlist-read-private playlist-read-collaborative"
PLAYLIST_SCOPE = "playlist-read-private"
STATE_MAX_AGE = 15 * 60


@dataclass(frozen=True)
class SpotifyConfig:
    client_id: str
    client_secret: str
    redirect_uri: str


class SpotifyError(Exception):
    pass


def load_config(secrets_obj) -> SpotifyConfig | None:
    """Read [spotify] from st.secrets. Returns None if it isn't set up."""
    try:
        section = secrets_obj["spotify"]
        cfg = SpotifyConfig(
            client_id=str(section["client_id"]).strip(),
            client_secret=str(section["client_secret"]).strip(),
            redirect_uri=str(section["redirect_uri"]).strip(),
        )
    except Exception:
        return None
    if not (cfg.client_id and cfg.client_secret and cfg.redirect_uri):
        return None
    return cfg


# --- OAuth state: signed so it survives the redirect without server storage ---

def _sign(cfg: SpotifyConfig, payload: str) -> str:
    digest = hmac.new(cfg.client_secret.encode(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def make_state(cfg: SpotifyConfig, now: float | None = None) -> str:
    payload = f"{int(now if now is not None else time.time())}.{secrets.token_urlsafe(8)}"
    return f"{payload}.{_sign(cfg, payload)}"


def check_state(cfg: SpotifyConfig, state: str, now: float | None = None) -> bool:
    try:
        ts, nonce, sig = state.split(".")
    except (AttributeError, ValueError):
        return False
    if not hmac.compare_digest(sig, _sign(cfg, f"{ts}.{nonce}")):
        return False
    age = (now if now is not None else time.time()) - int(ts)
    return 0 <= age <= STATE_MAX_AGE


def authorize_url(cfg: SpotifyConfig) -> str:
    return AUTH_URL + "?" + urlencode(
        {
            "client_id": cfg.client_id,
            "response_type": "code",
            "redirect_uri": cfg.redirect_uri,
            "scope": SCOPES,
            "state": make_state(cfg),
        }
    )


# --- Tokens ---

def _token_request(cfg: SpotifyConfig, data: dict) -> dict:
    basic = base64.b64encode(f"{cfg.client_id}:{cfg.client_secret}".encode()).decode()
    try:
        resp = requests.post(TOKEN_URL, data=data, headers={"Authorization": f"Basic {basic}"}, timeout=10)
    except requests.RequestException as exc:
        raise SpotifyError(f"Couldn't reach Spotify: {exc}") from exc
    if resp.status_code != 200:
        raise SpotifyError(f"Spotify sign-in failed ({resp.status_code}): {resp.text[:200]}")
    body = resp.json()
    return {
        "access_token": body["access_token"],
        "refresh_token": body.get("refresh_token") or data.get("refresh_token"),
        "expires_at": time.time() + int(body.get("expires_in", 3600)) - 60,
        "scope": body.get("scope", ""),
    }


def exchange_code(cfg: SpotifyConfig, code: str) -> dict:
    return _token_request(cfg, {"grant_type": "authorization_code", "code": code, "redirect_uri": cfg.redirect_uri})


def refresh(cfg: SpotifyConfig, refresh_token: str) -> dict:
    return _token_request(cfg, {"grant_type": "refresh_token", "refresh_token": refresh_token})


def ensure_fresh(cfg: SpotifyConfig, tokens: dict) -> dict:
    if tokens.get("access_token") and tokens.get("expires_at", 0) > time.time():
        return tokens
    if not tokens.get("refresh_token"):
        raise SpotifyError("Spotify isn't connected.")
    return refresh(cfg, tokens["refresh_token"])


def has_playlist_access(tokens: dict | None) -> bool:
    """False if you connected before playlist access was added (reconnect once to fix)."""
    scope = (tokens or {}).get("scope")
    return scope is None or PLAYLIST_SCOPE in scope.split()


# --- Your playlists ---

def my_playlists(tokens: dict, limit: int = 300) -> list[dict]:
    """All playlists in your library (yours and ones you follow), newest first like in Spotify."""
    out: list[dict] = []
    seen: set[str] = set()
    url = f"{API_URL}/me/playlists"
    params = {"limit": 50, "offset": 0}
    while url and len(out) < limit:
        try:
            resp = requests.get(url, headers={"Authorization": f"Bearer {tokens['access_token']}"}, params=params, timeout=10)
        except requests.RequestException as exc:
            raise SpotifyError(f"Couldn't reach Spotify: {exc}") from exc
        if resp.status_code == 401:
            raise SpotifyError("Spotify sign-in expired. Connect Spotify again in Setting.")
        if resp.status_code != 200:
            raise SpotifyError(f"Spotify said {resp.status_code}: {resp.text[:120]}")
        body = resp.json()
        for pl in (parse_playlist(i) for i in body.get("items") or []):
            if pl and pl["id"] not in seen:  # Spotify can list the same playlist twice
                seen.add(pl["id"])
                out.append(pl)
        url, params = body.get("next"), None  # "next" already carries offset/limit
    return out[:limit]


def playlist_tracks(tokens: dict, playlist_id: str, limit: int = 500) -> list[dict]:
    """Songs in one of your own playlists (Spotify only shares the contents of your own)."""
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    out: list[dict] = []
    # Spotify renamed this endpoint's "tracks" to "items" in 2026; try the new name first.
    for path in ("items", "tracks"):
        url, params = f"{API_URL}/playlists/{playlist_id}/{path}", {"limit": 100}
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=10)
        except requests.RequestException:
            return []
        if resp.status_code == 404:
            continue
        while resp.status_code == 200 and len(out) < limit:
            body = resp.json()
            out.extend(t for t in (parse_track((e or {}).get("item") or (e or {}).get("track")) for e in body.get("items") or []) if t)
            nxt = body.get("next")
            if not nxt:
                break
            try:
                resp = requests.get(nxt, headers=headers, timeout=10)
            except requests.RequestException:
                break
        return out
    return out


def parse_track(item: dict | None) -> dict | None:
    if not item or not item.get("duration_ms"):
        return None
    album = item.get("album") or {}
    images = sorted((i for i in album.get("images") or [] if i and i.get("url")), key=lambda i: i.get("width") or 0, reverse=True)
    return {
        "uri": item.get("uri"),
        "title": item.get("name", ""),
        "artist": ", ".join(a.get("name", "") for a in item.get("artists") or [] if a.get("name")),
        "duration_ms": int(item["duration_ms"]),
        "image_url": images[0]["url"] if images else None,
        "thumb_url": images[-1]["url"] if images else None,
    }


def match_by_duration(tracks: list[dict], duration_ms: float, tolerance_ms: int = 1500) -> dict | None:
    """The in-page player only tells us the song's length; find the playlist song with that length."""
    if not duration_ms:
        return None
    best = min(tracks, key=lambda t: abs(t["duration_ms"] - duration_ms), default=None)
    if best and abs(best["duration_ms"] - duration_ms) <= tolerance_ms:
        return best
    return None


def parse_playlist(item: dict | None) -> dict | None:
    if not item or not item.get("id"):
        return None
    images = sorted((i for i in item.get("images") or [] if i and i.get("url")), key=lambda i: i.get("width") or 0)
    # Spotify renamed playlist "tracks" to "items" in 2026; accept either.
    count = (item.get("items") or item.get("tracks") or {}).get("total")
    thumb = next((i["url"] for i in images if (i.get("width") or 0) >= 60), images[-1]["url"] if images else None)
    return {
        "id": item["id"],
        "name": item.get("name") or "Untitled playlist",
        "owner": (item.get("owner") or {}).get("display_name") or "",
        "count": count,
        "image": thumb,
        "image_large": images[-1]["url"] if images else None,
    }


# --- Covers without signing in (Spotify's public oEmbed) ---

OEMBED_URL = "https://open.spotify.com/oembed"


def uri_to_url(uri: str) -> str | None:
    """spotify:track:ID -> https://open.spotify.com/track/ID"""
    bits = (uri or "").split(":")
    if len(bits) == 3 and bits[0] == "spotify" and bits[1] and bits[2]:
        return f"https://open.spotify.com/{bits[1]}/{bits[2]}"
    return None


def oembed_cover(uri: str) -> dict | None:
    """Cover image and title for a Spotify track/album/playlist, with no sign-in."""
    url = uri_to_url(uri)
    if not url:
        return None
    try:
        resp = requests.get(OEMBED_URL, params={"url": url}, timeout=8)
    except requests.RequestException:
        return None
    if resp.status_code != 200:
        return None
    body = resp.json()
    if not body.get("thumbnail_url"):
        return None
    return {"image_url": body["thumbnail_url"], "title": body.get("title", "")}


# --- What's playing ---

def now_playing(tokens: dict) -> dict | None:
    """The song playing on your account right now, or None if nothing is playing.

    Raises SpotifyError if Spotify refuses (e.g. the sign-in was revoked).
    """
    try:
        resp = requests.get(
            f"{API_URL}/me/player/currently-playing",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
            params={"additional_types": "track,episode"},
            timeout=8,
        )
    except requests.RequestException:
        return None  # network blip: just try again next time
    if resp.status_code == 204 or not resp.content:
        return None
    if resp.status_code == 401:
        raise SpotifyError("Spotify sign-in expired. Connect Spotify again in Setting.")
    if resp.status_code == 429:
        return None
    if resp.status_code != 200:
        raise SpotifyError(f"Spotify said {resp.status_code}: {resp.text[:120]}")
    return parse_now_playing(resp.json())


def parse_now_playing(body: dict) -> dict | None:
    item = body.get("item") or {}
    if not item:
        return None
    if item.get("type") == "episode":
        images = item.get("images") or (item.get("show") or {}).get("images") or []
        artist = (item.get("show") or {}).get("name", "")
        album = artist
    else:
        album_obj = item.get("album") or {}
        images = album_obj.get("images") or []
        artist = ", ".join(a.get("name", "") for a in item.get("artists") or [] if a.get("name"))
        album = album_obj.get("name", "")
    images = sorted((i for i in images if i.get("url")), key=lambda i: i.get("width") or 0, reverse=True)
    return {
        "id": item.get("id"),
        "title": item.get("name", ""),
        "artist": artist,
        "album": album,
        "image_url": images[0]["url"] if images else None,
        "is_playing": bool(body.get("is_playing")),
    }

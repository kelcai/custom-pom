"""Optional: pause/resume the user's own Spotify app through the Spotify Web API.

Uses the Authorization Code flow from the Streamlit server. Needs these secrets
(Streamlit Cloud → App settings → Secrets, or .streamlit/secrets.toml locally):

    [spotify]
    client_id = "..."
    client_secret = "..."
    redirect_uri = "https://<your-app>.streamlit.app/"

Spotify only allows playback control for Premium accounts.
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
SCOPES = "user-modify-playback-state user-read-playback-state"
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


# --- Playback ---

def _friendly(resp: requests.Response) -> str | None:
    """Return a message to show, or None when the response is fine to ignore."""
    if resp.status_code in (200, 202, 204):
        return None
    try:
        err = resp.json().get("error", {})
    except ValueError:
        err = {}
    reason = (err.get("reason") or "").upper()
    message = err.get("message") or resp.text[:120]
    if resp.status_code == 404 or reason == "NO_ACTIVE_DEVICE":
        return "Spotify has no active device. Open Spotify and play something once, then it will follow the timer."
    if reason == "PREMIUM_REQUIRED":
        return "Spotify only lets apps pause/play for Premium accounts."
    if resp.status_code == 403 and "restriction" in message.lower():
        return None  # e.g. pausing something that's already paused
    if resp.status_code == 401:
        return "Spotify sign-in expired. Connect Spotify again in the sidebar."
    return f"Spotify said: {message}"


def control(tokens: dict, action: str) -> str | None:
    """action is 'play' or 'pause'. Returns a user-facing warning, or None if OK."""
    if action not in ("play", "pause"):
        raise ValueError(action)
    try:
        resp = requests.put(
            f"{API_URL}/me/player/{action}",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
            timeout=8,
        )
    except requests.RequestException as exc:
        return f"Couldn't reach Spotify: {exc}"
    return _friendly(resp)

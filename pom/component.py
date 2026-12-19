"""Registers the in-browser timer as a Streamlit (v2) component.

Streamlit runs Python on the server, so the second-by-second countdown, the bell,
and play/pause of the embedded YouTube/Spotify/audio player happen in a small
JavaScript file (frontend/timer.js). Everything else lives in Python.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

FRONTEND = Path(__file__).parent / "frontend"


_RENDERER = st.components.v2.component(
    "custom_pom_timer",
    css=(FRONTEND / "timer.css").read_text(encoding="utf-8"),
    js=(FRONTEND / "timer.js").read_text(encoding="utf-8"),
    isolate_styles=False,  # the YouTube background and page colours need page-level CSS
)


def timer(data: dict):
    """Mount the timer. The result has:
    - `.saved`: what this browser saved last time (sent once per page load)
    - `.done`: set when a focus session finishes (for auto-checking tasks)
    - `.sp`: {"uri", "playing", "context"} when the in-page Spotify player changes song or play/pause
    """
    return _RENDERER(
        key="custom_pom_timer",
        data=data,
        on_saved_change=lambda: None,
        on_done_change=lambda: None,
        on_sp_change=lambda: None,
    )


_ART = st.components.v2.component(
    "custom_pom_album_art",
    css=(FRONTEND / "art.css").read_text(encoding="utf-8"),
    js=(FRONTEND / "art.js").read_text(encoding="utf-8"),
    isolate_styles=False,
)


def album_art(image_url: str | None, enabled: bool) -> None:
    """Show (or clear) the album-cover background."""
    _ART(key="custom_pom_album_art", data={"image_url": image_url, "enabled": enabled})


_PLAYER = st.components.v2.component(
    "custom_pom_player",
    css=(FRONTEND / "player.css").read_text(encoding="utf-8"),
    js=(FRONTEND / "player.js").read_text(encoding="utf-8"),
    isolate_styles=False,
)


def player(data: dict) -> None:
    """Scrub bar and shuffle / prev / play / next / repeat buttons for the song box."""
    _PLAYER(key="custom_pom_player", data=data)

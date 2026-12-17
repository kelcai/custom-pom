"""custom-pom: a simple Pomodoro timer for studying.

Run locally:   streamlit run streamlit_app.py
"""

from __future__ import annotations

import html

import streamlit as st

from pom import spotify
from pom.component import timer
from pom.music import MusicLinkError, parse_music_link
from pom.settings import DEFAULTS, clean_settings, clean_tasks, new_task_id

st.set_page_config(page_title="custom-pom", page_icon="🍅", layout="centered", initial_sidebar_state="collapsed")

ss = st.session_state
ss.setdefault("settings", dict(DEFAULTS))
ss.setdefault("music_url", "")
ss.setdefault("music_source", None)
ss.setdefault("tasks", [])
ss.setdefault("hydrated", False)
ss.setdefault("spotify_tokens", None)
ss.setdefault("bell_nonce", 0)
ss.setdefault("adding_task", False)

SPOTIFY = spotify.load_config(st.secrets) if hasattr(st, "secrets") else None


# ------------------------------------------------------------------ page styling

PAGE_CSS = """
<style>
html { --cp-bg: #ba4949; }
.stApp, [data-testid="stAppViewContainer"] { background: var(--cp-bg) !important; transition: background-color .6s ease; }
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stSidebarCollapsedControl"], [data-testid="stSidebar"] { display: none; }
html.cp-has-bg body { background: #000; }
html.cp-has-bg .stApp, html.cp-has-bg [data-testid="stAppViewContainer"] { background: transparent !important; }
html.cp-has-bg .stApp { z-index: 1; }
[data-testid="stMainBlockContainer"] { padding-top: 1.2rem; max-width: 560px; }

/* white text on the coloured page */
[data-testid="stMain"] { color: #fff; }
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stWidgetLabel"] p { color: #fff; }

.cp-logo { display: flex; align-items: center; gap: 6px; font-weight: 700; font-size: 20px; color: #fff; }
.cp-check { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; background: #fff; color: var(--cp-bg); font-size: 14px; font-weight: 900; }

/* translucent header buttons */
.st-key-hdr_music button, .st-key-hdr_settings button {
  background: rgba(255,255,255,.2) !important; border: none !important; color: #fff !important;
  font-size: 13px; min-height: 34px; padding: 4px 12px;
}
.st-key-hdr_music button:hover, .st-key-hdr_settings button:hover { background: rgba(255,255,255,.3) !important; }
.cp-rule { height: 1px; background: rgba(0,0,0,.12); margin: 0 0 28px; }

/* tasks */
.cp-tasks-head { font-weight: 700; font-size: 18px; padding-bottom: 12px; border-bottom: 2px solid rgba(255,255,255,.6); margin: 10px 0 14px; }
[class*="st-key-task_"] { background: #fff; border-radius: 4px; padding: 10px 12px; box-shadow: rgba(0,0,0,.1) 0 2px 2px; border-left: 6px solid transparent; }
[data-testid="stMain"] [class*="st-key-task_"] [data-testid="stWidgetLabel"] p,
[data-testid="stMain"] [class*="st-key-task_"] label p { color: #555 !important; font-weight: 700; }
[class*="st-key-task_"] button { background: transparent !important; border: none !important; color: #bbb !important; }
[class*="st-key-task_"] button:hover { color: #666 !important; }
.st-key-add_task button {
  width: 100%; height: 64px; border: 2px dashed rgba(255,255,255,.45) !important; background: rgba(0,0,0,.1) !important;
  color: rgba(255,255,255,.85) !important; font-weight: 700; border-radius: 8px;
}
.st-key-clear_done button { background: rgba(255,255,255,.2) !important; border: none !important; color: #fff !important; font-size: 12px; min-height: 30px; }
.st-key-newtask_form { background: #fff; border-radius: 8px; padding: 14px; }
.st-key-newtask_form [data-testid="stWidgetLabel"] p { color: #555 !important; }
</style>
"""
st.html(PAGE_CSS)


# ------------------------------------------------------------------ Spotify sign-in callback

def handle_spotify_callback() -> None:
    qp = st.query_params
    if "error" in qp and "state" in qp:
        st.toast(f"Spotify sign-in was cancelled ({qp['error']}).", icon="⚠️")
        st.query_params.clear()
    elif "code" in qp and "state" in qp and SPOTIFY:
        if spotify.check_state(SPOTIFY, qp["state"]):
            try:
                ss.spotify_tokens = spotify.exchange_code(SPOTIFY, qp["code"])
                st.toast("Spotify connected. Your Spotify app will now follow the timer.", icon="✅")
            except spotify.SpotifyError as exc:
                st.toast(str(exc), icon="⚠️")
        else:
            st.toast("Spotify sign-in link expired. Try Connect Spotify again.", icon="⚠️")
        st.query_params.clear()


handle_spotify_callback()


# ------------------------------------------------------------------ helpers

def set_music(url: str) -> str | None:
    """Load a music link. Returns an error message, or None on success."""
    url = (url or "").strip()
    if not url:
        ss.music_url, ss.music_source = "", None
        return None
    try:
        source = parse_music_link(url)
    except MusicLinkError as exc:
        return str(exc)
    ss.music_url, ss.music_source = url, source.to_dict()
    return None


def hydrate(saved: dict) -> None:
    """Apply what this browser saved last time."""
    ss.settings = clean_settings(saved.get("settings"))
    ss.tasks = clean_tasks(saved.get("tasks"))
    set_music(saved.get("music_url") if isinstance(saved.get("music_url"), str) else "")
    token = saved.get("spotify_refresh_token")
    if isinstance(token, str) and token and not ss.spotify_tokens:
        ss.spotify_tokens = {"refresh_token": token, "access_token": None, "expires_at": 0}
    ss.hydrated = True


def current_task() -> str | None:
    return next((t["text"] for t in ss.tasks if not t["done"]), None)


def drive_spotify_app(action: str) -> None:
    if not (SPOTIFY and ss.spotify_tokens and ss.settings["spotify_app_control"]):
        return
    try:
        ss.spotify_tokens = spotify.ensure_fresh(SPOTIFY, ss.spotify_tokens)
    except spotify.SpotifyError as exc:
        st.toast(str(exc), icon="⚠️")
        return
    warning = spotify.control(ss.spotify_tokens, action)
    if warning:
        st.toast(warning, icon="🎧")


# ------------------------------------------------------------------ dialogs (like the Setting / Music modals)

@st.dialog("Music", on_dismiss="rerun")
def music_dialog() -> None:
    url = st.text_input(
        "Paste a song link",
        value=ss.music_url,
        placeholder="YouTube, Spotify, or .mp3 link",
    )
    st.caption(
        "**YouTube** videos and playlists show their visual behind the timer. "
        "**Spotify** tracks, albums and playlists play in a small player under the timer "
        "(full songs if you're logged in to Spotify in this browser, otherwise 30-second previews). "
        "Any direct **audio file** link (.mp3, .ogg, .wav, .m4a) works too."
    )
    left, right = st.columns(2)
    if left.button("Remove music", use_container_width=True):
        set_music("")
        st.rerun()
    if right.button("Load", type="primary", use_container_width=True):
        error = set_music(url)
        if error:
            st.error(error)
        else:
            st.rerun()
    if ss.music_source:
        st.caption(f"Loaded: {ss.music_source['label']}")


@st.dialog("Setting", on_dismiss="rerun")
def settings_dialog() -> None:
    s = dict(ss.settings)

    st.markdown("**Timer** · time in minutes")
    c1, c2, c3 = st.columns(3)
    s["focus_min"] = c1.number_input("Pomodoro", 1, 180, s["focus_min"])
    s["short_min"] = c2.number_input("Short Break", 1, 60, s["short_min"])
    s["long_min"] = c3.number_input("Long Break", 1, 90, s["long_min"])
    s["auto_breaks"] = st.toggle("Auto start breaks", s["auto_breaks"])
    s["auto_focus"] = st.toggle("Auto start pomodoros", s["auto_focus"])
    s["long_interval"] = st.number_input("Long break interval (pomodoros)", 1, 12, s["long_interval"])

    st.divider()
    st.markdown("**Sound & visual**")
    s["bell_volume"] = st.slider("Bell volume", 0, 100, s["bell_volume"])
    s["music_volume"] = st.slider("Music volume (YouTube and audio files)", 0, 100, s["music_volume"])
    s["pause_music_on_break"] = st.toggle("Pause music during breaks", s["pause_music_on_break"])
    s["video_background"] = st.toggle(
        "YouTube video as page background", s["video_background"], help="Off shows it as a small player in the corner."
    )
    if st.button("🔔 Test bell"):
        ss.bell_nonce += 1
        ss.settings = clean_settings(s)
        st.rerun()

    st.divider()
    st.markdown("**Spotify app**")
    if not SPOTIFY:
        st.caption(
            "To have the timer pause and resume your own Spotify app (phone, desktop or web), "
            "add a Spotify developer app's keys to this app's secrets. Steps are in the README. "
            "Spotify only allows this for Premium accounts."
        )
    elif ss.spotify_tokens:
        st.success("Spotify connected", icon="✅")
        s["spotify_app_control"] = st.toggle("Pause and resume my Spotify app with the timer", s["spotify_app_control"])
        if st.button("Disconnect Spotify"):
            ss.spotify_tokens = None
            ss.settings = clean_settings(s)
            st.rerun()
    else:
        auth = html.escape(spotify.authorize_url(SPOTIFY), quote=True)
        st.html(
            f'<a href="{auth}" style="display:inline-block;background:#1db954;color:#fff;'
            'padding:8px 16px;border-radius:20px;font-weight:700;text-decoration:none">Connect Spotify</a>'
        )
        st.caption("Needs Spotify Premium. You'll come back here after signing in.")

    ss.settings = clean_settings(s)
    if st.button("OK", type="primary"):
        st.rerun()


# ------------------------------------------------------------------ header

head_l, head_r = st.columns([3, 2], vertical_alignment="center")
head_l.html('<div class="cp-logo"><span class="cp-check">✓</span>custom-pom</div>')
with head_r:
    b1, b2 = st.columns(2)
    if b1.button("🎵 Music", key="hdr_music", use_container_width=True):
        music_dialog()
    if b2.button("⚙️ Setting", key="hdr_settings", use_container_width=True):
        settings_dialog()
st.html('<div class="cp-rule"></div>')


# ------------------------------------------------------------------ the timer

prefs = {
    "settings": ss.settings,
    "music_url": ss.music_url,
    "tasks": ss.tasks,
    "spotify_refresh_token": (ss.spotify_tokens or {}).get("refresh_token"),
}
result = timer(
    {
        "settings": ss.settings,
        "music": ss.music_source,
        "current_task": current_task(),
        "prefs": prefs,
        "hydrated": ss.hydrated,
        "test_bell": ss.bell_nonce,
    }
)

if not ss.hydrated and isinstance(result.saved, dict):
    hydrate(result.saved)
    st.rerun()

event = result.event
if isinstance(event, dict) and event.get("action") in ("play", "pause"):
    drive_spotify_app(event["action"])


# ------------------------------------------------------------------ tasks

def toggle_task(task_id: str) -> None:
    for t in ss.tasks:
        if t["id"] == task_id:
            t["done"] = not t["done"]


def delete_task(task_id: str) -> None:
    ss.tasks = [t for t in ss.tasks if t["id"] != task_id]


def add_task() -> None:
    text = (ss.get("new_task") or "").strip()
    if text:
        ss.tasks = ss.tasks + [{"id": new_task_id(), "text": text[:120], "done": False}]
    ss.new_task = ""
    ss.adding_task = False


st.html('<div class="cp-tasks-head">Tasks</div>')

for task in ss.tasks:
    with st.container(key=f"task_{task['id']}"):
        c1, c2 = st.columns([12, 1], vertical_alignment="center")
        c1.checkbox(
            f"~~{task['text']}~~" if task["done"] else task["text"],
            value=task["done"],
            key=f"chk_{task['id']}_{int(task['done'])}",
            on_change=toggle_task,
            args=(task["id"],),
        )
        c2.button("✕", key=f"del_{task['id']}", on_click=delete_task, args=(task["id"],), help="Delete task")

if any(t["done"] for t in ss.tasks):
    if st.button("Clear finished tasks", key="clear_done"):
        ss.tasks = [t for t in ss.tasks if not t["done"]]
        st.rerun()

if ss.adding_task:
    with st.container(key="newtask_form"):
        st.text_input("What are you working on?", key="new_task", on_change=add_task, max_chars=120)
        f1, f2 = st.columns(2)
        f1.button("Cancel", on_click=lambda: ss.update(adding_task=False), use_container_width=True)
        f2.button("Save", type="primary", on_click=add_task, use_container_width=True)
else:
    st.button("⊕ Add Task", key="add_task", on_click=lambda: ss.update(adding_task=True), use_container_width=True)

st.caption("Your settings, music link and tasks are saved in this browser.")

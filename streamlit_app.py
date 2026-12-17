"""custom-pom: a simple Pomodoro timer for studying.

Run locally:   streamlit run streamlit_app.py
"""

from __future__ import annotations

import html
import re

import streamlit as st

from pom import library, spotify
from pom.component import album_art, timer
from pom.music import MusicLinkError, MusicSource, parse_music_link
from pom.settings import (
    ALARM_LABELS,
    DEFAULTS,
    FOCUS_SOUND_LABELS,
    HOUR_LABELS,
    clean_settings,
    clean_tasks,
    new_task_id,
)

st.set_page_config(page_title="custom-pom", page_icon="🍅", layout="centered", initial_sidebar_state="collapsed")

ss = st.session_state
ss.setdefault("settings", dict(DEFAULTS))
ss.setdefault("music_url", "")
ss.setdefault("music_source", None)
ss.setdefault("tasks", [])
ss.setdefault("hydrated", False)
ss.setdefault("bell_nonce", 0)
ss.setdefault("adding_task", False)
ss.setdefault("spotify_tokens", None)

try:
    SPOTIFY = spotify.load_config(st.secrets)
except Exception:  # no secrets at all
    SPOTIFY = None

# ------------------------------------------------------------------ page styling

PAGE_CSS = """
<style>
html { --cp-bg: #ba4949; }
html, body { background: var(--cp-bg); }
.stApp, [data-testid="stAppViewContainer"] { background: var(--cp-bg) !important; transition: background-color .6s ease; }
/* Streamlit's own top bar sat on top of the Music / Setting buttons and swallowed clicks: hide it. */
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"] { display: none !important; }
[data-testid="stSidebarCollapsedControl"], [data-testid="stSidebar"] { display: none; }
html.cp-has-bg body { background: #000; }
html.cp-has-bg .stApp, html.cp-has-bg [data-testid="stAppViewContainer"] { background: transparent !important; }
html.cp-has-bg .stApp { z-index: 1; }
[data-testid="stMainBlockContainer"] { padding-top: 1.5rem; max-width: 560px; }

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
[class*="st-key-task_"].st-key-task_current { border-left-color: #222; }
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

/* Setting dialog, laid out like the reference: grey section titles, label on the left, control on the right */
.cp-sec { color: #aaa; font-weight: 700; font-size: 14px; letter-spacing: .5px; text-transform: uppercase; margin: 4px 0 -4px; }
.cp-lbl { color: #555; font-weight: 700; font-size: 15px; padding-top: 6px; }
[role="dialog"] hr { margin: 10px 0 !important; }
</style>
"""
st.html(PAGE_CSS)


# ------------------------------------------------------------------ Spotify sign-in (read-only, for album covers)

def handle_spotify_callback() -> None:
    qp = st.query_params
    if "error" in qp and "state" in qp:
        st.toast(f"Spotify sign-in was cancelled ({qp['error']}).", icon="⚠️")
        st.query_params.clear()
    elif "code" in qp and "state" in qp and SPOTIFY:
        if spotify.check_state(SPOTIFY, qp["state"]):
            try:
                ss.spotify_tokens = spotify.exchange_code(SPOTIFY, qp["code"])
                st.toast("Spotify connected. The background will follow the song you're playing.", icon="✅")
            except spotify.SpotifyError as exc:
                st.toast(str(exc), icon="⚠️")
        else:
            st.toast("That Spotify sign-in link expired. Try Connect Spotify again.", icon="⚠️")
        st.query_params.clear()


handle_spotify_callback()


# ------------------------------------------------------------------ helpers

def set_music(url: str) -> str | None:
    """Load a music link or one of your own songs. Returns an error message, or None on success."""
    url = (url or "").strip()
    if not url:
        ss.music_url, ss.music_source = "", None
        return None
    if url.startswith("app/static/music/"):
        # one of your own songs from static/music
        local = library.MUSIC_DIR.parent / url.removeprefix("app/static/")
        if not local.resolve().is_relative_to(library.MUSIC_DIR) or not local.is_file():
            return "That song isn't in your music folder any more."
        name = re.sub(r"_[0-9a-f]{8}$", "", local.stem) if local.parent.name == "uploads" else local.stem
        source = MusicSource(kind="audio", label=name.replace("_", " "), url=url)
    else:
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


def current_task() -> dict | None:
    return next((t for t in ss.tasks if not t["done"]), None)


def music_loaded(label: str) -> None:
    ss.music_toast = label
    st.rerun()


# ------------------------------------------------------------------ Music dialog

@st.dialog("Music", on_dismiss="rerun")
def music_dialog() -> None:
    link_tab, mine_tab = st.tabs(["Paste a link", "My songs"])

    with link_tab:
        url = st.text_input(
            "Song link",
            value=ss.music_url if not ss.music_url.startswith("app/static/") else "",
            placeholder="YouTube, Spotify, or .mp3 link",
        )
        st.caption(
            "**YouTube** videos and playlists show their visual behind the timer. "
            "**Spotify** tracks, albums and playlists play in a small player under the timer "
            "(full songs if you're logged in to Spotify in this browser). "
            "Direct **audio file** links (.mp3, .m4a, .wav, .ogg) work too."
        )
        if st.button("Load link", type="primary", width="stretch"):
            error = set_music(url)
            if error:
                st.error(error)
            else:
                music_loaded(ss.music_source["label"])

    with mine_tab:
        songs = library.list_songs()
        if songs:
            names = [s["name"] for s in songs]
            urls = [s["url"] for s in songs]
            idx = urls.index(ss.music_url) if ss.music_url in urls else 0
            pick = st.selectbox("Your songs", range(len(songs)), index=idx, format_func=lambda i: names[i])
            if st.button("Play this song", type="primary", width="stretch"):
                error = set_music(urls[pick])
                if error:
                    st.error(error)
                else:
                    music_loaded(names[pick])
        else:
            st.caption("No songs yet.")
        upload = st.file_uploader("Upload a song", type=sorted(e.lstrip(".") for e in library.AUDIO_EXTENSIONS))
        if upload is not None and st.button("Use uploaded song", width="stretch"):
            try:
                song = library.save_upload(upload.name, upload.getvalue())
            except ValueError as exc:
                st.error(str(exc))
            else:
                set_music(song["url"])
                music_loaded(song["name"])
        st.caption(
            "Uploads are kept until the app restarts. To keep songs for good, add them to the "
            "`static/music` folder in your GitHub repo (on github.com: open the folder → Add file → Upload files)."
        )

    if ss.music_source:
        st.divider()
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        c1.caption(f"Now loaded: **{ss.music_source['label']}**")
        if c2.button("Remove music", width="stretch"):
            set_music("")
            st.rerun()


# ------------------------------------------------------------------ Setting dialog

def row(label: str, help: str | None = None):
    """A 'label on the left, control on the right' row. Returns the right-hand column."""
    left, right = st.columns([3, 2], vertical_alignment="center")
    left.markdown(f'<div class="cp-lbl">{label}</div>', unsafe_allow_html=True, help=help, width="content")
    return right.container(horizontal=True, horizontal_alignment="right")


def section(title: str) -> None:
    st.divider()
    st.markdown(f'<div class="cp-sec">{title}</div>', unsafe_allow_html=True)


@st.dialog("Setting", on_dismiss="rerun")
def settings_dialog() -> None:
    s = dict(ss.settings)
    hide = "collapsed"

    st.markdown('<div class="cp-sec">⏱ Timer</div>', unsafe_allow_html=True)
    st.markdown('<div class="cp-lbl">Time (minutes)</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    s["focus_min"] = c1.number_input("Pomodoro", 1, 180, s["focus_min"])
    s["short_min"] = c2.number_input("Short Break", 1, 60, s["short_min"])
    s["long_min"] = c3.number_input("Long Break", 1, 90, s["long_min"])
    s["auto_breaks"] = row("Auto Start Breaks").toggle("Auto Start Breaks", s["auto_breaks"], label_visibility=hide, width="content")
    s["auto_focus"] = row("Auto Start Pomodoros").toggle("Auto Start Pomodoros", s["auto_focus"], label_visibility=hide, width="content")
    s["long_interval"] = row("Long Break interval").number_input(
        "Long Break interval", 1, 12, s["long_interval"], label_visibility=hide
    )

    section("☑ Task")
    s["auto_check_tasks"] = row(
        "Auto Check Tasks", help="When a Pomodoro finishes, tick off the task you're working on (the top unfinished one)."
    ).toggle("Auto Check Tasks", s["auto_check_tasks"], label_visibility=hide, width="content")
    s["check_to_bottom"] = row("Check to Bottom", help="Move finished tasks to the bottom of the list.").toggle(
        "Check to Bottom", s["check_to_bottom"], label_visibility=hide, width="content"
    )

    section("🔊 Sound")
    alarm_keys = list(ALARM_LABELS)
    s["alarm_sound"] = row("Alarm Sound").selectbox(
        "Alarm Sound", alarm_keys, alarm_keys.index(s["alarm_sound"]), format_func=ALARM_LABELS.get, label_visibility=hide
    )
    a1, a2, a3 = st.columns([3, 1, 1], vertical_alignment="center")
    s["alarm_volume"] = a1.slider("Alarm volume", 0, 100, s["alarm_volume"], label_visibility=hide)
    s["alarm_repeat"] = a2.number_input("repeat", 1, 10, s["alarm_repeat"])
    if a3.button("▶", help="Play the alarm"):
        ss.bell_nonce += 1
        ss.settings = clean_settings(s)
        st.rerun()
    focus_keys = list(FOCUS_SOUND_LABELS)
    s["focus_sound"] = row("Focus Sound", help="Plays quietly while a Pomodoro is running.").selectbox(
        "Focus Sound", focus_keys, focus_keys.index(s["focus_sound"]), format_func=FOCUS_SOUND_LABELS.get,
        label_visibility=hide,
    )
    s["focus_sound_volume"] = st.slider("Focus sound volume", 0, 100, s["focus_sound_volume"], label_visibility=hide)
    s["music_volume"] = row("Music Volume", help="For YouTube and your own songs. Spotify has its own volume.").slider(
        "Music Volume", 0, 100, s["music_volume"], label_visibility=hide
    )
    s["pause_music_on_break"] = row("Pause Music on Breaks").toggle(
        "Pause Music on Breaks", s["pause_music_on_break"], label_visibility=hide, width="content"
    )

    section("🎨 Theme")
    t0, t1, t2, t3 = st.columns([3, 1, 1, 1], vertical_alignment="center")
    t0.markdown('<div class="cp-lbl">Color Themes</div>', unsafe_allow_html=True)
    s["color_focus"] = t1.color_picker("Pomodoro color", s["color_focus"], label_visibility=hide)
    s["color_short"] = t2.color_picker("Short Break color", s["color_short"], label_visibility=hide)
    s["color_long"] = t3.color_picker("Long Break color", s["color_long"], label_visibility=hide)
    hour_keys = list(HOUR_LABELS)
    s["hour_format"] = row("Hour Format").selectbox(
        "Hour Format", hour_keys, hour_keys.index(s["hour_format"]), format_func=HOUR_LABELS.get, label_visibility=hide
    )
    s["dark_when_running"] = row("Dark Mode when running").toggle(
        "Dark Mode when running", s["dark_when_running"], label_visibility=hide, width="content"
    )
    s["video_background"] = row(
        "YouTube Video Background", help="Off shows the video as a small player in the corner instead."
    ).toggle("YouTube Video Background", s["video_background"], label_visibility=hide, width="content")
    row("Small Window").caption("Use the ⧉ button on the timer card (Chrome or Edge).")

    section("🔔 Notification")
    r = row("Reminder", help="A short beep this many minutes before a session ends. 0 turns it off.")
    s["reminder_min"] = r.number_input("Reminder (minutes before the end)", 0, 60, s["reminder_min"], label_visibility=hide)
    s["notify"] = row(
        "Desktop Notification", help="Pop-up when a session ends. Your browser asks for permission the next time you press START."
    ).toggle("Desktop Notification", s["notify"], label_visibility=hide, width="content")

    section("🎧 Spotify")
    if not SPOTIFY:
        st.caption(
            "Add your Spotify developer app's keys to this app's Secrets to show the album cover of "
            "whatever you're playing on Spotify as the background (steps in the README)."
        )
    elif ss.spotify_tokens:
        s["album_art_background"] = row(
            "Album Cover Background", help="Use the cover of the song playing on your Spotify as the background."
        ).toggle("Album Cover Background", s["album_art_background"], label_visibility=hide, width="content")
        if st.button("Disconnect Spotify"):
            ss.spotify_tokens = None
            ss.settings = clean_settings(s)
            st.rerun()
    else:
        st.link_button("Connect Spotify", spotify.authorize_url(SPOTIFY), type="primary")
        st.caption(
            "Read-only: custom-pom can only see which song is playing. Spotify opens in a new tab; "
            "after you agree, custom-pom opens there connected. Keep using that tab."
        )

    ss.settings = clean_settings(s)
    st.divider()
    if st.button("OK", type="primary", width="stretch"):
        st.rerun()


if label := ss.pop("music_toast", None):
    st.toast(f"Loaded {label}. It plays when you press START, or tap ▶ to listen now.", icon="🎵")


# ------------------------------------------------------------------ header

head_l, head_r = st.columns([3, 2], vertical_alignment="center")
head_l.html('<div class="cp-logo"><span class="cp-check">✓</span>custom-pom</div>')
with head_r:
    b1, b2 = st.columns(2)
    if b1.button("🎵 Music", key="hdr_music", width="stretch"):
        music_dialog()
    if b2.button("⚙️ Setting", key="hdr_settings", width="stretch"):
        settings_dialog()
st.html('<div class="cp-rule"></div>')


# ------------------------------------------------------------------ the timer

task_now = current_task()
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
        "current_task": task_now["text"] if task_now else None,
        "prefs": prefs,
        "hydrated": ss.hydrated,
        "test_bell": ss.bell_nonce,
    }
)

if not ss.hydrated and isinstance(result.saved, dict):
    hydrate(result.saved)
    st.rerun()

@st.fragment(run_every=5)
def spotify_now_playing() -> None:
    """Every 5 seconds: ask Spotify what's playing and update the album-cover background."""
    if not (SPOTIFY and ss.spotify_tokens and ss.settings["album_art_background"]):
        album_art(None, False)
        return
    try:
        ss.spotify_tokens = spotify.ensure_fresh(SPOTIFY, ss.spotify_tokens)
        track = spotify.now_playing(ss.spotify_tokens)
    except spotify.SpotifyError as exc:
        if "expired" in str(exc) or "isn't connected" in str(exc):
            ss.spotify_tokens = None
        st.caption(f"⚠️ {exc}")
        track = None
    album_art(track["image_url"] if track and track["is_playing"] else None, True)
    if track and track["is_playing"]:
        st.html(
            '<div style="text-align:center;font-size:13px;opacity:.8;margin-top:-6px">🎧 '
            f'{html.escape(track["title"])} · {html.escape(track["artist"])}</div>'
        )


if SPOTIFY and ss.spotify_tokens:
    spotify_now_playing()
else:
    album_art(None, False)

if result.done and ss.settings["auto_check_tasks"] and task_now:
    task_now["done"] = True
    st.rerun()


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

shown = sorted(ss.tasks, key=lambda t: t["done"]) if ss.settings["check_to_bottom"] else ss.tasks
for task in shown:
    is_current = task_now is not None and task["id"] == task_now["id"]
    with st.container(key="task_current" if is_current else f"task_{task['id']}"):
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
        f1.button("Cancel", on_click=lambda: ss.update(adding_task=False), width="stretch")
        f2.button("Save", type="primary", on_click=add_task, width="stretch")
else:
    st.button("⊕ Add Task", key="add_task", on_click=lambda: ss.update(adding_task=True), width="stretch")

st.caption("Your settings, music and tasks are saved in this browser.")

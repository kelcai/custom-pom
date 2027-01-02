"""custom-pom: a simple Pomodoro timer for studying.

Run locally:   streamlit run streamlit_app.py
"""

from __future__ import annotations

import html
import re

import streamlit as st

import time

from pom import history, library, spotify, stats
from pom.component import album_art, player, timer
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

st.set_page_config(page_title="custom-pom", page_icon="🍅", layout="wide", initial_sidebar_state="collapsed")

ss = st.session_state
ss.setdefault("settings", dict(DEFAULTS))
# Re-check every run: a setting saved by an older version (e.g. a removed alarm sound) falls back to its default.
ss.settings = clean_settings(ss.settings)
ss.setdefault("music_url", "")
ss.setdefault("music_source", None)
ss.setdefault("tasks", [])
ss.setdefault("hydrated", False)
ss.setdefault("bell_nonce", 0)
ss.setdefault("adding_task", False)
ss.setdefault("spotify_tokens", None)
ss.setdefault("sessions", [])  # finished focus sessions, for the Stats tab
ss.setdefault("yt_history", [])  # YouTube links you've played (newest first)

try:
    SPOTIFY = spotify.load_config(st.secrets)
except Exception:  # no secrets at all
    SPOTIFY = None
try:
    GITHUB = history.load_config(st.secrets)
except Exception:  # no secrets file at all
    GITHUB = None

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
[data-testid="stMainBlockContainer"] { padding-top: 1.5rem; max-width: 1500px; }
/* side panels */
.st-key-panel_playlists, .st-key-panel_link, .st-key-panel_tasks {
  background: rgba(0,0,0,.16); border-radius: 10px; padding: 16px;
}
html.cp-has-bg .st-key-panel_playlists, html.cp-has-bg .st-key-panel_link, html.cp-has-bg .st-key-panel_tasks,
html.cp-has-art .st-key-panel_playlists, html.cp-has-art .st-key-panel_link, html.cp-has-art .st-key-panel_tasks {
  background: rgba(0,0,0,.32); backdrop-filter: blur(4px);
}
.cp-panel-title { font-weight: 700; font-size: 18px; color: #fff; padding-bottom: 10px; border-bottom: 2px solid rgba(255,255,255,.5); margin-bottom: 6px; }
[class*="st-key-pl_"] { border-radius: 6px; padding: 6px 8px; }
[class*="st-key-pl_"]:hover { background: rgba(255,255,255,.1); }
[class*="st-key-pl_"][class*="_cur"] { background: rgba(255,255,255,.2) !important; }
.st-key-panel_song { background: rgba(0,0,0,.28); border-radius: 10px; padding: 12px; backdrop-filter: blur(4px); }
.st-key-panel_song img { border-radius: 6px; box-shadow: 0 4px 14px rgba(0,0,0,.35); }
.cp-song-title { color: #fff; font-weight: 700; font-size: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cp-song-artist { color: rgba(255,255,255,.75); font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cp-song-blank { width: 72px; height: 72px; border-radius: 6px; background: rgba(255,255,255,.15); display: grid; place-items: center; font-size: 26px; color: #fff; }
.st-key-topbar { margin-bottom: 18px; }
[class*="st-key-pl_"] img { border-radius: 4px; }
[class*="st-key-pl_"] button { background: transparent !important; border: none !important; color: #fff !important;
  justify-content: flex-start; text-align: left; padding: 0; min-height: 0; font-weight: 700; }
[class*="st-key-pl_"] button p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: left; }
[class*="st-key-pl_"] button > div, [class*="st-key-pl_"] button [data-testid="stMarkdownContainer"] { justify-content: flex-start; width: 100%; text-align: left; }
[class*="st-key-pl_"] [data-testid="stCaptionContainer"] p { color: rgba(255,255,255,.7) !important; margin-top: -10px; }
.cp-pl-blank { width: 48px; height: 48px; border-radius: 4px; background: rgba(255,255,255,.15); display: grid; place-items: center; }
.st-key-link_form form, .st-key-link_form [data-testid="stForm"] { border: none; padding: 0; }
.st-key-link_go button, .st-key-pl_refresh button, .st-key-link_remove button { background: rgba(255,255,255,.22) !important; border: none !important; color: #fff !important; }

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
    ss.yt_history = history.merge(ss.yt_history, saved.get("yt_history"))
    ss.sessions = stats.merge(ss.sessions, saved.get("sessions"))
    ss.hydrated = True


def load_yt_history() -> None:
    """Once per visit: pull the saved YouTube links from GitHub."""
    if not GITHUB or ss.get("yt_history_synced"):
        return
    ss.yt_history_synced = True
    try:
        remote, _ = history.fetch(GITHUB)
        ss.yt_history = history.merge(remote, ss.yt_history)
    except Exception as exc:  # network / bad token: keep the browser's copy
        ss.yt_history_error = history.explain(exc, "read your saved links")


def current_task() -> dict | None:
    return next((t for t in ss.tasks if not t["done"]), None)


def music_loaded(label: str) -> None:
    ss.music_toast = label
    st.rerun()


# ------------------------------------------------------------------ Music dialog

def yt_history_list() -> None:
    """Every YouTube link you've played, newest first, with a Play button each."""
    load_yt_history()
    st.markdown("**Your YouTube links**")
    if ss.get("yt_history_error"):
        st.caption(f"⚠️ {ss.yt_history_error}")
    if not ss.yt_history:
        st.caption("Every YouTube link you play from the box on the right is saved here.")
        return
    query = st.text_input("Search your links", placeholder="Search…", label_visibility="collapsed", key="yt_search")
    shown = [e for e in ss.yt_history if query.lower() in e["title"].lower()] if query else ss.yt_history
    with st.container(height=min(320, 52 * max(1, len(shown)) + 8), border=False):
        for i, e in enumerate(shown):
            c1, c2, c3 = st.columns([6, 1.3, 1], vertical_alignment="center", gap="small")
            playing = e["url"] == ss.music_url
            c1.markdown(f"{'▶ ' if playing else ''}{html.escape(e['title'])}", help=e["url"])
            if c2.button("Play", key=f"yth_{i}", type="primary" if playing else "secondary"):
                error = set_music(e["url"])
                if error:
                    st.error(error)
                else:
                    ss.music_source = {**ss.music_source, "label": e["title"]}
                    music_loaded(e["title"])
            if c3.button("🗑", key=f"ythdel_{i}", help="Delete from your saved links"):
                ss.yt_history, err = history.remove(GITHUB, ss.yt_history, e["url"])
                if err:
                    st.toast(err, icon="⚠️")
                st.rerun(scope="fragment")
    if GITHUB:
        st.caption("Saved in your GitHub repo (data/youtube_history.json).")
    else:
        st.caption("Saved in this browser only. Add a GitHub token to Secrets to keep them in your repo (see README).")


@st.dialog("My music", on_dismiss="rerun")
def music_dialog() -> None:
    yt_history_list()
    st.divider()
    if True:  # your own songs (paste links in the box on the right)
        st.markdown("**Your songs**")
        songs = library.list_songs()
        if songs:
            with st.container(height=min(260, 52 * len(songs) + 8), border=False):
                for i, song in enumerate(songs):
                    c1, c2, c3 = st.columns([6, 1.3, 1], vertical_alignment="center", gap="small")
                    playing = song["url"] == ss.music_url
                    c1.markdown(f"{'▶ ' if playing else ''}{html.escape(song['name'])}")
                    if c2.button("Play", key=f"song_{i}", type="primary" if playing else "secondary"):
                        error = set_music(song["url"])
                        if error:
                            st.error(error)
                        else:
                            music_loaded(song["name"])
                    if c3.button("🗑", key=f"songdel_{i}", help="Delete this song"):
                        try:
                            repo_path = library.delete_song(song["url"])
                        except ValueError as exc:
                            st.toast(str(exc), icon="⚠️")
                        else:
                            if playing:
                                set_music("")
                            if repo_path and GITHUB:
                                err = history.delete_file(GITHUB, repo_path)
                                if err:
                                    st.toast(err, icon="⚠️")
                            elif repo_path:
                                st.toast("Deleted for now. It's in your GitHub repo, so delete it there too or it comes back when the app restarts.", icon="ℹ️")
                        st.rerun(scope="fragment")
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


def settings_body() -> None:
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
        "Alarm Sound", alarm_keys, alarm_keys.index(s["alarm_sound"]) if s["alarm_sound"] in alarm_keys else 0, format_func=ALARM_LABELS.get, label_visibility=hide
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
    s["youtube_captions"] = row(
        "YouTube Captions", help="Show closed captions (subtitles) on YouTube videos."
    ).toggle("YouTube Captions", s["youtube_captions"], label_visibility=hide, width="content")
    row("Small Window").caption("Use the ⧉ button on the timer card (Chrome or Edge).")

    section("🔔 Notification")
    r = row("Reminder", help="A short beep this many minutes before a session ends. 0 turns it off.")
    s["reminder_min"] = r.number_input("Reminder (minutes before the end)", 0, 60, s["reminder_min"], label_visibility=hide)
    s["notify"] = row(
        "Desktop Notification", help="Pop-up when a session ends. Your browser asks for permission the next time you press START."
    ).toggle("Desktop Notification", s["notify"], label_visibility=hide, width="content")

    section("🎧 Spotify")
    s["album_art_background"] = row(
        "Album Cover Background", help="Use the cover of the Spotify song that's playing as the background."
    ).toggle("Album Cover Background", s["album_art_background"], label_visibility=hide, width="content")
    if not SPOTIFY:
        st.caption("Add your Spotify developer keys to this app's Secrets to see your playlists (steps in the README).")
    elif ss.spotify_tokens:
        st.caption("Spotify connected (read-only).")
        if st.button("Disconnect Spotify"):
            ss.spotify_tokens = None
            ss.playlists = None
            ss.settings = clean_settings(s)
            st.rerun()
    else:
        st.link_button("Connect Spotify", spotify.authorize_url(SPOTIFY), type="primary")
        st.caption("Read-only. Spotify opens in a new tab; after you agree, keep using that tab.")

    ss.settings = clean_settings(s)
    st.divider()
    if st.button("OK", type="primary", width="stretch"):
        st.rerun()


# ------------------------------------------------------------------ study stats

def load_sessions() -> None:
    """Once per visit: pull the saved sessions from GitHub."""
    if not GITHUB or ss.get("sessions_synced"):
        return
    ss.sessions_synced = True
    try:
        remote, _ = history.fetch_json(GITHUB, stats.PATH)
        ss.sessions = stats.merge(remote or [], ss.sessions)
    except Exception as exc:
        ss.sessions_error = history.explain(exc, "read your saved stats")


def save_sessions(message: str) -> None:
    """Write the sessions to GitHub (if set up), merging with what's there."""
    if not GITHUB:
        return
    for _ in range(2):  # retry once if the file changed meanwhile
        try:
            remote, sha = history.fetch_json(GITHUB, stats.PATH)
            ss.sessions = stats.merge(remote or [], ss.sessions)
            history.save_json(GITHUB, stats.PATH, ss.sessions, sha, message)
            return
        except Exception as exc:
            err = exc
    st.toast(history.explain(err, "save your stats") + " Kept in this browser.", icon="⚠️")


def record_session(evt: dict) -> None:
    if not isinstance(evt, dict) or evt.get("at") == ss.get("last_done_at"):
        return
    ss.last_done_at = evt.get("at")
    try:
        rec = stats.new_session(evt.get("start"), evt.get("at") or time.time() * 1000, evt.get("tz") or 0,
                                evt.get("minutes") or ss.settings["focus_min"], evt.get("task"))
    except (TypeError, ValueError):
        return
    ss.sessions = stats.merge(ss.sessions, [rec])
    ss.rate_pending = rec["id"]
    save_sessions(f"Study session: {rec['task'] or 'no task'}")


def skip_rating() -> None:
    ss.rate_pending = None


@st.dialog("How well did you study?", on_dismiss=skip_rating)
def rating_dialog(session_id: str) -> None:
    rec = next((x for x in ss.sessions if x["id"] == session_id), None)
    if not rec:
        ss.rate_pending = None
        st.rerun()
    task = rec["task"] or "no task"
    st.markdown(f"**{html.escape(task)}** · {rec['minutes']:g} min focus")
    st.caption("Rate this session while your break runs. It goes into Setting → Stats.")
    stars = st.feedback("stars", key=f"rate_{session_id}")
    c1, c2 = st.columns(2)
    if c1.button("Save", type="primary", width="stretch", disabled=stars is None):
        ss.sessions = stats.set_rating(ss.sessions, session_id, stars + 1)
        ss.rate_pending = None
        save_sessions(f"Rate session {stars + 1}/5")
        st.rerun()
    if c2.button("Skip", width="stretch"):
        ss.rate_pending = None
        st.rerun()


RANGES = {"Today": 1, "7 days": 7, "30 days": 30, "All time": None}


def fmt_minutes(m: float) -> str:
    h, mm = divmod(int(round(m)), 60)
    return f"{h}h {mm}m" if h else f"{mm}m"


def recent_sessions(shown: list[dict]) -> None:
    """The latest sessions, with a way to delete ones you started by accident."""
    st.markdown('<div class="cp-lbl">Recent sessions · tick rows to delete them</div>', unsafe_allow_html=True)
    rows = list(reversed(shown[-100:]))
    recent = [{
        "When": stats.local_start(x).strftime("%a %b %d, %I:%M %p"),
        "Task": x["task"] or "(no task)",
        "Minutes": round(x["minutes"]),
        "Rating": "★" * x["rating"] if x["rating"] else "–",
    } for x in rows]
    # key changes after a delete so the old row selection doesn't carry over
    picked = st.dataframe(recent, hide_index=True, width="stretch", on_select="rerun",
                          selection_mode="multi-row", key=f"recent_{ss.get('stats_del_nonce', 0)}")
    ids = [rows[i]["id"] for i in picked.selection.rows if i < len(rows)]
    if not ids:
        ss.stats_confirm = False
        return
    n = f"{len(ids)} session{'s' if len(ids) > 1 else ''}"
    if not ss.get("stats_confirm"):
        if st.button(f"🗑 Delete {n}", key="stats_del"):
            ss.stats_confirm = True
            st.rerun(scope="fragment")
        return
    st.warning(f"Delete {n} from your stats? This can't be undone.")
    c1, c2 = st.columns(2)
    if c1.button("Delete", type="primary", width="stretch", key="stats_del_yes"):
        ss.sessions = stats.delete(ss.sessions, ids)
        ss.stats_confirm = False
        ss.stats_del_nonce = ss.get("stats_del_nonce", 0) + 1
        save_sessions(f"Delete {n}")
        st.toast(f"Deleted {n}.", icon="🗑")
        st.rerun(scope="fragment")
    if c2.button("Cancel", width="stretch", key="stats_del_no"):
        ss.stats_confirm = False
        st.rerun(scope="fragment")


def stats_body() -> None:
    load_sessions()
    if ss.get("sessions_error"):
        st.caption(f"⚠️ {ss.sessions_error}")
    if not stats.active(ss.sessions):
        st.info("No sessions yet. Each focus session you finish shows up here, with the task you were on and your 1–5 star rating.")
        return
    pick = st.segmented_control("Range", list(RANGES), default="7 days", key="stats_range", label_visibility="collapsed")
    days = RANGES.get(pick or "7 days")
    now_ms = time.time() * 1000
    shown = stats.in_range(stats.active(ss.sessions), days, now_ms)
    summ = stats.summary(shown)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sessions", summ["sessions"])
    c2.metric("Focus time", fmt_minutes(summ["minutes"]))
    c3.metric("Avg length", fmt_minutes(summ["avg_minutes"]))
    c4.metric("Avg rating", f"{summ['avg_rating']:.1f} ★" if summ["avg_rating"] else "–")
    if not shown:
        st.caption("No sessions in this range.")
        return

    hours = stats.by_hour(shown)
    best = max(range(24), key=lambda h: hours[h])
    st.markdown(f'<div class="cp-lbl">Time of day · most often {stats.part_of_day(best).lower()} ({best:02d}:00)</div>',
                unsafe_allow_html=True)
    st.bar_chart({"Sessions": hours}, x_label="Hour of day", y_label="Sessions", height=180, color="#ba4949")

    span = days or max(1, min(60, (int(now_ms) - shown[0]["start"]) // 86400000 + 1))
    if span > 1:
        st.markdown('<div class="cp-lbl">Focus minutes per day</div>', unsafe_allow_html=True)
        per_day = stats.by_day(shown, span, now_ms)
        st.bar_chart({"Day": [d[5:] for d, _ in per_day], "Minutes": [round(m) for _, m in per_day]},
                     x="Day", y="Minutes", height=180, color="#ba4949")

    st.markdown('<div class="cp-lbl">By task</div>', unsafe_allow_html=True)
    st.dataframe(stats.by_task(shown), hide_index=True, width="stretch",
                 column_config={"Avg rating": st.column_config.NumberColumn(format="%.1f ★")})

    recent_sessions(shown)
    st.caption("Saved in your GitHub repo (data/sessions.json)." if GITHUB
               else "Saved in this browser. Add a GitHub token to Secrets to keep stats in your repo.")


@st.dialog("Setting", on_dismiss="rerun", width="medium")
def settings_dialog() -> None:
    tab_settings, tab_stats = st.tabs(["⚙️ Setting", "📊 Stats"])
    with tab_settings:
        settings_body()
    with tab_stats:
        stats_body()


# ------------------------------------------------------------------ header (above the timer)

LEFT, MID, RIGHT = [1, 1.35, 1]
with st.container(horizontal=True, horizontal_alignment="right", key="topbar"):
    if st.button("🎵 Music", key="hdr_music", help="Your saved YouTube links and songs"):
        music_dialog()
    if st.button("⚙️ Setting", key="hdr_settings"):
        settings_dialog()

left, mid, right = st.columns([LEFT, MID, RIGHT], gap="large")


# ------------------------------------------------------------------ middle: the timer

task_now = current_task()
prefs = {
    "settings": ss.settings,
    "music_url": ss.music_url,
    "yt_history": ss.yt_history[:200],
    "sessions": ss.sessions[-1500:],
    "tasks": ss.tasks,
    "spotify_refresh_token": (ss.spotify_tokens or {}).get("refresh_token"),
}
with mid:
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


if isinstance(result.sp, dict):
    ss.embed_now = result.sp  # what the in-page Spotify player is doing


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def cover_for(uri: str) -> dict | None:
    return spotify.oembed_cover(uri)


def own_playlist_tracks(playlist_id: str) -> list[dict]:
    """Songs of a playlist (cached for the session); empty if Spotify won't share them."""
    cache = ss.setdefault("playlist_tracks", {})
    if playlist_id not in cache:
        tracks: list[dict] = []
        if SPOTIFY and ss.spotify_tokens:
            try:
                ss.spotify_tokens = spotify.ensure_fresh(SPOTIFY, ss.spotify_tokens)
                tracks = spotify.playlist_tracks(ss.spotify_tokens, playlist_id)
            except spotify.SpotifyError:
                tracks = []
        cache[playlist_id] = tracks
    return cache[playlist_id]


def current_song() -> dict | None:
    """The Spotify song playing right now: {title, artist, image_url, thumb_url, playing, source}.

    In order: the song the in-page player names; your account's "currently playing" (also covers
    your phone/computer); the in-page player's song matched by length within the playlist; and
    last, the playlist's own cover.
    """
    now = ss.get("embed_now") or {}
    embed_playing = bool(now.get("playing"))
    context = now.get("context") or ""
    if embed_playing and context.startswith("spotify:playlist:") and (now.get("uri") or "").startswith("spotify:track:"):
        exact = next((t for t in own_playlist_tracks(context.rsplit(":", 1)[-1]) if t.get("uri") == now["uri"]), None)
        if exact and exact.get("image_url"):
            return {**exact, "playing": True, "source": "player"}
    if embed_playing and now.get("uri", "") and now["uri"].startswith("spotify:track:"):
        found = cover_for(now["uri"])
        if found:
            return {"title": found["title"], "artist": "", "image_url": found["image_url"],
                    "thumb_url": found["image_url"], "playing": True, "source": "player"}
    if SPOTIFY and ss.spotify_tokens:
        try:
            ss.spotify_tokens = spotify.ensure_fresh(SPOTIFY, ss.spotify_tokens)
            track = spotify.now_playing(ss.spotify_tokens)
        except spotify.SpotifyError as exc:
            if "expired" in str(exc) or "isn't connected" in str(exc):
                ss.spotify_tokens = None
            track = None
        if track and track["is_playing"] and track["image_url"]:
            return {"title": track["title"], "artist": track["artist"], "image_url": track["image_url"],
                    "thumb_url": track["image_url"], "playing": True, "source": "account"}
    if embed_playing and context.startswith("spotify:playlist:"):
        pid = context.rsplit(":", 1)[-1]
        match = spotify.match_by_duration(own_playlist_tracks(pid), now.get("duration") or 0)
        if match and match["image_url"]:
            return {**match, "playing": True, "source": "player"}
        for pl in ss.get("playlists") or []:
            if pl["id"] == pid and pl.get("image_large"):
                return {"title": pl["name"], "artist": "Playlist", "image_url": pl["image_large"],
                        "thumb_url": pl.get("image") or pl["image_large"], "playing": True, "source": "playlist"}
    if embed_playing and context:
        found = cover_for(context)
        if found:
            return {"title": found["title"], "artist": "", "image_url": found["image_url"],
                    "thumb_url": found["image_url"], "playing": True, "source": "playlist"}
    return None


@st.fragment(run_every=5)
def current_song_box() -> None:
    """Every 5 seconds: show the current Spotify song (top right) and use its cover as the background."""
    song = current_song() if ((SPOTIFY and ss.spotify_tokens) or (ss.music_source or {}).get("kind") == "spotify") else None
    album_art(song["image_url"] if song else None, ss.settings["album_art_background"])
    with st.container(key="panel_song"):
        c1, c2 = st.columns([1, 3], vertical_alignment="center", gap="small")
        if song and song.get("thumb_url"):
            c1.image(song["thumb_url"], width=72)
        else:
            c1.html('<div class="cp-song-blank">♪</div>')
        with c2:
            if song:
                st.html(
                    f'<div class="cp-song-title">{html.escape(song["title"])}</div>'
                    f'<div class="cp-song-artist">{html.escape(song["artist"])}</div>'
                )
            elif ss.music_source:
                st.html(
                    f'<div class="cp-song-title">{html.escape(ss.music_source["label"])}</div>'
                    '<div class="cp-song-artist">Not playing</div>'
                )
            else:
                st.html('<div class="cp-song-title">Nothing playing</div>'
                        '<div class="cp-song-artist">Pick a playlist or paste a link</div>')
        src = ss.music_source or {}
        uri = src.get("spotify_uri") or ""
        uris = None
        if uri.startswith("spotify:playlist:"):
            uris = [t["uri"] for t in own_playlist_tracks(uri.rsplit(":", 1)[-1]) if t.get("uri")] or None
        player({
            "has_music": bool(src),
            "kind": src.get("kind"),
            "playlist": bool(src.get("playlist_id")) or uri.startswith(("spotify:playlist:", "spotify:album:")),
            "context": uri if uris else None,
            "uris": uris,
        })


if result.done:
    record_session(result.done)

if result.done and ss.settings["auto_check_tasks"] and task_now:
    task_now["done"] = True
    st.rerun()


# ------------------------------------------------------------------ left: all your Spotify playlists

def load_playlists(force: bool = False) -> None:
    if ss.get("playlists") is not None and not force:
        return
    try:
        ss.spotify_tokens = spotify.ensure_fresh(SPOTIFY, ss.spotify_tokens)
        ss.playlists = spotify.my_playlists(ss.spotify_tokens)
        ss.playlists_error = None
    except spotify.SpotifyError as exc:
        ss.playlists, ss.playlists_error = [], str(exc)


def play_playlist(pl: dict) -> None:
    error = set_music(f"https://open.spotify.com/playlist/{pl['id']}")
    if error:
        st.toast(error, icon="⚠️")
    else:
        ss.music_source = {**ss.music_source, "label": pl["name"]}
        ss.music_toast = pl["name"]


with left, st.container(key="panel_playlists"):
    t1, t2 = st.columns([5, 1], vertical_alignment="center")
    t1.html('<div class="cp-panel-title">All playlists</div>')
    if not SPOTIFY:
        st.caption("Add your Spotify developer keys to this app's Secrets to see your playlists here (steps in the README).")
    elif not ss.spotify_tokens:
        st.link_button("Connect Spotify", spotify.authorize_url(SPOTIFY), type="primary", width="stretch")
        st.caption("Read-only. Spotify opens in a new tab; after you agree, keep using that tab.")
    elif not spotify.has_playlist_access(ss.spotify_tokens):
        st.caption("custom-pom needs permission to read your playlists. Reconnect once:")
        st.link_button("Reconnect Spotify", spotify.authorize_url(SPOTIFY), type="primary", width="stretch")
    else:
        if t2.button("↻", key="pl_refresh", help="Reload your playlists"):
            load_playlists(force=True)
        load_playlists()
        if ss.get("playlists_error"):
            st.caption(f"⚠️ {ss.playlists_error}")
        elif not ss.playlists:
            st.caption("No playlists found on your Spotify.")
        current_uri = (ss.music_source or {}).get("spotify_uri")
        with st.container(height=620, border=False):
            seen: set[str] = set()
            for pl in ss.get("playlists") or []:
                if pl["id"] in seen:  # the same playlist can be listed twice
                    continue
                seen.add(pl["id"])
                is_current = current_uri == f"spotify:playlist:{pl['id']}"
                with st.container(key=f"pl_{pl['id']}_cur" if is_current else f"pl_{pl['id']}"):
                    c1, c2 = st.columns([1, 4], vertical_alignment="center", gap="small")
                    if pl["image"]:
                        c1.image(pl["image"], width=48)
                    else:
                        c1.html('<div class="cp-pl-blank">♪</div>')
                    c2.button(pl["name"], key=f"plb_{pl['id']}", on_click=play_playlist, args=(pl,), width="stretch")
                    bits = [f"{pl['count']} songs" if pl["count"] is not None else None, pl["owner"] or None]
                    c2.caption(" · ".join(b for b in bits if b))


# ------------------------------------------------------------------ right: paste a link, then tasks

def load_link() -> None:
    error = set_music(ss.get("link_box", ""))
    if error:
        ss.link_error = error
    else:
        ss.link_error = None
        ss.music_toast = ss.music_source["label"] if ss.music_source else None
        if ss.music_source and ss.music_source["kind"] == "youtube":
            ss.yt_history, err = history.record(GITHUB, ss.yt_history, ss.music_url)
            saved = next((e for e in ss.yt_history if e["url"] == ss.music_url), None)
            if saved and saved["title"] != ss.music_url:
                ss.music_source = {**ss.music_source, "label": saved["title"]}
                ss.music_toast = saved["title"]
            if err:
                st.toast(err, icon="⚠️")


with right:
    current_song_box()
    with st.container(key="panel_link"):
        st.html('<div class="cp-panel-title">YouTube / Spotify link</div>')
        with st.form("link_form", border=False, clear_on_submit=False):
            st.text_input(
                "Paste a Spotify, YouTube or .mp3 link",
                key="link_box",
                placeholder="https://open.spotify.com/playlist/…",
                label_visibility="collapsed",
            )
            st.form_submit_button("Play this link", key="link_go", on_click=load_link, width="stretch")
        if ss.get("link_error"):
            st.caption(f"⚠️ {ss.link_error}")
        if ss.music_source:
            n1, n2 = st.columns([3, 1], vertical_alignment="center")
            n1.caption(f"Now loaded: **{ss.music_source['label']}**")
            if n2.button("Remove", key="link_remove"):
                set_music("")
                st.rerun()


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


with right, st.container(key="panel_tasks"):
    st.html('<div class="cp-panel-title">Tasks</div>')
    st.text_input(
        "Add a task", key="new_task", on_change=add_task, max_chars=120,
        placeholder="What are you working on? (press Enter)", label_visibility="collapsed",
    )
    shown = sorted(ss.tasks, key=lambda t: t["done"]) if ss.settings["check_to_bottom"] else ss.tasks
    for task in shown:
        is_current = task_now is not None and task["id"] == task_now["id"]
        with st.container(key="task_current" if is_current else f"task_{task['id']}"):
            c1, c2 = st.columns([8, 1], vertical_alignment="center")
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
    st.caption("Saved in this browser.")


if label := ss.pop("music_toast", None):
    st.toast(f"Loaded {label}. It plays when you press START, or tap ▶ to listen now.", icon="🎵")

# After each focus session: ask for a 1-5 star rating while the break runs.
if ss.get("rate_pending"):
    rating_dialog(ss.rate_pending)

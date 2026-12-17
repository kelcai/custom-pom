from pom import spotify
from pom.settings import DEFAULTS, clean_settings, clean_tasks


def test_defaults_are_25_5_and_automatic():
    assert DEFAULTS["focus_min"] == 25 and DEFAULTS["short_min"] == 5
    assert DEFAULTS["auto_breaks"] and DEFAULTS["auto_focus"]


def test_clean_settings_clamps_and_ignores_junk():
    s = clean_settings({"focus_min": 999, "short_min": 0, "long_min": "x", "auto_breaks": False, "bell_volume": True})
    assert s["focus_min"] == 180 and s["short_min"] == 1 and s["long_min"] == DEFAULTS["long_min"]
    assert s["auto_breaks"] is False and s["bell_volume"] == DEFAULTS["bell_volume"]
    assert clean_settings(None) == DEFAULTS


def test_clean_tasks():
    tasks = clean_tasks([{"text": "  read ch 3 "}, {"text": ""}, "junk", {"id": "abc123", "text": "x", "done": 1}])
    assert [t["text"] for t in tasks] == ["read ch 3", "x"]
    assert tasks[1]["id"] == "abc123" and tasks[1]["done"] is True
    assert clean_tasks({"not": "a list"}) == []


def test_oauth_state_roundtrip():
    cfg = spotify.SpotifyConfig("id", "secret", "https://x.streamlit.app/")
    state = spotify.make_state(cfg, now=1000)
    assert spotify.check_state(cfg, state, now=1100)
    assert not spotify.check_state(cfg, state, now=1000 + spotify.STATE_MAX_AGE + 1)
    assert not spotify.check_state(cfg, state.replace(".", "x", 1), now=1100)
    other = spotify.SpotifyConfig("id", "other-secret", "https://x.streamlit.app/")
    assert not spotify.check_state(other, state, now=1100)


def test_load_config_missing():
    assert spotify.load_config({}) is None
    cfg = spotify.load_config({"spotify": {"client_id": "a", "client_secret": "b", "redirect_uri": "c"}})
    assert cfg == spotify.SpotifyConfig("a", "b", "c")

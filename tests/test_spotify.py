from pom import spotify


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


def test_parse_now_playing_track():
    body = {
        "is_playing": True,
        "item": {
            "type": "track",
            "id": "abc",
            "name": "Song",
            "artists": [{"name": "A"}, {"name": "B"}],
            "album": {"name": "Alb", "images": [{"url": "small", "width": 64}, {"url": "big", "width": 640}]},
        },
    }
    np = spotify.parse_now_playing(body)
    assert np == {"id": "abc", "title": "Song", "artist": "A, B", "album": "Alb", "image_url": "big", "is_playing": True}


def test_parse_now_playing_empty():
    assert spotify.parse_now_playing({"is_playing": False, "item": None}) is None


def test_scope_is_read_only():
    assert spotify.SCOPES == "user-read-currently-playing"

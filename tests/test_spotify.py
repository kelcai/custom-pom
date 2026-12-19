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


def test_scopes_are_read_only():
    assert all(scope.startswith(("user-read-", "playlist-read-")) for scope in spotify.SCOPES.split())


def test_parse_playlist_handles_new_and_old_shapes():
    new = spotify.parse_playlist({"id": "p1", "name": "Study", "owner": {"display_name": "kelly"},
                                  "items": {"total": 12}, "images": [{"url": "big", "width": 640}, {"url": "small", "width": 60}]})
    assert new == {"id": "p1", "name": "Study", "owner": "kelly", "count": 12, "image": "small", "image_large": "big"}
    old = spotify.parse_playlist({"id": "p2", "name": "", "tracks": {"total": 3}, "images": None})
    assert old["name"] == "Untitled playlist" and old["count"] == 3 and old["image"] is None
    assert spotify.parse_playlist(None) is None


def test_has_playlist_access():
    assert spotify.has_playlist_access({"scope": "user-read-currently-playing playlist-read-private"})
    assert not spotify.has_playlist_access({"scope": "user-read-currently-playing"})
    assert spotify.has_playlist_access({"refresh_token": "r"})  # unknown until the next refresh


def test_uri_to_url():
    assert spotify.uri_to_url("spotify:track:abc") == "https://open.spotify.com/track/abc"
    assert spotify.uri_to_url("spotify:playlist:xyz") == "https://open.spotify.com/playlist/xyz"
    assert spotify.uri_to_url("nope") is None and spotify.uri_to_url(None) is None


def test_parse_track_and_match_by_duration():
    tracks = [
        spotify.parse_track({"uri": "spotify:track:a", "name": "Purple Rain", "artists": [{"name": "Prince"}], "duration_ms": 521000,
                             "album": {"images": [{"url": "s", "width": 64}, {"url": "L", "width": 640}]}}),
        spotify.parse_track({"uri": "spotify:track:b", "name": "Every Breath", "artists": [{"name": "The Police"}], "duration_ms": 253000, "album": {}}),
    ]
    assert tracks[0]["image_url"] == "L" and tracks[0]["thumb_url"] == "s"
    assert spotify.match_by_duration(tracks, 253400)["title"] == "Every Breath"
    assert spotify.match_by_duration(tracks, 100000) is None
    assert spotify.match_by_duration([], 1000) is None
    assert spotify.parse_track({"name": "no length"}) is None

import pytest

from pom.music import MusicLinkError, parse_music_link


@pytest.mark.parametrize(
    "url, video_id",
    [
        ("https://www.youtube.com/watch?v=4GFilTktGsA", "4GFilTktGsA"),
        ("https://youtu.be/4GFilTktGsA", "4GFilTktGsA"),
        ("youtube.com/watch?v=4GFilTktGsA&ab_channel=x", "4GFilTktGsA"),
        ("https://m.youtube.com/watch?v=4GFilTktGsA", "4GFilTktGsA"),
        ("https://www.youtube.com/embed/4GFilTktGsA", "4GFilTktGsA"),
        ("https://www.youtube.com/shorts/4GFilTktGsA", "4GFilTktGsA"),
        ("https://www.youtube.com/live/4GFilTktGsA?si=abc", "4GFilTktGsA"),
    ],
)
def test_youtube_videos(url, video_id):
    src = parse_music_link(url)
    assert src.kind == "youtube"
    assert src.video_id == video_id
    assert src.playlist_id is None


def test_youtube_start_time():
    assert parse_music_link("https://youtu.be/4GFilTktGsA?t=90").start == 90
    assert parse_music_link("https://www.youtube.com/watch?v=4GFilTktGsA&t=1m30s").start == 90


def test_youtube_playlist():
    src = parse_music_link("https://www.youtube.com/playlist?list=PLabc123")
    assert src.kind == "youtube" and src.video_id is None and src.playlist_id == "PLabc123"
    src = parse_music_link("https://www.youtube.com/watch?v=4GFilTktGsA&list=PLabc123")
    assert src.video_id == "4GFilTktGsA" and src.playlist_id == "PLabc123"


@pytest.mark.parametrize(
    "url, uri",
    [
        ("https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC", "spotify:track:4uLU6hMCjMI75M1A2tKUQC"),
        ("https://open.spotify.com/playlist/37i9dQZF1DWWQRwui0ExPn?si=x", "spotify:playlist:37i9dQZF1DWWQRwui0ExPn"),
        ("https://open.spotify.com/intl-de/album/1DFixLWuPkv3KT3TnV35m3", "spotify:album:1DFixLWuPkv3KT3TnV35m3"),
        ("https://open.spotify.com/embed/track/4uLU6hMCjMI75M1A2tKUQC", "spotify:track:4uLU6hMCjMI75M1A2tKUQC"),
        ("spotify:track:4uLU6hMCjMI75M1A2tKUQC", "spotify:track:4uLU6hMCjMI75M1A2tKUQC"),
    ],
)
def test_spotify(url, uri):
    src = parse_music_link(url)
    assert src.kind == "spotify" and src.spotify_uri == uri


def test_audio_file():
    src = parse_music_link("https://example.com/music/lofi%20beat.mp3?x=1")
    assert src.kind == "audio" and src.url.startswith("https://example.com/")


@pytest.mark.parametrize(
    "bad",
    ["", "   ", "https://example.com/page", "https://www.youtube.com/watch", "https://open.spotify.com/user/abc",
     "https://spotify.link/abc", "javascript:alert(1)", "https://youtube.com/watch?v=short"],
)
def test_bad_links(bad):
    with pytest.raises(MusicLinkError):
        parse_music_link(bad)

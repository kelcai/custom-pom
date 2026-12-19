from pom import history


def test_add_dedupes_and_orders_newest_first():
    e = history.add([], "https://www.youtube.com/watch?v=4GFilTktGsA", "A", now=1)
    e = history.add(e, "https://youtu.be/u-LZWxCYcKM", "B", now=2)
    e = history.add(e, "https://youtu.be/4GFilTktGsA", "A again", now=3)
    assert [x["title"] for x in e] == ["A again", "B"]


def test_non_youtube_ignored():
    assert history.video_key("https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC") is None
    entries, err = history.record(None, [], "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC")
    assert entries == [] and err is None


def test_playlist_key():
    assert history.video_key("https://www.youtube.com/playlist?list=PLabc123") == "list:PLabc123"


def test_remove_without_github():
    e = history.add([], "https://youtu.be/u-LZWxCYcKM", "B", now=2)
    e, err = history.remove(None, e, "https://www.youtube.com/watch?v=u-LZWxCYcKM")
    assert e == [] and err is None


def test_clean_drops_junk():
    assert history.clean([{"url": 5}, "x", {"url": "https://youtu.be/u-LZWxCYcKM", "title": "", "added": 1}]) == [
        {"url": "https://youtu.be/u-LZWxCYcKM", "title": "https://youtu.be/u-LZWxCYcKM", "added": 1}
    ]


def test_load_config():
    assert history.load_config({}) is None
    cfg = history.load_config({"github": {"token": "t"}})
    assert cfg.repo == "kelcai/custom-pom" and cfg.branch == "main"

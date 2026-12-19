from pom import library


def test_safe_name():
    assert library.safe_name("My Song (live)!.MP3") == "My_Song_live.mp3"
    assert library.safe_name("../../etc/passwd") == "passwd"
    assert library.safe_name("???.mp3") == "song.mp3"


def test_list_songs(tmp_path):
    music = tmp_path / "music"
    (music / "uploads").mkdir(parents=True)
    (music / "b_track.mp3").write_bytes(b"x")
    (music / "uploads" / "a.wav").write_bytes(b"x")
    (music / "notes.txt").write_text("x")
    songs = library.list_songs(music)
    assert [s["name"] for s in songs] == ["a", "b track"]
    assert songs[1]["url"] == "app/static/music/b_track.mp3"
    assert songs[0]["url"] == "app/static/music/uploads/a.wav"


def test_save_upload_rejects_non_audio():
    import pytest

    with pytest.raises(ValueError):
        library.save_upload("notes.txt", b"hi")


def test_delete_song(tmp_path):
    from pom.library import delete_song
    music = tmp_path / "static" / "music"
    (music / "uploads").mkdir(parents=True)
    (music / "a.mp3").write_bytes(b"x")
    (music / "uploads" / "b.mp3").write_bytes(b"x")
    assert delete_song("app/static/music/a.mp3", music) == "static/music/a.mp3"
    assert delete_song("app/static/music/uploads/b.mp3", music) is None
    assert not (music / "a.mp3").exists()

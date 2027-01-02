from pom import stats

H = 3600_000


def mk(id_, start_h, minutes=25, task="Math", rating=None, tz=-300):
    return {"id": id_, "start": int(start_h * H), "end": int(start_h * H + minutes * 60000), "tz": tz,
            "minutes": minutes, "task": task, "rating": rating}


def test_merge_keeps_rating_and_dedupes():
    a = [mk("a", 10), mk("b", 11)]
    b = [mk("a", 10, rating=4)]
    m = stats.merge(a, b)
    assert [x["id"] for x in m] == ["a", "b"] and m[0]["rating"] == 4


def test_summary_and_by_task():
    s = [mk("a", 10, rating=5), mk("b", 11, task="Essay", rating=3), mk("c", 12, minutes=50, rating=None)]
    summ = stats.summary(s)
    assert summ["sessions"] == 3 and summ["minutes"] == 100 and summ["avg_rating"] == 4
    rows = stats.by_task(s)
    assert rows[0] == {"Task": "Math", "Sessions": 2, "Minutes": 75, "Avg rating": 5.0}


def test_by_hour_uses_local_time():
    # 15:00 UTC with tz -300 (UTC-5) is 10:00 local
    hours = stats.by_hour([mk("a", 15)])
    assert hours[10] == 1 and sum(hours) == 1


def test_new_session_and_rating():
    rec = stats.new_session(None, 10 * H, 60, 25, "  Bio ")
    assert rec["start"] == 10 * H - 25 * 60000 and rec["task"] == "Bio" and rec["rating"] is None
    out = stats.set_rating([rec], rec["id"], 4)
    assert out[0]["rating"] == 4


def test_clean_drops_bad():
    assert stats.clean([{"id": "x"}, "nope", {"id": "y", "end": 5, "rating": 9}]) == [
        {"id": "y", "start": 5, "end": 5, "tz": 0, "minutes": 0.0, "task": None, "rating": None}
    ]


def test_in_range_today():
    now = 100 * H
    s = [mk("old", 10, tz=0), mk("new", 99, tz=0)]
    assert [x["id"] for x in stats.in_range(s, 1, now)] == ["new"]
    assert len(stats.in_range(s, None, now)) == 2


def test_delete_hides_session_and_survives_merge():
    s = [mk("a", 10), mk("b", 11, rating=4)]
    out = stats.delete(s, ["a"])
    assert [x["id"] for x in stats.active(out)] == ["b"]
    # an older copy without the delete (another browser, the repo) can't bring it back
    merged = stats.merge(s, out)
    assert [x["id"] for x in stats.active(merged)] == ["b"]
    assert stats.merge(out, s)[0]["deleted"] is True
    # a rating from the other copy is still kept alongside the delete
    rated = stats.merge([mk("a", 10, rating=5)], out)
    assert rated[0]["deleted"] is True and rated[0]["rating"] == 5

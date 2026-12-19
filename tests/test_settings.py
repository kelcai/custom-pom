from pom.settings import DEFAULTS, clean_settings, clean_tasks


def test_defaults_are_25_5_and_automatic():
    assert DEFAULTS["focus_min"] == 25 and DEFAULTS["short_min"] == 5
    assert DEFAULTS["auto_breaks"] and DEFAULTS["auto_focus"]


def test_clean_settings_clamps_and_ignores_junk():
    s = clean_settings({"focus_min": 999, "short_min": 0, "long_min": "x", "auto_breaks": False, "alarm_volume": True})
    assert s["focus_min"] == 180 and s["short_min"] == 1 and s["long_min"] == DEFAULTS["long_min"]
    assert s["auto_breaks"] is False and s["alarm_volume"] == DEFAULTS["alarm_volume"]
    assert clean_settings(None) == DEFAULTS


def test_clean_tasks():
    tasks = clean_tasks([{"text": "  read ch 3 "}, {"text": ""}, "junk", {"id": "abc123", "text": "x", "done": 1}])
    assert [t["text"] for t in tasks] == ["read ch 3", "x"]
    assert tasks[1]["id"] == "abc123" and tasks[1]["done"] is True
    assert clean_tasks({"not": "a list"}) == []


def test_choices_and_colors():
    s = clean_settings({"alarm_sound": "bell", "focus_sound": "jazz", "color_focus": "#ABCDEF", "color_short": "red"})
    assert s["alarm_sound"] == "minecraft_levelup" and s["focus_sound"] == "none"
    assert s["color_focus"] == "#abcdef" and s["color_short"] == DEFAULTS["color_short"]

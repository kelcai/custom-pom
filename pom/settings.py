"""Timer settings: defaults, limits, and cleaning up values loaded from the browser."""

from __future__ import annotations

import re
import uuid
from typing import Any

# key -> (default, min, max)
NUMBER_SETTINGS: dict[str, tuple[int, int, int]] = {
    "focus_min": (25, 1, 180),
    "short_min": (5, 1, 60),
    "long_min": (15, 1, 90),
    "long_interval": (4, 1, 12),
    "alarm_volume": (50, 0, 100),
    "alarm_repeat": (1, 1, 10),
    "focus_sound_volume": (50, 0, 100),
    "music_volume": (60, 0, 100),
    "reminder_min": (0, 0, 60),
}
BOOL_SETTINGS: dict[str, bool] = {
    # "Default automatic": the timer never stops between sessions unless you press pause.
    "auto_breaks": True,
    "auto_focus": True,
    "auto_check_tasks": False,
    "check_to_bottom": True,
    "pause_music_on_break": True,
    "video_background": True,
    "youtube_captions": False,
    "dark_when_running": False,
    "notify": False,
    "album_art_background": True,
}
# key -> (default, allowed values)
CHOICE_SETTINGS: dict[str, tuple[str, tuple[str, ...]]] = {
    "alarm_sound": ("minecraft_levelup", ("minecraft_levelup",)),
    "focus_sound": ("none", ("none", "tick_slow", "tick_fast", "white_noise", "brown_noise")),
    "hour_format": ("24", ("24", "12")),
}
COLOR_SETTINGS: dict[str, str] = {
    "color_focus": "#ba4949",
    "color_short": "#38858a",
    "color_long": "#397097",
}

# Alarm sounds are files in static/alarms (see FILE_ALARMS in frontend/timer.js). Add new ones in both places.
ALARM_LABELS = {"minecraft_levelup": "Minecraft Level Up"}
FOCUS_SOUND_LABELS = {
    "none": "None",
    "tick_slow": "Ticking Slow",
    "tick_fast": "Ticking Fast",
    "white_noise": "White Noise",
    "brown_noise": "Brown Noise",
}
HOUR_LABELS = {"24": "24-hour", "12": "12-hour"}

DEFAULTS: dict[str, Any] = (
    {k: v[0] for k, v in NUMBER_SETTINGS.items()}
    | dict(BOOL_SETTINGS)
    | {k: v[0] for k, v in CHOICE_SETTINGS.items()}
    | dict(COLOR_SETTINGS)
)

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def clean_settings(raw: Any) -> dict[str, Any]:
    """Merge anything saved in the browser over the defaults, clamping bad values."""
    out = dict(DEFAULTS)
    if not isinstance(raw, dict):
        return out
    for key, (_, lo, hi) in NUMBER_SETTINGS.items():
        value = raw.get(key)
        if isinstance(value, bool):  # bool is an int subclass; never a valid number here
            continue
        if isinstance(value, (int, float)):
            out[key] = int(min(hi, max(lo, round(value))))
    for key in BOOL_SETTINGS:
        if isinstance(raw.get(key), bool):
            out[key] = raw[key]
    for key, (_, allowed) in CHOICE_SETTINGS.items():
        if raw.get(key) in allowed:
            out[key] = raw[key]
    for key in COLOR_SETTINGS:
        value = raw.get(key)
        if isinstance(value, str) and _HEX.match(value):
            out[key] = value.lower()
    return out


def clean_tasks(raw: Any) -> list[dict[str, Any]]:
    """Tasks are [{'id': str, 'text': str, 'done': bool}], capped to keep storage small."""
    if not isinstance(raw, list):
        return []
    tasks = []
    for item in raw[:100]:
        if isinstance(item, dict) and isinstance(item.get("text"), str) and item["text"].strip():
            tid = item.get("id")
            tasks.append(
                {
                    "id": tid if isinstance(tid, str) and tid.isalnum() and len(tid) <= 32 else new_task_id(),
                    "text": item["text"].strip()[:120],
                    "done": bool(item.get("done")),
                }
            )
    return tasks


def new_task_id() -> str:
    return uuid.uuid4().hex[:12]

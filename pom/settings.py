"""Timer settings: defaults, limits, and cleaning up values loaded from the browser."""

from __future__ import annotations

import uuid
from typing import Any

# key -> (default, min, max) for numbers; bools have (default, None, None)
NUMBER_SETTINGS: dict[str, tuple[int, int, int]] = {
    "focus_min": (25, 1, 180),
    "short_min": (5, 1, 60),
    "long_min": (15, 1, 90),
    "long_interval": (4, 1, 12),
    "bell_volume": (70, 0, 100),
    "music_volume": (60, 0, 100),
}
BOOL_SETTINGS: dict[str, bool] = {
    # "Default automatic": the timer never stops between sessions unless you press pause.
    "auto_breaks": True,
    "auto_focus": True,
    "pause_music_on_break": True,
    "video_background": True,
    "spotify_app_control": True,
}

DEFAULTS: dict[str, Any] = {k: v[0] for k, v in NUMBER_SETTINGS.items()} | dict(BOOL_SETTINGS)


def clean_settings(raw: Any) -> dict[str, Any]:
    """Merge anything saved in the browser over the defaults, clamping bad values."""
    out = dict(DEFAULTS)
    if not isinstance(raw, dict):
        return out
    for key, (_, lo, hi) in NUMBER_SETTINGS.items():
        value = raw.get(key)
        if isinstance(value, bool):  # bool is an int subclass; never a valid minute count
            continue
        if isinstance(value, (int, float)):
            out[key] = int(min(hi, max(lo, round(value))))
    for key in BOOL_SETTINGS:
        if isinstance(raw.get(key), bool):
            out[key] = raw[key]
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

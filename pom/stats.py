"""Study stats: one record per finished focus session.

A record: {id, start, end (epoch ms), tz (minutes east of UTC, from the browser),
minutes, task, rating (1-5 or None)}, plus "deleted": True once you delete it
from Stats (kept as a marker so an older copy elsewhere can't bring it back). Kept in the browser and, with a GitHub token,
in data/sessions.json in the repo.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

PATH = "data/sessions.json"
MAX_SESSIONS = 5000


def new_session(start_ms: float | None, end_ms: float, tz_min: int, minutes: float, task: str | None) -> dict:
    end_ms = int(end_ms)
    start_ms = int(start_ms) if start_ms else end_ms - int(minutes * 60000)
    return {
        "id": uuid.uuid4().hex[:12],
        "start": start_ms,
        "end": end_ms,
        "tz": int(tz_min),
        "minutes": round(float(minutes), 2),
        "task": (task or "").strip()[:200] or None,
        "rating": None,
    }


def clean(sessions) -> list[dict]:
    """Well-formed records, oldest first, one per id."""
    out, seen = [], set()
    if not isinstance(sessions, list):
        return out
    for s in sessions:
        if not isinstance(s, dict) or not isinstance(s.get("id"), str) or s["id"] in seen:
            continue
        try:
            end = int(s["end"])
            start = int(s.get("start") or end)
            minutes = float(s.get("minutes") or 0)
            tz = int(s.get("tz") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        rating = s.get("rating")
        rating = int(rating) if isinstance(rating, (int, float)) and 1 <= rating <= 5 else None
        task = s.get("task") if isinstance(s.get("task"), str) and s.get("task") else None
        seen.add(s["id"])
        rec = {"id": s["id"], "start": start, "end": end, "tz": tz, "minutes": minutes,
               "task": task, "rating": rating}
        if s.get("deleted") is True:
            rec["deleted"] = True
        out.append(rec)
    out.sort(key=lambda s: s["end"])
    return out[-MAX_SESSIONS:]


def merge(*lists) -> list[dict]:
    """Combine copies; for the same session, a rating on either side wins, and so does a delete."""
    by_id: dict[str, dict] = {}
    for lst in lists:
        for s in clean(lst):
            old = by_id.get(s["id"])
            if old is None:
                by_id[s["id"]] = s
                continue
            rec = s if (s["rating"] is not None and old["rating"] is None) else old
            if s.get("deleted") or old.get("deleted"):
                rec = {**rec, "deleted": True}
            by_id[s["id"]] = rec
    return clean(list(by_id.values()))


def delete(sessions: list[dict], ids) -> list[dict]:
    """Mark these sessions deleted. They drop out of every stat but stay as markers."""
    ids = set(ids)
    return [{**s, "deleted": True} if s["id"] in ids else s for s in sessions]


def active(sessions: list[dict]) -> list[dict]:
    """The sessions that count: everything not deleted."""
    return [s for s in sessions if not s.get("deleted")]


def set_rating(sessions: list[dict], session_id: str, rating: int | None) -> list[dict]:
    return [{**s, "rating": rating} if s["id"] == session_id else s for s in sessions]


def local_start(s: dict) -> datetime:
    return datetime.fromtimestamp(s["start"] / 1000, timezone(timedelta(minutes=s["tz"])))


def in_range(sessions: list[dict], days: int | None, now_ms: float) -> list[dict]:
    """Sessions in the last `days` days (by the browser's calendar; 1 = today). None = all."""
    if not days or not sessions:
        return list(sessions)
    tz = timezone(timedelta(minutes=sessions[-1]["tz"]))
    today = datetime.fromtimestamp(now_ms / 1000, tz).date()
    first = today - timedelta(days=days - 1)
    return [s for s in sessions if local_start(s).date() >= first]


def summary(sessions: list[dict]) -> dict:
    rated = [s["rating"] for s in sessions if s["rating"]]
    total = sum(s["minutes"] for s in sessions)
    return {
        "sessions": len(sessions),
        "minutes": total,
        "avg_minutes": total / len(sessions) if sessions else 0,
        "avg_rating": sum(rated) / len(rated) if rated else None,
        "rated": len(rated),
    }


def by_hour(sessions: list[dict]) -> list[int]:
    """Sessions started in each hour of the day (0-23, local time)."""
    c = Counter(local_start(s).hour for s in sessions)
    return [c.get(h, 0) for h in range(24)]


def part_of_day(hour: int) -> str:
    if 5 <= hour < 12:
        return "Morning"
    if 12 <= hour < 17:
        return "Afternoon"
    if 17 <= hour < 21:
        return "Evening"
    return "Night"


def by_day(sessions: list[dict], days: int, now_ms: float) -> list[tuple[str, float]]:
    """Focus minutes on each of the last `days` days, oldest first."""
    tz = timezone(timedelta(minutes=sessions[-1]["tz"])) if sessions else timezone.utc
    today = datetime.fromtimestamp(now_ms / 1000, tz).date()
    totals: dict = defaultdict(float)
    for s in sessions:
        totals[local_start(s).date()] += s["minutes"]
    return [((today - timedelta(days=i)).isoformat(), totals.get(today - timedelta(days=i), 0.0))
            for i in range(days - 1, -1, -1)]


def by_task(sessions: list[dict]) -> list[dict]:
    """Per task: sessions, minutes, average rating. Most time first."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for s in sessions:
        groups[s["task"] or "(no task)"].append(s)
    rows = []
    for task, items in groups.items():
        rated = [s["rating"] for s in items if s["rating"]]
        rows.append({
            "Task": task,
            "Sessions": len(items),
            "Minutes": round(sum(s["minutes"] for s in items)),
            "Avg rating": round(sum(rated) / len(rated), 1) if rated else None,
        })
    rows.sort(key=lambda r: r["Minutes"], reverse=True)
    return rows

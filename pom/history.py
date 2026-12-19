"""Every YouTube link you play, kept in a JSON file in your GitHub repo.

Streamlit Cloud forgets files when the app restarts, so the list is saved with GitHub's
API (data/youtube_history.json on the main branch). That needs a GitHub token in the
app's Secrets:

    [github]
    token = "github_pat_..."      # fine-grained token: this repo only, Contents read & write
    repo = "kelcai/custom-pom"     # optional
    branch = "main"                # optional

Without a token the list is still kept in this browser.
"""

from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass

import requests

from .music import MusicLinkError, parse_music_link

PATH = "data/youtube_history.json"
API = "https://api.github.com"
MAX_ENTRIES = 500


@dataclass(frozen=True)
class GitHubConfig:
    token: str
    repo: str = "kelcai/custom-pom"
    branch: str = "main"


def load_config(secrets) -> GitHubConfig | None:
    try:
        section = secrets["github"]
        token = section["token"]
    except (KeyError, FileNotFoundError, TypeError, AttributeError):
        return None
    if not token:
        return None
    return GitHubConfig(token=str(token), repo=str(section.get("repo") or "kelcai/custom-pom"),
                        branch=str(section.get("branch") or "main"))


def explain(exc: Exception, doing: str) -> str:
    """A readable reason a GitHub call failed."""
    resp = getattr(exc, "response", None)
    code = getattr(resp, "status_code", None)
    why = {
        401: "the token in Secrets isn't valid (expired or mistyped)",
        403: "the token can't write to this repo. Give it access to custom-pom with Contents: Read and write",
        404: "the token can't see the repo. Give it access to custom-pom (or check repo = \"owner/name\" in Secrets)",
    }.get(code)
    if why:
        return f"Couldn't {doing} on GitHub: {why}."
    return f"Couldn't {doing} on GitHub ({code or exc.__class__.__name__})."


def video_key(url: str) -> str | None:
    """A stable id for a YouTube link (video or playlist), or None if it isn't YouTube."""
    try:
        src = parse_music_link(url)
    except MusicLinkError:
        return None
    if src.kind != "youtube":
        return None
    return f"list:{src.playlist_id}" if src.playlist_id else f"video:{src.video_id}"


def clean(entries) -> list[dict]:
    """Keep well-formed entries, newest first, one per video/playlist."""
    out, seen = [], set()
    if not isinstance(entries, list):
        return out
    for e in sorted((e for e in entries if isinstance(e, dict)), key=lambda e: e.get("added") or 0, reverse=True):
        url = e.get("url")
        key = video_key(url) if isinstance(url, str) else None
        if not key or key in seen:
            continue
        seen.add(key)
        title = e.get("title") if isinstance(e.get("title"), str) and e.get("title") else url
        out.append({"url": url, "title": title[:200], "added": int(e.get("added") or 0)})
    return out[:MAX_ENTRIES]


def add(entries: list[dict], url: str, title: str | None, now: float | None = None) -> list[dict]:
    """Put a link at the top of the list (moving it up if it's already there)."""
    entry = {"url": url, "title": title or url, "added": int(now if now is not None else time.time())}
    return clean([entry, *entries])


def merge(*lists) -> list[dict]:
    return clean([e for lst in lists for e in (lst or [])])


def youtube_title(url: str) -> str | None:
    try:
        r = requests.get("https://www.youtube.com/oembed", params={"url": url, "format": "json"}, timeout=5)
        if r.ok:
            return r.json().get("title") or None
    except (requests.RequestException, ValueError):
        pass
    return None


def _headers(cfg: GitHubConfig) -> dict:
    return {"Authorization": f"Bearer {cfg.token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"}


def fetch_json(cfg: GitHubConfig, path: str):
    """A JSON file from the repo and its sha (None, None if it doesn't exist yet)."""
    r = requests.get(f"{API}/repos/{cfg.repo}/contents/{path}", params={"ref": cfg.branch},
                     headers=_headers(cfg), timeout=10)
    if r.status_code == 404:
        return None, None
    r.raise_for_status()
    body = r.json()
    try:
        data = json.loads(base64.b64decode(body.get("content") or "").decode("utf-8") or "null")
    except ValueError:
        data = None
    return data, body.get("sha")


def save_json(cfg: GitHubConfig, path: str, data, sha: str | None, message: str) -> str | None:
    """Write a JSON file to the repo. Returns the new sha."""
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    payload = {"message": message, "content": base64.b64encode(text.encode("utf-8")).decode("ascii"),
               "branch": cfg.branch}
    if sha:
        payload["sha"] = sha
    r = requests.put(f"{API}/repos/{cfg.repo}/contents/{path}", json=payload, headers=_headers(cfg), timeout=10)
    r.raise_for_status()
    return (r.json().get("content") or {}).get("sha")


def fetch(cfg: GitHubConfig) -> tuple[list[dict], str | None]:
    """The saved YouTube list and the file's sha."""
    data, sha = fetch_json(cfg, PATH)
    return clean(data or []), sha


def save(cfg: GitHubConfig, entries: list[dict], sha: str | None, title: str) -> str | None:
    return save_json(cfg, PATH, clean(entries), sha, f"YouTube links: {title[:60]}")


def record(cfg: GitHubConfig | None, local: list[dict], url: str) -> tuple[list[dict], str | None]:
    """Add a YouTube link to the list (and to GitHub if set up). Returns (list, error)."""
    if not video_key(url):
        return local, None
    title = youtube_title(url)
    entries = add(local, url, title)
    if not cfg:
        return entries, None
    try:
        remote, sha = fetch(cfg)
        entries = add(merge(remote, local), url, title)
        try:
            save(cfg, entries, sha, title or url)
        except requests.HTTPError as exc:
            if exc.response is not None and exc.response.status_code == 409:  # changed meanwhile: retry once
                remote, sha = fetch(cfg)
                entries = add(merge(remote, local), url, title)
                save(cfg, entries, sha, title or url)
            else:
                raise
    except requests.RequestException as exc:
        return entries, explain(exc, "save the link") + " Kept in this browser."
    return entries, None


def remove(cfg: GitHubConfig | None, local: list[dict], url: str) -> tuple[list[dict], str | None]:
    """Take a link off the list (and off GitHub if set up). Returns (list, error)."""
    key = video_key(url)
    entries = [e for e in local if video_key(e["url"]) != key]
    if not cfg:
        return entries, None
    try:
        remote, sha = fetch(cfg)
        kept = [e for e in merge(remote, entries) if video_key(e["url"]) != key]
        if any(video_key(e["url"]) == key for e in remote):
            save(cfg, kept, sha, f"remove {url}")
        entries = kept
    except requests.RequestException as exc:
        return entries, explain(exc, "remove the link") + " Removed in this browser."
    return entries, None


def delete_file(cfg: GitHubConfig, path: str) -> str | None:
    """Delete a file from the repo (used for songs in static/music). Returns an error or None."""
    try:
        r = requests.get(f"{API}/repos/{cfg.repo}/contents/{path}", params={"ref": cfg.branch},
                         headers=_headers(cfg), timeout=10)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        sha = r.json().get("sha")
        d = requests.delete(f"{API}/repos/{cfg.repo}/contents/{path}", headers=_headers(cfg), timeout=10,
                            json={"message": f"Delete song {path.rsplit('/', 1)[-1]}", "sha": sha, "branch": cfg.branch})
        d.raise_for_status()
    except requests.RequestException as exc:
        return explain(exc, "delete the song") + " It may come back after the app restarts."
    return None

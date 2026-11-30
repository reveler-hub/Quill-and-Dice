"""Tell the player when a newer version of the game is out.

The game asks GitHub for the latest release when it starts and then every hour, in the background. If it's newer
than this copy, the app shows a popup with a link to the release notes (the changelog). The check sends GitHub
nothing about the player or their game: just a plain request with a generic name for the client. If there's no
internet, or GitHub doesn't answer, nothing happens.

None of this reaches the game: no story log entry, nothing in the save, nothing sent to the GM. The only thing
kept is which version the player was already told about, so "Not now" stays quiet until an even newer one is out.
It lives in its own small file next to the saves (not a .json file, so the save list never mistakes it for one).

Settings:
    QUILL_UPDATE_CHECK=0    no checks at all
    QUILL_UPDATE_URL        (for testing) where to ask instead of GitHub, e.g. tools/pretend_github.py
    QUILL_UPDATE_EVERY      (for testing) seconds between checks instead of an hour
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import __version__

REPO = "reveler-hub/Quill-and-Dice"
GITHUB_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
EVERY = 60 * 60  # seconds between checks
TIMEOUT = 5  # seconds to wait for an answer
MOST = 1_000_000  # bytes of answer to read at most
USER_AGENT = "Quill-and-Dice-update-check"  # (GitHub asks every client to name itself; nothing personal)


@dataclass
class Release:
    version: str  # "0.2.0"
    url: str  # the release page, with its notes: the changelog


def enabled() -> bool:
    return os.environ.get("QUILL_UPDATE_CHECK", "1").strip() != "0"


def every() -> float:
    """Seconds between checks: an hour, or QUILL_UPDATE_EVERY (at least 5) for testing."""
    try:
        return max(5.0, float(os.environ["QUILL_UPDATE_EVERY"]))
    except (KeyError, ValueError):
        return float(EVERY)


def parse_version(text) -> tuple[int, ...] | None:
    """ "v0.2.0" or "0.2" -> (0, 2, 0); anything else (a typo, "beta") -> None."""
    m = re.fullmatch(r"v?(\d{1,6})(?:\.(\d{1,6}))?(?:\.(\d{1,6}))?", str(text).strip())
    return tuple(int(n or 0) for n in m.groups()) if m else None


def fetch_latest(url: str | None = None) -> Release | None:
    """The latest release, as GitHub (or the pretend one) reports it, or None if it can't be had."""
    official = url is None and not os.environ.get("QUILL_UPDATE_URL")
    url = url or os.environ.get("QUILL_UPDATE_URL") or GITHUB_URL
    if not url.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        return None
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:  # (the URL is checked above)
            data = json.loads(answer.read(MOST))
    except (OSError, ValueError, urllib.error.URLError):
        return None  # offline, GitHub down, no release yet (404), or a garbled answer: say nothing
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        return None
    tag, page = data.get("tag_name"), data.get("html_url")
    if parse_version(tag) is None or not isinstance(page, str):
        return None
    if official and not page.startswith(f"https://github.com/{REPO}/"):
        return None  # only ever open GitHub's own page for this game
    if not page.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        return None
    return Release(version=str(tag).strip().lstrip("v"), url=page)


def _notes_path() -> Path:
    from . import state  # (the save folder can be changed with QUILL_SAVES)
    return state.SAVE_DIR / ".update-check"


def told_about() -> str | None:
    """The newest version the player has already seen the popup for."""
    try:
        version = json.loads(_notes_path().read_text()).get("told_about")
    except (OSError, ValueError, AttributeError):
        return None
    return version if parse_version(version) else None


def remember(version: str) -> None:
    """The player saw the popup for this version (either answer): don't show it again for it."""
    path = _notes_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"told_about": version}))
    except OSError:
        pass  # can't write it: the worst case is being told again


def newer_release(url: str | None = None) -> Release | None:
    """A release newer than this copy that the player hasn't been told about yet, or None."""
    if not enabled():
        return None
    latest = fetch_latest(url)
    if latest is None or parse_version(latest.version) <= parse_version(__version__):
        return None
    seen = told_about()
    if seen and parse_version(latest.version) <= parse_version(seen):
        return None
    return latest

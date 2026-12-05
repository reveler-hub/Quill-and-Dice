"""Tell the player when a newer version of the game is out.

The game asks GitHub for the latest release when it starts and then every hour, in the background. If it's newer
than this copy, the app shows a popup with a link to the release notes (the changelog). The check sends GitHub
nothing about the player or their game: just a plain request with a generic name for the client. If there's no
internet, or GitHub doesn't answer, nothing happens.

None of this reaches the game: no story log entry, nothing in the save, nothing sent to the GM. The only thing
kept is which version the player was already told about, so "Not now" stays quiet until an even newer one is out.
It lives in its own small file next to the saves (not a .json file, so the save list never mistakes it for one).

"Update now" closes the game (it's saved first), and then, back in the terminal, installs the new version the way
this copy was installed: `uv tool upgrade quill-and-dice`, or `git pull` and the package install for a copy made
with git. Then it starts the game again. Updating after the game has closed means no file is replaced while the
game is using it.

On Windows a program's file can't be replaced while it runs, and the `quill` launcher is still open when this
code runs, so the step that reinstalls it (uv's upgrade, or pip in a git copy, after its `git pull`) is handed over
to a new PowerShell window: it waits for the game to close, runs the step (trying again for a little while if the
launcher hasn't let go yet), and starts the game again there.

Settings:
    update_check = false    (in the settings file) no checks at all
    QUILL_UPDATE_URL        (for testing) where to ask instead of GitHub (the tests use a pretend one)
    QUILL_UPDATE_EVERY      (for testing) seconds between checks instead of an hour
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import __version__, settings

REPO = "reveler-hub/Quill-and-Dice"
PACKAGE = "quill-and-dice"  # the name uv installs it under
PROJECT = Path(__file__).resolve().parent.parent  # the game's folder, for a copy made with git
WINDOWS = os.name == "nt"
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
    return settings.get("update_check") is not False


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
    from . import state  # (the save folder can be changed in the settings)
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


# ── Updating ────────────────────────────────────────────────────────────────
def how_installed() -> str | None:
    """"uv" (uv tool install), "git" (a copy made with git), "download" (the double-click download, with Python
    inside), or None when the game can't tell."""
    if getattr(sys, "frozen", False):  # (PyInstaller sets this in the download)
        return "download"
    if (Path(sys.prefix) / "uv-receipt.toml").is_file():  # (uv leaves this note in the game's environment)
        return "uv"
    if (PROJECT / ".git").exists() and (PROJECT / "pyproject.toml").is_file():
        return "git"
    return None


def _find_uv() -> str | None:
    found = shutil.which("uv")
    if found:
        return found
    name = "uv.exe" if WINDOWS else "uv"
    for folder in (Path.home() / ".local" / "bin", Path.home() / ".cargo" / "bin"):  # (where uv installs itself)
        if (folder / name).is_file():
            return str(folder / name)
    return None


def update_steps(how: str | None = None) -> list[tuple[list[str], Path | None]] | None:
    """The commands that install the newest version, with the folder to run each in, or None if the game can't
    update itself (and the player is shown what to run instead)."""
    how = how if how is not None else how_installed()
    if how == "uv":
        uv = _find_uv()
        if not uv:
            return None
        return [([uv, "tool", "upgrade", PACKAGE], None)]  # (on Windows, run from a new window: _hand_over)
    if how == "git":
        git = shutil.which("git")
        if not git:
            return None
        steps = [([git, "pull", "--ff-only"], PROJECT)]
        if sys.prefix != sys.base_prefix:  # in the game's virtual environment: install what the new version needs
            steps.append(([sys.executable, "-m", "pip", "install", "--quiet", "-r", "requirements.txt"], PROJECT))
        return steps
    return None


def by_hand(how: str | None = None) -> str:
    """How to update without the game's help."""
    how = how if how is not None else how_installed()
    if how == "uv":
        return f"uv tool upgrade {PACKAGE}"
    if how == "git":
        return "git pull, then pip install -r requirements.txt (in the game's folder)"
    if how == "download":
        return f"download the new version from https://github.com/{REPO}/releases/latest"
    return f"see https://github.com/{REPO}"


def _run(command: list[str], cwd: Path | None) -> int:
    """Run one update step, its output going straight to the terminal. (Tests replace this.)"""
    return subprocess.run(command, cwd=cwd, check=False).returncode  # (our own fixed commands)


def _restart() -> None:
    """Start the game again, as the new version. (Tests replace this.)"""
    os.execv(sys.executable, [sys.executable, "-m", "quill"])  # (this same Python, this game)


def _ps(word: str) -> str:
    """One word of a PowerShell command: as it is if plain, otherwise single-quoted."""
    return word if re.fullmatch(r"[\w.\-]+", word) else "'" + word.replace("'", "''") + "'"


def windows_script(command: list[str], version: str, pid: int, start: list[str] | None = None,
                   cwd: Path | None = None, again: str | None = None) -> str:
    """The PowerShell that runs the install step on Windows once this game (process pid) has closed, then starts the
    game (start) again. The step reinstalls quill.exe, which Windows won't let anyone replace while it runs."""
    version = version if parse_version(version) else "the new version"
    start = start or ["quill"]
    again = (again or " ".join(command)).replace("'", "''")
    return "\n".join([
        "$Host.UI.RawUI.WindowTitle = 'Updating Quill & Dice'",
        f"Write-Host 'Updating Quill & Dice to {version} (your game is saved)...'",
        f"Wait-Process -Id {int(pid)} -ErrorAction SilentlyContinue",
        *([f"Set-Location -LiteralPath {_ps(str(cwd))}"] if cwd else []),
        "$ok = $false",
        "for ($try = 1; $try -le 10; $try++) {",  # (the launcher can take a moment to let go of its file)
        "  & " + " ".join(_ps(w) for w in command),
        "  if ($LASTEXITCODE -eq 0) { $ok = $true; break }",
        "  Write-Host 'The game is still closing, trying again...'",
        "  Start-Sleep -Seconds 2",
        "}",
        "if ($ok) { Write-Host 'Updated. Starting the game again...'; & " + " ".join(_ps(w) for w in start) + " }",
        (f"else {{ Write-Host 'The update did not finish. Your game is saved and still works. Close every Quill & Dice "
         f"window and run: {again}'; Read-Host 'Press Enter to close this window' }}"),
    ])


def _hand_over(script: str) -> None:
    """Run the Windows update script in a new PowerShell window, which carries on after this game closes. (Tests
    replace this.)"""
    new_window = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10)
    subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                     creationflags=new_window, close_fds=True)


def update_and_restart(version: str) -> bool:
    """After the game has closed: install the new version, then start it again. False if that didn't work."""
    steps = update_steps()
    print(f"\nUpdating Quill & Dice to {version}…  (your game is saved)\n", flush=True)
    if steps is None:
        print(f"The game can't update this copy by itself. To update it, run: {by_hand()}")
        return False
    how = how_installed()
    # On Windows the step that reinstalls the game (uv's upgrade, or pip in a git copy's virtual environment) has to
    # replace quill.exe, which is still open: it goes on in a new window, after the game has closed.
    later = steps[-1] if WINDOWS and (how == "uv" or len(steps) > 1) else None
    for command, cwd in steps[:-1] if later else steps:
        try:
            code = _run(command, cwd)
        except OSError as e:
            code, why = None, str(e)
        else:
            why = f"{Path(command[0]).name} stopped with code {code}"
        if code != 0:
            print(f"\nThe update didn't finish ({why}). Your game is saved and still works.\n"
                  f"To update by hand, run: {by_hand()}")
            return False
    if later:
        command, cwd = later
        start, again = (["quill"], f"uv tool upgrade {PACKAGE}") if how == "uv" else (
            [sys.executable, "-m", "quill"], f"{' '.join(command)} (in {cwd})")
        try:
            _hand_over(windows_script(command, version, os.getpid(), start, cwd, again))
        except OSError as e:
            print(f"The update couldn't start ({e}). Your game is saved and still works.\n"
                  f"Close the game and run: {by_hand()}")
            return False
        print("The update carries on in a new window, and starts the game again there when it's done.")
        return True
    if WINDOWS:
        print("\nUpdated. Start the game again with: quill")
        return True
    print("\nUpdated. Starting the game again…\n", flush=True)
    try:
        _restart()
    except OSError:
        print("Start the game again with: quill")
    return True

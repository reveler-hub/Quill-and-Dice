"""The player's settings: settings.toml in their config folder.

The game writes the file on its first start, with every setting explained and switched off (behind a #), so
changing one is deleting the # and editing the value. A mistake in the file never stops the game: a setting it
can't use is left at its default, and the player is told which one and why.

A QUILL_<NAME> environment variable still wins, for one run (`QUILL_LANGUAGE=Spanish quill`); the tests use
them.

The API key isn't in settings.toml, so that file can be shared or shown safely. The game asks for it (or /apikey)
and keeps it in its own file next to it, `api-key`, readable only by the player's account. Only this game reads
that file, so Claude Code never picks the key up. ANTHROPIC_API_KEY still works, and wins.
"""

from __future__ import annotations

import contextlib
import os
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # (Python 3.10 has no TOML reader of its own)
    import tomli as tomllib


@dataclass(frozen=True)
class Setting:
    name: str
    kind: type  # str or bool
    help: str  # what it does and its default, written into the file above it
    example: str | bool  # the value shown in the file
    allowed: tuple[str, ...] = ()  # for words: the only ones it takes (empty: any)


SETTINGS = {s.name: s for s in (
    Setting("model", str, "Which Claude model tells the story. Default: claude-opus-5-5 with an API key, or Claude "
            "Code's own default with your Claude Code login. claude-sonnet-5-5 is cheaper and lighter on usage "
            "limits.", "claude-sonnet-5-5"),
    Setting("effort", str, 'How much thought the GM puts into each reply: "low" (the default), "medium" or '
            '"high". More is slower and costs more.', "medium", ("low", "medium", "high", "xhigh", "max")),
    Setting("language", str, "The language the GM tells the story in. Default: your computer's language. The "
            "game's own screens and /commands stay in English.", "Spanish"),
    Setting("backend", str, 'How the game reaches Claude: "api" (an API key) or "cli" (your Claude Code login). '
            "Default: the API key if there is one, otherwise Claude Code.", "cli", ("api", "cli")),
    Setting("saves", str, "The folder games are saved in. Default: the saves folder in the game's data folder "
            "(/settings shows where).", "~/Games/quill-and-dice"),
    Setting("update_check", bool, "Look for a newer version on GitHub when the game starts and every hour: true "
            "(the default) or false.", False),
    Setting("dev", bool, "The developer command /gm, which calls the GM's actions by hand and can hand out "
            "anything: false (the default) or true.", True),
)}

HEADER = """\
# Quill & Dice settings
#
# To use a setting, delete the # at the start of its line and change the value. Words go in "quotes";
# true and false don't. The game reads this file when it starts, so restart it after a change.
# In the game, /settings shows what each setting is now.
"""


def _config_dir() -> Path:
    """~/.config/quill-and-dice on Linux, Application Support on a Mac, AppData on Windows."""
    try:
        from platformdirs import user_config_dir
    except ImportError:  # (textual brings it, so this is only a fallback)
        return Path.home() / ".config" / "quill-and-dice"
    return Path(user_config_dir("quill-and-dice", appauthor=False))


FILE = _config_dir() / "settings.toml"
_loaded: dict | None = None  # what the file says, read once
_problems: list[str] = []  # what was wrong with it, to tell the player


def template() -> str:
    """The file as the game first writes it: every setting explained, and switched off."""
    parts = [HEADER]
    for s in SETTINGS.values():
        example = ("true" if s.example else "false") if s.kind is bool else f'"{s.example}"'
        parts.append("\n".join(textwrap.wrap(s.help, 100, initial_indent="# ", subsequent_indent="# "))
                     + f"\n# {s.name} = {example}\n")
    return "\n".join(parts)


def write_default() -> bool:
    """Write the settings file if there isn't one yet (never over one). True if it was written."""
    try:
        if FILE.exists():
            return False
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(template(), encoding="utf-8")
    except OSError:
        return False  # (a read-only home folder: the defaults still work)
    return True


def _check(s: Setting, value) -> tuple[bool, str | bool | None]:
    if s.kind is bool:
        return isinstance(value, bool), value
    if not isinstance(value, str) or not value.strip():
        return False, None
    value = value.strip()
    if s.allowed:
        return value.lower() in s.allowed, value.lower()
    return True, value


def _why_not(s: Setting) -> str:
    if s.kind is bool:
        return "it takes true or false (without quotes)"
    if s.allowed:
        return "it takes " + " or ".join(f'"{a}"' for a in s.allowed)
    return 'it takes words in "quotes"'


def read(path: Path) -> tuple[dict, list[str]]:
    """The settings in a file the game can use, and what's wrong with the rest (in plain words)."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}, []
    except (OSError, UnicodeDecodeError) as e:
        return {}, [f"Couldn't read the settings file {path} ({e}), so the game is using the default settings."]
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return {}, [f"The settings file {path} has a mistake ({e}), so the game is using the default settings."]
    values, problems = {}, []
    for name, value in data.items():
        s = SETTINGS.get(name)
        if s is None:
            problems.append(f'"{name}" in the settings file isn\'t a setting (check the spelling).')
            continue
        ok, cleaned = _check(s, value)
        if ok:
            values[name] = cleaned
        else:
            problems.append(f"{name} in the settings file was left at its default: {_why_not(s)}.")
    return values, problems


def _file() -> dict:
    global _loaded
    if _loaded is None:
        _loaded, found = read(FILE)
        _problems[:] = found
    return _loaded


def _from_env(s: Setting) -> str | bool | None:
    raw = os.environ.get("QUILL_" + s.name.upper(), "").strip()
    if not raw:
        return None
    if s.kind is bool:
        return raw.lower() not in ("0", "false", "no", "off")
    ok, cleaned = _check(s, raw)
    return cleaned if ok else None


def get(name: str):
    """A setting's value: its QUILL_ environment variable if set, else the file, else None (the default)."""
    s = SETTINGS[name]
    found = _from_env(s)
    return found if found is not None else _file().get(name)


def source(name: str) -> str:
    """Where a setting's value comes from: "env", "file" or "default"."""
    if _from_env(SETTINGS[name]) is not None:
        return "env"
    return "file" if name in _file() else "default"


def problems() -> list[str]:
    """What was wrong with the settings file, if anything."""
    _file()
    return list(_problems)


def reload() -> None:
    """Read the file again next time (after it changed, or in tests)."""
    global _loaded
    _loaded = None
    _problems.clear()


# ── The API key ─────────────────────────────────────────────────────────────
def key_file() -> Path:
    """Where a saved API key is kept: api-key, next to settings.toml."""
    return FILE.parent / "api-key"


def looks_like_key(text: str) -> bool:
    """Whether some text looks like a Claude API key (sk-ant-…, one word): catches pasting the wrong thing."""
    text = text.strip()
    return text.startswith("sk-ant-") and 20 <= len(text) <= 300 and not any(c.isspace() for c in text)


def saved_key() -> str | None:
    """The API key saved with /apikey, or None."""
    try:
        text = key_file().read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return text if looks_like_key(text) else None


def save_key(key: str) -> Path:
    """Keep the API key in its own file that only the player's account can read. Raises OSError if it can't."""
    path = key_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        os.chmod(path, 0o600)  # (closed before the key goes in, if an older file was more open)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(key.strip() + "\n")
    with contextlib.suppress(OSError):
        os.chmod(path, 0o600)
    return path


def forget_key() -> bool:
    """Delete the saved API key. True if there was one."""
    try:
        key_file().unlink()
    except FileNotFoundError:
        return False
    return True

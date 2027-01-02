"""The player's settings: settings.toml in their config folder.

The game writes the file on its first start, with every setting explained and switched off (behind a #), so
changing one is deleting the # and editing the value. A mistake in the file never stops the game: a setting it
can't use is left at its default, and the player is told which one and why.

A QUILL_<NAME> environment variable still wins, for one run (`QUILL_LANGUAGE=Spanish quill`); the tests use
them.

The API key isn't in settings.toml, so that file can be shared or shown safely. The game asks for it (or /apikey)
and keeps it in its own file next to it, `api-key` (or `gemini-key` for Gemini, `openrouter-key` for OpenRouter),
readable only by the player's account. Only this game reads those files, so the Claude CLI never picks the key up. ANTHROPIC_API_KEY still works,
and wins; the Gemini key only ever comes from its file (a GEMINI_API_KEY set for other programs is ignored).
"""

from __future__ import annotations

import contextlib
import os
import re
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
    Setting("model", str, "Which model tells the story. Default: claude-opus-5-5 with a Claude API key, Claude "
            "CLI's own default with your Claude CLI login, or gemini-4-hydrogen with Gemini (it moves down to "
            "smaller Gemini models when one is busy or used up). claude-sonnet-5-5 is cheaper and lighter on usage "
            "limits. A Claude model name only applies to Claude, a gemini- one "
            "only to Gemini, and a gpt- one only to ChatGPT (which otherwise uses the first model OpenAI lists for "
            "your plan).", "claude-sonnet-5-5"),
    Setting("effort", str, 'How much thought the GM puts into each reply: "low" (the default), "medium" or '
            '"high". More is slower and costs more.', "medium", ("low", "medium", "high", "xhigh", "max")),
    Setting("long_cache", bool, "With a Claude API key: keep Claude's cache of the story for an hour instead of 5 "
            "minutes, so a turn after a pause longer than 5 minutes doesn't pay full price. Writing the cache costs "
            "more each time (2x the normal input price instead of 1.25x), so it only pays off if you often pause "
            "between 5 minutes and an hour. false (the default) or true.", True),
    Setting("language", str, "The language the GM tells the story in. Default: your computer's language. The "
            "game's own screens and /commands stay in English.", "Spanish"),
    Setting("backend", str, 'Which GM, and how the game reaches it: "api" (a Claude API key), "cli" (your Claude '
            'CLI login), "gemini" (a Gemini API key), "chatgpt" (your ChatGPT plan: sign in with /switchgm), '
            '"openrouter" (an OpenRouter API key: many models, paid as you go) or "local" (a model on your own '
            "computer, experimental). "
            "Default: a Claude API key if there is one, otherwise the Claude CLI, otherwise a Gemini key.", "cli",
            ("api", "cli", "gemini", "chatgpt", "openrouter", "local")),
    Setting("openrouter_model", str, 'With backend = "openrouter": the model, as OpenRouter names it. Default: '
            "deepseek/deepseek-v4-flash (cheap, and good with the game's actions). It needs one that can use tools. "
            "/switchgm sets it.", "anthropic/claude-sonnet-5.5"),
    Setting("local_url", str, "Experimental, with backend = \"local\": the address of the program running your "
            "local model, ending in /v1. Ollama on this computer: http://localhost:11434/v1 (the default). On "
            "another computer at home, use its address, e.g. http://192.168.1.50:11434/v1. /switchgm sets it.",
            "http://192.168.1.50:11434/v1"),
    Setting("local_model", str, "Experimental, with backend = \"local\": the model's name as that program knows "
            "it, e.g. qwen3:8b for Ollama. /switchgm sets it.", "qwen3:8b"),
    Setting("saves", str, "The folder games are saved in. Default: the saves folder in the game's data folder "
            "(/settings shows where).", "~/Games/quill-and-dice"),
    Setting("dice", str, 'The dice in the story for each of your rolls, which wait for you to press Ctrl+R: '
            '"on roll" (the default: they flip when you press Ctrl+R, then land on your roll), "always" (their '
            'numbers change all the time they wait, too) or "still" (no flipping). They only show the roll: the '
            'game picks the numbers either way.',
            "always", ("on roll", "always", "still")),
    Setting("dice_look", str, 'How the dice in the story look: "ring" (the default: a ring of dots round the '
            'number, a dot for each side) or "wireframe" (the die\'s real shape drawn in fine dots, a d20 with '
            'twenty faces and a d6 a cube, tumbling as it rolls).', "wireframe", ("ring", "wireframe")),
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


def set_value(name: str, value: str | bool) -> None:
    """Write one setting into the file (switched on), keeping everything else in it as it was. Raises OSError."""
    s = SETTINGS[name]
    shown = ("true" if value else "false") if s.kind is bool else '"' + str(value).replace('"', "") + '"'
    write_default()
    lines = FILE.read_text(encoding="utf-8").splitlines()
    pattern = re.compile(rf"^\s*#?\s*{re.escape(name)}\s*=")
    on = [i for i, line in enumerate(lines) if pattern.match(line) and not line.lstrip().startswith("#")]
    off = [i for i, line in enumerate(lines) if pattern.match(line)]
    where = (on or off or [None])[0]
    if where is None:
        lines.append(f"{name} = {shown}")
    else:
        lines[where] = f"{name} = {shown}"
    FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    reload()


def reload() -> None:
    """Read the file again next time (after it changed, or in tests)."""
    global _loaded
    _loaded = None
    _problems.clear()


# ── The API keys ────────────────────────────────────────────────────────────
# kind is "claude" (api-key), "gemini" (gemini-key) or "openrouter" (openrouter-key): each in its own file next
# to settings.toml.
KEY_FILES = {"claude": "api-key", "gemini": "gemini-key", "openrouter": "openrouter-key"}


def key_file(kind: str = "claude") -> Path:
    """Where a saved API key is kept: api-key (Claude), gemini-key or openrouter-key, next to settings.toml."""
    return FILE.parent / KEY_FILES[kind]


def looks_like_key(text: str, kind: str = "claude") -> bool:
    """Whether some text looks like an API key of that kind, one word: catches pasting the wrong thing. A Claude key
    starts sk-ant-; an OpenRouter key sk-or-; a Gemini key is letters, digits, - and _ (today AIza…, but Google may
    change that)."""
    text = text.strip()
    if any(c.isspace() for c in text):
        return False
    if kind == "openrouter":
        return text.startswith("sk-or-") and 20 <= len(text) <= 300
    if kind == "gemini":
        return 30 <= len(text) <= 200 and not text.startswith("sk-ant-") and bool(re.fullmatch(r"[\w.-]+", text))
    return text.startswith("sk-ant-") and 20 <= len(text) <= 300


def saved_key(kind: str = "claude") -> str | None:
    """The API key saved with /apikey, or None."""
    try:
        text = key_file(kind).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return text if looks_like_key(text, kind) else None


def save_key(key: str, kind: str = "claude") -> Path:
    """Keep the API key in its own file that only the player's account can read. Raises OSError if it can't."""
    path = key_file(kind)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        os.chmod(path, 0o600)  # (closed before the key goes in, if an older file was more open)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(key.strip() + "\n")
    with contextlib.suppress(OSError):
        os.chmod(path, 0o600)
    return path


def forget_key(kind: str = "claude") -> bool:
    """Delete the saved API key. True if there was one."""
    try:
        key_file(kind).unlink()
    except FileNotFoundError:
        return False
    return True

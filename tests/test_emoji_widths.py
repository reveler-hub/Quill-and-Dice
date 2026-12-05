"""Emoji newer than Unicode 11 are measured differently by the game and by many terminals (and by the browser
terminal textual-serve uses), so the text after them shifts and stray blocks are left on screen."""

import re
from pathlib import Path

QUILL = Path(__file__).resolve().parent.parent / "quill"

# Symbols and Pictographs Extended-A: every emoji in it was added in Unicode 12 or later (🪙 🫙 🫐 🪨 🪓 🫥 ...).
TOO_NEW = re.compile("[\U0001FA70-\U0001FAFF]")


def test_no_emoji_newer_than_unicode_11():
    found = [f"{path.relative_to(QUILL.parent)}:{n}: {m.group()}"
             for path in sorted(QUILL.rglob("*.py"))
             for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
             for m in TOO_NEW.finditer(line)]
    assert not found, "use an older emoji (Unicode 11 or earlier) instead of:\n" + "\n".join(found)


def test_an_older_save_has_its_newer_emoji_swapped_when_loaded():
    from quill.character import premade
    from quill.state import GameState

    s = GameState(character=premade("fighter"))
    s.add_log("system", "🪙 Gained 4 gp · 🫙 You throw the Flask of Oil · 🪨 🪓 🫐 🫥")
    back = GameState.from_dict(s.to_dict())
    assert back.log[-1]["text"] == "💰 Gained 4 gp · 🏺 You throw the Flask of Oil · 🗿 ⚔ 🍇 👤"

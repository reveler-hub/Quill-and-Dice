"""/help shows the everyday commands; the optional combat shortcuts are on /help combat. Both start by saying the
player can just type what they do."""

from rich.text import Text

from quill import commands
from quill.character import premade
from quill.dice import Dice
from quill.state import GameState


def shown(line):
    return "\n".join(Text.from_markup(e.text).plain for e in commands.handle(GameState(premade()), Dice(), line).events)


def test_help_is_the_everyday_commands_and_points_to_the_combat_shortcuts():
    text = shown("/help")
    assert text.startswith("Just type what you do.")
    for cmd in ("/roll", "/end", "/rules", "/spells", "/learn", "/swap", "/copy", "/inspiration", "/help combat",
                "/newgame", "/load", "/settings", "/apikey"):
        assert cmd in text, cmd
    for cmd in ("/attack", "/cast", "/shove", "/dodge", "/use potion", "/equip", "/rest", "/check"):
        assert cmd not in text, cmd


def test_help_combat_lists_the_shortcuts_with_the_same_note():
    text = shown("/help combat")
    assert text.startswith("Just type what you do.") and "in a fight too" in text and "optional" in text
    for cmd in ("/attack", "/cast", "/shove", "/grapple", "/move", "/dodge", "/hide", "/use potion", "/throw",
                "/equip", "/feature", "/end", "/rest", "/check", "/save"):
        assert cmd in text, cmd
    assert shown("/help shortcuts") == text and shown("/help nonsense") == shown("/help")

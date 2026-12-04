"""Wording of what the GM's tools show the player."""

from quill import gm_tools
from quill.character import premade
from quill.dice import Dice
from quill.state import GameState
from tests.test_tactics import texts


def test_a_roll_request_says_an_before_a_vowel():
    """Found in a playtest: "The GM asks for a Intimidation check"."""
    shown = {}
    for stat in ("intimidation", "athletics", "persuasion"):
        _, events = gm_tools.dispatch(GameState(premade("rogue")), Dice(), "request_roll",
                                      {"kind": "check", "stat": stat, "dc": 15, "reason": "x"})
        shown[stat] = texts(events)
    assert "asks for an Intimidation check" in shown["intimidation"]
    assert "asks for an Athletics check" in shown["athletics"]
    assert "asks for a Persuasion check" in shown["persuasion"]

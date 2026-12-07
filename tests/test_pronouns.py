"""The hero's pronouns: chosen when the hero is made (tests/test_creation.py, tests/test_tui.py), kept in the save,
shown to the GM on the sheet, and changed with /pronouns."""

from rich.text import Text

from quill import commands
from quill.character import PREMADES, Character, clean_pronouns, premade
from quill.dice import Dice
from quill.gm import SYSTEM_PROMPT
from quill.state import GameState


def shown(state, line):
    return "\n".join(Text.from_markup(e.text).plain for e in commands.handle(state, Dice(), line).events)


def test_typed_pronouns_are_tidied_and_anything_else_is_refused():
    assert clean_pronouns(" Xe / Xem ") == "xe/xem" and clean_pronouns("ze/hir/hirs") == "ze/hir/hirs"
    assert clean_pronouns("él/ella") == "él/ella" and clean_pronouns("they") == "they"
    for bad in ("", "I am a wizard", "[b]x[/b]", "she/", "a/b/c/d/e", "x" * 16, "she1/her"):
        assert clean_pronouns(bad) == "", bad


def test_every_ready_made_hero_comes_with_pronouns_and_the_gm_sees_them():
    assert all(premade(cls).pronouns for cls in PREMADES)
    assert premade("cleric").gm_sheet().startswith("Tamsin Ironvow (she/her): ")
    assert "pronouns are on the sheet" in SYSTEM_PROMPT and "exactly as given" in SYSTEM_PROMPT


def test_pronouns_are_saved_and_a_hand_edited_one_is_cleaned(tmp_path):
    s = GameState(premade("rogue"))
    s.character.pronouns = "xe/xem"
    assert GameState.load(s.save(tmp_path / "pip.json")).character.pronouns == "xe/xem"
    d = premade().to_dict()
    d["pronouns"] = "[b]Lord of all[/b]"
    assert Character.from_dict(d).pronouns == ""
    del d["pronouns"]  # (a save from before pronouns)
    assert Character.from_dict(d).pronouns == "" and "(" not in Character.from_dict(d).gm_sheet().split(":")[0]


def test_slash_pronouns_shows_and_changes_them():
    s = GameState(premade("fighter"))
    assert shown(s, "/pronouns").startswith("Brakka Stonehide's pronouns are he/him. To change them:")
    assert "are xe/xem now" in shown(s, "/pronouns Xe/Xem") and s.character.pronouns == "xe/xem"
    assert shown(s, "/pronouns my hero is great").startswith("✗") and s.character.pronouns == "xe/xem"
    s.character.pronouns = ""
    assert "aren't set yet" in shown(s, "/pronouns")
    assert "/pronouns she/her" in shown(s, "/help")

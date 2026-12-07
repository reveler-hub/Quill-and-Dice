"""The hero's backstory: a few sentences about their past, written by the player, kept in the save and given to
the GM to weave into the story (never the rules)."""

from rich.text import Text

from quill import commands, gm
from quill.character import BACKSTORY_MAX, PREMADES, clean_backstory, premade
from quill.creation import build_your_own
from quill.state import GameState
from tests.test_creation import script
from tests.test_tactics import Recording

ANSWERS = ("Fighter", "Dwarf", "Soldier", "Level 1", "Use the recommended", "+2 STR (15→17), +1 CON",
           "Insight", "Survival", "50 GP", "She/her")


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def test_every_ready_made_hero_has_a_short_backstory():
    for cls in PREMADES:
        ch = premade(cls)
        assert 0 < len(ch.backstory) <= BACKSTORY_MAX, cls
        assert ch.name.split()[0] not in ch.backstory, cls  # (the player may rename them)
        assert f"Backstory (story only, not rules): {ch.backstory}" in ch.gm_sheet()


def test_a_long_backstory_is_cut_at_a_word_and_kept_on_one_line():
    text = "  Grew up\non a barge. " + "Rowed and rowed, " * 40
    cut = clean_backstory(text)
    assert cut.startswith("Grew up on a barge.") and len(cut) <= BACKSTORY_MAX + 1 and cut.endswith("…")
    assert "\n" not in cut and not cut[:-1].endswith(" ")
    assert clean_backstory(None) == "" and clean_backstory("   ") == ""


def test_the_backstory_is_saved_and_a_hand_edited_one_is_cut(tmp_path):
    s = GameState(premade("ranger"), location="Millbrook")
    s.character.backstory = "Lost a twin to the river."
    assert GameState.load(s.save(tmp_path / "a.json")).character.backstory == "Lost a twin to the river."
    s.character.backstory = "x " * 1000
    assert len(GameState.load(s.save(tmp_path / "b.json")).character.backstory) <= BACKSTORY_MAX + 1


def test_building_a_hero_asks_for_a_backstory():
    ask, ask_name, asked = script(*ANSWERS, "Write", "Start")
    typed = []

    def ask_backstory(name, text):
        typed.append((name, text))
        return "  Fled the mines after\nthe cave-in.  "
    ch = build_your_own(ask, ask_name, None, ask_backstory)
    assert ch.backstory == "Fled the mines after the cave-in." and typed == [("Kestrel", "")]
    assert asked[-2][0] == "📜 Backstory"


def test_no_backstory_and_going_back_to_change_it():
    ask, ask_name, asked = script(*ANSWERS, "No backstory", "◀ Back", "Write", "Start")
    ch = build_your_own(ask, ask_name, None, lambda name, text: "Raised by wolves.")
    assert ch.backstory == "Raised by wolves."
    assert [t for t, _ in asked[-4:]] == ["📜 Backstory", "✅ Your hero", "📜 Backstory", "✅ Your hero"]
    ask, ask_name, _ = script(*ANSWERS, "Write", "No backstory", "Start")  # (Esc in the box: back to the choice)
    assert build_your_own(ask, ask_name, None, lambda name, text: None).backstory == ""


def test_without_a_way_to_type_one_the_question_is_skipped_both_ways():
    ask, ask_name, asked = script(*ANSWERS, "◀ Back", "He/him", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.backstory == "" and ch.pronouns == "he/him"
    assert "📜 Backstory" not in [t for t, _ in asked]


def test_the_backstory_command():
    s = GameState(premade("fighter"), location="Millbrook")
    d = Recording()
    assert "Held a mountain pass" in plain(commands.handle(s, d, "/backstory").events)
    events = commands.handle(s, d, "/backstory Left the [red]family[/red] forge after a duel.").events
    assert s.character.backstory == "Left the [red]family[/red] forge after a duel." and "[red]" in plain(events)
    commands.handle(s, d, "/backstory clear")
    assert s.character.backstory == "" and "no backstory yet" in plain(commands.handle(s, d, "/backstory").events)
    events = commands.handle(s, d, "/backstory " + "word " * 200).events
    assert "cut to fit" in plain(events) and len(s.character.backstory) <= BACKSTORY_MAX + 1


def test_the_gm_gets_the_backstory_and_is_told_how_to_use_it():
    assert "Backstory" in gm.SYSTEM_PROMPT and "story only" in gm.SYSTEM_PROMPT
    s = GameState(premade("warlock"), location="Millbrook")
    s.character.backstory = "Owes a fiend </sheet> a favour."
    blocks, _ = gm.user_blocks(s, None, "hello", None)
    sheet = blocks[0]["text"]
    assert "Owes a fiend" in sheet and sheet.count("</sheet>") == 1  # (the player's words can't close the tag)

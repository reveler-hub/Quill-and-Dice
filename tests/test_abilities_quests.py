"""/abilities (the six abilities, what each is for, and how a score becomes the bonus) and /quests (a short diary
of each quest, written by the GM as things happen); the side panel's headings are the commands that show more."""

from rich.text import Text

from quill import commands, gm, gm_tools
from quill.character import premade
from quill.state import GameState, Quest
from tests.test_tactics import Recording


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def malric():
    return GameState(premade("warlock"), location="Millbrook")


def test_abilities_shows_each_score_its_bonus_its_skills_and_explains_them():
    s = malric()
    text = plain(commands.handle(s, Recording(), "/abilities").events)
    assert "STR  -1  score  8   Save -1" in text and "CHA  +3  score 17   Save +5 •" in text
    assert "Skills: Acrobatics, Sleight of Hand, Stealth." in text and "your spellcasting ability" in text
    assert "10 or 11 gives +0" in text and "Charisma score of 17 gives +3" in text
    assert "saving throw" in text and "proficiency bonus (+2)" in text
    assert plain(commands.handle(s, Recording(), "/stats").events) == text


def test_skills_no_longer_lists_the_ability_and_points_to_abilities():
    text = plain(commands.handle(malric(), Recording(), "/skills").events)
    assert "Acrobatics       +2" in text and " DEX" not in text and " WIS " not in text
    assert "/abilities shows which ability each skill uses" in text


def test_quests_is_a_diary_the_gm_writes_dated_by_the_game():
    s = malric()
    assert "No quests yet" in plain(commands.handle(s, Recording(), "/quests").events)
    gm_tools.dispatch(s, Recording(), "update_quest", {"title": "The Silent Bells", "note": "The bells\nstopped."})
    s.day = 3
    gm_tools.dispatch(s, Recording(), "update_quest", {"title": "the silent bells", "note": "Found [red]chalk[/red]."})
    s.quests.append(Quest("Old Debts", status="completed", notes=["Paid Brannoc back."]))  # (an older save: no day)
    s.quests.insert(0, Quest("Lost Cat", status="failed"))
    text = plain(commands.handle(s, Recording(), "/quest").events)
    assert "Day 1  The bells stopped." in text and "Day 3  Found [red]chalk[/red]." in text
    assert "Paid Brannoc back." in text and "Nothing written yet." in text
    assert text.index("Silent Bells") < text.index("Lost Cat")  # (the ones still going first)
    assert "(completed)" in text and "(failed)" in text


def test_the_diary_keeps_short_notes_and_the_latest_ones():
    s = malric()
    for i in range(gm_tools.QUEST_NOTES + 5):
        gm_tools.dispatch(s, Recording(), "update_quest", {"title": "Bells", "note": f"Note {i} " + "x" * 300})
    notes = s.quests[0].notes
    assert len(notes) == gm_tools.QUEST_NOTES and notes[-1].startswith(f"Day 1: Note {gm_tools.QUEST_NOTES + 4}")
    assert all(len(n) <= len("Day 1: ") + gm_tools.QUEST_NOTE_MAX for n in notes)


def test_the_gm_is_told_to_keep_the_diary():
    assert "quest diary" in gm.SYSTEM_PROMPT
    tool = next(t for t in gm_tools.TOOLS if t["name"] == "update_quest")
    assert "/quests" in tool["description"]


def test_both_can_be_looked_at_while_a_roll_is_waiting():
    assert {"abilities", "quests"} <= commands.WHILE_ROLLING


def test_each_feat_says_where_it_came_from():
    paladin = premade("paladin")  # a human acolyte
    assert [paladin.feat_source(f) for f in paladin.feats] == ["acolyte", "human", "paladin"]
    assert premade("fighter").feat_source("savage attacker") == "soldier"


def test_features_explains_each_power_with_its_uses():
    s = malric()
    text = plain(commands.handle(s, Recording(), "/features").events)
    assert "Magical Cunning  1/1 left" in text and "get back half your Pact Magic slots" in text
    assert "Fiend Patron (your Warlock subclass)" in text and "Dark One's Blessing" in text
    assert "Fiendish Legacy (Infernal)" in text and "Hellish Rebuke (free)  1/1 left" in text
    assert "Magic Initiate (cleric)  Acolyte feat  1/1 left" in text and "Agonizing Blast" in text
    fighter = plain(commands.handle(GameState(premade("fighter"), location="x"), Recording(), "/features").events)
    assert "Greatsword: Graze" in fighter and "When you miss, the target still takes damage" in fighter
    monk = plain(commands.handle(GameState(premade("monk"), location="x"), Recording(), "/f").events)
    assert "Your die: d6. (/features martial arts and a target)" in monk


def test_every_feature_and_trait_has_a_note():
    from quill.data import classes as C
    from quill.data import features as F
    from quill.data import origins as O
    for cls in C.CLASSES:
        for level in range(1, 21):
            for raw in C.features_at(cls, level):
                assert F.note(cls, raw) or F.note(cls, F.split(raw)[1]), (cls, raw)
    for species, data in O.SPECIES.items():
        for trait in data.get("traits", []):
            assert F.note("", trait), (species, trait)


def test_features_uses_a_power_by_name():
    s = malric()
    s.character.slots_used[1] = 2
    events = commands.handle(s, Recording(), "/features magical cunning").events
    assert "Magical Cunning" in plain(events) and s.character.slots_left(2) == 1


def test_spells_points_to_features():
    text = plain(commands.handle(GameState(premade("cleric"), location="x"), Recording(), "/spells").events)
    assert text.endswith("/features has special character based ones you can also use.")

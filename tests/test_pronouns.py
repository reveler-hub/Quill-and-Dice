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


# ── The people the hero meets ─────────────────────────────────────────────────

def met(*faces):
    from tests.test_engine import Scripted
    return GameState(premade("rogue"), location="Millbrook"), Dice(Scripted(list(faces)))


def test_someone_not_described_yet_gets_rolled_pronouns_that_stay():
    from quill import gm_tools
    s, d = met(9, 10, 19)  # a d20: 1-9 he/him, 10-18 she/her, 19-20 they/them (45%, 45%, 10%)
    notes = [gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": n, "already_described": False})[0] for n in ("the smith", "Mara", "the ferryman")]
    assert [(n.name, n.pronouns, n.attitude) for n in s.npcs] == [
        ("the smith", "he/him", "indifferent"), ("Mara", "she/her", "indifferent"),
        ("the ferryman", "they/them", "indifferent")]
    assert "the app picked she/her: write them that way" in notes[1]
    assert "Mara (she/her): indifferent" in s.summary_for_gm()  # (the reminder, every turn)
    gm, events = gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": "mara", "already_described": False})  # met again: nothing rolled
    assert "already on the People list: she/her" in gm and s.npcs[1].pronouns == "she/her"
    assert not [e for e in events if e.text]  # (backstage: nothing shown to the player)


def test_someone_already_described_keeps_the_gms_pronouns_and_creatures_are_it():
    from quill import gm_tools
    s, d = met()  # (no dice: nothing is rolled)
    gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": "the miller's son", "already_described": True,
                                                    "pronouns": "He / Him"})
    gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": "the bell golem", "already_described": False,
                                                    "pronouns": "it/its"})
    assert [n.pronouns for n in s.npcs] == ["he/him", "it/its"]
    gm, _ = gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": "Tobin", "already_described": True,
                                                          "pronouns": "the boy"})
    assert gm.startswith("error") and len(s.npcs) == 2


def test_pronouns_can_be_fixed_and_someone_known_without_them_isnt_rolled():
    from quill import gm_tools
    s, d = met()
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Holt", "attitude": "hostile", "why": "you lied"})
    gm, _ = gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": "Holt", "already_described": True})
    assert gm.startswith("error") and "give the ones you've used" in gm and s.npcs[0].pronouns == ""
    gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": "Holt", "already_described": True, "pronouns": "she/her"})
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Enna", "attitude": "friendly", "why": "x",
                                             "pronouns": "they/them"})
    assert [(n.name, n.pronouns, n.attitude) for n in s.npcs] == [("Holt", "she/her", "hostile"),
                                                                 ("Enna", "they/them", "friendly")]
    assert "Holt (she/her)  Hostile" in shown(s, "/people")


def test_a_full_people_list_forgets_someone_met_in_passing_first():
    from quill import gm_tools
    s, d = met()
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Old Enemy", "attitude": "hostile", "why": "x"})
    for i in range(gm_tools.MAX_NPCS):
        gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": f"Villager {i}", "already_described": True,
                                                "pronouns": "he/him"})
    names = [n.name for n in s.npcs]
    assert len(names) == gm_tools.MAX_NPCS and "Old Enemy" in names and "Villager 0" not in names


def test_peoples_pronouns_are_saved_and_a_hand_edited_one_is_cleaned(tmp_path):
    from quill.state import NPC
    s = GameState(premade("rogue"))
    s.npcs = [NPC("Mara", "friendly", "x", "she/her"), NPC("Odd", "hostile", "y", "[b]big[/b]")]
    back = GameState.load(s.save(tmp_path / "pip.json"))
    assert [(n.name, n.pronouns) for n in back.npcs] == [("Mara", "she/her"), ("Odd", "")]


def test_the_gm_is_told_to_meet_people_and_keep_their_pronouns():
    from quill import gm_tools
    assert "meet_person" in SYSTEM_PROMPT and "whatever their job or role" in SYSTEM_PROMPT
    assert any(t["name"] == "meet_person" for t in gm_tools.TOOLS)


def meet(s, d, name, described, **more):
    from quill import gm_tools
    return gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": name, "already_described": described, **more})


def test_the_gm_cant_choose_for_someone_it_hasnt_described_yet():
    s, d = met(5)  # (the d20: he/him)
    gm, _ = meet(s, d, "the innkeeper", False, pronouns="she/her")  # (seen in a playtest with ChatGPT)
    assert s.npcs[0].pronouns == "he/him" and "so the app picked he/him, not she/her" in gm
    meet(s, d, "the bell golem", False, pronouns="it/its")  # (a thing: no roll, no dice left)
    meet(s, d, "Quill", False, pronouns="xe/xem")  # (pronouns the GM chose on purpose are kept)
    assert [n.pronouns for n in s.npcs] == ["he/him", "it/its", "xe/xem"]


def test_learning_a_name_keeps_the_person_their_attitude_and_pronouns():
    from quill import gm_tools
    s, d = met()  # (no dice: nothing is rolled)
    meet(s, d, "the innkeeper", True, pronouns="she/her")
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "the innkeeper", "attitude": "friendly",
                                             "why": "you paid for the broken chair"})
    meet(s, d, "the smith", True, pronouns="he/him")
    gm, events = meet(s, d, "Hilde", False, was="the innkeeper")
    assert [(n.name, n.pronouns, n.attitude, n.why) for n in s.npcs] == [
        ("Hilde", "she/her", "friendly", "you paid for the broken chair"), ("the smith", "he/him", "indifferent", "")]
    assert "the innkeeper is Hilde on the People list now (she/her, friendly)" in gm
    assert [Text.from_markup(e.text).plain for e in events if e.text] == ["🤝 The innkeeper's name is Hilde."]
    assert "Hilde (she/her)  Friendly" in shown(s, "/people") and "innkeeper" not in shown(s, "/people")
    gm, _ = meet(s, d, "Hilde", True, was="the innkeeper")  # (said twice: no harm)
    assert len(s.npcs) == 2 and "already on the People list" in gm


def test_a_name_learned_with_a_change_of_heart():
    from quill import gm_tools
    s, d = met()
    meet(s, d, "the ferryman", True, pronouns="they/them")
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Oren", "was": "the ferryman", "attitude": "hostile",
                                             "why": "you cut their rope"})
    assert [(n.name, n.pronouns, n.attitude) for n in s.npcs] == [("Oren", "they/them", "hostile")]


def test_one_person_added_twice_is_joined_when_the_gm_says_so():
    from quill import gm_tools
    s, d = met()
    meet(s, d, "the barkeep", True, pronouns="she/her")
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "the barkeep", "attitude": "hostile", "why": "you lied"})
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Harriet", "attitude": "indifferent", "why": "you apologised"})
    meet(s, d, "Harriet", True, was="the barkeep")
    assert [(n.name, n.pronouns, n.attitude, n.why) for n in s.npcs] == [
        ("Harriet", "she/her", "indifferent", "you apologised")]  # (the latest attitude, the pronouns kept)


def test_a_wrong_old_name_changes_nothing_and_old_entries_get_pronouns():
    from quill import gm_tools
    from quill.state import NPC
    s, d = met()
    s.npcs = [NPC("the miller's son", "friendly", "you brought his father home")]  # (from before pronouns)
    gm, _ = meet(s, d, "Tobin", True, was="the baker's boy")
    assert gm.startswith("error") and "the miller's son" in gm and [n.name for n in s.npcs] == ["the miller's son"]
    gm, _ = meet(s, d, "Tobin", True, was="the miller's son")
    assert s.npcs[0].name == "Tobin" and "no pronouns kept yet" in gm
    meet(s, d, "Tobin", True, pronouns="he/him")
    assert (s.npcs[0].pronouns, s.npcs[0].attitude) == ("he/him", "friendly")
    assert "One person, one entry" in SYSTEM_PROMPT and "already_described" in SYSTEM_PROMPT
    assert gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": "Ilse"})[0].startswith("error")  # (must say which)


def test_the_gms_instructions_have_no_example_names_to_copy():
    """A GM reuses names it's shown: ChatGPT named an innkeeper Hilde after an example in the instructions."""
    import json
    import re

    from quill import gm_tools
    text = SYSTEM_PROMPT + json.dumps(gm_tools.TOOLS)
    heroes = [premade(cls).name.split()[0] for cls in PREMADES]
    for name in [*heroes, "Hilde", "Mara", "Grak", "Hesk", "Tobin", "Harriet", "Oren"]:
        assert not re.search(rf"\b{name}\b", text), name

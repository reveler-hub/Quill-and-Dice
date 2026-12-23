"""Companions' ability checks and saving throws, rolled by the game with their stat block's bonuses (the SRD's
Skills line, or the ability's modifier)."""

from quill import combat, gm_tools
from quill.character import premade
from quill.data import monsters as M
from quill.data.monster_skills import SKILLS
from quill.dice import Dice
from quill.state import NPC, GameState
from tests.test_companions import with_bram
from tests.test_engine import Scripted
from tests.test_tactics import texts


def ask(s, faces, **a):
    return texts(gm_tools.dispatch(s, Dice(Scripted(faces)), "request_roll", {"kind": "check", "dc": 15,
                                                                               "reason": "test", **a})[1])


def test_a_companion_check_uses_their_skill_bonus_or_their_ability_and_rolls_at_once():
    s, _ = with_bram()  # (a tough: STR 15, no skills in its stat block)
    out = ask(s, [12], stat="athletics", who="Bram")
    assert "Bram Holloway" in out and "14" in out and "failure" in out and s.pending_roll is None
    out = ask(s, [13], stat="athletics", who="Bram")
    assert "success" in out
    s.npcs.append(NPC("Ser Guard"))
    gm_tools.dispatch(s, Dice(Scripted([])), "companion", {"action": "join", "name": "Ser Guard", "kind": "guard"})
    assert SKILLS["guard"] == {"perception": 2}
    out = ask(s, [12], stat="perception", who="ser guard", dc=14)  # (12 + 2: their Perception, not WIS +0)
    assert "success" in out


def test_the_player_is_still_asked_when_who_is_them_or_left_out():
    s, _ = with_bram()
    ask(s, [], stat="athletics")
    assert s.pending_roll and s.pending_roll["stat"] == "athletics"
    s.pending_roll = None
    ask(s, [], stat="athletics", who="player")
    assert s.pending_roll


def test_a_companion_save_uses_their_save_bonus_and_a_failure_hurts_them():
    s, _ = with_bram()
    out = texts(gm_tools.dispatch(s, Dice(Scripted([3, 6, 6])), "request_roll", {
        "kind": "save", "stat": "dex", "dc": 13, "reason": "falling rocks", "who": "Bram",
        "on_fail": {"damage": "2d6", "damage_type": "bludgeoning"}})[1])
    assert "DEX save" in out and "failure" in out and s.companions[0].hp == 32 - 12


def test_poisoned_in_a_fight_gives_disadvantage_and_a_down_companion_cant_roll():
    s, d = with_bram(*[15] * 20)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    s.encounter.allies()[0].conditions.append("poisoned")
    out = ask(s, [18, 2], stat="athletics", who="Bram")
    assert "failure" in out
    s.encounter.allies()[0].hp = 0
    assert "down" in ask(s, [18], stat="athletics", who="Bram")


def test_every_skill_in_the_list_is_a_real_skill_of_a_real_monster():
    from quill import rules
    assert all(k in M.MONSTERS for k in SKILLS) and len(SKILLS) == 189
    assert all(s in rules.SKILLS for sk in SKILLS.values() for s in sk)
    assert SKILLS["lich"]["arcana"] == 19 and SKILLS["aboleth"] == {"history": 12, "perception": 10}


def test_no_such_companion():
    s = GameState(premade(), location="Road")
    assert "No companion" in ask(s, [], stat="athletics", who="Bram")


def test_party_shows_each_companions_sheet_and_order():
    from quill import commands
    s, d = with_bram()
    commands.handle(s, d, "/order bram guard")
    out = texts(commands.handle(s, d, "/party").events)
    assert "Bram Holloway" in out and "32/32 HP" in out and "AC 12" in out and "STR +2" in out
    assert "Mace +4" in out and "guards you" in out
    alone = GameState(premade(), location="Road")
    assert "alone" in texts(commands.handle(alone, d, "/party").events)

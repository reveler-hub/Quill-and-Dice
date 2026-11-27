"""Spells run out: Bless after 10 rounds, Shield of Faith after 10 minutes, Hunter's Mark after an hour."""

from dungeon import actions, combat, commands, gm_tools
from dungeon.character import premade
from dungeon.dice import Dice
from dungeon.state import GameState
from tests.test_engine import Scripted


def cleric(*faces):
    return GameState(premade("cleric"), location="Test"), Dice(Scripted(faces))


def ranger(*faces):
    return GameState(premade("ranger"), location="Test"), Dice(Scripted(faces))


def wait(s, d, minutes):
    return gm_tools.dispatch(s, d, "set_scene", {"advance_minutes": minutes})[1]


def test_bless_lasts_ten_rounds_of_a_fight():
    s, d = cleric(20, 1)
    combat.start_combat(s, d, [{"kind": "zombie", "range": "far"}])
    s.encounter.enemies()[0].hp = 999  # a long fight
    commands.handle(s, d, "/cast bless")
    assert s.character.concentration == "bless" and "10 rounds left" in s.summary_for_gm()
    for _ in range(9):
        combat.end_turn(s, d)
        assert s.character.concentration == "bless"
    events = combat.end_turn(s, d)
    assert s.character.concentration is None and "bless" not in s.character.effects
    assert "Bless ends" in " ".join(e.text for e in events)


def test_a_one_minute_spell_ends_with_the_fight_and_a_ten_minute_one_runs_on():
    s, d = cleric(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin warrior"}])
    commands.handle(s, d, "/cast shield of faith")
    combat.end_combat(s, "victory", award_xp=False)
    assert s.character.concentration == "shield of faith" and "9 minutes left" in s.summary_for_gm()
    wait(s, d, 8)
    assert s.character.concentration == "shield of faith"
    events = wait(s, d, 1)
    assert s.character.concentration is None and s.character.ac == premade("cleric").ac
    assert "Shield of Faith ends" in " ".join(e.text for e in events)

    s, d = cleric(20, 1)
    commands.handle(s, d, "/cast bless")  # before a fight: one minute is 10 rounds of it
    combat.start_combat(s, d, [{"kind": "goblin warrior"}])
    combat.end_combat(s, "victory", award_xp=False)
    assert s.character.concentration is None


def test_hunters_mark_can_move_within_the_hour_but_not_after():
    s, d = ranger(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin warrior"}])
    commands.handle(s, d, "/cast hunter's mark at goblin")
    combat.end_combat(s, "victory", award_xp=False)
    assert s.character.concentration == "hunter's mark"
    wait(s, d, 30)
    assert s.character.concentration == "hunter's mark"
    wait(s, d, 30)
    assert s.character.concentration is None


def test_old_saves_drop_a_spell_with_no_timer():
    s, _ = cleric()
    s.character.concentration = "shield of faith"
    s.character.effects.append("shield of faith")
    loaded = GameState.from_dict(s.to_dict()).character
    assert loaded.concentration is None and "shield of faith" not in loaded.effects


def test_losing_concentration_clears_the_timer():
    s, d = cleric(20, 1)
    commands.handle(s, d, "/cast shield of faith")
    actions.drop_concentration(s)
    assert s.character.concentration_until is None and s.spell_time_left() == ""

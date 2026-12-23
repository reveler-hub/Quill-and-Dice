"""A goliath's Large Form (level 5): Large for 10 minutes, once per long rest, with Advantage on Strength checks
and +10 feet speed (SRD 5.2.1)."""

from quill import actions, combat, commands, gm_tools
from quill.dice import Dice
from quill.state import GameState
from tests.test_engine import Scripted
from tests.test_rules2024 import fight, hero
from tests.test_tactics import texts


def goliath(level=5):
    return hero("fighter", "goliath", level=level, lineage="stone")


def test_large_form_makes_you_large_faster_and_stronger_at_strength_checks_for_ten_minutes():
    ch = goliath()
    s = GameState(ch, location="Test")
    assert ch.size == "medium" and ch.speed == 35
    out = texts(commands.handle(s, Dice(Scripted([])), "/features large form").events)
    assert "Large Form" in out and ch.size == "large" and ch.speed == 45
    _, ok = actions.ability_check(s, Dice(Scripted([2, 19])), "athletics", 15)  # (Advantage: the 19 counts)
    assert ok
    _, ok = actions.ability_check(s, Dice(Scripted([2, 19])), "acrobatics", 15)
    assert not ok  # (only Strength checks)
    assert "already" in texts(commands.handle(s, Dice(Scripted([])), "/features large form").events)
    s.advance(ch.effect_until["large form"] - s.clock - 1)  # (each check took a minute)
    actions.expire_spells(s)
    assert ch.size == "large"
    s.advance(1)
    actions.expire_spells(s)
    assert ch.size == "medium" and ch.speed == 35 and "large form" not in ch.effects
    assert "after a long rest" in texts(commands.handle(s, Dice(Scripted([])), "/features grow").events)
    s.advance(16 * 60)  # (a long rest needs 16 hours since the last)
    actions.long_rest(s)
    assert ch.uses_left("large form") == 1


def test_large_form_comes_at_level_5_and_ends_early_for_free():
    s = GameState(goliath(4), location="Test")
    assert "level 5" in texts(commands.handle(s, Dice(Scripted([])), "/features large form").events)
    s = GameState(goliath(), location="Test")
    commands.handle(s, Dice(Scripted([])), "/features large form")
    out = texts(commands.handle(s, Dice(Scripted([])), "/features large form end").events)
    assert "usual size" in out and s.character.size == "medium" and "large form" not in s.character.effect_until
    s = GameState(hero("fighter", "human", level=5), location="Test")
    assert "goliath" in texts(commands.handle(s, Dice(Scripted([])), "/features large form").events)


def test_in_a_fight_it_is_a_bonus_action_and_the_game_offers_it():
    ch = goliath()
    s, d = fight(ch, ["goblin"], 20, 1, 1)
    assert "/features large form" in dict(combat.turn_options(s)).get("Bonus action", [])
    commands.handle(s, d, "/features large form")
    assert s.encounter.bonus_used and ch.size == "large"
    assert "/features large form" not in " ".join(dict(combat.turn_options(s)).get("Bonus action", []))


def test_the_gm_can_use_it_and_end_it():
    ch = goliath()
    s, d = fight(ch, ["goblin"], 20, 1, 1)
    gm_tools.dispatch(s, d, "player_action", {"action": "large_form"})
    assert ch.size == "large"
    gm_tools.dispatch(s, d, "player_action", {"action": "large_form", "target": "end"})
    assert ch.size == "medium"


def test_a_wolf_cant_knock_a_large_goliath_down():
    ch = goliath()
    s, d = fight(ch, ["wolf"], 20, 1, 1)
    commands.handle(s, d, "/features large form")
    w = s.encounter.enemies()[0]
    w.range = "close"
    d.rng.faces[:] = [19, 4, 4, 1, 1, 1, 1, 1, 1, 1]  # (the wolf hits; any save fails)
    out = texts(combat.monster_turn(s, d, w))
    assert "prone" not in ch.conditions, out

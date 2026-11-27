"""Shield, Mage Armor, Guidance, Ray of Frost and Shocking Grasp."""

from dungeon import actions, combat, commands
from dungeon.character import premade
from dungeon.dice import Dice
from dungeon.state import GameState
from tests.test_engine import Scripted
from tests.test_rules2024 import _answer
from tests.test_tactics import texts


def wizard_fight(*faces, kind="goblin warrior", rng="close"):
    """A wizard (AC 11) who goes first against one enemy; faces are the dice after initiative."""
    s = GameState(premade("wizard"), location="Test")
    d = Dice(Scripted([20, 1, *faces]))
    combat.start_combat(s, d, [{"kind": kind, "range": rng}])
    return s, d, s.encounter.enemies()[0]


def test_shield_turns_a_hit_into_a_miss_until_your_next_turn(monkeypatch):
    s, d, gob = wizard_fight(10)  # 10 + 4 = 14: hits AC 11, misses AC 16
    asked = _answer(monkeypatch, 0)
    events = combat._monster_attack(s, d, gob, gob.melee_attack)
    assert asked and asked[0][0] == "🛡 Shield"
    assert "MISS" in texts(events) and s.character.slots_left(1) == 3 and s.character.ac == 16
    assert s.encounter.reaction_used
    s.encounter.turn = 0
    combat._begin_player_turn(s)
    assert s.character.ac == 11


def test_shield_isnt_offered_when_it_cant_help(monkeypatch):
    asked = _answer(monkeypatch)
    s, d, gob = wizard_fight(20)  # a natural 20 always hits
    combat._monster_attack(s, d, gob, gob.melee_attack)
    s, d, gob = wizard_fight(19)  # 23 beats even AC 16
    combat._monster_attack(s, d, gob, gob.melee_attack)
    assert not asked
    s, d, gob = wizard_fight(10)
    assert "is a reaction" in texts(commands.handle(s, d, "/cast shield").events)


def test_declining_shield_keeps_the_slot(monkeypatch):
    _answer(monkeypatch, 1)
    s, d, gob = wizard_fight(10)
    assert "HIT" in texts(combat._monster_attack(s, d, gob, gob.melee_attack))
    assert s.character.slots_left(1) == 4 and not s.encounter.reaction_used


def test_mage_armor_lasts_eight_hours_and_ends_with_real_armor():
    s, d = GameState(premade("wizard"), location="Test"), Dice(Scripted([]))
    commands.handle(s, d, "/cast mage armor")
    assert s.character.ac == 14 and s.character.slots_left(1) == 3
    s.advance(7 * 60)
    actions.expire_conditions(s)
    assert s.character.ac == 14
    s.advance(60)
    assert "Mage Armor ends" in texts(actions.expire_conditions(s)) and s.character.ac == 11

    commands.handle(s, d, "/cast mage armor")
    s.character.add_item("leather armor")
    events = actions.equip(s, "leather armor")
    assert "Mage Armor fades" in texts(events) and "mage armor" not in s.character.effects
    assert commands.handle(s, d, "/cast mage armor").events[0].kind == "error"  # (untrained armor blocks it)


def test_guidance_adds_a_d4_to_the_chosen_skill_only():
    s = GameState(premade("cleric"), location="Test")
    d = Dice(Scripted([10, 3, 10, 10]))
    commands.handle(s, d, "/cast guidance stealth")
    assert s.character.concentration == "guidance" and s.character.guidance == "stealth"
    stealth, _ = actions.ability_check(s, d, "stealth", 10)
    assert "Guidance +1d4" in texts(stealth)
    other, _ = actions.ability_check(s, d, "athletics", 10)
    assert "Guidance" not in texts(other)
    assert "Pick a skill" in texts(commands.handle(s, d, "/cast guidance").events)


def test_ray_of_frost_slows_and_shocking_grasp_needs_reach():
    s, d, gob = wizard_fight(20, 1, kind="tough", rng="far")
    events = commands.handle(s, d, "/cast ray of frost at tough").events
    assert "speed drops" in texts(events) and "slowed" in gob.flags
    s, d, gob = wizard_fight(20, 1, kind="tough", rng="far")
    assert "out of reach" in texts(commands.handle(s, d, "/cast shocking grasp at tough").events)
    s, d, gob = wizard_fight(20, 1, kind="tough")
    events = commands.handle(s, d, "/cast shocking grasp at tough").events
    assert "can't make opportunity attacks" in texts(events) and gob.reaction_used

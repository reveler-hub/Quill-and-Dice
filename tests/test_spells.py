"""Shield, Mage Armor, Guidance, Ray of Frost and Shocking Grasp."""

from quill import actions, combat, commands
from quill.character import premade
from quill.dice import Dice
from quill.state import NPC, GameState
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


# ── Level 2 and 3 spells ────────────────────────────────────────────────────

def caster(cls, level=5, *faces):
    """A premade hero of this level who knows every spell on their class list."""
    from quill.data import spells as S
    ch = premade(cls)
    while ch.level < level:
        actions.level_up(GameState(ch, location="Test"))
    ch.spells = list(S.CLASS_SPELLS[cls])
    return GameState(ch, location="Test"), Dice(Scripted(list(faces)))


def fight(s, d, *specs):
    combat.start_combat(s, d, [dict(sp) for sp in specs])
    return s.encounter.enemies()


def test_misty_step_escapes_without_opportunity_attacks():
    s, d = caster("wizard", 3, 20, 1, 1)
    gobs = fight(s, d, {"kind": "goblin warrior", "count": 2})
    events = commands.handle(s, d, "/cast misty step").events
    assert all(g.range == "far" for g in gobs) and "no opportunity attacks" in texts(events)
    assert s.character.slots_left(2) == 1 and s.encounter.bonus_used


def test_scorching_ray_fires_three_rays():
    s, d = caster("wizard", 3, 20, 1, 1, *([15] * 20))
    fight(s, d, {"kind": "tough", "range": "far"})
    events = commands.handle(s, d, "/cast scorching ray at tough").events
    assert texts(events).count("Spell attack →") == 3 and "Ray 3 of 3" in texts(events)


def test_hold_person_paralyzes_humanoids_until_they_save():
    s, d = caster("wizard", 3, 20, 1, 1, 1)  # the tough rolls a 1 on its save
    tough, = fight(s, d, {"kind": "tough"})
    commands.handle(s, d, "/cast hold person at tough")
    assert "paralyzed" in tough.conditions and tough.save_ends["paralyzed"][2] == "hold person"
    s2, d2 = caster("wizard", 3, 20, 1)
    fight(s2, d2, {"kind": "goblin warrior"})
    assert "only works on humanoids" in texts(commands.handle(s2, d2, "/cast hold person at goblin").events)
    actions.drop_concentration(s)
    assert "paralyzed" not in tough.conditions and not tough.save_ends


def test_held_target_repeats_its_save_at_the_end_of_its_turn():
    s, d = caster("wizard", 3, 20, 1, 1)
    tough, = fight(s, d, {"kind": "tough"})
    commands.handle(s, d, "/cast hold person at tough")
    d.rng.faces[:] = [20]  # its repeat save
    events = combat.monster_turn(s, d, tough)
    assert "can't act" in texts(events) and "shakes off" in texts(events) and "paralyzed" not in tough.conditions


def test_fireball_hits_far_enemies_but_not_next_to_you():
    s, d = caster("wizard", 5, 20, 1, 1, 1, *([6] * 20))  # 6s: the goblins fail, and 8d6 is 48
    gobs = fight(s, d, {"kind": "goblin warrior", "count": 3, "range": "far"})
    commands.handle(s, d, "/cast fireball")
    assert all(not g.active for g in gobs)  # 8d6 against 10 HP goblins that fail
    s, d = caster("wizard", 5, 20, 1)
    fight(s, d, {"kind": "goblin warrior"})
    assert "catch you in the blast" in texts(commands.handle(s, d, "/cast fireball at goblin").events)


def test_aid_raises_max_hp_for_you_and_companions_then_wears_off():
    from quill import gm_tools
    s, d = caster("cleric", 3)
    s.npcs.append(NPC("Bram"))  # (met first: only people on the list join)
    gm_tools.dispatch(s, d, "companion", {"action": "join", "name": "Bram", "kind": "tough"})
    hp, comp = s.character.hp_max, s.companions[0]
    comp_max = comp.hp_max
    commands.handle(s, d, "/cast aid")
    assert s.character.hp_max == hp + 5 and comp.hp_max == comp_max + 5
    s.advance(8 * 60)
    actions.expire_conditions(s)
    assert s.character.hp_max == hp and comp.hp_max == comp_max and s.character.hp <= hp


def test_spiritual_weapon_strikes_again_without_a_slot():
    s, d = caster("cleric", 3, 20, 1, *([15] * 30))
    fight(s, d, {"kind": "tough", "range": "far"})
    commands.handle(s, d, "/cast spiritual weapon at tough")
    left = s.character.slots_left(2)
    s.encounter.bonus_used = False
    s.encounter.slot_spell_cast = False
    events = commands.handle(s, d, "/cast spiritual weapon at tough").events
    assert "strikes again" in texts(events) and s.character.slots_left(2) == left


def test_spirit_guardians_hurt_enemies_in_reach():
    s, d = caster("cleric", 5, 20, 1, *([1] * 30))
    gob, = fight(s, d, {"kind": "goblin warrior"})
    events = commands.handle(s, d, "/cast spirit guardians").events
    assert "guardian spirits strike" in texts(events) and gob.hp < gob.hp_max
    hp = gob.hp
    combat.monster_turn(s, d, gob)  # already struck this turn: once per turn
    assert gob.hp == hp


def test_spirit_guardians_do_half_damage_on_a_save():
    s, d = caster("cleric", 5, 20, 1, 8, 8, 8, 20)  # 24 radiant, and the ogre passes its WIS save
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast spirit guardians")
    assert ogre.hp == ogre.hp_max - 12


def test_group_healing_lesser_restoration_and_goodberries():
    s, d = caster("cleric", 5)
    s.character.hp = 5
    commands.handle(s, d, "/cast mass healing word")
    assert s.character.hp > 5
    actions.set_condition(s, "poisoned", True)
    commands.handle(s, d, "/cast lesser restoration")
    assert "poisoned" not in s.character.conditions
    assert "can't be done in a fight" not in texts(commands.handle(s, d, "/cast prayer of healing").events)
    r, d = caster("ranger", 3)
    commands.handle(r, d, "/cast goodberry")
    r.character.hp = 3
    commands.handle(r, d, "/use goodberry")
    assert r.character.hp == 4 and r.character.find_item("goodberry").qty == 9


def test_rituals_need_no_slot_outside_a_fight():
    s, d = caster("wizard", 3)
    before, clock = s.character.slots_left(1), s.clock
    events = commands.handle(s, d, "/cast detect magic").events
    assert "as a ritual" in texts(events) and s.character.slots_left(1) == before and s.clock == clock + 10

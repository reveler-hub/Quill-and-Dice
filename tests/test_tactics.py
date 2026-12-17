"""Range, movement, bonus actions, stunts and gear: the fixes from Issues.log."""

from quill import combat, commands, gm_tools
from quill.character import build_character
from quill.dice import Dice
from quill.encounter import Encounter
from quill.state import GameState
from tests.test_engine import Scripted, game


class Recording(Dice):
    """Dice that remember every roll's expression and advantage."""

    def __init__(self, *faces):
        super().__init__(Scripted(faces))
        self.calls = []

    def roll(self, expr, advantage=0, crit=False, floor=0):
        self.calls.append((expr, advantage))
        return super().roll(expr, advantage, crit, floor)


def setup(*faces):
    s, _ = game()
    return s, Recording(*faces)


def texts(events):
    return " ".join(e.text for e in events)


def enemy(s, n=0):
    return s.encounter.enemies()[n]


# ── Enemy tactics (#6) ──────────────────────────────────────────────────────

def test_goblin_shoots_from_far_and_slashes_up_close():
    s, d = game(1, 20)  # goblin wins initiative
    far = combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    assert "Shortbow" in texts(far) and "Scimitar" not in texts(far)
    s, d = game(1, 20)
    close = combat.start_combat(s, d, [{"kind": "goblin"}])
    assert "Scimitar" in texts(close) and "Shortbow" not in texts(close)


def test_melee_only_monster_moves_in_and_attacks_the_same_turn():
    s, d = game(1, 20)
    events = combat.start_combat(s, d, [{"kind": "wolf", "range": "far"}])
    assert "rushes in" in texts(events) and "Bite" in texts(events)
    assert enemy(s).range == "close"


def test_brutes_charge_and_swing_instead_of_shooting():
    s, d = game(1, 20)
    events = combat.start_combat(s, d, [{"kind": "hobgoblin warrior", "range": "far"}])
    assert "rushes in" in texts(events) and "Longsword" in texts(events) and "Longbow" not in texts(events)


def _far_turn(kind, slowed=False, prone=False):
    """A far monster's turn, with the player going first."""
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": kind, "range": "far"}])
    m = enemy(s)
    if slowed:
        combat._flag(s, m, "slowed", "start")
    if prone:
        m.conditions.append("prone")
    return m, texts(combat.monster_turn(s, d, m))


def test_slow_and_slow_movers_must_dash_but_still_arrive():
    for kind, slowed, prone in (("giant rat", True, False), ("zombie", False, False), ("giant rat", False, True)):
        m, text = _far_turn(kind, slowed, prone)
        assert m.range == "close" and "dashes to reach you" in text and "hits" not in text and "misses" not in text
    m, text = _far_turn("wolf", slowed=True)  # 40 ft, slowed to 30: still enough to walk up and bite
    assert m.range == "close" and "Bite" in text


def test_a_held_monster_cant_close_in():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "giant rat", "range": "far"}])
    m = enemy(s)
    m.conditions.append("restrained")
    text = texts(combat.monster_turn(s, d, m))
    assert m.range == "far" and "can't reach you" in text


def test_ranged_only_monster_in_reach_shoots_with_disadvantage():
    s, d = setup(1, 20)
    custom = {"ranged": True, "attack_name": "Dart", "attack_bonus": 5, "dex": 10}
    combat.start_combat(s, d, [{"kind": "dart thrower", "custom": custom}])
    assert ("1d20+5", -1) in d.calls


# ── Player range (#3) ───────────────────────────────────────────────────────

def test_melee_cant_reach_far_enemies_but_the_bow_can():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    out = commands.handle(s, d, "/attack goblin with shortsword")
    assert out.events[0].kind == "error" and "too far" in out.events[0].text
    arrows = s.character.find_item("arrows").qty
    commands.handle(s, d, "/attack goblin")  # picks the longbow by itself
    assert s.character.find_item("arrows").qty == arrows - 1


def test_shooting_with_an_enemy_in_reach_has_disadvantage():
    s, d = setup(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin boss"}])
    commands.handle(s, d, "/attack boss with longbow")
    assert ("1d20+7", -1) in d.calls  # DEX 3 + proficiency 2 + Archery 2


def test_backing_away_provokes_and_disengage_prevents_it():
    s, d = game(20, 1, 1)
    combat.start_combat(s, d, [{"kind": "goblin", "count": 2}])
    out = commands.handle(s, d, "/move away")
    assert texts(out.events).count("opportunity attack") == 2
    assert all(e.range == "far" for e in s.encounter.enemies())

    s, d = game(20, 1, 1)
    combat.start_combat(s, d, [{"kind": "goblin", "count": 2}])
    commands.handle(s, d, "/disengage")
    out = commands.handle(s, d, "/move away")
    assert "opportunity attack" not in texts(out.events)
    assert s.character.hp == s.character.hp_max


def test_already_out_of_reach_the_hero_can_still_move_about():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    gm, events = gm_tools.dispatch(s, d, "move_player", {"to": "far"})  # "I duck behind the pillar"
    assert not gm.startswith("error") and "still out of every enemy's reach" in texts(events)
    assert "opportunity attack" not in texts(events) and enemy(s).range == "far" and s.encounter.moves_left == 0
    assert commands.handle(s, d, "/move away").events[0].kind == "error"  # (one move a turn, as before)


def test_each_enemy_gets_one_reaction_per_round():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    commands.handle(s, d, "/dash")
    first = commands.handle(s, d, "/move away")
    gm_tools.dispatch(s, d, "affect_enemy", {"targets": ["goblin"], "reason": "It follows", "move_to": "close",
                                             "cost": "free"})
    second = commands.handle(s, d, "/move away")
    assert "opportunity attack" in texts(first.events)
    assert "opportunity attack" not in texts(second.events)
    assert commands.handle(s, d, "/move away").events[0].kind == "error"  # out of movement


def test_moving_in_and_standing_up():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    s.character.conditions.append("prone")
    assert "Stand up first" in commands.handle(s, d, "/move goblin").events[0].text
    commands.handle(s, d, "/stand")
    assert "prone" not in s.character.conditions
    assert commands.handle(s, d, "/move goblin").events[0].kind == "error"  # movement used standing up
    s.encounter.moves_left = 1
    commands.handle(s, d, "/move goblin")
    assert enemy(s).range == "close"


def test_fleeing_enemy_gives_a_free_swing():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin boss"}, {"kind": "goblin", "range": "far"}])
    _, events = gm_tools.dispatch(s, d, "enemy_status", {"target": "boss", "status": "fled"})
    assert "opportunity attack" in texts(events) and s.encounter.reaction_used
    _, events = gm_tools.dispatch(s, d, "enemy_status", {"target": "goblin", "status": "fled"})
    assert "opportunity attack" not in texts(events)  # it was out of reach


def test_thrown_weapons_are_picked_up_after_the_fight():
    s, d = game(20, 1, 20, 6)  # crit with a thrown handaxe kills the goblin
    s.character.add_item("handaxe")
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    out = commands.handle(s, d, "/attack goblin with handaxe")
    assert "thrown" in texts(out.events)
    assert s.encounter is None and s.character.find_item("handaxe")


# ── Bonus actions (#1) ──────────────────────────────────────────────────────

def test_light_extra_attack_costs_a_bonus_action_without_nick():
    # both attacks hit; scimitar 1d6 rolled twice (Savage Attacker), shortsword 1d6, Colossus Slayer 1d8
    s, d = setup(20, 1, 19, 1, 1, 19, 1, 1)
    combat.start_combat(s, d, [{"kind": "goblin boss"}])
    assert commands.handle(s, d, "/offhand boss").events[0].kind == "error"
    commands.handle(s, d, "/attack boss")  # in reach, so Thalia draws her scimitar
    assert s.encounter.main_weapon == "scimitar"
    commands.handle(s, d, "/attack boss offhand")  # the shortsword has Vex, not Nick
    assert s.encounter.bonus_used
    assert ("1d6+3", 0) in d.calls and ("1d6", 0) in d.calls  # no DEX bonus on the extra attack
    assert enemy(s).hp == 21 - 4 - 1 - 1
    assert "vexed" in enemy(s).flags  # Vex: advantage on the next attack


def test_nick_makes_the_extra_attack_free():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin boss"}])
    commands.handle(s, d, "/attack boss with shortsword")
    out = commands.handle(s, d, "/attack boss offhand")  # picks the scimitar, which has Nick
    assert "Nick" in texts(out.events) and not s.encounter.bonus_used
    assert commands.handle(s, d, "/attack boss offhand").events[0].kind == "error"  # once per turn


def test_hunters_mark_and_an_attack_share_a_turn():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "bugbear"}])
    assert not any(e.kind == "error" for e in commands.handle(s, d, "/cast hunter's mark").events)
    assert not any(e.kind == "error" for e in commands.handle(s, d, "/attack").events)


def test_bonus_action_spell_limits_the_other_spell_to_a_cantrip():
    cleric = build_character("Brother Ash", "Human", "cleric",
                             {"STR": 12, "DEX": 10, "CON": 14, "INT": 10, "WIS": 16, "CHA": 12}, level=3)
    s, d = GameState(cleric), Dice(Scripted([20, 1]))
    combat.start_combat(s, d, [{"kind": "bugbear"}])
    s.character.hp -= 5
    commands.handle(s, d, "/cast healing word")
    out = commands.handle(s, d, "/cast guiding bolt at bugbear")
    assert out.events[0].kind == "error" and "cantrip" in out.events[0].text
    out = commands.handle(s, d, "/cast sacred flame at bugbear")
    assert not any(e.kind == "error" for e in out.events)


def test_gm_sees_what_is_left_of_the_turn():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin boss", "range": "far"}])
    commands.handle(s, d, "/attack boss")
    summary = s.summary_for_gm()
    assert "action used" in summary
    assert "bonus free" in summary and "move free" in summary and "far" in summary


# ── Stunts (#2) ─────────────────────────────────────────────────────────────

def test_thrown_oil_save_for_half_and_item_used_up():
    s, d = game(20, 1)
    flasks = s.character.find_item("flask of oil").qty
    combat.start_combat(s, d, [{"kind": "goblin boss"}])
    result, _ = gm_tools.dispatch(s, d, "affect_enemy", {
        "targets": ["boss"], "reason": "Burning oil", "resolve": "save", "save": "DEX", "dc": 1,
        "damage": "2d6", "damage_type": "fire", "half": True, "consume_item": "flask of oil"})
    assert "saves" in result
    assert enemy(s).hp == 21 - 3  # 2d6 = 6, halved
    assert s.character.find_item("flask of oil").qty == flasks - 1 and s.encounter.action_used


def test_shove_knocks_prone_and_it_stands_next_turn():
    s, d = setup(20, 1, 1)  # it rolls a 1 on its save against DC 8 + STR 1 + proficiency 2
    combat.start_combat(s, d, [{"kind": "goblin boss"}])
    commands.handle(s, d, "/shove boss")
    boss = enemy(s)
    assert "prone" in boss.conditions
    assert commands.handle(s, d, "/attack boss").events[0].kind == "error"  # the shove was the attack
    events = combat.end_turn(s, d)
    assert "gets back on its feet" in texts(events) and "prone" not in boss.conditions


def test_prone_enemy_is_easier_to_hit_up_close():
    s, d = setup(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin boss"}])
    combat._add_condition(s.encounter.enemies()[0], "prone")  # (tripped)
    commands.handle(s, d, "/attack boss")
    assert ("1d20+5", 1) in d.calls


def test_timed_condition_wears_off():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    combat._add_condition(enemy(s), "stunned", 1)  # (a spell: stunts can't stun)
    events = combat.end_turn(s, d)
    assert "can't act" in texts(events) and "no longer stunned" in texts(events)
    assert not enemy(s).conditions


def test_bad_stunt_input_costs_nothing():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    result, _ = gm_tools.dispatch(s, d, "affect_enemy", {"targets": ["goblin"], "reason": "x", "damage": "lots"})
    assert result.startswith("error") and not s.encounter.action_used


# ── Gear (#4, #5) ───────────────────────────────────────────────────────────

def test_swapping_armor_through_inventory_keeps_it_worn():
    s, d = game()
    assert s.character.ac == 15
    gm_tools.dispatch(s, d, "change_inventory", {"item": "chain shirt", "qty": 1})
    result, _ = gm_tools.dispatch(s, d, "change_inventory", {"item": "studded leather", "qty": -1})
    assert s.character.armor == "chain shirt" and s.character.ac == 15  # 13 + DEX (max 2)
    assert "chain shirt" in result


def test_equip_tool_magic_armor_and_no_armor_changes_mid_fight():
    s, d = game(20, 1)
    s.character.add_item("studded leather +1")
    result, _ = gm_tools.dispatch(s, d, "equip_item", {"item": "studded leather +1"})
    assert s.character.ac == 16 and "16" in result
    combat.start_combat(s, d, [{"kind": "goblin"}])
    result, _ = gm_tools.dispatch(s, d, "equip_item", {"item": "leather"})
    assert result.startswith("error") and s.character.ac == 16


def test_magic_weapon_adds_to_hit_and_damage():
    s, d = setup(20, 1, 19, 1)
    s.character.add_item("longsword +1")
    combat.start_combat(s, d, [{"kind": "goblin boss"}])
    commands.handle(s, d, "/attack boss with longsword +1")
    assert ("1d20+4", 0) in d.calls  # STR +1, proficiency +2, magic +1
    assert ("1d10+2", 0) in d.calls  # versatile: two hands with no shield, so 1d10


def test_gm_potion_tool_rolls_heals_and_takes_the_action():
    s, d = game(20, 1, 4, 4)  # 2d4+2 = 10
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    s.character.hp = 5
    result, _ = gm_tools.dispatch(s, d, "use_item", {"item": "potion"})
    assert s.character.hp == 15 and not s.character.find_item("potion of healing")
    assert s.encounter.bonus_used and not s.encounter.action_used and "drinks" in result  # 2024: bonus action


# ── Saves ───────────────────────────────────────────────────────────────────

def test_old_saves_without_range_fields_still_load():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    data = s.encounter.to_dict()
    for key in ("moves_left", "disengaged", "reaction_used", "attack_action", "main_weapon", "thrown"):
        data.pop(key)
    for c in data["combatants"]:
        for key in ("range", "reaction_used", "timers", "prefers"):
            c.pop(key)
    enc = Encounter.from_dict(data)
    assert enc.enemies()[0].range == "close" and enc.moves_left == 1


# ── What you can still do this turn ─────────────────────────────────────────

def _options(s):
    return dict(combat.turn_options(s))


def test_turn_options_follow_what_is_left_this_turn():
    s, d = game(20, 1, 1, 15, 4, 18, 3, 15, 4, 15, 4)
    combat.start_combat(s, d, [{"kind": "goblin"}, {"kind": "goblin", "range": "far"}])
    o = _options(s)
    assert o["Action"][0] == "/attack goblin warrior" and "/cast cure wounds" in o["Action"]
    assert "/cast hunter's mark at goblin warrior" in o["Bonus action"] and "/use potion" in o["Bonus action"]
    assert "/move goblin warrior 2" in o["Move"] and o["Done"] == ["/end"]
    s.character.weapon = "scimitar"
    commands.handle(s, d, "/attack goblin warrior with scimitar")
    o = _options(s)
    assert "Action" not in o  # the Attack action is spent; the shortsword strike isn't free (it has Vex, not Nick)
    assert "/offhand goblin warrior" in o["Bonus action"]
    commands.handle(s, d, "/offhand goblin warrior")
    assert "Bonus action" not in _options(s)


def test_nick_offhand_is_listed_as_free():
    s, d = game(20, 1, 1, 15, 4, 18, 3)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    commands.handle(s, d, "/attack goblin with shortsword")
    o = _options(s)
    assert "/offhand goblin warrior (free with Nick)" in o["Action"]
    assert "/offhand goblin warrior" not in o["Bonus action"]


def test_turn_options_for_prone_and_spent_slots():
    s, d = game(20, 1, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    s.character.conditions.append("prone")
    s.character.slots_used[0] = 3
    s.character.used["favored enemy"] = 2
    s.character.used["longstrider (free)"] = 1  # her Wood Elf Longstrider, once per long rest
    o = _options(s)
    assert o["Move"] == ["/stand"]
    casts = [c for c in o["Action"] + o.get("Bonus action", []) if c.startswith("/cast")]
    assert casts == ["/cast druidcraft"]  # only her Wood Elf cantrip is left


def test_rogue_cunning_action_options_are_bonus_actions():
    s = GameState(build_character("Vex", "halfling", "rogue", {"STR": 8, "DEX": 15, "CON": 14, "INT": 12, "WIS": 10, "CHA": 13},
                                  level=3, background="criminal"), location="T")
    d = Dice(Scripted([20, 1, 1]))
    s.cover = True
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    o = _options(s)
    assert {"/dash", "/disengage", "/hide", "/features steady aim"} <= set(o["Bonus action"])
    assert "/dash" not in o["Action"]


def test_every_listed_option_actually_works():
    import copy
    s, d = game(*([20, 1, 1] + [12] * 60))
    combat.start_combat(s, d, [{"kind": "goblin"}, {"kind": "goblin", "range": "far"}])
    for part, cmds in combat.turn_options(s):
        for cmd in cmds:
            trial = copy.deepcopy(s)
            out = commands.handle(trial, d, cmd.partition(" (")[0])
            assert not any(e.kind == "error" for e in out.events), (part, cmd, [e.text for e in out.events])


def test_far_enemy_gets_a_thrown_weapon_when_you_have_no_bow():
    from quill.character import premade
    s = GameState(premade("fighter"), location="T")
    d = Dice(Scripted([20, 1, 1, 15, 4, 4]))  # a Champion rolls initiative with advantage
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    first = combat.player_attack(s, d, "goblin")[0].text
    assert "Javelin" in first and "(thrown)" in first


def test_far_enemy_skips_a_bow_with_no_arrows_for_a_thrown_weapon():
    s, d = game(20, 1, 15, 4, 4)
    ch = s.character
    ch.remove_item("arrows", 20)
    ch.add_item("dagger", 2)
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    first = combat.player_attack(s, d, "goblin")[0].text
    assert "Dagger" in first and "(thrown)" in first


def test_half_the_arrows_shot_come_back_after_the_fight():
    s, d = game(20, 1, 1, 1, 1, 1, 1)  # every shot misses
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    for _ in range(5):
        s.encounter.action_used = False
        combat.player_attack(s, d, "goblin")
    assert s.character.find_item("arrows").qty == 15
    events = combat.end_combat(s, "victory")
    assert s.character.find_item("arrows").qty == 17
    assert any("recover 2 of the 5 arrows" in e.text for e in events)


def test_you_get_up_when_the_fight_ends():
    s, d = game()
    combat.start_combat(s, d, [{"kind": "goblin"}])
    s.character.conditions.append("prone")
    combat.end_combat(s, "victory", award_xp=False)
    assert "prone" not in s.character.conditions


def test_waking_outside_a_fight_or_loading_an_old_save_stands_you_up():
    from quill import actions
    s, d = game()
    s.character.hp = 0
    s.character.conditions += ["unconscious", "prone"]
    actions.heal_player(s, 5)
    assert not {"unconscious", "prone"} & set(s.character.conditions)
    s.character.conditions.append("prone")  # an old save, left lying down after a fight
    assert "prone" not in GameState.from_dict(s.to_dict()).character.conditions
    # knocked down by a trap (still prone in s, the save above was a copy): /stand works outside combat too
    commands.handle(s, d, "/stand")
    assert "prone" not in s.character.conditions
    assert commands.handle(s, d, "/stand").events[0].kind == "error"


def test_still_down_after_waking_mid_fight():
    from quill import actions
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    s.character.hp = 0
    s.character.conditions += ["unconscious", "prone"]
    actions.heal_player(s, 5)
    assert "prone" in s.character.conditions


def test_a_stunt_that_hurts_takes_the_turn_and_a_roll():
    s, d = setup(20, 1, 1, 1)
    combat.start_combat(s, d, [{"kind": "bandit", "count": 3}])
    names = [e.name for e in s.encounter.enemies()]
    for bad in ({"cost": "free", "resolve": "save", "damage": "2d10"},  # free, but it hurts
                {"resolve": "auto", "condition": "blinded"},  # no roll, but it hinders
                {"resolve": "save", "condition": "paralyzed"}, {"resolve": "save", "condition": "unconscious"},
                {"resolve": "save", "condition": "stunned"}):  # only spells and monsters do that
        summary, _ = gm_tools.dispatch(s, d, "affect_enemy", {"targets": names, "reason": "Sand", **bad})
        assert summary.startswith("error")
    assert all(not e.conditions and e.hp == e.hp_max for e in s.encounter.enemies())
    assert not s.encounter.action_used  # (refused: nothing spent)
    gm_tools.dispatch(s, d, "affect_enemy", {"targets": [names[0]], "reason": "Moves a stool", "cost": "free"})
    assert not s.encounter.action_used  # a harmless stunt can still be free


def test_sand_in_the_eyes_needs_a_failed_save_and_wears_off():
    s, d = setup(20, 1, 1, 1)
    combat.start_combat(s, d, [{"kind": "bandit"}])
    summary, events = gm_tools.dispatch(s, d, "affect_enemy", {"targets": ["bandit"], "reason": "Sand in the eyes",
                                                               "resolve": "save", "save": "DEX",
                                                               "condition": "blinded"})
    assert "error" not in summary and "DEX" in texts(events) and s.encounter.action_used
    if "blinded" in enemy(s).conditions:  # (failed the save)
        assert enemy(s).timers["blinded"] == 1  # until its next turn ends: never the whole fight
    summary, _ = gm_tools.dispatch(s, d, "affect_enemy", {"targets": ["bandit"], "reason": "x", "resolve": "save",
                                                          "condition": "prone", "rounds": 50, "cost": "bonus"})
    if "prone" in enemy(s).conditions:
        assert enemy(s).timers["prone"] <= 10


def test_an_old_save_with_the_removed_spells_cast_list_still_loads():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    data = s.encounter.to_dict() | {"spells_cast": ["fire bolt"]}
    assert Encounter.from_dict(data).combatants and not hasattr(Encounter.from_dict(data), "spells_cast")

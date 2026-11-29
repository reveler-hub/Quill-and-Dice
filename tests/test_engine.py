import random

import pytest

from dungeon import actions, combat, commands, gm_tools, rules
from dungeon.character import premade
from dungeon.dice import Dice, DiceError, parse
from dungeon.state import GameState


class Scripted(random.Random):
    """RNG that returns queued die faces (clamped to the die size)."""

    def __new__(cls, faces):  # (Python 3.10 would pass the faces on to random.Random as its seed)
        return super().__new__(cls, 0)

    def __init__(self, faces):
        super().__init__(0)
        self.faces = list(faces)

    def randint(self, a, b):
        return min(b, max(a, self.faces.pop(0))) if self.faces else b // 2


def game(*faces):
    return GameState(premade(), location="Test"), Dice(Scripted(faces))


# ── Dice ────────────────────────────────────────────────────────────────────

def test_parse_expressions():
    assert parse("2d6+3") == ([(1, 2, 6)], 3)
    assert parse("d20 - 1") == ([(1, 1, 20)], -1)
    assert parse("1d8+1d6+2") == ([(1, 1, 8), (1, 1, 6)], 2)
    for bad in ("", "abc", "2d", "1d1", "1000d6", "2d6++1"):
        with pytest.raises(DiceError):
            parse(bad)


def test_advantage_keeps_high_and_disadvantage_low():
    d = Dice(Scripted([5, 17, 5, 17]))
    assert d.roll("1d20+2", 1).total == 19
    assert d.roll("1d20+2", -1).total == 7


def test_crit_doubles_dice_not_modifier():
    r = Dice(Scripted([3, 4])).roll("1d6+2", crit=True)
    assert r.total == 9 and len(r.groups[0].kept) == 2


def test_advantage_cancels():
    assert rules.combine(1, 1, -1) == 0
    assert rules.combine(1, 0) == 1
    assert rules.combine(-1, -1) == -1


# ── Character ───────────────────────────────────────────────────────────────

def test_premade_derived_stats():
    ch = premade()
    assert ch.level == 3 and ch.prof == 2
    assert ch.hp_max == 10 + 2 + 2 * (6 + 2)  # 28
    assert ch.ac == 15  # studded leather 12 + DEX 3
    assert ch.skill_bonus("stealth") == 3 + 2 * 2  # Expertise doubles proficiency
    assert ch.slots_max[0] == 3
    assert ch.spell_dc == 12
    assert ch.species == "elf" and ch.background == "soldier" and ch.subclass == "hunter"
    assert ch.masteries == ["scimitar", "shortsword"] and "archery" in ch.feats


def test_level_up_from_xp():
    s, d = game()
    actions.gain_xp(s, 2700 - s.character.xp)
    assert s.character.level == 4
    assert s.character.hp_max == 28 + 8


# ── Checks & pending rolls ──────────────────────────────────────────────────

def test_poisoned_gives_disadvantage_on_checks():
    s, d = game(18, 4)
    s.character.conditions.append("poisoned")
    events, ok = actions.ability_check(s, d, "stealth", 12)
    assert ok is False  # kept the 4: 4 + 7 = 11


def test_gm_requested_save_applies_consequences():
    s, d = game(2, 6, 6)  # save roll 2 → fail; damage 6+6
    result, _ = gm_tools.dispatch(s, d, "request_roll", {
        "kind": "save", "stat": "dex", "dc": 13, "reason": "trap",
        "on_fail": {"damage": "2d6", "damage_type": "piercing", "condition": "prone"}})
    assert s.pending_roll
    out = commands.handle(s, d, "/save")
    assert out.narrate
    assert s.pending_roll is None
    assert s.character.hp == 28 - 12
    assert "prone" in s.character.conditions


# ── Combat ──────────────────────────────────────────────────────────────────

def test_combat_flow_and_xp():
    # Player init 20, goblin init 1. Attack: d20=15 hits AC 15; damage longbow 1d8=8 +3 = 11 kills (7 hp).
    s, d = game(20, 1, 15, 8)
    gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "goblin", "range": "far"}]})
    assert s.encounter and s.encounter.is_player_turn
    arrows = s.character.find_item("arrows").qty
    xp = s.character.xp
    out = commands.handle(s, d, "/attack goblin")
    assert out.narrate
    assert s.encounter is None
    assert s.character.xp == xp + 50
    assert s.character.find_item("arrows").qty == arrows - 1


def test_monsters_act_on_their_turn():
    # Goblin wins initiative (20 vs player's 1), hits (d20 18) for 1d6=6 +2 = 8.
    s, d = game(1, 20, 18, 6)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    assert s.character.hp == 28 - 8
    assert s.encounter.is_player_turn


def test_action_economy():
    s, d = game(20, 1, 1, 1)  # player first; attack rolls a natural 1
    combat.start_combat(s, d, [{"kind": "goblin"}])
    commands.handle(s, d, "/attack")
    out = commands.handle(s, d, "/attack")
    assert out.events[0].kind == "error"


def test_hunters_mark_adds_force_damage_and_is_free_via_favored_enemy():
    # init; attack 15; scimitar 1d6 rolled twice (Savage Attacker) 2 and 1, keep 2, +3; mark 1d6 force = 4
    s, d = game(20, 1, 15, 2, 1, 4)
    combat.start_combat(s, d, [{"kind": "bugbear"}])
    commands.handle(s, d, "/cast hunter's mark")
    ch = s.character
    assert ch.slots_used[0] == 0 and ch.uses_left("favored enemy") == 1 and ch.concentration == "hunter's mark"
    commands.handle(s, d, "/attack")
    bugbear = s.encounter.enemies()[0]
    assert bugbear.hp == 33 - (2 + 3) - 4


def test_drop_to_zero_and_death_saves():
    s, d = game()
    actions.damage_player(s, d, 28)
    assert s.character.hp == 0 and "unconscious" in s.character.conditions
    d2 = Dice(Scripted([20]))
    actions.death_save(s, d2)
    assert s.character.hp == 1 and "unconscious" not in s.character.conditions


def test_massive_damage_kills():
    s, d = game()
    actions.damage_player(s, d, 28 + 28)
    assert s.character.death.dead


def test_vulnerability():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "skeleton"}])
    sk = s.encounter.enemies()[0]
    combat.damage_monster(s, d, sk, {"bludgeoning": 5})
    assert sk.hp == 13 - 10


# ── Rest, items, save/load ──────────────────────────────────────────────────

def test_potion_and_rests():
    s, d = game(4, 4)
    s.character.hp = 5
    commands.handle(s, d, "/use potion")
    assert s.character.hp == 5 + 10
    assert not s.character.find_item("potion of healing")
    s.character.slots_used[0] = 3
    commands.handle(s, d, "/rest long")
    assert s.character.hp == 28 and s.character.slots_used[0] == 0


def test_save_load_roundtrip(tmp_path):
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin", "count": 2}])
    gm_tools.dispatch(s, d, "update_quest", {"title": "Find the caravan"})
    path = s.save(tmp_path / "x.json")
    s2 = GameState.load(path)
    assert s2.to_dict() == s.to_dict()
    assert len(s2.encounter.enemies()) == 2


def test_gm_summary_is_compact():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin boss"}])
    summary = s.summary_for_gm()
    assert "Goblin Boss (unhurt, close)" in summary
    assert "action free, bonus free, move free" in summary
    assert len(summary) < 600


def test_unknown_tool_and_bad_input_are_reported():
    s, d = game()
    assert gm_tools.dispatch(s, d, "nope", {})[0].startswith("error")
    assert gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "tarrasque"}]})[0].startswith("error")
    assert gm_tools.dispatch(s, d, "damage_player", {"dice": "lots", "reason": "x"})[0].startswith("error")

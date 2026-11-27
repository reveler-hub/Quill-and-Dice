"""Companions: NPCs who travel with the player and fight beside them."""

from dungeon import actions, combat, commands, gm_tools
from dungeon.character import premade
from dungeon.dice import Dice
from dungeon.state import GameState
from tests.test_engine import Scripted, game


def with_sildar(*faces, hero=None):
    s = GameState(hero or premade(), location="Road")
    d = Dice(Scripted(list(faces)))
    gm_tools.dispatch(s, d, "companion", {"action": "join", "name": "Sildar Hallwinter", "kind": "tough"})
    return s, d


def ally(s):
    return s.encounter.allies()[0]


def test_companion_joins_is_saved_and_shown_to_the_gm(tmp_path):
    s, _ = with_sildar()
    comp = s.companions[0]
    assert (comp.name, comp.kind, comp.hp, comp.hp_max) == ("Sildar Hallwinter", "tough", 32, 32)
    assert "Companions: Sildar Hallwinter (tough, 32/32 HP)" in s.summary_for_gm()
    path = s.save(tmp_path / "save.json")
    assert GameState.load(path).companions == s.companions
    old = s.to_dict()
    del old["companions"]
    assert GameState.from_dict(old).companions == []  # saves from before companions still load


def test_companion_fights_and_monsters_can_go_for_them():
    # Thalia 20, Sildar 10, goblin 1. Sildar hits (18) for 4+2. The goblin picks Sildar (2 of 1d2) and hits for 6+2.
    s, d = with_sildar(20, 10, 1, 18, 4, 2, 18, 6)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    assert [c.name for c in s.encounter.combatants] == ["Thalia Brightwind", "Sildar Hallwinter", "Goblin Warrior"]
    events = commands.handle(s, d, "/end").events
    text = " ".join(e.text for e in events)
    assert "Sildar Hallwinter[/] → Goblin Warrior" in text and s.encounter.enemies()[0].hp == 4
    assert "Goblin Warrior[/] → [#9ece6a]Sildar Hallwinter" in text and ally(s).hp == 24
    assert s.encounter.is_player_turn


def test_downed_companion_stays_down_after_the_fight_until_healed_or_rested():
    s, d = with_sildar(20, 10, 1, 18, 4, 2, 18, 6)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    ally(s).hp = 3
    commands.handle(s, d, "/end")
    assert ally(s).status == "down" and ally(s).hp == 0
    events = combat.end_combat(s, "victory")
    assert s.companions[0].hp == 0 and any("down but still breathing" in e.text for e in events)
    assert "Sildar Hallwinter (tough, 0/32 HP, down)" in s.summary_for_gm()
    actions.short_rest(s, Dice(Scripted([4])), 0)
    assert s.companions[0].hp == 1
    actions.long_rest(s)
    assert s.companions[0].hp == 32


def test_heal_a_companion_with_a_spell_or_divine_spark():
    s, d = with_sildar(20, 10, 1, 4, 4)
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    ally(s).hp = 10
    hp = s.character.hp
    opts = dict(combat.turn_options(s))
    assert "/cast cure wounds on sildar hallwinter" in opts["Action"]
    commands.handle(s, d, "/cast cure wounds on sildar")
    assert ally(s).hp > 10 and s.character.hp == hp

    from tests.test_rules2024 import hero
    s, d = with_sildar(6, hero=hero("cleric", "dwarf"))
    s.companions[0].hp = 0
    commands.handle(s, d, "/feature spark sildar")
    assert s.companions[0].hp > 0 and s.character.uses_left("channel divinity") == 1


def test_monsters_turn_on_the_companion_while_the_player_is_down():
    s, d = with_sildar(20, 10, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    s.character.hp = 0
    s.character.conditions += ["unconscious", "prone"]
    goblin = s.encounter.enemies()[0]
    events = combat.monster_turn(s, Dice(Scripted([18, 5])), goblin)
    assert "Sildar Hallwinter" in events[0].text and ally(s).hp == 25


def test_companion_landing_the_last_blow_ends_the_fight():
    s, d = with_sildar(20, 10, 1, 18, 6)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    s.encounter.enemies()[0].hp = 2
    xp = s.character.xp
    commands.handle(s, d, "/end")
    assert s.encounter is None and s.character.xp > xp and s.companions[0].hp == 32


def test_gm_can_dismiss_and_heal_companions():
    s, d = with_sildar(4, 4)
    s.companions[0].hp = 20
    gm_tools.dispatch(s, d, "companion", {"action": "heal", "name": "sildar", "dice": "2d4+2"})
    assert s.companions[0].hp == 30
    gm_tools.dispatch(s, d, "companion", {"action": "leave", "name": "Sildar"})
    assert s.companions == [] and "Companions" not in s.summary_for_gm()
    s2, d2 = game(20, 1)
    _, events = gm_tools.dispatch(s2, d2, "companion", {"action": "join", "name": "Nessa", "kind": "dragon"})
    assert events[0].kind == "error" and s2.companions == []


# ── When the player goes down ───────────────────────────────────────────────

def knock_out(s, stable=True):
    ch = s.character
    ch.hp = 0
    ch.conditions += ["unconscious", "prone"]
    ch.death.stable = stable


def test_companions_fight_on_while_the_player_lies_stable():
    s, d = with_sildar(20, 10, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    knock_out(s)
    s.encounter.enemies()[0].hp = 1
    # Sildar misses (1), the goblin misses him (2), your turn passes while you're out cold, then Sildar's
    # mace (18 to hit, 4 damage) finishes the goblin. Before, the fight ended with "player_down" at your turn.
    events = combat.end_turn(s, Dice(Scripted([1, 2, 18, 4])))
    text = " ".join(e.gm or "" for e in events)
    assert "companions keep fighting" in text and "Combat over: victory" in text and s.encounter is None


def test_a_companion_stabilizes_you_if_the_fight_ends_while_youre_dying():
    s, d = with_sildar(20, 10, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    knock_out(s, stable=False)
    events = combat.end_combat(s, "victory")
    assert s.character.death.stable and "binds your wounds" in events[0].text


def test_with_nobody_to_help_the_death_saves_play_out():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    knock_out(s, stable=False)
    combat.end_combat(s, "victory", dice=Dice(Scripted([15, 15, 15])))
    assert s.character.death.stable and s.character.death.successes == 3


def test_coming_round_after_1d4_hours():
    s, d = game(3)
    assert actions.come_round(s, d)[0].kind == "error"  # not at 0 HP
    knock_out(s)
    start = s.clock
    _, events = gm_tools.dispatch(s, d, "rest", {"kind": "come_round"})
    ch = s.character
    assert ch.hp == 1 and "unconscious" not in ch.conditions and "prone" in ch.conditions
    assert s.clock - start == 180 and "after 3 hours" in events[1].text


def test_sneak_attack_works_with_a_companion_beside_the_target():
    from tests.test_rules2024 import hero
    s, d = with_sildar(20, 10, 1, 15, 3, 3, 3, 3, hero=hero("rogue", "halfling"))
    combat.start_combat(s, d, [{"kind": "tough"}])
    text = " ".join(e.text for e in combat.player_attack(s, d, "tough"))
    assert "sneak attack" in text

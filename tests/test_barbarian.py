"""The Barbarian (SRD 5.2.1): Rage, Unarmored Defense, Danger Sense, Reckless Attack, Primal Knowledge, the Path
of the Berserker's Frenzy and Mindless Rage, Extra Attack, Fast Movement and Feral Instinct."""

from rich.text import Text

from quill import actions, combat, commands, gm_tools
from quill.character import build_character, premade
from quill.state import GameState
from tests.test_tactics import Recording


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def rook(level=3, **kw):
    ch = premade("barbarian") if level == 3 else build_character(
        "Rook", "orc", "barbarian", {"STR": 15, "DEX": 14, "CON": 13, "INT": 8, "WIS": 12, "CHA": 10},
        level=level, background="soldier", background_bonus={"STR": 2, "CON": 1}, **kw)
    return GameState(ch, location="Millbrook")


def fight(s, *faces, kind="bandit", **more):
    d = Recording(20, 1, *faces)  # (initiative: the hero first)
    combat.start_combat(s, d, [{"kind": kind, **more}])
    assert s.encounter.is_player_turn
    return d


def test_rook_is_ready_to_play():
    ch = premade("barbarian")
    assert (ch.name, ch.pronouns, ch.species, ch.subclass) == ("Rook Embertusk", "they/them", "orc", "berserker")
    assert (ch.hp, ch.ac, ch.speed) == (32, 14, 30)  # d12 hit die; AC 10 + DEX 2 + CON 2, no armor
    assert ch.uses_left("rage") == 3 and ch.masteries == ["greataxe", "handaxe"]
    assert "animal handling" in ch.skill_profs  # Primal Knowledge's extra skill at level 3
    assert ch.weapon == "greataxe" and ch.find_item("handaxe").qty == 4 and ch.find_item("potion of healing")
    assert "Orc Barbarian 3 (Path of the Berserker)" in ch.gm_sheet()


def test_unarmored_defense_counts_a_shield_but_not_armor():
    ch = premade("barbarian")
    ch.shield = True
    assert ch.ac == 16
    ch.shield, ch.armor = False, "hide"
    assert ch.ac == 12 + 2  # hide armor: 12 + DEX (max 2), no CON


def test_rage_halves_weapon_damage_and_ends_with_the_fight():
    s = rook()
    d = fight(s)
    events = commands.handle(s, d, "/rage").events
    ch = s.character
    assert ch.raging and ch.uses_left("rage") == 2 and s.encounter.bonus_used and "You Rage!" in plain(events)
    assert "half damage from bludgeoning, piercing and slashing" in plain(events)
    hp = ch.hp
    actions.damage_player(s, d, 10, "slashing")
    actions.damage_player(s, d, 4, "fire")
    assert ch.hp == hp - 5 - 4
    assert "rage" in s.summary_for_gm()  # (active effects, for the GM)
    assert "already raging" in plain(commands.handle(s, d, "/rage").events)
    events = combat.end_combat(s)
    assert not ch.raging and "Your Rage ends as the fight ends." in plain(events)


def test_no_rage_in_heavy_armor_or_without_uses_and_no_spells_while_raging():
    s = rook()
    fight(s)
    ch = s.character
    ch.armor = "chain mail"
    assert "heavy armor" in plain(combat.take_action(s, Recording(), "rage"))
    ch.armor, ch.used["rage"] = None, 3
    assert "no Rage left" in plain(combat.take_action(s, Recording(), "rage"))
    ch.used["rage"] = 0
    combat.take_action(s, Recording(), "rage")
    ch.spells.append("fire bolt")
    assert "can't cast spells while raging" in plain(combat.cast_spell(s, Recording(), "fire bolt", ["bandit"]))


def test_rage_adds_damage_to_strength_attacks_only():
    s = rook()
    d = fight(s, 15, 6)  # (a hit, then the greataxe's d12)
    combat.take_action(s, d, "rage")
    events = combat.player_attack(s, d, "bandit", "greataxe")
    assert "rage" in plain(events) and any(e == "2" for e, _ in d.calls)
    s = rook()
    s.character.add_item("shortbow")
    s.character.add_item("arrows", 20)
    d = fight(s, 15, 4, range="far")
    combat.take_action(s, d, "rage")
    events = combat.player_attack(s, d, "bandit", "shortbow")
    assert "rage" not in plain(events)  # (a DEX weapon)


def test_rage_lasts_while_you_attack_or_spend_a_bonus_action_on_it():
    s = rook()
    d = fight(s, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2)  # (misses all round)
    combat.take_action(s, d, "rage")
    combat.end_turn(s, d)  # the turn it began: it goes on
    assert s.character.raging and s.encounter.is_player_turn
    combat.player_attack(s, d, "bandit", "greataxe")
    combat.end_turn(s, d)  # attacked (even a miss): it goes on
    assert s.character.raging
    events = combat.end_turn(s, d)  # no attack, but a free bonus action keeps it
    assert s.character.raging and "keep your Rage going" in plain(events)
    combat.take_action(s, d, "dodge")
    s.encounter.bonus_used = True
    events = combat.end_turn(s, d)  # no attack and no bonus action left: it ends
    assert not s.character.raging and "Your Rage ends (you didn't attack this turn)." in plain(events)


def test_falling_unconscious_ends_rage():
    s = rook()
    d = fight(s)
    combat.take_action(s, d, "rage")
    s.character.hp, s.character.used["relentless endurance"] = 5, 1  # (the orc's second wind is spent)
    events = actions.damage_player(s, d, 6, "fire")  # (fire: not resisted)
    assert s.character.hp == 0 and not s.character.raging and "Your Rage ends as you fall." in plain(events)


def test_reckless_attack_gives_advantage_both_ways_and_frenzy_adds_damage_once():
    s = rook()
    d = fight(s, 15, 15, 6, 3, 3, 15, 6, kind="bugbear warrior")  # (tough enough to stay up)
    combat.take_action(s, d, "rage")
    events = combat.take_action(s, d, "reckless")
    assert "Reckless Attack!" in plain(events) and s.encounter.reckless and s.encounter.exposed
    events = combat.player_attack(s, d, "bugbear", "greataxe")
    assert "reckless" in plain(events) and ("1d20+5", 1) in d.calls
    assert "frenzy" in plain(events) and any(e == "2d6" for e, _ in d.calls)  # (rage damage +2: 2d6)
    assert "already attacking recklessly" in plain(combat.take_action(s, d, "reckless"))
    bugbear = s.encounter.find("bugbear")
    d.calls.clear()
    combat._monster_attack(s, d, bugbear, bugbear.attacks[0])
    assert d.calls[0][1] == 1  # (attacks against you have Advantage)
    combat._begin_player_turn(s)
    assert not s.encounter.reckless and not s.encounter.exposed
    d.rng.faces = [2]
    combat.player_attack(s, d, "bugbear", "greataxe")  # (a miss)
    assert "before your first attack" in plain(combat.take_action(s, d, "reckless"))


def test_reckless_attack_needs_level_2_and_the_hints_offer_it():
    s = rook(level=1)
    fight(s)
    assert "level 2" in plain(combat.take_action(s, Recording(), "reckless"))
    s = rook()
    fight(s)
    hints = dict(combat.turn_options(s))
    assert any(h.startswith("/reckless") for h in hints["Before attacking"]) and "/rage" in hints["Bonus action"]


def test_danger_sense_and_rages_strength_rolls_have_advantage():
    s = rook()
    d = Recording(10, 10, 10, 10, 10, 10)
    actions.saving_throw(s, d, "DEX", 10)
    assert d.calls[-1][1] == 1  # Danger Sense
    actions.saving_throw(s, d, "STR", 10)
    assert d.calls[-1][1] == 0
    s.character.effects.append("rage")
    actions.saving_throw(s, d, "STR", 10)
    assert d.calls[-1][1] == 1
    events, _ = actions.ability_check(s, d, "athletics", 10)
    assert d.calls[-1][1] == 1
    events, _ = actions.ability_check(s, d, "intimidation", 10)  # Primal Knowledge: STR instead of CHA
    assert d.calls[-1][1] == 1 and "STR" in plain(events)


def test_mindless_rage_at_level_6_and_feral_instinct_at_7():
    s = rook(level=6)
    fight(s)
    s.character.conditions.append("frightened")
    events = combat.take_action(s, Recording(), "rage")
    assert "frightened" not in s.character.conditions
    events = actions.set_condition(s, "charmed", True)
    assert "Mindless Rage" in plain(events) and "charmed" not in s.character.conditions
    s = rook(level=7)
    d = Recording(5, 18, 1)
    combat.start_combat(s, d, [{"kind": "bandit"}])
    assert d.calls[0][1] == 1  # (initiative with Advantage)


def test_level_5_hits_twice_and_moves_faster():
    ch = rook(level=5).character
    assert ch.attacks_per_action == 2 and ch.speed == 40


def test_reaching_level_3_brings_the_path_and_a_skill():
    s = rook(level=2)
    s.character.xp = 900
    events = actions.level_up(s)
    ch = s.character
    assert ch.level == 3 and ch.subclass == "berserker" and ch.uses_left("rage") == 3
    assert "Primal Knowledge: you're now proficient in" in plain(events)


def test_rests_bring_rage_back():
    s = rook()
    s.character.used["rage"] = 3
    actions.short_rest(s, Recording(), 0)
    assert s.character.uses_left("rage") == 1
    actions.long_rest(s)
    assert s.character.uses_left("rage") == 3


def test_the_gm_can_rage_and_attack_recklessly_for_the_player():
    s = rook()
    d = fight(s)
    gm, _ = gm_tools.dispatch(s, d, "player_action", {"action": "rage"})
    assert not gm.startswith("error") and s.character.raging
    gm, _ = gm_tools.dispatch(s, d, "player_action", {"action": "reckless_attack"})
    assert not gm.startswith("error") and s.encounter.reckless


def test_build_your_own_barbarian():
    from quill.creation import build_your_own
    from tests.test_creation import script
    ask, ask_name, _ = script("Barbarian", "Goliath", "Stone", "Soldier", "Level 3", "Use the recommended",
                              "+2 STR (15→17), +1 CON", "Nature", "Survival", "50 GP", "She/her", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.cls == "barbarian" and ch.subclass == "berserker" and ch.uses_left("rage") == 3
    assert {"nature", "survival", "athletics", "intimidation"} <= set(ch.skill_profs) and len(ch.skill_profs) == 5
    assert ch.armor is None and ch.ac == 10 + ch.mod("DEX") + ch.mod("CON") and ch.weapon == "greataxe"


def test_a_rage_survives_saving_and_loading_mid_fight_but_not_after(tmp_path):
    s = rook()
    fight(s)
    combat.take_action(s, Recording(), "rage")
    back = GameState.load(s.save(tmp_path / "rook.json"))
    assert back.character.raging and back.character.uses_left("rage") == 2
    s.encounter = None
    assert not GameState.load(s.save(tmp_path / "rook.json")).character.raging


def test_the_app_shows_the_rage_and_says_reckless_attack_in_words():
    import asyncio

    from textual.app import App
    from textual.widgets import Static

    from quill.tui import app as appmod
    s = rook()
    fight(s)
    combat.take_action(s, Recording(), "rage")

    class Panels(App):
        def compose(self):
            yield appmod.CharacterSheet(s)
            yield appmod.SidePanel(s)

    async def rows():
        app = Panels()
        async with app.run_test(size=(150, 60)):
            return " ".join(str(w.render()) for w in app.query(Static))

    shown = asyncio.run(rows())
    assert "Raging" in shown and "Before you attack" in shown and "I attack recklessly" in shown

"""The Warlock (SRD 5.2.1): Pact Magic, Eldritch Invocations (Agonizing Blast, Repelling Blast, Fiendish Vigor,
Eldritch Mind, Armor of Shadows, Devil's Sight) and Magical Cunning, with the Fiend Patron (Dark One's Blessing,
Fiend Spells, Dark One's Own Luck); Eldritch Blast and Hex."""

from rich.text import Text

from quill import actions, combat, commands, gm_tools
from quill.character import build_character, premade
from quill.state import GameState
from tests.test_tactics import Recording


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def malric(level=3):
    ch = premade("warlock") if level == 3 else build_character(
        "Malric", "tiefling", "warlock", {"STR": 8, "DEX": 14, "CON": 13, "INT": 12, "WIS": 10, "CHA": 15},
        level=level, lineage="infernal", background="acolyte", background_bonus={"CHA": 2, "WIS": 1})
    return GameState(ch, location="Millbrook")


def fight(s, *faces, kind="bugbear warrior", **more):
    more.setdefault("range", "far")  # (a ranged spell attack beside an enemy has Disadvantage)
    d = Recording(20, 1, *faces)  # (initiative: the hero first)
    combat.start_combat(s, d, [{"kind": kind, **more}])
    assert s.encounter.is_player_turn
    return d


def answer(monkeypatch, pick):
    asked = []

    def ask(title, body, options):
        asked.append((title, options))
        return pick(options) if callable(pick) else pick
    monkeypatch.setattr(actions, "ask_choice", ask)
    return asked


def test_malric_is_ready_to_play():
    ch = premade("warlock")
    assert (ch.name, ch.pronouns, ch.species, ch.subclass) == ("Malric Ashgrave", "he/him", "tiefling", "fiend")
    assert (ch.hp, ch.ac, ch.spell_dc) == (21, 13, 13) and ch.slots_max[:3] == [0, 2, 0]  # two level 2 slots
    assert ch.invocations == ["agonizing blast", "repelling blast", "fiendish vigor"]
    assert {"eldritch blast", "hex", "burning hands", "command", "scorching ray", "false life"} <= set(ch.spells)
    assert ch.find_item("sickle") and ch.uses_left("magical cunning") == 1
    assert "Tiefling Warlock 3 (Fiend Patron)" in ch.gm_sheet()


def test_pact_magic_slots_by_level():
    assert malric(level=1).character.slots_max[:1] == [1]
    assert malric(level=5).character.slots_max[:3] == [0, 0, 2]
    assert malric(level=7).character.slots_max[:4] == [0, 0, 0, 2]


def test_a_level_1_spell_uses_the_pact_slot_and_a_short_rest_brings_it_back():
    s = malric()
    d = fight(s, 2, kind="bandit")
    events = combat.cast_spell(s, d, "charm person", ["bandit"])
    assert "level 2 slot" in plain(events) and s.character.slots_left(2) == 1
    combat.end_combat(s)
    actions.short_rest(s, Recording(), 0)
    assert s.character.slots_left(2) == 2


def test_eldritch_blast_with_agonizing_and_repelling_blast():
    s = malric()
    d = fight(s, 15, 6, range="close")  # (beside it: Disadvantage, so the d20 is rolled twice)
    d.rng.faces = [15, 15, 6]
    events = combat.cast_spell(s, d, "eldritch blast", ["bugbear"])
    assert ("1d10+3", 0) in d.calls  # Agonizing Blast: + CHA
    assert "Repelling Blast" in plain(events) and s.encounter.find("bugbear").range == "far"


def test_eldritch_blast_fires_two_beams_at_level_5():
    s = malric(level=5)
    d = fight(s, 15, 5, 15, 5)
    events = combat.cast_spell(s, d, "eldritch blast", ["bugbear"])
    assert "Beam 2 of 2" in plain(events) and [e for e, _ in d.calls].count("1d10+4") == 2


def test_hex_adds_necrotic_damage_and_moves_when_its_target_drops():
    s = malric()
    d = fight(s, 1, 15, 6, 6, kind="bandit", count=2)  # (the second bandit's initiative; then a hit, 1d10, 1d6)
    events = commands.handle(s, d, "/cast hex at bandit 1").events
    assert "cursed" in plain(events) and s.encounter.bonus_used and s.character.concentration == "hex"
    events = combat.cast_spell(s, d, "eldritch blast", ["bandit 1"])
    assert "necrotic" in plain(events) and "hex" in plain(events)
    assert "Your Hex can move" in plain(events)  # (the bandit fell)
    s.encounter.bonus_used = False
    events = combat.cast_spell(s, d, "hex", ["bandit 2"])
    assert "slot" not in plain(events).split("cursed")[0] and s.character.slots_left(2) == 1


def test_dark_ones_blessing_gives_temp_hp_on_a_kill():
    s = malric()
    d = fight(s, 15, 10, kind="goblin warrior")  # (10 + 3 force: it falls)
    combat.cast_spell(s, d, "eldritch blast", ["goblin"])
    assert s.character.temp_hp == 3 + 3  # CHA + warlock level


def test_fiendish_vigor_casts_false_life_free_with_the_most_hp():
    s = malric()
    events = commands.handle(s, Recording(), "/cast false life").events
    assert "Fiendish Vigor" in plain(events) and s.character.temp_hp == 12 and s.character.slots_left(2) == 2


def test_armor_of_shadows_and_devils_sight():
    s = malric(level=7)
    ch = s.character
    assert "armor of shadows" in ch.invocations and ch.darkvision == 120
    ch.armor = None
    commands.handle(s, Recording(), "/cast mage armor")
    assert ch.ac == 13 + 2 and ch.slots_left(4) == 2


def test_eldritch_mind_keeps_concentration_with_advantage():
    s = malric(level=1)
    assert s.character.invocations == ["eldritch mind"]
    s.character.concentration = "hex"
    d = Recording(5, 15)
    actions._concentration_check(s, d, 4)
    assert d.calls[0][1] == 1


def test_dark_ones_own_luck_adds_a_d10_to_a_failed_save(monkeypatch):
    s = malric(level=6)
    answer(monkeypatch, 0)
    d = Recording(8, 7)
    events, ok = actions.saving_throw(s, d, "WIS", 13)
    assert ok and "Dark One's Own Luck +7" in plain(events) and s.character.uses_left("dark one's own luck") == 3


def test_magical_cunning_brings_back_half_the_slots():
    s = malric()
    ch = s.character
    ch.slots_used[1] = 2
    events = commands.handle(s, Recording(), "/features magical cunning").events
    assert "Magical Cunning" in plain(events) and ch.slots_left(2) == 1
    assert "used Magical Cunning" in plain(combat.magical_cunning(s))


def test_levelling_brings_invocations_and_the_patron():
    s = malric(level=1)
    ch = s.character
    ch.xp = 300
    events = actions.level_up(s)
    assert len(ch.invocations) == 3 and "Eldritch Invocation" in plain(events) and ch.slots_max[0] == 2
    ch.xp = 900
    actions.level_up(s)
    assert ch.subclass == "fiend" and "scorching ray" in ch.spells and ch.slots_max[:2] == [0, 2]


def test_the_gm_can_use_magical_cunning():
    s = malric()
    s.character.slots_used[1] = 1
    gm, _ = gm_tools.dispatch(s, Recording(), "player_action", {"action": "magical_cunning"})
    assert not gm.startswith("error") and s.character.slots_left(2) == 2


def test_build_your_own_warlock():
    from quill.creation import build_your_own
    from tests.test_creation import script
    ask, ask_name, _ = script("More", "Warlock", "Dwarf", "Sage", "Level 1", "Use the recommended",
                              "+2 CON (13→15), +1 INT", "Deception", "Religion", "50 GP", "She/her", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.cls == "warlock" and ch.slots_max[0] == 1 and ch.invocations == ["eldritch mind"]

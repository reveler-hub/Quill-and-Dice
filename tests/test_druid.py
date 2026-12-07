"""The Druid (SRD 5.2.1): Spellcasting, Druidic, Primal Order (Magician), Wild Shape, Wild Resurgence and Elemental
Fury (Potent Spellcasting), with the Circle of the Land (Circle spells, Land's Aid, Natural Recovery)."""

from rich.text import Text

from quill import actions, combat, commands, gm_tools
from quill.character import build_character, premade
from quill.state import GameState
from tests.test_tactics import Recording


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def fen(level=3):
    ch = premade("druid") if level == 3 else build_character(
        "Fen", "gnome", "druid", {"STR": 8, "DEX": 13, "CON": 14, "INT": 12, "WIS": 15, "CHA": 10},
        level=level, lineage="forest gnome", background="sage", background_bonus={"WIS": 2, "CON": 1})
    return GameState(ch, location="Millbrook")


def fight(s, *faces, kind="bandit", **more):
    d = Recording(20, 1, *faces)  # (initiative: the hero first)
    combat.start_combat(s, d, [{"kind": kind, **more}])
    assert s.encounter.is_player_turn
    return d


def test_fen_is_ready_to_play():
    ch = premade("druid")
    assert (ch.name, ch.pronouns, ch.species, ch.subclass) == ("Fen Thornwhistle", "he/him", "gnome", "land")
    assert (ch.hp, ch.ac, ch.spell_dc) == (24, 14, 13)  # leather 11 + DEX 1, shield 2
    assert ch.uses_left("wild shape") == 2 and ch.slots_max[:2] == [4, 2]
    assert {"speak with animals", "burning hands", "fire bolt", "produce flame"} <= set(ch.spells)  # (arid land)
    assert ("Magician", 3) in ch.skill_parts("nature")  # Primal Order: + WIS to Arcana and Nature
    assert "Gnome Druid 3 (Circle of the Land)" in ch.gm_sheet()


def test_wild_shape_takes_the_beasts_body_and_keeps_your_hp():
    s = fen()
    d = fight(s)
    ch = s.character
    hp = ch.hp
    events = commands.handle(s, d, "/features wild shape wolf").events
    assert "You become a wolf" in plain(events) and s.encounter.bonus_used
    assert (ch.form, ch.ac, ch.speed, ch.hp, ch.temp_hp) == ("wolf", 12, 40, hp, 3)
    assert ch.mod("STR") == 2 and ch.mod("WIS") == 3 and ch.uses_left("wild shape") == 1
    assert "can't cast spells as a wolf" in plain(combat.cast_spell(s, d, "produce flame", ["bandit"]))
    assert "A brown bear is too mighty" in plain(combat.wild_shape(s, d, "brown bear"))
    assert "can't throw" in plain(combat.throw_item(s, d, "flask of oil", "bandit"))


def test_a_beast_attacks_with_its_own_bite_and_knocks_prone():
    s = fen()
    d = fight(s, 15, 4)
    combat.wild_shape(s, d, "wolf")
    s.encounter.find("bandit").range = "close"
    events = combat.player_attack(s, d, "bandit")
    assert "Bite → Bandit" in plain(events) and ("1d20+4", 0) in d.calls and ("1d6+2", 0) in d.calls
    assert "knocked Prone" in plain(events)
    s = fen(level=4)
    d = fight(s, 15, 3, 15, 3)
    combat.wild_shape(s, d, "black bear")
    s.encounter.find("bandit").range = "close"
    assert s.character.attacks_per_action == 2
    combat.player_attack(s, d, "bandit")
    assert s.encounter.attacks_left == 1


def test_changing_back_and_falling_end_wild_shape(tmp_path):
    s = fen()
    d = fight(s)
    combat.wild_shape(s, d, "panther")
    back = GameState.load(s.save(tmp_path / "fen.json"))
    assert back.character.form == "panther"
    s.encounter.bonus_used = False
    events = commands.handle(s, d, "/features wild shape end").events
    assert "own form" in plain(events) and not s.character.form and s.character.ac == 14
    combat.end_combat(s)
    combat.wild_shape(s, d, "wolf")
    s.character.temp_hp = 0
    s.character.hp = 2
    events = actions.damage_player(s, d, 5, "fire")
    assert not s.character.form and "own form as you fall" in plain(events)


def test_wild_shape_lasts_hours_and_comes_back_on_rests():
    s = fen()
    ch = s.character
    combat.wild_shape(s, Recording(), "wolf")
    s.advance(61)
    actions.expire_spells(s)
    assert not ch.form  # (half the druid level, rounded down: 1 hour)
    ch.used["wild shape"] = 2
    actions.short_rest(s, Recording(), 0)
    assert ch.uses_left("wild shape") == 1
    actions.long_rest(s)
    assert ch.uses_left("wild shape") == 2


def test_wild_resurgence_trades_a_slot_for_a_shape():
    s = fen(level=5)
    ch = s.character
    ch.used["wild shape"] = 2
    d = fight(s)
    events = combat.wild_shape(s, d, "ape")
    assert "Wild Resurgence" in plain(events) and ch.form == "ape" and ch.slots_left(1) == 3
    s = fen()
    s.character.used["wild shape"] = 2
    assert "No Wild Shape left" in plain(combat.wild_shape(s, Recording(), "wolf"))


def test_lands_aid_hurts_enemies_and_heals():
    s = fen()
    ch = s.character
    ch.hp = 10
    d = fight(s, 1, 2, 2, 4, 4, 4, 4, kind="goblin warrior", count=2)  # (2nd initiative) 2d6, 2 saves, 2d6
    events = commands.handle(s, d, "/features land's aid").events
    assert "Land's Aid" in plain(events) and ch.uses_left("wild shape") == 1 and s.encounter.action_used
    assert ch.hp == 18 and ("2d6", 0) in d.calls


def test_land_spells_follow_the_land_chosen():
    s = fen()
    ch = s.character
    assert "burning hands" in ch.spells
    events = commands.handle(s, Recording(), "/land polar").events
    assert "polar" in plain(events) and ch.land == "polar"
    assert "burning hands" not in ch.spells and {"hold person", "ray of frost", "fog cloud"} <= set(ch.spells)
    assert "fire bolt" in ch.spells  # (still Magic Initiate's)
    assert "long rest" in plain(commands.handle(s, Recording(), "/land temperate").events)
    actions.long_rest(s)
    commands.handle(s, Recording(), "/land temperate")
    assert ch.land == "temperate" and "misty step" in ch.spells


def test_natural_recovery_on_a_short_rest_at_level_6(monkeypatch):
    s = fen(level=6)
    ch = s.character
    ch.slots_used[:3] = [2, 1, 1]
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: 0)
    events = actions.short_rest(s, Recording(), 0)
    assert "Natural Recovery" in plain(events) and sum(ch.slots_used) < 4
    assert ch.uses_left("natural recovery") == 0


def test_potent_spellcasting_adds_wisdom_to_cantrips():
    s = fen(level=7)
    d = fight(s, 15, 5, range="far")
    events = combat.cast_spell(s, d, "produce flame", ["bandit"])
    assert "potent spellcasting" in plain(events)


def test_the_hints_and_the_gm_offer_wild_shape():
    s = fen()
    d = fight(s)
    hints = dict(combat.turn_options(s))
    assert any(h.startswith("/features wild shape") for h in hints["Bonus action"])
    assert any("land's aid" in h for h in hints["Action"])
    gm, _ = gm_tools.dispatch(s, d, "player_action", {"action": "wild_shape", "target": "wolf"})
    assert not gm.startswith("error") and s.character.form == "wolf"
    hints = dict(combat.turn_options(s))
    assert not any(h.startswith("/cast") for h in hints.get("Action", []))


def test_levelling_brings_wild_shape_then_the_circle():
    s = fen(level=1)
    ch = s.character
    assert "speak with animals" in ch.spells and "wild shape" not in [n for n, *_ in ch.resources()]
    ch.xp = 300
    actions.level_up(s)
    assert ch.uses_left("wild shape") == 2
    ch.xp = 900
    actions.level_up(s)
    assert ch.subclass == "land" and "burning hands" in ch.spells


def test_build_your_own_druid():
    from quill.creation import build_your_own
    from tests.test_creation import script
    ask, ask_name, _ = script("More", "Druid", "Dwarf", "Sage", "Level 1", "Use the recommended",
                              "+2 WIS (15→17), +1 CON", "Medicine", "Survival", "50 GP", "They/them", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.cls == "druid" and ch.subclass is None and "speak with animals" in ch.spells

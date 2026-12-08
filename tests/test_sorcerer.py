"""The Sorcerer (SRD 5.2.1): Spellcasting, Innate Sorcery, Font of Magic, Metamagic, Sorcerous Restoration and
Sorcery Incarnate, with Draconic Sorcery (Draconic Resilience, Draconic Spells, Elemental Affinity)."""

from rich.text import Text

from quill import actions, combat, commands, gm_tools
from quill.character import build_character, premade
from quill.state import GameState
from tests.test_tactics import Recording


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def sorva(level=3):
    ch = premade("sorcerer") if level == 3 else build_character(
        "Sorva", "dragonborn", "sorcerer", {"STR": 8, "DEX": 13, "CON": 14, "INT": 10, "WIS": 12, "CHA": 15},
        level=level, lineage="red", background="acolyte", background_bonus={"CHA": 2, "WIS": 1})
    return GameState(ch, location="Millbrook")


def fight(s, *faces, kind="bugbear warrior", **more):
    """(Enemies start at range unless said: a ranged spell attack beside an enemy has Disadvantage.)"""
    more.setdefault("range", "far")
    d = Recording(20, 1, *faces)  # (initiative: the hero first)
    combat.start_combat(s, d, [{"kind": kind, **more}])
    assert s.encounter.is_player_turn
    return d


def test_sorva_is_ready_to_play():
    ch = premade("sorcerer")
    assert (ch.name, ch.pronouns, ch.species, ch.subclass) == ("Sorva Flamecrest", "she/her", "dragonborn", "draconic")
    assert (ch.hp, ch.ac, ch.spell_dc) == (23, 14, 13)  # Draconic Resilience: +3 HP, AC 10 + DEX + CHA
    assert ch.uses_left("sorcery points") == 3 and ch.uses_left("innate sorcery") == 2
    assert ch.metamagic == ["quickened spell", "empowered spell"] and ch.slots_max[:2] == [4, 2]
    assert {"chromatic orb", "command", "fire bolt", "shield"} <= set(ch.spells)
    assert "Dragonborn Sorcerer 3 (Draconic Sorcery)" in ch.gm_sheet()


def test_innate_sorcery_raises_the_dc_and_gives_advantage():
    s = sorva()
    d = fight(s, 15, 4)
    events = commands.handle(s, d, "/features innate sorcery").events
    assert "Innate Sorcery!" in plain(events) and s.character.spell_dc == 14 and s.encounter.bonus_used
    assert s.character.uses_left("innate sorcery") == 1
    d.calls.clear()
    combat.cast_spell(s, d, "fire bolt", ["bugbear"])
    assert d.calls[0][1] == 1  # (Advantage on the spell attack)
    assert "already active" in plain(combat.innate_sorcery(s))


def test_quickened_spell_casts_as_a_bonus_action_for_two_points():
    s = sorva()
    d = fight(s, 15, 4, 15, 4)
    events = commands.handle(s, d, "/cast quickened fire bolt at bugbear").events
    assert "Quickened Spell (2 sorcery points)" in plain(events)
    assert s.encounter.bonus_used and not s.encounter.action_used and s.character.uses_left("sorcery points") == 1
    commands.handle(s, d, "/cast fire bolt at bugbear")  # (the action is still free)
    assert s.encounter.action_used
    assert "needs 2 sorcery points" in plain(combat.cast_spell(s, d, "ray of frost", ["bugbear"],
                                                              metamagic=["quickened"]))


def test_heightened_and_unknown_metamagic():
    s = sorva()
    d = fight(s, 2, kind="bandit")
    events = combat.cast_spell(s, d, "hold person", ["bandit"], metamagic=["empowered"])
    assert "doesn't deal damage" in plain(events)
    assert "don't know Heightened" in plain(combat.cast_spell(s, d, "hold person", ["bandit"],
                                                               metamagic=["heightened"]))
    s.character.metamagic = ["heightened spell", "empowered spell"]
    d.calls.clear()
    events = combat.cast_spell(s, d, "hold person", ["bandit"], metamagic=["heightened"])
    assert "Heightened: disadvantage" in plain(events) and d.calls[0][1] == -1


def test_empowered_spell_rerolls_low_damage_dice():
    s = sorva()
    d = fight(s, 15, 1, 1, 1, 8, 8, 8)  # a hit; chromatic orb's 3d8 rolls 1, 1, 1; the rerolls are 8s
    events = combat.cast_spell(s, d, "chromatic orb", ["bugbear"], metamagic=["empowered"])
    assert "Empowered: rerolled 1, 1, 1 → 8, 8, 8" in plain(events)  # (up to CHA +3 dice)
    assert s.character.uses_left("sorcery points") == 2


def test_empowered_spell_costs_nothing_when_theres_nothing_to_reroll():
    s = sorva()
    d = fight(s, 15, 8, 7, 6)  # a hit, and no die at half or less
    events = combat.cast_spell(s, d, "chromatic orb", ["bugbear"], metamagic=["empowered"])
    assert "no low dice to reroll, so no sorcery point spent" in plain(events)
    assert s.character.uses_left("sorcery points") == 3
    s = sorva()
    d = fight(s, 1)  # a miss: no damage to reroll either
    combat.cast_spell(s, d, "chromatic orb", ["bugbear"], metamagic=["empowered"])
    assert s.character.uses_left("sorcery points") == 3


def test_chromatic_orb_picks_a_type_the_target_doesnt_resist():
    s = sorva()
    d = fight(s, 15, 4, 4, 4, kind="skeleton")  # (skeletons: immune to poison, vulnerable to bludgeoning)
    events = combat.cast_spell(s, d, "chromatic orb", ["skeleton"])
    assert "fire" in plain(events)
    t = s.encounter.find("skeleton")
    assert combat._best_type(t, ["fire", "poison", "thunder"], "fire") in ("fire", "thunder")
    t.resist = ["fire"]
    assert combat._best_type(t, ["fire", "cold"], "fire") == "cold"


def test_distant_spell_reaches_an_enemy_out_of_reach():
    s = sorva()
    s.character.metamagic = ["distant spell", "quickened spell"]
    d = fight(s, 15, 4, kind="bandit")
    assert "out of reach" in plain(combat.cast_spell(s, d, "shocking grasp", ["bandit"]))
    events = combat.cast_spell(s, d, "shocking grasp", ["bandit"], metamagic=["distant"])
    assert "Distant Spell" in plain(events) and "Spell attack" in plain(events)


def test_font_of_magic_turns_slots_into_points_and_back():
    s = sorva()
    ch = s.character
    assert "already full" in plain(combat.font_of_magic(s, "slot", 1))
    ch.used["sorcery points"] = 3
    commands.handle(s, Recording(), "/font slot 2")
    assert ch.uses_left("sorcery points") == 2 and ch.slots_left(2) == 1
    commands.handle(s, Recording(), "/font make 1")
    assert ch.uses_left("sorcery points") == 0 and ch.slots_left(1) == 5  # (4, and one made)
    assert "sorcerer level 5" in plain(combat.font_of_magic(s, "points", 3))
    actions.long_rest(s)
    assert ch.slots_left(1) == 4 and ch.made_slots == [0] * 9  # (the made slot fades)


def test_a_made_slot_survives_saving(tmp_path):
    s = sorva()
    s.character.used["sorcery points"] = 1
    combat.font_of_magic(s, "points", 1)
    back = GameState.load(s.save(tmp_path / "sorva.json"))
    assert back.character.slots_left(1) == 5


def test_elemental_affinity_adds_charisma_to_fire_and_resists_it():
    s = sorva(level=6)
    ch = s.character
    assert ch.affinity == "fire" and "fire" in ch.resist
    d = fight(s, 15, 5)
    events = combat.cast_spell(s, d, "fire bolt", ["bugbear"])
    assert "elemental affinity" in plain(events)
    d = Recording(5, 5, 5, 5, 5, 5, 5, 5, 1)
    s.encounter.slot_spell_cast = False
    s.encounter.action_used = False
    events = combat.cast_spell(s, d, "fireball", ["bugbear"])
    assert "+ 4 (elemental affinity) = 44" in plain(events)  # 8d6 of 5s, + CHA 4


def test_sorcerous_restoration_and_level_ups():
    s = sorva(level=5)
    ch = s.character
    assert ch.hp == build_character("x", "dragonborn", "sorcerer", ch.abilities, level=5, lineage="red").hp
    ch.used["sorcery points"] = 5
    actions.short_rest(s, Recording(), 0)
    assert ch.uses_left("sorcery points") == 2  # (half the level, rounded down)
    actions.short_rest(s, Recording(), 0)
    assert ch.uses_left("sorcery points") == 2  # (once per long rest)
    s = sorva(level=2)
    hp = s.character.hp
    s.character.xp = 900
    events = actions.level_up(s)
    assert s.character.hp == hp + 4 + 2 + 3 and s.character.subclass == "draconic"  # d6 average, CON, Resilience
    assert "swap one spell" in plain(events) and s.character.spell_swaps == 1
    actions.long_rest(s)
    assert s.character.spell_swaps == 1  # (kept until used)
    s = sorva(level=9)
    s.character.xp = 64000
    actions.level_up(s)
    assert len(s.character.metamagic) == 4


def test_sorcery_incarnate_allows_two_options():
    s = sorva(level=7)
    s.character.used["innate sorcery"] = 2
    d = fight(s, 15, 4)
    assert "Sorcery Incarnate" in plain(combat.innate_sorcery(s))
    assert s.character.uses_left("sorcery points") == 5
    s.character.metamagic = ["subtle spell", "distant spell", "empowered spell"]
    events = combat.cast_spell(s, d, "fire bolt", ["bugbear"], metamagic=["subtle", "distant"])
    assert "Subtle Spell and Distant Spell" in plain(events)


def test_the_gm_can_use_metamagic_and_font_of_magic():
    s = sorva()
    d = fight(s, 15, 4)
    gm, _ = gm_tools.dispatch(s, d, "player_cast", {"spell": "fire bolt", "targets": ["bugbear"],
                                                    "metamagic": ["quickened"]})
    assert not gm.startswith("error") and s.encounter.bonus_used
    combat.end_combat(s)
    gm, _ = gm_tools.dispatch(s, d, "player_action", {"action": "slot_to_points", "amount": 1})
    assert not gm.startswith("error") and s.character.uses_left("sorcery points") == 2


def test_build_your_own_sorcerer():
    from quill.creation import build_your_own
    from tests.test_creation import script
    ask, ask_name, _ = script("More", "Sorcerer", "Human", "Acolyte", "Level 1", "Use the recommended",
                              "+2 CHA (15→17), +1 WIS", "Arcana", "Deception", "Stealth", "Perception", "History", "Athletics", "50 GP", "They/them", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.cls == "sorcerer" and ch.subclass is None and ch.metamagic == []
    assert ch.ac == 10 + ch.mod("DEX") and len([s for s in ch.spells if s != "sacred flame"]) >= 6
    assert {"perception", "history", "athletics"} <= set(ch.skill_profs)  # the Skilled feat's three

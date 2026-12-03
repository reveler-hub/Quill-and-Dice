"""Spells from a species' lineage or legacy (2024): cantrips, and spells free once per long rest."""

from quill import actions, combat, commands, spellbook
from quill.character import build_character, premade
from quill.dice import Dice
from quill.state import GameState
from tests.test_engine import Scripted
from tests.test_rules2024 import _answer
from tests.test_tactics import texts

SCORES = {"STR": 15, "DEX": 13, "CON": 14, "INT": 8, "WIS": 12, "CHA": 10}


def hero(species, lineage, cls="fighter", level=3, *faces):
    ch = build_character("Test", species, cls, dict(SCORES), level=level, lineage=lineage, background="soldier")
    return GameState(ch, location="Test"), Dice(Scripted(list(faces)))


def test_each_lineage_gets_its_spells_by_level():
    cases = {("elf", "wood elf", 3): {"druidcraft", "longstrider"}, ("elf", "drow", 1): {"dancing lights"},
             ("elf", "high elf", 5): {"prestidigitation", "detect magic", "misty step"},
             ("gnome", "forest gnome", 1): {"minor illusion", "speak with animals"},
             ("gnome", "rock gnome", 1): {"mending", "prestidigitation"},
             ("tiefling", "infernal", 3): {"thaumaturgy", "fire bolt", "hellish rebuke"},
             ("tiefling", "chthonic", 5): {"thaumaturgy", "chill touch", "false life", "ray of enfeeblement"}}
    for (species, lineage, level), want in cases.items():
        s, _ = hero(species, lineage, level=level)
        assert set(s.character.species_spells) == want, (lineage, s.character.species_spells)
        assert want <= set(s.character.spells), lineage


def test_level_up_brings_the_next_lineage_spell():
    s, _ = hero("elf", "wood elf", level=4)
    events = actions.level_up(s)
    assert "pass without trace" in s.character.spells and "pass without trace" in texts(events).lower()


def test_an_old_save_gets_its_lineage_spells_and_they_dont_use_up_class_picks():
    s = GameState(premade("ranger"), location="Test")
    s.character.spells = ["hunter's mark", "cure wounds"]  # Thalia, saved before lineage spells existed
    ch = GameState.from_dict(s.to_dict()).character
    assert {"druidcraft", "longstrider"} <= set(ch.spells)
    assert spellbook.owed(ch) == (0, 2) and "longstrider" not in spellbook.choices(ch, False)


def test_free_once_per_long_rest_then_slots():
    s = GameState(premade("ranger"), location="Test")
    d = Dice(Scripted([]))
    events = commands.handle(s, d, "/cast longstrider").events
    assert "free, from your lineage" in texts(events) and s.character.slots_left(1) == 3
    commands.handle(s, d, "/cast longstrider")
    assert s.character.slots_left(1) == 2  # the free use is spent: a slot this time
    s.last_long_rest = None
    actions.long_rest(s)
    assert s.character.uses_left("longstrider (free)") == 1


def test_a_hero_without_slots_casts_with_their_best_mental_ability():
    s, d = hero("tiefling", "infernal", "fighter", 3)
    assert s.character.species_spell_ability == "WIS"  # WIS 12 beats CHA 10 and INT 8
    s.character.hp = 5
    events = commands.handle(s, d, "/cast hellish rebuke").events
    assert "reaction" in texts(events) and "a creature damages you" in texts(events)
    out = commands.handle(s, d, "/spells").events
    assert "(WIS)" in texts(out) and "1/1 free per long rest" in texts(out)


def test_hellish_rebuke_answers_a_hit(monkeypatch):
    s, d = hero("tiefling", "infernal", "fighter", 3, 20, 20, 1, 15, 3, 1, 6, 6)
    combat.start_combat(s, d, [{"kind": "tough"}])
    tough, = s.encounter.enemies()
    asked = _answer(monkeypatch, 0)
    combat._monster_attack(s, d, tough, tough.melee_attack)
    assert asked and asked[0][0] == "🔥 Hellish Rebuke"
    assert s.encounter.reaction_used and s.character.uses_left("hellish rebuke (free)") == 0
    assert tough.hp < tough.hp_max


def test_faerie_fire_gives_advantage_and_enfeeblement_hampers_melee():
    s, d = hero("elf", "drow", "wizard", 5, 20, 1, 1, 1)
    combat.start_combat(s, d, [{"kind": "goblin warrior"}])
    gob, = s.encounter.enemies()
    commands.handle(s, d, "/cast faerie fire at goblin")
    assert "outlined" in gob.flags and combat._outlined(gob) == 1
    actions.drop_concentration(s)
    assert "outlined" not in gob.flags

    t, d = hero("tiefling", "chthonic", "wizard", 5, 20, 1, 1)
    combat.start_combat(t, d, [{"kind": "tough"}])
    tough, = t.encounter.enemies()
    commands.handle(t, d, "/cast ray of enfeeblement at tough")
    assert "enfeebled" in tough.flags
    d.rng.faces[:] = [2, 2, 20]  # its attack misses (with disadvantage), then it makes its repeat save
    events = combat.monster_turn(t, d, tough)
    assert "enfeebled" in texts(events) and "shakes off" in texts(events) and "enfeebled" not in tough.flags


def test_false_life_and_ray_of_sickness():
    s, d = hero("tiefling", "chthonic", "fighter", 3, 4, 4)
    commands.handle(s, d, "/cast false life")
    assert s.character.temp_hp == 12
    a, d = hero("tiefling", "abyssal", "fighter", 3, 20, 20, 1, 20, 8, 8)
    combat.start_combat(a, d, [{"kind": "tough", "range": "far"}])
    commands.handle(a, d, "/cast ray of sickness at tough")
    assert "poisoned" in a.encounter.enemies()[0].conditions


def test_forest_gnomes_speak_with_animals_proficiency_times():
    s, _ = hero("gnome", "forest gnome", "fighter", 5)
    assert s.character.resource_max("speak with animals (free)") == 3


def test_spells_are_listed_by_level_with_each_description_under_its_name():
    s, d = hero("elf", "high elf", "wizard", 5)
    text = texts(commands.handle(s, d, "/spells").events)
    headings = [text.index(h) for h in ("Slots", "Cantrips", "Level 1", "Level 2", "Level 3")]
    assert headings == sorted(headings)
    lines = text.splitlines()
    fireball = next(i for i, line in enumerate(lines) if "Fireball" in line)
    assert lines[fireball].startswith("  ") and lines[fireball + 1].startswith("    A bead of fire")

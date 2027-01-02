"""Magic items that hold or turn spells (SRD 5.2.1): Ring of Spell Storing, Ring of Spell Turning, Rod of
Absorption and Wand of Wonder."""

from quill import actions, combat, commands
from tests.test_spells import caster, fight
from tests.test_tactics import texts

START = [20]


def has(name, *faces, cls="wizard", level=9):
    s, d = caster(cls, level, *faces)
    s.character.add_item(name)
    s.character.attuned.append(name)
    return s, d


def use(s, d, what):
    return texts(commands.handle(s, d, f"/use {what}").events)


def test_a_ring_of_spell_storing_keeps_spells_for_later():
    s, d = has("ring of spell storing", *START, *[10] * 40)
    ch = s.character
    assert "level 3 slot" in use(s, d, "ring of spell storing store fireball level 3")
    assert ch.slots_used[2] == 1 and "fireball/3/" in ch.choices["stored: ring of spell storing"]
    assert "room for 2" in use(s, d, "ring of spell storing store hold person level 4")
    gob, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    gob.hp = gob.hp_max = 200
    out = use(s, d, f"ring of spell storing fireball at {gob.name}")
    assert "from your ring of spell storing (level 3)" in out and gob.hp < 200
    assert ch.slots_used[2] == 1 and "stored: ring of spell storing" not in ch.choices


def test_a_ring_of_spell_turning_cancels_a_spell_you_save_against():
    s, d = has("ring of spell turning", 15, 15)
    ch = s.character
    hp = ch.hp
    actions.AGAINST_SPELL[0] = True
    try:
        _, ok = actions.saving_throw(s, d, "DEX", 10)
        actions.damage_player(s, d, 20, "fire")
    finally:
        actions.AGAINST_SPELL[0] = actions.TURNED[0] = False
    assert ok and ch.hp == hp


def test_a_rod_of_absorption_drinks_a_spell_and_pays_for_one(monkeypatch):
    s, d = has("rod of absorption", 4, *START, *[10] * 40)
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: 0)
    ch = s.character
    mage, = fight(s, d, {"kind": "mage"})
    sp = {"name": "Hold Person", "spell": True, "save": "WIS", "dc": 14, "condition": "paralyzed"}
    out = texts(combat._use_special(s, d, mage, sp))
    assert "drinks it in" in out and "paralyzed" not in ch.conditions
    energy = ch.choices["energy: rod of absorption"]
    assert energy >= 2 and ch.choices["absorbed: rod of absorption"] == 2
    s.encounter = None
    slots = list(ch.slots_used)
    out = use(s, d, "rod of absorption mage armor level 1")
    assert "from your rod of absorption" in out and ch.slots_used == slots
    assert ch.choices["energy: rod of absorption"] == energy - 1


def test_a_rod_of_absorption_needs_attuning_and_a_hand_to_hold_it(monkeypatch):
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: 0)
    sp = {"name": "Hold Person", "spell": True, "save": "WIS", "dc": 14, "condition": "paralyzed"}
    s, d = has("rod of absorption", 4, *START, *[10] * 40)
    ch = s.character
    for item in ("longsword", "shield"):  # (a sword and a shield: no hand to hold the rod)
        ch.add_item(item)
        actions.equip(s, item)
    mage, = fight(s, d, {"kind": "mage"})
    assert "drinks it in" not in texts(combat._use_special(s, d, mage, dict(sp)))
    s, d = has("rod of absorption", 4, *START, *[10] * 40)
    s.character.attuned.clear()  # (carried and in hand, but not attuned)
    mage, = fight(s, d, {"kind": "mage"})
    assert "drinks it in" not in texts(combat._use_special(s, d, mage, dict(sp)))


def test_a_wand_of_wonder_does_something_random():
    s, d = has("wand of wonder", 33, 4)  # (31-35: the magic bites you instead, 1d6 psychic)
    hp = s.character.hp
    out = use(s, d, "wand of wonder")
    assert s.character.hp == hp - 4 and s.character.charges_left("wand of wonder") == 6
    assert "can't choose" in use(s, d, "wand of wonder fireball") or "Fireball" not in out
    s, d = has("wand of wonder", *START, 5, 5, 5, *[10] * 40)
    gob, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    out = use(s, d, f"wand of wonder at {gob.name}")
    assert "Fireball" in out

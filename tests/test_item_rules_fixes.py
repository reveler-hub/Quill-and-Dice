"""Fixes from the SRD rules check of the magic items."""

from quill import combat as C
from quill import commands
from tests.test_spells import caster, fight
from tests.test_tactics import texts

START = [20, 10]  # (the hero wins initiative)


def has(name, *faces, cls="cleric", level=9):
    s, d = caster(cls, level, *faces)
    s.character.add_item(name)
    s.character.attuned.append(name)
    return s, d


def use(s, d, what):
    return texts(commands.handle(s, d, f"/use {what}").events)


def test_the_rod_of_rulership_charm_stops_attacks_until_hurt():
    s, d = has("rod of rulership", *START, 10, 1, 20, *[10] * 20)
    a, b = fight(s, d, {"kind": "goblin warrior"}, {"kind": "goblin warrior"})
    use(s, d, "rod of rulership")
    assert "ruled" in a.flags and "ruled" not in b.flags and s.encounter
    assert "waits for your command" in texts(C.monster_turn(s, d, a))
    C.damage_monster(s, d, a, 1)
    assert "ruled" not in a.flags and "charmed" not in a.conditions


def test_the_rod_ends_a_fight_when_every_foe_is_charmed():
    s, d = has("rod of rulership", *START, 1, *[10] * 20)
    fight(s, d, {"kind": "goblin warrior"})
    out = use(s, d, "rod of rulership")
    assert "bow to you" in out and not s.encounter


def test_armor_of_invulnerability_metal_shell():
    s, d = has("armor of invulnerability", *[10] * 20)
    ch = s.character
    ch.armor = "armor of invulnerability"
    assert "slashing" not in ch.item_immune()
    assert "living metal" in use(s, d, "armor of invulnerability")
    assert "slashing" in ch.item_immune()
    assert "used today" in use(s, d, "armor of invulnerability")
    ch.armor = None
    assert "slashing" not in ch.item_immune()


def test_a_brooch_of_shielding_stops_magic_missile():
    s, d = has("brooch of shielding", *START, *[10] * 20, cls="wizard")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    blocked, ev = C._shield_vs_missile(s, gob, {"name": "Magic Missile"})
    assert blocked and "Brooch of Shielding" in texts(ev)


def test_the_talisman_of_the_sphere_gives_advantage_to_seize_it():
    s, d = has("sphere of annihilation", *START, 2, 20, 1, *[10] * 8, cls="wizard")
    s.character.add_item("talisman of the sphere")
    s.character.attuned.append("talisman of the sphere")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    out = use(s, d, f"sphere of annihilation at {gob.name}")
    assert "(dropped 2)" in out and "SUCCESS" in out

"""Cursed magic items (SRD 5.2.1): Armor of Vulnerability, Demon Armor and the Shield of Missile Attraction."""

from quill import actions, combat, gm_tools
from quill.data import items as I
from tests.test_items import hero
from tests.test_spells import fight
from tests.test_tactics import texts


def wearing(name, *faces, level=11):
    s, d = hero("fighter", level, *faces)
    ch = s.character
    ch.add_item(name)
    actions.equip(s, name)
    actions.attune(s, name)
    return s, d


def test_armor_of_vulnerability_resists_one_and_doubles_the_others_until_remove_curse():
    s, d = wearing("plate of vulnerability (slashing)")
    ch = s.character
    assert ch.armor == "plate of vulnerability (slashing)" and ch.attuned == [ch.armor]
    assert "slashing" in ch.resist and ch.vulnerable == ["bludgeoning", "piercing"]
    hp = ch.hp
    actions.damage_player(s, d, 10, "piercing")
    assert ch.hp == hp - 20
    actions.damage_player(s, d, 10, "slashing")
    assert ch.hp == hp - 25
    actions.equip(s, "armor", unequip=True)
    assert "slashing" not in ch.resist and ch.vulnerable == ["bludgeoning", "piercing"]
    assert "cursed" in texts(actions.attune(s, "plate of vulnerability", end=True))
    gm_tools.dispatch(s, d, "attune_item", {"item": "plate of vulnerability", "end": True, "curse_lifted": True})
    assert not ch.attuned and not ch.vulnerable


def test_demon_armor_wont_come_off_and_its_claws_cut():
    s, d = wearing("demon armor (plate)", 20, *[15] * 20)
    ch = s.character
    ac = ch.ac
    ch.add_item("plate")
    ch.armor = "plate"
    assert I.armor_of("demon armor (plate)") == ("plate", 1) and ch.ac == ac - 1
    ch.armor = "demon armor (plate)"
    assert "won't come off" in texts(actions.equip(s, "armor", unequip=True)) and ch.armor
    assert "cursed" in texts(actions.attune(s, "demon armor", end=True))
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    ch.weapon = None
    out = texts(combat.unarmed_strike(s, d, gob, "damage"))
    assert "slashing" in out
    s.encounter = None
    gm_tools.dispatch(s, d, "attune_item", {"item": "demon armor", "end": True, "curse_lifted": True})
    actions.equip(s, "armor", unequip=True)
    assert ch.armor is None


def test_demon_armor_gives_disadvantage_against_demons():
    s, d = wearing("demon armor (plate)", 20, *[15] * 20)
    quasit, = fight(s, d, {"kind": "quasit"})
    sources, why = [], []
    from quill import weapons
    weapons.before_roll(s, quasit, "longsword", {"magic": 0}, False, sources, why)
    assert -1 in sources and "demon armor" in " ".join(why)
    actions.SAVE_SOURCE[0] = "quasit"
    try:
        ev, _ = actions.saving_throw(s, d, "WIS", 10)
    finally:
        actions.SAVE_SOURCE[0] = ""
    assert "Disadvantage" in texts(ev) or "disadvantage" in texts(ev).lower()


def test_a_shield_of_missile_attraction_halves_arrows_and_draws_them_from_allies():
    s, d = wearing("shield of missile attraction", 20, *[15] * 30)
    ch = s.character
    assert ch.shield and ch.item_flag("ranged_resist")
    gob, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    bow = next(a for a in gob.attacks if a.get("ranged"))
    out = texts(combat._monster_attack(s, d, gob, bow))
    assert "halved" in out
    friend = combat.Combatant(id="ally-1", name="Pip", initiative=1, dex_mod=0, is_player=False, kind="commoner",
                              hp=4, hp_max=4, ac=10, ally=True)
    out = texts(combat._monster_attack_ally(s, d, gob, bow, 0, friend))
    assert "swerves" in out and friend.hp == 4
    assert "cursed" in texts(actions.attune(s, "shield of missile attraction", end=True))

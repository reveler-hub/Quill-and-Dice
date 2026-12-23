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
    texts(commands.handle(s, d, "/end").events)  # (its flag is a pair, like every flag: end_turn reads them)
    assert "ruled" in a.flags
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


def test_the_berserker_axe_can_send_you_berserk():
    from quill import actions
    s, d = has("berserker axe (greataxe)", *START, *[1] * 5, cls="wizard")
    fight(s, d, {"kind": "goblin warrior"})
    out = texts(actions.damage_player(s, d, 1, "slashing"))
    assert "berserk" in out and "berserk" in s.character.effects
    assert "You're berserk" in texts(commands.handle(s, d, "/cast fire bolt").events)
    C.end_combat(s)
    assert "berserk" not in s.character.effects


def test_a_staff_of_charming_resists_and_reflects_enchantments(monkeypatch):
    from quill import actions
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: 0)
    s, d = has("staff of charming", *START, 1, 1, 20, 20, *[10] * 5, cls="wizard")
    ch = s.character
    fight(s, d, {"kind": "goblin warrior"})
    actions.ENCHANTMENT[0] = True
    try:
        ev, ok = actions.saving_throw(s, d, "WIS", 15)
        assert ok and "succeed instead" in texts(ev) and ch.charges_left("staff of charming", "resist") == 0
        ev, ok = actions.saving_throw(s, d, "WIS", 15)
        assert ok and "rebounds" in texts(ev) and ch.charges_left("staff of charming") == 9
    finally:
        actions.ENCHANTMENT[0] = False
    assert C._enchantment_at_one({"name": "Hold Person", "spell": True})
    assert not C._enchantment_at_one({"name": "Fireball", "spell": True})


def test_item_kinds_roll_on_the_srds_uneven_tables():
    from quill.data import items as I
    from quill.dice import Dice
    from tests.test_engine import Scripted
    kinds = I.unrolled_kinds("horn of valhalla")
    assert [I.roll_kind("horn of valhalla", kinds, Dice(Scripted([r]))) for r in (40, 41, 75, 76, 91, 100)] == \
        ["silver", "brass", "brass", "bronze", "iron", "iron"]
    kinds = I.unrolled_kinds("manual of golems")
    assert [I.roll_kind("manual of golems", kinds, Dice(Scripted([r]))) for r in (5, 6, 17, 18, 19)] == \
        ["clay", "flesh", "flesh", "iron", "stone"]


def test_a_ring_of_free_action_only_stops_magic():
    from quill import actions
    s, _ = has("ring of free action", *[10] * 5)
    actions.set_condition(s, "restrained", True)
    assert "restrained" in s.character.conditions  # (a net)
    actions.set_condition(s, "restrained", False)
    actions.AGAINST_SPELL[0] = True
    try:
        assert "keeps you from being paralyzed" in texts(actions.set_condition(s, "paralyzed", True))
    finally:
        actions.AGAINST_SPELL[0] = False
    assert "paralyzed" not in s.character.conditions


def test_the_ruin_card_takes_gems_but_not_magic_items():
    from quill import oddities
    s, d = has("pearl of power", *[10] * 5)
    ch = s.character
    ch.add_item("ruby")
    ch.add_item("emerald (gem)")
    ch.add_item("rope")
    oddities._card(s, d, "deck of many things", "ruin")
    assert not ch.find_item("ruby") and not ch.find_item("emerald") and ch.find_item("pearl of power")
    assert ch.find_item("rope") and ch.copper == 0


def test_allies_leave_a_foe_charmed_by_the_rod_alone():
    from tests.test_ally_damage import with_dog
    s, d, gob, dog = with_dog(*[20] * 30)
    gob.flags["ruled"] = ["item", "rod of rulership"]
    gob.conditions.append("charmed")
    C.ally_turn(s, d, dog)
    assert "ruled" in gob.flags and gob.hp == gob.hp_max


def test_immunity_is_worded_plainly():
    from quill import actions
    s, d = has("armor of invulnerability", *[10] * 5)
    s.character.potions["metal shell"] = 10**6
    s.character.armor = "armor of invulnerability"
    out = texts(actions.damage_player(s, d, 8, "slashing"))
    assert "You're immune to slashing damage." in out and "resist" not in out


def test_a_ring_of_three_wishes_copies_a_spell_for_a_charge():
    s, d = has("ring of three wishes", *START, *[10] * 40, cls="sorcerer", level=17)
    ch = s.character
    ch.spells = [x for x in ch.spells if x not in ("forcecage", "wish")]
    fight(s, d, {"kind": "goblin warrior", "range": "far"})
    slots = list(ch.slots_used)
    out = use(s, d, "ring of three wishes forcecage at Goblin Warrior")
    assert "You cast [b #bb9af7]Forcecage" in out and ch.charges_left("ring of three wishes") == 2, out
    assert ch.slots_used == slots
    assert "level 8 or lower" in use(s, d, "ring of three wishes meteor swarm")


def test_the_gm_sees_magic_items_in_the_sheet_not_the_turn_by_turn_state():
    s, _ = has("gem of brightness", *[10] * 5)
    assert "gem of brightness: 50 charges" in s.character.gm_sheet() and "/use it flare" in s.character.gm_sheet()
    assert "Magic items carried" not in s.summary_for_gm()

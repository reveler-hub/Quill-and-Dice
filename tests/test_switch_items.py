"""Magic items switched on with /use (SRD 5.2.1): Boots of Speed, cloaks and rings of invisibility, wings, wands,
horns, gems, ropes and dusts, and the Ring of Evasion and Gloves of Missile Snaring."""

from quill import actions, combat, commands, gm_tools
from tests.test_items import hero
from tests.test_spells import caster, fight
from tests.test_tactics import texts

START = [20]  # (the hero wins initiative: a goblin has a set score)


def wearing(name, *faces, cls="fighter", level=5):
    s, d = hero(cls, level, *faces)
    s.character.add_item(name)
    s.character.attuned.append(name)
    return s, d


def use(s, d, what):
    return texts(commands.handle(s, d, f"/use {what}").events)


def say(monkeypatch, pick):
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: pick)


def test_boots_of_speed_run_for_ten_minutes_between_long_rests():
    s, d = wearing("boots of speed")
    ch = s.character
    assert "Speed doubles" in use(s, d, "boots of speed")
    assert "boots of speed" in ch.potions
    s.advance(4)
    assert "go still" in use(s, d, "boots of speed")
    assert ch.choices["boots of speed used"] == 4 and "boots of speed" not in ch.potions
    assert "6 minutes left" in use(s, d, "boots of speed")
    s.advance(7)
    actions.expire_spells(s)
    assert "boots of speed" not in ch.potions
    assert "run their 10 minutes" in use(s, d, "boots of speed")
    actions.long_rest(s, d)
    assert "Speed doubles" in use(s, d, "boots of speed")


def test_opportunity_attacks_on_boots_of_speed_have_disadvantage():
    s, d = wearing("boots of speed", *START, *[10] * 30)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    use(s, d, "boots of speed")
    from quill import combat
    rolls = []
    real = combat._monster_attack
    combat._monster_attack = lambda st, dc, m, atk, extra_adv=0, charged=False: rolls.append(extra_adv) or []
    try:
        combat._opportunity_attack(s, d, gob)
    finally:
        combat._monster_attack = real
    assert rolls == [-1]


def test_a_cloak_of_invisibility_spends_a_charge_for_an_hour():
    s, d = wearing("cloak of invisibility")
    ch = s.character
    assert "fade from sight" in use(s, d, "cloak of invisibility")
    assert "invisible" in ch.conditions and ch.charges_left("cloak of invisibility") == 2
    s.advance(61)
    actions.expire_spells(s)
    assert "invisible" not in ch.conditions
    use(s, d, "cloak of invisibility")
    assert "seen again" in use(s, d, "cloak of invisibility") and "invisible" not in ch.conditions


def test_a_ring_of_invisibility_lasts_through_attacks_until_ended():
    s, d = wearing("ring of invisibility", *START, *[15] * 30)
    ch = s.character
    use(s, d, "ring of invisibility")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    commands.handle(s, d, f"/attack {gob.name}")
    assert "invisible" in ch.conditions
    commands.handle(s, d, "/end")
    assert "seen again" in use(s, d, "ring of invisibility") and "invisible" not in ch.conditions


def test_winged_boots_and_wings_of_flying():
    s, d = wearing("winged boots")
    ch = s.character
    use(s, d, "winged boots")
    assert "fly" in ch.potions and ch.charges_left("winged boots") == 3
    s.advance(61)
    events = texts(actions.expire_spells(s))
    assert "fly" not in ch.potions and "float gently down" in events
    s, d = wearing("wings of flying", 6)
    ch = s.character
    use(s, d, "wings of flying")
    assert "fly" in ch.potions
    assert "6 hours" in use(s, d, "wings of flying") and "fly" not in ch.potions
    assert "need to rest" in use(s, d, "wings of flying")
    s.advance(6 * 60)
    use(s, d, "wings of flying")
    assert "fly" in ch.potions


def test_a_carpet_of_flying_comes_in_sizes():
    s, d = hero("fighter", 15, 100)
    gm_tools.dispatch(s, d, "change_inventory", {"item": "carpet of flying"})
    carpet = s.character.find_item("carpet of flying").name
    assert carpet == "carpet of flying (huge)"
    assert "30 feet a turn" in use(s, d, "carpet of flying")


def test_a_horn_of_blasting_deafens_and_may_burst():
    s, d = hero("fighter", 5, *START, *[1] * 30)  # (a 1 on the d100: it bursts)
    s.character.add_item("horn of blasting")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    events = use(s, d, "horn of blasting")
    assert "deafened" in gob.conditions and gob.hp < 200
    assert "bursts" in events and not s.character.find_item("horn of blasting")
    assert s.character.hp < s.character.hp_max


def test_a_wand_of_paralysis_holds_a_foe_until_it_saves():
    s, d = caster("wizard", 5, *START, 1, *[10] * 20)
    s.character.add_item("wand of paralysis")
    s.character.attuned.append("wand of paralysis")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    assert "blue ray" in use(s, d, f"wand of paralysis at {gob.name}")
    assert "paralyzed" in gob.conditions and gob.save_ends["paralyzed"][:2] == ["CON", 15]
    assert s.character.charges_left("wand of paralysis") == 6


def test_a_ring_of_evasion_turns_a_failed_dex_save(monkeypatch):
    s, d = wearing("ring of evasion", 2)
    say(monkeypatch, 0)
    _, ok = actions.saving_throw(s, d, "DEX", 15)
    assert ok is True and s.character.charges_left("ring of evasion") == 2
    say(monkeypatch, 1)
    s, d = wearing("ring of evasion", 2)
    _, ok = actions.saving_throw(s, d, "DEX", 15)
    assert ok is False and s.character.charges_left("ring of evasion") == 3


def test_gloves_of_missile_snaring_cut_ranged_damage():
    from quill import wondrous
    s, d = wearing("gloves of missile snaring", *START, 10, 10)
    fight(s, d, {"kind": "goblin warrior"})
    dealt, ev = wondrous.snare(s, d, [(8, "piercing")])  # (a greatsword needs both hands only to attack)
    assert dealt[0][0] < 8
    assert s.encounter.reaction_used and "less damage" in texts(ev)


def test_gloves_of_missile_snaring_need_a_free_hand():
    from quill import wondrous
    s, d = wearing("gloves of missile snaring", *START, 10, 10)
    ch = s.character
    ch.add_item("longsword")
    ch.add_item("shield")
    actions.equip(s, "longsword")
    actions.equip(s, "shield")
    fight(s, d, {"kind": "goblin warrior"})
    assert ch.shield_in_hand and not wondrous.free_hand(s)
    dealt, ev = wondrous.snare(s, d, [(8, "piercing")])
    assert dealt == [(8, "piercing")] and not ev and not s.encounter.reaction_used
    s.encounter.extra_attack_used = True  # (a sword and a second Light weapon: no hand free either)
    ch.shield = None
    assert not wondrous.free_hand(s)


def test_a_periapt_of_health_heals_once_a_day():
    s, d = wearing("periapt of health", 4, 4)
    ch = s.character
    ch.hp = 1
    assert "glows warm" in use(s, d, "periapt of health") and ch.hp == 11
    assert "spent until dawn" in use(s, d, "periapt of health")
    assert ch.item_adv("poison saves")


def test_a_pearl_of_power_gives_back_a_slot():
    s, d = caster("wizard", 5)
    ch = s.character
    ch.add_item("pearl of power")
    ch.attuned.append("pearl of power")
    ch.slots_used[2] = 1
    assert "level 3 spell slot" in use(s, d, "pearl of power") and ch.slots_used[2] == 0
    assert "today already" in use(s, d, "pearl of power")


def test_a_necklace_of_fireballs_throws_beads():
    s, d = hero("fighter", 5, 3, *START, *[10] * 40)
    gm_tools.dispatch(s, d, "change_inventory", {"item": "necklace of fireballs"})
    ch = s.character
    assert ch.charges_left("necklace of fireballs") == 6
    fight(s, d, {"kind": "goblin warrior", "range": "far"})
    events = use(s, d, "necklace of fireballs level 5")
    assert "DC 15" in events and ch.charges_left("necklace of fireballs") == 3


def test_a_robe_of_scintillating_colors_dazzles():
    s, d = wearing("robe of scintillating colors", *START, 1, *[10] * 20)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    use(s, d, "robe of scintillating colors")
    assert "stunned" in gob.conditions and s.encounter.scintillating == 2


def test_a_bead_of_force_shuts_a_foe_away():
    s, d = hero("fighter", 5, *START, 1, *[2] * 20)
    s.character.add_item("bead of force", 2)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    use(s, d, f"bead of force at {gob.name}")
    assert "sphered" in gob.flags and s.character.find_item("bead of force").qty == 1
    assert "sphere of force" in texts(commands.handle(s, d, f"/attack {gob.name}").events)


def test_iron_bands_and_a_rope_hold_a_foe_until_let_go():
    s, d = hero("fighter", 5, *START, *[19] * 20)
    s.character.add_item("iron bands")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    use(s, d, f"iron bands at {gob.name}")
    assert "restrained" in gob.conditions and "restrained" not in gob.save_ends  # (no free save each turn)
    assert "let" in use(s, d, "iron bands") and "restrained" not in gob.conditions
    s, d = hero("fighter", 5, *START, *[1] * 20)
    s.character.add_item("rope of entanglement")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    use(s, d, f"rope of entanglement at {gob.name}")
    assert "restrained" in gob.conditions


def test_a_roped_foe_spends_its_action_on_a_check_to_get_free():
    s, d = hero("fighter", 5, *START, 1)  # (it fails its DEX save)
    s.character.add_item("rope of entanglement")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    use(s, d, f"rope of entanglement at {gob.name}")
    assert "restrained" in gob.conditions
    d.rng.faces[:] = (2,)  # (its check: 2 + its Acrobatics, short of 15)
    out = texts(combat.monster_turn(s, d, gob))
    assert "strains against the rope" in out and "Acrobatics" in out and "still held" in out
    assert "attacks" not in out.lower() and "restrained" in gob.conditions
    d.rng.faces[:] = (19,)
    out = texts(combat.monster_turn(s, d, gob))
    assert "breaks free" in out and "restrained" not in gob.conditions and s.character.find_item("rope of entanglement")


def test_iron_bands_break_on_a_dc_20_check_and_one_failure_stops_it_trying():
    s, d = hero("fighter", 5, *START)
    s.character.add_item("iron bands")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    d.rng.faces[:] = [19, 19]  # (the bands hit)
    use(s, d, f"iron bands at {gob.name}")
    d.rng.faces[:] = (5,)
    out = texts(combat.monster_turn(s, d, gob))
    assert "Strength (Athletics)" in out and "DC 20" in out and "still held" in out
    out = texts(combat.monster_turn(s, d, gob))
    assert "strains" not in out and "restrained" in gob.conditions  # (no more tries: it fights, held)
    s, d = hero("fighter", 5, *START)
    s.character.add_item("iron bands")
    ogre, = fight(s, d, {"kind": "ogre"})  # (Strength +4: a goblin's -1 can't reach 20)
    d.rng.faces[:] = [19, 19]
    use(s, d, f"iron bands at {ogre.name}")
    d.rng.faces[:] = (16,)
    out = texts(combat.monster_turn(s, d, ogre))
    assert "bursts the iron bands" in out and not s.character.find_item("iron bands")


def test_an_animated_shield_frees_your_hands():
    s, d = wearing("animated shield")
    ch = s.character
    ch.add_item("greatsword")
    actions.equip(s, "animated shield")
    assert ch.shield and ch.shield_in_hand
    use(s, d, "animated shield")
    assert not ch.shield_in_hand
    actions.equip(s, "greatsword")
    assert ch.weapon == "greatsword" and ch.shield


def test_dust_of_dryness_parches_a_water_elemental_a_pinch_at_a_time():
    s, d = hero("fighter", 5, *START)
    ch = s.character
    ch.add_item("dust of dryness")
    el, = fight(s, d, {"kind": "water elemental"})
    el.range = "close"
    d.rng.faces[:] = [1, 1, *[6] * 10]  # (5 pinches; it fails its save; 60 necrotic)
    out = use(s, d, f"dust of dryness at {el.name}")
    assert "DC 13" in out and "60" in out and "4 pinches left" in out
    assert el.hp == max(0, el.hp_max - 60)


def test_dust_of_dryness_harms_only_water_elementals_and_dries_up_water():
    s, d = hero("fighter", 5, *START)
    ch = s.character
    ch.add_item("dust of dryness")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    assert "isn't one" in use(s, d, f"dust of dryness at {gob.name}")
    s.encounter = None
    ch.choices["pinches: dust of dryness"] = 1
    out = use(s, d, "dust of dryness")
    assert "pellet" in out and "last pinch" in out and not ch.find_item("dust of dryness")

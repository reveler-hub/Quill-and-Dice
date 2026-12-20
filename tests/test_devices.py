"""Magic items that cast spells (SRD 5.2.1): wands, staffs, rods, rings and wondrous items, their charges and
how those come back."""

from quill import actions, commands, gm_tools
from quill.character import Character
from quill.data import equipment as E
from quill.data import items as I
from tests.test_items import hero
from tests.test_spells import caster, fight
from tests.test_tactics import texts


def attuned(s, *names):
    for n in names:
        s.character.add_item(n)
        if I.ITEMS[I.find(n)[0]].get("attune"):
            s.character.attuned.append(n)


def test_a_wand_of_fireballs_spends_charges_not_slots_and_more_for_a_stronger_one():
    s, d = caster("wizard", 5, *([20] * 5 + [10] * 80))
    ch = s.character
    attuned(s, "wand of fireballs")
    fight(s, d, {"kind": "goblin warrior", "count": 2, "range": "far"})
    slots = list(ch.slots_used)
    out = texts(commands.handle(s, d, "/cast fireball from wand of fireballs level 5").events)
    assert "with your wand of fireballs (3 charges, 4 left)" in out and "DC 15" in out
    assert "10d6" in out and ch.slots_used == slots and ch.charges_left("wand of fireballs") == 4
    out = texts(commands.handle(s, d, "/use wand of fireballs level 6").events)
    assert "1 to 3 charges" in out and ch.charges_left("wand of fireballs") == 4


def test_a_hero_who_doesnt_know_the_spell_casts_it_from_the_item():
    s, d = hero("fighter", 1, *([20] * 5 + [4] * 40))
    attuned(s, "wand of magic missiles")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    out = texts(commands.handle(s, d, f"/cast magic missile at {gob.name}").events)
    assert "with your wand of magic missiles (1 charge, 6 left)" in out


def test_attuning_comes_first_and_only_the_right_class_may():
    s, d = hero("fighter", 1)
    s.character.add_item("wand of web")
    assert "only works once you're attuned" in texts(commands.handle(s, d, "/cast web from wand of web").events)
    s.character.add_item("staff of fire")
    out = texts(commands.handle(s, d, "/attune staff of fire").events)
    assert "Only a druid, sorcerer, warlock or wizard can attune" in out


def test_the_last_charge_may_destroy_a_wand_and_a_long_rest_brings_charges_back():
    s, d = hero("fighter", 1, *([20] * 7 + [1] + [4] * 30))
    ch = s.character
    attuned(s, "wand of magic missiles")
    ch.charges["wand of magic missiles"] = 1
    gob, = fight(s, d, {"kind": "goblin warrior"})
    out = texts(commands.handle(s, d, f"/use wand of magic missiles at {gob.name}").events)
    assert "Last charge: 1d20 [1]" in out and "is destroyed" in out and not ch.find_item("wand of magic missiles")
    assert "wand of magic missiles" not in ch.charges
    s, d = hero("fighter", 1, 3)
    ch = s.character
    attuned(s, "wand of web")
    ch.charges["wand of web"] = 2
    out = texts(actions.long_rest(s, d))
    assert "your wand of web has 6/7 charges" in out and ch.charges_left("wand of web") == 6  # (1d6+1: 3+1)


def test_once_a_day_spells_and_items_used_up():
    s, d = hero("fighter", 1, *([10] * 20))
    ch = s.character
    attuned(s, "helm of telepathy", "ring of three wishes")
    assert "(once a day)" in texts(commands.handle(s, d, "/cast detect thoughts from helm of telepathy").events)
    out = texts(commands.handle(s, d, "/cast detect thoughts from helm of telepathy").events)
    assert "today already" in out
    actions.long_rest(s, d)
    assert ch.charges_left("helm of telepathy", "detect thoughts") == 1
    ch.charges["ring of three wishes"] = 1
    out = texts(commands.handle(s, d, "/use ring of three wishes").events)
    assert "last charge: its magic is gone" in out and not ch.find_item("ring of three wishes")


def test_a_wind_fan_may_tear_when_used_again_before_dawn():
    s, d = hero("fighter", 1, *([20] * 5 + [10] * 10 + [15] + [10] * 10))
    s.character.add_item("wind fan")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    commands.handle(s, d, f"/use wind fan at {gob.name}")
    s.encounter.action_used = False
    out = texts(commands.handle(s, d, f"/use wind fan at {gob.name}").events)
    assert "tears on 20 or less" in out and "rips into useless tatters" in out and not s.character.find_item("wind fan")


def test_staffs_and_wands_that_help_your_own_magic():
    s, d = caster("druid", 5)
    ch = s.character
    attack = sum(v for _, v in ch.spell_attack_parts())
    attuned(s, "staff of the woodlands")
    assert E.weapon("staff of the woodlands")["magic"] == 2 and E.kind_of("staff of the woodlands") == "weapon"
    assert sum(v for _, v in ch.spell_attack_parts()) == attack + 2
    s, d = caster("wizard", 5, 2)
    gm_tools.dispatch(s, d, "change_inventory", {"item": "wand of the war mage"})
    assert s.character.find_item("wand of the war mage (+2)")  # (+1 or +2 at level 5: a 2 on the d2)
    s.character.attuned.append("wand of the war mage (+2)")
    assert ("Wand of the War Mage", 2) in s.character.spell_attack_parts()
    s, d = caster("wizard", 11)
    attuned(s, "staff of frost")
    assert "cold" in s.character.resist


def test_a_rod_of_alertness_gives_advantage_on_perception():
    s, d = hero("fighter", 1, 5, 15)
    attuned(s, "rod of alertness")
    events, _ok = actions.ability_check(s, d, "perception", 10)
    assert "advantage" in texts(events).lower()


def test_the_gm_casts_with_an_item_and_sees_its_charges():
    s, d = caster("wizard", 5, *([20] * 5 + [10] * 60))
    attuned(s, "wand of lightning bolts")
    assert "wand of lightning bolts (attuned, 7/7 charges)" in s.summary_for_gm()
    fight(s, d, {"kind": "goblin warrior"})
    _r, events = gm_tools.dispatch(s, d, "player_cast", {"spell": "lightning bolt", "item": "wand of lightning bolts",
                                                          "targets": ["goblin warrior"]})
    assert "with your wand of lightning bolts (1 charge, 6 left)" in texts(events)
    assert "6/7 charges" in s.summary_for_gm()


def test_an_amulet_of_the_planes_can_misfire():
    s, d = hero("fighter", 1, 2)
    attuned(s, "amulet of the planes")
    out = texts(commands.handle(s, d, "/use amulet of the planes").events)
    assert "magic slips" in out


def test_hand_edited_charges_are_checked():
    s, _d = hero("fighter", 1)
    attuned(s, "wand of web")
    data = s.character.to_dict()
    data["charges"] = {"wand of web": 99, "wand of web: web": 5, "wand of fireballs": 3, "x": True}
    ch = Character.from_dict(data)
    assert ch.charges == {"wand of web": 7, "wand of web: web": 1}

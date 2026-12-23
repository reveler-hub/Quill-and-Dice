"""Magic potions and oils (SRD 5.2.1): what each does when drunk or rubbed on, and how long it lasts."""

from quill import actions, commands, gm_tools
from quill.character import Character
from quill.data import equipment as E
from quill.data import items as I
from quill.state import GameState
from tests.test_items import hero
from tests.test_spells import fight
from tests.test_tactics import texts


def drink(s, d, name):
    s.character.add_item(name)
    return texts(commands.handle(s, d, f"/use {name}").events)


def test_potions_are_found_described_and_have_a_rarity():
    assert I.find_potion("potion of hill giant strength") == ("potion of giant strength", "hill")
    assert I.find_potion("Potion of Resistance (fire)") == ("potion of resistance", "fire")
    assert I.find_potion("potion of healing") is None and I.find("potion of speed") is None
    assert I.rarity("potion of storm giant strength") == "legendary" and I.rarity("potion of speed") == "very rare"
    assert I.rarity("potion of superior healing") == "rare"
    assert E.kind_of("oil of sharpness") == "consumable"
    assert E.describe("potion of giant strength (fire)").startswith("Drink it and your Strength is 25")


def test_a_potion_of_speed_hastes_you_for_the_fight_as_a_bonus_action():
    s, d = hero("fighter", 1, *([20] * 5 + [10] * 30))
    fight(s, d, {"kind": "goblin warrior"})
    ch, enc = s.character, s.encounter
    assert enc.is_player_turn
    ac = ch.ac
    out = drink(s, d, "potion of speed")
    assert "bonus action" in out and enc.bonus_used and not ch.find_item("potion of speed")
    assert ch.ac == ac + 2 and enc.haste_action and "haste" in ch.potions
    assert "Your Potion of Speed wears off" not in texts(actions.expire_spells(s))  # (no clock in a fight)
    s.encounter = None
    s.advance(1)
    assert "Your Potion of Speed wears off" in texts(actions.expire_spells(s)) and ch.ac == ac
    assert not any("lethargy" in c for c in ch.conditions) and "incapacitated" not in ch.conditions


def test_giant_strength_sets_your_strength_for_an_hour_unless_its_higher():
    s, d = hero("fighter", 1)
    ch = s.character
    drink(s, d, "potion of giant strength (fire)")
    assert ch.score("STR") == 25 and "Strength 25" in s.summary_for_gm()
    s.advance(60)
    actions.expire_spells(s)
    assert ch.score("STR") == ch.abilities["STR"]
    ch.abilities["STR"] = 22
    assert "Nothing happens" in drink(s, d, "potion of hill giant strength") and not ch.potions


def test_the_gm_rolls_a_potions_kind_from_those_rare_enough_for_the_hero():
    s, d = hero("fighter", 1)  # (at level 1 only a hill giant's is common enough)
    gm_tools.dispatch(s, d, "change_inventory", {"item": "potion of giant strength"})
    assert s.character.find_item("potion of giant strength (hill)")
    s, d = hero("fighter", 1)
    _r, events = gm_tools.dispatch(s, d, "change_inventory", {"item": "potion of speed"})
    assert "too rare" in texts(events)


def test_a_potion_of_invisibility_ends_when_you_attack():
    s, d = hero("fighter", 1, *([20] * 5 + [10] * 40))
    gob, = fight(s, d, {"kind": "goblin warrior"})
    ch, enc = s.character, s.encounter
    assert enc.is_player_turn
    drink(s, d, "potion of invisibility")
    assert "invisible" in ch.conditions and "invisibility" in ch.potions
    out = texts(commands.handle(s, d, f"/attack {gob.name}").events)
    assert "Potion of Invisibility ends" in out and "invisible" not in ch.conditions and not ch.potions


def test_growth_and_diminution_change_your_size():
    s, d = hero("fighter", 1, *([3] * 10))
    ch = s.character
    out = drink(s, d, "potion of diminution")
    assert ch.size == "small" and "for 3 hours" in out and ch.potions["reduce"] == s.clock + 180
    events, _ok = actions.saving_throw(s, d, "STR", 10)
    assert "disadvantage" in texts(events).lower()
    s.advance(180)
    actions.expire_spells(s)
    drink(s, d, "potion of growth")
    assert ch.size == "large"
    events, _ok = actions.saving_throw(s, d, "STR", 10)
    assert "advantage" in texts(events).lower()


def test_heroism_gives_temp_hp_and_bless():
    s, d = hero("fighter", 1, 10, 2)
    ch = s.character
    drink(s, d, "potion of heroism")
    assert ch.temp_hp == 10 and "bless" in ch.potions
    events, _ok = actions.saving_throw(s, d, "WIS", 30)
    assert "1d4" in texts(events)
    from quill import potions
    ch.temp_hp = 6  # (some used up)
    ch.potions["bless"] = 0
    out = texts(potions.expire_potions(s))
    assert ch.temp_hp == 0 and "wears off" in out


def test_invulnerability_halves_all_damage_and_resistance_one_kind():
    s, d = hero("fighter", 1)
    ch = s.character
    drink(s, d, "potion of invulnerability")
    hp = ch.hp
    actions.damage_player(s, d, 10, "psychic")
    assert ch.hp == hp - 5
    drink(s, d, "potion of resistance (cold)")
    assert "cold" in ch.resist


def test_a_potion_of_poison_hurts_and_may_poison_you():
    s, d = hero("fighter", 1, 6, 6, 6, 6, 1)
    ch = s.character
    ch.hp = ch.hp_max = 50
    out = drink(s, d, "potion of poison")
    assert "It's poison" in out and ch.hp == 26 and "poisoned" in ch.conditions
    assert ch.condition_timers["poisoned"]["until"] == s.clock + 60
    drink(s, d, "elixir of health")
    assert "poisoned" not in ch.conditions


def test_vitality_ends_exhaustion_and_hit_dice_heal_their_most():
    s, d = hero("fighter", 1, 1)
    ch = s.character
    ch.exhaustion = 3
    drink(s, d, "potion of vitality")
    assert ch.exhaustion == 0 and "vitality" in ch.potions
    ch.hp = 1
    actions.short_rest(s, d, 1)
    assert ch.hp == 1 + ch.hit_die + ch.mod("CON")


def test_oils_take_minutes_so_not_in_a_fight():
    s, d = hero("fighter", 1)
    ch = s.character
    clock = s.clock
    out = drink(s, d, "oil of sharpness")
    assert ch.weapon == "greatsword +3" and ch.find_item("greatsword +3") and s.clock == clock + 1, out
    assert "Oil Of Sharpness" not in out and "Oil of Sharpness" in out
    drink(s, d, "oil of slipperiness")
    assert "freedom of movement" in ch.potions and s.clock == clock + 11
    actions.set_condition(s, "restrained", True)
    assert "restrained" not in ch.conditions
    fight(s, d, {"kind": "goblin warrior"})
    ch.add_item("oil of slipperiness")
    assert "pour it out" in texts(commands.handle(s, d, "/use oil of slipperiness").events)
    assert ch.find_item("oil of slipperiness")


def test_potion_effects_are_saved_and_a_hand_edited_one_is_checked():
    s, d = hero("fighter", 1)
    drink(s, d, "potion of flying")
    data = s.character.to_dict()
    data["potions"].update({"wings": 9999, "resistance (gold)": 5, "resistance (fire)": 10 ** 9, "fly": True})
    ch = Character.from_dict(data)
    assert set(ch.potions) == {"resistance (fire)"}  # ("fly": True isn't a time)
    s2 = GameState(ch, location="Test")
    s2._sanitize()
    assert ch.potions["resistance (fire)"] == s2.clock + 60


def test_oil_of_sharpness_can_coat_twenty_arrows(monkeypatch):
    s, d = hero("ranger", 1)
    ch = s.character
    for it in list(ch.inventory):
        if E.weapon(it.name) and it.name not in I.AMMO:
            ch.inventory.remove(it)
    ch.weapon = None
    had = ch.add_item("arrows", 30).qty
    out = drink(s, d, "oil of sharpness")
    assert ch.find_item("arrows +3").qty == 20 and ch.find_item("arrows").qty == had - 20, out
    assert "20 of your arrows are [b]arrows +3[/b] now" in out


def test_a_potion_of_gaseous_form_can_end_early():
    s, d = hero("fighter", 1)
    drink(s, d, "potion of gaseous form")
    assert "gaseous form" in s.character.potions
    out = texts(commands.handle(s, d, "/cast gaseous form end").events)
    assert "solid again" in out and "gaseous form" not in s.character.potions


def test_saying_what_oil_of_sharpness_coats():
    s, d = hero("ranger", 1)
    ch = s.character
    ch.add_item("oil of sharpness", 2)
    ch.add_item("arrows", 20)
    out = texts(commands.handle(s, d, "/use oil of sharpness arrows").events)
    assert ch.find_item("arrows +3").qty == 20, out
    out = texts(commands.handle(s, d, "/use oil of sharpness teapot").events)
    assert "can't coat 'teapot'" in out and ch.find_item("oil of sharpness")


def test_the_deck_of_many_things_is_the_mysterious_deck():
    assert I.find("deck of many things") == ("mysterious deck", None)

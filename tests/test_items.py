"""Magic items: attunement, and the ones that simply work while you have them (SRD 5.2.1)."""

from quill import actions, combat, commands, gm_tools
from quill.character import premade
from quill.data import equipment as E
from quill.data import items as I
from quill.dice import Dice
from quill.state import GameState
from tests.test_engine import Scripted
from tests.test_tactics import texts


def hero(cls="fighter", level=1, *faces):
    s = GameState(premade(cls), location="Test")
    while s.character.level < level:
        actions.level_up(s)
    return s, Dice(Scripted(list(faces)))


def test_names_and_kinds_are_found():
    assert I.find("Luckstone") == ("stone of good luck", None)
    assert I.find("belt of storm giant strength") == ("belt of giant strength", "storm")
    assert I.find("ring of resistance (fire)") == ("ring of resistance", "fire")
    assert I.find("chain mail of resistance (cold)") == ("armor of resistance", "cold")
    assert I.find("mithral half plate") == ("mithral armor", None) and I.find("mithral hide") is None
    assert I.find("longsword") is None and I.find("potion of healing") is None
    assert E.split_magic("elven chain") == ("chain shirt", 1) and E.split_magic("dwarven plate") == ("plate", 2)
    assert I.rarity("belt of cloud giant strength") == "legendary"


def test_a_cloak_of_protection_works_only_once_attuned():
    s, d = hero()
    ch = s.character
    ac, save = ch.ac, ch.save_bonus("WIS")
    ch.add_item("cloak of protection")
    assert ch.ac == ac
    clock = s.clock
    events = commands.handle(s, d, "/attune cloak").events
    assert "attune to it (1/3)" in texts(events) and s.clock == clock + 60
    assert ch.ac == ac + 1 and ch.save_bonus("WIS") == save + 1
    commands.handle(s, d, "/unattune cloak")
    assert ch.ac == ac and not ch.attuned


def test_attunement_has_three_places_and_not_in_a_fight():
    s, d = hero()
    ch = s.character
    for n in ("cloak of protection", "ring of protection", "luckstone", "amulet of health"):
        ch.add_item(n)
    for n in ("cloak", "ring of protection", "luckstone"):
        commands.handle(s, d, f"/attune {n}")
    events = commands.handle(s, d, "/attune amulet").events
    assert "at most 3" in texts(events) and len(ch.attuned) == 3
    ch.add_item("ring of resistance (fire)")
    events = commands.handle(s, d, "/attune ring of resistance").events
    assert "needs no attuning" in texts(events)
    ch.attuned.clear()
    combat.start_combat(s, Dice(Scripted([20, 1])), [{"kind": "goblin warrior"}])
    events = commands.handle(s, d, "/attune amulet").events
    assert "not in the middle of a fight" in texts(events) and not ch.attuned


def test_losing_an_item_ends_its_attunement():
    s, d = hero()
    ch = s.character
    ch.add_item("cloak of protection")
    commands.handle(s, d, "/attune cloak")
    ch.remove_item("cloak of protection")
    assert not ch.attuned


def test_bracers_of_defense_need_no_armor_and_no_shield():
    s, d = hero("monk")
    ch = s.character
    ac = ch.ac
    ch.add_item("bracers of defense")
    commands.handle(s, d, "/attune bracers")
    assert ch.ac == ac + 2
    ch.add_item("shield")
    ch.shield = True
    assert "Bracers Of Defense" not in [n for n, _ in ch.item_parts("ac")] and ch.item_parts("ac") == []


def test_an_amulet_of_health_raises_constitution_and_max_hp_and_takes_it_back():
    s, d = hero("wizard", 4)
    ch = s.character
    ch.abilities["CON"] = 12
    hp = ch.hp_max
    ch.add_item("amulet of health")
    commands.handle(s, d, "/attune amulet")
    assert ch.score("CON") == 19 and ch.hp_max == hp + 4 * 3  # +3 to the modifier, at level 4
    actions.level_up(s)
    commands.handle(s, d, "/unattune amulet")
    assert ch.score("CON") == 12 and ch.item_hp == 0
    gained = ch.hp_max - hp  # (the level-up's own HP, with CON 12, and nothing left over from the amulet)
    s2, _ = hero("wizard", 4)
    s2.character.abilities["CON"] = 12
    hp2 = s2.character.hp_max
    actions.level_up(s2)
    assert s2.character.hp_max - hp2 == gained


def test_a_giant_belt_sets_strength_unless_yours_is_higher():
    s, d = hero("fighter")
    ch = s.character
    ch.add_item("belt of hill giant strength")
    commands.handle(s, d, "/attune belt")
    assert ch.score("STR") == 21
    ch.abilities["STR"] = 22
    assert ch.score("STR") == 22


def test_a_luckstone_helps_checks_saves_and_initiative():
    s, d = hero()
    ch = s.character
    before = (ch.skill_bonus("athletics"), ch.save_bonus("DEX"), ch.initiative)
    ch.add_item("stone of good luck")
    commands.handle(s, d, "/attune stone")
    assert (ch.skill_bonus("athletics"), ch.save_bonus("DEX"), ch.initiative) == tuple(b + 1 for b in before)


def test_a_ring_of_resistance_halves_its_damage_and_a_periapt_stops_poison():
    s, d = hero()
    ch = s.character
    ch.add_item("ring of resistance (fire)")
    hp = ch.hp
    actions.damage_player(s, d, 10, "fire")
    assert ch.hp == hp - 5
    ch.add_item("periapt of proof against poison")
    commands.handle(s, d, "/attune periapt")
    actions.damage_player(s, d, 10, "poison")
    assert ch.hp == hp - 5
    events = actions.set_condition(s, "poisoned", True)
    assert "poisoned" not in ch.conditions and "Periapt" in texts(events)


def test_magic_armor_mithral_elven_chain_and_resistance():
    s, d = hero("wizard")
    ch = s.character
    ch.add_item("elven chain")
    actions.equip(s, "elven chain")
    assert ch.trained_for("elven chain") and ch.ac == 13 + 1 + min(2, ch.mod("DEX"))
    s, d = hero("fighter")
    ch = s.character
    ch.abilities["STR"] = 10
    ch.add_item("mithral plate")
    actions.equip(s, "mithral plate")
    assert not E.stealth_disadvantage(ch.armor) and ch.armor_warning() is None and ch.ac >= 18
    ch.add_item("chain mail of resistance (cold)")
    commands.handle(s, d, "/attune chain mail of resistance")
    assert "cold" not in ch.resist  # (not worn yet)
    actions.equip(s, "chain mail of resistance (cold)")
    assert "cold" in ch.resist


def test_adamantine_armor_turns_a_critical_hit_into_a_normal_one():
    s, d = hero("fighter", 1, 20, 1)
    ch = s.character
    ch.add_item("adamantine chain mail")
    actions.equip(s, "adamantine chain mail")
    combat.start_combat(s, d, [{"kind": "ogre"}])
    ogre, = s.encounter.enemies()
    ch.hp = ch.hp_max = 200
    d.rng.faces[:] = [20, 4, 4]
    events = combat._monster_attack(s, d, ogre, ogre.attacks[0])
    assert "adamantine" in texts(events) and "CRITICAL" not in texts(events) and "2d8 [4, 4] +4 = 12" in texts(events)


def test_the_gm_gives_magic_items_by_rarity_and_rolls_their_kind():
    s, d = hero("fighter", 1, 3)
    _result, events = gm_tools.dispatch(s, d, "change_inventory", {"item": "ring of protection"})
    assert "too rare" in texts(events) and not s.character.find_item("ring of protection")
    s, d = hero("fighter", 5, 3)
    gm_tools.dispatch(s, d, "change_inventory", {"item": "ring of resistance"})
    assert s.character.find_item("ring of resistance (fire)")  # (rolled a 3 on the d10: fire)
    gm_tools.dispatch(s, d, "attune_item", {"item": "cloak of protection"})
    gm_tools.dispatch(s, d, "change_inventory", {"item": "cloak of protection"})
    gm_tools.dispatch(s, d, "attune_item", {"item": "cloak of protection"})
    assert s.character.attuned == ["cloak of protection"]
    assert "cloak of protection (attuned)" in s.summary_for_gm()

"""Magic items that work while you wear or carry them, batch 2 (SRD 5.2.1): cloaks, boots, rings, shields,
Ioun Stones and the books that raise an ability for good."""

from quill import actions, combat, commands, gm_tools
from quill.character import Character
from quill.data import items as I
from tests.test_items import hero
from tests.test_spells import caster, fight
from tests.test_tactics import texts


def wear(s, *names):
    for n in names:
        s.character.add_item(n)
        if I.ITEMS[I.find(n)[0]].get("attune"):
            s.character.attuned.append(n)


def test_a_mantle_of_spell_resistance_helps_against_a_monsters_spell_only():
    s, d = hero("fighter", 1, *([20] * 5 + [15] * 20))
    wear(s, "mantle of spell resistance")
    naga, = fight(s, d, {"kind": "spirit naga"})
    hold = next(sp for sp in naga.specials if sp["name"] == "Hold Person")
    events = combat._use_swap(s, d, naga, hold)
    assert "advantage" in texts(events).lower() and not actions.AGAINST_SPELL[0]
    events, _ok = actions.saving_throw(s, d, "WIS", 10)
    assert "advantage" not in texts(events).lower()


def test_a_necklace_of_adaptation_helps_against_poison():
    s, d = hero("fighter", 1, 5, 15)
    wear(s, "necklace of adaptation")
    events, ok = actions.saving_throw(s, d, "CON", 12, vs_condition="poisoned")
    assert ok and "advantage" in texts(events).lower()


def test_a_cloak_of_displacement_works_until_you_are_hurt():
    s, d = hero("fighter", 1, *([20] * 5 + [15] * 40))
    wear(s, "cloak of displacement")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    s.character.hp = s.character.hp_max = 200
    out = texts(combat._monster_attack(s, d, gob, gob.attacks[0]))
    assert "cloak of displacement" in out and s.encounter.hurt_since_turn
    out = texts(combat._monster_attack(s, d, gob, gob.attacks[0]))
    assert "cloak of displacement" not in out


def test_a_cloak_of_displacement_stops_only_while_your_speed_is_0():
    for cond, works in (("stunned", True), ("incapacitated", True), ("restrained", False), ("paralyzed", False)):
        s, d = hero("fighter", 1, *([20] * 5 + [1] * 40))  # (a 1 misses: no damage, so only the speed matters)
        wear(s, "cloak of displacement")
        gob, = fight(s, d, {"kind": "goblin warrior"})
        s.character.conditions.append(cond)
        out = texts(combat._monster_attack(s, d, gob, gob.attacks[0]))
        assert ("cloak of displacement" in out) == works, cond


def test_shields_that_work_while_held():
    s, d = hero("fighter", 1, *([20] * 5 + [10] * 20))
    ch = s.character
    wear(s, "sentinel shield")
    assert not ch.item_adv("initiative")
    actions.equip(s, "sentinel shield")
    assert ch.shield and ch.item_adv("initiative") == "Sentinel Shield"
    ac = ch.ac
    wear(s, "shield of the cavalier")
    assert ch.ac == ac + 2
    wear(s, "arrow-catching shield")
    gob, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    bow = next(a for a in gob.attacks if a.get("ranged"))
    assert "arrow-catching shield: +2 AC" in texts(combat._monster_attack(s, d, gob, bow))


def test_bracers_of_archery_train_you_with_bows_and_add_damage():
    s, d = caster("wizard", 1, *([20] * 5 + [15, 4] + [10] * 20))
    ch = s.character
    ch.add_item("longbow")
    ch.add_item("arrows", 20)
    assert not ch.proficient_with("longbow")
    wear(s, "bracers of archery")
    assert ch.proficient_with("longbow")
    actions.equip(s, "longbow")
    gob, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    out = texts(commands.handle(s, d, f"/attack {gob.name}").events)
    assert f"1d8 [4] {'+' if ch.mod('DEX') + 2 >= 0 else '-'}{abs(ch.mod('DEX') + 2)}" in out


def test_a_periapt_of_wound_closure_saves_you_and_doubles_hit_dice():
    s, d = hero("fighter", 1, 5, 3)
    ch = s.character
    wear(s, "periapt of wound closure")
    ch.hp = 0
    out = texts(actions.death_save(s, d))
    assert "makes it a 10" in out and ch.death.successes == 1
    ch.hp = 1
    actions.short_rest(s, d, 1)
    assert ch.hp == 1 + 2 * (3 + ch.mod("CON"))


def test_a_ring_of_warmth_and_a_ring_of_regeneration():
    s, d = hero("fighter", 1, 4, 4, 3, 3)
    ch = s.character
    wear(s, "ring of warmth")
    hp = ch.hp
    actions.damage_player(s, d, 10, "cold")
    assert ch.hp == hp - 2
    wear(s, "ring of regeneration")
    actions.expire_spells(s)
    ch.hp = 5
    s.advance(25)
    out = texts(actions.expire_spells(s))
    assert "mends you" in out and ch.hp > 5 and ch.regen_at == s.clock - 5


def test_a_robe_of_the_archmagi():
    s, d = caster("wizard", 5)
    ch = s.character
    ac, dc = ch.ac, ch.spell_dc
    wear(s, "robe of the archmagi")
    assert ch.ac == max(ac, 15 + ch.mod("DEX")) and ch.spell_dc == dc + 2
    s, d = hero("fighter", 1)
    s.character.add_item("robe of the archmagi")
    assert "Only a sorcerer, warlock or wizard" in texts(commands.handle(s, d, "/attune robe of the archmagi").events)


def test_ioun_stones_and_belts_raise_a_score_up_to_20():
    s, d = hero("fighter", 1)
    ch = s.character
    dex = ch.abilities["DEX"]
    wear(s, "ioun stone (agility)")
    assert ch.score("DEX") == min(20, dex + 2) and I.rarity("ioun stone (mastery)") == "legendary"
    ch.abilities["DEX"] = 19
    assert ch.score("DEX") == 20
    wear(s, "ioun stone (mastery)")
    assert ch.prof == 3
    s, d = hero("fighter", 5, 1)
    gm_tools.dispatch(s, d, "change_inventory", {"item": "ioun stone"})
    assert s.character.find_item("ioun stone (awareness)")  # (rare kinds only at level 5: a 1 is the first)


def test_a_manual_raises_an_ability_for_good_past_20():
    s, d = hero("fighter", 1)
    ch = s.character
    clock = s.clock
    ch.add_item("manual of gainful exercise", 2)
    out = texts(commands.handle(s, d, "/use manual of gainful exercise").events)
    assert "from 17 to [b]19[/b]" in out and s.clock == clock + 48 * 60
    assert ch.find_item("manual of gainful exercise (spent)") and not I.find("manual of gainful exercise (spent)")
    commands.handle(s, d, "/use manual of gainful exercise")
    assert ch.score("STR") == 21 and ch.abilities["STR"] == 17
    assert Character.from_dict(ch.to_dict()).score("STR") == 21


def test_other_everyday_items():
    s, _d = hero("fighter", 1)
    ch = s.character
    wear(s, "ring of free action")
    actions.AGAINST_SPELL[0] = True  # (magic can't paralyze them)
    try:
        actions.set_condition(s, "paralyzed", True)
    finally:
        actions.AGAINST_SPELL[0] = False
    assert "paralyzed" not in ch.conditions
    wear(s, "goggles of night", "boots of the winterlands", "gloves of thievery")
    assert ch.darkvision == 60 and "cold" in ch.resist
    assert ("Gloves of Thievery", 5) in ch.skill_parts("sleight of hand")
    wear(s, "belt of dwarvenkind")
    assert "poison" in ch.resist and ch.item_adv("poison saves")


def test_truesight_takes_away_an_invisible_foes_edge_both_ways():
    for sight in (None, "robe of eyes", "gem", "see invisibility"):
        s, d = hero("fighter", 5, *([20] * 5 + [10] * 40))
        ch = s.character
        if sight == "robe of eyes":
            wear(s, "robe of eyes")
        elif sight == "gem":
            ch.potions["truesight"] = s.clock + 10  # (looking through a Gem of Seeing)
        elif sight:
            ch.effects.append(sight)
        imp, = fight(s, d, {"kind": "goblin warrior"})
        imp.hp = imp.hp_max = 200
        imp.conditions.append("invisible")
        mine = texts(combat.player_attack(s, d, imp.name)).lower()
        if "invisible" not in imp.conditions:
            imp.conditions.append("invisible")
        theirs = texts(combat._monster_attack(s, d, imp, imp.attacks[0])).lower()  # (attacking, it shows itself)
        assert ("advantage" in theirs) == (sight is None), sight
        assert ("disadvantage" in mine) == (sight is None), sight

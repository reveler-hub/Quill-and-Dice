"""Magic items that call creatures (SRD 5.2.1): elemental vessels and gems, figurines, the Horn of Valhalla, the
Efreeti Bottle, the Ring of Djinni Summoning, the Bag of Tricks and the Iron Flask."""

from quill import actions, commands
from tests.test_items import hero
from tests.test_spells import fight
from tests.test_tactics import texts

START = [20]


def has(name, *faces, cls="fighter", level=17):
    s, d = hero(cls, level, *faces)
    s.character.add_item(name)
    s.character.attuned.append(name)
    return s, d


def use(s, d, what):
    return texts(commands.handle(s, d, f"/use {what}").events)


def test_a_brazier_calls_a_fire_elemental_once_a_day_for_an_hour():
    s, d = has("brazier of commanding fire elementals", *START, *[10] * 20)
    ch = s.character
    fight(s, d, {"kind": "goblin warrior"})
    assert "Fire Elemental" in use(s, d, "brazier of commanding fire elementals")
    ally = next(a for a in s.encounter.allies() if a.name == "Fire Elemental")
    assert ally.ally and "summoned" in ally.flags
    order = [c.id for c in s.encounter.combatants]
    assert order.index(ally.id) == order.index("player") + 1
    assert "used today" in use(s, d, "brazier of commanding fire elementals")
    s.encounter = None
    s.advance(61)
    events = texts(actions.expire_spells(s))
    assert not ch.summons and "gone" in events


def test_an_elemental_gem_breaks_into_its_elemental():
    s, d = has("elemental gem (emerald)")
    use(s, d, "elemental gem")
    assert s.character.summons[0]["kind"] == "water elemental"
    assert not s.character.find_item("elemental gem (emerald)") and s.character.find_item("emerald (gem)")


def test_figurines_become_creatures_then_rest():
    s, d = has("figurine of wondrous power (golden lions)", 5)
    out = use(s, d, "figurine of wondrous power")
    assert "Lion, Lion 2" in out and len(s.character.summons) == 2
    s.advance(60)
    actions.expire_spells(s)
    assert "need to rest" in use(s, d, "figurine of wondrous power")
    s.advance(7 * 24 * 60)
    assert "Lion" in use(s, d, "figurine of wondrous power")
    s, d = has("figurine of wondrous power (ebony fly)", 5)
    use(s, d, "figurine of wondrous power")
    assert s.character.summons[0]["name"] == "Giant Fly" and s.character.summons[0]["hp"] == 19


def test_a_horn_of_valhalla_calls_warriors_for_those_who_meet_its_need():
    s, d = has("horn of valhalla (iron)")
    assert "Berserker 5" in use(s, d, "horn of valhalla")
    assert len(s.character.summons) == 5
    assert "rest" in use(s, d, "horn of valhalla")
    s, d = has("horn of valhalla (iron)", *[10] * 30, cls="wizard")
    out = use(s, d, "horn of valhalla")
    assert "turn on you" in out and len(s.encounter.active_enemies()) == 5 and not s.character.summons


def test_an_efreeti_bottle_keeps_to_its_first_mood():
    s, d = has("efreeti bottle", 5)
    use(s, d, "efreeti bottle")
    ch = s.character
    assert ch.summons[0]["kind"] == "efreeti" and ch.choices["efreeti: efreeti bottle"] == "serves 1"
    s, d = has("efreeti bottle", 10)
    assert "wish" in use(s, d, "efreeti bottle").lower() and not s.character.find_item("efreeti bottle")
    s, d = has("efreeti bottle", 1, *[10] * 30)
    assert "attacks you" in use(s, d, "efreeti bottle") and s.encounter.active_enemies()


def test_a_bag_of_tricks_gives_three_beasts_a_day():
    s, d = has("bag of tricks (gray)", 8, 1, 5)
    ch = s.character
    use(s, d, "bag of tricks")
    use(s, d, "bag of tricks")
    use(s, d, "bag of tricks")
    assert [e["kind"] for e in ch.summons] == ["giant elk", "weasel", "panther"]
    assert "empty" in use(s, d, "bag of tricks")


def test_an_iron_flask_traps_a_planar_creature_and_lets_it_out_to_serve():
    s, d = has("iron flask", *START, 1, *[10] * 20)
    imp, = fight(s, d, {"kind": "imp"})
    use(s, d, f"iron flask at {imp.name}")
    assert imp.status == "banished" and s.character.choices["flask: iron flask"] == "imp"
    s.encounter = None
    use(s, d, "iron flask")
    assert s.character.summons[0]["kind"] == "imp" and "flask: iron flask" not in s.character.choices


def test_summoned_item_creatures_survive_a_save():
    from quill.character import Character
    s, d = has("ring of djinni summoning")
    use(s, d, "ring of djinni summoning")
    ch = Character.from_dict(s.character.to_dict())
    assert ch.summons and ch.summons[0]["kind"] == "djinni"


def test_the_goat_of_traveling_has_24_hours_to_spend():
    s, d = has("figurine of wondrous power (goat of traveling)", 5)
    ch = s.character
    out = use(s, d, "figurine of wondrous power 3")
    assert "3 hours" in out and "21 hours of travel left" in out
    s.advance(3 * 60)
    actions.expire_spells(s)
    assert "20 hours of travel left" in use(s, d, "figurine of wondrous power 1")
    s.advance(60)
    actions.expire_spells(s)
    assert "has 20 hours" in use(s, d, "figurine of wondrous power 21")
    assert "rests for 7 days" in use(s, d, "figurine of wondrous power")
    assert "goat hours: figurine of wondrous power (goat of traveling)" not in ch.choices


def test_a_djinni_stays_only_while_you_concentrate():
    s, d = has("ring of djinni summoning", 5)
    ch = s.character
    ch.concentration = "bless"
    use(s, d, "ring of djinni summoning")
    assert ch.concentration == "ring of djinni summoning" and ch.summons
    actions.drop_concentration(s)
    assert not ch.summons


def test_golden_lions_can_be_used_one_at_a_time():
    s, d = has("figurine of wondrous power (golden lions)", 5)
    assert len(use(s, d, "figurine of wondrous power 1") and s.character.summons) == 1
    s.advance(60)
    actions.expire_spells(s)
    assert "Only one of the lions is ready" in use(s, d, "figurine of wondrous power 2")
    use(s, d, "figurine of wondrous power 1")
    assert len(s.character.summons) == 1
    s.advance(60)
    actions.expire_spells(s)
    assert "need to rest" in use(s, d, "figurine of wondrous power")


def test_a_figurine_rests_from_when_it_reverts_not_from_its_full_time():
    s, d = has("figurine of wondrous power (bronze griffon)", 5)  # (a griffon for 6 hours, then 5 days' rest)
    ch = s.character
    use(s, d, "figurine of wondrous power")
    s.advance(60)
    out = use(s, d, "figurine of wondrous power")  # (used again while it's out: a Magic action turns it back)
    assert "shrinks back into the figurine" in out and "again in 5 days" in out and not ch.summons
    s.advance(5 * 24 * 60 - 1)
    assert "needs to rest" in use(s, d, "figurine of wondrous power")
    s.advance(1)
    assert "Griffon" in use(s, d, "figurine of wondrous power")


def test_a_figurines_creature_at_0_hp_turns_back_and_rests_from_then():
    s, d = has("figurine of wondrous power (onyx dog)", *START, *[10] * 20)
    ch = s.character
    fight(s, d, {"kind": "goblin warrior"})
    use(s, d, "figurine of wondrous power")
    dog = next(a for a in s.encounter.allies() if "summoned" in a.flags)
    from quill import combat
    out = texts(combat.damage_ally(s, d, dog, dog.hp, "slashing"))
    assert "shrinks back into a figurine" in out and "again in 7 days" in out and not ch.summons
    assert ch.choices["rest: figurine of wondrous power (onyx dog)"] == s.clock + 7 * 24 * 60


def test_a_goat_of_traveling_turned_back_early_keeps_its_unused_hours():
    s, d = has("figurine of wondrous power (goat of traveling)", 5)
    ch = s.character
    use(s, d, "figurine of wondrous power 24")
    s.advance(90)  # (1½ hours: 2 charges)
    out = use(s, d, "figurine of wondrous power")
    assert "22 hours of travel left" in out
    assert "rest: figurine of wondrous power (goat of traveling)" not in ch.choices

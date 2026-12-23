"""The last SRD magic items: Talismans, the Dragon Orb, crystal balls, the Cube of Force, the Necklace of Prayer
Beads, the Helm of Brilliance, the Pipes of the Sewers, the Rod of Security, the Manual of Golems, the Bag of Beans,
the Sphere of Annihilation, and the ones the GM plays out."""

from quill import commands
from quill.data import items as I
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


def test_every_srd_item_is_in_the_game():
    for name in ("instant fortress", "folding boat", "apparatus of the crab", "mirror of life trapping",
                 "well of many worlds", "crystal ball of true seeing", "cube of force", "dragon orb"):
        assert I.describe(name) and I.rarity(name)


def test_a_talisman_of_pure_good_casts_a_foe_into_the_fissure():
    s, d = has("talisman of pure good", *START, 1, 1, *[10] * 10)
    zombie, = fight(s, d, {"kind": "zombie"})
    out = use(s, d, f"talisman of pure good at {zombie.name}")
    assert "falls into the fissure" in out and zombie.status == "dead"
    assert s.character.charges_left("talisman of pure good") == 6


def test_a_talismans_last_charge_destroys_it():
    s, d = has("talisman of pure good", *START, 20, *[3] * 10)
    s.character.charges["talisman of pure good"] = 1
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 100
    out = use(s, d, f"talisman of pure good at {gob.name}")
    assert "psychic" in out and gob.hp < 100 and not s.character.find_item("talisman of pure good")


def test_the_talisman_of_ultimate_evil_burns_its_bearer():
    s, d = has("talisman of ultimate evil", *START, *[3] * 30)
    ch = s.character
    fight(s, d, {"kind": "goblin warrior"})
    hp = ch.hp
    out = texts(commands.handle(s, d, "/end").events)
    assert "sears your hand" in out and ch.hp < hp


def test_the_dragon_orb_must_be_mastered(monkeypatch):
    s, d = has("dragon orb", *[20] * 10)
    out = texts(commands.handle(s, d, "/cast detect magic from dragon orb").events)
    assert "won't obey you" in out
    assert "The orb is yours" in use(s, d, "dragon orb")
    assert "orb's call" not in use(s, d, "dragon orb call")
    s, d = has("dragon orb", 1, *[10] * 5)
    use(s, d, "dragon orb")
    assert s.character.choices["orb: dragon orb"] == "charmed"
    assert "won't let you go" in texts(commands.handle(s, d, "/unattune dragon orb").events)


def test_prayer_beads_cast_once_a_day_each():
    s, d = has("necklace of prayer beads", 1, 1, 7, 13, *[10] * 20)
    ch = s.character
    ch.hp = 10
    out = use(s, d, "necklace of prayer beads")
    assert "Bless" in out
    out = use(s, d, "necklace of prayer beads bless")
    assert "Bless" in out and "has been used today" in use(s, d, "necklace of prayer beads bless")


def test_the_helm_of_brilliance_spends_gems_and_resists_fire():
    s, d = has("helm of brilliance", 3, 4, 4, 5, 5, 5, 6, 6, 6, 6, *START, *[10] * 60)
    ch = s.character
    assert "3 diamonds, 8 rubies, 15 fire opals, 24 opals" in use(s, d, "helm of brilliance")
    assert "fire" in ch.resist
    gob, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    gob.hp = gob.hp_max = 300
    out = texts(commands.handle(s, d, f"/cast fireball from helm of brilliance at {gob.name}").events)
    assert "crumbles to dust (14 left)" in out and gob.hp < 300


def test_the_pipes_call_swarms_of_rats():
    s, d = has("pipes of the sewers", 1, 1, *[10] * 10)
    out = use(s, d, "pipes of the sewers 2")
    assert "2 swarms of rats follow" in out and len(s.character.summons) == 2


def test_the_rod_of_security_rests_ten_days():
    s, d = has("rod of security")
    assert "somewhere safe" in use(s, d, "rod of security")
    assert "needs to rest" in use(s, d, "rod of security")


def test_a_manual_of_golems_builds_a_golem():
    s, d = has("manual of golems (flesh)", cls="wizard", level=11)
    ch = s.character
    ch.copper = 60_000 * 100
    assert "60 days" in use(s, d, "manual of golems (flesh)")
    out = use(s, d, "manual of golems (flesh) build")
    assert "Flesh Golem opens its eyes" in out and ch.copper == 10_000 * 100
    assert any(e["kind"] == "flesh golem" for e in ch.summons)


def test_a_manual_of_golems_hurts_who_cant_read_it():
    s, d = has("manual of golems (clay)", *[3] * 6, cls="cleric", level=3)
    hp = s.character.hp
    assert "burn" in use(s, d, "manual of golems (clay)") and s.character.hp < hp


def test_a_bag_of_beans_explodes_or_grows():
    s, d = has("bag of beans", 2, 2, 2, 1, *[2] * 5, 35)
    ch = s.character
    hp = ch.hp
    out = use(s, d, "bag of beans dump 1")
    assert "burst" in out and ch.hp < hp and ch.choices["bag of beans: beans"] == 5
    assert "green flames" in use(s, d, "bag of beans plant")


def test_the_sphere_of_annihilation_wipes_out_a_foe():
    s, d = has("sphere of annihilation", *START, 20, 1, *[10] * 8, cls="wizard")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    out = use(s, d, f"sphere of annihilation at {gob.name}")
    assert "wiped out" in out and gob.status == "dead"


def test_a_failed_grab_at_the_sphere_draws_it_closer():
    s, d = has("sphere of annihilation", *START, 2, *[10] * 8, cls="wizard")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    assert "drifts 10 feet toward you" in use(s, d, f"sphere of annihilation at {gob.name}")


def test_a_helm_of_brilliance_can_burst_in_a_spells_fire():
    from quill import actions
    s, d = has("helm of brilliance", *[1] * 12)
    ch = s.character
    actions.AGAINST_SPELL[0] = True
    try:
        _, ok = actions.saving_throw(s, d, "DEX", 15)
        out = texts(actions.damage_player(s, d, 20, "fire"))
    finally:
        actions.AGAINST_SPELL[0] = actions.FAILED_SPELL[0] = False
    assert ok is False and "beams of light blaze out from its 10 gems" in out
    assert not ch.find_item("helm of brilliance")


def test_the_rats_stay_only_while_you_keep_playing():
    s, d = has("pipes of the sewers", *START, 1, *[10] * 40)
    fight(s, d, {"kind": "goblin warrior"})
    gob = s.encounter.enemies()[0]
    gob.hp = gob.hp_max = 500
    assert "fight for you" in use(s, d, "pipes of the sewers 1")
    rats = s.encounter.allies()[0]
    rats.hp = rats.hp_max = 500
    texts(commands.handle(s, d, "/end").events)
    assert s.character.summons  # (calling them was this turn's playing)
    out = use(s, d, "pipes of the sewers play")
    assert "keep piping" in out and "already playing" in use(s, d, "pipes of the sewers")
    texts(commands.handle(s, d, "/end").events)
    assert s.character.summons
    out = texts(commands.handle(s, d, "/end").events)  # (a turn without playing)
    assert "the rats scatter" in out and not s.character.summons

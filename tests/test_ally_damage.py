"""Allies get caught too: a monster's area blast, Dust of Sneezing and Choking, a Robe of Scintillating Colors."""

from quill import combat, commands
from tests.test_spells import caster, fight
from tests.test_tactics import texts

START = [20, 10]  # (the hero wins initiative)
BREATH = {"name": "Fire Breath", "save": "DEX", "dc": 30, "damage": "6d6", "type": "fire", "half": True,
          "area": "15-foot cone"}


def with_dog(*faces, cls="wizard"):
    s, d = caster(cls, 5, *START, *faces)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    combat.summon_item(s, "robe of useful items", "mastiff", 1, 60)
    dog = next(a for a in s.encounter.allies() if "summoned" in a.flags)
    dog.hp = dog.hp_max = 100
    return s, d, gob, dog


def test_a_monsters_area_blast_catches_allies_too():
    s, d, gob, dog = with_dog(*[3] * 30)
    out = texts(combat._breath(s, d, gob, dict(BREATH)))
    assert dog.hp == 100 - 18 and "Mastiff" in out


def test_a_blast_at_one_target_leaves_allies_alone():
    s, d, gob, dog = with_dog(*[3] * 30)
    combat._breath(s, d, gob, {**BREATH, "area": ""})
    assert dog.hp == 100


def test_dust_of_sneezing_chokes_allies_too():
    s, d, _, dog = with_dog(*[1] * 30)
    s.character.add_item("dust of sneezing and choking")
    texts(commands.handle(s, d, "/use dust of sneezing and choking").events)
    assert "incapacitated" in dog.conditions


def test_a_robe_of_scintillating_colors_can_stun_allies():
    s, d, _, dog = with_dog(*[1] * 30)
    ch = s.character
    ch.add_item("robe of scintillating colors")
    ch.attuned.append("robe of scintillating colors")
    texts(commands.handle(s, d, "/use robe of scintillating colors").events)
    assert "stunned" in dog.conditions


def test_a_bead_of_force_traps_allies_close_by_too():
    s, d, _, dog = with_dog(*[1] * 30)
    s.character.add_item("bead of force")
    texts(commands.handle(s, d, "/use bead of force").events)
    assert dog.hp < 100 and "sphered" in dog.flags


def test_the_helms_diamond_light_burns_undead_near_you():
    s, d = caster("wizard", 5, *START, *[4] * 30)
    ch = s.character
    ch.add_item("helm of brilliance")
    ch.attuned.append("helm of brilliance")
    ch.choices["helm of brilliance: gems"] = "1,1,1,1"
    zombie, = fight(s, d, {"kind": "zombie"})
    hp = zombie.hp
    out = texts(combat.monster_turn(s, d, zombie))
    assert "diamond light sears" in out and zombie.hp <= hp - 4


def _give(s, name):
    s.character.add_item(name)
    s.character.attuned.append(name)


def test_a_staff_of_thunder_and_lightnings_thunderclap_hits_allies():
    s, d, _, dog = with_dog(*[1] * 30)
    _give(s, "staff of thunder and lightning")
    out = texts(commands.handle(s, d, "/use staff of thunder and lightning thunderclap").events)
    assert dog.hp < 100 and "deafened" in dog.conditions, out


def test_the_rod_of_lordly_mights_terrify_frightens_allies():
    s, d, _, dog = with_dog(*[1] * 30)
    _give(s, "rod of lordly might")
    texts(commands.handle(s, d, "/use rod of lordly might terrify").events)
    assert "frightened" in dog.conditions


def test_a_gem_of_brightness_flare_blinds_allies_at_its_target():
    s, d, gob, dog = with_dog(*[1] * 30)
    dog.range = gob.range
    s.character.add_item("gem of brightness")
    texts(commands.handle(s, d, f"/use gem of brightness flare at {gob.name}").events)
    assert "blinded" in dog.conditions and "blinded" in gob.conditions


def test_a_holy_avenger_gives_close_allies_advantage_against_spells():
    from quill import actions
    s, d, gob, _ = with_dog(1, 20, *[3] * 30)
    _give(s, "holy avenger (longsword)")
    s.character.weapon = "holy avenger (longsword)"
    actions.AGAINST_SPELL[0] = True
    try:
        out = texts(combat._area_allies(s, d, gob, dict(BREATH, dc=15), []))
    finally:
        actions.AGAINST_SPELL[0] = False
    assert "dropped 1" in out or "advantage" in out.lower(), out

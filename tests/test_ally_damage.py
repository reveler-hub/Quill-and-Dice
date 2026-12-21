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

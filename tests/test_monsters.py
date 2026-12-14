"""The monster list: every stat block works in a fight, and spot checks against the SRD 5.2.1 PDF."""
from quill import combat, gm_tools, rules
from quill.data import monsters as M
from quill.dice import parse
from tests.test_engine import game
from tests.test_tactics import enemy, texts

DAMAGE_TYPES = {"acid", "bludgeoning", "cold", "fire", "force", "lightning", "necrotic", "piercing", "poison",
                "psychic", "radiant", "slashing", "thunder"}


def test_every_monster_is_complete_and_its_numbers_work():
    assert len(M.MONSTERS) >= 65
    for key, m in M.MONSTERS.items():
        assert key == m["name"].lower() and m["cr"] in rules.CR_XP and m["attacks"], key
        assert set(m["abilities"]) == set(rules.ABILITIES), key
        for a in m["attacks"]:
            parse(a["damage"])
            for dice, kind in a.get("extra", []):
                parse(dice)
                assert kind in DAMAGE_TYPES, (key, kind)
            assert a["type"] in DAMAGE_TYPES, (key, a["type"])
        names = {a["name"] for a in m["attacks"]}
        assert set(m.get("sequence", [])) <= names and len(m.get("sequence", [])) in (0, m.get("multiattack", 1))
        assert set(m.get("traits", [])) <= {"pack tactics", "nimble escape", "rampage", "undead fortitude",
                                            "redirect attack"}, key
        combat.make_monster(key, m["name"], "x")


def test_spot_checks_against_the_official_srd():
    bear, rat, owlbear = M.MONSTERS["brown bear"], M.MONSTERS["giant rat"], M.MONSTERS["owlbear"]
    assert (bear["ac"], bear["hp"], bear["cr"], bear["sequence"]) == (11, 22, "1", ["Bite", "Claw"])
    assert rat["saves"] == {"DEX": 5}  # (Dex 16, +3, but its save is +5)
    assert (owlbear["ac"], owlbear["hp"], owlbear["cr"], owlbear["speed"], owlbear["multiattack"]) == (13, 59, "3", 40, 2)
    assert owlbear["attacks"] == [{"name": "Rend", "bonus": 7, "damage": "2d8+5", "type": "slashing", "ranged": False}]


def test_a_multiattack_that_names_its_attacks_uses_them_in_order():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "brown bear"}])
    bear = enemy(s)
    s.character.hp = s.character.hp_max = 200
    d.rng.faces = [15, 4, 15, 2]  # two hits
    text = texts(combat.monster_turn(s, d, bear))
    assert text.index("Bite") < text.index("Claw")


def test_the_gm_is_offered_the_new_monsters():
    assert "brown bear (CR 1, 200 XP)" in gm_tools.MONSTER_LIST and "owlbear" in gm_tools.MONSTER_LIST


def test_an_attack_that_recharges_is_used_once_then_waits():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "ape", "range": "far"}])
    ape = enemy(s)
    s.character.hp = s.character.hp_max = 200
    d.rng.faces = [15, 3, 3]  # the Rock hits
    first = texts(combat.monster_turn(s, d, ape))
    assert first.count("Rock") == 1 and "can't reach" not in first  # (one throw, never two)
    rock = next(a for a in ape.attacks if a["name"] == "Rock")
    assert rock["ready"] is False
    d.rng.faces = [1]  # no recharge (it needs a 6): it comes in to punch instead
    second = texts(combat.monster_turn(s, d, ape))
    assert "Rock" not in second and ape.range == "close"
    d.rng.faces = [6]  # recharged at the start of its turn; up close it punches, so the Rock stays ready
    combat.monster_turn(s, d, ape)
    assert rock["ready"] is True

"""The big staffs (SRD 5.2.1): the Staff of Power, the Staff of the Magi and the Staff of the Python."""

from quill import actions, combat, commands
from quill.dice import Dice
from tests.test_engine import Scripted
from tests.test_spells import caster, fight
from tests.test_tactics import texts

START = [20]


def held(name, *faces, cls="wizard", level=9):
    s, d = caster(cls, level, *faces)
    ch = s.character
    ch.add_item(name)
    ch.attuned.append(name)
    ch.weapon = name
    return s, d


def use(s, d, what):
    return texts(commands.handle(s, d, f"/use {what}").events)


def test_a_staff_of_power_guards_you_while_you_hold_it():
    s, _ = held("staff of power")
    ch = s.character
    ac, save = ch.ac, sum(v for _, v in ch.save_parts("DEX"))
    ch.weapon = None
    assert ch.ac == ac - 2 and sum(v for _, v in ch.save_parts("DEX")) == save - 2


def test_a_staff_of_power_casts_a_level_5_fireball():
    s, d = held("staff of power", *START, *[10] * 60)
    gob, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    gob.hp = gob.hp_max = 300
    out = use(s, d, f"staff of power fireball at {gob.name}")
    assert "5 charges, 15 left" in out and "10d6" in out


def test_a_staffs_last_charge_rolls_a_d20():
    from quill.data import items as I
    s, _ = held("staff of power")
    ch = s.character
    out = texts(combat._last_roll(s, Dice(Scripted([1])), "staff of power", I.ITEMS["staff of power"]["last_roll"]))
    assert "quarterstaff +2 now" in out and ch.weapon == "quarterstaff +2" and not ch.find_item("staff of power")
    s, _ = held("staff of the magi")
    out = texts(combat._last_roll(s, Dice(Scripted([20, 5])), "staff of the magi",
                                  I.ITEMS["staff of the magi"]["last_roll"]))
    assert s.character.charges["staff of the magi"] == 6


def test_breaking_a_staff_blasts_everyone_near(monkeypatch):
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: 0)
    s, d = held("staff of power", *START, 10, 3, *[1] * 20)
    ch = s.character
    ch.charges["staff of power"] = 10
    gob, = fight(s, d, {"kind": "goblin warrior"})
    out = use(s, d, "staff of power break")
    assert "flung away" in out and not ch.find_item("staff of power") and gob.hp == 0


def test_the_staff_of_the_magi_soaks_up_a_spell(monkeypatch):
    s, d = held("staff of the magi", *START, *[10] * 40)
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: 0)
    ch = s.character
    ch.charges["staff of the magi"] = 40
    mage, = fight(s, d, {"kind": "mage"})
    sp = {"name": "Hold Person", "spell": True, "save": "WIS", "dc": 14, "condition": "paralyzed"}
    out = texts(combat._use_special(s, d, mage, sp))
    assert "drinks it in" in out and "paralyzed" not in ch.conditions
    assert ch.charges["staff of the magi"] == 42


def test_the_staff_of_the_python_becomes_a_snake_and_back():
    s, d = held("staff of the python", *[10] * 20, cls="druid", level=3)
    ch = s.character
    assert "huge snake" in use(s, d, "staff of the python")
    assert any(e["kind"] == "giant constrictor snake" for e in ch.summons)
    assert "rests for an hour" in use(s, d, "staff of the python")
    assert not ch.summons and "needs to rest" in use(s, d, "staff of the python")


def test_the_staff_of_the_python_shatters_if_the_snake_dies():
    s, d = held("staff of the python", *START, *[10] * 20, cls="druid", level=3)
    ch = s.character
    fight(s, d, {"kind": "goblin warrior"})
    use(s, d, "staff of the python")
    snake = next(a for a in s.encounter.allies() if "summoned" in a.flags)
    snake.hp = 1
    out = texts(combat._monster_attack_ally(s, Dice(Scripted([20, 20, 6, 6, 6])), s.encounter.enemies()[0],
                                            s.encounter.enemies()[0].attacks[0], 0, snake))
    assert "shatters" in out and not ch.find_item("staff of the python")


def test_a_staffs_blast_hurts_allies_close_by_too(monkeypatch):
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: 0)
    s, d = held("staff of power", *START, 10, 3, *[1] * 20)
    s.character.charges["staff of power"] = 10
    fight(s, d, {"kind": "goblin warrior", "range": "far"})
    combat.summon_item(s, "robe of useful items", "mastiff", 1, 60)
    dog = next(a for a in s.encounter.allies() if "summoned" in a.flags)
    dog.range = "close"
    out = use(s, d, "staff of power break")
    assert f"{dog.name}[/] takes 40 force damage" in out and dog.status == "dead"

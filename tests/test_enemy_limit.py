"""How many enemies can fight the hero at once: 6 against a hero alone, 3 more for each companion who can still
fight, never more than 12. A crowd of weak monsters is far deadlier than its XP suggests against a small party
(found in a playtest: 10 "very easy" kobolds took a level 3 fighter to half HP in one round)."""

from quill import gm_tools
from quill.character import premade
from quill.dice import Dice
from quill.state import Companion, GameState
from tests.test_tactics import texts


def fight(s, count, kind="kobold warrior"):
    return gm_tools.dispatch(s, Dice(), "start_combat", {"enemies": [{"kind": kind, "count": count}]})


def test_a_hero_alone_faces_at_most_six():
    s = GameState(premade("fighter"), location="Test")
    gm, _ = fight(s, 7)
    assert s.encounter is None and "at most 6" in gm and "fewer, tougher" in gm
    fight(s, 6)
    assert len(s.encounter.enemies()) == 6


def test_each_companion_who_can_fight_adds_three_and_twelve_is_the_most():
    s = GameState(premade("fighter"), location="Test")
    s.companions.append(Companion("Bram", "tough", 32, 32))
    assert "at most 9" in fight(s, 10)[0] and s.encounter is None
    fight(s, 9)
    assert len(s.encounter.enemies()) == 9

    s = GameState(premade("fighter"), location="Test")
    s.companions += [Companion(n, "tough", 32, 32) for n in ("Bram", "Wren", "Ossa")]
    gm, _ = fight(s, 13)  # 6 + 3 x 3 would be 15: capped at 12
    assert "at most 12" in gm and s.encounter is None
    fight(s, 12)
    assert len(s.encounter.enemies()) == 12


def test_a_companion_who_is_down_doesnt_count():
    s = GameState(premade("fighter"), location="Test")
    s.companions.append(Companion("Bram", "tough", 0, 32))
    assert "at most 6" in fight(s, 7)[0]


def test_reinforcements_count_the_enemies_still_fighting():
    s = GameState(premade("fighter"), location="Test")
    fight(s, 4)
    gm, _ = fight(s, 3)
    assert "at most 6" in gm and "4 are still fighting" in gm and len(s.encounter.enemies()) == 4
    for e in s.encounter.enemies()[:2]:
        e.status = "fled"
    gm, events = fight(s, 3)
    assert len(s.encounter.enemies()) == 7 and "joins the fight" in texts(events)

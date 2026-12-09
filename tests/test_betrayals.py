"""Betrayals and fights with people the hero knows: the GM marks a betrayal (the app keeps it: never Friendly
again), and fighting someone on the People list makes them Hostile by itself; killed, they're marked dead."""

from rich.text import Text

from quill import combat, commands, gm_tools
from quill.character import premade
from quill.dice import Dice
from quill.gm import SYSTEM_PROMPT
from quill.state import NPC, GameState
from tests.test_engine import Scripted


def game(*people):
    s = GameState(premade("fighter"), location="Millbrook")
    s.npcs = list(people)
    return s, Dice(Scripted([]))


def shown(events):
    return [Text.from_markup(e.text).plain for e in events if e.text]


def plain(state, line):
    return "\n".join(shown(commands.handle(state, Dice(Scripted([])), line).events))


def test_fighting_someone_you_know_makes_them_hostile_by_itself():
    s, d = game(NPC("Hilde", "friendly", "you paid for the chair", "she/her"), NPC("Rowan", "indifferent"))
    gm, events = gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "bandit", "person": "hilde"}]})
    assert not gm.startswith("error"), gm
    hilde = s.encounter.find("Hilde")
    assert hilde and hilde.person == "Hilde"  # (named after her, linked to her)
    assert (s.npcs[-1].name, s.npcs[-1].attitude, s.npcs[-1].why) == ("Hilde", "hostile", "you fought her")
    assert "🤝 Hilde now feels Hostile toward you · You fought her" in shown(events)
    assert not s.npcs[-1].betrayed  # (whether it was a betrayal is the GM's call)


def test_an_enemy_named_like_someone_is_them_and_a_hostile_one_keeps_the_reason():
    s, d = game(NPC("the smith", "hostile", "you stole his hammer", "he/him"))
    gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "tough", "name": "The Smith"}, {"kind": "wolf"}]})
    assert s.encounter.find("The Smith").person == "the smith" and s.encounter.find("wolf").person == ""
    assert s.npcs[0].why == "you stole his hammer"


def test_someone_not_on_the_list_or_in_a_crowd_is_refused():
    s, d = game(NPC("Hilde"))
    gm, _ = gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "bandit", "person": "Mara"}]})
    assert gm.startswith("error") and "they are: Hilde" in gm and not s.encounter
    gm, _ = gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "bandit", "person": "Hilde", "count": 2}]})
    assert gm.startswith("error") and "one person" in gm and not s.encounter


def test_someone_killed_in_the_fight_stays_dead():
    s, d = game(NPC("Hilde", "friendly", "x", "she/her"))
    gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "bandit", "person": "Hilde"}]})
    events = combat.damage_monster(s, d, s.encounter.find("Hilde"), 99, "slashing")
    assert s.npcs[0].dead and any("Hilde is dead" in e.gm for e in events)
    assert "Hilde (she/her): dead" in s.summary_for_gm()
    assert "Hilde (she/her)  ☠ Dead" in plain(s, "/people")
    s.encounter = None
    gm, _ = gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Hilde", "attitude": "friendly", "why": "she's back"})
    assert gm.startswith("error") and "dead" in gm
    gm, _ = gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "zombie", "person": "Hilde"}]})
    assert gm.startswith("error") and "dead" in gm
    gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "bandit", "name": "Hilde"}]})  # (only a name)
    assert s.encounter.find("Hilde").person == ""


def test_a_betrayal_is_kept_for_good():
    s, d = game(NPC("Mara", "friendly", "you saved her brother", "she/her"))
    gm, events = gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "hostile",
                                                          "why": "you told the guards where she hid",
                                                          "betrayed": True})
    assert s.npcs[0].betrayed and "💔 Mara will never trust you again." in shown(events)
    assert "Mara (she/her): hostile, betrayed (you told the guards where she hid)" in s.summary_for_gm()
    assert "Hostile  💔 Betrayed" in plain(s, "/people")
    gm, _ = gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "friendly", "why": "you said sorry"})
    assert gm.startswith("error") and "never Friendly again" in gm and s.npcs[0].attitude == "hostile"
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "indifferent", "why": "you freed her",
                                             "betrayed": False})  # (it can't be taken back)
    assert (s.npcs[0].attitude, s.npcs[0].betrayed) == ("indifferent", True)


def test_marks_and_links_are_saved(tmp_path):
    s, d = game(NPC("Mara", "hostile", "x", "she/her", betrayed=True), NPC("Holt", "hostile", "y", dead=True),
                NPC("Hilde"))
    gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "bandit", "person": "Hilde"}]})
    back = GameState.load(s.save(tmp_path / "brakka.json"))
    assert [(n.name, n.betrayed, n.dead) for n in back.npcs] == [("Mara", True, False), ("Holt", False, True),
                                                                 ("Hilde", False, False)]
    assert back.encounter.find("Hilde").person == "Hilde"


def test_the_gm_is_told_about_betrayals_and_fights_with_people():
    assert "betrayed true" in SYSTEM_PROMPT and "as that enemy's person" in SYSTEM_PROMPT

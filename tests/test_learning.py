"""Learning spells: the 2024 limits, level-up, catching up, and swapping after a long rest."""

from dungeon import actions, commands, spellbook
from dungeon.character import premade
from dungeon.dice import Dice
from dungeon.state import GameState
from tests.test_engine import Scripted
from tests.test_rules2024 import _answer
from tests.test_tactics import texts


def hero(cls):
    return GameState(premade(cls), location="Test"), Dice(Scripted([]))


def test_premades_start_with_all_their_spells():
    for cls in ("wizard", "cleric", "ranger"):
        ch = premade(cls)
        assert spellbook.owed(ch) == (0, 0), cls
    wiz = premade("wizard")
    assert spellbook.known(wiz)[1] == 10  # a 10-spell book at level 3 (her Magic Initiate spell is extra)
    assert "misty step" in wiz.spells
    cleric = premade("cleric")
    assert {"aid", "lesser restoration"} <= set(cleric.spells)  # Life Domain spells at level 3


def test_an_old_save_can_catch_up_with_learn(monkeypatch):
    s, d = hero("ranger")
    s.character.spells = ["hunter's mark", "cure wounds"]  # a ranger saved before spells could be learned
    assert spellbook.learn_note(s.character) == "You can learn 2 spells: /learn"
    asked = _answer(monkeypatch, 0, 0)
    events = commands.handle(s, d, "/learn").events
    assert len(asked) == 2 and texts(events).count("You learn") == 2
    assert spellbook.owed(s.character) == (0, 0)
    assert "know all the spells you can" in texts(commands.handle(s, d, "/learn").events)


def test_decide_later_leaves_the_rest_for_learn(monkeypatch):
    s, d = hero("ranger")
    s.character.spells = ["hunter's mark", "cure wounds"]
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: len(options) - 1)  # "Decide later"
    events = commands.handle(s, d, "/learn").events
    assert "later with /learn" in texts(events) and spellbook.owed(s.character) == (0, 2)


def test_levelling_up_asks_for_new_spells(monkeypatch):
    s, _ = hero("wizard")
    asked = _answer(monkeypatch, 0, 0, 0)  # level 4: the ASI, then two spellbook spells
    events = actions.level_up(s)
    titles = [t for t, _ in asked]
    assert sum("Learn a spell" in t for t in titles) == 2
    assert not any("cantrip" in t for t in titles)  # owed one, but the app has no other wizard cantrips
    assert "You learn" in texts(events) and spellbook.owed(s.character) == (0, 0)


def test_only_spells_you_have_slots_for():
    ch = premade("ranger")  # level 3: level 1 slots only
    assert all(spellbook.S.SPELLS[s]["level"] == 1 for s in spellbook.choices(ch, False))


def test_cleric_and_ranger_swap_after_a_long_rest():
    s, d = hero("ranger")
    assert "finish a long rest" in texts(commands.handle(s, d, "/swap cure wounds for fog cloud").events)
    s.last_long_rest = None
    actions.long_rest(s)
    out = commands.handle(s, d, "/swap cure wounds for fog cloud").events
    assert "instead of Cure Wounds" in texts(out) and "fog cloud" in s.character.spells
    assert commands.handle(s, d, "/swap fog cloud for cure wounds").events[0].kind == "error"  # one a rest
    w, d = hero("wizard")
    assert "spellbook" in texts(commands.handle(w, d, "/swap shield for fly").events)


def test_a_long_rest_takes_aid_away_properly():
    s, _ = hero("cleric")
    hp = s.character.hp_max
    commands.handle(s, Dice(Scripted([])), "/cast aid")
    s.last_long_rest = None
    actions.long_rest(s)
    assert s.character.hp_max == hp and s.character.hp == hp and not s.character.aid


def test_a_wizard_copies_a_scroll_for_time_and_gold():
    s, d = hero("wizard")
    s.character.copper = 100 * 100
    s.character.add_item("spell scroll (fly)")  # level 3: too high at level 3
    assert "level 3 spell slots" in texts(commands.handle(s, d, "/copy fly").events)
    s.character.add_item("spell scroll (charm person)")
    clock = s.clock
    events = commands.handle(s, d, "/copy charm person").events
    assert "charm person" in s.character.spells and s.clock == clock + 120 and s.character.copper == 50 * 100
    assert "magic is spent" in texts(events) and not s.character.find_item("spell scroll (charm person)")
    r, d = hero("ranger")
    r.character.add_item("spell scroll (entangle)")
    assert "Only wizards" in texts(commands.handle(r, d, "/copy entangle").events)


def test_the_gm_can_have_a_teacher_share_a_spell():
    from dungeon import gm_tools
    s, d = hero("wizard")
    s.character.copper = 0
    result, _ = gm_tools.dispatch(s, d, "teach_spell", {"spell": "fog cloud", "source": "Hesk's spellbook"})
    assert result.startswith("error") and "GP" in result
    result, _ = gm_tools.dispatch(s, d, "teach_spell", {"spell": "fog cloud", "source": "Hesk's spellbook",
                                                         "free": True})
    assert "copies fog cloud" in result and "fog cloud" in s.character.spells

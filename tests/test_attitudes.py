"""How people in the story feel about the hero: kept by the game, shown to the player, and applied to checks to
influence them (2024 rules: Friendly gives Advantage, Hostile Disadvantage, Indifferent is the default)."""

from quill import commands, gm_tools
from quill.character import premade
from quill.dice import Dice
from quill.gm import SYSTEM_PROMPT
from quill.state import GameState
from tests.test_engine import Scripted
from tests.test_tactics import texts


def game(*faces):
    return GameState(premade("rogue"), location="Millbrook"), Dice(Scripted(list(faces)))


def test_the_gm_records_an_attitude_and_changes_it_when_the_player_gives_reason():
    s, d = game()
    gm, events = gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "friendly",
                                                         "why": "you found her brother"})
    assert "Mara[/b] feels" in texts(events) and "Friendly" in texts(events) and "You found her brother" in texts(events)
    assert "friendly" in gm
    gm, events = gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "mara", "attitude": "hostile",
                                                         "why": "you sold her map"})
    assert "now feels" in texts(events) and "Hostile" in texts(events) and "was friendly" in gm
    assert [(n.name, n.attitude, n.why) for n in s.npcs] == [("Mara", "hostile", "you sold her map")]
    assert "People (their pronouns, and attitude toward the player): Mara: hostile (you sold her map)" in s.summary_for_gm()


def test_the_same_attitude_again_just_updates_the_reason_and_the_latest_change_comes_last():
    s, d = game()
    for name in ("Mara", "the ferryman"):
        gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": name, "attitude": "friendly", "why": "a kind word"})
    _, events = gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Ferryman", "attitude": "friendly",
                                                        "why": "you paid double"})
    assert "still Friendly" in texts(events)
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "friendly", "why": "again"})
    assert [n.name for n in s.npcs] == ["the ferryman", "Mara"]
    assert s.npcs[0].why == "you paid double"


def test_a_bad_attitude_is_refused():
    s, d = game()
    gm, _ = gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "smitten", "why": "x"})
    assert gm.startswith("error") and not s.npcs


def test_attitudes_are_saved_and_a_hand_edited_bad_one_is_left_out(tmp_path):
    s, d = game()
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "friendly", "why": "you found her brother"})
    saved = s.to_dict()
    saved["npcs"].append({"name": "Odd", "attitude": "smitten", "why": ""})
    back = GameState.from_dict(saved)
    assert [(n.name, n.attitude, n.why) for n in back.npcs] == [("Mara", "friendly", "you found her brother")]


def test_a_friendly_npc_gives_advantage_and_a_hostile_one_disadvantage_on_checks_to_influence_them():
    s, d = game()
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "friendly", "why": "you found her brother"})
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Captain Holt", "attitude": "hostile", "why": "you lied"})
    gm, events = gm_tools.dispatch(s, d, "request_roll", {"kind": "check", "stat": "persuasion", "dc": 15,
                                                         "reason": "ask Mara for the key", "npc": "Mara"})
    assert s.pending_roll["adv"] == 1 and "Mara is Friendly: Advantage" in texts(events) and "Advantage" in gm
    gm_tools.dispatch(s, d, "request_roll", {"kind": "check", "stat": "deception", "dc": 15,
                                             "reason": "bluff past Holt", "npc": "captain holt"})
    assert s.pending_roll["adv"] == -1


def test_attitude_and_the_gms_own_advantage_cancel_out_and_other_checks_are_untouched():
    s, d = game()
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Holt", "attitude": "hostile", "why": "you lied"})
    _, events = gm_tools.dispatch(s, d, "request_roll", {"kind": "check", "stat": "intimidation", "dc": 15,
                                                        "reason": "scare him", "npc": "Holt",
                                                        "advantage": "advantage"})
    assert s.pending_roll["adv"] == 0 and "it cancels out" in texts(events)
    gm_tools.dispatch(s, d, "request_roll", {"kind": "check", "stat": "insight", "dc": 15, "reason": "read him",
                                             "npc": "Holt"})
    assert s.pending_roll["adv"] == 0  # (Insight reads someone; it doesn't sway them)
    gm_tools.dispatch(s, d, "request_roll", {"kind": "check", "stat": "persuasion", "dc": 15, "reason": "x",
                                             "npc": "a stranger"})
    assert s.pending_roll["adv"] == 0  # (someone the game doesn't know: Indifferent)


def test_the_roll_itself_uses_the_attitude():
    s, d = game(4, 17)  # two d20s: Advantage keeps the 17
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "friendly", "why": "you found her brother"})
    gm_tools.dispatch(s, d, "request_roll", {"kind": "check", "stat": "persuasion", "dc": 15, "reason": "the key",
                                             "npc": "Mara"})
    out = texts(commands.handle(s, d, "/check").events)
    assert "17" in out and s.pending_roll is None


def test_people_lists_everyone_with_why_newest_first():
    s, d = game()
    assert "haven't got to know anyone" in texts(commands.handle(s, d, "/people").events)
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Mara", "attitude": "friendly", "why": "you found her brother"})
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Holt", "attitude": "hostile", "why": "you lied"})
    out = texts(commands.handle(s, d, "/people").events)
    assert out.index("Holt") < out.index("Mara") and "You found her brother" in out and "Hostile" in out


def test_in_people_each_note_starts_with_a_capital_but_keeps_the_rest_as_written():
    s, d = game()
    gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "Enna", "attitude": "hostile",
                                             "why": "you left her alone at the ravine near Old Tam's farm"})
    out = texts(commands.handle(s, d, "/people").events)
    assert "You left her alone at the ravine near Old Tam's farm" in out
    assert s.npcs[0].why.startswith("you left")  # (stored as written: elsewhere it reads mid-sentence)


def test_the_gm_is_told_to_keep_attitudes_and_let_them_last():
    assert "set_attitude" in SYSTEM_PROMPT and "let it last" in SYSTEM_PROMPT and "npc" in SYSTEM_PROMPT
    assert any(t["name"] == "set_attitude" for t in gm_tools.TOOLS)


def test_a_name_that_starts_the_line_starts_with_a_capital():
    from rich.text import Text

    def plain(events):
        return "\n".join(Text.from_markup(e.text).plain for e in events)

    s, d = game()
    _, events = gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "the miller's son", "attitude": "friendly",
                                                         "why": "you brought his father safely home"})
    shown = plain(events)
    assert "The miller's son feels Friendly toward you · You brought his father safely home" in shown
    _, events = gm_tools.dispatch(s, d, "set_attitude", {"from_player": False, "name": "the miller's son", "attitude": "friendly"})
    assert "The miller's son is still Friendly" in plain(events)
    assert "The miller's son  Friendly" in plain(commands.handle(s, d, "/people").events)
    assert s.npcs[0].name == "the miller's son"  # (stored as the GM wrote it)


def test_a_failed_plea_never_hurts_or_knocks_the_hero_down():
    s = GameState(premade("cleric"))
    gm, _ = gm_tools.dispatch(s, Dice(), "request_roll", {
        "kind": "check", "stat": "persuasion", "dc": 15, "reason": "credit", "npc": "Rowan",
        "on_fail": {"damage": "", "damage_type": "", "condition": "prone", "rounds": 0, "minutes": 0}})
    assert gm.startswith("error") and "Leave on_fail out" in gm and s.pending_roll is None
    gm, _ = gm_tools.dispatch(s, Dice(), "request_roll", {"kind": "check", "stat": "athletics", "dc": 12,
                                                         "reason": "climb", "on_fail": {"condition": "prone"}})
    assert not gm.startswith("error") and s.pending_roll["on_fail"] == {"condition": "prone"}

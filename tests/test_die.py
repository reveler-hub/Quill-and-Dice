"""The die on screen for a roll the GM asks for: only a show, landing on the game's own roll."""

import random
import re

import pytest

from quill import gm_tools
from quill.character import premade
from quill.dice import Dice
from quill.state import GameState
from quill.tui.app import DieView, DungeonApp, die_label
from tests.test_tui import check, keys, run

CHECK = {"stat": "insight", "kind": "check", "dc": 12, "adv": 0}


@pytest.fixture
def saves(tmp_path, monkeypatch):
    from quill import state as st
    from quill.gm import GameMaster
    from quill.tui import app as appmod
    folder = tmp_path / "saves"
    monkeypatch.setattr(st, "SAVE_DIR", folder)
    monkeypatch.setattr(appmod, "SAVE_DIR", folder)
    monkeypatch.setattr(appmod, "make_game_master", lambda s, d: GameMaster(s, d, client=None))  # stay offline
    return folder


def shown_die(app, n=-1):
    """What a die in the story shows (n: which one; the newest by default). Once it's landed, no words beside it:
    its line under it says what the roll was and how it went."""
    view = list(app.query(DieView))[n]
    return f"{view.number}\n{view.face.render()}\n" + (str(view.words.render()) if view.words.display else "")


def waiting():
    s = GameState(premade("rogue"), location="Mill")
    s.pending_roll = dict(CHECK)
    s.save()


def test_the_die_says_what_the_roll_is():
    assert die_label(CHECK) == "Wisdom (Insight) check · DC 12"
    save = {"stat": "WIS", "kind": "save", "dc": 14, "adv": 1}
    assert die_label(save) == "Wisdom saving throw · DC 14 · with Advantage"
    assert die_label({"stat": "STR", "kind": "check", "dc": 10, "adv": -1}) == ("Strength check · DC 10 · with "
                                                                                 "Disadvantage")
    assert die_label({**CHECK, "whose": "Pixel"}) == "Wisdom (Insight) check · Pixel rolls · DC 12"


def test_the_die_is_in_the_story_where_the_gm_asked_for_the_roll(saves):
    s = GameState(premade("rogue"), location="Mill")
    s.add_log("gm", "The miller wrings his cap.")
    s.save()
    app, seen = DungeonApp(), []

    def ask(a, reason):
        a.show_events(gm_tools.dispatch(a.state, a.dice, "request_roll", {"kind": "check", "stat": "insight",
                                                                           "dc": 12, "reason": reason})[1])

    def look(a):
        story = [type(w).__name__ for w in a.query_one("#story").children]
        seen.append((shown_die(a, 0), shown_die(a), str(a.query_one("#quick").render()), story))
    run(app, [check(lambda a: ask(a, "is he sad?")), check(lambda a: ask(a, "is the miller lying?")), check(look)])
    first, die, quick, story = seen[0]
    assert story[-2:] == ["DieView", "DieView"]  # (in the story, where the GM asked)
    assert "not rolled" in first  # (the GM asked for another instead)
    assert "press Ctrl+R to roll" in die and "/check" not in die and "is the miller lying?" in die
    assert "Wisdom (Insight) check · DC 12" in die
    assert "Ctrl+R" not in quick and "Insight" not in quick  # (only the die says it)
    assert app.state.log[-1]["kind"] == "die" and app.state.log[-1]["die"]["why"] == "is the miller lying?"


def test_a_die_that_was_never_rolled_says_so(saves):
    waiting()
    app, seen = DungeonApp(), []

    def cancel(a):
        a.show_events(gm_tools.dispatch(a.state, a.dice, "cancel_roll", {})[1])
        a.refresh_panels()
    run(app, [check(cancel), check(lambda a: seen.append(shown_die(a)))])
    assert "not rolled" in seen[0] and "Ctrl+R" not in seen[0] and not app.state.pending_roll


@pytest.mark.parametrize("mode", ["on roll", "always", "still"])
def test_the_die_lands_on_the_real_roll_and_keeps_its_colour(saves, monkeypatch, mode):
    monkeypatch.setenv("QUILL_DICE", mode)
    waiting()
    app, seen = DungeonApp(dice=Dice(random.Random(5))), []

    async def watch(app, pilot):  # (while it waits: changing numbers only with "always")
        faces = set()
        for _ in range(6):
            faces.add(app.die.get("face"))
            await pilot.pause(0.15)
        seen.append(len(faces - {None}))

    phases, draw = [], app._show_die

    def drawn():  # (every stage the die goes through: it redraws 30 times a second while it tumbles, so the test
        phases.append(app.die.get("phase"))  # can't wait for a quiet moment to look in the middle of the tumble)
        draw()
    app._show_die = drawn
    run(app, [watch, keys("ctrl+r"), lambda app, pilot: pilot.pause(1.6), check(lambda a: seen.append(dict(a.die))),
              check(lambda a: seen.append(shown_die(a)))])
    spins, landed, shown = seen
    assert (spins > 1) == (mode == "always")
    assert ("rolling" in phases) == (mode != "still")
    face = int(app.state.log[-1]["text"].split("1d20 [")[1].split("]")[0])  # (the game's own roll)
    assert landed["phase"] == "landed" and landed["face"] == face
    assert landed["ok"] == ("SUCCESS" in app.state.log[-1]["text"]) and not app.state.pending_roll
    assert f"{face:>2}" in shown and "SUCCESS" not in shown and "FAIL" not in shown  # (its line says it)
    again, later = DungeonApp(), []  # (the landed die stays in the story, and in the save)
    run(again, [check(lambda a: later.append(shown_die(a)))])
    assert later[0] == shown


def test_the_spinning_die_never_uses_the_games_dice(saves, monkeypatch):
    monkeypatch.setenv("QUILL_DICE", "always")
    waiting()
    rng = random.Random(9)
    app = DungeonApp(dice=Dice(rng))
    before = rng.getstate()
    run(app, [lambda app, pilot: pilot.pause(0.8)])  # (spinning the whole time)
    assert rng.getstate() == before and app.state.pending_roll


def test_the_heros_rolls_wait_for_the_player_unless_they_typed_them(monkeypatch):
    from quill import actions
    asked, landed = [], []
    monkeypatch.setattr(actions, "ask_roll", lambda label, stakes: asked.append(label) or True)
    monkeypatch.setattr(actions, "on_d20", lambda face, ok: landed.append((face, ok)))
    s = GameState(premade("rogue"))
    _, ok = actions.saving_throw(s, Dice(random.Random(3)), "DEX", 12)
    assert asked == ["Dexterity save · DC 12"] and landed[0][1] == ok  # (it waited, then landed on the roll)
    monkeypatch.setattr(actions, "TYPED", [True])  # (a command the player typed: its rolls are made at once)
    actions.saving_throw(s, Dice(random.Random(3)), "DEX", 12)
    assert len(asked) == 1


def test_a_turn_ending_is_not_the_players_typing(monkeypatch):
    from quill import actions, combat
    seen = []
    monkeypatch.setattr(actions, "TYPED", [True])  # (they typed /end)
    monkeypatch.setattr(combat, "_end_turn", lambda s, d: seen.append(actions.TYPED[0]) or [])
    combat.end_turn(GameState(premade("rogue")), Dice())
    assert seen == [False] and actions.TYPED == [True]  # (a save against a monster then waits for the player)


@pytest.mark.parametrize("mode", ["on roll", "still"])
def test_a_roll_in_the_middle_of_the_gms_turn_waits_in_the_story_for_ctrl_r(saves, monkeypatch, mode):
    import threading

    from quill import actions
    monkeypatch.setenv("QUILL_DICE", mode)
    s = GameState(premade("rogue"), location="Mill")
    s.save()
    app, seen, done = DungeonApp(dice=Dice(random.Random(4))), [], []

    async def gm_rolls(app, pilot):  # (as a GM tool does, in its worker: a hack, an attack, a save...)
        threading.Thread(target=lambda: done.append(actions.saving_throw(app.state, app.dice, "DEX", 12)),
                         daemon=True).start()
        await pilot.pause(0.5)
    run(app, [gm_rolls, check(lambda a: seen.append((shown_die(a), bool(done)))),
              check(lambda a: seen.append(str(a.query_one("#quick").render()))), keys("ctrl+r"),
              lambda app, pilot: pilot.pause(1.3), check(lambda a: seen.append((shown_die(a), bool(done)))),
              check(lambda a: seen.append(str(a.query_one("#quick").render())))])
    (waiting, rolled_yet), bar, (landed, rolled), bar_after = seen
    assert "Dexterity save · DC 12" in waiting and "press Ctrl+R to roll" in waiting and not rolled_yet
    assert "Waiting for your roll" in bar and "Waiting" not in bar_after
    events, _ = done[0]
    face = int(events[0].text.split("1d20 [")[1].split("]")[0])
    assert rolled and f"{face:>2}" in landed and "Dexterity save" not in landed  # (landed: no words beside it)


def test_the_gms_check_waits_below_a_roll_that_came_in_between(saves):
    import threading

    from quill import actions
    waiting()  # (the GM asked for an Insight check...)
    app, seen, done = DungeonApp(dice=Dice(random.Random(4))), [], []

    async def gm_rolls(app, pilot):  # (...and then a save came first)
        threading.Thread(target=lambda: done.append(actions.saving_throw(app.state, app.dice, "DEX", 12)),
                         daemon=True).start()
        await pilot.pause(0.5)

    def look(a):
        a.refresh_panels()
        seen.append((shown_die(a, -2), shown_die(a), [e for e in a.state.log if e["kind"] == "die"]))
    run(app, [gm_rolls, keys("ctrl+r"), lambda app, pilot: pilot.pause(1.3), check(look)])
    save, check_die, dice_lines = seen[0]
    assert done and dice_lines[0]["die"].get("landed") and "press Ctrl+R" not in save
    assert "Insight" in check_die and "press Ctrl+R to roll" in check_die and app.state.pending_roll
    assert [e["die"]["label"][:9] for e in dice_lines] == ["Dexterity", "Wisdom (I"]  # (moved, not doubled)


def test_the_die_for_a_roll_the_gm_asks_for_goes_after_its_words(saves):
    """Found in a playtest: the GM asked for the roll before it was done talking, so its die came first."""
    from quill.gm import TurnResult
    from tests.test_tui import type_command

    class AsksFirst:
        online = started = True
        label = "Test GM"

        def __init__(self, state, dice):
            self.state, self.dice = state, dice

        def turn(self, text, mechanics=None, on_text=None, on_events=None, on_text_start=None, **_):
            if mechanics:  # (the roll's result: a word, and that's all)
                return TurnResult(text="It fails.")
            _, events = gm_tools.dispatch(self.state, self.dice, "request_roll", {"kind": "check", "stat": "insight",
                                                                                 "dc": 12, "reason": "is he lying?"})
            on_events(events)
            on_text_start and on_text_start()
            on_text("The miller won't meet your eye.")
            return TurnResult(text="The miller won't meet your eye.")

        def cost(self):
            return None

        def close(self):
            pass

    s = GameState(premade("rogue"), location="Mill")
    s.save()
    app, seen = DungeonApp(dice=Dice(random.Random(4))), []
    app.gm = AsksFirst(app.state, app.dice)

    def order(a):
        seen.append([("die" if isinstance(w, DieView) else "gm" if w.has_class("msg-gm") else "other")
                     for w in a.query_one("#story").children][-2:])
    run(app, [type_command("I watch the miller."), lambda app, pilot: pilot.pause(0.5), check(order),
              keys("ctrl+r"), lambda app, pilot: pilot.pause(1.5)])
    assert seen[0] == ["gm", "die"]  # (its words, then the die)
    kinds = [e["kind"] for e in app.state.log]
    assert kinds[kinds.index("die") - 1] == "gm" and kinds[kinds.index("die") + 1] == "roll"  # (then the result)


def test_the_die_shows_the_real_roll_before_a_reroll_is_offered_then_rolls_again(saves):
    """Found in a playtest: the die still showed a spinning number (14) while Heroic Inspiration asked about the
    real roll (10)."""
    from quill.tui.app import RerollPrompt
    from tests.test_engine import Scripted
    s = GameState(premade("rogue"), location="Mill")
    s.pending_roll = dict(CHECK)
    s.character.heroic_inspiration = True
    s.save()
    app, seen, drawn = DungeonApp(dice=Dice(Scripted([2, 18]))), [], []
    draw = app._show_die

    def noted():  # (every change the die shows: a moment between two looks could miss one)
        drawn.append((app.die.get("phase"), app.die.get("face"), app.die.get("then")))
        draw()
    app._show_die = noted
    run(app, [keys("ctrl+r"), lambda app, pilot: pilot.pause(1.2),
              check(lambda a: seen.append((isinstance(a.screen, RerollPrompt), shown_die(a), len(drawn)))),
              keys("y"), lambda app, pilot: pilot.pause(1.4), check(lambda a: seen.append(shown_die(a)))])
    (asked, before, at), after = seen
    assert asked and before.startswith(" 2")  # (the real roll, under the question)
    assert any(phase == "rolling" and then for phase, _, then in drawn[at:])  # (the reroll spins the die again)
    die = [e for e in app.state.log if e["kind"] == "die"][-1]["die"]
    assert after.startswith("18") and (die["face"], die["ok"]) == (18, True)  # (and kept so)


def test_the_players_other_dice_wait_too_and_land_side_by_side(saves):
    """A potion the GM has the hero drink: its 2d4 wait in the story as two d4s, and land on the real roll."""
    import threading

    from quill import gm_tools
    s = GameState(premade("rogue"), location="Mill")
    s.character.hp = 3
    s.character.add_item("potion of healing")
    s.save()
    app, seen, done = DungeonApp(dice=Dice(random.Random(7))), [], []

    async def gm_gives(app, pilot):
        threading.Thread(target=lambda: done.append(gm_tools.dispatch(app.state, app.dice, "use_item",
                                                                      {"item": "potion of healing"})),
                         daemon=True).start()
        await pilot.pause(0.5)
    run(app, [gm_gives, check(lambda a: seen.append((shown_die(a), bool(done), a.die.get("sides")))),
              keys("ctrl+r"), lambda app, pilot: pilot.pause(0.7), check(lambda a: seen.append(a._die_view.number)),
              lambda app, pilot: pilot.pause(1.1), check(lambda a: seen.append((shown_die(a), a.state.log[-6:])))])
    (waiting, drunk_yet, sides), spinning, (landed, log) = seen
    assert re.fullmatch(r"[1-4] \+ [1-4]", spinning)  # (as they tumble, each shows numbers, not "?")
    assert sides == [4, 4] and not drunk_yet and "Potion of Healing · 2d4+2" in waiting and "press Ctrl+R" in waiting
    rolled = next(e["die"]["faces"] for e in log if e["kind"] == "die")
    said = done[0][1][0].text
    assert f"[{rolled[0][1]}, {rolled[1][1]}]" in said or f"{rolled[0][1]} + {rolled[1][1]}" in landed
    assert landed.startswith(f"{rolled[0][1]} + {rolled[1][1]}") and all(n == 4 for n, _ in rolled)
    assert "rolled" not in landed and "Potion" not in landed  # (no words beside landed dice)


def test_a_hits_damage_is_one_roll_of_all_its_dice():
    from quill import actions
    asked, landed = [], []
    was = actions.ask_roll, actions.on_dice
    actions.ask_roll = lambda label, stakes, sides=None: asked.append((label, stakes, sides)) or True
    actions.on_dice = landed.append
    try:
        d = Dice(random.Random(3))
        with actions.players(""), actions.together(["1d4+3", "3d6"], "Damage", "piercing · Sneak Attack"):
            a, b = d.roll("1d4+3"), d.roll("3d6")
        with actions.players(None):  # (a monster's turn: nothing waits)
            d.roll("2d6")
        with actions.players(""):
            actions.not_players(lambda: d.roll("1d8"))()  # (a monster's blow in the middle of the hero's move)
            d.roll("1d20+5")  # (a d20: d20_test waits for those itself)
            actions.TYPED[0] = True
            d.roll("1d6")  # (a command the player typed: its dice roll at once)
            actions.TYPED[0] = False
            with actions.players("Vector: "), actions.rolled_for("Repair File"):
                d.roll("2d4+2")
    finally:
        actions.ask_roll, actions.on_dice = was
        actions.TYPED[0] = False
    assert asked == [("Damage · 1d4+3 + 3d6", "piercing · Sneak Attack", [4, 6, 6, 6]),
                     ("Vector: Repair File · 2d4+2", "", [4, 4])]
    assert landed[0] == [(4, a.groups[0].kept[0])] + [(6, f) for f in b.groups[0].kept] and len(landed) == 2


def test_a_landed_die_has_no_words_beside_it(saves):
    from quill.tui.app import StoryLog
    GameState(premade("rogue"), location="Mill").save()
    app, seen = DungeonApp(), []

    def look(a):
        for ok in (True, False):
            view = a.query_one(StoryLog).add_die({"kind": "die", "text": "", "die": {
                "label": "Your knife attack on Grey Hoodie", "face": 12, "ok": ok, "landed": True}})
            seen.append((view.words.display, str(view.words.content)))
    run(app, [check(look)])
    assert seen == [(False, ""), (False, "")]  # (its line under it says HIT or MISS, and the roll's name)


def test_a_partners_roll_says_whose_it_is_once():
    from quill import actions
    from quill.character import premade
    asked = []
    was = actions.ask_roll
    actions.ask_roll = lambda label, stakes, sides=None: asked.append(label) or True
    try:
        s = GameState(premade("rogue"), location="Test")
        s.partner = premade("wizard")
        s.act_as("partner")
        actions.d20_test(s, Dice(random.Random(1)), [("DEX", 2)], 0, label=f"{s.character.name}'s initiative")
        actions.d20_test(s, Dice(random.Random(1)), [("DEX", 2)], 0, target=12, label="Dexterity save")
    finally:
        actions.ask_roll = was
    name = s.character.name
    assert asked == [f"{name}'s initiative", f"{name}: Dexterity save · DC 12"]


def test_magic_missiles_darts_are_one_roll_side_by_side(saves):
    from quill import actions, combat
    s = GameState(premade("wizard"), location="Mill")
    d = Dice(random.Random(4))
    combat.start_combat(s, d, [{"kind": "ogre"}])
    asked, landed = [], []
    was = actions.ask_roll, actions.on_dice
    actions.ask_roll = lambda label, stakes, sides=None: asked.append((label, sides)) or True
    actions.on_dice = landed.append
    try:
        _, events = gm_tools.dispatch(s, d, "player_cast", {"spell": "magic missile", "targets": ["Ogre"]})
    finally:
        actions.ask_roll, actions.on_dice = was
    darts = [e.text for e in events if "Dart" in e.text]
    assert asked == [("Magic Missile · 1d4+1 + 1d4+1 + 1d4+1", [4, 4, 4])]  # (one Ctrl+R for all three)
    assert len(landed) == 1 and [n for n, _ in landed[0]] == [4, 4, 4] and len(darts) == 3  # (each still its own)

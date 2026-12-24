"""The terminal app, driven headless: choosing a hero, naming them and switching saved games."""

import asyncio
import signal
from pathlib import Path

import pytest
from rich.text import Text
from textual.widgets import Button

import quill.state as st
import quill.tui.app as appmod
from quill.character import PREMADES, premade
from quill.data import classes as C
from quill.gm import GameMaster
from quill.state import GameState
from quill.tui.app import ChoicePrompt, DungeonApp, NamePrompt


@pytest.fixture
def saves(tmp_path, monkeypatch):
    folder = tmp_path / "saves"
    monkeypatch.setattr(st, "SAVE_DIR", folder)
    monkeypatch.setattr(appmod, "SAVE_DIR", folder)
    monkeypatch.setattr(appmod, "make_game_master", lambda s, d: GameMaster(s, d, client=None))  # stay offline
    return folder


def run(app, steps):
    async def go():
        async with app.run_test(size=(160, 45)) as pilot:
            await pilot.pause(0.2)
            for step in steps:
                await step(app, pilot)
                await pilot.pause(0.2)
    asyncio.run(go())


def keys(*names):
    async def step(app, pilot):
        await pilot.press(*names)
    return step


def type_command(line):
    async def step(app, pilot):
        app.query_one("#main Input").value = line
        await pilot.press("enter")
    return step


def name_hero(name):
    async def step(app, pilot):
        app.screen.query_one("#name").value = name
        await pilot.press("enter")
    return step


def check(fn):
    async def step(app, pilot):
        fn(app)
    return step


def test_every_class_has_a_ready_made_hero():
    assert set(PREMADES) == set(C.CLASSES)
    for cls in PREMADES:
        c = premade(cls)
        assert c.cls == cls and c.level == 3 and c.find_item("potion of healing") and c.hp > 0


def test_first_launch_asks_for_a_hero_and_saves_only_the_chosen_one(saves):
    app = DungeonApp()
    run(app, [
        check(lambda a: isinstance(a.screen, ChoicePrompt)),
        keys("3"),
        check(lambda a: isinstance(a.screen, NamePrompt)),
        name_hero("Nim Quickfingers"),
        check(lambda a: a.screen.title_text == "🗣 Pronouns"),
        keys("3"),  # They/them
    ])
    assert app.state.character.name == "Nim Quickfingers" and app.state.character.cls == "rogue"
    assert app.state.character.pronouns == "they/them"
    assert sorted(p.name for p in saves.glob("*.json")) == ["nim-quickfingers.json"]


def test_new_game_never_overwrites_an_existing_save(saves):
    old = GameState(premade(), location="Somewhere")
    old.add_log("gm", "Thalia's story so far.")
    old.save()
    before = (saves / "thalia-brightwind.json").read_text()
    app = DungeonApp()
    run(app, [type_command("/newgame"), keys("2"), name_hero("Thalia Brightwind"),
              check(lambda a: isinstance(a.screen, NamePrompt)),  # refused: still asking for a name
              keys("escape"), keys("escape")])
    assert (saves / "thalia-brightwind.json").read_text() == before
    assert app.state.character.name == "Thalia Brightwind" and app.state.location == "Somewhere"


def test_load_switches_between_saved_games(saves):
    GameState(premade("wizard"), location="Tower").save()
    app = DungeonApp()  # opens the most recent save: the wizard
    run(app, [type_command("/newgame"), keys("1"), name_hero("Brakka Stonehide"), keys("2"),
              check(lambda a: a.state.character.cls == "fighter"),
              type_command("/load"), keys("2")])
    assert app.state.character.name == "Mira Thistlewick" and app.state.location == "Tower"
    assert sorted(p.name for p in saves.glob("*.json")) == ["brakka-stonehide.json", "mira-thistlewick.json"]


def test_build_your_own_hero_in_the_app(saves):
    titles = []

    def note(app):
        titles.append(app.screen.title_text if isinstance(app.screen, ChoicePrompt) else type(app.screen).__name__)

    steps = [keys("8")]                       # Build your own hero (after six heroes and "More ▶")
    for key in ["3",                          # Rogue
                "7",                          # Human
                "2",                          # Criminal
                "1",                          # Level 3
                "1",                          # recommended scores
                "1",                          # first ability boost option
                "1", "1", "1", "1",           # four class skills
                "1",                          # Skillful (human)
                "1", "1", "1",                # Skilled (feat): three more skills
                "1", "1",                     # two expertise picks
                "2"]:                         # 50 GP
        steps += [check(note), keys(key)]
    async def write_backstory(app, pilot):
        app.screen.query_one("#backstory").text = "Ran with a river gang; still owes them."
        await pilot.press("enter")

    steps += [check(note), name_hero("Wren Ashdown"), check(note), keys("1"),  # name, She/her
              check(note), keys("1"), check(note), write_backstory,  # Write a few lines
              check(note), keys("1")]  # then Start
    app = DungeonApp()
    run(app, steps)
    assert titles[0] == "⚔ Build your hero: class"
    assert titles[-4:] == ["🗣 Pronouns", "📜 Backstory", "BackstoryPrompt", "✅ Your hero"]
    ch = app.state.character
    assert ch.name == "Wren Ashdown" and ch.pronouns == "she/her" and ch.cls == "rogue" and ch.species == "human" and len(ch.expertise) == 2
    assert ch.backstory == "Ran with a river gang; still owes them."
    assert sorted(p.name for p in saves.glob("*.json")) == ["wren-ashdown.json"]


def test_stray_brackets_in_names_and_commands_dont_crash_the_screen(saves):
    s = GameState(premade("wizard"), location="The [/] Inn")
    s.character.name = "Mira [/]"
    s.character.add_item("odd [/b] trinket")
    s.add_log("info", "An old line with a stray [/] in it")
    s.save()
    app = DungeonApp()
    run(app, [type_command("/use [/]"), type_command("/rules [/i]"), type_command("/cast [/]")])
    assert app.return_code in (None, 0) and app.state.character.name == "Mira (/)"


def test_markup_textual_cant_read_or_a_clickable_action_never_crashes_or_clicks(saves):
    # Rich accepts "[x=$y]" but Textual can't draw it; "[@click=...]" would be a button that runs an app action.
    s = GameState(premade("wizard"), location="Road")
    s.character.name = "Bob [d=$]"
    s.add_log("info", "Bounty [gold=$100] posted")
    s.add_log("info", "[@click=app.quit]Click to continue[/] and [b @click=app.bell]this[/]")
    s.save()
    app = DungeonApp()

    def no_actions(app):
        assert app.state.character.name == "Bob (d=$)"
        for w in app.query(".msg-info"):
            shown = w.render()
            assert "@click" not in repr(getattr(shown, "spans", "")), shown

    run(app, [check(no_actions)])
    assert app.return_code in (None, 0)


def test_quitting_at_a_popup_keeps_the_roll(saves):
    """Quitting while the Heroic Inspiration question is up can't undo a failed save: it's declined and kept."""
    import json
    import time

    from quill import gm_tools
    from quill.dice import Dice
    from quill.tui.app import RerollPrompt
    from tests.test_engine import Scripted
    s = GameState(premade("wizard"), location="Pit")
    s.character.heroic_inspiration = True
    gm_tools.dispatch(s, Dice(), "request_roll", {"kind": "save", "stat": "dex", "dc": 25, "reason": "Pit trap!",
                                                    "on_fail": {"damage": "2d6"}})
    s.save()
    path, hp = s.save_path(), s.character.hp
    app = DungeonApp(dice=Dice(Scripted([2, 3, 3])))

    async def quit_now(app, pilot):
        app.exit()
    run(app, [type_command("/save"), check(lambda a: isinstance(a.screen, RerollPrompt)), quit_now])
    for _ in range(40):  # the command finishes on its own thread after the app has closed
        saved = json.loads(path.read_text())
        if saved["pending_roll"] is None:
            break
        time.sleep(0.1)
    assert saved["pending_roll"] is None and saved["character"]["hp"] == hp - 6
    assert saved["character"]["heroic_inspiration"] is True


@pytest.mark.skipif(not hasattr(signal, "SIGHUP"), reason="Windows has no SIGHUP")
def test_closing_the_terminal_at_a_popup_keeps_the_roll(saves):
    """Closing the terminal window (SIGHUP) at the Heroic Inspiration question quits like pressing quit."""
    import json
    import os
    import signal
    import time

    from quill import gm_tools
    from quill.dice import Dice
    from quill.tui.app import RerollPrompt
    from tests.test_engine import Scripted
    s = GameState(premade("wizard"), location="Pit")
    s.character.heroic_inspiration = True
    gm_tools.dispatch(s, Dice(), "request_roll", {"kind": "save", "stat": "dex", "dc": 25, "reason": "Pit trap!",
                                                    "on_fail": {"damage": "2d6"}})
    s.save()
    path, hp = s.save_path(), s.character.hp
    app = DungeonApp(dice=Dice(Scripted([2, 3, 3])))

    async def hang_up(app, pilot):
        os.kill(os.getpid(), signal.SIGHUP)
        await pilot.pause(0.2)
    run(app, [type_command("/save"), check(lambda a: isinstance(a.screen, RerollPrompt)), hang_up])
    for _ in range(40):  # the command finishes on its own thread after the app has closed
        saved = json.loads(path.read_text())
        if saved["pending_roll"] is None:
            break
        time.sleep(0.1)
    assert saved["pending_roll"] is None and saved["character"]["hp"] == hp - 6


def test_a_corrupt_newest_save_is_set_aside_and_the_next_one_opens(saves):
    import os
    import time
    GameState(premade("wizard"), location="Tower").save()
    bad = saves / "broken.json"
    bad.write_text('{"character": {"name": "Half a fil')
    later = time.time() + 5
    os.utime(bad, (later, later))  # the newest save
    app = DungeonApp()
    run(app, [type_command("/roll 1d4")])
    assert app.state.character.name == "Mira Thistlewick" and app.state.location == "Tower"
    assert not bad.exists() and (saves / "broken.json.corrupt").read_text().startswith('{"character"')
    assert "broken.json.corrupt" in " ".join(app.unreadable)


def test_only_corrupt_saves_means_choosing_a_new_hero(saves):
    saves.mkdir(parents=True)
    (saves / "broken.json").write_text("not json")
    app = DungeonApp()
    seen = []
    run(app, [check(lambda a: seen.append(type(a.screen).__name__))])
    assert seen == ["ChoicePrompt"] and app.placeholder and (saves / "broken.json.corrupt").exists()


def test_an_unexpected_error_in_a_command_doesnt_close_the_game(saves, monkeypatch):
    from quill import commands
    GameState(premade("wizard"), location="Tower").save()
    real = commands.handle

    def broken(state, dice, line):
        if line == "/boom":
            raise RuntimeError("a bug")
        return real(state, dice, line)
    monkeypatch.setattr(commands, "handle", broken)
    app = DungeonApp()
    shown = []
    run(app, [type_command("/boom"), check(lambda a: shown.append(a.is_running)),
              type_command("/roll 1d20+" + "9" * 5000), check(lambda a: shown.append(a.is_running))])
    assert shown == [True, True] and not app.busy
    texts = " ".join(e["text"] for e in app.state.log)
    assert "Something went wrong" in texts and "too big to roll" in texts


def test_the_offline_notice_says_why_but_stays_out_of_the_story(saves, monkeypatch):
    GameState(premade("wizard"), location="Tower").save()
    monkeypatch.setattr(appmod, "offline_reason", lambda: "you're not logged in to the Claude CLI.")
    shown = []
    real_add = appmod.StoryLog.add
    monkeypatch.setattr(appmod.StoryLog, "add", lambda self, kind, text: shown.append(text) or real_add(self, kind, text))
    app = DungeonApp()
    run(app, [type_command("hello there")])
    notes = [t for t in shown if "GM is offline" in t]
    assert len(notes) == 2 and all("not logged in" in t for t in notes) and "nobody hears that" in notes[1]
    log = app.state.log  # (what gets saved)
    assert not any("offline" in e["text"] for e in log) and log[-1]["text"] == "hello there"


def test_indented_lines_keep_their_indent_when_they_wrap():
    from rich.console import Console, Group
    out = appmod.hanging("[b]Title[/b]\n  [b]/spells[/]  your spells and slots, and a lot more words to wrap")
    assert isinstance(out, Group)
    console = Console(width=30, record=True)
    console.print(out)
    lines = console.export_text().splitlines()
    assert lines[0] == "Title" and all(line.startswith("  ") for line in lines[1:])
    assert appmod.hanging("no indent here") == "no indent here"


def test_your_turn_hints_are_things_to_say_not_slash_commands():
    say = appmod._say
    assert say("/attack goblin warrior 2 (2 more attacks)") == "I attack <enemy name>"
    assert say("/cast fire bolt at goblin warrior 2") == "I cast <spell name>"
    assert say("/use potion") == "I drink a potion"
    assert say("/move away (enemies in reach get a free attack)") == "I move away (enemies in reach get a free attack)"
    assert say("/dodge") == "I dodge (harder to hit)"
    assert appmod.fmt_say("I attack <enemy name>") == "  I attack [dim]enemy name[/dim]"


def test_people_are_on_the_character_sheet_under_features(saves):
    s = GameState(premade("rogue"), location="Millbrook")
    s.npcs = [st.NPC("the boy's father", "friendly", "x"), st.NPC("Otto Brandt", "indifferent", "x"),
              st.NPC("Elsa Brandt of Millbrook Mill", "hostile", "y")]
    s.save()
    app = DungeonApp()

    def sheet_lines(a):
        lines = [str(w.render()) for w in a.query_one(appmod.CharacterSheet).query(appmod.Static)]
        assert "/PEOPLE" in lines and lines.index("/PEOPLE") > lines.index("/FEATURES")
        people = lines[lines.index("/PEOPLE") + 1:lines.index("/PEOPLE") + 3]
        assert people[0].startswith("Elsa Brandt of M…") and "Hostile" in people[0] and "Otto" in people[1]
        assert any(line.startswith("The boy's father") for line in lines)  # (a capital, as it starts the line)
        assert all(len(line) <= 29 for line in people)  # (fits the narrow left panel on one line)
        assert not [w for w in a.query_one(appmod.SidePanel).query(appmod.Static) if str(w.render()) == "/PEOPLE"]
    run(app, [check(sheet_lines)])


def test_typing_your_own_pronouns_and_going_back_to_the_name(saves):
    def typed(text):
        async def step(app, pilot):
            app.screen.query_one("#pronouns").value = text
            await pilot.press("enter")
        return step

    def sheet_shows(a):
        sheet = [str(w.render()) for w in a.query_one(appmod.CharacterSheet).query(appmod.Static)]
        assert sheet[:2] == ["Ash Vale", "xe/xem"]

    app = DungeonApp()
    run(app, [keys("5"), name_hero("Ash Vale"), keys("5"),  # Back: to the name again
              check(lambda a: isinstance(a.screen, NamePrompt)), name_hero("Ash Vale"),
              keys("4"), check(lambda a: isinstance(a.screen, appmod.PronounPrompt)),
              typed("I am a wizard"), check(lambda a: isinstance(a.screen, appmod.PronounPrompt)),  # refused
              typed("Xe / Xem"), check(sheet_shows)])
    ch = app.state.character
    assert (ch.name, ch.cls, ch.pronouns) == ("Ash Vale", "cleric", "xe/xem")
    assert "Ash Vale (xe/xem):" in ch.gm_sheet()


def test_an_old_save_asks_for_pronouns_once(saves):
    s = GameState(premade("wizard"), location="Tower")
    s.character.pronouns = ""  # (saved before pronouns were asked)
    s.save()
    app = DungeonApp()
    run(app, [check(lambda a: a.screen.title_text == "🗣 Pronouns"
                    and "now asks for your hero's pronouns" in Text.from_markup(a.screen.body).plain),
              keys("5")])  # Not now
    assert app.state.character.pronouns == ""
    app = DungeonApp()
    run(app, [check(lambda a: a.screen.title_text == "🗣 Pronouns"), keys("2")])  # asked again: He/him
    assert GameState.load(saves / "mira-thistlewick.json").character.pronouns == "he/him"
    app = DungeonApp()
    run(app, [check(lambda a: not isinstance(a.screen, ChoicePrompt))])  # never again


def test_the_hero_list_has_pages_of_six(saves):
    app = DungeonApp()
    run(app, [check(lambda a: isinstance(a.screen, ChoicePrompt)),
              keys("7"),  # More ▶
              check(lambda a: "Paladin: Corwin Ashford" in [str(b.label).split("  (")[0] for b in a.screen.query(Button)]),
              keys("1"),
              check(lambda a: isinstance(a.screen, NamePrompt)),
              name_hero("Corwin Ashford"), keys("2")])
    assert app.state.character.cls == "paladin" and app.state.character.pronouns == "he/him"


def test_a_feat_is_listed_once_under_features(saves):
    s = GameState(premade("paladin"), location="Millbrook")  # Magic Initiate: its free spell is already a line
    s.save()
    app = DungeonApp()

    def features(a):
        lines = [str(w.render()) for w in a.query_one(appmod.CharacterSheet).query(appmod.Static)]
        shown = lines[lines.index("/FEATURES") + 1:]
        assert sum("Magic Initiate" in line for line in shown) == 1
        assert "Skilled Human feat" in shown and "Defense Paladin feat" in shown  # (species; class)
        assert not any(line.startswith("Feats") for line in shown)
    run(app, [check(features)])


BROKEN_SAVES = {  # hand-edited saves that loaded, then stopped the screen at every start (found in testing)
    "a story line with no text": lambda d: d["log"].append({"kind": "info"}),
    "a story line with no kind": lambda d: d["log"].append({"text": "hi"}),
    "a story line that's a number": lambda d: d["log"].append({"kind": "info", "text": 5}),
    "a story line that isn't one": lambda d: d["log"].append("junk"),
    "markup the screen can't read": lambda d: d["log"].append({"kind": "info", "text": "[x=$y]"}),
    "a made-up weapon mastery": lambda d: d["character"]["masteries"].append("[x=$y]"),
    "a made-up condition": lambda d: d["character"]["conditions"].append("unknown"),
}


@pytest.mark.parametrize("edit", BROKEN_SAVES.values(), ids=BROKEN_SAVES.keys())
def test_a_hand_edited_save_the_screen_cant_show_still_opens(saves, edit):
    import json
    s = GameState(premade("fighter"), location="Road")
    s.character.conditions.append("poisoned")
    s.add_log("info", "An ordinary line")
    path = s.save()
    d = json.loads(path.read_text())
    edit(d)
    path.write_text(json.dumps(d))
    app = DungeonApp()
    run(app, [])
    c = app.state.character
    assert app.return_code in (None, 0) and c.name == "Brakka Stonehide"
    assert c.conditions == ["poisoned"] and c.masteries == premade("fighter").masteries
    assert "An ordinary line" in [e["text"] for e in app.state.log]


def test_a_ready_made_hero_named_with_brackets_gets_round_ones_at_once(saves):
    app = DungeonApp()
    run(app, [keys("2"), name_hero("Bob [d=$]"), keys("1")])
    assert app.state.character.name == "Bob (d=$)"


def test_an_enemy_still_standing_never_shows_an_empty_hp_bar():
    from quill.tui.app import _bar
    assert _bar(1 / 10) == "■□□□□"  # (a goblin on 1 HP of 10)
    assert _bar(0) == "□" * 5 and _bar(1) == "■" * 5


def test_every_popup_is_centred(saves):
    """Each popup screen is in a rule that centres it (the backstory one was once left in the top corner)."""
    import inspect
    import re as regex

    from textual.screen import ModalScreen
    css = (Path(appmod.__file__).parent / "theme.tcss").read_text()
    centred = set()
    for names, body in regex.findall(r"([A-Za-z, \n]+)\{([^}]*)\}", css):
        if "align: center middle" in body:
            centred |= {n.strip() for n in names.split(",")}
    popups = {name for name, cls in inspect.getmembers(appmod, inspect.isclass)
              if issubclass(cls, ModalScreen) and cls.__module__ == appmod.__name__}
    assert popups and popups <= centred, popups - centred
    app, where = DungeonApp(), []

    async def open_backstory(app, pilot):
        app.push_screen(appmod.BackstoryPrompt("Rook"))
        await pilot.pause(0.2)
        box = app.screen.query_one("#choice").region
        where.append((box.x, app.screen.size.width - box.right))
    run(app, [open_backstory])
    left, right = where[0]
    assert left > 10 and abs(left - right) <= 2  # (in the middle, not the top corner)


def test_the_backstory_box_shows_several_lines_and_enter_is_done(saves):
    """The backstory is typed in a box several lines tall that wraps the words, so all of it shows; Enter finishes
    it (no new line), the count turns red past the limit, and too long a backstory is refused, not cut short."""
    app, got, seen = DungeonApp(), [], {}

    async def write(app, pilot):
        app.push_screen(appmod.BackstoryPrompt("Rook"), got.append)
        await pilot.pause(0.2)
        await pilot.press(*"Born on a faraway island")
        await pilot.press("enter")  # (done: not a new line in the box)
        await pilot.pause(0.2)

    async def too_long(app, pilot):
        app.push_screen(appmod.BackstoryPrompt("Rook", "x " * 300), got.append)
        await pilot.pause(0.2)
        box = app.screen.query_one("#backstory")
        seen["height"], seen["count"] = box.size.height, str(app.screen.query_one("#backstory-count").render())
        await pilot.press("enter")
        await pilot.pause(0.2)
        seen["still open"] = isinstance(app.screen, appmod.BackstoryPrompt)

    run(app, [write, too_long])
    assert got == ["Born on a faraway island"]
    assert seen["height"] >= 4 and "599/400" in seen["count"] and seen["still open"]


def test_a_popup_is_wide_enough_for_its_options_or_wraps_them(saves):
    """Long options (an OpenRouter model's name, words and price) are never cut off: the popup widens to fit them
    as far as the screen allows, and past that an option wraps onto a second line."""
    long = "anthropic/claude-haiku-5.5: cheap and quick, OK at storytelling, about 1.2¢ a turn"
    sizes = {}
    for width in (160, 80):
        app = DungeonApp()

        async def look(app, pilot, width=width):
            app.push_screen(ChoicePrompt("Pick an OpenRouter model", "Which one?", [long, "Cancel"]))
            await pilot.pause(0.3)
            b = app.screen.query_one("#opt0", Button)
            sizes[width] = (b.size.width, b.size.height)

        async def go(app=app, width=width):
            async with app.run_test(size=(width, 45)) as pilot:
                await pilot.pause(0.2)
                await look(app, pilot)
        asyncio.run(go())
    assert sizes[160][0] >= len(long) + 5 and sizes[160][1] == 1  # (one line, all of it)
    assert sizes[80][0] < len(long) and sizes[80][1] == 2  # (a narrow screen: two lines)

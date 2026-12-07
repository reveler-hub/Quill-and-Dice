"""/ideas: the GM suggests a few things to do (suggest_ideas), shown under the story; and the bar of quick commands
under the story, with /inventory, /skills and /features."""

from rich.text import Text

import quill.tui.app as appmod
from quill import combat, commands, gm, gm_tools
from quill.character import PREMADES, premade
from quill.state import GameState
from tests.test_tactics import Recording
from tests.test_tui import (  # noqa: F401 - saves is a fixture
    check,
    run,
    saves,
    type_command,
)


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def game():
    return GameState(premade("warlock"), location="Millbrook")


def test_ideas_asks_the_gm_apart_from_the_story(monkeypatch):
    s = game()
    monkeypatch.setattr(commands, "gm_online", True)
    out = commands.handle(s, Recording(), "/ideas")
    assert out.ask_gm == commands.IDEAS_ASK and not out.narrate and "Asking the GM" in plain(out.events)
    monkeypatch.setattr(commands, "gm_online", False)
    out = commands.handle(s, Recording(), "/ideas")
    assert out.ask_gm is None and "isn't connected" in plain(out.events)


def test_the_gm_shows_two_or_three_short_ideas():
    s = game()
    summary, events = gm_tools.dispatch(s, Recording(), "suggest_ideas", {"ideas": [
        "Ask who's been drawing the [b]chalk[/b] marks", "  Go up the hill\nto the bell tower ",
        "Go up the hill to the bell tower", "Ask the farmers what they've seen", "A fourth one"]})
    text = plain(events)
    assert "Write nothing more" in summary
    assert "• Ask who's been drawing the [b]chalk[/b] marks" in text and text.count("•") == 3  # (escaped; no repeat)
    assert "Go up the hill to the bell tower" in text and "A fourth one" not in text
    summary, events = gm_tools.dispatch(s, Recording(), "suggest_ideas", {"ideas": ["  "]})
    assert summary.startswith("error") and "came through empty" in plain(events)


def test_the_gm_is_told_when_to_suggest_ideas():
    assert "suggest_ideas" in gm.SYSTEM_PROMPT and "(The player asks for ideas" in gm.SYSTEM_PROMPT
    assert any(t["name"] == "suggest_ideas" for t in gm_tools.TOOLS)


def test_inventory_skills_and_features():
    s = game()
    d = Recording()
    text = plain(commands.handle(s, d, "/inventory").events)
    assert "Malric Ashgrave's inventory" in text and "Sickle (equipped)" in text and "15 gp" in text
    assert "Potion of Healing   Drink for 2d4+2 HP (a bonus action, /use it)" in text
    assert "Flask of Oil ×10    Throw it at a foe" in text
    text = plain(commands.handle(s, d, "/skills").events)
    assert "● Deception        +5  CHA" in text and "  Athletics        -1  STR" in text
    assert "● Insight          +2  WIS  Passive 12" in text and "  Perception       +0  WIS  Passive 10" in text
    assert "Investigation    +1  INT  Passive 11" in text and "Stealth          +2  DEX  Passive" not in text
    assert "Passive: Your score for noticing things without rolling" in text and "/check skill name rolls one" in text and "10 +" not in text
    assert plain(commands.handle(s, d, "/features").events) == plain(commands.handle(s, d, "/feature").events)
    s.pending_roll = {"kind": "check", "stat": "perception", "dc": 12}
    assert "inventory" in plain(commands.handle(s, d, "/inventory").events)  # (allowed while a roll waits)


def test_the_quick_bar_outside_and_inside_a_fight(saves):  # noqa: F811
    def bar(a):
        return Text.from_markup(str(a.query_one("#quick").render())).plain

    s = game()
    s.save()
    app = appmod.DungeonApp()
    run(app, [check(lambda a: bar(a) == "Quick: /ideas  /help  /rules  /rest short or long  /people  /inventory")])
    combat.start_combat(s, Recording(20, 1), [{"kind": "bandit"}])
    s.save()
    app = appmod.DungeonApp()
    run(app, [check(lambda a: bar(a) == "Quick: /ideas  /help combat  /spells  /rules  /skills  /features"),
              type_command("/ideas"),
              check(lambda a: "isn't connected" in Text.from_markup(str(list(a.query(appmod.StoryLog).first()
                                                                             .children)[-1].render())).plain)])


class IdeasGM:
    """A connected GM that answers /ideas with ideas and a stray sentence (the app keeps only the ideas)."""
    online, started, label, backend, moved_from = True, True, "Test GM", "api", None
    asked: list = []  # noqa: RUF012 - (what it was asked, for the test to read)

    def __init__(self, state, dice):
        self.state, self.dice = state, dice

    def cost(self):
        return None

    def close(self):
        pass

    def turn(self, text, mechanics=None, on_text=None, on_events=None, on_text_start=None):
        from quill.gm import TurnResult
        IdeasGM.asked.append((text, mechanics))
        _, events = gm_tools.dispatch(self.state, self.dice, "suggest_ideas",
                                      {"ideas": ["Ask the innkeeper about the bells", "Climb to the temple"]})
        on_events(events)
        on_text("A few ideas are under the story.")
        return TurnResult(text="A few ideas are under the story.", events=events)


def test_ideas_in_the_app_show_only_the_ideas_and_keep_a_turns_results(saves, monkeypatch):  # noqa: F811
    monkeypatch.setattr(appmod, "make_game_master", IdeasGM)
    IdeasGM.asked = []
    s = game()
    s.save()
    app = appmod.DungeonApp()

    def story(a):
        return [Text.from_markup(e["text"]).plain for e in a.state.log]

    def shown(a):
        assert len(a.query_one(appmod.StoryLog).children) == len(a.state.log)  # (what's kept is what's shown)
        assert any("• Ask the innkeeper about the bells" in t for t in story(a))
        assert not any("under the story" in t for t in story(a)) and not a.quiet_turn
        assert IdeasGM.asked == [(commands.IDEAS_ASK, [])] and a.held_mechanics == ["PC attacked"]

    async def held(app, pilot):
        app.held_mechanics = ["PC attacked"]  # (a fight's results waiting for the end of the turn)

    run(app, [held, type_command("/ideas"), check(shown)])


def test_inventory_says_what_each_thing_is():
    from quill.data import equipment as E
    s = GameState(premade("fighter"), location="Millbrook")
    text = plain(commands.handle(s, Recording(), "/inventory").events)
    assert "Chain Mail (equipped)  Heavy armor: AC 16; noisy (Disadvantage on Stealth)" in text
    assert "Greatsword (equipped)  Weapon: 2d6 slashing damage; heavy, needs both hands" in text
    assert "Rope                   50 feet of hempen rope" in text  # (the notes line up)
    assert E.describe("dagger") == "Weapon: 1d4 piercing damage; uses STR or DEX, light (one in each hand), can be thrown"
    assert E.describe("longsword +1") == "+1 magic weapon: 1d8 slashing damage; 1d10 with both hands"
    assert E.describe("shield +1") == "+3 AC while you carry it"
    assert E.describe("holy water") == "Throw it at a fiend or undead: 2d8 radiant (/throw it)"
    assert E.describe("spell scroll (fireball)") == "Read it to cast Fireball once; it crumbles after"
    assert E.describe("potion of healing") == "Drink for 2d4+2 HP (a bonus action, /use it)"
    assert E.describe("a strange idol") == ""  # (something the GM made up: no note, rather than a wrong one)


def test_every_item_a_hero_can_start_with_has_a_note():
    from quill.data import classes as C
    from quill.data import equipment as E
    from quill.data import origins as O
    items = {n for c in C.CLASSES.values() for n, _ in c["kit"]["items"]}
    items |= {n for b in O.BACKGROUNDS.values() for n, _ in b.get("kit", [])}
    items |= {n for cls in PREMADES for n in (i.name for i in premade(cls).inventory)}
    assert [n for n in sorted(items) if not E.describe(n)] == []

"""Text from the GM, a save or the player is never read as screen markup: it can't crash the screen ("[x=$y]",
which Rich accepts but Textual can't draw) or become a clickable action ("[@click=app.quit]")."""

from textual.markup import to_content

from quill import gm_tools
from quill.character import premade
from quill.dice import Dice
from quill.events import unbracketed
from quill.state import NPC, GameState
from quill.tui.app import safe_markup


def test_safe_markup_keeps_the_games_own_markup():
    assert safe_markup("[b]Thalia[/b] hits") == "[b]Thalia[/b] hits"


def test_safe_markup_shows_what_textual_cant_draw_as_typed():
    for text in ("Bounty [gold=$100]", "[x=$y]", "a stray [/] here"):
        assert to_content(safe_markup(text)).plain == text


def test_safe_markup_never_makes_a_clickable_action():
    for text in ("[@click=app.quit]Click me[/]", "[b @click=app.bell]x[/]", "[on red @click=app.screenshot('a','/')]y"):
        shown = to_content(safe_markup(text))
        assert not any("@" in str(span.style) for span in shown.spans), text


def test_unbracketed_reaches_into_lists_and_dicts():
    assert unbracketed({"name": "[@click=app.quit]Bran", "list": ["a[b]", 3], "n": 2}) == \
        {"name": "(@click=app.quit)Bran", "list": ["a(b)", 3], "n": 2}


def test_names_and_titles_from_the_gm_never_carry_markup():
    s, d = GameState(premade(), location="Road"), Dice()
    gm_tools.dispatch(s, d, "update_quest", {"title": "Bounty [gold=$100]", "status": "active"})
    s.npcs.append(NPC("[@click=app.quit]Brannoc[/]"))  # (met first: only people on the list join)
    gm_tools.dispatch(s, d, "companion", {"action": "join", "name": "[@click=app.quit]Brannoc[/]", "kind": "tough"})
    gm_tools.dispatch(s, d, "meet_person", {"from_player": False, "name": "Ash [x=$y]", "pronouns": "they/them", "already_described": True})
    assert s.quests[0].title == "Bounty (gold=$100)"
    assert s.companions[0].name == "(@click=app.quit)Brannoc(/)"
    assert s.npcs[-1].name == "Ash (x=$y)"


def test_a_hero_name_with_brackets_is_made_safe_on_load(tmp_path):
    s = GameState(premade(), location="Road")
    s.character.name = "Bob [d=$]"
    assert GameState.load(s.save(tmp_path / "save.json")).character.name == "Bob (d=$)"


def test_a_negative_day_in_a_save_is_day_one(tmp_path):
    s = GameState(premade(), location="Road")
    d = s.to_dict()
    d["day"] = -5
    assert GameState.from_dict(d).day == 1

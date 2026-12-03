"""The API key, asked for in the game: kept in its own private file (never in settings.toml, the story, the save
or anything sent to the GM), used by the GM, and replaced or removed with /apikey."""

import json
import stat
import sys

import pytest

import quill.tui.app as app_mod
from quill import commands, settings
from quill import gm as gm_mod
from quill.character import premade
from quill.dice import Dice
from quill.gm import GameMaster, TurnResult, api_key_source, make_game_master
from quill.state import GameState
from quill.tui.app import DungeonApp, KeyPrompt
from tests.test_tui import check, run, type_command

KEY = "sk-ant-api03-test-0123456789abcdefWXYZ"


def test_the_key_has_its_own_private_file_next_to_the_settings():
    assert settings.saved_key() is None and api_key_source() is None
    path = settings.save_key(f"  {KEY}\n")
    assert path.parent == settings.FILE.parent and path.name == "api-key" and path != settings.FILE
    assert settings.saved_key() == KEY and api_key_source() == "file"
    if sys.platform != "win32":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600  # only the player's account can read it
        path.chmod(0o644)
        settings.save_key(KEY)  # (an older, more open file is closed again)
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert settings.forget_key() and settings.saved_key() is None and not settings.forget_key()


def test_only_something_that_looks_like_a_key_is_taken():
    for wrong in ("", "hello", "sk-ant-short", "my key is sk-ant-0123456789abcdefghij", "sk-proj-0123456789abcdefghij"):
        assert not settings.looks_like_key(wrong), wrong
    assert settings.looks_like_key(KEY)
    settings.key_file().parent.mkdir(parents=True, exist_ok=True)
    settings.key_file().write_text("not a key\n")
    assert settings.saved_key() is None  # (a hand-edited file with junk in it: as if there were none)


def test_the_gm_uses_the_saved_key_and_an_environment_key_wins(monkeypatch):
    made = []
    monkeypatch.setattr("anthropic.Anthropic", lambda **k: made.append(k) or object())
    settings.save_key(KEY)
    gm = make_game_master(GameState(premade()), Dice())
    assert gm.backend == "api" and gm.online and made == [{"api_key": KEY}]
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-from-the-environment-0123456789")
    assert api_key_source() == "env"
    GameMaster(GameState(premade()), Dice())
    assert made[-1] == {}  # (the library reads ANTHROPIC_API_KEY itself)


def test_offline_messages_point_to_apikey(monkeypatch):
    from quill import gm_cli
    monkeypatch.setattr(gm_cli, "_cli_path", lambda: "/usr/bin/claude")
    monkeypatch.setattr(gm_cli, "claude_installed", lambda: True)
    assert "Add an API key with /apikey" in gm_mod.offline_reason()
    monkeypatch.setattr(gm_cli, "_cli_path", lambda: None)
    assert "/apikey" in gm_mod.offline_reason()
    assert "/apikey" in GameMaster(GameState(premade()), Dice()).turn("hi").error
    monkeypatch.setattr(gm_cli, "cli_available", lambda: True)  # logged in to the Claude CLI, but the API was chosen
    monkeypatch.setenv("QUILL_BACKEND", "api")
    assert "set to use an API key" in gm_mod.offline_reason() and "internet" not in gm_mod.offline_reason()


class FreshGM:
    """Stands in for the GM once a key is saved: online, and notes the opening it was asked for."""
    online, started, label = True, False, "Test GM"

    def __init__(self):
        self.openings = 0

    def opening(self, **callbacks):
        self.openings += 1
        self.started = True
        return TurnResult(text="The road stretches ahead.")

    def cost(self):
        return None

    def close(self):
        pass


@pytest.fixture
def first_start(monkeypatch):
    """The game's first start: offline (no key, no Claude CLI login), and connected once a key is saved."""
    fresh = FreshGM()
    monkeypatch.setattr(app_mod, "make_game_master",
                        lambda s, d: fresh if settings.saved_key() else GameMaster(s, d, client=None))
    state = GameState(premade(), location="Road")
    state.add_log("gm", "The tower is quiet.")
    state.save()
    return fresh


def _type_key(text):
    async def step(app, pilot):
        app.screen.query_one("#key").value = text
        await pilot.press("enter")
    return step


def test_the_first_start_asks_for_the_key_and_connects_the_gm(first_start):
    app = DungeonApp(settings_made=True)
    seen = []
    run(app, [check(lambda a: seen.append(type(a.screen).__name__)),
              _type_key("my key is in my email"),  # (the wrong thing pasted)
              check(lambda a: seen.append(str(a.screen.query_one("#key-problem").render()))),
              _type_key(KEY),
              check(lambda a: seen.append(type(a.screen).__name__))])
    assert seen[0] == "KeyPrompt" and "doesn't look like a Claude API key" in seen[1] and seen[2] != "KeyPrompt"
    assert settings.saved_key() == KEY and first_start.openings == 1  # connected, and the story begins
    save = app.state.save().read_text()
    assert KEY not in save and KEY[-12:] not in json.dumps(app.state.log)  # not in the save or the story
    assert not settings.FILE.exists() or KEY not in settings.FILE.read_text()  # nor in settings.toml


def test_not_now_leaves_it_and_apikey_asks_again_later(first_start):
    app = DungeonApp(settings_made=True)
    run(app, [lambda a, p: p.press("escape")])  # Not now
    assert settings.saved_key() is None and first_start.openings == 0
    app = DungeonApp()  # (a later start: no popup by itself)
    seen = []
    run(app, [check(lambda a: seen.append(isinstance(a.screen, KeyPrompt))), type_command("/apikey"),
              check(lambda a: seen.append(isinstance(a.screen, KeyPrompt))), _type_key(KEY)])
    assert seen == [False, True] and settings.saved_key() == KEY and first_start.openings == 1


def test_no_popup_when_claude_code_is_there_or_chosen(first_start, monkeypatch):
    from quill import gm_cli
    monkeypatch.setattr(gm_cli, "cli_available", lambda: True)  # logged in to the Claude CLI
    assert not app_mod.needs_a_key()
    monkeypatch.setattr(gm_cli, "cli_available", lambda: False)
    monkeypatch.setenv("QUILL_BACKEND", "cli")  # (the player chose the Claude CLI)
    assert not app_mod.needs_a_key()
    monkeypatch.delenv("QUILL_BACKEND")
    assert app_mod.needs_a_key()


def test_forget_removes_it_and_an_environment_key_is_left_alone(first_start, monkeypatch):
    settings.save_key(KEY)
    told = []
    app = DungeonApp()
    monkeypatch.setattr(app, "notify", lambda text, **k: told.append(text))
    run(app, [type_command("/apikey forget")])
    assert settings.saved_key() is None and "gone" in told[-1]
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-from-the-environment-0123456789")
    playing = FreshGM()
    playing.started = True  # (connected through that key, mid-story)
    monkeypatch.setattr(app_mod, "make_game_master", lambda s, d: playing)
    app = DungeonApp()
    monkeypatch.setattr(app, "notify", lambda text, **k: told.append(text))
    seen = []
    run(app, [type_command("/apikey"), check(lambda a: seen.append(isinstance(a.screen, KeyPrompt)))])
    assert seen == [False] and "ANTHROPIC_API_KEY" in told[-1]


def test_slash_settings_shows_only_the_end_of_the_key():
    settings.save_key(KEY)
    text = "\n".join(e.text for e in commands.handle(GameState(premade()), Dice(), "/settings").events)
    assert "…WXYZ" in text and KEY not in text and "/apikey claude forget" in text
    settings.forget_key()
    text = "\n".join(e.text for e in commands.handle(GameState(premade()), Dice(), "/settings").events)
    assert "none (/apikey claude adds one)" in text

"""A story keeps the connection its GM remembers it on (Claude CLI or an API key), and if it has to move to the
other one, the GM there gets a recap of the story so far instead of starting a new adventure."""

import pytest

from quill import gm_cli
from quill.character import premade
from quill.dice import Dice
from quill.gm import (
    RESUME,
    GameMaster,
    make_game_master,
    opening_prompt,
    recap_from_log,
    story_connection,
)
from quill.state import GameState
from tests.test_gm import make, reply


def story(**kw):
    """A story under way: some narration, the player's words, a roll, and notices that aren't part of it."""
    s = GameState(premade(), location="Shrine of Luck", **kw)
    s.add_log("system", "[b]Welcome, Thalia Brightwind.[/b] Type /help to see what you can do.")
    s.add_log("gm", "Sister Garaele looks up from the altar. *\"You came,\"* she says.")
    s.add_log("player", "I ask why she needs the book")
    s.add_log("roll", "🎲 [b]Insight check[/b] · 1d20 [14] +2 = 16")
    s.add_log("info", "[dim]The GM is offline: you're not logged in to the Claude CLI.[/dim]")
    s.add_log("gm", "She hesitates. \"The banshee knows where it lies,\" she whispers.")
    return s


@pytest.fixture
def both(monkeypatch):
    """An API key and a Claude CLI login, both working (stand-ins: nothing reaches Claude)."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-0123456789abcdef")
    monkeypatch.setattr("anthropic.Anthropic", lambda **k: object())
    monkeypatch.setattr(gm_cli, "cli_available", lambda: True)


def test_where_a_story_lives_including_older_saves():
    assert story_connection(GameState(premade())) is None  # a new story
    assert story_connection(GameState(premade(), gm_session_id="abc")) == "cli"  # (an older Claude CLI save)
    assert story_connection(GameState(premade(), gm_history=[{"role": "user", "content": "hi"}])) == "api"
    assert story_connection(GameState(premade(), gm_session_id="abc", gm_connection="api")) == "api"


def test_a_story_stays_where_the_gm_remembers_it(both):
    cli_story = story(gm_session_id="abc")
    gm = make_game_master(cli_story, Dice())
    assert gm.backend == "cli" and gm.started and gm.moved_from is None  # (the key doesn't take it over)
    assert cli_story.gm_session_id == "abc" and not cli_story.story_summary
    api_story = story(gm_history=[{"role": "user", "content": [{"type": "text", "text": "hi"}]},
                                  {"role": "assistant", "content": [{"type": "text", "text": "Hello."}]}])
    assert make_game_master(api_story, Dice()).backend == "api"
    assert make_game_master(GameState(premade()), Dice()).backend == "api"  # a new story: the key first


def test_moving_to_the_api_carries_the_story_over_in_a_recap(both, monkeypatch):
    monkeypatch.setattr(gm_cli, "cli_available", lambda: False)  # logged out of Claude CLI since
    s = story(gm_session_id="abc")
    gm = make_game_master(s, Dice())
    assert gm.backend == "api" and gm.moved_from == "cli" and not gm.started
    assert s.gm_session_id is None and s.gm_connection == "api"  # (one memory at a time)
    recap = s.story_summary
    assert "GM: Sister Garaele looks up from the altar." in recap and "Player: I ask why she needs the book" in recap
    assert "Game: 🎲 Insight check · 1d20 [14] +2 = 16" in recap  # (what was shown, without the colour codes)
    assert "Welcome" not in recap and "offline" not in recap  # notices about the computer aren't the story
    assert recap.rstrip().endswith('"The banshee knows where it lies," she whispers.')
    assert opening_prompt(s) == RESUME  # the GM picks the story up instead of starting a new one
    again = make_game_master(s, Dice())
    assert again.moved_from is None and s.story_summary == recap  # (it only happens once)


def test_the_recap_reaches_the_api_gm():
    s = story(gm_connection="api")
    s.story_summary = recap_from_log(s)
    _, client, _ = make([reply("Garaele nods slowly.")])
    gm = GameMaster(s, Dice(), client=client)
    gm.opening()
    first = client.calls[0]["messages"][0]["content"]
    assert first[0]["text"].startswith("<recap>") and "The banshee knows where it lies" in first[0]["text"]
    assert any(RESUME[:40] in b["text"] for b in first)


def test_moving_to_claude_code_keeps_the_old_recap_and_adds_the_latest_part(monkeypatch):
    monkeypatch.setattr(gm_cli, "cli_available", lambda: True)  # no key any more, but logged in to the Claude CLI
    s = story(gm_history=[{"role": "user", "content": [{"type": "text", "text": "hi"}]},
                          {"role": "assistant", "content": [{"type": "text", "text": "Hello."}]}])
    s.story_summary = "Thalia agreed to find the spellbook for Garaele."
    gm = make_game_master(s, Dice())
    assert gm.backend == "cli" and gm.moved_from == "api" and s.gm_history == []
    assert s.story_summary.startswith("Thalia agreed to find the spellbook") and "The banshee knows" in s.story_summary
    assert gm._with_recap("<player>\nhello\n</player>").startswith("<recap>\nThalia agreed")


def test_the_recap_keeps_the_latest_part_of_a_long_story():
    s = GameState(premade())
    for n in range(300):
        s.add_log("gm", f"Scene {n}: " + "the road goes on. " * 20)
    recap = recap_from_log(s, most=2000)
    assert len(recap) < 2100 and recap.rstrip().endswith("Scene 299: " + ("the road goes on. " * 20).strip())
    assert "Scene 250" not in recap  # (only the latest part fits)
    assert recap_from_log(GameState(premade())) == ""  # (nothing to carry over in a new story)
    odd = GameState(premade())
    odd.log = ["not an entry", {"kind": "gm", "text": "[unclosed tag and [/] stray"}, {"kind": "gm"},
               {"kind": "player", "text": "hello [/b"}]
    recap = recap_from_log(odd)  # (an odd, hand-edited log doesn't stop it)
    assert "GM: stray" in recap and "Player: hello" in recap


def test_a_new_story_and_an_offline_gm_change_nothing(monkeypatch):
    fresh = GameState(premade())
    monkeypatch.setattr(gm_cli, "cli_available", lambda: True)
    gm = make_game_master(fresh, Dice())
    assert gm.moved_from is None and not fresh.story_summary
    s = story(gm_session_id="abc")
    monkeypatch.setattr(gm_cli, "cli_available", lambda: False)  # no key, no Claude CLI login: offline
    gm = make_game_master(s, Dice())
    assert not gm.online and s.gm_session_id == "abc" and not s.story_summary  # (kept for when it's back)


def test_each_gm_notes_that_the_story_lives_with_it(monkeypatch):
    s, _, gm = make([reply("The road is quiet.")])
    assert s.gm_connection == ""
    gm.turn("I walk on.")
    assert s.gm_connection == "api"

    from claude_agent_sdk import ResultMessage

    class FakeClaudeCode:  # (stands in for the SDK's client: answers with a finished turn)
        def __init__(self, options):
            pass

        async def connect(self):
            pass

        async def query(self, prompt):
            pass

        async def receive_response(self):
            yield ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1,
                                session_id="session-1")

        async def disconnect(self):
            pass
    monkeypatch.setattr("claude_agent_sdk.ClaudeSDKClient", FakeClaudeCode)
    s = GameState(premade(), location="Road")
    cli = gm_cli.CLIGameMaster(s, Dice())
    try:
        assert not cli.turn("I walk on.").error
    finally:
        cli.close()
    assert s.gm_session_id == "session-1" and s.gm_connection == "cli"


def test_a_lost_claude_code_conversation_starts_again_from_a_recap(monkeypatch):
    from claude_agent_sdk import ResultMessage
    prompts = []

    class Forgetful:  # the saved conversation is gone: resuming it fails, a fresh one works
        def __init__(self, options):
            self.resume = options.resume

        async def connect(self):
            if self.resume:
                raise RuntimeError("No conversation found with that session ID")

        async def query(self, prompt):
            prompts.append(prompt)

        async def receive_response(self):
            yield ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1,
                                session_id="session-2")

        async def disconnect(self):
            pass
    monkeypatch.setattr("claude_agent_sdk.ClaudeSDKClient", Forgetful)
    s = story(gm_session_id="gone")
    cli = gm_cli.CLIGameMaster(s, Dice())
    try:
        assert not cli.turn("I go to the banshee's lair").error
    finally:
        cli.close()
    assert prompts[0].startswith("<recap>") and "The banshee knows where it lies" in prompts[0]
    assert s.gm_session_id == "session-2"


def test_the_player_is_told_when_their_story_moved(monkeypatch, both):
    from quill.tui.app import DungeonApp
    from tests.test_tui import check, run
    monkeypatch.setattr(gm_cli, "cli_available", lambda: False)
    s = story(gm_session_id="abc")
    s.save()
    import quill.tui.app as app_mod

    monkeypatch.setattr(app_mod.DungeonApp, "ask_gm", lambda self, *a, **k: None)  # (no turn for the stand-in)
    told = []
    app = DungeonApp()
    monkeypatch.setattr(app, "notify", lambda text, **k: told.append(text))
    run(app, [check(lambda a: None)])
    assert any("played through your Claude CLI login, and carries on with your Claude API key" in t for t in told)

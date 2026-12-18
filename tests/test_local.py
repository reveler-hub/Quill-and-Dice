"""A local model as the GM (experimental): its turns, recaps and errors, and setting it up on the first start or
with /switchgm. A stand-in answers like Ollama's OpenAI-compatible server (conftest stops any real request)."""

import json

import pytest

import quill.tui.app as app_mod
from quill import gm_local, settings
from quill.character import premade
from quill.dice import Dice
from quill.gm import GameMaster, make_game_master, offline_reason
from quill.gm_local import LocalError, LocalGameMaster, local_problem, visible
from quill.state import GameState
from quill.tui.app import DungeonApp, LocalPrompt
from tests.test_tui import check, run, type_command

URL = "http://192.168.1.50:11434/v1"


def message(text=None, calls=(), prompt_tokens=7000):
    msg = {"role": "assistant", "content": text}
    if calls:
        msg["tool_calls"] = [{"id": f"call_{i}", "type": "function",
                              "function": {"name": name, "arguments": args if isinstance(args, str) else json.dumps(args)}}
                             for i, (name, args) in enumerate(calls)]
    return {"choices": [{"message": msg}], "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": 50}}


class FakeServer:
    """Answers each request with the next reply in line (an exception is raised instead), and keeps what was sent."""

    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def __call__(self, path, body, base, timeout=None):
        self.sent.append((path, json.loads(json.dumps(body)) if body is not None else None, base))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def gm_with(*replies, state=None):
    state = state or GameState(premade(), location="Road")
    fake = FakeServer(*replies)
    return LocalGameMaster(state, Dice(), base=URL, name="qwen3:8b", post=fake), fake


def test_a_turn_runs_the_games_actions_and_hides_the_models_thinking():
    gm, fake = gm_with(message("<think>They want the mill. Set the scene.</think>",
                               [("set_scene", {"location": "Millbrook mill"})]),
                       message("<think>Describe it.</think>You reach the mill. What do you do?"))
    shown = []
    result = gm.turn("I walk to the mill.", on_text=shown.append)
    assert result.error is None and result.text == "You reach the mill. What do you do?"
    assert "think" not in "".join(shown) and gm.state.location == "Millbrook mill"
    roles = [m["role"] for m in gm.state.local_history]
    assert roles == ["user", "assistant", "tool", "assistant"]
    assert gm.state.local_history[2]["tool_call_id"] == "call_0" and gm.state.gm_connection == "local"
    assert "think" not in json.dumps(gm.state.local_history)  # (never kept either)
    path, body, base = fake.sent[0]
    assert path == "chat/completions" and base == URL and body["model"] == "qwen3:8b" and not body["stream"]
    assert body["messages"][0]["role"] == "system" and {t["function"]["name"] for t in body["tools"]} >= {"set_scene"}
    assert gm.cost() is None and gm.label == "qwen3:8b (local)"
    back = GameState.from_dict(json.loads(json.dumps(gm.state.to_dict())))
    assert back.local_history == gm.state.local_history


def test_an_old_save_without_a_local_model_loads():
    d = GameState(premade(), location="Road").to_dict()
    del d["local_history"]
    assert GameState.from_dict(d).local_history == []


def test_broken_action_arguments_get_an_error_back_so_the_model_can_try_again():
    gm, _ = gm_with(message(None, [("set_scene", "{location: Mill")]),
                       message(None, [("set_scene", {"location": "Mill"})]), message("At the mill."))
    assert gm.turn("To the mill.").error is None and gm.state.location == "Mill"
    assert "valid JSON" in gm.state.local_history[2]["content"]


def test_visible_drops_thinking_however_it_arrives():
    assert visible("<think>a</think>\n\nHello.") == "Hello."
    assert visible("planning...</think>Hello.") == "Hello."  # (only the closing tag came through)
    assert visible("Hello.<think>and then") == "Hello."  # (cut off mid-thought)
    assert visible(None) == ""


def test_a_small_memory_window_is_noticed_once():
    gm, _ = gm_with(message("Hi.", prompt_tokens=2048), message("Again.", prompt_tokens=2048))
    assert "OLLAMA_CONTEXT_LENGTH" in gm.turn("Hello.").note
    assert gm.turn("Hello again.").note is None


def test_a_failed_turn_is_undone_and_said_plainly():
    gm, _ = gm_with(ConnectionError("connection refused"))
    result = gm.turn("I look around.")
    assert result.unheard and gm.state.local_history == [] and "Couldn't reach" in result.error_title
    assert URL in result.error and "OLLAMA_HOST" in result.error
    for e, want in ((LocalError(404, "model 'qwen3:8b' not found"), "ollama pull qwen3:8b"),
                    (LocalError(400, "registry.ollama.ai/library/gemma:2b does not support tools"),
                     "doesn't support tools"),
                    (LocalError(500, "out of memory"), "smaller model")):
        assert want in local_problem(e, URL, "qwen3:8b")[1], e


def test_a_long_story_is_folded_into_a_recap(monkeypatch):
    monkeypatch.setattr(gm_local, "COMPACT_TURNS", 3)
    monkeypatch.setattr(gm_local, "KEEP_TURNS", 1)
    gm, fake = gm_with(*[message(f"Scene {i}.") for i in range(3)],
                       message("<think>sum up</think>Recap: Hanna Vell hired you."))
    for i in range(3):
        gm.turn(f"Turn {i}.")
    recap_body = fake.sent[-1][1]
    assert "tools" not in recap_body and "Scene 1." in recap_body["messages"][0]["content"]
    assert gm.state.story_summary == "Recap: Hanna Vell hired you."
    assert [m["role"] for m in gm.state.local_history] == ["user", "assistant"]
    fake.replies.append(message("Onward."))
    gm.turn("Turn 3.")
    assert "<recap>" in fake.sent[-1][1]["messages"][1]["content"]  # (the recap leads the next request)


def test_the_check_finds_the_server_and_the_model():
    listing = {"data": [{"id": "qwen3:8b"}, {"id": "llama3.2:latest"}]}
    assert gm_local.check(URL, "qwen3:8b", FakeServer(listing)) == ("ok", "")
    assert gm_local.check(URL, "llama3.2", FakeServer(listing)) == ("ok", "")  # (Ollama's :latest)
    assert gm_local.check(URL, "mistral", FakeServer(listing)) == ("no-model", "qwen3:8b, llama3.2:latest")
    assert gm_local.check(URL, "x", FakeServer(ConnectionError("refused")))[0] == "unreachable"
    assert gm_local.valid_url(URL) and gm_local.valid_url("http://localhost:11434/v1")
    assert not gm_local.valid_url("192.168.1.50:11434") and not gm_local.valid_url("http://a b")


def test_the_backend_setting_picks_the_local_model_and_says_when_it_isnt_set_up(monkeypatch):
    state = GameState(premade(), location="Road")
    monkeypatch.setenv("QUILL_BACKEND", "local")
    gm = make_game_master(state, Dice())
    assert isinstance(gm, LocalGameMaster) and not gm.online and "/switchgm" in offline_reason()
    monkeypatch.setenv("QUILL_LOCAL_MODEL", "qwen3:8b")
    monkeypatch.setenv("QUILL_LOCAL_URL", URL)
    gm = make_game_master(state, Dice())
    assert gm.online and gm.base == URL and gm.model == "qwen3:8b"


@pytest.fixture
def first_time(monkeypatch):
    """Playing for the very first time: no saves, the settings file just made, no GM yet."""
    monkeypatch.setattr(app_mod, "make_game_master", lambda s, d: GameMaster(s, d, client=None))


def _fill(address, name):
    async def step(app, pilot):
        app.screen.query_one("#url").value = address
        app.screen.query_one("#model").value = name
        await pilot.press("enter")
        await pilot.pause(0.5)
    return step


def _screen(app):
    return getattr(app.screen, "title_text", type(app.screen).__name__)


def test_choosing_a_local_model_on_the_first_start_checks_and_saves_it(first_time, monkeypatch):
    monkeypatch.setattr(gm_local, "check", lambda address, name: ("ok", ""))
    app = DungeonApp(settings_made=True)
    seen = []
    run(app, [lambda a, p: p.press("5"), check(lambda a: seen.append(_screen(a))),
              _fill(URL, "qwen3:8b"), check(lambda a: seen.append(_screen(a)))])
    assert seen[0] == "LocalPrompt" and "Choose your hero" in seen[1]
    assert (settings.get("backend"), settings.get("local_url"), settings.get("local_model")) == \
        ("local", URL, "qwen3:8b")


def test_a_failed_check_asks_again_and_enter_again_uses_it_anyway(first_time, monkeypatch):
    monkeypatch.setattr(gm_local, "check", lambda address, name: ("no-model", "llama3.2:latest"))
    GameState(premade(), location="Road").save()  # (has played before: /switchgm, not the first-start question)
    app = DungeonApp()
    seen = []
    run(app, [type_command("/switchgm"), lambda a, p: p.press("5"), _fill(URL, "qwen3:8b"),
              check(lambda a: seen.append((isinstance(a.screen, LocalPrompt),
                                           str(a.screen.query_one("#key-problem").render())))),
              lambda a, p: p.press("enter"), lambda a, p: p.pause(0.5)])
    assert seen[0][0] and "ollama pull qwen3:8b" in seen[0][1] and "llama3.2:latest" in seen[0][1]
    assert settings.get("backend") == "local" and settings.get("local_model") == "qwen3:8b"


def test_a_refused_action_tells_the_gm_it_didnt_happen_and_how_to_fix_it():
    from quill import gm_tools
    state = GameState(premade("fighter", "Kestrel"), location="Road")
    gm_tools.dispatch(state, Dice(), "start_combat", {"enemies": [{"kind": "goblin", "count": 2}]})
    state.encounter.action_used = True  # (the attack this turn already happened)
    state.character.conditions.append("prone")
    summary, events = gm_tools.dispatch(state, Dice(), "player_attack", {"target": "Goblin Warrior 1"})
    assert summary.startswith("error:") and "did not happen" in summary and "Type /end" not in summary
    assert "action_surge" in summary and "to='stand'" in summary  # (the usual fixes, for the GM)
    assert all("did not happen" not in e.text for e in events)  # (the player sees only the short message)
    assert "Type /end" in events[0].text


@pytest.fixture
def playing_locally(first_time):
    """Has played before, with a local model as the GM."""
    settings.set_value("backend", "local")
    settings.set_value("local_model", "qwen3:8b")
    GameState(premade(), location="Road").save()


def test_switchgm_goes_back_to_claude_through_claude_code_or_the_key(playing_locally, monkeypatch):
    app = DungeonApp()
    seen = []
    run(app, [type_command("/switchgm"), check(lambda a: seen.append((_screen(a), a.screen.options))),
              lambda a, p: p.press("1"), lambda a, p: p.press("1"), lambda a, p: p.pause(0.3)])
    assert seen[0] == ("🐉 Which GM do you want to use?", ["Claude", "Gemini", "ChatGPT", "OpenRouter (API key)", "A local model (experimental)", "Cancel"])
    assert settings.get("backend") == "cli"  # (no API key: the Claude CLI login)
    monkeypatch.setattr(app_mod, "api_key_available", lambda: True)
    settings.set_value("backend", "local")
    run(DungeonApp(), [type_command("/switchgm"), lambda a, p: p.press("1"), lambda a, p: p.press("1"),
                       lambda a, p: p.pause(0.3)])
    assert settings.get("backend") == "api"  # (with a key, as a new story would)


def test_switchgm_can_pick_a_local_model_or_gemini_or_change_nothing(playing_locally):
    seen = []
    run(DungeonApp(), [type_command("/switchgm"), lambda a, p: p.press("escape"), lambda a, p: p.pause(0.2),
                       check(lambda a: seen.append(_screen(a)))])
    assert "Which GM" not in seen[0]
    assert settings.get("backend") == "local"  # (Cancel: nothing changed)
    run(DungeonApp(), [type_command("/switchgm"), lambda a, p: p.press("5"),
                       check(lambda a: seen.append(type(a.screen).__name__))])
    assert seen[-1] == "LocalPrompt"
    run(DungeonApp(), [type_command("/switchgm"), lambda a, p: p.press("2"), lambda a, p: p.pause(0.3)])
    assert settings.get("backend") == "gemini"


def test_the_old_local_command_opens_switchgm(playing_locally):
    seen = []
    run(DungeonApp(), [type_command("/local"), check(lambda a: seen.append(_screen(a)))])
    assert seen == ["🐉 Which GM do you want to use?"]

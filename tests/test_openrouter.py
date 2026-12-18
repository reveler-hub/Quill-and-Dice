"""OpenRouter as the GM: one API key, many models, through the local-model GM's OpenAI-style connection. The key
only ever goes to OpenRouter's own address; replies say what they cost; setting it up in /switchgm checks the key
and the model. A stand-in answers like OpenRouter (conftest stops any real request)."""

import json

import pytest

import quill.tui.app as app_mod
from quill import gm_local, settings
from quill.character import premade
from quill.dice import Dice
from quill.gm import GameMaster, carry_over, make_game_master, offline_reason
from quill.gm_local import (
    OPENROUTER_URL,
    LocalError,
    LocalGameMaster,
    openrouter_problem,
)
from quill.state import GameState
from quill.tui.app import DungeonApp, KeyPrompt, ModelPrompt
from tests.test_local import message
from tests.test_tui import check, run, type_command

KEY = "sk-or-v1-" + "a" * 64
MODELS = {"data": [
    {"id": "deepseek/deepseek-v4-flash", "pricing": {"prompt": "0.00000009", "completion": "0.00000018"},
     "supported_parameters": ["tools", "max_tokens"]},
    {"id": "nvidia/nemotron-3.5-super-vl:free", "pricing": {"prompt": "0", "completion": "0"},
     "supported_parameters": ["tools"]},
    {"id": "anthropic/claude-sonnet-5.5", "pricing": {"prompt": "0.000002", "completion": "0.00001"},
     "supported_parameters": ["tools"]},
    {"id": "some/story-model", "pricing": {"prompt": "0.000001", "completion": "0.000001"},
     "supported_parameters": ["max_tokens"]},
]}


class FakeOpenRouter:
    """Answers each request with the next reply in line, and keeps what was sent, with the key."""

    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def __call__(self, path, body, base, timeout=None, key=None):
        self.sent.append({"path": path, "body": json.loads(json.dumps(body)) if body is not None else None,
                          "base": base, "key": key})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def costing(text, cost, calls=()):
    reply = message(text, calls)
    reply["usage"]["cost"] = cost
    return reply


def gm_with(*replies, name="deepseek/deepseek-v4-flash", state=None):
    fake = FakeOpenRouter(*replies)
    state = state or GameState(premade(), location="Road")
    return LocalGameMaster(state, Dice(), name=name, post=fake, provider="openrouter", key=KEY), fake


def test_a_turn_goes_to_openrouter_with_the_key_and_adds_up_what_it_cost(tmp_path):
    gm, fake = gm_with(costing(None, 0.0012, [("set_scene", {"location": "Millbrook mill"})]),
                       costing("You reach the mill.", 0.0008))
    assert gm.online and gm.label == "deepseek/deepseek-v4-flash (OpenRouter)" and gm.cost() == 0
    result = gm.turn("I walk to the mill.")
    assert result.error is None and gm.state.location == "Millbrook mill"
    assert all(s["base"] == OPENROUTER_URL and s["key"] == KEY for s in fake.sent)
    assert fake.sent[0]["body"]["usage"] == {"include": True}
    assert fake.sent[0]["body"]["reasoning"] == {"effort": "low"}  # (the effort setting, not the account's medium)
    assert gm.cost() == pytest.approx(0.002) and gm.state.gm_connection == "openrouter"
    loaded = GameState.load(gm.state.save(tmp_path / "s.json"))  # (the spending is kept in the save)
    assert LocalGameMaster(loaded, Dice(), post=fake, provider="openrouter", key=KEY).cost() == pytest.approx(0.002)


def test_the_key_is_only_ever_sent_to_openrouter():
    headers = gm_local.headers_for(OPENROUTER_URL, KEY)
    assert headers["Authorization"] == f"Bearer {KEY}" and headers["X-Title"] == "Quill & Dice"
    assert OPENROUTER_URL.startswith("https://")
    with pytest.raises(ValueError):
        gm_local.headers_for("http://192.168.1.50:11434/v1", KEY)  # (never to anywhere else)
    assert "Authorization" not in gm_local.headers_for("http://localhost:11434/v1", None)


def test_claude_and_gemini_models_are_told_to_cache_the_instructions():
    gm, fake = gm_with(costing("Hello.", 0.01), name="anthropic/claude-sonnet-5.5")
    gm.turn("Hi.")
    system = fake.sent[0]["body"]["messages"][0]["content"]
    assert system[0]["cache_control"] == {"type": "ephemeral"}
    gm, fake = gm_with(costing("Hello.", 0.001))
    gm.turn("Hi.")
    assert isinstance(fake.sent[0]["body"]["messages"][0]["content"], str)  # (others cache by themselves)


def test_openrouters_problems_are_said_plainly():
    assert "internet" in openrouter_problem(ConnectionError("down"), "m")[1]
    assert "/apikey openrouter" in openrouter_problem(LocalError(401, "No auth credentials found"), "m")[1]
    assert "Credits page" in openrouter_problem(LocalError(402, "Insufficient credits"), "m")[1]
    assert "daily limit" in openrouter_problem(LocalError(429, "Rate limit exceeded: free-models-per-day"), "m")[1]
    title, _ = openrouter_problem(LocalError(404, "No endpoints found that support tool use"), "m")
    assert title == "This model can't use the game's actions"
    assert openrouter_problem(LocalError(400, "x/y is not a valid model ID"), "x/y")[0] == "Model not found"
    gm, _ = gm_with(LocalError(402, "Insufficient credits"))
    result = gm.turn("Hi.")
    assert result.unheard and result.error_title == "Out of OpenRouter credit" and not gm.state.local_history


def test_the_model_list_knows_tools_and_prices():
    models = gm_local.models_list(lambda *a, **k: MODELS)
    assert models["deepseek/deepseek-v4-flash"]["tools"] and not models["some/story-model"]["tools"]
    assert gm_local.price_guess(models["nvidia/nemotron-3.5-super-vl:free"]) == "free"
    assert gm_local.price_guess(models["deepseek/deepseek-v4-flash"]) == "about 0.3¢ a turn"
    assert gm_local.price_guess(models["anthropic/claude-sonnet-5.5"]) == "about 6.8¢ a turn"

    def fail(*a, **k):
        raise LocalError(401, "bad")
    assert gm_local.check_openrouter_key(KEY, fail) == "bad"
    assert gm_local.check_openrouter_key(KEY, lambda *a, **k: {"data": {}}) == "ok"


def test_the_key_shape_is_checked():
    assert settings.looks_like_key(KEY, "openrouter")
    assert not settings.looks_like_key("sk-ant-" + "a" * 40, "openrouter")
    assert not settings.looks_like_key(KEY, "claude")


def test_the_backend_setting_picks_openrouter_and_says_when_theres_no_key(monkeypatch):
    state = GameState(premade(), location="Road")
    monkeypatch.setenv("QUILL_BACKEND", "openrouter")
    gm = make_game_master(state, Dice())
    assert isinstance(gm, LocalGameMaster) and gm.backend == "openrouter" and not gm.online
    assert "/apikey openrouter" in offline_reason()
    settings.save_key(KEY, "openrouter")
    gm = make_game_master(state, Dice())
    assert gm.online and gm.base == OPENROUTER_URL and gm.model == "deepseek/deepseek-v4-flash"


def test_a_story_moving_between_a_local_model_and_openrouter_gets_a_recap():
    state = GameState(premade(), location="Road")
    state.gm_connection = "local"
    state.local_history = [{"role": "user", "content": "old local memory"}]
    state.add_log("gm", "You reached the mill.")
    gm = LocalGameMaster(state, Dice(), post=FakeOpenRouter(), provider="openrouter", key=KEY)
    assert carry_over(state, gm) == "local"
    assert state.local_history == [] and state.gm_connection == "openrouter" and "mill" in state.story_summary


@pytest.fixture
def first_time(monkeypatch):
    monkeypatch.setattr(app_mod, "make_game_master", lambda s, d: GameMaster(s, d, client=None))
    monkeypatch.setattr(gm_local, "check_openrouter_key", lambda key: "ok")
    real = gm_local.models_list
    monkeypatch.setattr(gm_local, "models_list", lambda get=None: real(lambda *a, **k: MODELS))


def _paste(key):
    async def step(app, pilot):
        app.screen.query_one("#key").value = key
        await pilot.press("enter")
        await pilot.pause(0.5)
    return step


def _screen(app):
    return getattr(app.screen, "title_text", type(app.screen).__name__)


def test_choosing_openrouter_asks_for_the_key_then_a_model_with_prices(first_time):
    app = DungeonApp(settings_made=True)
    seen = []
    run(app, [lambda a, p: p.press("4"), check(lambda a: seen.append(type(a.screen).__name__)),
              _paste(KEY), check(lambda a: seen.append((_screen(a), list(a.screen.options)))),
              lambda a, p: p.press("2"), lambda a, p: p.pause(0.5), check(lambda a: seen.append(_screen(a)))])
    assert seen[0] == "KeyPrompt"
    title, options = seen[1]
    assert title == "Pick an OpenRouter model"
    assert options[0] == "nvidia/nemotron-3.5-super-vl:free: free, slower, with a daily limit"
    assert options[1].startswith("deepseek/deepseek-v4-flash: cheap, and good, about 0.3¢")
    assert "deepseek/deepseek-v4-pro" not in " ".join(options)  # (not on the live list: not offered)
    assert options[-2:] == ["Type another model", "Cancel"]
    assert "Choose your hero" in seen[2]
    assert settings.saved_key("openrouter") == KEY
    assert (settings.get("backend"), settings.get("openrouter_model")) == ("openrouter", "deepseek/deepseek-v4-flash")


def test_a_typed_model_is_checked_for_tools(first_time):
    settings.save_key(KEY, "openrouter")
    GameState(premade(), location="Road").save()
    seen = []

    def typed(name):
        async def step(app, pilot):
            app.screen.query_one("#model").value = name
            await pilot.press("enter")
            await pilot.pause(0.3)
        return step
    run(DungeonApp(), [type_command("/switchgm"), lambda a, p: p.press("4"), lambda a, p: p.pause(0.5),
                       lambda a, p: p.press("4"), lambda a, p: p.pause(0.3),  # (Type another model)
                       typed("some/story-model"),
                       check(lambda a: seen.append((isinstance(a.screen, ModelPrompt),
                                                    str(a.screen.query_one("#key-problem").render())))),
                       typed("anthropic/claude-sonnet-5.5")])
    assert seen[0][0] and "can't use tools" in seen[0][1]
    assert (settings.get("backend"), settings.get("openrouter_model")) == ("openrouter", "anthropic/claude-sonnet-5.5")


def test_a_bad_key_is_asked_for_again_and_apikey_openrouter_replaces_it(first_time, monkeypatch):
    monkeypatch.setattr(gm_local, "check_openrouter_key", lambda key: "bad")
    GameState(premade(), location="Road").save()
    seen = []
    run(DungeonApp(), [type_command("/apikey openrouter"), _paste(KEY),
                       check(lambda a: seen.append((isinstance(a.screen, KeyPrompt),
                                                    str(a.screen.query_one("#key-problem").render()))))])
    assert seen[0][0] and "didn't accept" in seen[0][1] and settings.saved_key("openrouter") is None
    monkeypatch.setattr(gm_local, "check_openrouter_key", lambda key: "ok")
    run(DungeonApp(), [type_command("/apikey openrouter"), _paste(KEY)])
    assert settings.saved_key("openrouter") == KEY and settings.get("backend") != "openrouter"  # (just saved)
    run(DungeonApp(), [type_command("/apikey openrouter forget"), lambda a, p: p.pause(0.2)])
    assert settings.saved_key("openrouter") is None


def test_an_empty_answer_is_asked_again_once_then_said_plainly():
    gm, fake = gm_with(costing("", 0), costing("You reach the mill.", 0.001))
    result = gm.turn("I walk to the mill.")
    assert result.error is None and result.text == "You reach the mill." and len(fake.sent) == 2
    gm, fake = gm_with(costing("", 0), costing("<think>hmm</think>", 0))
    result = gm.turn("I walk to the mill.")
    assert result.error_title == "The GM gave an empty answer" and "Retry" in result.error
    assert result.unheard and gm.state.local_history == []  # (undone: nothing happened)


def test_the_top_bar_says_under_1_cent_instead_of_nothing(first_time):
    state = GameState(premade(), location="Road")
    app = DungeonApp(state=state, settings_made=True)
    seen = []

    def bar(a):
        a.gm = gm_with(state=a.state)[0]
        for cost in (0.0031, 0.42):
            a.state.gm_usage["openrouter_cost"] = cost
            a.refresh_panels()
            seen.append(str(a.query_one("#meta").render()))
    run(app, [check(bar)])
    assert "(OpenRouter) · under 1¢" in seen[0] and "$0.00" not in seen[0]
    assert "(OpenRouter) · $0.42" in seen[1]


def test_a_reply_ending_the_players_turn_shows_no_self_talk_or_question_before_the_enemies_act():
    from quill import gm_tools
    state = GameState(premade("fighter", "Kestrel"), location="Road")
    gm_tools.dispatch(state, Dice(), "start_combat", {"enemies": [{"kind": "goblin", "count": 2}]})
    first = ("You duck behind the oak. What do you do next?\n\n"
             "Actually — I should let the enemies act. Let me end your turn.")
    gm, _ = gm_with(costing(first, 0.0001, [("end_player_turn", {})]),
                       costing("Arrows thud into the bark. What do you do?", 0.0001), state=state)
    shown = []
    result = gm.turn("I hide behind the oak", on_text=shown.append)
    assert "You duck behind the oak." in result.text
    assert "What do you do next?" not in result.text and "I should" not in result.text
    assert "Let me" not in "".join(shown)  # (never shown, not even for a moment)
    assert result.text.rstrip().endswith("What do you do?")  # (the reply after the enemies still asks)
    assert "I should" not in json.dumps(state.local_history)  # (and the GM doesn't see itself doing it)


def test_the_gms_private_note_stays_in_its_memory_and_is_never_shown():
    from quill import gm_tools
    state = GameState(premade("fighter", "Kestrel"), location="Road")
    gm_tools.dispatch(state, Dice(), "start_combat", {"enemies": [{"kind": "goblin", "count": 2}]})
    plan = "They're behind cover now; the goblins should act."
    gm, _ = gm_with(costing("You duck behind the oak.", 0.0001, [("end_player_turn", {"private_note": plan})]),
                    costing("Arrows thud into the bark. What do you do?", 0.0001), state=state)
    shown = []
    result = gm.turn("I hide behind the oak", on_text=shown.append)
    assert plan not in result.text and plan not in "".join(shown)
    assert plan in json.dumps(state.local_history)  # (the GM remembers why it ended the turn)
    assert state.encounter and state.encounter.round == 2  # (and the turn really ended)


def test_notes_before_the_story_are_remembered_by_the_gm_and_never_shown():
    plan = "It's the player's turn: call player_cast, then the story."
    gm, fake = gm_with(costing(f"<notes>{plan}</notes>", 0.0001, [("set_scene", {"location": "The Oak"})]),
                       costing("<notes>Now narrate.</notes>\n\nYou reach the old oak.", 0.0001))
    shown = []
    result = gm.turn("I walk to the oak", on_text=shown.append)
    assert result.text == "You reach the old oak." and "".join(shown) == "You reach the old oak."
    assert plan in json.dumps(gm.state.local_history)  # (the GM remembers what it planned)
    assert fake.sent[0]["body"]["messages"][0]["content"].startswith("Start every reply with a <notes>")


def test_a_reply_of_only_notes_is_asked_again_like_an_empty_one():
    gm, fake = gm_with(costing("<notes>Thinking...</notes>", 0.0001), costing("You wait.", 0.0001))
    assert gm.turn("I wait").text == "You wait." and len(fake.sent) == 2


def test_notes_that_are_never_closed_hide_only_their_own_paragraph():
    from quill.gm_local import split_notes
    assert split_notes("<notes>Goblins act next.\n\nThe arrows fly.") == ("<notes>Goblins act next.</notes>",
                                                                         "The arrows fly.")
    assert split_notes("No notes here.") == ("", "No notes here.")


def test_claude_isnt_asked_for_a_notes_block_which_it_refuses():
    def system_text(gm):
        content = gm._messages()[0]["content"]
        return content if isinstance(content, str) else content[0]["text"]
    assert "<notes>" in system_text(gm_with()[0])
    assert "<notes>" not in system_text(gm_with(name="anthropic/claude-sonnet-5.5")[0])


def test_a_refused_turn_says_so_and_isnt_asked_again():
    refused = costing("", 0.01)
    refused["choices"][0]["finish_reason"] = "content_filter"
    gm, fake = gm_with(refused, name="some/model")
    r = gm.turn("I look around.")
    assert r.error_title == "The GM refused this turn" and "safety filter" in r.error and len(fake.sent) == 1

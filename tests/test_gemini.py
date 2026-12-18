"""Gemini as the GM: its turns, recaps, errors and key, and choosing it on the first start. A pretend Gemini answers
(conftest stops any real request)."""

import json

import pytest

import quill.tui.app as app_mod
from quill import gm_gemini, settings
from quill.character import premade
from quill.dice import Dice
from quill.gm import GameMaster, make_game_master, offline_reason
from quill.gm_gemini import GeminiError, GeminiGameMaster, gemini_problem
from quill.state import GameState
from quill.tui.app import ChoicePrompt, DungeonApp, KeyPrompt
from tests.test_tui import check, run

KEY = "AIzaSyTest-0123456789abcdefghijkWXYZ"


def said(text):
    return {"type": "model_output", "content": [{"type": "text", "text": text}]}


def thought(sig="sig-1"):
    return {"type": "thought", "signature": sig}


def call(name, args, cid="c1"):
    return {"type": "function_call", "id": cid, "name": name, "arguments": args}


def answer(*steps, cached=4000, inp=8000, out=200, thought_tokens=50):
    return {"steps": list(steps), "status": "completed",
            "usage": {"total_input_tokens": inp, "total_cached_tokens": cached, "total_output_tokens": out,
                      "total_thought_tokens": thought_tokens}}


class FakeGemini:
    """Answers each request with the next reply in line (an exception is raised instead), and keeps what was sent."""

    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def __call__(self, path, body, key, timeout=None):
        self.sent.append(json.loads(json.dumps(body)))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class Clock:
    """A pretend clock: waiting moves it on at once, and every wait is noted."""

    def __init__(self):
        self.now, self.waits = 1000.0, []

    def sleep(self, seconds):
        self.waits.append(round(seconds, 1))
        self.now += seconds


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(gm_gemini, "_now", lambda: c.now)
    monkeypatch.setattr(gm_gemini, "_sleep", c.sleep)
    monkeypatch.setattr(gm_gemini, "_last_sent", [float("-inf")])
    return c


def gm_with(*replies, state=None):
    state = state or GameState(premade(), location="Road")
    fake = FakeGemini(*replies)
    return GeminiGameMaster(state, Dice(), key=KEY, post=fake), fake


# ── Turns ───────────────────────────────────────────────────────────────────
def test_a_turn_runs_the_games_actions_and_keeps_the_conversation_in_the_save():
    gm, fake = gm_with(answer(thought(), call("set_scene", {"location": "Millbrook mill"})),
                       answer(thought("sig-2"), said("You reach the mill. What do you do?")))
    shown = []
    result = gm.turn("I walk to the mill.", on_text=shown.append)
    assert result.error is None and "You reach the mill" in result.text and "".join(shown) == result.text
    assert gm.state.location == "Millbrook mill"  # (the game did it)
    kinds = [s["type"] for s in gm.state.gemini_history]
    assert kinds == ["user_input", "thought", "function_call", "function_result", "thought", "model_output"]
    assert gm.state.gemini_history[3]["call_id"] == "c1" and gm.state.gm_connection == "gemini"
    first = fake.sent[0]
    assert first["model"] == "gemini-4-hydrogen" and first["store"] is False  # (nothing kept on Google's side)
    assert {t["name"] for t in first["tools"]} >= {"request_roll", "set_scene"} and first["system_instruction"]
    assert fake.sent[1]["input"][1] == thought()  # (the saved thinking goes back exactly as it came)
    used = gm.state.gm_usage["others"]["gemini-4-hydrogen"]
    assert used == {"input_tokens": 8000, "cache_read_input_tokens": 8000, "output_tokens": 500, "calls": 2}
    assert gm.cost() == pytest.approx((8000 * 1.5 + 8000 * 1.5 * 0.05 + 500 * 7.5) / 1e6)
    assert result.note is None  # (it didn't have to move down)
    back = GameState.from_dict(json.loads(json.dumps(gm.state.to_dict())))
    assert back.gemini_history == gm.state.gemini_history and back.gm_connection == "gemini"


def test_an_old_save_without_gemini_loads():
    d = GameState(premade(), location="Road").to_dict()
    del d["gemini_history"]
    assert GameState.from_dict(d).gemini_history == []


DAILY = "Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 20"
MINUTE = "Rate limit exceeded for model x (limit: 5 requests per minute on Free Tier)."


def test_a_busy_model_hands_the_turn_to_the_next_one_down():
    gm, fake = gm_with(GeminiError(503, "high demand", "service_unavailable"), answer(said("You wait.")))
    result = gm.turn("I wait.")
    assert result.error is None
    assert [b["model"] for b in fake.sent] == ["gemini-4-hydrogen", "gemini-3.8-flash"]
    assert "gemini-3.8-flash" in gm.state.gm_usage["others"] and gm.label == "Gemini 3.8 Flash"
    assert result.note == ("Gemini 4 Hydrogen is busy, so the GM is Gemini 3.8 Flash now. The storytelling may be a "
                           "little simpler.")
    fake.replies.append(answer(said("Onward.")))
    assert gm.turn("Onward.").note is None and fake.sent[-1]["model"] == "gemini-3.8-flash"  # (it stays there)


def test_a_used_up_free_model_is_skipped_for_the_rest_of_the_session():
    gm, fake = gm_with(GeminiError(429, DAILY), GeminiError(503, "high demand"), answer(said("Hi.")))
    result = gm.turn("Hello.")
    assert [b["model"] for b in fake.sent] == ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash"]
    assert result.note == ("The better Gemini models are busy or have used up their free daily limit, so the GM is "
                           "Gemini 3.6 Flash now. The storytelling may be a little simpler.")
    assert gm_gemini.model_name("gemini-3.5-flash-lite") == "Gemini 3.5 Flash-Lite"
    assert gm.used_up == {"gemini-4-hydrogen"}
    gm.current = "gemini-4-hydrogen"  # (even back at the top, a used-up model isn't asked again today)
    fake.replies.append(answer(said("Again.")))
    gm.turn("Again.")
    assert fake.sent[-1]["model"] == "gemini-3.8-flash"


def test_too_fast_waits_and_tries_once_more_without_moving_down(clock):
    gm, fake = gm_with(GeminiError(429, MINUTE), answer(said("Easy now.")))
    result = gm.turn("Quick!")
    assert result.error is None and len(fake.sent) == 2 and not gm.used_up
    assert clock.waits == [12.5] and gm.free and gm_gemini.saved_tier() == "free"  # (learnt: a free key)
    gm, fake = gm_with(GeminiError(429, MINUTE), GeminiError(429, MINUTE))
    result = gm.turn("Quick!")
    assert len(fake.sent) == 2 and "too fast" in result.error_title  # (twice: the player is told)


def test_a_free_key_spaces_its_requests_out_and_a_paid_one_doesnt(clock):
    gm_gemini.save_tier("free")
    gm, fake = gm_with(answer(call("set_scene", {"location": "Mill"})), answer(said("At the mill.")))
    clock.now += 3
    gm.turn("To the mill.")
    assert len(fake.sent) == 2 and clock.waits == [12.5]  # (the second request waited out the gap)
    clock.now += 20  # (the player took their time: no wait)
    fake.replies.append(answer(said("Hi.")))
    gm.turn("Hello.")
    assert clock.waits == [12.5]
    gm_gemini.save_tier("paid")
    clock.waits.clear()
    gm, fake = gm_with(answer(call("set_scene", {"location": "Mill"})), answer(said("At the mill.")))
    gm.turn("To the mill.")
    assert clock.waits == [] and not gm.free
    gm_gemini.save_tier(None)
    assert gm_gemini.saved_tier() is None


def test_when_every_model_is_used_up_the_player_is_told():
    gm, fake = gm_with(*[GeminiError(429, DAILY)] * len(gm_gemini.MODELS))
    result = gm.turn("I look around.")
    assert len(fake.sent) == len(gm_gemini.MODELS)
    assert result.unheard and gm.state.gemini_history == [] and "today's limit" in result.error_title
    assert "midnight Pacific" in result.error


def test_errors_in_plain_words_without_links():
    cases = {
        GeminiError(400, "API key not valid. Please pass a valid API key.", "INVALID_ARGUMENT"): "not accepted",
        GeminiError(429, "limit: 5 requests per minute on Free Tier. Upgrade at https://ai.dev/rate-limit."): "too fast",
        GeminiError(429, "Resource exhausted"): "Too many requests",
        GeminiError(503, "high demand"): "busy",
        GeminiError(500, "internal"): "Google's side",
        GeminiError(404, "models/gemini-9 is not found"): "Model not found",
        ConnectionError("no route"): "Couldn't reach Gemini",
    }
    for e, want in cases.items():
        title, words = gemini_problem(e)
        assert want.lower() in title.lower(), (e, title)
        assert "http" not in words and "ai.dev" not in words


def test_thinking_that_no_longer_fits_is_taken_out_and_the_turn_tried_again():
    state = GameState(premade(), location="Road")
    state.gemini_history = [{"type": "user_input", "content": [{"type": "text", "text": "hi"}]}, thought(),
                            said("Hello.")]
    gm, fake = gm_with(GeminiError(400, "Corrupted thought signature."), answer(said("Go on.")), state=state)
    gm.state.gm_prefix = gm._prefix_key()  # (the same instructions: only the refusal takes it out)
    assert gm.turn("Onward.").error is None
    assert len(fake.sent) == 2 and not any(s["type"] == "thought" for s in fake.sent[1]["input"])


def test_new_instructions_take_the_old_thinking_out():
    state = GameState(premade(), location="Road")
    state.gemini_history = [{"type": "user_input", "content": [{"type": "text", "text": "hi"}]}, thought(),
                            said("Hello.")]
    state.gm_prefix = "from an older version"
    gm, fake = gm_with(answer(said("Go on.")), state=state)
    gm.turn("Onward.")
    assert not any(s["type"] == "thought" for s in fake.sent[0]["input"])


def test_a_long_story_is_folded_into_a_recap(monkeypatch):
    monkeypatch.setattr(gm_gemini, "COMPACT_TURNS", 3)
    monkeypatch.setattr(gm_gemini, "KEEP_TURNS", 1)
    gm, fake = gm_with(*[answer(thought(f"s{i}"), said(f"Scene {i}.")) for i in range(3)],
                       answer(said("Recap: Hanna Vell hired you to find Wren.")))
    for i in range(3):
        gm.turn(f"Turn {i}.")
    recap_request = fake.sent[-1]
    assert recap_request["model"] == "gemini-3.5-flash-lite" and "tools" not in recap_request
    assert "Scene 1." in recap_request["input"] and "Scene 2." not in recap_request["input"]
    assert gm.state.story_summary.startswith("Recap: Hanna Vell")
    history = gm.state.gemini_history
    assert history[0]["type"] == "user_input" and "Turn 2." in json.dumps(history[0])
    assert not any(s["type"] == "thought" for s in history)  # (made without the recap: taken out)
    fake.replies.append(answer(said("Onward.")))
    gm.turn("Turn 3.")
    assert "<recap>" in json.dumps(fake.sent[-1]["input"][0])  # (the recap leads the next request)


# ── The key ─────────────────────────────────────────────────────────────────
def test_a_gemini_key_has_its_own_private_file():
    assert settings.looks_like_key(KEY, "gemini") and not settings.looks_like_key("hello there", "gemini")
    assert not settings.looks_like_key("sk-ant-api03-0123456789abcdefghijklmnop", "gemini")
    settings.save_key(KEY, "gemini")
    assert settings.key_file("gemini").name == "gemini-key" and settings.saved_key("gemini") == KEY
    assert settings.saved_key() is None  # (not the Claude key)
    assert gm_gemini.key_source() == "file"


def test_a_gemini_key_set_for_other_programs_is_never_used(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setenv("GOOGLE_API_KEY", KEY)
    assert gm_gemini.key_source() is None and gm_gemini.api_key() is None
    monkeypatch.setenv("QUILL_BACKEND", "gemini")
    assert not make_game_master(GameState(premade(), location="Road"), Dice()).online  # (the player is asked)


@pytest.mark.parametrize(("reply", "tier"), [
    ({"steps": []}, "paid"),
    (GeminiError(429, "Rate limit exceeded for model gemini-4-neon (limit: 0 input tokens per minute on Free Tier)"),
     "free"),
    (GeminiError(400, "API key not valid. Please pass a valid API key.", "INVALID_ARGUMENT"), "bad"),
    (ConnectionError("offline"), "unknown"),
])
def test_the_key_check_tells_free_from_paid(monkeypatch, reply, tier):
    fake = FakeGemini(reply)
    monkeypatch.setattr(gm_gemini, "_post", fake)
    assert gm_gemini.check_key(KEY) == tier
    assert fake.sent[0]["model"] == gm_gemini.TIER_PROBE_MODEL


# ── Choosing Gemini ─────────────────────────────────────────────────────────
def test_the_backend_setting_picks_gemini_and_says_when_the_key_is_missing(monkeypatch):
    state = GameState(premade(), location="Road")
    monkeypatch.setenv("QUILL_BACKEND", "gemini")
    gm = make_game_master(state, Dice())
    assert isinstance(gm, GeminiGameMaster) and not gm.online
    assert "/apikey gemini" in offline_reason()
    settings.save_key(KEY, "gemini")
    gm = make_game_master(state, Dice())
    assert gm.online and gm.label == "Gemini 4 Hydrogen"


def test_a_gemini_story_stays_on_gemini_and_a_claude_story_moves_with_a_recap(monkeypatch):
    settings.save_key(KEY, "gemini")
    state = GameState(premade(), location="Road")
    state.gemini_history, state.gm_connection = [said("Hi.")], "gemini"
    assert isinstance(make_game_master(state, Dice()), GeminiGameMaster)  # (no setting: it stays)
    claude_story = GameState(premade(), location="Road")
    claude_story.gm_history = [{"role": "user", "content": "hi"}]
    claude_story.gm_connection = "api"
    claude_story.add_log("gm", "Hanna Vell asks for your help.")
    monkeypatch.setenv("QUILL_BACKEND", "gemini")
    gm = make_game_master(claude_story, Dice())
    assert isinstance(gm, GeminiGameMaster) and gm.moved_from == "api"
    assert claude_story.gm_history == [] and "Hanna Vell" in claude_story.story_summary


def test_set_value_switches_one_setting_on_and_keeps_the_rest():
    settings.write_default()
    settings.set_value("backend", "gemini")
    text = settings.FILE.read_text()
    lines = text.splitlines()
    assert 'backend = "gemini"' in lines and "# model = \"claude-sonnet-5-5\"" in lines
    assert sum(line.lstrip("# ").startswith("backend =") for line in lines) == 1  # (switched on, not added twice)
    assert settings.get("backend") == "gemini" and settings.problems() == []
    settings.set_value("backend", "cli")
    assert settings.get("backend") == "cli"


@pytest.fixture
def first_time(monkeypatch):
    """Playing for the very first time: no saves, the settings file just made, no GM yet."""
    monkeypatch.setattr(app_mod, "make_game_master", lambda s, d: GameMaster(s, d, client=None))


def _screen(app):
    return getattr(app.screen, "title_text", type(app.screen).__name__)


def test_the_first_start_asks_which_gm_and_claude_goes_on_as_before(first_time):
    app = DungeonApp(settings_made=True)
    seen = []
    run(app, [check(lambda a: seen.append(_screen(a))), lambda a, p: p.press("escape"),
              check(lambda a: seen.append(_screen(a))), lambda a, p: p.press("1"),
              check(lambda a: seen.append(_screen(a))), lambda a, p: p.press("escape"),
              check(lambda a: seen.append(_screen(a))), lambda a, p: p.press("2"),
              check(lambda a: seen.append(_screen(a)))])
    assert seen[0] == seen[1] == "🐉 Which GM do you want to use?"  # (Esc doesn't pick for you)
    assert seen[2] == seen[3] == "🐉 Which Claude?"  # (nor here: a model has to be picked)
    assert "Choose your hero" in seen[4] and settings.get("backend") is None
    assert settings.get("model") == "claude-haiku-5-5"


def test_choosing_gemini_asks_for_the_key_and_warns_about_a_free_one(first_time, monkeypatch):
    monkeypatch.setattr(app_mod, "gemini_check_key", lambda key: "free")
    app = DungeonApp(settings_made=True)
    seen = []

    async def type_key(a, p):
        a.screen.query_one("#key").value = KEY
        await p.press("enter")
        await p.pause(0.5)
    run(app, [lambda a, p: p.press("2"),
              check(lambda a: seen.append((type(a.screen).__name__, a.screen.kind))),
              type_key,
              check(lambda a: seen.append((_screen(a), str(a.screen.query_one("#choice-body").render())))),
              lambda a, p: p.press("enter"),
              check(lambda a: seen.append(_screen(a)))])
    assert seen[0] == ("KeyPrompt", "gemini")
    assert seen[1][0] == "🆓 This is a free Gemini key" and "20 GM requests a day" in seen[1][1]
    assert "moves down to the next one" in seen[1][1] and "storytelling may go down" in seen[1][1]
    assert "Choose your hero" in seen[2]  # (then on to the heroes)
    assert settings.get("backend") == "gemini" and settings.saved_key("gemini") == KEY
    assert KEY not in settings.FILE.read_text() and gm_gemini.saved_tier() == "free"


def test_a_key_google_refuses_is_asked_for_again(first_time, monkeypatch):
    monkeypatch.setattr(app_mod, "gemini_check_key", lambda key: "bad")
    app = DungeonApp(settings_made=True)
    seen = []

    async def type_key(a, p):
        a.screen.query_one("#key").value = KEY
        await p.press("enter")
        await p.pause(0.5)
    run(app, [lambda a, p: p.press("2"), type_key,
              check(lambda a: seen.append((isinstance(a.screen, KeyPrompt),
                                           str(a.screen.query_one("#key-problem").render()))))])
    assert seen[0][0] and "didn't accept" in seen[0][1] and settings.saved_key("gemini") is None


def test_the_gm_question_is_only_for_the_first_time(first_time):
    GameState(premade(), location="Road").save()  # (someone who has played before)
    app = DungeonApp(settings_made=True)
    seen = []
    run(app, [check(lambda a: seen.append(isinstance(a.screen, ChoicePrompt)))])
    assert seen == [False]


def test_switching_to_claude_asks_which_model_and_cancel_changes_nothing(first_time):
    used = []
    app = DungeonApp(settings_made=True)
    app.use_claude = lambda: used.append(settings.get("model"))
    run(app, [lambda a, p: p.press("1"), lambda a, p: p.press("1"),  # (the first start: Claude, Sonnet)
              check(lambda a: a.switch_gm()), lambda a, p: p.press("1"), lambda a, p: p.press("3"),
              check(lambda a: a.switch_gm()), lambda a, p: p.press("1"), lambda a, p: p.press("escape")])
    assert used == ["claude-opus-5-5"] and settings.get("model") == "claude-opus-5-5"

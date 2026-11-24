"""GM client tests using a fake Claude that returns scripted replies."""

import random

from anthropic.types import Message, TextBlock, ToolUseBlock, Usage

from dungeon import gm as gm_mod
from dungeon.character import premade
from dungeon.dice import Dice
from dungeon.gm import GameMaster
from dungeon.state import GameState


def reply(*blocks, stop="end_turn"):
    content = []
    for i, b in enumerate(blocks):
        if isinstance(b, str):
            content.append(TextBlock(type="text", text=b))
        else:
            name, args = b
            content.append(ToolUseBlock(type="tool_use", id=f"tool{i}", name=name, input=args))
    return Message(id="msg", type="message", role="assistant", model="claude-opus-5-5", content=content,
                   stop_reason=stop, stop_sequence=None,
                   usage=Usage(input_tokens=100, output_tokens=20, cache_read_input_tokens=1000))


class FakeStream:
    def __init__(self, message):
        self.message = message

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    @property
    def text_stream(self):
        for b in self.message.content:
            if b.type == "text":
                yield from (b.text[:3], b.text[3:])

    def get_final_message(self):
        return self.message


class FakeClient:
    def __init__(self, replies, fail=None):
        self.replies = list(replies)
        self.calls = []
        self.fail = fail
        self.messages = self

    def stream(self, **kwargs):
        self.calls.append({**kwargs, "messages": [dict(m) for m in kwargs["messages"]]})
        if self.fail:
            raise self.fail
        return FakeStream(self.replies.pop(0))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return reply("A recap.")


def make(replies, **kw):
    state = GameState(premade(), location="Road")
    client = FakeClient(replies, **kw)
    return state, client, GameMaster(state, Dice(random.Random(1)), client=client)


def test_plain_narration_streams_and_is_saved():
    state, client, gm = make([reply("The road is quiet. What do you do?")])
    chunks = []
    result = gm.turn("I walk north.", on_text=chunks.append)
    assert result.text == "The road is quiet. What do you do?"
    assert "".join(chunks) == result.text
    assert [m["role"] for m in state.gm_history] == ["user", "assistant"]
    call = client.calls[0]
    assert call["cache_control"] == {"type": "ephemeral"}
    assert call["output_config"] == {"effort": "low"}
    first = call["messages"][0]["content"]
    assert first[0]["text"].startswith("<state>") and first[-1]["text"] == "I walk north."
    assert state.gm_usage["cache_read_input_tokens"] == 1000


def test_tool_calls_run_locally_and_results_go_back():
    state, client, gm = make([
        reply("Goblins!", ("start_combat", {"enemies": [{"kind": "goblin", "count": 2}]}), stop="tool_use"),
        reply("They snarl at you."),
    ])
    seen = []
    result = gm.turn("I open the door.", on_events=seen.extend)
    assert state.encounter is not None and len(state.encounter.enemies()) == 2
    assert seen and result.text == "Goblins!They snarl at you."
    tool_result = state.gm_history[2]["content"][0]
    assert tool_result["type"] == "tool_result" and "Combat started" in tool_result["content"]
    assert [m["role"] for m in state.gm_history] == ["user", "assistant", "user", "assistant"]


def test_bad_tool_call_is_reported_as_error():
    state, client, gm = make([
        reply(("start_combat", {"enemies": [{"kind": "tarrasque"}]}), stop="tool_use"),
        reply("Never mind."),
    ])
    gm.turn("Hi")
    assert state.gm_history[2]["content"][0]["is_error"] is True


def test_state_only_resent_when_it_changes():
    state, client, gm = make([reply("One."), reply("Two."), reply("Three.")])
    gm.turn("a")
    gm.turn("b")
    assert not client.calls[1]["messages"][2]["content"][0]["text"].startswith("<state>")
    state.character.hp -= 3
    gm.turn("c")
    assert client.calls[2]["messages"][4]["content"][0]["text"].startswith("<state>")


def test_mechanics_are_sent_in_one_block():
    state, client, gm = make([reply("Ouch.")])
    gm.turn(None, ["PC attacks Goblin: hit", "Goblin takes 7 piercing"])
    blocks = client.calls[0]["messages"][0]["content"]
    assert any(b["text"].startswith("<mechanics>") and "Goblin takes 7" in b["text"] for b in blocks)


def test_api_failure_rolls_back_history():
    state, client, gm = make([], fail=ConnectionError("down"))
    result = gm.turn("hello")
    assert result.error and state.gm_history == []


def test_offline_without_client(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    gm = GameMaster(GameState(premade()), Dice())
    assert not gm.online and gm.turn("hi").error


def test_compaction_folds_old_history_into_recap(monkeypatch):
    monkeypatch.setattr(gm_mod, "COMPACT_AT", 6)
    monkeypatch.setattr(gm_mod, "KEEP_RECENT", 2)
    state, client, gm = make([reply(f"Scene {i}.") for i in range(4)])
    for i in range(3):
        gm.turn(f"turn {i}")
    assert state.story_summary == "A recap."
    assert state.gm_history[0]["role"] == "user" and len(state.gm_history) == 2
    stream_calls = [c for c in client.calls if "tools" in c]
    gm.turn("after")
    system = [c for c in client.calls if "tools" in c][-1]["system"]
    assert "A recap." in system[-1]["text"]
    assert len(stream_calls) == 3


def test_cost_estimate():
    state, client, gm = make([reply("x")])
    gm.turn("y")
    # 100 in * $4 + 1000 cached * $0.20 + 20 out * $20, per million
    assert abs(gm.cost() - (100 * 4 + 1000 * 0.2 + 20 * 20) / 1e6) < 1e-12


def test_backend_choice(monkeypatch):
    from dungeon.gm import make_game_master
    state = GameState(premade())
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.delenv("DUNGEON_BACKEND", raising=False)
    assert make_game_master(state, Dice()).backend == "api"
    monkeypatch.setenv("DUNGEON_BACKEND", "cli")
    assert make_game_master(state, Dice()).backend == "cli"
    monkeypatch.delenv("DUNGEON_BACKEND")
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    gm = make_game_master(state, Dice())
    assert gm.backend == "cli" and gm.online and not gm.started
    state.gm_session_id = "abc"
    assert gm.started


def test_recap_reaches_both_backends_and_resumes_instead_of_restarting(monkeypatch):
    from dungeon.gm import OPENING, RESUME, opening_prompt
    from dungeon.gm_cli import CLIGameMaster
    state = GameState(premade())
    assert opening_prompt(state) == OPENING
    state.story_summary = "Thalia rescued a carter from goblins."
    assert opening_prompt(state) == RESUME
    opts = CLIGameMaster(state, Dice())._options()
    assert "rescued a carter" in opts.system_prompt

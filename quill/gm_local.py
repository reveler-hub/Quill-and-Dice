"""The Game Master through a model running on the player's own computer (experimental).

Ollama, LM Studio and llama.cpp's server all speak the "OpenAI-compatible" chat format, so one connection covers
them: the game sends the conversation to <local_url>/chat/completions with the game's actions as tools, and does
every roll and sum as with Claude and Gemini. The conversation is kept in the save (state.local_history).

Experimental: how well a model plays isn't tested (small models often forget the actions or the rules), but the
game checks every action, so a weak model makes a poorer story, never wrong dice or free gold. Things handled here:
- Reasoning models (Qwen3 and others) may put their thinking in <think>...</think>: it's never shown or kept.
- An action whose arguments aren't valid JSON gets an error back, so the model can try again.
- Local memory windows are small (Ollama's default is a few thousand tokens, below the GM's ~6,500 of instructions
  and actions), so the story is recapped sooner, and the player is told if the model seems to see only part of it.
- There's no key and no bill: the cost readout stays empty.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable

from . import gm_tools, settings
from .dice import Dice
from .events import Event, untagged
from .gm import (
    CUT_OFF,
    MAX_TOOL_ROUNDS,
    Narration,
    TurnResult,
    opening_prompt,
    plain_words,
    recap_block,
    recap_prompt,
    system_prompt,
    user_blocks,
)
from .state import GameState

DEFAULT_URL = "http://localhost:11434/v1"  # Ollama on this computer
MAX_TOKENS = 2048
COMPACT_TURNS = 12  # player turns in the history before older ones are folded into a recap (small memories)
KEEP_TURNS = 4
TIMEOUT = 600  # a turn on an ordinary computer can take minutes
CONTEXT_HINT = ("The local model seems to see only part of the GM's instructions, so it may ignore the rules or the "
                "game's actions. Give it a bigger memory window: for Ollama, set OLLAMA_CONTEXT_LENGTH=16384 on the "
                "computer running it and restart Ollama.")


class LocalError(Exception):
    """The local model's server answered with an error: its HTTP status and its own words."""

    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status, self.message = status, message


def url() -> str:
    return (settings.get("local_url") or DEFAULT_URL).rstrip("/")


def model() -> str | None:
    return settings.get("local_model")


def configured() -> bool:
    return bool(model())


def valid_url(text: str) -> bool:
    """An http(s) address, on this computer or another one (the player's own network)."""
    return bool(re.fullmatch(r"https?://[\w.\-\[\]:]+(:\d+)?(/[\w.\-/]*)?", text.strip()))


def _request(path: str, body: dict | None, base: str, timeout: float = TIMEOUT) -> dict:
    """One request to the local server. Raises LocalError (it answered no) or ConnectionError (no answer)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{base}/{path}", data=data, method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as reply:  # (the player's own address)
            return json.loads(reply.read())
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            err = json.loads(raw).get("error")
            message = err.get("message") if isinstance(err, dict) else err
        except (ValueError, AttributeError):
            message = None
        raise LocalError(e.code, str(message or raw[:300])) from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise ConnectionError(str(getattr(e, "reason", e))) from None


def check(base: str, name: str, get: Callable[..., dict] | None = None) -> tuple[str, str]:
    """Whether the server at base answers and has the model: ("ok", ""), ("no-model", the models it has) or
    ("unreachable", why)."""
    try:
        listing = (get or _request)("models", None, base.rstrip("/"), 15)
    except (LocalError, ConnectionError) as e:
        return "unreachable", str(e)
    models = [m.get("id") for m in listing.get("data") or [] if isinstance(m, dict)]
    if name in models or f"{name}:latest" in models:
        return "ok", ""
    return "no-model", ", ".join(str(m) for m in models[:12]) or "none"


TOOLS = [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""),
                                           "parameters": t["input_schema"]}} for t in gm_tools.TOOLS]
_THINK = re.compile(r"<think>.*?</think>\s*", re.DOTALL)


def visible(text: str | None) -> str:
    """The model's reply without any <think> reasoning (also when only the closing tag came through)."""
    text = _THINK.sub("", text or "")
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]
    if "<think>" in text:  # (cut off mid-thought)
        text = text.split("<think>", 1)[0]
    return text.strip()


class LocalGameMaster:
    backend = "local"

    def __init__(self, state: GameState, dice: Dice, base: str | None = None, name: str | None = None,
                 post: Callable[..., dict] | None = None):
        self.state, self.dice = state, dice
        self.base = (base or url()).rstrip("/")
        self.model = name or model()
        self._post = post or _request
        self._last_state_sent: tuple[str, str] | None = None
        self._told_context = False

    online = property(lambda self: bool(self.model))
    label = property(lambda self: f"{self.model} (local)")
    started = property(lambda self: bool(self.state.local_history))

    def close(self) -> None:
        pass

    def cost(self) -> None:
        return None  # (your own computer: no bill)

    def opening(self, **callbacks) -> TurnResult:
        return self.turn(opening_prompt(self.state), **callbacks)

    # ── One player turn ─────────────────────────────────────────────────────
    def turn(self, player_text: str | None, mechanics: list[str] | None = None,
             on_text: Callable[[str], None] | None = None,
             on_events: Callable[[list[Event]], None] | None = None,
             on_text_start: Callable[[], None] | None = None) -> TurnResult:
        if not self.online:
            return TurnResult(error="The GM is offline. Set up your local model with /switchgm.")
        gm_tools.new_reply(self.state)
        history = self.state.local_history
        if not history:
            self._last_state_sent = None
        blocks, self._last_state_sent = user_blocks(self.state, self._last_state_sent, player_text, mechanics)
        checkpoint = len(history)
        history.append({"role": "user", "content": "\n\n".join(b["text"] for b in blocks)})
        result = TurnResult()
        narration = Narration(on_text, on_text_start, self.state.character.name)
        safe = None  # the history's length after the last action results: past here, actions changed the game
        try:
            for _ in range(MAX_TOOL_ROUNDS):
                message = self._call(result)
                text = visible(message.get("content"))
                calls = [c for c in message.get("tool_calls") or [] if isinstance(c, dict)]
                if text:
                    narration.text_start()
                    narration.chunk(text)
                if calls:
                    narration.tool_start()
                narration.finish()
                result.text = narration.text
                history.append({"role": "assistant", "content": text,
                                **({"tool_calls": calls} if calls else {})})
                if not calls:
                    break
                for i, call in enumerate(calls):
                    fn = call.get("function") or {}
                    name = str(fn.get("name"))
                    call_id = str(call.get("id") or f"call_{len(history)}_{i}")
                    call["id"] = call_id  # (some servers leave it out; the result must name it)
                    try:
                        args = fn.get("arguments")
                        args = json.loads(args) if isinstance(args, str) else (args or {})
                        if not isinstance(args, dict):
                            raise TypeError
                    except (ValueError, TypeError):
                        summary, events = "error: the arguments weren't valid JSON; call it again with valid JSON", []
                    else:
                        summary, events = gm_tools.dispatch(self.state, self.dice, name, args)
                    result.events += events
                    if on_events and events:
                        on_events(events)
                    history.append({"role": "tool", "tool_call_id": call_id, "name": name,
                                    "content": untagged(summary)})
                safe = len(history)
            else:
                result.error_title = "The GM got stuck"
                result.error = ("The GM took too many steps on that turn and was stopped. What it did so far has "
                                "happened. Choose Retry to let it carry on.")
        except Exception as e:  # noqa: BLE001 - no answer, a missing model: undo the half-finished turn
            if safe is None:
                del history[checkpoint:]
                self._last_state_sent = None
                result.unheard = True
            else:  # actions already ran (loot given, damage dealt): keep them, so the GM remembers doing it
                del history[safe:]
                history.append({"role": "assistant", "content": CUT_OFF})
            result.error_title, result.error = local_problem(e, self.base, self.model)
            return result
        self.state.gm_connection = "local"
        if history and history[-1].get("role") == "tool":  # (the step limit: close the turn)
            history.append({"role": "assistant", "content": "(The GM pauses.)"})
        self._maybe_compact()
        return result

    # ── Internals ───────────────────────────────────────────────────────────
    def _messages(self) -> list[dict]:
        """The instructions, then the history, with the recap (if any) at the front of the first player message."""
        history = self.state.local_history
        recap = recap_block(self.state)
        if recap and history:
            history = [{**history[0], "content": recap["text"] + "\n\n" + history[0]["content"]}] + history[1:]
        return [{"role": "system", "content": system_prompt()}] + history

    def _call(self, result: TurnResult) -> dict:
        body = {"model": self.model, "messages": self._messages(), "tools": TOOLS, "max_tokens": MAX_TOKENS,
                "stream": False}
        out = self._post("chat/completions", body, self.base)
        self._check_context(out.get("usage"), body, result)
        choices = out.get("choices")
        message = choices[0].get("message") if isinstance(choices, list) and choices else None
        return message if isinstance(message, dict) else {}

    def _check_context(self, usage, body: dict, result: TurnResult) -> None:
        """Say once if the model read far fewer tokens than were sent: its memory window cut the start off."""
        if self._told_context or not isinstance(usage, dict) or not isinstance(usage.get("prompt_tokens"), int):
            return
        sent = len(json.dumps(body["messages"])) + len(json.dumps(body["tools"]))
        if usage["prompt_tokens"] < sent / 4 * 0.6:  # (about 4 characters a token; well under: cut off)
            self._told_context = True
            result.note = CONTEXT_HINT

    def _maybe_compact(self) -> None:
        """Fold old turns into a short recap so the conversation fits the model's memory (as for Claude)."""
        history = self.state.local_history
        starts = [i for i, m in enumerate(history) if m.get("role") == "user"]
        if len(starts) < COMPACT_TURNS:
            return
        cut = starts[-KEEP_TURNS]
        prompt = recap_prompt(self.state.story_summary, _transcript(history[:cut]))
        try:
            out = self._post("chat/completions", {"model": self.model, "max_tokens": 1024, "stream": False,
                                                  "messages": [{"role": "user", "content": prompt}]}, self.base)
            recap = visible(out["choices"][0]["message"]["content"])
        except Exception:  # noqa: BLE001 - (any failure: try again next turn)
            return
        if not recap:
            return
        self.state.story_summary = recap
        del history[:cut]
        self._last_state_sent = None


def _transcript(messages: list[dict]) -> str:
    lines = []
    for m in messages:
        role = m.get("role")
        if role == "user":
            lines.append(f"Player/app: {m.get('content', '')}")
        elif role == "assistant":
            if m.get("content"):
                lines.append(f"GM: {m['content']}")
            for c in m.get("tool_calls") or []:
                fn = c.get("function") or {}
                lines.append(f"GM tool {fn.get('name')}: {fn.get('arguments')}")
        elif role == "tool":
            lines.append(f"Result: {m.get('content', '')}")
    return "\n".join(lines)


def local_problem(e: Exception, base: str, name: str | None) -> tuple[str, str]:
    """A failed request to the local model, as (a title, plain words for the player: what happened and what to do)."""
    if isinstance(e, ConnectionError):
        return "Couldn't reach the local model", (
            f"The game couldn't reach {base}. Check the computer running the model is on, the program (e.g. Ollama) "
            "is running, and, if it's another computer, that it accepts connections from your network "
            "(OLLAMA_HOST=0.0.0.0, and port 11434 allowed through its firewall). Then choose Retry.")
    if not isinstance(e, LocalError):
        return "The GM ran into a problem", f"{type(e).__name__}: {plain_words(str(e)) or 'no details'}."
    said = plain_words(e.message)
    says = f' The server says: "{said}."' if said else ""
    if e.status == 404 or "not found" in e.message.lower():
        return "Model not found", (f"The server doesn't have the model {name}. For Ollama, run `ollama pull {name}` "
                                   "on the computer running it, or pick another model with /switchgm." + says)
    if "does not support tools" in e.message.lower() or ("tool" in e.message.lower() and e.status == 400):
        return "This model can't use the game's actions", (
            f"{name} doesn't support tools (the game's actions), which the GM needs. Pick a model that does, e.g. "
            "qwen3:8b, with /switchgm." + says)
    if e.status >= 500:
        return "The local model ran into a problem", (
            "The program running the model hit a problem (it may have run out of memory). Try again, or a smaller "
            "model." + says)
    return "The local model couldn't take that turn", "The server turned down this turn's request." + says

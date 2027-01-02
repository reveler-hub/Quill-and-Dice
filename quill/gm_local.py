"""The Game Master through a model running on the player's own computer (experimental), or through OpenRouter.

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

OpenRouter (one API key for hundreds of models, paid as you go) speaks the same format, so the same GM serves it
with provider="openrouter". The differences:
- The address is fixed (OPENROUTER_URL) and can't be edited, and _request only ever sends a key there, over https:
  the player's key can't be sent anywhere else.
- Its models have big memories: the story is recapped as late as with Gemini and ChatGPT, with no memory hint.
- Each reply says what it cost (usage.cost), and the readout adds those up (state.gm_usage["openrouter_cost"]).
- Claude and Gemini models through it are told to cache the instructions (cache_control), which makes them cheaper.
- It follows the effort setting (low by default, as for every GM), not the account's own default (medium): models
  that don't reason ignore it.
- Which models exist, can use the game's actions ("tools") and what they cost comes from OpenRouter's public model
  list (models_list), which needs no key.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable

from . import gm_tools, notebook, settings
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
    tidy_reply,
    user_blocks,
)
from .state import GameState

DEFAULT_URL = "http://localhost:11434/v1"  # Ollama on this computer
OPENROUTER_URL = "https://openrouter.ai/api/v1"
OPENROUTER_HEADERS = {"X-Title": "Quill & Dice", "HTTP-Referer": "https://github.com/reveler-hub/Quill-and-Dice"}
OPENROUTER_MODEL = "deepseek/deepseek-v4-flash"  # the default: cheap, and good with the game's actions
# The models /switchgm offers first, with a word on each (any other can be typed). Checked against the live list,
# so one OpenRouter drops just isn't offered.
RECOMMENDED = (("nvidia/nemotron-3.5-super-vl:free", "free, slower, with a daily limit"),
               ("deepseek/deepseek-v4-flash", "cheap, and good"),
               ("deepseek/deepseek-v4-pro", "a better storyteller, still cheap"),
               ("anthropic/claude-haiku-5.5", "cheap and quick, OK at storytelling"),
               ("anthropic/claude-sonnet-5.5", "the strongest here, and dearer"))
TURN_TOKENS = (30_000, 800)  # a rough GM turn (read, written), for the price guess: caching often makes it less
MAX_TOKENS = 2048
COMPACT_TURNS = 12  # player turns in the history before older ones are folded into a recap (small memories)
KEEP_TURNS = 4
TIMEOUT = 600  # a turn on an ordinary computer can take minutes
CONTEXT_HINT = ("The local model seems to see only part of the GM's instructions, so it may ignore the rules or the "
                "game's actions. Give it a bigger memory window: for Ollama, set OLLAMA_CONTEXT_LENGTH=16384 on the "
                "computer running it and restart Ollama.")


class EmptyReply(Exception):
    """The model answered with nothing at all, twice: no story and no actions."""


class Refused(Exception):
    """The model's safety filter turned the turn down (finish_reason content_filter): asking again won't help."""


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


def openrouter_model() -> str:
    return settings.get("openrouter_model") or OPENROUTER_MODEL


def openrouter_key() -> str | None:
    return settings.saved_key("openrouter")


def openrouter_configured() -> bool:
    return bool(openrouter_key())


def valid_url(text: str) -> bool:
    """An http(s) address, on this computer or another one (the player's own network)."""
    return bool(re.fullmatch(r"https?://[\w.\-\[\]:]+(:\d+)?(/[\w.\-/]*)?", text.strip()))


def headers_for(base: str, key: str | None) -> dict[str, str]:
    """A request's headers: the key (and OpenRouter's app headers) only for OpenRouter's own address. Raises
    ValueError for a key going anywhere else."""
    headers = {"Content-Type": "application/json"}
    if base == OPENROUTER_URL:
        headers |= OPENROUTER_HEADERS
        if key:
            headers["Authorization"] = f"Bearer {key}"
    elif key:
        raise ValueError("An API key is only ever sent to OpenRouter.")
    return headers


def _request(path: str, body: dict | None, base: str, timeout: float = TIMEOUT, key: str | None = None) -> dict:
    """One request to the local server, or OpenRouter. Raises LocalError (it answered no) or ConnectionError (no
    answer). A key is only ever sent to OpenRouter's own address."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{base}/{path}", data=data, method="POST" if data else "GET",
                                 headers=headers_for(base, key))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as reply:  # (the player's own address, or OpenRouter's)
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


def models_list(get: Callable[..., dict] | None = None) -> dict[str, dict]:
    """OpenRouter's models (public, no key needed): {id: {"tools": can use the game's actions, "in"/"out": dollars
    per million tokens}}. Raises LocalError or ConnectionError."""
    listing = (get or _request)("models", None, OPENROUTER_URL, 20)
    found = {}
    for m in listing.get("data") or []:
        if not isinstance(m, dict) or not isinstance(m.get("id"), str):
            continue
        price = m.get("pricing") if isinstance(m.get("pricing"), dict) else {}
        try:
            cost = float(price.get("prompt") or 0) * 1e6, float(price.get("completion") or 0) * 1e6
        except (TypeError, ValueError):
            cost = (0.0, 0.0)
        found[m["id"]] = {"tools": "tools" in (m.get("supported_parameters") or []), "in": cost[0], "out": cost[1]}
    return found


def price_guess(info: dict) -> str:
    """A model's price in plain words: "free", or roughly what a turn costs."""
    if not info["in"] and not info["out"]:
        return "free"
    turn = (TURN_TOKENS[0] * info["in"] + TURN_TOKENS[1] * info["out"]) / 1e6
    return f"about {turn * 100:.1f}¢ a turn" if turn < 0.1 else f"about ${turn:.2f} a turn"


def check_openrouter_key(key: str, get: Callable[..., dict] | None = None) -> str:
    """Whether OpenRouter accepts a key: "ok", "bad", or "unknown" (it couldn't be asked just now)."""
    try:
        (get or _request)("key", None, OPENROUTER_URL, 15, key=key)
    except LocalError as e:
        return "bad" if e.status in (401, 403) else "unknown"
    except ConnectionError:
        return "unknown"
    return "ok"


TOOLS = [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""),
                                           "parameters": t["input_schema"]}} for t in gm_tools.TOOLS]
_THINK = re.compile(r"<think>.*?</think>\s*", re.DOTALL)


# Somewhere to think before the story (from r/aigamedev): a <notes>...</notes> block at the start of a reply,
# kept in the GM's memory and never shown. Mistral, GPT-4o mini and Gemini Flash Lite used it for the planning
# that otherwise leaks into the story; DeepSeek ignores it (it uses the actions' private_note instead).
NOTES_PROMPT = ("Start every reply with a <notes>...</notes> block: think there first about whose turn it is, what "
                "the rules allow and which actions to call. The player never sees it. Everything after </notes> is "
                "the story, written to the player, with no planning in it.\n\n")
_NOTES = re.compile(r"<notes>.*?</notes>", re.DOTALL | re.IGNORECASE)
_OPEN_NOTES = re.compile(r"<notes>.*?(?:\n\s*\n|\Z)", re.DOTALL | re.IGNORECASE)  # (never closed: just its paragraph)


def split_notes(text: str) -> tuple[str, str]:
    """The reply's <notes> (the GM's own, to remember) and the story without them."""
    notes = [m.group(0) for m in _NOTES.finditer(text)]
    story = _NOTES.sub("\n\n", text)
    unclosed = _OPEN_NOTES.search(story)
    if unclosed:
        notes.append(unclosed.group(0).strip() + "</notes>")
        story = story[:unclosed.start()] + "\n\n" + story[unclosed.end():]
    story = re.sub(r"\n\s*\n(\s*\n)+", "\n\n", story.replace("</notes>", "")).strip()
    return "\n".join(notes), story


def visible(text: str | None) -> str:
    """The model's reply without any <think> reasoning (also when only the closing tag came through)."""
    text = _THINK.sub("", text or "")
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]
    if "<think>" in text:  # (cut off mid-thought)
        text = text.split("<think>", 1)[0]
    return text.strip()


class LocalGameMaster:
    def __init__(self, state: GameState, dice: Dice, base: str | None = None, name: str | None = None,
                 post: Callable[..., dict] | None = None, provider: str = "local", key: str | None = None):
        self.state, self.dice = state, dice
        self.backend = provider
        if provider == "openrouter":
            self.base, self.model = OPENROUTER_URL, name or openrouter_model()
            self.key = key or openrouter_key()
            self.compact_turns, self.keep_turns = 40, 10  # (big memories, like Gemini's and ChatGPT's)
        else:
            self.base, self.model, self.key = (base or url()).rstrip("/"), name or model(), None
            self.compact_turns, self.keep_turns = COMPACT_TURNS, KEEP_TURNS
        self._post = post or _request
        self._last_state_sent: tuple[str, ...] | None = None
        self._told_context = False

    online = property(lambda self: bool(self.model) and (self.backend == "local" or bool(self.key)))
    label = property(lambda self: f"{self.model} ({'OpenRouter' if self.backend == 'openrouter' else 'local'})")
    started = property(lambda self: bool(self.state.local_history))

    def close(self) -> None:
        pass

    def cost(self) -> float | None:
        """What OpenRouter says the story has cost so far; None for a local model (your own computer: no bill)."""
        if self.backend != "openrouter":
            return None
        spent = self.state.gm_usage.get("openrouter_cost")
        return spent if isinstance(spent, int | float) else 0.0

    def _send(self, body: dict) -> dict:
        """One request, with the key for OpenRouter (whose replies say what they cost: added to the readout)."""
        if self.backend != "openrouter":
            return self._post("chat/completions", body, self.base)
        effort = settings.get("effort") or "low"
        out = self._post("chat/completions", {**body, "usage": {"include": True},
                                              "reasoning": {"effort": "xhigh" if effort == "max" else effort}},
                         self.base, key=self.key)
        cost = (out.get("usage") or {}).get("cost") if isinstance(out.get("usage"), dict) else None
        if isinstance(cost, int | float) and not isinstance(cost, bool) and cost > 0:
            self.state.gm_usage["openrouter_cost"] = (self.cost() or 0.0) + cost
        return out

    def opening(self, **callbacks) -> TurnResult:
        return self.turn(opening_prompt(self.state), **callbacks)

    # ── One player turn ─────────────────────────────────────────────────────
    def turn(self, player_text: str | None, mechanics: list[str] | None = None,
             on_text: Callable[[str], None] | None = None,
             on_events: Callable[[list[Event]], None] | None = None,
             on_text_start: Callable[[], None] | None = None) -> TurnResult:
        if not self.online:
            return TurnResult(error="The GM is offline. Add your OpenRouter key with /apikey openrouter."
                              if self.backend == "openrouter" else
                              "The GM is offline. Set up your local model with /switchgm.")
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
                notes, text = split_notes(visible(message.get("content")))
                calls = [c for c in message.get("tool_calls") or [] if isinstance(c, dict)]
                if not text and not calls and safe is None:  # (nothing, or only notes: busy free models do this)
                    message = self._call(result)  # (ask once more)
                    notes, text = split_notes(visible(message.get("content")))
                    calls = [c for c in message.get("tool_calls") or [] if isinstance(c, dict)]
                    if not text and not calls:
                        raise EmptyReply
                if calls:
                    text = tidy_reply(text, any((c.get("function") or {}).get("name") == "end_player_turn"
                                                for c in calls))
                if text:
                    narration.text_start()
                    narration.chunk(text)
                if calls:
                    narration.tool_start()
                narration.finish()
                result.text = narration.text
                history.append({"role": "assistant", "content": "\n\n".join(x for x in (notes, text) if x),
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
                        summary, events = gm_tools.gm_call(self.state, self.dice, name, args)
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
            result.error_title, result.error = local_problem(e, self.base, self.model, self.backend)
            return result
        self.state.gm_connection = self.backend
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
        # (Claude refuses any turn whose instructions ask it to think in a <notes> block first, so it doesn't get
        # them: it keeps its planning out of the story anyway, and every action has a private_note)
        notes = "" if self.model.startswith("anthropic/") else NOTES_PROMPT
        system: str | list = notes + system_prompt()
        if self.backend == "openrouter" and self.model.startswith(("anthropic/", "google/gemini")):
            # (these models only cache what's marked: the instructions are the same every turn)
            system = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
        return [{"role": "system", "content": system}] + history

    def _call(self, result: TurnResult) -> dict:
        body = {"model": self.model, "messages": self._messages(), "tools": TOOLS, "max_tokens": MAX_TOKENS,
                "stream": False}
        out = self._send(body)
        if self.backend == "local":
            self._check_context(out.get("usage"), body, result)
        choices = out.get("choices")
        if isinstance(choices, list) and choices and isinstance(choices[0], dict) \
                and choices[0].get("finish_reason") == "content_filter":
            raise Refused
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
        if len(starts) < self.compact_turns:
            return
        cut = starts[-self.keep_turns]
        prompt = recap_prompt(self.state.story_summary, _transcript(history[:cut]), notebook.gm_text(self.state))
        try:
            out = self._send({"model": self.model, "max_tokens": 1024, "stream": False,
                              "messages": [{"role": "user", "content": prompt}]})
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


def local_problem(e: Exception, base: str, name: str | None, provider: str = "local") -> tuple[str, str]:
    """A failed request to the local model, as (a title, plain words for the player: what happened and what to do)."""
    if isinstance(e, Refused):
        return "The GM refused this turn", (f"{name}'s safety filter turned the turn down, so nothing happened. Try "
                                            "saying it another way, or pick another model with /switchgm.")
    if isinstance(e, EmptyReply):
        return "The GM gave an empty answer", (f"{name} sent back nothing this turn, twice. Models sometimes do "
                                               "this when they're busy (free ones most). Choose Retry, or pick "
                                               "another model with /switchgm.")
    if provider == "openrouter":
        return openrouter_problem(e, name)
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


def openrouter_problem(e: Exception, name: str | None) -> tuple[str, str]:
    """A failed request to OpenRouter, as (a title, plain words: what happened and what to do)."""
    if isinstance(e, ConnectionError):
        return "Couldn't reach OpenRouter", ("The game couldn't reach OpenRouter. Check your internet connection, "
                                             "then choose Retry.")
    if not isinstance(e, LocalError):
        return "The GM ran into a problem", f"{type(e).__name__}: {plain_words(str(e)) or 'no details'}."
    said = plain_words(e.message)
    says = f' OpenRouter says: "{said}."' if said else ""
    low = e.message.lower()
    if e.status == 401:
        return "OpenRouter didn't accept the key", ("Your OpenRouter key was turned down: it may have been "
                                                    "deleted, or mistyped. Make a new one on OpenRouter's Keys page "
                                                    "and add it with /apikey openrouter." + says)
    if e.status == 402:
        return "Out of OpenRouter credit", ("Your OpenRouter account has run out of credit. Add some on "
                                            "OpenRouter's Credits page, or pick a free model with /switchgm, then "
                                            "choose Retry." + says)
    if e.status == 429:
        return "OpenRouter says to wait", ("Too many turns in a short time, or a free model's daily limit was "
                                           "reached. Wait a little and choose Retry, or pick another model with "
                                           "/switchgm." + says)
    if "tool" in low and e.status in (400, 404):
        return "This model can't use the game's actions", (f"{name} can't use tools (the game's actions), which "
                                                           "the GM needs. Pick another model with /switchgm." + says)
    if e.status in (400, 404) and ("model" in low or "not found" in low or "not a valid" in low):
        return "Model not found", (f"OpenRouter doesn't have a model called {name} (it may have been removed). "
                                   "Pick another with /switchgm." + says)
    if e.status >= 500:
        return "The model's service had a problem", ("The company running this model had a problem, or is "
                                                     "busy. Choose Retry, or pick another model with /switchgm."
                                                     + says)
    return "OpenRouter couldn't take that turn", "OpenRouter turned down this turn's request." + says

"""The Game Master through Google's Gemini, with the player's own Gemini API key.

It works like the Claude API GM (gm.py): the game keeps the whole conversation in the save (state.gemini_history)
and sends it each turn, Gemini answers with narration and calls the game's actions (gm_tools), and the game does
every roll and sum. It uses Google's Interactions API with store=false, so nothing is kept on Google's side.

What was found testing it (Dec 2026, see TODO.md):
- Gemini saves its reasoning as "thought" steps with a signature. They may be left out (after a recap, or new
  instructions), but never changed: a changed one is refused ("Corrupted thought signature").
- Caching is automatic ("implicit"), reported in usage.total_cached_tokens.
- A free-tier key allows about 20 requests a day per model, and 5 a minute; a turn with a roll takes 2-3.
  check_key spots a free key when the player enters it, so the game can tell them.
- The GM starts with the best model on the ladder (MODELS) and moves down a step when one is busy or its free
  daily limit is used up, so a free key keeps playing longer (each model has its own daily limit).

The key comes only from where the game keeps it (settings.key_file("gemini")), never from the environment: the
player is always asked for it.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable

from . import gm_tools, notebook, settings
from .dice import Dice
from .events import Event, untagged
from .gm import (
    CUT_OFF,
    MAX_TOOL_ROUNDS,
    PRICES,
    Narration,
    TurnResult,
    _priced,
    opening_prompt,
    plain_words,
    recap_block,
    recap_prompt,
    system_prompt,
    user_blocks,
)
from .state import GameState

BASE = "https://generativelanguage.googleapis.com/v1beta"
# The ladder, best first: when a model is busy (503) or its free daily limit is used up (429), the turn goes to the
# next one down instead of failing. Each model has its own free daily limit; Gemini 4 Neon, Carbon and Argon have
# no free tier at all. (The newer models were often "busy" for free keys in testing, Dec 2026.)
MODELS = ("gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3-flash-preview",
          "gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
DEFAULT_MODEL = MODELS[0]
RECAP_MODEL = "gemini-3.5-flash-lite"  # writes the recaps: cheap, and a plain summary doesn't need more
TIER_PROBE_MODEL = "gemini-4-neon"  # has no free quota at all, so asking it tells a free key from a paid one
MAX_TOKENS = 4096
COMPACT_TURNS = 40  # player turns in the history before older ones are folded into a recap
KEEP_TURNS = 10  # player turns kept as they were after that
LEVELS = {"low": "low", "medium": "medium", "high": "high", "xhigh": "high", "max": "high"}
TIMEOUT = 180
# A free key allows 5 requests a minute: on one, requests are kept at least this many seconds apart (the player sees
# "The GM is thinking"), so a quick player never hits the limit. If Google says "too fast" anyway, the game waits a
# little longer and tries once more by itself.
PACE = 12.5
_now, _sleep = time.monotonic, time.sleep  # (tests replace these)
_last_sent = [float("-inf")]  # when the last request went (for every GM: the limit is per key's project)


class GeminiError(Exception):
    """Gemini answered with an error: its HTTP status and its own words."""

    def __init__(self, status: int, message: str, code: str = ""):
        super().__init__(f"HTTP {status}: {message}")
        self.status, self.message, self.code = status, message, code


# ── The key ─────────────────────────────────────────────────────────────────
def key_source() -> str | None:
    """Where the Gemini key comes from: "file" (the one the player gave the game), or None. Nowhere else: a
    GEMINI_API_KEY set for other programs is left alone, so the player is always asked."""
    return "file" if settings.saved_key("gemini") else None


def api_key() -> str | None:
    return settings.saved_key("gemini")


def tier_file():
    """Where the game notes whether the saved Gemini key is "free" or "paid": gemini-tier, next to the key."""
    return settings.key_file("gemini").with_name("gemini-tier")


def saved_tier() -> str | None:
    try:
        tier = tier_file().read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return tier if tier in ("free", "paid") else None


def save_tier(tier: str | None) -> None:
    """Note the key's tier ("free" or "paid"); anything else (a new key not checked, or forgotten) clears it."""
    try:
        if tier in ("free", "paid"):
            tier_file().write_text(tier + "\n", encoding="utf-8")
        else:
            tier_file().unlink(missing_ok=True)
    except OSError:
        pass  # (then the game just doesn't know, and learns it from Google's answers)


def _post(path: str, body: dict, key: str, timeout: float = TIMEOUT) -> dict:
    """One request to Gemini. Raises GeminiError (it answered no), or ConnectionError (it couldn't be reached)."""
    req = urllib.request.Request(f"{BASE}/{path}", data=json.dumps(body).encode(), method="POST",
                                 headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as reply:
            return json.loads(reply.read())
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            err = json.loads(raw).get("error") or {}
        except (ValueError, AttributeError):
            err = {}
        err = err if isinstance(err, dict) else {}
        raise GeminiError(e.code, str(err.get("message") or raw[:300]), str(err.get("status") or err.get("code")
                                                                            or "")) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ConnectionError(str(getattr(e, "reason", e))) from None


def check_key(key: str) -> str:
    """Whether a Gemini key works, and on which tier: "paid", "free", "bad" (not accepted) or "unknown".

    It asks for one word from a model that has no free quota at all: a free key is turned away there ("on Free
    Tier"), a paid one gets its word (a few tokens, a tiny fraction of a cent), and a wrong key is refused.
    """
    try:
        _post("interactions", {"model": TIER_PROBE_MODEL, "input": "Say OK.", "store": False,
                               "generation_config": {"thinking_level": "low", "max_output_tokens": 16}},
              key, timeout=30)
    except GeminiError as e:
        if _key_refused(e):
            return "bad"
        if e.status == 429 and _free_tier(e):
            return "free"
        return "unknown"
    except ConnectionError:
        return "unknown"
    return "paid"


def _key_refused(e: GeminiError) -> bool:
    return e.status in (400, 401, 403) and ("api key" in e.message.lower() or "API_KEY" in e.code
                                            or e.code in ("UNAUTHENTICATED", "unauthenticated"))


def _free_tier(e: GeminiError) -> bool:
    text = e.message.lower()
    return "free tier" in text or "free_tier" in text


def _per_minute(e: GeminiError) -> bool:
    return bool(re.search(r"minute", e.message, re.IGNORECASE))


def model_name(model: str) -> str:
    """gemini-3.8-flash -> Gemini 3.8 Flash; gemini-3.5-flash-lite -> Gemini 3.5 Flash-Lite."""
    return " ".join(w if w[:1].isdigit() else w.capitalize() for w in model.split("-")).replace(" Lite", "-Lite")


# ── The GM ──────────────────────────────────────────────────────────────────
class GeminiGameMaster:
    backend = "gemini"

    def __init__(self, state: GameState, dice: Dice, model: str | None = None, effort: str | None = None,
                 key: str | None = None, post: Callable[..., dict] | None = None):
        self.state, self.dice = state, dice
        chosen = settings.get("model") or ""
        self.model = model or (chosen if chosen.startswith("gemini") else DEFAULT_MODEL)
        self.level = LEVELS.get(effort or settings.get("effort") or "low", "low")
        self.key = key or api_key()
        self._post = post or _post
        self._last_state_sent: tuple[str, ...] | None = None
        self.current = self.model  # the model answering now (lower down the ladder once one is busy or used up)
        self.used_up: set[str] = set()  # models whose free daily limit ran out (skipped for this session)
        self._moves: list[str] = []  # why the GM moved down a step during this turn, for the player
        self.free = saved_tier() == "free"  # a free key: requests are spaced out (PACE)

    online = property(lambda self: self.key is not None)
    label = property(lambda self: model_name(self.current))
    started = property(lambda self: bool(self.state.gemini_history))

    def close(self) -> None:
        pass

    def opening(self, **callbacks) -> TurnResult:
        return self.turn(opening_prompt(self.state), **callbacks)

    # ── One player turn ─────────────────────────────────────────────────────
    def turn(self, player_text: str | None, mechanics: list[str] | None = None,
             on_text: Callable[[str], None] | None = None,
             on_events: Callable[[list[Event]], None] | None = None,
             on_text_start: Callable[[], None] | None = None) -> TurnResult:
        if not self.online:
            return TurnResult(error="The GM is offline. Add your Gemini API key with /apikey gemini.")
        gm_tools.new_reply(self.state)
        history = self.state.gemini_history
        prefix = self._prefix_key()
        if self.state.gm_prefix != prefix:  # (an update, or a new language: the old thinking no longer fits)
            strip_thoughts(history)
            self.state.gm_prefix = prefix
        if not history:
            self._last_state_sent = None
        blocks, self._last_state_sent = user_blocks(self.state, self._last_state_sent, player_text, mechanics)
        checkpoint = len(history)
        history.append({"type": "user_input", "content": blocks})
        result = TurnResult()
        self._moves = []
        narration = Narration(on_text, on_text_start, self.state.character.name)
        safe = None  # the history's length after the last action results: past here, actions changed the game
        try:
            for _ in range(MAX_TOOL_ROUNDS):
                try:
                    steps = self._call()
                except GeminiError as e:
                    if not thought_refused(e) or not strip_thoughts(history):
                        raise
                    steps = self._call()  # (the saved thinking no longer fitted: without it)
                history.extend(steps)
                calls = []
                for step in steps:
                    if step.get("type") == "model_output":
                        narration.text_start()
                        for part in step.get("content") or []:
                            if part.get("type") == "text":
                                narration.chunk(part.get("text", ""))
                    elif step.get("type") == "function_call":
                        narration.tool_start()
                        calls.append(step)
                narration.finish()
                result.text = narration.text
                if not calls:
                    break
                for call in calls:
                    args = call.get("arguments") if isinstance(call.get("arguments"), dict) else {}
                    summary, events = gm_tools.gm_call(self.state, self.dice, str(call.get("name")), args)
                    result.events += events
                    if on_events:
                        on_events(events)
                    history.append({"type": "function_result", "call_id": call.get("id"), "name": call.get("name"),
                                    "result": [{"type": "text", "text": untagged(summary)}],
                                    **({"is_error": True} if summary.startswith("error") else {})})
                safe = len(history)
            else:
                result.error_title = "The GM got stuck"
                result.error = ("The GM took too many steps on that turn and was stopped. What it did so far has "
                                "happened. Choose Retry to let it carry on.")
        except Exception as e:  # noqa: BLE001 - network, key, limits: undo the half-finished turn
            if safe is None:
                del history[checkpoint:]
                self._last_state_sent = None
                result.unheard = True
            else:  # actions already ran (loot given, damage dealt): keep them, so the GM remembers doing it
                del history[safe:]
                history.append(_said(CUT_OFF))
            result.error_title, result.error = gemini_problem(e)
            result.note = self._moved_note()
            return result
        self.state.gm_connection = "gemini"
        result.note = self._moved_note()
        if history and history[-1].get("type") == "function_result":  # (the step limit: close the turn)
            history.append(_said("(The GM pauses.)"))
        self._maybe_compact()
        return result

    # ── Internals ───────────────────────────────────────────────────────────
    def _steps(self) -> list[dict]:
        """The history, with the recap (if any) at the front of its first player message, as for Claude."""
        history = self.state.gemini_history
        recap = recap_block(self.state)
        if not recap or not history:
            return history
        first = history[0]
        return [{**first, "content": [recap] + list(first.get("content") or [])}] + history[1:]

    def _prefix_key(self) -> str:
        text = "gemini" + system_prompt() + json.dumps(gm_tools.TOOLS, sort_keys=True)
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    def _ladder(self) -> list[str]:
        """The models to try, in order: the one answering now, then the rest of the ladder below it."""
        start = self.current if self.current in MODELS else None
        below = list(MODELS[MODELS.index(start) + 1:]) if start else list(MODELS)
        return [m for m in dict.fromkeys([self.current, *below]) if m not in self.used_up] or [self.current]

    def _call(self) -> list[dict]:
        """Send the conversation; the steps Gemini answered with. A busy or used-up model hands the turn to the next
        one down the ladder."""
        body = {"input": self._steps(), "system_instruction": system_prompt(), "tools": TOOLS, "store": False,
                "generation_config": {"thinking_level": self.level, "max_output_tokens": MAX_TOKENS}}
        models = self._ladder()
        for i, model in enumerate(models):
            try:
                out = self._send({"model": model, **body})
            except GeminiError as e:
                daily = e.status == 429 and _free_tier(e) and not _per_minute(e)
                if daily:
                    self.used_up.add(model)
                if (e.status == 503 or daily) and i + 1 < len(models):
                    why = "is busy" if e.status == 503 else "has used up its free daily limit"
                    self._moves.append(f"{model_name(model)} {why}")
                    continue
                raise
            if model != self.current:
                self._moves.append(f"so the GM is {model_name(model)} now")
                self.current = model
            self._track(out.get("usage"), model)
            steps = out.get("steps")
            return [s for s in steps if isinstance(s, dict)] if isinstance(steps, list) else []
        return []  # (not reached: the last model's error goes up)

    def _send(self, body: dict) -> dict:
        """One request. On a free key it waits until PACE seconds have passed since the last one; and if Google says
        "too fast" anyway, it waits again and tries once more, so the player doesn't have to."""
        for attempt in (1, 2):
            if self.free:
                wait = _last_sent[0] + PACE - _now()
                if wait > 0:
                    _sleep(wait)
            try:
                return self._post("interactions", body, self.key)
            except GeminiError as e:
                if e.status == 429 and _free_tier(e):
                    if not self.free:  # (learnt from Google: a free key after all)
                        self.free = True
                        save_tier("free")
                    if attempt == 1 and _per_minute(e):
                        continue
                raise
            finally:
                _last_sent[0] = _now()
        raise AssertionError("not reached")  # (the second attempt returns or raises)

    def _track(self, usage, model: str) -> None:
        """Add a request's tokens to the totals, under the model that answered."""
        if not isinstance(usage, dict):
            return
        u = self.state.gm_usage
        others = u.get("others") if isinstance(u.get("others"), dict) else {}
        u["others"] = others
        if not isinstance(others.get(model), dict):
            others[model] = {}
        used = others[model]

        def n(key):
            value = usage.get(key)
            return value if isinstance(value, int) else 0
        cached = n("total_cached_tokens")
        add = {"input_tokens": max(0, n("total_input_tokens") - cached), "cache_read_input_tokens": cached,
               "output_tokens": n("total_output_tokens") + n("total_thought_tokens"), "calls": 1}
        for key, value in add.items():
            used[key] = used.get(key, 0) + value

    def cost(self) -> float | None:
        """Estimated spend so far in dollars (what it would cost on a paid key), or None without a price here."""
        if self.model not in PRICES:
            return None
        others = self.state.gm_usage.get("others")
        others = others if isinstance(others, dict) else {}
        return sum(_priced(used, PRICES[m]) for m, used in others.items() if m in PRICES and isinstance(used, dict))

    def _moved_note(self) -> str | None:
        """What to tell the player when the GM moved down the ladder this turn, or None."""
        if not self._moves or not self._moves[-1].startswith("so the GM is"):
            return None
        why = list(dict.fromkeys(self._moves[:-1]))
        if len(why) == 1:
            why = why[0]
        elif why:
            why = "The better Gemini models are busy or have used up their free daily limit"
        else:
            why = "The model it was using couldn't answer"
        return f"{why}, {self._moves[-1]}. The storytelling may be a little simpler."

    def _recap_with(self, model: str, prompt: str) -> str | None:
        """Ask one model for a recap: its text, or None if it can't (busy, not allowed, offline)."""
        try:
            out = self._send({"model": model, "input": prompt, "store": False,
                              "generation_config": {"thinking_level": "low", "max_output_tokens": 1500}})
        except Exception:  # noqa: BLE001 - (any failure: the next model, or another try next turn)
            return None
        self._track(out.get("usage"), model)
        return _text(out.get("steps")).strip() or None

    def _maybe_compact(self) -> None:
        """Fold old turns into a short recap so the conversation doesn't grow forever (as for Claude)."""
        history = self.state.gemini_history
        starts = [i for i, s in enumerate(history) if s.get("type") == "user_input"]
        if len(starts) < COMPACT_TURNS:
            return
        cut = starts[-KEEP_TURNS]
        prompt = recap_prompt(self.state.story_summary, _transcript(history[:cut]), notebook.gm_text(self.state))
        recap = next(filter(None, (self._recap_with(model, prompt)  # (Flash-Lite, or the GM's own if it won't do)
                                   for model in dict.fromkeys((RECAP_MODEL, self.current)))), None)
        if not recap:
            return
        self.state.story_summary = recap
        del history[:cut]
        strip_thoughts(history)  # (its thinking was made without the recap in front of it)
        self._last_state_sent = None


TOOLS = [{"type": "function", "name": t["name"], "description": t.get("description", ""),
          "parameters": t["input_schema"]} for t in gm_tools.TOOLS]


def _said(text: str) -> dict:
    return {"type": "model_output", "content": [{"type": "text", "text": text}]}


def _text(steps) -> str:
    if not isinstance(steps, list):
        return ""
    return "\n".join(part.get("text", "") for s in steps if isinstance(s, dict) and s.get("type") == "model_output"
                     for part in s.get("content") or [] if isinstance(part, dict) and part.get("type") == "text")


def strip_thoughts(history: list[dict]) -> int:
    """Take Gemini's saved thinking out of the history; how many steps went. Leaving it out is allowed (changing
    it isn't), and the GM carries on without its old reasoning."""
    kept = [s for s in history if not (isinstance(s, dict) and s.get("type") == "thought")]
    removed = len(history) - len(kept)
    history[:] = kept
    return removed


def thought_refused(e: Exception) -> bool:
    """Whether Gemini refused a request because saved thinking no longer fits."""
    return isinstance(e, GeminiError) and e.status == 400 and "thought signature" in e.message.lower()


def _transcript(steps: list[dict]) -> str:
    lines = []
    for s in steps:
        kind = s.get("type")
        if kind in ("user_input", "model_output"):
            who = "Player/app" if kind == "user_input" else "GM"
            lines += [f"{who}: {p.get('text', '')}" for p in s.get("content") or [] if p.get("type") == "text"]
        elif kind == "function_call":
            lines.append(f"GM tool {s.get('name')}: {s.get('arguments')}")
        elif kind == "function_result":
            result = s.get("result")
            text = " ".join(p.get("text", "") for p in result if isinstance(p, dict)) if isinstance(result, list) \
                else str(result)
            lines.append(f"Result: {text}")
    return "\n".join(lines)


# ── What went wrong, for the player ─────────────────────────────────────────
FREE_TIER_NOTE = ("Your Gemini key is on Google's free tier. It works, but it won't give you the best game:\n\n"
                  "• Only about 20 GM requests a day for each model, and a turn often takes 2 or 3 (one more for "
                  "each roll or game action). That's roughly 8 to 10 turns a day, then the GM stops until the limit "
                  "resets at midnight Pacific time.\n"
                  "• Only 5 requests a minute, so quick turns can be turned away.\n"
                  "• Google may use what you send on the free tier to improve its products.\n"
                  "• The game starts with the best Gemini model your key can use, and moves down to the next one "
                  "when a model's daily limit is used up or it's too busy. Each step down is a smaller model, so "
                  "the quality of the storytelling may go down as the day goes on.\n\n"
                  "For a full game, turn on billing for your key's project in Google AI Studio. A turn usually "
                  "costs around 2 cents on Gemini 4 Hydrogen, and less further down.")


def gemini_problem(e: Exception) -> tuple[str, str]:
    """A failed request to Gemini, as (a title, plain words for the player: what happened and what to do)."""
    if isinstance(e, ConnectionError):
        return "Couldn't reach Gemini", ("The game couldn't reach Gemini. Check your internet connection, then "
                                         "choose Retry.")
    if not isinstance(e, GeminiError):
        return "The GM ran into a problem", f"{type(e).__name__}: {plain_words(str(e)) or 'no details'}."
    said = plain_words(e.message)
    says = f' Gemini says: "{said}."' if said else ""
    if _key_refused(e):
        return "Gemini key not accepted", ("Google didn't accept your Gemini API key, so the GM can't answer. It may "
                                           "have a typo, or have been turned off: choose Ok and type /apikey "
                                           "gemini to replace it.")
    if e.status == 429 and _free_tier(e):
        if re.search(r"minute", e.message, re.IGNORECASE):
            return "Free Gemini key: too fast", ("Google's free tier allows only 5 requests a minute. Wait a minute, "
                                                 "then choose Retry. A paid key doesn't have this limit.")
        return "Free Gemini key: today's limit is used up", (
            "Google's free tier allows only about 20 GM requests a day for each model, and every model the game "
            "can move down to has used them up. The limit resets at "
            "midnight Pacific time, so the GM can't answer until then. For a full game, turn on billing for your "
            "key's project in Google AI Studio.")
    if e.status == 429:
        return "Too many requests", ("Your Gemini key has sent a lot of requests in a short time, or reached a "
                                     "spending limit. Wait a minute, then choose Retry." + says)
    if e.status == 403:
        return "Not allowed", ("Your Gemini key isn't allowed to use this model. Pick another in the settings file "
                               "(/settings), or check your key's project in Google AI Studio." + says)
    if e.status == 404:
        return "Model not found", ("Gemini doesn't know the model in your settings (it may have been retired). "
                                   "Pick another in the settings file (/settings)." + says)
    if e.status == 503:
        return "Gemini is busy", "Google's Gemini models are very busy right now. Wait a minute, then choose Retry."
    if e.status >= 500:
        return "Problem on Google's side", "Gemini ran into a problem on its side. Wait a moment, then choose Retry."
    if e.status == 400:
        return "Gemini couldn't take that turn", "Gemini turned down this turn's request." + says
    return "The GM ran into a problem", f"Gemini answered with an error ({e.status}).{says}"

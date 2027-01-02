"""The Game Master through ChatGPT, paid for by the player's ChatGPT plan (they sign in: chatgpt_login).

OpenAI's Responses API (https://api.openai.com/v1/responses), with the rules OpenAI sets for using a ChatGPT plan
in an open-source app: the answer streams (stream on), OpenAI keeps nothing (store off), so the whole conversation
is sent each turn; the instructions go in `instructions`; the game's actions are function tools, grouped in one
namespace. As with every GM, the game does every roll and sum, and checks every action.

- The conversation is kept in the save (state.chatgpt_history), as Responses items. The model's reasoning items
  come back encrypted (include reasoning.encrypted_content) and are sent back within a turn, as OpenAI asks of
  reasoning models with tools; they're dropped when the turn ends.
- The model is the first one OpenAI lists for the account (GET /v1/models), unless the model setting names a gpt-
  one. It's remembered in the login file, so the top bar can name it.
- A field OpenAI refuses on this route (an optional extra) is dropped and the request sent again, once.
- No bill: the plan pays, so the cost readout stays empty. OpenAI's own limits (Free plans are turned away at
  sign-in; a plan's usage limit) come back as plain words with what to do.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator

from . import chatgpt_login, gm_tools, notebook, settings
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

API = chatgpt_login.RESOURCE
TIMEOUT = 300
COMPACT_TURNS = 40  # player turns in the history before older ones are folded into a recap
KEEP_TURNS = 10  # player turns kept as they were after that
NAMESPACE = "game"
TOOLS = [{"type": "namespace", "name": NAMESPACE,
          "description": "The game's own actions: rolls, fights, loot, quests and everything else that changes the "
                         "game. The game does every roll and sum, and checks every action.",
          # strict off: optional fields stay optional. On (OpenAI's default here), the model fills every field, and
          # picks something from every list: a Persuasion check came with "prone if it fails" (Dec 2026)
          "tools": [{"type": "function", "name": t["name"], "description": t.get("description", ""),
                     "parameters": t["input_schema"], "strict": False} for t in gm_tools.TOOLS]}]
OPTIONAL = ("include", "reasoning")  # extras that can be dropped if OpenAI refuses them on this route


class ChatGPTError(Exception):
    """OpenAI answered with an error: the HTTP status (0 mid-answer), its code, its words, and the field it named."""

    def __init__(self, status: int, code: str = "", message: str = "", param: str = ""):
        super().__init__(f"HTTP {status}: {code} {message}".strip())
        self.status, self.code, self.message, self.param = status, code, message, param


def configured() -> bool:
    """Signed in, with the plan allowed: the GM can try."""
    return chatgpt_login.plan_allowed()


def chosen_model() -> str | None:
    """A model named in the settings, if it's a ChatGPT one (gpt-...)."""
    name = settings.get("model") or ""
    return name if name.startswith("gpt-") else None


# ── Talking to OpenAI ───────────────────────────────────────────────────────
def _error_from(status: int, raw: str) -> ChatGPTError:
    try:
        said = json.loads(raw)
    except ValueError:
        return ChatGPTError(status, "", raw[:300])
    err = said.get("error") if isinstance(said, dict) else None
    if isinstance(err, dict):
        return ChatGPTError(status, str(err.get("code") or err.get("type") or ""), str(err.get("message") or ""),
                            str(err.get("param") or ""))
    detail = said.get("detail") if isinstance(said, dict) else None  # (refused before the answer started)
    return ChatGPTError(status, "", str(detail or err or raw[:300]))


def _open(path: str, body: dict | None, token: str, timeout: float = TIMEOUT):
    """Start one request to OpenAI's API. Raises ChatGPTError (it said no) or ConnectionError (no answer)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{API}/{path}", data=data, method="POST" if data else "GET", headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json",
        "Accept": "text/event-stream" if body and body.get("stream") else "application/json"})
    try:
        return urllib.request.urlopen(req, timeout=timeout)  # (read, then closed, by the caller)
    except urllib.error.HTTPError as e:
        raise _error_from(e.code, e.read().decode(errors="replace")) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ConnectionError(str(getattr(e, "reason", e))) from None


def sse(lines) -> Iterator[dict]:
    """The events of a streamed answer (server-sent events: data: lines, a blank line after each event)."""
    data: list[str] = []
    for raw in lines:
        line = (raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw).rstrip("\r\n")
        if not line:
            if data:
                text, data = "\n".join(data), []
                if text != "[DONE]":
                    try:
                        event = json.loads(text)
                    except ValueError:
                        continue
                    if isinstance(event, dict):
                        yield event
            continue
        if line.startswith("data:"):
            data.append(line[5:].lstrip())
    if data and "\n".join(data) != "[DONE]":
        with _ignored():
            event = json.loads("\n".join(data))
            if isinstance(event, dict):
                yield event


class _ignored:
    def __enter__(self):
        return self

    def __exit__(self, kind, value, tb) -> bool:
        return kind is not None and issubclass(kind, ValueError)


def _stream(path: str, body: dict, token: str) -> Iterator[dict]:
    with _open(path, body, token) as reply:
        yield from sse(reply)


def _get(path: str, token: str) -> dict:
    with _open(path, None, token, 30) as reply:
        try:
            out = json.loads(reply.read())
        except ValueError:
            raise ConnectionError("OpenAI's answer wasn't JSON") from None
    return out if isinstance(out, dict) else {}


def pick_model(listing: dict) -> tuple[str, str] | None:
    """The first model OpenAI lists for the account (their order), as (its name for requests, its display name)."""
    for m in listing.get("models") or listing.get("data") or []:
        if isinstance(m, dict) and m.get("visibility", "list") == "list" and (m.get("slug") or m.get("id")):
            slug = str(m.get("slug") or m.get("id"))
            return slug, str(m.get("display_name") or slug)
    return None


class ChatGPTGameMaster:
    backend = "chatgpt"

    def __init__(self, state: GameState, dice: Dice, model: str | None = None,
                 stream: Callable[..., Iterator[dict]] | None = None, get: Callable[..., dict] | None = None,
                 token: Callable[..., str] | None = None):
        self.state, self.dice = state, dice
        saved = chatgpt_login.load()
        self.model = model or chosen_model() or saved.get("model")
        self.display = (saved.get("model_name") if self.model == saved.get("model") else None) or self.model
        self._stream = stream or _stream
        self._get = get or _get
        self._token = token or chatgpt_login.access_token
        self._last_state_sent: tuple[str, ...] | None = None
        self._dropped: set[str] = set()  # optional fields OpenAI refused on this route

    online = property(lambda self: chatgpt_login.plan_allowed())
    label = property(lambda self: f"{self.display or 'ChatGPT'} · your ChatGPT plan")
    started = property(lambda self: bool(self.state.chatgpt_history))

    def close(self) -> None:
        pass

    def cost(self) -> None:
        return None  # (the player's ChatGPT plan pays: no bill to show)

    def opening(self, **callbacks) -> TurnResult:
        return self.turn(opening_prompt(self.state), **callbacks)

    # ── One player turn ─────────────────────────────────────────────────────
    def turn(self, player_text: str | None, mechanics: list[str] | None = None,
             on_text: Callable[[str], None] | None = None,
             on_events: Callable[[list[Event]], None] | None = None,
             on_text_start: Callable[[], None] | None = None) -> TurnResult:
        if not self.online:
            return TurnResult(error="The GM is offline. Sign in to ChatGPT with /switchgm.")
        gm_tools.new_reply(self.state)
        history = self.state.chatgpt_history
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
                output = self._call(narration)
                narration.finish()
                result.text = narration.text
                calls = [o for o in output if o.get("type") == "function_call"]
                history.extend(_kept(o) for o in output if o.get("type") in ("message", "function_call",
                                                                             "reasoning"))
                if not calls:
                    break
                for call in calls:
                    name = str(call.get("name"))
                    try:
                        args = json.loads(call.get("arguments") or "{}")
                        if not isinstance(args, dict):
                            raise TypeError
                    except (ValueError, TypeError):
                        summary, events = "error: the arguments weren't valid JSON; call it again with valid JSON", []
                    else:
                        summary, events = gm_tools.gm_call(self.state, self.dice, name, args)
                    result.events += events
                    if on_events and events:
                        on_events(events)
                    history.append({"type": "function_call_output", "call_id": str(call.get("call_id")),
                                    "output": untagged(summary)})
                safe = len(history)
            else:
                result.error_title = "The GM got stuck"
                result.error = ("The GM took too many steps on that turn and was stopped. What it did so far has "
                                "happened. Choose Retry to let it carry on.")
        except Exception as e:  # noqa: BLE001 - no answer, a refusal: undo the half-finished turn
            if safe is None:
                del history[checkpoint:]
                self._last_state_sent = None
                result.unheard = True
            else:  # actions already ran (loot given, damage dealt): keep them, so the GM remembers doing it
                del history[safe:]
                history.append(_said(CUT_OFF))
            result.error_title, result.error = chatgpt_problem(e)
            _drop_reasoning(history)
            return result
        self.state.gm_connection = "chatgpt"
        if history and history[-1].get("type") == "function_call_output":  # (the step limit: close the turn)
            history.append(_said("(The GM pauses.)"))
        _drop_reasoning(history)
        self._maybe_compact()
        return result

    # ── Internals ───────────────────────────────────────────────────────────
    def _input(self) -> list[dict]:
        """The history, with the recap (if any) at the front of the first player message."""
        history = self.state.chatgpt_history
        recap = recap_block(self.state)
        if recap and history and history[0].get("role") == "user":
            return [{**history[0], "content": recap["text"] + "\n\n" + str(history[0].get("content", ""))}] + \
                history[1:]
        return list(history)

    def _body(self, items: list[dict], tools: bool = True) -> dict:
        body = {"model": self.model, "instructions": system_prompt(), "input": items, "store": False,
                "stream": True}
        if tools:
            body["tools"] = TOOLS
        if "include" not in self._dropped:
            body["include"] = ["reasoning.encrypted_content"]  # (store is off: reasoning comes back to be resent)
        effort = settings.get("effort") or "low"  # (low, as for Claude: plenty for a GM, and easy on the plan)
        if "reasoning" not in self._dropped:
            body["reasoning"] = {"effort": effort}
        return body

    def _ensure_model(self) -> None:
        if self.model:
            return
        picked = pick_model(self._get("models", self._token()))
        if not picked:
            raise ChatGPTError(200, "no_models", "OpenAI listed no models this account can use")
        self.model, self.display = picked
        record = chatgpt_login.load()
        if record:
            record["model"], record["model_name"] = picked
            chatgpt_login._save(record)

    def _call(self, narration: Narration | None, tools: bool = True, items: list[dict] | None = None) -> list[dict]:
        """One streamed answer: the text goes to the narration as it arrives; returns the answer's output items."""
        self._ensure_model()
        renew = False
        for attempt in range(3):
            body = self._body(self._input() if items is None else items, tools)
            events = self._stream("responses", body, self._token(force=renew))
            try:
                return self._read(events, narration)
            except ChatGPTError as e:
                field = next((f for f in OPTIONAL if f in body and (e.param == f or e.param.startswith(f + ".") or
                                                                     (e.status == 400 and f in e.message))), None)
                if field and attempt < 2:
                    self._dropped.add(field)  # (an extra this route doesn't take: send it without)
                    continue
                if e.status == 401 and not renew:
                    renew = True  # (the login may have just run out: renew it, once)
                    continue
                raise
            finally:
                close = getattr(events, "close", None)
                if close:
                    close()
        raise ChatGPTError(400, "", "OpenAI kept refusing the request")

    def _read(self, events: Iterator[dict], narration: Narration | None) -> list[dict]:
        output: list[dict] = []
        for event in events:
            kind = event.get("type")
            item = event.get("item") if isinstance(event.get("item"), dict) else {}
            if kind == "response.output_item.added" and narration:
                if item.get("type") == "message":
                    narration.text_start()
                elif item.get("type") == "function_call":
                    narration.tool_start()
            elif kind == "response.output_text.delta" and narration:
                if isinstance(event.get("delta"), str):
                    narration.chunk(event["delta"])
            elif kind == "response.output_item.done" and item:
                output.append(item)
            elif kind == "response.completed":
                response = event.get("response") if isinstance(event.get("response"), dict) else {}
                if not output:
                    output = [o for o in response.get("output") or [] if isinstance(o, dict)]
                return output
            elif kind == "response.failed":
                response = event.get("response") if isinstance(event.get("response"), dict) else {}
                err = response.get("error") if isinstance(response.get("error"), dict) else {}
                raise ChatGPTError(0, str(err.get("code") or ""), str(err.get("message") or ""))
            elif kind == "response.incomplete":
                response = event.get("response") if isinstance(event.get("response"), dict) else {}
                why = (response.get("incomplete_details") or {}).get("reason") if isinstance(
                    response.get("incomplete_details"), dict) else ""
                raise ChatGPTError(0, "incomplete", str(why or ""))
            elif kind == "error":
                err = event.get("error") if isinstance(event.get("error"), dict) else event
                raise ChatGPTError(0, str(err.get("code") or ""), str(err.get("message") or ""),
                                   str(err.get("param") or ""))
        raise ChatGPTError(0, "interrupted", "the answer stopped before it was finished")

    def _maybe_compact(self) -> None:
        """Fold old turns into a short recap so the conversation doesn't grow forever (as for Claude)."""
        history = self.state.chatgpt_history
        starts = [i for i, m in enumerate(history) if m.get("role") == "user"]
        if len(starts) < COMPACT_TURNS:
            return
        cut = starts[-KEEP_TURNS]
        prompt = recap_prompt(self.state.story_summary, _transcript(history[:cut]), notebook.gm_text(self.state))
        try:
            output = self._call(None, tools=False, items=[{"role": "user", "content": prompt}])
        except Exception:  # noqa: BLE001 - (any failure: try again next turn)
            return
        recap = _text(output).strip()
        if not recap:
            return
        self.state.story_summary = recap
        del history[:cut]
        self._last_state_sent = None


def _said(text: str) -> dict:
    return {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": text}]}


def _kept(item: dict) -> dict:
    """An output item as it's sent back: without its id (OpenAI keeps nothing with store off, so an id would point
    at nothing), except reasoning, which needs its own."""
    if item.get("type") == "reasoning":
        return {k: v for k, v in item.items() if k in ("type", "id", "summary", "encrypted_content")}
    if item.get("type") == "function_call":
        return {k: v for k, v in item.items() if k in ("type", "call_id", "name", "namespace", "arguments")}
    return {"type": "message", "role": "assistant",
            "content": [{"type": "output_text", "text": c.get("text", "")} for c in item.get("content") or []
                        if isinstance(c, dict) and c.get("type") == "output_text"]}


def _drop_reasoning(history: list[dict]) -> None:
    """Reasoning is only needed within its own turn: drop it once the turn is over (it's large, and stale)."""
    history[:] = [m for m in history if m.get("type") != "reasoning"]


def _text(output: list[dict]) -> str:
    return "".join(c.get("text", "") for o in output if o.get("type") == "message"
                   for c in o.get("content") or [] if isinstance(c, dict) and c.get("type") == "output_text")


def _transcript(history: list[dict]) -> str:
    lines = []
    for m in history:
        if m.get("role") == "user":
            lines.append(f"Player/app: {m.get('content', '')}")
        elif m.get("type") == "message":
            said = _text([m])
            if said:
                lines.append(f"GM: {said}")
        elif m.get("type") == "function_call":
            lines.append(f"GM tool {m.get('name')}: {m.get('arguments')}")
        elif m.get("type") == "function_call_output":
            lines.append(f"Result: {m.get('output', '')}")
    return "\n".join(lines)


def chatgpt_problem(e: Exception) -> tuple[str, str]:
    """A failed turn through ChatGPT, as (a title, plain words for the player: what happened and what to do)."""
    if isinstance(e, chatgpt_login.SignedOut):
        return "Signed out of ChatGPT", ("The game isn't signed in to ChatGPT any more (the login ran out, or the game "
                                         "was disconnected in ChatGPT's settings). Sign in again with /switchgm "
                                         "and pick ChatGPT, then choose Retry.")
    if isinstance(e, ConnectionError):
        return "Couldn't reach ChatGPT", "The game couldn't reach OpenAI. Check your internet connection, then Retry."
    if not isinstance(e, ChatGPTError):
        return "The GM ran into a problem", f"{type(e).__name__}: {plain_words(str(e)) or 'no details'}."
    said = plain_words(e.message)
    says = f' OpenAI says: "{said}."' if said else ""
    code = e.code
    if code == "subscription_sharing_user_not_eligible":
        return "Your ChatGPT plan can't be used here", (
            "Using a ChatGPT plan in other apps needs Go, Plus, Pro or Business. Free accounts can't be used (ChatGPT says a "
            "permission is unavailable). You can upgrade in ChatGPT, or pick another GM with /switchgm (Gemini has a free key, and a "
            "local model is always free)." + says)
    if code == "subscription_sharing_usage_limit_exceeded":
        return "ChatGPT usage limit reached", (
            "Your ChatGPT plan's usage is used up for now (or a limit you set for this game). See how much is left, "
            f"and when it comes back, at {chatgpt_login.USAGE_PAGE}, then choose Retry.")
    if code in ("subscription_sharing_usage_unavailable", "subscription_sharing_user_unavailable") or \
            e.status in (502, 503, 504):
        return "ChatGPT is busy", "OpenAI couldn't take the turn just now. Wait a minute, then choose Retry." + says
    if code == "subscription_sharing_invalid_user" or e.status == 401:
        return "ChatGPT didn't accept the login", (
            "OpenAI didn't accept the game's ChatGPT login just now. Choose Retry; if it keeps happening, sign in "
            "again with /switchgm and pick ChatGPT." + says)
    if code in ("chatpass_v2_scope_not_authorized", "chatpass_v2_invalid_authorization_context"):
        return "Plan use isn't allowed", (
            "OpenAI says this login isn't allowed to use your ChatGPT plan. Sign in again with /switchgm, pick "
            "ChatGPT, and allow Quill & Dice to use your plan." + says)
    if e.status == 403:
        return "ChatGPT plan use isn't available", "OpenAI turned this down." + says
    if code == "incomplete":
        return "The GM's answer was cut off", (
            "OpenAI stopped the answer before it was finished" + (f" ({e.message})" if e.message else "") +
            ". Choose Retry.")
    if code == "interrupted":
        return "The GM's answer was cut off", "The connection dropped in the middle of the answer. Choose Retry."
    if code == "subscription_sharing_unsupported_capability" or e.status == 400:
        return "ChatGPT turned the request down", (
            "OpenAI didn't accept the game's request" + (f" (it named: {e.param})" if e.param else "") +
            ". This is the game's fault: please report it on GitHub." + says)
    if e.status == 429:
        return "ChatGPT is busy", "Too many requests just now. Wait a minute, then choose Retry." + says
    return "ChatGPT couldn't take that turn", "OpenAI turned down this turn's request." + says

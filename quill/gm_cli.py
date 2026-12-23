"""The Game Master through your Claude CLI login, with no API key needed.

Uses the Claude Agent SDK, which drives the `claude` CLI you're already
logged into. Turns count against your Claude plan's usage limits.

This is meant for playing on your own machine. Anthropic doesn't allow
products offered to other people to use claude.ai logins; those need API keys.

The GM is set up as a sandboxed storyteller: Claude CLI's built-in tools
(files, shell, web) are switched off, your own settings, CLAUDE.md, hooks and
MCP servers are not loaded, and the only tools are the game's own.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import shutil
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path

from . import gm_tools, settings
from . import state as state_mod
from .dice import Dice
from .events import Event, untagged
from .gm import (
    DEFAULT_EFFORT,
    Narration,
    TurnResult,
    claude_model,
    opening_prompt,
    plain_words,
    recap_block,
    recap_from_log,
    system_prompt,
    user_blocks,
)
from .state import GameState

SERVER = "dnd"
CUT_OFF_NOTE = ("Your last reply was cut off by a connection problem after these game actions had already "
                "happened (don't do them again):")
TURN_TIMEOUT = 600  # seconds


def _find_claude() -> str | None:
    """Your `claude` command: on PATH, or where its installers put it. An app opened from the Mac's Finder (the
    download) searches only a few system folders, not ~/.local/bin, where the Claude CLI usually is."""
    found = shutil.which("claude")
    if found:
        return found
    name = "claude.exe" if os.name == "nt" else "claude"
    home = Path.home()
    for folder in (home / ".local" / "bin", home / ".claude" / "local", Path("/opt/homebrew/bin"),
                   Path("/usr/local/bin")):
        if (folder / name).is_file():
            return str(folder / name)
    return None


def _cli_path() -> str | None:
    """Your `claude`, or the copy the SDK ships with when it isn't installed."""
    found = _find_claude()
    if found:
        return found
    try:
        import claude_agent_sdk
    except ImportError:
        return None
    bundled = Path(claude_agent_sdk.__file__).parent / "_bundled" / ("claude.exe" if os.name == "nt" else "claude")
    return str(bundled) if bundled.is_file() else None


def claude_installed() -> bool:
    """Whether the `claude` command itself is installed. Without it the game uses the SDK's built-in copy of Claude
    Code, which shares the same login, but the player has no `claude` to log in with."""
    return _find_claude() is not None


def log_in_steps() -> str:
    """How to log in to the Claude CLI: with `claude` if it's installed, or by installing it first. No links."""
    if claude_installed():
        return "run `claude` in a terminal (not in the game) and log in"
    return ("install the Claude CLI and log in with `claude` (the game's own copy of "
            "the Claude CLI can't log in by itself)")


def cli_available() -> bool:
    """Whether the GM can run through a Claude CLI login: the SDK is installed and you're logged in."""
    try:
        import claude_agent_sdk  # noqa: F401
    except ImportError:
        return False
    path = _cli_path()
    if not path:
        return False
    try:
        out = subprocess.run([path, "auth", "status", "--json"], capture_output=True, text=True, timeout=20, check=False)
        return bool(json.loads(out.stdout).get("loggedIn"))
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return True  # can't tell (an older Claude CLI): try it, and a turn will say what's wrong


class CLIGameMaster:
    backend = "cli"

    def __init__(self, state: GameState, dice: Dice, model: str | None = None, effort: str | None = None):
        self.state = state
        self.dice = dice
        self.model = model or claude_model()  # None: whatever your Claude CLI uses
        self.effort = effort or settings.get("effort") or DEFAULT_EFFORT
        self.cli_path = _cli_path()
        self._client = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._last_state_sent: tuple[str, str] | None = None
        self._callbacks: dict = {}
        self._events: list[Event] = []
        self._cut_off: list[str] = []  # what a turn cut off by a connection problem had already done

    online = property(lambda self: True)
    started = property(lambda self: bool(self.state.gm_session_id))

    @property
    def label(self) -> str:
        return f"Claude CLI ({self.model})" if self.model else "Claude CLI"

    def cost(self) -> None:
        return None  # covered by your plan; no per-token bill to show

    # ── Public API (same shape as GameMaster) ───────────────────────────────
    def turn(self, player_text, mechanics=None, on_text=None, on_events=None, on_text_start=None) -> TurnResult:
        gm_tools.new_reply(self.state)
        if self._cut_off:  # the session may not have kept them: say what the cut-off turn did
            mechanics = [CUT_OFF_NOTE] + self._cut_off + list(mechanics or [])
            self._cut_off = []
        blocks, self._last_state_sent = user_blocks(self.state, self._last_state_sent, player_text, mechanics)
        prompt = "\n\n".join(b["text"] for b in blocks)
        if not self.state.gm_session_id:
            prompt = self._with_recap(prompt)  # a new conversation: it starts from the recap
        self._callbacks = {"on_text": on_text, "on_events": on_events, "on_text_start": on_text_start}
        self._events = []
        self._ensure_loop()
        future = asyncio.run_coroutine_threadsafe(self._turn(prompt), self._loop)
        try:
            text, err = future.result(timeout=TURN_TIMEOUT)
        except Exception as e:
            future.cancel()
            self._reset()
            self._cut_off = [ev.gm for ev in self._events if ev.gm]
            title, why = cli_exception_problem(e)
            return TurnResult(error=why, error_title=title, events=self._events, unheard=not self._events)
        if err:
            self._last_state_sent = None
            title, why = err
            return TurnResult(text=text, events=self._events, error=why, error_title=title,
                              unheard=not self._events and not text.strip())
        return TurnResult(text=text, events=self._events)

    def opening(self, **callbacks) -> TurnResult:
        return self.turn(opening_prompt(self.state), **callbacks)

    def close(self) -> None:
        if self._loop and self._client:
            try:
                asyncio.run_coroutine_threadsafe(self._client.disconnect(), self._loop).result(timeout=5)
            except Exception:
                pass
        if self._loop:
            self._loop.call_soon_threadsafe(self._loop.stop)
        self._client = None
        self._loop = None

    # ── Internals ───────────────────────────────────────────────────────────
    def _ensure_loop(self) -> None:
        if self._loop is None:
            self._loop = asyncio.new_event_loop()
            threading.Thread(target=self._loop.run_forever, daemon=True, name="gm-cli").start()

    def _with_recap(self, prompt: str) -> str:
        recap = recap_block(self.state)
        return f"{recap['text']}\n\n{prompt}" if recap and not prompt.startswith("<recap>") else prompt

    def _reset(self) -> None:
        """Drop a broken connection; the next turn reconnects and resumes the session."""
        client, self._client = self._client, None
        self._last_state_sent = None
        if client and self._loop:
            asyncio.run_coroutine_threadsafe(_quietly(client.disconnect()), self._loop)

    def _options(self):
        from claude_agent_sdk import ClaudeAgentOptions
        cwd = state_mod.SAVE_DIR.resolve()
        cwd.mkdir(parents=True, exist_ok=True)
        return ClaudeAgentOptions(
            system_prompt=system_prompt(),
            model=self.model,
            effort=self.effort,
            tools=[],  # no files, shell or web: only the game tools below
            mcp_servers={SERVER: self._server()},
            strict_mcp_config=True,  # ignore your own MCP servers
            allowed_tools=[f"mcp__{SERVER}__{t['name']}" for t in gm_tools.TOOLS],
            permission_mode="dontAsk",  # never stop to ask; anything not allowed is refused
            setting_sources=[],  # don't load your CLAUDE.md, hooks or plugins
            include_partial_messages=True,
            max_turns=12,
            resume=self.state.gm_session_id,
            cli_path=self.cli_path,
            cwd=str(cwd),
        )

    def _server(self):
        from claude_agent_sdk import create_sdk_mcp_server
        return create_sdk_mcp_server(SERVER, tools=[self._make_tool(spec) for spec in gm_tools.TOOLS])

    def _make_tool(self, spec: dict):
        from claude_agent_sdk import tool
        name = spec["name"]

        @tool(name, spec["description"], spec["input_schema"])
        async def handler(args):
            summary, events = gm_tools.dispatch(self.state, self.dice, name, dict(args or {}))
            self._events += events
            if self._callbacks.get("on_events"):
                self._callbacks["on_events"](events)
            result = {"content": [{"type": "text", "text": untagged(summary)}]}
            if summary.startswith("error"):
                result["is_error"] = True
            return result

        return handler

    async def _turn(self, prompt: str) -> tuple[str, tuple[str, str] | None]:
        from claude_agent_sdk import (
            AssistantMessage,
            ClaudeSDKClient,
            ResultMessage,
            StreamEvent,
        )
        if self._client is None:
            try:
                client = ClaudeSDKClient(self._options())
                await client.connect()
            except Exception:
                if not self.state.gm_session_id:
                    raise
                # The saved session may be gone (e.g. the Claude CLI cleaned it up): start a fresh one, from a recap.
                self.state.gm_session_id = None
                self._last_state_sent = None
                if not self.state.story_summary:
                    self.state.story_summary = recap_from_log(self.state)
                prompt = self._with_recap(prompt)
                client = ClaudeSDKClient(self._options())
                await client.connect()
            self._client = client
        await self._client.query(prompt)
        cb = self._callbacks
        narration = Narration(cb.get("on_text"), cb.get("on_text_start"), self.state.character.name)
        err = None
        async for msg in self._client.receive_response():
            if isinstance(msg, StreamEvent):
                if msg.parent_tool_use_id:
                    continue
                ev = msg.event
                kind = ev.get("type")
                if kind == "content_block_start":
                    block = ev.get("content_block", {}).get("type")
                    if block == "text":
                        narration.text_start()
                    elif block in ("tool_use", "server_tool_use", "mcp_tool_use"):
                        narration.tool_start()
                elif kind == "content_block_delta" and ev.get("delta", {}).get("type") == "text_delta":
                    narration.chunk(ev["delta"].get("text", ""))
                elif kind == "message_stop":
                    narration.finish()
            elif isinstance(msg, AssistantMessage) and msg.error:
                said = " ".join(getattr(b, "text", "") for b in msg.content or [])
                err = cli_problem(str(msg.error), said)
            elif isinstance(msg, ResultMessage):
                self.state.gm_session_id = msg.session_id
                self.state.gm_connection = "cli"
                usage = self.state.gm_usage
                usage["calls"] = usage.get("calls", 0) + 1
                if msg.is_error and not err:
                    detail = "; ".join(msg.errors or []) or msg.result or msg.subtype
                    err = cli_problem(str(msg.subtype or "unknown"), str(detail or ""))
        narration.finish()
        return narration.text, err


async def _quietly(coro) -> None:
    try:
        await coro
    except Exception:
        pass


_RESETS = re.compile(r"\bresets?\s+(?:at\s+|on\s+|in\s+)?([^·|\n]{1,60})", re.IGNORECASE)
_RESET_TIME = re.compile(r"\|\s*(\d{9,11})\b")  # (older Claude CLI: "…usage limit reached|1767225600")


def _resets(said: str) -> str | None:
    """When the plan's usage comes back, if the Claude CLI said: "5pm (Europe/London)", or None."""
    if m := _RESET_TIME.search(said):
        with contextlib.suppress(ValueError, OverflowError, OSError):
            when = datetime.fromtimestamp(int(m.group(1)), tz=timezone.utc).astimezone()
            return f"at {when:%H:%M} on {when.day} {when:%B}"
    if m := _RESETS.search(said):
        return plain_words(m.group(1), 60) or None
    return None


def cli_problem(code: str, said: str = "") -> tuple[str, str]:
    """A turn the Claude CLI couldn't finish, as (a title, plain words for the player). No links, ever: Claude CLI's
    own message can point at a website, so only the reset time is taken from it."""
    code = code.lower()
    if "auth" in code or "login" in code:
        return "Claude CLI isn't logged in", ("Your Claude CLI login has run out or was removed, so the GM can't "
                f"answer. Quit the game, {log_in_steps()}, then start the game again.")
    if "billing" in code:
        return "Billing problem", ("Your Claude plan has a billing problem, so the GM can't answer. Sort it out in "
                "your Claude account, then choose Retry.")
    if "rate" in code or "limit" in code:
        when = _resets(said)
        return "Usage limit reached", ("You've used up your Claude plan's usage for now, so the GM can't answer. "
                + (f"It comes back {when if when.startswith('at ') else 'when it resets: ' + when}. "
                   if when else "It comes back after a while. ")
                + "Commands like /roll still work, and your game is saved. Choose Retry once it's back.")
    if "server" in code:
        return "Problem on Claude's side", ("Claude ran into a problem on its side. Wait a moment, then choose "
                "Retry.")
    if "max_turns" in code:
        return "The GM got stuck", ("The GM took too many steps on that turn and was stopped. What it did so far "
                "has happened. Choose Retry to let it carry on.")
    if "invalid_request" in code:
        return "Claude couldn't take that turn", ("Claude turned down this turn's request.")
    detail = plain_words(said)
    return "The GM ran into a problem", (f"The Claude CLI reported a problem ({plain_words(code, 40)})"
            + (f': "{detail}".' if detail else "."))


def cli_exception_problem(e: Exception) -> tuple[str, str]:
    """When reaching the Claude CLI itself failed."""
    name = type(e).__name__
    if name == "CLINotFoundError":
        return "Claude CLI not found", ("The game couldn't find the Claude CLI, so the GM can't answer. Install "
                "the Claude CLI and start the game again, or add an API key with /apikey.")
    if isinstance(e, ImportError):  # (not the internet: this Python is missing the Claude packages)
        from .gm import offline_reason
        why = offline_reason()
        return "Claude CLI can't be used", f"The GM can't answer: {why}"
    if name == "TimeoutError" or isinstance(e, TimeoutError):
        return "The GM took too long", ("Claude didn't answer in time. Choose Retry to try again.")
    return "Couldn't reach the Claude CLI", ("The game couldn't reach the Claude CLI. Check your internet connection, "
            f"then choose Retry. ({name}: {plain_words(str(e), 120) or 'no details'})")

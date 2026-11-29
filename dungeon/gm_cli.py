"""The Game Master through your Claude Code login, with no API key needed.

Uses the Claude Agent SDK, which drives the `claude` CLI you're already
logged into. Turns count against your Claude plan's usage limits.

This is meant for playing on your own machine. Anthropic doesn't allow
products offered to other people to use claude.ai logins; those need API keys.

The GM is set up as a sandboxed storyteller: Claude Code's built-in tools
(files, shell, web) are switched off, your own settings, CLAUDE.md, hooks and
MCP servers are not loaded, and the only tools are the game's own.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

from . import gm_tools
from . import state as state_mod
from .dice import Dice
from .events import Event, untagged
from .gm import (
    DEFAULT_EFFORT,
    SYSTEM_PROMPT,
    Narration,
    TurnResult,
    opening_prompt,
    recap_block,
    user_blocks,
)
from .state import GameState

SERVER = "dnd"
CUT_OFF_NOTE = ("Your last reply was cut off by a connection problem after these game actions had already "
                "happened (don't do them again):")
TURN_TIMEOUT = 600  # seconds


def _cli_path() -> str | None:
    """Your `claude`, or the copy the SDK ships with when it isn't on PATH."""
    found = shutil.which("claude")
    if found:
        return found
    try:
        import claude_agent_sdk
    except ImportError:
        return None
    bundled = Path(claude_agent_sdk.__file__).parent / "_bundled" / ("claude.exe" if os.name == "nt" else "claude")
    return str(bundled) if bundled.is_file() else None


def cli_available() -> bool:
    """Whether the GM can run through a Claude Code login: the SDK is installed and you're logged in."""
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
        return True  # can't tell (an older Claude Code): try it, and a turn will say what's wrong


class CLIGameMaster:
    backend = "cli"

    def __init__(self, state: GameState, dice: Dice, model: str | None = None, effort: str | None = None):
        self.state = state
        self.dice = dice
        self.model = model or os.environ.get("DUNGEON_MODEL")  # None: whatever your Claude Code uses
        self.effort = effort or os.environ.get("DUNGEON_EFFORT", DEFAULT_EFFORT)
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
        return f"Claude Code ({self.model})" if self.model else "Claude Code"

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
            return TurnResult(error=_friendly(e), events=self._events)
        if err:
            self._last_state_sent = None
        return TurnResult(text=text, events=self._events, error=err)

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
            system_prompt=SYSTEM_PROMPT,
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

    async def _turn(self, prompt: str) -> tuple[str, str | None]:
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
                # The saved session may be gone (e.g. Claude Code cleaned it up): start a fresh one.
                self.state.gm_session_id = None
                self._last_state_sent = None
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
                err = _friendly_code(str(msg.error))
            elif isinstance(msg, ResultMessage):
                self.state.gm_session_id = msg.session_id
                usage = self.state.gm_usage
                usage["calls"] = usage.get("calls", 0) + 1
                if msg.is_error and not err:
                    detail = "; ".join(msg.errors or []) or msg.result or msg.subtype
                    err = f"The GM ran into a problem: {detail}"
        narration.finish()
        return narration.text, err


async def _quietly(coro) -> None:
    try:
        await coro
    except Exception:
        pass


def _friendly_code(code: str) -> str:
    if "auth" in code or "login" in code:
        return "Claude Code isn't logged in. Run `claude` in a terminal and log in, then try again."
    if "rate" in code or "limit" in code:
        return "You've hit your Claude plan's usage limit for now. Try again later."
    return f"The GM ran into a problem: {code}"


def _friendly(e: Exception) -> str:
    name = type(e).__name__
    if name == "CLINotFoundError":
        return "Couldn't find the Claude Code CLI. Install it, or set ANTHROPIC_API_KEY instead."
    if name == "TimeoutError":
        return "The GM took too long to answer. Try again."
    return f"Couldn't reach Claude Code ({name}): {e}"

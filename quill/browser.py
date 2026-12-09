"""`quill --browser`: play in a browser tab instead of the terminal.

textual-serve runs the game on this computer only (127.0.0.1) and shows its screen in the browser, the same screen
as in a terminal. Each tab runs its own copy of the game. A little while after the last tab is closed, the game
stops by itself (the wait lets a reload of the page reconnect).

Only the game's own page can use it: other web pages open in the browser could otherwise reach the local address
too, start a copy of the game and drive it (your saves, your settings, your GM). So every request has to be made to
the game's own address (not a website's name pointed at this computer), and the game's screen connection has to
come from the game's own page, which browsers tell the server and a page can't fake.
"""

from __future__ import annotations

import asyncio
import os
import shlex
import socket
import subprocess
import sys
import threading
import webbrowser

WAIT = 10.0  # seconds after the last tab closes before the game stops
WINDOWS = os.name == "nt"


def in_tab() -> bool:
    """Whether this copy of the game is being shown in a browser tab (textual-serve starts it with its web driver)."""
    return "web_driver" in os.environ.get("TEXTUAL_DRIVER", "")


def finish(code: int = 0) -> None:
    """After a tab's game has closed, on Windows: end the process once the game's own work is done.

    Textual's thread that waits for keys from the tab can't be woken on Windows, and isn't a daemon thread, so
    Python would wait for it forever: the tab's game never ends, and textual-serve (waiting for it) never notices
    the tab has closed. Work the game itself still has going (a GM turn being saved, say) finishes first."""
    for thread in threading.enumerate():
        if thread is not threading.current_thread() and not thread.daemon and thread.name != "textual-input":
            thread.join()
    for stream in (sys.stdout, sys.stderr):
        if stream:
            stream.flush()
    os._exit(code)


def free_port() -> int:
    """A port nothing on this computer is using right now."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def allowed(port: int, host: str | None, origin: str | None, screen: bool) -> bool:
    """May this request reach the game? The address it was sent to (Host) has to be the game's own, and its page
    (Origin, which browsers send and pages can't change) the game's own too. The screen connection always has one;
    a page or file the browser asks for itself may have none."""
    own = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if (host or "").lower() not in own:
        return False
    if origin is None:
        return not screen
    return origin.lower() in {f"http://{h}" for h in own}


def game_command() -> str:
    """The command that starts one copy of the game for a tab: this same Python, this game, or in the download the
    game's own program with --play (quoted for the shell textual-serve runs it with, so a folder with spaces in its
    name works)."""
    if getattr(sys, "frozen", False):  # the download: the game itself is the program (no separate Python)
        args = [sys.executable, "--play"]
    else:
        args = [sys.executable, "-m", "quill"]
    return subprocess.list2cmdline(args) if os.name == "nt" else shlex.join(args)


def make_server(port: int, open_tab: bool = True):
    """The textual-serve server for the game, which opens the browser once it's ready and counts the open tabs."""
    from textual_serve.server import Server

    class GameServer(Server):
        def __init__(self) -> None:
            super().__init__(game_command(), host="127.0.0.1", port=port, title="Quill & Dice")
            self.tabs = 0
            self._stopping: asyncio.TimerHandle | None = None

        async def _make_app(self):
            from aiohttp import web

            @web.middleware
            async def only_the_games_own_page(request, handler):
                if not allowed(port, request.headers.get("Host"), request.headers.get("Origin"),
                               request.path == "/ws"):
                    raise web.HTTPForbidden(text="Only the game's own page can use this.")
                return await handler(request)

            app = await super()._make_app()
            app.middlewares.append(only_the_games_own_page)
            return app

        async def on_startup(self, app) -> None:
            self._ready = asyncio.create_task(self._when_listening())  # (startup runs before the port is open)

        async def _when_listening(self) -> None:
            for _ in range(100):
                try:
                    _, writer = await asyncio.open_connection("127.0.0.1", port)
                except OSError:
                    await asyncio.sleep(0.1)
                    continue
                writer.close()
                await writer.wait_closed()
                break
            print(f"Quill & Dice is running at {self.public_url}\n"
                  "It opens in your browser. It stops by itself once you close its tab (or press Ctrl+C here).",
                  flush=True)
            if open_tab:
                webbrowser.open(self.public_url)

        def tab_opened(self) -> None:
            self.tabs += 1
            if self._stopping:  # (a reload: the tab came back in time)
                self._stopping.cancel()
                self._stopping = None

        def tab_closed(self) -> None:
            self.tabs -= 1
            if self.tabs <= 0:
                self._stopping = asyncio.get_running_loop().call_later(WAIT, self.request_exit)

        async def handle_websocket(self, request):
            self.tab_opened()
            try:
                return await super().handle_websocket(request)
            finally:
                self.tab_closed()

    return GameServer()


def serve(open_tab: bool = True) -> int:
    """Run the game in the browser until its last tab has been closed. The exit code for the `quill` command."""
    for name in ("stdout", "stderr"):  # (the Mac app has no Terminal window, so nowhere to print to)
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w"))  # noqa: SIM115 - open until the game stops
    try:
        server = make_server(free_port(), open_tab)
    except ImportError:
        print("Playing in the browser needs the textual-serve package. Update the game, or install it with: "
              "uv tool install --force quill-and-dice", file=sys.stderr)
        return 1
    server.serve()
    return 0

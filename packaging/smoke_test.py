"""Checks a built download really works, before it's uploaded: starts it as a double-click would, opens a tab (a
websocket, as the browser does), checks the game's screen arrives, closes the tab and checks the game stops by
itself. Run after build.py, in the same environment (it uses aiohttp, which textual-serve brings).

    python packaging/smoke_test.py
"""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import aiohttp

DIST = Path(__file__).resolve().parent.parent / "dist"


def program() -> Path:
    if sys.platform == "darwin":
        return DIST / "Quill-and-Dice.app" / "Contents" / "MacOS" / "Quill-and-Dice"
    return DIST / "Quill-and-Dice" / ("Quill-and-Dice.exe" if sys.platform == "win32" else "Quill-and-Dice")


async def one_tab(url: str) -> str:
    screen = b""
    async with aiohttp.ClientSession() as session, \
            session.ws_connect(url.replace("http", "ws", 1) + "/ws?width=200&height=50",
                               headers={"Origin": url}) as ws:  # (as a browser says, or the game turns it away)
        try:
            async with asyncio.timeout(20):
                async for message in ws:
                    if isinstance(message.data, bytes | str):
                        screen += message.data if isinstance(message.data, bytes) else message.data.encode()
        except TimeoutError:
            pass  # (the tab stays open for a while, then closes)
    return screen.decode("utf-8", "ignore")


def main() -> None:
    env = dict(os.environ, BROWSER="true" if os.name != "nt" else "echo", QUILL_UPDATE_CHECK="false")
    game = subprocess.Popen([str(program())], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    url, said_starting = None, False
    started = time.monotonic()
    while url is None and time.monotonic() - started < 60:
        line = game.stdout.readline()
        print(line, end="")
        said_starting = said_starting or line.startswith("Starting Quill & Dice")
        found = re.search(r"http://127\.0\.0\.1:\d+", line)
        url = found.group() if found else None
    if not url:
        game.kill()
        sys.exit("The download didn't start its server.")
    if not said_starting and sys.platform != "darwin":  # (the Mac app has nowhere to print it)
        game.kill()
        sys.exit("The download didn't say it was starting before the slow part.")
    screen = asyncio.run(one_tab(url))
    print(f"The tab got {len(screen)} characters of screen.")
    plain = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", " ", screen)  # (without the colour and cursor codes)
    if len(screen) < 5000 or "Adventure" not in plain:  # (the story panel's title, on every screen)
        game.kill()
        sys.exit("The game's screen didn't arrive in the tab.")
    try:
        code = game.wait(timeout=40)  # (it stops 10 seconds after the last tab closes)
    except subprocess.TimeoutExpired:
        game.kill()
        sys.exit("The download didn't stop after its tab closed.")
    print(game.stdout.read(), end="")
    if code != 0:
        sys.exit(f"The download stopped with code {code}.")
    print("The download works.")


if __name__ == "__main__":
    main()

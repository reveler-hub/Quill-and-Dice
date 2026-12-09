"""`quill --browser`: the game in a browser tab, through textual-serve."""

import asyncio
import shlex
import socket
import sys

import pytest

from quill import browser, updates
from quill.tui.app import DungeonApp
from tests.test_tui import check, run, saves  # noqa: F401 - saves is a fixture
from tests.test_updates import (  # noqa: F401 - fixtures
    _game,
    _wait_for_popup,
    can_update,
    github,
)


def test_the_game_knows_when_it_is_in_a_browser_tab(monkeypatch):
    monkeypatch.delenv("TEXTUAL_DRIVER", raising=False)
    assert not browser.in_tab()
    monkeypatch.setenv("TEXTUAL_DRIVER", "textual.drivers.web_driver:WebDriver")  # (what textual-serve sets)
    assert browser.in_tab()


def test_the_port_is_one_nothing_is_using():
    port = browser.free_port()
    with socket.socket() as s:
        s.bind(("127.0.0.1", port))  # (would fail if something had it)


@pytest.mark.skipif(sys.platform == "win32", reason="the shell quoting checked here is the one for Mac and Linux")
def test_each_tab_starts_this_python_even_from_a_folder_with_spaces(monkeypatch):
    monkeypatch.setattr(sys, "executable", "/home/a player/Quill and Dice/bin/python")
    assert shlex.split(browser.game_command()) == ["/home/a player/Quill and Dice/bin/python", "-m", "quill"]


def test_quill_dash_dash_browser_runs_the_server(monkeypatch):
    import quill.tui.app as app_mod
    started = []
    monkeypatch.setattr(browser, "serve", lambda: started.append(True) or 0)
    monkeypatch.setattr(sys, "argv", ["quill", "--browser"])
    with pytest.raises(SystemExit) as stop:
        app_mod.main()
    assert started and stop.value.code == 0


def test_the_game_stops_a_while_after_the_last_tab_closes_but_not_on_a_reload(monkeypatch):
    monkeypatch.setattr(browser, "WAIT", 0.05)
    server = browser.make_server(browser.free_port(), open_tab=False)
    stopped = []
    monkeypatch.setattr(server, "request_exit", lambda: stopped.append(True))

    async def tabs():
        server.tab_opened()
        server.tab_opened()
        server.tab_closed()
        await asyncio.sleep(0.1)
        assert not stopped  # (one tab is still open)
        server.tab_closed()
        server.tab_opened()  # a reload: the page reconnects at once
        await asyncio.sleep(0.1)
        assert not stopped
        server.tab_closed()
        await asyncio.sleep(0.1)
        assert stopped == [True]

    asyncio.run(tabs())


def test_in_a_tab_the_update_popup_gives_the_command_instead_of_update_now(saves, github, can_update,  # noqa: F811
                                                                         monkeypatch):
    monkeypatch.setenv("TEXTUAL_DRIVER", "textual.drivers.web_driver:WebDriver")
    monkeypatch.setattr(updates, "how_installed", lambda: "uv")
    github("99.0.0")
    _game(saves)
    app = DungeonApp()
    seen = []
    run(app, [_wait_for_popup(app, None), check(lambda a: seen.append((a.screen.options, a.screen.body))),
              lambda a, p: p.press("n")])
    options, body = seen[0]
    assert options == ["View changelog", "Not now"] and "uv tool upgrade quill-and-dice" in body


@pytest.mark.parametrize("tab", [False, True])
def test_in_a_tab_there_is_no_quit_shortcut(saves, monkeypatch, tab):  # noqa: F811
    if tab:
        monkeypatch.setenv("TEXTUAL_DRIVER", "textual.drivers.web_driver:WebDriver")
    else:
        monkeypatch.delenv("TEXTUAL_DRIVER", raising=False)
    _game(saves)
    app = DungeonApp()
    shown, quits = [], []
    monkeypatch.setattr(app, "exit", lambda *a, **k: quits.append(True))
    run(app, [check(lambda a: shown.append({b.binding.action for b in a.active_bindings.values()})),
              lambda a, p: p.press("ctrl+q")])
    assert ("quit" in shown[0]) is not tab  # (the footer shows the shortcuts that are active)
    assert bool(quits) is not tab  # in a tab, Ctrl+Q doesn't quit the game


def test_the_download_opens_in_the_browser_and_each_tab_starts_the_game_with_play(monkeypatch):
    import quill.tui.app as app_mod
    monkeypatch.setattr(sys, "frozen", True, raising=False)  # (what PyInstaller sets in the download)
    monkeypatch.setattr(sys, "executable", "/Applications/Quill and Dice/quill")
    assert shlex.split(browser.game_command()) == ["/Applications/Quill and Dice/quill", "--play"] or \
        sys.platform == "win32"
    started = []
    monkeypatch.setattr(browser, "serve", lambda: started.append(True) or 0)
    monkeypatch.setattr(sys, "argv", ["quill"])  # a double-click: no options
    with pytest.raises(SystemExit):
        app_mod.main()
    assert started
    assert updates.how_installed() == "download" and updates.update_steps() is None
    assert "releases/latest" in updates.by_hand()


def test_the_downloads_update_popup_points_to_the_download_page(saves, github, monkeypatch):  # noqa: F811
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.delenv("TEXTUAL_DRIVER", raising=False)
    github("99.0.0")
    _game(saves)
    app = DungeonApp()
    seen = []
    run(app, [_wait_for_popup(app, None), check(lambda a: seen.append((a.screen.options, a.screen.body))),
              lambda a, p: p.press("n")])
    options, body = seen[0]
    assert options == ["View changelog", "Not now"] and "download the new version" in body


def test_a_mac_app_opened_from_finder_still_opens_in_the_browser(monkeypatch):
    import quill.tui.app as app_mod
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    started = []
    monkeypatch.setattr(browser, "serve", lambda: started.append(True) or 0)
    monkeypatch.setattr(sys, "argv", ["Quill-and-Dice", "-psn_0_12345"])  # (what older macOS adds)
    with pytest.raises(SystemExit):
        app_mod.main()
    assert started


def test_with_nowhere_to_print_the_server_still_starts(monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    ran = []

    class Server:
        def serve(self):
            ran.append(sys.stdout is not None)
    monkeypatch.setattr(browser, "make_server", lambda port, open_tab: Server())
    assert browser.serve() == 0 and ran == [True]


def test_the_browser_is_only_sent_there_once_the_game_can_be_reached(monkeypatch):
    import threading
    import time
    port = browser.free_port()
    opened, reachable = [], []

    def open_page(url):
        with socket.socket() as s, pytest.raises(OSError):
            s.bind(("127.0.0.1", port))  # (taken: the game is already listening on it)
        reachable.append(url)
        opened.append(url)
        loop.call_soon_threadsafe(server.request_exit)
    monkeypatch.setattr(browser.webbrowser, "open", open_page)
    server = browser.make_server(port, open_tab=True)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    timer = threading.Timer(15, lambda: loop.call_soon_threadsafe(server.request_exit))  # (never hangs the tests)
    timer.start()
    started = time.monotonic()
    server.serve()
    timer.cancel()
    loop.close()
    assert opened == reachable == [f"http://127.0.0.1:{port}"] and time.monotonic() - started < 15


def test_on_windows_a_tabs_game_ends_once_its_own_work_is_done(saves, monkeypatch):  # noqa: F811
    import threading
    import time
    ended, order = [], []
    monkeypatch.setattr(browser.os, "_exit", lambda code: ended.append(code))
    stuck = threading.Event()
    keys = threading.Thread(target=stuck.wait, name="textual-input")  # (Textual's, which never wakes on Windows)
    work = threading.Thread(target=lambda: (time.sleep(0.2), order.append("saved")), name="gm-turn")
    keys.start()
    work.start()
    browser.finish(0)
    assert order == ["saved"] and ended == [0] and keys.is_alive()  # waited for the turn, not for Textual's thread
    stuck.set()

    import quill.tui.app as app_mod

    class Closed:  # (the game, closed at once)
        update_on_exit, return_code = None, 0

        def __call__(self, **k):
            return self

        def run(self):
            pass
    finished = []
    monkeypatch.setattr(app_mod, "DungeonApp", Closed())
    monkeypatch.setattr(browser, "finish", lambda code: finished.append(code))
    monkeypatch.setattr(sys, "argv", ["quill", "--play"])
    for windows, tab in ((False, True), (True, False), (True, True)):
        monkeypatch.setattr(browser, "WINDOWS", windows)
        monkeypatch.setattr(browser, "in_tab", lambda tab=tab: tab)
        app_mod.main()
    assert finished == [0]  # only in a tab on Windows


def test_only_the_games_own_page_and_address_are_let_in():
    own, page = "127.0.0.1:5000", "http://127.0.0.1:5000"
    assert browser.allowed(5000, own, page, screen=True)
    assert browser.allowed(5000, "localhost:5000", "http://localhost:5000", screen=True)
    assert browser.allowed(5000, own, None, screen=False)  # (the browser asking for the page itself)
    assert not browser.allowed(5000, own, None, screen=True)  # the screen connection always says its page
    assert not browser.allowed(5000, own, "https://evil.example", screen=True)  # another website
    assert not browser.allowed(5000, own, "http://127.0.0.1:6000", screen=True)  # another local program's page
    assert not browser.allowed(5000, "evil.example:5000", page, screen=False)  # a website's name pointed here
    assert not browser.allowed(5000, None, None, screen=False)


def test_the_server_turns_away_other_web_pages(monkeypatch):
    from aiohttp import ClientSession, WSServerHandshakeError
    from aiohttp.test_utils import TestServer

    monkeypatch.setattr(browser, "game_command", lambda: f"{shlex.quote(sys.executable)} -c pass")
    port = browser.free_port()
    server = browser.make_server(port, open_tab=False)

    async def go():
        test = TestServer(await server._make_app(), host="127.0.0.1", port=port)
        await test.start_server()
        url = f"http://127.0.0.1:{port}"
        try:
            async with ClientSession() as http:
                async with http.get(url + "/") as r:
                    assert r.status == 200  # the game's own page
                async with http.get(url + "/", headers={"Host": f"evil.example:{port}"}) as r:
                    assert r.status == 403
                for origin in ("https://evil.example", None):
                    with pytest.raises(WSServerHandshakeError) as refused:
                        await http.ws_connect(url + "/ws", headers={"Origin": origin} if origin else {})
                    assert refused.value.status == 403
        finally:
            await test.close()
    asyncio.run(go())

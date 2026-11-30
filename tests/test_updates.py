"""The update check, offline: a pretend GitHub on this computer answers it."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from quill import __version__, updates
from quill.character import premade
from quill.state import GameState
from quill.tui.app import ChoicePrompt, DungeonApp
from tests.test_tui import check, run, saves  # noqa: F401 - saves is a fixture


def pretend_github(version: str | None) -> ThreadingHTTPServer:
    """A server on a free port that answers like GitHub's "latest release" (None: no release yet, a 404)."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # (the name http.server uses)
            host = f"http://127.0.0.1:{self.server.server_address[1]}"
            if self.path == f"/repos/{updates.REPO}/releases/latest" and version:
                code, body = 200, json.dumps({
                    "tag_name": f"v{version}", "name": f"Quill & Dice {version}", "draft": False,
                    "prerelease": False, "html_url": f"{host}/{updates.REPO}/releases/tag/v{version}",
                    "body": f"Pretend changes in {version}."}).encode()
            else:  # what GitHub says when there's no release yet
                code, body = 404, b'{"message": "Not Found"}'
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # (keep the test output quiet)
            pass

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


@pytest.fixture
def github(monkeypatch):
    """Start a pretend GitHub: github("0.2.0") says 0.2.0 is out, github(None) that nothing is. Checks are on."""
    servers = []

    def start(version):
        server = pretend_github(version)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        url = f"http://127.0.0.1:{server.server_address[1]}/repos/{updates.REPO}/releases/latest"
        monkeypatch.setenv("QUILL_UPDATE_URL", url)
        monkeypatch.setenv("QUILL_UPDATE_CHECK", "1")
        return server
    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_versions_compare_as_numbers():
    assert updates.parse_version("v0.10.0") > updates.parse_version("0.9.9")
    assert updates.parse_version("1.2") == (1, 2, 0)
    assert updates.parse_version("beta") is None and updates.parse_version("1.2.3.4") is None
    assert updates.parse_version(__version__)


def test_a_newer_release_is_found_and_an_equal_or_older_one_isnt(github):
    github("0.2.0")
    found = updates.newer_release()
    assert found.version == "0.2.0" and found.url.endswith("/releases/tag/v0.2.0")
    github(__version__)
    assert updates.newer_release() is None
    github("0.0.9")
    assert updates.newer_release() is None


def test_no_release_no_answer_or_a_garbled_one_says_nothing(github, monkeypatch):
    github(None)  # GitHub's "Not Found" before the first release
    assert updates.newer_release() is None
    server = github("0.2.0")
    server.shutdown()
    server.server_close()  # nothing listening: like having no internet
    assert updates.newer_release() is None

    class Garbled:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, n):
            return b"<html>not json"
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: Garbled())
    assert updates.newer_release() is None


def test_not_now_holds_until_an_even_newer_version(github):
    github("0.2.0")
    updates.remember("0.2.0")
    assert updates.newer_release() is None
    github("0.3.0")
    assert updates.newer_release().version == "0.3.0"


def test_turned_off_it_never_asks(github, monkeypatch):
    server = github("0.2.0")
    asked = []
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: asked.append(a) or None)
    monkeypatch.setenv("QUILL_UPDATE_CHECK", "0")
    assert updates.newer_release() is None and not asked
    assert server  # (still up: it was simply never asked)


def test_from_github_only_its_own_page_is_ever_opened(monkeypatch):
    class Answer:
        def __init__(self, data):
            self.data = json.dumps(data).encode()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, n):
            return self.data
    monkeypatch.setenv("QUILL_UPDATE_CHECK", "1")
    bad = {"tag_name": "v9.0.0", "html_url": "https://example.com/grab-your-password"}
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: Answer(bad))
    assert updates.newer_release() is None
    good = {"tag_name": "v9.0.0", "html_url": f"https://github.com/{updates.REPO}/releases/tag/v9.0.0"}
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: Answer(good))
    assert updates.newer_release().version == "9.0.0"
    for skipped in ({**good, "draft": True}, {**good, "prerelease": True}, [good]):
        monkeypatch.setattr("urllib.request.urlopen", lambda *a, s=skipped, **k: Answer(s))
        assert updates.newer_release() is None


def test_the_note_of_what_was_shown_is_never_taken_for_a_save(saves):  # noqa: F811
    from quill.tui.app import saved_games
    GameState(premade("wizard"), location="Tower").save()
    updates.remember("0.2.0")
    assert (saves / ".update-check").exists() and [p.name for p in saved_games()] == ["mira-thistlewick.json"]


def _wait_for_popup(app, pilot):
    async def step(app, pilot):
        for _ in range(40):
            if isinstance(app.screen, ChoicePrompt):
                return
            await pilot.pause(0.1)
    return step


def _game(saves):  # noqa: F811
    s = GameState(premade("wizard"), location="Tower")
    s.add_log("gm", "The tower is quiet.")
    s.save()
    return s


def test_the_app_offers_the_update_and_keeps_it_out_of_the_game(saves, github, monkeypatch):  # noqa: F811
    github("0.2.0")
    opened = []
    monkeypatch.setattr(DungeonApp, "open_url", lambda self, url, **k: opened.append(url))
    _game(saves)
    before = json.loads((saves / "mira-thistlewick.json").read_text())
    app = DungeonApp()
    seen = []
    run(app, [_wait_for_popup(app, None),
              check(lambda a: seen.append((a.screen.title_text, a.screen.options, a.screen.body))),
              lambda a, p: p.press("y")])  # View changelog
    title, options, body = seen[0]
    assert title == "🆕 Update available" and options == ["View changelog", "Not now"]
    assert "0.2.0 is out" in body and f"you have {__version__}" in body and "git pull" in body
    assert opened and opened[0].endswith("/releases/tag/v0.2.0")
    after = json.loads((saves / "mira-thistlewick.json").read_text())
    for key in ("log", "gm_history", "story_summary", "pending_roll"):
        assert after[key] == before[key], key  # nothing about the update in the story, save or GM's history
    assert not app.held_mechanics and updates.told_about() == "0.2.0"


def test_not_now_is_remembered_and_the_hourly_check_stays_quiet(saves, github):  # noqa: F811
    github("0.2.0")
    _game(saves)
    app = DungeonApp()
    shown = []
    async def next_hourly_check(app, pilot):
        await app._check_for_update().wait()
        await pilot.pause(2.5)  # (longer than the popup's wait for a free screen)
    run(app, [_wait_for_popup(app, None), lambda a, p: p.press("n"),  # Not now
              next_hourly_check, check(lambda a: shown.append(isinstance(a.screen, ChoicePrompt)))])
    assert shown == [False] and updates.told_about() == "0.2.0"
    assert all("update" not in e["text"].lower() for e in GameState.load(saves / "mira-thistlewick.json").log)


def test_the_popup_waits_while_the_gm_talks_or_another_popup_is_open(saves):  # noqa: F811
    _game(saves)
    app = DungeonApp()
    release = updates.Release("0.2.0", f"https://github.com/{updates.REPO}/releases/tag/v0.2.0")
    seen = []

    async def busy_then_free(app, pilot):
        app.busy = True  # the GM is mid-reply
        app._update_found(release)
        await pilot.pause(0.3)
        seen.append(("busy", isinstance(app.screen, ChoicePrompt)))
        app.busy = False
        for _ in range(40):
            if isinstance(app.screen, ChoicePrompt):
                break
            await pilot.pause(0.1)
        seen.append(("free", getattr(app.screen, "title_text", None)))
    run(app, [busy_then_free])
    assert seen == [("busy", False), ("free", "🆕 Update available")]

    app = DungeonApp()
    seen = []

    async def another_popup(app, pilot):
        app.push_screen(ChoicePrompt("🎲 Heroic Inspiration", "Reroll?", ["Reroll", "Keep it"]))
        await pilot.pause(0.2)
        app._update_found(release)
        await pilot.pause(0.3)
        seen.append(app.screen.title_text)  # still the roll's popup
        await pilot.press("n")
        for _ in range(40):
            if getattr(app.screen, "title_text", "") == "🆕 Update available":
                break
            await pilot.pause(0.1)
        seen.append(getattr(app.screen, "title_text", None))
    updates_told = updates.told_about()
    assert updates_told is None
    run(app, [another_popup])
    assert seen == ["🎲 Heroic Inspiration", "🆕 Update available"]

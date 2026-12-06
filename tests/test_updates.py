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
    """Start a pretend GitHub: github("99.0.0") says 99.0.0 is out, github(None) that nothing is. Checks are on."""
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
    github("99.0.0")
    found = updates.newer_release()
    assert found.version == "99.0.0" and found.url.endswith("/releases/tag/v99.0.0")
    github(__version__)
    assert updates.newer_release() is None
    github("0.0.9")
    assert updates.newer_release() is None


def test_no_release_no_answer_or_a_garbled_one_says_nothing(github, monkeypatch):
    github(None)  # GitHub's "Not Found" before the first release
    assert updates.newer_release() is None
    server = github("99.0.0")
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
    github("99.0.0")
    updates.remember("99.0.0")
    assert updates.newer_release() is None
    github("99.1.0")
    assert updates.newer_release().version == "99.1.0"


def test_turned_off_it_never_asks(github, monkeypatch):
    server = github("99.0.0")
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
    updates.remember("99.0.0")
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


@pytest.fixture
def can_update(monkeypatch):
    """This copy can update itself (as if installed with uv), without anything really being run."""
    monkeypatch.setattr(updates, "update_steps", lambda how=None: [(["uv", "tool", "upgrade", updates.PACKAGE],
                                                                      None)])


def test_the_app_offers_the_update_and_keeps_it_out_of_the_game(saves, github, can_update,  # noqa: F811
                                                                 monkeypatch):
    github("99.0.0")
    opened = []
    monkeypatch.setattr(DungeonApp, "open_url", lambda self, url, **k: opened.append(url))
    _game(saves)
    before = json.loads((saves / "mira-thistlewick.json").read_text())
    app = DungeonApp()
    seen = []
    look = check(lambda a: seen.append((a.screen.title_text, a.screen.options, a.screen.body)))
    run(app, [_wait_for_popup(app, None), look,
              lambda a, p: p.press("1"),  # View changelog: opens it, and the popup comes back
              look, lambda a, p: p.press("3")])  # Not now
    title, options, body = seen[0]
    assert title == "🆕 Update available" and options == ["View changelog", "Update now", "Not now"]
    assert "99.0.0 is out" in body and f"you have {__version__}" in body and "starts it again" in body
    assert opened and opened[0].endswith("/releases/tag/v99.0.0")
    assert seen[1] == seen[0]  # (back after the changelog)
    after = json.loads((saves / "mira-thistlewick.json").read_text())
    for key in ("log", "gm_history", "story_summary", "pending_roll"):
        assert after[key] == before[key], key  # nothing about the update in the story, save or GM's history
    assert not app.held_mechanics and updates.told_about() == "99.0.0" and app.update_on_exit is None


def test_update_now_closes_the_game_saved_and_installs_after(saves, github, can_update, monkeypatch):  # noqa: F811
    github("99.0.0")
    _game(saves)
    before = json.loads((saves / "mira-thistlewick.json").read_text())
    app = DungeonApp()
    run(app, [_wait_for_popup(app, None), lambda a, p: p.press("2")])  # Update now
    assert app.update_on_exit == "99.0.0" and app.return_code == 0  # (closed normally)
    after = json.loads((saves / "mira-thistlewick.json").read_text())
    assert after["log"] == before["log"] and after["gm_history"] == before["gm_history"]
    assert updates.told_about() is None  # (if the update fails, the popup comes back next time)

    import quill.tui.app as app_mod
    installed = []

    class Closed:  # (stands in for the game: it closes at once, after "Update now" or not)
        def __init__(self, update):
            self.update_on_exit = update

        def __call__(self, **k):
            return self

        def run(self):
            pass
    monkeypatch.setattr(updates, "update_and_restart", lambda version: installed.append(version))
    for update in (None, "99.0.0"):
        monkeypatch.setattr(app_mod, "DungeonApp", Closed(update))
        app_mod.main()
    assert installed == ["99.0.0"]  # only after Update now


def test_where_the_game_cannot_update_itself_the_popup_says_how(saves, github, monkeypatch):  # noqa: F811
    github("99.0.0")
    monkeypatch.setattr(updates, "update_steps", lambda how=None: None)
    monkeypatch.setattr(updates, "how_installed", lambda: "uv")
    _game(saves)
    app = DungeonApp()
    seen = []
    run(app, [_wait_for_popup(app, None), check(lambda a: seen.append((a.screen.options, a.screen.body))),
              lambda a, p: p.press("n")])
    options, body = seen[0]
    assert options == ["View changelog", "Not now"] and "uv tool upgrade quill-and-dice" in body


def test_how_the_game_was_installed_decides_how_it_updates(tmp_path, monkeypatch):
    env, project = tmp_path / "env", tmp_path / "game"
    env.mkdir()
    project.mkdir()
    monkeypatch.setattr(updates, "PROJECT", project)
    monkeypatch.setattr(updates.sys, "prefix", str(env))
    assert updates.how_installed() is None and updates.update_steps() is None
    assert updates.by_hand() == "see https://github.com/reveler-hub/Quill-and-Dice"
    (env / "uv-receipt.toml").write_text("[tool]\n")  # installed with uv
    monkeypatch.setattr(updates, "_find_uv", lambda: "/home/me/.local/bin/uv")
    assert updates.how_installed() == "uv"
    assert updates.update_steps() == [(["/home/me/.local/bin/uv", "tool", "upgrade", "quill-and-dice"], None)]
    monkeypatch.setattr(updates, "WINDOWS", True)  # (Windows: it updates too, from a new window)
    assert updates.update_steps() == [(["/home/me/.local/bin/uv", "tool", "upgrade", "quill-and-dice"], None)]
    assert updates.by_hand() == "uv tool upgrade quill-and-dice"
    monkeypatch.setattr(updates, "WINDOWS", False)
    monkeypatch.setattr(updates, "_find_uv", lambda: None)
    assert updates.update_steps() is None  # (uv itself can't be found)
    (env / "uv-receipt.toml").unlink()
    (project / ".git").mkdir()  # a copy made with git
    (project / "pyproject.toml").write_text("")
    monkeypatch.setattr(updates.sys, "base_prefix", "/usr")  # (running in the game's virtual environment)
    steps = updates.update_steps()
    assert updates.how_installed() == "git" and steps[0][0][1:] == ["pull", "--ff-only"] and steps[0][1] == project
    assert steps[1][0][1:4] == ["-m", "pip", "install"] and "requirements.txt" in steps[1][0] and len(steps) == 2


def test_updating_runs_each_step_then_restarts_and_stops_at_a_failure(monkeypatch, capsys):
    ran, restarted = [], []
    monkeypatch.setattr(updates, "WINDOWS", False)  # (Linux and Mac: every step here, then a restart)
    monkeypatch.setattr(updates, "update_steps", lambda how=None: [(["git", "pull"], None), (["pip", "x"], None)])
    monkeypatch.setattr(updates, "how_installed", lambda: "git")
    monkeypatch.setattr(updates, "_restart", lambda: restarted.append(True))
    monkeypatch.setattr(updates, "_run", lambda command, cwd: ran.append(command[0]) or 0)
    assert updates.update_and_restart("99.0.0") and ran == ["git", "pip"] and restarted == [True]
    assert "Updating Quill & Dice to 99.0.0" in capsys.readouterr().out
    ran.clear()
    restarted.clear()
    monkeypatch.setattr(updates, "_run", lambda command, cwd: ran.append(command[0]) or 1)  # git pull fails
    assert not updates.update_and_restart("99.0.0") and ran == ["git"] and not restarted
    out = capsys.readouterr().out
    assert "didn't finish (git stopped with code 1)" in out and "Your game is saved" in out and "git pull" in out

    def missing(command, cwd):
        raise FileNotFoundError("no such program")
    monkeypatch.setattr(updates, "_run", missing)
    assert not updates.update_and_restart("99.0.0") and "no such program" in capsys.readouterr().out
    monkeypatch.setattr(updates, "update_steps", lambda how=None: None)
    assert not updates.update_and_restart("99.0.0") and "can't update this copy" in capsys.readouterr().out


def test_not_now_is_remembered_and_the_hourly_check_stays_quiet(saves, github, can_update):  # noqa: F811
    github("99.0.0")
    _game(saves)
    app = DungeonApp()
    shown = []
    async def next_hourly_check(app, pilot):
        await app._check_for_update().wait()
        await pilot.pause(2.5)  # (longer than the popup's wait for a free screen)
    run(app, [_wait_for_popup(app, None), lambda a, p: p.press("escape"),  # Not now
              next_hourly_check, check(lambda a: shown.append(isinstance(a.screen, ChoicePrompt)))])
    assert shown == [False] and updates.told_about() == "99.0.0"
    assert all("update" not in e["text"].lower() for e in GameState.load(saves / "mira-thistlewick.json").log)


def test_the_popup_waits_while_the_gm_talks_or_another_popup_is_open(saves):  # noqa: F811
    _game(saves)
    app = DungeonApp()
    release = updates.Release("99.0.0", f"https://github.com/{updates.REPO}/releases/tag/v99.0.0")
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


def test_on_windows_a_uv_copy_updates_from_a_new_window_after_the_game_closes(tmp_path, monkeypatch, capsys):
    env = tmp_path / "env"
    env.mkdir()
    (env / "uv-receipt.toml").write_text("[tool]\n")
    monkeypatch.setattr(updates.sys, "prefix", str(env))
    monkeypatch.setattr(updates, "WINDOWS", True)
    monkeypatch.setattr(updates, "_find_uv", lambda: "C:\\Users\\o'brien\\.local\\bin\\uv.exe")
    monkeypatch.setattr(updates.os, "getpid", lambda: 4321)
    scripts = []
    monkeypatch.setattr(updates, "_hand_over", scripts.append)
    assert updates.update_and_restart("99.0.0")
    script = scripts[0]
    assert "Wait-Process -Id 4321" in script  # (it waits for this game to close first)
    assert "& 'C:\\Users\\o''brien\\.local\\bin\\uv.exe' tool upgrade quill-and-dice" in script  # (quoted)
    assert "for ($try = 1; $try -le 10" in script and "& quill" in script and "Read-Host" in script
    assert "99.0.0" in script and "new window" in capsys.readouterr().out
    assert "the new version" in updates.windows_script(["uv"], "99.0.0; Remove-Item", 1)  # (only a real version)

    def cannot(script):
        raise OSError("powershell not found")
    monkeypatch.setattr(updates, "_hand_over", cannot)
    assert not updates.update_and_restart("99.0.0")
    assert "uv tool upgrade quill-and-dice" in capsys.readouterr().out


def test_on_windows_a_git_copy_pulls_then_reinstalls_from_a_new_window(tmp_path, monkeypatch, capsys):
    """pip can't replace .venv\\Scripts\\quill.exe while the game it started is still running (WinError 32)."""
    project = tmp_path / "o'game"
    project.mkdir()
    python = "C:\\Users\\me\\o'game\\.venv\\Scripts\\python.exe"
    monkeypatch.setattr(updates, "WINDOWS", True)
    monkeypatch.setattr(updates, "how_installed", lambda: "git")
    monkeypatch.setattr(updates.sys, "executable", python)
    monkeypatch.setattr(updates, "update_steps", lambda how=None: [
        (["git", "pull", "--ff-only"], project),
        ([python, "-m", "pip", "install", "--quiet", "-r", "requirements.txt"], project)])
    monkeypatch.setattr(updates.os, "getpid", lambda: 4321)
    ran, scripts = [], []
    monkeypatch.setattr(updates, "_run", lambda command, cwd: ran.append(command[0]) or 0)
    monkeypatch.setattr(updates, "_hand_over", scripts.append)
    assert updates.update_and_restart("99.0.0")
    assert ran == ["git"]  # (git pull runs now: it replaces no running program)
    script = scripts[0]
    assert "Wait-Process -Id 4321" in script and "for ($try = 1; $try -le 10" in script
    assert f"Set-Location -LiteralPath '{str(project).replace(chr(39), chr(39) * 2)}'" in script
    assert "& 'C:\\Users\\me\\o''game\\.venv\\Scripts\\python.exe' -m pip install --quiet -r requirements.txt" in script
    assert "-m quill" in script and "& quill" not in script  # (quill isn't on the PATH outside the venv)
    assert "new window" in capsys.readouterr().out

    ran.clear()
    scripts.clear()
    monkeypatch.setattr(updates, "_run", lambda command, cwd: ran.append(command[0]) or 1)  # git pull fails
    assert not updates.update_and_restart("99.0.0") and ran == ["git"] and not scripts
    assert "didn't finish" in capsys.readouterr().out

    monkeypatch.setattr(updates, "_run", lambda command, cwd: 0)
    monkeypatch.setattr(updates, "update_steps", lambda how=None: [(["git", "pull", "--ff-only"], project)])
    assert updates.update_and_restart("99.0.0") and not scripts  # (no virtual environment: nothing to reinstall)

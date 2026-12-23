"""When the GM can't answer (credit or plan usage run out, Claude busy, no internet): a popup in plain words with
Retry and Ok, no links, and nothing about it in the story, the save or the GM's history."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import anthropic
import pytest

from quill.character import premade
from quill.dice import Dice
from quill.gm import GameMaster, TurnResult, api_problem, plain_words
from quill.gm_cli import cli_exception_problem, cli_problem
from quill.state import GameState
from quill.tui.app import ChoicePrompt, DungeonApp
from tests.test_tui import check, run, type_command

LINK = "Visit https://claude.ai/settings/billing to sort it out."


@pytest.fixture
def claude_says():
    """A pretend Claude on this computer that answers every request with one error, as the real API does."""
    servers = []

    def start(status, error):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                body = json.dumps({"type": "error", "error": error, "request_id": "req_test"}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        client = anthropic.Anthropic.real(api_key="test", base_url=f"http://127.0.0.1:{server.server_address[1]}",
                                          max_retries=0)
        state = GameState(premade("rogue"), location="Road")
        return state, GameMaster(state, Dice(), client=client)
    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize(("status", "error", "title", "says"), [
    (402, {"type": "billing_error", "message": "Your credit balance is too low. " + LINK}, "Out of API credit",
     "Add credit to your API account"),
    (400, {"type": "invalid_request_error", "message": "You have reached your specified workspace API usage "
           "limits. You will regain access on 2027-01-01 at 00:00 UTC."}, "Spending limit reached", "2027-01-01"),
    (429, {"type": "rate_limit_error", "message": "You have reached your API usage limits: access resumes on "
           "2027-01-01.", "details": {"error_code": "enforced_spend_limit_reached"}}, "Monthly spending cap reached",
     "Retrying won't help"),
    (429, {"type": "rate_limit_error", "message": "Too many tokens per minute."}, "Too many requests",
     "Wait a minute"),
    (529, {"type": "overloaded_error", "message": "Overloaded"}, "Claude is overloaded", "very busy"),
    (500, {"type": "api_error", "message": "Internal error"}, "Problem on Claude's side", "Wait a moment"),
    (401, {"type": "authentication_error", "message": "invalid x-api-key"}, "API key not accepted",
     "/apikey to replace it"),
])
def test_api_problems_are_told_in_plain_words_without_links(claude_says, status, error, title, says):
    state, gm = claude_says(status, error)
    result = gm.turn("I open the door")
    assert result.error_title == title and says in result.error, result.error
    assert "http" not in result.error and "claude.ai" not in result.error and "Error code" not in result.error
    assert result.unheard and state.gm_history == []  # the GM never got it: Retry sends it again


def test_no_internet_and_odd_errors_still_read_plainly():
    import socket
    with socket.socket() as spare:  # (a port nothing is listening on: like having no internet)
        spare.bind(("127.0.0.1", 0))
        port = spare.getsockname()[1]
    client = anthropic.Anthropic.real(api_key="test", base_url=f"http://127.0.0.1:{port}", max_retries=0)
    state = GameState(premade("rogue"), location="Road")
    result = GameMaster(state, Dice(), client=client).turn("hello?")
    assert result.error_title == "Couldn't reach Claude" and "internet connection" in result.error and result.unheard
    for body in ({}, "not even a dict", {"error": "nor this"}):
        odd = type("Odd", (Exception,), {"status_code": 500, "body": body})()
        assert api_problem(odd)[0] == "Problem on Claude's side"
    title, words = api_problem(ValueError("something odd https://example.com"))
    assert title == "The GM ran into a problem" and "http" not in words


def test_a_turn_cut_off_after_the_gm_did_something_was_heard():
    from tests.test_gm import make, reply
    _, _, gm = make([
        reply("A chest!", ("change_inventory", {"item": "potion of healing", "qty": 1}), stop="tool_use"),
        ConnectionError("down"),
    ])
    result = gm.turn("I open the chest.")
    assert result.error and not result.unheard  # (Retry asks the GM to carry on, not to hear it again)


def test_not_logged_in_says_how_to_log_in_with_or_without_the_claude_command(monkeypatch):
    from quill import gm_cli
    monkeypatch.setattr(gm_cli, "_find_claude", lambda: "/usr/bin/claude")
    title, words = cli_problem("authentication_failed")
    assert title == "Claude CLI isn't logged in" and "run `claude` in a terminal" in words
    monkeypatch.setattr(gm_cli, "_find_claude", lambda: None)  # no `claude`: the game's built-in copy only
    title, words = cli_problem("authentication_failed")
    assert "install the Claude CLI and log in with `claude`" in words
    assert "run `claude` in a terminal" not in words and "http" not in words


def test_claude_code_problems_say_when_usage_comes_back_and_never_link():
    title, words = cli_problem("rate_limit", "You've hit your limit · resets 5pm (Europe/London). Upgrade at "
                                             "claude.ai/upgrade")
    assert title == "Usage limit reached" and "5pm (Europe/London)" in words and "claude.ai" not in words
    title, words = cli_problem("rate_limit", "Claude AI usage limit reached|1767225600")  # (older Claude CLI)
    assert " on 1 January" in words or " on 31 December" in words  # (in this computer's time zone)
    assert "comes back after a while" in cli_problem("rate_limit")[1]
    title, words = cli_problem("billing_error", LINK)
    assert title == "Billing problem" and words == ("Your Claude plan has a billing problem, so the GM can't "
                                                    "answer. Sort it out in your Claude account, then choose Retry.")
    title, words = cli_problem("something_new", "Go to https://claude.ai now. It broke.")
    assert title == "The GM ran into a problem" and "It broke" in words and "claude.ai" not in words
    assert cli_exception_problem(type("CLINotFoundError", (Exception,), {})())[0] == "Claude CLI not found"
    assert cli_exception_problem(TimeoutError())[0] == "The GM took too long"
    title, words = cli_exception_problem(ModuleNotFoundError("No module named 'claude_agent_sdk'"))
    assert title == "Claude CLI can't be used" and "internet" not in words and "Retry" not in words
    assert plain_words("A. Visit www.claude.com today. B.") == "A. B"


class FlakyGM:
    """Stands in for the GM: gives these results in turn and notes what each turn was sent."""
    online = started = True
    label = "Test GM"

    def __init__(self, *results):
        self.results, self.turns = list(results), []

    def turn(self, text, mechanics=None, **callbacks):
        self.turns.append((text, list(mechanics or [])))
        return self.results.pop(0)

    def cost(self):
        return None

    def close(self):
        pass


def _app(gm):
    state = GameState(premade("wizard"), location="Tower")
    state.add_log("gm", "The tower is quiet.")
    return DungeonApp(state=state, gm=gm)


def _popup(seen):
    return check(lambda a: seen.append((a.screen.title_text, a.screen.options, a.screen.body)
                                       if isinstance(a.screen, ChoicePrompt) else None))


def test_retry_sends_the_same_words_and_fight_results_again():
    out = TurnResult(error="Your API account has run out of credit.", error_title="Out of API credit", unheard=True)
    gm = FlakyGM(out, TurnResult(text="The door creaks open."))
    app = _app(gm)
    seen = []

    def held(a):
        a.held_mechanics = ["Goblin takes 7 piercing"]
    run(app, [check(held), type_command("I open the door"), _popup(seen), lambda a, p: p.press("y")])  # Retry
    title, options, body = seen[0]
    assert title == "⚠ Out of API credit" and options == ["Retry", "Ok"] and "didn't get your last message" in body
    assert gm.turns == [("I open the door", ["Goblin takes 7 piercing"])] * 2
    log = app.state.log
    assert [e["text"] for e in log if e["kind"] == "player"] == ["I open the door"]
    assert not any(e["kind"] == "error" or "credit" in e["text"] for e in log)  # nothing about it in the story
    assert not app.held_mechanics


def test_ok_puts_the_words_back_in_the_box_and_keeps_fight_results():
    gm = FlakyGM(TurnResult(error="Claude's servers are very busy.", error_title="Claude is overloaded",
                            unheard=True))
    app = _app(gm)

    def held(a):
        a.held_mechanics = ["Goblin takes 7 piercing"]
    box = []
    run(app, [check(held), type_command("I open the door"), lambda a, p: p.press("n"),  # Ok
              check(lambda a: box.append(a.query_one("#main Input").value))])
    assert box == ["I open the door"]
    assert [e["text"] for e in app.state.log] == ["The tower is quiet."]  # (it comes back when they send it)
    assert app.held_mechanics == ["Goblin takes 7 piercing"] and len(gm.turns) == 1


def test_retry_after_the_gm_had_started_asks_it_to_carry_on():
    gm = FlakyGM(TurnResult(error="The game couldn't reach Claude.", error_title="Couldn't reach Claude"),
                 TurnResult(text="…and the chest creaks open."))
    app = _app(gm)
    seen = []
    run(app, [type_command("I open the chest"), _popup(seen), lambda a, p: p.press("y")])
    assert "carry on from where it stopped" in seen[0][2]
    assert gm.turns == [("I open the chest", []), (None, [])]  # (the GM already had their words)
    assert [e["text"] for e in app.state.log if e["kind"] == "player"] == ["I open the chest"]

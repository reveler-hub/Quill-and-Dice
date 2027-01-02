"""A refusal the GM puts right is never seen; one it can't shows only if it says nothing; and a bug log for
GitHub holds only what's needed, shown first, written only with a yes."""

from quill import actions, bug_log, gm_tools
from tests.test_items import hero


def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(bug_log, "folder", lambda: tmp_path / "bug-logs")
    bug_log.REFUSED.clear()
    s, d = hero("fighter", 3)
    gm_tools.new_reply(s)
    return s, d


def test_a_refusal_the_gm_puts_right_is_never_shown(monkeypatch, tmp_path):
    s, d = setup(monkeypatch, tmp_path)
    summary, events = gm_tools.gm_call(s, d, "equip_item", {"item": "flail of wonders"})
    assert summary.startswith("error:") and "hasn't seen" in summary and not [e for e in events if e.kind == "error"]
    gm_tools.gm_call(s, d, "change_inventory", {"item": "flail", "quantity": 1})
    gm_tools.gm_call(s, d, "equip_item", {"item": "flail"})
    assert bug_log.still_refused(s) == []


def test_a_refusal_left_standing_is_held_for_the_end_of_the_reply(monkeypatch, tmp_path):
    s, d = setup(monkeypatch, tmp_path)
    gm_tools.gm_call(s, d, "equip_item", {"item": "flail of wonders"})
    held = bug_log.still_refused(s)
    assert held and held[0].kind == "error" and bug_log.still_refused(s) == []


def test_a_bug_log_holds_only_the_fault_and_needs_a_yes(monkeypatch, tmp_path):
    s, d = setup(monkeypatch, tmp_path)
    s.add_log("player", "I whisper THE PLAYER'S WORDS to the door")
    s.add_log("gm", "THE STORY TEXT of the moonlit door")
    gm_tools.gm_call(s, d, "use_item", {"item": "moon key"})
    shown = []
    monkeypatch.setattr(actions, "ask_choice",
                        lambda title, body, options, verbatim=False: shown.append((body, verbatim)) and 1)
    gm_tools.gm_call(s, d, "bug_log", {"what_happened": "The key wouldn't turn."})
    assert not (tmp_path / "bug-logs").exists() and "use_item" in shown[0][0] and shown[0][1]
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options, verbatim=False: 0)
    _, events = gm_tools.gm_call(s, d, "bug_log", {"what_happened": "The key wouldn't turn."})
    logs = list((tmp_path / "bug-logs").glob("quill-bug-*.txt"))
    assert len(logs) == 1 and "bug-logs" in " ".join(e.text for e in events)
    body = logs[0].read_text()
    assert "Quill and Dice" in body and "use_item" in body and "The key wouldn't turn." in body
    assert "'s bag:" in body  # (an item refusal: whose bag holds what)
    assert "why: " in body and "✗" not in body and "[" not in body.split("why: ")[1].split("\n")[0]
    assert "THE STORY TEXT" not in body and "THE PLAYER'S WORDS" not in body and s.character.name in body
    assert "error" in gm_tools.gm_call(s, d, "bug_log", {"what_happened": "again"})[0]  # (logged: nothing left)


class RefusedGM:
    """A GM whose one call is refused (a file nobody has), then says this, or nothing."""
    online = started = True
    label = "Test GM"

    def __init__(self, app_state, says):
        self.state, self.says = app_state, says

    def turn(self, text, mechanics=None, **callbacks):
        from quill.dice import Dice
        from quill.gm import TurnResult
        gm_tools.new_reply(self.state)
        _, events = gm_tools.gm_call(self.state, Dice(), "equip_item", {"item": "flail of wonders"})
        callbacks["on_events"](events)
        return TurnResult(text=self.says)

    def cost(self):
        return None

    def close(self):
        pass


def _story_after(says):
    from quill.tui.app import DungeonApp
    from tests.test_gm_problems import _app
    from tests.test_tui import run, type_command
    app = _app(None)
    app = DungeonApp(state=app.state, gm=RefusedGM(app.state, says))
    run(app, [type_command("I swing my flail of wonders")])
    return [e for e in app.state.log if e["kind"] == "error"]


def test_the_refusal_shows_only_when_the_gm_says_nothing_about_it():
    assert not _story_after("You don't have a flail of wonders: maybe the one in the shop window?")
    assert _story_after("")

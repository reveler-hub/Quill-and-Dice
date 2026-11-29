"""Keep a command's result when the app is killed at a popup.

A popup (Heroic Inspiration, Shield, a feature to spend...) waits in the middle of a command, after the dice
have been rolled and shown. If the app is killed there (kill -9, closing the window on Windows), the save on
disk would still be from before the command, so reopening would roll again. To stop that, just before each
popup the game writes the state from before the command, plus what the command was, the dice rolled so far
and the answers already given. Loading such a save plays the command again with the same dice and answers,
and takes the "no" answer for the popup that was left open: the same as quitting at it.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from .dice import Dice
from .events import Event, info

_lock = threading.Lock()
_active: dict | None = None  # the command running now, while popups can be shown
_replaying = False


def start(state, dice: Dice, kind: str, payload) -> bool:
    """A command ("command", its line) or GM tool ("tool", [name, args]) begins. False when one is already
    being journaled (a tool inside /gm) or nothing could interrupt it (no popups can be shown)."""
    global _active
    from . import actions
    if _replaying or (actions.ask_reroll is None and actions.ask_choice is None):
        return False
    with _lock:
        if _active is not None:
            return False
        _active = {"state": state, "dice": dice, "before": json.dumps(state.to_dict()), "path": state.save_path(),
                   "unfinished": {"kind": kind, "payload": payload, "faces": [], "answers": []}}
    dice.tape = _active["unfinished"]["faces"]
    return True


def finish() -> None:
    """The command finished (its result is saved the usual way)."""
    global _active
    with _lock:
        if _active is not None:
            _active["dice"].tape = None
        _active = None


def before_popup() -> None:
    """A popup is about to show: write the save so that killing the app here keeps the dice already rolled."""
    _write()


def answered(value) -> None:
    """The player answered a popup: note it, so a replay gives the same answer."""
    if _active is not None:
        _active["unfinished"]["answers"].append(value)
        _write()


def _write() -> None:
    a = _active
    if a is None:
        return
    d = json.loads(a["before"])
    d["unfinished"] = a["unfinished"]
    path: Path = a["path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    tmp.replace(path)


class ReplayDice(Dice):
    """Gives back the recorded faces in order, then rolls fresh ones."""

    def __init__(self, faces: list):
        super().__init__()
        self.faces = [tuple(f) for f in faces]

    def die(self, sides: int) -> int:
        if self.faces and self.faces[0][0] == sides:
            return int(self.faces.pop(0)[1])
        self.faces = []  # out of step: the rest is rolled fresh
        return super().die(sides)


def replay(state, unfinished: dict) -> list[Event]:
    """Play a command cut off at a popup again: same dice, same answers, and "no" to the popup left open."""
    global _replaying
    from . import actions, commands, gm_tools
    answers = list(unfinished.get("answers", []))
    dice = ReplayDice(unfinished.get("faces", []))
    hooks = actions.ask_reroll, actions.ask_choice
    actions.ask_reroll = lambda what: bool(answers.pop(0)) if answers else False
    actions.ask_choice = lambda title, body, options: answers.pop(0) if answers else None
    _replaying = True
    try:
        if unfinished.get("kind") == "tool":
            name, args = unfinished["payload"]
            _, events = gm_tools.dispatch(state, dice, name, dict(args))
        else:
            events = commands.handle(state, dice, unfinished["payload"]).events
    finally:
        _replaying = False
        actions.ask_reroll, actions.ask_choice = hooks
    return [info("[dim]The game was closed at a question, so it was answered \"no\" and finished like this:[/dim]",
                 "The app was closed at a popup; the action finished with its default answer")] + events

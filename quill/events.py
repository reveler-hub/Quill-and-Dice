from __future__ import annotations

from dataclasses import dataclass

from rich.markup import escape


@dataclass
class Event:
    """Something that happened in the game.

    `text` is Rich markup shown in the TUI. `gm` is a short plain-text line
    for the Game Master (Claude); None means the GM doesn't need to know.
    """

    kind: str  # roll | info | combat | error | system | levelup
    text: str
    gm: str | None = None


def untagged(text: str) -> str:
    """Text with its angle brackets swapped for look-alikes, so nothing in it can open or close one of the
    app's blocks: a hero's name or the player's words can't pretend to be <mechanics> or <state>."""
    return text.replace("<", "‹").replace(">", "›")


def error(text: str) -> Event:
    """A refusal. Its text is plain (it often repeats what the player typed), so brackets show as typed."""
    return Event("error", f"[b #f7768e]✗[/] {escape(text)}")


def info(text: str, gm: str | None = None) -> Event:
    return Event("info", text, gm)

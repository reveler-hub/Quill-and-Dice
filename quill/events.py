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


def unbracketed(value):
    """Text with its square brackets made round, so it can never be read as screen markup: a stray "[x=$y]" in a
    name would crash the screen, and "[@click=...]" would make a clickable action. For names and other text the GM
    or a save hands the game; goes into lists and dicts."""
    if isinstance(value, str):
        return value.replace("[", "(").replace("]", ")")
    if isinstance(value, list):
        return [unbracketed(v) for v in value]
    if isinstance(value, dict):
        return {k: unbracketed(v) for k, v in value.items()}
    return value


def error(text: str) -> Event:
    """A refusal. Its text is plain (it often repeats what the player typed), so brackets show as typed."""
    return Event("error", f"[b #f7768e]✗[/] {escape(text)}")


def info(text: str, gm: str | None = None) -> Event:
    return Event("info", text, gm)

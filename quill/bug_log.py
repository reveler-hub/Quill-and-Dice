"""When the game refuses something the GM tried: the player doesn't see the refusal unless the GM can't put it
right, and when it looks like a fault in the game, a small log file the player can attach to a GitHub issue.

The log holds only what's needed to find the fault: the game's version, the refused calls and why, and the game
facts those refusals turned on (whose bag holds what, for an item). Never the story, nor what the player typed.
The game writes it, never the GM, into one folder of the game's own, and the player sees all of it first."""

from __future__ import annotations

import json
import platform
import time
from pathlib import Path

from rich.text import Text

from .events import Event, error, info
from .state import GameState, _data_dir

ISSUES = "https://github.com/reveler-hub/Quill-and-Dice/issues/new"
KEPT = 8  # the refusals remembered for a log (this session only, never saved)
REFUSED: list[dict] = []

ITEM_TOOLS = {"use_item", "equip_item", "attune_item", "change_inventory", "install_upgrade"}
FIGHT_TOOLS = {"start_combat", "enemy_status", "end_combat", "player_attack", "player_cast", "move_player",
               "set_cover", "player_action", "affect_enemy", "end_player_turn", "companion", "damage_player",
               "heal_player", "set_condition"}
SPELL_TOOLS = {"player_cast", "teach_spell"}


def folder() -> Path:
    return _data_dir() / "bug-logs"


def refused(state: GameState, name: str, args: dict, summary: str, events: list[Event]) -> None:
    """The game turned down a GM call: hold its ✗ lines back (the GM may put it right), and remember it for a log."""
    why = next((Text.from_markup(e.text).plain.lstrip("✗ ").strip() for e in events if e.kind == "error"),
               summary.removeprefix("error:").strip())
    state.gm_reply.setdefault("refused", []).append({"tool": name, "events": events})
    REFUSED.append({"tool": name, "args": {k: v for k, v in args.items() if k != "private_note"}, "why": why,
                    "facts": facts(state, name)})
    del REFUSED[:-KEPT]


def worked(state: GameState, name: str) -> None:
    """A GM call went through: any refusal of the same kind earlier in this reply was put right, so it's dropped."""
    held = state.gm_reply.get("refused")
    if held:
        state.gm_reply["refused"] = [r for r in held if r["tool"] != name]


def still_refused(state: GameState) -> list[Event]:
    """The ✗ lines of refusals nothing in this reply put right (shown only if the GM said nothing about them)."""
    held = state.gm_reply.pop("refused", [])
    return [e for r in held for e in r["events"]]


def facts(state: GameState, tool: str) -> list[str]:
    """The game facts a refusal of this tool turns on, in plain lines."""
    pair = [c for c in (state.hero, state.the_partner) if c]
    out = [f"{c.name}: {c.cls} level {c.level}, HP {c.hp}/{c.hp_max}"
           + (f", conditions: {', '.join(c.conditions)}" if c.conditions else "") for c in pair]
    out.append(f"acting: {state.acting}")
    if tool in ITEM_TOOLS:
        for c in pair:
            out.append(f"{c.name}'s bag: " + (", ".join(f"{i.name} x{i.qty}" if i.qty > 1 else i.name
                                                          for i in c.inventory) or "empty"))
            out.append(f"{c.name} holds: weapon {c.weapon or '-'}, armor {c.armor or '-'}, shield "
                       f"{c.shield or '-'}; attuned: {', '.join(c.attuned) or '-'}"
                       + (f"; upgrades: {', '.join(c.upgrades)}" if getattr(c, "upgrades", None) else ""))
    if tool in SPELL_TOOLS:
        for c in pair:
            if c.spells:
                out.append(f"{c.name}'s spells: {', '.join(c.spells)}; slots left: "
                           + " ".join(str(c.slots_left(n)) for n in range(1, 10)) + "; concentrating: "
                           + (c.concentration or "-"))
    enc = state.encounter
    if tool in FIGHT_TOOLS and enc:
        now = enc.current()
        out.append(f"fight: round {enc.round}, {now.name}'s turn; action used {enc.action_used}, bonus used "
                   f"{enc.bonus_used}, attacks left {enc.attacks_left}, moves left {enc.moves_left}, reaction used "
                   f"{enc.reaction_used}")
        for c in enc.combatants:
            out.append(f"  {c.name} ({'ally' if c.ally else 'foe' if not c.is_player else 'player'}): HP "
                       f"{c.hp}/{c.hp_max}, {c.range}, {c.status}"
                       + (f", {', '.join(c.conditions)}" if c.conditions else ""))
    return out


def text(state: GameState, what: str) -> str:
    """The log's words: nothing but what's needed to find the fault."""
    from . import __version__
    lines = [f"Quill and Dice {__version__} · Python {platform.python_version()} · {platform.system()}",
             f"GM: {state.gm_connection or 'unknown'}", "", f"What happened (the GM's words): {what.strip()}", ""]
    for r in REFUSED:
        lines += [f"Refused: {r['tool']} {json.dumps(r['args'], ensure_ascii=False)}", f"  why: {r['why']}"]
        lines += [f"  {f}" for f in r["facts"]] + [""]
    return "\n".join(lines).rstrip() + "\n"


def write(state: GameState, what: str) -> list[Event]:
    """The bug_log tool: show the player the whole log, and write it only if they say yes."""
    from rich.markup import escape

    from .actions import choose
    if not REFUSED:
        return [error("There's nothing to put in a bug log: the game hasn't turned anything down.")]
    body = text(state, what)
    pick = choose("📝 A bug log for GitHub", "The GM would like to write this small file for you to attach to an "
                  "issue on the game's GitHub page. This is everything that would go in it:\n\n" + body,
                  ["Write it", "Don't"], default=1, verbatim=True)  # (the prompt escapes it itself)
    if pick != 0:
        return [info("[dim]No bug log written.[/dim]", "The player chose not to write the log: carry on")]
    where = folder()
    where.mkdir(parents=True, exist_ok=True)
    path = where / f"quill-bug-{time.strftime('%Y-%m-%d-%H%M%S')}.txt"
    path.write_text(body, encoding="utf-8")
    REFUSED.clear()  # (logged: a later log starts afresh)
    return [info(f"📝 Bug log written: [b]{escape(str(path))}[/b]\n   Attach it to a new issue on the game's GitHub "
                 f"page: {ISSUES}", f"The log is written, at {path}. The player has been shown where it is and the "
                                    f"link ({ISSUES}): carry on")]

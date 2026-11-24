"""Slash commands typed by the player. All resolved locally; no AI involved."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from . import actions, combat, rules
from .data import spells as S
from .rules import titled
from .events import Event, error, info
from .state import GameState
from .dice import Dice


@dataclass
class Outcome:
    events: list[Event] = field(default_factory=list)
    # True when the GM should hear about this and respond with narration.
    narrate: bool = False
    # True for mid-turn combat actions: hold the mechanics until the turn ends,
    # so the GM narrates a whole round in one go.
    batch: bool = False


HELP = """[b]Commands[/b]  (everything here runs on your computer; no AI needed)
  [b #7aa2f7]/roll 2d6+3[/]            roll any dice   [dim](add adv or dis for a d20)[/dim]
  [b #7aa2f7]/check stealth[/]         ability or skill check   [dim](adv, dis, dc 15)[/dim]
  [b #7aa2f7]/save dex[/]              saving throw
  [b #7aa2f7]/attack goblin[/]         attack   [dim](…with shortsword)[/dim]
  [b #7aa2f7]/cast fire bolt at goblin[/]  cast a spell   [dim](…level 2 to upcast)[/dim]
  [b #7aa2f7]/use potion[/]            use an item     [b #7aa2f7]/equip longsword[/]
  [b #7aa2f7]/end[/]                   end your turn in combat
  [b #7aa2f7]/rest short 2[/]          short rest, spending 2 hit dice   [b #7aa2f7]/rest long[/]
  [b #7aa2f7]/spells[/]                list your spells and slots
  [b #7aa2f7]/rules advantage[/]       explain a rule or condition
Anything without a / is what your character says or does, and it goes to the GM."""


def _adv_and_dc(words: list[str]) -> tuple[list[str], int, int | None]:
    adv, dc, rest = 0, None, []
    i = 0
    while i < len(words):
        w = words[i].lower()
        if w in ("adv", "advantage"):
            adv = 1
        elif w in ("dis", "disadv", "disadvantage"):
            adv = -1
        elif w == "dc" and i + 1 < len(words) and words[i + 1].isdigit():
            dc = int(words[i + 1])
            i += 1
        else:
            rest.append(words[i])
        i += 1
    return rest, adv, dc


def _pending_followup(state: GameState, dice: Dice, kind: str, success: bool | None) -> list[Event]:
    """Apply the consequences the GM attached to a requested roll."""
    p = state.pending_roll
    state.pending_roll = None
    events: list[Event] = []
    fail = p.get("on_fail") or {}
    if success is False or (fail.get("half_on_success") and success):
        if fail.get("damage"):
            r = dice.roll(fail["damage"])
            amount = r.total // 2 if success else r.total
            events.append(Event("roll", f"   💥 {r.detail()}" + (" (halved)" if success else "") +
                                f" {fail.get('damage_type', '')} damage",
                                f"PC takes {amount} {fail.get('damage_type', '')}"))
            events += actions.damage_player(state, dice, amount, fail.get("damage_type", ""))
        if fail.get("condition") and success is False:
            events += actions.set_condition(state, fail["condition"], True)
    return events


def handle(state: GameState, dice: Dice, line: str) -> Outcome:
    line = line.strip()
    if not line.startswith("/"):
        return Outcome([error("Commands start with /. Type /help.")])
    cmd, _, arg = line[1:].partition(" ")
    cmd = cmd.lower()
    arg = arg.strip()
    fn = COMMANDS.get(ALIASES.get(cmd, cmd))
    if not fn:
        return Outcome([error(f"Unknown command /{cmd}. Type /help.")])
    return fn(state, dice, arg)


# ── Command implementations ─────────────────────────────────────────────────

def c_help(state, dice, arg):
    return Outcome([Event("system", HELP)])


def c_roll(state, dice, arg):
    words, adv, _ = _adv_and_dc(arg.split())
    expr = "".join(words) or "1d20"
    return Outcome(actions.roll(state, dice, expr, adv))


def c_check(state, dice, arg):
    words, adv, dc = _adv_and_dc(arg.split())
    stat = " ".join(words)
    p = state.pending_roll
    if p and p["kind"] == "check" and (not stat or _same_stat(stat, p["stat"])):
        events, ok = actions.ability_check(state, dice, p["stat"], p["dc"], rules.combine(adv, p.get("adv", 0)))
        return Outcome(events + _pending_followup(state, dice, "check", ok), narrate=True)
    if not stat:
        return Outcome([error("Check what? e.g. /check perception")])
    events, _ = actions.ability_check(state, dice, stat, dc, adv)
    return Outcome(events)


def c_save(state, dice, arg):
    words, adv, dc = _adv_and_dc(arg.split())
    stat = " ".join(words)
    p = state.pending_roll
    if p and p["kind"] == "save" and (not stat or _same_stat(stat, p["stat"])):
        events, ok = actions.saving_throw(state, dice, p["stat"], p["dc"], rules.combine(adv, p.get("adv", 0)))
        return Outcome(events + _pending_followup(state, dice, "save", ok), narrate=True)
    if not stat:
        return Outcome([error("Save against what? e.g. /save dex")])
    events, _ = actions.saving_throw(state, dice, stat, dc, adv)
    return Outcome(events)


def _same_stat(a: str, b: str) -> bool:
    try:
        return rules.resolve_stat(a) == rules.resolve_stat(b)
    except ValueError:
        return False


def c_attack(state, dice, arg):
    parts = re.split(r"\s+with\s+", arg, maxsplit=1)
    target = parts[0].strip() or None
    weapon = parts[1].strip() if len(parts) > 1 else None
    if target and target.lower().startswith("with "):
        target, weapon = None, target[5:]
    events = combat.player_attack(state, dice, target, weapon)
    return Outcome(events, narrate=not _failed(events), batch=state.encounter is not None)


def c_cast(state, dice, arg):
    slot = None
    m = re.search(r"\s+(?:at\s+)?(?:level|lvl)\s+(\d)\s*$", arg)
    if m:
        slot = int(m.group(1))
        arg = arg[: m.start()]
    parts = re.split(r"\s+(?:at|on)\s+", arg, maxsplit=1)
    spell = parts[0].strip()
    targets = [t.strip() for t in re.split(r",|\band\b", parts[1])] if len(parts) > 1 else None
    events = combat.cast_spell(state, dice, spell, [t for t in targets or [] if t] or None, slot)
    return Outcome(events, narrate=not _failed(events), batch=state.encounter is not None)


def c_use(state, dice, arg):
    if not arg:
        return Outcome([error("Use what? e.g. /use potion")])
    if state.encounter:
        err = combat._spend(state, "action")
        if err:
            return Outcome([error(err)])
    events = actions.use_item(state, dice, arg)
    return Outcome(events, narrate=not _failed(events), batch=state.encounter is not None)


def c_equip(state, dice, arg):
    return Outcome(actions.equip(state, arg))


def c_end(state, dice, arg):
    events = combat.end_turn(state, dice)
    return Outcome(events, narrate=not _failed(events))


def c_rest(state, dice, arg):
    words = arg.lower().split()
    if not words or words[0] not in ("short", "long"):
        return Outcome([error("/rest short [hit dice]  or  /rest long")])
    if words[0] == "long":
        events = actions.long_rest(state)
    else:
        n = int(words[1]) if len(words) > 1 and words[1].isdigit() else 1
        events = actions.short_rest(state, dice, n)
    return Outcome(events, narrate=not _failed(events))


def c_spells(state, dice, arg):
    ch = state.character
    if not ch.spells:
        return Outcome([info("You don't know any spells.")])
    lines = [f"[b]Spells[/b]  · attack {ch.spell_attack:+d} · save DC {ch.spell_dc}"]
    for s in ch.spells:
        sp = S.SPELLS[s]
        lvl = "cantrip" if sp["level"] == 0 else f"lvl {sp['level']}"
        lines.append(f"  [b #bb9af7]{titled(s)}[/] [dim]({lvl})[/dim] {sp['desc']}")
    slots = [f"L{i + 1}: {ch.slots_left(i + 1)}/{m}" for i, m in enumerate(ch.slots_max) if m]
    lines.append("  Slots: " + (", ".join(slots) if slots else "none yet"))
    return Outcome([Event("system", "\n".join(lines))])


def c_rules(state, dice, arg):
    q = arg.lower().strip()
    if not q:
        topics = ", ".join(sorted(rules.GLOSSARY) + sorted(rules.CONDITIONS))
        return Outcome([Event("system", f"[b]Rules topics:[/b] {topics}")])
    if q in rules.CONDITIONS:
        return Outcome([Event("system", f"💡 [b]{titled(q)}[/b]: {rules.CONDITIONS[q]['desc']}")])
    hits = [k for k in rules.GLOSSARY if k == q or k.startswith(q) or q in k]
    if hits:
        return Outcome([Event("system", f"💡 [b]{titled(hits[0])}[/b]: {rules.GLOSSARY[hits[0]]}")])
    return Outcome([error(f"No rules entry for '{arg}'. Ask the GM: they know everything else.")])


def c_gm(state, dice, arg):
    """Developer tool: call a GM tool by hand, e.g. /gm start_combat {"enemies":[{"kind":"goblin","count":2}]}"""
    from . import gm_tools
    name, _, payload = arg.partition(" ")
    try:
        args = json.loads(payload) if payload.strip() else {}
    except json.JSONDecodeError as e:
        return Outcome([error(f"Bad JSON: {e}")])
    result, events = gm_tools.dispatch(state, dice, name, args)
    return Outcome(events + [Event("system", f"[dim]GM tool result: {result}[/dim]")])


def _failed(events: list[Event]) -> bool:
    return bool(events) and all(e.kind == "error" for e in events)


COMMANDS = {
    "help": c_help, "roll": c_roll, "check": c_check, "save": c_save, "attack": c_attack,
    "cast": c_cast, "use": c_use, "equip": c_equip, "end": c_end, "rest": c_rest,
    "spells": c_spells, "rules": c_rules, "gm": c_gm,
}
ALIASES = {"r": "roll", "a": "attack", "c": "cast", "h": "help", "?": "help", "e": "end", "rule": "rules"}

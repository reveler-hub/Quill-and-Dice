"""The small set of tools the GM (Claude) may call.

Claude decides *what* happens in the story; these tools make the app do the
mechanics. Claude never rolls dice or does arithmetic. It asks for a check, or
starts a fight with monsters by name, and the app does the rest and reports
back in one short line.
"""

from __future__ import annotations

from . import actions, combat, rules
from .rules import titled
from .data import monsters as M
from .dice import Dice, DiceError
from .events import Event, error, info
from .state import GameState, Quest

TOOLS: list[dict] = [
    {
        "name": "request_roll",
        "description": "Ask the player to roll an ability check or saving throw. The app rolls it when the player is "
                       "ready and tells you the result. Optionally attach what happens on a failed roll; the app applies it.",
        "input_schema": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["check", "save"]},
            "stat": {"type": "string", "description": "Skill for checks (e.g. stealth, perception) or ability (str, dex, con, int, wis, cha)."},
            "dc": {"type": "integer", "minimum": 1, "maximum": 30, "description": "5 very easy, 10 easy, 15 medium, 20 hard, 25 very hard."},
            "reason": {"type": "string", "description": "Short reason shown to the player."},
            "advantage": {"type": "string", "enum": ["normal", "advantage", "disadvantage"]},
            "on_fail": {"type": "object", "properties": {
                "damage": {"type": "string", "description": "Dice, e.g. 2d6"},
                "damage_type": {"type": "string"},
                "half_on_success": {"type": "boolean"},
                "condition": {"type": "string", "enum": sorted(rules.CONDITIONS)},
            }},
        }, "required": ["kind", "stat", "dc", "reason"]},
    },
    {
        "name": "start_combat",
        "description": "Start a fight (or add reinforcements to one). The app rolls initiative and runs all monster turns. "
                       f"Known monsters: {', '.join(sorted(M.MONSTERS))}. For anything else, give 'custom' stats.",
        "input_schema": {"type": "object", "properties": {
            "enemies": {"type": "array", "items": {"type": "object", "properties": {
                "kind": {"type": "string"},
                "count": {"type": "integer", "minimum": 1, "maximum": 12},
                "name": {"type": "string", "description": "Optional display name, e.g. 'Grak the Goblin Boss'."},
                "custom": {"type": "object", "description": "Stats for a creature not in the list.", "properties": {
                    "ac": {"type": "integer"}, "hp": {"type": "integer"}, "dex": {"type": "integer"},
                    "attack_name": {"type": "string"}, "attack_bonus": {"type": "integer"},
                    "damage": {"type": "string"}, "damage_type": {"type": "string"},
                    "ranged": {"type": "boolean"}, "multiattack": {"type": "integer"},
                    "cr": {"type": "string"}}},
            }, "required": ["kind"]}},
            "surprise": {"type": "string", "enum": ["none", "enemies_surprised", "player_surprised"]},
        }, "required": ["enemies"]},
    },
    {
        "name": "enemy_status",
        "description": "Mark an enemy as having fled or surrendered (story decisions the dice can't make).",
        "input_schema": {"type": "object", "properties": {
            "target": {"type": "string"}, "status": {"type": "string", "enum": ["fled", "surrendered"]},
        }, "required": ["target", "status"]},
    },
    {
        "name": "end_combat",
        "description": "End combat early for story reasons. Combat ends by itself when all enemies are down.",
        "input_schema": {"type": "object", "properties": {
            "outcome": {"type": "string", "enum": ["enemies_fled", "enemies_surrendered", "player_fled", "other"]},
        }, "required": ["outcome"]},
    },
    {
        "name": "player_attack",
        "description": "In combat, when the player describes attacking, make the attack for them. "
                       "The app rolls it and applies damage. Uses their action.",
        "input_schema": {"type": "object", "properties": {
            "target": {"type": "string", "description": "Enemy name as shown in the combat state, e.g. 'Goblin 2'."},
            "weapon": {"type": "string", "description": "Weapon from their inventory. Omit to use the equipped one."},
        }, "required": ["target"]},
    },
    {
        "name": "player_cast",
        "description": "When the player describes casting one of their spells, cast it for them. "
                       "The app spends the slot and resolves everything.",
        "input_schema": {"type": "object", "properties": {
            "spell": {"type": "string"},
            "targets": {"type": "array", "items": {"type": "string"}, "description": "Enemy names. Omit for self/heals."},
            "slot_level": {"type": "integer", "minimum": 1, "maximum": 9, "description": "Only to upcast."},
        }, "required": ["spell"]},
    },
    {
        "name": "end_player_turn",
        "description": "In combat, end the player's turn once their message has covered everything they do. "
                       "The app runs every enemy turn until it is the player's turn again and reports what happened.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "damage_player",
        "description": "Hurt the player outside an attack, e.g. a trap or a fall. The app rolls the dice.",
        "input_schema": {"type": "object", "properties": {
            "dice": {"type": "string"}, "damage_type": {"type": "string"}, "reason": {"type": "string"},
        }, "required": ["dice", "reason"]},
    },
    {
        "name": "heal_player",
        "description": "Heal the player, e.g. from a healer NPC or a magic fountain. The app rolls the dice.",
        "input_schema": {"type": "object", "properties": {
            "dice": {"type": "string"}, "reason": {"type": "string"},
        }, "required": ["dice", "reason"]},
    },
    {
        "name": "set_condition",
        "description": "Add or remove a condition on the player.",
        "input_schema": {"type": "object", "properties": {
            "condition": {"type": "string", "enum": sorted(rules.CONDITIONS)}, "active": {"type": "boolean"},
        }, "required": ["condition", "active"]},
    },
    {
        "name": "change_inventory",
        "description": "Give or take items (positive or negative quantity) and/or gold.",
        "input_schema": {"type": "object", "properties": {
            "item": {"type": "string"}, "qty": {"type": "integer"},
            "gold": {"type": "number", "description": "Gold pieces to add (negative to remove). 0.1 = 1 sp."},
            "reason": {"type": "string"},
        }},
    },
    {
        "name": "award_xp",
        "description": "Award XP for non-combat achievements (combat XP is automatic). The app handles levelling up.",
        "input_schema": {"type": "object", "properties": {
            "amount": {"type": "integer", "minimum": 1}, "reason": {"type": "string"},
        }, "required": ["amount", "reason"]},
    },
    {
        "name": "update_quest",
        "description": "Add a quest, add a note to one, or mark it completed/failed.",
        "input_schema": {"type": "object", "properties": {
            "title": {"type": "string"}, "status": {"type": "string", "enum": ["active", "completed", "failed"]},
            "note": {"type": "string"},
        }, "required": ["title"]},
    },
    {
        "name": "set_scene",
        "description": "Update the current location and/or move time forward.",
        "input_schema": {"type": "object", "properties": {
            "location": {"type": "string"}, "advance_minutes": {"type": "integer", "minimum": 0},
        }},
    },
]


def dispatch(state: GameState, dice: Dice, name: str, args: dict) -> tuple[str, list[Event]]:
    """Run a GM tool. Returns (short result for Claude, events for the player's screen)."""
    fn = _HANDLERS.get(name)
    if not fn:
        return f"error: unknown tool {name}", [error(f"GM used unknown tool '{name}'.")]
    try:
        events = fn(state, dice, args)
    except (KeyError, ValueError, TypeError, DiceError) as e:
        return f"error: {e}", [error(f"GM tool {name} failed: {e}")]
    errs = [e for e in events if e.kind == "error"]
    if errs:
        return "error: " + "; ".join(_plain(e.text) for e in errs), events
    lines = [e.gm for e in events if e.gm]
    return ("; ".join(lines) or "ok"), events


def _plain(text: str) -> str:
    import re
    return re.sub(r"\[/?[^\]]*\]", "", text).strip()


def _request_roll(state, dice, a):
    kind = a["kind"]
    stat = a["stat"]
    if kind == "check":
        rules.resolve_stat(stat)
    elif stat.upper()[:3] not in rules.ABILITIES:
        raise ValueError(f"'{stat}' is not an ability")
    adv = {"advantage": 1, "disadvantage": -1}.get(a.get("advantage", "normal"), 0)
    state.pending_roll = {"kind": kind, "stat": stat, "dc": int(a["dc"]), "reason": a.get("reason", ""),
                          "adv": adv, "on_fail": a.get("on_fail")}
    cmd = "/check" if kind == "check" else "/save"
    label = titled(stat) if kind == "check" else stat.upper()[:3]
    return [Event("system", f"🎲 [b #e0af68]The GM asks for a {label} {kind}[/] (DC {a['dc']}) · {a.get('reason', '')}\n"
                            f"   [dim]Press Ctrl+R or type {cmd} to roll.[/dim]",
                  "Waiting for the player to roll")]


def _start_combat(state, dice, a):
    return combat.start_combat(state, dice, a["enemies"], a.get("surprise", "none"))


def _enemy_status(state, dice, a):
    return combat.set_enemy_status(state, a["target"], a["status"])


def _end_combat(state, dice, a):
    if not state.encounter:
        return [error("No combat to end.")]
    return combat.end_combat(state, a["outcome"])


def _damage_player(state, dice, a):
    r = dice.roll(a["dice"])
    dtype = a.get("damage_type", "")
    ev = [Event("roll", f"💥 {a.get('reason', 'Damage')} · {r.detail()} {dtype} damage",
                f"PC takes {max(0, r.total)} {dtype}")]
    return ev + actions.damage_player(state, dice, max(0, r.total), dtype)


def _heal_player(state, dice, a):
    r = dice.roll(a["dice"])
    return [Event("roll", f"💚 {a.get('reason', 'Healing')} · {r.detail()}")] + actions.heal_player(state, max(0, r.total))


def _set_condition(state, dice, a):
    return actions.set_condition(state, a["condition"], bool(a["active"]))


def _change_inventory(state, dice, a):
    ch = state.character
    events = []
    item, qty = a.get("item"), int(a.get("qty", 1))
    if item and qty > 0:
        ch.add_item(item, qty)
        events.append(info(f"🎒 Gained: {item}" + (f" ×{qty}" if qty > 1 else ""), f"PC gains {item} x{qty}"))
    elif item and qty < 0:
        if not ch.remove_item(item, -qty):
            return [error(f"Player doesn't have {-qty} × {item}.")]
        events.append(info(f"🎒 Lost: {item}" + (f" ×{-qty}" if qty < -1 else ""), f"PC loses {item} x{-qty}"))
    gold = a.get("gold")
    if gold:
        cp = round(float(gold) * 100)
        if ch.copper + cp < 0:
            return events + [error(f"Player only has {ch.gold_str}.")]
        ch.copper += cp
        verb = "Gained" if cp > 0 else "Spent"
        events.append(info(f"🪙 {verb} {abs(float(gold)):g} gp · now {ch.gold_str}", f"PC gold now {ch.gold_str}"))
    return events or [error("Nothing to change.")]


def _award_xp(state, dice, a):
    events = actions.gain_xp(state, int(a["amount"]), a.get("reason", ""))
    events[0].gm = f"PC now has {state.character.xp} XP, level {state.character.level}"
    return events


def _update_quest(state, dice, a):
    title = a["title"].strip()
    q = next((q for q in state.quests if q.title.lower() == title.lower()), None)
    events = []
    if not q:
        q = Quest(title)
        state.quests.append(q)
        events.append(info(f"📜 New quest: [b]{title}[/b]", f"Quest added: {title}"))
    if a.get("note"):
        q.notes.append(a["note"])
    status = a.get("status")
    if status and status != q.status:
        q.status = status
        icon = {"completed": "✅", "failed": "❌"}.get(status, "📜")
        events.append(info(f"{icon} Quest {status}: [b]{q.title}[/b]", f"Quest {status}: {q.title}"))
    return events or [info(f"[dim]Quest updated: {q.title}[/dim]", "Quest note added")]


def _set_scene(state, dice, a):
    events = []
    if a.get("location"):
        state.location = a["location"]
        events.append(info(f"📍 [b]{state.location}[/b]", f"Location: {state.location}"))
    if a.get("advance_minutes"):
        state.advance(int(a["advance_minutes"]))
        events.append(info(f"[dim]🕯 {state.time_str}[/dim]", f"Time: {state.time_str}"))
    return events or [info("", "ok")]


def _player_attack(state, dice, a):
    return combat.player_attack(state, dice, a.get("target"), a.get("weapon"))


def _player_cast(state, dice, a):
    return combat.cast_spell(state, dice, a["spell"], a.get("targets"), a.get("slot_level"))


def _end_player_turn(state, dice, a):
    return combat.end_turn(state, dice)


_HANDLERS = {
    "request_roll": _request_roll, "start_combat": _start_combat, "enemy_status": _enemy_status,
    "end_combat": _end_combat, "player_attack": _player_attack, "player_cast": _player_cast,
    "end_player_turn": _end_player_turn, "damage_player": _damage_player, "heal_player": _heal_player,
    "set_condition": _set_condition, "change_inventory": _change_inventory, "award_xp": _award_xp,
    "update_quest": _update_quest, "set_scene": _set_scene,
}

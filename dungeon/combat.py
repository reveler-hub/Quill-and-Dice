"""Combat: initiative, turns, attacks, spells and monster turns. All done locally."""

from __future__ import annotations

from .rules import titled

import re

from . import actions, rules
from .data import equipment as E
from .data import monsters as M
from .data import spells as S
from .dice import Dice, DiceError, signed
from .encounter import Combatant, Encounter
from .events import Event, error, info
from .state import GameState

HIT = "[b #9ece6a]HIT[/]"
MISS = "[dim]MISS[/dim]"
CRIT = "[b #e0af68]CRITICAL HIT![/]"


# ── Starting & ending ───────────────────────────────────────────────────────

def make_monster(kind: str, name: str, cid: str, custom: dict | None = None) -> Combatant:
    if custom:
        base = {
            "name": name, "ac": int(custom.get("ac", 12)), "hp": int(custom.get("hp", 10)),
            "cr": str(custom.get("cr", "1/4")),
            "abilities": {"DEX": int(custom.get("dex", 10))},
            "attacks": [{"name": custom.get("attack_name", "Attack"), "bonus": int(custom.get("attack_bonus", 3)),
                         "damage": custom.get("damage", "1d6+1"), "type": custom.get("damage_type", "bludgeoning"),
                         "ranged": bool(custom.get("ranged", False))}],
            "multiattack": int(custom.get("multiattack", 1)),
        }
    else:
        base = M.MONSTERS[kind]
    mods = {ab: rules.modifier(base["abilities"].get(ab, 10)) for ab in rules.ABILITIES}
    return Combatant(
        id=cid, name=name, kind=kind, hp=base["hp"], hp_max=base["hp"], ac=base["ac"],
        dex_mod=mods["DEX"], mods=mods, attacks=[dict(a) for a in base["attacks"]],
        multiattack=base.get("multiattack", 1), xp=rules.CR_XP.get(base["cr"], 0),
        resist=list(base.get("resist", [])), immune=list(base.get("immune", [])),
        vulnerable=list(base.get("vulnerable", [])),
    )


def start_combat(state: GameState, dice: Dice, enemies: list[dict], surprise: str = "none") -> list[Event]:
    """enemies: [{"kind": "goblin", "count": 2, "name"?: str, "custom"?: {...}}]"""
    enc = state.encounter
    joining = enc is not None
    if enc is None:
        enc = Encounter()
    new: list[Combatant] = []
    for spec in enemies:
        custom = spec.get("custom")
        kind = M.find(spec.get("kind", "")) if not custom else re.sub(r"\W+", "-", spec.get("kind", "creature").lower())
        if not kind:
            known = ", ".join(sorted(M.MONSTERS))
            return [error(f"Unknown monster '{spec.get('kind')}'. Known: {known}. Or pass custom stats.")]
        count = max(1, min(int(spec.get("count", 1)), 12))
        display = spec.get("name") or (custom and titled(spec.get("kind", "Creature"))) or M.MONSTERS[kind]["name"]
        existing = sum(1 for c in enc.combatants + new if c.kind == kind)
        for i in range(count):
            n = existing + i + 1
            name = display if count == 1 and existing == 0 else f"{display} {n}"
            new.append(make_monster(kind, name, f"{kind}-{n}", custom))

    events: list[Event] = []
    if not joining:
        events.append(Event("combat", "[b #f7768e]⚔ Combat begins! Roll initiative.[/]", "Combat started"))
        ch = state.character
        r = dice.roll(f"1d20{signed(ch.initiative)}")
        enc.combatants.append(Combatant(id="player", name=ch.name, initiative=r.total,
                                        dex_mod=ch.initiative, is_player=True))
        events.append(Event("roll", f"🎲 [b]Initiative[/b] · {r.detail()}"))
    for m in new:
        m.initiative = dice.roll(f"1d20{signed(m.dex_mod)}").total
        enc.combatants.append(m)
        if joining:
            events.append(Event("combat", f"[#f7768e]{m.name} joins the fight![/]", f"{m.name} joins"))

    current_id = enc.current().id if joining else None
    enc.combatants.sort(key=lambda c: (-c.initiative, -c.dex_mod, not c.is_player))
    if current_id:
        enc.turn = next(i for i, c in enumerate(enc.combatants) if c.id == current_id)
    else:
        enc.turn = 0
        if surprise == "enemies_surprised":
            enc.surprised = [m.id for m in new]
        elif surprise == "player_surprised":
            enc.surprised = ["player"]
    state.encounter = enc

    order = " → ".join(f"{c.name} ({c.initiative})" for c in enc.combatants)
    events.append(Event("combat", f"[dim]Turn order: {order}[/dim]", f"Turn order: {order}"))
    if not joining:
        events += _run_until_player(state, dice)
    return events


def end_combat(state: GameState, outcome: str = "victory", award_xp: bool = True) -> list[Event]:
    enc = state.encounter
    if not enc:
        return []
    ch = state.character
    xp = sum(e.xp for e in enc.enemies() if e.status in ("dead", "surrendered"))
    if outcome in ("enemies_fled", "enemies_surrendered"):
        # Driving enemies off is worth half their XP.
        xp += sum(e.xp for e in enc.enemies() if e.status in ("active", "fled")) // 2
    state.encounter = None
    ch.marked = None
    state.advance(1)
    label = {"victory": "Victory!", "enemies_fled": "The enemies flee!", "enemies_surrendered": "The enemies surrender!",
             "player_fled": "You escape!", "player_down": "You have fallen…"}.get(outcome, "Combat ends.")
    events = [Event("combat", f"[b #9ece6a]🏆 {label}[/]" if outcome != "player_down" else f"[b #f7768e]{label}[/]",
                    f"Combat over: {outcome}")]
    if award_xp and xp and outcome not in ("player_fled", "player_down"):
        events += actions.gain_xp(state, xp, "combat")
    return events


def _check_end(state: GameState) -> list[Event]:
    enc = state.encounter
    if enc and not enc.active_enemies():
        return end_combat(state, "victory")
    return []


# ── Turn flow ───────────────────────────────────────────────────────────────

def _advance(enc: Encounter) -> list[Event]:
    enc.turn += 1
    if enc.turn >= len(enc.combatants):
        enc.turn = 0
        enc.round += 1
        return [Event("combat", f"[b #bb9af7]── Round {enc.round} ──[/]")]
    return []


def _run_until_player(state: GameState, dice: Dice) -> list[Event]:
    """Play monster turns until it's the player's turn (or combat ends)."""
    events: list[Event] = []
    ch = state.character
    for _ in range(200):
        enc = state.encounter
        if not enc:
            return events
        c = enc.current()
        skip = enc.round == 1 and c.id in enc.surprised
        if c.is_player:
            if skip:
                events.append(Event("combat", "[#e0af68]You're surprised and lose your first turn![/]", "PC surprised, loses turn"))
            elif ch.death.dead:
                return events + end_combat(state, "player_down", award_xp=False)
            elif ch.hp <= 0:
                if ch.death.stable:
                    return events + end_combat(state, "player_down", award_xp=False)
                events += actions.death_save(state, dice)
                if ch.death.dead or ch.death.stable:
                    return events + end_combat(state, "player_down", award_xp=False)
                if ch.hp > 0:
                    _begin_player_turn(enc)
                    return events + [Event("combat", "[b #7dcfff]▶ Your turn![/]")]
            else:
                _begin_player_turn(enc)
                return events + [Event("combat", "[b #7dcfff]▶ Your turn![/]")]
        elif c.active and not skip:
            events += monster_turn(state, dice, c)
        events += _advance(enc)
    return events


def _begin_player_turn(enc: Encounter) -> None:
    enc.action_used = False
    enc.bonus_used = False
    enc.attacks_left = 0


def end_turn(state: GameState, dice: Dice) -> list[Event]:
    enc = state.encounter
    if not enc:
        return [error("You're not in combat.")]
    if not enc.is_player_turn:
        return [error("It's not your turn.")]
    return _advance(enc) + _run_until_player(state, dice)


def _spend(state: GameState, cost: str) -> str | None:
    """Spend part of the player's turn. Returns an error message or None."""
    enc = state.encounter
    if not enc:
        return None
    if not enc.is_player_turn:
        return "It's not your turn."
    if rules.cannot_act(state.character.conditions):
        return "You can't act right now."
    if cost == "bonus":
        if enc.bonus_used:
            return "You've already used your bonus action this turn."
        enc.bonus_used = True
    elif cost == "attack":
        if enc.attacks_left > 0:
            enc.attacks_left -= 1
        elif enc.action_used:
            return "You've already used your action this turn. Type /end to end your turn."
        else:
            enc.action_used = True
            enc.attacks_left = state.character.attacks_per_action - 1
    else:
        if enc.action_used:
            return "You've already used your action this turn. Type /end to end your turn."
        enc.action_used = True
        enc.attacks_left = 0
    return None


# ── Monster turns ───────────────────────────────────────────────────────────

def monster_turn(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    ch = state.character
    if rules.cannot_act(m.conditions):
        return [Event("combat", f"[dim]{m.name} can't act.[/dim]", f"{m.name} can't act")]
    if ch.hp <= 0 or not m.attacks:
        return []
    atk = next((a for a in m.attacks if not a.get("ranged")), m.attacks[0])
    events: list[Event] = []
    for _ in range(max(1, m.multiattack)):
        events += _monster_attack(state, dice, m, atk)
        if ch.hp <= 0:
            break
    return events


def _monster_attack(state: GameState, dice: Dice, m: Combatant, atk: dict) -> list[Event]:
    ch = state.character
    adv = rules.combine(rules.condition_effect(m.conditions, "attack"),
                        rules.attacked_effect(ch.conditions, atk.get("ranged", False)))
    r = dice.roll(f"1d20{signed(atk['bonus'])}", adv)
    crit = r.natural == 20
    hit = crit or (r.natural != 1 and r.total >= ch.ac)
    verdict = CRIT if crit else (HIT if hit else MISS)
    events = [Event("roll", f"🗡 [#f7768e]{m.name}[/] · {atk['name']} · {r.detail()} vs your AC {ch.ac} · {verdict}",
                    f"{m.name} {atk['name']}: {'crit' if crit else 'hit' if hit else 'miss'}")]
    if not hit:
        return events
    dmg = dice.roll(atk["damage"], crit=crit)
    total = max(0, dmg.total)
    events.append(Event("roll", f"   💥 {dmg.detail()} {atk['type']} damage to you",
                        f"PC takes {total} {atk['type']}"))
    events += actions.damage_player(state, dice, total, atk["type"], crit=crit)
    rider = atk.get("on_hit_save")
    if rider and ch.hp > 0:
        save_events, ok = actions.saving_throw(state, dice, rider["ability"], rider["dc"])
        events += save_events
        extra = dice.roll(rider["damage"]).total
        if ok:
            extra = extra // 2 if rider.get("half") else 0
        if extra:
            events.append(Event("roll", f"   ☠ {extra} {rider['type']} damage", f"PC takes {extra} {rider['type']}"))
            events += actions.damage_player(state, dice, extra, rider["type"])
    return events


# ── Player attacks & spells ─────────────────────────────────────────────────

def damage_monster(enc: Encounter, m: Combatant, amount: int, dtype: str) -> list[Event]:
    note = ""
    if dtype in m.immune:
        amount, note = 0, " (immune!)"
    elif dtype in m.resist:
        amount, note = amount // 2, " (resisted)"
    elif dtype in m.vulnerable:
        amount, note = amount * 2, " (vulnerable! double damage)"
    m.hp = max(0, m.hp - amount)
    events = [Event("roll", f"   💥 [b]{amount}[/b] {dtype} damage to {m.name}{note}",
                    f"{m.name} takes {amount} {dtype}{note}")]
    if m.hp == 0:
        m.status = "dead"
        events.append(Event("combat", f"[b #9ece6a]☠ {m.name} falls![/]", f"{m.name} is defeated"))
    return events


def _target(state: GameState, query: str | None) -> Combatant | Event:
    enc = state.encounter
    t = enc.find(query)
    if t:
        return t
    names = ", ".join(e.name for e in enc.active_enemies())
    return error(f"Which target? {names}" if not query else f"No enemy called '{query}'. Enemies: {names}")


def player_attack(state: GameState, dice: Dice, target: str | None = None, weapon: str | None = None) -> list[Event]:
    enc = state.encounter
    ch = state.character
    if not enc:
        return [error("You're not in combat. Describe what you do and the GM will respond.")]
    t = _target(state, target)
    if isinstance(t, Event):
        return [t]

    if weapon:
        item = ch.find_item(weapon)
        if not item or item.name not in E.WEAPONS:
            return [error(f"You don't have a weapon called '{weapon}'.")]
        wname = item.name
    else:
        wname = ch.weapon if ch.weapon and ch.find_item(ch.weapon) else next(iter(ch.weapons()), "unarmed strike")
    w = E.WEAPONS.get(wname, E.UNARMED)
    ammo = w.get("ammo")
    if ammo and not ch.find_item(ammo):
        return [error(f"You're out of {ammo}!")]

    err = _spend(state, "attack")
    if err:
        return [error(err)]
    if ammo:
        ch.remove_item(ammo)
    enc.last_target = t.id

    props = w["props"]
    ranged = "ranged" in props
    if ranged:
        ab = "DEX"
    elif "finesse" in props:
        ab = "DEX" if ch.mod("DEX") >= ch.mod("STR") else "STR"
    else:
        ab = "STR"
    bonus = ch.mod(ab) + (ch.prof if ch.proficient_with(wname) or wname == "unarmed strike" else 0)
    adv = rules.combine(rules.condition_effect(ch.conditions, "attack"), rules.attacked_effect(t.conditions, ranged))
    expr = f"1d20{signed(bonus)}" + ("+1d4" if "bless" in ch.effects else "")
    r = dice.roll(expr, adv)
    crit = r.natural == 20
    hit = crit or (r.natural != 1 and r.total >= t.ac)
    verdict = CRIT if crit else (HIT if hit else MISS)
    events = [Event("roll", f"🎯 [b]{titled(wname)}[/b] → {t.name} · {r.detail()} vs AC {t.ac} · {verdict}",
                    f"PC attacks {t.name} with {wname}: {'crit' if crit else 'hit' if hit else 'miss'}")]
    if hit:
        die = w["damage"]
        if wname in E.VERSATILE and not ch.shield and len(ch.weapons()) == 1:
            die = E.VERSATILE[wname]
        expr = f"{die}{signed(ch.mod(ab))}" if die != "1" else f"1{signed(ch.mod('STR'))}"
        if ch.marked == t.id:
            expr += "+1d6"
        dmg = dice.roll(expr, crit=crit)
        events.append(Event("roll", f"   🎲 Damage · {dmg.detail()}"))
        events += damage_monster(enc, t, max(0, dmg.total), w["type"])
    events += _check_end(state)
    return events


def cast_spell(state: GameState, dice: Dice, spell: str, targets: list[str] | None = None,
               slot: int | None = None) -> list[Event]:
    ch = state.character
    enc = state.encounter
    key = S.find(spell)
    if not key:
        return [error(f"Unknown spell '{spell}'.")]
    if key not in ch.spells:
        return [error(f"You don't know {titled(key)}. Your spells: {', '.join(titled(s) for s in ch.spells) or 'none'}.")]
    sp = S.SPELLS[key]
    moving_mark = key == "hunter's mark" and ch.concentration == "hunter's mark"

    if sp["level"] == 0:
        slot = 0
    elif moving_mark:
        slot = 0
    else:
        slot = slot or next((lvl for lvl in range(sp["level"], 10) if ch.slots_left(lvl) > 0), sp["level"])
        if slot < sp["level"]:
            return [error(f"{titled(key)} needs at least a level {sp['level']} slot.")]
        if slot > 9 or ch.slots_left(slot) <= 0:
            return [error(f"You have no level {slot} spell slots left. A long rest restores them.")]

    needs_enemy = sp["kind"] in ("attack", "save", "auto") or sp.get("targeted")
    chosen: list[Combatant] = []
    if needs_enemy:
        if not enc:
            return [error("There's nothing to target. Describe what you do and the GM will respond.")]
        queries = targets or [None]
        if not sp.get("area") and sp["kind"] != "auto":
            queries = queries[:1]
        for q in queries:
            t = _target(state, q)
            if isinstance(t, Event):
                return [t]
            if t not in chosen:
                chosen.append(t)

    err = _spend(state, sp["time"])
    if err:
        return [error(err)]
    if slot:
        ch.slots_used[slot - 1] += 1
    events: list[Event] = []
    if sp.get("concentration") and not moving_mark:
        events += actions.drop_concentration(state)
        ch.concentration = key
    slot_note = f" (level {slot} slot)" if slot else ""
    events.insert(0, Event("info", f"✨ You cast [b #bb9af7]{titled(key)}[/]{slot_note}.",
                           f"PC casts {key}{slot_note}" + (f" at {', '.join(c.name for c in chosen)}" if chosen else "")))
    if chosen:
        enc.last_target = chosen[0].id

    extra_levels = max(0, slot - sp["level"]) if slot else 0
    kind = sp["kind"]
    if kind == "attack":
        t = chosen[0]
        adv = rules.combine(rules.condition_effect(ch.conditions, "attack"),
                            rules.attacked_effect(t.conditions, sp.get("ranged", True)))
        r = dice.roll(f"1d20{signed(ch.spell_attack)}" + ("+1d4" if "bless" in ch.effects else ""), adv)
        crit = r.natural == 20
        hit = crit or (r.natural != 1 and r.total >= t.ac)
        events.append(Event("roll", f"🎯 Spell attack → {t.name} · {r.detail()} vs AC {t.ac} · "
                                    f"{CRIT if crit else HIT if hit else MISS}",
                            f"spell attack {'crit' if crit else 'hit' if hit else 'miss'}"))
        if hit:
            dmg = dice.roll(_scaled(sp, ch.level, extra_levels), crit=crit)
            events.append(Event("roll", f"   🎲 Damage · {dmg.detail()}"))
            events += damage_monster(enc, t, max(0, dmg.total), sp["type"])
    elif kind == "save":
        dmg = dice.roll(_scaled(sp, ch.level, extra_levels))
        events.append(Event("roll", f"   🎲 Damage · {dmg.detail()}"))
        for t in chosen:
            r = dice.roll(f"1d20{signed(t.mods.get(sp['save'], 0))}")
            ok = r.total >= ch.spell_dc
            amount = (dmg.total // 2 if sp.get("half") else 0) if ok else dmg.total
            events.append(Event("roll", f"   {t.name} {sp['save']} save · {r.detail()} vs DC {ch.spell_dc} · "
                                        f"{'[dim]saves[/dim]' if ok else '[b #9ece6a]fails[/]'}",
                                f"{t.name} {'saves' if ok else 'fails save'}"))
            events += damage_monster(enc, t, amount, sp["type"])
    elif kind == "auto":
        darts = sp["darts"] + extra_levels
        for i in range(darts):
            t = chosen[i % len(chosen)]
            if not t.active:
                alive = [c for c in chosen if c.active] or enc.active_enemies()
                if not alive:
                    break
                t = alive[0]
            r = dice.roll(sp["damage"])
            events.append(Event("roll", f"   ✦ Dart {i + 1} → {t.name} · {r.detail()}"))
            events += damage_monster(enc, t, r.total, sp["type"])
    elif kind == "heal":
        dice_expr = _scaled({"damage": sp["heal"], "upcast": sp.get("upcast")}, ch.level, extra_levels)
        r = dice.roll(f"{dice_expr}{signed(ch.mod(ch.spell_ability))}")
        events.append(Event("roll", f"   🎲 Healing · {r.detail()}"))
        events += actions.heal_player(state, max(1, r.total))
    elif kind == "buff":
        if key == "hunter's mark":
            ch.marked = chosen[0].id
            events.append(info(f"   🎯 {chosen[0].name} is marked: +1d6 damage on your weapon hits.",
                               f"{chosen[0].name} marked"))
        elif key not in ch.effects:
            ch.effects.append(key)
            events.append(info(f"   {sp['desc']}"))
    events += _check_end(state)
    return events


def _scaled(sp: dict, char_level: int, extra_levels: int) -> str:
    """Spell damage dice after cantrip scaling and upcasting."""
    m = re.fullmatch(r"(\d+)d(\d+)(.*)", sp["damage"])
    count, sides, rest = int(m.group(1)), int(m.group(2)), m.group(3)
    if sp.get("level") == 0:
        count *= 1 + (char_level >= 5) + (char_level >= 11) + (char_level >= 17)
    if extra_levels and sp.get("upcast"):
        um = re.fullmatch(r"(\d+)d(\d+)", sp["upcast"])
        if int(um.group(2)) == sides:
            count += int(um.group(1)) * extra_levels
        else:
            rest += f"+{int(um.group(1)) * extra_levels}d{um.group(2)}"
    return f"{count}d{sides}{rest}"


def set_enemy_status(state: GameState, target: str, status: str) -> list[Event]:
    enc = state.encounter
    if not enc:
        return [error("Not in combat.")]
    t = enc.find(target)
    if not t:
        return [error(f"No active enemy '{target}'.")]
    if status not in ("fled", "surrendered"):
        return [error("Status must be fled or surrendered.")]
    t.status = status
    events = [Event("combat", f"[#e0af68]{t.name} has {status}.[/]", f"{t.name} {status}")]
    return events + _check_end(state)

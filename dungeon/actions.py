"""Out-of-combat mechanics and things that affect the player directly."""

from __future__ import annotations

from .rules import titled

from . import rules
from .data import classes as C
from .data import equipment as E
from .dice import Dice, DiceError, signed
from .events import Event, error, info
from .state import GameState

ADV_WORD = {1: " with advantage", -1: " with disadvantage", 0: ""}


def roll(state: GameState, dice: Dice, expr: str, adv: int = 0) -> list[Event]:
    try:
        r = dice.roll(expr, adv)
    except DiceError as e:
        return [error(str(e))]
    return [Event("roll", f"🎲 [b]{expr}[/b] · {r.detail()}")]


def ability_check(state: GameState, dice: Dice, stat: str, dc: int | None = None,
                  adv: int = 0) -> tuple[list[Event], bool | None]:
    ch = state.character
    try:
        kind, key = rules.resolve_stat(stat)
    except ValueError as e:
        return [error(str(e))], None
    bonus = ch.skill_bonus(key) if kind == "skill" else ch.mod(key)
    adv = rules.combine(adv, rules.condition_effect(ch.conditions, "check"))
    r = dice.roll(f"1d20{signed(bonus)}", adv)
    label = rules.stat_label(kind, key)
    return _resolve_d20(f"{label} check", r, dc)


def saving_throw(state: GameState, dice: Dice, ability: str, dc: int | None = None,
                 adv: int = 0) -> tuple[list[Event], bool | None]:
    ch = state.character
    ab = ability.upper()[:3]
    if ab not in rules.ABILITIES:
        return [error(f"'{ability}' isn't an ability (STR, DEX, CON, INT, WIS, CHA).")], None
    label = f"{rules.ABILITY_NAMES[ab]} save"
    if ab in ("STR", "DEX") and any(rules.CONDITIONS.get(c, {}).get("fail_str_dex") for c in ch.conditions):
        text = f"🎲 [b]{label}[/b] · automatic failure (you're incapacitated)"
        return [Event("roll", text, f"{label}: auto-fail (incapacitated)")], False
    dex_pen = rules.condition_effect(ch.conditions, "dex_save") if ab == "DEX" else 0
    adv = rules.combine(adv, dex_pen)
    expr = f"1d20{signed(ch.save_bonus(ab))}" + ("+1d4" if "bless" in ch.effects else "")
    return _resolve_d20(label, dice.roll(expr, adv), dc)


def _resolve_d20(label: str, r, dc: int | None) -> tuple[list[Event], bool | None]:
    text = f"🎲 [b]{label}[/b] · {r.detail()}"
    gm = f"{label}: {r.total}"
    success = None
    if dc is not None:
        success = r.total >= dc
        verdict = "[b #9ece6a]SUCCESS[/]" if success else "[b #f7768e]FAIL[/]"
        text += f" vs DC {dc} · {verdict}"
        gm += f" vs DC {dc}, {'success' if success else 'failure'}"
    if r.natural == 20:
        text += "  [b #e0af68]natural 20![/]"
        gm += " (nat 20)"
    elif r.natural == 1:
        text += "  [dim]natural 1…[/dim]"
        gm += " (nat 1)"
    return [Event("roll", text, gm)], success


# ── HP ──────────────────────────────────────────────────────────────────────

def damage_player(state: GameState, dice: Dice, amount: int, dtype: str = "",
                  crit: bool = False) -> list[Event]:
    ch = state.character
    events: list[Event] = []
    if ch.death.dead or amount <= 0:
        return events
    absorbed = min(ch.temp_hp, amount)
    ch.temp_hp -= absorbed
    amount -= absorbed
    if absorbed:
        events.append(info(f"[dim]{absorbed} absorbed by temporary HP.[/dim]"))
    if amount <= 0:
        return events

    if ch.hp > 0:
        ch.hp -= amount
        if ch.hp <= 0:
            overflow = -ch.hp
            ch.hp = 0
            if overflow >= ch.hp_max:
                ch.death.dead = True
                events.append(Event("combat", "[b #f7768e]💀 The blow is overwhelming. You are killed outright.[/]",
                                    "PC killed outright by massive damage"))
            else:
                ch.death.reset()
                if "unconscious" not in ch.conditions:
                    ch.conditions.append("unconscious")
                events.append(Event("combat", "[b #f7768e]💀 You drop to 0 HP and fall unconscious![/]",
                                    "PC drops to 0 HP, unconscious, making death saves"))
            if ch.concentration:
                events += drop_concentration(state)
        elif ch.concentration:
            events += _concentration_check(state, dice, amount)
    else:
        ch.death.stable = False
        ch.death.failures += 2 if crit else 1
        events.append(Event("combat", f"[#f7768e]You take damage while down: {ch.death.failures}/3 death save failures.[/]",
                            f"PC hit while down, {ch.death.failures}/3 failures"))
        if ch.death.failures >= 3:
            ch.death.dead = True
            events.append(Event("combat", "[b #f7768e]💀 You have died.[/]", "PC has died"))
    return events


def _concentration_check(state: GameState, dice: Dice, damage: int) -> list[Event]:
    ch = state.character
    dc = max(10, damage // 2)
    events, ok = saving_throw(state, dice, "CON", dc)
    events[0].text = events[0].text.replace("Constitution save", "Concentration (CON save)")
    if not ok:
        events += drop_concentration(state)
    return events


def drop_concentration(state: GameState) -> list[Event]:
    ch = state.character
    spell = ch.concentration
    if not spell:
        return []
    ch.concentration = None
    if spell in ch.effects:
        ch.effects.remove(spell)
    if spell == "hunter's mark":
        ch.marked = None
    return [Event("info", f"[#bb9af7]Your concentration on {titled(spell)} breaks.[/]",
                  f"PC loses concentration on {spell}")]


def heal_player(state: GameState, amount: int) -> list[Event]:
    ch = state.character
    if ch.death.dead:
        return [error("The dead can't be healed by ordinary means.")]
    before = ch.hp
    ch.hp = min(ch.hp_max, ch.hp + max(0, amount))
    events = [Event("info", f"[#9ece6a]💚 You regain {ch.hp - before} HP[/] ({ch.hp}/{ch.hp_max}).",
                    f"PC healed {ch.hp - before}, now {ch.hp}/{ch.hp_max}")]
    if before == 0 and ch.hp > 0:
        ch.death.reset()
        if "unconscious" in ch.conditions:
            ch.conditions.remove("unconscious")
        events.append(Event("info", "[b #9ece6a]You come to![/]", "PC regains consciousness"))
    return events


def death_save(state: GameState, dice: Dice) -> list[Event]:
    ch = state.character
    r = dice.roll("1d20")
    n = r.natural
    d = ch.death
    if n == 20:
        events = [Event("roll", f"🎲 [b]Death save[/b] · [b #e0af68]natural 20![/] You surge back to consciousness.",
                        "Death save nat 20: PC back up with 1 HP")]
        return events + heal_player(state, 1)
    if n == 1:
        d.failures += 2
    elif n >= 10:
        d.successes += 1
    else:
        d.failures += 1
    tally = f"✔ {d.successes}/3  ✘ {d.failures}/3"
    events = [Event("roll", f"🎲 [b]Death save[/b] · {r.detail()} · {tally}", f"Death save {n}: {tally}")]
    if d.failures >= 3:
        d.dead = True
        events.append(Event("combat", "[b #f7768e]💀 You have died.[/]", "PC has died"))
    elif d.successes >= 3:
        d.stable = True
        events.append(Event("info", "[#9ece6a]You are stable, unconscious but no longer dying.[/]", "PC is stable at 0 HP"))
    return events


# ── Items ───────────────────────────────────────────────────────────────────

def use_item(state: GameState, dice: Dice, name: str) -> list[Event]:
    ch = state.character
    item = ch.find_item(name)
    if not item:
        return [error(f"You don't have '{name}'.")]
    data = E.CONSUMABLES.get(item.name)
    if not data:
        return [Event("info", f"You use the {item.name}. [dim](The GM will decide what happens.)[/dim]",
                      f"PC uses {item.name}")]
    ch.remove_item(item.name)
    r = dice.roll(data["heal"])
    return [Event("roll", f"🧪 [b]{titled(item.name)}[/b] · {r.detail()}", f"PC drinks {item.name}")] + \
        heal_player(state, r.total)


def equip(state: GameState, name: str) -> list[Event]:
    ch = state.character
    item = ch.find_item(name)
    if not item:
        return [error(f"You don't have '{name}'.")]
    kind = E.kind_of(item.name)
    if kind == "weapon":
        ch.weapon = item.name
    elif kind == "armor":
        ch.armor = item.name
    elif kind == "shield":
        ch.shield = True
    else:
        return [error(f"You can't equip {item.name}.")]
    return [info(f"Equipped {item.name}. AC is now {ch.ac}.", f"PC equips {item.name}")]


# ── Rest & advancement ──────────────────────────────────────────────────────

def short_rest(state: GameState, dice: Dice, spend: int = 1) -> list[Event]:
    ch = state.character
    if state.encounter:
        return [error("You can't rest during combat!")]
    spend = max(0, min(spend, ch.hit_dice))
    events = [Event("info", "⛺ [b]Short rest[/b] (1 hour)", f"PC takes a short rest, spends {spend} hit dice")]
    state.advance(60)
    for _ in range(spend):
        if ch.hp >= ch.hp_max:
            break
        r = dice.roll(f"1d{ch.hit_die}{signed(ch.mod('CON'))}")
        ch.hit_dice -= 1
        events.append(Event("roll", f"🎲 Hit die · {r.detail()}"))
        events += heal_player(state, max(0, r.total))
    if spend == 0 or ch.hit_dice == 0:
        events.append(info(f"[dim]Hit dice left: {ch.hit_dice}/{ch.level}[/dim]"))
    return events


def long_rest(state: GameState) -> list[Event]:
    ch = state.character
    if state.encounter:
        return [error("You can't rest during combat!")]
    if ch.death.dead:
        return [error("You are dead.")]
    ch.hp = ch.hp_max
    ch.temp_hp = 0
    ch.hit_dice = min(ch.level, ch.hit_dice + max(1, ch.level // 2))
    ch.slots_used = [0] * 9
    drop_concentration(state)
    ch.effects.clear()
    ch.death.reset()
    for c in ("unconscious",):
        if c in ch.conditions:
            ch.conditions.remove(c)
    state.advance(8 * 60)
    return [Event("info", "🌙 [b]Long rest[/b]: HP, spell slots and hit dice restored.",
                  "PC takes a long rest (8h), fully restored")]


def gain_xp(state: GameState, amount: int, reason: str = "") -> list[Event]:
    ch = state.character
    ch.xp += max(0, amount)
    why = f" ({reason})" if reason else ""
    events = [Event("info", f"[#9ece6a]✨ +{amount} XP{why}[/]", None)]
    while ch.level < 20 and rules.level_for_xp(ch.xp) > ch.level:
        events += level_up(state)
    return events


def level_up(state: GameState) -> list[Event]:
    ch = state.character
    ch.level += 1
    gain = max(1, ch.hit_die // 2 + 1 + ch.mod("CON"))
    ch.hp_max += gain
    ch.hp += gain
    ch.hit_dice += 1
    notes = [f"+{gain} max HP"]
    if C.spell_slots(ch.cls, ch.level) != C.spell_slots(ch.cls, ch.level - 1):
        notes.append("new spell slots")
    if C.attacks_per_action(ch.cls, ch.level) > C.attacks_per_action(ch.cls, ch.level - 1):
        notes.append("Extra Attack")
    if ch.level in (5, 9, 13, 17):
        notes.append(f"proficiency now +{ch.prof}")
    return [Event("levelup", f"[b #e0af68]⬆ LEVEL UP! You are now level {ch.level}[/] · {', '.join(notes)}",
                  f"PC reached level {ch.level}")]


def set_condition(state: GameState, condition: str, active: bool) -> list[Event]:
    ch = state.character
    c = condition.lower().strip()
    if c not in rules.CONDITIONS:
        return [error(f"Unknown condition '{condition}'.")]
    if active and c not in ch.conditions:
        ch.conditions.append(c)
        return [Event("info", f"[#e0af68]⚠ You are {c}.[/] [dim]{rules.CONDITIONS[c]['desc']}[/dim]", f"PC is now {c}")]
    if not active and c in ch.conditions:
        ch.conditions.remove(c)
        return [Event("info", f"[#9ece6a]You are no longer {c}.[/]", f"PC no longer {c}")]
    return []

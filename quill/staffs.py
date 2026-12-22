"""The big staffs (SRD 5.2.1, CC BY 4.0): breaking a Staff of Power or of the Magi (its Retributive Strike), the
Staff of the Magi soaking up a spell aimed at you, and the Staff of the Python's snake. Their spells, weapon bonus
and the rest are in data/items.ITEMS and work like any staff's; wondrous.use sends their "switch" here."""

from __future__ import annotations

from . import actions
from .data import items as I
from .data import spells as S
from .dice import Dice
from .encounter import Combatant
from .events import Event, error, info
from .rules import titled
from .state import GameState

_PLANES = ["the Feywild", "the Shadowfell", "the Elemental Plane of Fire", "the Astral Plane", "the Abyss",
           "Mount Celestia", "Limbo", "Mechanus"]


def _spend(state: GameState, kind: str = "action") -> str | None:
    return actions.spend(state, kind) if state.encounter else None


def _break(state, dice, name, key, data, what, target):
    """/use it break: the staff's Retributive Strike."""
    if what not in ("break", "retributive strike", "snap"):
        return [error(f"To break the staff in a final blast: /use {name} break. Its spells: /use {name} <spell>.")]
    if actions.choose(f"💥 Break the {titled(name)}?", "It's destroyed in a huge blast that may well kill you.",
                      ["Break it", "Don't"], default=1) != 0:
        return [info("You lower the staff, still whole.")]
    err = _spend(state)
    if err:
        return [error(err)]
    return explode(state, dice, name, data)


def explode(state: GameState, dice: Dice, name: str, data: dict) -> list[Event]:
    """The staff bursts: 30 feet of force (its blast times the charges left), and maybe the hero, unless the 50%
    chance takes them to another plane."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    charges = ch.charges_left(name)
    ch.remove_item(name)
    ch.charges.pop(name, None)
    ch.attuned = [a for a in ch.attuned if a != name]
    if ch.weapon == name:
        ch.weapon = None
    events = [Event("combat", f"💥 The {name} breaks, and its magic bursts out in a blinding blast!",
                    f"PC's {name} explodes (Retributive Strike, {charges} charges)")]
    r = dice.roll("1d100")
    if r.total <= 50:
        plane = _PLANES[dice.roll("1d8").total - 1]
        events.append(Event("roll", f"   🎲 {r.detail()} · in the flash you're flung away, to {plane}!",
                            f"PC escapes the blast: they're on {plane} now (the GM plays out where, and the way "
                            "back)"))
    else:
        hurt = 16 * charges
        events.append(Event("roll", f"   🎲 {r.detail()} · there's no escape: {hurt} force damage to you.",
                            f"PC is caught in the blast: {hurt} force"))
        events += actions.damage_player(state, dice, hurt, "force")
    if enc:
        full = data.get("blast", 4) * charges
        for m in enc.close_enemies() + [a for a in enc.allies() if a.active and a.range == "close"]:
            ev, ok = C._monster_save(dice, m, "DEX", 17, magic=True)
            events.append(ev)
            hurt = full // 2 if ok else full
            events += C.damage_ally(state, dice, m, hurt, "force") if m.ally else \
                C.damage_monster(state, dice, m, {"force": hurt})
        events += C._check_end(state)
    else:
        events.append(info("", f"Everyone else within 30 ft: DC 17 DEX save, {data.get('blast', 4) * charges} force "
                               "(half on a success)"))
    return events


def magi_absorb(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event] | None:
    """A held Staff of the Magi soaks up a monster's spell aimed only at you (your reaction, if you say so): it
    gains the spell's level in charges, and bursts past 50."""
    ch = state.character
    staff = ch.weapon if ch.weapon in ch.attuned and (I.find(ch.weapon) or ("",))[0] == "staff of the magi" \
        else None
    if not staff:
        return None
    found = S.find(sp["name"])
    level = S.SPELLS[found]["level"] if found else 1
    have = ch.charges_left(staff)
    over = have + level > 50
    if actions.choose("✨ Staff of the Magi", f"{m.name} casts {sp['name']} at you. Use your reaction to absorb it "
                      f"into the staff (+{level} charges, {have} now)?" + (" That would take it past 50: it would "
                                                                            "EXPLODE." if over else ""),
                      ["Absorb it", "Let it come"], 1 if over else 0) != 0:
        return None
    state.encounter.reaction_used = True
    sp["ready"] = False
    m.used.append(sp["name"])
    ch.charges[staff] = have + level
    events = [Event("combat", f"[#e0af68]{m.name} casts {sp['name']}...[/] ✨ your staff drinks it in! (+{level}, "
                              f"{have + level} charges)", f"PC's staff of the magi absorbs {m.name}'s {sp['name']} "
                                                          "(reaction): no effect")]
    if over:
        events += explode(state, dice, staff, I.ITEMS["staff of the magi"])
    return events


def _python(state, dice, name, key, data, what, target):
    """Throw it and it's a snake; call it back (a bonus action) and it rests an hour."""
    from . import combat as C
    from .summoning import _arrive, _resting
    ch = state.character
    out = [e for e in ch.summons if e["spell"] == key]
    if out:
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
        ch.choices[f"rest: {name}"] = state.clock + 60
        C.dismiss_summons(state, key, quiet=True)
        return [info("🐍 The snake stiffens back into a staff in your hand, whole again. It rests for an hour.",
                     "PC turns the giant constrictor snake back into the staff of the python (1 hour before again)")]
    err = _resting(state, name)
    if err:
        return [error(err)]
    err = _spend(state)
    if err:
        return [error(err)]
    kind, count, minutes = data["summon"]
    return _arrive(state, key, kind, count, minutes, "🐍 You throw the staff, and it lands as a huge snake:")


def fallen(state: GameState, key: str) -> list[Event]:
    """A magic item's creature died: some items go with it (the Staff of the Python shatters; a Ring of Djinni
    Summoning is just a ring)."""
    ch = state.character
    item = next((i.name for i in ch.inventory if (I.find(i.name) or ("",))[0] == key), None)
    if not item or key not in ("staff of the python", "ring of djinni summoning"):
        return []
    ch.remove_item(item)
    ch.attuned = [a for a in ch.attuned if a != item]
    if key == "ring of djinni summoning":
        if ch.concentration == key:  # (nothing left to concentrate on)
            ch.concentration = ch.concentration_until = ch.concentration_turn = None
        ch.add_item("ring")
        return [info("   [dim]Your ring of djinni summoning goes dull: just a ring now.[/dim]",
                     "The djinni died: the ring of djinni summoning loses its magic")]
    return [info("   [#f7768e]Your staff of the python shatters.[/]", "The snake died: the staff of the python is "
                                                                       "destroyed")]


POWERS = {"break": _break, "python": _python}

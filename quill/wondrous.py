"""Magic items you switch on (SRD 5.2.1, CC BY 4.0): boots, cloaks, rings, wands, horns, gems and dusts used with
/use. What they leave on the hero runs on the game clock in ch.potions, like a potion's effect (the item that gave
it is kept in ch.choices["effect from: <effect>"]). The items themselves are in data/items.ITEMS (their "switch")."""

from __future__ import annotations

from . import actions, summoning
from .data import items as I
from .dice import Dice
from .encounter import Combatant
from .events import Event, error, info
from .rules import titled
from .state import GameState

LONG = 10 ** 7  # (minutes: an effect that lasts until it's switched off)


def _key(name: str) -> str:
    return (I.find(name) or ("",))[0]


def power_of(name: str) -> str | None:
    """The switch-on power of the item with this name, if it has one."""
    return I.ITEMS.get(_key(name), {}).get("switch")


def _ready(state: GameState, item: str, data: dict) -> str | None:
    """Why the item can't be used now, or None."""
    if data.get("attune") and item not in state.character.attuned:
        return f"The {titled(item)} has to be attuned to first (/attune {item}: an hour, not in a fight)."
    return None


def _spend(state: GameState, kind: str) -> str | None:
    return actions.spend(state, kind) if state.encounter else None


def _charge(state: GameState, dice: Dice, item: str, n: int = 1) -> list[Event]:
    """Spend charges; a wand that can crumble rolls a d20 on its last (a 1: it's gone)."""
    ch = state.character
    left = ch.charges_left(item) - n
    ch.charges[item] = left
    data = I.ITEMS[_key(item)]
    if left:
        return [info(f"   [dim]{left} charge{'s' if left > 1 else ''} left.[/dim]")]
    if data.get("crumble"):
        r = dice.roll("1d20")
        if r.total == 1:
            ch.remove_item(item)
            ch.charges.pop(item, None)
            ch.attuned = [a for a in ch.attuned if a != item]
            return [Event("roll", f"   🎲 {r.detail()}: the {item} crumbles to ash.", f"PC's {item} is destroyed")]
        return [Event("roll", f"   🎲 {r.detail()}: it holds. No charges left until dawn.")]
    if data.get("used_up"):
        return [info(f"   The {item} is spent.", f"PC's {item} has no charges left, for good")]
    return [info("   [dim]No charges left until dawn (a long rest).[/dim]")]


def _no_charges(state: GameState, item: str, n: int = 1) -> str | None:
    left = state.character.charges_left(item)
    if left >= n:
        return None
    data = I.ITEMS[_key(item)]
    back = "" if data.get("used_up") or not data.get("regain") else " They come back each dawn (a long rest)."
    return f"The {item} has {left} charge{'' if left == 1 else 's'} left, and that needs {n}.{back}"


def _put_on(state: GameState, effect: str, minutes: int, item: str) -> None:
    ch = state.character
    ch.potions[effect] = state.clock + minutes
    ch.choices[f"effect from: {effect}"] = item


def _take_off(state: GameState, effect: str) -> None:
    ch = state.character
    ch.potions.pop(effect, None)
    ch.choices.pop(f"effect from: {effect}", None)


def _on(ch, effect: str, item: str) -> bool:
    return effect in ch.potions and ch.choices.get(f"effect from: {effect}") == item


def _foe(state: GameState, target: str | None) -> Combatant | Event:
    from . import combat as C
    enc = state.encounter
    last = enc.get(enc.last_target) if enc.last_target else None
    return C._target(state, target or (last.name if last and last.active else None))


def _count(what: str, most: int = 3) -> int | None:
    """'2' or 'stars 2' -> 2 (1 if no number); None if it's out of 1..most."""
    n = next((int(w) for w in what.split() if w.isdigit()), 1)
    return n if 1 <= n <= most else None


def use(state: GameState, dice: Dice, name: str, what: str = "", target: str | None = None) -> list[Event] | None:
    """Use an item's switch-on power (/use boots of speed). None if it has none (or the words name one of its
    spells instead, for an item that also casts)."""
    ch = state.character
    item = ch.find_item(name)
    key = _key(item.name) if item else ""
    data = I.ITEMS.get(key, {})
    power = data.get("switch")
    what = what.strip().lower()
    if not power or (what and what in I.casts(*I.find(item.name)) and power not in ("hat", "beads")):
        return None
    name = item.name
    err = _ready(state, name, data)
    if err:
        return [error(err)]
    handler = _POWERS[power]
    return handler(state, dice, name, key, data, what, target)


# ── On the hero ─────────────────────────────────────────────────────────────

def _speed(state, dice, name, key, data, what, target):
    """Boots of Speed: on and off as a bonus action; 10 minutes in all between long rests."""
    ch = state.character
    used = int(ch.choices.get("boots of speed used", 0))
    if _on(ch, "boots of speed", name):
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
        started = int(ch.choices.pop("boots of speed on", state.clock))
        ch.choices["boots of speed used"] = min(10, used + max(1, state.clock - started))
        _take_off(state, "boots of speed")
        return [info("👢 You click your heels again: the boots go still.", "PC's boots of speed are off")]
    if used >= 10:
        return [error("The boots have run their 10 minutes: they work again after a long rest.")]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    ch.choices["boots of speed on"] = state.clock
    _put_on(state, "boots of speed", 10 - used, name)
    return [info(f"👢 You click your heels: your Speed doubles, and opportunity attacks against you have "
                 f"Disadvantage ({10 - used} minute{'s' if 10 - used > 1 else ''} left in them).",
                 "PC's boots of speed are on: Speed doubled, opportunity attacks against them have Disadvantage")]


def _hood(state, dice, name, key, data, what, target):
    """A Cloak of Invisibility: a charge for an hour unseen; pulling the hood down is free."""
    ch = state.character
    if _on(ch, "cloak of invisibility", name):
        _take_off(state, "cloak of invisibility")
        return _seen_again(state, "You pull the hood down and can be seen again.")
    err = _no_charges(state, name) or _spend(state, "action")
    if err:
        return [error(err)]
    _put_on(state, "cloak of invisibility", 60, name)
    return _vanish(state, "🧥 You pull the hood over your head and fade from sight, for an hour (/use it again to "
                          "pull it down).") + _charge(state, dice, name)


def _ring_vanish(state, dice, name, key, data, what, target):
    """A Ring of Invisibility: unseen for as long as you like (an action), seen again with a bonus action."""
    ch = state.character
    if _on(ch, "ring of invisibility", name):
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
        _take_off(state, "ring of invisibility")
        return _seen_again(state, "You let yourself be seen again.")
    err = _spend(state, "action")
    if err:
        return [error(err)]
    _put_on(state, "ring of invisibility", LONG, name)
    return _vanish(state, "💍 You turn the ring and vanish, for as long as you like (/use it again, a bonus action, "
                          "to be seen).")


def _vanish(state: GameState, text: str) -> list[Event]:
    ch = state.character
    events = []
    if "invisible" not in ch.conditions:
        events = actions.set_condition(state, "invisible", True)
    ch.hide_invisible = False
    return [info(text, "PC is invisible (from a magic item), until they end it")] + [
        e for e in events if e.kind != "info"]


def _seen_again(state: GameState, text: str) -> list[Event]:
    ch = state.character
    if "invisible" in ch.conditions and "invisibility" not in ch.potions and not ch.hide_invisible \
            and ch.concentration not in ("invisibility", "greater invisibility"):
        ch.conditions.remove("invisible")
        ch.condition_timers.pop("invisible", None)
    return [info(text, "PC is visible again")]


def _fly_on(state, name, minutes, text, gm):
    _put_on(state, "fly", minutes, name)
    return [info(text, gm)]


def _bat(state, dice, name, key, data, what, target):
    """A Cloak of the Bat: fly 40 feet in dim light or darkness, while you grip it."""
    ch = state.character
    if _on(ch, "fly", name):
        _take_off(state, "fly")
        return [info("You let go of the cloak's edges and drop to the ground.", "PC stops flying (cloak of the bat)")]
    return _fly_on(state, name, LONG, "🦇 You grip the cloak's edges and take to the air: 40 feet a turn, while it's "
                                      "dim or dark and you hold on (/use it again to land).",
                   "PC flies 40 ft (cloak of the bat); only in dim light or darkness: in bright light they lose it")


def _wings(state, dice, name, key, data, what, target):
    """Winged Boots (a charge, an hour) and Wings of Flying (an hour, then 1d12 hours' rest)."""
    ch = state.character
    wings = key == "wings of flying"
    if _on(ch, "fly", name):
        if not wings:
            return [error("The boots fly you for the full hour.")]
        err = _spend(state, "action")
        if err:
            return [error(err)]
        _take_off(state, "fly")
        return _wings_rest(state, dice, "The wings fold back into a cloak.")
    if wings and state.clock < int(ch.choices.get("wings back", 0)):
        left = int(ch.choices["wings back"]) - state.clock
        return [error(f"The wings need to rest: about {max(1, round(left / 60))} hour"
                      f"{'s' if left > 90 else ''} more.")]
    err = (None if wings else _no_charges(state, name)) or _spend(state, "action")
    if err:
        return [error(err)]
    if wings:
        events = _fly_on(state, name, 60, "🦅 The cloak spreads into great wings: fly 60 feet a turn, for an hour "
                                          "(/use it again to fold them).",
                         "PC flies 60 ft for an hour (wings of flying); if aloft when they go, they fall")
        rest = dice.roll(data["rest"])
        ch.choices["wings back"] = state.clock + 60 + rest.total * 60
        ch.choices["wings rest"] = rest.total
        return events
    return _fly_on(state, name, 60, "👟 Little wings sprout from your heels: fly 30 feet a turn, for an hour.",
                   "PC flies 30 ft for an hour (winged boots); when it ends they float down 30 ft a round") \
        + _charge(state, dice, name)


def _wings_rest(state: GameState, dice: Dice, text: str) -> list[Event]:
    ch = state.character
    hours = int(ch.choices.pop("wings rest", 1))
    ch.choices["wings back"] = state.clock + hours * 60
    return [info(f"{text} They can't be used for {hours} hour{'s' if hours > 1 else ''}.",
                 f"PC's wings of flying are gone for {hours} hours")]


def _ride(state, dice, name, key, data, what, target):
    """A Broom or Carpet of Flying: in the air until you land."""
    ch = state.character
    if _on(ch, "fly", name):
        _take_off(state, "fly")
        return [info(f"You bring the {name.split(' (')[0]} down and step off.", f"PC lands the {name}")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    if key == "broom of flying":
        return _fly_on(state, name, LONG, "🌙 The broom rises under you: fly 50 feet a turn (30 carrying over 200 "
                                          "pounds). /use it again to land.", "PC rides the broom of flying (50 ft)")
    speed = {"small": 80, "medium": 60, "large": 40, "huge": 30}.get((I.find(name) or ("", ""))[1] or "", 60)
    return _fly_on(state, name, LONG, f"🌀 The carpet lifts and carries you: {speed} feet a turn. /use it again to "
                                      "land.", f"PC flies on the {name} ({speed} ft)")


_SIGHTS = {"truesight": "👁 Through the gem you see what's really there: invisible things, illusions, a "
                        "shapechanger's true form, out to 120 feet, for 10 minutes.",
           "x-ray vision": "🔍 Walls go clear as glass: for a minute you see through solid things within 30 feet (a "
                           "foot of stone, 3 feet of wood; not lead).",
           "enemy sense": "🧭 The wand tugs in your hand: for a minute you know which way the nearest foe within 60 "
                          "feet is, even hidden or invisible (not how far)."}


def _see(state, dice, name, key, data, what, target):
    """A Gem of Seeing, a Ring of X-ray Vision, a Wand of Enemy Detection: a sense for some minutes."""
    ch = state.character
    pool = key in ("gem of seeing", "wand of enemy detection")
    err = (_no_charges(state, name) if pool else None) or _spend(state, "action")
    if err:
        return [error(err)]
    effect = data["effect"]
    _put_on(state, effect, data["minutes"], name)
    events = [info(_SIGHTS[effect], f"PC has {effect} ({I.POTION_EFFECTS[effect]}) for {data['minutes']} "
                                    f"minute{'s' if data['minutes'] > 1 else ''}")]
    if key == "ring of x-ray vision":  # (again before a long rest: a CON save or exhaustion)
        if ch.charges_left(key, "used") < 1:
            ev, ok = actions.saving_throw(state, dice, "CON", 15, why="the strain of the ring",
                                          stakes="If it fails, you gain a level of exhaustion.")
            events += ev
            if ok is False:
                ch.exhaustion = min(6, ch.exhaustion + 1)
                events.append(info(f"   Your head throbs: exhaustion level {ch.exhaustion}.",
                                   f"PC gains an exhaustion level (now {ch.exhaustion})"))
        ch.charges[f"{key}: used"] = 0
    return events + (_charge(state, dice, name) if pool else [])


def _secrets(state, dice, name, key, data, what, target):
    err = _no_charges(state, name) or _spend(state, "action")
    if err:
        return [error(err)]
    return [info("✨ The wand quivers, feeling for hidden things within 60 feet...",
                 "PC uses the wand of secrets: if a secret door or trap is within 60 ft, it points at the nearest "
                 "(tell them); otherwise nothing")] + _charge(state, dice, name)


def _heal(state, dice, name, key, data, what, target):
    """A Periapt of Health: 2d4 + 2 HP once a day."""
    ch = state.character
    if ch.charges_left(key, "heal") < 1:
        return [error("The periapt's healing is spent until dawn (a long rest).")]
    if ch.hp >= ch.hp_max:
        return [error("You're already at full HP.")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    ch.charges[f"{key}: heal"] = 0
    r = dice.roll("2d4+2")
    return [Event("roll", f"💚 The periapt glows warm · {r.detail()}")] + actions.heal_player(state, r.total)


def _pearl(state, dice, name, key, data, what, target):
    """A Pearl of Power: one spent slot of level 3 or lower back, once a day."""
    ch = state.character
    if ch.charges_left(key, "slot") < 1:
        return [error("The pearl has given a slot back today already: again after the next dawn (a long rest).")]
    spent = [lv for lv in (3, 2, 1) if ch.slots_used[lv - 1] > 0]
    if not spent:
        return [error("You have no spent spell slot of level 1 to 3 to get back.")]
    level = spent[0]
    if len(spent) > 1:
        pick = actions.choose("🔮 Pearl of Power", "Which spell slot do you get back?",
                              [f"Level {lv}" for lv in spent], 0)
        level = spent[pick]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    ch.charges[f"{key}: slot"] = 0
    ch.slots_used[level - 1] -= 1
    return [info(f"🔮 The pearl glows: a level {level} spell slot comes back to you.",
                 f"PC regains a level {level} spell slot (pearl of power)")]


def _dazzle(state, dice, name, key, data, what, target):
    """A Robe of Scintillating Colors: attacks on you have Disadvantage until the end of your next turn, and every
    creature that sees it, allies too, saves or is stunned."""
    from . import combat as C
    enc = state.encounter
    err = _no_charges(state, name) or _spend(state, "action")
    if err:
        return [error(err)]
    events = [Event("combat", "🌈 Your robe blazes with shifting, dazzling colors: attacks against you have "
                              "Disadvantage until the end of your next turn.", "PC's robe of scintillating colors: "
                                                                               "attacks on PC have Disadvantage")]
    if enc:
        enc.scintillating = 2
        for m in enc.active_enemies() + enc.active_allies():  # (allies who see it too)
            if "blinded" in m.conditions:
                continue
            ev, ok = C._monster_save(dice, m, "WIS", 15, magic=True)
            events.append(ev)
            if not ok and C._add_condition(m, "stunned", 1):
                events.append(Event("combat", f"   [#e0af68]{m.name} is stunned by the colors.[/]",
                                    f"{m.name} stunned until the end of PC's next turn"))
    return events + _charge(state, dice, name)


def _vanish_dust(state, dice, name, key, data, what, target):
    """Dust of Disappearance: invisible for 2d4 minutes, until you attack, deal damage or cast a spell."""
    ch = state.character
    err = _spend(state, "action")
    if err:
        return [error(err)]
    ch.remove_item(name)
    r = dice.roll("2d4")
    ch.potions["invisibility"] = state.clock + r.total
    ch.choices["effect from: invisibility"] = name
    if "invisible" not in ch.conditions:
        ch.conditions.append("invisible")
    ch.hide_invisible = False
    return [Event("roll", f"✨ You toss the dust into the air: you, and everyone and everything within 10 feet, "
                          f"fade from sight · {r.detail()} minutes (each until they attack, deal damage or cast).",
                  f"PC and everyone within 10 ft are invisible for {r.total} minutes (Dust of Disappearance), each "
                  "until they attack, deal damage or cast a spell")]


def _animate(state, dice, name, key, data, what, target):
    """An Animated Shield: it guards you hovering for a minute, your hands free."""
    ch = state.character
    if not ch.shield:
        return [error(f"Hold the {name} first (/equip {name}).")]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    if _on(ch, "animated shield", name):
        _take_off(state, "animated shield")
        return [info("The shield drops back onto your arm.", "PC's animated shield stops hovering")]
    _put_on(state, "animated shield", 1, name)
    return [info("🛡 The shield leaps into the air and hovers by you: it guards you for a minute, and your hands are "
                 "free (a two-handed weapon is fine).", "PC's shield hovers (animated shield): AC as if held, "
                                                        "hands free, for a minute")]


# ── At enemies ──────────────────────────────────────────────────────────────

def _fight_only(state: GameState, name: str, outside: str) -> list[Event] | None:
    if state.encounter:
        return None
    return [info(outside, f"PC uses the {name} outside a fight")]


def _blast(state, dice, name, key, data, what, target):
    """A Horn of Blasting: a cone of thunder, and a 1 in 5 chance it bursts."""
    from . import weapons as W
    ch, enc = state.character, state.encounter
    err = _spend(state, "action")
    if err:
        return [error(err)]
    if enc:
        foes = [t for t in enc.active_enemies() if not target or target.lower() in t.name.lower()]
        events = W._blast(state, dice, foes or enc.active_enemies(), "CON", 15, "5d8", "thunder",
                          "📯 You blow the horn: a thunderous blast!", condition="deafened")
    else:
        events = [info("📯 You blow the horn: a thunderous blast heard 600 feet away. Glass and crystal in front of "
                       "you shatter.", "PC blows the horn of blasting outside a fight")]
    r = dice.roll("1d100")
    if r.total <= 20:
        ch.remove_item(name)
        hurt = dice.roll("10d6")
        events.append(Event("roll", f"   🎲 {r.detail()}: [#f7768e]the horn bursts![/] {hurt.detail()} force",
                            f"The horn of blasting explodes: {hurt.total} force damage to PC"))
        events += actions.damage_player(state, dice, hurt.total, "force")
    return events


def _bead(state, dice, name, key, data, what, target):
    """A Bead of Force: 5d4 force, and anyone who fails is shut in a ball of force for a minute."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    outside = _fight_only(state, name, "You hold the bead: throw it in a fight, or tell the GM what you trap.")
    if outside:
        return outside
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    ch.remove_item(name)
    near = [m for m in enc.active_enemies() + enc.active_allies()  # (allies in the sphere too)
            if m is t or (m.range == t.range and m.range == "close")]
    hurt = dice.roll("5d4")
    events = [Event("combat", f"⚫ You hurl the bead at {t.name}: it bursts into a sphere of force!",
                    f"PC throws a bead of force at {t.name}"),
              Event("roll", f"   🎲 Force · {hurt.detail()}")]
    for m in near:
        ev, ok = C._monster_save(dice, m, "DEX", 15, cover=True, magic=True)
        events.append(ev)
        if ok:
            events.append(Event("combat", f"   {m.name} is shoved clear of the sphere.", f"{m.name} pushed clear"))
            continue
        events += C.damage_ally(state, dice, m, hurt.total, "force") if m.ally else \
            C.damage_monster(state, dice, m, {"force": hurt.total})
        if m.active:
            m.flags["sphered"] = ["rounds", enc.round + 10]
            C._add_condition(m, "incapacitated", 10)
            events.append(Event("combat", f"   [#e0af68]{m.name} is shut inside the sphere: nothing gets in or out "
                                          "for a minute.[/]", f"{m.name} trapped in a sphere of force for a minute: "
                                                              "can't act or be attacked"))
    return events + C._check_end(state)


def _ram(state, dice, name, key, data, what, target):
    """A Ring of the Ram: 1 to 3 charges, a +7 attack, 2d10 force each."""
    from . import combat as C
    n = _count(what)
    if n is None:
        return [error("Spend 1 to 3 charges: /use ring of the ram 2 at <target>.")]
    outside = _fight_only(state, name, "To break an object with the ring, tell the GM what (+5 to its Strength "
                                       "check per charge).")
    if outside:
        return outside
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    err = _no_charges(state, name, n) or _spend(state, "action")
    if err:
        return [error(err)]
    events = [Event("combat", f"🐏 A spectral ram's head charges at {t.name}!", f"PC's ring of the ram at {t.name}")]
    hit, crit, ev = _ray_attack(state, dice, t, 7, "Ring of the Ram")
    events += ev
    if hit:
        r = dice.roll(f"{2 * n}d10", crit=crit)
        events.append(Event("roll", f"   🎲 Force · {r.detail()}"))
        events += C.damage_monster(state, dice, t, {"force": r.total}, crit=crit)
        if t.active:
            events.append(Event("combat", f"   It shoves {t.name} back {5 * n} feet.", f"{t.name} pushed {5 * n} ft"))
    return events + _charge(state, dice, name, n) + C._check_end(state)


def _ray_attack(state: GameState, dice: Dice, t: Combatant, bonus: int, label: str) -> tuple[bool, bool, list[Event]]:
    """A magic item's ranged attack roll at a set bonus: (hit, crit, events)."""
    from . import combat as C
    from . import rules
    ch = state.character
    adv = rules.combine(rules.condition_effect(ch.conditions, "attack"), rules.attacked_effect(t.conditions, False),
                        C._outlined(t), -1 if C._threatened(state) else 0)
    ac, covered = C._ac_against(t)
    r, notes = C.d20_test(state, dice, [(label, bonus)], adv, target=ac, attack=True, label=f"{label} → {t.name}")
    crit = r.natural == 20
    hit = crit or (r.natural != 1 and r.total >= ac)
    return hit, crit, [Event("roll", C.with_notes(f"🎯 {label} → {t.name} · {r.detail()} vs AC {ac}{covered} · "
                                                  f"{C.CRIT if crit else C.HIT if hit else C.MISS}", notes),
                             C.gm_notes(f"{label} at {t.name}: {'crit' if crit else 'hit' if hit else 'miss'}", notes))]


def _stars(state, dice, name, key, data, what, target):
    """A Ring of Shooting Stars: 1 to 3 motes, DC 15 Dexterity, 5d4 radiant each."""
    from . import combat as C
    enc = state.encounter
    if what.startswith(("sphere", "lightning")):
        err = _no_charges(state, name, 2) or _spend(state, "action")
        if err:
            return [error(err)]
        return [info("⚡ Up to four spheres of lightning spark into being (your concentration, up to a minute).",
                     "PC's ring of shooting stars: up to 4 lightning spheres within 120 ft (concentration, 1 min). "
                     "Bonus action: move each 30 ft; the first time one comes within 5 ft of a creature it "
                     "discharges, DC 15 DEX save (1 sphere 4d12, 2: 5d4, 3: 2d6, 4: 2d4 lightning; half on a save). "
                     "Use affect_enemy for each discharge")] + _charge(state, dice, name, 2)
    if what and not what.startswith("star"):
        return [error("Which power? /use ring of shooting stars stars 2 at <target>, or spheres. Faerie Fire, Light "
                      "and Dancing Lights: /cast faerie fire from ring of shooting stars.")]
    n = _count(what)
    if n is None:
        return [error("Spend 1 to 3 charges: /use ring of shooting stars stars 2 at <target>.")]
    if not enc:
        return [error("Shooting stars are for a fight.")]
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    err = _no_charges(state, name, n) or _spend(state, "action")
    if err:
        return [error(err)]
    events = [Event("combat", f"🌠 {n} glowing mote{'s' if n > 1 else ''} streak{'' if n > 1 else 's'} from the ring!",
                    f"PC's ring of shooting stars: {n} motes")]
    foes = [t] + [m for m in enc.active_enemies() if m is not t and m.range == t.range]
    near = [a for a in enc.active_allies() if a.range == t.range == "close"]  # (allies in the sparks too)
    for m in foes[:n] + (near if n else []):  # (one mote at each, the target first: a 15-foot cube of sparks)
        hurt = dice.roll("5d4")
        ev, ok = C._monster_save(dice, m, "DEX", 15, cover=True, magic=True)
        events += [Event("roll", f"   🎲 Radiant at {m.name} · {hurt.detail()}"), ev]
        dealt = hurt.total // 2 if ok else hurt.total
        events += C.damage_ally(state, dice, m, dealt, "radiant") if m.ally else \
            C.damage_monster(state, dice, m, {"radiant": dealt})
    return events + _charge(state, dice, name, n) + C._check_end(state)


def _save_or(state: GameState, dice: Dice, foes: list[Combatant], ability: str, dc: int, cond: str, rounds: int,
             source: str, again: bool = True) -> list[Event]:
    """Each foe saves or has the condition (for some rounds), saving again at the end of its turns."""
    from . import combat as C
    events = []
    for m in foes:
        ev, ok = C._monster_save(dice, m, ability, dc, magic=True)
        events.append(ev)
        if ok or not m.active:
            continue
        if C._add_condition(m, cond, rounds):
            if again:
                m.save_ends[cond] = [ability, dc, source]
            events.append(Event("combat", f"   [#e0af68]{m.name} is {cond}.[/]", f"{m.name} {cond}" + (
                f" ({ability} {dc} at the end of its turns)" if again else "")))
        else:
            events.append(Event("combat", f"   {m.name} is immune to being {cond}.", f"{m.name} immune to {cond}"))
    return events + C._check_end(state)


def _ray(state, dice, name, key, data, what, target):
    """A Wand of Paralysis: DC 15 Constitution or paralyzed for a minute."""
    outside = _fight_only(state, name, "The wand's ray is for a fight.")
    if outside:
        return outside
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    err = _no_charges(state, name) or _spend(state, "action")
    if err:
        return [error(err)]
    return [Event("combat", f"✨ A thin blue ray streaks at {t.name}!", f"PC's wand of paralysis at {t.name}")] \
        + _save_or(state, dice, [t], "CON", 15, "paralyzed", 10, key) + _charge(state, dice, name)


def _gleam(state, dice, name, key, data, what, target):
    """A Gem of Brightness: light, a beam (1 charge) or a flare (5 charges)."""
    enc = state.encounter
    if what in ("", "light"):
        return [info("💎 The gem shines: bright light 30 feet around, dim 30 more (/use it light again to dim it).",
                     "PC's gem of brightness lights 30 ft")]
    if what not in ("beam", "flare"):
        return [error("Which word? /use gem of brightness light, beam at <target> (1 charge) or flare (5 charges).")]
    if not enc:
        return [error("The gem's beam and flare are for a fight.")]
    cost = 5 if what == "flare" else 1
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    foes = [t] if what == "beam" else [m for m in enc.active_enemies() + enc.active_allies()  # (the cone: those at
                                       if m.range == t.range]  # its target's distance, allies there too)
    err = _no_charges(state, name, cost) or _spend(state, "action")
    if err:
        return [error(err)]
    text = "💎 The gem flares with blinding light!" if cost == 5 else f"💎 A brilliant beam strikes {foes[0].name}!"
    events = [Event("combat", text, f"PC's gem of brightness: {what}")]
    events += _save_or(state, dice, foes, "CON", 15, "blinded", 10, key)
    events += _charge(state, dice, name, cost)
    if not state.character.charges_left(name):
        state.character.remove_item(name)
        state.character.add_item("gem (50 gp)")
        events.append(info("   Its last light gone, it's a plain 50 gp gem now.", "Gem of brightness spent: now a "
                                                                                    "50 gp gem"))
    return events


def _haunt(state, dice, name, key, data, what, target):
    """Pipes of Haunting: enemies within 30 feet save or are frightened."""
    enc = state.encounter
    outside = _fight_only(state, name, "🎶 An eerie tune drifts from the pipes.")
    if outside:
        return outside
    err = _no_charges(state, name) or _spend(state, "action")
    if err:
        return [error(err)]
    return [Event("combat", "🎶 You play an eerie, spellbinding tune...", "PC plays the pipes of haunting")] \
        + _save_or(state, dice, enc.active_enemies(), "WIS", 15, "frightened", 10, key) + _charge(state, dice, name)


def _hold(state, dice, name, key, data, what, target, flag, cond_text, attack):
    """A Rope of Entanglement or Iron Bands: hold one creature restrained until you let go (a bonus action)."""
    from . import combat as C
    enc, ch = state.encounter, state.character
    if enc:
        held = next((m for m in enc.enemies() if flag in m.flags), None)
        if held:
            err = _spend(state, "bonus")
            if err:
                return [error(err)]
            del held.flags[flag]
            held.save_ends.pop("restrained", None)
            C._clear_condition(held, "restrained")
            return [info(f"You let {held.name} go: the {name} comes back to you.", f"PC releases {held.name}")]
    outside = _fight_only(state, name, f"Tell the GM who you use the {name} on.")
    if outside:
        return outside
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    if attack and ch.charges_left(key, "bands") < 1:
        return [error("The bands have been used today: again after the next dawn (a long rest).")]
    if attack and C.SIZES.index(t.size) > C.SIZES.index("huge"):
        return [error(f"{t.name} is too big for the bands (Huge or smaller).")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    if attack:
        ch.charges[f"{key}: bands"] = 0
        hit, _, events = _ray_attack(state, dice, t, ch.mod("DEX") + ch.prof, "Iron Bands")
        if not hit:
            return events + [info("   The bands snap shut on nothing and fall back into a sphere.")]
        if not C._add_condition(t, "restrained"):
            return events + [info(f"   {t.name} can't be held.")]
        t.flags[flag] = ["held", 0, name]  # (it can spend its action to break them: break_free)
        return events + [Event("combat", f"   [#e0af68]Iron bands wrap {t.name}: restrained.[/]",
                               f"{t.name} restrained by iron bands (DC 20 STR to break)")]
    events = [Event("combat", f"➰ The rope darts at {t.name}!", f"PC's rope of entanglement at {t.name}")]
    ev, ok = C._monster_save(dice, t, "DEX", 15, magic=True)
    events.append(ev)
    if ok or not C._add_condition(t, "restrained"):
        return events + [info("   It slips free of the coils.")]
    t.flags[flag] = ["held", 0, name]  # (it can spend its action to wriggle free: break_free)
    return events + [Event("combat", f"   [#e0af68]{cond_text.format(t.name)}[/]", f"{t.name} restrained (DC 15 to "
                                                                                    "break free)")]


def break_free(state: GameState, dice: Dice, m: Combatant) -> list[Event] | None:
    """A creature held by a Rope of Entanglement or Iron Bands spends its action trying to get out (SRD 5.2.1): a DC
    15 Strength (Athletics) or Dexterity (Acrobatics) check, its choice, for the rope; a DC 20 Strength (Athletics)
    check for the bands, which breaks them, where one failure means it can't for 24 hours. None if it doesn't try."""
    from . import combat as C
    from .dice import signed
    flag = next((f for f in ("entangled", "banded") if f in m.flags), None)
    if not flag or "restrained" not in m.conditions or m.flags[flag][1] == "failed":
        return None
    skills = C.MONSTER_SKILLS.get(m.kind, {})
    athletics = skills.get("athletics", m.mods.get("STR", 0))
    acrobatics = skills.get("acrobatics", m.mods.get("DEX", 0))
    rope = flag == "entangled"
    name = m.flags[flag][2] if len(m.flags[flag]) > 2 else ("rope of entanglement" if rope else "iron bands")
    check, bonus = ("Dexterity (Acrobatics)", acrobatics) if rope and acrobatics > athletics else \
        ("Strength (Athletics)", athletics)
    dc = 15 if rope else 20
    r = dice.roll(f"1d20{signed(bonus)}")
    ok = r.total >= dc
    what = "the rope" if rope else "the iron bands"
    events = [Event("roll", f"   {m.name} strains against {what} · {check} {r.detail()} vs DC {dc} · "
                            f"{'[b #f7768e]breaks free[/]' if ok else '[b #9ece6a]still held[/]'}",
                    f"{m.name} uses its action to escape the {name}: {'free' if ok else 'still restrained'}")]
    if not ok:
        if not rope:
            m.flags[flag][1] = "failed"  # (any more tries fail for 24 hours)
        return events
    del m.flags[flag]
    C._clear_condition(m, "restrained")
    ch = state.character
    if rope:
        events.append(info(f"   {m.name} wriggles out, and the rope coils back into your hand.",
                           f"{m.name} escapes the rope (it coils back to the PC)"))
    else:
        ch.remove_item(name)
        events.append(Event("combat", f"   [#f7768e]{m.name} bursts the iron bands apart: they're destroyed.[/]",
                            f"{m.name} breaks the iron bands (the item is destroyed)"))
    return events


def _entangle(state, dice, name, key, data, what, target):
    return _hold(state, dice, name, key, data, what, target, "entangled", "The rope wraps {} tight: restrained.",
                 False)


def _bands(state, dice, name, key, data, what, target):
    return _hold(state, dice, name, key, data, what, target, "banded", "", True)


def _rule(state, dice, name, key, data, what, target):
    """A Rod of Rulership: once a day, enemies save or are charmed for 8 hours."""
    ch, enc = state.character, state.encounter
    if ch.charges_left(key, "rule") < 1:
        return [error("The rod has been used today: again after the next dawn (a long rest).")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    ch.charges[f"{key}: rule"] = 0
    text = "👑 You raise the rod and command obedience!"
    if not enc:
        return [info(text, "PC uses the rod of rulership: each creature they choose within 120 ft makes a DC 15 WIS "
                           "save or is Charmed for 8 hours, treating them as a trusted leader (ends if harmed by them "
                           "or their allies, or told to act against its nature)")]
    from . import combat as C
    events = [Event("combat", text, "PC uses the rod of rulership")] + _save_or(
        state, dice, enc.active_enemies(), "WIS", 15, "charmed", None, key, again=False)
    for m in enc.active_enemies():
        if "charmed" in m.conditions:
            m.flags["ruled"] = ["item", key]  # (it treats you as its trusted leader, until you or your allies hurt it)
    if state.encounter and all("ruled" in m.flags for m in enc.active_enemies()):
        events.append(Event("combat", "[#9ece6a]Your foes lower their weapons and bow to you.[/]",
                            "every enemy is charmed by the rod: the fight is over"))
        events += C.end_combat(state, "enemies_surrendered", dice=dice)
    return events


def _shell(state, dice, name, key, data, what, target):
    """Armor of Invulnerability: once a day, immune to bludgeoning, piercing and slashing for 10 minutes."""
    ch = state.character
    if ch.charges_left(key, "shell") < 1:
        return [error("The armor's metal shell has been used today: again after the next dawn (a long rest).")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    ch.charges[f"{key}: shell"] = 0
    _put_on(state, "metal shell", 10, name)
    return [info("🛡️ Your armor hardens into a shell of living metal: for 10 minutes no blade, point or blow can "
                 "hurt you.", "PC is immune to bludgeoning, piercing and slashing damage for 10 minutes")]


_IMMUNE_DUST = ("construct", "elemental", "ooze", "plant", "undead")


def _sneeze(state, dice, name, key, data, what, target):
    """Dust of Sneezing and Choking: everyone within 30 feet, you too, saves or sneezes helplessly."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    err = _spend(state, "action")
    if err:
        return [error(err)]
    ch.remove_item(name)
    events = [Event("combat", "🤧 You toss the dust into the air... and it's not what you thought!",
                    "PC throws Dust of Sneezing and Choking: everyone within 30 ft, PC included, DC 15 CON")]
    if enc:
        for m in enc.active_enemies() + enc.active_allies():  # (everyone within 30 feet: allies too)
            if m.ctype in _IMMUNE_DUST:
                continue
            ev, ok = C._monster_save(dice, m, "CON", 15, magic=True)
            events.append(ev)
            if not ok and C._add_condition(m, "incapacitated"):
                m.save_ends["incapacitated"] = ["CON", 15, key]
                events.append(Event("combat", f"   [#e0af68]{m.name} sneezes and chokes helplessly.[/]",
                                    f"{m.name} incapacitated and suffocating (CON 15 at the end of its turns)"))
    ev, ok = actions.saving_throw(state, dice, "CON", 15, why="the choking dust",
                                  stakes="If it fails, you sneeze helplessly: incapacitated until you save.")
    events += ev
    if ok is False:
        events += actions.set_condition(state, "incapacitated", True, save="CON", dc=15)
    return events + (C._check_end(state) if enc else [])


def _pour(state, dice, name, key, data, what, target):
    """A Decanter of Endless Water: a splash, a fountain, or a geyser that knocks someone down."""
    word = what.split()[0] if what else ""
    if word not in ("splash", "fountain", "geyser"):
        return [error("Which word? /use decanter of endless water splash (1 gallon), fountain (5) or geyser (30, "
                      "at <target>).")]
    if word != "geyser" or not state.encounter:
        err = _spend(state, "action")
        if err:
            return [error(err)]
        gallons = {"splash": 1, "fountain": 5, "geyser": 30}[word]
        return [info(f"💧 Water pours from the decanter: {gallons} gallon{'s' if gallons > 1 else ''}.",
                     f"PC pours {gallons} gallons from the decanter of endless water")]
    from . import combat as C
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    events = [Event("combat", f"🌊 A geyser of water blasts at {t.name}!", f"PC's decanter geyser at {t.name}")]
    ev, ok = C._monster_save(dice, t, "STR", 13, magic=True)
    events.append(ev)
    if not ok:
        r = dice.roll("1d4")
        events += [Event("roll", f"   🎲 Bludgeoning · {r.detail()}")] + C.damage_monster(state, dice, t,
                                                                                         {"bludgeoning": r.total})
        if t.active and C._add_condition(t, "prone"):
            events.append(Event("combat", f"   [#e0af68]{t.name} is knocked prone.[/]", f"{t.name} prone"))
    return events + C._check_end(state)


def _watery(m: Combatant) -> bool:
    """An elemental made mostly of water (a water elemental, or the GM's water weird)."""
    return m.kind == "water elemental" or (m.ctype == "elemental" and "water" in m.name.lower())


def _dry(state, dice, name, key, data, what, target):
    """Dust of Dryness (1d6 + 4 pinches): a pinch turns water into a pellet, or parches a water elemental within 5
    feet (DC 13 Constitution, 10d6 necrotic, half on a success). Each is an action (Utilize)."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    k = f"pinches: {name}"
    if k not in ch.choices:
        ch.choices[k] = dice.roll("1d6+4").total  # (the packet's pinches, counted the first time it's opened)
    t = None
    if enc and target:
        t = _foe(state, target)
        if isinstance(t, Event):
            return [t]
        if not _watery(t):
            return [error(f"The dust only harms an elemental made mostly of water, like a water elemental, and "
                          f"{t.name} isn't one. (To dry up water, /use it with no target.)")]
    elif enc:  # (no target named: a water elemental beside you, if there is one)
        t = next((m for m in enc.active_enemies() if _watery(m) and m.range == "close"), None)
    if t is not None and t.range != "close":
        return [error(f"{t.name} is out of reach: the dust needs it within 5 feet. Move in first.")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    left = int(ch.choices[k]) - 1
    if t is None:
        events = [info("✨ You sprinkle a pinch of dust over the water, and up to a 15-foot cube of it shrinks into "
                       "a marble-sized pellet. (Smash the pellet to let the water out.)",
                       "PC uses Dust of Dryness: up to a 15-ft cube of water becomes a tiny pellet, which lets the "
                       "water out when smashed")]
    else:
        events = [Event("combat", f"✨ You sprinkle a pinch of dust on {t.name}!", f"PC's dust of dryness on {t.name}")]
        ev, ok = C._monster_save(dice, t, "CON", 13, magic=True)
        events.append(ev)
        r = dice.roll("10d6")
        hurt = r.total // 2 if ok else r.total
        events.append(Event("roll", f"   🎲 Necrotic · {r.detail()}" + (" (halved: it saved)" if ok else ""),
                            f"{t.name} parched by the dust: {hurt} necrotic"))
        events += C.damage_monster(state, dice, t, {"necrotic": hurt})
    if left <= 0:
        ch.remove_item(name)
        ch.choices.pop(k, None)
        events.append(info("   [dim]That was the last pinch: the packet is empty.[/dim]"))
    else:
        ch.choices[k] = left
        events.append(info(f"   [dim]{left} pinch{'es' if left != 1 else ''} left.[/dim]"))
    return events + (C._check_end(state) if enc else [])


_POWERS = {"speed": _speed, "hood": _hood, "vanish": _ring_vanish, "bat": _bat, "wings": _wings, "ride": _ride,
           "see": _see, "secrets": _secrets, "heal": _heal, "pearl": _pearl, "dazzle": _dazzle,
           "vanish dust": _vanish_dust, "animate": _animate, "blast": _blast, "bead": _bead, "ram": _ram,
           "stars": _stars, "ray": _ray, "gleam": _gleam, "haunt": _haunt, "entangle": _entangle, "bands": _bands,
           "rule": _rule, "shell": _shell, "sneeze": _sneeze, "pour": _pour, "dry": _dry,
           "summon": lambda *a: summoning.use(*a), "flask": lambda *a: summoning.flask(*a)}


# ── Reactions ───────────────────────────────────────────────────────────────

def evasion(state: GameState) -> str | None:
    """A Ring of Evasion after a failed Dexterity save: your reaction and a charge make it a success, if you say
    so. The ring's name if it's used, else None."""
    ch, enc = state.character, state.encounter
    from . import rules
    ring = next((n for n in ch.attuned if _key(n) == "ring of evasion"), None)
    if not ring or ch.charges_left(ring) < 1 or (enc and enc.reaction_used) or rules.cannot_act(ch.conditions):
        return None
    if actions.choose("💍 Ring of Evasion", f"You failed the Dexterity save. Use your reaction and a charge "
                      f"({ch.charges_left(ring)} left) to succeed instead?", ["Succeed instead", "Keep the failure"],
                      0) != 0:
        return None
    if enc:
        enc.reaction_used = True
    ch.charges[ring] = ch.charges_left(ring) - 1
    return ring


def free_hand(state: GameState) -> bool:
    """Has the hero a hand free, off their own turn? A weapon takes one (a two-handed one needs both only to attack
    with it, SRD 5.2.1), a shield one, and a second Light weapon drawn for its extra attack one more."""
    ch, enc = state.character, state.encounter
    held = bool(ch.weapon and ch.find_item(ch.weapon))
    return held + ch.shield_in_hand + bool(enc and enc.extra_attack_used) < 2


def snare(state: GameState, dice: Dice, dealt: list[tuple[int, str]]) -> tuple[list[tuple[int, str]], list[Event]]:
    """Gloves of Missile Snaring: hit by a ranged or thrown weapon, your reaction cuts the damage by 1d10 + DEX."""
    ch, enc = state.character, state.encounter
    from . import rules
    if not ch.item_flag("snare") or enc.reaction_used or rules.cannot_act(ch.conditions) or not dealt \
            or not free_hand(state):
        return dealt, []
    enc.reaction_used = True
    r = dice.roll(f"1d10{ch.mod('DEX'):+d}")
    off = max(0, r.total)
    left, out = off, []
    for amount, kind in dealt:
        cut = min(amount, left)
        left -= cut
        out.append((amount - cut, kind))
    caught = not any(a for a, _ in out)
    text = f"   🧤 You snatch at it (your reaction) · {r.detail()} less damage" + (
        ": [b]caught![/b]" if caught else "")
    return out, [Event("roll", text, f"Gloves of Missile Snaring: {off} less damage" + (
        " (PC caught the missile)" if caught else ""))]


# ── Spells kept in an item ──────────────────────────────────────────────────

def _ring_spells(ch, ring: str) -> list[list]:
    """A Ring of Spell Storing's spells: [spell, slot level, DC, attack bonus], oldest first."""
    out = []
    for part in str(ch.choices.get(f"stored: {ring}", "")).split(";"):
        bits = part.split("/")
        if len(bits) == 4 and all(b.isdigit() for b in bits[1:]):
            out.append([bits[0], int(bits[1]), int(bits[2]), int(bits[3])])
    return out


def _keep(ch, ring: str, spells: list[list]) -> None:
    text = ";".join("/".join(str(b) for b in s) for s in spells)
    if text:
        ch.choices[f"stored: {ring}"] = text
    else:
        ch.choices.pop(f"stored: {ring}", None)


def rod_energy(ch, rod: str, dice: Dice | None = None) -> int:
    """Spell levels stored in a Rod of Absorption (a found one holds 1d10)."""
    k = f"energy: {rod}"
    if k not in ch.choices:
        ch.choices[k] = (dice or Dice()).roll("1d10").total
    return int(ch.choices[k])


def stored_cast(state: GameState, key: str, item_name: str, slot: int | None):
    """How a spell is cast from a Ring of Spell Storing or with a Rod of Absorption's energy: {ring, slot, dc,
    attack}, or an error."""
    from .data import spells as S
    ch = state.character
    item = ch.find_item(item_name)
    k = _key(item.name) if item else ""
    if k not in ("ring of spell storing", "rod of absorption"):
        return error(f"You have no '{item_name}' holding spells.")
    if item.name not in ch.attuned:
        return error(f"Attune to the {item.name} first (/attune).")
    if k == "ring of spell storing":
        held = next((s for s in _ring_spells(ch, item.name) if s[0] == key), None)
        if not held:
            kept = ", ".join(f"{titled(s[0])} (level {s[1]})" for s in _ring_spells(ch, item.name)) or "nothing"
            return error(f"The ring doesn't hold {titled(key)}. It holds: {kept}.")
        return {"ring": True, "slot": held[1], "dc": held[2], "attack": held[3]}
    level = slot or S.SPELLS[key]["level"]
    top = min(5, max((lv for lv, n in enumerate(ch.slots_max, 1) if n), default=0))
    if not ch.spell_ability or not top:
        return error("Only a spellcaster can turn the rod's energy into spells.")
    if not level:
        return error("A cantrip needs no slot.")
    if level > top:
        return error(f"The rod can make a slot up to level {top} for you.")
    if rod_energy(ch, item.name) < level:
        return error(f"The rod holds {rod_energy(ch, item.name)} levels of energy: not enough for a level {level} "
                     "slot.")
    return {"ring": False, "slot": level, "dc": 0, "attack": 0}


def spend_stored(state: GameState, key: str, item_name: str, slot: int) -> None:
    ch = state.character
    item = ch.find_item(item_name)
    if _key(item.name) == "ring of spell storing":
        spells = _ring_spells(ch, item.name)
        spells.remove(next(s for s in spells if s[0] == key))
        _keep(ch, item.name, spells)
    else:
        ch.choices[f"energy: {item.name}"] = rod_energy(ch, item.name) - slot


def _store(state, dice, name, key, data, what, target):
    """A Ring of Spell Storing: /use it store <spell> [level N] puts one of your spells in (your slot), or /use it
    <spell> casts one it holds."""
    from . import combat as C
    from .data import spells as S
    ch = state.character
    spells = _ring_spells(ch, name)
    if not what:
        kept = ", ".join(f"{titled(s[0])} (level {s[1]})" for s in spells) or "nothing yet"
        return [info(f"💍 The ring holds {kept} ({sum(s[1] for s in spells)} of 5 levels). Store one of yours: /use "
                     f"{name} store <spell> level <N>. Cast one: /use {name} <spell> at <target>.")]
    if not what.startswith("store "):
        spell = S.find(" ".join(w for w in what.split() if not w.isdigit() and w != "level"))
        if not spell:
            return [error(f"No spell called '{what}'.")]
        return C.cast_spell(state, dice, spell, [target] if target else None, stored=name)
    words = what[6:].split()
    level = next((int(w) for w in words if w.isdigit()), None)
    spell = S.find(" ".join(w for w in words if not w.isdigit() and w != "level"))
    if not spell or spell not in ch.spells:
        return [error(f"You don't know a spell called '{' '.join(words)}'.")]
    sp = S.SPELLS[spell]
    level = level or sp["level"]
    if not 1 <= sp["level"] <= level <= 5:
        return [error("The ring holds spells of level 1 to 5 (a cantrip can't go in).")]
    if ch.slots_left(level) <= 0:
        return [error(f"You have no level {level} spell slot left.")]
    if sum(s[1] for s in spells) + level > 5:
        return [error(f"The ring has room for {5 - sum(s[1] for s in spells)} more levels.")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    ch.slots_used[level - 1] += 1
    _keep(ch, name, spells + [[spell, level, ch.spell_dc, sum(v for _, v in ch.spell_attack_parts())]])
    return [info(f"💍 You cast {titled(spell)} into the ring (a level {level} slot): it waits there for you.",
                 f"PC stores {spell} (level {level}) in their ring of spell storing")]


def _rod(state, dice, name, key, data, what, target):
    """A Rod of Absorption: /use it shows its energy; /use it <spell> [level N] casts with that energy as the slot."""
    from . import combat as C
    from .data import spells as S
    ch = state.character
    if not what:
        return [info(f"✨ The rod holds {rod_energy(ch, name, dice)} levels of spell energy (it has drunk "
                     f"{ch.choices.get(f'absorbed: {name}', 0)} of its 50). Cast with it: /use {name} <spell> level "
                     "<N>.")]
    level = next((int(w) for w in what.split() if w.isdigit()), None)
    spell = S.find(" ".join(w for w in what.split() if not w.isdigit() and w != "level"))
    if not spell:
        return [error(f"No spell called '{what}'.")]
    rod_energy(ch, name, dice)
    return C.cast_spell(state, dice, spell, [target] if target else None, level, stored=name)


def absorb(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event] | None:
    """A Rod of Absorption soaks up a monster's spell aimed only at you (your reaction, if you say so). The events
    if it did, else None."""
    from . import rules
    from .data import spells as S
    ch, enc = state.character, state.encounter
    rod = next((n for n in ch.attuned if _key(n) == "rod of absorption"), None) if free_hand(state) else None
    # (SRD 5.2.1: while holding it, attuned; off your turn it's in hand only with a hand free for it)
    if not sp.get("spell") or sp.get("area") or enc.reaction_used or rules.cannot_act(ch.conditions):
        return None
    if not any(sp.get(k) for k in ("save", "auto", "spell_attack", "condition")) or sp.get("half"):
        return None  # (not at the hero: Invisibility, Misty Step; or an area)
    if not rod:  # (a Staff of the Magi does it too)
        return staffs.magi_absorb(state, dice, m, sp)
    found = S.find(sp["name"])
    level = S.SPELLS[found]["level"] if found else 1
    drunk = int(ch.choices.get(f"absorbed: {rod}", 0))
    if drunk + level > 50:
        return None
    if actions.choose("✨ Rod of Absorption", f"{m.name} casts {sp['name']} at you. Use your reaction to absorb "
                      "it into the rod?", ["Absorb it", "Let it come"], 0) != 0:
        return None
    enc.reaction_used = True
    sp["ready"] = False  # (the casting is spent: it counts as used)
    m.used.append(sp["name"])
    ch.choices[f"absorbed: {rod}"] = drunk + level
    ch.choices[f"energy: {rod}"] = rod_energy(ch, rod, dice) + level
    return [Event("combat", f"[#e0af68]{m.name} casts {sp['name']}...[/] ✨ your rod drinks it in! ({level} "
                            f"level{'s' if level != 1 else ''} stored, {ch.choices[f'energy: {rod}']} in all)",
                  f"PC's rod of absorption absorbs {m.name}'s {sp['name']} (reaction): no effect")]


# ── A Wand of Wonder ────────────────────────────────────────────────────────

WONDER = [False]  # (casting one of its spells: the wand's own roll chose it)
_WONDER_SPELLS = ["darkness", "darkness", "faerie fire", "faerie fire", "fireball", "fireball", "slow", "slow",
                  "stinking cloud", "stinking cloud"]


def _wonder(state, dice, name, key, data, what, target):
    """A Wand of Wonder: a charge, and the d100 decides what happens."""
    from . import combat as C
    enc = state.encounter
    err = _no_charges(state, name)
    if err:
        return [error(err)]
    r = dice.roll("1d100")
    n = r.total
    roll = Event("roll", f"🎲 Wand of Wonder · {r.detail()}")
    spell = None
    if n <= 20:
        pick = dice.roll("1d10")
        spell = _WONDER_SPELLS[pick.total - 1]
    elif 26 <= n <= 30:
        spell = "gust of wind"
    elif 46 <= n <= 50:
        spell = "lightning bolt"
    elif 83 <= n <= 87:
        spell = "invisibility"
    if spell:
        WONDER[0] = True
        try:
            out = C.cast_spell(state, dice, spell, [target] if target and spell != "invisibility" else
                               (["me"] if spell == "invisibility" else None), device=name)
        finally:
            WONDER[0] = False
        if out and out[0].kind == "error":  # (nothing in its way, or no fight: the charge still goes)
            err2 = _spend(state, "action")
            if err2:
                return [error(err2)]
            return [roll, info(f"✨ The wand casts {titled(spell)}, at the spot you chose.",
                               f"Wand of Wonder casts {spell} (DC 15) at the chosen point: the GM plays out what "
                               "it does there")] + _charge(state, dice, name)
        return [roll] + out
    err = _spend(state, "action")
    if err:
        return [error(err)]
    events = [roll]
    foes = enc.active_enemies() if enc else []
    t = _foe(state, target) if enc else None
    t = t if isinstance(t, Combatant) else (foes[0] if foes else None)
    if 21 <= n <= 25:
        events.append(info("😮 Nothing happens... and you're stunned, sure something awesome just happened.",
                           "Wand of Wonder: PC is stunned until the start of their next turn"))
        events += actions.set_condition(state, "stunned", True, rounds=1)
    elif 31 <= n <= 35:
        hurt = dice.roll("1d6")
        events.append(Event("roll", f"   Nothing happens out there... the magic bites you instead · {hurt.detail()} "
                                    "psychic"))
        events += actions.damage_player(state, dice, hurt.total, "psychic")
    elif 51 <= n <= 55:
        events.append(info("✨ The creature nearest the spot swells to twice its size (Enlarge).",
                           "Wand of Wonder: the creature closest to the point is Enlarged (Enlarge/Reduce); if it "
                           "can't be, the PC is"))
    elif 56 <= n <= 60:
        beast = ["rhinoceros", "elephant", "rat", "rat"][dice.roll("1d4").total - 1]
        events.append(info(f"✨ A {beast} pops into being, and it's nobody's friend.",
                           f"Wand of Wonder: a {beast} appears near the point for an hour, NOT under the PC's "
                           "control: it acts as it normally would"))
    elif 69 <= n <= 72:
        _put_on(state, "reduce", 1, name)
        events.append(info("✨ Nothing happens out there... and you shrink a size, for a minute.",
                           "Wand of Wonder: PC is Reduced for 1 minute"))
    elif 78 <= n <= 82 and enc:
        events.append(Event("combat", "🌈 A burst of shimmering light bursts out from you!", "Wand of Wonder: "
                                                                                           "blinding burst"))
        events += _save_or(state, dice, enc.active_enemies() + enc.active_allies(), "CON", 15, "blinded", 10, key)
    elif 88 <= n <= 92 and t:
        gems = dice.roll("1d4").total * 10
        line = [t] + [m for m in enc.active_enemies() + enc.active_allies() if m is not t and m.range == t.range]
        each = gems // len(line)  # (the damage is split among everyone in the line)
        events.append(Event("combat", f"💎 {gems} tiny gems shoot from the wand at {t.name}!" + (
            f" They pelt everyone in the line: {each} each." if len(line) > 1 else ""),
            f"Wand of Wonder: {gems} 1 gp gems, split among {len(line)} (PC keeps none)"))
        for m in line:
            events += C.damage_ally(state, dice, m, each, "bludgeoning") if m.ally else \
                C.damage_monster(state, dice, m, {"bludgeoning": each})
    elif 93 <= n <= 97 and t:
        form = ["black bear", "giant wasp", "frog", "frog"][dice.roll("1d4").total - 1]
        ev, ok = C._monster_save(dice, t, "WIS", 15, magic=True)
        events.append(ev)
        if not ok:
            C.turn_into(t, form, "polymorph")
            events.append(Event("combat", f"   🐸 {t.name} becomes a {form}!", f"{t.name} polymorphed into a {form}"))
    elif n >= 98 and t:
        ev, ok = C._monster_save(dice, t, "CON", 15, magic=True)
        events.append(ev)
        if not ok and C._add_condition(t, "restrained"):
            t.save_ends["restrained"] = ["CON", 15, key]
            events.append(Event("combat", f"   [#e0af68]{t.name} begins to turn to stone: restrained.[/]",
                                f"{t.name} restrained, turning to stone (CON 15 at the end of its next turn: a "
                                "failure petrifies it)"))
    else:
        what_ = {36: "heavy rain falls around the spot for a minute", 41: "600 huge butterflies fill the air there "
                 "for 10 minutes, hiding everything", 61: "grass shoots up ten times its height around the spot",
                 65: "an object near the spot vanishes into the Ethereal Plane", 73: "leaves sprout from the "
                 "creature nearest the spot", 78: "a harmless burst of shimmering light flashes around you",
                 88: "a spray of tiny gems scatters over the ground (1 gp each, worthless to gather)",
                 93: "a ripple of magic finds no creature to change and fades"}
        text = next(v for k, v in sorted(what_.items(), reverse=True) if n >= k) if n >= 36 else "nothing much"
        events.append(info(f"✨ The wand sputters: {text}.", f"Wand of Wonder ({n}): {text}"))
    return events + _charge(state, dice, name) + (C._check_end(state) if enc else [])


_POWERS.update({"store": _store, "rod": _rod, "wonder": _wonder})


from . import finale, oddities, staffs  # (last: they use the helpers above)

_POWERS.update(oddities.POWERS)
_POWERS.update(staffs.POWERS)
_POWERS.update(finale.POWERS)

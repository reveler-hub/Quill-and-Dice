"""Magic items that call creatures (SRD 5.2.1, CC BY 4.0): the elemental bowl, brazier, censer and stone, Elemental
Gems, Figurines of Wondrous Power, the Horn of Valhalla, the Efreeti Bottle, the Ring of Djinni Summoning, the Bag of
Tricks and the Iron Flask. The creatures join the hero like a summoning spell's (combat.summon_item), and go when
their time is up. The items themselves are in data/items.ITEMS (their "summon")."""

from __future__ import annotations

from . import actions
from .data import items as I
from .data import monsters as M
from .dice import Dice
from .events import Event, error, info
from .rules import titled
from .state import GameState

DAY = 24 * 60


def _spend(state: GameState, kind: str = "action") -> str | None:
    return actions.spend(state, kind) if state.encounter else None


def _resting(state: GameState, name: str) -> str | None:
    """Why the item is still resting (a figurine's days, a horn's week), or None."""
    back = int(state.character.choices.get(f"rest: {name}", 0))
    if state.clock >= back:
        return None
    left = back - state.clock
    when = f"{round(left / DAY)} day{'s' if left >= 1.5 * DAY else ''}" if left >= DAY else \
        f"{max(1, round(left / 60))} hour{'s' if left >= 90 else ''}"
    return f"The {titled(name)} needs to rest: about {when} more."


def _arrive(state: GameState, key: str, kind: str, count: int, minutes: int, text: str) -> list[Event]:
    from . import combat as C
    names = C.summon_item(state, key, kind, count, minutes)
    who = ", ".join(names)
    lasts = f"{minutes // 60} hour{'s' if minutes >= 120 else ''}" if minutes >= 60 else f"{minutes} minutes"
    fight = " It fights at your side, acting right after you." if count == 1 else \
        " They fight at your side, acting right after you."
    return [info(f"{text} [b]{who}[/b] obey{'s' if count == 1 else ''} you for {lasts}.{fight}",
                 f"PC calls {who} ({key}): allies that obey the PC for {lasts}, acting right after them")]


def _hostile(state: GameState, dice: Dice, kind: str, count: int, text: str, gm: str) -> list[Event]:
    """The creatures turn on the hero (a Horn of Valhalla blown without its need, an angry efreeti)."""
    from . import combat as C
    return [Event("combat", f"[#f7768e]{text}[/]", gm)] + C.start_combat(state, dice, [{"kind": kind,
                                                                                        "count": count}])


def use(state, dice, name, key, data, what, target):
    """/use one of the summoning items."""
    ch = state.character
    choice = (I.find(name) or ("", None))[1]
    kind, count, minutes = data["summon"]
    if key in ("elemental gem", "figurine of wondrous power", "horn of valhalla", "bag of tricks") and not choice:
        return [error(f"Which kind of {name} is it? The GM names it when it's found (for example \"{key} "
                      f"({I.kinds_of(key)[0]})\").")]
    err = _resting(state, name)
    if err:
        return [error(err)]
    if data.get("daily") and ch.charges_left(key, "summon") < 1:
        return [error(f"The {titled(name)} has been used today: again after the next dawn (a long rest).")]
    if key == "bag of tricks" and ch.charges_left(name) < 1:
        return [error("The bag is empty until dawn (a long rest): three fuzzy balls a day.")]
    if key == "efreeti bottle":
        return _efreeti(state, dice, name, key)
    err = _spend(state)
    if err:
        return [error(err)]
    if data.get("daily"):
        ch.charges[f"{key}: summon"] = 0
        return _arrive(state, key, kind, 1, minutes, f"✨ The {titled(name)} stirs:")
    if key == "elemental gem":
        ch.remove_item(name)
        ch.add_item(f"{choice} (gem)")
        return _arrive(state, key, data["kind_summon"][choice], 1, minutes, "💎 The gem cracks, and power pours out:")
    if key == "figurine of wondrous power":
        kind, count, minutes, days = data["kind_summon"][choice]
        if choice == "goat of traveling":  # (24 charges, an hour each, used as you like; a week's rest at 0)
            left = int(ch.choices.get(f"goat hours: {name}", 24))  # (not a dawn pool)
            want = next((int(w) for w in what.split() if w.isdigit()), left)
            if not 1 <= want <= left:
                return [error(f"The goat has {left} hour{'s' if left > 1 else ''} of travel left: /use it with a "
                              "number of hours from 1 to that.")]
            minutes = want * 60
            ch.choices[f"goat hours: {name}"] = left - want
            if left == want:
                ch.choices.pop(f"goat hours: {name}")
                ch.choices[f"rest: {name}"] = state.clock + minutes + days * DAY
            return _arrive(state, key, kind, count, minutes, "🗿 You throw the figurine and it swells into life:") + [
                info(f"   [dim]{left - want} hour{'s' if left - want != 1 else ''} of travel left in it" + (
                    "." if left > want else ": then it rests for 7 days.") + "[/dim]")]
        if choice == "golden lions":  # (a pair: use one or both; each rests a week after)
            ready = [i for i in (1, 2) if state.clock >= int(ch.choices.get(f"rest: {name} {i}", 0))]
            want = next((int(w) for w in what.split() if w.isdigit()), len(ready))
            if not ready:
                return [error("The golden lions both need to rest: each was used in the last 7 days.")]
            if not 1 <= want <= len(ready):
                return [error("Only one of the lions is ready (the other needs to rest): /use it 1." if len(ready) == 1
                              else "There are two lions: /use it 1 for one, or 2 for both.")]
            for i in ready[:want]:
                ch.choices[f"rest: {name} {i}"] = state.clock + minutes + days * DAY
            return _arrive(state, key, kind, want, minutes, "🗿 You throw the figurine and it swells into life:")
        ch.choices[f"rest: {name}"] = state.clock + minutes + days * DAY
        events = _arrive(state, key, kind, count, minutes, "🗿 You throw the figurine and it swells into life:")
        if choice == "obsidian steed" and dice.roll("1d10").total == 1:
            events.append(info("", "Obsidian Steed: this time it ignores the PC's orders (10%). It fights only to "
                                   "defend itself; if the PC mounts it, both are carried off to Hades"))
        return events
    if key == "horn of valhalla":
        count, need, skill = I.VALHALLA[choice]
        ch.choices[f"rest: {name}"] = state.clock + 7 * DAY
        if skill and not _meets(ch, skill):
            return _hostile(state, dice, kind, count, f"📯 Warrior spirits answer the horn... and see no warrior "
                                                      f"in you: {count} Berserkers turn on you!",
                            f"Horn of Valhalla ({choice}) blown without its need ({need}): {count} hostile "
                            "berserker spirits (immune to charmed and frightened)")
        return _arrive(state, key, kind, count, minutes, "📯 The horn's call echoes, and warrior spirits answer:")
    if key == "ring of djinni summoning":  # (it stays while you concentrate, an hour at most)
        from . import actions
        ch.choices[f"rest: {name}"] = state.clock + minutes + data["rest_hours"] * 60
        dropped = actions.drop_concentration(state)
        events = _arrive(state, key, kind, 1, minutes, "💨 A whirl of wind, and your djinni bows:")
        ch.concentration = key
        actions.start_spell_timer(state, minutes)
        return dropped + events + [info("   [dim]It stays while you keep your concentration (taking damage can "
                                        "break it), an hour at most.[/dim]")]
    if key == "bag of tricks":
        r = dice.roll("1d8")
        beast = data["kind_summon"][choice][r.total - 1]
        ch.charges[name] = ch.charges_left(name) - 1
        return [Event("roll", f"🎲 {r.detail()}")] + _arrive(
            state, key, beast, 1, minutes, "👜 You pull out a fuzzy ball and throw it: it becomes a beast!")
    return None


def _meets(ch, skill: str) -> bool:
    """A Horn of Valhalla's need: skill with all simple or martial weapons, or training in medium armor."""
    from .data import classes as CL
    data = CL.CLASSES.get(ch.cls, {})
    if skill == "medium":
        return "medium" in ch.armor_training
    return skill in data.get("weapons", []) or (skill == "simple" and "martial" in data.get("weapons", []))


def _efreeti(state: GameState, dice: Dice, name: str, key: str) -> list[Event]:
    """An Efreeti Bottle: the first opening decides (1: it attacks; 2-9: it serves for an hour, three times; 10: a
    Wish), then it keeps to that."""
    ch = state.character
    mood = ch.choices.get(f"efreeti: {name}", "")
    err = _spend(state)
    if err:
        return [error(err)]
    events = [info("🍶 You pull the stopper: thick smoke billows out, and with a flash of harmless fire an efreeti "
                   "towers over you.", "PC opens the efreeti bottle")]
    if not mood:
        r = dice.roll("1d10")
        mood = "angry" if r.total == 1 else "wish" if r.total == 10 else "serves 0"
        events.append(Event("roll", f"   🎲 {r.detail()}"))
    if mood == "angry":
        ch.remove_item(name)
        return events + _hostile(state, dice, "efreeti", 1, "It roars with rage and attacks you! (After 5 rounds it "
                                 "vanishes, and the bottle is empty.)", "Efreeti Bottle: the efreeti attacks the PC; "
                                 "after 5 rounds of fighting it disappears and the bottle loses its magic")
    if mood == "wish":
        ch.remove_item(name)
        return events + [info("   \"I grant you one wish, mortal.\" It will cast Wish once for you, within the hour.",
                              "Efreeti Bottle: the efreeti casts Wish once for the PC (the GM plays it), then "
                              "vanishes and the bottle loses its magic")]
    times = int(mood.split()[1]) + 1
    if times > 3:
        ch.remove_item(name)
        return events + [info("   It laughs, and is gone for good: the bottle is just a bottle now.",
                              "Efreeti Bottle: opened a fourth time, the efreeti escapes; the bottle loses its magic")]
    ch.choices[f"efreeti: {name}"] = f"serves {times}"
    ch.choices[f"rest: {name}"] = state.clock + DAY
    return events + _arrive(state, key, "efreeti", 1, 60, f"   \"Command me.\" ({times} of 3 times)")


def flask(state, dice, name, key, data, what, target):
    """An Iron Flask: trap a creature from another plane (DC 17 Wisdom), or let one out to serve you for an hour."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    inside = ch.choices.get(f"flask: {name}", "")
    if inside and not target:
        err = _spend(state)
        if err:
            return [error(err)]
        ch.choices.pop(f"flask: {name}")
        return _arrive(state, key, inside, 1, 60, "⚱ You unstopper the flask and it pours out:")
    if inside:
        return [error(f"The flask already holds a {M.MONSTERS[inside]['name']}: let it out first (/use {name}).")]
    if not enc:
        return [error("Aim the flask at a creature in a fight (/use iron flask at <target>), or tell the GM.")]
    t = C._target(state, target)
    if isinstance(t, Event):
        return [t]
    if t.ctype not in ("celestial", "elemental", "fey", "fiend") or t.kind not in M.MONSTERS:
        return [error(f"{t.name} belongs to this world: the flask only takes creatures from other planes.")]
    err = _spend(state)
    if err:
        return [error(err)]
    events = [Event("combat", f"⚱ You unstopper the flask and point it at {t.name}...", f"PC aims the iron flask at "
                                                                                       f"{t.name}")]
    ev, ok = C._monster_save(dice, t, "WIS", 17, magic=True)
    events.append(ev)
    if ok:
        return events + [info(f"   {t.name} resists the pull.")]
    t.status = "banished"
    ch.choices[f"flask: {name}"] = t.kind
    return events + [Event("combat", f"   [#9ece6a]{t.name} is sucked into the flask, and you stopper it![/]",
                           f"{t.name} is trapped in the iron flask")] + C._check_end(state)

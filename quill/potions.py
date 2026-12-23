"""Magic potions and oils (SRD 5.2.1, CC BY 4.0): drinking one (a bonus action) or rubbing one on (minutes,
so not in a fight), and the effects they leave on the hero until the game clock passes their end. The potions
themselves are in data/items.POTIONS; Potions of Healing heal through actions.use_item."""

from __future__ import annotations

from . import actions
from .data import equipment as E
from .data import items as I
from .dice import Dice
from .events import Event, error, info
from .rules import titled
from .state import GameState

# Which potion gives each effect, to name it when it wears off.
_GIVEN_BY = {d["effect"]: k for k, d in I.POTIONS.items() if d.get("effect")}


def _sharpenable(ch) -> list[str]:
    """Weapons an Oil of Sharpness can coat: plain melee ones that slash or pierce, the readied one first."""
    out = []
    for it in ch.inventory:
        w = E.weapon(it.name)
        if w and not w["magic"] and "ranged" not in w["props"] and w["type"] in ("slashing", "piercing"):
            out.append(it.name)
    return sorted(out, key=lambda n: n != ch.weapon)


def _plain_ammo(ch) -> list[str]:
    """Plain ammunition an Oil of Sharpness can coat (20 pieces of it)."""
    return [it.name for it in ch.inventory if it.name in I.AMMO]


def drink(state: GameState, dice: Dice, name: str, on: str = "") -> list[Event]:
    """Drink a magic potion or rub on an oil (actions.use_item sends them here). on: what an Oil of Sharpness
    coats ("arrows", "longsword"), if the player said."""
    ch, enc = state.character, state.encounter
    item = ch.find_item(name)
    key, choice = I.find_potion(item.name)
    data = I.POTIONS[key]
    oil = data.get("oil")
    if key == "oil of slipperiness" and enc:
        return [error("Rubbing the oil on takes 10 minutes. In a fight you can pour it out as a patch of grease "
                      "instead: tell the GM where (\"I pour the oil under the ogre\").")]
    if oil and enc:
        return [error(f"Rubbing on the {item.name} takes {oil} minute{'s' if oil > 1 else ''}: not in the middle "
                      "of a fight.")]
    blade = None
    if key == "oil of sharpness":
        blades = _sharpenable(ch)[:1] + _plain_ammo(ch)
        if not blades:
            return [error("Oil of Sharpness only works on a plain (not magic) melee weapon that slashes or pierces, "
                          "or on plain ammunition (up to 20 pieces), and you have none.")]
        blade = blades[0]
        said = on.lower().strip()
        ammo_words = ("arrow", "bolt", "bullet", "ammunition", "ammo")
        named = [b for b in _sharpenable(ch) + _plain_ammo(ch)
                 if said and (said in b or b in said or (said.rstrip("s") in ammo_words and b in I.AMMO))]
        if said and not named:
            return [error(f"Oil of Sharpness can't coat '{on}': it works on "
                          f"{', '.join(_sharpenable(ch) + _plain_ammo(ch))}.")]
        if named:
            blade = named[0]
        elif len(blades) > 1:
            blade = blades[actions.choose("🧪 Oil of Sharpness", "What do you coat with the oil? It becomes +3.",
                                          [f"Your {b}" + (" (20 of them)" if b in I.AMMO else "") for b in blades],
                                          default=0)]
    if enc:
        err = actions.spend(state, "bonus")
        if err:
            return [error(err)]
    ch.remove_item(item.name)
    how = " [dim](bonus action)[/dim]" if enc else ""
    if oil:
        state.advance(oil)
        events = [Event("info", f"🧪 You rub on the [b]{titled(item.name)}[/b] ({oil} minute{'s' if oil > 1 else ''}).",
                        f"PC applies {item.name}")]
    else:
        events = [Event("info", f"🧪 You drink the [b]{titled(item.name)}[/b]{how}.", f"PC drinks {item.name}")]

    if key == "elixir of health":
        cured = [c for c in ("blinded", "deafened", "paralyzed") if c in ch.conditions]
        for c in cured:
            events += actions.set_condition(state, c, False)
        if "poisoned" in ch.conditions or ch.sickness:
            events += actions.cure_poison(state)
        elif not cured:
            events.append(info("   You feel clean and well: there was nothing for it to cure.",
                               "Elixir of Health: nothing to cure"))
    elif key == "oil of sharpness":
        held = ch.weapon == blade
        n = min(20, ch.find_item(blade).qty) if blade in I.AMMO else 1
        ch.remove_item(blade, n)
        sharp = ch.add_item(f"{E.split_magic(blade)[0]} +3", n).name
        if held:
            ch.weapon = sharp
        if blade in I.AMMO:
            events.append(info(f"   ✨ The oil seeps into the ammunition: {n} of your {blade} are [b]{sharp}[/b] now.",
                               f"{n} of the PC's {blade} are now {sharp} (Oil of Sharpness)"))
        else:
            events.append(info(f"   ✨ The oil seeps into your {blade}: it's a [b]{sharp}[/b] now.",
                               f"PC's {blade} is now a {sharp} (Oil of Sharpness)"))
    elif key == "philter of love":
        events.append(info("   A warm, giddy feeling rises: the next creature you see in the next 10 minutes will "
                           "charm you, for an hour.", "Philter of Love: the next creature the PC sees within 10 "
                           "minutes charms them for 1 hour (set the Charmed condition then, minutes 60)"))
    elif key == "potion of animal friendship":
        events.append(info("   You can talk beasts round: up to three you can see within 30 feet make a DC 13 WIS "
                           "save or are charmed by you for 24 hours.", "Potion of Animal Friendship: PC casts "
                           "Animal Friendship (level 3): up to 3 beasts within 30 ft make a DC 13 WIS save or are "
                           "Charmed by the PC for 24 hours (ends if the PC or allies hurt them)"))
    elif key == "potion of longevity":
        drunk = int(ch.choices.get("potion of longevity", 0))
        ch.choices["potion of longevity"] = drunk + 1
        years = dice.roll("1d6+6")
        older = drunk and dice.roll("1d100").total <= 10 * drunk  # (10% more chance each time after the first)
        events.append(Event("roll", f"   🎲 {years.detail()} years · " + (
            f"[#f7768e]it goes wrong: you grow {years.total} years [b]older[/b].[/]" if older else
            f"you grow {years.total} years younger (never under 13)."),
            f"Potion of Longevity: PC ages {years.total} years" if older else
            f"Potion of Longevity: PC grows {years.total} years younger (minimum age 13)"))
    elif key == "potion of poison":
        r = dice.roll("4d6")
        events.append(Event("roll", f"   [#f7768e]It's poison![/] 🎲 {r.detail()} poison", "It was a Potion of Poison"))
        events += actions.damage_player(state, dice, r.total, "poison")
        if ch.hp > 0:
            save, ok = actions.saving_throw(state, dice, "CON", 13, vs_condition="poisoned", why="the poison")
            events += save
            if ok is False:
                events += actions.set_condition(state, "poisoned", True, minutes=60)
    elif key == "potion of heroism":
        events += actions.gain_temp_hp(state, 10, "Potion of Heroism")
        ch.choices["heroism hp"] = 1  # (its temporary HP last the hour)
    elif key == "potion of vitality":
        if ch.exhaustion:
            events.append(info(f"   Your weariness lifts: {ch.exhaustion} exhaustion level"
                               f"{'s' if ch.exhaustion > 1 else ''} gone.", "PC's exhaustion is gone"))
            ch.exhaustion = 0
        if "poisoned" in ch.conditions or ch.sickness:
            events += actions.cure_poison(state)
    elif key == "oil of slipperiness":
        for c in ("paralyzed", "restrained"):
            if c in ch.conditions:
                events += actions.set_condition(state, c, False)

    effect = data.get("effect")
    if not effect:
        return events
    kinds = data.get("choices")
    if kinds and not choice:  # (named without its kind: roll it, as the rules' tables do)
        choice = kinds[dice.roll(f"1d{len(kinds)}").total - 1]
    if effect == "giant strength" and ch.abilities["STR"] >= I.GIANT_POTIONS[choice][0]:
        return events + [info(f"   Nothing happens: your Strength is already {ch.abilities['STR']}.",
                              "Potion of Giant Strength: no effect (PC's Strength is already as high)")]
    minutes = data["minutes"]
    if isinstance(minutes, str):  # ("1d4*60": hours)
        hours = dice.roll(minutes.split("*")[0])
        minutes = hours.total * 60
        events.append(Event("roll", f"   🎲 {hours.detail()} hour{'s' if hours.total > 1 else ''}"))
    named = f"{effect} ({choice})" if choice else effect
    ch.potions[named] = state.clock + minutes
    ch.choices.pop(f"effect from: {named}", None)  # (a potion's now, not an item's)
    if effect == "invisibility":
        if "invisible" not in ch.conditions:
            ch.conditions.append("invisible")
        ch.hide_invisible = False
    if effect == "haste" and enc and enc.is_player_turn and not enc.action_used:
        enc.haste_action = True
    text = I.describe_potion(f"{key} ({choice})" if choice else key).replace("for 1d4 hours", f"for {_lasts(minutes)}")
    events.append(info(f"   {_effect_line(effect, text)}", f"PC is under {named} from a potion: "
                       f"{I.potion_effect_text(named)} ({_lasts(minutes)})"))
    return events


def _effect_line(effect: str, text: str) -> str:
    """What the potion now does, for the player: its description without the 'Drink it to'."""
    for lead in ("Drink it to ", "Drink it and ", "Drink it for ", "Rub it on (10 minutes) and "):
        if text.startswith(lead):
            text = text[len(lead):]
            break
    if effect == "haste":
        text = "a minute of Haste: +2 AC, Advantage on Dexterity saves and an extra action each turn."
    if effect == "freedom of movement":
        text = "nothing can Paralyze or Restrain you for 8 hours, and difficult terrain doesn't slow you."
    return "✨ " + text[0].upper() + text[1:]


def _lasts(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h} hour{'s' if h > 1 else ''}" if h and not m else f"{minutes} minute{'s' if minutes > 1 else ''}"


def expire_potions(state: GameState) -> list[Event]:
    """End potion effects whose time is up (by the game clock: in a fight a one-minute potion lasts the fight)."""
    ch = state.character
    events = []
    for effect, until in list(ch.potions.items()):
        if state.clock < until:
            continue
        del ch.potions[effect]
        base = effect.split(" (")[0]
        item = ch.choices.pop(f"effect from: {effect}", None)  # (switched on with a magic item)
        gm = f"PC's {effect} (from {'the ' + item if item else 'a potion'}) has worn off"
        unseen = base in ("cloak of invisibility", "ring of invisibility") or (base == "invisibility" and item)
        if unseen and "invisible" in ch.conditions and not ch.hide_invisible and "invisibility" not in ch.potions \
                and ch.concentration not in ("invisibility", "greater invisibility"):
            ch.conditions.remove("invisible")
            ch.condition_timers.pop("invisible", None)
        if base == "boots of speed":
            ch.choices["boots of speed used"] = 10
            ch.choices.pop("boots of speed on", None)
        if base == "fly" and item and I.find(item) and I.find(item)[0] == "wings of flying":
            ch.choices.pop("wings rest", None)
        if base in ("candle", "feather whip") and item:  # (burned down; the whip gone with its token)
            ch.remove_item(item)
            ch.attuned = [a for a in ch.attuned if a != item]
            if base == "candle":
                ch.choices.pop("candle minutes", None)
            events.append(info(f"[#bb9af7]Your {item} " + ("burns down to nothing." if base == "candle" else
                                                            "whip fades away, and the token with it.") + "[/]",
                               f"PC's {item} is used up"))
            continue
        if item:
            soft = base == "fly" and I.find(item) and I.find(item)[0] == "winged boots"
            events.append(info(f"[#bb9af7]Your {item}'s magic fades" + (
                ": you float gently down." if soft else ".") + "[/]",
                gm + ("; they float down 30 ft a round" if soft else "; if they're in the air, they fall"
                      if base == "fly" else "")))
            continue
        if base == "invisibility" and "invisible" in ch.conditions and not ch.hide_invisible \
                and ch.concentration not in ("invisibility", "greater invisibility"):
            ch.conditions.remove("invisible")
            ch.condition_timers.pop("invisible", None)
        if base == "fly":
            gm += "; if they're in the air, they fall"
        if base == "bless" and ch.choices.pop("heroism hp", None) and 0 < ch.temp_hp <= 10:
            ch.temp_hp = 0  # (what's left of the potion's 10; more than that came from something else)
            gm += "; its temporary HP are gone"
        events.append(info(f"[#bb9af7]Your {titled(_GIVEN_BY.get(base, base))} wears off.[/]", gm))
    return events


def end_gaseous(state: GameState) -> list[Event]:
    """A Potion of Gaseous Form ended early (a bonus action in a fight): solid again."""
    ch = state.character
    if state.encounter:
        err = actions.spend(state, "bonus")
        if err:
            return [error(err)]
    ch.potions.pop("gaseous form", None)
    return [info("🌫️ You pull the mist back together and stand solid again.",
                 "PC ends their Potion of Gaseous Form early (a bonus action): solid again")]

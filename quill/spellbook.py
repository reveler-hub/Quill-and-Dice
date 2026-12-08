"""How many spells a caster knows (2024 class tables), and learning new ones.

The app keeps one list of spells per hero. For wizards it's the spellbook (everything in it can be cast);
for clerics and rangers it's their prepared spells, which they can swap after a long rest. Spells from a
species, feat or Divine Domain don't count against the limits.
"""

from __future__ import annotations

from . import actions
from .data import classes as C
from .data import equipment as E
from .data import origins as O
from .data import spells as S
from .events import Event, error, info
from .rules import titled
from .state import GameState

# Prepared spells by class level (2024 class tables). Wizards keep a spellbook: 6 spells, +2 a level.
PREPARED = {
    "cleric": [4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22],
    "ranger": [2, 3, 4, 5, 6, 6, 7, 7, 9, 9, 10, 10, 11, 11, 12, 12, 14, 14, 15, 15],
    "paladin": [2, 3, 4, 5, 6, 6, 7, 7, 9, 9, 10, 10, 11, 11, 12, 12, 14, 14, 15, 15],
    "sorcerer": [2, 4, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22],
    "warlock": [2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 11, 11, 12, 12, 13, 13, 14, 14, 15, 15],
    "bard": [4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22],
    "druid": [4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22],
}
CANTRIPS = {"wizard": (3, 4, 5), "cleric": (3, 4, 5), "sorcerer": (4, 5, 6),
            "druid": (2, 3, 4), "bard": (2, 3, 4), "warlock": (2, 3, 4)}  # at levels 1-3, 4-9, 10+ (a Magician druid knows one more)
SWAP_ON_LEVEL = ("sorcerer", "bard", "warlock")  # swap one spell on gaining a level, not after every long rest
# Subclass spells (a Divine Domain, an Oath...): always prepared, on top of the limit, by class level
DOMAIN = {"life": {3: ["aid", "bless", "cure wounds", "lesser restoration"], 5: ["mass healing word"]},
          "devotion": {3: ["protection from evil and good", "shield of faith"], 5: ["aid", "zone of truth"],
                       9: ["dispel magic"]},
          "draconic": {3: ["alter self", "chromatic orb", "command", "dragon's breath"], 5: ["fly"]},
          "lore": {6: ["shield", "guiding bolt"]},
          "fiend": {3: ["burning hands", "command", "scorching ray", "suggestion"], 5: ["fireball"]}}  # (College of Lore's Magical Discoveries: two from other lists)
# Class spells that are always prepared (Paladin's Smite: Divine Smite from level 2)
ALWAYS = {"paladin": {2: ["divine smite"]}, "druid": {1: ["speak with animals"]}}  # (Druidic)


def _always(ch) -> list[str]:
    """This hero's always-prepared spells (subclass and class) at their level."""
    tables = [DOMAIN.get(ch.subclass or "", {}), ALWAYS.get(ch.cls, {})]
    if ch.subclass == "land":  # Circle of the Land: the spells of the land chosen at the last long rest
        tables.append(C.LAND_SPELLS.get(ch.land, {}))
    tables.append({1: [C.INVOCATION_SPELLS[i] for i in ch.invocations if i in C.INVOCATION_SPELLS]})
    return [s for t in tables for lvl, spells in t.items() if ch.level >= lvl for s in spells if s in S.SPELLS]


def max_level(ch) -> int:
    """The highest spell level this hero has slots for."""
    return max((i + 1 for i, n in enumerate(ch.slots_max) if n), default=0)


def granted(ch) -> set[str]:
    """Spells that come from somewhere other than the class's choices (don't count against the limits)."""
    out = set()
    for f in ch.feats:
        if f.startswith("magic initiate"):
            g = O.MAGIC_INITIATE[f.split("(")[1].rstrip(")")]
            out |= set(g["cantrips"]) | {g["spell"]}
    out |= set(ch.species_spells)
    out |= set(ch.copied_spells)  # a wizard's copied spells are on top of the two a level
    out |= set(_always(ch))
    return out


def allowance(ch) -> tuple[int, int]:
    """(cantrips, levelled spells) this hero should know."""
    lvl = ch.level
    tiers = CANTRIPS.get(ch.cls)
    cantrips = tiers[0 if lvl < 4 else 1 if lvl < 10 else 2] if tiers else 0
    if ch.cls == "druid" and C.CLASSES["druid"].get("primal_order") == "magician":
        cantrips += 1
    if ch.cls == "wizard":
        return cantrips, 6 + 2 * (lvl - 1)
    return cantrips, PREPARED[ch.cls][lvl - 1] if ch.cls in PREPARED else 0


def known(ch) -> tuple[int, int]:
    extra, mine = granted(ch), S.CLASS_SPELLS.get(ch.cls, [])
    picked = [s for s in ch.spells if s in mine and s not in extra]
    return sum(S.SPELLS[s]["level"] == 0 for s in picked), sum(S.SPELLS[s]["level"] > 0 for s in picked)


def choices(ch, cantrip: bool) -> list[str]:
    """Spells this hero could learn now, highest level first."""
    top = max_level(ch)
    out = [s for s in S.CLASS_SPELLS.get(ch.cls, []) if s not in ch.spells
           and (S.SPELLS[s]["level"] == 0 if cantrip else 1 <= S.SPELLS[s]["level"] <= top)]
    return sorted(out, key=lambda s: -S.SPELLS[s]["level"])


def owed(ch) -> tuple[int, int]:
    """(cantrips, spells) still to learn, counting only ones there are spells left to learn."""
    (ac, asp), (kc, ks) = allowance(ch), known(ch)
    return min(max(0, ac - kc), len(choices(ch, True))), min(max(0, asp - ks), len(choices(ch, False)))


def add_domain_spells(ch) -> list[str]:
    """Give a hero their always-prepared spells for their level (a Divine Domain's, an Oath's, Divine Smite).
    Returns the new ones."""
    new = [s for s in dict.fromkeys(_always(ch)) if s not in ch.spells]
    ch.spells += new
    return new


def add_species_spells(ch) -> list[str]:
    """Give a hero the spells their lineage or legacy grants at their level. Returns the new ones."""
    new = [s for s in ch.species_spells if s in S.SPELLS and s not in ch.spells]
    ch.spells += new
    return new


def fill(ch) -> None:
    """A new hero starts with every spell they should know (highest level first, in list order)."""
    add_species_spells(ch)
    add_domain_spells(ch)
    for cantrip in (True, False):
        while owed(ch)[0 if cantrip else 1]:
            ch.spells.append(choices(ch, cantrip)[0])


# One line each, short enough for a popup button.
BRIEF = {
    "fire bolt": "fire at range, 1d10", "ray of frost": "cold at range, slows it",
    "shocking grasp": "lightning up close, no reactions", "sacred flame": "radiant, DEX save",
    "guidance": "+1d4 to one skill for a minute", "magic missile": "3 darts that never miss",
    "burning hands": "cone of fire up close", "thunderwave": "blast up close, pushes back",
    "mage armor": "AC 13 + DEX for 8 hours", "shield": "reaction: +5 AC when hit",
    "detect magic": "sense magic nearby (ritual)", "charm person": "make a person friendly",
    "fog cloud": "thick fog blocks sight", "longstrider": "+10 ft speed for an hour",
    "guiding bolt": "4d6 radiant, next attack has advantage", "cure wounds": "heal 2d8 by touch",
    "healing word": "heal 2d4 from afar, bonus action", "bless": "+1d4 to attacks and saves",
    "shield of faith": "+2 AC, bonus action", "inflict wounds": "2d10 necrotic up close",
    "sanctuary": "enemies must save to attack you", "hunter's mark": "+1d6 on hits against one foe",
    "entangle": "vines restrain enemies", "goodberry": "10 berries, 1 HP each",
    "speak with animals": "talk to beasts (ritual)", "misty step": "teleport 30 ft, bonus action",
    "scorching ray": "three rays of fire, 2d6 each", "hold person": "paralyze a humanoid",
    "shatter": "3d8 thunder burst", "invisibility": "turn invisible for an hour",
    "aid": "+5 max HP for you and companions", "spiritual weapon": "floating weapon attacks each turn",
    "lesser restoration": "end poison, blindness...", "prayer of healing": "heal everyone, 10 minutes",
    "pass without trace": "+10 to Stealth for an hour", "silence": "no sound in a 20-ft sphere",
    "fireball": "8d6 fire on enemies at range", "spirit guardians": "spirits hurt enemies near you",
    "mass healing word": "heal everyone, bonus action", "fly": "fly for 10 minutes",
    "dispel magic": "end a spell",
    "divine smite": "+2d8 radiant on a melee hit", "heroism": "no fear, temp HP each turn",
    "protection from evil and good": "fiends and undead attack you at disadvantage",
    "zone of truth": "no one can lie in it", "chromatic orb": "3d8 of the type that hurts most",
    "command": "WIS save or it falls prone", "produce flame": "fire at range, 1d8",
    "starry wisp": "radiant at range, 1d8, reveals the invisible",
    "vicious mockery": "WIS save or 1d6 psychic and Disadvantage on its next attack",
    "dissonant whispers": "WIS save, 3d6 psychic, and it flees",
    "eldritch blast": "force beams at range, 1d10 each", "hex": "+1d6 necrotic on hits against one foe", "hideous laughter": "WIS save or Prone and helpless",
}


def label(key: str) -> str:
    sp = S.SPELLS[key]
    lvl = "cantrip" if sp["level"] == 0 else f"L{sp['level']}"
    return f"{titled(key)} ({lvl}): {BRIEF.get(key, sp['desc'][:40])}"


def pick(title: str, body: str, keys: list[str], later: str = "Decide later") -> str | None:
    """Choose a spell in a popup, eight at a time. With no popup the first is taken."""
    page, per = 0, 8
    while True:
        chunk = keys[page * per:(page + 1) * per]
        more = len(keys) > (page + 1) * per
        options = [label(k) for k in chunk] + (["More spells ▶"] if more else []) + [later]
        i = actions.choose(title, body, options, default=0)
        if i < len(chunk):
            return chunk[i]
        if more and i == len(chunk):
            page += 1
            continue
        return None


def learn(state: GameState) -> list[Event]:
    """Learn every spell the hero is owed, one popup each. 'Decide later' leaves the rest for /learn."""
    ch = state.character
    if ch.cls not in S.CLASS_SPELLS:
        return [error("Your class doesn't learn spells.")]
    events = [info(f"📖 You gain {', '.join(titled(s) for s in new)} (always prepared).",
                   f"PC gains domain spells {', '.join(new)}") for new in [add_domain_spells(ch)] if new]
    book = "spellbook" if ch.cls == "wizard" else "prepared spells"
    for cantrip in (True, False):
        while owed(ch)[0 if cantrip else 1]:
            left = owed(ch)[0 if cantrip else 1]
            what = "cantrip" if cantrip else "spell"
            key = pick(f"📖 Learn a {what} ({left} to choose)",
                       f"Pick a {what} to add to your {book}."
                       + ("" if cantrip else f" You can learn spells up to level {max_level(ch)}."),
                       choices(ch, cantrip))
            if not key:
                return events + [info("[dim]You can choose the rest later with /learn.[/dim]")]
            ch.spells.append(key)
            events.append(info(f"📖 You learn [b #bb9af7]{titled(key)}[/]. [dim]{S.SPELLS[key]['desc']}[/dim]",
                               f"PC learns {key}"))
    return events


def copy_spell(state: GameState, spell: str, source: str, free: bool = False) -> list[Event]:
    """A wizard copies a spell into their spellbook: 2 hours and 50 GP of ink per spell level (2024).
    source is where it comes from ("a spell scroll", "Old Hesk's spellbook"); free: someone else pays."""
    ch = state.character
    key = S.find(spell)
    if ch.cls != "wizard":
        return [error("Only wizards copy spells into a spellbook. Clerics and rangers can prepare any spell on "
                      "their list instead: after a long rest, /swap one for another.")]
    if state.encounter:
        return [error("Copying a spell takes hours: not during a fight.")]
    if not key:
        return [error(f"Unknown spell '{spell}'.")]
    sp = S.SPELLS[key]
    if key in ch.spells:
        return [error(f"{titled(key)} is already in your spellbook.")]
    if key not in S.CLASS_SPELLS["wizard"]:
        return [error(f"{titled(key)} isn't a wizard spell, so it can't go in your spellbook.")]
    if sp["level"] == 0:
        return [error("Cantrips can't be copied: you learn new ones as you level up.")]
    if sp["level"] > max_level(ch):
        return [error(f"{titled(key)} is level {sp['level']}: you need level {sp['level']} spell slots before you "
                      "can make sense of it.")]
    cost = 0 if free else 50 * sp["level"]
    if ch.copper < cost * 100:
        return [error(f"Copying {titled(key)} takes {cost} GP of rare inks, and you have {ch.gold_str}.")]
    ch.copper -= cost * 100
    state.advance(120 * sp["level"])
    ch.spells.append(key)
    ch.copied_spells.append(key)
    paid = f", {cost} GP of ink" if cost else ""
    return [info(f"📖 You spend {2 * sp['level']} hours{paid} copying [b #bb9af7]{titled(key)}[/] from {source} "
                 f"into your spellbook. [dim]{sp['desc']}[/dim]",
                 f"PC copies {key} into their spellbook ({2 * sp['level']} h{paid})")]


def copy_scroll(state: GameState, name: str) -> list[Event]:
    """/copy: a wizard copies a spell scroll into their spellbook. The scroll is used up."""
    ch = state.character
    item = ch.find_item(name) or ch.find_item(f"spell scroll ({name})")
    key = E.scroll_spell(item.name) if item else None
    if not key:
        scrolls = [i.name for i in ch.inventory if E.scroll_spell(i.name)]
        return [error(f"You have no spell scroll '{name}'." + (f" Scrolls: {', '.join(scrolls)}." if scrolls else ""))]
    events = copy_spell(state, key, "the scroll")
    if events and events[0].kind != "error":
        ch.remove_item(item.name)
        events[0].text += " The scroll's magic is spent in the copying."
    return events


def learn_note(ch) -> str:
    """'You can learn 2 more spells: /learn', or ''."""
    c, s = owed(ch)
    bits = [f"{n} {w}{'s' if n > 1 else ''}" for n, w in ((c, "cantrip"), (s, "spell")) if n]
    return f"You can learn {' and '.join(bits)}: /learn" if bits else ""


def swap(state: GameState, old: str, new: str) -> list[Event]:
    """Cleric or ranger: after a long rest, swap a prepared spell for another on the class list."""
    ch = state.character
    if ch.cls not in PREPARED:
        why = " Wizards add spells by copying them into their spellbook." if ch.cls == "wizard" else ""
        return [error(f"Only clerics, druids, paladins and rangers swap prepared spells after a long rest.{why}")]
    if state.encounter:
        return [error("Not during a fight.")]
    if ch.spell_swaps <= 0:
        if ch.cls in SWAP_ON_LEVEL:
            return [error("You can swap one spell each time you gain a level (before your next fight).")]
        return [error("You change your prepared spells as you finish a long rest, before you move on or "
                      "get into a fight.")]
    a, b = S.find(old), S.find(new)
    if not a or a not in ch.spells or a in granted(ch):
        return [error(f"'{old}' isn't one of your prepared spells you can swap out.")]
    if not b or b not in choices(ch, S.SPELLS[a]["level"] == 0):
        return [error(f"You can't prepare '{new}' now. You could pick: "
                      f"{', '.join(titled(s) for s in choices(ch, S.SPELLS[a]['level'] == 0)) or 'nothing new'}.")]
    if ch.concentration == a:
        actions.drop_concentration(state)
    ch.spells[ch.spells.index(a)] = b
    ch.spell_swaps -= 1
    return [info(f"📖 You prepare [b #bb9af7]{titled(b)}[/] instead of {titled(a)}.", f"PC swaps {a} for {b}")]

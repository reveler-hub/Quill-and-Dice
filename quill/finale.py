"""The last of the SRD 5.2.1 magic items (CC BY 4.0) with powers of their own: the Talismans of Pure Good and
Ultimate Evil, the Dragon Orb, the Necklace of Prayer Beads, the Helm of Brilliance, the Pipes of the Sewers, the
Rod of Security, the Manual of Golems, the Bag of Beans and the Sphere of Annihilation. The crystal balls and the
Cube of Force only cast spells (data/items.ITEMS); the fortress, boat, crab, mirror and well describe themselves."""

from __future__ import annotations

from . import actions
from .data import items as I
from .dice import Dice
from .encounter import Combatant
from .events import Event, error, info
from .rules import titled
from .state import GameState

DAY = 24 * 60
LONG = 10 ** 7


def _spend(state: GameState, kind: str = "action") -> str | None:
    return actions.spend(state, kind) if state.encounter else None


def _foe(state: GameState, target: str | None) -> Combatant | Event:
    from .wondrous import _foe as foe
    if not state.encounter:
        return error("There's nothing to aim it at. Describe what you do and the GM will respond.")
    return foe(state, target)


def _gone(state: GameState, name: str) -> None:
    ch = state.character
    ch.remove_item(name)
    ch.charges.pop(name, None)
    ch.attuned = [a for a in ch.attuned if a != name]


# ── The Talismans ────────────────────────────────────────────────────────────

def _fissure(state, dice, name, key, data, what, target):
    """A flaming fissure: DC 20 Dexterity or destroyed; on a success 4d6 psychic. The last charge ends it."""
    from . import combat as C
    from . import weapons as W
    ch = state.character
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    err = _spend(state)
    if err:
        return [error(err)]
    left = ch.charges_left(name) - 1
    ch.charges[name] = left
    events = [Event("combat", f"🔥 A flaming crack splits the ground under {t.name}!", f"PC opens the {key}'s "
                                                                                       f"fissure under {t.name}")]
    if key == "talisman of ultimate evil":
        events += touch(state, dice, name)
    ev, ok = C._monster_save(dice, t, "DEX", 20, magic=True, adv=-1 if t.ctype in data["fissure_vs"] else 0)
    events.append(ev)
    if not ok:
        events.append(Event("combat", f"   [b #9ece6a]{t.name} falls into the fissure, and it closes over them: "
                                      "nothing is left.[/]", f"{t.name} is destroyed by the fissure"))
        events += W._slay(state, t)
    else:
        r = dice.roll("4d6")
        events.append(Event("roll", f"   {t.name} clings to the edge · {r.detail()} psychic"))
        events += C.damage_monster(state, dice, t, {"psychic": r.total})
    if left <= 0:
        _gone(state, name)
        events.append(info("   Its last charge: the talisman " + ("melts into golden light." if
                                                                  key == "talisman of pure good" else
                                                                  "dissolves into stinking slime."),
                           f"The {key} is destroyed (its last charge)"))
    else:
        events.append(info(f"   [dim]{left} charge{'s' if left > 1 else ''} left.[/dim]"))
    return events + C._check_end(state)


def touch(state: GameState, dice: Dice, name: str) -> list[Event]:
    """The Talisman of Ultimate Evil burns anyone who isn't a fiend or undead: 8d6 necrotic."""
    r = dice.roll("8d6")
    return [Event("roll", f"   ☠ The {name} sears your hand · {r.detail()} necrotic",
                  f"The {name} burns the PC: {r.total} necrotic")] + actions.damage_player(state, dice, r.total,
                                                                                           "necrotic")


def burning(state: GameState, dice: Dice) -> list[Event]:
    """At the end of the hero's turn: a Talisman of Ultimate Evil they carry burns them again."""
    ch = state.character
    it = next((i.name for i in ch.inventory if (I.find(i.name) or ("",))[0] == "talisman of ultimate evil"), None)
    return touch(state, dice, it) if it and ch.hp > 0 else []


# ── The Dragon Orb ───────────────────────────────────────────────────────────

def controls(ch, name: str) -> bool:
    return ch.choices.get(f"orb: {name}") == "control"


def _orb(state, dice, name, key, data, what, target):
    """Peer in (a DC 15 Charisma save to master it, or be charmed by it), or Call Dragons."""
    ch = state.character
    mood = ch.choices.get(f"orb: {name}")
    if what in ("call", "call dragons"):
        if mood != "control":
            return [error("You have to master the orb first (/use it, then pass its Charisma save).")]
        back = int(ch.choices.get(f"rest: {name}", 0))
        if state.clock < back:
            return [error(f"The orb's call needs an hour's rest: {back - state.clock} minutes more.")]
        err = _spend(state)
        if err:
            return [error(err)]
        ch.choices[f"rest: {name}"] = state.clock + 60
        return [info("🐉 The orb pulses, and a silent call rolls out for forty miles.",
                     "Dragon Orb: Call Dragons. Every chromatic dragon within 40 miles feels compelled to come to the "
                     "orb by the most direct route; they may well be hostile for being compelled")]
    if mood == "control":
        return [info("🐉 The mist in the orb parts for you: it's yours to command (/cast <spell> from dragon orb, or "
                     "/use it call).")]
    if mood == "charmed":
        return [info("🐉 The orb's voice coils through your thoughts. It has plans for you.",
                     "Dragon Orb: the PC is Charmed by the orb while attuned; it casts Suggestion (DC 18) on them at "
                     "will toward its evil ends; they can't end the attunement")]
    err = _spend(state)
    if err:
        return [error(err)]
    events, ok = actions.saving_throw(state, dice, "CHA", 15, why="mastering the dragon orb",
                                      stakes="the dragon inside masters you")
    if ok:
        ch.choices[f"orb: {name}"] = "control"
        return events + [info("🐉 The dragon's will beats against yours, and gives way. The orb is yours.",
                              "PC controls the dragon orb")]
    ch.choices[f"orb: {name}"] = "charmed"
    return events + [info("🐉 Ancient eyes open in the mist, and your will drains away. You are the orb's now.",
                          "Dragon Orb: the PC is Charmed by the orb while attuned (can't end it). It casts "
                          "Suggestion (DC 18) on them at will, urging them toward its evil ends: the GM plays the "
                          "dragon's voice")]


# ── The Necklace of Prayer Beads ─────────────────────────────────────────────

_BEADS = [(6, "bless"), (12, "cure wounds"), (16, "greater restoration"), (18, "shining smite"),
          (19, "guardian of faith"), (20, "wind walk")]


def beads(ch, name: str, dice: Dice | None = None) -> list[str]:
    """The necklace's magic beads, by their spells (rolled the first time: 1d4 + 2 of them)."""
    have = ch.choices.get(f"{name}: beads")
    if have is None and dice:
        rolls = [dice.roll("1d20").total for _ in range(dice.roll("1d4").total + 2)]
        have = ", ".join(next(s for most, s in _BEADS if n <= most) for n in rolls)
        ch.choices[f"{name}: beads"] = have
    return have.split(", ") if have else []


def _beads(state, dice, name, key, data, what, target):
    """/use it lists the beads; /use it <spell> casts one (a bonus action), once a day each."""
    from . import combat as C
    from . import wondrous as WI
    ch = state.character
    have = beads(ch, name, dice)
    fresh = [i for i, _ in enumerate(have) if ch.charges.get(f"{name}: bead {i}", 1)]
    if not what:
        return [info("📿 Its beads: " + ", ".join(titled(b) + ("" if i in fresh else " (used today)")
                                                for i, b in enumerate(have)) + f". Cast one: /use {name} <spell>.")]
    spell = what.split(" level")[0].strip()
    pick = next((i for i in fresh if have[i] == spell), None)
    if pick is None:
        why = "has been used today (again after dawn)" if spell in have else "isn't on the necklace"
        return [error(f"A bead of {titled(spell)} {why}. Its beads: {', '.join(titled(b) for b in have)}.")]
    WI.WONDER[0] = True  # (the necklace's own casting: its beads aren't cast another way)
    try:
        out = C.cast_spell(state, dice, spell, [target] if target else None, device=name,
                           slot=2 if spell == "cure wounds" else None)
    finally:
        WI.WONDER[0] = False
    if out and out[0].kind != "error":
        ch.charges[f"{name}: bead {pick}"] = 0
    return out


# ── The Helm of Brilliance ───────────────────────────────────────────────────

GEMS = ["diamond", "ruby", "fire opal", "opal"]


def gems(ch, name: str, dice: Dice | None = None) -> dict[str, int]:
    """The helm's gems left (rolled the first time: 1d10 diamonds, 2d10 rubies, 3d10 fire opals, 4d10 opals)."""
    have = ch.choices.get(f"{name}: gems")
    if have is None:
        if not dice:
            return dict.fromkeys(GEMS, 1)
        have = ",".join(str(dice.roll(f"{n}d10").total) for n in range(1, 5))
        ch.choices[f"{name}: gems"] = have
    return dict(zip(GEMS, (int(n) for n in have.split(",")), strict=False))


def spend_gem(state: GameState, name: str, gem: str) -> list[Event]:
    """A spell cast from the helm uses up one of its gems; with none left, it's just a helm."""
    ch = state.character
    have = gems(ch, name)
    have[gem] = max(0, have[gem] - 1)
    ch.choices[f"{name}: gems"] = ",".join(str(have[g]) for g in GEMS)
    if gem == "fire opal" and not have[gem]:
        _flames_out(ch)
    if any(have.values()):
        return [info(f"   [dim]The {gem} crumbles to dust ({have[gem]} left).[/dim]")]
    _gone(state, name)
    ch.add_item("helm")
    return [info("   That was its last gem: the helm's magic is gone.", f"PC's {name} has no gems left: a plain helm")]


def _flames_out(ch) -> None:
    ch.potions.pop("helm flames", None)
    ch.choices.pop("effect from: helm flames", None)


def _helm(state, dice, name, key, data, what, target):
    """/use it: count its gems; /use it flames: set your weapon ablaze (or put it out)."""
    from .wondrous import _put_on
    ch = state.character
    have = gems(ch, name, dice)
    if what in ("flames", "flame", "fire", "blaze"):
        if "helm flames" in ch.potions:
            err = _spend(state, "bonus")
            if err:
                return [error(err)]
            _flames_out(ch)
            return [info("🔥 The flames on your weapon die away.")]
        if not have["fire opal"]:
            return [error("The helm has no fire opals left to set a weapon ablaze.")]
        if not ch.weapon:
            return [error("You need a weapon in your hand: /equip <weapon>.")]
        err = _spend(state)
        if err:
            return [error(err)]
        _put_on(state, "helm flames", LONG, name)
        return [info(f"🔥 Your {ch.weapon} bursts into harmless flame: 1d6 more fire damage when it hits.",
                     f"PC's {ch.weapon} blazes (Helm of Brilliance): +1d6 fire on hits, bright light 10 ft")]
    named = [f"{n} " + ("rubies" if g == "ruby" and n != 1 else g + ("s" if n != 1 else "")) for g, n in have.items()]
    return [info("💎 The helm's gems: " + ", ".join(named)
                 + ".")]


def helm_burst(state: GameState, dice: Dice) -> list[Event]:
    """Fire from a spell the wearer failed to save against: a d20, and on a 1 the helm bursts. Every other creature
    within 60 feet makes a DC 17 Dexterity save or takes radiant damage equal to its gems left."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    helm = next((n for n in ch.attuned if (I.find(n) or ("",))[0] == "helm of brilliance" and ch.find_item(n)), None)
    if not helm:
        return []
    r = dice.roll("1d20")
    if r.total != 1:
        return [Event("roll", f"   [dim]🎲 Your helm flickers in the flames · {r.detail()}: it holds (on a 1 it "
                              "would burst).[/dim]")]
    n = sum(gems(ch, helm, dice).values())
    _gone(state, helm)
    ch.choices.pop(f"{helm}: gems", None)
    _flames_out(ch)
    events = [Event("roll", f"   🎲 {r.detail()} · [#f7768e]💎 The heat cracks your helm: beams of light blaze out "
                            f"from its {n} gems, and it's gone![/]", f"PC's helm of brilliance bursts: everyone "
                                                                     f"else within 60 ft, DC 17 DEX or {n} radiant")]
    if not enc:
        return events
    for m in [c for c in enc.combatants if c.active]:
        ev, ok = C._monster_save(dice, m, "DEX", 17, magic=True)
        events.append(ev)
        if ok:
            continue
        events += C.damage_ally(state, dice, m, n, "radiant") if m.ally else \
            C.damage_monster(state, dice, m, {"radiant": n})
    return events + C._check_end(state)


def diamond_light(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """The helm's Diamond Light: an undead starting its turn within 30 feet takes 1d6 radiant (while a diamond
    lasts)."""
    from . import combat as C
    ch = state.character
    if m.ally or m.ctype != "undead" or m.range != "close":
        return []
    helm = next((n for n in ch.attuned if (I.find(n) or ("",))[0] == "helm of brilliance" and ch.find_item(n)), None)
    if not helm or not gems(ch, helm)["diamond"]:
        return []
    r = dice.roll("1d6")
    return [Event("roll", f"💎 Your helm's diamond light sears {m.name} · {r.detail()} radiant",
                  f"Helm of Brilliance: {r.total} radiant to {m.name} (undead within 30 ft)")] + \
        C.damage_monster(state, dice, m, {"radiant": r.total})


def flames(ch) -> bool:
    """A Helm of Brilliance's fire on the weapon in hand."""
    return "helm flames" in ch.potions and bool(ch.weapon)


# ── Pipes of the Sewers ──────────────────────────────────────────────────────

def _rats(state, dice, name, key, data, what, target):
    """Call 1-3 Swarms of Rats (a charge each); each saves (DC 15 Wisdom) or fights for you for a minute."""
    from . import combat as C
    from .summoning import _hostile
    ch, enc = state.character, state.encounter
    swayed = [e for e in ch.summons if e["spell"] == key]
    if swayed and enc and ("play" in what or not any(w.isdigit() for w in what.split())):
        if ch.choices.get("piped") == enc.player_turns:
            return [error("You're already playing the pipes this turn.")]
        err = _spend(state)
        if err:
            return [error(err)]
        ch.choices["piped"] = enc.player_turns  # (the swarms stay swayed while you play each round)
        return [info("🐀 You keep piping, and the rats stay with you.", "PC keeps playing the pipes of the "
                                                                          "sewers (a Magic action): the swarms "
                                                                          "stay friendly this round")]
    n = next((int(w) for w in what.split() if w.isdigit()), 1)
    if not 1 <= n <= 3:
        return [error("Call 1 to 3 swarms: /use pipes of the sewers <1-3>.")]
    left = ch.charges_left(name)
    if left < n:
        return [error(f"The pipes have {left} charge{'s' if left != 1 else ''} left. They come back each dawn.")]
    err = _spend(state)
    if err:
        return [error(err)]
    ch.charges[name] = left - n
    events = [info(f"🐀 You play a skittering tune, and {n} swarm{'s' if n > 1 else ''} of rats pour in.",
                   f"PC plays the pipes of the sewers ({n} charges): {n} Swarms of Rats come, if there are rats "
                   "within half a mile (the GM can say there aren't: the charges are wasted)")]
    tame = 0
    for _ in range(n):
        r = dice.roll("1d20")
        ok = r.total >= 15
        events.append(Event("roll", f"   Swarm of rats WIS save · {r.detail()} vs DC 15 · "
                                    + ("resists the music" if ok else "swayed")))
        tame += not ok
    if tame:
        C.summon_item(state, key, "swarm of rats", tame, 1)
        if enc:
            ch.choices["piped"] = enc.player_turns
        events.append(info(f"   {tame} swarm{'s' if tame > 1 else ''} of rats follow{'s' if tame == 1 else ''} the "
                           "music and fight for you while you keep playing" + (
                               " (/use pipes of the sewers play, your action each turn)." if enc else "."),
                           f"{tame} Swarm(s) of Rats friendly to the PC while they play (1 minute here)"))
    wild = n - tame
    if wild and state.encounter:
        events += _hostile(state, dice, "swarm of rats", wild, "The rest of the rats aren't swayed... and they're "
                                                               "hungry.", f"{wild} Swarm(s) of Rats behave as they "
                                                                          "normally would")
    elif wild:
        events.append(info("", f"{wild} Swarm(s) of Rats aren't swayed: they behave as they normally would, and "
                               "can't be swayed for 24 hours"))
    return events


def piping(state: GameState) -> list[Event]:
    """The end of the hero's turn: if they didn't play the pipes this turn, the swayed rats scatter."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    if not enc or not any(e["spell"] == "pipes of the sewers" for e in ch.summons):
        return []
    if ch.choices.get("piped") == enc.player_turns:
        return []
    ch.choices.pop("piped", None)
    return [info("🐀 The music stops, and the rats scatter.", "PC stopped playing the pipes of the sewers: the "
                                                               "swarms are no longer swayed (they behave as they "
                                                               "normally would, and can't be swayed for 24 hours)")
            ] + C.dismiss_summons(state, "pipes of the sewers", quiet=True)


# ── Rod of Security ──────────────────────────────────────────────────────────

def _security(state, dice, name, key, data, what, target):
    """To the demiplane: every Hit Die's worth of rest comes back, an hour at a time (here: heal to full)."""
    from .summoning import _resting
    ch = state.character
    err = _resting(state, name)
    if err:
        return [error(err)]
    err = _spend(state)
    if err:
        return [error(err)]
    ch.choices[f"rest: {name}"] = state.clock + 10 * DAY
    return [info("🏝 The world falls away, and you're somewhere safe, as you imagine it: a garden, a tavern, a "
                 "palace. Rest here as long as you like (each hour heals like a Hit Die).",
                 "PC uses the rod of security: they and up to 199 willing creatures they see go to a safe demiplane "
                 "of the PC's design (food, water, no harm; each hour heals as if spending a Hit Die; no aging). "
                 "Up to 200 days / number of creatures, or until the PC ends it (an action); then back where they "
                 "were. 10 days before it works again" + (". (Leaving a fight this way ends it.)"
                                                          if state.encounter else ""))]


# ── Manual of Golems ─────────────────────────────────────────────────────────

GOLEMS = {"clay": (30, 65_000), "flesh": (60, 50_000), "iron": (120, 100_000), "stone": (90, 80_000)}


def _manual(state, dice, name, key, data, what, target):
    """Read it: a spellcaster with two level 5 slots builds the golem (time and gold); anyone else is hurt."""
    from . import combat as C
    ch = state.character
    kind = (I.find(name) or ("", None))[1]
    if state.encounter:
        return [error("Building a golem takes weeks, not a fight.")]
    if not kind:
        return [error(f"Which golem is it for? The GM names it when it's found (for example \"manual of golems "
                      f"(flesh)\"): {', '.join(GOLEMS)}.")]
    if ch.slots_max[4] < 2:
        r = dice.roll("6d6")
        return [Event("roll", f"📖 The words twist in your mind and burn · {r.detail()} psychic",
                      f"PC can't use the manual of golems (needs two level 5 spell slots): {r.total} psychic")] + \
            actions.damage_player(state, dice, r.total, "psychic")
    days, gp = GOLEMS[kind]
    if what not in ("build", "make", "start"):
        return [info(f"📖 You can follow it: a {kind} golem takes {days} days of work and {gp:,} gp of supplies. "
                     f"Start: /use {name} build.")]
    if ch.copper < gp * 100:
        return [error(f"The supplies cost {gp:,} gp, and you have {ch.copper // 100:,}.")]
    ch.copper -= gp * 100
    state.advance(days * DAY)
    ch.remove_item(name)
    golem = f"{kind} golem"
    C.summon_item(state, key, golem, 1, LONG)
    return [info(f"📖 {days} days of work later, the manual burns away in eldritch fire. You sprinkle its ashes on "
                 f"your creation, and the {titled(golem)} opens its eyes. It obeys you.",
                 f"PC builds a {golem} ({days} days, {gp:,} gp): it serves and obeys them")]


# ── Bag of Beans ─────────────────────────────────────────────────────────────

_PLANT = [
    (1, ("5d4 toadstools sprout: eat one and roll any die; odd, a DC 15 Constitution save or 5d6 poison "
                "damage and poisoned for an hour; even, 5d6 temporary HP for an hour")),
    (10, "a geyser of water, beer, mayonnaise, tea, vinegar, wine or oil spouts 30 feet up for 1d4 minutes"),
    (20, "a treant sprouts (roll any die: odd, it's evil; even, good)"),
    (30, ("a stone statue of the PC rises and makes threats; for 24 hours it tells anyone who comes by that"
                " the PC is a terrible villain, and always knows where the PC is")),
    (40, "a campfire of green flames burns for 24 hours"),
    (50, "three shrieker fungi sprout"),
    (60, ("1d4 + 4 bright pink toads: touched, each becomes a monster (Large or smaller, the GM's choice) "
                "for a minute")),
    (70, "bulette"),
    (80, ("a fruit tree with 1d10 + 20 fruit, 1d8 of them acting as random potions (kept 30 days); the tree"
                " vanishes in an hour")),
    (90, ("a nest of 1d4 + 3 rainbow eggs: whoever eats one makes a DC 20 Constitution save; success raises"
                " their lowest ability score by 1, failure is 10d6 force damage")),
    (95, ("a pyramid 60 feet square bursts up, with a mummy, mummy lord or other undead in its burial "
                "chamber, and treasure in the sarcophagus")),
    (100, "a giant beanstalk grows, as high as the GM likes, leading somewhere the GM chooses"),
]


def _beans(state, dice, name, key, data, what, target):
    """Dump beans (a blast) or plant one (the d100)."""
    from . import combat as C
    from .summoning import _hostile
    ch = state.character
    left = ch.choices.get(f"{name}: beans")
    if left is None:
        left = dice.roll("3d4").total
    if what.split()[:1] == ["dump"]:
        err = _spend(state)
        if err:
            return [error(err)]
        n = next((int(w) for w in what.split() if w.isdigit()), left)
        n = max(1, min(n, left))
        left -= n
        events = [info(f"💥 You tip out {n} bean{'s' if n > 1 else ''}, and they burst!",
                       f"PC dumps {n} beans from the bag of beans: a 10-ft-radius blast")]
        ev, ok = actions.saving_throw(state, dice, "DEX", 15, why="the beans' blast", stakes="5d4 force damage")
        r = dice.roll("5d4")
        events += ev + [Event("roll", f"   Force damage · {r.detail()}" + (" (halved)" if ok else ""))]
        events += actions.damage_player(state, dice, r.total // 2 if ok else r.total, "force")
        if state.encounter:
            enc = state.encounter
            for m in enc.close_enemies() + [a for a in enc.allies() if a.active and a.range == "close"]:
                ev2, ok2 = C._monster_save(dice, m, "DEX", 15, magic=True)
                events.append(ev2)
                hurt = r.total // 2 if ok2 else r.total
                events += C.damage_ally(state, dice, m, hurt, "force") if m.ally else \
                    C.damage_monster(state, dice, m, {"force": hurt})
            events += C._check_end(state)
    elif what.split()[:1] == ["plant"]:
        if state.encounter:
            return [error("Planting a bean takes watering and a minute's wait: not in a fight.")]
        left -= 1
        r = dice.roll("1d100")
        grows = next(t for most, t in _PLANT if r.total <= most)
        events = [Event("roll", f"🎲 Bag of Beans · {r.detail()}")]
        if grows == "bulette":
            events.append(info("🌱 You water the bean... and the ground heaves.", "Bag of Beans: a hungry bulette"))
            ch.choices[f"{name}: beans"] = left
            return events + _empty(state, name, left) + _hostile(state, dice, "bulette", 1, "A hungry bulette bursts "
                                                                 "from the earth and attacks!", "A hungry Bulette "
                                                                                                "burrows up and "
                                                                                                "attacks")
        state.advance(1)
        events.append(info(f"🌱 You plant and water a bean. A minute later: {grows}.", f"Bag of Beans: {grows}"))
    else:
        return [info(f"👝 {left} bean{'s' if left != 1 else ''} in the bag. /use {name} dump (they explode) or /use "
                     f"{name} plant.")]
    ch.choices[f"{name}: beans"] = left
    return events + _empty(state, name, left)


def _empty(state: GameState, name: str, left: int) -> list[Event]:
    if left > 0:
        return [info(f"   [dim]{left} bean{'s' if left > 1 else ''} left.[/dim]")]
    ch = state.character
    ch.remove_item(name)
    ch.choices.pop(f"{name}: beans", None)
    ch.add_item("bag")
    return [info("   That was the last bean: it's an ordinary bag now.")]


# ── Sphere of Annihilation ───────────────────────────────────────────────────

def _sphere(state, dice, name, key, data, what, target):
    """Seize it (DC 25 Arcana) and drive it into a creature: DC 19 Dexterity or 8d10 force, wiped out at 0."""
    from . import combat as C
    from . import weapons as W
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    err = _spend(state)
    if err:
        return [error(err)]
    talisman = "talisman of the sphere" in state.character.attuned  # (Advantage on the check)
    events, ok = actions.ability_check(state, dice, "arcana", 25, adv=int(talisman),
                                       why="seizing the sphere of annihilation"
                                           + (" (Talisman of the Sphere: Advantage)" if talisman else ""),
                                       stakes="it drifts 10 feet toward you")
    if not ok:
        return events + [info("⚫ The sphere slips your will and drifts 10 feet toward you.",
                              "Sphere of Annihilation: the PC failed to control it; it moves 10 ft toward them in a "
                              "straight line (if it reaches them: DC 19 DEX save or 8d10 force)")]
    ev, saved = C._monster_save(dice, t, "DEX", 19, magic=True)
    events += [Event("combat", f"⚫ You seize the sphere and hurl it at {t.name}!", f"PC drives the sphere of "
                                                                                   f"annihilation at {t.name}"), ev]
    if saved:
        return events + [Event("combat", f"   {t.name} throws itself aside.", f"{t.name} dodges the sphere")]
    r = dice.roll("8d10")
    events.append(Event("roll", f"   Force damage · {r.detail()}"))
    hp = t.hp
    events += C.damage_monster(state, dice, t, {"force": r.total})
    if hp > 0 and t.hp <= 0:
        events.append(Event("combat", f"   [b]{t.name} is wiped out of existence, leaving only what it carried.[/b]",
                            f"{t.name} is obliterated"))
        events += W._slay(state, t) if t.status != "dead" else []
    return events + C._check_end(state)


POWERS = {"fissure": _fissure, "orb": _orb, "beads": _beads, "helm": _helm, "rats": _rats,
          "security": _security, "manual": _manual, "beans": _beans, "sphere": _sphere}

"""Odd magic items used with /use (SRD 5.2.1, CC BY 4.0): Feather Tokens, the Candle of Invocation, the Ring of
Elemental Command's compulsion, the Hat of Many Spells, the Robe of Useful Items, the Deck of Illusions and the
Mysterious Deck. The bags and holes (Bag of Holding, Portable Hole...) only describe themselves: the GM plays them.
Their data is in data/items.ITEMS (their "switch"); wondrous.use sends them here."""

from __future__ import annotations

import re

from . import actions
from .data import items as I
from .data import spells as S
from .dice import Dice
from .events import Event, error, info
from .rules import titled
from .state import GameState
from .wondrous import LONG, _foe, _on, _put_on, _ray_attack, _save_or, _spend, _take_off


def _choice(name: str) -> str | None:
    return (I.find(name) or ("", None))[1]


def _gone(state: GameState, name: str) -> None:
    """The item is used up or destroyed."""
    ch = state.character
    ch.remove_item(name)
    ch.attuned = [a for a in ch.attuned if a != name]


# ── Feather Tokens ───────────────────────────────────────────────────────────

def _feather(state, dice, name, key, data, what, target):
    """A Feather Token: one use. The whip fights (a bonus action each lash); the rest the GM plays out."""
    kind = _choice(name)
    if not kind:
        return [error(f"Which kind of token is it? The GM names it when it's found (for example \"feather token "
                      f"(whip)\"): {', '.join(data['choices'])}.")]
    if kind == "whip" and _on(state.character, "feather whip", name):
        return _lash(state, dice, target)
    err = _spend(state, "action")
    if err:
        return [error(err)]
    if kind == "whip":
        _put_on(state, "feather whip", 60, name)
        return [info("✨ You throw the token: it becomes a floating whip, ready to lash out (/use it at <target>, "
                     "a bonus action).",
                     "PC's feather token becomes a floating whip for an hour (bonus action: +9 melee spell attack "
                     "within 10 ft of it, 1d6 + 5 force; it flies 20 ft to a new foe)")]
    _gone(state, name)
    return [info(f"✨ The token vanishes: {I.FEATHERS[kind]}", f"PC uses a feather token ({kind}): "
                                                               f"{I.FEATHERS[kind]} The GM plays it out")]


def _lash(state: GameState, dice: Dice, target: str | None) -> list[Event]:
    from . import combat as C
    if not state.encounter:
        return [error("The whip waits, floating. It lashes at enemies in a fight.")]
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    hit, crit, events = _ray_attack(state, dice, t, 9, "Feather whip")
    if hit:
        r = dice.roll("2d6+5" if crit else "1d6+5")
        events.append(Event("roll", f"   Force damage · {r.detail()}"))
        events += C.damage_monster(state, dice, t, {"force": r.total})
    return events + C._check_end(state)


# ── Candle of Invocation ─────────────────────────────────────────────────────

_PLANES = [(5, "the Abyss"), (10, "Acheron"), (17, "Arborea"), (25, "Arcadia"), (33, "the Beastlands"),
           (41, "Bytopia"), (46, "Carceri"), (54, "Elysium"), (59, "Gehenna"), (64, "Hades"), (69, "Limbo"),
           (77, "Mechanus"), (85, "Mount Celestia"), (90, "the Nine Hells"), (95, "Pandemonium"), (100, "Ysgard")]


def _candle(state, dice, name, key, data, what, target):
    """Light it (Advantage on D20 Tests while it burns, 4 hours in all), snuff it, or burn it up for a Gate."""
    ch = state.character
    lit = _on(ch, "candle", name)
    if what in ("out", "snuff", "off", "end"):
        if not lit:
            return [error("The candle isn't lit.")]
        ch.choices["candle minutes"] = max(1, ch.potions["candle"] - state.clock)
        _take_off(state, "candle")
        return [info(f"🕯 You snuff the candle: {ch.choices['candle minutes']} minutes of it left.",
                     "PC snuffs the candle of invocation")]
    if what == "gate":
        if ch.choices.get("candle lit"):
            return [error("Gate works only the first time the candle is lit, and it has been lit before.")]
        err = _spend(state, "action")
        if err:
            return [error(err)]
        r = dice.roll("1d100")
        plane = next(p for most, p in _PLANES if r.total <= most)
        _gone(state, name)
        return [Event("roll", f"🎲 Plane · {r.detail()}"),
                info(f"🕯 The candle flares and burns away in an instant: a shimmering portal opens to {plane}.",
                     f"PC lights the candle of invocation for the first time to cast Gate: a portal to {plane} "
                     "(the candle is destroyed). The GM plays out what comes through, or who")]
    if lit:
        return [error("The candle is already lit. (/use it out to snuff it.)")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    left = ch.choices.pop("candle minutes", 240)
    ch.choices["candle lit"] = 1
    _put_on(state, "candle", left, name)
    holy = ch.cls in ("cleric", "druid")
    return [info("🕯 The candle lights, and its dim glow feels lucky: Advantage on your D20 Tests while it burns"
                 + (", and your level 1 spells need no slots." if holy else "."),
                 f"PC lights the candle of invocation ({left} min of it left): dim light 30 ft, Advantage on D20 "
                 "Tests in it" + ("; level 1 spells without slots" if holy else ""))]


# ── Ring of Elemental Command ────────────────────────────────────────────────

def _compel(state, dice, name, key, data, what, target):
    """The ring's Elemental Compulsion: an elemental saves (DC 18 Wisdom) or is charmed until your next turn."""
    if not state.encounter:
        return [info("💍 You reach out with the ring's will.", "PC tries the ring of elemental command's compulsion "
                                                               "on an elemental within 60 ft: DC 18 WIS save or "
                                                               "Charmed until the start of their next turn, and the "
                                                               "PC decides its move and action")]
    t = _foe(state, target)
    if isinstance(t, Event):
        return [t]
    if t.ctype != "elemental":
        return [error(f"The ring only commands elementals, and {t.name} isn't one.")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    return [Event("combat", f"💍 You command {t.name} through your ring!", f"PC compels {t.name} (ring of elemental "
                                                                         "command): the PC decides its next move "
                                                                         "and action if it fails")] + _save_or(
        state, dice, [t], "WIS", 18, "charmed", 1, key, again=False)


# ── Hat of Many Spells ───────────────────────────────────────────────────────

_HAT_SPELLS = ["enlarge/reduce", "enlarge/reduce", "faerie fire", "fireball", "gust of wind", "invisibility",
               "lightning bolt", "phantasmal force", "polymorph", "stinking cloud"]


# Wizard spells whose Material components cost more than 1,000 GP (SRD 5.2.1): the hat won't give them.
_HAT_TOO_COSTLY = {"astral projection", "clone", "contingency", "forcecage", "gate", "imprisonment",
                   "secret chest", "sequester", "shapechange", "simulacrum"}


def _hat(state, dice, name, key, data, what, target):
    """Try a Wizard spell you don't know: the slot, then Intelligence (Arcana), DC 10 + its level."""
    ch = state.character
    words = what.split()
    level = next((int(w) for i, w in enumerate(words) if w.isdigit() and i and words[i - 1] == "level"), None)
    spell = " ".join(w for i, w in enumerate(words) if w != "level" and not (w.isdigit() and i and
                                                                              words[i - 1] == "level"))
    sp_key = S.find(spell) if spell else None
    if not sp_key:
        return [error("Name the Wizard spell to try: /use hat of many spells <spell> level <N> at <target>.")]
    base = S.SPELLS[sp_key]["level"]
    level = level or base
    if sp_key in ch.spells:
        return [error(f"You know {titled(sp_key)}: cast it the usual way (/cast {sp_key}).")]
    if sp_key not in S.CLASS_SPELLS.get("wizard", []) or base < 1:
        return [error(f"The hat only gives Wizard spells of level 1 or more, and {titled(sp_key)} isn't one.")]
    if sp_key in _HAT_TOO_COSTLY:
        return [error(f"{titled(sp_key)} needs ingredients worth more than 1,000 gp: the hat can't give it.")]
    if ch.choices.get("hat of many spells used"):
        return [error("The hat has given you a spell already: again after a short or long rest.")]
    if level < base:
        return [error(f"{titled(sp_key)} needs at least a level {base} slot.")]
    if level > 9 or ch.slots_left(level) <= 0:
        return [error(f"You have no level {level} spell slot left. A long rest restores them.")]
    events, ok = actions.ability_check(state, dice, "arcana", 10 + base, why=f"pulling {titled(sp_key)} from the hat",
                                       stakes="the spell goes wrong")
    if ok:
        from . import combat as C
        ch.spells.append(sp_key)  # (for this casting only: the hat gives it, with your DC and attack)
        try:
            out = C.cast_spell(state, dice, sp_key, [target] if target else None, slot=level)
        finally:
            ch.spells.remove(sp_key)
        if out and out[0].kind == "error":  # (no target, say: nothing spent, try again)
            return out
        ch.choices["hat of many spells used"] = 1
        return events + out
    enc = state.encounter
    turn = (enc.action_used, enc.haste_action, enc.extra_actions) if enc else None
    err = _spend(state, "action")
    if err:
        return events + [error(err)]
    ch.slots_used[level - 1] += 1
    return events + _hat_wrong(state, dice, name, target, turn)


def _hat_wrong(state: GameState, dice: Dice, name: str, target: str | None, turn: tuple | None = None) -> list[Event]:
    """The hat's table when the check fails. turn: the action, as it was before the hat spent it (a random spell
    is cast with that action instead)."""
    from . import combat as C
    from . import wondrous as WI
    ch = state.character
    r = dice.roll("1d100")
    n = r.total
    events = [Event("roll", f"🎲 Hat of Many Spells · {r.detail()}")]
    if n <= 50:
        pick = dice.roll("1d10").total
        spell = _HAT_SPELLS[pick - 1]
        enc = state.encounter
        spent = (enc.action_used, enc.haste_action, enc.extra_actions) if enc else None
        if enc and turn:  # (the spell takes the action the hat spent)
            enc.action_used, enc.haste_action, enc.extra_actions = turn
        WI.WONDER[0] = True
        try:
            out = C.cast_spell(state, dice, spell, ["me"] if spell == "invisibility" else [target] if target else
                               None, device=name, mode=("enlarge" if pick == 1 else "reduce") if pick <= 2 else None)
        finally:
            WI.WONDER[0] = False
        if out and out[0].kind == "error" and enc and spent:  # (it couldn't be cast: the action is still gone)
            enc.action_used, enc.haste_action, enc.extra_actions = spent
        if out and out[0].kind == "error":
            out = [info(f"🎩 Out comes {titled(spell)}, at the spot you chose.",
                        f"Hat of Many Spells casts {spell} by mistake (the PC's DC): the GM plays out what it does")]
        return events + [info(f"🎩 Something else comes out of the hat: {titled(spell)}!")] + out
    if n <= 55:
        return events + [info("🎩 Nothing... and you're stunned, sure something awesome just happened.",
                              "Hat of Many Spells: PC is stunned until the end of their next turn")] + \
            actions.set_condition(state, "stunned", True, rounds=1)
    if n <= 60:
        return events + [info("🦋 A harmless swarm of butterflies bursts out, for a minute.",
                              "Hat of Many Spells: butterflies fill a 10-ft cube within 30 ft for 1 minute")]
    if 61 <= n <= 65 or 76 <= n <= 80:
        things = ["vial of acid", "alchemist's fire", "crowbar", "torch"] if n <= 65 else \
            ["dagger", "grappling hook", "caltrops", "gem (50 gp)"]
        thing = things[dice.roll("1d4").total - 1]
        ch.add_item(thing)
        return events + [info(f"🎩 You pull out... a {thing}." + (" It's lit." if thing == "torch" else ""),
                              f"Hat of Many Spells: PC pulls out a {thing}")]
    if n <= 70:
        return events + [info("🤢 Magic sickness: you're poisoned for an hour.", "Hat of Many Spells: PC poisoned "
                                                                                "for 1 hour")] + \
            actions.set_condition(state, "poisoned", True, rounds=600)
    if n <= 75:
        return events + [info("🗿 You turn to stone, until the end of your next turn.", "Hat of Many Spells: PC "
                                                                                       "petrified until the end of "
                                                                                       "their next turn")] + \
            actions.set_condition(state, "petrified", True, rounds=1)
    if n <= 85:
        beast = ["camel", "constrictor snake", "elephant", "mule"][dice.roll("1d4").total - 1]
        return events + [info(f"🎩 A {beast} climbs out of the hat, and it's nobody's pet.",
                              f"Hat of Many Spells: a {beast} appears next to the PC for an hour, not under their "
                              "control: it acts as it normally would")]
    if n <= 90:
        return events + [info("🦇 A swarm of bats flies out of the hat, and at you!",
                              "Hat of Many Spells: a hostile Swarm of Bats appears in the PC's space and attacks "
                              "them")]
    if n <= 95:
        return events + [info("🌀 A shimmering portal to somewhere else opens nearby, until the end of your next "
                              "turn.", "Hat of Many Spells: a 10-ft two-way portal to another plane (the GM picks) "
                                       "opens within 30 ft until the end of the PC's next turn")]
    r2 = dice.roll("1d6")
    rare = "common" if r2.total <= 3 else "uncommon" if r2.total <= 5 else "rare"
    return events + [info("✨ You pull out a magic item! It will fade in an hour if it isn't used.",
                          f"Hat of Many Spells: the GM gives the PC a {rare} magic item (1d6: {r2.total}); it "
                          "vanishes after 1 hour unless used up")]


# ── Robe of Useful Items ─────────────────────────────────────────────────────

_ROBE_TABLE = [(8, "bag of 100 gp"), (15, "silver coffer"), (22, "iron door"), (30, "10 gems"), (44, "ladder"),
               (51, "riding horse"), (59, "pit"), (68, "4 potions of healing"), (75, "rowboat"),
               (83, "spell scroll"), (90, "2 mastiffs"), (96, "window"), (100, "portable ram")]
_ROBE_BASICS = ["lantern", "dagger", "mirror", "pole", "rope", "sack"]
_ROBE_ITEMS = {"lantern": "bullseye lantern", "dagger": "dagger", "mirror": "mirror", "pole": "pole", "rope": "rope",
               "sack": "sack", "ladder": "ladder", "rowboat": "rowboat", "portable ram": "portable ram",
               "silver coffer": "silver coffer (500 gp)"}
_ROBE_GM = {"iron door": "an iron door (up to 10 x 10 ft, barred on the side the PC picks) fixed in an opening they "
                         "can reach",
            "pit": "an open 10-ft-cube pit on the ground within 10 ft",
            "window": "a 2 x 4 ft window (up to 2 ft deep) in a wall they can reach",
            "spell scroll": "a Spell Scroll of a level 1, 2 or 3 spell of the PC's choice (the GM gives it)"}


def _robe(state, dice, name, key, data, what, target):
    """Pull a patch off and it becomes real; /use it alone lists them."""
    ch = state.character
    entry = f"{name}: patches"
    patches = ch.choices.get(entry)
    if patches is None:  # (first look: two of each basic patch, and 4d4 rolled ones)
        r = dice.roll("4d4")
        rolls = [dice.roll("1d100").total for _ in range(r.total)]
        extra = [next(p for most, p in _ROBE_TABLE if n <= most) for n in rolls]
        patches = ", ".join(sorted(_ROBE_BASICS * 2 + extra))
        ch.choices[entry] = patches
    left = patches.split(", ") if patches else []
    if not what:
        counts = {p: left.count(p) for p in dict.fromkeys(left)}
        return [info("🧥 The robe's patches: " + ", ".join(f"{p}" + (f" ×{n}" if n > 1 else "")
                                                         for p, n in counts.items())
                     + f". Pull one off: /use {name} <patch>.")]
    pick = next((p for p in left if p == what), None) or next((p for p in left if what in p), None)
    if not pick:
        return [error(f"The robe has no '{what}' patch. Its patches: {', '.join(dict.fromkeys(left))}.")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    left.remove(pick)
    ch.choices[entry] = ", ".join(left)
    events = [info(f"🧥 You pull off the {pick} patch, and it becomes real.", f"PC detaches a robe of useful items "
                                                                             f"patch: {_ROBE_GM.get(pick, pick)}")]
    if pick == "bag of 100 gp":
        ch.copper += 100 * 100
    elif pick == "10 gems":
        ch.add_item("gem (100 gp)", 10)
    elif pick == "4 potions of healing":
        ch.add_item("potion of healing", 4)
    elif pick in ("2 mastiffs", "riding horse"):
        from . import combat as C
        kind, n = ("mastiff", 2) if pick == "2 mastiffs" else ("riding horse", 1)
        C.summon_item(state, key, kind, n, LONG)
        events.append(info("   They're yours now, real and friendly."))
    elif pick in _ROBE_ITEMS:
        ch.add_item(_ROBE_ITEMS[pick])
    if not left:
        ch.remove_item(name)
        ch.choices.pop(entry, None)
        ch.add_item("robe")
        events.append(info("   That was the last patch: it's just a robe now.", "The robe of useful items is now "
                                                                               "an ordinary robe"))
    return events


# ── Deck of Illusions ────────────────────────────────────────────────────────

# Treasure the Ruin card takes (not magic items): gems, jewelry, art.
_RICHES = re.compile(r"\b(gems?|jewel\w*|ruby|rubies|emeralds?|sapphires?|diamonds?|pearls?|opals?|amethysts?|"
                     r"topaz|garnets?|jade|necklace|bracelet|brooch|crown|tiara|chalice|idol|statuette|painting|"
                     r"tapestry|gold bars?|silver bars?|art object)\b")
_ILLUSIONS = ["adult red dragon", "archmage", "assassin", "bandit captain", "basilisk", "berserker",
              "bugbear warrior", "cloud giant", "druid", "erinyes", "ettin", "fire giant", "frost giant",
              "gnoll warrior", "goblin warrior", "guardian naga", "hill giant", "hobgoblin warrior", "incubus",
              "iron golem", "knight", "kobold warrior", "lich", "medusa", "night hag", "ogre", "oni", "priest",
              "succubus", "troll", "veteran warrior", "wyvern"]


def _illusions(state, dice, name, key, data, what, target):
    """Draw a card at random: an illusion of a creature that can do no harm."""
    ch = state.character
    entry = f"{name}: cards"
    cards = ch.choices.get(entry)
    if cards is None:  # (a found deck is missing 1d20 - 1 of its 34)
        cards = 34 - (dice.roll("1d20").total - 1)
    err = _spend(state, "action")
    if err:
        return [error(err)]
    r = dice.roll("1d100")
    who = "you" if r.total >= 97 else _ILLUSIONS[(r.total - 1) // 3]
    cards -= 1
    ch.choices[entry] = cards
    events = [Event("roll", f"🎲 Deck of Illusions · {r.detail()}"),
              info(f"🃏 You throw the card down, and an illusion of {'yourself' if who == 'you' else 'a ' + titled(who)}"
                   " rises over it. It looks real, but it can't hurt anyone.",
                   f"Deck of Illusions: an illusory {'copy of the PC' if who == 'you' else who} appears within 30 ft. "
                   "It looks and acts real but can do no harm; physical contact or a DC 15 INT (Investigation) "
                   "check reveals it. The PC can move it within 30 ft of its card (an action, within 120 ft). It "
                   "lasts until the card is moved or it's dispelled")]
    if cards <= 0:
        ch.remove_item(name)
        ch.choices.pop(entry, None)
        events.append(info("   That was the last card.", "The deck of illusions is used up"))
    else:
        events.append(info(f"   [dim]{cards} card{'s' if cards > 1 else ''} left.[/dim]"))
    return events


# ── Mysterious Deck ──────────────────────────────────────────────────────────

_DECK_22 = [(5, "balance"), (10, "comet"), (14, "donjon"), (18, "euryale"), (23, "fates"), (27, "flames"),
            (31, "fool"), (36, "gem"), (41, "jester"), (46, "key"), (51, "knight"), (56, "moon"), (60, "puzzle"),
            (64, "rogue"), (68, "ruin"), (73, "sage"), (77, "skull"), (82, "star"), (87, "sun"), (91, "talons"),
            (96, "throne"), (100, "void")]
_DECK_13 = [(8, "euryale"), (16, "flames"), (24, "jester"), (32, "key"), (40, "knight"), (48, "moon"),
            (56, "rogue"), (64, "ruin"), (72, "skull"), (80, "star"), (88, "sun"), (96, "throne"), (100, "void")]
_ABILITIES = ["STR", "DEX", "CON", "INT", "WIS", "CHA"]

# Cards the GM plays out: (what the player reads, the GM's note)
_DECK_GM = {
    "comet": (
        ("A comet streaks across the card. Next fight, pick one enemy as your foe: defeat it yourself and fate"
         " smiles on you for a year."),
        ("Comet: next combat vs hostiles, the PC picks one foe at Initiative; if the PC drops it to 0 HP "
         "themselves, they have Advantage on Death Saving Throws for 1 year")),
    "donjon": (
        "The world folds away. You're sealed in a sphere outside the world, frozen, until someone finds you.",
        ("Donjon: the PC is entombed in suspended animation in an extradimensional sphere, with everything "
         "they carry (not artifacts). Only a Wish reveals where; they draw no more cards")),
    "fates": (
        ("Threads of fate glimmer around you: once before you die, you may undo one event as if it never "
         "happened."),
        ("Fates: once, any time before they die, the PC can erase one event as if it never happened (this can "
         "also end the Euryale curse)")),
    "flames": (
        ("A devil's laugh echoes. A powerful devil now hates you, and will torment you before it tries to end "
         "you."),
        "Flames: a powerful devil becomes the PC's enemy until one of them dies"),
    "key": (
        "A magic weapon appears in your hand!",
        "Key: the GM gives the PC a rare or rarer magic weapon they're proficient with"),
    "moon": (
        "The card shines silver: you can cast Wish {n} time{s}.",
        "Moon: the PC can cast Wish {n} time{s} (the GM plays out each)"),
    "rogue": (
        "A shadow crosses the card. Someone, you don't know who, now wants you ruined.",
        ("Rogue: an NPC of the GM's choice secretly becomes hostile to the PC, until a Wish or divine "
         "intervention ends it")),
    "sage": (
        "A calm voice: within the next year, you may ask one question in meditation and hear the truth.",
        "Sage: once within a year, the PC can ask a question in meditation and get a truthful answer"),
    "skull": (
        ("A ghostly skeleton in a black robe rises, a spectral scythe in its hands: an Avatar of Death, and it"
         " wants only you."),
        ("Skull: an Avatar of Death appears next to the PC and attacks only them (AC 20, HP half the PC's max,"
         " speed 60 and fly 60, immune to necrotic and poison; Multiattack: half the PC's proficiency bonus "
         "(rounded up) Reaping Scythe attacks, each an automatic hit for 1d8+3 slashing + 1d8 necrotic). An "
         "ally who damages it summons a second one for themselves. Anyone it kills can't be brought back")),
    "void": (
        "Your soul is torn from your body, and your body falls still.",
        ("Void: the PC's soul is trapped in an object somewhere the GM chooses, guarded by powerful beings; "
         "their body is inert. A Wish only reveals where; they draw no more cards")),
}


def _deck(state, dice, name, key, data, what, target):
    """Declare how many cards (/use it draw N), then draw them one by one."""
    ch = state.character
    entry = f"{name}: draws"
    words = what.split()
    declared: list[Event] = []
    if words[:1] == ["draw"] and len(words) > 1 and words[1].isdigit():
        n = int(words[1])
        if not 1 <= n <= 22:
            return [error("Say how many cards you'll draw: 1 or more.")]
        if ch.choices.get(entry, 0) > 0:
            return [error(f"You've already said how many: {ch.choices[entry]} more to draw (/use {name}).")]
        ch.choices[entry] = n
        declared = [info(f"🂠 You declare you'll draw {n} card{'s' if n > 1 else ''}. There's no taking it back."
                         + (f" (/use {name} for each of the rest.)" if n > 1 else ""),
                         f"PC declares {n} draws from the mysterious deck: each must come within an hour of the "
                         "last, or the rest fly out on their own and take effect at once")]  # (and draws the first)
    left = ch.choices.get(entry, 0)
    if left <= 0:
        return [error(f"First say how many cards you'll draw (/use {name} draw <N>): you must draw them all.")]
    size = ch.choices.get(f"{name}: size")
    if size is None:  # (three in four decks have 13 cards, the rest 22)
        size = 13 if dice.roll("1d4").total <= 3 else 22
        ch.choices[f"{name}: size"] = size
    gone = (ch.choices.get(f"{name}: gone") or "").split(", ")
    table = _DECK_13 if size == 13 else _DECK_22
    while True:
        r = dice.roll("1d100")
        card = next(c for most, c in table if r.total <= most)
        if card not in gone:  # (the Fool and the Jester leave the deck for good)
            break
    ch.choices[entry] = left - 1
    events = [Event("roll", f"🎲 Mysterious Deck · {r.detail()}"),
              Event("info", f"🂠 You draw... [b]{card.title()}[/b].", f"PC draws {card.title()} from the mysterious "
                                                                     "deck")]
    events += _card(state, dice, name, card)
    if card in ("fool", "jester"):
        ch.choices[f"{name}: gone"] = ", ".join([g for g in gone if g] + [card])
    if card in ("donjon", "void", "talons") or ch.choices.get(entry, 0) <= 0:
        ch.choices.pop(entry, None)
    left = ch.choices.get(entry, 0)
    if left:
        events.append(info(f"   [dim]{left} more to draw.[/dim]"))
    return declared + events


def _raise(state: GameState, title: str, most: int) -> str | None:
    """Ask which ability goes up by 2 (to at most `most`)."""
    ch = state.character
    pick = actions.choose(title, f"Raise which ability by 2 (to at most {most})?",
                          [f"{a} ({ch.abilities[a]})" for a in _ABILITIES])
    ab = _ABILITIES[pick]
    if ch.abilities[ab] >= most:
        return None
    ch.abilities[ab] = min(most, ch.abilities[ab] + 2)
    return ab


def _card(state: GameState, dice: Dice, name: str, card: str) -> list[Event]:
    ch = state.character
    entry = f"{name}: draws"
    if card in _DECK_GM:
        n = dice.roll("1d3").total if card == "moon" else 0
        text, gm = (t.format(n=n, s="s" if n != 1 else "") for t in _DECK_GM[card])
        if card == "moon":
            ch.choices["moon wishes"] = n
        return [info(text, gm)]
    if card in ("balance", "star"):
        most = 22 if card == "balance" else 24
        if card == "balance" and actions.choose("🂠 Balance", "Trade 2 points of one ability for 2 more in another "
                                                "(to at most 22)? You can't lower one that's 5 or less.",
                                                ["Trade", "Leave my abilities as they are"]) == 1:
            return [info("   You leave things as they are.", "Balance: the PC chose no change")]
        up = _raise(state, f"🂠 {card.title()}", most)
        up = (up,) if up else None
        if not up:
            return [info("   That ability can't go any higher: nothing changes.", f"{card.title()}: no change")]
        if card == "balance":
            downs = [a for a in _ABILITIES if a != up[0] and ch.abilities[a] > 5]
            low = downs[actions.choose("🂠 Balance", "Lower which ability by 2?",
                                       [f"{a} ({ch.abilities[a]})" for a in downs])] if downs else None
            if not low:
                ch.abilities[up[0]] -= 2
                return [info("   Nothing could be lowered: nothing changes.", "Balance: no change")]
            ch.abilities[low] -= 2
            return [info(f"   Your {up[0]} rises to {ch.abilities[up[0]]}, and your {low} falls to "
                         f"{ch.abilities[low]}.", f"Balance: PC's {up[0]} +2, {low} -2")]
        return [info(f"   ⭐ Your {up[0]} rises to {ch.abilities[up[0]]}!", f"Star: PC's {up[0]} +2 "
                                                                         f"({ch.abilities[up[0]]})")]
    if card == "euryale":
        ch.choices["euryale"] = 1
        return [info("   A medusa's face glares from the card: you're cursed, -2 to every saving throw. Only a god "
                     "or the Fates card can lift it.", "Euryale: PC has -2 on saving throws for good (only a god or "
                                                       "the Fates card ends it)")]
    if card == "fool":
        _put_on(state, "fool", 72 * 60, name)
        ch.choices[entry] = ch.choices.get(entry, 0) + 1
        return [info("   🃏 Disadvantage on your D20 Tests for 72 hours. And you must draw again (it doesn't count).",
                     "Fool: PC has Disadvantage on D20 Tests for 72 hours, and draws one more card (not declared)")]
    if card == "jester":
        if actions.choose("🃏 Jester", "Advantage on your D20 Tests for 72 hours, or draw two more cards?",
                          ["Advantage for 72 hours", "Draw two more cards"]) == 1:
            ch.choices[entry] = ch.choices.get(entry, 0) + 2
            return [info("   You may draw two more cards.", "Jester: PC may draw two more cards")]
        _put_on(state, "jester", 72 * 60, name)
        return [info("   🃏 Advantage on your D20 Tests for 72 hours!", "Jester: PC has Advantage on D20 Tests for "
                                                                       "72 hours")]
    if card == "gem":
        ch.add_item("gem (1,000 gp)", 50)
        return [info("   💎 Fifty gems worth 1,000 gp each tumble at your feet!", "Gem: PC gains 50 gems (1,000 gp "
                                                                                "each)")]
    if card == "knight":
        from . import combat as C
        C.summon_item(state, "mysterious deck", "knight", 1, LONG)
        return [info("   🛡 A Knight appears and kneels: fate brought you together, and they'll serve you until "
                     "death.", "Knight: a loyal Knight NPC joins the PC (give them a name and story together)")]
    if card == "puzzle":
        pick = actions.choose("🂠 Puzzle", "Your mind twists. Which drops by 1d4 + 1?", ["Intelligence", "Wisdom"])
        ab = ["INT", "WIS"][pick]
        r = dice.roll("1d4+1")
        ch.abilities[ab] = max(1, ch.abilities[ab] - r.total)
        more = actions.choose("🂠 Puzzle", "You may draw one more card. Draw it?", ["Draw one more", "No"]) == 0
        if more:
            ch.choices[entry] = ch.choices.get(entry, 0) + 1
        return [Event("roll", f"   Puzzle · {r.detail()}: your {ab} falls to {ch.abilities[ab]}.",
                      f"Puzzle: PC's {ab} -{r.total}" + ("; they draw one more" if more else ""))]
    if card == "ruin":
        ch.copper = 0
        riches = [i.name for i in ch.inventory if _RICHES.search(i.name) and not I.find(i.name)]
        for n in riches:
            ch.inventory = [i for i in ch.inventory if i.name != n]
        lost = f" ({', '.join(riches)} too)" if riches else ""
        return [info(f"   Your coins and riches are gone{lost}, and anything else you own (not magic items).",
                     "Ruin: all the PC's wealth that isn't magic items is lost: coins, gems, property, land")]
    if card == "sun":
        ch.choices["sun"] = 1
        ch.temp_hp = max(ch.temp_hp, 10)
        return [info("   ☀ Warmth fills you: 10 temporary HP now, and every dawn for the rest of your life. A magic "
                     "item appears on you too.", "Sun: the GM gives the PC a magic item; 10 temp HP each dawn for "
                                                 "life")]
    if card == "talons":
        lost = [it.name for it in ch.inventory if _is_magic(it.name)]
        for n in lost:
            ch.remove_item(n, ch.find_item(n).qty)
        ch.attuned = [a for a in ch.attuned if a not in lost]
        ch.armor = None if ch.armor in lost else ch.armor
        ch.weapon = None if ch.weapon in lost else ch.weapon
        return [info("   Every magic thing you carry crumbles to dust" + (f": {', '.join(lost)}." if lost else "."),
                     f"Talons: all the PC's magic items disintegrate ({', '.join(lost) or 'none'})")]
    if card == "throne":
        skills = ["history", "insight", "intimidation", "persuasion"]
        sk = skills[actions.choose("👑 Throne", "Gain proficiency and Expertise in which?",
                                   [s.title() for s in skills])]
        if sk not in ch.skill_profs:
            ch.skill_profs.append(sk)
        if sk not in ch.expertise:
            ch.expertise.append(sk)
        return [info(f"   👑 Expertise in {sk.title()}, and a small keep is rightly yours, if you can clear out "
                     "the monsters living in it.", f"Throne: PC gains proficiency and Expertise in {sk}, and owns a "
                                                   "small keep the GM places, overrun by monsters")]
    return []


def _is_magic(name: str) -> bool:
    return bool(I.find(name) or I.find_potion(name) or I.armor_of(name) or I.weapon_of(name) or I.ammo_of(name)
                or "spell scroll" in name.lower())


POWERS = {"feather": _feather, "candle": _candle, "compel": _compel, "hat": _hat, "robe": _robe,
          "illusions": _illusions, "deck": _deck}

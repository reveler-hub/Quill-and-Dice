"""Weapons, armor, potions and throwables (2024 fifth edition rules, SRD 5.2.1, CC BY 4.0).

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1")
by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1
is licensed under the Creative Commons Attribution 4.0 International License.
"""

import re


def _w(damage, dtype, cat, props, mastery, ammo=None, versatile=None):
    w = {"damage": damage, "type": dtype, "cat": cat, "props": props, "mastery": mastery}
    if ammo:
        w["ammo"] = ammo
    if versatile:
        w["versatile"] = versatile
    return w


# "ranged" marks Ranged weapons (they need ammunition). Thrown melee weapons keep "thrown".
WEAPONS: dict[str, dict] = {
    # Simple melee
    "club":           _w("1d4", "bludgeoning", "simple", ["light"], "slow"),
    "dagger":         _w("1d4", "piercing", "simple", ["finesse", "light", "thrown"], "nick"),
    "greatclub":      _w("1d8", "bludgeoning", "simple", ["two-handed"], "push"),
    "handaxe":        _w("1d6", "slashing", "simple", ["light", "thrown"], "vex"),
    "javelin":        _w("1d6", "piercing", "simple", ["thrown"], "slow"),
    "light hammer":   _w("1d4", "bludgeoning", "simple", ["light", "thrown"], "nick"),
    "mace":           _w("1d6", "bludgeoning", "simple", [], "sap"),
    "quarterstaff":   _w("1d6", "bludgeoning", "simple", ["versatile"], "topple", versatile="1d8"),
    "sickle":         _w("1d4", "slashing", "simple", ["light"], "nick"),
    "spear":          _w("1d6", "piercing", "simple", ["thrown", "versatile"], "sap", versatile="1d8"),
    # Simple ranged
    "dart":           _w("1d4", "piercing", "simple", ["finesse", "thrown"], "vex"),
    "light crossbow": _w("1d8", "piercing", "simple", ["ranged", "loading", "two-handed"], "slow", ammo="bolts"),
    "shortbow":       _w("1d6", "piercing", "simple", ["ranged", "two-handed"], "vex", ammo="arrows"),
    "sling":          _w("1d4", "bludgeoning", "simple", ["ranged"], "slow", ammo="sling bullets"),
    # Martial melee
    "battleaxe":      _w("1d8", "slashing", "martial", ["versatile"], "topple", versatile="1d10"),
    "flail":          _w("1d8", "bludgeoning", "martial", [], "sap"),
    "glaive":         _w("1d10", "slashing", "martial", ["heavy", "reach", "two-handed"], "graze"),
    "greataxe":       _w("1d12", "slashing", "martial", ["heavy", "two-handed"], "cleave"),
    "greatsword":     _w("2d6", "slashing", "martial", ["heavy", "two-handed"], "graze"),
    "halberd":        _w("1d10", "slashing", "martial", ["heavy", "reach", "two-handed"], "cleave"),
    "lance":          _w("1d10", "piercing", "martial", ["heavy", "reach", "two-handed"], "topple"),
    "longsword":      _w("1d8", "slashing", "martial", ["versatile"], "sap", versatile="1d10"),
    "maul":           _w("2d6", "bludgeoning", "martial", ["heavy", "two-handed"], "topple"),
    "morningstar":    _w("1d8", "piercing", "martial", [], "sap"),
    "pike":           _w("1d10", "piercing", "martial", ["heavy", "reach", "two-handed"], "push"),
    "rapier":         _w("1d8", "piercing", "martial", ["finesse"], "vex"),
    "scimitar":       _w("1d6", "slashing", "martial", ["finesse", "light"], "nick"),
    "shortsword":     _w("1d6", "piercing", "martial", ["finesse", "light"], "vex"),
    "trident":        _w("1d8", "piercing", "martial", ["thrown", "versatile"], "topple", versatile="1d10"),
    "warhammer":      _w("1d8", "bludgeoning", "martial", ["versatile"], "push", versatile="1d10"),
    "war pick":       _w("1d8", "piercing", "martial", ["versatile"], "sap", versatile="1d10"),
    "whip":           _w("1d4", "slashing", "martial", ["finesse", "reach"], "slow"),
    # Martial ranged
    "blowgun":        _w("1", "piercing", "martial", ["ranged", "loading"], "vex", ammo="needles"),
    "hand crossbow":  _w("1d6", "piercing", "martial", ["ranged", "light", "loading"], "vex", ammo="bolts"),
    "heavy crossbow": _w("1d10", "piercing", "martial", ["ranged", "heavy", "loading", "two-handed"], "push",
                         ammo="bolts"),
    "longbow":        _w("1d8", "piercing", "martial", ["ranged", "heavy", "two-handed"], "slow", ammo="arrows"),
    "musket":         _w("1d12", "piercing", "martial", ["ranged", "loading", "two-handed"], "slow", ammo="bullets"),
    "pistol":         _w("1d10", "piercing", "martial", ["ranged", "loading"], "vex", ammo="bullets"),
}

VERSATILE = {k: w["versatile"] for k, w in WEAPONS.items() if "versatile" in w}

UNARMED = {"damage": "1", "type": "bludgeoning", "cat": "simple", "props": [], "mastery": None}

MASTERIES = {
    "cleave": "Hit a creature with a melee attack and you can attack a second enemy next to it (once per turn). "
              "That second hit doesn't add your ability modifier.",
    "graze": "When you miss, the target still takes damage equal to your ability modifier.",
    "nick": "The extra attack from a Light weapon becomes part of your Attack action, so your bonus action "
            "stays free (once per turn).",
    "push": "On a hit you shove the target up to 10 feet away, out of your reach.",
    "sap": "On a hit, the target has disadvantage on its next attack roll before your next turn.",
    "slow": "On a hit, the target's speed drops by 10 feet until your next turn. Here: a far enemy that's "
            "slowed to under 30 feet has to Dash to reach you, so it can't attack that turn.",
    "topple": "On a hit, the target makes a CON save (DC 8 + your attack modifier + proficiency) or falls Prone.",
    "vex": "On a hit, you have advantage on your next attack roll against that target before the end of your "
           "next turn.",
}

# base AC, category (light: +DEX, medium: +DEX max 2, heavy: no DEX)
ARMOR: dict[str, tuple[int, str]] = {
    "padded": (11, "light"), "leather": (11, "light"), "studded leather": (12, "light"),
    "hide": (12, "medium"), "chain shirt": (13, "medium"), "scale mail": (14, "medium"),
    "breastplate": (14, "medium"), "half plate": (15, "medium"),
    "ring mail": (14, "heavy"), "chain mail": (16, "heavy"), "splint": (17, "heavy"), "plate": (18, "heavy"),
}
METAL_ARMOR = {"chain shirt", "scale mail", "breastplate", "half plate", "ring mail", "chain mail", "splint", "plate"}
NOT_METAL = {"club", "greatclub", "quarterstaff", "sling", "shortbow", "longbow", "whip", "blowgun", "net",
             "unarmed strike"}  # (weapons a rust monster's antennae can't rust)
STEALTH_DISADVANTAGE = {"padded", "scale mail", "half plate", "ring mail", "chain mail", "splint", "plate"}
STRENGTH_NEEDED = {"chain mail": 13, "splint": 15, "plate": 15}

# Healing potions: drinking or giving one is a Bonus Action in the 2024 rules.
CONSUMABLES: dict[str, dict] = {
    "potion of healing":            {"heal": "2d4+2"},
    "goodberry":                    {"heal": "1", "eat": True},
    "potion of healing (greater)":  {"heal": "4d4+4"},
    "potion of healing (superior)": {"heal": "8d4+8"},
    "potion of healing (supreme)":  {"heal": "10d4+20"},
}
POTION_ALIASES = {"potion of greater healing": "potion of healing (greater)",
                  "potion of superior healing": "potion of healing (superior)",
                  "potion of supreme healing": "potion of healing (supreme)"}

# Thrown in place of one attack of the Attack action. Target within 20 ft makes a DEX save
# (DC 8 + your DEX modifier + proficiency).
THROWABLES: dict[str, dict] = {
    "vial of acid":     {"damage": "2d6", "type": "acid"},
    "alchemist's fire": {"damage": "1d4", "type": "fire", "burning": True},
    "holy water":       {"damage": "2d8", "type": "radiant", "only": ["fiend", "undead"]},
    "flask of oil":     {"oiled": True},
}
THROWABLE_ALIASES = {"acid": "vial of acid", "oil": "flask of oil", "flasks of oil": "flask of oil"}


def clean_name(name: str) -> str:
    """'Potion_of  Healing' -> 'potion of healing': the one spelling an item is stored and checked under."""
    return " ".join(str(name).lower().replace("_", " ").split())


def split_magic(name: str) -> tuple[str, int]:
    """'studded leather +1' -> ('studded leather', 1). Plain names get 0. 'Leather Armor' -> 'leather'."""
    name = clean_name(name)
    m = re.fullmatch(r"(.+?)\s*\+(\d+)", name)
    base, bonus = (m.group(1), int(m.group(2))) if m else (name, 0)
    if base.endswith(" armor") and base[:-6] in ARMOR:
        base = base[:-6]
    if base not in ARMOR and base not in WEAPONS:  # (magic armor: "elven chain" is a chain shirt +1)
        from . import items as I
        special = I.armor_of(base) or I.weapon_of(base)  # (a Staff of the Woodlands is a quarterstaff +2)
        if special and special[0]:
            base, bonus = special[0], bonus + special[1]
    return base, bonus


def stealth_disadvantage(armor: str | None) -> bool:
    """Whether this armor gives Disadvantage on Stealth (mithral never does)."""
    return bool(armor) and split_magic(armor)[0] in STEALTH_DISADVANTAGE and not clean_name(armor).startswith("mithral")


def strength_needed(armor: str | None) -> int | None:
    """The Strength this armor needs (mithral needs none)."""
    if not armor or clean_name(armor).startswith("mithral"):
        return None
    return STRENGTH_NEEDED.get(split_magic(armor)[0])


def weapon(name: str) -> dict | None:
    """Weapon stats with its base name and any magic bonus as 'magic'."""
    base, bonus = split_magic(name)
    w = WEAPONS.get(base)
    return {**w, "base": base, "magic": bonus} if w else None


def armor(name: str) -> tuple[int, str] | None:
    base, bonus = split_magic(name)
    a = ARMOR.get(base)
    return (a[0] + bonus, a[1]) if a else None


def is_light(name: str) -> bool:
    w = weapon(name)
    return bool(w and "light" in w["props"])


def potion(name: str) -> dict | None:
    n = name.lower().strip()
    return CONSUMABLES.get(POTION_ALIASES.get(n, n))


def _magic_potion(name: str) -> bool:
    from . import items as I
    return I.find_potion(name) is not None


def throwable(name: str) -> dict | None:
    n = name.lower().strip()
    return THROWABLES.get(THROWABLE_ALIASES.get(n, n))


# 2024 Spell Scroll: the spell's level sets the save DC and attack bonus when you cast from the scroll.
SCROLL_STATS = {0: (13, 5), 1: (13, 5), 2: (13, 5), 3: (15, 7), 4: (15, 7), 5: (17, 9), 6: (17, 9),
                7: (18, 10), 8: (18, 10), 9: (19, 11)}
_SCROLL = re.compile(r"^(?:spell )?scroll (?:of )?\(?([a-z' ]+?)\)?$")


def scroll_spell(name: str) -> str | None:
    """The spell on a scroll: 'spell scroll (cure wounds)' or 'scroll of cure wounds' -> 'cure wounds'."""
    from . import spells as S
    m = _SCROLL.match(" ".join(name.lower().split()))
    return S.find(m.group(1)) if m else None


def kind_of(name: str) -> str:
    n, _ = split_magic(name)
    if n in WEAPONS:
        return "weapon"
    if n in ARMOR:
        return "armor"
    if n == "shield":
        return "shield"
    if potion(n) or _magic_potion(n):
        return "consumable"
    if throwable(n):
        return "throwable"
    if scroll_spell(n):
        return "scroll"
    return "gear"


# What everyday gear is for, in a few plain words (/inventory). Weapons, armor, potions, thrown flasks and
# scrolls are described from their numbers instead (describe()).
GEAR_NOTES = {
    "arcane focus": "A crystal, orb or wand a wizard, sorcerer or warlock casts spells through",
    "arrows": "Ammunition for a bow", "bolts": "Ammunition for a crossbow", "quiver": "Holds your arrows",
    "ball bearings": "Spill them on the floor: anyone crossing may slip and fall",
    "bedroll": "Sleeping gear for nights outdoors", "blanket": "Keeps you warm at night",
    "book": "Blank pages, or one to read", "spellbook": "A wizard's spells: lose it and you can't prepare new ones",
    "calligrapher's supplies": "Fine inks and pens: for writing and copying documents",
    "caltrops": "Spiked metal bits: scatter them so anyone walking through is hurt and slowed",
    "candle": "Dim light for an hour", "lamp": "Light for 6 hours on a flask of oil",
    "torch": "Bright light for an hour; can also hit for 1 fire damage",
    "hooded lantern": "Light for 6 hours on a flask of oil; close the hood to hide it",
    "tinderbox": "Flint and steel: lights a fire, torch or lamp",
    "costume": "A disguise or stage outfit", "traveler's clothes": "Sturdy clothes for the road",
    "robe": "Simple robes", "mirror": "A small steel mirror: look around corners, signal with sunlight",
    "crowbar": "Pries open doors and crates (Advantage on the STR check)",
    "disguise kit": "Makeup and props to change how you look",
    "druidic focus": "A sprig of mistletoe, a totem or a staff a druid casts spells through",
    "holy symbol": "An amulet or emblem a cleric or paladin casts spells through",
    "flute": "A musical instrument", "lute": "A musical instrument: a bard can cast spells through it",
    "gaming set": "Dice or cards: for gambling and passing the time",
    "healer's kit": "Bandages and salves: steady a dying creature without a Medicine check",
    "herbalism kit": "Tools for gathering herbs and making potions and remedies",
    "ink": "A bottle of ink", "ink pen": "A pen for writing", "parchment": "Sheets to write or draw on",
    "pouch": "A small bag for coins and odds and ends",
    "rations": "A day's dried food each; eat one a day", "waterskin": "Holds a day's water",
    "rope": "50 feet of hempen rope: climb, tie up a prisoner, haul",
    "thieves' tools": "Lockpicks and files: pick locks and disarm traps",
}
_PROPS = {"light": "light (one in each hand)", "finesse": "uses STR or DEX", "thrown": "can be thrown",
          "two-handed": "needs both hands", "heavy": "heavy", "reach": "reaches 10 ft", "loading": "slow to load"}


def describe(name: str) -> str:
    """A short note on what an item is or does, for /inventory. "" when there's nothing to say about it."""
    from . import items as I
    if I.find(name) and not I.armor_of(name):
        return I.describe(name)
    base, bonus = split_magic(name)
    magic = f"+{bonus} magic " if bonus else ""
    w = weapon(name)
    if w:
        bits = [_PROPS[p] for p in w["props"] if p in _PROPS]
        if w.get("versatile"):
            bits.append(f"{w['versatile']} with both hands")
        if "ranged" in w["props"] or w.get("ammo"):
            bits.append(f"shoots {w.get('ammo', 'ammunition')}")
        return f"{magic.capitalize() or ''}{'weapon' if magic else 'Weapon'}: {w['damage']} {w['type']} damage" + (
            f"; {', '.join(bits)}" if bits else "")
    a = armor(name)
    if a:
        ac, kind = a
        dex = {"light": " + DEX", "medium": " + DEX (up to +2)", "heavy": ""}[kind]
        extra = "; noisy (Disadvantage on Stealth)" if stealth_disadvantage(name) else ""
        if strength_needed(name):
            extra += f"; slows you without STR {strength_needed(name)}"
        from . import items as I
        special = I.describe(name)
        return f"{magic.capitalize() or ''}{kind if magic else kind.capitalize()} armor: AC {ac}{dex}{extra}" + (
            f". {special}" if special else "")
    if base == "shield":
        from . import items as I
        special = I.describe(name) if I.find(name) else None  # (a Sentinel Shield)
        return f"+{2 + bonus} AC while you carry it" + (f". {special}" if special else "")
    p = potion(name)
    if p:
        if p.get("eat"):
            return f"Eat one for {p['heal']} HP (a bonus action); it withers after a day"
        return f"Drink for {p['heal']} HP (a bonus action, /use it)"
    if _magic_potion(name):
        from . import items as I
        return I.describe_potion(name) + " (/use it)"
    t = throwable(name)
    if t:
        if t.get("oiled"):
            return "Throw it at a foe: the next fire that hits it burns 5 hotter (/throw it). Lamp fuel too"
        hits = f"{t['damage']} {t['type']}" + (", and it keeps burning" if t.get("burning") else "")
        who = "a " + " or ".join(t["only"]) if t.get("only") else "a foe"
        return f"Throw it at {who}: {hits} (/throw it)"
    spell = scroll_spell(name)
    if spell:
        return f"Read it to cast {spell.title()} once; it crumbles after"
    if base.startswith("book (") and base.endswith(")"):  # "book (prayers)"
        return f"A book of {base[6:-1]}"
    return GEAR_NOTES.get(base, "")

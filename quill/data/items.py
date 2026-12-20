"""Magic items (2024 fifth edition rules, SRD 5.2.1, CC BY 4.0).

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1")
by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1
is licensed under the Creative Commons Attribution 4.0 International License.

Each item: `type` (wondrous item, ring, armor...), `rarity`, `attune` (True, or who may attune: "wizard"...),
`desc` (in plain words, for /inventory) and what it does while it works for you (carried, worn if it's armor,
and attuned if it needs to be):
`ac`: bonus to Armor Class (`unarmored`: only with no armor and no shield); `saves`/`checks`: bonus to saving
throws/ability checks; `score`: [ability, score] it sets, unless yours is higher; `resist`/`immune`: damage
types (`resist: "choice"` is the one in the item's name, "ring of resistance (fire)"); `cond_immune`:
conditions it keeps off; `armor`: armor (the base and bonus come from armor_of: "mithral chain mail" is chain
mail); `choices`: the kinds it comes in, named in brackets after it (one is rolled if none is given).
Weapons, armor and shields +1 to +3 are plain gear with a bonus in the name ("longsword +1").
"""
import re

DAMAGE_TYPES = ["acid", "cold", "fire", "force", "lightning", "necrotic", "poison", "psychic", "radiant", "thunder"]
DRAGONS = {"black": "acid", "blue": "lightning", "brass": "fire", "bronze": "lightning", "copper": "acid",
           "gold": "fire", "green": "poison", "red": "fire", "silver": "cold", "white": "cold"}
GIANT_BELTS = {"hill": (21, "rare"), "frost": (23, "very rare"), "stone": (23, "very rare"),
               "fire": (25, "very rare"), "cloud": (27, "legendary"), "storm": (29, "legendary")}
# The lowest level a hero should find each rarity at (as the rules' treasure tables have them).
RARITY_LEVEL = {"common": 1, "uncommon": 1, "rare": 5, "very rare": 11, "legendary": 17, "artifact": 99}

ITEMS = {
    "cloak of protection": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "ac": 1, "saves": 1,
                            "desc": "+1 to your AC and saving throws while you wear it."},
    "ring of protection": {"type": "ring", "rarity": "rare", "attune": True, "ac": 1, "saves": 1,
                           "desc": "+1 to your AC and saving throws while you wear it."},
    "bracers of defense": {"type": "wondrous item", "rarity": "rare", "attune": True, "ac": 2, "unarmored": True,
                           "desc": "+2 to your AC while you wear no armor and carry no shield."},
    "amulet of health": {"type": "wondrous item", "rarity": "rare", "attune": True, "score": ["CON", 19],
                         "desc": "Your Constitution is 19 while you wear it (more HP too), unless it's higher "
                                 "already."},
    "gauntlets of ogre power": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "score": ["STR", 19],
                                "desc": "Your Strength is 19 while you wear them, unless it's higher already."},
    "headband of intellect": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "score": ["INT", 19],
                              "desc": "Your Intelligence is 19 while you wear it, unless it's higher already."},
    "belt of giant strength": {"type": "wondrous item", "rarity": "rare", "attune": True, "choices": list(GIANT_BELTS),
                               "kind_desc": "Your Strength is {score} while you wear it, unless it's higher already.",
                               "desc": "Your Strength is a giant's while you wear it (hill 21, frost or stone 23, "
                                       "fire 25, cloud 27, storm 29), unless it's higher already."},
    "stone of good luck": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "checks": 1, "saves": 1,
                           "desc": "A polished agate: +1 to your ability checks and saving throws while you carry "
                                   "it."},
    "ring of resistance": {"type": "ring", "rarity": "rare", "resist": "choice", "choices": DAMAGE_TYPES,
                           "kind_desc": "You resist {resist} damage while you wear it.",
                           "desc": "You resist one kind of damage while you wear it (its gemstone shows which)."},
    "periapt of proof against poison": {"type": "wondrous item", "rarity": "rare", "attune": True,
                                        "immune": ["poison"], "cond_immune": ["poisoned"],
                                        "desc": "While you wear it, poison can't hurt you and you can't be "
                                                "Poisoned."},
    # Armor (worn to work): the base armor and its bonus come from armor_of.
    "armor of resistance": {"type": "armor", "rarity": "rare", "attune": True, "armor": True, "resist": "choice",
                            "choices": DAMAGE_TYPES, "kind_desc": "You resist {resist} damage while you wear it.",
                            "desc": "Armor that makes you resist one kind of damage while you wear it."},
    "adamantine armor": {"type": "armor", "rarity": "uncommon", "armor": True, "no_crits": True,
                         "desc": "Armor so hard that a critical hit against you is just a normal hit."},
    "mithral armor": {"type": "armor", "rarity": "uncommon", "armor": True,
                      "desc": "Light, flexible metal: no Disadvantage on Stealth and no Strength needed."},
    "elven chain": {"type": "armor", "rarity": "rare", "armor": True,
                    "desc": "+1 AC, and anyone can wear it well, trained in that armor or not."},
    "dwarven plate": {"type": "armor", "rarity": "very rare", "armor": True,
                      "desc": "+2 AC. (If something shoves you along the ground, the GM may let you hold firm.)"},
    "glamoured studded leather": {"type": "armor", "rarity": "rare", "armor": True,
                                  "desc": "+1 AC, and it can look like clothes or any armor you like (a bonus "
                                          "action, told by the GM)."},
    "dragon scale mail": {"type": "armor", "rarity": "very rare", "attune": True, "armor": True, "dragon_breath": True,
                          "choices": list(DRAGONS),
                          "kind_desc": "+1 AC, Advantage on saves against a dragon's breath, and you resist {resist} "
                                       "damage. Once a day it can sense the nearest {choice} dragon (the GM tells "
                                       "you).",
                          "desc": "+1 AC, Advantage on saves against a dragon's breath, and you resist the damage "
                                  "of the dragon it came from. Once a day it can sense the nearest such dragon "
                                  "(the GM tells you)."},
    "armor of invulnerability": {"type": "armor", "rarity": "legendary", "attune": True, "armor": True,
                                 "resist": ["bludgeoning", "piercing", "slashing"],
                                 "desc": "Plate: you resist bludgeoning, piercing and slashing damage."},
}

_ALIASES = {"luckstone": "stone of good luck", "stone of good luck (luckstone)": "stone of good luck"}
_BELT = re.compile(r"belt of (\w+) giant strength")
_RESISTANCE_ARMOR = re.compile(r"(.+?) (?:armor )?of resistance \((\w+)\)")


def _clean(name: str) -> str:
    return " ".join(str(name).lower().replace("_", " ").replace("’", "'").split())


def find(name: str) -> tuple[str, str | None] | None:
    """A magic item's key and its kind, if it comes in several: 'ring of resistance (fire)' -> ('ring of
    resistance', 'fire'), 'belt of hill giant strength' -> ('belt of giant strength', 'hill'). None for anything
    that isn't one."""
    n = _clean(name)
    n = re.sub(r"\s*\+\d$", "", n)
    n = _ALIASES.get(n, n)
    if n in ITEMS:
        return n, None
    m = _BELT.fullmatch(n)
    if m and m.group(1) in GIANT_BELTS:
        return "belt of giant strength", m.group(1)
    m = re.fullmatch(r"(.+?) \(([a-z ]+)\)", n)
    if m and m.group(1) in ITEMS and m.group(2) in ITEMS[m.group(1)].get("choices", ()):
        return m.group(1), m.group(2)
    m = _RESISTANCE_ARMOR.fullmatch(n)
    if m and m.group(2) in DAMAGE_TYPES and _base(m.group(1)):
        return "armor of resistance", m.group(2)
    for metal in ("mithral", "adamantine"):
        if n.startswith(metal + " ") and _base(n[len(metal) + 1:]) not in (None, "hide", "padded", "leather",
                                                                         "studded leather"):
            return f"{metal} armor", None
    if n in ("elven chain mail", "elven chain shirt"):
        return "elven chain", None
    if n == "dwarven half plate":
        return "dwarven plate", None
    return None


def _base(name: str) -> str | None:
    from . import equipment as E
    n = re.sub(r" armor$", "", name)
    return n if n in E.ARMOR else None


def armor_of(name: str) -> tuple[str, int] | None:
    """The plain armor a magic armor is, and its bonus to AC: 'elven chain' -> ('chain shirt', 1)."""
    n = _clean(name)
    found = find(n)
    if not found or not ITEMS[found[0]].get("armor"):
        return None
    key, _ = found
    if key in ("mithral armor", "adamantine armor"):
        return _base(n.split(" ", 1)[1]), 0
    if key == "armor of resistance":
        return _base(_RESISTANCE_ARMOR.fullmatch(n).group(1)), 0
    return {"elven chain": ("chain mail" if n == "elven chain mail" else "chain shirt", 1),
            "dwarven plate": ("half plate" if n == "dwarven half plate" else "plate", 2),
            "glamoured studded leather": ("studded leather", 1), "dragon scale mail": ("scale mail", 1),
            "armor of invulnerability": ("plate", 0)}[key]


def rarity(name: str) -> str | None:
    found = find(name)
    if not found:
        return None
    key, choice = found
    if key == "belt of giant strength" and choice:
        return GIANT_BELTS[choice][1]
    return ITEMS[key]["rarity"]


def describe(name: str) -> str | None:
    found = find(name)
    if not found:
        return None
    key, choice = found
    data = ITEMS[key]
    who = f" by a {data['attune']}" if isinstance(data.get("attune"), str) else ""
    text = data["desc"]
    if choice and data.get("kind_desc"):
        text = data["kind_desc"].format(choice=choice, resist=" and ".join(resists(key, choice)),
                                        score=(score(key, choice) or ("", ""))[1])
    return text + (f" Needs attuning{who} (/attune)." if data.get("attune") else "")


def resists(key: str, choice: str | None) -> list[str]:
    """The damage types an item makes you resist."""
    data = ITEMS[key]
    if key == "dragon scale mail":
        return [DRAGONS[choice]] if choice else []
    r = data.get("resist", [])
    return ([choice] if choice else []) if r == "choice" else list(r)


def score(key: str, choice: str | None) -> tuple[str, int] | None:
    """The ability score an item sets: ('STR', 21) for a hill giant's belt."""
    if key == "belt of giant strength":
        return ("STR", GIANT_BELTS[choice][0]) if choice else None
    s = ITEMS[key].get("score")
    return (s[0], s[1]) if s else None

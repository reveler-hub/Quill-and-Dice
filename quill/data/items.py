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
        return potion_rarity(name)
    key, choice = found
    if key == "belt of giant strength" and choice:
        return GIANT_BELTS[choice][1]
    return ITEMS[key]["rarity"]


def unrolled_kinds(name: str) -> list[str]:
    """The kinds a magic item or potion comes in, if it's named without one ('ring of resistance'): one is
    rolled when it's given. [] otherwise."""
    found = find(name)
    if found and not found[1]:
        return list(ITEMS[found[0]].get("choices", []))
    found = find_potion(name)
    return list(POTIONS[found[0]].get("choices", [])) if found and not found[1] else []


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


# Potions and oils: used up when drunk or rubbed on (/use). `effect`: what it does to you for `minutes` (a dice
# expression for hours of it: "1d4*60"); `oil`: minutes it takes to rub on (not in a fight); `choices`: kinds, as
# above. The rest of what each does is in potions.drink.
GIANT_POTIONS = {"hill": (21, "uncommon"), "frost": (23, "rare"), "stone": (23, "rare"), "fire": (25, "rare"),
                 "cloud": (27, "very rare"), "storm": (29, "legendary")}
HEALING_RARITY = {"potion of healing": "common", "potion of healing (greater)": "uncommon",
                  "potion of healing (superior)": "rare", "potion of healing (supreme)": "very rare"}
POTIONS = {
    "elixir of health": {"rarity": "rare",
                         "desc": "Drink it to end Blinded, Deafened, Paralyzed and Poisoned, and any magical "
                                 "sickness."},
    "oil of etherealness": {"rarity": "rare", "oil": 10, "effect": "etherealness", "minutes": 60,
                            "desc": "Rub it on (10 minutes) and you step into the Ethereal Plane for an hour, as the "
                                    "Etherealness spell: through walls, unseen and untouchable."},
    "oil of sharpness": {"rarity": "very rare", "oil": 1,
                         "desc": "Coat a plain slashing or piercing melee weapon with it (a minute) and it becomes "
                                 "a +3 weapon for good."},
    "oil of slipperiness": {"rarity": "uncommon", "oil": 10, "effect": "freedom of movement", "minutes": 480,
                            "desc": "Rub it on (10 minutes) and nothing can Paralyze or Restrain you for 8 hours, as "
                                    "Freedom of Movement. Or pour it out as a patch of Grease (tell the GM)."},
    "philter of love": {"rarity": "uncommon",
                        "desc": "Drink it and the next creature you see within 10 minutes charms you, for an hour."},
    "potion of animal friendship": {"rarity": "uncommon",
                                    "desc": "Drink it to cast Animal Friendship on up to three beasts (DC 13): each "
                                            "that fails is charmed by you for 24 hours."},
    "potion of clairvoyance": {"rarity": "rare", "effect": "clairvoyance", "minutes": 10,
                               "desc": "Drink it to see or hear through an invisible sensor up to a mile away for "
                                       "10 minutes, as Clairvoyance."},
    "potion of climbing": {"rarity": "common", "effect": "climbing", "minutes": 60,
                           "desc": "Drink it to climb at your full speed for an hour, with Advantage on Athletics "
                                   "checks to climb."},
    "potion of diminution": {"rarity": "rare", "effect": "reduce", "minutes": "1d4*60",
                             "desc": "Drink it to shrink a size for 1d4 hours, as Reduce: Disadvantage on Strength "
                                     "checks and saves, and your weapons do 1d4 less damage."},
    "potion of flying": {"rarity": "very rare", "effect": "fly", "minutes": 60,
                         "desc": "Drink it to fly at your speed for an hour (you can hover). If you're in the air "
                                 "when it wears off, you fall."},
    "potion of gaseous form": {"rarity": "rare", "effect": "gaseous form", "minutes": 60,
                               "desc": "Drink it to become a misty cloud for an hour, as Gaseous Form."},
    "potion of giant strength": {"rarity": "uncommon", "effect": "giant strength", "minutes": 60,
                                 "choices": list(GIANT_POTIONS),
                                 "kind_desc": "Drink it and your Strength is {score} for an hour, unless it's higher "
                                              "already.",
                                 "desc": "Drink it and your Strength is a giant's for an hour (hill 21, frost or "
                                         "stone 23, fire 25, cloud 27, storm 29), unless it's higher already."},
    "potion of growth": {"rarity": "uncommon", "effect": "enlarge", "minutes": 10,
                         "desc": "Drink it to grow a size for 10 minutes, as Enlarge: Advantage on Strength checks "
                                 "and saves, and your weapons do 1d4 more damage."},
    "potion of heroism": {"rarity": "rare", "effect": "bless", "minutes": 60,
                          "desc": "Drink it for 10 temporary HP and Bless (+1d4 to attacks and saves) for an hour."},
    "potion of invisibility": {"rarity": "rare", "effect": "invisibility", "minutes": 60,
                               "desc": "Drink it to turn invisible for an hour, until you attack, deal damage or "
                                       "cast a spell."},
    "potion of invulnerability": {"rarity": "rare", "effect": "invulnerability", "minutes": 1,
                                  "desc": "Drink it to resist all damage for a minute."},
    "potion of longevity": {"rarity": "very rare",
                            "desc": "Drink it to grow 1d6 + 6 years younger (never under 13). Each one after the "
                                    "first has a growing chance to age you instead."},
    "potion of mind reading": {"rarity": "rare", "effect": "detect thoughts", "minutes": 10,
                               "desc": "Drink it to read surface thoughts for 10 minutes, as Detect Thoughts (DC "
                                       "13)."},
    "potion of poison": {"rarity": "uncommon",
                         "desc": "Poison made to look like a helpful potion: 4d6 poison damage, and a DC 13 "
                                 "Constitution save or you're Poisoned for an hour."},
    "potion of resistance": {"rarity": "uncommon", "effect": "resistance", "minutes": 60, "choices": DAMAGE_TYPES,
                             "kind_desc": "Drink it to resist {choice} damage for an hour.",
                             "desc": "Drink it to resist one kind of damage for an hour."},
    "potion of speed": {"rarity": "very rare", "effect": "haste", "minutes": 1,
                        "desc": "Drink it for a minute of Haste: +2 AC, Advantage on Dexterity saves and an extra "
                                "action each turn, with no weariness after."},
    "potion of vitality": {"rarity": "very rare", "effect": "vitality", "minutes": 1440,
                           "desc": "Drink it to end your exhaustion and Poisoned, and for 24 hours every Hit Die you "
                                   "spend heals its most."},
    "potion of water breathing": {"rarity": "uncommon", "effect": "water breathing", "minutes": 1440,
                                  "desc": "Drink it to breathe underwater for 24 hours."},
}
# What each potion effect does while it lasts, for the GM.
POTION_EFFECTS = {
    "etherealness": "on the Ethereal Plane: passes through walls, unseen, can't touch or be touched by the world",
    "freedom of movement": "can't be Paralyzed or Restrained; difficult terrain doesn't slow them",
    "clairvoyance": "sees or hears through a sensor up to a mile away",
    "climbing": "climbs at full speed, Advantage on Athletics checks to climb",
    "reduce": "one size smaller: Disadvantage on Strength checks and saves, weapons do 1d4 less",
    "fly": "flies at their speed and can hover (falls if aloft when it ends)",
    "gaseous form": "a misty cloud: flies 10 feet, slips through cracks, can't attack, cast or talk",
    "giant strength": "Strength {score}",
    "enlarge": "one size bigger: Advantage on Strength checks and saves, weapons do 1d4 more",
    "bless": "+1d4 to attack rolls and saving throws",
    "invisibility": "invisible until they attack, deal damage or cast a spell",
    "invulnerability": "resists all damage",
    "detect thoughts": "reads surface thoughts (DC 13)",
    "resistance": "resists {choice} damage",
    "haste": "+2 AC, Advantage on DEX saves, an extra action each turn (no lethargy after)",
    "vitality": "each Hit Die spent heals its most",
    "water breathing": "breathes underwater",
}
_HEALING = re.compile(r"potion of (greater|superior|supreme) healing")


def find_potion(name: str) -> tuple[str, str | None] | None:
    """A magic potion's key and kind: 'potion of giant strength (hill)' -> ('potion of giant strength', 'hill');
    'potion of hill giant strength' too. Potions of Healing aren't here (equipment.CONSUMABLES heals)."""
    n = _clean(name)
    if n in POTIONS:
        return n, None
    m = re.fullmatch(r"potion of (\w+) giant strength", n)
    if m and m.group(1) in GIANT_POTIONS:
        return "potion of giant strength", m.group(1)
    m = re.fullmatch(r"potion of (\w+) resistance", n)
    if m and m.group(1) in DAMAGE_TYPES:
        return "potion of resistance", m.group(1)
    m = re.fullmatch(r"(.+?) \(([a-z ]+)\)", n)
    if m and m.group(1) in POTIONS and m.group(2) in POTIONS[m.group(1)].get("choices", ()):
        return m.group(1), m.group(2)
    return None


def potion_rarity(name: str) -> str | None:
    """How rare a potion is, the healing ones too."""
    n = _clean(name)
    m = _HEALING.fullmatch(n)
    n = f"potion of healing ({m.group(1)})" if m else n
    if n in HEALING_RARITY:
        return HEALING_RARITY[n]
    found = find_potion(n)
    if not found:
        return None
    key, choice = found
    if key == "potion of giant strength" and choice:
        return GIANT_POTIONS[choice][1]
    return POTIONS[key]["rarity"]


def describe_potion(name: str) -> str | None:
    found = find_potion(name)
    if not found:
        return None
    key, choice = found
    data = POTIONS[key]
    if choice and data.get("kind_desc"):
        return data["kind_desc"].format(choice=choice, score=GIANT_POTIONS.get(choice, ("",))[0])
    return data["desc"]


def potion_effect_text(effect: str) -> str:
    """'giant strength (hill)' -> 'Strength 21', for the GM's list of what's on the hero."""
    m = re.fullmatch(r"(.+?) \((\w+)\)", effect)
    base, choice = (m.group(1), m.group(2)) if m else (effect, "")
    return POTION_EFFECTS.get(base, base).format(choice=choice, score=GIANT_POTIONS.get(choice, ("",))[0])


def potion_most(effect: str) -> int:
    """The longest a potion effect can last, in minutes (a Potion of Diminution: 4 hours)."""
    base = re.sub(r" \(\w+\)$", "", effect)
    most = [d["minutes"] if isinstance(d["minutes"], int) else 240 for d in POTIONS.values()
            if d.get("effect") == base]
    return max(most, default=0)

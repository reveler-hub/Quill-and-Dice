"""Class data: hit dice, proficiencies, spell slots and starting kits."""

CLASSES: dict[str, dict] = {
    "fighter": {
        "hit_die": 10, "saves": ["STR", "CON"], "weapons": ["simple", "martial"],
        "spell_ability": None, "caster": None, "extra_attack": {5: 2, 11: 3, 20: 4},
        "skills": ["athletics", "perception", "intimidation"],
        "kit": {"armor": "chain mail", "shield": True, "weapon": "longsword",
                "items": [("longsword", 1), ("handaxe", 2), ("potion of healing", 1), ("rations", 5), ("torch", 5)]},
        "spells": [],
    },
    "ranger": {
        "hit_die": 10, "saves": ["STR", "DEX"], "weapons": ["simple", "martial"],
        "spell_ability": "WIS", "caster": "half", "extra_attack": {5: 2},
        "skills": ["perception", "stealth", "survival"],
        "kit": {"armor": "leather", "shield": False, "weapon": "longbow",
                "items": [("longbow", 1), ("arrows", 20), ("shortsword", 2), ("potion of healing", 1),
                          ("rope", 1), ("rations", 5), ("torch", 5)]},
        "spells": ["hunter's mark", "cure wounds"],
    },
    "rogue": {
        "hit_die": 8, "saves": ["DEX", "INT"],
        "weapons": ["simple", "hand crossbow", "longsword", "rapier", "shortsword"],
        "spell_ability": None, "caster": None, "extra_attack": {},
        "skills": ["stealth", "sleight of hand", "acrobatics", "perception"],
        "kit": {"armor": "leather", "shield": False, "weapon": "rapier",
                "items": [("rapier", 1), ("shortbow", 1), ("arrows", 20), ("dagger", 2),
                          ("thieves' tools", 1), ("potion of healing", 1), ("rations", 5)]},
        "spells": [],
    },
    "wizard": {
        "hit_die": 6, "saves": ["INT", "WIS"],
        "weapons": ["dagger", "quarterstaff", "light crossbow"],
        "spell_ability": "INT", "caster": "full", "extra_attack": {},
        "skills": ["arcana", "investigation"],
        "kit": {"armor": None, "shield": False, "weapon": "quarterstaff",
                "items": [("quarterstaff", 1), ("dagger", 1), ("spellbook", 1), ("component pouch", 1),
                          ("potion of healing", 1), ("rations", 5)]},
        "spells": ["fire bolt", "magic missile", "burning hands", "thunderwave"],
    },
    "cleric": {
        "hit_die": 8, "saves": ["WIS", "CHA"], "weapons": ["simple"],
        "spell_ability": "WIS", "caster": "full", "extra_attack": {},
        "skills": ["medicine", "insight", "religion"],
        "kit": {"armor": "scale mail", "shield": True, "weapon": "mace",
                "items": [("mace", 1), ("light crossbow", 1), ("bolts", 20), ("holy symbol", 1),
                          ("potion of healing", 1), ("rations", 5)]},
        "spells": ["sacred flame", "guiding bolt", "cure wounds", "healing word", "bless", "shield of faith"],
    },
}

# Full-caster spell slots by character level (slots per spell level 1..9).
FULL_CASTER = {
    1: [2], 2: [3], 3: [4, 2], 4: [4, 3], 5: [4, 3, 2], 6: [4, 3, 3], 7: [4, 3, 3, 1],
    8: [4, 3, 3, 2], 9: [4, 3, 3, 3, 1], 10: [4, 3, 3, 3, 2], 11: [4, 3, 3, 3, 2, 1],
    12: [4, 3, 3, 3, 2, 1], 13: [4, 3, 3, 3, 2, 1, 1], 14: [4, 3, 3, 3, 2, 1, 1],
    15: [4, 3, 3, 3, 2, 1, 1, 1], 16: [4, 3, 3, 3, 2, 1, 1, 1], 17: [4, 3, 3, 3, 2, 1, 1, 1, 1],
    18: [4, 3, 3, 3, 3, 1, 1, 1, 1], 19: [4, 3, 3, 3, 3, 2, 1, 1, 1], 20: [4, 3, 3, 3, 3, 2, 2, 1, 1],
}


def spell_slots(cls: str, level: int) -> list[int]:
    caster = CLASSES[cls]["caster"]
    if caster == "full":
        slots = FULL_CASTER[level]
    elif caster == "half" and level >= 2:
        slots = FULL_CASTER[(level + 1) // 2]
    else:
        slots = []
    return (list(slots) + [0] * 9)[:9]


def attacks_per_action(cls: str, level: int) -> int:
    n = 1
    for lvl, count in sorted(CLASSES[cls]["extra_attack"].items()):
        if level >= lvl:
            n = count
    return n

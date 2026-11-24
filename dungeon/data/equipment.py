"""Weapons, armor and consumables (D&D 5e SRD 5.1, CC BY 4.0)."""

# damage, damage type, category, properties, versatile damage, ammo
WEAPONS: dict[str, dict] = {
    "club":           {"damage": "1d4",  "type": "bludgeoning", "cat": "simple",  "props": ["light"]},
    "dagger":         {"damage": "1d4",  "type": "piercing",    "cat": "simple",  "props": ["finesse", "light", "thrown"]},
    "handaxe":        {"damage": "1d6",  "type": "slashing",    "cat": "simple",  "props": ["light", "thrown"]},
    "javelin":        {"damage": "1d6",  "type": "piercing",    "cat": "simple",  "props": ["thrown"]},
    "mace":           {"damage": "1d6",  "type": "bludgeoning", "cat": "simple",  "props": []},
    "quarterstaff":   {"damage": "1d6",  "type": "bludgeoning", "cat": "simple",  "props": ["versatile"]},
    "spear":          {"damage": "1d6",  "type": "piercing",    "cat": "simple",  "props": ["thrown", "versatile"]},
    "light crossbow": {"damage": "1d8",  "type": "piercing",    "cat": "simple",  "props": ["ranged"], "ammo": "bolts"},
    "shortbow":       {"damage": "1d6",  "type": "piercing",    "cat": "simple",  "props": ["ranged"], "ammo": "arrows"},
    "battleaxe":      {"damage": "1d8",  "type": "slashing",    "cat": "martial", "props": ["versatile"]},
    "greataxe":       {"damage": "1d12", "type": "slashing",    "cat": "martial", "props": ["two-handed"]},
    "greatsword":     {"damage": "2d6",  "type": "slashing",    "cat": "martial", "props": ["two-handed"]},
    "longsword":      {"damage": "1d8",  "type": "slashing",    "cat": "martial", "props": ["versatile"]},
    "morningstar":    {"damage": "1d8",  "type": "piercing",    "cat": "martial", "props": []},
    "rapier":         {"damage": "1d8",  "type": "piercing",    "cat": "martial", "props": ["finesse"]},
    "scimitar":       {"damage": "1d6",  "type": "slashing",    "cat": "martial", "props": ["finesse", "light"]},
    "shortsword":     {"damage": "1d6",  "type": "piercing",    "cat": "martial", "props": ["finesse", "light"]},
    "warhammer":      {"damage": "1d8",  "type": "bludgeoning", "cat": "martial", "props": ["versatile"]},
    "longbow":        {"damage": "1d8",  "type": "piercing",    "cat": "martial", "props": ["ranged", "two-handed"], "ammo": "arrows"},
    "hand crossbow":  {"damage": "1d6",  "type": "piercing",    "cat": "martial", "props": ["ranged", "light"], "ammo": "bolts"},
}

VERSATILE = {"quarterstaff": "1d8", "spear": "1d8", "battleaxe": "1d10",
             "longsword": "1d10", "warhammer": "1d10"}

UNARMED = {"damage": "1", "type": "bludgeoning", "cat": "simple", "props": []}

# base AC, category (light: +DEX, medium: +DEX max 2, heavy: no DEX)
ARMOR: dict[str, tuple[int, str]] = {
    "padded": (11, "light"), "leather": (11, "light"), "studded leather": (12, "light"),
    "hide": (12, "medium"), "chain shirt": (13, "medium"), "scale mail": (14, "medium"),
    "breastplate": (14, "medium"), "half plate": (15, "medium"),
    "ring mail": (14, "heavy"), "chain mail": (16, "heavy"), "splint": (17, "heavy"), "plate": (18, "heavy"),
}

CONSUMABLES: dict[str, dict] = {
    "potion of healing":          {"heal": "2d4+2"},
    "potion of greater healing":  {"heal": "4d4+4"},
    "potion of superior healing": {"heal": "8d4+8"},
}


def kind_of(name: str) -> str:
    n = name.lower()
    if n in WEAPONS:
        return "weapon"
    if n in ARMOR:
        return "armor"
    if n == "shield":
        return "shield"
    if n in CONSUMABLES:
        return "consumable"
    return "gear"

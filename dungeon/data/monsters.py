"""Monster stat blocks from the D&D 5e SRD 5.1 (CC BY 4.0, Wizards of the Coast).

The GM picks monsters by key. The app owns their numbers, so Claude never
has to invent or remember stats.
"""

def _atk(name, bonus, damage, dtype, ranged=False, **extra):
    return {"name": name, "bonus": bonus, "damage": damage, "type": dtype, "ranged": ranged, **extra}


MONSTERS: dict[str, dict] = {
    "kobold": {"name": "Kobold", "ac": 12, "hp": 5, "cr": "1/8",
               "abilities": {"STR": 7, "DEX": 15, "CON": 9, "INT": 8, "WIS": 7, "CHA": 8},
               "attacks": [_atk("Dagger", 4, "1d4+2", "piercing"), _atk("Sling", 4, "1d4+2", "bludgeoning", True)]},
    "giant rat": {"name": "Giant Rat", "ac": 12, "hp": 7, "cr": "1/8",
                  "abilities": {"STR": 7, "DEX": 15, "CON": 11, "INT": 2, "WIS": 10, "CHA": 4},
                  "attacks": [_atk("Bite", 4, "1d4+2", "piercing")]},
    "bandit": {"name": "Bandit", "ac": 12, "hp": 11, "cr": "1/8",
               "abilities": {"STR": 11, "DEX": 12, "CON": 12, "INT": 10, "WIS": 10, "CHA": 10},
               "attacks": [_atk("Scimitar", 3, "1d6+1", "slashing"), _atk("Light Crossbow", 3, "1d8+1", "piercing", True)]},
    "goblin": {"name": "Goblin", "ac": 15, "hp": 7, "cr": "1/4",
               "abilities": {"STR": 8, "DEX": 14, "CON": 10, "INT": 10, "WIS": 8, "CHA": 8},
               "attacks": [_atk("Scimitar", 4, "1d6+2", "slashing"), _atk("Shortbow", 4, "1d6+2", "piercing", True)]},
    "wolf": {"name": "Wolf", "ac": 13, "hp": 11, "cr": "1/4",
             "abilities": {"STR": 12, "DEX": 15, "CON": 12, "INT": 3, "WIS": 12, "CHA": 6},
             "attacks": [_atk("Bite", 4, "2d4+2", "piercing")]},
    "skeleton": {"name": "Skeleton", "ac": 13, "hp": 13, "cr": "1/4",
                 "abilities": {"STR": 10, "DEX": 14, "CON": 15, "INT": 6, "WIS": 8, "CHA": 5},
                 "attacks": [_atk("Shortsword", 4, "1d6+2", "piercing"), _atk("Shortbow", 4, "1d6+2", "piercing", True)],
                 "vulnerable": ["bludgeoning"], "immune": ["poison"]},
    "zombie": {"name": "Zombie", "ac": 8, "hp": 22, "cr": "1/4",
               "abilities": {"STR": 13, "DEX": 6, "CON": 16, "INT": 3, "WIS": 6, "CHA": 5},
               "attacks": [_atk("Slam", 3, "1d6+1", "bludgeoning")], "immune": ["poison"]},
    "orc": {"name": "Orc", "ac": 13, "hp": 15, "cr": "1/2",
            "abilities": {"STR": 16, "DEX": 12, "CON": 16, "INT": 7, "WIS": 11, "CHA": 10},
            "attacks": [_atk("Greataxe", 5, "1d12+3", "slashing"), _atk("Javelin", 5, "1d6+3", "piercing", True)]},
    "goblin boss": {"name": "Goblin Boss", "ac": 17, "hp": 21, "cr": "1", "multiattack": 2,
                    "abilities": {"STR": 10, "DEX": 14, "CON": 10, "INT": 10, "WIS": 8, "CHA": 10},
                    "attacks": [_atk("Scimitar", 4, "1d6+2", "slashing"), _atk("Javelin", 2, "1d6", "piercing", True)]},
    "bugbear": {"name": "Bugbear", "ac": 16, "hp": 27, "cr": "1",
                "abilities": {"STR": 15, "DEX": 14, "CON": 13, "INT": 8, "WIS": 11, "CHA": 9},
                "attacks": [_atk("Morningstar", 4, "2d8+2", "piercing"), _atk("Javelin", 4, "2d6+2", "piercing", True)]},
    "giant spider": {"name": "Giant Spider", "ac": 14, "hp": 26, "cr": "1",
                     "abilities": {"STR": 14, "DEX": 16, "CON": 12, "INT": 2, "WIS": 11, "CHA": 4},
                     "attacks": [_atk("Bite", 5, "1d8+3", "piercing",
                                      on_hit_save={"ability": "CON", "dc": 11, "damage": "2d8", "type": "poison", "half": True})]},
}


def find(kind: str) -> str | None:
    q = kind.lower().strip()
    if q in MONSTERS:
        return q
    if q.endswith("s") and q[:-1] in MONSTERS:
        return q[:-1]
    return None

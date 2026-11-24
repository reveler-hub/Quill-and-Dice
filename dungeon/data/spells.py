"""A starter set of spells (D&D 5e SRD 5.1, CC BY 4.0).

kind: attack (spell attack roll), save (targets save), auto (always hits),
      heal, buff. `upcast` is extra dice per slot level above the spell's level.
"""

SPELLS: dict[str, dict] = {
    # Cantrips
    "fire bolt":     {"level": 0, "kind": "attack", "damage": "1d10", "type": "fire", "time": "action", "ranged": True,
                      "desc": "Hurl a mote of fire. Ranged spell attack, 1d10 fire."},
    "sacred flame":  {"level": 0, "kind": "save", "save": "DEX", "damage": "1d8", "type": "radiant", "half": False,
                      "time": "action", "desc": "Radiant flame. The target makes a DEX save or takes 1d8 radiant."},
    # 1st level
    "magic missile": {"level": 1, "kind": "auto", "damage": "1d4+1", "darts": 3, "type": "force", "time": "action",
                      "desc": "Three darts that always hit, 1d4+1 force each. +1 dart per higher slot."},
    "burning hands": {"level": 1, "kind": "save", "save": "DEX", "damage": "3d6", "upcast": "1d6", "type": "fire",
                      "half": True, "area": True, "time": "action",
                      "desc": "A cone of fire. Each target makes a DEX save: 3d6 fire, half on a success."},
    "thunderwave":   {"level": 1, "kind": "save", "save": "CON", "damage": "2d8", "upcast": "1d8", "type": "thunder",
                      "half": True, "area": True, "time": "action",
                      "desc": "A wave of force. Each target makes a CON save: 2d8 thunder, half on a success."},
    "guiding bolt":  {"level": 1, "kind": "attack", "damage": "4d6", "upcast": "1d6", "type": "radiant", "time": "action",
                      "ranged": True, "desc": "A flash of light. Ranged spell attack, 4d6 radiant."},
    "cure wounds":   {"level": 1, "kind": "heal", "heal": "1d8", "upcast": "1d8", "time": "action",
                      "desc": "Touch heals 1d8 + your spellcasting modifier."},
    "healing word":  {"level": 1, "kind": "heal", "heal": "1d4", "upcast": "1d4", "time": "bonus",
                      "desc": "Bonus action. Heals 1d4 + your spellcasting modifier."},
    "hunter's mark": {"level": 1, "kind": "buff", "time": "bonus", "concentration": True, "targeted": True,
                      "desc": "Bonus action. Mark a foe: your weapon hits on it deal +1d6. Concentration."},
    "bless":         {"level": 1, "kind": "buff", "time": "action", "concentration": True,
                      "desc": "Add 1d4 to your attack rolls and saving throws. Concentration."},
    "shield of faith": {"level": 1, "kind": "buff", "time": "bonus", "concentration": True,
                        "desc": "Bonus action. +2 AC. Concentration."},
}

CLASS_SPELLS = {
    "wizard": ["fire bolt", "magic missile", "burning hands", "thunderwave"],
    "cleric": ["sacred flame", "guiding bolt", "cure wounds", "healing word", "bless", "shield of faith"],
    "ranger": ["hunter's mark", "cure wounds"],
}


def find(name: str) -> str | None:
    q = name.lower().strip().replace("’", "'")
    if q in SPELLS:
        return q
    hits = [s for s in SPELLS if s.startswith(q) or s.replace("'", "") == q.replace("'", "")]
    return hits[0] if len(hits) == 1 else None

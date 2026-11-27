"""A starter set of spells (D&D 2024 rules, SRD 5.2.1, CC BY 4.0).

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1")
by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1
is licensed under the Creative Commons Attribution 4.0 International License.

kind: attack (spell attack roll), save (targets save), auto (always hits),
      heal, buff, reaction (offered by the app at the right moment). `upcast` is extra dice per slot level
      above the spell's level. `minutes` is how long it lasts; `ranged: False` is a melee spell attack.
"""

SPELLS: dict[str, dict] = {
    # Cantrips
    "fire bolt":     {"level": 0, "kind": "attack", "damage": "1d10", "type": "fire", "time": "action", "ranged": True,
                      "school": "evocation", "desc": "Hurl a mote of fire. Ranged spell attack, 1d10 fire."},
    "ray of frost":  {"level": 0, "kind": "attack", "damage": "1d8", "type": "cold", "time": "action", "ranged": True,
                      "slow": True, "school": "evocation",
                      "desc": "A frigid beam. Ranged spell attack, 1d8 cold, and the target's speed drops by 10 "
                              "feet until your next turn."},
    "shocking grasp": {"level": 0, "kind": "attack", "damage": "1d8", "type": "lightning", "time": "action",
                       "ranged": False, "school": "evocation",
                       "desc": "Lightning springs from your hand. Melee spell attack (the target must be within "
                               "reach), 1d8 lightning, and it can't make opportunity attacks until its next turn."},
    "guidance":      {"level": 0, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                      "skill": True, "school": "divination",
                      "desc": "Pick a skill: for 1 minute you add 1d4 to ability checks with it. Concentration."},
    "sacred flame":  {"level": 0, "kind": "save", "save": "DEX", "damage": "1d8", "type": "radiant", "half": False,
                      "time": "action", "school": "evocation",
                      "desc": "Radiance descends on a foe. It makes a DEX save or takes 1d8 radiant."},
    # Level 1
    "mage armor":    {"level": 1, "kind": "buff", "time": "action", "minutes": 8 * 60, "school": "abjuration",
                      "desc": "While you wear no armor, your base AC is 13 + your DEX modifier. Lasts 8 hours, "
                              "and ends if you put armor on."},
    "shield":        {"level": 1, "kind": "reaction", "time": "reaction", "school": "abjuration",
                      "desc": "Reaction when an attack hits you: +5 AC until the start of your next turn, "
                              "including against that attack. The app offers it when it would turn a hit into "
                              "a miss."},
    "magic missile": {"level": 1, "kind": "auto", "damage": "1d4+1", "darts": 3, "type": "force", "time": "action",
                      "school": "evocation",
                      "desc": "Three darts that always hit, 1d4+1 force each. +1 dart per higher slot."},
    "burning hands": {"level": 1, "kind": "save", "save": "DEX", "damage": "3d6", "upcast": "1d6", "type": "fire",
                      "half": True, "area": True, "time": "action", "school": "evocation",
                      "desc": "A 15-foot cone of fire. Each target makes a DEX save: 3d6 fire, half on a success."},
    "thunderwave":   {"level": 1, "kind": "save", "save": "CON", "damage": "2d8", "upcast": "1d8", "type": "thunder",
                      "half": True, "area": True, "push": True, "time": "action", "school": "evocation",
                      "desc": "A 15-foot cube of thunder. Each target makes a CON save: 2d8 thunder and pushed 10 "
                              "feet away, or half damage on a success."},
    "guiding bolt":  {"level": 1, "kind": "attack", "damage": "4d6", "upcast": "1d6", "type": "radiant", "time": "action",
                      "ranged": True, "school": "evocation",
                      "desc": "A flash of light. Ranged spell attack, 4d6 radiant, and the next attack roll "
                              "against the target before the end of your next turn has advantage."},
    "cure wounds":   {"level": 1, "kind": "heal", "heal": "2d8", "upcast": "2d8", "time": "action",
                      "school": "abjuration", "desc": "Touch heals 2d8 + your spellcasting modifier."},
    "healing word":  {"level": 1, "kind": "heal", "heal": "2d4", "upcast": "2d4", "time": "bonus",
                      "school": "abjuration", "desc": "Bonus action. Heals 2d4 + your spellcasting modifier."},
    "hunter's mark": {"level": 1, "kind": "buff", "time": "bonus", "concentration": True, "targeted": True, "minutes": 60,
                      "school": "divination",
                      "desc": "Bonus action. Mark a foe: your attack hits on it deal +1d6 force. Concentration. "
                              "If it drops, a bonus action moves the mark."},
    "bless":         {"level": 1, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                      "school": "enchantment",
                      "desc": "Add 1d4 to your attack rolls and saving throws. Concentration."},
    "shield of faith": {"level": 1, "kind": "buff", "time": "bonus", "concentration": True, "minutes": 10,
                        "school": "abjuration",
                        "desc": "Bonus action. +2 AC. Concentration."},
}

CLASS_SPELLS = {
    "wizard": ["fire bolt", "ray of frost", "shocking grasp", "magic missile", "burning hands", "thunderwave",
               "mage armor", "shield"],
    "cleric": ["guidance", "sacred flame", "guiding bolt", "cure wounds", "healing word", "bless", "shield of faith"],
    "ranger": ["hunter's mark", "cure wounds"],
}


def find(name: str) -> str | None:
    q = " ".join(name.lower().replace("_", " ").split()).replace("’", "'")
    if q in SPELLS:
        return q
    hits = [s for s in SPELLS if s.startswith(q) or s.replace("'", "") == q.replace("'", "")]
    return hits[0] if len(hits) == 1 else None

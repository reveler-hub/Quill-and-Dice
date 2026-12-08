"""Character origins: species, backgrounds and feats (2024 fifth edition rules).

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1")
by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1
is licensed under the Creative Commons Attribution 4.0 International License.

In the 2024 rules your background, not your species, raises your ability scores.
Only traits that change rolls in this app are modelled; the rest are listed so the
GM can use them in the story.
"""

SPECIES: dict[str, dict] = {
    "dragonborn": {
        "size": "medium", "speed": 30, "darkvision": 60,
        "ancestries": {"black": "acid", "blue": "lightning", "brass": "fire", "bronze": "lightning",
                       "copper": "acid", "gold": "fire", "green": "poison", "red": "fire", "silver": "cold",
                       "white": "cold"},
        "traits": ["Draconic Ancestry", "Breath Weapon", "Damage Resistance", "Darkvision", "Draconic Flight (level 5)"],
    },
    "dwarf": {
        "size": "medium", "speed": 30, "darkvision": 120, "resist": ["poison"], "save_adv_vs": ["poisoned"],
        "hp_per_level": 1,
        "traits": ["Darkvision 120 ft.", "Dwarven Resilience", "Dwarven Toughness", "Stonecunning"],
    },
    "elf": {
        "size": "medium", "speed": 30, "darkvision": 60, "save_adv_vs": ["charmed"],
        "keen_senses": ["insight", "perception", "survival"],
        "lineages": {"drow": {"darkvision": 120}, "high elf": {}, "wood elf": {"speed": 35}},
        "traits": ["Darkvision", "Elven Lineage", "Fey Ancestry", "Keen Senses", "Trance"],
    },
    "gnome": {
        "size": "small", "speed": 30, "darkvision": 60, "save_adv": ["INT", "WIS", "CHA"],
        "lineages": {"forest gnome": {}, "rock gnome": {}},
        "traits": ["Darkvision", "Gnomish Cunning", "Gnomish Lineage"],
    },
    "goliath": {
        "size": "medium", "speed": 35, "giant_ancestry": True, "escape_adv": True,
        "ancestries": {"cloud": "Cloud's Jaunt", "fire": "Fire's Burn", "frost": "Frost's Chill",
                       "hill": "Hill's Tumble", "stone": "Stone's Endurance", "storm": "Storm's Thunder"},
        "traits": ["Giant Ancestry", "Large Form (level 5)", "Powerful Build"],
    },
    "halfling": {
        "size": "small", "speed": 30, "luck": True, "save_adv_vs": ["frightened"],
        "traits": ["Brave", "Halfling Nimbleness", "Luck", "Naturally Stealthy"],
    },
    "human": {
        "size": "medium", "speed": 30, "heroic_inspiration": True, "extra_skill": True, "origin_feat": "skilled",
        "traits": ["Resourceful", "Skillful", "Versatile"],
    },
    "orc": {
        "size": "medium", "speed": 30, "darkvision": 120, "relentless": True, "adrenaline_rush": True,
        "traits": ["Adrenaline Rush", "Darkvision 120 ft.", "Relentless Endurance"],
    },
    "tiefling": {
        "size": "medium", "speed": 30, "darkvision": 60,
        "legacies": {"abyssal": "poison", "chthonic": "necrotic", "infernal": "fire"},
        "traits": ["Darkvision", "Fiendish Legacy", "Otherworldly Presence"],
    },
}

# Spells from a species' lineage or legacy (2024), by the character level they arrive: {species: {lineage:
# {level: [spells]}}}. "*" applies to every lineage. Spells above cantrips can be cast once per long rest
# without a slot (Forest Gnome: Speak with Animals a number of times equal to the proficiency bonus), and with
# spell slots if the character has them.
LINEAGE_SPELLS = {
    "elf": {"drow": {1: ["dancing lights"], 3: ["faerie fire"], 5: ["darkness"]},
            "high elf": {1: ["prestidigitation"], 3: ["detect magic"], 5: ["misty step"]},
            "wood elf": {1: ["druidcraft"], 3: ["longstrider"], 5: ["pass without trace"]}},
    "gnome": {"forest gnome": {1: ["minor illusion", "speak with animals"]},
              "rock gnome": {1: ["mending", "prestidigitation"]}},
    "tiefling": {"*": {1: ["thaumaturgy"]},
                 "abyssal": {1: ["poison spray"], 3: ["ray of sickness"], 5: ["hold person"]},
                 "chthonic": {1: ["chill touch"], 3: ["false life"], 5: ["ray of enfeeblement"]},
                 "infernal": {1: ["fire bolt"], 3: ["hellish rebuke"], 5: ["darkness"]}},
}


def lineage_spells(species: str, lineage: str | None, level: int) -> list[str]:
    """The spells a hero of this species, lineage and level has from it."""
    table = LINEAGE_SPELLS.get(species, {})
    out = []
    for key in ("*", lineage or ""):
        for lvl, spells in sorted(table.get(key, {}).items()):
            if level >= lvl:
                out += [sp for sp in spells if sp not in out]
    return out


def free_casts(species: str, lineage: str | None, spell: str, prof: int) -> int:
    """How often a species spell can be cast without a slot per long rest (0 for cantrips: those are free)."""
    from .spells import SPELLS
    if SPELLS.get(spell, {}).get("level", 0) == 0:
        return 0
    return prof if (lineage == "forest gnome" and spell == "speak with animals") else 1


# Old 2014 species names, so earlier saves still describe themselves sensibly.
SPECIES_ALIASES = {"half-elf": "elf", "half-orc": "orc"}

BACKGROUNDS: dict[str, dict] = {
    "acolyte": {"abilities": ["INT", "WIS", "CHA"], "feat": "magic initiate (cleric)",
                "skills": ["insight", "religion"], "tool": "calligrapher's supplies",
                "kit": [("calligrapher's supplies", 1), ("book (prayers)", 1), ("holy symbol", 1), ("parchment", 10),
                        ("robe", 1)], "gold": 8},
    "criminal": {"abilities": ["DEX", "CON", "INT"], "feat": "alert",
                 "skills": ["sleight of hand", "stealth"], "tool": "thieves' tools",
                 "kit": [("dagger", 2), ("thieves' tools", 1), ("crowbar", 1), ("pouch", 2), ("traveler's clothes", 1)],
                 "gold": 16},
    "sage": {"abilities": ["CON", "INT", "WIS"], "feat": "magic initiate (wizard)",
             "skills": ["arcana", "history"], "tool": "calligrapher's supplies",
             "kit": [("quarterstaff", 1), ("calligrapher's supplies", 1), ("book (history)", 1), ("parchment", 8),
                     ("robe", 1)], "gold": 8},
    "soldier": {"abilities": ["STR", "DEX", "CON"], "feat": "savage attacker",
                "skills": ["athletics", "intimidation"], "tool": "gaming set",
                "kit": [("spear", 1), ("shortbow", 1), ("arrows", 20), ("gaming set", 1), ("healer's kit", 1),
                        ("quiver", 1), ("traveler's clothes", 1)], "gold": 14},
}

FEATS: dict[str, dict] = {
    # Origin feats
    "alert": {"category": "origin", "desc": "Add your proficiency bonus to initiative."},
    "magic initiate (cleric)": {"category": "origin", "list": "cleric",
                                "desc": "Two cleric cantrips and one level 1 cleric spell you can cast once free per long rest."},
    "magic initiate (wizard)": {"category": "origin", "list": "wizard",
                                "desc": "Two wizard cantrips and one level 1 wizard spell you can cast once free per long rest."},
    "savage attacker": {"category": "origin",
                        "desc": "Once per turn when you hit with a weapon, roll its damage dice twice and use the higher."},
    "skilled": {"category": "origin", "desc": "Proficiency in three skills or tools of your choice."},
    "tough": {"category": "origin", "desc": "+2 max HP for every level you have, and 2 more each level after."},
    # Fighting styles
    "archery": {"category": "fighting style", "desc": "+2 to attack rolls with Ranged weapons."},
    "defense": {"category": "fighting style", "desc": "+1 AC while wearing armor."},
    "great weapon fighting": {"category": "fighting style",
                              "desc": "Treat 1s and 2s as 3s on damage dice for two-handed melee attacks."},
    "two-weapon fighting": {"category": "fighting style",
                            "desc": "Add your ability modifier to the damage of the Light weapon extra attack."},
    # General
    "ability score improvement": {"category": "general", "desc": "+2 to one ability or +1 to two (max 20)."},
    "grappler": {"category": "general", "desc": "Advantage against creatures you're grappling; hit and grab at once."},
    "resilient": {"category": "general", "plus1": ["STR", "DEX", "CON", "INT", "WIS", "CHA"],
                  "desc": "+1 to an ability, and proficiency in its saving throws."},
    "war caster": {"category": "general", "plus1": ["INT", "WIS", "CHA"], "needs": "spellcasting",
                   "desc": "+1 INT, WIS or CHA, and advantage on saves to keep your concentration."},
    "sharpshooter": {"category": "general", "plus1": ["DEX"], "needs": {"DEX": 13},
                     "desc": "+1 DEX. No disadvantage on ranged weapon attacks with an enemy in reach."},
    "great weapon master": {"category": "general", "plus1": ["STR"], "needs": {"STR": 13},
                            "desc": "+1 STR. Hits with a Heavy weapon on your turn deal extra damage equal to your "
                                    "proficiency bonus."},
}

# Feats you can take instead of an Ability Score Improvement (the ones this app makes work), level 4+.
ASI_FEATS = ["tough", "resilient", "war caster", "sharpshooter", "great weapon master", "alert", "savage attacker"]
FEAT_BRIEF = {"tough": "+2 max HP per level", "resilient": "+1 to an ability and its saves",
              "war caster": "+1 INT/WIS/CHA, hold concentration", "sharpshooter": "+1 DEX, shoot up close freely",
              "great weapon master": "+1 STR, heavy weapons hit harder", "alert": "+proficiency to initiative",
              "savage attacker": "roll weapon damage twice, keep the best"}

# What the Magic Initiate feat grants here (from the spells this app implements).
MAGIC_INITIATE = {"cleric": {"cantrips": ["guidance", "sacred flame"], "spell": "bless"},
                  "wizard": {"cantrips": ["fire bolt", "ray of frost"], "spell": "magic missile"}}


def species_key(name: str) -> str:
    n = name.lower().strip()
    return SPECIES_ALIASES.get(n, n)


def species(name: str) -> dict:
    return SPECIES.get(species_key(name), {})

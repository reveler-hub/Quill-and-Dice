"""Character origins: species, backgrounds and feats (D&D 2024 rules).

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
        "legacy_cantrips": {"infernal": "fire bolt"},
        "traits": ["Darkvision", "Fiendish Legacy", "Otherworldly Presence"],
    },
}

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
}

# What the Magic Initiate feat grants here (from the spells this app implements).
MAGIC_INITIATE = {"cleric": {"cantrips": ["sacred flame"], "spell": "bless"},
                  "wizard": {"cantrips": ["fire bolt"], "spell": "magic missile"}}


def species_key(name: str) -> str:
    n = name.lower().strip()
    return SPECIES_ALIASES.get(n, n)


def species(name: str) -> dict:
    return SPECIES.get(species_key(name), {})

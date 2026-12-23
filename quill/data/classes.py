"""Class data: hit dice, proficiencies, features, spell slots and starting kits.

2024 fifth edition rules, from the System Reference Document 5.2.1 ("SRD 5.2.1") by Wizards of
the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed
under the Creative Commons Attribution 4.0 International License.
"""

# Starting packs, trimmed to the parts that matter in play.
EXPLORERS_PACK = [("flask of oil", 2), ("rations", 10), ("rope", 1), ("torch", 10), ("tinderbox", 1),
                  ("waterskin", 1), ("bedroll", 1)]
DUNGEONEERS_PACK = [("caltrops", 1), ("crowbar", 1), ("flask of oil", 2), ("rations", 10), ("rope", 1),
                    ("torch", 10), ("tinderbox", 1), ("waterskin", 1)]
BURGLARS_PACK = [("ball bearings", 1), ("crowbar", 1), ("hooded lantern", 1), ("flask of oil", 7),
                 ("rations", 5), ("rope", 1), ("tinderbox", 1), ("waterskin", 1)]
SCHOLARS_PACK = [("book", 1), ("ink", 1), ("ink pen", 1), ("lamp", 1), ("flask of oil", 10), ("parchment", 10),
                 ("tinderbox", 1)]
ENTERTAINERS_PACK = [("bedroll", 1), ("costume", 2), ("candle", 5), ("rations", 5), ("waterskin", 1),
                     ("disguise kit", 1), ("mirror", 1)]
PRIESTS_PACK = [("blanket", 1), ("holy water", 1), ("lamp", 1), ("rations", 7), ("robe", 1), ("tinderbox", 1)]

CLASSES: dict[str, dict] = {
    "fighter": {
        "hit_die": 10, "hp_per_level": 6, "primary": "STR", "saves": ["STR", "CON"],
        "weapons": ["simple", "martial"], "armor": ["light", "medium", "heavy", "shield"],
        "spell_ability": None, "caster": None, "extra_attack": {5: 2, 11: 3, 20: 4},
        "skill_choices": ["acrobatics", "animal handling", "athletics", "history", "insight", "intimidation",
                          "persuasion", "perception", "survival"],
        "skills": ["athletics", "perception"],
        "masteries": {1: 3, 4: 4, 10: 5, 16: 6}, "default_masteries": ["greatsword", "flail", "javelin"],
        "fighting_style": "defense", "subclass": "champion",
        "kit": {"armor": "chain mail", "shield": False, "weapon": "greatsword", "gold": 4,
                "items": [("greatsword", 1), ("flail", 1), ("javelin", 8)] + DUNGEONEERS_PACK},
        "spells": [],
        "features": {1: ["Fighting Style", "Second Wind", "Weapon Mastery"], 2: ["Action Surge", "Tactical Mind"],
                     3: ["Champion: Improved Critical, Remarkable Athlete"], 4: ["Ability Score Improvement"],
                     5: ["Extra Attack", "Tactical Shift"], 6: ["Ability Score Improvement"],
                     7: ["Champion: Additional Fighting Style"], 8: ["Ability Score Improvement"],
                     9: ["Indomitable", "Tactical Master"], 10: ["Champion: Heroic Warrior"],
                     11: ["Two Extra Attacks"], 12: ["Ability Score Improvement"], 13: ["Studied Attacks"],
                     14: ["Ability Score Improvement"], 15: ["Champion: Superior Critical"],
                     16: ["Ability Score Improvement"], 17: ["Action Surge (two uses)"], 18: ["Champion: Survivor"],
                     19: ["Epic Boon"], 20: ["Three Extra Attacks"]},
    },
    "ranger": {
        "hit_die": 10, "hp_per_level": 6, "primary": "DEX", "saves": ["STR", "DEX"],
        "weapons": ["simple", "martial"], "armor": ["light", "medium", "shield"],
        "spell_ability": "WIS", "caster": "half", "extra_attack": {5: 2},
        "skill_choices": ["animal handling", "athletics", "insight", "investigation", "nature", "perception",
                          "stealth", "survival"],
        "skills": ["perception", "stealth", "survival"],
        "masteries": {1: 2}, "default_masteries": ["longbow", "scimitar"],
        "fighting_style": "archery", "fighting_style_level": 2, "subclass": "hunter",
        "kit": {"armor": "studded leather", "shield": False, "weapon": "longbow", "gold": 7,
                "items": [("scimitar", 1), ("shortsword", 1), ("longbow", 1), ("arrows", 20), ("quiver", 1),
                          ("druidic focus", 1)] + EXPLORERS_PACK},
        "spells": ["hunter's mark", "cure wounds"],
        "features": {1: ["Spellcasting", "Favored Enemy", "Weapon Mastery"], 2: ["Deft Explorer", "Fighting Style"],
                     3: ["Hunter: Hunter's Lore, Hunter's Prey"], 4: ["Ability Score Improvement"],
                     5: ["Extra Attack"], 6: ["Roving"], 7: ["Hunter: Defensive Tactics"],
                     8: ["Ability Score Improvement"], 9: ["Expertise"], 10: ["Tireless"],
                     11: ["Hunter: Superior Hunter's Prey"], 12: ["Ability Score Improvement"],
                     13: ["Relentless Hunter"], 14: ["Nature's Veil"], 15: ["Hunter: Superior Hunter's Defense"],
                     16: ["Ability Score Improvement"], 17: ["Precise Hunter"], 18: ["Feral Senses"],
                     19: ["Epic Boon"], 20: ["Foe Slayer"]},
    },
    "rogue": {
        "hit_die": 8, "hp_per_level": 5, "primary": "DEX", "saves": ["DEX", "INT"],
        "weapons": ["simple", "martial-finesse-or-light"], "armor": ["light"],
        "spell_ability": None, "caster": None, "extra_attack": {},
        "skill_choices": ["acrobatics", "athletics", "deception", "insight", "intimidation", "investigation",
                          "perception", "persuasion", "sleight of hand", "stealth"],
        "skills": ["stealth", "sleight of hand", "acrobatics", "perception"],
        "expertise": ["stealth", "sleight of hand"],
        "masteries": {1: 2}, "default_masteries": ["dagger", "shortsword"], "subclass": "thief",
        "kit": {"armor": "leather", "shield": False, "weapon": "shortsword", "gold": 8,
                "items": [("dagger", 2), ("shortsword", 1), ("shortbow", 1), ("arrows", 20), ("quiver", 1),
                          ("thieves' tools", 1)] + BURGLARS_PACK},
        "spells": [],
        "features": {1: ["Expertise", "Sneak Attack", "Thieves' Cant", "Weapon Mastery"], 2: ["Cunning Action"],
                     3: ["Thief: Fast Hands, Second-Story Work", "Steady Aim"], 4: ["Ability Score Improvement"],
                     5: ["Cunning Strike", "Uncanny Dodge"], 6: ["Expertise"], 7: ["Evasion", "Reliable Talent"],
                     8: ["Ability Score Improvement"], 9: ["Thief: Supreme Sneak"], 10: ["Ability Score Improvement"],
                     11: ["Improved Cunning Strike"], 12: ["Ability Score Improvement"],
                     13: ["Thief: Use Magic Device"], 14: ["Devious Strikes"], 15: ["Slippery Mind"],
                     16: ["Ability Score Improvement"], 17: ["Thief: Thief's Reflexes"], 18: ["Elusive"],
                     19: ["Epic Boon"], 20: ["Stroke of Luck"]},
    },
    "wizard": {
        "hit_die": 6, "hp_per_level": 4, "primary": "INT", "saves": ["INT", "WIS"],
        "weapons": ["simple"], "armor": [],
        "spell_ability": "INT", "caster": "full", "extra_attack": {},
        "skill_choices": ["arcana", "history", "insight", "investigation", "medicine", "nature", "religion"],
        "skills": ["arcana", "investigation"],
        "masteries": {}, "subclass": "evoker",
        "kit": {"armor": None, "shield": False, "weapon": "quarterstaff", "gold": 5,
                "items": [("dagger", 2), ("quarterstaff", 1), ("robe", 1), ("spellbook", 1)] + SCHOLARS_PACK},
        "spells": ["fire bolt", "ray of frost", "shocking grasp", "magic missile", "burning hands", "thunderwave",
                   "mage armor", "shield"],
        "features": {1: ["Spellcasting", "Ritual Adept", "Arcane Recovery"], 2: ["Scholar"],
                     3: ["Evoker: Evocation Savant, Potent Cantrip"], 4: ["Ability Score Improvement"],
                     5: ["Memorize Spell"], 6: ["Evoker: Sculpt Spells"], 8: ["Ability Score Improvement"],
                     10: ["Evoker: Empowered Evocation"], 12: ["Ability Score Improvement"],
                     14: ["Evoker: Overchannel"], 16: ["Ability Score Improvement"], 18: ["Spell Mastery"],
                     19: ["Epic Boon"], 20: ["Signature Spells"]},
    },
    "cleric": {
        "hit_die": 8, "hp_per_level": 5, "primary": "WIS", "saves": ["WIS", "CHA"],
        "weapons": ["simple"], "armor": ["light", "medium", "shield"],
        "spell_ability": "WIS", "caster": "full", "extra_attack": {},
        "skill_choices": ["history", "insight", "medicine", "persuasion", "religion"],
        "skills": ["insight", "religion"],
        "masteries": {}, "divine_order": "protector", "subclass": "life",
        "kit": {"armor": "chain shirt", "shield": True, "weapon": "mace", "gold": 7,
                "items": [("mace", 1), ("holy symbol", 1)] + PRIESTS_PACK},
        "spells": ["guidance", "sacred flame", "guiding bolt", "cure wounds", "healing word", "bless", "shield of faith"],
        "features": {1: ["Spellcasting", "Divine Order"], 2: ["Channel Divinity: Divine Spark, Turn Undead"],
                     3: ["Life Domain: Disciple of Life, Preserve Life"], 4: ["Ability Score Improvement"],
                     5: ["Sear Undead"], 6: ["Life Domain: Blessed Healer"], 7: ["Blessed Strikes"],
                     8: ["Ability Score Improvement"], 10: ["Divine Intervention"],
                     12: ["Ability Score Improvement"], 14: ["Improved Blessed Strikes"],
                     16: ["Ability Score Improvement"], 17: ["Life Domain: Supreme Healing"],
                     19: ["Epic Boon"], 20: ["Greater Divine Intervention"]},
    },
    "barbarian": {
        "hit_die": 12, "hp_per_level": 7, "primary": "STR", "saves": ["STR", "CON"],
        "weapons": ["simple", "martial"], "armor": ["light", "medium", "shield"],
        "spell_ability": None, "caster": None, "extra_attack": {5: 2},
        "skill_choices": ["animal handling", "athletics", "intimidation", "nature", "perception", "survival"],
        "skills": ["athletics", "perception"],
        "primal_knowledge": ["perception", "survival", "animal handling", "athletics", "intimidation", "nature"],
        "masteries": {1: 2, 4: 3, 10: 4}, "default_masteries": ["greataxe", "handaxe"], "subclass": "berserker",
        "kit": {"armor": None, "shield": False, "weapon": "greataxe", "gold": 15,
                "items": [("greataxe", 1), ("handaxe", 4)] + EXPLORERS_PACK},
        "spells": [],
        "features": {1: ["Rage", "Unarmored Defense", "Weapon Mastery"], 2: ["Danger Sense", "Reckless Attack"],
                     3: ["Berserker: Frenzy", "Primal Knowledge"], 4: ["Ability Score Improvement"],
                     5: ["Extra Attack", "Fast Movement"], 6: ["Berserker: Mindless Rage"],
                     7: ["Feral Instinct", "Instinctive Pounce"], 8: ["Ability Score Improvement"],
                     9: ["Brutal Strike"], 10: ["Berserker: Retaliation"], 11: ["Relentless Rage"],
                     12: ["Ability Score Improvement"], 13: ["Improved Brutal Strike"],
                     14: ["Berserker: Intimidating Presence"], 15: ["Persistent Rage"],
                     16: ["Ability Score Improvement"], 17: ["Improved Brutal Strike"], 18: ["Indomitable Might"],
                     19: ["Epic Boon"], 20: ["Primal Champion"]},
    },
    "paladin": {
        "hit_die": 10, "hp_per_level": 6, "primary": "STR", "saves": ["WIS", "CHA"],
        "weapons": ["simple", "martial"], "armor": ["light", "medium", "heavy", "shield"],
        "spell_ability": "CHA", "caster": "half", "extra_attack": {5: 2},
        "skill_choices": ["athletics", "insight", "intimidation", "medicine", "persuasion", "religion"],
        "skills": ["athletics", "persuasion"],
        "masteries": {1: 2}, "default_masteries": ["longsword", "javelin"],
        "fighting_style": "defense", "fighting_style_level": 2, "subclass": "devotion",
        "kit": {"armor": "chain mail", "shield": True, "weapon": "longsword", "gold": 9,
                "items": [("longsword", 1), ("javelin", 6), ("holy symbol", 1)] + PRIESTS_PACK},
        "spells": [],
        "features": {1: ["Lay on Hands", "Spellcasting", "Weapon Mastery"], 2: ["Fighting Style", "Paladin's Smite"],
                     3: ["Channel Divinity: Divine Sense", "Devotion: Sacred Weapon, Oath Spells"],
                     4: ["Ability Score Improvement"], 5: ["Extra Attack", "Faithful Steed"],
                     6: ["Aura of Protection"], 7: ["Devotion: Aura of Devotion"], 8: ["Ability Score Improvement"],
                     9: ["Abjure Foes"], 10: ["Aura of Courage"], 11: ["Radiant Strikes"],
                     12: ["Ability Score Improvement"], 14: ["Restoring Touch"],
                     15: ["Devotion: Smite of Protection"], 16: ["Ability Score Improvement"], 18: ["Aura Expansion"],
                     19: ["Epic Boon"], 20: ["Devotion: Holy Nimbus"]},
    },
    "sorcerer": {
        "hit_die": 6, "hp_per_level": 4, "primary": "CHA", "saves": ["CON", "CHA"],
        "weapons": ["simple"], "armor": [],
        "spell_ability": "CHA", "caster": "full", "extra_attack": {},
        "skill_choices": ["arcana", "deception", "insight", "intimidation", "persuasion", "religion"],
        "skills": ["arcana", "intimidation"],
        "masteries": {}, "subclass": "draconic",
        "kit": {"armor": None, "shield": False, "weapon": "spear", "gold": 28,
                "items": [("spear", 1), ("dagger", 2), ("arcane focus", 1)] + DUNGEONEERS_PACK},
        "spells": ["fire bolt", "ray of frost", "shocking grasp", "minor illusion", "magic missile", "shield"],
        "features": {1: ["Spellcasting", "Innate Sorcery"], 2: ["Font of Magic", "Metamagic"],
                     3: ["Draconic: Draconic Resilience, Draconic Spells"], 4: ["Ability Score Improvement"],
                     5: ["Sorcerous Restoration"], 6: ["Draconic: Elemental Affinity"], 7: ["Sorcery Incarnate"],
                     8: ["Ability Score Improvement"], 10: ["Metamagic"], 12: ["Ability Score Improvement"],
                     14: ["Draconic: Dragon Wings"], 16: ["Ability Score Improvement"], 17: ["Metamagic"],
                     18: ["Draconic: Dragon Companion"], 19: ["Epic Boon"], 20: ["Arcane Apotheosis"]},
    },
    "bard": {
        "hit_die": 8, "hp_per_level": 5, "primary": "CHA", "saves": ["DEX", "CHA"],
        "weapons": ["simple"], "armor": ["light"],
        "spell_ability": "CHA", "caster": "full", "extra_attack": {},
        "skill_choices": ["acrobatics", "animal handling", "arcana", "athletics", "deception", "history", "insight",
                          "intimidation", "investigation", "medicine", "nature", "perception", "performance",
                          "persuasion", "religion", "sleight of hand", "stealth", "survival"],
        "skills": ["performance", "persuasion", "deception"],
        "expertise": ["performance", "persuasion"],  # (at level 2)
        # College of Lore, level 3: three more skills (the first three of these the bard doesn't have)
        "lore_skills": ["arcana", "history", "investigation", "insight", "nature", "medicine", "perception", "stealth"],
        "masteries": {}, "subclass": "lore",
        "kit": {"armor": "leather", "shield": False, "weapon": "dagger", "gold": 19,
                "items": [("dagger", 2), ("lute", 1)] + ENTERTAINERS_PACK},
        "spells": ["vicious mockery", "starry wisp", "dissonant whispers", "healing word", "hideous laughter",
                   "faerie fire", "hold person", "invisibility"],
        "features": {1: ["Bardic Inspiration", "Spellcasting"], 2: ["Expertise", "Jack of All Trades"],
                     3: ["Lore: Bonus Proficiencies, Cutting Words"], 4: ["Ability Score Improvement"],
                     5: ["Font of Inspiration"], 6: ["Lore: Magical Discoveries"], 7: ["Countercharm"],
                     8: ["Ability Score Improvement"], 9: ["Expertise"], 10: ["Magical Secrets"],
                     12: ["Ability Score Improvement"], 14: ["Lore: Peerless Skill"], 16: ["Ability Score Improvement"],
                     18: ["Superior Inspiration"], 19: ["Epic Boon"], 20: ["Words of Creation"]},
    },
    "monk": {
        "hit_die": 8, "hp_per_level": 5, "primary": "DEX", "saves": ["STR", "DEX"],
        "weapons": ["simple", "martial-light"], "armor": [], "spell_ability": None, "caster": None,
        "skill_choices": ["acrobatics", "athletics", "history", "insight", "religion", "stealth"],
        "skills": ["acrobatics", "insight"],
        "extra_attack": {5: 2}, "masteries": {}, "subclass": "open hand",
        "kit": {"armor": None, "shield": False, "weapon": "spear", "gold": 11,
                "items": [("spear", 1), ("dagger", 5), ("flute", 1)] + EXPLORERS_PACK},
        "spells": [],
        "features": {1: ["Martial Arts", "Unarmored Defense"],
                     2: ["Monk's Focus (Flurry of Blows, Patient Defense, Step of the Wind)", "Unarmored Movement",
                         "Uncanny Metabolism"],
                     3: ["Deflect Attacks", "Open Hand: Open Hand Technique"], 4: ["Ability Score Improvement",
                                                                                   "Slow Fall"],
                     5: ["Extra Attack", "Stunning Strike"], 6: ["Empowered Strikes", "Open Hand: Wholeness of Body"],
                     7: ["Evasion"], 8: ["Ability Score Improvement"], 9: ["Acrobatic Movement"],
                     10: ["Heightened Focus", "Self-Restoration"], 11: ["Open Hand: Fleet Step"],
                     12: ["Ability Score Improvement"], 13: ["Deflect Energy"], 14: ["Disciplined Survivor"],
                     15: ["Perfect Focus"], 16: ["Ability Score Improvement"], 17: ["Open Hand: Quivering Palm"],
                     18: ["Superior Defense"], 19: ["Epic Boon"], 20: ["Body and Mind"]},
    },
    "warlock": {
        "hit_die": 8, "hp_per_level": 5, "primary": "CHA", "saves": ["WIS", "CHA"],
        "weapons": ["simple"], "armor": ["light"],
        "spell_ability": "CHA", "caster": "pact", "extra_attack": {},
        "skill_choices": ["arcana", "deception", "history", "intimidation", "investigation", "nature", "religion"],
        "skills": ["deception", "intimidation"],
        "masteries": {}, "subclass": "fiend",
        "kit": {"armor": "leather", "shield": False, "weapon": "sickle", "gold": 15,
                "items": [("sickle", 1), ("dagger", 2), ("arcane focus", 1)] + SCHOLARS_PACK},
        "spells": ["eldritch blast", "prestidigitation", "hex", "charm person", "hold person", "misty step"],
        "features": {1: ["Eldritch Invocations", "Pact Magic"], 2: ["Magical Cunning"],
                     3: ["Fiend: Dark One's Blessing, Fiend Spells"], 4: ["Ability Score Improvement"],
                     6: ["Fiend: Dark One's Own Luck"], 8: ["Ability Score Improvement"], 9: ["Contact Patron"],
                     10: ["Fiend: Fiendish Resilience"], 11: ["Mystic Arcanum (level 6 spell)"],
                     12: ["Ability Score Improvement"], 13: ["Mystic Arcanum (level 7 spell)"],
                     14: ["Fiend: Hurl Through Hell"], 15: ["Mystic Arcanum (level 8 spell)"],
                     16: ["Ability Score Improvement"], 17: ["Mystic Arcanum (level 9 spell)"], 19: ["Epic Boon"],
                     20: ["Eldritch Master"]},
    },
    "druid": {
        "hit_die": 8, "hp_per_level": 5, "primary": "WIS", "saves": ["INT", "WIS"],
        "weapons": ["simple"], "armor": ["light", "shield"],
        "spell_ability": "WIS", "caster": "full", "extra_attack": {},
        "skill_choices": ["arcana", "animal handling", "insight", "medicine", "nature", "perception", "religion",
                          "survival"],
        "skills": ["nature", "perception"],
        "masteries": {}, "primal_order": "magician", "subclass": "land",
        "kit": {"armor": "leather", "shield": True, "weapon": "quarterstaff", "gold": 9,
                "items": [("sickle", 1), ("quarterstaff", 1), ("herbalism kit", 1)] + EXPLORERS_PACK},
        "spells": ["druidcraft", "produce flame", "cure wounds", "faerie fire", "thunderwave", "healing word"],
        "features": {1: ["Spellcasting", "Druidic", "Primal Order"], 2: ["Wild Shape", "Wild Companion"],
                     3: ["Land: Circle of the Land Spells, Land's Aid"], 4: ["Ability Score Improvement"],
                     5: ["Wild Resurgence"], 6: ["Land: Natural Recovery"], 7: ["Elemental Fury"],
                     8: ["Ability Score Improvement"], 10: ["Land: Nature's Ward"], 12: ["Ability Score Improvement"],
                     14: ["Land: Nature's Sanctuary"], 15: ["Improved Elemental Fury"],
                     16: ["Ability Score Improvement"], 18: ["Beast Spells"], 19: ["Epic Boon"], 20: ["Archdruid"]},
    },
}

# Druid Wild Shape forms (SRD 5.2.1 Beasts without a Fly Speed): the druid keeps their own HP, INT, WIS and CHA,
# and takes the beast's AC, speed, STR, DEX and CON and attacks. attacks: one Attack action's worth (Multiattack).
# prone: the largest size its hit knocks Prone; poison: extra poison dice on a hit.
WILD_SHAPES = {
    "wolf":         {"cr": 0.25, "ac": 12, "speed": 40, "abilities": (14, 15, 12), "traits": ["pack tactics"],
                     "attacks": [{"name": "Bite", "bonus": 4, "damage": "1d6+2", "type": "piercing", "prone": "medium"}]},
    "riding horse": {"cr": 0.25, "ac": 11, "speed": 60, "abilities": (16, 13, 12), "size": "large",
                     "attacks": [{"name": "Hooves", "bonus": 5, "damage": "1d8+3", "type": "bludgeoning"}]},
    "panther":      {"cr": 0.25, "ac": 13, "speed": 50, "abilities": (14, 16, 10),
                     "attacks": [{"name": "Rend", "bonus": 5, "damage": "1d6+3", "type": "slashing"}]},
    "giant wolf spider": {"cr": 0.25, "ac": 13, "speed": 40, "abilities": (12, 16, 13),
                          "attacks": [{"name": "Bite", "bonus": 5, "damage": "1d4+3", "type": "piercing",
                                       "poison": "2d4"}]},
    "giant badger": {"cr": 0.25, "ac": 13, "speed": 30, "abilities": (13, 10, 17), "resist": ["poison"],
                     "attacks": [{"name": "Bite", "bonus": 3, "damage": "2d4+1", "type": "piercing"}]},
    "ape":          {"cr": 0.5, "ac": 12, "speed": 30, "abilities": (16, 14, 14),
                     "attacks": [{"name": "Fist", "bonus": 5, "damage": "1d4+3", "type": "bludgeoning"}] * 2},
    "black bear":   {"cr": 0.5, "ac": 11, "speed": 30, "swim": 30, "abilities": (15, 12, 14),
                     "attacks": [{"name": "Rend", "bonus": 4, "damage": "1d6+2", "type": "slashing"}] * 2},
    "brown bear":   {"cr": 1, "ac": 11, "speed": 40, "abilities": (17, 12, 15), "size": "large",
                     "attacks": [{"name": "Bite", "bonus": 5, "damage": "1d8+3", "type": "piercing"},
                                 {"name": "Claw", "bonus": 5, "damage": "1d4+3", "type": "slashing", "prone": "large"}]},
    "dire wolf":    {"cr": 1, "ac": 14, "speed": 50, "abilities": (17, 15, 15), "size": "large",
                     "traits": ["pack tactics"],
                     "attacks": [{"name": "Bite", "bonus": 5, "damage": "1d10+3", "type": "piercing", "prone": "large"}]},
    "giant spider": {"cr": 1, "ac": 14, "speed": 30, "abilities": (14, 16, 12), "size": "large",
                     "attacks": [{"name": "Bite", "bonus": 5, "damage": "1d8+3", "type": "piercing", "poison": "2d6"}]},
}
WILD_SHAPE_CR = {2: 0.25, 4: 0.5, 8: 1}  # the highest Challenge Rating a druid can become, by level
# Circle of the Land spells by land type (SRD 5.2.1), by druid level: only the ones this app has are given
LAND_SPELLS = {
    "arid": {3: ["burning hands", "fire bolt"], 5: ["fireball"]},
    "polar": {3: ["fog cloud", "hold person", "ray of frost"]},
    "temperate": {3: ["misty step", "shocking grasp"]},
    "tropical": {3: ["ray of sickness"]},
}

# Warlock Pact Magic, by level: (how many slots, their level). They all come back on a short rest.
PACT_SLOTS = {1: (1, 1), 2: (2, 1), 3: (2, 2), 5: (2, 3), 7: (2, 4), 9: (2, 5), 11: (3, 5), 17: (4, 5)}
# Eldritch Invocations this app plays: (warlock level needed, what it does). The defaults are the first ones a
# warlock qualifies for, in this order.
INVOCATIONS = {
    "agonizing blast": (2, "Add your CHA modifier to Eldritch Blast's damage."),
    "repelling blast": (2, "When Eldritch Blast hits a Large or smaller creature, push it 10 feet away."),
    "fiendish vigor": (2, ("Cast False Life on yourself without a spell slot, getting the most temporary HP "
                           "(/cast false life).")),
    "eldritch mind": (1, "Advantage on CON saves to keep your Concentration."),
    "armor of shadows": (1, "Cast Mage Armor on yourself without a spell slot (/cast mage armor)."),
    "devil's sight": (2, "See normally in darkness, even magical darkness, out to 120 feet."),
}
INVOCATION_COUNT = {1: 1, 2: 3, 5: 5, 7: 6, 9: 7, 12: 8, 15: 9, 18: 10}
INVOCATION_SPELLS = {"armor of shadows": "mage armor", "fiendish vigor": "false life"}  # cast free, at will

# Sorcerer Metamagic: name -> (sorcery points, what it does). The app runs every one of these.
METAMAGIC = {
    "quickened spell": (2, "cast a spell that takes an action as a bonus action instead"),
    "empowered spell": (1, "reroll up to your CHA modifier in low damage dice (can join another option)"),
    "heightened spell": (2, "one target has Disadvantage on its first save against the spell"),
    "distant spell": (1, "double a spell's range: touch spells reach 30 feet (cast them at enemies out of reach)"),
    "subtle spell": (1, "cast without words or gestures: no one can tell, and you stay hidden"),
    "careful spell": (1, "allies caught in a spell that forces a save succeed on it and take no damage"),
}
METAMAGIC_COUNT = {2: 2, 10: 4, 17: 6}
# Font of Magic: a spell slot of each level costs (sorcery points, the sorcerer level needed to make one)
SLOT_COST = {1: (2, 2), 2: (3, 3), 3: (5, 5), 4: (6, 7), 5: (7, 9)}

# Class features that last a while, like a spell without one (minutes), so a save keeps them while they run
TIMED_FEATURES = {"sacred weapon": 10, "innate sorcery": 1, "wild shape": 10 * 60, "large form": 10}
RAGE_DAMAGE = {1: 2, 9: 3, 16: 4}  # Barbarian: extra damage on Strength attacks while raging
PRIMAL_KNOWLEDGE = ("acrobatics", "intimidation", "perception", "stealth", "survival")  # STR while raging (level 3)

SUBCLASSES = {"champion": "Champion", "hunter": "Hunter", "thief": "Thief", "evoker": "Evoker", "life": "Life Domain",
              "berserker": "Path of the Berserker", "devotion": "Oath of Devotion", "draconic": "Draconic Sorcery",
              "land": "Circle of the Land", "lore": "College of Lore", "open hand": "Warrior of the Open Hand",
              "fiend": "Fiend Patron"}

# Full-caster spell slots by class level (slots per spell level 1..9).
FULL_CASTER = {
    1: [2], 2: [3], 3: [4, 2], 4: [4, 3], 5: [4, 3, 2], 6: [4, 3, 3], 7: [4, 3, 3, 1],
    8: [4, 3, 3, 2], 9: [4, 3, 3, 3, 1], 10: [4, 3, 3, 3, 2], 11: [4, 3, 3, 3, 2, 1],
    12: [4, 3, 3, 3, 2, 1], 13: [4, 3, 3, 3, 2, 1, 1], 14: [4, 3, 3, 3, 2, 1, 1],
    15: [4, 3, 3, 3, 2, 1, 1, 1], 16: [4, 3, 3, 3, 2, 1, 1, 1], 17: [4, 3, 3, 3, 2, 1, 1, 1, 1],
    18: [4, 3, 3, 3, 3, 1, 1, 1, 1], 19: [4, 3, 3, 3, 3, 2, 1, 1, 1], 20: [4, 3, 3, 3, 3, 2, 2, 1, 1],
}

ASI_LEVELS = {4, 8, 12, 16, 19}
EXTRA_ASI = {"fighter": {6, 14}, "rogue": {10}}  # 2024: fighters and rogues get more


def asi_levels(cls: str) -> set[int]:
    """The levels where this class gets an Ability Score Improvement (or a feat)."""
    return ASI_LEVELS | EXTRA_ASI.get(cls, set())


def spell_slots(cls: str, level: int) -> list[int]:
    caster = CLASSES[cls]["caster"]
    if caster == "full":
        slots = FULL_CASTER[level]
    elif caster == "half":  # 2024 half casters (Ranger, Paladin) have slots from level 1
        slots = FULL_CASTER[(level + 1) // 2]
    elif caster == "pact":  # Warlock: a few slots, all of one level
        n, lvl = _by_level(PACT_SLOTS, level, (0, 1))
        slots = [0] * (lvl - 1) + [n]
    else:
        slots = []
    return (list(slots) + [0] * 9)[:9]


def attacks_per_action(cls: str, level: int) -> int:
    return _by_level(CLASSES[cls]["extra_attack"], level, 1)


def mastery_count(cls: str, level: int) -> int:
    return _by_level(CLASSES[cls]["masteries"], level, 0)


def features_at(cls: str, level: int) -> list[str]:
    return CLASSES[cls]["features"].get(level, [])


def _by_level(table: dict[int, int], level: int, default: int) -> int:
    n = default
    for lvl, count in sorted(table.items()):
        if level >= lvl:
            n = count
    return n


# Uses per rest of class resources, by class level: {class: {level: uses}}, and how they come back ("short": all
# on a short rest, "short1": one on a short rest and all on a long one, "long": all on a long rest).
RESOURCES = {
    "second wind":    ({"fighter": {1: 2, 4: 3, 10: 4}}, "short1"),
    "action surge":   ({"fighter": {2: 1, 17: 2}}, "short"),
    "favored enemy":  ({"ranger": {1: 2, 5: 3, 9: 4, 13: 5, 17: 6}}, "long"),
    "channel divinity": ({"cleric": {2: 2, 6: 3, 18: 4}, "paladin": {3: 2, 11: 3}}, "short1"),
    "arcane recovery": ({"wizard": {1: 1}}, "long"),
    "rage":           ({"barbarian": {1: 2, 3: 3, 6: 4, 12: 5, 17: 6}}, "short1"),
    "lay on hands":   ({"paladin": {lvl: 5 * lvl for lvl in range(1, 21)}}, "long"),  # a pool of HP
    "divine smite (free)": ({"paladin": {2: 1}}, "long"),  # Paladin's Smite: one Divine Smite without a slot
    "sorcery points": ({"sorcerer": {lvl: lvl for lvl in range(2, 21)}}, "long"),
    "innate sorcery": ({"sorcerer": {1: 2}}, "long"),
    "sorcerous restoration": ({"sorcerer": {5: 1}}, "long"),  # once a day, a short rest brings back some points
    "wild shape":     ({"druid": {2: 2, 6: 3, 17: 4}}, "short1"),
    "magical cunning": ({"warlock": {2: 1}}, "long"),  # half the Pact Magic slots back, once a day
    "focus points":   ({"monk": {lvl: lvl for lvl in range(2, 21)}}, "short"),
    "uncanny metabolism": ({"monk": {2: 1}}, "long"),
    "natural recovery": ({"druid": {6: 1}}, "long"),  # Circle of the Land: slots back on a short rest
}


def rage_damage(level: int) -> int:
    return _by_level(RAGE_DAMAGE, level, 0)


def resource_max(name: str, cls: str, level: int) -> int:
    owners, _ = RESOURCES[name]
    return _by_level(owners[cls], level, 0) if cls in owners else 0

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
WAR_MAGE = {"+1": "uncommon", "+2": "rare", "+3": "very rare"}
# Ioun Stones: kind -> (rarity, what it does, and the item keys for it)
IOUN = {
    "absorption": ("very rare", ("With your reaction it can cancel a spell of level 4 or lower cast near you (tell "
                                 "the GM), until it has cancelled 20 levels."), {}),
    "agility": ("very rare", "+2 Dexterity (up to 20).", {"score_up": ["DEX", 2]}),
    "awareness": ("rare", "Advantage on Initiative and Perception checks.", {"adv": ["initiative", "perception"]}),
    "fortitude": ("very rare", "+2 Constitution (up to 20).", {"score_up": ["CON", 2]}),
    "greater absorption": ("legendary", ("With your reaction it can cancel a spell of level 8 or lower cast near "
                                         "you (tell the GM), until it has cancelled 20 levels."), {}),
    "insight": ("very rare", "+2 Wisdom (up to 20).", {"score_up": ["WIS", 2]}),
    "intellect": ("very rare", "+2 Intelligence (up to 20).", {"score_up": ["INT", 2]}),
    "leadership": ("very rare", "+2 Charisma (up to 20).", {"score_up": ["CHA", 2]}),
    "mastery": ("legendary", "+1 to your proficiency bonus.", {"prof": 1}),
    "protection": ("rare", "+1 AC.", {"ac": 1}),
    "regeneration": ("legendary", "You regain 15 HP each hour while you have at least 1.", {"regen": ["15", 60]}),
    "reserve": ("rare", "Holds up to 4 levels of spells cast into it, for you to cast later (tell the GM).", {}),
    "strength": ("very rare", "+2 Strength (up to 20).", {"score_up": ["STR", 2]}),
    "sustenance": ("rare", "You don't need to eat or drink.", {}),
}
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
    # Items that cast spells (`casts`: spell -> how): `cost` charges (0: at will), `most` charges you may spend
    # (one spell level up for each past the first), `level` it's cast at (else the spell's own), `dc`/`attack` (else
    # your own), `daily` (once a dawn, apart from any charges), `beasts` (beasts only). `charges` the item holds,
    # `regain` each dawn (a long rest here: dice, "all", or none), `crumble` (a d20 when the last is spent: on a 1 it's
    # destroyed), `used_up` (gone when the last is spent), `spell_attack` (bonus to your spell attacks while held).
    "wand of binding": {"type": "wand", "rarity": "rare", "attune": True, "charges": 7, "regain": "1d6+1",
                        "crumble": True, "casts": {"hold monster": {"cost": 5, "dc": 17},
                                                   "hold person": {"cost": 2, "dc": 17}},
                        "desc": "7 charges: Hold Monster (5) or Hold Person (2), DC 17. Regains 1d6 + 1 a day."},
    "wand of fear": {"type": "wand", "rarity": "rare", "attune": True, "charges": 7, "regain": "1d6+1",
                     "crumble": True, "casts": {"command": {"cost": 1, "dc": 15}, "fear": {"cost": 3, "dc": 15}},
                     "desc": "7 charges: Command (1: flee or grovel) or Fear (3), DC 15. Regains 1d6 + 1 a day."},
    "wand of fireballs": {"type": "wand", "rarity": "rare", "attune": "spellcaster", "charges": 7,
                          "regain": "1d6+1", "crumble": True, "casts": {"fireball": {"cost": 1, "most": 3, "dc": 15}},
                          "desc": "7 charges: Fireball, DC 15 (1 charge, or up to 3 for a stronger one). Regains "
                                  "1d6 + 1 a day."},
    "wand of lightning bolts": {"type": "wand", "rarity": "rare", "attune": "spellcaster", "charges": 7,
                                "regain": "1d6+1", "crumble": True,
                                "casts": {"lightning bolt": {"cost": 1, "most": 3, "dc": 15}},
                                "desc": "7 charges: Lightning Bolt, DC 15 (1 charge, or up to 3 for a stronger one). "
                                        "Regains 1d6 + 1 a day."},
    "wand of magic detection": {"type": "wand", "rarity": "uncommon", "charges": 3, "regain": "1d3",
                                "casts": {"detect magic": {"cost": 1}},
                                "desc": "3 charges: Detect Magic. Regains 1d3 a day."},
    "wand of magic missiles": {"type": "wand", "rarity": "uncommon", "charges": 7, "regain": "1d6+1", "crumble": True,
                               "casts": {"magic missile": {"cost": 1, "most": 3}},
                               "desc": "7 charges: Magic Missile (1 charge, or up to 3 for more darts). Regains "
                                       "1d6 + 1 a day."},
    "wand of polymorph": {"type": "wand", "rarity": "very rare", "attune": "spellcaster", "charges": 7,
                          "regain": "1d6+1", "crumble": True, "casts": {"polymorph": {"cost": 1, "dc": 15}},
                          "desc": "7 charges: Polymorph, DC 15. Regains 1d6 + 1 a day."},
    "wand of web": {"type": "wand", "rarity": "uncommon", "attune": "spellcaster", "charges": 7, "regain": "1d6+1",
                    "crumble": True, "casts": {"web": {"cost": 1, "dc": 13}},
                    "desc": "7 charges: Web, DC 13. Regains 1d6 + 1 a day."},
    "wand of the war mage": {"type": "wand", "rarity": "uncommon", "attune": "spellcaster", "spell_attack": "bonus",
                             "desc": "While you hold it, its bonus (+1 to +3) is added to your spell attack rolls."},
    "staff of charming": {"type": "staff", "rarity": "rare", "attune": ["bard", "cleric", "druid", "sorcerer",
                                                                        "warlock", "wizard"],
                          "charges": 10, "regain": "1d8+2", "crumble": True,
                          "casts": {"charm person": {"cost": 1}, "command": {"cost": 1},
                                    "comprehend languages": {"cost": 1}},
                          "desc": "10 charges: Charm Person, Command or Comprehend Languages (1 each), with your "
                                  "spell save DC. Regains 1d8 + 2 a day."},
    "staff of fire": {"type": "staff", "rarity": "very rare", "attune": ["druid", "sorcerer", "warlock", "wizard"],
                      "resist": ["fire"],
                      "charges": 10, "regain": "1d6+4", "crumble": True,
                      "casts": {"burning hands": {"cost": 1}, "fireball": {"cost": 3}, "wall of fire": {"cost": 4}},
                      "desc": "You resist fire while you hold it. 10 charges: Burning Hands (1), Fireball (3) or "
                              "Wall of Fire (4), with your spell save DC. Regains 1d6 + 4 a day."},
    "staff of frost": {"type": "staff", "rarity": "very rare", "attune": ["druid", "sorcerer", "warlock", "wizard"],
                       "resist": ["cold"],
                       "charges": 10, "regain": "1d6+4", "crumble": True,
                       "casts": {"cone of cold": {"cost": 5}, "fog cloud": {"cost": 1}, "ice storm": {"cost": 4},
                                 "wall of ice": {"cost": 4}},
                       "desc": "You resist cold while you hold it. 10 charges: Fog Cloud (1), Ice Storm (4), Wall "
                               "of Ice (4) or Cone of Cold (5), with your spell save DC. Regains 1d6 + 4 a day."},
    "staff of healing": {"type": "staff", "rarity": "rare", "attune": ["bard", "cleric", "druid"], "charges": 10,
                         "regain": "1d6+4", "crumble": True,
                         "casts": {"cure wounds": {"cost": 1, "most": 4}, "lesser restoration": {"cost": 2},
                                   "mass cure wounds": {"cost": 5}},
                         "desc": "10 charges: Cure Wounds (1 a spell level, up to 4), Lesser Restoration (2) or "
                                 "Mass Cure Wounds (5). Regains 1d6 + 4 a day."},
    "staff of swarming insects": {"type": "staff", "rarity": "rare",
                                  "attune": ["bard", "cleric", "druid", "sorcerer", "warlock", "wizard"],
                                  "charges": 10, "regain": "1d6+4", "crumble": True,
                                  "casts": {"giant insect": {"cost": 4}, "insect plague": {"cost": 5}},
                                  "desc": "10 charges: Giant Insect (4) or Insect Plague (5), with your spell save "
                                          "DC. It can also fill the air around you with harmless insects for 10 "
                                          "minutes (1 charge: tell the GM). Regains 1d6 + 4 a day."},
    "staff of the woodlands": {"type": "staff", "rarity": "rare", "attune": "druid", "weapon": ["quarterstaff", 2],
                               "spell_attack": 2, "charges": 6, "regain": "1d6", "crumble": True,
                               "casts": {"animal friendship": {"cost": 1}, "awaken": {"cost": 5},
                                         "barkskin": {"cost": 2}, "locate animals or plants": {"cost": 2},
                                         "pass without trace": {"cost": 2}, "speak with animals": {"cost": 1},
                                         "speak with plants": {"cost": 3}, "wall of thorns": {"cost": 6}},
                               "desc": "A +2 quarterstaff, and +2 to your spell attacks while you hold it. 6 "
                                       "charges for its druid spells (Barkskin 2, Wall of Thorns 6...), and it can "
                                       "become a great tree (1 charge: tell the GM). Regains 1d6 a day."},
    "rod of alertness": {"type": "rod", "rarity": "very rare", "attune": True, "adv": ["perception", "initiative"],
                         "casts": {"detect evil and good": {"cost": 0}, "detect magic": {"cost": 0},
                                   "detect poison and disease": {"cost": 0}, "see invisibility": {"cost": 0}},
                         "desc": "Advantage on Perception checks and Initiative while you hold it, and it casts "
                                 "Detect Evil and Good, Detect Magic, Detect Poison and Disease and See Invisibility "
                                 "at will. Once a day, planted in the ground, it gives you and your allies in its "
                                 "light +1 AC and saves for 10 minutes (tell the GM)."},
    "rod of resurrection": {"type": "rod", "rarity": "legendary", "attune": True, "charges": 5, "regain": "1",
                            "crumble": True, "casts": {"heal": {"cost": 1}, "resurrection": {"cost": 5}},
                            "desc": "5 charges: Heal (1) or Resurrection (5). Regains 1 a day."},
    "ring of animal influence": {"type": "ring", "rarity": "rare", "charges": 3, "regain": "1d3",
                                 "casts": {"animal friendship": {"cost": 1, "dc": 13},
                                           "fear": {"cost": 1, "dc": 13, "beasts": True},
                                           "speak with animals": {"cost": 1}},
                                 "desc": "3 charges: Animal Friendship, Fear (beasts only) or Speak with Animals, DC "
                                         "13. Regains 1d3 a day."},
    "ring of jumping": {"type": "ring", "rarity": "uncommon", "attune": True, "casts": {"jump": {"cost": 0}},
                        "desc": "Casts Jump on you, at will."},
    "ring of telekinesis": {"type": "ring", "rarity": "very rare", "attune": True,
                            "casts": {"telekinesis": {"cost": 0}}, "desc": "Casts Telekinesis, at will."},
    "ring of three wishes": {"type": "ring", "rarity": "legendary", "charges": 3, "used_up": True,
                             "casts": {"wish": {"cost": 1}},
                             "desc": "3 charges, each a Wish. It turns to plain metal when the last is used."},
    "ring of water walking": {"type": "ring", "rarity": "uncommon", "casts": {"water walk": {"cost": 0}},
                              "desc": "Casts Water Walk on you, at will."},
    "amulet of the planes": {"type": "wondrous item", "rarity": "very rare", "attune": True,
                             "casts": {"plane shift": {"cost": 0, "check": 15}},
                             "desc": "Casts Plane Shift to a place you know, if you pass a DC 15 Intelligence "
                                     "(Arcana) check: fail and you land somewhere random."},
    "boots of levitation": {"type": "wondrous item", "rarity": "rare", "attune": True,
                            "casts": {"levitate": {"cost": 0}}, "desc": "Casts Levitate on you, at will."},
    "cape of the mountebank": {"type": "wondrous item", "rarity": "rare", "charges": 1, "regain": "all",
                               "casts": {"dimension door": {"cost": 1}},
                               "desc": "Once a day, casts Dimension Door, leaving a puff of smoke behind."},
    "chime of opening": {"type": "wondrous item", "rarity": "rare", "charges": 10, "used_up": True,
                         "casts": {"knock": {"cost": 1}},
                         "desc": "Strike it to cast Knock, with a ringing tone. It cracks after 10 uses."},
    "circlet of blasting": {"type": "wondrous item", "rarity": "uncommon", "charges": 1, "regain": "all",
                            "casts": {"scorching ray": {"cost": 1, "attack": 5}},
                            "desc": "Once a day, casts Scorching Ray (+5 to hit)."},
    "cloak of arachnida": {"type": "wondrous item", "rarity": "very rare", "attune": True, "resist": ["poison"],
                           "charges": 1, "regain": "all", "casts": {"web": {"cost": 1, "dc": 13}},
                           "desc": "You resist poison, climb walls and ceilings at your speed and walk through "
                                   "webs. Once a day, casts Web (DC 13)."},
    "crystal ball": {"type": "wondrous item", "rarity": "very rare", "attune": True,
                     "casts": {"scrying": {"cost": 0, "dc": 17}}, "desc": "Casts Scrying (DC 17), at will."},
    "cubic gate": {"type": "wondrous item", "rarity": "legendary", "charges": 3, "regain": "1d3",
                   "casts": {"gate": {"cost": 1}, "plane shift": {"cost": 1}},
                   "desc": "3 charges: Gate or Plane Shift, to the planes its six sides are keyed to. Regains 1d3 a "
                           "day."},
    "eyes of charming": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "charges": 3, "regain": "all",
                         "casts": {"charm person": {"cost": 1, "most": 3, "dc": 13}},
                         "desc": "3 charges: Charm Person, DC 13 (1 charge, or more for more people). All come back "
                                 "each day."},
    "hat of disguise": {"type": "wondrous item", "rarity": "uncommon", "attune": True,
                        "casts": {"disguise self": {"cost": 0}}, "desc": "Casts Disguise Self, at will."},
    "helm of comprehending languages": {"type": "wondrous item", "rarity": "uncommon",
                                        "casts": {"comprehend languages": {"cost": 0}},
                                        "desc": "Casts Comprehend Languages, at will."},
    "helm of telepathy": {"type": "wondrous item", "rarity": "uncommon", "attune": True,
                          "casts": {"detect thoughts": {"cost": 0, "dc": 13, "daily": True},
                                    "suggestion": {"cost": 0, "dc": 13, "daily": True}},
                          "desc": "Telepathy with anyone within 30 feet, and once a day each it casts Detect "
                                  "Thoughts and Suggestion (DC 13)."},
    "helm of teleportation": {"type": "wondrous item", "rarity": "rare", "attune": True, "charges": 3,
                              "regain": "1d3", "casts": {"teleport": {"cost": 1}},
                              "desc": "3 charges: Teleport. Regains 1d3 a day."},
    "medallion of thoughts": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "charges": 5,
                              "regain": "1d4", "casts": {"detect thoughts": {"cost": 1, "dc": 13}},
                              "desc": "5 charges: Detect Thoughts (DC 13). Regains 1d4 a day."},
    "robe of stars": {"type": "wondrous item", "rarity": "very rare", "attune": True, "saves": 1, "charges": 6,
                      "regain": "1d6", "casts": {"magic missile": {"cost": 1, "level": 5}},
                      "desc": "+1 to your saving throws. Six stars on it: pull one off to cast Magic Missile at "
                              "level 5 (1d6 come back each dusk). It can also carry you to the Astral Plane and "
                              "back (tell the GM)."},
    "sending stones": {"type": "wondrous item", "rarity": "uncommon", "charges": 1, "regain": "all",
                       "casts": {"sending": {"cost": 1}},
                       "desc": "A pair: once a day, cast Sending to whoever holds the other stone."},
    "wind fan": {"type": "wondrous item", "rarity": "uncommon", "fan": True, "casts": {"gust of wind": {"cost": 0,
                                                                                                    "dc": 13}},
                 "desc": "Casts Gust of Wind (DC 13). Each more use before the next dawn has a growing chance (20% "
                         "more each time) of tearing it to tatters."},
    # Always on, with more of what an item can do: `adv` (Advantage on: a skill, "initiative", "spell saves",
    # "poison saves"), `score_up` ([ability, +n]: up to 20), `skill_bonus`, `darkvision` (at least this) or
    # `darkvision_plus` (this much further), `min_speed`, `heavy_ok` (heavy armor doesn't slow you), `shield` (works
    # while you hold a shield; it is one, bonus from armor_of), `ranged_ac`, `spell_attacks_dis` (spell attacks
    # against you have Disadvantage), `displacement` (attacks against you have Disadvantage until you're hurt),
    # `weapon_profs`/`weapon_damage`, `death_save_10` (a death save of 9 or lower counts as 10), `double_hit_dice`,
    # `regen` ([dice, every so many minutes], with at least 1 HP), `cold_cut` (dice off cold damage), `unarmored_ac`
    # (your base AC with no armor), `spell_dc`, `prof` (proficiency bonus), `book` (read it: +2 to an ability).
    "amulet of proof against detection and location": {
        "type": "wondrous item", "rarity": "uncommon", "attune": True,
        "desc": "Divination magic can't target you, and scrying sensors can't see you, unless you allow it."},
    "arrow-catching shield": {"type": "armor", "rarity": "rare", "attune": True, "shield": True, "ranged_ac": 2,
                              "desc": "A shield: +2 more AC against ranged attacks. With your reaction you can take "
                                      "an arrow meant for someone next to you (tell the GM)."},
    "belt of dwarvenkind": {"type": "wondrous item", "rarity": "rare", "attune": True, "score_up": ["CON", 2],
                            "dwarvenkind": True,
                            "desc": "+2 Constitution (up to 20), you speak Dwarvish and have Advantage on Persuasion "
                                    "with dwarves. If you aren't a dwarf: darkvision 60 feet, and you resist poison "
                                    "with Advantage on saves against being Poisoned."},
    "boots of elvenkind": {"type": "wondrous item", "rarity": "uncommon", "adv": ["stealth"],
                           "desc": "Silent steps: Advantage on Stealth checks."},
    "boots of striding and springing": {"type": "wondrous item", "rarity": "uncommon", "attune": True,
                                        "min_speed": 30, "heavy_ok": True,
                                        "desc": "Your speed is at least 30 feet, and heavy armor or a heavy load "
                                                "doesn't slow you. Once a turn you can jump 30 feet for 10 feet of "
                                                "movement."},
    "boots of the winterlands": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "resist": ["cold"],
                                 "desc": "You resist cold damage, bitter cold doesn't hurt you, and ice and snow "
                                         "don't slow you."},
    "bracers of archery": {"type": "wondrous item", "rarity": "uncommon", "attune": True,
                           "weapon_profs": ["longbow", "shortbow"], "weapon_damage": {"longbow": 2, "shortbow": 2},
                           "desc": "You can use longbows and shortbows well, and they do 2 more damage."},
    "brooch of shielding": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "resist": ["force"],
                            "desc": "You resist force damage, and Magic Missile can't hurt you."},
    "cloak of displacement": {"type": "wondrous item", "rarity": "rare", "attune": True, "displacement": True,
                              "desc": "You seem to stand a little to one side: attacks against you have "
                                      "Disadvantage. Once you're hurt it stops until the start of your next turn."},
    "cloak of elvenkind": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "adv": ["stealth"],
                           "desc": "Advantage on Stealth checks, and Disadvantage on Perception checks to spot you."},
    "cloak of the manta ray": {"type": "wondrous item", "rarity": "uncommon", "attune": True,
                               "desc": "You breathe underwater and swim 60 feet a turn."},
    "eyes of minute seeing": {"type": "wondrous item", "rarity": "uncommon",
                              "desc": "You see tiny things up close (darkvision within a foot): Advantage on "
                                      "Investigation to examine something right in front of you."},
    "eyes of the eagle": {"type": "wondrous item", "rarity": "uncommon", "adv": ["perception"],
                          "desc": "Advantage on Perception checks that rely on sight, and you see small details far "
                                  "away."},
    "gloves of swimming and climbing": {"type": "wondrous item", "rarity": "uncommon", "attune": True,
                                        "desc": "You climb and swim at your full speed, with +5 to Athletics checks "
                                                "to climb or swim."},
    "gloves of thievery": {"type": "wondrous item", "rarity": "uncommon", "skill_bonus": {"sleight of hand": 5},
                           "desc": "Invisible on your hands: +5 to Sleight of Hand checks."},
    "goggles of night": {"type": "wondrous item", "rarity": "uncommon", "darkvision_plus": 60,
                         "desc": "Darkvision 60 feet, or 60 feet further if you have it already."},
    "mantle of spell resistance": {"type": "wondrous item", "rarity": "rare", "attune": True, "adv": ["spell saves"],
                                   "desc": "Advantage on saving throws against spells."},
    "necklace of adaptation": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "adv": ["poison saves"],
                               "desc": "You can breathe in any air or none, and have Advantage on saves against "
                                       "being Poisoned."},
    "periapt of wound closure": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "death_save_10": True,
                                 "double_hit_dice": True,
                                 "desc": "A death save of 9 or lower counts as a 10 (a success), and Hit Dice you "
                                         "spend heal double."},
    "ring of feather falling": {"type": "ring", "rarity": "rare", "attune": True,
                                "desc": "If you fall, you drift down 60 feet a turn and take no damage."},
    "ring of free action": {"type": "ring", "rarity": "rare", "attune": True,
                            "cond_immune": ["paralyzed", "restrained"],
                            "desc": "Nothing can Paralyze or Restrain you, magic can't slow you, and difficult "
                                    "terrain doesn't."},
    "ring of mind shielding": {"type": "ring", "rarity": "uncommon", "attune": True,
                               "desc": "No magic can read your thoughts or tell if you lie, and no one speaks into "
                                       "your mind unless you let them. It can turn invisible on your finger."},
    "ring of regeneration": {"type": "ring", "rarity": "very rare", "attune": True, "regen": ["1d6", 10],
                             "desc": "You regain 1d6 HP every 10 minutes while you have at least 1, and lost limbs "
                                     "grow back in a week."},
    "ring of swimming": {"type": "ring", "rarity": "uncommon", "desc": "You swim 40 feet a turn."},
    "ring of warmth": {"type": "ring", "rarity": "uncommon", "attune": True, "cold_cut": "2d8",
                       "desc": "Cold damage to you is 2d8 less, and freezing weather can't harm you."},
    "robe of eyes": {"type": "wondrous item", "rarity": "rare", "attune": True, "adv": ["perception"],
                     "darkvision": 120,
                     "desc": "Eyes all round: Advantage on Perception by sight, and darkvision and truesight 120 "
                             "feet. A Light or Daylight spell on it blinds you for a while."},
    "robe of the archmagi": {"type": "wondrous item", "rarity": "legendary", "attune": ["sorcerer", "warlock",
                                                                                      "wizard"],
                             "unarmored_ac": 15, "adv": ["spell saves"], "spell_dc": 2, "spell_attack": 2,
                             "desc": "With no armor your AC is 15 + Dexterity, you have Advantage on saves against "
                                     "spells, and your spell save DC and spell attacks are 2 higher."},
    "scarab of protection": {"type": "wondrous item", "rarity": "legendary", "attune": True, "ac": 1,
                             "adv": ["spell saves"],
                             "desc": "+1 AC and Advantage on saves against spells. It can turn 12 failed saves "
                                     "against necromancy or the undead into successes (tell the GM), then crumbles."},
    "sentinel shield": {"type": "armor", "rarity": "uncommon", "shield": True, "adv": ["initiative", "perception"],
                        "desc": "A shield with an eye on it: Advantage on Initiative and Perception while you hold "
                                "it."},
    "shield of the cavalier": {"type": "armor", "rarity": "very rare", "attune": True, "shield": True,
                               "desc": "A shield with +2 more AC. It can also bash for 2d6 + 2 force or wall you "
                                       "off from a blast for a minute (tell the GM)."},
    "slippers of spider climbing": {"type": "wondrous item", "rarity": "uncommon", "attune": True,
                                    "desc": "You walk up walls and across ceilings at your speed, hands free (not on "
                                            "ice or oil)."},
    "spellguard shield": {"type": "armor", "rarity": "very rare", "attune": True, "shield": True,
                          "adv": ["spell saves"], "spell_attacks_dis": True,
                          "desc": "A shield: Advantage on saves against spells, and spell attacks against you have "
                                  "Disadvantage."},
    "talisman of the sphere": {"type": "wondrous item", "rarity": "legendary", "attune": True,
                               "desc": "Helps you steer a Sphere of Annihilation (Advantage on the Arcana checks, "
                                       "and it moves further)."},
    "ioun stone": {"type": "wondrous item", "rarity": "rare", "attune": True, "choices": list(IOUN),
                   "kind_desc": "{ioun}",
                   "desc": "A stone that circles your head. Each kind does something different."},
    "manual of bodily health": {"type": "wondrous item", "rarity": "very rare", "book": "CON",
                                "desc": "Study it for 48 hours over 6 days and your Constitution goes up 2 for good "
                                        "(up to 30). Its magic is then gone for a century."},
    "manual of gainful exercise": {"type": "wondrous item", "rarity": "very rare", "book": "STR",
                                   "desc": "Study it for 48 hours over 6 days and your Strength goes up 2 for good "
                                           "(up to 30). Its magic is then gone for a century."},
    "manual of quickness of action": {"type": "wondrous item", "rarity": "very rare", "book": "DEX",
                                      "desc": "Study it for 48 hours over 6 days and your Dexterity goes up 2 for good "
                                              "(up to 30). Its magic is then gone for a century."},
    "tome of clear thought": {"type": "wondrous item", "rarity": "very rare", "book": "INT",
                              "desc": "Study it for 48 hours over 6 days and your Intelligence goes up 2 for good (up "
                                      "to 30). Its magic is then gone for a century."},
    "tome of leadership and influence": {"type": "wondrous item", "rarity": "very rare", "book": "CHA",
                                         "desc": "Study it for 48 hours over 6 days and your Charisma goes up 2 for "
                                                 "good (up to 30). Its magic is then gone for a century."},
    "tome of understanding": {"type": "wondrous item", "rarity": "very rare", "book": "WIS",
                              "desc": "Study it for 48 hours over 6 days and your Wisdom goes up 2 for good (up to "
                                      "30). Its magic is then gone for a century."},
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
    m = re.fullmatch(r"wand of the war mage \(?\+([123])\)?", n)
    if m:  # (its bonus is its kind)
        return "wand of the war mage", f"+{m.group(1)}"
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
    if found and ITEMS[found[0]].get("shield"):  # (a magic shield: a shield, the Cavalier's +2)
        return "shield", 2 if found[0] == "shield of the cavalier" else 0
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


def weapon_of(name: str) -> tuple[str, int] | None:
    """The plain weapon a magic item can be wielded as, and its bonus: 'staff of the woodlands' -> ('quarterstaff',
    2)."""
    found = find(name)
    w = ITEMS[found[0]].get("weapon") if found else None
    return (w[0], w[1]) if w else None


def rarity(name: str) -> str | None:
    found = find(name)
    if not found:
        return potion_rarity(name)
    key, choice = found
    if key == "belt of giant strength" and choice:
        return GIANT_BELTS[choice][1]
    if key == "wand of the war mage" and choice:
        return WAR_MAGE[choice]
    if key == "ioun stone" and choice:
        return IOUN[choice][0]
    return ITEMS[key]["rarity"]


def unrolled_kinds(name: str) -> list[str]:
    """The kinds a magic item or potion comes in, if it's named without one ('ring of resistance'): one is
    rolled when it's given. [] otherwise."""
    found = find(name)
    if found and found[0] == "wand of the war mage":
        return [] if found[1] else list(WAR_MAGE)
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
    who = f" by a {attuners(key)}" if isinstance(data.get("attune"), (str, list)) else ""
    text = data["desc"]
    if key == "wand of the war mage" and choice:
        text = f"While you hold it, {choice} to your spell attack rolls."
    if choice and data.get("kind_desc"):
        text = data["kind_desc"].format(choice=choice, resist=" and ".join(resists(key, choice)),
                                        score=(score(key, choice) or ("", ""))[1],
                                        ioun=IOUN.get(choice, ("", ""))[1])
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


def attuners(key: str) -> str:
    """Who may attune to an item, in words: 'bard, cleric or druid'."""
    who = ITEMS[key]["attune"]
    who = [who] if isinstance(who, str) else list(who)
    return ", ".join(who[:-1]) + " or " + who[-1] if len(who) > 1 else who[0]


def may_attune(key: str, cls: str, caster: bool) -> bool:
    """Whether a hero of this class can attune to the item ("spellcaster": anyone with spells)."""
    who = ITEMS[key].get("attune")
    if not isinstance(who, (str, list)):
        return True
    who = [who] if isinstance(who, str) else who
    return cls in who or ("spellcaster" in who and caster)


def casts(key: str) -> dict:
    """The spells an item casts: spell -> {cost, most, level, dc, attack, daily, beasts, check}."""
    return ITEMS.get(key, {}).get("casts", {})


def spell_attack(key: str, choice: str | None) -> int:
    """The bonus an item gives your spell attack rolls while you hold it."""
    b = ITEMS[key].get("spell_attack", 0)
    return int(choice) if b == "bonus" and choice else b if isinstance(b, int) else 0


def charge_cap(entry: str) -> int:
    """The most a hero's charges entry can hold: 'wand of fireballs' 7, 'helm of telepathy: suggestion' 1 (a
    once-a-day spell), 'wind fan: uses' (uses since dawn) 20."""
    item, _, pool = entry.partition(": ")
    if pool == "uses":
        return 20
    found = find(item)
    return 1 if pool else ITEMS[found[0]].get("charges", 0) if found else 0


def data_for(key: str, choice: str | None) -> dict:
    """An item's data with what its kind adds (an Ioun Stone of Agility: +2 Dexterity)."""
    data = ITEMS[key]
    return {**data, **IOUN[choice][2]} if key == "ioun stone" and choice in IOUN else data

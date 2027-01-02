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

from .. import naming

DAMAGE_TYPES = ["acid", "cold", "fire", "force", "lightning", "necrotic", "poison", "psychic", "radiant", "thunder"]
DRAGONS = {"black": "acid", "blue": "lightning", "brass": "fire", "bronze": "lightning", "copper": "acid",
           "gold": "fire", "green": "poison", "red": "fire", "silver": "cold", "white": "cold"}
GIANT_BELTS = {"hill": (21, "rare"), "frost": (23, "very rare"), "stone": (23, "very rare"),
               "fire": (25, "very rare"), "cloud": (27, "legendary"), "storm": (29, "legendary")}
WAR_MAGE = {"+1": "uncommon", "+2": "rare", "+3": "very rare"}
ALL_WEAPONS = ("club dagger greatclub handaxe javelin light-hammer mace quarterstaff sickle spear dart light-crossbow "
               "shortbow sling battleaxe flail glaive greataxe greatsword halberd lance longsword maul morningstar "
               "pike rapier scimitar shortsword trident warhammer war-pick whip blowgun hand-crossbow heavy-crossbow "
               "longbow musket pistol").replace("-", "_").split()
ALL_WEAPONS = [w.replace("_", " ") for w in ALL_WEAPONS]
RANGED_WEAPONS = ["light crossbow", "shortbow", "sling", "blowgun", "hand crossbow", "heavy crossbow", "longbow",
                  "musket", "pistol"]
MELEE_WEAPONS = [w for w in ALL_WEAPONS if w not in RANGED_WEAPONS]
CREATURE_TYPES = ["aberration", "beast", "celestial", "construct", "dragon", "elemental", "fey", "fiend", "giant",
                  "humanoid", "monstrosity", "ooze", "plant", "undead"]
AMMO = ["arrows", "bolts", "sling bullets", "needles", "bullets"]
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
    "armor of vulnerability": {"type": "armor", "rarity": "rare", "attune": True, "armor": True, "resist": "choice",
                               "choices": ["bludgeoning", "piercing", "slashing"], "curse": True,
                               "kind_desc": "You resist {resist} damage while you wear it. Cursed: once you attune, "
                                            "the other two of bludgeoning, piercing and slashing hurt you double, "
                                            "worn or not, until Remove Curse.",
                               "desc": "Armor that makes you resist bludgeoning, piercing or slashing damage. Cursed: "
                                       "once you attune, the other two hurt you double, worn or not, until Remove "
                                       "Curse."},
    "demon armor": {"type": "armor", "rarity": "very rare", "attune": True, "armor": True, "claws": True,
                    "curse_worn": True, "bases": ["padded", "leather", "studded leather", "hide", "chain shirt",
                                                  "scale mail", "breastplate", "half plate", "ring mail",
                                                  "chain mail", "splint", "plate"],
                    "desc": "+1 AC, you speak Abyssal, and its clawed gauntlets make your unarmed strikes +1, 1d8 "
                            "slashing. Cursed: once on, it won't come off until Remove Curse, and you have "
                            "Disadvantage on attacks against demons and on saves against their powers."},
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
                                 "resist": ["bludgeoning", "piercing", "slashing"], "switch": "shell",
                                 "desc": "Plate: you resist bludgeoning, piercing and slashing damage. Once a day "
                                         "(/use it, your action) it turns to metal shell: for 10 minutes you're "
                                         "immune to them instead."},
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
                             "desc": "While you hold it, its bonus (+1 to +3) is added to your spell attack rolls, "
                                     "and your spell attacks ignore half cover."},
    "staff of charming": {"type": "staff", "rarity": "rare", "attune": ["bard", "cleric", "druid", "sorcerer",
                                                                        "warlock", "wizard"],
                          "charges": 10, "regain": "1d8+2", "crumble": True,
                          "casts": {"charm person": {"cost": 1}, "command": {"cost": 1},
                                    "comprehend languages": {"cost": 1}},
                          "desc": "10 charges: Charm Person, Command or Comprehend Languages (1 each), with your "
                                  "spell save DC. Regains 1d8 + 2 a day. Against an Enchantment spell aimed only at "
                                  "you: once a day turn a failed save into a success; and after a success, your "
                                  "reaction and 1 charge turn the spell back on its caster."},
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
                            "missile_proof": True,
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
                            "cond_immune": ["paralyzed", "restrained"], "magic_only": True,
                            "desc": "Magic can't Paralyze or Restrain you (a spell like Hold Person; a net or a "
                                    "ghoul's claws still can), magic can't slow you, and difficult terrain "
                                    "doesn't."},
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
    # Magic weapons: `bases`: the weapons it can be, named in brackets after it ("flame tongue (longsword)"; one
    # is rolled if none is given); `bonus`: to attack and damage rolls; `extra`: [dice, damage type ("weapon": the
    # weapon's own), the creature types it's for (or None), label] on a hit; `crit`/`hit`: what a 20 or a hit
    # does besides (combat._weapon_crit, _weapon_hit); `dtype`: the damage type it deals instead; `thrown`: [range,
    # long range], and it flies back; `power`: what /use does with it (combat.weapon_power); `held`: its other
    # properties work only while it's your readied weapon; `charges_roll`: its charges when found.
    "berserker axe": {"type": "weapon", "rarity": "rare", "attune": True, "bases": ["battleaxe", "greataxe", "halberd"],
                      "bonus": 1, "hp_per_level": 1, "curse": "berserker",
                      "desc": "+1, and +1 max HP per level while you're attuned. Cursed: once attuned you can't let "
                              "it go (only Remove Curse ends it), other weapons attack with Disadvantage, and when "
                              "something hurts you, a DC 15 Wisdom save or you go berserk at the nearest creature."},
    "dagger of venom": {"type": "weapon", "rarity": "rare", "bases": ["dagger"], "bonus": 1, "power": "venom",
                        "hit": "venom",
                        "desc": "+1. Once a day, coat it in poison (/use it, a bonus action): the next creature it "
                                "hits in the next minute makes a DC 15 Constitution save or takes 2d10 poison damage "
                                "and is poisoned for a minute."},
    "dancing sword": {"type": "weapon", "rarity": "very rare", "attune": True, "power": "dance",
                      "bases": ["greatsword", "longsword", "rapier", "scimitar", "shortsword"],
                      "desc": "Toss it in the air (/use it, a bonus action) and it flies at an enemy on its own, "
                              "with your attack roll: one attack each bonus action, four in all, then it comes back "
                              "to your hand."},
    "defender": {"type": "weapon", "rarity": "legendary", "attune": True, "bases": MELEE_WEAPONS, "bonus": 3,
                 "defender": True,
                 "desc": "+3. The first time you attack with it on your turn, you can move some of that bonus to your "
                         "AC until your next turn (you're asked)."},
    "dragon slayer": {"type": "weapon", "rarity": "rare", "bases": ALL_WEAPONS, "bonus": 1,
                      "extra": [["3d6", "weapon", ["dragon"], "dragon slayer"]],
                      "desc": "+1, and 3d6 more damage to dragons."},
    "dwarven thrower": {"type": "weapon", "rarity": "very rare", "attune": "dwarf", "bases": ["warhammer"],
                        "bonus": 3, "thrown": [20, 60],
                        "desc": "+3. You can throw it (20/60 feet) and it flies back to your hand; a thrown hit does "
                                "1d8 more force damage (2d8 to a giant). Only a dwarf, or someone attuned to a Belt "
                                "of Dwarvenkind, can attune to it."},
    "energy bow": {"type": "weapon", "rarity": "very rare", "attune": True, "bases": ["longbow", "shortbow"],
                   "bonus": 1, "dtype": "force", "no_ammo": True,
                   "desc": "+1. It makes its own glowing arrows (no ammunition needed), which do force damage. It can "
                           "also pin a creature (DC 15 Strength save), fetch a creature or object to you, or shoot a "
                           "60-foot ladder of light up a wall: tell the GM."},
    "flame tongue": {"type": "weapon", "rarity": "rare", "attune": True, "bases": MELEE_WEAPONS, "power": "ignite",
                     "desc": "Speak its command word (/use it, a bonus action) and flames wrap it: 2d6 more fire "
                             "damage on a hit, and light 40 feet around, until you put them out (/use it again)."},
    "frost brand": {"type": "weapon", "rarity": "very rare", "attune": True, "held": True, "resist": ["fire"],
                    "bases": ["glaive", "greatsword", "longsword", "rapier", "scimitar", "shortsword"],
                    "extra": [["1d6", "cold", None, "frost brand"]],
                    "desc": "1d6 more cold damage on a hit, and you resist fire damage while you hold it. Drawing it "
                            "can put out ordinary flames within 30 feet (once an hour)."},
    "giant slayer": {"type": "weapon", "rarity": "rare", "bases": ALL_WEAPONS, "bonus": 1, "hit": "giant slayer",
                     "extra": [["2d6", "weapon", ["giant"], "giant slayer"]],
                     "desc": "+1. A giant it hits takes 2d6 more damage and makes a DC 15 Strength save or falls "
                             "prone."},
    "hammer of thunderbolts": {"type": "weapon", "rarity": "legendary", "attune": True, "bases": ["maul", "warhammer"],
                               "bonus": 1, "charges": 5, "regain": "1d4+1", "thrown": [20, 60], "throw_cost": 1,
                               "crit": "giants bane",
                               "desc": "+1. Spend a charge to throw it (20/60 feet; it flies back): a hit thunders, "
                                       "and the target and every enemy near it make a DC 17 Constitution save or are "
                                       "stunned until the end of your next turn. 5 charges, 1d4+1 back each dawn. "
                                       "With a Belt of Giant Strength or Gauntlets of Ogre Power, their Strength is 4 "
                                       "higher (up to 30), and a giant you hit with a 20 makes a DC 17 Constitution "
                                       "save or dies."},
    "holy avenger": {"type": "weapon", "rarity": "legendary", "attune": "paladin", "bases": ALL_WEAPONS, "bonus": 3,
                     "held": True, "adv": ["spell saves"],
                     "extra": [["2d10", "radiant", ["fiend", "undead"], "holy avenger"]],
                     "desc": "+3, and 2d10 more radiant damage to fiends and undead. While you hold it, you and your "
                             "allies near you have Advantage on saves against spells."},
    "javelin of lightning": {"type": "weapon", "rarity": "uncommon", "bases": ["javelin"], "lightning": True,
                             "power": "bolt",
                             "desc": "Its hits can do lightning damage instead. Once a day, throw it as a bolt of "
                                     "lightning (/use it at <target>): a 5-foot line to it. The target and anyone else "
                                     "in the line (name them after it, with commas: /use it at Orc, Goblin) make a "
                                     "DC 13 Dexterity save or take 4d6 lightning damage (half on a success), and "
                                     "it's back in your hand."},
    "luck blade": {"type": "weapon", "rarity": "legendary", "attune": True, "bonus": 1, "saves": 1, "luck": True,
                   "bases": ["glaive", "greatsword", "longsword", "rapier", "scimitar", "sickle", "shortsword"],
                   "charges": 3, "charges_roll": "1d3", "casts": {"wish": {"cost": 1, "daily": True}},
                   "desc": "+1, and +1 to your saving throws. Once a day you can reroll a failed d20 test (you're "
                           "asked). And it holds 1d3 Wishes: cast one once a day (/cast wish)."},
    "mace of disruption": {"type": "weapon", "rarity": "rare", "attune": True, "bases": ["mace"],
                           "hit": "disruption", "extra": [["2d6", "radiant", ["fiend", "undead"], "disruption"]],
                           "desc": "A fiend or undead it hits takes 2d6 more radiant damage; left with 25 HP or "
                                   "fewer, it makes a DC 15 Wisdom save or is destroyed (frightened if it saves). It "
                                   "shines 20 feet around."},
    "mace of smiting": {"type": "weapon", "rarity": "rare", "bases": ["mace"], "bonus": 1, "crit": "smiting",
                        "desc": "+1 (+3 against constructs). A 20 does 7 more damage (14 to a construct, which is "
                                "destroyed if it's left with 25 HP or fewer)."},
    "mace of terror": {"type": "weapon", "rarity": "rare", "attune": True, "bases": ["mace"], "charges": 3,
                       "regain": "1d3", "power": "terror",
                       "desc": "Spend a charge (/use it, your action) and enemies within 30 feet make a DC 15 Wisdom "
                               "save or are frightened for a minute, running from you. 3 charges, 1d3 back each "
                               "dawn."},
    "nine lives stealer": {"type": "weapon", "rarity": "very rare", "attune": True, "bases": ALL_WEAPONS, "bonus": 2,
                           "charges": 9, "charges_roll": "1d8+1", "crit": "nine lives",
                           "desc": "+2. A 20 against a creature with fewer than 100 HP: it makes a DC 15 Constitution "
                                   "save or dies (constructs and undead always save), using a charge. 1d8+1 charges, "
                                   "and none come back."},
    "oathbow": {"type": "weapon", "rarity": "very rare", "attune": True, "bases": ["longbow", "shortbow"],
                "oath": True,
                "desc": "Name a target your sworn enemy when you shoot it (you're asked). Against it: Advantage, its "
                        "cover doesn't help, long range doesn't hurt, and 3d6 more piercing damage. While it lives, "
                        "other weapons attack with Disadvantage. One sworn enemy a day: a new one after the "
                        "next dawn."},
    "quarterstaff of the acrobat": {"type": "weapon", "rarity": "very rare", "attune": True, "bases": ["quarterstaff"],
                                    "bonus": 2, "held": True, "adv": ["acrobatics"], "thrown": [30, 120],
                                    "deflect": 5,
                                    "desc": "+2, and Advantage on Acrobatics while you hold it. Throw it (30/120 feet) "
                                            "and it flies back. Once a short rest, when you're hit, it twirls to give "
                                            "you +5 AC against that attack, which might make it miss. It can also "
                                            "become a 6-inch rod or a 10-foot pole."},
    "scimitar of speed": {"type": "weapon", "rarity": "very rare", "attune": True, "bases": ["scimitar"], "bonus": 2,
                          "power": "speed",
                          "desc": "+2, and one attack with it as a bonus action each turn (/use it)."},
    "sun blade": {"type": "weapon", "rarity": "rare", "attune": True, "bases": ["longsword"], "bonus": 2,
                  "dtype": "radiant", "finesse": True, "extra": [["1d8", "radiant", ["undead"], "sun blade"]],
                  "desc": "A blade of sunlight: +2, finesse, radiant damage, and 1d8 more to undead. Training with "
                          "longswords or shortswords covers it. It sheds sunlight 15 feet around."},
    "sword of life stealing": {"type": "weapon", "rarity": "rare", "attune": True, "crit": "life stealing",
                               "bases": ["glaive", "greatsword", "longsword", "rapier", "scimitar", "shortsword"],
                               "desc": "A 20 does 15 more necrotic damage (not to constructs or undead), and you gain "
                                       "that many temporary HP."},
    "sword of sharpness": {"type": "weapon", "rarity": "very rare", "attune": True, "crit": "sharpness",
                           "bases": ["glaive", "greatsword", "longsword", "scimitar"],
                           "desc": "A 20 does 14 more slashing damage and wears the target down (1 Exhaustion level). "
                                   "Against objects its damage dice are always their highest."},
    "sword of wounding": {"type": "weapon", "rarity": "rare", "attune": True, "hit": "wounding",
                          "bases": ["glaive", "greatsword", "longsword", "rapier", "scimitar", "shortsword"],
                          "extra": [["2d6", "necrotic", None, "wounding"]],
                          "desc": "2d6 more necrotic damage on a hit, and a DC 15 Constitution save or the target "
                                  "can't heal until it saves (it tries again each turn)."},
    "thunderous greatclub": {"type": "weapon", "rarity": "very rare", "attune": True, "bases": ["greatclub"],
                             "score": ["STR", 20], "power": "thunder",
                             "extra": [["1d8", "thunder", None, "thunderous greatclub"]],
                             "desc": "Your Strength is 20 while you're attuned (unless it's higher), and it does 1d8 "
                                     "more thunder damage. Strike the ground (/use it, your action) for a clap of "
                                     "thunder: enemies close by make a DC 15 Strength save or fall prone. Once a day, "
                                     "/use it earthquake: a DC 20 Dexterity save or prone for every enemy, and "
                                     "concentration breaks on a DC 20 Constitution save."},
    "trident of fish command": {"type": "weapon", "rarity": "uncommon", "attune": True, "bases": ["trident"],
                                "charges": 3, "regain": "1d3",
                                "casts": {"dominate beast": {"cost": 1, "dc": 15, "beasts": True}},
                                "desc": "Spend a charge to cast Dominate Beast (save DC 15) on a beast that can swim "
                                        "(/cast dominate beast). 3 charges, 1d3 back each dawn."},
    "vicious weapon": {"type": "weapon", "rarity": "rare", "bases": ALL_WEAPONS,
                       "extra": [["2d6", "weapon", None, "vicious"]],
                       "desc": "2d6 more damage to any creature it hits."},
    "vorpal sword": {"type": "weapon", "rarity": "legendary", "attune": True, "bonus": 3, "crit": "vorpal",
                     "bases": ["glaive", "greatsword", "longsword", "scimitar"], "pierces": "slashing",
                     "desc": "+3, and it cuts through resistance to slashing damage. A 20 cuts off the target's head "
                             "(30 more damage instead to something with no head, or that's immune to slashing)."},
    "weapon of warning": {"type": "weapon", "rarity": "uncommon", "attune": True, "bases": ALL_WEAPONS,
                          "adv": ["initiative"],
                          "desc": "You and your allies near you have Advantage on Initiative, and it wakes you "
                                  "all when a fight starts."},
    "ammunition of slaying": {"type": "weapon", "rarity": "very rare", "choices": CREATURE_TYPES, "slaying": True,
                              "kind_desc": "If a {choice} takes damage from it, the {choice} makes a DC 17 "
                                           "Constitution save: 6d10 more force damage, or half on a success. Then "
                                           "it's ordinary.",
                              "desc": "Made to slay one kind of creature."},
    "rod of lordly might": {"type": "rod", "rarity": "legendary", "attune": True, "bonus": 3, "power": "button",
                            "base_bonus": {"longsword": 0, "shortsword": 0},  # (the fiery blade: 2d6 fire, no +3)
                            "bases": ["mace", "longsword", "shortsword", "battleaxe", "spear"], "hit": "lordly",
                            "desc": "A +3 mace. Press a button (/use it longsword, shortsword, battleaxe, spear or "
                                    "mace; a bonus action) to make it a flaming sword (2d6 more fire damage, but no "
                                    "+3), or a +3 axe or spear. Once a day each, on a hit: Drain Life (DC 17 "
                                    "Constitution save or 4d6 necrotic, and you heal half) or Paralyze (DC 17 "
                                    "Constitution save or paralyzed for a minute); and Terrify (/use it terrify, your "
                                    "action: every creature within 30 feet, allies too, DC 17 Wisdom save or "
                                    "frightened). Its other buttons (a ladder, a battering ram, a compass) are the "
                                    "GM's to play."},
    "staff of striking": {"type": "staff", "rarity": "very rare", "attune": True, "weapon": ["quarterstaff", 3],
                          "charges": 10, "regain": "1d6+4", "crumble": True, "hit": "striking",
                          "desc": "A +3 quarterstaff. On a hit, spend up to 3 charges: 1d6 more force damage each "
                                  "(you're asked). 10 charges, 1d6+4 back each dawn."},
    "staff of thunder and lightning": {"type": "staff", "rarity": "very rare", "attune": True,
                                       "weapon": ["quarterstaff", 2], "hit": "thunder and lightning",
                                       "power": "storm",
                                       "desc": "A +2 quarterstaff. Once a day each: on a hit, Lightning (2d6 more "
                                               "lightning damage) or Thunder (DC 17 Constitution save or stunned), or "
                                               "both with a bonus action; Lightning Strike (/use it lightning: a DC 17 "
                                               "Dexterity save or 9d6 lightning damage); Thunderclap (/use it "
                                               "thunderclap: every creature near you, allies too, DC 17 Constitution "
                                               "save or 2d6 thunder damage and deafened, half and not deafened on a "
                                               "success)."},
    "staff of withering": {"type": "staff", "rarity": "rare", "attune": True, "weapon": ["quarterstaff", 0],
                           "charges": 3, "regain": "1d3", "hit": "withering",
                           "desc": "A magic quarterstaff. On a hit, spend a charge (you're asked): 2d10 more necrotic "
                                   "damage, and a DC 15 Constitution save or the target has Disadvantage on Strength "
                                   "and Constitution checks and saves for an hour. 3 charges, 1d3 back each dawn."},
    "staff of power": {"type": "staff", "rarity": "very rare", "attune": ["sorcerer", "warlock", "wizard"],
                       "weapon": ["quarterstaff", 2], "held": True, "ac": 2, "saves": 2, "spell_attack": 2,
                       "charges": 20, "regain": "2d8+4", "last_roll": {"20": "1d8+2", "1": "quarterstaff +2"},
                       "switch": "break", "blast": 4,
                       "casts": {"cone of cold": {"cost": 5}, "fireball": {"cost": 5, "level": 5},
                                 "globe of invulnerability": {"cost": 6}, "hold monster": {"cost": 5},
                                 "levitate": {"cost": 2}, "lightning bolt": {"cost": 5, "level": 5},
                                 "magic missile": {"cost": 1}, "ray of enfeeblement": {"cost": 1},
                                 "wall of force": {"cost": 5}},
                       "desc": "A +2 quarterstaff; while you hold it, +2 to AC, saving throws and spell attacks. 20 "
                               "charges (2d8 + 4 back each dawn), with your spell save DC: Magic Missile or Ray of "
                               "Enfeeblement (1), Levitate (2), Cone of Cold, Fireball or Lightning Bolt (level 5), "
                               "Hold Monster or Wall of Force (5), Globe of Invulnerability (6). The last charge: a "
                               "d20, and on a 1 it's just a +2 quarterstaff; on a 20, 1d8 + 2 come back. Break it "
                               "(/use it break): a huge blast, 4 force damage per charge to everyone within 30 feet "
                               "(DC 17 Dexterity for half) and 16 per charge to you, unless you vanish to another "
                               "plane (50%)."},
    "staff of the magi": {"type": "staff", "rarity": "legendary", "attune": ["sorcerer", "warlock", "wizard"],
                          "weapon": ["quarterstaff", 2], "held": True, "spell_attack": 2, "adv": ["spell saves"],
                          "charges": 50, "regain": "4d6+2", "last_roll": {"20": "1d12+1"}, "switch": "break",
                          "blast": 6,
                          "casts": {"arcane lock": {"cost": 0}, "conjure elemental": {"cost": 7},
                                    "detect magic": {"cost": 0}, "dispel magic": {"cost": 3},
                                    "enlarge/reduce": {"cost": 0}, "fireball": {"cost": 7, "level": 7},
                                    "flaming sphere": {"cost": 2}, "ice storm": {"cost": 4},
                                    "invisibility": {"cost": 2}, "knock": {"cost": 2}, "light": {"cost": 0},
                                    "lightning bolt": {"cost": 7, "level": 7}, "mage hand": {"cost": 0},
                                    "passwall": {"cost": 5}, "plane shift": {"cost": 7},
                                    "protection from evil and good": {"cost": 0}, "telekinesis": {"cost": 5},
                                    "wall of fire": {"cost": 4}, "web": {"cost": 2}},
                          "desc": "A +2 quarterstaff; while you hold it, +2 to spell attacks and Advantage on saves "
                                  "against spells. When a spell is aimed only at you, your reaction can soak it up "
                                  "(you're asked): it does nothing, and the staff gains its level in charges (past "
                                  "50, it explodes). 50 charges (4d6 + 2 back each dawn), with your spell save DC: "
                                  "free ones (Light, Mage Hand, Detect Magic, Enlarge/Reduce...), Web or Flaming "
                                  "Sphere (2), Dispel Magic (3), Ice Storm or Wall of Fire (4), Passwall or "
                                  "Telekinesis (5), level 7 Fireball or Lightning Bolt, Conjure Elemental or Plane "
                                  "Shift (7). The last charge: a d20, and on a 20, 1d12 + 1 come back. Break it (/use "
                                  "it break): 6 force damage per charge to everyone within 30 feet (DC 17 Dexterity "
                                  "for half) and 16 per charge to you, unless you vanish to another plane (50%)."},
    "staff of the python": {"type": "staff", "rarity": "uncommon", "attune": True, "switch": "python",
                            "summon": ["giant constrictor snake", 1, 10 ** 7],
                            "desc": "Throw it (/use it, your action) and it becomes a Giant Constrictor Snake that "
                                    "obeys you, acting right after you. Call it back (/use it again, a bonus action): "
                                    "it heals fully, but rests an hour. If the snake dies, the staff shatters."},
    # ── Switched on with /use (quill/wondrous.py) ──
    "boots of speed": {"type": "wondrous item", "rarity": "rare", "attune": True, "switch": "speed",
                       "desc": "Click your heels (/use them, a bonus action): your Speed doubles, and opportunity "
                               "attacks against you have Disadvantage. /use them again to stop. 10 minutes in all, "
                               "then they rest until a long rest."},
    "cloak of invisibility": {"type": "wondrous item", "rarity": "legendary", "attune": True, "charges": 3,
                              "regain": "1d3", "switch": "hood",
                              "desc": "Pull up the hood (/use it, your action, a charge): you're Invisible for an "
                                      "hour, or until you pull it down (/use it again). 3 charges, 1d3 back each "
                                      "dawn."},
    "ring of invisibility": {"type": "ring", "rarity": "legendary", "attune": True, "switch": "vanish",
                             "desc": "Turn invisible (/use it, your action) for as long as you like; /use it again "
                                     "(a bonus action) to be seen."},
    "cloak of the bat": {"type": "wondrous item", "rarity": "rare", "attune": True, "adv": ["stealth"],
                         "switch": "bat", "casts": {"polymorph": {"cost": 0, "daily": True}},
                         "desc": "Advantage on Stealth. In dim light or darkness, grip its edges to fly 40 feet a "
                                 "turn (/use it; again to land), and once a day turn into a bat (/cast polymorph "
                                 "from cloak of the bat)."},
    "winged boots": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "charges": 4, "regain": "1d4",
                     "switch": "wings", "fly": 60,
                     "desc": "Spend a charge (/use them, your action) to fly 30 feet a turn for an hour; you float "
                             "down gently when it ends. 4 charges, 1d4 back each dawn."},
    "wings of flying": {"type": "wondrous item", "rarity": "rare", "attune": True, "switch": "wings", "fly": 60,
                        "rest": "1d12",
                        "desc": "The cloak becomes wings (/use it, your action): fly 60 feet a turn for an hour, or "
                                "until you /use it again. If you're aloft then, you fall. Then 1d12 hours before "
                                "they work again."},
    "broom of flying": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "switch": "ride",
                        "desc": "Stand astride it (/use it, your action) and fly 50 feet a turn (30 carrying over "
                                "200 pounds), until you land (/use it again). It can fly alone to a place you know "
                                "within a mile, and come back when you call: tell the GM."},
    "carpet of flying": {"type": "wondrous item", "rarity": "very rare", "switch": "ride",
                         "choices": ["small", "medium", "large", "huge"],
                         "kind_desc": "A {choice} carpet. Speak its command word (/use it, your action) and it flies "
                                      "you (and anyone else on it) until you land it (/use it again). Small: 3 by 5 "
                                      "feet, 200 pounds, 80 feet a turn; medium 4 by 6, 400, 60; large 5 by 7, 600, "
                                      "40; huge 6 by 9, 800, 30. Up to twice the weight at half speed.",
                         "desc": "Speak its command word (/use it, your action) and it flies, carrying you and "
                                 "others, until you land it (/use it again). The smaller it is, the faster: 80 feet "
                                 "a turn for the smallest, 30 for the largest."},
    "gem of seeing": {"type": "wondrous item", "rarity": "rare", "attune": True, "charges": 3, "regain": "1d3",
                      "switch": "see", "minutes": 10, "effect": "truesight",
                      "desc": "Spend a charge (/use it, your action): for 10 minutes, looking through it you see "
                              "what's really there (Truesight, 120 feet): invisible things, illusions, shapechangers. "
                              "3 charges, 1d3 back each dawn."},
    "ring of x-ray vision": {"type": "ring", "rarity": "rare", "attune": True, "switch": "see", "minutes": 1,
                             "effect": "x-ray vision",
                             "desc": "See through walls for a minute (/use it, your action): 30 feet, through a foot "
                                     "of stone or 3 of wood, not lead. Using it again before a long rest takes a DC "
                                     "15 Constitution save, or a level of exhaustion."},
    "wand of enemy detection": {"type": "wand", "rarity": "rare", "attune": True, "charges": 7, "regain": "1d6+1",
                                "crumble": True, "switch": "see", "minutes": 1, "effect": "enemy sense",
                                "desc": "Spend a charge (/use it, your action): for a minute you know which way the "
                                        "nearest foe within 60 feet is, even hidden or invisible. 7 charges, 1d6 + 1 "
                                        "back each dawn."},
    "wand of secrets": {"type": "wand", "rarity": "uncommon", "charges": 3, "regain": "1d3", "switch": "secrets",
                        "desc": "Spend a charge (/use it, your action): it points to the nearest secret door or trap "
                                "within 60 feet. 3 charges, 1d3 back each dawn."},
    "periapt of health": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "adv": ["poison saves"],
                          "switch": "heal",
                          "desc": "Once a day, heal 2d4 + 2 HP (/use it, your action). Advantage on saves against "
                                  "being poisoned."},
    "pearl of power": {"type": "wondrous item", "rarity": "uncommon", "attune": "spellcaster", "switch": "pearl",
                       "desc": "Once a day, get back a spent spell slot of level 3 or lower (/use it, your action)."},
    "robe of scintillating colors": {"type": "wondrous item", "rarity": "very rare", "attune": True, "charges": 3,
                                     "regain": "1d3", "switch": "dazzle",
                                     "desc": "Spend a charge (/use it, your action): dazzling colors until the end "
                                             "of your next turn. Attacks against you have Disadvantage, and each "
                                             "creature that sees it (allies too) makes a DC 15 Wisdom save or is "
                                             "stunned. 3 charges, 1d3 back "
                                             "each dawn."},
    "dust of disappearance": {"type": "wondrous item", "rarity": "uncommon", "switch": "vanish dust",
                              "desc": "Throw it in the air (/use it, your action): you and everyone within 10 feet "
                                      "turn invisible for 2d4 minutes, each until they attack, deal damage or cast "
                                      "a spell. One use."},
    "horn of blasting": {"type": "wondrous item", "rarity": "rare", "switch": "blast",
                         "desc": "Blow it (/use it, your action): enemies in a 30-foot cone make a DC 15 Constitution "
                                 "save, 5d8 thunder damage and deafened for a minute, or half on a success. Each blast "
                                 "has a 1 in 5 chance to burst the horn: 10d6 force damage to you."},
    "necklace of fireballs": {"type": "wondrous item", "rarity": "rare", "charges": 9, "charges_roll": "1d6+3",
                              "used_up": True, "casts": {"fireball": {"cost": 1, "most": 5, "dc": 15}},
                              "desc": "1d6 + 3 beads. Throw one (/use it, your action): a Fireball, DC 15. Throw more "
                                      "at once for 1d6 more damage each, up to 5 (/use necklace of fireballs "
                                      "level 7)."},
    "bead of force": {"type": "wondrous item", "rarity": "rare", "switch": "bead",
                      "desc": "Throw it (/use it, your action): each creature in a 10-foot sphere makes a DC 15 "
                              "Dexterity save or takes 5d4 force damage and is trapped in a ball of force for a "
                              "minute, where nothing gets in or out. One use (they're found 1d4 + 4 together)."},
    "ring of the ram": {"type": "ring", "rarity": "rare", "attune": True, "charges": 3, "regain": "1d3",
                        "switch": "ram",
                        "desc": "Spend 1 to 3 charges (/use it 2 at <target>, your action): a spectral ram's head "
                                "attacks (+7), 2d10 force damage and a 5-foot shove per charge. Or break an object "
                                "(tell the GM). 3 charges, 1d3 back each dawn."},
    "ring of shooting stars": {"type": "ring", "rarity": "very rare", "attune": True, "charges": 6,
                               "regain": "1d6", "switch": "stars",
                               "casts": {"faerie fire": {"cost": 1}, "dancing lights": {"cost": 0},
                                         "light": {"cost": 0}},
                               "desc": "Light and Dancing Lights at will, Faerie Fire (1 charge), and Shooting Stars: "
                                       "1 to 3 charges, a mote each at an enemy (/use it stars 2 at <target>), DC 15 "
                                       "Dexterity save or 5d4 radiant damage, half on a success. Its Lightning "
                                       "Spheres (2 charges) are the GM's to play. 6 charges, 1d6 back each dawn."},
    "wand of paralysis": {"type": "wand", "rarity": "rare", "attune": "spellcaster", "charges": 7,
                          "regain": "1d6+1", "crumble": True, "switch": "ray",
                          "desc": "Spend a charge (/use it at <target>, your action): a blue ray, DC 15 Constitution "
                                  "save or paralyzed for a minute (it saves again after each of its turns). 7 charges, "
                                  "1d6 + 1 back each dawn."},
    "gem of brightness": {"type": "wondrous item", "rarity": "uncommon", "charges": 50, "used_up": True,
                          "switch": "gleam",
                          "desc": "50 charges. Light (/use it light, free); a beam (/use it beam at <target>, 1 "
                                  "charge): DC 15 Constitution save or blinded for a minute (saving again after each "
                                  "of its turns); a flare (/use it flare at <target>, 5 charges) does the same to "
                                  "every "
                                  "creature in a 30-foot cone at it, allies too. Then it's a plain 50 gp gem."},
    "pipes of haunting": {"type": "wondrous item", "rarity": "uncommon", "charges": 3, "regain": "1d3",
                          "switch": "haunt",
                          "desc": "Play them (/use them, your action, a charge): enemies within 30 feet make a DC 15 "
                                  "Wisdom save or are frightened for a minute (saving again after each of their "
                                  "turns). 3 charges, 1d3 back each dawn."},
    "rope of entanglement": {"type": "wondrous item", "rarity": "rare", "switch": "entangle",
                             "desc": "It darts out (/use it at <target>, your action): DC 15 Dexterity save or "
                                     "restrained until you let go (/use it again, a bonus action) or it breaks free "
                                     "(its action: a DC 15 Athletics or Acrobatics check)."},
    "iron bands": {"type": "wondrous item", "rarity": "rare", "switch": "bands",
                   "desc": "Throw it (/use it at <target>, your action, once a day): a ranged attack (your "
                           "Dexterity and proficiency); on a hit, iron bands hold a Huge or smaller creature "
                           "restrained until you release it (/use it again, a bonus action) or it breaks them (its "
                           "action: a DC 20 Athletics check, which destroys them; fail once and it can't again)."},
    "rod of rulership": {"type": "rod", "rarity": "rare", "attune": True, "switch": "rule",
                         "desc": "Once a day, command obedience (/use it, your action): each enemy you choose within "
                                 "120 feet makes a DC 15 Wisdom save or is charmed for 8 hours, taking you as its "
                                 "leader, until you or your allies harm it."},
    "dust of sneezing and choking": {"type": "wondrous item", "rarity": "uncommon", "switch": "sneeze",
                                     "desc": "Looks just like Dust of Disappearance. Throw it (/use it, your action) "
                                             "and you and every creature within 30 feet make a DC 15 Constitution "
                                             "save, or sneeze helplessly (incapacitated and choking), saving again "
                                             "at the end of each turn. One use."},
    "decanter of endless water": {"type": "wondrous item", "rarity": "uncommon", "switch": "pour",
                                  "desc": "Pour fresh or salt water (/use it splash, fountain or geyser, your action): "
                                          "1, 5 or 30 gallons. A geyser at a creature (/use it geyser at <target>): DC "
                                          "13 Strength save or 1d4 bludgeoning damage and knocked prone."},
    "gloves of missile snaring": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "snare": True,
                                  "desc": "When a ranged or thrown weapon hits you, your reaction cuts the damage by "
                                          "1d10 + your Dexterity modifier, if you have a hand free (not with a weapon "
                                          "and a shield, or two weapons; used for you when it can help). Cut to 0, "
                                          "you catch it."},
    "ring of evasion": {"type": "ring", "rarity": "rare", "attune": True, "charges": 3, "regain": "1d3",
                        "evasion": True,
                        "desc": "When you fail a Dexterity save, your reaction and a charge make it a success (you're "
                                "asked). 3 charges, 1d3 back each dawn."},
    "plate armor of etherealness": {"type": "armor", "rarity": "legendary", "attune": True, "armor": True,
                                    "casts": {"etherealness": {"cost": 0, "daily": True}},
                                    "desc": "Once a day, step into the Ethereal Plane, as Etherealness (/cast "
                                            "etherealness from plate armor of etherealness), until you take it off "
                                            "or speak the word again."},
    "shield of missile attraction": {"type": "armor", "rarity": "rare", "attune": True, "shield": True,
                                     "curse": True, "ranged_resist": True, "missile_curse": True,
                                     "desc": "While you hold it, you resist damage from ranged weapon attacks. "
                                             "Cursed: once you attune, until Remove Curse, ranged weapon attacks at "
                                             "anyone within 10 feet of you come at you instead, held or not."},
    "animated shield": {"type": "armor", "rarity": "very rare", "attune": True, "shield": True, "switch": "animate",
                        "desc": "Set it hovering (/use it, a bonus action): it guards you as if you held it for a "
                                "minute, leaving your hands free (a two-handed weapon is fine)."},
    # Summoners (quill/summoning.py): "summon" is [monster, how many, minutes]; "rest" is days before it works again.
    "bowl of commanding water elementals": {"type": "wondrous item", "rarity": "rare", "switch": "summon",
                                            "summon": ["water elemental", 1, 60], "daily": True,
                                            "desc": "Filled with water, it calls a Water Elemental (/use it, your "
                                                    "action) that obeys you for an hour, acting right after you. "
                                                    "Once a day."},
    "brazier of commanding fire elementals": {"type": "wondrous item", "rarity": "rare", "switch": "summon",
                                              "summon": ["fire elemental", 1, 60], "daily": True,
                                              "desc": "It calls a Fire Elemental (/use it, your action) that obeys "
                                                      "you for an hour, acting right after you. Once a day."},
    "censer of controlling air elementals": {"type": "wondrous item", "rarity": "rare", "switch": "summon",
                                             "summon": ["air elemental", 1, 60], "daily": True,
                                             "desc": "Swing it to call an Air Elemental (/use it, your action) that "
                                                     "obeys you for an hour, acting right after you. Once a day."},
    "stone of controlling earth elementals": {"type": "wondrous item", "rarity": "rare", "switch": "summon",
                                              "summon": ["earth elemental", 1, 60], "daily": True,
                                              "desc": "Touched to the ground, it calls an Earth Elemental (/use it, "
                                                      "your action) that obeys you for an hour, acting right after "
                                                      "you. Once a day."},
    "elemental gem": {"type": "wondrous item", "rarity": "uncommon", "switch": "summon", "used_up": True,
                      "choices": ["blue sapphire", "emerald", "red corundum", "yellow diamond"],
                      "kind_summon": {"blue sapphire": "air elemental", "emerald": "water elemental",
                                      "red corundum": "fire elemental", "yellow diamond": "earth elemental"},
                      "summon": ["", 1, 60],
                      "kind_desc": "Break it (/use it, your action) and a {summon} appears, obeying you for an hour, "
                                   "acting right after you. Then the gem is just a gem.",
                      "desc": "Break it (/use it, your action) and an elemental appears (which one depends on the "
                              "gem), obeying you for an hour. Then the gem is just a gem."},
    "figurine of wondrous power": {"type": "wondrous item", "rarity": "rare", "switch": "summon",
                                   "choices": ["bronze griffon", "ebony fly", "golden lions", "goat of traveling",
                                               "goat of travail", "goat of terror", "marble elephant",
                                               "obsidian steed", "onyx dog", "serpentine owl", "silver raven"],
                                   "kind_rarity": {"obsidian steed": "very rare", "silver raven": "uncommon"},
                                   "kind_summon": {"bronze griffon": ["griffon", 1, 360, 5],
                                                   "ebony fly": ["giant fly", 1, 720, 2],
                                                   "golden lions": ["lion", 2, 60, 7],
                                                   "goat of traveling": ["riding horse", 1, 1440, 7],
                                                   "goat of travail": ["giant goat", 1, 180, 30],
                                                   "goat of terror": ["giant goat", 1, 180, 15],
                                                   "marble elephant": ["elephant", 1, 1440, 7],
                                                   "obsidian steed": ["nightmare", 1, 1440, 5],
                                                   "onyx dog": ["mastiff", 1, 360, 7],
                                                   "serpentine owl": ["giant owl", 1, 480, 2],
                                                   "silver raven": ["raven", 1, 720, 2]},
                                   "summon": ["", 1, 60],
                                   "kind_desc": "Throw it (/use it, your action) and it becomes a living {summon} "
                                                "that obeys you, then turns back. /use it again while it's out to "
                                                "turn it back early (your action); it also turns back at 0 HP. It "
                                                "rests some days from when it turns back. (A goat of "
                                                "traveling holds 24 hours of riding: /use it with the hours you "
                                                "want, and it rests a week only once they're all used. Golden lions "
                                                "come as a pair: /use it 1 for one lion, 2 for both.)",
                                   "desc": "A statuette that becomes a living creature when thrown (/use it, your "
                                           "action), obeying you for some hours, then resting some days."},
    "horn of valhalla": {"type": "wondrous item", "rarity": "rare", "switch": "summon", "rest": 7,
                         "choices": ["silver", "brass", "bronze", "iron"],
                         "kind_rarity": {"bronze": "very rare", "iron": "legendary"},
                         "summon": ["berserker", 2, 60],
                         "kind_desc": "Blow it (/use it, your action): warrior spirits (Berserkers) come to fight "
                                      "for an hour. A {choice} horn calls {count}, and needs {need}, or they fight "
                                      "you instead. Then 7 days' rest.",
                         "desc": "Blow it (/use it, your action): 2 to 5 warrior spirits (Berserkers) fight for you "
                                 "for an hour, if you meet the horn's need (or they fight you). Then 7 days' rest."},
    "efreeti bottle": {"type": "wondrous item", "rarity": "very rare", "switch": "summon",
                       "summon": ["efreeti", 1, 60],
                       "desc": "Unstopper it (/use it, your action) and an efreeti pours out. The first time decides "
                               "it: mostly it serves you for an hour, three times; sometimes it grants a Wish; "
                               "sometimes it attacks."},
    "ring of djinni summoning": {"type": "ring", "rarity": "legendary", "attune": True, "switch": "summon",
                                 "summon": ["djinni", 1, 60], "rest_hours": 24,
                                 "desc": "Call a djinni (/use it, your action): it obeys you while you concentrate "
                                         "on it, up to an hour (it fights for you), then not for 24 hours. If "
                                         "it dies, the ring is just a ring."},
    "bag of tricks": {"type": "wondrous item", "rarity": "uncommon", "switch": "summon", "charges": 3,
                      "regain": "all", "choices": ["gray", "rust", "tan"],
                      "kind_summon": {"gray": ["weasel", "giant rat", "badger", "boar", "panther", "giant badger",
                                               "dire wolf", "giant elk"],
                                      "rust": ["rat", "owl", "mastiff", "goat", "giant goat", "giant boar", "lion",
                                               "brown bear"],
                                      "tan": ["jackal", "ape", "baboon", "axe beak", "black bear", "giant weasel",
                                              "giant hyena", "tiger"]},
                      "summon": ["", 1, 1440],
                      "kind_desc": "Pull out a fuzzy ball and throw it (/use it, your action): it becomes a random "
                                   "beast that fights for you until dawn. Three a day.",
                      "desc": "Pull out a fuzzy ball and throw it (/use it, your action): it becomes a random beast "
                              "that fights for you until dawn. Three a day."},
    "iron flask": {"type": "wondrous item", "rarity": "legendary", "switch": "flask",
                   "desc": "Aim it at a creature from another plane (a fiend, celestial, elemental or fey: /use it at "
                           "<target>): DC 17 Wisdom save or it's trapped inside. Unstopper it (/use it) and it "
                           "serves you for an hour."},
    # Spells in items (quill/wondrous.py)
    "ring of spell storing": {"type": "ring", "rarity": "rare", "attune": True, "switch": "store",
                              "desc": "Holds up to 5 levels of spells. Cast one of yours into it (/use it store "
                                      "<spell> level <N>, your slot), then cast it later from the ring (/use it "
                                      "<spell> at <target>), with the slot, DC and attack it was stored with."},
    "ring of spell turning": {"type": "ring", "rarity": "legendary", "attune": True, "adv": ["spell saves"],
                              "turning": True,
                              "desc": "Advantage on saves against spells, and a spell of level 7 or lower you save "
                                      "against does nothing to you. (Turning a spell aimed only at you back on its "
                                      "caster is the GM's to play.)"},
    "rod of absorption": {"type": "rod", "rarity": "very rare", "attune": True, "switch": "rod",
                          "desc": "While you hold it (a hand free for it: not with a weapon and a shield), when a "
                                  "spell is aimed only at you, your reaction can soak it up (you're asked): "
                                  "it does nothing, and its levels are stored (50 in its life; a found rod holds "
                                  "1d10). A spellcaster can spend them as a spell slot up to level 5 (/use it <spell> "
                                  "level <N>)."},
    "wand of wonder": {"type": "wand", "rarity": "rare", "attune": True, "charges": 7, "regain": "1d6+1",
                       "crumble": True, "switch": "wonder",
                       "casts": {s: {"cost": 1, "dc": 15, "wonder": True} for s in
                                 ("darkness", "faerie fire", "fireball", "slow", "stinking cloud", "gust of wind",
                                  "lightning bolt", "invisibility")},
                       "desc": "Spend a charge (/use it at <target>, your action) and something random happens: "
                               "often a spell (Fireball, Slow, Lightning Bolt...), sometimes butterflies, a "
                               "rhinoceros, or you stunned. 7 charges, 1d6 + 1 back each dawn."},
    "lantern of revealing": {"type": "wondrous item", "rarity": "uncommon",
                             "desc": "Lit, it burns 6 hours on a pint of oil and lights 30 feet brightly; invisible "
                                     "creatures and things in that light can be seen."},
    "eversmoking bottle": {"type": "wondrous item", "rarity": "uncommon",
                           "desc": "Open it and thick smoke billows out, 60 feet around and growing to 120 over the "
                                   "minutes; nothing in it can be seen. Close it and the cloud thins away in 10 "
                                   "minutes."},
    "immovable rod": {"type": "rod", "rarity": "uncommon",
                      "desc": "Press its button and it's fixed in midair, holding up to 8,000 pounds, until it's "
                              "pressed again. Shifting it takes a DC 30 Strength check."},
    "rope of climbing": {"type": "wondrous item", "rarity": "uncommon",
                         "desc": "60 feet of rope that moves where you tell it (10 feet a turn), ties and unties "
                                 "itself, and knots itself for Advantage on climbing it. AC 20, 20 HP."},
    "efficient quiver": {"type": "wondrous item", "rarity": "uncommon",
                         "desc": "Never weighs more than 2 pounds: holds 60 arrows or bolts, 18 javelins, and 6 long "
                                 "things like bows, staffs or spears."},
    "bead of nourishment": {"type": "wondrous item", "rarity": "common",
                            "desc": "Dissolves on your tongue: as filling as a day of rations."},
    "dust of dryness": {"type": "wondrous item", "rarity": "uncommon", "switch": "dry",
                        "desc": "1d6 + 4 pinches, each your action. /use it: up to a 15-foot cube of water becomes a "
                                "pellet (smash it to let the water out). /use it at a water elemental within 5 feet: "
                                "a DC 13 Constitution save, 10d6 necrotic damage, half on a success."},
    "horseshoes of speed": {"type": "wondrous item", "rarity": "rare",
                            "desc": "A set of four. On a horse or similar mount, all four add 30 feet to its "
                                    "Speed."},
    "horseshoes of a zephyr": {"type": "wondrous item", "rarity": "very rare",
                               "desc": "A set of four. A mount wearing all four floats just above the ground: it can "
                                       "cross water or lava, leaves no tracks, ignores rough ground, and travels 12 "
                                       "hours a day without tiring."},
    "dimensional shackles": {"type": "wondrous item", "rarity": "rare",
                             "desc": "Put them on an incapacitated creature (Small to Large): it can't teleport or "
                                     "travel to another plane. Breaking them takes a DC 30 Strength check, once a "
                                     "month."},
    # The finale (quill/finale.py)
    "talisman of pure good": {"type": "wondrous item", "rarity": "legendary", "attune": ["cleric", "paladin"],
                              "spell_attack": 2, "charges": 7, "switch": "fissure", "fissure_vs": ["fiend", "undead"],
                              "desc": "A holy symbol: +2 to your spell attacks. 7 charges, never coming back: open "
                                      "a flaming fissure under a creature (/use it at <target>, your action): DC 20 "
                                      "Dexterity save (fiends and undead with Disadvantage) or it falls in and is "
                                      "destroyed, leaving nothing; on a success, 4d6 psychic damage. The last charge "
                                      "turns it to golden light. A fiend or undead touching it takes 8d6 radiant "
                                      "damage."},
    "talisman of ultimate evil": {"type": "wondrous item", "rarity": "legendary", "attune": True, "spell_attack": 2,
                                  "charges": 6, "switch": "fissure", "fissure_vs": ["celestial"], "burns": True,
                                  "desc": "A symbol of evil: +2 to your spell attacks. 6 charges, never coming back: "
                                          "open a flaming fissure under a creature (/use it at <target>, your "
                                          "action): DC 20 Dexterity save (celestials with Disadvantage) or it falls "
                                          "in and is destroyed; on a success, 4d6 psychic damage. But anyone who "
                                          "isn't a fiend or undead takes 8d6 necrotic damage touching it, and again "
                                          "at the end of each of their turns while they carry it."},
    "cube of force": {"type": "wondrous item", "rarity": "rare", "attune": True, "charges": 10, "regain": "1d6",
                      "casts": {"mage armor": {"cost": 1, "dc": 17}, "shield": {"cost": 1, "dc": 17},
                                "tiny hut": {"cost": 3, "dc": 17}, "private sanctum": {"cost": 4, "dc": 17},
                                "resilient sphere": {"cost": 4, "dc": 17}, "wall of force": {"cost": 5, "dc": 17}},
                      "desc": "Press a face to cast its spell (DC 17): Mage Armor or Shield (1 charge), Tiny Hut "
                              "(3), Private Sanctum or Resilient Sphere (4), Wall of Force (5). 10 charges, 1d6 "
                              "back each dawn."},
    "crystal ball of mind reading": {"type": "wondrous item", "rarity": "legendary", "attune": True,
                                     "casts": {"scrying": {"cost": 0, "dc": 17},
                                               "detect thoughts": {"cost": 0, "dc": 17}},
                                     "desc": "Cast Scrying with it (DC 17), as often as you like; through it you "
                                             "can also cast Detect Thoughts (DC 17) on creatures within 30 feet of "
                                             "what you're watching."},
    "crystal ball of telepathy": {"type": "wondrous item", "rarity": "legendary", "attune": True,
                                  "casts": {"scrying": {"cost": 0, "dc": 17},
                                            "suggestion": {"cost": 0, "dc": 17, "daily": True}},
                                  "desc": "Cast Scrying with it (DC 17), as often as you like; speak mind to mind "
                                          "with creatures near what you're watching, and once a day cast Suggestion "
                                          "(DC 17) on one of them."},
    "crystal ball of true seeing": {"type": "wondrous item", "rarity": "legendary", "attune": True,
                                    "casts": {"scrying": {"cost": 0, "dc": 17}},
                                    "desc": "Cast Scrying with it (DC 17), as often as you like, and see through "
                                            "it with Truesight 120 feet: the invisible, illusions, true forms."},
    "dragon orb": {"type": "wondrous item", "rarity": "artifact", "attune": True, "switch": "orb", "charges": 7,
                   "regain": "1d4+3", "orb": True,
                   "casts": {"cure wounds": {"cost": 4, "level": 9}, "daylight": {"cost": 1},
                             "death ward": {"cost": 2}, "detect magic": {"cost": 0},
                             "scrying": {"cost": 3, "dc": 18}},
                   "desc": "An artifact holding a dragon's spirit. Peer into it (/use it, your action): a DC 15 "
                           "Charisma save. Pass and you control it: its spells (Cure Wounds at level 9 for 4 "
                           "charges, Daylight 1, Death Ward 2, Detect Magic 0, Scrying 3; 7 charges, 1d4 + 3 back "
                           "each dawn) and Call Dragons (/use it call: chromatic dragons within 40 miles come, maybe "
                           "angry; once an hour). Fail and it charms you, for as long as you're attuned, and bends "
                           "you to its evil ends."},
    "necklace of prayer beads": {"type": "wondrous item", "rarity": "rare", "attune": ["cleric", "druid", "paladin"],
                                 "switch": "beads",
                                 "casts": {s: {"cost": 0, "bead": True} for s in
                                           ("bless", "cure wounds", "greater restoration", "shining smite",
                                            "guardian of faith", "wind walk")},
                                 "desc": "1d4 + 2 magic beads, each holding a spell you cast as a bonus action "
                                         "(/use it <spell>), once a day each: Bless, Cure Wounds (level 2), Greater "
                                         "Restoration, Shining Smite, Guardian of Faith or Wind Walk. /use it to "
                                         "see its beads."},
    "helm of brilliance": {"type": "wondrous item", "rarity": "very rare", "attune": True, "switch": "helm",
                           "casts": {"daylight": {"cost": 0, "dc": 18, "gem": "opal"},
                                     "fireball": {"cost": 0, "dc": 18, "gem": "fire opal"},
                                     "prismatic spray": {"cost": 0, "dc": 18, "gem": "diamond"},
                                     "wall of fire": {"cost": 0, "dc": 18, "gem": "ruby"}},
                           "desc": "Set with diamonds, rubies, fire opals and opals. While it has a diamond, undead "
                                   "starting their turn near you take 1d6 radiant damage; while it has a ruby you "
                                   "resist fire; while it has a fire opal, set your weapon ablaze (/use it flames, "
                                   "your action; again to put it out): 1d6 more fire damage on a hit. Spend a gem to "
                                   "cast (DC 18): Daylight (opal), Fireball (fire opal), Prismatic Spray (diamond), "
                                   "Wall of Fire (ruby). With no gems left it's just a helm. /use it to count them."},
    "pipes of the sewers": {"type": "wondrous item", "rarity": "uncommon", "attune": True, "switch": "rats",
                            "charges": 3, "regain": "1d3",
                            "desc": "Rats won't attack you unless you threaten them. Play the pipes (/use them 1 to "
                                    "3, your action) to call that many Swarms of Rats, if there are rats near (the "
                                    "GM says): each makes a DC 15 Wisdom save or is swayed, fighting for you while "
                                    "you keep playing (in a fight, /use them play: your action each turn, or the "
                                    "rats scatter). 3 charges, 1d3 back each dawn."},
    "rod of security": {"type": "rod", "rarity": "very rare", "switch": "security",
                        "desc": "Take yourself and up to 199 willing creatures to a safe demiplane of your design "
                                "(/use it, your action): food, water, nothing can harm you, and each hour there "
                                "heals like spending a Hit Die. Stay up to 200 days divided by how many of you there "
                                "are. Once used, it rests 10 days."},
    "manual of golems": {"type": "wondrous item", "rarity": "very rare", "switch": "manual",
                         "choices": ["clay", "flesh", "iron", "stone"],
                         "kind_desc": "How to build a golem ({choice}) (/use it, not in a fight): a spellcaster with "
                                      "two level 5 spell slots, some weeks of work and a fortune in supplies. Anyone "
                                      "else who reads it takes 6d6 psychic damage.",
                         "desc": "How to build a golem (/use it, not in a fight): a spellcaster with two level 5 "
                                 "spell slots, weeks of work and a fortune in supplies. Anyone else who reads it takes "
                                 "6d6 psychic damage."},
    "bag of beans": {"type": "wondrous item", "rarity": "rare", "switch": "beans",
                     "desc": "3d4 magic beans. Dump some out (/use it dump 1 for one bean, or dump alone for the "
                             "whole bag): they explode, DC 15 Dexterity save or 5d4 force damage to everyone within "
                             "10 feet, you too (half on a success). Plant one "
                             "(/use it plant) and something random grows a minute later: toadstools, a treant, a "
                             "fruit tree, a hungry bulette, a beanstalk..."},
    "sphere of annihilation": {"type": "wondrous item", "rarity": "legendary", "switch": "sphere",
                               "desc": "A hovering black hole in the world; it isn't carried. Within 60 feet, take "
                                       "control (/use it at <target>, your action): a DC 25 Intelligence (Arcana) "
                                       "check. Pass and you drive it into a creature: DC 19 Dexterity save or 8d10 "
                                       "force damage, and at 0 HP it's wiped out. Fail and it drifts 10 feet toward "
                                       "you."},
    "instant fortress": {"type": "wondrous item", "rarity": "rare", "attune": True,
                         "desc": "Set the statuette down and say the word: it grows into a 20-foot adamantine tower, "
                                 "30 feet high, with arrow slits, two floors and a door that opens only for you (a "
                                 "bonus action). Its walls have AC 20 and 100 HP, and shrug off all but siege "
                                 "weapons. Say the word again (empty) and it shrinks back."},
    "folding boat": {"type": "wondrous item", "rarity": "rare",
                     "desc": "A small wooden box. One word unfolds it into a rowboat, another into a keelboat, and a "
                             "third folds it back up (no one aboard). Things inside stay inside."},
    "apparatus of the crab": {"type": "wondrous item", "rarity": "legendary",
                              "desc": "It looks like a sealed iron barrel (finding the catch: DC 20 Intelligence "
                                      "(Investigation)). Two can climb inside and work its ten levers: it walks and "
                                      "swims like a giant lobster (AC 20, 200 HP, speed 30, swim 30), dives to 900 "
                                      "feet, and its claws hit at +8 for 2d6 bludgeoning."},
    "mirror of life trapping": {"type": "wondrous item", "rarity": "very rare",
                                "desc": "A tall mirror (AC 11, 10 HP). Hung up and switched on, any creature that "
                                        "sees itself in it within 30 feet makes a DC 15 Charisma save or is trapped "
                                        "in one of its 12 cells (constructs never are). You can talk to prisoners and "
                                        "free them; breaking it frees them all."},
    "well of many worlds": {"type": "wondrous item", "rarity": "legendary",
                            "desc": "A black cloth that unfolds into a portal 6 feet across, to another world (the "
                                    "GM says where), open until someone folds it up. Then 1d8 hours before it works "
                                    "again."},
    # Storage and odd items (quill/oddities.py)
    "bag of holding": {"type": "wondrous item", "rarity": "uncommon",
                       "desc": "Bigger inside than out: holds up to 500 pounds (64 cubic feet) and always weighs 5. "
                               "Getting something out takes an action. Air for 10 minutes inside. Never put it in a "
                               "Portable Hole or Handy Haversack (or them in it): both are destroyed and a rift "
                               "pulls everyone within 10 feet to the Astral Plane."},
    "handy haversack": {"type": "wondrous item", "rarity": "rare",
                        "desc": "A backpack whose pouches are bigger inside: two side pouches of 200 pounds and a "
                                "middle one of 500; it always weighs 5. Whatever you reach for is on top (an action "
                                "or a bonus action). Never put it in a Bag of Holding or Portable Hole (or them in "
                                "it): both are destroyed and a rift opens to the Astral Plane."},
    "portable hole": {"type": "wondrous item", "rarity": "rare",
                      "desc": "A black cloth that unfolds (an action) into a hole 6 feet across and 10 deep, on "
                              "another plane: things put in stay there when it's folded up again. Someone trapped "
                              "inside a folded hole can force their way out (DC 10 Strength (Athletics)). Air for an "
                              "hour. Never put it in a Bag of Holding or Handy Haversack (or them in it): both are "
                              "destroyed and a rift opens to the Astral Plane."},
    "bag of devouring": {"type": "wondrous item", "rarity": "very rare",
                         "desc": "It looks like a Bag of Holding, but it's the mouth of something huge. Food or "
                                 "plants put in are eaten. Reach in and there's an even chance you're pulled inside "
                                 "(escape: DC 15 Strength (Athletics); pulling someone out: DC 20); anyone inside at "
                                 "the start of their turn is devoured. Objects go elsewhere once a day."},
    "sovereign glue": {"type": "wondrous item", "rarity": "legendary",
                       "desc": "1d6 + 1 ounces of glue that bonds any two things for good (an ounce covers a foot "
                               "square, sets in a minute). Only Universal Solvent, Oil of Etherealness or Wish "
                               "undoes it."},
    "universal solvent": {"type": "wondrous item", "rarity": "legendary",
                          "desc": "1d6 + 1 ounces. Each ounce poured out dissolves a square foot of any glue, even "
                                  "Sovereign Glue."},
    "marvelous pigments": {"type": "wondrous item", "rarity": "very rare",
                           "desc": "1d4 pots of paint. Paint things inside a 20-foot cube for 10 minutes "
                                   "(concentrating) and they become real: a door, a pit, a tree... No object worth "
                                   "over 25 gp, 500 gp in all per pot; painted fire or lightning does no harm."},
    "feather token": {"type": "wondrous item", "rarity": "uncommon", "switch": "feather", "used_up": True,
                      "choices": ["anchor", "bird", "fan", "swan boat", "tree", "whip"],
                      "kind_rarity": {"bird": "rare", "swan boat": "rare", "whip": "rare"},
                      "kind_desc": "One use (/use it, your action): {feather}",
                      "desc": "A feather with one magic use (/use it, your action): an anchor, a giant bird, a "
                              "wind fan, a swan boat, a tree or a fighting whip, depending on the kind."},
    "candle of invocation": {"type": "wondrous item", "rarity": "very rare", "attune": True, "switch": "candle",
                             "desc": "Light it (/use it, your action): while it burns you have Advantage on D20 "
                                     "Tests, and a Cleric or Druid casts level 1 spells without slots. It burns 4 "
                                     "hours in all (/use it out to snuff it). Or, the first time, light it to cast "
                                     "Gate (/use it gate): that burns it up."},
    "ring of elemental command": {"type": "ring", "rarity": "legendary", "attune": True, "switch": "compel",
                                  "elemental_bane": True, "charges": 5, "regain": "1d4+1",
                                  "choices": ["air", "earth", "fire", "water"],
                                  "kind_data": {
                                      "air": {"resist": ["lightning"], "casts": {
                                          "chain lightning": {"cost": 3, "dc": 18},
                                          "feather fall": {"cost": 0, "dc": 18},
                                          "gust of wind": {"cost": 2, "dc": 18},
                                          "wind wall": {"cost": 1, "dc": 18}}},
                                      "earth": {"resist": ["acid"], "casts": {
                                          "earthquake": {"cost": 5, "dc": 18},
                                          "stone shape": {"cost": 2, "dc": 18},
                                          "stoneskin": {"cost": 3, "dc": 18},
                                          "wall of stone": {"cost": 3, "dc": 18}}},
                                      "fire": {"immune": ["fire"], "casts": {
                                          "burning hands": {"cost": 1, "dc": 18},
                                          "fireball": {"cost": 2, "dc": 18},
                                          "fire storm": {"cost": 4, "dc": 18},
                                          "wall of fire": {"cost": 3, "dc": 18}}},
                                      "water": {"casts": {
                                          "create or destroy water": {"cost": 1, "dc": 18},
                                          "ice storm": {"cost": 2, "dc": 18},
                                          "tsunami": {"cost": 5, "dc": 18},
                                          "wall of ice": {"cost": 3, "dc": 18},
                                          "water walk": {"cost": 2, "dc": 18}}}},
                                  "kind_desc": "Linked to the Elemental Plane of {choice}: {focus} Advantage on "
                                               "attacks against elementals, and they have Disadvantage against "
                                               "you. Compel one (/use it at <target>, your action: DC 18 Wisdom "
                                               "save or it's charmed and does what you say on its next turn). 5 "
                                               "charges (1d4 + 1 back each dawn) cast {spells} (DC 18).",
                                  "desc": "Linked to one elemental plane (air, earth, fire or water): Advantage on "
                                          "attacks against elementals, which have Disadvantage against you; compel "
                                          "one (/use it at <target>); the plane's gifts; and 5 charges of its "
                                          "spells (DC 18)."},
    "hat of many spells": {"type": "wondrous item", "rarity": "very rare", "attune": "wizard", "switch": "hat",
                           "casts": {s: {"cost": 0, "wonder": True} for s in
                                     ("enlarge/reduce", "faerie fire", "fireball", "gust of wind", "invisibility",
                                      "lightning bolt", "phantasmal force", "polymorph", "stinking cloud")},
                           "desc": "Try a Wizard spell you don't know (/use it <spell> level <N> at <target>): you "
                                   "spend the slot and make an Intelligence (Arcana) check, DC 10 + the spell's "
                                   "level. Succeed and you cast it (then not again until a short or long rest); "
                                   "fail and something random happens instead."},
    "robe of useful items": {"type": "wondrous item", "rarity": "uncommon", "switch": "robe",
                             "desc": "Covered in patches. Wearing it, pull one off (/use it <patch>, your action) and "
                                     "it becomes real: two each of a lit lantern, dagger, mirror, pole, rope and "
                                     "sack, plus 4d4 random ones (gold, gems, a ladder, a horse, potions, a door, a "
                                     "pit...). /use it to see what's left."},
    "deck of illusions": {"type": "wondrous item", "rarity": "uncommon", "switch": "illusions",
                          "desc": "Draw a card and throw it (/use it, your action): an illusion of a creature (a "
                                  "dragon, an ogre, a lich... or you) forms over it, looking real but doing no "
                                  "harm, until the card is moved. Touching it shows it's false; a DC 15 "
                                  "Intelligence (Investigation) check spots it. A found deck is missing 1d20 - 1 "
                                  "of its 34 cards."},
    "mysterious deck": {"type": "wondrous item", "rarity": "legendary", "switch": "deck",
                        "desc": "Say how many cards you'll draw, then draw them (/use it draw <N> draws the first, "
                                "then /use it for each of the rest). Each card's magic happens at once, good or "
                                "terrible: riches, wishes, a knight to serve you... or a curse, a devil's hatred, "
                                "losing everything, your soul taken. Most decks have 13 cards, some 22."},
}

_ALIASES = {"luckstone": "stone of good luck", "stone of good luck (luckstone)": "stone of good luck",
            "deck of many things": "mysterious deck"}  # (its name in the older SRD 5.1)
_BELT = re.compile(r"belt of (\w+) giant strength")
_SLAYING = re.compile(r"(arrows|bolts|sling bullets|needles|bullets|arrow|bolt|ammunition) of slaying(?: \((\w+)\))?")


def kinds_of(key: str) -> list[str]:
    """The kinds an item comes in: its `choices`, or the weapons a magic weapon can be."""
    data = ITEMS[key]
    return list(data.get("choices") or data.get("bases") or [])
_RESISTANCE_ARMOR = re.compile(r"(.+?) (?:armor )?of resistance \((\w+)\)")
_VULNERABLE_ARMOR = re.compile(r"(.+?) (?:armor )?of vulnerability \((\w+)\)")
DEMONS = ("balor", "dretch", "glabrezu", "hezrou", "marilith", "nalfeshnee", "quasit", "vrock")


def _clean(name: str) -> str:
    return naming.real(name, "gear")  # (always the D&D name: a setting's "grave salt" is holy water)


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
    m = _SLAYING.fullmatch(n)
    if m and (not m.group(2) or m.group(2) in CREATURE_TYPES):
        return "ammunition of slaying", m.group(2)
    m = _BELT.fullmatch(n)
    if m and m.group(1) in GIANT_BELTS:
        return "belt of giant strength", m.group(1)
    m = re.fullmatch(r"(.+?) \(([a-z ]+)\)", n)
    if m and m.group(1) in ITEMS and m.group(2) in kinds_of(m.group(1)):
        return m.group(1), m.group(2)
    m = _RESISTANCE_ARMOR.fullmatch(n)
    if m and m.group(2) in DAMAGE_TYPES and _base(m.group(1)):
        return "armor of resistance", m.group(2)
    m = _VULNERABLE_ARMOR.fullmatch(n)
    if m and m.group(2) in kinds_of("armor of vulnerability") and _base(m.group(1)):
        return "armor of vulnerability", m.group(2)
    for metal in ("mithral", "adamantine"):
        if n.startswith(metal + " ") and _base(n[len(metal) + 1:]) not in (None, "hide", "padded", "leather",
                                                                         "studded leather"):
            return f"{metal} armor", None
    if n in ("elven chain mail", "elven chain shirt"):
        return "elven chain", None
    if n == "dwarven half plate":
        return "dwarven plate", None
    if n == "half plate armor of etherealness":
        return "plate armor of etherealness", None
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
        m = _RESISTANCE_ARMOR.fullmatch(n)  # (just "armor of resistance", with no armor named: none yet)
        return (_base(m.group(1)) if m else None), 0
    if key == "armor of vulnerability":
        m = _VULNERABLE_ARMOR.fullmatch(n)
        return (_base(m.group(1)) if m else None), 0
    if key == "demon armor":
        return (found[1] or "plate"), 1
    return {"elven chain": ("chain mail" if n == "elven chain mail" else "chain shirt", 1),
            "dwarven plate": ("half plate" if n == "dwarven half plate" else "plate", 2),
            "glamoured studded leather": ("studded leather", 1), "dragon scale mail": ("scale mail", 1),
            "armor of invulnerability": ("plate", 0),
            "plate armor of etherealness": ("half plate" if n.startswith("half ") else "plate", 0)}[key]


def weapon_of(name: str) -> tuple[str, int] | None:
    """The plain weapon a magic item can be wielded as, and its bonus: 'staff of the woodlands' -> ('quarterstaff',
    2)."""
    found = find(name)
    if found and ITEMS[found[0]].get("bases"):  # (a Flame Tongue longsword: a longsword)
        base = found[1] or ITEMS[found[0]]["bases"][0]
        return base, ITEMS[found[0]].get("base_bonus", {}).get(base, ITEMS[found[0]].get("bonus", 0))
    w = ITEMS[found[0]].get("weapon") if found else None
    return (w[0], w[1]) if w else None


def magic_weapon(name: str) -> tuple[str, dict] | None:
    """A magic weapon with powers (a Flame Tongue, a Staff of Striking): its key and data. None for a plain one."""
    found = find(name)
    data = ITEMS[found[0]] if found else {}
    return (found[0], data) if data.get("bases") or data.get("weapon") else None


def ammo_of(name: str) -> tuple[str, int, str | None] | None:
    """Magic ammunition: 'arrows +2' -> ('arrows', 2, None), 'arrows of slaying (dragon)' -> ('arrows', 0,
    'dragon'). None for anything else."""
    n = _clean(name)
    m = re.fullmatch(r"(.+?) \+([123])", n)
    if m and m.group(1) in AMMO:
        return m.group(1), int(m.group(2)), None
    m = _SLAYING.fullmatch(n)
    if m and m.group(2) in CREATURE_TYPES:
        return {"arrow": "arrows", "bolt": "bolts", "ammunition": "arrows"}.get(m.group(1), m.group(1)), 0, m.group(2)
    return None


def rarity(name: str) -> str | None:
    found = find(name)
    ammo = ammo_of(name)
    if ammo and ammo[1]:
        return WAR_MAGE[f"+{ammo[1]}"]  # (+1 uncommon, +2 rare, +3 very rare, as for the War Mage's wand)
    if not found:
        return potion_rarity(name)
    key, choice = found
    if key == "belt of giant strength" and choice:
        return GIANT_BELTS[choice][1]
    if key == "wand of the war mage" and choice:
        return WAR_MAGE[choice]
    if key == "ioun stone" and choice:
        return IOUN[choice][0]
    return ITEMS[key].get("kind_rarity", {}).get(choice or "", ITEMS[key]["rarity"])


# The SRD's tables for kinds that don't come up evenly (out of 100, the Manual of Golems out of 20).
KIND_WEIGHTS = {"carpet of flying": {"small": 20, "medium": 35, "large": 25, "huge": 20},
                "feather token": {"anchor": 20, "bird": 15, "fan": 15, "swan boat": 15, "tree": 25, "whip": 10},
                "horn of valhalla": {"silver": 40, "brass": 35, "bronze": 15, "iron": 10},
                "manual of golems": {"clay": 5, "flesh": 12, "iron": 1, "stone": 2}}


def roll_kind(name: str, kinds: list[str], dice) -> str:
    """Pick one of an item's kinds as its table does (evenly, unless KIND_WEIGHTS says otherwise)."""
    found = find(name)
    weights = KIND_WEIGHTS.get(found[0] if found else "", {})
    sizes = [weights.get(k, 1) for k in kinds] if weights else [1] * len(kinds)
    if len(kinds) == 1:
        return kinds[0]
    n = dice.roll(f"1d{sum(sizes)}").total
    for k, w in zip(kinds, sizes, strict=True):
        n -= w
        if n <= 0:
            return k
    return kinds[-1]


def unrolled_kinds(name: str) -> list[str]:
    """The kinds a magic item or potion comes in, if it's named without one ('ring of resistance'): one is
    rolled when it's given. [] otherwise."""
    found = find(name)
    if found and found[0] == "wand of the war mage":
        return [] if found[1] else list(WAR_MAGE)
    if found and found[0] == "rod of lordly might":  # (its kinds are the shapes it takes: it starts a mace)
        return []
    if found and not found[1]:
        return kinds_of(found[0])
    found = find_potion(name)
    return list(POTIONS[found[0]].get("choices", [])) if found and not found[1] else []


def describe(name: str) -> str | None:
    found = find(name)
    if not found:
        return None
    key, choice = found
    data = ITEMS[key]
    own = naming.description("gear", name)  # (a setting's own words for it, but not over what each kind does)
    if own or not (choice and data.get("kind_desc")):
        own = own or naming.description("gear", key)
    if own:
        return own
    who = f" by a {attuners(key)}" if isinstance(data.get("attune"), (str, list)) else ""
    text = data["desc"]
    if key == "wand of the war mage" and choice:
        text = f"While you hold it, {choice} to your spell attack rolls."
    if choice and data.get("kind_desc"):
        text = data["kind_desc"].format(choice=choice, resist=" and ".join(resists(key, choice)),
                                        score=(score(key, choice) or ("", ""))[1],
                                        ioun=IOUN.get(choice, ("", ""))[1], **summon_words(key, choice))
    return text + (f" Needs attuning{who} (/attune)." if data.get("attune") else "")


VALHALLA = {"silver": (2, "nothing", ""), "brass": (3, "skill with all simple weapons", "simple"),
            "bronze": (4, "training in medium armor", "medium"), "iron": (5, "skill with all martial weapons",
                                                                         "martial")}


def summon_words(key: str, choice: str) -> dict:
    """The words a summoner's kind_desc names: the creature, and a Horn of Valhalla's count and need."""
    kind = ITEMS[key].get("kind_summon", {}).get(choice)
    kind = kind[0] if isinstance(kind, list) and key != "bag of tricks" else kind if isinstance(kind, str) else ""
    count, need, _ = VALHALLA.get(choice, (0, "", ""))
    spells = [" ".join(w if w in ("of", "or", "and") else w.capitalize() for w in sp.split())
              for sp in data_for(key, choice).get("casts", {})]
    return {"summon": kind.title(), "count": count, "need": need, "feather": FEATHERS.get(choice, ""),
            "focus": ELEMENTAL_FOCUS.get(choice, "") if key == "ring of elemental command" else "",
            "spells": ", ".join(spells[:-1]) + " and " + spells[-1] if spells else ""}


FEATHERS = {"anchor": "touched to a boat or ship, it can't be moved for 24 hours.",
            "bird": "a huge, many-colored bird (a Roc that can't attack) carries you and up to 500 pounds, 16 miles "
                    "an hour, up to 144 miles in a day.",
            "fan": "on a ship, a floating fan fills its sails: 5 miles an hour faster for 8 hours.",
            "swan boat": "on water, a 50-foot swan-shaped boat that moves itself (6 miles an hour) for 24 hours.",
            "tree": "outdoors, a 60-foot oak tree springs up.",
            "whip": "a floating whip for an hour: each bonus action, it lashes a creature (/use it at <target>), +9 "
                    "to hit, 1d6 + 5 force damage."}
ELEMENTAL_FOCUS = {"air": "you resist lightning, fly at your speed, and know Auran.",
                   "earth": "you resist acid, rubble isn't hard going, you can move through stone, and know Terran.",
                   "fire": "you're immune to fire, and know Ignan.",
                   "water": "you swim 60 feet, breathe underwater, and know Aquan."}


def resists(key: str, choice: str | None) -> list[str]:
    """The damage types an item makes you resist."""
    if key == "dragon scale mail":
        return [DRAGONS[choice]] if choice else []
    r = data_for(key, choice).get("resist", [])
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
                                 "a +3 weapon for good; or coat up to 20 plain arrows, bolts or bullets and they "
                                 "become +3 ammunition."},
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
                               "desc": "Drink it to become a misty cloud for an hour, as Gaseous Form. End it sooner "
                                       "with /cast gaseous form end (a bonus action)."},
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
    "boots of speed": "Speed doubled; opportunity attacks against them have Disadvantage",
    "cloak of invisibility": "invisible (the hood up)",
    "ring of invisibility": "invisible, until they end it (a bonus action)",
    "truesight": "Truesight 120 ft through the gem: sees invisible things, through illusions, true forms",
    "x-ray vision": "sees through solid things within 30 ft (1 ft of stone, 3 ft of wood, not lead)",
    "enemy sense": "knows the direction (not distance) of the nearest hostile creature within 60 ft, even hidden",
    "animated shield": "their shield hovers and guards them, hands free",
    "candle": "in a Candle of Invocation's light: Advantage on D20 Tests (a Cleric or Druid casts level 1 spells "
              "without slots)",
    "feather whip": "a floating whip lashes at their word (a bonus action): +9, 1d6 + 5 force",
    "metal shell": "immune to bludgeoning, piercing and slashing damage (Armor of Invulnerability)",
    "jester": "Advantage on D20 Tests (the Jester card)",
    "fool": "Disadvantage on D20 Tests (the Fool card)",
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
    own = naming.description("gear", name) or naming.description("gear", key)
    if own:
        return own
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
    return max(most, default=10 ** 7 if base in POTION_EFFECTS else 0)  # (a magic item's: until switched off)


def attuners(key: str) -> str:
    """Who may attune to an item, in words: 'bard, cleric or druid'."""
    who = ITEMS[key]["attune"]
    who = [who] if isinstance(who, str) else list(who)
    return ", ".join(who[:-1]) + " or " + who[-1] if len(who) > 1 else who[0]


def may_attune(key: str, cls: str, caster: bool, species: str = "") -> bool:
    """Whether a hero of this class can attune to the item ("spellcaster": anyone with spells)."""
    who = ITEMS[key].get("attune")
    if not isinstance(who, (str, list)):
        return True
    who = [who] if isinstance(who, str) else who
    return cls in who or ("spellcaster" in who and caster) or (species in who)


def casts(key: str, choice: str | None = None) -> dict:
    """The spells an item casts: spell -> {cost, most, level, dc, attack, daily, beasts, check}. (choice: its kind,
    for one whose spells depend on it: a Ring of Elemental Command.)"""
    return data_for(key, choice).get("casts", {}) if key in ITEMS else {}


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
    if choice and choice in data.get("kind_data", {}):  # (a Ring of Elemental Command (fire): immune to fire)
        return {**data, **data["kind_data"][choice]}
    return {**data, **IOUN[choice][2]} if key == "ioun stone" and choice in IOUN else data

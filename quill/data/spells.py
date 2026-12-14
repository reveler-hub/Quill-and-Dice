"""A starter set of spells (2024 fifth edition rules, SRD 5.2.1, CC BY 4.0).

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1")
by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1
is licensed under the Creative Commons Attribution 4.0 International License.

kind: attack (spell attack roll), save (targets save), auto (always hits),
      heal, buff, reaction (offered by the app at the right moment), utility (the GM narrates it),
      teleport, aid, cure, goodberry, temphp. `flag` marks a creature that fails the save ("outlined" by
      Faerie Fire, "enfeebled" by Ray of Enfeeblement) while you concentrate. `upcast` is extra dice per slot level
      above the spell's level. `minutes` is how long it lasts; `ranged: False` is a melee spell attack and
`ranged: "any"` works at any distance with no penalty. `burst: N` hits up to N named enemies at any range;
`reach` needs the target within reach; `save_ends` repeats the save at the end of each of its turns;
`group` heals you and your companions; `ritual` can be cast outside a fight without a slot (10 more minutes);
`time: "long"` can't be cast in a fight.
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
    "poison spray":  {"level": 0, "kind": "attack", "damage": "1d12", "type": "poison", "time": "action", "ranged": True,
                      "school": "necromancy", "desc": "A spray of toxic mist. Ranged spell attack, 1d12 poison."},
    "chill touch":   {"level": 0, "kind": "attack", "damage": "1d10", "type": "necrotic", "time": "action",
                      "ranged": False, "school": "necromancy",
                      "desc": "A ghostly hand. Melee spell attack (the target must be within reach), 1d10 necrotic."},
    # Cantrips for flavour: the GM narrates them
    "eldritch blast": {"level": 0, "kind": "attack", "damage": "1d10", "type": "force", "beams": True, "ranged": True,
                       "time": "action", "school": "evocation",
                       "desc": "A beam of crackling energy: ranged spell attack, 1d10 force. More beams at levels 5 "
                               "(two), 11 (three) and 17 (four), each its own attack, at one target or several."},
    "hex":           {"level": 1, "kind": "buff", "time": "bonus", "concentration": True, "targeted": True,
                      "minutes": 60, "school": "enchantment",
                      "desc": "Bonus action. Curse a foe: your attack hits on it deal +1d6 necrotic, and it has "
                              "Disadvantage on Strength checks. Concentration. If it drops, a bonus action moves "
                              "the curse."},
    "vicious mockery": {"level": 0, "kind": "save", "save": "WIS", "damage": "1d6", "type": "psychic", "sap": True,
                        "time": "action", "school": "enchantment",
                        "desc": "Magical insults at one creature within 60 feet: WIS save or 1d6 psychic, and "
                                "Disadvantage on its next attack before the end of its next turn."},
    "dissonant whispers": {"level": 1, "kind": "save", "save": "WIS", "damage": "3d6", "upcast": "1d6",
                           "type": "psychic", "half": True, "push": True, "flee": True, "time": "action",
                           "school": "enchantment",
                           "desc": "A discordant melody in one creature's mind: WIS save, 3d6 psychic (half on a "
                                   "success). On a failure it uses its reaction to flee from you."},
    "hideous laughter": {"level": 1, "kind": "save", "save": "WIS", "type": "", "condition": "incapacitated",
                         "also": "prone", "save_ends": True, "concentration": True, "minutes": 1, "time": "action",
                         "school": "enchantment",
                         "desc": "One creature within 30 feet makes a WIS save or falls Prone, Incapacitated with "
                                 "laughter. It repeats the save at the end of each of its turns. Concentration."},
    "produce flame": {"level": 0, "kind": "attack", "damage": "1d8", "type": "fire", "time": "action", "ranged": True,
                      "school": "conjuration",
                      "desc": "A flame in your hand lights the way; hurl it at a creature within 60 feet: ranged "
                              "spell attack, 1d8 fire."},
    "starry wisp":   {"level": 0, "kind": "attack", "damage": "1d8", "type": "radiant", "time": "action",
                      "ranged": True, "school": "evocation",
                      "desc": "A mote of light. Ranged spell attack, 1d8 radiant, and until the end of your next "
                              "turn the target glows and can't be Invisible."},
    "druidcraft":    {"level": 0, "kind": "utility", "time": "action", "school": "transmutation",
                      "desc": "Small nature magic: predict the weather, make a flower bloom, light or snuff a small "
                              "flame, or make a harmless sensory effect like falling leaves."},
    "prestidigitation": {"level": 0, "kind": "utility", "time": "action", "school": "transmutation",
                         "desc": "Minor magical tricks: a harmless sensory effect, light or snuff a candle, clean or "
                                 "soil an object, chill or warm food, or make a small mark or trinket appear."},
    "dancing lights": {"level": 0, "kind": "utility", "time": "action", "concentration": True, "minutes": 1,
                       "school": "illusion", "desc": "Up to four floating lights like torches, which you can move."},
    "minor illusion": {"level": 0, "kind": "utility", "time": "action", "minutes": 1, "school": "illusion",
                       "desc": "A sound or a still image of an object (no bigger than a 5-foot cube) for a minute. "
                               "Someone who studies it can see through it with an Investigation check."},
    "mending":       {"level": 0, "kind": "utility", "time": "long", "cast_minutes": 1, "school": "transmutation",
                      "desc": "Repair a single break or tear in an object, like a broken chain link or a torn cloak."},
    "thaumaturgy":   {"level": 0, "kind": "utility", "time": "action", "minutes": 1, "school": "transmutation",
                      "desc": "A minor wonder: your voice booms, flames flicker, the ground trembles harmlessly, or "
                              "doors and windows fly open."},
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
                      "school": "abjuration", "desc": "Touch heals 2d8 + your spellcasting modifier: you, a companion, or "
                              "anyone in the story."},
    "healing word":  {"level": 1, "kind": "heal", "heal": "2d4", "upcast": "2d4", "time": "bonus",
                      "school": "abjuration", "desc": "Bonus action. Heals 2d4 + your spellcasting modifier: you, a "
                              "companion, or anyone in the story."},
    "hunter's mark": {"level": 1, "kind": "buff", "time": "bonus", "concentration": True, "targeted": True, "minutes": 60,
                      "school": "divination",
                      "desc": "Bonus action. Mark a foe: your attack hits on it deal +1d6 force. Concentration. "
                              "If it drops, a bonus action moves the mark."},
    "bless":         {"level": 1, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                      "school": "enchantment",
                      "desc": "Add 1d4 to your attack rolls and saving throws. Concentration."},
    "shield of faith": {"level": 1, "kind": "buff", "time": "bonus", "concentration": True, "minutes": 10,
                        "school": "abjuration",
                        "desc": "Bonus action. +2 AC for you. Concentration."},
    "inflict wounds": {"level": 1, "kind": "save", "save": "CON", "damage": "2d10", "upcast": "1d10",
                       "type": "necrotic", "half": True, "reach": True, "time": "action", "school": "necromancy",
                       "desc": "Touch a creature within reach: it makes a CON save, 2d10 necrotic, half on a success."},
    "entangle":      {"level": 1, "kind": "save", "save": "STR", "type": "", "burst": 4, "condition": "restrained",
                      "save_ends": True, "concentration": True, "minutes": 1, "time": "action",
                      "school": "conjuration",
                      "desc": "Grasping weeds and vines in a 20-foot square. Each creature in it makes a STR save "
                              "or is Restrained. It repeats the save at the end of each of its turns. Concentration."},
    "goodberry":     {"level": 1, "kind": "goodberry", "time": "action", "school": "conjuration",
                      "desc": "Ten magic berries appear. Eating one (a bonus action) restores 1 HP, and a single "
                              "berry is a day's food. They wither after 24 hours."},
    "faerie fire":   {"level": 1, "kind": "save", "save": "DEX", "type": "", "burst": 4, "flag": "outlined",
                      "concentration": True, "minutes": 1, "time": "action", "school": "evocation",
                      "desc": "A 20-foot cube of glittering light. Each creature in it makes a DEX save or glows: "
                              "attacks against it have advantage, and it can't hide or be invisible. Concentration."},
    "ray of sickness": {"level": 1, "kind": "attack", "damage": "2d8", "upcast": "1d8", "type": "poison",
                        "ranged": True, "condition": "poisoned", "rounds": 1, "time": "action",
                        "school": "necromancy",
                        "desc": "A sickly green ray. Ranged spell attack, 2d8 poison, and the target is Poisoned "
                                "until the end of its next turn."},
    "false life":    {"level": 1, "kind": "temphp", "heal": "2d4+4", "upcast": 5, "time": "action",
                      "school": "necromancy", "desc": "You gain 2d4 + 4 temporary HP (+5 per higher slot)."},
    "hellish rebuke": {"level": 1, "kind": "reaction", "save": "DEX", "damage": "2d10", "upcast": "1d10",
                       "type": "fire", "time": "reaction", "school": "evocation",
                       "when": "a creature damages you",
                       "desc": "Reaction when a creature damages you: it makes a DEX save, 2d10 fire, half on a "
                               "success. The app offers it when you're hurt."},
    # Utility spells: the app spends the slot and keeps time; the GM narrates the effect.
    "chromatic orb": {"level": 1, "kind": "attack", "damage": "3d8", "upcast": "1d8", "type": "fire",
                      "types": ["acid", "cold", "fire", "lightning", "poison", "thunder"], "time": "action",
                      "ranged": True, "school": "evocation",
                      "desc": "A sphere of energy. Ranged spell attack, 3d8 damage of the type you choose: acid, "
                              "cold, fire, lightning, poison or thunder (the app picks what hurts the target most)."},
    "command":       {"level": 1, "kind": "save", "save": "WIS", "condition": "prone", "time": "action",
                      "school": "enchantment",
                      "desc": "A one-word command. The target makes a WIS save or obeys on its next turn: here, "
                              "\"Grovel!\", so it falls Prone."},
    "divine smite":  {"level": 1, "kind": "smite", "time": "bonus", "damage": "2d8", "upcast": "1d8",
                      "type": "radiant", "school": "evocation",
                      "desc": "Bonus action, right after you hit with a melee weapon or an unarmed strike: +2d8 radiant "
                              "damage (+1d8 per higher slot, and +1d8 against undead or fiends). The app asks when you "
                              "hit; or say you smite before you attack."},
    "searing smite": {"level": 1, "kind": "smite", "time": "bonus", "damage": "1d6", "upcast": "1d6", "type": "fire",
                      "minutes": 1, "school": "evocation",
                      "desc": "Bonus action, right after you hit with a melee weapon or an unarmed strike: +1d6 fire "
                              "damage, and the target burns: 1d6 fire at the start of each of its turns until it "
                              "makes a CON save. All the damage rises 1d6 per higher slot. Say it before you attack "
                              "(/cast searing smite)."},
    "divine favor":  {"level": 1, "kind": "buff", "time": "bonus", "minutes": 1, "school": "transmutation",
                      "desc": "Bonus action. For 1 minute your weapon hits deal an extra 1d4 radiant damage."},
    "heroism":       {"level": 1, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                      "school": "enchantment",
                      "desc": "You can't be Frightened, and at the start of each of your turns you gain temporary HP "
                              "equal to your spellcasting modifier. Concentration, 1 minute."},
    "protection from evil and good": {"level": 1, "kind": "buff", "time": "action", "concentration": True,
                                      "minutes": 10, "school": "abjuration",
                                      "desc": "Aberrations, celestials, elementals, fey, fiends and undead have "
                                              "Disadvantage on attacks against you, and can't charm, frighten or "
                                              "possess you. Concentration, 10 minutes."},
    "detect magic":  {"level": 1, "kind": "utility", "time": "action", "ritual": True, "concentration": True,
                      "minutes": 10, "school": "divination",
                      "desc": "For 10 minutes you sense magic within 30 feet, and can see its aura and school."},
    "charm person":  {"level": 1, "kind": "utility", "time": "action", "minutes": 60, "school": "enchantment",
                      "desc": "A humanoid you can see makes a WIS save (with advantage if you're fighting it) or "
                              "is Charmed by you for an hour, or until you or your allies harm it."},
    "sanctuary":     {"level": 1, "kind": "utility", "time": "bonus", "minutes": 1, "school": "abjuration",
                      "desc": "A creature you touch is warded for a minute: anyone who attacks it or targets it "
                              "with a harmful spell must make a WIS save or pick another target. Ends if it attacks."},
    "fog cloud":     {"level": 1, "kind": "utility", "time": "action", "concentration": True, "minutes": 60,
                      "school": "conjuration", "desc": "A 20-foot sphere of thick fog that blocks sight."},
    "speak with animals": {"level": 1, "kind": "utility", "time": "action", "ritual": True, "minutes": 10,
                           "school": "divination", "desc": "For 10 minutes you can understand and talk with beasts."},
    "longstrider":   {"level": 1, "kind": "utility", "time": "action", "minutes": 60, "school": "transmutation",
                      "desc": "Your speed rises by 10 feet for an hour."},

    # Level 2
    "misty step":    {"level": 2, "kind": "teleport", "time": "bonus", "school": "conjuration",
                      "desc": "Bonus action. You teleport up to 30 feet: out of everyone's reach (no opportunity "
                              "attacks), or next to an enemy you name."},
    "scorching ray": {"level": 2, "kind": "attack", "damage": "2d6", "type": "fire", "rays": 3, "ranged": True,
                      "time": "action", "school": "evocation",
                      "desc": "Three rays of fire, each a ranged spell attack for 2d6 fire. Aim them at one enemy "
                              "or several. One more ray per higher slot."},
    "hold person":   {"level": 2, "kind": "save", "save": "WIS", "type": "", "condition": "paralyzed",
                      "humanoid": True, "save_ends": True, "concentration": True, "minutes": 1, "time": "action",
                      "school": "enchantment",
                      "desc": "A humanoid makes a WIS save or is Paralyzed (attacks against it have advantage, "
                              "and hits from within 5 feet are critical). It repeats the save at the end of each "
                              "of its turns. Concentration."},
    "shatter":       {"level": 2, "kind": "save", "save": "CON", "damage": "3d8", "upcast": "1d8", "type": "thunder",
                      "half": True, "burst": 3, "time": "action", "school": "evocation",
                      "desc": "A ringing blast in a 10-foot sphere. Each creature in it makes a CON save: 3d8 "
                              "thunder, half on a success. Name the enemies caught in it."},
    "suggestion":    {"level": 2, "kind": "utility", "time": "action", "concentration": True, "minutes": 480,
                      "school": "enchantment",
                      "desc": "Suggest a course of action (25 words at most) to a creature within 30 feet that can "
                              "hear and understand you. It must sound achievable and not obviously harmful to it. "
                              "WIS save or it's Charmed and follows it, for up to 8 hours or until you or your allies "
                              "hurt it. Concentration."},
    "alter self":    {"level": 2, "kind": "utility", "time": "action", "concentration": True, "minutes": 60,
                      "school": "transmutation",
                      "desc": "For up to an hour, change your body: gills and webbed hands to breathe and swim "
                              "underwater, a new look (same size and shape), or natural weapons (claws, fangs, horns) "
                              "that hit with your spellcasting ability for 1d6 + it. Concentration."},
    "dragon's breath": {"level": 2, "kind": "buff", "time": "bonus", "concentration": True, "minutes": 1,
                        "school": "transmutation",
                        "desc": "Bonus action. For a minute you can exhale a 15-foot cone as an action (/features "
                                "breath): each enemy in it makes a DEX save, 3d6 fire, half on a success (+1d6 per "
                                "higher slot). Concentration."},
    "invisibility":  {"level": 2, "kind": "utility", "time": "action", "concentration": True, "minutes": 60,
                      "school": "illusion",
                      "desc": "A creature you touch turns invisible for an hour, until it attacks, deals damage or "
                              "casts a spell."},
    "darkness":      {"level": 2, "kind": "utility", "time": "action", "concentration": True, "minutes": 10,
                      "school": "evocation",
                      "desc": "Magical darkness fills a 15-foot sphere for 10 minutes. Not even darkvision sees in it."},
    "ray of enfeeblement": {"level": 2, "kind": "save", "save": "CON", "type": "", "flag": "enfeebled",
                            "save_ends": True, "concentration": True, "minutes": 1, "time": "action",
                            "school": "necromancy",
                            "desc": "A black beam. The target makes a CON save or is weakened: disadvantage on "
                                    "its Strength attacks (here, its melee attacks). It repeats the save at the "
                                    "end of each of its turns. Concentration."},
    "aid":           {"level": 2, "kind": "aid", "time": "action", "minutes": 8 * 60, "school": "abjuration",
                      "desc": "You and your companions each gain 5 max HP and 5 HP for 8 hours (+5 per higher slot)."},
    "spiritual weapon": {"level": 2, "kind": "attack", "damage": "1d8", "upcast": "1d8", "type": "force",
                         "ranged": "any", "add_mod": True, "concentration": True, "minutes": 1, "time": "bonus",
                         "school": "evocation",
                         "desc": "Bonus action. A floating spectral weapon makes a melee spell attack at any enemy: "
                                 "1d8 + your spellcasting modifier force. On later turns, a bonus action makes it "
                                 "attack again (no slot). Concentration, 1 minute."},
    "lesser restoration": {"level": 2, "kind": "cure", "time": "bonus", "school": "abjuration",
                           "cures": ["blinded", "deafened", "paralyzed", "poisoned"],
                           "desc": "Bonus action. End one condition on yourself: Blinded, Deafened, Paralyzed or "
                                   "Poisoned."},
    "prayer of healing": {"level": 2, "kind": "heal", "heal": "2d8", "upcast": "1d8", "group": True, "time": "long",
                          "once_per_rest": True,
                          "school": "abjuration",
                          "desc": "A 10-minute prayer (not in a fight): you and your companions each regain 2d8 + "
                                  "your spellcasting modifier HP. It helps each of you once until your next long rest."},
    "pass without trace": {"level": 2, "kind": "buff", "time": "action", "concentration": True, "minutes": 60,
                           "school": "abjuration",
                           "desc": "A veil of shadow: +10 to your Stealth checks for an hour. Concentration."},
    "silence":       {"level": 2, "kind": "utility", "time": "action", "ritual": True, "concentration": True,
                      "minutes": 10, "school": "illusion",
                      "desc": "No sound can be made in or pass through a 20-foot sphere for 10 minutes. Nobody "
                              "inside can cast spells that need speech."},

    # Level 3
    "fireball":      {"level": 3, "kind": "save", "save": "DEX", "damage": "8d6", "upcast": "1d6", "type": "fire",
                      "half": True, "burst": 6, "not_close": True, "time": "action", "school": "evocation",
                      "desc": "A bead of fire bursts in a 20-foot sphere. Each creature in it makes a DEX save: 8d6 "
                              "fire, half on a success. Too big to set off next to yourself: it hits enemies at "
                              "range."},
    "spirit guardians": {"level": 3, "kind": "buff", "time": "action", "concentration": True, "minutes": 10,
                         "save": "WIS", "damage": "3d8", "upcast": "1d8", "type": "radiant",
                         "school": "conjuration",
                         "desc": "Spirits circle you for 10 minutes. An enemy that starts its turn within reach, or "
                                 "moves in, makes a WIS save: 3d8 radiant, half on a success. Concentration."},
    "mass healing word": {"level": 3, "kind": "heal", "heal": "2d4", "upcast": "1d4", "group": True, "time": "bonus",
                          "school": "abjuration",
                          "desc": "Bonus action. You and your companions each regain 2d4 + your spellcasting "
                                  "modifier HP."},
    "fly":           {"level": 3, "kind": "utility", "time": "action", "concentration": True, "minutes": 10,
                      "school": "transmutation", "desc": "A creature you touch can fly (speed 60 feet) for 10 minutes."},
    "zone of truth": {"level": 2, "kind": "utility", "time": "action", "minutes": 10, "school": "enchantment",
                      "desc": "For 10 minutes, a creature in a 15-foot sphere must pass a CHA save or be unable to "
                              "speak a deliberate lie there. You know whether each one passed."},
    "dispel magic":  {"level": 3, "kind": "utility", "time": "action", "school": "abjuration",
                      "desc": "End a spell on a creature, object or effect. Level 3 or lower ends at once; a higher "
                              "one needs a check (the GM asks for it)."},
}

# Every spell each class can learn (the class spell lists, as far as this app has them).
CLASS_SPELLS = {
    "wizard": ["fire bolt", "ray of frost", "shocking grasp",
               "magic missile", "burning hands", "thunderwave", "mage armor", "shield", "detect magic", "charm person",
               "fog cloud", "longstrider",
               "misty step", "scorching ray", "hold person", "shatter", "invisibility", "suggestion", "alter self",
               "dragon's breath",
               "fireball", "fly", "dispel magic"],
    "cleric": ["guidance", "sacred flame",
               "guiding bolt", "cure wounds", "healing word", "bless", "shield of faith", "inflict wounds",
               "detect magic", "sanctuary",
               "aid", "spiritual weapon", "lesser restoration", "prayer of healing", "hold person", "silence",
               "spirit guardians", "mass healing word", "dispel magic"],
    "sorcerer": ["fire bolt", "ray of frost", "shocking grasp", "minor illusion", "poison spray", "chill touch",
                 "prestidigitation", "dancing lights", "mending",
                 "magic missile", "shield", "chromatic orb", "burning hands", "thunderwave", "mage armor",
                 "ray of sickness", "false life", "charm person", "detect magic", "fog cloud",
                 "misty step", "scorching ray", "hold person", "invisibility", "shatter", "darkness", "suggestion",
                 "alter self", "dragon's breath",
                 "fireball", "fly", "dispel magic"],
    "warlock": ["eldritch blast", "prestidigitation", "minor illusion", "chill touch", "poison spray",
                "hex", "charm person", "hellish rebuke", "hideous laughter", "protection from evil and good",
                "detect magic", "speak with animals",
                "hold person", "invisibility", "misty step", "darkness", "ray of enfeeblement", "suggestion",
                "dispel magic", "fly"],
    "bard": ["vicious mockery", "starry wisp", "dancing lights", "minor illusion", "mending", "prestidigitation",
             "dissonant whispers", "healing word", "hideous laughter", "faerie fire", "charm person", "command",
             "cure wounds", "detect magic", "heroism", "longstrider", "speak with animals", "thunderwave",
             "hold person", "invisibility", "shatter", "silence", "lesser restoration", "aid", "zone of truth",
             "suggestion",
             "dispel magic"],
    "druid": ["druidcraft", "produce flame", "starry wisp", "guidance", "poison spray", "mending",
              "cure wounds", "faerie fire", "thunderwave", "healing word", "entangle", "goodberry", "fog cloud",
              "speak with animals", "detect magic", "longstrider", "charm person", "protection from evil and good",
              "hold person", "lesser restoration", "pass without trace", "aid",
              "dispel magic"],
    "paladin": ["divine smite", "searing smite", "divine favor", "bless", "cure wounds", "heroism", "shield of faith", "protection from evil and good",
                "command", "detect magic",
                "aid", "lesser restoration", "zone of truth",
                "dispel magic"],
    "ranger": ["hunter's mark", "cure wounds", "entangle", "goodberry", "detect magic", "fog cloud",
               "speak with animals", "longstrider",
               "aid", "lesser restoration", "pass without trace", "silence"],
}


def find(name: str) -> str | None:
    q = " ".join(name.lower().replace("_", " ").split()).replace("’", "'")
    if q in SPELLS:
        return q
    hits = [s for s in SPELLS if s.startswith(q) or s.replace("'", "") == q.replace("'", "")]
    return hits[0] if len(hits) == 1 else None

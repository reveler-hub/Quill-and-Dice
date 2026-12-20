"""A starter set of spells (2024 fifth edition rules, SRD 5.2.1, CC BY 4.0).

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1")
by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1
is licensed under the Creative Commons Attribution 4.0 International License.

kind: attack (spell attack roll), save (targets save), auto (always hits),
      heal, buff, reaction (offered by the app at the right moment), utility (the GM narrates it),
      teleport, aid, cure, goodberry, temphp, strike (True Strike: an attack with your weapon), word (a Power
      Word: no save, works if it has `max_hp` or fewer; `kills`, or the `condition`), summon (creatures that
      fight on your side: combat.summon_stats), shape (Polymorph and the like: an enemy into a beast, the hero
      into a creature: character.SHAPE_SPELLS), wall (shuts enemies away while it lasts: `wall` {"default":
      "far" (everyone at a distance unless named), "save"/"save_close", "hp"/"ac" (it can be broken through),
      "damage"/"type"/"air" (Wall of Ice), "max", "max_size"}). `flag` marks a
      creature that fails the save ("outlined" by
      Faerie Fire, "enfeebled" by Ray of Enfeeblement) while you concentrate. `upcast` is extra dice per slot level
      above the spell's level. `minutes` is how long it lasts; `ranged: False` is a melee spell attack and
`ranged: "any"` works at any distance with no penalty. `burst: N` hits up to N named enemies at any range
(`more_targets`: one more for each slot level above the spell's);
`reach` needs the target within reach; `save_ends` repeats the save at the end of each of its turns;
`group` heals you and your companions; `ritual` can be cast outside a fight without a slot (10 more minutes);
`time: "long"` can't be cast in a fight. `damage2`/`type2`/`upcast2`: a second kind of damage from the same save
(Flame Strike); `feet`: how far a teleport goes.
Healing: `heal` is dice (plus your modifier, unless `no_mod`), a number (`upcast_flat` more per slot level up),
or "all"; `pool` shares it out (Mass Heal); `ends` lists conditions it ends; `regen` adds 1 HP a turn.
`choose`: the options a buff is cast with (Protection from Energy's damage type).
`zone`: a lingering area: those it's cast on save again at the "start" or "end" of each of their turns while
it lasts, or ("move") when they rush out at you (`zone_only`: not when it's cast; `zone_nosave`: no save;
`zone_type`: its damage type after the first); `again`: cast again while concentrating to use it again with no
slot (`again_time`: as a bonus action; `evoke`: the first casting only readies it, Flame Blade).
`always`: the damage lands even on a successful save (Heat Metal; `heat`: a failure gives Disadvantage on its
attacks); `rounds`: how long a condition lasts; `later`: more damage at the end of the target's next turn (Acid
Arrow); `miss_half`: half damage on a miss; `drain`: you regain half the damage as HP (Vampiric Touch).
Conditions: `wakes`: damage ends it (Hypnotic Pattern); `worse`: a second failed save at the end of its next turn
adds this condition (Sleep; `sleep`: creatures immune to exhaustion aren't affected); `fleeing`: it runs from you
on its turns (Fear); `dazzle`: it lasts until the end of your next turn (Color Spray); `cond_note`: shown with
it. Flags: "slow", "baned", "confused" and "banished" (out of the fight while you concentrate).
`control`: what a failed save does: "dominate" (it fights for you; damage gives it a save), "stone" (Flesh to
Stone's three saves) or "dance"; `fought_adv`: Advantage on the save in a fight; `ctype`: only that creature type;
`immune_types`: creature types it can't affect; `rooted_on_save`: a success still roots it until your next turn;
`hold`: the condition lasts while you concentrate; `modes`: effects to pick from (Eyebite), `no_retry`: not on
one that resisted it; `fail_damage`: each failed repeat save deals the damage again, `ends_on_save`: a success
ends the spell (Phantasmal Killer).
`sap_max`: a failed save lowers its max HP by the damage (Harm); `shatter`: hit or miss, a burst of damage the
target (and one beside it) saves against (Ice Knife); `explode`: each top roll adds a die, up to your spellcasting
modifier (Sorcerous Burst); `types`: the damage type is whichever of these hurts it most.
`lift`: a creature that fails is lifted out of reach (Levitate; with the "floating" condition); `fall`: the
damage when the spell ends and it falls (Reverse Gravity); `breaks_concentration`: a failure ends its
concentration (Earthquake). Storm of Vengeance's later turns: combat._storm.
`default_mode`: the effect when none is named (Calm Emotions); flags "curse:<ability>" (Disadvantage on its saves
with it: Bestow Curse, Contagion), "curse:dread"/"curse:dodge"/"curse:wither", "befuddled" (no spells), "calmed"
(it won't fight until it or its allies are hurt), "phantasm" (`study`: an INT check ends it, not a save);
`compelled`: it walks away on its turns (Compulsion); `control` "contagion": three saves decide it; `fail_damage`
can be its own dice (Weird); `divine` (Divine Word) and `prismatic` (Prismatic Spray): combat._divine_word,
combat._prismatic_spray.
`upcast_minutes`: it lasts this much longer for each slot level up (Magic Circle). Wards: combat._spell_warded
(Antimagic Field, Globe of Invulnerability), combat._warded_kind (Magic Circle, Dispel Evil and Good: its two
early endings are combat._dispel_evil), combat._shell_out (Antilife Shell), combat._hero_counterspell.
`bead`: Delayed Blast Fireball (combat.detonate when it ends); `maze`: out of the fight until a DC 20 INT check
(combat._maze). Time Stop, Heroes' Feast, Contact Other Plane: in cast_spell; Wish copies a spell (wish=True).
"""

# Bestow Curse, Contagion: the ability a creature has Disadvantage on saves (and checks) with
CURSE_MODES = {a: {"flag": f"curse:{a}"} for a in ("str", "dex", "con", "int", "wis", "cha")}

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
                         "aura": True,
                         "save": "WIS", "damage": "3d8", "upcast": "1d8", "type": "radiant", "half": True,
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
    # Utility spells from the SRD, levels 0-2: the GM narrates them
    "light": {"level": 0, "kind": "utility", "time": "action", "minutes": 60, "school": "evocation",
              "desc": "An object you touch (not one someone else holds) shines like a torch for an hour: bright "
                      "light 20 feet around, dim light 20 feet more, in any color."},
    "mage hand": {"level": 0, "kind": "utility", "time": "action", "minutes": 1, "school": "conjuration",
                  "desc": "A floating spectral hand within 30 feet for a minute. It can open an unlocked door or "
                          "container, fetch or stow an item, or pour out a vial, but can't attack or carry more "
                          "than 10 pounds."},
    "message": {"level": 0, "kind": "utility", "time": "action", "school": "transmutation",
                "desc": "Whisper a message to a creature within 120 feet; only it hears, and it can whisper back. "
                        "It goes round corners and through thin walls if you know where the creature is."},
    "elementalism": {"level": 0, "kind": "utility", "time": "action", "school": "transmutation",
                     "desc": "Small elemental tricks within 30 feet: a breeze that shuts doors, a word written in "
                             "dust, a harmless puff of flame or smoke, a spray of mist, or shaping a little sand or "
                             "water."},
    "alarm": {"level": 1, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True, "minutes": 480,
              "school": "abjuration",
              "desc": "Ward a door, window or area (up to a 20-foot cube) for 8 hours: a handbell rings, or only "
                      "you are alerted (it wakes you), when a creature you didn't name touches or enters it."},
    "comprehend languages": {"level": 1, "kind": "utility", "time": "action", "ritual": True, "minutes": 60,
                             "school": "divination",
                             "desc": "For an hour you understand any spoken or signed language, and any writing you "
                                     "touch (about a minute a page). It doesn't break codes or secret messages."},
    "create or destroy water": {"level": 1, "kind": "utility", "time": "action", "school": "transmutation",
                                "desc": "Make up to 10 gallons of clean water in a container (or as rain on a "
                                        "30-foot cube, putting out open flames), or destroy that much water or a "
                                        "30-foot cube of fog. 10 gallons more for each slot level above 1."},
    "detect evil and good": {"level": 1, "kind": "utility", "time": "action", "concentration": True, "minutes": 10,
                             "school": "divination",
                             "desc": "For 10 minutes you sense where any aberration, celestial, elemental, fey, "
                                     "fiend or undead is within 30 feet. Blocked by a foot of stone or a sheet of "
                                     "lead. Concentration."},
    "detect poison and disease": {"level": 1, "kind": "utility", "time": "action", "ritual": True,
                                  "concentration": True, "minutes": 10, "school": "divination",
                                  "desc": "For 10 minutes you sense poisons, venomous creatures and magical "
                                          "diseases within 30 feet, and what kind each is. Concentration."},
    "disguise self": {"level": 1, "kind": "utility", "time": "action", "minutes": 60, "school": "illusion",
                      "desc": "For an hour you look like someone else (clothes and gear too), up to a foot shorter "
                              "or taller. Touch reveals it, and an Investigation check against your spell DC sees "
                              "through it."},
    "floating disk": {"level": 1, "kind": "utility", "time": "action", "ritual": True, "minutes": 60,
                      "school": "conjuration",
                      "desc": "A 3-foot disk of force floats at waist height for an hour and carries up to 500 "
                              "pounds, following you on flat ground."},
    "identify": {"level": 1, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True,
                 "school": "divination",
                 "desc": "Touch a magic item to learn what it does, how to use it, whether it needs attunement and "
                         "how many charges it has; or touch a creature to learn what spells are on it."},
    "illusory script": {"level": 1, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True,
                        "minutes": 14400, "school": "illusion",
                        "desc": "Write a message that only the people you choose can read, for 10 days; to anyone "
                                "else it looks like unreadable magic script, or a different message."},
    "jump": {"level": 1, "kind": "utility", "time": "bonus", "minutes": 1, "school": "transmutation",
             "desc": "Bonus action. For a minute, a creature you touch can leap up to 30 feet once a turn by "
                     "spending 10 feet of movement. One more creature for each slot level above 1."},
    "purify food and drink": {"level": 1, "kind": "utility", "time": "action", "ritual": True,
                              "school": "transmutation",
                              "desc": "Removes poison and rot from ordinary food and drink in a 5-foot sphere."},
    "silent image": {"level": 1, "kind": "utility", "time": "action", "concentration": True, "minutes": 10,
                     "school": "illusion",
                     "desc": "A silent image of an object, creature or effect up to a 15-foot cube, within 60 feet, "
                             "which you can move with an action. Touch passes through it; an Investigation check "
                             "sees through it. Concentration, up to 10 minutes."},
    "unseen servant": {"level": 1, "kind": "utility", "time": "action", "ritual": True, "minutes": 60,
                       "school": "conjuration",
                       "desc": "An invisible, mindless helper for an hour that fetches, cleans, carries and serves. "
                               "It can't attack, and 1 damage ends it."},
    "animal friendship": {"level": 1, "kind": "utility", "time": "action", "minutes": 1440, "school": "enchantment",
                          "desc": "A beast you can see within 30 feet makes a WIS save or is Charmed by you for 24 "
                                  "hours, or until you or your allies hurt it. One more beast for each slot level "
                                  "above 1."},
    "animal messenger": {"level": 2, "kind": "utility", "time": "action", "ritual": True, "minutes": 1440,
                         "school": "enchantment",
                         "desc": "A Tiny beast carries a message of up to 25 words to someone you describe at a "
                                 "place you've been, travelling up to 25 miles in 24 hours (50 if it flies). +48 "
                                 "hours for each slot level above 2."},
    "arcane lock": {"level": 2, "kind": "utility", "time": "action", "school": "abjuration",
                    "desc": "Lock a door, window, chest or the like by magic until it's dispelled. You and those "
                            "you name open it freely; others can't by mundane means. Knock opens it for 10 minutes."},
    "arcanist's magic aura": {"level": 2, "kind": "utility", "time": "action", "minutes": 1440, "school": "illusion",
                              "desc": "For 24 hours a creature or object you touch reads to magic as a different "
                                      "creature type, or an object seems magical or not, or its magic seems a "
                                      "different kind."},
    "augury": {"level": 2, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True,
               "school": "divination",
               "desc": "Ask about a plan you'll carry out within 30 minutes; the GM gives an omen: Weal (good), Woe "
                       "(bad), both, or nothing. A second casting before a long rest may give a random answer."},
    "continual flame": {"level": 2, "kind": "utility", "time": "action", "school": "evocation",
                        "desc": "A flame on an object you touch gives torchlight forever, with no heat or fuel. It "
                                "can be covered but not put out."},
    "darkvision": {"level": 2, "kind": "utility", "time": "action", "minutes": 480, "school": "transmutation",
                   "desc": "For 8 hours a willing creature you touch can see in the dark up to 150 feet."},
    "detect thoughts": {"level": 2, "kind": "utility", "time": "action", "concentration": True, "minutes": 1,
                        "school": "divination",
                        "desc": "For up to a minute, sense thinking creatures within 30 feet, or read one "
                                "creature's surface thoughts (it can try a WIS save to end it and probe deeper). "
                                "Concentration."},
    "find traps": {"level": 2, "kind": "utility", "time": "action", "school": "divination",
                   "desc": "You sense whether any trap is within 120 feet and in sight, but not where it is or what "
                           "it is."},
    "gentle repose": {"level": 2, "kind": "utility", "time": "action", "ritual": True, "minutes": 14400,
                      "school": "necromancy",
                      "desc": "For 10 days a corpse you touch doesn't rot and can't become undead; those days don't "
                              "count against the time limit for raising it."},
    "knock": {"level": 2, "kind": "utility", "time": "action", "school": "transmutation",
              "desc": "An object within 60 feet, like a door, chest or manacles, unlocks, unsticks or unbars (one "
                      "lock). An Arcane Lock is suppressed for 10 minutes. A loud knock is heard 300 feet away."},
    "locate animals or plants": {"level": 2, "kind": "utility", "time": "action", "ritual": True,
                                 "school": "divination",
                                 "desc": "Name a kind of beast or plant: you learn the direction and distance to "
                                         "the closest one within 5 miles."},
    "locate object": {"level": 2, "kind": "utility", "time": "action", "concentration": True, "minutes": 10,
                      "school": "divination",
                      "desc": "For up to 10 minutes you sense the direction of an object you know within 1,000 feet "
                              "(or the nearest of a kind). Blocked by lead. Concentration."},
    "magic mouth": {"level": 2, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True,
                    "school": "illusion",
                    "desc": "Put a message of up to 25 words into an object; a mouth speaks it when a trigger you "
                            "set happens (someone comes near, a sound...)."},
    "rope trick": {"level": 2, "kind": "utility", "time": "action", "minutes": 60, "school": "transmutation",
                   "desc": "A rope rises to an invisible space for up to eight Medium creatures, for an hour. "
                           "Nobody can see in, and the rope can be pulled up."},
    "see invisibility": {"level": 2, "kind": "utility", "time": "action", "minutes": 60, "school": "divination",
                         "desc": "For an hour you see invisible creatures and objects, and into the Ethereal Plane."},
    "spider climb": {"level": 2, "kind": "utility", "time": "action", "concentration": True, "minutes": 60,
                     "school": "transmutation",
                     "desc": "For up to an hour a willing creature you touch can climb walls and ceilings "
                             "hands-free, at its full speed. One more creature for each slot level above 2. "
                             "Concentration."},
    "enthrall": {"level": 2, "kind": "utility", "time": "action", "concentration": True, "minutes": 1,
                 "school": "enchantment",
                 "desc": "Creatures you choose within 60 feet make a WIS save (any you're fighting succeed) or take "
                         "-10 on Perception for up to a minute, so you can distract them. Concentration."},
    # Utility spells from the SRD, levels 3-9: the GM narrates them
    "clairvoyance": {"level": 3, "kind": "utility", "time": "long", "cast_minutes": 10, "concentration": True,
                     "minutes": 10, "school": "divination",
                     "desc": "An invisible sensor within a mile, somewhere you know or an obvious spot (behind a "
                             "door, round a corner): you see or hear through it for up to 10 minutes. Concentration."},
    "create food and water": {"level": 3, "kind": "utility", "time": "action", "school": "conjuration",
                              "desc": "45 pounds of plain food and 30 gallons of fresh water, enough for 15 people "
                                      "for a day. The food spoils after 24 hours."},
    "daylight": {"level": 3, "kind": "utility", "time": "action", "minutes": 60, "school": "evocation",
                 "desc": "Sunlight fills a 60-foot sphere (dim light 60 feet more) for an hour, at a point or on an "
                         "object. It dispels magical darkness of level 3 or lower."},
    "nondetection": {"level": 3, "kind": "utility", "time": "action", "minutes": 480, "school": "abjuration",
                     "desc": "For 8 hours a creature, place or object you touch can't be found or targeted by "
                             "divination or scrying magic."},
    "phantom steed": {"level": 3, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True, "minutes": 60,
                      "school": "illusion",
                      "desc": "A quiet, horselike steed for an hour, with saddle and bridle, that gallops 100 feet "
                              "a turn (about 13 miles an hour). Taking 1 damage or more makes it vanish."},
    "sending": {"level": 3, "kind": "utility", "time": "action", "school": "divination",
                "desc": "Send a message of up to 25 words to a creature you've met, anywhere; it hears you in its "
                        "mind and can answer at once."},
    "speak with dead": {"level": 3, "kind": "utility", "time": "action", "minutes": 10, "school": "necromancy",
                        "desc": "A corpse within 10 feet answers up to five questions over 10 minutes, from what it "
                                "knew in life. Its answers are brief and can be cryptic. Not on the same corpse "
                                "twice in 10 days."},
    "speak with plants": {"level": 3, "kind": "utility", "time": "action", "minutes": 10, "school": "transmutation",
                          "desc": "For 10 minutes, plants within 30 feet can talk with you about what happened "
                                  "there in the past day, and follow simple commands, like opening a way through."},
    "tongues": {"level": 3, "kind": "utility", "time": "action", "minutes": 60, "school": "divination",
                "desc": "For an hour, a creature you touch understands every spoken language, and everyone who "
                        "knows a language understands it."},
    "water breathing": {"level": 3, "kind": "utility", "time": "action", "ritual": True, "minutes": 1440,
                        "school": "transmutation",
                        "desc": "Up to ten willing creatures within 30 feet can breathe underwater for 24 hours."},
    "water walk": {"level": 3, "kind": "utility", "time": "action", "ritual": True, "minutes": 60,
                   "school": "transmutation",
                   "desc": "For an hour, up to ten willing creatures within 30 feet can walk on water, mud, snow or "
                           "even lava (still taking the heat) as if it were solid ground."},
    "tiny hut": {"level": 3, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True, "minutes": 480,
                 "school": "evocation",
                 "desc": "A 10-foot dome stays around you for 8 hours. Those inside when it's made pass freely; "
                         "nothing else (no creature, spell or weather) gets in, and it's comfortable and dry. Ends "
                         "if you leave."},
    "major image": {"level": 3, "kind": "utility", "time": "action", "concentration": True, "minutes": 10,
                    "school": "illusion",
                    "desc": "An image up to a 20-foot cube, with sound, smell and even temperature, within 120 "
                            "feet. It can't hurt anyone; an Investigation check sees through it. Concentration, up "
                            "to 10 minutes."},
    "meld into stone": {"level": 3, "kind": "utility", "time": "action", "ritual": True, "minutes": 480,
                        "school": "transmutation",
                        "desc": "Step into a stone wall or boulder big enough to hold you and stay hidden inside "
                                "for up to 8 hours. You can't see out; damage to the stone can force you out."},
    "gaseous form": {"level": 3, "kind": "utility", "time": "action", "concentration": True, "minutes": 60,
                     "school": "transmutation",
                     "desc": "A willing creature you touch becomes a misty cloud for up to an hour: it flies slowly "
                             "(10 feet), slips through tiny cracks and resists weapon damage, but can't attack, "
                             "cast or talk. Concentration."},
    "plant growth": {"level": 3, "kind": "utility", "time": "action", "school": "transmutation",
                     "desc": "Plants in a 100-foot sphere within 150 feet grow thick and tangled (moving through "
                             "takes four times the movement), or, cast over 8 hours, the land for half a mile "
                             "yields twice the crops for a year."},
    "remove curse": {"level": 3, "kind": "utility", "time": "action", "school": "abjuration",
                     "desc": "All curses on one creature or object you touch end. A cursed magic item keeps its "
                             "curse, but its owner can let go of it."},
    "arcane eye": {"level": 4, "kind": "utility", "time": "action", "concentration": True, "minutes": 60,
                   "school": "divination",
                   "desc": "An invisible, floating eye you see through for up to an hour, with darkvision; it moves "
                           "30 feet a turn and fits through an inch-wide gap. Concentration."},
    "divination": {"level": 4, "kind": "utility", "time": "action", "ritual": True, "school": "divination",
                   "desc": "Ask one question about something that will happen within 7 days; the GM gives a true "
                           "answer, maybe a short phrase or a riddle."},
    "fabricate": {"level": 4, "kind": "utility", "time": "long", "cast_minutes": 10, "school": "transmutation",
                  "desc": "Turn raw materials within 120 feet into finished things of the same stuff: a bridge from "
                          "trees, rope from hemp, clothes from wool (a Large object, or Medium from metal or stone)."},
    "hallucinatory terrain": {"level": 4, "kind": "utility", "time": "long", "cast_minutes": 10, "minutes": 1440,
                              "school": "illusion",
                              "desc": "For 24 hours, a 150-foot cube of land looks, sounds and smells like other "
                                      "land: a road becomes a swamp, a cliff a gentle slope. Touch shows the truth."},
    "locate creature": {"level": 4, "kind": "utility", "time": "action", "concentration": True, "minutes": 60,
                        "school": "divination",
                        "desc": "For up to an hour you sense the direction of a creature you know within 1,000 feet "
                                "(or the nearest of a kind). Running water 10 feet wide blocks it. Concentration."},
    "private sanctum": {"level": 4, "kind": "utility", "time": "long", "cast_minutes": 10, "minutes": 1440,
                        "school": "abjuration",
                        "desc": "For 24 hours an area up to a 100-foot cube is secure: no sound out, dark and foggy "
                                "from outside, no teleporting or scrying in, as you choose."},
    "secret chest": {"level": 4, "kind": "utility", "time": "action", "school": "conjuration",
                     "desc": "Hide a chest (up to 12 cubic feet) on the Ethereal Plane; call it back to you "
                             "whenever you like with the small replica you keep."},
    "stone shape": {"level": 4, "kind": "utility", "time": "action", "school": "transmutation",
                    "desc": "Shape a piece of stone up to 5 feet across as you like: a passage through a wall, a "
                            "sealed door, a statue or a crude weapon."},
    "awaken": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 480, "school": "transmutation",
               "desc": "After 8 hours tracing a gem, a beast or plant you touch gains Intelligence 10 and a "
                       "language you know, and is friendly to you for 30 days."},
    "commune": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True, "minutes": 1,
                "school": "divination",
                "desc": "Ask your god up to three yes-or-no questions and get true answers (or 'unclear'). Casting "
                        "again before a long rest may give random answers."},
    "commune with nature": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True,
                            "school": "divination",
                            "desc": "Learn up to three facts about the land within 3 miles (300 feet underground): "
                                    "water, people, creatures, plants, terrain."},
    "creation": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 1, "school": "illusion",
                 "desc": "Make an object of plant matter or stone or metal up to a 5-foot cube, from shadow. It "
                         "lasts from minutes (gems, metals) to a day (plants); made into currency or food, it fails."},
    "dream": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 1, "minutes": 480, "school": "illusion",
              "desc": "Speak to someone you know in their dreams; they remember it on waking. Or make it a "
                      "nightmare: a WIS save, or 3d6 psychic and no rest that night."},
    "geas": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 1, "minutes": 43200,
             "school": "enchantment",
             "desc": "Command a creature within 60 feet to do (or not do) something; WIS save, or it's Charmed and "
                     "bound for 30 days, taking 5d10 psychic once a day if it disobeys."},
    "hallow": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 1440, "school": "abjuration",
               "desc": "Over 24 hours, make an area up to 60 feet across holy or unholy: chosen kinds of creature "
                       "can't enter or charm those inside, plus one more ward like courage or darkness."},
    "legend lore": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 10, "school": "divination",
                    "desc": "Name a famous person, place or object: you learn the important lore about it, more the "
                            "more you already know."},
    "modify memory": {"level": 5, "kind": "utility", "time": "action", "concentration": True, "minutes": 1,
                      "school": "enchantment",
                      "desc": "A creature within 60 feet makes a WIS save (Advantage if you're fighting it) or you "
                              "can change its memory of an event in the last 24 hours. Concentration, up to a "
                              "minute."},
    "passwall": {"level": 5, "kind": "utility", "time": "action", "minutes": 60, "school": "transmutation",
                 "desc": "For an hour a passage up to 5 feet wide, 8 feet tall and 20 feet deep opens in a wood, "
                         "plaster or stone wall within 30 feet."},
    "planar binding": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 60, "minutes": 1440,
                       "school": "abjuration",
                       "desc": "Bind a celestial, elemental, fey or fiend within 60 feet to serve you for 24 hours "
                               "(longer with higher slots): it makes a CHA save or follows your commands."},
    "scrying": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 10, "concentration": True,
                "minutes": 10, "school": "divination",
                "desc": "See and hear a creature on your plane for up to 10 minutes, through an invisible sensor "
                        "near it. It makes a WIS save (easier the less you know of it) to block you. Concentration."},
    "seeming": {"level": 5, "kind": "utility", "time": "action", "minutes": 480, "school": "illusion",
                "desc": "For 8 hours give each creature you choose within 30 feet a new look (unwilling ones make a "
                        "CHA save). Touch or an Investigation check reveals it."},
    "telepathic bond": {"level": 5, "kind": "utility", "time": "action", "ritual": True, "minutes": 60,
                        "school": "divination",
                        "desc": "Up to eight willing creatures within 30 feet can talk mind to mind for an hour, at "
                                "any distance on the same plane."},
    "teleportation circle": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 1,
                             "school": "conjuration",
                             "desc": "Draw a circle that opens a portal for a round to a permanent teleportation "
                                     "circle whose sigils you know."},
    "tree stride": {"level": 5, "kind": "utility", "time": "action", "concentration": True, "minutes": 1,
                    "school": "conjuration",
                    "desc": "For up to a minute, step into a tree and out of another of the same kind within 500 "
                            "feet, using 5 feet of movement. Concentration."},
    "mislead": {"level": 5, "kind": "utility", "time": "action", "concentration": True, "minutes": 60,
                "school": "illusion",
                "desc": "You turn invisible while an illusory double of you appears, which you can move and see and "
                        "hear through. The invisibility ends if you attack, deal damage or cast. Concentration, up "
                        "to an hour."},
    "find the path": {"level": 6, "kind": "utility", "time": "long", "cast_minutes": 1, "concentration": True,
                      "minutes": 1440, "school": "divination",
                      "desc": "For up to a day you know the most direct route to a place you know on the same "
                              "plane, and which way to go at every turn. Concentration."},
    "forbiddance": {"level": 6, "kind": "utility", "time": "long", "cast_minutes": 10, "ritual": True,
                    "minutes": 1440, "school": "abjuration",
                    "desc": "For a day, nobody can teleport or use portals into an area up to 40,000 square feet; "
                            "chosen kinds of creature (celestials, fiends, undead...) take 5d10 radiant or necrotic "
                            "entering it."},
    "guards and wards": {"level": 6, "kind": "utility", "time": "long", "cast_minutes": 60, "minutes": 1440,
                         "school": "abjuration",
                         "desc": "For 24 hours, ward up to 2,500 square feet: fog in corridors, magically locked "
                                 "doors, webs on stairs, misleading paths and more."},
    "instant summons": {"level": 6, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True,
                        "school": "conjuration",
                        "desc": "Mark an object (up to 10 pounds) and a sapphire; crush the sapphire later to bring "
                                "the object to your hand from anywhere."},
    "move earth": {"level": 6, "kind": "utility", "time": "action", "concentration": True, "minutes": 120,
                   "school": "transmutation",
                   "desc": "For up to 2 hours, reshape dirt, sand or clay in a 40-foot square within 120 feet: "
                           "raise or lower it, dig trenches, build walls. It moves slowly (10 minutes a change). "
                           "Concentration."},
    "programmed illusion": {"level": 6, "kind": "utility", "time": "action", "school": "illusion",
                            "desc": "An illusion up to a 30-foot cube, with sound, that plays for up to 5 minutes "
                                    "when a trigger you set happens, again and again."},
    "transport via plants": {"level": 6, "kind": "utility", "time": "action", "minutes": 1, "school": "conjuration",
                             "desc": "For a minute, step into a big plant and out of another plant of the same kind "
                                     "anywhere on this plane that you've seen or touched."},
    "true seeing": {"level": 6, "kind": "utility", "time": "action", "minutes": 60, "school": "divination",
                    "desc": "For an hour a willing creature you touch has Truesight to 120 feet: it sees through "
                            "darkness, invisibility and illusions, and the true form of shapechangers."},
    "wind walk": {"level": 6, "kind": "utility", "time": "long", "cast_minutes": 1, "minutes": 480,
                  "school": "transmutation",
                  "desc": "You and up to ten willing creatures become clouds for 8 hours, flying at 300 feet. "
                          "Changing back takes a minute."},
    "word of recall": {"level": 6, "kind": "utility", "time": "action", "school": "conjuration",
                       "desc": "You and up to five willing creatures within 5 feet teleport to a sanctuary you've "
                               "prepared (by casting it there first)."},
    "etherealness": {"level": 7, "kind": "utility", "time": "action", "school": "conjuration", "minutes": 480,
                     "desc": "For up to 8 hours you step into the Ethereal Plane: you can pass through walls and "
                             "see the world dimly, but can't touch or be touched by anything there."},
    "magnificent mansion": {"level": 7, "kind": "utility", "time": "long", "cast_minutes": 1, "minutes": 1440,
                            "school": "conjuration",
                            "desc": "A door to a grand extradimensional mansion with servants and a feast for 100, "
                                    "for 24 hours, for you and those you choose."},
    "mirage arcane": {"level": 7, "kind": "utility", "time": "long", "cast_minutes": 10, "minutes": 14400,
                      "school": "illusion",
                      "desc": "For 10 days, land up to a mile square looks, sounds, smells and even feels like "
                              "other land; a creature with Truesight sees through it."},
    "plane shift": {"level": 7, "kind": "utility", "time": "action", "school": "conjuration",
                    "desc": "You and up to eight willing creatures holding hands travel to another plane of "
                            "existence. You arrive near your destination (exactly, if you know a teleportation "
                            "circle there)."},
    "project image": {"level": 7, "kind": "utility", "time": "action", "concentration": True, "minutes": 1440,
                      "school": "illusion",
                      "desc": "For up to a day, an illusory copy of you appears up to 500 miles away somewhere "
                              "you've seen; you can see, hear and speak through it. Damage ends it. Concentration."},
    "sequester": {"level": 7, "kind": "utility", "time": "action", "school": "transmutation",
                  "desc": "An object or willing creature you touch becomes invisible and hidden from all divination "
                          "until a condition you set; a creature sleeps without aging."},
    "teleport": {"level": 7, "kind": "utility", "time": "action", "school": "conjuration",
                 "desc": "You and up to eight willing creatures within 10 feet teleport to a place on this plane; "
                         "the better you know it, the more likely you arrive on target."},
    "antipathy/sympathy": {"level": 8, "kind": "utility", "time": "long", "cast_minutes": 60, "minutes": 14400,
                           "school": "enchantment",
                           "desc": "For 10 days, a creature or object repels (Frightened) or draws in (Charmed) one "
                                   "kind of creature within 120 feet; each makes a WIS save."},
    "control weather": {"level": 8, "kind": "utility", "time": "long", "cast_minutes": 10, "concentration": True,
                        "minutes": 480, "school": "transmutation",
                        "desc": "Outdoors, change the weather within 5 miles over 1d4 x 10 minutes: rain, "
                                "temperature and wind. Concentration, up to 8 hours."},
    "demiplane": {"level": 8, "kind": "utility", "time": "action", "minutes": 60, "school": "conjuration",
                  "desc": "A door to an empty 30-foot room of wood or stone, for an hour. Whatever's inside when it "
                          "ends stays there, and you can reach that room again by casting it."},
    "astral projection": {"level": 9, "kind": "utility", "time": "long", "cast_minutes": 60, "school": "necromancy",
                          "desc": "You and up to eight willing creatures travel to the Astral Plane, leaving your "
                                  "bodies asleep; a silver cord ties each astral body to its own."},
    "gate": {"level": 9, "kind": "utility", "time": "action", "concentration": True, "minutes": 1,
             "school": "conjuration",
             "desc": "A portal 5 to 20 feet wide to an exact place on another plane, for up to a minute. Naming a "
                     "creature there pulls it through to you (it isn't under your control). Concentration."},
    "planar ally": {"level": 6, "kind": "utility", "time": "long", "cast_minutes": 10, "school": "conjuration",
                    "desc": "Ask a god or other great being for help: it sends a celestial, elemental or fiend, "
                            "which serves for a price you agree (often gold or a quest)."},
    # Damage, condition and healing spells from the SRD that work like the ones above
    "acid splash": {"level": 0, "kind": "save", "time": "action", "school": "evocation", "save": "DEX",
                    "damage": "1d6", "type": "acid", "half": False, "burst": 2,
                    "desc": "An acid bubble bursts on one creature, or two next to each other, within 60 feet: DEX "
                            "save or 1d6 acid. More dice at levels 5, 11 and 17."},
    "lightning bolt": {"level": 3, "kind": "save", "time": "action", "school": "evocation", "save": "DEX",
                       "damage": "8d6", "upcast": "1d6", "type": "lightning", "half": True, "burst": 4,
                       "desc": "A 100-foot line of lightning from you: each creature in it makes a DEX save, 8d6 "
                               "lightning (half on a success). +1d6 for each slot level above 3."},
    "blight": {"level": 4, "kind": "save", "time": "action", "school": "necromancy", "save": "CON", "damage": "8d8",
               "upcast": "1d8", "type": "necrotic", "half": True,
               "desc": "Withering magic on one creature within 30 feet: CON save, 8d8 necrotic (half on a success; "
                       "a plant always fails). +1d8 for each slot level above 4."},
    "cone of cold": {"level": 5, "kind": "save", "time": "action", "school": "evocation", "save": "CON",
                     "damage": "8d8", "upcast": "1d8", "type": "cold", "half": True, "burst": 5,
                     "desc": "A 60-foot cone of freezing air from you: each creature in it makes a CON save, 8d8 "
                             "cold (half on a success). +1d8 for each slot level above 5."},
    "circle of death": {"level": 6, "kind": "save", "time": "action", "school": "necromancy", "save": "CON",
                        "damage": "8d8", "upcast": "2d8", "type": "necrotic", "half": True, "burst": 6,
                        "not_close": True,
                        "desc": "Negative energy fills a 60-foot sphere at a point within 150 feet: each creature "
                                "in it makes a CON save, 8d8 necrotic (half on a success). +2d8 for each slot level "
                                "above 6."},
    "chain lightning": {"level": 6, "kind": "save", "time": "action", "school": "evocation", "save": "DEX",
                        "damage": "10d8", "type": "lightning", "half": True, "burst": 4, "more_targets": True,
                        "desc": "A bolt at one creature within 150 feet leaps to up to three others near it: each "
                                "makes a DEX save, 10d8 lightning (half on a success). One more bolt for each slot "
                                "level above 6."},
    "freezing sphere": {"level": 6, "kind": "save", "time": "action", "school": "evocation", "save": "CON",
                        "damage": "10d6", "upcast": "1d6", "type": "cold", "half": True, "burst": 6,
                        "not_close": True,
                        "desc": "A frigid globe bursts in a 60-foot sphere up to 300 feet away: each creature in it "
                                "makes a CON save, 10d6 cold (half on a success). +1d6 for each slot level above 6."},
    "disintegrate": {"level": 6, "kind": "save", "time": "action", "school": "transmutation", "save": "DEX",
                     "damage": "10d6+40", "upcast": "3d6", "type": "force", "half": False,
                     "desc": "A green ray at one creature within 60 feet: DEX save, or 10d6 + 40 force (nothing on "
                             "a success). At 0 HP it turns to dust. +3d6 for each slot level above 6."},
    "fire storm": {"level": 7, "kind": "save", "time": "action", "school": "evocation", "save": "DEX",
                   "damage": "7d10", "type": "fire", "half": True, "burst": 6,
                   "desc": "A storm of fire fills up to ten 10-foot cubes you arrange within 150 feet: each "
                           "creature in it makes a DEX save, 7d10 fire (half on a success)."},
    "sunburst": {"level": 8, "kind": "save", "time": "action", "school": "evocation", "save": "CON", "damage": "12d6",
                 "type": "radiant", "half": True, "burst": 6, "not_close": True, "condition": "blinded",
                 "save_ends": True,
                 "desc": "Sunlight flashes in a 60-foot sphere within 150 feet: each creature in it makes a CON "
                         "save, or takes 12d6 radiant and is Blinded for a minute (repeating the save at the end of "
                         "each of its turns). Half damage on a success, and no blindness."},
    "mind spike": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 60,
                   "school": "divination", "save": "WIS", "damage": "3d8", "upcast": "1d8", "type": "psychic",
                   "half": True,
                   "desc": "A psychic spike into one creature within 120 feet: WIS save, 3d8 psychic (half on a "
                           "success). On a failure you know where it is for up to an hour; it can't hide from you. "
                           "+1d8 for each slot level above 2. Concentration."},
    "blindness/deafness": {"level": 2, "kind": "save", "time": "action", "minutes": 1, "school": "transmutation",
                           "save": "CON", "type": "", "condition": "blinded", "save_ends": True, "burst": 1,
                           "more_targets": True,
                           "desc": "One creature within 120 feet makes a CON save or is Blinded for a minute. It "
                                   "repeats the save at the end of each of its turns. One more creature for each "
                                   "slot level above 2."},
    "hold monster": {"level": 5, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                     "school": "enchantment", "save": "WIS", "type": "", "condition": "paralyzed", "save_ends": True,
                     "burst": 1, "more_targets": True,
                     "desc": "One creature within 90 feet makes a WIS save or is Paralyzed. It repeats the save at "
                             "the end of each of its turns. One more creature for each slot level above 5. "
                             "Concentration, up to a minute."},
    "mass cure wounds": {"level": 5, "kind": "heal", "time": "action", "school": "abjuration", "heal": "5d8",
                         "upcast": "1d8", "group": True,
                         "desc": "Healing washes over you and your companions: each regains 5d8 + your spellcasting "
                                 "modifier. +1d8 for each slot level above 5."},
    # Two kinds of damage, smites and a teleport
    "ice storm": {"level": 4, "kind": "save", "time": "action", "school": "evocation", "save": "DEX",
                  "damage": "2d10", "upcast": "1d10", "type": "bludgeoning", "damage2": "4d6", "type2": "cold",
                  "half": True, "burst": 4, "not_close": True,
                  "desc": "Hail pounds a 20-foot-radius cylinder up to 300 feet away: each creature in it makes a "
                          "DEX save, 2d10 bludgeoning and 4d6 cold (half on a success). +1d10 bludgeoning for each "
                          "slot level above 4."},
    "flame strike": {"level": 5, "kind": "save", "time": "action", "school": "evocation", "save": "DEX",
                     "damage": "5d6", "upcast": "1d6", "type": "fire", "damage2": "5d6", "upcast2": "1d6",
                     "type2": "radiant", "half": True, "burst": 3,
                     "desc": "A column of holy fire roars down on a 10-foot radius within 60 feet: each creature in "
                             "it makes a DEX save, 5d6 fire and 5d6 radiant (half on a success). +1d6 of each for "
                             "each slot level above 5."},
    "meteor swarm": {"level": 9, "kind": "save", "time": "action", "school": "evocation", "save": "DEX",
                     "damage": "20d6", "type": "fire", "damage2": "20d6", "type2": "bludgeoning", "half": True,
                     "burst": 8, "not_close": True,
                     "desc": "Four blazing meteors strike points up to a mile away, each a 40-foot sphere: each "
                             "creature in them makes a DEX save, 20d6 fire and 20d6 bludgeoning (half on a "
                             "success), once however many spheres it's in."},
    "ensnaring strike": {"level": 1, "kind": "smite", "time": "bonus", "concentration": True, "minutes": 1,
                         "school": "conjuration",
                         "desc": "Bonus action, right after you hit with a weapon (melee or ranged): vines grasp "
                                 "the target. STR save (Advantage if it's Large or bigger) or it's Restrained and "
                                 "takes 1d6 piercing at the start of each of its turns; it repeats the save at the "
                                 "end of each turn. +1d6 for each slot level above 1. Concentration, up to a "
                                 "minute. Say it before you attack (/cast ensnaring strike)."},
    "shining smite": {"level": 2, "kind": "smite", "time": "bonus", "concentration": True, "school": "transmutation",
                      "minutes": 1,
                      "desc": "Bonus action, right after you hit with a melee weapon or an unarmed strike: +2d6 "
                              "radiant, and the target glows: attacks against it have Advantage and it can't be "
                              "invisible. +1d6 for each slot level above 2. Concentration, up to a minute. Say it "
                              "before you attack (/cast shining smite)."},
    "dimension door": {"level": 4, "kind": "teleport", "time": "action", "school": "conjuration", "feet": 500,
                       "desc": "Teleport up to 500 feet, to a spot you can see or describe, taking one willing "
                               "creature next to you along. In a fight: out of everyone's reach (no opportunity "
                               "attacks), or next to an enemy you name."},
    # Healing, and bringing back the dead (the GM tells that: companions never die, only drop)
    "heal": {"level": 6, "kind": "heal", "time": "action", "school": "abjuration", "heal": "70", "upcast_flat": 10,
             "ends": ["blinded", "deafened", "poisoned"],
             "desc": "Positive energy restores 70 HP to you or someone you choose within 60 feet, and ends Blinded, "
                     "Deafened and Poisoned. +10 HP for each slot level above 6."},
    "power word heal": {"level": 9, "kind": "heal", "time": "action", "school": "enchantment", "heal": "all",
                        "ends": ["charmed", "frightened", "paralyzed", "poisoned", "stunned"],
                        "desc": "One creature within 60 feet (you, or someone you choose) regains all its HP, and "
                                "Charmed, Frightened, Paralyzed, Poisoned and Stunned end."},
    "mass heal": {"level": 9, "kind": "heal", "time": "action", "school": "abjuration", "heal": "700", "group": True,
                  "pool": True, "ends": ["blinded", "deafened", "poisoned"],
                  "desc": "Up to 700 HP of healing shared among you and your companions (you first), which also "
                          "ends Blinded, Deafened and Poisoned."},
    "regenerate": {"level": 7, "kind": "heal", "time": "long", "cast_minutes": 1, "minutes": 60,
                   "school": "transmutation", "heal": "4d8+15", "no_mod": True, "regen": True,
                   "desc": "A creature you touch regains 4d8 + 15 HP, then 1 HP at the start of each of its turns "
                           "for an hour; lost body parts grow back in 2 minutes."},
    "spare the dying": {"level": 0, "kind": "utility", "time": "action", "school": "necromancy",
                        "desc": "A creature within 15 feet at 0 HP becomes stable (the range doubles at levels 5, "
                                "11 and 17). Companions who drop are already stable; this is for others in the "
                                "story."},
    "revivify": {"level": 3, "kind": "utility", "time": "action", "school": "necromancy",
                 "desc": "Touch a creature that died within the last minute: it comes back with 1 HP (not from old "
                         "age, and lost body parts stay lost)."},
    "raise dead": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 60, "school": "necromancy",
                   "desc": "Bring back a creature dead no more than 10 days (not undead, head attached) with 1 HP. "
                           "It takes -4 on D20 tests, easing by 1 each long rest."},
    "resurrection": {"level": 7, "kind": "utility", "time": "long", "cast_minutes": 60, "school": "necromancy",
                     "desc": "Bring back a creature dead up to a century (not of old age) with all its HP and any "
                             "lost body parts. It takes -4 on D20 tests, easing by 1 each long rest."},
    "true resurrection": {"level": 9, "kind": "utility", "time": "long", "cast_minutes": 60, "school": "necromancy",
                          "desc": "Bring back a creature dead up to 200 years (not of old age) with all its HP, "
                                  "cured of poison, disease and curses, in a new body if its own is gone."},
    "reincarnate": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 60, "school": "necromancy",
                    "desc": "A Humanoid dead no more than 10 days returns in a new adult body of a random species "
                            "(roll 1d10), keeping its memories and abilities."},
    # Spells that protect or strengthen you (the app runs them)
    "barkskin": {"level": 2, "kind": "buff", "time": "bonus", "minutes": 60, "school": "transmutation",
                 "desc": "Bonus action. For an hour your skin turns to bark: your AC is 17 if it's lower (in Wild "
                         "Shape too)."},
    "stoneskin": {"level": 4, "kind": "buff", "time": "action", "concentration": True, "minutes": 60,
                  "school": "transmutation",
                  "desc": "Your skin turns hard as stone: Resistance to bludgeoning, piercing and slashing damage "
                          "(half damage). Concentration, up to an hour."},
    "protection from energy": {"level": 3, "kind": "buff", "time": "action", "concentration": True, "minutes": 60,
                               "school": "abjuration", "choose": ["acid", "cold", "fire", "lightning", "thunder"],
                               "desc": "Resistance to one damage type you choose (acid, cold, fire, lightning or "
                                       "thunder): half damage from it. Concentration, up to an hour. For example: "
                                       "/cast protection from energy fire."},
    "protection from poison": {"level": 2, "kind": "buff", "time": "action", "minutes": 60, "school": "abjuration",
                               "desc": "Ends Poisoned on you, and for an hour you have Resistance to poison damage "
                                       "and Advantage on saves against being poisoned."},
    "death ward": {"level": 4, "kind": "buff", "time": "action", "minutes": 480, "school": "abjuration",
                   "desc": "For 8 hours, the first time you'd drop to 0 HP you drop to 1 HP instead, and the ward "
                           "ends."},
    "freedom of movement": {"level": 4, "kind": "buff", "time": "action", "minutes": 60, "school": "abjuration",
                            "desc": "For an hour nothing can Paralyze or Restrain you (it ends both now), difficult "
                                    "terrain doesn't slow you and you can swim at your speed."},
    "mind blank": {"level": 8, "kind": "buff", "time": "action", "minutes": 1440, "school": "abjuration",
                   "desc": "For 24 hours you're immune to psychic damage and to being Charmed, and no magic can "
                           "read your thoughts, find you or watch you."},
    "blur": {"level": 2, "kind": "buff", "time": "action", "concentration": True, "minutes": 1, "school": "illusion",
             "desc": "Your body blurs: attacks against you have Disadvantage. Concentration, up to a minute."},
    "greater invisibility": {"level": 4, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                             "school": "illusion",
                             "desc": "You turn invisible, and stay so even when you attack or cast: attacks against "
                                     "you have Disadvantage and yours have Advantage. Concentration, up to a minute."},
    "enhance ability": {"level": 2, "kind": "buff", "time": "action", "concentration": True, "minutes": 60,
                        "school": "transmutation", "choose": ["STR", "DEX", "INT", "WIS", "CHA"],
                        "desc": "Advantage on ability checks with one ability you choose (Strength, Dexterity, "
                                "Intelligence, Wisdom or Charisma). Concentration, up to an hour. For example: "
                                "/cast enhance ability strength."},
    "foresight": {"level": 9, "kind": "buff", "time": "long", "cast_minutes": 1, "minutes": 480,
                  "school": "divination",
                  "desc": "For 8 hours you see a moment ahead: Advantage on every attack, check and save, and "
                          "attacks against you have Disadvantage."},
    # Weapon spells
    "magic weapon": {"level": 2, "kind": "buff", "time": "bonus", "minutes": 60, "school": "transmutation",
                     "desc": "Bonus action. The ordinary weapon in your hand becomes a +1 magic weapon for an hour "
                             "(+1 to hit and damage): +2 with a level 3-5 slot, +3 with level 6 or higher."},
    "shillelagh": {"level": 0, "kind": "buff", "time": "bonus", "minutes": 1, "school": "transmutation",
                   "desc": "Bonus action. For a minute, the club or quarterstaff in your hand hits with your "
                           "spellcasting ability instead of Strength, its damage die is a d8 (d10 at level 5, d12 "
                           "at 11, 2d6 at 17), and it can deal force damage."},
    "true strike": {"level": 0, "kind": "strike", "time": "action", "school": "divination",
                    "desc": "Make one attack with the weapon in your hand, using your spellcasting ability for the "
                            "attack and damage; it can deal radiant damage. +1d6 radiant at level 5, 2d6 at 11, 3d6 "
                            "at 17."},
    # Lingering areas: they catch creatures again on their turns while they last
    "moonbeam": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                 "school": "evocation", "save": "CON", "damage": "2d10", "upcast": "1d10", "type": "radiant",
                 "half": True, "burst": 1, "zone": "end", "again": True, "again_note": "you move the beam",
                 "desc": "A 5-foot beam of moonlight within 120 feet: a creature in it makes a CON save, 2d10 "
                         "radiant (half on a success), and again at the end of each of its turns there. Cast it "
                         "again while it lasts to move it onto another creature (an action, no slot). +1d10 for "
                         "each slot level above 2. Concentration, up to a minute."},
    "call lightning": {"level": 3, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                       "school": "conjuration", "not_close": True, "save": "DEX", "damage": "3d10", "upcast": "1d10",
                       "type": "lightning", "half": True, "burst": 2, "again": True, "again_note": "another bolt",
                       "desc": "A storm cloud overhead: a bolt strikes a point within 120 feet, and each creature "
                               "within 5 feet makes a DEX save, 3d10 lightning (half on a success). Cast it again "
                               "while it lasts to call another bolt (an action, no slot). +1d10 for each slot level "
                               "above 3. Concentration, up to 10 minutes."},
    "flaming sphere": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                       "school": "conjuration", "save": "DEX", "damage": "2d6", "upcast": "1d6", "type": "fire",
                       "half": True, "burst": 1, "zone": "end", "zone_only": True, "again": True,
                       "again_time": "bonus", "again_note": "you roll the sphere into it",
                       "zone_text": "The flaming sphere scorches",
                       "desc": "A 5-foot ball of fire next to a creature within 60 feet: a creature that ends its "
                               "turn by it makes a DEX save, 2d6 fire (half on a success). Cast it again while it "
                               "lasts to roll it into a creature (a bonus action, no slot), which saves at once. "
                               "+1d6 for each slot level above 2. Concentration, up to a minute."},
    "cloudkill": {"level": 5, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                  "school": "conjuration", "not_close": True, "save": "CON", "damage": "5d8", "upcast": "1d8",
                  "type": "poison", "half": True, "burst": 4, "zone": "end",
                  "desc": "A 20-foot sphere of poison fog within 120 feet: each creature in it makes a CON save, "
                          "5d8 poison (half on a success), and again at the end of each of its turns there. +1d8 "
                          "for each slot level above 5. Concentration, up to 10 minutes."},
    "insect plague": {"level": 5, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                      "school": "conjuration", "not_close": True, "save": "CON", "damage": "4d10", "upcast": "1d10",
                      "type": "piercing", "half": True, "burst": 4, "zone": "end",
                      "desc": "Locusts swarm a 20-foot sphere within 300 feet: each creature in it makes a CON "
                              "save, 4d10 piercing (half on a success), and again at the end of each of its turns "
                              "there. +1d10 for each slot level above 5. Concentration, up to 10 minutes."},
    "incendiary cloud": {"level": 8, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                         "school": "conjuration", "not_close": True, "save": "DEX", "damage": "10d8", "type": "fire",
                         "half": True, "burst": 4, "zone": "end",
                         "desc": "A 20-foot sphere of embers within 150 feet: each creature in it makes a DEX save, "
                                 "10d8 fire (half on a success), and again at the end of each of its turns there. "
                                 "Concentration, up to a minute."},
    "web": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 60,
            "school": "conjuration", "not_close": True, "save": "DEX", "type": "", "condition": "restrained",
            "save_ends": True, "escape": "STR", "burst": 3, "zone": "start", "zone_only": True,
            "zone_text": "The webs cling to",
            "desc": "Sticky webs fill a 20-foot cube within 60 feet: a creature that starts its turn in them makes "
                    "a DEX save or is Restrained, until it breaks free (a STR save at the end of each of its "
                    "turns). Concentration, up to an hour."},
    "grease": {"level": 1, "kind": "save", "time": "action", "minutes": 1, "school": "conjuration", "not_close": True,
               "save": "DEX", "type": "", "condition": "prone", "burst": 2, "zone": "end",
               "zone_text": "The grease slides under",
               "desc": "Grease covers a 10-foot square within 60 feet for a minute: each creature there makes a DEX "
                       "save or falls Prone, and again whenever it ends its turn there."},
    "sleet storm": {"level": 3, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                    "school": "conjuration", "not_close": True, "save": "DEX", "type": "", "condition": "prone",
                    "breaks_concentration": True, "burst": 4, "zone": "start", "zone_only": True,
                    "zone_text": "The sleet batters",
                    "desc": "Sleet fills a 20-foot-radius cylinder within 150 feet: a creature that starts its turn "
                            "in it makes a DEX save or falls Prone and loses its concentration. Concentration, up "
                            "to a minute."},
    "stinking cloud": {"level": 3, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                       "school": "conjuration", "not_close": True, "save": "CON", "type": "", "retch": True,
                       "burst": 4, "zone": "start", "zone_only": True, "zone_text": "The stinking gas chokes",
                       "desc": "A 20-foot sphere of nauseating gas within 90 feet: a creature that starts its turn "
                               "in it makes a CON save or retches, losing its turn. Concentration, up to a minute."},
    # Walls, tentacles and spikes, and spells you use again (batch 8)
    "wall of fire": {"level": 4, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                     "school": "evocation", "not_close": True, "save": "DEX", "damage": "5d8", "upcast": "1d8",
                     "type": "fire", "half": True, "burst": 4, "zone": "end", "zone_nosave": True,
                     "zone_text": "The wall of fire sears",
                     "desc": "A wall of fire within 120 feet: each creature where it appears makes a DEX save, 5d8 "
                             "fire (half on a success), and a creature that ends its turn by its burning side takes "
                             "5d8 fire again, no save. +1d8 for each slot level above 4. Concentration, up to a "
                             "minute."},
    "wall of thorns": {"level": 6, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                       "school": "conjuration", "not_close": True, "save": "DEX", "damage": "7d8", "upcast": "1d8",
                       "type": "piercing", "half": True, "burst": 4, "zone": "end", "zone_type": "slashing",
                       "zone_text": "The thorns tear at",
                       "desc": "A wall of thorny brush within 120 feet: each creature where it appears makes a DEX "
                               "save, 7d8 piercing (half on a success), and a creature that ends its turn in it "
                               "saves again against 7d8 slashing. +1d8 for each slot level above 6. Concentration, "
                               "up to 10 minutes."},
    "blade barrier": {"level": 6, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                      "school": "evocation", "not_close": True, "save": "DEX", "damage": "6d10", "type": "force",
                      "half": True, "burst": 4, "zone": "end", "zone_text": "The whirling blades slash",
                      "desc": "A wall of whirling magic blades within 90 feet: each creature in it makes a DEX "
                              "save, 6d10 force (half on a success), and again when it ends its turn there. "
                              "Concentration, up to 10 minutes."},
    "black tentacles": {"level": 4, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                        "school": "conjuration", "not_close": True, "save": "STR", "damage": "3d6",
                        "type": "bludgeoning", "condition": "restrained", "save_ends": True, "burst": 3,
                        "zone": "end", "zone_text": "The tentacles grab at",
                        "desc": "Black tentacles fill a 20-foot square within 90 feet: each creature in it makes a "
                                "STR save or takes 3d6 bludgeoning and is Restrained, and saves again when it ends "
                                "its turn there. A Restrained creature breaks free with a STR save at the end of "
                                "each of its turns. Concentration, up to a minute."},
    "spike growth": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                     "school": "transmutation", "not_close": True, "save": "DEX", "damage": "4d4", "type": "piercing",
                     "burst": 4, "zone": "move", "zone_only": True, "zone_nosave": True,
                     "zone_text": "The spikes rip into",
                     "desc": "Hidden spikes cover the ground in a 20-foot radius within 150 feet: a creature in it "
                             "that rushes out at you crosses them, 4d4 piercing (2d4 for each 5 feet). "
                             "Concentration, up to 10 minutes."},
    "sunbeam": {"level": 6, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                "school": "evocation", "save": "CON", "damage": "6d8", "type": "radiant", "half": True, "burst": 2,
                "condition": "blinded", "rounds": 1, "again": True, "again_note": "a new line of sunlight",
                "desc": "A 60-foot line of sunlight from you: each creature in it makes a CON save, 6d8 radiant and "
                        "Blinded until your next turn on a failure, half damage only on a success. Cast it again "
                        "while it lasts for a new line (an action, no slot). Concentration, up to a minute."},
    "heat metal": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                   "school": "transmutation", "save": "CON", "damage": "2d8", "upcast": "1d8", "type": "fire",
                   "always": True, "heat": True, "burst": 1, "again": True, "again_time": "bonus",
                   "again_note": "the metal sears again",
                   "desc": "A creature's metal weapon or armor within 60 feet glows red-hot: 2d8 fire, and it makes "
                           "a CON save or has Disadvantage on its attacks until your next turn. Cast it again while "
                           "it lasts to burn it again (a bonus action, no slot). +1d8 for each slot level above 2. "
                           "Concentration, up to a minute."},
    "vampiric touch": {"level": 3, "kind": "attack", "time": "action", "concentration": True, "minutes": 1,
                       "school": "necromancy", "damage": "3d6", "upcast": "1d6", "type": "necrotic", "ranged": False,
                       "drain": True, "again": True, "again_note": "you reach out again",
                       "desc": "A melee spell attack: 3d6 necrotic, and you regain HP equal to half the damage. "
                               "Cast it again while it lasts to touch again (an action, no slot). +1d6 for each "
                               "slot level above 3. Concentration, up to a minute."},
    "flame blade": {"level": 2, "kind": "attack", "time": "bonus", "concentration": True, "minutes": 10,
                    "school": "evocation", "damage": "3d6", "upcast": "1d6", "type": "fire", "ranged": False,
                    "add_mod": True, "evoke": "A blade of fire flickers into your hand.", "again": True,
                    "again_time": "action", "again_note": "you swing the fiery blade",
                    "desc": "Bonus action: a fiery scimitar appears in your free hand. Cast it again while it lasts "
                            "to make a melee spell attack with it (an action, no slot): 3d6 + your spellcasting "
                            "modifier fire. +1d6 for each slot level above 2. Concentration, up to 10 minutes."},
    "arcane sword": {"level": 7, "kind": "attack", "time": "action", "concentration": True, "minutes": 1,
                     "school": "evocation", "damage": "4d12", "type": "force", "ranged": "any", "add_mod": True,
                     "again": True, "again_time": "bonus", "again_note": "the sword strikes again",
                     "desc": "A spectral sword within 90 feet makes a melee spell attack: 4d12 + your spellcasting "
                             "modifier force. Cast it again while it lasts to attack with it again (a bonus action, "
                             "no slot). Concentration, up to a minute."},
    "acid arrow": {"level": 2, "kind": "attack", "time": "action", "school": "evocation", "damage": "4d4",
                   "upcast": "1d4", "type": "acid", "later": "2d4", "miss_half": True,
                   "desc": "A ranged spell attack: 4d4 acid, and 2d4 acid more at the end of the target's next "
                           "turn; on a miss, half the first damage only. +1d4 to both for each slot level above 2."},
    "vitriolic sphere": {"level": 4, "kind": "save", "time": "action", "school": "evocation", "not_close": True,
                         "save": "DEX", "damage": "10d4", "upcast": "2d4", "type": "acid", "half": True, "burst": 4,
                         "later": "5d4",
                         "desc": "A ball of acid bursts in a 20-foot sphere within 150 feet: each creature in it "
                                 "makes a DEX save, 10d4 acid and 5d4 more at the end of its next turn on a "
                                 "failure, half the first damage only on a success. +2d4 for each slot level above "
                                 "4."},
    # Spells that hinder creatures (batch 9)
    "sleep": {"level": 1, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
              "school": "enchantment", "type": "", "save": "WIS", "condition": "incapacitated",
              "worse": "unconscious", "wakes": True, "sleep": True, "burst": 2,
              "cond_note": "It saves again at the end of its next turn, or falls asleep. Damage wakes it.",
              "desc": "Up to two creatures close together within 60 feet make a WIS save or are Incapacitated; at "
                      "the end of its next turn each saves again, and on a second failure falls Unconscious. Damage "
                      "wakes it. Creatures that don't sleep (most undead and constructs) aren't affected. "
                      "Concentration, up to a minute."},
    "color spray": {"level": 1, "kind": "save", "time": "action", "school": "illusion", "type": "", "save": "CON",
                    "condition": "blinded", "area": True, "dazzle": True,
                    "cond_note": "until the end of your next turn",
                    "desc": "A dazzling cone of colored light: each creature within 15 feet makes a CON save or is "
                            "Blinded until the end of your next turn."},
    "hypnotic pattern": {"level": 3, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                         "school": "illusion", "type": "", "save": "WIS", "condition": "charmed",
                         "also": "incapacitated", "wakes": True, "burst": 6,
                         "cond_note": "until your spell ends, or it takes damage",
                         "desc": "A swirling pattern of colors: up to six creatures in a 30-foot cube within 120 "
                                 "feet make a WIS save or are Charmed and Incapacitated, standing still, until the "
                                 "spell ends or they take damage. Concentration, up to a minute."},
    "fear": {"level": 3, "kind": "save", "time": "action", "concentration": True, "minutes": 1, "school": "illusion",
             "type": "", "save": "WIS", "condition": "frightened", "save_ends": True, "fleeing": True, "burst": 4,
             "desc": "A 30-foot cone of terror: each creature in it makes a WIS save or drops what it holds, is "
                     "Frightened, and flees from you on each of its turns, saving again at the end of each. "
                     "Concentration, up to a minute."},
    "slow": {"level": 3, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
             "school": "transmutation", "type": "", "save": "WIS", "flag": "slow", "save_ends": True, "burst": 6,
             "desc": "Up to six creatures in a 40-foot cube within 120 feet make a WIS save or are slowed: half "
                     "speed, -2 AC and DEX saves, no reactions, and only one attack a turn. Each saves again at the "
                     "end of each of its turns. Concentration, up to a minute."},
    "bane": {"level": 1, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
             "school": "enchantment", "type": "", "save": "CHA", "flag": "baned", "burst": 3, "more_targets": True,
             "desc": "Up to three creatures within 30 feet make a CHA save, or take 1d4 off each attack roll and "
                     "saving throw they make. One more creature for each slot level above 1. Concentration, up to a "
                     "minute."},
    "banishment": {"level": 4, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                   "school": "abjuration", "type": "", "save": "CHA", "flag": "banished", "burst": 1,
                   "more_targets": True,
                   "desc": "A creature within 30 feet makes a CHA save or vanishes to a harmless demiplane while "
                           "you concentrate. If it isn't from this world (an aberration, celestial, elemental, fey "
                           "or fiend) and the spell lasts the full minute, it never comes back. One more creature "
                           "for each slot level above 4. Concentration, up to a minute."},
    "confusion": {"level": 4, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                  "school": "enchantment", "type": "", "save": "WIS", "flag": "confused", "save_ends": True,
                  "burst": 4, "more_targets": True,
                  "desc": "Creatures in a 10-foot sphere within 90 feet make a WIS save or are confused: no "
                          "reactions, and a d10 each turn decides what they do (wander, stand there, lash out at "
                          "someone in reach, or act normally). Each saves again at the end of each of its turns. "
                          "One more creature for each slot level above 4. Concentration, up to a minute."},
    # Words of power, and spells that take hold of a creature (batch 10)
    "power word stun": {"level": 8, "kind": "word", "time": "action", "school": "enchantment", "max_hp": 150,
                        "condition": "stunned", "save": "CON", "type": "",
                        "desc": "One creature within 60 feet with 150 HP or fewer is Stunned (it makes a CON save "
                                "at the end of each of its turns to end it); one with more can't move until your "
                                "next turn. No save against the word itself."},
    "power word kill": {"level": 9, "kind": "word", "time": "action", "school": "enchantment", "max_hp": 100,
                        "kills": True, "damage": "12d12", "type": "psychic",
                        "desc": "One creature within 60 feet with 100 HP or fewer dies. One with more takes 12d12 "
                                "psychic instead. No save."},
    "flesh to stone": {"level": 6, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                       "school": "transmutation", "type": "", "burst": 1, "save": "CON", "control": "stone",
                       "immune_types": ["construct"], "rooted_on_save": True,
                       "desc": "A creature within 60 feet makes a CON save. On a failure it's Restrained, and at "
                               "the end of each of its turns saves again: three failures and it turns to stone "
                               "(Petrified), three successes and the spell ends. On a success it can't move until "
                               "your next turn. Constructs aren't affected. Held for the full minute, the stone is "
                               "for good. Concentration, up to a minute."},
    "eyebite": {"level": 6, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                "school": "necromancy", "type": "", "burst": 1, "save": "WIS", "hold": True, "no_retry": True,
                "again": True, "again_note": "your gaze falls on another", "wake_conditions": ["unconscious"],
                "modes": {"asleep": {"condition": "unconscious", "wakes": True},
                          "panicked": {"condition": "frightened", "fleeing": True},
                          "sickened": {"condition": "poisoned"}},
                "desc": "Your eyes turn to inky voids. A creature within 60 feet makes a WIS save or suffers the "
                        "effect you pick: asleep (Unconscious until it takes damage), panicked (Frightened, fleeing "
                        "from you) or sickened (Poisoned), while the spell lasts. Cast it again each turn at "
                        "another creature (an action, no slot), but not one that resisted it. /cast eyebite asleep "
                        "at <target>. Concentration, up to a minute."},
    "phantasmal killer": {"level": 4, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                          "school": "illusion", "type": "psychic", "burst": 1, "save": "WIS", "damage": "4d10",
                          "upcast": "1d10", "half": True, "flag": "haunted", "save_ends": True, "fail_damage": True,
                          "ends_on_save": True,
                          "desc": "A creature within 120 feet sees its worst fears: a WIS save, 4d10 psychic and "
                                  "Disadvantage on its attacks on a failure, half damage and the spell ends on a "
                                  "success. At the end of each of its turns it saves again: a failure deals the "
                                  "damage again, a success ends the spell. +1d10 for each slot level above 4. "
                                  "Concentration, up to a minute."},
    "dominate person": {"level": 5, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                        "school": "enchantment", "type": "", "burst": 1, "save": "WIS", "humanoid": True,
                        "control": "dominate", "fought_adv": True,
                        "desc": "A humanoid within 60 feet makes a WIS save (with Advantage if you're fighting it) "
                                "or is Charmed and under your control: it fights on your side. Each time it takes "
                                "damage it saves again to break free. Concentration, up to a minute."},
    "dominate beast": {"level": 4, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                       "school": "enchantment", "type": "", "burst": 1, "save": "WIS", "ctype": "beast",
                       "control": "dominate", "fought_adv": True,
                       "desc": "A beast within 60 feet makes a WIS save (with Advantage if you're fighting it) or "
                               "is Charmed and under your control: it fights on your side. Each time it takes "
                               "damage it saves again to break free. Concentration, up to a minute."},
    "dominate monster": {"level": 8, "kind": "save", "time": "action", "concentration": True, "minutes": 60,
                         "school": "enchantment", "type": "", "burst": 1, "save": "WIS", "control": "dominate",
                         "fought_adv": True,
                         "desc": "Any creature within 60 feet makes a WIS save (with Advantage if you're fighting "
                                 "it) or is Charmed and under your control: it fights on your side. Each time it "
                                 "takes damage it saves again to break free. Concentration, up to an hour."},
    "charm monster": {"level": 4, "kind": "utility", "time": "action", "minutes": 60, "school": "enchantment",
                      "desc": "A creature within 30 feet makes a WIS save (with Advantage if you're fighting it) or "
                              "is Charmed by you for an hour, or until you or your allies harm it: it's Friendly to "
                              "you. One more creature for each slot level above 4. The GM plays out what it does."},
    "irresistible dance": {"level": 6, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                           "school": "enchantment", "type": "", "burst": 1, "save": "WIS", "control": "dance",
                           "rooted_on_save": True,
                           "desc": "A creature within 30 feet makes a WIS save. On a failure it's Charmed and "
                                   "dances: it can't move, attacks against it have Advantage, it has Disadvantage "
                                   "on DEX saves, and it spends each turn's action trying to stop (a WIS save). On "
                                   "a success it still can't move until your next turn. Concentration, up to a "
                                   "minute."},
    # Spells that guard or speed you, and a few to hurt (batch 11)
    "haste": {"level": 3, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
              "school": "transmutation",
              "desc": "You're hastened: +2 AC, Advantage on DEX saves, double speed, and one more action each turn "
                      "(one attack, Dash, Disengage, Hide or Utilize; not a spell). When it ends you're "
                      "Incapacitated until the end of your next turn. Concentration, up to a minute."},
    "mirror image": {"level": 2, "kind": "buff", "time": "action", "minutes": 1, "school": "illusion",
                     "desc": "Three illusory duplicates surround you for a minute. Each time an attack hits you, "
                             "roll a d6 for each one left: on any 3 or higher a duplicate takes the hit instead and "
                             "vanishes. A blinded attacker isn't fooled."},
    "blink": {"level": 3, "kind": "buff", "time": "action", "minutes": 1, "school": "transmutation",
              "desc": "For a minute, at the end of each of your turns roll a d6: on 4-6 you vanish into the "
                      "Ethereal Plane until the start of your next turn, out of every enemy's reach."},
    "fire shield": {"level": 4, "kind": "buff", "time": "action", "minutes": 10, "school": "evocation",
                    "choose": ["Warm", "Chill"],
                    "desc": "Flames wreathe you for 10 minutes: a warm shield (resistance to cold) or a chill "
                            "shield (resistance to fire). A creature that hits you in melee takes 2d8 fire (warm) "
                            "or cold (chill). /cast fire shield warm, or chill."},
    "holy aura": {"level": 8, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                  "school": "abjuration",
                  "desc": "Holy light shines from you: you have Advantage on all saves, attacks against you have "
                          "Disadvantage, and a fiend or undead that hits you in melee makes a CON save or is "
                          "Blinded until the end of its next turn. Concentration, up to a minute."},
    "resistance": {"level": 0, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                   "school": "abjuration",
                   "choose": ["Acid", "Bludgeoning", "Cold", "Fire", "Lightning", "Necrotic", "Piercing", "Poison",
                              "Radiant", "Slashing", "Thunder"],
                   "desc": "Pick a damage type: once a turn, damage of that type you take is reduced by 1d4. /cast "
                           "resistance fire. Concentration, up to a minute."},
    "beacon of hope": {"level": 3, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                       "school": "abjuration",
                       "desc": "Advantage on WIS saves and death saves, and any healing you get is the most it can "
                               "be. Concentration, up to a minute."},
    "expeditious retreat": {"level": 1, "kind": "buff", "time": "bonus", "concentration": True, "minutes": 10,
                            "school": "transmutation",
                            "desc": "Bonus action: you Dash now, and while it lasts you can Dash as a bonus action "
                                    "(/dash). Concentration, up to 10 minutes."},
    "greater restoration": {"level": 5, "kind": "cure", "time": "action", "school": "abjuration",
                            "cures": ["charmed", "petrified", "cursed", "exhaustion", "drained"],
                            "desc": "End one of these on yourself: Charmed, Petrified, a curse, one level of "
                                    "exhaustion, or lost max HP. /cast greater restoration exhaustion."},
    "finger of death": {"level": 7, "kind": "save", "time": "action", "school": "necromancy", "save": "CON",
                        "damage": "7d8+30", "type": "necrotic", "half": True, "burst": 1,
                        "desc": "A creature within 60 feet makes a CON save: 7d8 + 30 necrotic, half on a success. "
                                "A humanoid it kills rises as a zombie at your command (the GM's to play)."},
    "harm": {"level": 6, "kind": "save", "time": "action", "school": "necromancy", "save": "CON", "damage": "14d6",
             "type": "necrotic", "half": True, "burst": 1, "sap_max": True,
             "desc": "A creature within 60 feet makes a CON save: 14d6 necrotic, and its max HP drops by as much, "
                     "on a failure; half damage only on a success."},
    "ice knife": {"level": 1, "kind": "attack", "time": "action", "school": "conjuration", "damage": "1d10",
                  "type": "piercing", "shatter": {"damage": "2d6", "upcast": "1d6", "type": "cold"},
                  "desc": "A ranged spell attack: 1d10 piercing. Hit or miss, the shard explodes: the target and a "
                          "creature beside it make a DEX save or take 2d6 cold. +1d6 cold for each slot level above "
                          "1."},
    "sorcerous burst": {"level": 0, "kind": "attack", "time": "action", "school": "evocation", "damage": "1d8",
                        "type": "fire", "explode": True,
                        "types": ["acid", "cold", "fire", "lightning", "poison", "psychic", "thunder"],
                        "desc": "A ranged spell attack: 1d8 damage of whichever kind hurts it most (acid, cold, "
                                "fire, lightning, poison, psychic or thunder). Each 8 rolled adds another d8, up to "
                                "your spellcasting modifier in extra dice. More dice at levels 5, 11 and 17."},
    # Conjured spirits, guardians and the arcane hand (batch 12)
    "conjure animals": {"level": 3, "kind": "buff", "time": "action", "concentration": True, "minutes": 10,
                        "school": "conjuration", "aura": True, "save": "DEX", "damage": "3d10", "upcast": "1d10",
                        "type": "slashing", "aura_text": "🐺 The spirit pack tears at",
                        "desc": "A pack of spectral animals runs with you: an enemy that starts its turn in reach, "
                                "or moves in, makes a DEX save or takes 3d10 slashing (once a turn). +1d10 for each "
                                "slot level above 3. Concentration, up to 10 minutes."},
    "conjure woodland beings": {"level": 4, "kind": "buff", "time": "action", "concentration": True, "minutes": 10,
                                "school": "conjuration", "aura": True, "save": "WIS", "damage": "5d8",
                                "upcast": "1d8", "type": "force", "half": True,
                                "aura_text": "🍃 The woodland spirits lash",
                                "desc": "Nature spirits flit around you: an enemy that starts its turn in reach, or "
                                        "moves in, makes a WIS save, 5d8 force (half on a success), once a turn. "
                                        "You can Disengage as a bonus action (/disengage). +1d8 for each slot level "
                                        "above 4. Concentration, up to 10 minutes."},
    "conjure minor elementals": {"level": 4, "kind": "buff", "time": "action", "concentration": True, "minutes": 10,
                                 "school": "conjuration",
                                 "desc": "Elemental spirits swirl around you: your attacks deal 2d8 more damage to "
                                         "an enemy within reach (acid, cold, fire or lightning, whichever hurts it "
                                         "most). +1d8 for each slot level above 4. Concentration, up to 10 minutes."},
    "conjure elemental": {"level": 5, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                          "school": "conjuration", "save": "DEX", "damage": "8d8", "upcast": "1d8", "type": "fire",
                          "types": ["lightning", "thunder", "fire", "cold"], "grip": True, "burst": 1, "again": True,
                          "again_note": "the spirit moves on",
                          "desc": "A Large elemental spirit by a creature within 60 feet: it makes a DEX save or "
                                  "takes 8d8 and is Restrained (the element that hurts it most: lightning, thunder, "
                                  "fire or cold). At the start of each of its turns it saves again: 4d8 more on a "
                                  "failure, free on a success. Cast it again to send the spirit at another creature "
                                  "(an action, no slot). +1d8 for each slot level above 5. Concentration, up to 10 "
                                  "minutes."},
    "conjure fey": {"level": 6, "kind": "attack", "time": "action", "concentration": True, "minutes": 10,
                    "school": "conjuration", "damage": "3d12", "upcast": "1d12", "type": "psychic", "ranged": "any",
                    "add_mod": True, "condition": "frightened", "rounds": 1, "again": True, "again_time": "bonus",
                    "again_note": "the fey spirit leaps and strikes",
                    "desc": "A fey spirit appears by a creature within 60 feet and makes a melee spell attack: 3d12 "
                            "+ your spellcasting modifier psychic, and it's Frightened until your next turn. Cast "
                            "it again to have the spirit leap and strike again (a bonus action, no slot). +1d12 for "
                            "each slot level above 6. Concentration, up to 10 minutes."},
    "conjure celestial": {"level": 7, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                          "school": "conjuration", "save": "DEX", "damage": "6d12", "upcast": "1d12",
                          "type": "radiant", "half": True, "burst": 4, "zone": "end", "again": True,
                          "again_note": "the light shines again", "zone_text": "The searing light burns",
                          "modes": {"searing": {}, "healing": {"kind": "heal", "heal": "4d12"}},
                          "desc": "A pillar of heavenly light within 90 feet. Searing: creatures in it make a DEX "
                                  "save, 6d12 radiant (half on a success), and again when they end their turns "
                                  "there. Healing: you regain 4d12 + your spellcasting modifier HP. Cast it again "
                                  "for more light (an action, no slot). /cast conjure celestial searing at "
                                  "<target>, or healing. +1d12 for each slot level above 7. Concentration, up to 10 "
                                  "minutes."},
    "guardian of faith": {"level": 4, "kind": "buff", "time": "action", "minutes": 480, "school": "conjuration",
                          "save": "DEX", "damage": "20", "type": "radiant", "half": True,
                          "aura_text": "✨ The Guardian of Faith strikes",
                          "desc": "A spectral guardian stands by you for 8 hours: an enemy that starts its turn in "
                                  "reach, or moves in, makes a DEX save, 20 radiant (half on a success). It "
                                  "vanishes once it has dealt 60 damage."},
    "faithful hound": {"level": 4, "kind": "buff", "time": "action", "minutes": 480, "school": "conjuration",
                       "desc": "An invisible phantom watchdog guards you for 8 hours, barking at anyone who comes "
                               "near without the password. At the start of each of your turns in a fight it bites "
                               "an enemy beside you: a DEX save or 4d8 force."},
    "arcane hand": {"level": 5, "kind": "attack", "time": "action", "concentration": True, "minutes": 1,
                    "school": "evocation", "damage": "5d8", "upcast": "2d8", "type": "force", "ranged": "any",
                    "again": True, "again_time": "bonus", "again_note": "the hand strikes again",
                    "desc": "A Large hand of force within 120 feet strikes as a clenched fist: a melee spell "
                            "attack, 5d8 force. Cast it again to strike again (a bonus action, no slot). +2d8 for "
                            "each slot level above 5. Concentration, up to a minute."},
    # Creatures you summon to fight for you (batch 13)
    "giant insect": {"level": 4, "kind": "summon", "time": "action", "concentration": True, "minutes": 10,
                     "school": "conjuration", "choose": ["Centipede", "Spider", "Wasp"],
                     "desc": "A giant centipede, spider or wasp fights for you while you concentrate, acting right "
                             "after you: AC 11 + the slot level, 30 HP (+10 a level above 4), and attacks equal to "
                             "half the slot level, each a Poison Jab (your spell attack bonus, 1d6 + 3 + the slot "
                             "level piercing and 1d4 poison). A spider can also shoot Web Bolts. /cast giant insect "
                             "spider. Concentration, up to 10 minutes."},
    "summon dragon": {"level": 5, "kind": "summon", "time": "action", "concentration": True, "minutes": 60,
                      "school": "conjuration", "choose": ["Acid", "Cold", "Fire", "Lightning", "Poison"],
                      "desc": "A draconic spirit fights for you while you concentrate, acting right after you: AC "
                              "14 + the slot level, 50 HP (+10 a level above 5), Rends equal to half the slot level "
                              "(your spell attack bonus, 1d6 + 4 + the slot level piercing), then a 2d6 breath of "
                              "the type you pick (DEX save for half). You resist that type too. /cast summon dragon "
                              "fire. Concentration, up to an hour."},
    "animate objects": {"level": 5, "kind": "summon", "time": "action", "concentration": True, "minutes": 1,
                        "school": "transmutation",
                        "desc": "Objects nearby spring to life, as many as your spellcasting modifier, and fight "
                                "for you while you concentrate, acting right after you: AC 15, 10 HP, a Slam with "
                                "your spell attack bonus for 1d4 + 3 force (+1d4 for each slot level above 5). "
                                "Concentration, up to a minute."},
    "animate dead": {"level": 3, "kind": "summon", "time": "long", "cast_minutes": 1, "school": "necromancy",
                     "choose": ["Skeleton", "Zombie"],
                     "desc": "A skeleton (from bones) or zombie (from a corpse) rises to serve you for 24 hours, "
                             "fighting at your side; two more for each slot level above 3. Casting it again on them "
                             "keeps them yours another day. /cast animate dead skeleton, or zombie."},
    "create undead": {"level": 6, "kind": "summon", "time": "long", "cast_minutes": 1, "school": "necromancy",
                      "desc": "Only at night: three corpses rise as ghouls to serve you for 24 hours, fighting at "
                              "your side; one more for each slot level above 6."},
    "find familiar": {"level": 1, "kind": "utility", "time": "long", "cast_minutes": 60, "ritual": True,
                      "school": "conjuration",
                      "desc": "A spirit takes the form of a small animal (a cat, owl, raven, bat...) and serves you "
                              "as a familiar. It can't attack, but you can talk to it in your mind within 100 feet "
                              "and see through its eyes. The GM plays it."},
    "find steed": {"level": 2, "kind": "utility", "time": "action", "school": "conjuration",
                   "desc": "An otherworldly steed (a horse, elk, dire wolf...) appears to serve you, loyal and "
                           "clever. The GM plays it; mounted combat isn't modelled, so in a fight it keeps you "
                           "company."},
    # Shape-changing (batch 14)
    "polymorph": {"level": 4, "kind": "shape", "time": "action", "concentration": True, "minutes": 60,
                  "school": "transmutation",
                  "desc": "A creature fails a WIS save and becomes a beast of your choice, no stronger than it (a "
                          "frog if you don't say): it fights with the beast's body, with the beast's HP as "
                          "temporary HP, and is itself again when they're gone. /cast polymorph at the ogre, or at "
                          "the ogre into a rat. On yourself, any beast up to your level: /cast polymorph me into "
                          "brown bear (no spells in that form). Concentration, up to an hour."},
    "true polymorph": {"level": 9, "kind": "shape", "time": "action", "concentration": True, "minutes": 60,
                       "school": "transmutation",
                       "desc": "Turn a creature into another (a WIS save if unwilling): an enemy into a frog, "
                               "yourself into any creature up to your level, or an object into a creature of "
                               "Challenge Rating 9 or less that fights for you. /cast true polymorph at the dragon, "
                               "/cast true polymorph me into hill giant, /cast true polymorph object into an ogre. "
                               "Concentration, up to an hour."},
    "shapechange": {"level": 9, "kind": "shape", "time": "action", "concentration": True, "minutes": 60,
                    "school": "transmutation",
                    "desc": "You take the shape of a creature up to your level (not a Construct or Undead), with "
                            "its body, attacks and its HP as temporary HP, and you keep your spells. /cast "
                            "shapechange into hill giant. Concentration, up to an hour."},
    "animal shapes": {"level": 8, "kind": "shape", "time": "action", "minutes": 1440, "school": "transmutation",
                      "desc": "You become a Large or smaller beast of Challenge Rating 4 or less for 24 hours, with "
                              "its HP as temporary HP; no spells in that form. /cast animal shapes into giant elk; "
                              "/cast animal shapes end (a bonus action) to change back."},
    # Walls and barriers (batch 15)
    "wall of force": {"level": 5, "kind": "wall", "time": "action", "concentration": True, "minutes": 10,
                      "school": "evocation", "wall": {"default": "far"},
                      "desc": "An invisible wall of force that nothing can pass or harm shuts enemies away, out of "
                              "the fight while you concentrate: everyone at a distance, or those you name (/cast "
                              "wall of force at the ogre). If only shut-away enemies are left, you can get away. "
                              "Concentration, up to 10 minutes."},
    "wall of stone": {"level": 5, "kind": "wall", "time": "action", "concentration": True, "minutes": 10,
                      "school": "evocation",
                      "wall": {"default": "far", "save": "DEX", "save_close": True, "hp": 180, "ac": 15},
                      "desc": "A wall of solid stone shuts enemies away while you concentrate: everyone at a "
                              "distance, or those you name; one you'd close it round (an enemy beside you) can make "
                              "a DEX save to get clear. They can batter their way through (AC 15, 180 HP). "
                              "Concentration, up to 10 minutes."},
    "wall of ice": {"level": 6, "kind": "wall", "time": "action", "concentration": True, "minutes": 10,
                    "school": "evocation", "wall": {"damage": 10, "type": "cold", "hp": 30, "ac": 12, "air": 5},
                    "desc": "A wall of ice cuts through the enemies you name: each makes a DEX save, 10d6 cold "
                            "(half on a success), and is shut away on the far side while you concentrate. They can "
                            "break through (AC 12, 30 HP), into frigid air: a CON save or 5d6 cold. +2d6 (and +1d6 "
                            "for the air) for each slot level above 6. Concentration, up to 10 minutes."},
    "wind wall": {"level": 3, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                  "school": "evocation", "save": "STR", "damage": "4d8", "type": "bludgeoning", "half": True,
                  "burst": 3,
                  "desc": "A wall of strong wind rises: each creature where it rises (name up to three) makes a STR "
                          "save, 4d8 bludgeoning (half on a success). While you concentrate, arrows, bolts and "
                          "other weapons shot or thrown across it miss, both ways (a giant's boulder doesn't). "
                          "Concentration, up to a minute."},
    "prismatic wall": {"level": 9, "kind": "wall", "time": "action", "minutes": 10, "school": "abjuration",
                       "wall": {"default": "far"},
                       "desc": "A blazing, seven-coloured wall shuts away everyone at a distance, or those you "
                               "name, for 10 minutes (no concentration): crossing it means a save against each "
                               "layer, so no one does. If only shut-away enemies are left, you can get away."},
    "forcecage": {"level": 7, "kind": "wall", "time": "action", "concentration": True, "minutes": 60,
                  "school": "evocation", "wall": {"max": 4, "max_size": "huge"},
                  "desc": "An invisible cage of force traps up to four Huge or smaller enemies you name, out of the "
                          "fight while you concentrate; nothing breaks it. /cast forcecage at the ogre. "
                          "Concentration, up to an hour."},
    "resilient sphere": {"level": 4, "kind": "wall", "time": "action", "concentration": True, "minutes": 1,
                         "school": "abjuration", "wall": {"max": 1, "max_size": "large", "save": "DEX"},
                         "desc": "A shimmering sphere encloses a Large or smaller enemy (a DEX save to avoid it): "
                                 "nothing gets in or out, so it's out of the fight while you concentrate. "
                                 "Concentration, up to a minute."},
    # Movement and the battlefield (batch 16)
    "telekinesis": {"level": 5, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                    "school": "transmutation", "save": "STR", "condition": "restrained", "dazzle": True,
                    "again": True,
                    "desc": "Your will grips a Huge or smaller creature: it makes a STR save or is Restrained until "
                            "the end of your next turn, held in the air. Cast it again on later turns (an action, "
                            "no slot) to keep hold or grip another. Concentration, up to 10 minutes."},
    "reverse gravity": {"level": 7, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                        "school": "transmutation", "save": "DEX", "condition": "floating", "hold": True, "lift": True,
                        "burst": 8, "fall": "10d6",
                        "desc": "Gravity flips in a wide area: each enemy in it (name up to eight, or everyone in "
                                "reach) makes a DEX save or falls upward and hangs there, out of reach and unable "
                                "to move, while you concentrate. When the spell ends, it falls back down: 10d6 "
                                "bludgeoning and Prone. Concentration, up to a minute."},
    "levitate": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
                 "school": "transmutation", "save": "CON", "condition": "floating", "hold": True, "lift": True,
                 "desc": "A creature rises 20 feet and hangs there while you concentrate (a CON save if it's "
                         "unwilling): it can't move, and no one on the ground can reach it to strike, nor it them. "
                         "It floats gently down when the spell ends. Concentration, up to 10 minutes."},
    "feather fall": {"level": 1, "kind": "utility", "time": "reaction", "minutes": 1, "school": "transmutation",
                     "desc": "Up to five falling creatures drift down at 60 feet a round and land unharmed. A "
                             "reaction as they fall: tell the GM."},
    "gust of wind": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                     "school": "evocation", "save": "STR", "push": True, "burst": 3,
                     "desc": "A line of strong wind blasts from you: each creature in it (name up to three) makes a "
                             "STR save or is pushed out of your reach. Concentration, up to a minute."},
    "earthquake": {"level": 8, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                   "school": "transmutation", "save": "DEX", "condition": "prone", "breaks_concentration": True,
                   "zone": "end", "burst": 8,
                   "desc": "The ground heaves under your enemies (name up to eight, or everyone in reach): each "
                           "makes a DEX save or falls Prone and loses its concentration, now and at the end of each "
                           "of its turns while you concentrate. Fissures and falling buildings are the GM's to "
                           "tell. Concentration, up to a minute."},
    "tsunami": {"level": 8, "kind": "utility", "time": "long", "cast_minutes": 1, "concentration": True,
                "school": "conjuration",
                "desc": "A wall of water up to 300 feet high crashes down and rolls away from you (6d10 "
                        "bludgeoning, a STR save for half, and less each round). It takes a minute to cast, so it's "
                        "told by the GM."},
    "storm of vengeance": {"level": 9, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                           "school": "conjuration", "save": "CON", "damage": "2d6", "type": "thunder",
                           "condition": "deafened", "hold": True, "burst": 20,
                           "desc": "A storm cloud over your enemies: each makes a CON save or takes 2d6 thunder and "
                                   "is Deafened. At the start of your next turns: acid rain (4d6 acid), six "
                                   "lightning bolts (10d6, DEX for half), hail (2d6 bludgeoning), then freezing "
                                   "rain (1d6 cold) each turn. No weapon shoots through it. Concentration, up to a "
                                   "minute."},
    "control water": {"level": 4, "kind": "utility", "time": "action", "concentration": True, "minutes": 10,
                      "school": "transmutation",
                      "desc": "You command the water in a 100-foot cube: flood it, part it, turn its flow, or spin "
                              "a whirlpool. The GM tells what happens. Concentration, up to 10 minutes."},
    "enlarge/reduce": {"level": 2, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                       "school": "transmutation",
                       "modes": {"enlarge": {"kind": "buff"},
                                 "reduce": {"kind": "save", "save": "CON", "flag": "reduced"}},
                       "desc": "/cast enlarge: you grow a size, with Advantage on STR checks and saves and 1d4 more "
                               "damage with your weapons. /cast reduce at the ogre: on a failed CON save it shrinks "
                               "a size, with Disadvantage on STR saves and 1d4 less damage from its attacks. "
                               "Concentration, up to a minute."},
    # Curses and spells that cloud the mind (batch 17)
    "bestow curse": {"level": 3, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                     "school": "necromancy", "save": "WIS", "type": "", "burst": 1, "reach": True,
                     "modes": {**CURSE_MODES, "dread": {"flag": "curse:dread"}, "dodge": {"flag": "curse:dodge"},
                               "wither": {"flag": "curse:wither"}},
                     "desc": "Touch a creature: it makes a WIS save or is cursed with the effect you pick: an "
                             "ability (str, dex, con, int, wis or cha: Disadvantage on its checks and saves with "
                             "it), dread (Disadvantage on its attacks against you), dodge (a WIS save at the start "
                             "of each of its turns, or it spends the turn dodging) or wither (1d8 more necrotic "
                             "whenever you hurt it with an attack or a spell). /cast bestow curse wither at the "
                             "ogre. Concentration, up to a minute; with a level 5+ slot, no concentration and it "
                             "lasts 8 hours or more."},
    "contagion": {"level": 5, "kind": "save", "time": "action", "minutes": 10080, "school": "necromancy",
                  "save": "CON", "damage": "11d8", "type": "necrotic", "half": False, "condition": "poisoned",
                  "control": "contagion", "burst": 1, "reach": True,
                  "modes": CURSE_MODES,
                  "desc": "Your touch brings a magical sickness: on a failed CON save the creature takes 11d8 "
                          "necrotic and is Poisoned, with Disadvantage on saves with the ability you pick (str, "
                          "dex, con, int, wis or cha). At the end of each of its turns it saves again: three "
                          "successes and it recovers, three failures and it stays sick for 7 days. /cast contagion "
                          "con at the ogre."},
    "befuddlement": {"level": 8, "kind": "save", "time": "action", "school": "enchantment", "save": "INT",
                     "damage": "10d12", "type": "psychic", "half": True, "flag": "befuddled", "burst": 1,
                     "desc": "You blast the mind of a creature within 150 feet: an INT save, 10d12 psychic and it "
                             "can't cast spells (for 30 days at least) on a failure, half damage only on a success."},
    "calm emotions": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                      "school": "enchantment", "save": "CHA", "type": "", "default_mode": "calm",
                      "modes": {"calm": {"flag": "calmed", "humanoid": True, "burst": 6},
                                "soothe": {"kind": "buff", "desc": "Calm washes over you: you can't be Charmed or "
                                                                   "Frightened while you concentrate."}},
                      "desc": "Humanoids in a 20-foot sphere within 60 feet (name up to six) make a CHA save or "
                              "lose their will to fight you while you concentrate: they stand by, until they or "
                              "their allies take damage. Or /cast calm emotions soothe: you can't be Charmed or "
                              "Frightened while it lasts, and those conditions end. Concentration, up to a minute."},
    "compulsion": {"level": 4, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                   "school": "enchantment", "save": "WIS", "type": "", "condition": "charmed", "save_ends": True,
                   "compelled": True, "burst": 6,
                   "desc": "The creatures you pick within 30 feet (name up to six) make a WIS save or are Charmed: "
                           "on each of their turns they walk away from you in the direction you choose, then save "
                           "again to break free. Concentration, up to a minute."},
    "mass suggestion": {"level": 6, "kind": "save", "time": "action", "minutes": 1440, "school": "enchantment",
                        "save": "WIS", "type": "", "condition": "charmed", "also": "incapacitated", "wakes": True,
                        "burst": 12, "cond_note": "following your suggestion, until you or your allies hurt it",
                        "desc": "Suggest a course of action (25 words at most) to up to twelve creatures within 60 "
                                "feet that can hear and understand you, like \"Drop your weapons, and dance!\": each "
                                "makes a WIS save or is Charmed and follows it, for 24 hours or until you or your "
                                "allies hurt it. In a fight they stop fighting to do it."},
    "divine word": {"level": 7, "kind": "save", "time": "bonus", "school": "evocation", "save": "CHA", "type": "",
                    "divine": True, "burst": 12,
                    "desc": "A bonus action: a word of power. The creatures you pick within 30 feet make a CHA "
                            "save. On a failure, by its HP: 20 or fewer, it dies; 21-30, Blinded, Deafened and "
                            "Stunned; 31-40, Blinded and Deafened; 41-50, Deafened for a minute. A celestial, "
                            "elemental, fey or fiend that fails is sent home to its own plane, whatever its HP."},
    "weird": {"level": 9, "kind": "save", "time": "action", "concentration": True, "minutes": 1, "school": "illusion",
              "save": "WIS", "damage": "10d10", "type": "psychic", "half": True, "condition": "frightened",
              "save_ends": True, "fail_damage": "5d10", "burst": 8,
              "desc": "Illusory terrors in a 30-foot sphere within 120 feet: each creature you pick (up to eight) "
                      "makes a WIS save, 10d10 psychic and Frightened on a failure, half damage only on a success. "
                      "A Frightened one saves again at the end of each of its turns: 5d10 psychic on a failure, "
                      "free of it on a success. Concentration, up to a minute."},
    "phantasmal force": {"level": 2, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                         "school": "illusion", "save": "INT", "damage": "2d8", "type": "psychic", "half": False,
                         "flag": "phantasm", "save_ends": True, "study": True, "ends_on_save": True, "burst": 1,
                         "desc": "A creature within 60 feet makes an INT save, or sees a phantasm you craft (no "
                                 "bigger than a 10-foot cube) and believes it is real: a beast, a fire, a falling "
                                 "ceiling... It takes 2d8 psychic now and at the start of each of your turns. At "
                                 "the end of each of its turns it studies it (an INT check against your DC), seeing "
                                 "through it on a success. Concentration, up to a minute."},
    "prismatic spray": {"level": 7, "kind": "save", "time": "action", "school": "evocation", "save": "DEX",
                        "type": "", "prismatic": True, "burst": 8,
                        "desc": "Eight rays of light flash in a 60-foot cone (name up to eight): each creature "
                                "makes a DEX save and a d8 picks its ray. Red, orange, yellow, green or blue: 12d6 "
                                "fire, acid, lightning, poison or cold (half on a success). Indigo, on a failure: "
                                "Restrained, then CON saves at the end of its turns, three failures and it's turned "
                                "to stone. Violet, on a failure: Blinded, and a WIS save at the start of your next "
                                "turn, or it's sent to another plane. An 8: two rays."},
    # Protective magic and wards (batch 18)
    "antimagic field": {"level": 8, "kind": "buff", "time": "action", "concentration": True, "minutes": 60,
                        "school": "abjuration",
                        "desc": "A 10-foot aura of antimagic around you: no spell or magic works inside it. Enemies "
                                "can't cast spells at you, and those beside you can't cast at all, but you can't "
                                "cast spells either while it lasts (/cast end drops it). Concentration, up to an "
                                "hour."},
    "globe of invulnerability": {"level": 6, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                                 "school": "abjuration",
                                 "desc": "A shimmering barrier 10 feet around you: spells of level 5 or lower cast "
                                         "from outside can't touch you. One more level for each slot level above 6. "
                                         "Concentration, up to a minute."},
    "magic circle": {"level": 3, "kind": "utility", "time": "long", "cast_minutes": 1, "minutes": 60,
                     "school": "abjuration", "upcast_minutes": 60,
                     "desc": "A 10-foot circle of glowing runes for an hour (an hour more for each slot level above "
                             "3). Celestials, elementals, fey, fiends and undead have Disadvantage on attacks "
                             "against you while you stand in it, and can't charm or frighten you; they can't walk "
                             "into it either (the GM tells that part). It takes a minute to cast, so cast it before "
                             "the fight."},
    "aura of life": {"level": 4, "kind": "buff", "time": "action", "concentration": True, "minutes": 10,
                     "school": "abjuration",
                     "desc": "A 30-foot aura of life around you: you and your companions resist necrotic damage and "
                             "your max HP can't be lowered, and a companion at 0 HP gets 1 HP back at the start of "
                             "their turn. Concentration, up to 10 minutes."},
    "antilife shell": {"level": 5, "kind": "buff", "time": "action", "concentration": True, "minutes": 60,
                       "school": "abjuration",
                       "desc": "A 10-foot barrier around you that living creatures can't pass: enemies beside you "
                               "are held back at its edge, and none but constructs and undead can come up to you. "
                               "They can still shoot and cast spells through it. If you walk up to one of them, the "
                               "spell ends. Concentration, up to an hour."},
    "warding bond": {"level": 2, "kind": "buff", "time": "action", "minutes": 60, "school": "abjuration",
                     "desc": "Touch a willing companion: for an hour they have +1 AC and resist all damage, and "
                             "whenever they take damage you take the same. It ends if you drop to 0 HP. /cast "
                             "warding bond on <companion>."},
    "counterspell": {"level": 3, "kind": "reaction", "time": "reaction", "school": "abjuration",
                     "desc": "A reaction when you see a creature within 60 feet cast a spell: it makes a CON save, "
                             "and on a failure the spell fizzles and its action is wasted. The app offers it when "
                             "an enemy casts a spell as its action."},
    "dispel evil and good": {"level": 5, "kind": "buff", "time": "action", "concentration": True, "minutes": 1,
                             "school": "abjuration", "default_mode": "ward",
                             "modes": {"ward": {}, "dismiss": {}, "break": {}},
                             "desc": "Celestials, elementals, fey, fiends and undead have Disadvantage on attacks "
                                     "against you while you concentrate. End it early with an action: /cast dispel "
                                     "evil and good dismiss at <one beside you> (a CHA save, or it's sent back to "
                                     "its own plane), or /cast dispel evil and good break (ends charm and fear such "
                                     "creatures put on you). Concentration, up to a minute."},
    # The last of the SRD spells (batch 19)
    "delayed blast fireball": {"level": 7, "kind": "save", "time": "action", "concentration": True, "minutes": 1,
                               "school": "evocation", "save": "DEX", "type": "fire", "bead": True, "burst": 8,
                               "desc": "A glowing bead hangs among your enemies (name up to eight, or everyone in "
                                       "reach), growing: 12d6 fire, and 1d6 more each time your turn ends. When the "
                                       "spell ends (/cast end, or when your concentration breaks), it explodes: "
                                       "each makes a DEX save, the whole damage on a failure, half on a success. "
                                       "+1d6 for each slot level above 7. Concentration, up to a minute."},
    "time stop": {"level": 9, "kind": "buff", "time": "action", "school": "transmutation",
                  "desc": "Time stops for everyone but you: you take 1d4 + 1 turns in a row. It ends at once if "
                          "anything you do affects another creature."},
    "maze": {"level": 8, "kind": "save", "time": "action", "concentration": True, "minutes": 10,
             "school": "conjuration", "save": "INT", "type": "", "maze": True, "burst": 1,
             "desc": "A creature within 60 feet vanishes into a labyrinth on another plane (no save). Each round it "
                     "tries to find its way out: a DC 20 INT check, escaping on a success. Concentration, up to 10 "
                     "minutes."},
    "imprisonment": {"level": 9, "kind": "utility", "time": "long", "cast_minutes": 1, "school": "abjuration",
                     "desc": "Over a minute you bind a creature within 30 feet: a WIS save, or it's imprisoned "
                             "until the trigger you name comes to pass: buried, chained, in a demiplane prison, "
                             "shrunk into a gem, or in endless slumber. It takes a minute to cast, so the GM tells "
                             "it."},
    "symbol": {"level": 7, "kind": "utility", "time": "long", "cast_minutes": 1, "school": "abjuration",
               "desc": "A hidden glyph (taking a minute to draw) that wakes when its trigger comes: everyone within "
                       "60 feet suffers its effect, death (10d10 necrotic, CON half), discord, fear, pain, sleep or "
                       "stunning. The GM tells it."},
    "glyph of warding": {"level": 3, "kind": "utility", "time": "long", "cast_minutes": 60, "school": "abjuration",
                         "desc": "A hidden glyph (taking an hour to draw) that wakes when its trigger comes: an "
                                 "explosive rune (5d8 of a damage type you pick, DEX half, in 20 feet; +1d8 for "
                                 "each slot level above 3) or a spell you store in it. The GM tells it."},
    "heroes' feast": {"level": 6, "kind": "buff", "time": "long", "cast_minutes": 10, "school": "conjuration",
                      "desc": "A magnificent feast for you and your companions (ten minutes to conjure, an hour to "
                              "eat): for 24 hours you resist poison, can't be Frightened or Poisoned, and gain 2d10 "
                              "max HP and HP (it stacks with Aid)."},
    "wish": {"level": 9, "kind": "utility", "time": "action", "school": "conjuration",
             "desc": "The mightiest spell there is. /cast wish fireball at the ogre: copy any spell of level 8 or "
                     "lower, with no slot of its own and no need to know it. Or wish for something else (health for "
                     "everyone, a resistance, a reroll, reality reshaped...) and the GM decides what happens; that "
                     "strains you: your spells hurt you until a long rest, and you may never cast Wish again."},
    "clone": {"level": 8, "kind": "utility", "time": "long", "cast_minutes": 60, "school": "necromancy",
              "desc": "Over an hour you grow an inert copy of a creature in a vessel. 120 days later it's ready; if "
                      "the creature dies, its soul can move into the clone. The GM tells it."},
    "contingency": {"level": 6, "kind": "utility", "time": "long", "cast_minutes": 10, "minutes": 14400,
                    "school": "abjuration",
                    "desc": "Over ten minutes you cast a spell of level 5 or lower on yourself, set to take effect "
                            "when a trigger you describe comes to pass, within 10 days. The GM tells when it fires."},
    "contact other plane": {"level": 5, "kind": "utility", "time": "long", "cast_minutes": 1, "ritual": True,
                            "minutes": 1, "school": "divination",
                            "desc": "You reach out to a mind on another plane: a DC 15 INT save. On a success, ask "
                                    "up to five questions, each answered in a word by the GM. On a failure, 6d6 "
                                    "psychic and you're Incapacitated until a long rest."},
    "glibness": {"level": 8, "kind": "utility", "time": "action", "minutes": 60, "school": "enchantment",
                 "desc": "For an hour, any CHA check you make counts the d20 as at least 15, and magic that tells "
                         "truth from lies always finds you truthful."},
    "magic jar": {"level": 6, "kind": "utility", "time": "long", "cast_minutes": 1, "school": "necromancy",
                  "desc": "Over a minute your soul moves into a container, and from there you can try to possess a "
                          "humanoid within 100 feet (a CHA save). The GM tells it."},
    "simulacrum": {"level": 7, "kind": "utility", "time": "long", "cast_minutes": 720, "school": "illusion",
                   "desc": "Over 12 hours you shape an icy copy of a beast or humanoid, with half its HP, that "
                           "obeys you. The GM plays it."},
}

# Every spell each class can learn (the class spell lists, as far as this app has them).
CLASS_SPELLS = {
    "wizard": ["fire bolt", "ray of frost", "shocking grasp",
               "magic missile", "burning hands", "thunderwave", "mage armor", "shield", "detect magic", "charm person",
               "fog cloud", "longstrider",
               "misty step", "scorching ray", "hold person", "shatter", "invisibility", "suggestion", "alter self",
               "dragon's breath",
               "fireball", "fly", "dispel magic",
               "light", "mage hand", "message", "elementalism", "alarm", "comprehend languages", "disguise self",
               "floating disk", "identify", "illusory script", "jump", "silent image", "unseen servant",
               "arcane lock", "arcanist's magic aura", "augury", "continual flame", "darkvision", "detect thoughts",
               "gentle repose", "knock", "locate object", "magic mouth", "rope trick", "see invisibility",
               "spider climb",
               "clairvoyance", "nondetection", "phantom steed", "sending", "speak with dead", "tongues",
               "water breathing", "tiny hut", "major image", "gaseous form", "remove curse", "arcane eye",
               "divination", "fabricate", "hallucinatory terrain", "locate creature", "private sanctum",
               "secret chest", "stone shape", "creation", "dream", "geas", "legend lore", "modify memory",
               "passwall", "planar binding", "scrying", "seeming", "telepathic bond", "teleportation circle",
               "mislead", "guards and wards", "instant summons", "move earth", "programmed illusion", "true seeing",
               "etherealness", "magnificent mansion", "mirage arcane", "plane shift", "project image", "sequester",
               "teleport", "antipathy/sympathy", "control weather", "demiplane", "astral projection", "gate",
               "acid splash", "lightning bolt", "blight", "cone of cold", "circle of death", "chain lightning",
               "freezing sphere", "disintegrate", "sunburst", "mind spike", "blindness/deafness", "hold monster",
               "ice storm", "meteor swarm", "dimension door",
               "stoneskin", "protection from energy", "mind blank", "blur", "greater invisibility",
               "enhance ability", "foresight",
               "magic weapon", "true strike",
               "flaming sphere", "cloudkill", "incendiary cloud", "web", "grease", "sleet storm", "stinking cloud",
               "wall of fire", "black tentacles", "sunbeam", "vampiric touch", "arcane sword", "acid arrow",
               "vitriolic sphere",
               "sleep", "color spray", "hypnotic pattern", "fear", "slow", "banishment", "confusion",
               "power word stun", "power word kill", "flesh to stone", "eyebite", "phantasmal killer",
               "dominate person", "dominate monster", "charm monster", "irresistible dance",
               "haste", "mirror image", "blink", "fire shield", "expeditious retreat", "finger of death",
               "ice knife",
               "conjure minor elementals", "conjure elemental", "faithful hound", "arcane hand",
               "summon dragon", "animate objects", "animate dead", "create undead", "find familiar",
               "polymorph", "true polymorph", "shapechange",
               "wall of force", "wall of stone", "wall of ice", "prismatic wall", "forcecage", "resilient sphere",
               "telekinesis", "reverse gravity", "levitate", "feather fall", "gust of wind", "control water",
               "enlarge/reduce",
               "bestow curse", "befuddlement", "mass suggestion", "weird", "phantasmal force", "prismatic spray",
               "antimagic field", "globe of invulnerability", "magic circle", "counterspell",
               "delayed blast fireball", "time stop", "maze", "imprisonment", "symbol", "glyph of warding", "wish",
               "clone", "contingency", "contact other plane", "magic jar", "simulacrum",
               "chill touch", "chromatic orb", "dancing lights", "darkness", "false life", "hideous laughter",
               "mending", "minor illusion", "poison spray", "prestidigitation", "protection from evil and good",
               "ray of enfeeblement", "ray of sickness"],
    "cleric": ["guidance", "sacred flame",
               "guiding bolt", "cure wounds", "healing word", "bless", "shield of faith", "inflict wounds",
               "detect magic", "sanctuary",
               "aid", "spiritual weapon", "lesser restoration", "prayer of healing", "hold person", "silence",
               "spirit guardians", "mass healing word", "dispel magic",
               "light", "create or destroy water", "detect evil and good", "detect poison and disease",
               "purify food and drink", "augury", "continual flame", "find traps", "gentle repose", "locate object",
               "clairvoyance", "create food and water", "daylight", "sending", "speak with dead", "tongues",
               "water walk", "meld into stone", "remove curse", "divination", "locate creature", "stone shape",
               "commune", "geas", "hallow", "legend lore", "planar binding", "scrying", "find the path",
               "forbiddance", "true seeing", "word of recall", "etherealness", "plane shift", "control weather",
               "astral projection", "gate", "planar ally",
               "fire storm", "sunburst", "blindness/deafness", "mass cure wounds",
               "flame strike",
               "heal", "power word heal", "mass heal", "regenerate", "spare the dying", "revivify", "raise dead",
               "resurrection", "true resurrection",
               "protection from energy", "protection from poison", "death ward", "freedom of movement",
               "enhance ability",
               "insect plague",
               "blade barrier", "sunbeam",
               "bane", "banishment",
               "holy aura", "resistance", "beacon of hope", "greater restoration", "harm",
               "conjure celestial", "guardian of faith",
               "animate dead", "create undead",
               "earthquake", "control water",
               "bestow curse", "contagion", "calm emotions", "divine word",
               "antimagic field", "magic circle", "aura of life", "warding bond", "dispel evil and good",
               "symbol", "glyph of warding", "heroes' feast",
               "command", "mending", "protection from evil and good", "thaumaturgy", "zone of truth"],
    "sorcerer": ["fire bolt", "ray of frost", "shocking grasp", "minor illusion", "poison spray", "chill touch",
                 "prestidigitation", "dancing lights", "mending",
                 "magic missile", "shield", "chromatic orb", "burning hands", "thunderwave", "mage armor",
                 "ray of sickness", "false life", "charm person", "detect magic", "fog cloud",
                 "misty step", "scorching ray", "hold person", "invisibility", "shatter", "darkness", "suggestion",
                 "alter self", "dragon's breath",
                 "fireball", "fly", "dispel magic",
                 "light", "mage hand", "message", "elementalism", "comprehend languages", "disguise self", "jump",
                 "silent image", "darkvision", "detect thoughts", "knock", "see invisibility", "spider climb",
                 "clairvoyance", "daylight", "tongues", "water breathing", "water walk", "major image",
                 "gaseous form", "creation", "seeming", "teleportation circle", "move earth", "true seeing",
                 "etherealness", "plane shift", "teleport", "demiplane", "gate",
                 "acid splash", "lightning bolt", "blight", "cone of cold", "circle of death", "chain lightning",
                 "freezing sphere", "disintegrate", "fire storm", "sunburst", "mind spike", "blindness/deafness",
                 "hold monster",
                 "ice storm", "meteor swarm", "dimension door",
                 "stoneskin", "protection from energy", "blur", "greater invisibility", "enhance ability",
                 "magic weapon", "true strike",
                 "flaming sphere", "cloudkill", "insect plague", "incendiary cloud", "web", "grease", "sleet storm",
                 "stinking cloud",
                 "wall of fire", "sunbeam", "vampiric touch", "flame blade", "vitriolic sphere",
                 "sleep", "color spray", "hypnotic pattern", "fear", "slow", "banishment", "confusion",
                 "power word stun", "power word kill", "flesh to stone", "eyebite", "dominate person",
                 "dominate beast", "dominate monster", "charm monster",
                 "haste", "mirror image", "blink", "fire shield", "expeditious retreat", "finger of death",
                 "ice knife", "sorcerous burst",
                 "arcane hand",
                 "animate objects",
                 "polymorph",
                 "wall of stone",
                 "telekinesis", "reverse gravity", "levitate", "feather fall", "gust of wind", "earthquake",
                 "enlarge/reduce",
                 "mass suggestion", "phantasmal force", "prismatic spray",
                 "globe of invulnerability", "counterspell",
                 "delayed blast fireball", "time stop", "wish"],
    "warlock": ["eldritch blast", "prestidigitation", "minor illusion", "chill touch", "poison spray",
                "hex", "charm person", "hellish rebuke", "hideous laughter", "protection from evil and good",
                "detect magic", "speak with animals",
                "hold person", "invisibility", "misty step", "darkness", "ray of enfeeblement", "suggestion",
                "dispel magic", "fly",
                "mage hand", "comprehend languages", "illusory script", "unseen servant", "spider climb", "enthrall",
                "tongues", "major image", "gaseous form", "remove curse", "hallucinatory terrain", "dream",
                "planar binding", "scrying", "teleportation circle", "mislead", "true seeing", "etherealness",
                "plane shift", "demiplane", "astral projection", "gate",
                "blight", "circle of death", "mind spike", "hold monster",
                "dimension door",
                "foresight",
                "true strike",
                "vampiric touch",
                "hypnotic pattern", "fear", "bane", "banishment",
                "power word stun", "power word kill", "eyebite", "dominate monster", "charm monster",
                "mirror image", "expeditious retreat", "finger of death",
                "create undead",
                "true polymorph",
                "forcecage",
                "befuddlement", "weird",
                "magic circle", "counterspell",
                "imprisonment", "contact other plane", "glibness"],
    "bard": ["vicious mockery", "starry wisp", "dancing lights", "minor illusion", "mending", "prestidigitation",
             "dissonant whispers", "healing word", "hideous laughter", "faerie fire", "charm person", "command",
             "cure wounds", "detect magic", "heroism", "longstrider", "speak with animals", "thunderwave",
             "hold person", "invisibility", "shatter", "silence", "lesser restoration", "aid", "zone of truth",
             "suggestion",
             "dispel magic",
             "light", "mage hand", "message", "comprehend languages", "disguise self", "identify", "illusory script",
             "silent image", "unseen servant", "animal friendship", "animal messenger", "detect thoughts", "knock",
             "locate animals or plants", "locate object", "magic mouth", "see invisibility", "enthrall",
             "clairvoyance", "nondetection", "sending", "speak with dead", "speak with plants", "tongues",
             "tiny hut", "major image", "plant growth", "hallucinatory terrain", "locate creature", "awaken",
             "dream", "geas", "legend lore", "modify memory", "planar binding", "scrying", "seeming",
             "telepathic bond", "teleportation circle", "mislead", "find the path", "guards and wards",
             "programmed illusion", "true seeing", "etherealness", "magnificent mansion", "mirage arcane",
             "project image", "teleport", "antipathy/sympathy",
             "blindness/deafness", "hold monster", "mass cure wounds",
             "dimension door",
             "power word heal", "regenerate", "raise dead", "resurrection",
             "freedom of movement", "mind blank", "greater invisibility", "enhance ability", "foresight",
             "true strike",
             "stinking cloud",
             "heat metal", "arcane sword",
             "sleep", "color spray", "hypnotic pattern", "fear", "slow", "bane", "confusion",
             "power word stun", "power word kill", "eyebite", "phantasmal killer", "dominate person",
             "dominate monster", "charm monster", "irresistible dance",
             "mirror image", "greater restoration",
             "animate objects",
             "polymorph", "true polymorph",
             "prismatic wall", "forcecage",
             "feather fall", "enlarge/reduce",
             "bestow curse", "befuddlement", "calm emotions", "compulsion", "mass suggestion", "phantasmal force",
             "prismatic spray",
             "symbol", "glyph of warding", "heroes' feast", "glibness",
             "mass healing word"],
    "druid": ["druidcraft", "produce flame", "starry wisp", "guidance", "poison spray", "mending",
              "cure wounds", "faerie fire", "thunderwave", "healing word", "entangle", "goodberry", "fog cloud",
              "speak with animals", "detect magic", "longstrider", "charm person", "protection from evil and good",
              "hold person", "lesser restoration", "pass without trace", "aid",
              "dispel magic",
              "message", "elementalism", "create or destroy water", "detect poison and disease", "jump",
              "purify food and drink", "animal friendship", "animal messenger", "augury", "continual flame",
              "darkvision", "find traps", "locate animals or plants", "locate object",
              "daylight", "speak with plants", "water breathing", "water walk", "meld into stone", "plant growth",
              "divination", "hallucinatory terrain", "locate creature", "stone shape", "awaken",
              "commune with nature", "geas", "planar binding", "scrying", "tree stride", "find the path",
              "move earth", "transport via plants", "wind walk", "mirage arcane", "plane shift",
              "antipathy/sympathy", "control weather",
              "blight", "cone of cold", "fire storm", "sunburst", "mass cure wounds",
              "ice storm",
              "heal", "regenerate", "spare the dying", "revivify", "true resurrection", "reincarnate",
              "barkskin", "stoneskin", "protection from energy", "protection from poison", "freedom of movement",
              "enhance ability", "foresight",
              "shillelagh",
              "moonbeam", "call lightning", "flaming sphere", "insect plague", "incendiary cloud", "sleet storm",
              "wall of fire", "wall of thorns", "spike growth", "sunbeam", "heat metal", "flame blade",
              "confusion",
              "flesh to stone", "dominate beast", "charm monster",
              "fire shield", "resistance", "greater restoration", "ice knife",
              "conjure animals", "conjure woodland beings", "conjure minor elementals", "conjure elemental",
              "conjure fey",
              "giant insect",
              "polymorph", "shapechange", "animal shapes",
              "wall of stone", "wind wall",
              "reverse gravity", "gust of wind", "earthquake", "tsunami", "storm of vengeance", "control water",
              "enlarge/reduce",
              "contagion", "befuddlement",
              "antilife shell",
              "symbol", "heroes' feast"],
    "paladin": ["divine smite", "searing smite", "divine favor", "bless", "cure wounds", "heroism", "shield of faith", "protection from evil and good",
                "command", "detect magic",
                "aid", "lesser restoration", "zone of truth",
                "dispel magic",
                "detect evil and good", "detect poison and disease", "purify food and drink", "gentle repose",
                "locate object",
                "create food and water", "daylight", "remove curse", "locate creature", "geas",
                "shining smite",
                "revivify", "raise dead",
                "protection from poison", "death ward",
                "magic weapon",
                "banishment",
                "greater restoration",
                "find steed",
                "magic circle", "aura of life", "warding bond", "dispel evil and good",
                "prayer of healing"],
    "ranger": ["hunter's mark", "cure wounds", "entangle", "goodberry", "detect magic", "fog cloud",
               "speak with animals", "longstrider",
               "aid", "lesser restoration", "pass without trace", "silence",
               "alarm", "detect poison and disease", "jump", "animal friendship", "animal messenger", "darkvision",
               "find traps", "locate animals or plants", "locate object",
               "daylight", "nondetection", "speak with plants", "water breathing", "water walk", "meld into stone",
               "plant growth", "locate creature", "commune with nature", "tree stride",
               "ensnaring strike",
               "revivify",
               "barkskin", "stoneskin", "protection from energy", "protection from poison", "freedom of movement",
               "enhance ability",
               "magic weapon",
               "spike growth",
               "dominate beast",
               "greater restoration",
               "conjure animals", "conjure woodland beings",
               "wind wall",
               "gust of wind",
               "dispel magic"],
}


def find(name: str) -> str | None:
    q = " ".join(name.lower().replace("_", " ").split()).replace("’", "'")
    if q in SPELLS:
        return q
    hits = [s for s in SPELLS if s.startswith(q) or s.replace("'", "") == q.replace("'", "")]
    return hits[0] if len(hits) == 1 else None

"""What each class feature and species trait does, in plain words, for /features (SRD 5.2.1). Keyed by the name as
the class tables (classes.CLASSES "features") and species (origins.SPECIES "traits") give it, without a subclass
prefix ("Champion: Survivor" is "Survivor"). A note ends with the command that uses it, if there is one."""

from __future__ import annotations

NOTES = {
    # ── Shared by several classes ────────────────────────────────────────────
    "Spellcasting": "You cast spells, using spell slots that come back on a long rest. /spells lists yours, with "
                    "what each one does.",
    "Weapon Mastery": "You can use the special trick (mastery) of some weapons you're trained with. Yours are under "
                      "Weapon masteries below.",
    "Fighting Style": "A fighting technique you've trained in, taken as a feat. It's under Feats below.",
    "Extra Attack": "When you take the Attack action, you attack twice instead of once.",
    "Expertise": "Your proficiency bonus counts double for a few skills you're trained in (marked ◆ in /skills).",
    "Evasion": "When a DEX save would halve the damage, you take none if you succeed and half if you fail.",
    "Epic Boon": "An Epic Boon: a powerful extra feat of your choice.",
    "Ability Score Improvement": "Raise your ability scores (+2 to one, or +1 to two), or take a feat instead.",

    # ── Fighter ──────────────────────────────────────────────────────────────
    "Second Wind": "A bonus action to catch your breath and heal 1d10 + your fighter level. One use comes back on a "
                   "short rest, all of them on a long rest. (/features second wind)",
    "Action Surge": "Take one extra action on your turn (not to cast a spell). Comes back on a short or long rest. "
                    "(/features action surge)",
    "Action Surge (two uses)": "You can use Action Surge twice between rests, but only once a turn.",
    "Tactical Mind": "When you fail an ability check, spend a use of Second Wind to add 1d10 to it. If it still "
                     "fails, the use isn't spent.",
    "Tactical Shift": "When you use Second Wind, you can also move up to half your speed without opportunity "
                      "attacks.",
    "Indomitable": "Reroll a failed saving throw, adding your fighter level to it. Once per long rest (more uses "
                   "later).",
    "Tactical Master": "When you attack with a weapon, you can use Push, Sap or Slow in place of its own mastery.",
    "Two Extra Attacks": "The Attack action gives you three attacks.",
    "Studied Attacks": "When you miss a creature, you have Advantage on your next attack against it.",
    "Three Extra Attacks": "The Attack action gives you four attacks.",
    "Improved Critical, Remarkable Athlete": "Your weapon attacks are critical hits on a 19 or 20. You have "
                                             "Advantage on initiative and Athletics, and after a critical hit you "
                                             "can move half your speed without opportunity attacks.",
    "Additional Fighting Style": "You learn another fighting style feat.",
    "Heroic Warrior": "In a fight, you gain Heroic Inspiration at the start of each of your turns if you don't "
                      "have it.",
    "Superior Critical": "Your weapon attacks are critical hits on an 18, 19 or 20.",
    "Survivor": "Advantage on death saves. At the start of each turn, if you're Bloodied (half HP or less) but "
                "above 0, you heal 5 + your CON modifier.",

    # ── Ranger ───────────────────────────────────────────────────────────────
    "Favored Enemy": "Hunter's Mark is always prepared, and you can cast it a few times per long rest without a "
                     "spell slot.",
    "Deft Explorer": "Expertise in one skill you're trained in, and two more languages.",
    "Roving": "+10 feet speed (not in heavy armor), and you climb and swim at that speed.",
    "Tireless": "A few times per long rest, an action for temporary HP (1d8 + WIS). A short rest also lowers "
                "Exhaustion by 1.",
    "Relentless Hunter": "Taking damage can't break your concentration on Hunter's Mark.",
    "Nature's Veil": "A bonus action to turn invisible until the end of your next turn, a few times per long rest.",
    "Precise Hunter": "Advantage on attacks against the creature marked by your Hunter's Mark.",
    "Feral Senses": "You sense creatures within 30 feet without needing to see them (Blindsight).",
    "Foe Slayer": "Hunter's Mark's extra damage becomes a d10.",
    "Hunter's Lore, Hunter's Prey": "You know the resistances and weaknesses of the creature your Hunter's Mark is "
                                    "on. Hunter's Prey: once a turn, +1d8 against a creature that's already hurt "
                                    "(Colossus Slayer), or a free attack on a second creature beside the first "
                                    "(Horde Breaker).",
    "Defensive Tactics": "Opportunity attacks against you have Disadvantage (Escape the Horde), or after a creature "
                         "hits you, its other attacks this turn have Disadvantage (Multiattack Defense).",
    "Superior Hunter's Prey": "Once a turn, Hunter's Mark's extra damage can also hit another creature within 30 "
                              "feet of the one you damaged.",
    "Superior Hunter's Defense": "When you take damage, use your reaction to resist that damage type for the rest "
                                 "of the turn.",

    # ── Rogue ────────────────────────────────────────────────────────────────
    "Sneak Attack": "Once a turn, extra damage (d6s that grow with your level) when you hit with a finesse or "
                    "ranged weapon and you have Advantage, or an ally is beside the target.",
    "Thieves' Cant": "You know the secret language of thieves, and one more language.",
    "Cunning Action": "Dash, Disengage or Hide as a bonus action.",
    "Steady Aim": "A bonus action for Advantage on your next attack this turn, if you haven't moved; then you can't "
                  "move this turn. (/features steady aim)",
    "Cunning Strike": "When you Sneak Attack, give up some of its dice to poison the target, knock it Prone, or "
                      "slip away without opportunity attacks.",
    "Uncanny Dodge": "When an attacker you can see hits you, use your reaction to halve the damage.",
    "Reliable Talent": "On a check with a skill you're trained in, a d20 roll of 9 or lower counts as a 10.",
    "Improved Cunning Strike": "Use two Cunning Strike effects on one Sneak Attack.",
    "Devious Strikes": "New Cunning Strikes: Daze the target, Knock it Out, or blind it (Obscure).",
    "Slippery Mind": "You're trained in WIS and CHA saving throws.",
    "Elusive": "No attack roll has Advantage against you unless you're Incapacitated.",
    "Stroke of Luck": "Once per short or long rest, turn a failed d20 roll into a 20.",
    "Fast Hands, Second-Story Work": "A bonus action to pick a lock, disarm a trap, use Sleight of Hand or use an "
                                     "object. You climb at full speed and jump farther.",
    "Supreme Sneak": "A new Cunning Strike, Stealth Attack: attacking from hiding doesn't give you away if you end "
                     "your turn in cover.",
    "Use Magic Device": "Magic items are easier for you: more of them attuned, a chance to save charges, and you can "
                        "read any spell scroll.",
    "Thief's Reflexes": "In the first round of a fight you take two turns: one at your initiative, one 10 lower.",

    # ── Wizard ───────────────────────────────────────────────────────────────
    "Ritual Adept": "Cast any ritual spell in your spellbook as a ritual (10 minutes longer, no slot) without "
                    "preparing it.",
    "Arcane Recovery": "Once a day after a short rest, get back spell slots adding up to half your wizard level "
                       "(none of level 6 or higher).",
    "Scholar": "Expertise in one of Arcana, History, Investigation, Medicine, Nature or Religion.",
    "Memorize Spell": "After a short rest, swap one prepared spell for another in your spellbook.",
    "Spell Mastery": "Pick a level 1 and a level 2 spell: you can cast them at their lowest level without a slot.",
    "Signature Spells": "Two level 3 spells are always prepared, and each can be cast once per short rest without "
                        "a slot.",
    "Evocation Savant, Potent Cantrip": "Free evocation spells for your spellbook. Your damaging cantrips still deal "
                                        "half damage when the target saves or you miss.",
    "Sculpt Spells": "Your evocation spells can spare allies: those you choose take no damage.",
    "Empowered Evocation": "Add your INT modifier to one damage roll of your evocation spells.",
    "Overchannel": "Once per long rest, a level 1-5 damaging spell deals the most damage it can (doing it again "
                   "hurts you).",

    # ── Cleric ───────────────────────────────────────────────────────────────
    "Divine Order": "Your calling: Protector (heavy armor and martial weapons) or Thaumaturge (an extra cantrip, "
                    "and WIS added to Arcana and Religion).",
    "Channel Divinity: Divine Spark, Turn Undead": "Channel Divinity uses come back on a short rest. Divine Spark "
                                                   "heals someone or hurts a foe with radiant light (/features "
                                                   "spark and a name). Turn Undead makes nearby undead flee "
                                                   "(/features turn undead).",
    "Sear Undead": "Turn Undead also burns the undead it affects with radiant damage.",
    "Blessed Strikes": "Your weapon hits deal an extra 1d8 radiant once a turn (Divine Strike), or your cantrips add "
                       "WIS to their damage (Potent Spellcasting).",
    "Divine Intervention": "Once per long rest, call on your god to cast any cleric spell of level 5 or lower "
                           "without a slot.",
    "Improved Blessed Strikes": "Divine Strike becomes 2d8, or Potent Spellcasting also gives temporary HP.",
    "Greater Divine Intervention": "Divine Intervention can cast Wish.",
    "Disciple of Life, Preserve Life": "Your healing spells heal 2 + the spell's level more. Preserve Life: a "
                                       "Channel Divinity to share out healing among hurt creatures near you. "
                                       "(/features preserve life)",
    "Blessed Healer": "When a spell of yours heals someone else, you heal 2 + the spell's level too.",
    "Supreme Healing": "Your healing spells heal the most they can instead of rolling.",

    # ── Barbarian ────────────────────────────────────────────────────────────
    "Rage": "A bonus action to rage: extra damage on Strength attacks, half damage from weapons, and Advantage on "
            "STR checks and saves. No spells while raging. (/rage)",
    "barbarian:Unarmored Defense": "Without armor, your AC is 10 + DEX + CON (a shield still adds to it).",
    "Danger Sense": "Advantage on DEX saving throws unless you're Incapacitated.",
    "Reckless Attack": "Your first attack in a turn: Advantage on Strength attacks this turn, but attacks against "
                       "you have Advantage until your next turn. (/reckless)",
    "Primal Knowledge": "One more skill, and while raging you can use STR for Acrobatics, Intimidation, Perception, "
                        "Stealth and Survival.",
    "Fast Movement": "+10 feet speed when you're not in heavy armor.",
    "Feral Instinct": "Advantage on initiative rolls.",
    "Instinctive Pounce": "When you start a rage, you can move up to half your speed.",
    "Brutal Strike": "When you attack recklessly, give up Advantage on one attack: if it hits, +1d10 damage and you "
                     "push the target or slow it.",
    "Relentless Rage": "If you drop to 0 HP while raging, a CON save (DC 10, higher each time) keeps you up with "
                       "twice your barbarian level in HP.",
    "Improved Brutal Strike": "Brutal Strike gets more options, and later deals 2d10 and can use two of them.",
    "Persistent Rage": "Rolling initiative brings back all your Rage uses, and a rage lasts 10 minutes unless you "
                       "end it.",
    "Indomitable Might": "If a STR check or save totals less than your STR score, use the score instead.",
    "Primal Champion": "Your STR and CON go up by 4, to a maximum of 25.",
    "Frenzy": "While raging, after a Reckless Attack, your first hit each turn deals extra damage.",
    "Mindless Rage": "While raging you can't be Charmed or Frightened, and starting a rage ends both.",
    "Retaliation": "When a creature beside you damages you, use your reaction to attack it.",
    "Intimidating Presence": "Once per long rest, a bonus action to frighten the creatures you choose around you "
                             "(WIS save).",

    # ── Paladin ──────────────────────────────────────────────────────────────
    "Lay on Hands": "A pool of healing (5 × your paladin level, refilled by a long rest). A bonus action to heal "
                    "yourself or someone you touch, or spend 5 to cure poison. (/features lay on hands)",
    "Paladin's Smite": "Divine Smite is always prepared, and once per long rest you can cast it without a slot: "
                       "extra radiant damage after a melee hit. (/smite)",
    "Channel Divinity: Divine Sense": "Channel Divinity uses come back on a short rest. Divine Sense shows you any "
                                      "celestials, fiends and undead within 60 feet for 10 minutes. (/features "
                                      "divine sense)",
    "Faithful Steed": "Find Steed is always prepared, and once per long rest you can cast it without a slot.",
    "Aura of Protection": "You and allies within 10 feet add your CHA modifier to saving throws.",
    "Abjure Foes": "A Channel Divinity to frighten foes you choose (WIS save).",
    "Aura of Courage": "You and allies in your aura can't be Frightened.",
    "Radiant Strikes": "Your melee weapon and unarmed hits deal an extra 1d8 radiant.",
    "Restoring Touch": "Lay on Hands can also end Blinded, Charmed, Deafened, Frightened, Paralyzed or Stunned "
                       "(5 points each).",
    "Aura Expansion": "Your auras reach 30 feet instead of 10.",
    "Sacred Weapon, Oath Spells": "Sacred Weapon: a Channel Divinity to add your CHA modifier to attack rolls with "
                                  "your weapon for 10 minutes (/features sacred weapon). Oath Spells: some spells "
                                  "are always prepared for you.",
    "Aura of Devotion": "You and allies in your aura can't be Charmed.",
    "Smite of Protection": "When you cast Divine Smite, you and allies in your aura get half cover until your next "
                           "turn.",
    "Holy Nimbus": "Once per long rest, a bonus action to shine for 10 minutes: Advantage on saves against fiends "
                   "and undead, and radiant damage to enemies beside you.",

    # ── Sorcerer ─────────────────────────────────────────────────────────────
    "Innate Sorcery": "A bonus action to unleash your magic for 1 minute: +1 to your spell save DC and Advantage on "
                      "spell attacks. Twice per long rest. (/features innate sorcery)",
    "Font of Magic": "Sorcery points: turn them into spell slots, or slots into points. They also pay for "
                     "Metamagic.",
    "Metamagic": "Ways to twist your spells with sorcery points. Yours are under Metamagic below.",
    "Sorcerous Restoration": "Once per long rest, a short rest gives back sorcery points equal to half your "
                             "sorcerer level.",
    "Sorcery Incarnate": "With no Innate Sorcery left, spend 2 sorcery points to use it anyway; while it's on, a "
                         "spell can take two Metamagic options. (/features sorcery incarnate)",
    "Arcane Apotheosis": "While Innate Sorcery is on, one Metamagic option a turn costs no sorcery points.",
    "Draconic Resilience, Draconic Spells": "1 more HP per sorcerer level, and AC 10 + DEX + CHA without armor. "
                                            "Some dragon spells are always prepared.",
    "Elemental Affinity": "Resistance to your dragon's damage type, and CHA added to the damage of your spells of "
                          "that type.",
    "Dragon Wings": "Once per long rest, a bonus action to grow wings and fly (60 feet) for an hour.",
    "Dragon Companion": "Summon Dragon is always prepared, and once per long rest you can cast it without a slot.",

    # ── Bard ─────────────────────────────────────────────────────────────────
    "Bardic Inspiration": "A bonus action to give someone else a die to add to one failed d20 roll. Uses: your CHA "
                          "modifier, back on a long rest. (/features bardic inspiration and a name)",
    "Jack of All Trades": "Add half your proficiency bonus to checks with skills you're not trained in.",
    "Font of Inspiration": "Bardic Inspiration comes back on a short rest too, and you can spend a spell slot for "
                           "one more use.",
    "Countercharm": "When you or an ally fails a save against being Charmed or Frightened, use your reaction to "
                    "reroll it with Advantage. The app asks.",
    "Magical Secrets": "Your bard spells can come from the cleric, druid and wizard lists too.",
    "Superior Inspiration": "Rolling initiative with fewer than two Bardic Inspiration uses brings you up to two.",
    "Words of Creation": "Power Word Heal and Power Word Kill are always prepared, and each can hit a second "
                         "creature.",
    "Bonus Proficiencies, Cutting Words": "Three more skills. Cutting Words: when a creature hits you or damages "
                                          "you, use your reaction and a Bardic Inspiration die to cut its roll. "
                                          "The app asks.",
    "Magical Discoveries": "Two spells from the cleric, druid or wizard lists, always prepared.",
    "Peerless Skill": "When you fail an ability check, add a Bardic Inspiration die; it isn't spent if you still "
                      "fail.",

    # ── Monk ─────────────────────────────────────────────────────────────────
    "Martial Arts": "Unarmed strikes and monk weapons use DEX and your Martial Arts die, and you can make an "
                    "unarmed strike as a bonus action. (/features martial arts and a target)",
    "monk:Unarmored Defense": "Without armor or a shield, your AC is 10 + DEX + WIS.",
    "Monk's Focus (Flurry of Blows, Patient Defense, Step of the Wind)":
        "Focus Points (back on a short rest) power three tricks. Flurry of Blows: two unarmed strikes as a bonus "
        "action (/flurry). Patient Defense: Disengage free, or Dodge too for a point (/features patient defense). "
        "Step of the Wind: Dash free, or Disengage too for a point (/features step of the wind).",
    "Unarmored Movement": "Faster (+10 feet, more later) without armor or a shield.",
    "Uncanny Metabolism": "Once per long rest, rolling initiative brings back all your Focus Points and heals you "
                          "a little. The app does it for you.",
    "Deflect Attacks": "When an attack hits you for bludgeoning, piercing or slashing damage, use your reaction to cut the damage by 1d10 + DEX + monk level; "
                       "if that stops it all, spend a Focus Point to send it back. The app asks.",
    "Slow Fall": "Use your reaction to cut falling damage by 5 × your monk level.",
    "Stunning Strike": "Once a turn after a hit, spend a Focus Point to try to stun the target (CON save) until your "
                       "next turn. The app asks. (/features stunning strike readies it for your next hit)",
    "Empowered Strikes": "Your unarmed strikes can deal force damage instead.",
    "Acrobatic Movement": "Without armor or a shield, you can run up walls and across water on your turn.",
    "Heightened Focus": "Flurry of Blows strikes three times, Patient Defense gives temporary HP, and Step of the "
                        "Wind can carry an ally.",
    "Self-Restoration": "At the end of each turn, end Charmed, Frightened or Poisoned on yourself. Going without "
                        "food or water doesn't wear you down.",
    "Deflect Energy": "Deflect Attacks works against any damage, not only weapons.",
    "Disciplined Survivor": "Trained in every saving throw, and a Focus Point rerolls a failed one.",
    "Perfect Focus": "Rolling initiative with 3 Focus Points or fewer brings you up to 4.",
    "Superior Defense": "Spend 3 Focus Points to resist all damage but force for 1 minute.",
    "Body and Mind": "Your DEX and WIS go up by 4, to a maximum of 25.",
    "Open Hand Technique": "When a Flurry of Blows strike hits, you can also knock the target Prone, push it 15 "
                           "feet, or stop its reactions. The app asks.",
    "Wholeness of Body": "A bonus action to heal your Martial Arts die + WIS, a few times per long rest. (/features "
                         "wholeness of body)",
    "Fleet Step": "When you use any other bonus action, you can use Step of the Wind too.",
    "Quivering Palm": "Spend Focus Points to set a deadly shiver in a creature you hit; end it later for 10d12 "
                      "force damage (CON save for half).",

    # ── Warlock ──────────────────────────────────────────────────────────────
    "Eldritch Invocations": "Secrets your patron taught you. Yours are under Invocations below.",
    "Pact Magic": "Only a few spell slots, all at your highest level, but they come back on a short rest as well.",
    "Magical Cunning": "Once per long rest, a 1-minute rite to get back half your Pact Magic slots. (/features "
                       "magical cunning)",
    "Contact Patron": "Once per long rest, cast Contact Other Plane without a slot to ask your patron questions.",
    "Mystic Arcanum": "One very powerful spell you can cast once per long rest without a slot.",
    "Eldritch Master": "Magical Cunning brings back all your Pact Magic slots.",
    "Dark One's Blessing, Fiend Spells": "When you drop an enemy to 0 HP, gain temporary HP (CHA + warlock level). "
                                         "Some fiendish spells are always prepared.",
    "Dark One's Own Luck": "Add a d10 to a failed ability check or saving throw, a few times per long rest. The app "
                           "asks.",
    "Fiendish Resilience": "After each rest, pick a damage type (not force) you resist until you pick another.",
    "Hurl Through Hell": "Once per long rest, when you hit, send the target through the hells: 8d10 psychic damage "
                         "and it can't act (CHA save).",

    # ── Druid ────────────────────────────────────────────────────────────────
    "Druidic": "You know the secret language of druids, and Speak with Animals is always prepared.",
    "Primal Order": "Your calling: Magician (an extra cantrip, and WIS added to Arcana and Nature) or Warden "
                    "(medium armor and martial weapons).",
    "Wild Shape": "A bonus action to become a beast, keeping your own HP and gaining some temporary HP. One use "
                  "comes back on a short rest, all on a long rest. (/features wild shape and a beast; /features "
                  "wild shape end changes back)",
    "Wild Companion": "Spend a spell slot or a Wild Shape use to cast Find Familiar.",
    "Wild Resurgence": "With no Wild Shape left, a spell slot buys you a use (the app does it). Once per long rest, "
                       "turn a Wild Shape use into a level 1 slot.",
    "Elemental Fury": "Your cantrips add WIS to their damage (Potent Spellcasting), or your weapon hits deal an "
                      "extra 1d8 cold, fire, lightning or thunder (Primal Strike).",
    "Improved Elemental Fury": "Potent Spellcasting's cantrips reach farther, or Primal Strike becomes 2d8.",
    "Beast Spells": "You can cast spells in Wild Shape.",
    "Archdruid": "Rolling initiative with no Wild Shape left gives you one back, and you can turn Wild Shape uses "
                 "into spell slots.",
    "Circle of the Land Spells, Land's Aid": "Spells for your land are always prepared (/land changes it). Land's "
                                             "Aid: a Wild Shape use for thorny flowers that hurt enemies (CON save) "
                                             "and heal one creature. (/features land's aid)",
    "Natural Recovery": "Once per long rest, a short rest gives back spell slots adding up to half your druid "
                        "level. The app asks.",
    "Nature's Ward": "You can't be Poisoned, and you resist one damage type that fits your land.",
    "Nature's Sanctuary": "A Wild Shape use to raise spectral trees that give you and allies half cover.",

    # ── Species traits ───────────────────────────────────────────────────────
    "Draconic Ancestry": "Your dragon ancestor: it sets your Breath Weapon's and Damage Resistance's type.",
    "Breath Weapon": "Breathe your ancestry's damage in a cone or line (DEX save for half), in place of an attack. "
                     "(/features breath)",
    "Damage Resistance": "You take half damage of your ancestry's type.",
    "Darkvision": "You see in the dark up to 60 feet, as if it were dim light (in shades of gray).",
    "Darkvision 120 ft.": "You see in the dark up to 120 feet, as if it were dim light (in shades of gray).",
    "Draconic Flight (level 5)": "From level 5, once per long rest, a bonus action to grow wings and fly for 10 "
                                 "minutes.",
    "Dwarven Resilience": "Half damage from poison, and Advantage on saves against being Poisoned.",
    "Dwarven Toughness": "1 more max HP for every level you have.",
    "Stonecunning": "A bonus action to sense hidden passages in stone within 60 feet for 10 minutes, a few times "
                    "per long rest.",
    "Elven Lineage": "Magic from your elf lineage: a cantrip now, and spells at levels 3 and 5 you can cast once "
                     "per long rest free.",
    "Fey Ancestry": "Advantage on saves against being Charmed.",
    "Keen Senses": "Trained in Insight, Perception or Survival.",
    "Trance": "You don't sleep: 4 hours of quiet trance is your long rest.",
    "Gnomish Cunning": "Advantage on INT, WIS and CHA saving throws.",
    "Gnomish Lineage": "Magic from your gnome lineage: a cantrip or two, and a spell you can cast free now and then.",
    "Giant Ancestry": "A gift from your giant ancestors, a few times per long rest. Cloud's Jaunt teleports you 30 "
                      "feet as a bonus action (/features jaunt).",
    "Large Form (level 5)": "From level 5, once per long rest, a bonus action to grow Large for 10 minutes "
                            "(/features large form; /features large form end changes you back): Advantage on "
                            "Strength checks and +10 feet speed, and grabs or shoves meant for smaller creatures "
                            "don't work on you.",
    "Powerful Build": "Advantage on checks to break free of a grapple, and you carry like someone a size bigger.",
    "Brave": "Advantage on saves against being Frightened.",
    "Halfling Nimbleness": "You can move through the space of any creature bigger than you.",
    "Luck": "When you roll a 1 on a d20, you can reroll it (and must use the new roll).",
    "Naturally Stealthy": "You can hide behind a creature bigger than you.",
    "Resourceful": "You gain Heroic Inspiration whenever you finish a long rest.",
    "Skillful": "Trained in one extra skill.",
    "Versatile": "An extra origin feat. It's under Feats below.",
    "Adrenaline Rush": "A bonus action to Dash and gain temporary HP equal to your proficiency bonus, a few times "
                       "per rest. (/features adrenaline rush)",
    "Relentless Endurance": "Once per long rest, when you'd drop to 0 HP, you drop to 1 instead.",
    "Fiendish Legacy": "Magic from your fiendish legacy: a damage resistance, a cantrip, and spells at levels 3 and "
                       "5 you can cast once per long rest free.",
    "Otherworldly Presence": "You know the Thaumaturgy cantrip.",
}

# Which feature or trait each limited use belongs to (character.RESOURCE_NAMES), so /features shows the uses beside
# it. A resource left out here (a free species spell, Magic Initiate) gets its own line.
RESOURCE_OF = {
    "second wind": "Second Wind", "action surge": "Action Surge", "rage": "Rage", "lay on hands": "Lay on Hands",
    "divine smite (free)": "Paladin's Smite", "sorcery points": "Font of Magic", "innate sorcery": "Innate Sorcery",
    "sorcerous restoration": "Sorcerous Restoration", "wild shape": "Wild Shape",
    "natural recovery": "Natural Recovery", "focus points": "Monk's Focus", "uncanny metabolism": "Uncanny Metabolism",
    "wholeness of body": "Wholeness of Body", "magical cunning": "Magical Cunning",
    "dark one's own luck": "Dark One's Own Luck", "favored enemy": "Favored Enemy",
    "channel divinity": "Channel Divinity", "arcane recovery": "Arcane Recovery",
    "bardic inspiration": "Bardic Inspiration", "relentless endurance": "Relentless Endurance",
    "adrenaline rush": "Adrenaline Rush", "breath weapon": "Breath Weapon", "giant ancestry": "Giant Ancestry",
}


def split(raw: str) -> tuple[str, str]:
    """("Champion", "Survivor") for "Champion: Survivor"; ("", name) for a class feature. "Channel Divinity: ..."
    is the class's own, so it's kept whole."""
    head, sep, rest = raw.partition(": ")
    if sep and head != "Channel Divinity":
        return head, rest
    return "", raw


def note(cls: str, name: str) -> str:
    """What a feature or trait does, or "" if there's no note for it."""
    if name.startswith("Mystic Arcanum"):
        name = "Mystic Arcanum"
    return NOTES.get(f"{cls}:{name}") or NOTES.get(name, "")

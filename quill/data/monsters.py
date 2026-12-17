"""Monster stat blocks (2024 fifth edition rules, SRD 5.2.1, CC BY 4.0).

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1")
by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1
is licensed under the Creative Commons Attribution 4.0 International License.

The GM picks monsters by key. The app owns their numbers, so Claude never has to
invent or remember stats.

Attack fields:
  ranged    the attack only works at range (bows, crossbows)
  thrown    "Melee or Ranged": works up close and at range
  extra     extra damage on a hit, [(dice, type)]
  adv_extra extra dice of the same type when the attack roll had advantage
  on_hit    what a hit does besides damage:
              {"condition": "prone"}                    the condition, until it ends the usual way
              {"condition": "poisoned", "rounds": 1}    until the end of your next turn
              {"save": "CON", "dc": 10, "condition": "paralyzed", "rounds": 1, "unless": "elf"}
                                                        a save or the condition ("unless": a species it can't affect)
              {"grapple": escape DC, "restrains": True} grabbed, and also restrained while held (a crocodile)
              {"push": True} / {"pull": True}           out of its reach / right up to it
              "max_size": "medium"                      only on a target that size or smaller (not a druid
                                                        who has become a brown bear)
  charge    {"extra": dice, "type": damage type} or {}: if it rushed in this turn, the hit knocks you prone
            (and does the extra damage)
  adv_vs_grappled  advantage against a target this monster is grappling
  recharge  once used, it's back only on a d6 roll of this or more at the start of the monster's turn

sequence: a Multiattack's attacks in order, when it names them ("one Bite attack and one Claw attack").
fly: flying speed in feet. A flyer that isn't within reach is up in the air: the hero can't walk up to it (only
     the Fly spell gets them there), and knocked prone or held still it falls, unless it can "hover".
specials with "damage": an area blast like a breath weapon ("area": "15-foot cone"): the hero saves for half
     (with Evasion, none on a success). Under 30 feet, the monster comes into reach to use it.
"instead" on an attack: it makes that one attack in place of its whole Multiattack (a ghoul's paralysing Claw),
     only when its effect would land. specials with "replaces": n take the place of n of its attacks (a lion's
     Roar, a wight's Life Drain with "drain": max HP lost until a long rest, a dragon's "push" breath, made after
     its attacks), used when they'd do something; "reach" in feet (an "area" sets its own).
More on a hit: "off_balance" (the hero's next attack before the end of their next turn has disadvantage),
     "marked" (the next attack on the hero has advantage, until the monster's next turn), "worse" (see below:
     a cockatrice's stone). On an attack:
     "bloodied_damage" (its damage against a Bloodied hero), "not_vs_grappled" (a Tail that can't hit the one held
     in its jaws). A "charge" can also have "damage" (in place of the usual), "prone": False, and "then" (another
     attack it makes after the charging hit: an allosaurus pounces, then bites).
specials with "instead": its whole action in place of its attacks; with "also": used every turn after its
     attacks. Either can have "grapple" (escape DC: it grabs on a failed save), "max_size", "needs_grappled" (only
     on the one it holds), "repeat" (the hero saves again at the end of each turn), "with" (a second condition
     that lasts as long as the first: a chuul's poison paralyses), and "worse" ({"condition", "rounds" or
     "minutes", "repeat", "wakes"}: what a second failed save at the end of the hero's next turn turns it into;
     "wakes": damage ends it, like sleep). The cockatrice's on-hit "worse" works the same way.
"swallow" on an "instead" special: it swallows the hero it's holding ({"acid": dice at the end of each of its
     turns; "disgorge": a frog spits them out after its next turn, prone}). A toad's acid burns at the end of
     the turn it swallows too. On an attack, "reach" in feet (a roper's 60-foot Tentacle reaches from out of
     reach), damage "0" for one that only grabs, and on_hit "holds": a condition that lasts while it holds you
     (a roper's poison), with "pull": the grab reels you in. A roper's tentacle can't be hacked off.
More "instead" specials: "invisible" (a sprite casts Invisibility on itself: until it attacks, attacks on it
     have disadvantage and its own advantage); "once" (once a fight); "lure" (a harpy's Luring Song: charmed and
     incapacitated, the hero walks toward it at the end of each of their turns, and it ends when the harpy does;
     not on a druid in a beast's shape). On_hit "its_turn": the condition lasts until the start of its next turn.
     Not modelled: the song breaking when the harpy loses Concentration, or the hero's extra saves when something
     else hurts them.
Spellcasters (stage 9): a spell is a special with "spell": True ("casts"), "uses" (times a fight; none: at
     will, and an at-will damage spell only when the hero is out of reach of its claws), "reach" (its range).
     "half": an area spell, a save for half (and "push" on a failed save); "auto": every dart hits (Magic Missile);
     "concentration": it keeps the spell going, and the hero's condition ends if it loses its focus (a CON save
     when it's hurt: DC 10 or half the damage), dies, or casts another; "humanoid": not on a druid in a beast's
     shape; "half_on_save" and "sting" (Phantasmal Killer: half on a save, and the damage again on each failed
     repeat save); "unless": a species it doesn't work on. "bonus" with "teleport": Misty Step, out of reach when
     the hero is in reach. "reaction" with "shield" (+5 AC against a hit, and Magic Missile does nothing) and
     "counterspell" (the hero's levelled spell: a CON save against "dc" or it fizzles, slot kept), sharing "uses".
     On_hit "its_turn": "end": until the end of its next turn. "wakes": the condition ends if the hero is hurt
     (Sleep, Hypnotic Pattern), and it holds off its attacks until it takes hold. "vines": the hero breaks free
     of Entangle with /escape. "both" with "with": two separate conditions (a lamia's charm and
     poison), not one that lasts as long as the other. "sight": not on a blinded hero. "hp_limit": a Nightmare
     puts a hero with that many HP or fewer to sleep and hurts anyone else. "holds" on a grapple: a condition
     while it holds you (a couatl's coils). On_hit
     "minutes" and "until_dies" (an incubus's curse). "regenerates": HP back at the start of each of its turns.
     "zone": a spell that lingers while it concentrates: "aura" (Spirit Guardians: it burns the hero within 15
     feet when it comes close, when they come close, and when they end their turn there) or "beam" (Moonbeam:
     it burns where the hero stands at the end of each of their turns; moving steps out of it, and the caster
     spends its action moving it back), a save for half, once a turn. Bonus actions: "weapon" (Spiritual Weapon:
     a melee spell attack when cast and each later turn, while it concentrates) and "heal" (Healing Word, for
     the most hurt of its side that's Bloodied). Command makes the hero grovel on their next turn: prone, and
     that turn is lost. A caster doesn't start a new concentration spell while it keeps one going. Bless,
     Sanctuary, Dispel Magic and Lesser Restoration (a priest's Divine Aid) are the GM's.
     Legendary monsters (stage 10): "legendary": {"uses": N, "actions": [...]}, one action right after each
     other creature's turn (the hero's, a companion's, another monster's), while it can act, its uses back at
     the start of its own turn. An action is an attack ("attack": the name of one of its attacks; "move": the
     feet it moves first, so it can strike from far only if that's at least the far gap) or a shield
     ("temp_hp" dice of temporary HP, which last until they're used up, and "ac" more AC until the end of its
     next turn or its death, on the most hurt Bloodied one of its side, or else itself; once between its turns).
     "legendary_resistance": N failed saves it turns into successes in a fight. "others" on a "heal": never itself
     (a unicorn's Blessing). A unicorn's other spells (Calm Emotions, Dispel Evil and Good, Pass without Trace,
     Word of Recall) are the GM's.
     Water (stage 11): "swim" (its swimming speed: underwater it swims at that speed and fights freely; with
     none it swims at half its speed, and a swing that isn't a stab drags), "water_only" (it can breathe only
     underwater: it can't fight on land). "blood frenzy": Advantage on attacks against someone missing some HP
     (sharks, piranhas, sahuagin). "ink" on a reaction (an octopus's Ink Cloud, once: "near" when the hero ends
     their turn beside it, "hurt" when it takes damage; underwater only): it lets go, jets out of reach and is
     unseen until it attacks. "swim_charge" on a bonus action (a sahuagin's Aquatic Charge): underwater, it
     swims straight in from afar. "aura" (a sea hag's Vile Appearance): a save at the start of each of the hero's
     turns ("types": beast or humanoid; "sight": not while blinded), or "condition" until the start of their next
     turn; a success and they're used to it. "needs_condition" (a Death Glare only on someone frightened) and
     "drops" (worn down to that many HP or fewer, a failed save drops them to 0 instead of the damage). "drowns"
     on a grab (a water elemental's Whelm): the hero can't breathe while held and takes that damage at the start
     of each of its turns. "freeze"
     trait: cold damage takes 20 feet off its speed until the end of its next turn. An "instead" special can have
     a "recharge". Left to the GM: the merfolk spear's slowing, a
     sahuagin's Shark Telepathy, a sea hag's Coven Magic and Illusory Appearance, pulling someone out of Whelm.
     Swarms (stage 12): the "swarm" trait (it can't regain HP or gain temporary HP: no Healing Word or
     Shimmering Shield for it), and "weak_damage" on an attack (its damage once the swarm itself is Bloodied:
     fewer of them left to bite). Swarms resist bludgeoning, piercing and slashing and shrug off most conditions.
     "its_turn" on a special: the condition lasts until the start of its next turn (a raven swarm's
     Cacophony: deafened, and "rattled" with it, Disadvantage on attacks and checks).
     The rest (stage 13): "parry" on a reaction (+2 AC against one melee hit, not a natural 20: a noble, a
     knight); "bloodied fury" / "bloodied frenzy" traits (Advantage on attacks while it's Bloodied); "attach" on a
     hit (a stirge latches on: it drinks that much necrotic at the start of each of its turns instead of
     attacking, until the hero pulls it off with an action, /escape); "by5" on a save (failed by 5 or more:
     {"rounds": it lasts longer, "with": a condition that comes with it, unconscious, ended by damage}); a
     "reeking" hero (a dretch's Fetid Cloud) has an action or a bonus action, not both, and no reactions. Left
     to the GM: a blink dog's Teleport, a commoner's Training, a cat's or rat's climbing, a lemure's return in the
     Nine Hells. A stirge latches on to the hero only (on a companion it just bites), and /escape breaks a grapple
     before it pulls off a stirge. A charge can have "max_size" (a boar's: only a Medium or smaller target).
     "death_burst" (a mephit, a magmin: it explodes when it dies, a save for half if the hero is beside it);
     "blurred form" trait (attacks on it have Disadvantage unless it's Incapacitated); "steam" on a breath (water
     doesn't dampen it); "its_turn": "end" on a special (until the end of its next turn); "afar" (used only when
     the hero is out of reach: a satyr's Mockery); on_hit "burning" (the hero catches fire: 1d4 fire at the start
     of each of their turns, until they drop and roll with /escape, or the fight ends); the "regrows" trait (a
     troll: acid or fire stops its Regeneration for a turn, and at 0 HP it isn't dead: it rises on its turn
     unless burned first, and acid or fire on it then finishes it); on_hit "disease" (a death dog: poisoned with
     no end, a CON save at each long rest to shake it off, and while sick the max HP lost doesn't come back;
     bitten and failing again, max HP drops by that roll). Left to the GM: a steam mephit's breath slowing,
     a dust mephit's Sleep on more than one, an ice mephit's Fog Cloud, a magmin's light, a satyr's Mockery
     target needing to hear it, a troll limb turning into a troll.
     Gear that rots (a gray ooze, a rust monster): on_hit "corrode": "armor" (−1 to the AC of nonmagical armor,
     gone at AC 10), the "corrosive form" trait (a nonmagical melee weapon that hits it: −1 to hit, gone at −5),
     an "also" special with "corrode" and "times" (Antennae: a DEX save or a nonmagical metal piece rusts, armor
     first, then the melee weapon the hero fights with, then any other they carry), and a reaction with
     "antennae" (when the hero hits it). Mending mends one piece. On_hit "attach" as {"dc": escape DC, "covers":
     True} (a darkmantle: it clings on, with Advantage on its attacks, until the hero passes a Strength
     (Athletics) check with their action, /escape; if it had Advantage on the hit, it covers a Medium or smaller
     hero's head: blinded, and holding their breath). On_hit "sap_str" (a shadow: Strength lost; at 0 the hero
     dies; the game gives it back after a long rest). Left to the GM: a darkmantle's Darkness Aura, a darkmantle
     or stirge attacking only the one it clings to, a shadow's Shadow Stealth and Sunlight Weakness and the
     shadow rising from its victim, a gray ooze eating ammunition, a rust monster's Iron Scent and Destroy
     Metal.
     On_hit "drain" on an attack (a specter's Life Drain: max HP down by the damage taken, until a long rest).
     A reaction with "ingenuity" (a sphinx of wonder's Burst of Ingenuity: +2 to its own failed save when that's
     enough). A spy's Cunning Action is "nimble escape". Left to the GM: an imp's or quasit's Shape-Shift, a
     sphinx helping others' rolls, a specter's Incorporeal Movement and Sunlight Sensitivity, a spy's climbing.
     CR 2: the "fire aura" trait (an azer: 1d10 fire to the hero beside it at the end of its turns, unless it
     can't act); "bloodied frenzy" also gives Advantage on its saves; a bonus action with "trample" (a centaur's
     Trampling Charge: it runs at the hero, a save or the damage and prone; "max_size": not past bigger heroes);
     a "web" with its own "vulnerable" and "immune" damage types; "near" on an "aura" (a ghast's
     Stench: only beside it); "one" on an attack (it swaps one of its Multiattack's attacks for this, first,
     when worth it) and on_hit "curse" (a wererat's Bite: a save or cursed with lycanthropy, which the GM plays
     out if the hero drops to 0; a save made, and that wererat's curse can't take them this fight). Left to the
     GM: an azer's light, an ettercap's Reel and Web Walker, climbing, a wererat's Shape-Shift (its Bite is
     always there), Medium-or-Small sizes.
     Also CR 2: the "damage transfer" trait (a rug of smothering: while it holds the hero, it takes half the damage
     and they take the same); on_hit "more" (more conditions that last while it holds you) and "smother" (that
     damage at the start of each of the hero's turns while held, and they can't breathe); "engulf" on a
     "swallow" (a gelatinous cube: a save for half, or inside it, restrained and not breathing; /escape is a
     Strength (Athletics) check against that DC, an action); "gibber" on an "aura" (a gibbering mouther: a save
     each turn, and a failure rolls a d8: the turn is lost, or the hero lashes out at whoever's beside them);
     on_hit "absorbs" (dropped to 0 HP by it, the hero dies); "grappled_damage" (a mimic's Bite: more damage on
     the one it holds); on_hit "sticky" (escape checks have Disadvantage); the "split" trait (an ochre jelly:
     Bloodied, or hit by lightning or slashing, while Large or Medium with 10+ HP, it splits in two, a size
     smaller, sharing its HP; the new one gives no XP); a bonus action "consume" (a will-o'-wisp: on a hero
     beside it at 0 HP, a CON save or they die, and it regains that many HP). Left to the GM: a cube's
     transparency, pulling someone out of a cube, an engulfed hero's spells with spoken words, a mouther's
     difficult ground and its random wander (the hero stays where they are), a mimic's object form, a jelly's
     squeezing and climbing, a wisp's light and moving through things. Only the hero can be absorbed or
     consumed.
     CR 3: a bonus action with "grapple" (a bugbear stalker's Quick Grapple: a save or held, not on someone held
     already); "first_round" on an attack (a doppelganger's Slam: Advantage in the first round of a fight); an
     "also" special can recharge and need "sight" (a doppelganger's Unsettling Visage, after its Slams); the
     "aura of authority" trait (a hobgoblin captain: it and its side at the same range from the hero have
     Advantage on attacks and saves while it can act); on_hit "stabilizes" (a phase spider's or vampire
     familiar's poison: dropped to 0 HP by it, the hero is stable but poisoned and paralysed for an hour). A
     werewolf's curse works like a wererat's. Left to the GM: Read Thoughts and Shape-Shift, a bugbear's Abduct,
     a nightmare's rider and Ethereal Stride, a phase spider's Ethereal Jaunt and climbing, a vampire familiar's
     Deathless Agility and its master, a werewolf's wolf form (its Bite and Longbow are always there).
     Also CR 3: a basilisk's Petrifying Gaze is a bonus action with "worse" (restrained, then petrified for
     good);
     on_hit "no_heal" (a bearded devil's Beard: no healing while that poison lasts); on_hit "wound" (its
     Infernal Glaive: a save or an infernal wound, which bleeds that much at the start of each of the hero's
     turns for a minute, until healing magic or a DC 12 Medicine check, an action, closes it); on_hit "rot" (a
     mummy's curse: no healing, and each long rest takes 3d6 off max HP until Remove Curse) with "absorbs":
     "dust"; "shrug" on an "also" (a mummy's Dreadful Glare: a save made, and that mummy's glare can't touch
     them again; not on someone it can't see). Left to the GM: a basilisk's own reflection, the 24 hours of a
     mummy's rot (here: each long rest), a companion stanching a wound (a held hero's /escape breaks the hold
     first).
     CR 4: the "acid body" trait (a black pudding: a melee hit on it costs the hero 1d8 acid) and "split" (as an
     ochre jelly); a "late" bonus action (after its attacks: an elephant's Trample, with "needs_condition":
     prone); "shrug" on an "instead" (a ghost's Horrific Visage); "either" on "also" specials (a succubus: Charm
     or Draining Kiss, the first that works), "needs_condition" there means given by this monster (its own
     charm), "hurt_save" (Dominate Person: a save again each time the hero is hurt) and "save_adv" (Advantage on
     the save: Dominate Person in a fight). A wereboar's and a
     weretiger's curse work like a wererat's. Left to the GM: what a Dominated hero is made to do, a ghost's
     Possession and Etherealness, a succubus's shape and Incubus Form, a weretiger's Prowl, the forms, puddings
     eating through doors.
     CR 5: "aura_dice" and "aura_burns" with the "fire aura" trait (a salamander's 2d6; a fire elemental sets the
     hero alight); "extra" damage on a special ([(dice, type)]: a salamander's Constrict burns too); the
     "loathsome limbs" trait (a troll: Bloodied and 15+ slashing in a turn, a Troll Limb drops off and fights on,
     4 a day, −2 to its attacks and saves per limb until it regains HP); "sees" on a special (only on a hero it
     can see: not an invisible one) and "cond_max_size" (the damage lands on anyone, the condition only on a
     hero that size or smaller: a gladiator's Shield Bash). A fire elemental's or salamander's aura burns even
     when it can't act (an azer's doesn't). Left to the GM: an air elemental's Air
     Form, a fire elemental's Fire Form, light and Water Susceptibility, an earth elemental's or xorn's burrowing,
     a xorn's Treasure Sense and Charge, a troll's Charge, a half-dragon's Leap and other Draconic Origins (fire
     here), a wraith's Create Specter and Sunlight Sensitivity.
     Also CR 5: the "barbed hide" trait (a barbed devil: 1d10 piercing to the one it holds, at the start of its
     turns); "aversion to fire" (a flesh golem: fire gives it Disadvantage on its attacks until the end of its
     next turn) and "lightning absorption" (lightning heals it: a flesh golem, a shambling mound); "more" and
     "shocks" on a grabbing special (a shambling mound's Engulf: blinded too, and 3d6 lightning at the start of
     each of the hero's turns); "needs_held" on an "also" (a vampire spawn's Bite: only on someone grappled,
     restrained or unable to act), a "drain" that names a damage type (only that part lowers max HP) and
     "heals" (it regains as much); on_hit "sick" (an otyugh's bite: poisoned with no save, and at each long rest
     a save ends it or max HP drops by the "drain" dice). Left to the GM: a barbed devil's Diabolical
     Restoration, a flesh golem's Berserk (it attacks the nearest creature), a vampire spawn's weaknesses and
     Deathless Agility, a werebear's Shape-Shift, a bulette's Leap and burrowing, a Deadly Leap's push on a
     success, an otyugh grabbing two at once, a shambling mound's swimming and dragging. "first" with "one" on
     an attack: always its first attack, against a companion too (a barbed devil's Claws, then its Tail). Curing
     the poison (Lesser Restoration, Lay on Hands) ends a sickness and gives back the max HP it took; a long rest
     gives back other lost max HP even while sick.
     CR 6: the "invisibility" trait (an invisible stalker: always invisible, attacking doesn't end it); "pounds" on
     a grabbing special (its Vortex: that much thunder at the start of each of its turns, and no spells while held,
     the wind stealing the words); "or_ranged" (a medusa: its Multiattack's named attacks up close, any attacks
     from afar: three Poison Rays); "then_adv" on an attack (a pirate captain's Rapier: a hit gives Advantage on
     its next attack this turn, on anyone); "riposte" on a parry reaction (when the parry makes the hero miss, it
     strikes back with that attack); "festers" on a special (a vrock's Spores: while poisoned, that much poison at
     the start of each of the hero's turns). Left to the GM: a drider's Darkness and Faerie Fire, Web Walker,
     climbing and Sunlight Sensitivity; Air Form; a medusa seeing its reflection; holy water on spores; a vrock's Demonic
     Restoration; a brass dragon's burrowing; someone waking a sleeper beside them; a drider's webs lingering
     (here one passed save ends them) and burning.
     CR 7: "deflect" on a reaction (a stone giant's Deflect Missile, Recharge 5–6: that much off a hero's ranged
     weapon hit, and if that stops it all, the force flung back, a DEX save against "dc" or as much force).
     "afar" on an "instead" with damage (a giant ape's Boulder Toss: only when the hero is out of its fists'
     reach). Left to the GM: a shield guardian's amulet (Bound, Spell Storing, Protection), a giant ape's Leap
     and climbing, a copper dragon's climbing.
     CR 8: the "evasion" trait (an assassin: on a DEX save for half, none if it succeeds and half if it fails);
     "pull" on a special (a chain devil's Conjure Infernal Chain: a failed save drags a hero that size or smaller
     up to it); "gaze" on an "aura" (its Unnerving Gaze: its reaction, on a hero it can see); on_hit "attach" with
     "blinds" (a cloaker wraps round the hero: blinded, and with "damage transfer" it takes half of any damage and
     they take the same, until they pull it off with /escape); "images" on a bonus action (its Phantasms: Mirror
     Image, a d6 for each copy on each hit, and a 3 or higher hits a copy instead); "war_cry" on a bonus action (a
     frost giant: temporary HP and Advantage on attacks until its next turn, for itself or a friend); on_hit
     condition "chilled" (its Great Bow: 10 feet off the hero's speed, so they Dash to get into or out of reach,
     as when slowed); the "multiple heads" trait (a hydra: its Multiattack is its heads, 25 damage in a turn kills
     one, two grow back at the end of its turn with 20 HP unless it took fire, and each head beyond one gives it
     another opportunity attack). Left to the GM: an assassin hiding, the devils' and the hezrou's Restoration, a
     hezrou's Leap, a cloaker's Light Sensitivity and its images ending in bright light, a hydra holding its
     breath, a chain devil's second chain on someone else.
     CR 9: the "acid absorption" trait (a clay golem: acid heals it, as lightning does a flesh golem); on_hit
     "drain" naming a damage type (its Slam: only the acid lowers max HP); "hasten" on a bonus action (its Hasten,
     Recharge 5–6: a Dash and a Disengage, and one more Slam this turn); "bloodied" on a Misty Step (a cloud giant
     steps out of reach only once it's hurt); "instead" on a ranged attack (a treant's Hail of Bark: its whole
     action, only when it can't get to the hero); "no_save" (Power Word Stun: no save to resist, a save at the
     end of each turn to shake it off, "hp_limit" 150); "either" also-specials as a glabrezu's Pummel (on the one
     it holds) or its Power Word Stun. Left to the GM: a clay golem's Berserk, a cloud giant's Fog Cloud and other
     spells, a glabrezu's Confusion, Darkness, Dispel Magic and Fly, a treant's Animate Trees and Siege Monster,
     a blue dragon's burrowing.
     CR 10: the "mucus cloud" trait (an aboleth underwater: at the end of its turn a CON save against "mucus_dc",
     or the hero beside it is cursed, slimy: they breathe water and can't regain HP out of it); "until_dies" on a
     special (its Dominate Mind: charmed until it dies), "adv": 0 on a "hurt_save" (no Advantage on that save);
     "or_charmed" with "needs_grappled" (its Consume Memories: on one it holds or has charmed); a legendary action
     with "special" and "heal" (its Psychic Drain: that special, then HP back); "heal" on an "instead" special (a
     guardian naga's Cure Wounds: its action, on itself once Bloodied); "extra" on an area spell (its Flame
     Strike: fire and radiant); condition "sluggish" (a stone golem's Slow: speed halved, −2 AC and DEX saves, an
     action or a bonus action, one attack, no reactions); "weak" on a Weakening Breath (the die it takes off: a
     young gold dragon's 1d6). Left to the GM: an aboleth's Eldritch Restoration, Probing Telepathy, what a
     Dominated hero is made to do and the slimy curse's acid out of water; a deva's Shapechange, Commune, Raise
     Dead, Lesser Restoration and Remove Curse (its Divine Aid here is Cure Wounds); a guardian naga's other
     spells, Celestial Restoration and climbing; Slow's spell failure; a stone golem's Immutable Form; a red dragon's
     climbing; a gold dragon's swimming.
     CR 11: a "swallow" on a "late" bonus action with a "save" (a behir's or remorhaz's Swallow, after its
     attacks: the save or it swallows the hero it holds), "start" (its acid, and a remorhaz's "fire", burns at
     the start of each of its turns, and then it can fight the hero's friends) and "regurgitate" (30 or more
     damage from inside in one of the hero's turns: a CON save against that DC or it throws them up, prone);
     "aura_name" with the "fire aura" trait (a remorhaz's Heat Aura, not on someone inside it); "wound" and
     "medicine" on a special (a horned devil's Infernal Tail: an infernal wound of that much, and the Medicine
     DC to close it); "moves" on a concentration special (a djinni's Create Whirlwind: a save doesn't end
     it, and with the hero free, it moves the whirlwind back onto them at the start of its turn, then attacks)
     with "festers" and "fester_type" (6d6 thunder at the start of each of the hero's turns while it holds
     them); "afar" on a spell that has uses (an efreeti's Wall of Fire,
     only when the hero is out of reach); "swoop" on a bonus action (a roc's Swoop: it flies that many feet up
     with the hero it holds and drops them, 1d6 for each 10 feet, prone; a monk's Slow Fall cuts it, a hero who
     can fly doesn't fall); a special with "legendary_only" (used only as a legendary action) and "exhaust" (a
     sphinx of lore's Weight of Years: a level of exhaustion), and "once" on that legendary action (not again
     until its next turn). Left to the GM: a behir's climbing, a whirlwind
     carrying the hero along, a djinni's Wishes and spells, an efreeti's Wishes, Elementalism and other spells
     and its Wall of Fire burning on after the first blast, the genies' Elemental Restoration, a horned devil's
     Diabolical Restoration and Hurl Flame setting things alight, a remorhaz's burrowing and swallowing a second
     creature, a roc flying off elsewhere, a sphinx of lore's spells, lair and Inscrutable.
     CR 12 to 14: "rope" on an "also" (an erinyes's Entangling Rope: restrained until it dies, and not used
     again on someone it has tied up; its Truesight finds an invisible hero, as a nalfeshnee's does);
     "parry": 4 (its Parry); the "greater magic resistance" trait (a rakshasa: it succeeds on every save
     against the hero's magic, and their spell attacks miss it) and "blessed bane" (piercing from a hero under
     Bless hurts it double); condition "forsaken" with "lasting" (its Cursed Touch: no benefit from short or
     long rests until Remove Curse, even on a hero it drops; the hero's companions still rest); "hurt_ends" on
     a condition (a nalfeshnee's Horror Nimbus: frightened until the hero takes damage, a save made and that
     nalfeshnee's nimbus can't touch them)
     and "pursuit" on a reaction (its Pursuit: when the hero ends a move, it teleports up to them); "reach" on
     a recharge blast (a storm giant's Lightning Storm, from 500 feet) and "with" on a hit (its Thunderbolt:
     blinded and deafened); condition "numbed" (an ice devil's Ice Spear, until the end of its next turn: no
     bonus actions or reactions, 10 feet less speed, move or act, not both); "gentle" on a Bite (a vampire's:
     its damage doesn't break its own charm, and while the hero is charmed by it, it bites and holds back its
     other blows, legendary ones too), a vampire's Charm (Charm Person: any other damage ends it) and the
     "misty escape" trait (at 0 HP it flees as mist, not destroyed). An archmage casts Invisibility once a
     fight (at will, but each casting costs it its attacks). Left to the GM: an erinyes's rope as an object (AC
     20, 90 HP: breaking it frees the hero) and releasing someone; an archmage's Fly, Mind Blank (cast before
     the fight: its charm immunity), Scrying, Teleport and other spells; a nalfeshnee's Teleport as an action
     and its nimbus ending out of sight; a rakshasa's spells and disguises; a storm giant's Control Weather;
     a vampire's Shape-Shift, climbing, Spider Climb, weaknesses (sunlight, running water, a stake, invitations) and its
     victims rising as spawn; an ice devil's wall staying up (it pushes the hero aside and can block the way),
     and the devils' and demons' Restoration.
     CR 15 to 17: on_hit "rot": "withered" (a mummy lord's Rotting Fist: a mummy's rot, and condition "withered" as
     well: a long rest gives nothing, and the rot still takes 3d6 max HP); "fail_drain" (Harm: max HP drops only on
     a failed save); "afar" keeps its Harm and Insect Plague for when the hero is out of its reach; a legendary
     attack's "ranged" (its Necrotic Strike: Channel Negative Energy from afar, the Rotting Fist up close), and its
     Dreadful Glare and Dread Command (Command) as legendary actions, each once between its turns and not on a hero
     who already has that condition; "everyone" on its glare (it reaches the hero whoever the fist went for); Harm
     can't take max HP below 1; "any" and "sand" on a parry (its Whirlwind of Sand: +2 AC against any hit, melee,
     ranged or a spell, then it teleports beside the hero, who is blinded until the end of its next turn); the "fire
     absorption" trait (an iron golem: fire heals it); the "reactive" trait (a marilith: a reaction on every turn,
     so it can parry on each one) and "teleport": "toward" (its Teleport: from afar, it appears beside the hero);
     "times" on an area spell (a planetar's Holy Burst, twice, and only from afar: up close it swings its sword);
     burning oil heals an iron golem too; "steam" on a bite (a dragon turtle's: its fire isn't halved underwater,
     like its Steam Breath); "after" on an "also" (a sphinx of valor's three Roars, one a turn and in order: fear,
     paralysis, then thunder that knocks you down; with "everyone", each reaches the hero even when its claws went
     for a companion). Left to the GM: a mummy lord's Animate Dead, Dispel Magic, Thaumaturgy, Insect Plague
     lingering (here it strikes once) and its heart; a purple worm's burrowing and Tunneler, and swallowing more
     than one; a marilith's climbing and Demonic Restoration; a planetar's Divine Aid other than Cure Wounds, its
     spells, Divine Awareness and Exalted Restoration; a sphinx of valor's spells, Inscrutable, and its Roars
     resetting only on a long rest (here: three a fight); area moves that hit "each enemy" (Holy Burst, the Roars)
     reach the hero, not their companions; companions' blows don't draw a parry or a Whirlwind of Sand; the
     Truesight of the mummy lord, marilith, planetar and sphinx of valor (an invisible hero gets no cover from it,
     so their moves don't need to see).
     The bosses, CR 19 to 30: condition "jolted" (a balor's Lightning Blade: no reactions until the start of its
     next turn); a "death_burst" with "extra" damage whose 30-foot area reaches the hero out of its reach (a balor's
     Death Throes, fire and force); "awake" on an "aura" (a pit fiend's Fear Aura: not while it's Incapacitated);
     on_hit "repeat", "festers" and "fester_text" (its Bite's poison: a save at the end of each turn, 6d6 at the
     start of each, and with "no_heal" no healing, for a minute, even on a hero it drops); its Hellfire Spellcasting
     is two Fireballs from afar ("times"); "kill" (Power Word Kill, a solar's Slaying Bow: a hero with that many HP
     or fewer dies, and it's kept for then); a legendary "teleport" ("away": a lich's Deathly Teleport, out of reach
     with necrotic to the hero beside it; "toward": a solar's Radiant Teleport, to the hero's side, a DEX save for
     half); a lich's Paralyzing Touch first up close (its bursts then crit), Finger of Death only from afar, Disrupt
     Life and Fear (Frightening Gaze: no save to shake it, since the hero can still see the lich, so it lasts a
     minute unless the lich loses concentration) as legendary actions; "condition", "with" and "rounds" on an area
     blast (a tarrasque's Thunderous Bellow: deafened and frightened to the end of the hero's next turn); on a
     "swallow": "damage" (a kraken's beak bites as it swallows), "hero_start" (its acid burns at the start of the
     hero's turns), "sighted" (restrained inside, not blinded) and "gut" (the damage from inside that may make it
     throw up: 50 for a kraken, 60 for a tarrasque); "everyone" on its Swallow and Lightning Strike (they reach the
     hero whoever its tentacles went for); "underwater" on a legendary special (a kraken's Toxic Ink); "quake" (a
     tarrasque's World-Shaking Movement: no save, prone if Medium or smaller, and concentration lost) with a
     legendary "move" (it strides up first), and its Onslaught a Claw up close or its Tail from afar; the
     "reflective carapace" trait (a Magic Missile or a ranged spell attack at a tarrasque: a d6, once for the spell
     however many rays, and only a 6 does anything, turning the spell's damage back on the caster). Left to the GM:
     the bosses' Restoration (a balor, pit fiend or solar reborn at home, a lich's spirit jar); a balor's Teleport
     for other demons; a pit fiend's Hold Monster and Wall of Fire; a Fear's flight and dropped weapons; a lich's
     other spells (Fireball and Lightning Bolt at will are weaker than its three bursts; Animate Dead, Chain
     Lightning, Dimension Door, Invisibility, Plane Shift and Scrying), its lair and Deathly Teleport hurting
     others; a solar's spells, Divine Aid other than Cure Wounds, and Divine Awareness; a kraken's Fling, Siege
     Monster, Toxic Ink's move, lair and four swallowed at once; a tarrasque's Tail in its Multiattack (three Claws
     here), its burrowing, climbing, Siege Monster and six swallowed at once; the Truesight of the balor, pit fiend,
     lich, solar and kraken, and the tarrasque's Blindsight.
     The adult dragons, CR 13 to 17: "spell_attack" on a spell (its attack bonus: a red or brass dragon's Scorching
     Ray, three "rays"; a bronze or gold dragon's Guiding Bolt, on_hit "marked": "end": the next attack on the hero
     has Advantage until the end of its next turn; a silver dragon's Ice Knife, whose "burst" explodes hit or miss;
     a black dragon's Acid Arrow, "miss_half" and on_hit "later": the acid burns again at the end of the hero's next
     turn, condition "acid-coated"); an at-will damage spell is kept for when the hero is out of reach, as a
     legendary action too (Fiery Rays, Guiding Light, Mind Invasion, Sonic Boom); legendary moves that last until
     the end of the hero's next turn: "pestered" (a black dragon's Cloud of Insects: Disadvantage on concentration
     saves), "hobbled" (a brass dragon's Scorching Sands: speed halved), "giggling" (a copper dragon's Giggling
     Magic: a d6 off attack rolls and ability checks), "choking" (a green dragon's Noxious Miasma: −2 AC), "iced" (a
     white dragon's Freezing Burst: speed 0) and a bronze dragon's deafening Thunderclap; "banished" (a gold
     dragon's Banish: the hero can't act, any grab on them ends, and nothing can reach them until the start of its
     next turn: no attacks, bonus actions, auras or zones, as when swallowed); a blue dragon's Cloaked Flight
     (Invisibility on itself), a silver dragon's Cold Gale (a push) and Chill (Hold Monster), Fear (Frightful
     Presence) and Command; Pounce, a Rend after flying up to 40 feet. A bronze dragon uses Thunderclap once between
     its turns (its choice: the rules allow more). Left to the GM: the dragons' other spells (Detect Magic,
     Shapechange, Speak with Dead, Vitriolic Sphere, Scrying, Sending, Minor Illusion, Control Weather, Detect
     Thoughts, Water Breathing, Greater Restoration, Major Image, Flame Strike, Zone of Truth, Geas, Fireball, Ice
     Storm, Mage Hand, Thaumaturgy, Speak with Animals), lairs (one more legendary action and resistance),
     burrowing, climbing and Ice Walk, Cloaked Flight's flight, Mind Spike's tracking and concentration, Fear's
     flight and dropped weapons, Banish's return spot, and Repulsion Breath and Cold Gale pushing farther than out
     of reach. A brass dragon's spell attack bonus isn't printed: +8, from its DC 16.
     The ancient dragons, CR 20 to 24: the adults' abilities, bigger (Gargantuan, reach 15, four Legendary
     Resistances) and with stronger spells: four Scorching Rays (level 3), a 7d6 Guiding Bolt (a gold dragon's,
     level 4), a 3d6 Ice Knife burst (level 2), a 6d4 and 4d4 Acid Arrow (level 4), a 4d8 Shatter (level 3) and a
     6d8 Mind Spike (level 5); "die" on Giggling Magic (an ancient copper dragon's: a d8 off attack rolls and
     ability checks). Left to the GM, as well as the adults' list: Create Undead, Project Image, Modify Memory, Word
     of Recall, Control Water and Teleport, and a red dragon's level 2 Command reaching a second creature (here it
     commands only the hero). An ancient brass dragon's spell attack bonus isn't printed: +12, from its DC 20.
     The two that never attack, CR 0: "attacks": [] (on its turn it does nothing), "xp" (the XP it gives, here 0,
     when it isn't its CR's usual), the "shriek" trait (a shrieker fungus shrieks as the fight starts: someone came
     within 30 feet; who hears it within 300 feet is the GM's call) and "bubble dash" (a seahorse underwater darts
     out of reach with no opportunity attack). A shrieker's Bright Light trigger is the GM's.
     Charm Person and Charm Monster (an oni's, a dryad's) are the GM's: any harm ends them, so they're for
     talking, not fighting. Darkness, Gaseous Form, Shapechange, Divine Aid and Tree Stride are the GM's too.
     Trait "magic resistance": Advantage on saves against the hero's spells and magic.
Traits the game runs: pack tactics, nimble escape, rampage, undead fortitude, redirect attack, and flyby (after
its attacks it flies back out of reach without an opportunity attack).

Speed is 30 feet unless a block says otherwise.
"""
import re


def _atk(name, bonus, damage, dtype, ranged=False, **extra):
    return {"name": name, "bonus": bonus, "damage": damage, "type": dtype, "ranged": ranged, **extra}


def _ab(s, d, c, i, w, ch):
    return {"STR": s, "DEX": d, "CON": c, "INT": i, "WIS": w, "CHA": ch}


BPS = ["bludgeoning", "piercing", "slashing"]  # (a swarm shrugs off most of a weapon's blows)
SWARM_IMMUNE = ["charmed", "frightened", "grappled", "paralyzed", "petrified", "prone", "restrained", "stunned"]

PARRY = {"name": "Parry", "reaction": True, "parry": 2}  # (+2 AC against one melee hit: a knight, a noble)
ELEMENTAL_IMMUNE = ["exhaustion", "grappled", "paralyzed", "petrified", "poisoned", "prone", "restrained",
                    "unconscious"]  # (an air or fire elemental)

# A giant spider's or an ettercap's web: AC 10, 5 HP, fire cuts through it twice as fast, and clubs (and poison and
# psychic) do nothing to it.
WEB = {"ac": 10, "hp": 5, "vulnerable": ["fire"], "immune": ["bludgeoning", "poison", "psychic"]}

MONSTERS: dict[str, dict] = {
    "kobold warrior": {
        "name": "Kobold Warrior", "size": "small", "type": "dragon", "ac": 14, "hp": 7, "cr": "1/8",
        "abilities": _ab(7, 15, 9, 8, 7, 8),
        "attacks": [_atk("Dagger", 4, "1d4+2", "piercing", thrown=True)],
        "traits": ["pack tactics"],
    },
    "giant rat": {
        "name": "Giant Rat", "size": "small", "type": "beast", "ac": 13, "hp": 7, "cr": "1/8",
        "abilities": _ab(7, 16, 11, 2, 10, 4),
        "attacks": [_atk("Bite", 5, "1d4+3", "piercing")], "saves": {"DEX": 5},
        "traits": ["pack tactics"],
    },
    "bandit": {
        "name": "Bandit", "type": "humanoid", "ac": 12, "hp": 11, "cr": "1/8",
        "abilities": _ab(11, 12, 12, 10, 10, 10),
        "attacks": [_atk("Scimitar", 3, "1d6+1", "slashing"),
                    _atk("Light Crossbow", 3, "1d8+1", "piercing", True)],
    },
    "goblin warrior": {
        "name": "Goblin Warrior", "type": "fey", "size": "small", "ac": 15, "hp": 10, "cr": "1/4",
        "abilities": _ab(8, 15, 10, 10, 8, 8),
        "attacks": [_atk("Scimitar", 4, "1d6+2", "slashing", adv_extra="1d4"),
                    _atk("Shortbow", 4, "1d6+2", "piercing", True, adv_extra="1d4")],
        "traits": ["nimble escape"],
    },
    "goblin boss": {
        "name": "Goblin Boss", "type": "fey", "size": "small", "ac": 17, "hp": 21, "cr": "1", "multiattack": 2,
        "abilities": _ab(10, 15, 10, 10, 8, 10),
        "attacks": [_atk("Scimitar", 4, "1d6+2", "slashing", adv_extra="1d4"),
                    _atk("Shortbow", 4, "1d6+2", "piercing", True, adv_extra="1d4")],
        "traits": ["nimble escape", "redirect attack"],
    },
    "wolf": {
        "name": "Wolf", "type": "beast", "ac": 12, "hp": 11, "cr": "1/4", "speed": 40,
        "abilities": _ab(14, 15, 12, 3, 12, 6),
        "attacks": [_atk("Bite", 4, "1d6+2", "piercing", on_hit={"condition": "prone", "max_size": "medium"})],
        "traits": ["pack tactics"],
    },
    "skeleton": {
        "name": "Skeleton", "type": "undead", "ac": 14, "hp": 13, "cr": "1/4",
        "abilities": _ab(10, 16, 15, 6, 8, 5),
        "attacks": [_atk("Shortsword", 5, "1d6+3", "piercing"), _atk("Shortbow", 5, "1d6+3", "piercing", True)],
        "vulnerable": ["bludgeoning"], "immune": ["poison"], "condition_immune": ["exhaustion", "poisoned"],
    },
    "zombie": {
        "name": "Zombie", "type": "undead", "ac": 8, "hp": 15, "cr": "1/4", "speed": 20,
        "abilities": _ab(13, 6, 16, 3, 6, 5), "saves": {"WIS": 0},
        "attacks": [_atk("Slam", 3, "1d8+1", "bludgeoning")],
        "immune": ["poison"], "condition_immune": ["exhaustion", "poisoned"],
        "traits": ["undead fortitude"],
    },
    "hobgoblin warrior": {
        "name": "Hobgoblin Warrior", "type": "fey", "ac": 18, "hp": 11, "cr": "1/2", "prefers": "melee",
        "abilities": _ab(13, 12, 12, 10, 10, 9),
        "attacks": [_atk("Longsword", 3, "2d10+1", "slashing"),
                    _atk("Longbow", 3, "1d8+1", "piercing", True, extra=[("3d4", "poison")])],
        "traits": ["pack tactics"],
    },
    "gnoll warrior": {
        "name": "Gnoll Warrior", "type": "fiend", "ac": 15, "hp": 27, "cr": "1/2", "prefers": "melee",
        "abilities": _ab(14, 12, 11, 6, 10, 7),
        "attacks": [_atk("Rend", 4, "1d6+2", "piercing"), _atk("Bone Bow", 3, "1d10+1", "piercing", True)],
        "traits": ["rampage"],
    },
    "tough": {
        "name": "Tough", "type": "humanoid", "ac": 12, "hp": 32, "cr": "1/2",
        "abilities": _ab(15, 12, 14, 10, 10, 11),
        "attacks": [_atk("Mace", 4, "1d6+2", "bludgeoning"), _atk("Heavy Crossbow", 3, "1d10+1", "piercing", True)],
        "traits": ["pack tactics"],
    },
    "bugbear warrior": {
        "name": "Bugbear Warrior", "type": "fey", "ac": 14, "hp": 33, "cr": "1", "prefers": "melee",
        "abilities": _ab(15, 14, 13, 8, 11, 9),
        "attacks": [_atk("Grab", 4, "2d6+2", "bludgeoning", on_hit={"grapple": 12, "max_size": "medium"}),
                    _atk("Light Hammer", 4, "3d4+2", "bludgeoning", thrown=True, adv_vs_grappled=True)],
    },
    "giant spider": {
        "name": "Giant Spider", "size": "large", "type": "beast", "ac": 14, "hp": 26, "cr": "1",
        "abilities": _ab(14, 16, 12, 2, 11, 4),
        "attacks": [_atk("Bite", 5, "1d8+3", "piercing", extra=[("2d6", "poison")])],
        "specials": [{"name": "Web", "recharge": 5, "save": "DEX", "dc": 13, "condition": "restrained",
                      "web": WEB}],
    },
    # ── More from the SRD (stage 1): monsters that need only what the game already does, CR 0 to 8, no flying.
    # Read from the official SRD 5.2.1 PDF; traits that change nothing here (keen senses, swimming, climbing,
    # sunlight sensitivity) are left out, as for the kobold above.
    "awakened shrub": {
        "name": "Awakened Shrub", "size": "small", "type": "plant", "ac": 9, "hp": 10, "cr": "0", "speed": 20,
        "abilities": _ab(3, 8, 11, 10, 10, 6),
        "attacks": [_atk("Rake", 1, "1", "slashing")],
        "resist": ["piercing"], "vulnerable": ["fire"],
    },
    "baboon": {
        "name": "Baboon", "size": "small", "type": "beast", "ac": 12, "hp": 3, "cr": "0",
        "abilities": _ab(8, 14, 11, 4, 12, 6),
        "attacks": [_atk("Bite", 1, "1d4-1", "piercing")],
        "traits": ["pack tactics"],
    },
    "badger": {
        "name": "Badger", "size": "tiny", "type": "beast", "ac": 11, "hp": 5, "cr": "0", "speed": 20,
        "abilities": _ab(10, 11, 16, 2, 12, 5),
        "attacks": [_atk("Bite", 2, "1", "piercing")],
        "resist": ["poison"],
    },
    "crab": {
        "name": "Crab", "size": "tiny", "type": "beast", "ac": 11, "hp": 3, "cr": "0", "speed": 20, "swim": 20,
        "abilities": _ab(6, 11, 12, 1, 8, 2),
        "attacks": [_atk("Claw", 2, "1", "bludgeoning")],
    },
    "frog": {
        "name": "Frog", "size": "tiny", "type": "beast", "ac": 11, "hp": 1, "cr": "0", "speed": 20, "swim": 20,
        "abilities": _ab(1, 13, 8, 1, 8, 3),
        "attacks": [_atk("Bite", 3, "1", "piercing")],
    },
    "giant fire beetle": {
        "name": "Giant Fire Beetle", "size": "small", "type": "beast", "ac": 13, "hp": 4, "cr": "0",
        "abilities": _ab(8, 10, 12, 1, 7, 3),
        "attacks": [_atk("Bite", 1, "1", "fire")],
        "resist": ["fire"],
    },
    "hyena": {
        "name": "Hyena", "type": "beast", "ac": 11, "hp": 5, "cr": "0", "speed": 50,
        "abilities": _ab(11, 13, 12, 2, 12, 5),
        "attacks": [_atk("Bite", 2, "1d6", "piercing")],
        "traits": ["pack tactics"],
    },
    "lizard": {
        "name": "Lizard", "size": "tiny", "type": "beast", "ac": 10, "hp": 2, "cr": "0", "speed": 20,
        "abilities": _ab(2, 11, 10, 1, 8, 3),
        "attacks": [_atk("Bite", 2, "1", "piercing")],
    },
    "scorpion": {
        "name": "Scorpion", "size": "tiny", "type": "beast", "ac": 11, "hp": 1, "cr": "0", "speed": 10,
        "abilities": _ab(2, 11, 8, 1, 8, 2),
        "attacks": [_atk("Sting", 2, "1", "piercing", extra=[("1d6", "poison")])],
    },
    "spider": {
        "name": "Spider", "size": "tiny", "type": "beast", "ac": 12, "hp": 1, "cr": "0", "speed": 20,
        "abilities": _ab(2, 14, 8, 1, 10, 2),
        "attacks": [_atk("Bite", 4, "1", "piercing", extra=[("1d4", "poison")])],
    },
    "weasel": {
        "name": "Weasel", "size": "tiny", "type": "beast", "ac": 13, "hp": 1, "cr": "0",
        "abilities": _ab(3, 16, 8, 2, 12, 3),
        "attacks": [_atk("Bite", 5, "1", "piercing")],
    },
    "camel": {
        "name": "Camel", "size": "large", "type": "beast", "ac": 10, "hp": 17, "cr": "1/8", "speed": 50,
        "abilities": _ab(15, 8, 17, 2, 11, 5), "saves": {"CON": 5},
        "attacks": [_atk("Bite", 4, "1d4+2", "bludgeoning")],
    },
    "cultist": {
        "name": "Cultist", "type": "humanoid", "ac": 12, "hp": 9, "cr": "1/8",
        "abilities": _ab(11, 12, 10, 10, 11, 10), "saves": {"WIS": 2},
        "attacks": [_atk("Ritual Sickle", 3, "1d4+1", "slashing", extra=[("1", "necrotic")])],
    },
    "giant weasel": {
        "name": "Giant Weasel", "type": "beast", "ac": 13, "hp": 9, "cr": "1/8", "speed": 40,
        "abilities": _ab(11, 17, 10, 4, 12, 5),
        "attacks": [_atk("Bite", 5, "1d4+3", "piercing")],
    },
    "goblin minion": {
        "name": "Goblin Minion", "size": "small", "type": "fey", "ac": 12, "hp": 7, "cr": "1/8",
        "abilities": _ab(8, 15, 10, 10, 8, 8),
        "attacks": [_atk("Dagger", 4, "1d4+2", "piercing", thrown=True)],
        "traits": ["nimble escape"],
    },
    "guard": {
        "name": "Guard", "type": "humanoid", "ac": 16, "hp": 11, "cr": "1/8",
        "abilities": _ab(13, 12, 12, 10, 11, 10),
        "attacks": [_atk("Spear", 3, "1d6+1", "piercing", thrown=True)],
    },
    "mastiff": {
        "name": "Mastiff", "type": "beast", "ac": 12, "hp": 5, "cr": "1/8", "speed": 40,
        "abilities": _ab(13, 14, 12, 3, 12, 7), "saves": {"WIS": 3},
        "attacks": [_atk("Bite", 3, "1d6+1", "piercing", on_hit={"condition": "prone", "max_size": "medium"})],
    },
    "mule": {
        "name": "Mule", "type": "beast", "ac": 10, "hp": 11, "cr": "1/8", "speed": 40,
        "abilities": _ab(14, 10, 13, 2, 10, 5), "saves": {"STR": 4},
        "attacks": [_atk("Hooves", 4, "1d4+2", "bludgeoning")],
    },
    "pony": {
        "name": "Pony", "type": "beast", "ac": 10, "hp": 11, "cr": "1/8", "speed": 40,
        "abilities": _ab(15, 10, 13, 2, 11, 7), "saves": {"STR": 4},
        "attacks": [_atk("Hooves", 4, "1d4+2", "bludgeoning")],
    },
    "venomous snake": {
        "name": "Venomous Snake", "size": "tiny", "type": "beast", "ac": 12, "hp": 5, "cr": "1/8", "swim": 30,
        "abilities": _ab(2, 15, 11, 1, 10, 3),
        "attacks": [_atk("Bite", 4, "1d4+2", "piercing", extra=[("1d6", "poison")])],
    },
    "warrior infantry": {
        "name": "Warrior Infantry", "type": "humanoid", "ac": 13, "hp": 9, "cr": "1/8",
        "abilities": _ab(13, 11, 11, 8, 11, 8),
        "attacks": [_atk("Spear", 3, "1d6+1", "piercing", thrown=True)],
        "traits": ["pack tactics"],
    },
    "axe beak": {
        "name": "Axe Beak", "size": "large", "type": "monstrosity", "ac": 11, "hp": 19, "cr": "1/4", "speed": 50,
        "abilities": _ab(14, 12, 12, 2, 10, 5),
        "attacks": [_atk("Beak", 4, "1d8+2", "slashing")],
    },
    "draft horse": {
        "name": "Draft Horse", "size": "large", "type": "beast", "ac": 10, "hp": 15, "cr": "1/4", "speed": 40,
        "abilities": _ab(18, 10, 15, 2, 11, 7),
        "attacks": [_atk("Hooves", 6, "1d4+4", "bludgeoning")],
    },
    "giant badger": {
        "name": "Giant Badger", "type": "beast", "ac": 13, "hp": 15, "cr": "1/4",
        "abilities": _ab(13, 10, 17, 2, 12, 5),
        "attacks": [_atk("Bite", 3, "2d4+1", "piercing")],
        "resist": ["poison"],
    },
    "giant lizard": {
        "name": "Giant Lizard", "size": "large", "type": "beast", "ac": 12, "hp": 19, "cr": "1/4", "speed": 40,
        "abilities": _ab(15, 12, 13, 2, 10, 5), "saves": {"DEX": 3},
        "attacks": [_atk("Bite", 4, "1d8+2", "piercing")],
    },
    "giant venomous snake": {
        "name": "Giant Venomous Snake", "type": "beast", "ac": 14, "hp": 11, "cr": "1/4", "speed": 40, "swim": 40,
        "abilities": _ab(10, 18, 13, 2, 10, 3),
        "attacks": [_atk("Bite", 6, "1d4+4", "piercing", extra=[("1d8", "poison")])],
    },
    "giant wolf spider": {
        "name": "Giant Wolf Spider", "type": "beast", "ac": 13, "hp": 11, "cr": "1/4", "speed": 40,
        "abilities": _ab(12, 16, 13, 3, 12, 4),
        "attacks": [_atk("Bite", 5, "1d4+3", "piercing", extra=[("2d4", "poison")])],
    },
    "grimlock": {
        "name": "Grimlock", "type": "aberration", "ac": 11, "hp": 11, "cr": "1/4",
        "abilities": _ab(16, 12, 12, 9, 8, 6),
        "attacks": [_atk("Bone Cudgel", 5, "1d6+3", "bludgeoning", extra=[("1d4", "psychic")])],
    },
    "panther": {
        "name": "Panther", "type": "beast", "ac": 13, "hp": 13, "cr": "1/4", "speed": 50,
        "abilities": _ab(14, 16, 10, 3, 14, 7),
        "attacks": [_atk("Rend", 5, "1d6+3", "slashing")],
        "traits": ["nimble escape"],
    },
    "riding horse": {
        "name": "Riding Horse", "size": "large", "type": "beast", "ac": 11, "hp": 13, "cr": "1/4", "speed": 60,
        "abilities": _ab(16, 13, 12, 2, 11, 7),
        "attacks": [_atk("Hooves", 5, "1d8+3", "bludgeoning")],
    },
    "violet fungus": {
        "name": "Violet Fungus", "type": "plant", "ac": 5, "hp": 18, "cr": "1/4", "speed": 5, "multiattack": 2,
        "abilities": _ab(3, 1, 10, 1, 3, 1),
        "attacks": [_atk("Rotting Touch", 2, "1d8", "necrotic")],
        "condition_immune": ["blinded", "charmed", "deafened", "frightened"],
    },
    "ape": {
        "name": "Ape", "type": "beast", "ac": 12, "hp": 19, "cr": "1/2", "multiattack": 2,
        "abilities": _ab(16, 14, 14, 6, 12, 7),
        "attacks": [_atk("Fist", 5, "1d4+3", "bludgeoning"),
                    _atk("Rock", 5, "2d6+3", "bludgeoning", True, recharge=6)],
        "sequence": ["Fist", "Fist"],
    },
    "black bear": {
        "name": "Black Bear", "type": "beast", "ac": 11, "hp": 19, "cr": "1/2", "swim": 30, "multiattack": 2,
        "abilities": _ab(15, 12, 14, 2, 12, 7),
        "attacks": [_atk("Rend", 4, "1d6+2", "slashing")],
    },
    "reef shark": {
        "name": "Reef Shark", "type": "beast", "ac": 12, "hp": 22, "cr": "1/2", "speed": 5,
        "swim": 30, "water_only": True,
        "abilities": _ab(14, 15, 13, 1, 10, 4),
        "attacks": [_atk("Bite", 4, "2d4+2", "piercing")],
        "traits": ["pack tactics"],
    },
    "scout": {
        "name": "Scout", "type": "humanoid", "ac": 13, "hp": 16, "cr": "1/2", "multiattack": 2,
        "abilities": _ab(11, 14, 12, 11, 13, 11),
        "attacks": [_atk("Shortsword", 4, "1d6+2", "piercing"), _atk("Longbow", 4, "1d8+2", "piercing", True)],
    },
    "animated armor": {
        "name": "Animated Armor", "type": "construct", "ac": 18, "hp": 33, "cr": "1", "speed": 25, "multiattack": 2,
        "abilities": _ab(14, 11, 13, 1, 3, 1),
        "attacks": [_atk("Slam", 4, "1d6+2", "bludgeoning")],
        "immune": ["poison", "psychic"],
        "condition_immune": ["charmed", "deafened", "exhaustion", "frightened", "paralyzed", "petrified", "poisoned"],
    },
    "brown bear": {
        "name": "Brown Bear", "size": "large", "type": "beast", "ac": 11, "hp": 22, "cr": "1",
        "speed": 40, "multiattack": 2,
        "abilities": _ab(17, 12, 15, 2, 13, 7),
        "attacks": [_atk("Bite", 5, "1d8+3", "piercing"),
                    _atk("Claw", 5, "1d4+3", "slashing", on_hit={"condition": "prone"})],
        "sequence": ["Bite", "Claw"],
    },
    "dire wolf": {
        "name": "Dire Wolf", "size": "large", "type": "beast", "ac": 14, "hp": 22, "cr": "1", "speed": 50,
        "abilities": _ab(17, 15, 15, 3, 12, 7),
        "attacks": [_atk("Bite", 5, "1d10+3", "piercing", on_hit={"condition": "prone"})],
        "traits": ["pack tactics"],
    },
    "giant hyena": {
        "name": "Giant Hyena", "size": "large", "type": "beast", "ac": 12, "hp": 45, "cr": "1", "speed": 50,
        "abilities": _ab(16, 14, 14, 2, 12, 7),
        "attacks": [_atk("Bite", 5, "2d6+3", "piercing")],
        "traits": ["rampage"],
    },
    "tiger": {
        "name": "Tiger", "size": "large", "type": "beast", "ac": 13, "hp": 30, "cr": "1", "speed": 40,
        "abilities": _ab(17, 16, 14, 3, 12, 8),
        "attacks": [_atk("Rend", 5, "2d6+3", "slashing", on_hit={"condition": "prone"})],
        "traits": ["nimble escape"],
    },
    "awakened tree": {
        "name": "Awakened Tree", "size": "huge", "type": "plant", "ac": 13, "hp": 59, "cr": "2", "speed": 20,
        "abilities": _ab(19, 6, 15, 10, 10, 7),
        "attacks": [_atk("Slam", 6, "3d6+4", "bludgeoning")],
        "resist": ["bludgeoning", "piercing"], "vulnerable": ["fire"],
    },
    "ogre": {
        "name": "Ogre", "size": "large", "type": "giant", "ac": 11, "hp": 68, "cr": "2", "speed": 40,
        "abilities": _ab(19, 8, 16, 5, 7, 7),
        "attacks": [_atk("Greatclub", 6, "2d8+4", "bludgeoning"), _atk("Javelin", 6, "2d6+4", "piercing", thrown=True)],
    },
    "ogre zombie": {
        "name": "Ogre Zombie", "size": "large", "type": "undead", "ac": 8, "hp": 85, "cr": "2",
        "abilities": _ab(19, 6, 18, 3, 6, 5), "saves": {"WIS": 0},
        "attacks": [_atk("Slam", 6, "2d8+4", "bludgeoning")],
        "traits": ["undead fortitude"], "immune": ["poison"], "condition_immune": ["exhaustion", "poisoned"],
    },
    "plesiosaurus": {
        "name": "Plesiosaurus", "size": "large", "type": "beast", "ac": 13, "hp": 68, "cr": "2", "speed": 20,
        "swim": 40,
        "abilities": _ab(18, 15, 16, 2, 12, 5),
        "attacks": [_atk("Bite", 6, "2d6+4", "piercing")],
    },
    "polar bear": {
        "name": "Polar Bear", "size": "large", "type": "beast", "ac": 12, "hp": 42, "cr": "2", "swim": 40,
        "speed": 40, "multiattack": 2,
        "abilities": _ab(20, 14, 16, 2, 13, 7),
        "attacks": [_atk("Rend", 7, "1d8+5", "slashing")],
        "resist": ["cold"],
    },
    "saber-toothed tiger": {
        "name": "Saber-Toothed Tiger", "size": "large", "type": "beast", "ac": 13, "hp": 52, "cr": "2",
        "speed": 40, "multiattack": 2,
        "abilities": _ab(18, 17, 15, 3, 12, 8), "saves": {"STR": 6, "DEX": 5},
        "attacks": [_atk("Rend", 6, "2d6+4", "slashing")],
        "traits": ["nimble escape"],
    },
    "ankylosaurus": {
        "name": "Ankylosaurus", "size": "huge", "type": "beast", "ac": 15, "hp": 68, "cr": "3", "multiattack": 2,
        "abilities": _ab(19, 11, 15, 2, 12, 5), "saves": {"STR": 6},
        "attacks": [_atk("Tail", 6, "1d10+4", "bludgeoning", on_hit={"condition": "prone"})],
    },
    "killer whale": {
        "name": "Killer Whale", "size": "huge", "type": "beast", "ac": 12, "hp": 90, "cr": "3", "speed": 5, "swim": 60,
        "abilities": _ab(19, 14, 13, 3, 12, 7),
        "attacks": [_atk("Bite", 6, "5d6+4", "piercing")],
    },
    "owlbear": {
        "name": "Owlbear", "size": "large", "type": "monstrosity", "ac": 13, "hp": 59, "cr": "3",
        "speed": 40, "multiattack": 2,
        "abilities": _ab(20, 12, 17, 3, 12, 7),
        "attacks": [_atk("Rend", 7, "2d8+5", "slashing")],
    },
    "archelon": {
        "name": "Archelon", "size": "huge", "type": "beast", "ac": 17, "hp": 90, "cr": "4", "swim": 80,
        "speed": 20, "multiattack": 2,
        "abilities": _ab(18, 16, 13, 4, 14, 6),
        "attacks": [_atk("Bite", 6, "3d6+4", "piercing")],
    },
    "guard captain": {
        "name": "Guard Captain", "type": "humanoid", "ac": 18, "hp": 75, "cr": "4", "multiattack": 2,
        "abilities": _ab(18, 14, 16, 12, 14, 13),
        "attacks": [_atk("Javelin", 6, "3d6+4", "piercing", thrown=True), _atk("Longsword", 6, "2d10+4", "slashing")],
    },
    "hippopotamus": {
        "name": "Hippopotamus", "size": "large", "type": "beast", "ac": 14, "hp": 82, "cr": "4",
        "swim": 30, "multiattack": 2,
        "abilities": _ab(21, 7, 15, 2, 12, 4), "saves": {"STR": 7},
        "attacks": [_atk("Bite", 7, "2d10+5", "piercing")],
    },
    # ── Stage 2: effects on a hit (poison until its next turn, a save or be paralyzed, held fast, charges, pushes).
    "giant crab": {
        "name": "Giant Crab", "type": "beast", "ac": 15, "hp": 13, "cr": "1/8", "swim": 30,
        "abilities": _ab(13, 13, 11, 1, 9, 3),
        "attacks": [_atk("Claw", 3, "1d6+1", "bludgeoning", on_hit={"grapple": 11, "max_size": "medium"})],
    },
    "elk": {
        "name": "Elk", "size": "large", "type": "beast", "ac": 10, "hp": 11, "cr": "1/4", "speed": 50,
        "abilities": _ab(16, 10, 11, 2, 10, 6),
        "attacks": [_atk("Ram", 5, "1d6+3", "bludgeoning", charge={"extra": "1d6", "type": "bludgeoning"})],
    },
    "giant centipede": {
        "name": "Giant Centipede", "size": "small", "type": "beast", "ac": 14, "hp": 9, "cr": "1/4",
        "abilities": _ab(5, 14, 12, 1, 7, 3),
        "attacks": [_atk("Bite", 4, "1d4+2", "piercing", on_hit={"condition": "poisoned", "rounds": 1})],
    },
    "crocodile": {
        "name": "Crocodile", "size": "large", "type": "beast", "ac": 12, "hp": 13, "cr": "1/2", "speed": 20, "swim": 30,
        "abilities": _ab(15, 10, 13, 2, 10, 5), "saves": {"CON": 3},
        "attacks": [_atk("Bite", 4, "1d8+2", "piercing",
                         on_hit={"grapple": 12, "restrains": True, "max_size": "medium"})],
    },
    "giant goat": {
        "name": "Giant Goat", "size": "large", "type": "beast", "ac": 11, "hp": 19, "cr": "1/2", "speed": 40,
        "abilities": _ab(17, 13, 12, 3, 12, 6), "saves": {"STR": 5},
        "attacks": [_atk("Ram", 5, "1d6+3", "bludgeoning", charge={"extra": "2d4", "type": "bludgeoning"})],
    },
    "warhorse": {
        "name": "Warhorse", "size": "large", "type": "beast", "ac": 11, "hp": 19, "cr": "1/2", "speed": 60,
        "abilities": _ab(18, 12, 13, 2, 12, 7), "saves": {"WIS": 3},
        "attacks": [_atk("Hooves", 6, "2d4+4", "bludgeoning", charge={"extra": "2d4", "type": "bludgeoning"})],
    },
    "warhorse skeleton": {
        "name": "Warhorse Skeleton", "size": "large", "type": "undead", "ac": 13, "hp": 22, "cr": "1/2", "speed": 60,
        "abilities": _ab(18, 12, 15, 2, 8, 5),
        "attacks": [_atk("Hooves", 6, "1d6+4", "bludgeoning", charge={})],
        "immune": ["poison"], "vulnerable": ["bludgeoning"], "condition_immune": ["exhaustion", "poisoned"],
    },
    "grick": {
        "name": "Grick", "type": "aberration", "ac": 14, "hp": 54, "cr": "2", "multiattack": 2,
        "abilities": _ab(14, 14, 11, 3, 14, 5),
        "attacks": [_atk("Beak", 4, "2d6+2", "piercing"),
                    _atk("Tentacles", 4, "1d10+2", "slashing", on_hit={"grapple": 12, "max_size": "medium"})],
        "sequence": ["Beak", "Tentacles"],
    },
    "merrow": {
        "name": "Merrow", "size": "large", "type": "monstrosity", "ac": 13, "hp": 45, "cr": "2", "swim": 40,
        "speed": 10, "multiattack": 2,
        "abilities": _ab(18, 15, 15, 8, 10, 9),
        "attacks": [_atk("Bite", 6, "1d4+4", "piercing", on_hit={"condition": "poisoned", "rounds": 1}),
                    _atk("Claw", 6, "2d4+4", "slashing"),
                    _atk("Harpoon", 6, "2d6+4", "piercing", thrown=True, on_hit={"pull": True})],
    },
    "minotaur skeleton": {
        "name": "Minotaur Skeleton", "size": "large", "type": "undead", "ac": 12, "hp": 45, "cr": "2", "speed": 40,
        "abilities": _ab(18, 11, 15, 6, 8, 5),
        "attacks": [_atk("Gore", 6, "2d6+4", "piercing", charge={"extra": "2d8", "type": "piercing"}),
                    _atk("Slam", 6, "2d10+4", "bludgeoning")],
        "immune": ["poison"], "vulnerable": ["bludgeoning"], "condition_immune": ["exhaustion", "poisoned"],
    },
    "rhinoceros": {
        "name": "Rhinoceros", "size": "large", "type": "beast", "ac": 13, "hp": 45, "cr": "2", "speed": 40,
        "abilities": _ab(21, 8, 15, 2, 12, 6),
        "attacks": [_atk("Gore", 7, "2d8+5", "piercing", charge={"extra": "2d8", "type": "piercing"})],
    },
    "giant scorpion": {
        "name": "Giant Scorpion", "size": "large", "type": "beast", "ac": 15, "hp": 52, "cr": "3",
        "speed": 40, "multiattack": 3,
        "abilities": _ab(16, 13, 15, 1, 9, 3),
        "attacks": [_atk("Claw", 5, "1d6+3", "bludgeoning", on_hit={"grapple": 13}),
                    _atk("Sting", 5, "1d8+3", "piercing", extra=[("2d10", "poison")])],
        "sequence": ["Claw", "Claw", "Sting"],
    },
    "tough boss": {
        "name": "Tough Boss", "type": "humanoid", "ac": 16, "hp": 82, "cr": "4", "multiattack": 2,
        "abilities": _ab(17, 14, 16, 11, 10, 11), "saves": {"STR": 5, "CON": 5, "CHA": 2},
        "attacks": [_atk("Warhammer", 5, "2d8+3", "bludgeoning", on_hit={"push": True}),
                    _atk("Heavy Crossbow", 4, "2d10+2", "piercing", True)],
        "traits": ["pack tactics"],
    },
    "hill giant": {
        "name": "Hill Giant", "size": "huge", "type": "giant", "ac": 13, "hp": 105, "cr": "5",
        "speed": 40, "multiattack": 2,
        "abilities": _ab(21, 8, 19, 5, 9, 6),
        "attacks": [_atk("Tree Club", 8, "3d8+5", "bludgeoning", on_hit={"condition": "prone"}),
                    _atk("Trash Lob", 8, "2d10+5", "bludgeoning", True, on_hit={"condition": "poisoned", "rounds": 1})],
    },
    "triceratops": {
        "name": "Triceratops", "size": "huge", "type": "beast", "ac": 14, "hp": 114, "cr": "5",
        "speed": 50, "multiattack": 2,
        "abilities": _ab(22, 9, 17, 2, 11, 5),
        "attacks": [_atk("Gore", 9, "2d12+6", "piercing", charge={"extra": "2d8", "type": "piercing"})],
    },
    # ── Stage 3: flying. Up in the air (far), a flyer is out of reach of anyone on the ground; it swoops in to bite.
    "bat": {
        "name": "Bat", "size": "tiny", "type": "beast", "ac": 12, "hp": 1, "cr": "0", "speed": 5, "fly": 30,
        "abilities": _ab(2, 15, 8, 2, 12, 4),
        "attacks": [_atk("Bite", 4, "1", "piercing")],
    },
    "eagle": {
        "name": "Eagle", "size": "small", "type": "beast", "ac": 12, "hp": 4, "cr": "0", "speed": 10, "fly": 60,
        "abilities": _ab(6, 15, 12, 2, 14, 7),
        "attacks": [_atk("Talons", 4, "1d4+2", "slashing")],
    },
    "hawk": {
        "name": "Hawk", "size": "tiny", "type": "beast", "ac": 13, "hp": 1, "cr": "0", "speed": 10, "fly": 60,
        "abilities": _ab(5, 16, 8, 2, 14, 6),
        "attacks": [_atk("Talons", 5, "1", "slashing")],
    },
    "owl": {
        "name": "Owl", "size": "tiny", "type": "beast", "ac": 11, "hp": 1, "cr": "0", "speed": 5, "fly": 60,
        "abilities": _ab(3, 13, 8, 2, 12, 7),
        "attacks": [_atk("Talons", 3, "1", "slashing")],
        "traits": ["flyby"],
    },
    "raven": {
        "name": "Raven", "size": "tiny", "type": "beast", "ac": 12, "hp": 2, "cr": "0", "speed": 10, "fly": 50,
        "abilities": _ab(2, 14, 10, 5, 13, 6),
        "attacks": [_atk("Beak", 4, "1", "piercing")],
    },
    "vulture": {
        "name": "Vulture", "type": "beast", "ac": 10, "hp": 5, "cr": "0", "speed": 10, "fly": 50,
        "abilities": _ab(7, 10, 13, 2, 12, 4),
        "attacks": [_atk("Beak", 2, "1d4", "piercing")],
        "traits": ["pack tactics"],
    },
    "flying snake": {
        "name": "Flying Snake", "size": "tiny", "type": "monstrosity", "ac": 14, "hp": 5, "cr": "1/8",
        "swim": 30, "fly": 60,
        "abilities": _ab(4, 15, 11, 2, 12, 5),
        "attacks": [_atk("Bite", 4, "1", "piercing", extra=[("2d4", "poison")])],
        "traits": ["flyby"],
    },
    "animated flying sword": {
        "name": "Animated Flying Sword", "size": "small", "type": "construct", "ac": 17, "hp": 14, "cr": "1/4",
        "speed": 5, "fly": 50, "hover": True,
        "abilities": _ab(12, 15, 11, 1, 5, 1), "saves": {"DEX": 4},
        "attacks": [_atk("Slash", 4, "1d8+2", "slashing")],
        "immune": ["poison", "psychic"],
        "condition_immune": ["charmed", "deafened", "exhaustion", "frightened", "paralyzed", "petrified", "poisoned"],
    },
    "giant bat": {
        "name": "Giant Bat", "size": "large", "type": "beast", "ac": 13, "hp": 22, "cr": "1/4", "speed": 10, "fly": 60,
        "abilities": _ab(15, 16, 11, 2, 12, 6),
        "attacks": [_atk("Bite", 5, "1d6+3", "piercing")],
    },
    "pteranodon": {
        "name": "Pteranodon", "type": "beast", "ac": 13, "hp": 13, "cr": "1/4", "speed": 10, "fly": 60,
        "abilities": _ab(12, 15, 10, 2, 9, 5),
        "attacks": [_atk("Bite", 4, "1d8+2", "piercing")],
        "traits": ["flyby"],
    },
    "giant wasp": {
        "name": "Giant Wasp", "type": "beast", "ac": 13, "hp": 22, "cr": "1/2", "speed": 10, "fly": 50,
        "abilities": _ab(10, 14, 10, 1, 10, 3),
        "attacks": [_atk("Sting", 4, "1d6+2", "piercing", extra=[("2d4", "poison")])],
        "traits": ["flyby"],
    },
    "giant eagle": {
        "name": "Giant Eagle", "size": "large", "type": "celestial", "ac": 13, "hp": 26, "cr": "1", "speed": 10,
        "fly": 80, "multiattack": 2,
        "abilities": _ab(16, 17, 13, 8, 14, 10),
        "attacks": [_atk("Rend", 5, "1d4+3", "slashing", extra=[("1d6", "radiant")])],
        "resist": ["necrotic", "radiant"],
    },
    "giant vulture": {
        "name": "Giant Vulture", "size": "large", "type": "monstrosity", "ac": 10, "hp": 25, "cr": "1",
        "speed": 10, "fly": 60,
        "abilities": _ab(15, 10, 16, 6, 12, 7),
        "attacks": [_atk("Gouge", 4, "2d6+2", "piercing", on_hit={"condition": "poisoned", "rounds": 1})],
        "traits": ["pack tactics"], "resist": ["necrotic"],
    },
    "hippogriff": {
        "name": "Hippogriff", "size": "large", "type": "monstrosity", "ac": 11, "hp": 26, "cr": "1", "speed": 40,
        "fly": 60, "multiattack": 2,
        "abilities": _ab(17, 13, 13, 2, 12, 8),
        "attacks": [_atk("Rend", 5, "1d8+3", "slashing")],
        "traits": ["flyby"],
    },
    "gargoyle": {
        "name": "Gargoyle", "type": "elemental", "ac": 15, "hp": 67, "cr": "2", "fly": 60, "multiattack": 2,
        "abilities": _ab(15, 11, 16, 6, 11, 7),
        "attacks": [_atk("Claw", 4, "2d4+2", "slashing")],
        "traits": ["flyby"], "immune": ["poison"], "condition_immune": ["exhaustion", "petrified", "poisoned"],
    },
    "griffon": {
        "name": "Griffon", "size": "large", "type": "monstrosity", "ac": 12, "hp": 59, "cr": "2",
        "fly": 80, "multiattack": 2,
        "abilities": _ab(18, 15, 16, 2, 13, 8),
        "attacks": [_atk("Rend", 6, "1d8+4", "piercing", on_hit={"grapple": 14, "max_size": "medium"})],
    },
    "pegasus": {
        "name": "Pegasus", "size": "large", "type": "celestial", "ac": 12, "hp": 59, "cr": "2", "speed": 60, "fly": 90,
        "abilities": _ab(18, 15, 16, 10, 15, 13), "saves": {"DEX": 4, "CON": 5, "WIS": 4, "CHA": 3},
        "attacks": [_atk("Hooves", 6, "1d6+4", "bludgeoning", extra=[("2d4", "radiant")])],
    },
    "manticore": {
        "name": "Manticore", "size": "large", "type": "monstrosity", "ac": 14, "hp": 68, "cr": "3",
        "fly": 50, "multiattack": 3,
        "abilities": _ab(17, 16, 17, 7, 12, 8),
        "attacks": [_atk("Rend", 5, "1d8+3", "slashing"), _atk("Tail Spike", 5, "1d8+3", "piercing", True)],
    },
    "wyvern": {
        "name": "Wyvern", "size": "large", "type": "dragon", "ac": 14, "hp": 127, "cr": "6",
        "fly": 80, "multiattack": 2,
        "abilities": _ab(19, 10, 16, 5, 12, 6),
        "attacks": [_atk("Bite", 7, "2d8+4", "piercing"),
                    _atk("Sting", 7, "2d6+4", "piercing", extra=[("7d6", "poison")],
                         on_hit={"condition": "poisoned", "rounds": 1})],
        "sequence": ["Bite", "Sting"],
    },
    # ── Stage 4: breath weapons. A recharging blast: the hero saves for half (a 15-foot one needs the monster close).
    "green dragon wyrmling": {
        "name": "Green Dragon Wyrmling", "type": "dragon", "ac": 17, "hp": 38, "cr": "2",
        "swim": 30, "fly": 60, "multiattack": 2,
        "abilities": _ab(15, 12, 13, 14, 11, 13), "saves": {"DEX": 3, "WIS": 2},
        "attacks": [_atk("Rend", 4, "1d10+2", "slashing", extra=[("1d6", "poison")])],
        "specials": [{"name": "Poison Breath", "recharge": 5, "save": "CON", "dc": 11,
                      "area": "15-foot cone", "damage": "6d6", "type": "poison", "half": True}],
        "immune": ["poison"], "condition_immune": ["poisoned"],
    },
    "white dragon wyrmling": {
        "name": "White Dragon Wyrmling", "type": "dragon", "ac": 16, "hp": 32, "cr": "2",
        "swim": 30, "fly": 60, "multiattack": 2,
        "abilities": _ab(14, 10, 14, 5, 10, 11), "saves": {"DEX": 2, "WIS": 2},
        "attacks": [_atk("Rend", 4, "1d8+2", "slashing", extra=[("1d4", "cold")])],
        "specials": [{"name": "Cold Breath", "recharge": 5, "save": "CON", "dc": 12,
                      "area": "15-foot cone", "damage": "5d8", "type": "cold", "half": True}],
        "immune": ["cold"],
    },
    "hell hound": {
        "name": "Hell Hound", "type": "fiend", "ac": 15, "hp": 58, "cr": "3", "speed": 50, "multiattack": 2,
        "abilities": _ab(17, 12, 14, 6, 13, 6),
        "attacks": [_atk("Bite", 5, "1d8+3", "piercing", extra=[("1d6", "fire")])],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 12,
                      "area": "15-foot cone", "damage": "5d6", "type": "fire", "half": True}],
        "traits": ["pack tactics"], "immune": ["fire"],
    },
    "winter wolf": {
        "name": "Winter Wolf", "size": "large", "type": "monstrosity", "ac": 13, "hp": 75, "cr": "3", "speed": 50,
        "abilities": _ab(18, 13, 14, 7, 12, 8),
        "attacks": [_atk("Bite", 6, "2d6+4", "piercing", on_hit={"condition": "prone"})],
        "specials": [{"name": "Cold Breath", "recharge": 5, "save": "CON", "dc": 12,
                      "area": "15-foot cone", "damage": "4d8", "type": "cold", "half": True}],
        "traits": ["pack tactics"], "immune": ["cold"],
    },
    "red dragon wyrmling": {
        "name": "Red Dragon Wyrmling", "type": "dragon", "ac": 17, "hp": 75, "cr": "4", "fly": 60, "multiattack": 2,
        "abilities": _ab(19, 10, 17, 12, 11, 15), "saves": {"DEX": 2, "WIS": 2},
        "attacks": [_atk("Rend", 6, "1d10+4", "slashing", extra=[("1d6", "fire")])],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 13,
                      "area": "15-foot cone", "damage": "7d6", "type": "fire", "half": True}],
        "immune": ["fire"],
    },
    "young brass dragon": {
        "name": "Young Brass Dragon", "size": "large", "type": "dragon", "ac": 17, "hp": 110, "cr": "6", "speed": 40,
        "fly": 80, "multiattack": 3, "abilities": _ab(19, 10, 17, 12, 11, 15), "saves": {"DEX": 3, "WIS": 3},
        "immune": ["fire"],
        "attacks": [_atk("Rend", 7, "2d10+4", "slashing", reach=10)],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 14, "area": "40-foot line",
                      "damage": "11d6", "type": "fire", "half": True},
                     {"name": "Sleep Breath", "replaces": 2, "save": "CON", "dc": 14, "area": "30-foot cone",
                      "condition": "incapacitated", "rounds": 1,
                      "worse": {"condition": "unconscious", "rounds": 10, "wakes": True}}],
    },
    "young copper dragon": {
        "name": "Young Copper Dragon", "size": "large", "type": "dragon", "ac": 17, "hp": 119, "cr": "7",
        "speed": 40, "fly": 80, "multiattack": 3, "abilities": _ab(19, 12, 17, 16, 13, 15),
        "saves": {"DEX": 4, "WIS": 4}, "immune": ["acid"],
        "attacks": [_atk("Rend", 7, "2d10+4", "slashing", reach=10)],
        "specials": [{"name": "Acid Breath", "recharge": 5, "save": "DEX", "dc": 14, "area": "40-foot line",
                      "damage": "9d8", "type": "acid", "half": True},
                     {"name": "Slowing Breath", "replaces": 1, "save": "CON", "dc": 14, "area": "30-foot cone",
                      "condition": "slowed", "rounds": 1}],
    },
    "young white dragon": {
        "name": "Young White Dragon", "size": "large", "type": "dragon", "ac": 17, "hp": 123, "cr": "6", "speed": 40,
        "swim": 40,
        "fly": 80, "multiattack": 3,
        "abilities": _ab(18, 10, 18, 6, 11, 12), "saves": {"DEX": 3, "WIS": 3},
        "attacks": [_atk("Rend", 7, "2d4+4", "slashing", extra=[("1d4", "cold")])],
        "specials": [{"name": "Cold Breath", "recharge": 5, "save": "CON", "dc": 15,
                      "area": "30-foot cone", "damage": "9d8", "type": "cold", "half": True}],
        "immune": ["cold"],
    },
    "young green dragon": {
        "name": "Young Green Dragon", "size": "large", "type": "dragon", "ac": 18, "hp": 136, "cr": "8", "speed": 40,
        "swim": 40,
        "fly": 80, "multiattack": 3,
        "abilities": _ab(19, 12, 17, 16, 13, 15), "saves": {"DEX": 4, "WIS": 4},
        "attacks": [_atk("Rend", 7, "2d6+4", "slashing", extra=[("2d6", "poison")])],
        "specials": [{"name": "Poison Breath", "recharge": 5, "save": "CON", "dc": 14,
                      "area": "30-foot cone", "damage": "12d6", "type": "poison", "half": True}],
        "immune": ["poison"], "condition_immune": ["poisoned"],
    },
    "ankheg": {
        "name": "Ankheg", "size": "large", "type": "monstrosity", "ac": 14, "hp": 45, "cr": "2",
        "abilities": _ab(17, 11, 14, 1, 13, 6),
        "attacks": [_atk("Bite", 5, "2d6+3", "slashing", extra=[("1d6", "acid")], on_hit={"grapple": 13},
                         adv_vs_grappled=True)],
        "specials": [{"name": "Acid Spray", "recharge": 6, "save": "DEX", "dc": 12,
                      "area": "30-foot line", "damage": "4d6", "type": "acid", "half": True}],
    },
    "black dragon wyrmling": {
        "name": "Black Dragon Wyrmling", "type": "dragon", "ac": 17, "hp": 33, "cr": "2",
        "swim": 30, "fly": 60, "multiattack": 2,
        "abilities": _ab(15, 14, 13, 10, 11, 13), "saves": {"DEX": 4, "WIS": 2},
        "attacks": [_atk("Rend", 4, "1d6+2", "slashing", extra=[("1d4", "acid")])],
        "specials": [{"name": "Acid Breath", "recharge": 5, "save": "DEX", "dc": 11,
                      "area": "15-foot line", "damage": "5d8", "type": "acid", "half": True}],
        "immune": ["acid"],
    },
    "blue dragon wyrmling": {
        "name": "Blue Dragon Wyrmling", "type": "dragon", "ac": 17, "hp": 65, "cr": "3", "fly": 60, "multiattack": 2,
        "abilities": _ab(17, 10, 15, 12, 11, 15), "saves": {"DEX": 2, "WIS": 2},
        "attacks": [_atk("Rend", 5, "1d10+3", "slashing", extra=[("1d6", "lightning")])],
        "specials": [{"name": "Lightning Breath", "recharge": 5, "save": "DEX", "dc": 12,
                      "area": "30-foot line", "damage": "6d6", "type": "lightning", "half": True}],
        "immune": ["lightning"],
    },
    # A recharging attack: the Minotaur of Baphomet's Gore (charging in, it knocks you down).
    "minotaur of baphomet": {
        "name": "Minotaur of Baphomet", "size": "large", "type": "monstrosity", "ac": 14, "hp": 85,
        "cr": "3", "speed": 40,
        "abilities": _ab(18, 11, 16, 6, 16, 9),
        "attacks": [_atk("Abyssal Glaive", 6, "1d12+4", "slashing", extra=[("3d6", "necrotic")]),
                    _atk("Gore", 6, "4d6+4", "piercing", recharge=5, charge={"extra": "3d6", "type": "piercing"})],
    },
    "young black dragon": {
        "name": "Young Black Dragon", "size": "large", "type": "dragon", "ac": 18, "hp": 127, "cr": "7", "speed": 40,
        "swim": 40,
        "fly": 80, "multiattack": 3,
        "abilities": _ab(19, 14, 17, 12, 11, 15), "saves": {"DEX": 5, "WIS": 3},
        "attacks": [_atk("Rend", 7, "2d4+4", "slashing", extra=[("1d6", "acid")])],
        "specials": [{"name": "Acid Breath", "recharge": 5, "save": "DEX", "dc": 14,
                      "area": "30-foot line", "damage": "14d6", "type": "acid", "half": True}],
        "immune": ["acid"],
    },
    # ── Stage 5: choices. "instead": an attack it makes in place of its whole Multiattack, when its effect would
    # land; "replaces": a move that takes the place of some of its attacks, when it would do something.
    "ghoul": {
        "name": "Ghoul", "type": "undead", "ac": 12, "hp": 22, "cr": "1", "multiattack": 2,
        "abilities": _ab(13, 15, 10, 7, 10, 6),
        "attacks": [_atk("Bite", 4, "1d6+2", "piercing", extra=[("1d6", "necrotic")]),
                    _atk("Claw", 4, "1d4+2", "slashing", instead=True,
                         on_hit={"save": "CON", "dc": 10, "condition": "paralyzed", "rounds": 1, "unless": "elf"})],
        "immune": ["poison"], "condition_immune": ["charmed", "exhaustion", "poisoned"],
    },
    "lion": {
        "name": "Lion", "size": "large", "type": "beast", "ac": 12, "hp": 22, "cr": "1", "speed": 50, "multiattack": 2,
        "abilities": _ab(17, 15, 11, 3, 12, 8),
        "attacks": [_atk("Rend", 5, "1d8+3", "slashing")],
        "specials": [{"name": "Roar", "replaces": 1, "save": "WIS", "dc": 11, "condition": "frightened", "rounds": 1,
                      "reach": 15}],
        "traits": ["pack tactics"],
    },
    "pirate": {
        "name": "Pirate", "type": "humanoid", "ac": 14, "hp": 33, "cr": "1", "multiattack": 2,
        "abilities": _ab(10, 16, 12, 8, 12, 14), "saves": {"DEX": 5, "CHA": 4},
        "attacks": [_atk("Dagger", 5, "1d4+3", "piercing", thrown=True)],
        "specials": [{"name": "Enthralling Panache", "replaces": 1, "save": "WIS", "dc": 12, "condition": "charmed",
                      "rounds": 1, "reach": 30}],
    },
    "wight": {
        "name": "Wight", "type": "undead", "ac": 14, "hp": 82, "cr": "3", "multiattack": 2,
        "abilities": _ab(15, 14, 16, 10, 13, 15),
        "attacks": [_atk("Necrotic Sword", 4, "1d8+2", "slashing", extra=[("1d8", "necrotic")]),
                    _atk("Necrotic Bow", 4, "1d8+2", "piercing", True, extra=[("1d8", "necrotic")])],
        "specials": [{"name": "Life Drain", "replaces": 1, "save": "CON", "dc": 13, "damage": "1d8+2",
                      "type": "necrotic", "drain": True, "reach": 5}],
        "resist": ["necrotic"], "immune": ["poison"], "condition_immune": ["exhaustion", "poisoned"],
    },
    "young bronze dragon": {
        "name": "Young Bronze Dragon", "size": "large", "type": "dragon", "ac": 17, "hp": 142, "cr": "8", "speed": 40,
        "swim": 40,
        "fly": 80, "multiattack": 3,
        "abilities": _ab(21, 10, 19, 14, 13, 17), "saves": {"DEX": 3, "WIS": 4},
        "attacks": [_atk("Rend", 8, "2d10+5", "slashing")],
        "specials": [{"name": "Lightning Breath", "recharge": 5, "save": "DEX", "dc": 15,
                      "area": "60-foot line", "damage": "9d10", "type": "lightning", "half": True},
                     {"name": "Repulsion Breath", "replaces": 1, "save": "STR", "dc": 15, "area": "30-foot cone",
                      "push": True, "condition": "prone"}],
        "immune": ["lightning"],
    },
    # ── Stage 6: more effects on a hit.
    "goat": {
        "name": "Goat", "type": "beast", "ac": 10, "hp": 4, "cr": "0", "speed": 40,
        "abilities": _ab(11, 10, 11, 2, 10, 5), "saves": {"STR": 2},
        "attacks": [_atk("Ram", 2, "1", "bludgeoning", charge={"damage": "1d4", "prone": False})],
    },
    "blood hawk": {
        "name": "Blood Hawk", "size": "small", "type": "beast", "ac": 12, "hp": 7, "cr": "1/8", "speed": 10, "fly": 60,
        "abilities": _ab(6, 14, 10, 3, 14, 5),
        "attacks": [_atk("Beak", 4, "1d4+2", "piercing", bloodied_damage="1d8+2")],
        "traits": ["pack tactics"],
    },
    "cockatrice": {
        "name": "Cockatrice", "size": "small", "type": "monstrosity", "ac": 11, "hp": 22, "cr": "1/2", "speed": 20,
        "fly": 40,
        "abilities": _ab(6, 12, 12, 2, 13, 5),
        "attacks": [_atk("Petrifying Bite", 3, "1d4+1", "piercing", on_hit={
            "save": "CON", "dc": 11, "condition": "restrained", "worse": {"condition": "petrified", "minutes": 1440}})],
        "condition_immune": ["petrified"],
    },
    "worg": {
        "name": "Worg", "size": "large", "type": "fey", "ac": 13, "hp": 26, "cr": "1/2", "speed": 50,
        "abilities": _ab(16, 13, 13, 7, 11, 8),
        "attacks": [_atk("Bite", 5, "1d8+3", "piercing", on_hit={"marked": True})],
    },
    "allosaurus": {
        "name": "Allosaurus", "size": "large", "type": "beast", "ac": 13, "hp": 51, "cr": "2", "speed": 60,
        "abilities": _ab(19, 13, 17, 2, 12, 5),
        "attacks": [_atk("Bite", 6, "2d10+4", "piercing"),
                    _atk("Claws", 6, "1d8+4", "slashing", charge={"then": "Bite"})],
    },
    "giant elk": {
        "name": "Giant Elk", "size": "huge", "type": "celestial", "ac": 14, "hp": 42, "cr": "2", "speed": 60,
        "abilities": _ab(19, 18, 14, 7, 14, 10), "saves": {"STR": 6, "DEX": 6},
        "attacks": [_atk("Ram", 6, "2d6+4", "bludgeoning", extra=[("2d4", "radiant")],
                         charge={"extra": "2d4", "type": "bludgeoning"})],
        "resist": ["necrotic", "radiant"],
    },
    "ettin": {
        "name": "Ettin", "size": "large", "type": "giant", "ac": 12, "hp": 85, "cr": "4", "speed": 40, "multiattack": 2,
        "abilities": _ab(21, 8, 17, 6, 10, 8),
        "attacks": [_atk("Battleaxe", 7, "2d8+5", "slashing", on_hit={"condition": "prone"}),
                    _atk("Morningstar", 7, "2d8+5", "piercing", on_hit={"off_balance": True})],
        "sequence": ["Battleaxe", "Morningstar"],
        "condition_immune": ["blinded", "charmed", "deafened", "frightened", "stunned", "unconscious"],
    },
    "giant crocodile": {
        "name": "Giant Crocodile", "size": "huge", "type": "beast", "ac": 14, "hp": 85, "cr": "5",
        "swim": 50, "multiattack": 2,
        "abilities": _ab(21, 9, 17, 2, 10, 7),
        "attacks": [_atk("Bite", 8, "3d10+5", "piercing", on_hit={"grapple": 15, "restrains": True}),
                    _atk("Tail", 8, "3d8+5", "bludgeoning", on_hit={"condition": "prone"}, not_vs_grappled=True)],
        "sequence": ["Bite", "Tail"],
    },
    "tyrannosaurus rex": {
        "name": "Tyrannosaurus Rex", "size": "huge", "type": "beast", "ac": 13, "hp": 136, "cr": "8", "speed": 50,
        "multiattack": 2,
        "abilities": _ab(25, 10, 19, 2, 12, 9), "saves": {"STR": 10, "WIS": 4},
        "attacks": [_atk("Bite", 10, "4d12+7", "piercing", on_hit={"grapple": 17, "restrains": True}),
                    _atk("Tail", 10, "4d8+7", "bludgeoning", on_hit={"condition": "prone"}, not_vs_grappled=True)],
        "sequence": ["Bite", "Tail"],
    },
    # ── Stage 7: special actions. specials with "instead" are its whole action (used when they'd do something:
    # a squeeze on someone not yet held, a breath on someone not yet under it, a shove to get away when Bloodied);
    # "also" ones it uses every turn after its attacks ("...and uses Constrict").
    "jackal": {
        "name": "Jackal", "size": "small", "type": "beast", "ac": 12, "hp": 3, "cr": "0", "speed": 40,
        "abilities": _ab(8, 15, 11, 3, 12, 6),
        "attacks": [_atk("Bite", 1, "1d4-1", "piercing")],
    },
    "constrictor snake": {
        "name": "Constrictor Snake", "size": "large", "type": "beast", "ac": 13, "hp": 13, "cr": "1/4", "swim": 30,
        "abilities": _ab(15, 14, 12, 1, 10, 3),
        "attacks": [_atk("Bite", 4, "1d8+2", "piercing")],
        "specials": [{"name": "Constrict", "instead": True, "save": "STR", "dc": 12, "damage": "3d4",
                      "type": "bludgeoning", "grapple": 12, "max_size": "medium", "reach": 5}],
    },
    "brass dragon wyrmling": {
        "name": "Brass Dragon Wyrmling", "type": "dragon", "ac": 15, "hp": 22, "cr": "1", "fly": 60,
        "abilities": _ab(15, 10, 13, 10, 11, 13), "saves": {"DEX": 2, "WIS": 2},
        "attacks": [_atk("Rend", 4, "1d10+2", "slashing")],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 11,
                      "area": "20-foot line", "damage": "4d6", "type": "fire", "half": True},
                     {"name": "Sleep Breath", "instead": True, "save": "CON", "dc": 11, "area": "15-foot cone",
                      "condition": "incapacitated",
                      "worse": {"condition": "unconscious", "rounds": 10, "wakes": True}}],
        "immune": ["fire"],
    },
    "bronze dragon wyrmling": {
        "name": "Bronze Dragon Wyrmling", "type": "dragon", "ac": 15, "hp": 39, "cr": "2",
        "swim": 30, "fly": 60, "multiattack": 2,
        "abilities": _ab(17, 10, 15, 12, 11, 15), "saves": {"DEX": 2, "WIS": 2},
        "attacks": [_atk("Rend", 5, "1d10+3", "slashing")],
        "specials": [{"name": "Lightning Breath", "recharge": 5, "save": "DEX", "dc": 12,
                      "area": "40-foot line", "damage": "3d10", "type": "lightning", "half": True},
                     {"name": "Repulsion Breath", "instead": True, "save": "STR", "dc": 12, "area": "30-foot cone",
                      "push": True, "condition": "prone"}],
        "immune": ["lightning"],
    },
    "giant constrictor snake": {
        "name": "Giant Constrictor Snake", "size": "huge", "type": "beast", "ac": 12, "hp": 60, "cr": "2", "swim": 30,
        "abilities": _ab(19, 14, 12, 1, 10, 3),
        "attacks": [_atk("Bite", 6, "2d6+4", "piercing")],
        "specials": [{"name": "Constrict", "also": True, "save": "STR", "dc": 14, "damage": "2d8+4",
                      "type": "bludgeoning", "grapple": 14, "reach": 10}],
    },
    "silver dragon wyrmling": {
        "name": "Silver Dragon Wyrmling", "type": "dragon", "ac": 17, "hp": 45, "cr": "2", "fly": 60, "multiattack": 2,
        "abilities": _ab(19, 10, 17, 12, 11, 15), "saves": {"DEX": 2, "WIS": 2},
        "attacks": [_atk("Rend", 6, "1d10+4", "piercing")],
        "specials": [{"name": "Cold Breath", "recharge": 5, "save": "CON", "dc": 13,
                      "area": "15-foot cone", "damage": "4d8", "type": "cold", "half": True},
                     {"name": "Paralyzing Breath", "instead": True, "save": "CON", "dc": 13, "area": "15-foot cone",
                      "condition": "incapacitated", "worse": {"condition": "paralyzed", "rounds": 10, "repeat": True}}],
        "immune": ["cold"],
    },
    "chuul": {
        "name": "Chuul", "size": "large", "type": "aberration", "ac": 16, "hp": 76, "cr": "4",
        "swim": 30, "multiattack": 2,
        "abilities": _ab(19, 10, 16, 5, 11, 5),
        "attacks": [_atk("Pincer", 6, "1d10+4", "bludgeoning", on_hit={"grapple": 14})],
        "specials": [{"name": "Paralyzing Tentacles", "also": True, "needs_grappled": True, "save": "CON", "dc": 13,
                      "condition": "poisoned", "with": "paralyzed", "repeat": True, "rounds": 10, "reach": 10}],
        "immune": ["poison"], "condition_immune": ["poisoned"],
    },
    "giant frog": {
        "name": "Giant Frog", "type": "beast", "ac": 11, "hp": 18, "cr": "1/4", "swim": 30,
        "abilities": _ab(12, 13, 11, 2, 10, 3),
        "attacks": [_atk("Bite", 3, "1d6+2", "piercing", on_hit={"grapple": 11, "max_size": "medium"})],
        "specials": [{"name": "Swallow", "instead": True, "needs_grappled": True, "max_size": "small",
                      "swallow": {"acid": "2d4", "disgorge": True}}],
    },
    "giant toad": {
        "name": "Giant Toad", "size": "large", "type": "beast", "ac": 11, "hp": 39, "cr": "1", "swim": 30,
        "abilities": _ab(15, 13, 13, 2, 10, 3),
        "attacks": [_atk("Bite", 4, "1d6+2", "piercing", extra=[("2d4", "poison")],
                         on_hit={"grapple": 12, "max_size": "medium"})],
        "specials": [{"name": "Swallow", "instead": True, "needs_grappled": True, "max_size": "medium",
                      "swallow": {"acid": "3d6"}}],
    },
    "roper": {
        "name": "Roper", "size": "large", "type": "aberration", "ac": 20, "hp": 93, "cr": "5", "speed": 10,
        "multiattack": 4,
        "abilities": _ab(18, 8, 17, 7, 16, 6),
        "attacks": [_atk("Bite", 7, "3d8+4", "piercing"),
                    _atk("Tentacle", 7, "0", "bludgeoning", reach=60,
                         on_hit={"grapple": 14, "holds": "poisoned", "pull": True})],
        "sequence": ["Tentacle", "Tentacle", "Bite", "Bite"],
    },
    "sprite": {
        "name": "Sprite", "size": "tiny", "type": "fey", "ac": 15, "hp": 10, "cr": "1/4", "speed": 10, "fly": 40,
        "abilities": _ab(3, 18, 10, 14, 13, 11),
        "attacks": [_atk("Needle Sword", 6, "1d4+4", "piercing"),
                    _atk("Enchanting Bow", 6, "1", "piercing", True, on_hit={"condition": "charmed", "its_turn": True})],
        "specials": [{"name": "Invisibility", "instead": True, "invisible": True}],
    },
    "harpy": {
        "name": "Harpy", "type": "monstrosity", "ac": 11, "hp": 38, "cr": "1", "speed": 20, "fly": 40,
        "abilities": _ab(12, 13, 12, 7, 10, 13),
        "attacks": [_atk("Claw", 3, "2d4+1", "slashing")],
        "specials": [{"name": "Luring Song", "instead": True, "once": True, "save": "WIS", "dc": 11, "reach": 300,
                      "condition": "charmed", "with": "incapacitated", "repeat": True, "lure": True}],
    },
    "gold dragon wyrmling": {
        "name": "Gold Dragon Wyrmling", "type": "dragon", "ac": 17, "hp": 60, "cr": "3", "swim": 30, "fly": 60,
        "multiattack": 2,
        "abilities": _ab(19, 14, 17, 14, 11, 16), "saves": {"DEX": 4, "WIS": 2},
        "attacks": [_atk("Rend", 6, "1d10+4", "slashing")],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 13,
                      "area": "15-foot cone", "damage": "4d10", "type": "fire", "half": True},
                     {"name": "Weakening Breath", "instead": True, "save": "STR", "dc": 13, "area": "15-foot cone",
                      "condition": "weakened", "repeat": True, "rounds": 10}],
        "immune": ["fire"],
    },
    "copper dragon wyrmling": {
        "name": "Copper Dragon Wyrmling", "type": "dragon", "ac": 16, "hp": 22, "cr": "1", "fly": 60,
        "abilities": _ab(15, 12, 13, 14, 11, 13), "saves": {"DEX": 3, "WIS": 2},
        "attacks": [_atk("Rend", 4, "1d10+2", "slashing")],
        "specials": [{"name": "Acid Breath", "recharge": 5, "save": "DEX", "dc": 11,
                      "area": "20-foot line", "damage": "4d8", "type": "acid", "half": True},
                     {"name": "Slowing Breath", "instead": True, "save": "CON", "dc": 11, "area": "15-foot cone",
                      "condition": "slowed", "rounds": 1}],
        "immune": ["acid"],
    },
    # ── Stage 9: spellcasters (their story spells, like Detect Magic, are the GM's) ─────────────────
    "giant owl": {
        "name": "Giant Owl", "size": "large", "type": "celestial", "ac": 12, "hp": 19, "cr": "1/4", "speed": 5,
        "fly": 60, "abilities": _ab(13, 15, 12, 10, 14, 10), "saves": {"WIS": 4},
        "attacks": [_atk("Talons", 4, "1d10+2", "slashing")],
        "resist": ["necrotic", "radiant"], "traits": ["flyby"],
    },
    "green hag": {
        "name": "Green Hag", "type": "fey", "ac": 17, "hp": 82, "cr": "3", "swim": 30, "multiattack": 2,
        "abilities": _ab(18, 12, 16, 13, 14, 14),
        "attacks": [_atk("Claw", 6, "1d8+4", "slashing", extra=[("1d6", "poison")]),
                    _atk("Ray of Sickness", 4, "4d8", "poison", True,
                         on_hit={"condition": "poisoned", "its_turn": "end"})],
        "sequence": ["Claw", "Claw"],
        # Invisibility is at will; it vanishes once a fight here (or it would spend every other turn on it).
        "specials": [{"name": "Invisibility", "instead": True, "spell": True, "invisible": True, "uses": 1,
                      "concentration": True}],
    },
    "night hag": {
        "name": "Night Hag", "type": "fiend", "ac": 17, "hp": 112, "cr": "5", "multiattack": 2,
        "abilities": _ab(18, 15, 16, 16, 14, 16),
        "attacks": [_atk("Claw", 7, "2d8+4", "slashing")],
        "specials": [{"name": "Phantasmal Killer", "instead": True, "spell": True, "uses": 2, "save": "WIS",
                      "dc": 14, "reach": 120, "damage": "4d10", "type": "psychic", "half_on_save": True,
                      "condition": "haunted", "repeat": True, "concentration": True, "rounds": 10,
                      "sting": {"damage": "4d10", "type": "psychic"}},
                     {"name": "Magic Missile", "instead": True, "spell": True, "auto": True, "reach": 120,
                      "damage": "6d4+6", "type": "force"}],
        "resist": ["cold", "fire"], "condition_immune": ["charmed"], "traits": ["magic resistance"],
    },
    "mage": {
        "name": "Mage", "type": "humanoid", "ac": 15, "hp": 81, "cr": "6", "multiattack": 3,
        "abilities": _ab(9, 14, 11, 17, 12, 11), "saves": {"INT": 6, "WIS": 4},
        "attacks": [_atk("Arcane Burst", 6, "3d8+3", "force", thrown=True)],
        "specials": [{"name": "Fireball", "instead": True, "spell": True, "uses": 2, "save": "DEX", "dc": 14,
                      "area": "20-foot-radius sphere", "reach": 150, "damage": "9d6", "type": "fire", "half": True},
                     {"name": "Cone of Cold", "instead": True, "spell": True, "uses": 1, "save": "CON", "dc": 14,
                      "area": "60-foot cone", "damage": "8d8", "type": "cold", "half": True},
                     {"name": "Invisibility", "instead": True, "spell": True, "invisible": True, "uses": 2,
                      "concentration": True},
                     {"name": "Misty Step", "bonus": True, "spell": True, "teleport": True, "uses": 3},
                     {"name": "Protective Magic", "reaction": True, "spell": True, "shield": True,
                      "counterspell": True, "uses": 3, "dc": 14}],
    },
    "spirit naga": {
        "name": "Spirit Naga", "size": "large", "type": "fiend", "ac": 17, "hp": 135, "cr": "8", "speed": 40,
        "multiattack": 3, "abilities": _ab(18, 17, 14, 16, 15, 16),
        "saves": {"DEX": 6, "CON": 5, "WIS": 5, "CHA": 6},
        "attacks": [_atk("Bite", 7, "1d6+4", "piercing", extra=[("4d6", "poison")]),
                    _atk("Necrotic Ray", 6, "6d6", "necrotic", True)],
        "specials": [{"name": "Hold Person", "instead": True, "spell": True, "uses": 2, "save": "WIS", "dc": 14,
                      "reach": 60, "condition": "paralyzed", "repeat": True, "concentration": True, "rounds": 10,
                      "humanoid": True},
                     {"name": "Lightning Bolt", "instead": True, "spell": True, "uses": 2, "save": "DEX", "dc": 14,
                      "area": "100-foot line", "damage": "9d6", "type": "lightning", "half": True}],
        "immune": ["poison"], "condition_immune": ["charmed", "poisoned"],
    },
    "dryad": {
        "name": "Dryad", "type": "fey", "ac": 16, "hp": 22, "cr": "1",
        "abilities": _ab(10, 12, 11, 14, 15, 18),
        "attacks": [_atk("Vine Lash", 6, "1d8+4", "slashing", reach=10),
                    _atk("Thorn Burst", 6, "1d6+4", "piercing", True)],
        "specials": [{"name": "Entangle", "instead": True, "spell": True, "uses": 1, "save": "STR", "dc": 14,
                      "reach": 90, "condition": "restrained", "vines": True, "concentration": True, "rounds": 10}],
        "traits": ["magic resistance"],
    },
    "couatl": {
        "name": "Couatl", "type": "celestial", "ac": 19, "hp": 60, "cr": "4", "fly": 90,
        "abilities": _ab(16, 20, 17, 18, 20, 18), "saves": {"CON": 5, "WIS": 7},
        "attacks": [_atk("Bite", 7, "1d12+5", "piercing", on_hit={"condition": "poisoned", "its_turn": "end"})],
        "specials": [{"name": "Sleep", "instead": True, "spell": True, "uses": 1, "save": "WIS", "dc": 15, "reach": 60,
                      "condition": "incapacitated", "wakes": True, "concentration": True, "unless": "elf",
                      "worse": {"condition": "unconscious", "rounds": 9, "wakes": True}},
                     {"name": "Constrict", "instead": True, "save": "STR", "dc": 15, "damage": "1d6+5",
                      "type": "bludgeoning", "grapple": 13, "holds": "restrained", "max_size": "medium", "reach": 5}],
        "resist": ["bludgeoning", "piercing", "slashing"], "immune": ["psychic", "radiant"],
    },
    "incubus": {
        "name": "Incubus", "type": "fiend", "ac": 15, "hp": 66, "cr": "4", "fly": 60, "multiattack": 2,
        "abilities": _ab(8, 17, 13, 15, 12, 20),
        "attacks": [_atk("Restless Touch", 7, "3d6+5", "psychic",
                         on_hit={"condition": "restless", "minutes": 1440, "until_dies": True})],
        "specials": [{"name": "Nightmare", "bonus": True, "recharge": 6, "save": "WIS", "dc": 15, "reach": 60,
                      "damage": "4d8", "type": "psychic", "hp_limit": 20, "condition": "unconscious",
                      "minutes": 60, "wakes": True},
                     {"name": "Hypnotic Pattern", "instead": True, "spell": True, "uses": 1, "save": "WIS",
                      "dc": 15, "reach": 120, "condition": "charmed", "with": "incapacitated", "wakes": True,
                      "sight": True,
                      "concentration": True, "rounds": 10}],
        "resist": ["cold", "fire", "poison", "psychic"],
    },
    "lamia": {
        "name": "Lamia", "size": "large", "type": "fiend", "ac": 13, "hp": 97, "cr": "4", "speed": 40,
        "multiattack": 2, "abilities": _ab(16, 13, 15, 14, 15, 16),
        "attacks": [_atk("Claw", 5, "1d8+3", "slashing", extra=[("2d6", "psychic")])],
        "specials": [{"name": "Corrupting Touch", "replaces": 1, "save": "WIS", "dc": 13, "reach": 5,
                      "damage": "3d8", "type": "psychic", "condition": "charmed", "with": "poisoned",
                      "both": True, "minutes": 60}],
    },
    "oni": {
        "name": "Oni", "size": "large", "type": "fiend", "ac": 17, "hp": 119, "cr": "7", "fly": 30, "hover": True,
        "multiattack": 2, "abilities": _ab(19, 11, 16, 14, 12, 15),
        "saves": {"DEX": 3, "CON": 6, "WIS": 4, "CHA": 5},
        "attacks": [_atk("Claw", 7, "1d12+4", "slashing", extra=[("2d8", "necrotic")], reach=10),
                    _atk("Nightmare Ray", 5, "2d6+2", "psychic", True,
                         on_hit={"condition": "frightened", "its_turn": True})],
        "specials": [{"name": "Sleep", "replaces": 1, "spell": True, "uses": 1, "save": "WIS", "dc": 13, "reach": 60,
                      "condition": "incapacitated", "wakes": True, "concentration": True, "unless": "elf",
                      "worse": {"condition": "unconscious", "rounds": 9, "wakes": True}},
                     {"name": "Invisibility", "bonus": True, "spell": True, "invisible": True,
                      "concentration": True}],
        "resist": ["cold"], "regenerates": 10,
    },
    "priest acolyte": {
        "name": "Priest Acolyte", "type": "humanoid", "ac": 13, "hp": 11, "cr": "1/4",
        "abilities": _ab(14, 10, 12, 10, 14, 11),
        "attacks": [_atk("Mace", 4, "1d6+2", "bludgeoning", extra=[("1d4", "radiant")]),
                    _atk("Radiant Flame", 4, "2d6", "radiant", True)],
        "specials": [{"name": "Healing Word", "bonus": True, "spell": True, "uses": 1, "heal": "2d4+2"}],
    },
    "priest": {
        "name": "Priest", "type": "humanoid", "ac": 13, "hp": 38, "cr": "2", "multiattack": 2,
        "abilities": _ab(16, 10, 12, 13, 16, 13),
        "attacks": [_atk("Mace", 5, "1d6+3", "bludgeoning", extra=[("2d4", "radiant")]),
                    _atk("Radiant Flame", 5, "2d10", "radiant", True)],
        "specials": [{"name": "Spirit Guardians", "instead": True, "spell": True, "uses": 1, "save": "WIS",
                      "dc": 13, "zone": "aura", "area": "15-foot emanation", "damage": "3d8", "type": "radiant",
                      "concentration": True},
                     {"name": "Healing Word", "bonus": True, "spell": True, "uses": 3, "heal": "2d4+3"}],
    },
    "cultist fanatic": {
        "name": "Cultist Fanatic", "type": "humanoid", "ac": 13, "hp": 44, "cr": "2",
        "abilities": _ab(11, 14, 12, 10, 14, 13), "saves": {"WIS": 4},
        "attacks": [_atk("Pact Blade", 4, "1d8+2", "slashing", extra=[("2d6", "necrotic")])],
        "specials": [{"name": "Hold Person", "instead": True, "spell": True, "uses": 1, "save": "WIS", "dc": 12,
                      "reach": 60, "condition": "paralyzed", "repeat": True, "concentration": True, "rounds": 10,
                      "humanoid": True},
                     {"name": "Command", "instead": True, "spell": True, "uses": 2, "save": "WIS", "dc": 12,
                      "reach": 60, "sees": True, "condition": "commanded", "rounds": 1},
                     {"name": "Spiritual Weapon", "bonus": True, "spell": True, "uses": 2, "concentration": True,
                      "weapon": {"bonus": 4, "damage": "1d8+2", "type": "force"}}],
    },
    "druid": {
        "name": "Druid", "type": "humanoid", "ac": 13, "hp": 44, "cr": "2", "multiattack": 2,
        "abilities": _ab(10, 12, 13, 12, 16, 11),
        "attacks": [_atk("Vine Staff", 5, "1d8+3", "bludgeoning", extra=[("1d4", "poison")]),
                    _atk("Verdant Wisp", 5, "3d6", "radiant", True)],
        "specials": [{"name": "Moonbeam", "instead": True, "spell": True, "uses": 1, "save": "CON", "dc": 13,
                      "zone": "beam", "reach": 120, "damage": "2d10", "type": "radiant", "concentration": True},
                     {"name": "Thunderwave", "instead": True, "spell": True, "uses": 2, "save": "CON", "dc": 13,
                      "area": "15-foot cube", "damage": "2d8", "type": "thunder", "half": True, "push": True},
                     {"name": "Entangle", "instead": True, "spell": True, "uses": 2, "save": "STR", "dc": 13,
                      "reach": 90, "condition": "restrained", "vines": True, "concentration": True, "rounds": 10}],
    },
    "unicorn": {
        "name": "Unicorn", "size": "large", "type": "celestial", "ac": 12, "hp": 97, "cr": "5", "speed": 50,
        "abilities": _ab(18, 14, 15, 11, 17, 16), "immune": ["poison"],
        "condition_immune": ["charmed", "paralyzed", "poisoned"], "traits": ["magic resistance"],
        "multiattack": 2, "sequence": ["Hooves", "Radiant Horn"],
        "attacks": [_atk("Hooves", 7, "2d6+4", "bludgeoning"), _atk("Radiant Horn", 7, "1d10+4", "radiant")],
        "specials": [{"name": "Entangle", "instead": True, "spell": True, "uses": 1, "save": "STR", "dc": 14,
                      "reach": 90, "condition": "restrained", "vines": True, "concentration": True, "rounds": 10},
                     {"name": "Unicorn's Blessing", "bonus": True, "spell": True, "uses": 3, "heal": "2d8+3",
                      "others": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Charging Horn", "attack": "Radiant Horn", "move": 25},
                                             {"name": "Shimmering Shield", "temp_hp": "3d6", "ac": 2}]},
        "legendary_resistance": 3,
    },
    "octopus": {
        "name": "Octopus", "size": "small", "type": "beast", "ac": 12, "hp": 3, "cr": "0", "speed": 5, "swim": 30,
        "water_only": True, "abilities": _ab(4, 15, 11, 3, 10, 4),
        "attacks": [_atk("Tentacles", 4, "1", "bludgeoning")],
        "specials": [{"name": "Ink Cloud", "reaction": True, "ink": "near", "uses": 1}],
    },
    "giant octopus": {
        "name": "Giant Octopus", "size": "large", "type": "beast", "ac": 11, "hp": 45, "cr": "1", "speed": 10,
        "swim": 60, "abilities": _ab(17, 13, 13, 5, 10, 4),
        "attacks": [_atk("Tentacles", 5, "2d6+3", "bludgeoning",
                         on_hit={"grapple": 13, "restrains": True, "max_size": "medium"})],
        "specials": [{"name": "Ink Cloud", "reaction": True, "ink": "hurt", "uses": 1}],
    },
    "giant seahorse": {
        "name": "Giant Seahorse", "size": "large", "type": "beast", "ac": 14, "hp": 16, "cr": "1/2", "speed": 5,
        "swim": 40, "water_only": True, "abilities": _ab(15, 12, 11, 2, 12, 5),
        "attacks": [_atk("Ram", 4, "2d6+2", "bludgeoning", charge={"damage": "2d8+2", "prone": False})],
    },
    "piranha": {
        "name": "Piranha", "size": "tiny", "type": "beast", "ac": 13, "hp": 1, "cr": "0", "speed": 5, "swim": 40,
        "water_only": True, "abilities": _ab(2, 16, 9, 1, 7, 2), "traits": ["blood frenzy"],
        "attacks": [_atk("Bite", 5, "1", "piercing")],
    },
    "hunter shark": {
        "name": "Hunter Shark", "size": "large", "type": "beast", "ac": 12, "hp": 45, "cr": "2", "speed": 5,
        "swim": 40, "water_only": True, "abilities": _ab(18, 14, 15, 1, 10, 4), "traits": ["blood frenzy"],
        "attacks": [_atk("Bite", 6, "3d6+4", "piercing")],
    },
    "giant shark": {
        "name": "Giant Shark", "size": "huge", "type": "beast", "ac": 13, "hp": 92, "cr": "5", "speed": 5,
        "swim": 60, "water_only": True, "abilities": _ab(23, 11, 21, 1, 10, 5), "traits": ["blood frenzy"],
        "multiattack": 2, "attacks": [_atk("Bite", 9, "3d10+6", "piercing")],
    },
    "merfolk skirmisher": {
        "name": "Merfolk Skirmisher", "type": "elemental", "ac": 11, "hp": 11, "cr": "1/8", "speed": 10, "swim": 40,
        "abilities": _ab(10, 13, 12, 11, 14, 12),
        "attacks": [_atk("Ocean Spear", 2, "1d6", "piercing", thrown=True, extra=[("1d4", "cold")])],
    },
    "sahuagin warrior": {
        "name": "Sahuagin Warrior", "type": "fiend", "ac": 12, "hp": 22, "cr": "1/2", "speed": 30, "swim": 40,
        "abilities": _ab(13, 11, 12, 12, 13, 9), "resist": ["acid", "cold"], "traits": ["blood frenzy"],
        "multiattack": 2, "attacks": [_atk("Claw", 3, "1d6+1", "slashing")],
        "specials": [{"name": "Aquatic Charge", "bonus": True, "swim_charge": True}],
    },
    "sea hag": {
        "name": "Sea Hag", "type": "fey", "ac": 14, "hp": 52, "cr": "2", "speed": 30, "swim": 40,
        "abilities": _ab(16, 13, 16, 12, 12, 13),
        "attacks": [_atk("Claw", 5, "2d6+3", "slashing")],
        "specials": [{"name": "Vile Appearance", "aura": True, "sight": True, "uses": 1, "save": "WIS", "dc": 11,
                      "condition": "frightened", "types": ["beast", "humanoid"],
                      "desc": "its true form is so hideous that it can freeze you with horror."},
                     {"name": "Death Glare", "instead": True, "recharge": 5, "save": "WIS", "dc": 11, "reach": 30,
                      "damage": "3d8", "type": "psychic", "needs_condition": "frightened", "drops": 20}],
    },
    "water elemental": {
        "name": "Water Elemental", "size": "large", "type": "elemental", "ac": 14, "hp": 114, "cr": "5",
        "speed": 30, "swim": 90, "abilities": _ab(18, 14, 18, 5, 10, 8),
        "resist": ["acid", "fire"], "immune": ["poison"],
        "condition_immune": ["exhaustion", "grappled", "paralyzed", "petrified", "poisoned", "prone", "restrained",
                             "unconscious"], "traits": ["freeze"], "multiattack": 2,
        "attacks": [_atk("Slam", 7, "2d8+4", "bludgeoning", on_hit={"condition": "prone", "max_size": "medium"})],
        "specials": [{"name": "Whelm", "instead": True, "recharge": 4, "save": "STR", "dc": 15, "reach": 5,
                      "damage": "4d8+4", "type": "bludgeoning", "half_on_save": True, "grapple": 14,
                      "holds": "restrained", "drowns": "2d8"}],
    },
    "swarm of bats": {
        "name": "Swarm of Bats", "size": "large", "type": "beast", "ac": 12, "hp": 11, "cr": "1/4", "speed": 5,
        "fly": 30, "abilities": _ab(5, 15, 10, 2, 12, 4), "resist": BPS, "condition_immune": SWARM_IMMUNE,
        "traits": ["swarm"], "attacks": [_atk("Bites", 4, "2d4", "piercing", weak_damage="1d4")],
    },
    "swarm of rats": {
        "name": "Swarm of Rats", "type": "beast", "ac": 10, "hp": 14, "cr": "1/4",
        "abilities": _ab(9, 11, 9, 2, 10, 3), "saves": {"DEX": 2}, "resist": BPS, "condition_immune": SWARM_IMMUNE,
        "traits": ["swarm"], "attacks": [_atk("Bites", 2, "2d4", "piercing", weak_damage="1d4")],
    },
    "swarm of ravens": {
        "name": "Swarm of Ravens", "type": "beast", "ac": 12, "hp": 11, "cr": "1/4", "speed": 10, "fly": 50,
        "abilities": _ab(6, 14, 12, 5, 12, 6), "resist": BPS, "condition_immune": SWARM_IMMUNE,
        "traits": ["swarm"], "attacks": [_atk("Beaks", 4, "1d6+2", "piercing", weak_damage="1d4")],
        "specials": [{"name": "Cacophony", "instead": True, "recharge": 6, "save": "WIS", "dc": 10, "reach": 5,
                      "condition": "deafened", "with": "rattled", "its_turn": True}],
    },
    "swarm of insects": {
        "name": "Swarm of Insects", "type": "beast", "ac": 11, "hp": 19, "cr": "1/2", "speed": 20, "fly": 20,
        "abilities": _ab(3, 13, 14, 1, 7, 1), "resist": BPS, "condition_immune": SWARM_IMMUNE,
        "traits": ["swarm"], "attacks": [_atk("Bites", 3, "2d4+1", "poison", weak_damage="1d4+1")],
    },
    "swarm of piranhas": {
        "name": "Swarm of Piranhas", "type": "beast", "ac": 13, "hp": 28, "cr": "1", "speed": 5, "swim": 40,
        "water_only": True, "abilities": _ab(13, 16, 9, 1, 7, 2), "resist": BPS, "condition_immune": SWARM_IMMUNE,
        "traits": ["swarm", "blood frenzy"], "attacks": [_atk("Bites", 5, "2d4+3", "piercing", weak_damage="1d4+3")],
    },
    "swarm of venomous snakes": {
        "name": "Swarm of Venomous Snakes", "type": "beast", "ac": 14, "hp": 36, "cr": "2", "swim": 30,
        "abilities": _ab(8, 18, 11, 1, 10, 3), "resist": BPS, "condition_immune": SWARM_IMMUNE,
        "traits": ["swarm"],
        "attacks": [_atk("Bites", 6, "1d8+4", "piercing", weak_damage="1d4+4", extra=[("3d6", "poison")])],
    },
    "swarm of crawling claws": {
        "name": "Swarm of Crawling Claws", "type": "undead", "ac": 12, "hp": 49, "cr": "3",
        "abilities": _ab(14, 14, 11, 5, 10, 4), "resist": BPS, "immune": ["necrotic", "poison"],
        "condition_immune": ["charmed", "exhaustion", "frightened", "grappled", "incapacitated", "paralyzed",
                             "petrified", "poisoned", "prone", "restrained", "stunned"], "traits": ["swarm"],
        "attacks": [_atk("Swarm of Grasping Hands", 4, "4d8+2", "necrotic", weak_damage="2d8+2",
                         on_hit={"condition": "prone", "max_size": "medium"})],
    },
    "cat": {
        "name": "Cat", "size": "tiny", "type": "beast", "ac": 12, "hp": 2, "cr": "0", "speed": 40,
        "abilities": _ab(3, 15, 10, 3, 12, 7), "saves": {"DEX": 4}, "attacks": [_atk("Scratch", 4, "1", "slashing")],
    },
    "commoner": {
        "name": "Commoner", "type": "humanoid", "ac": 10, "hp": 4, "cr": "0",
        "abilities": _ab(10, 10, 10, 10, 10, 10), "attacks": [_atk("Club", 2, "1d4", "bludgeoning")],
    },
    "deer": {
        "name": "Deer", "type": "beast", "ac": 13, "hp": 4, "cr": "0", "speed": 50,
        "abilities": _ab(11, 16, 11, 2, 14, 5), "attacks": [_atk("Ram", 2, "1d4", "bludgeoning")],
    },
    "homunculus": {
        "name": "Homunculus", "size": "tiny", "type": "construct", "ac": 13, "hp": 4, "cr": "0", "speed": 20,
        "fly": 40, "abilities": _ab(4, 15, 14, 10, 10, 7), "saves": {"WIS": 2, "CHA": 0}, "immune": ["poison"],
        "condition_immune": ["charmed", "poisoned"],
        "attacks": [_atk("Bite", 4, "1", "piercing", on_hit={"condition": "poisoned", "save": "CON", "dc": 12,
                                                             "its_turn": "end",
                                                             "by5": {"rounds": 10, "with": "unconscious"}})],
    },
    "lemure": {
        "name": "Lemure", "type": "fiend", "ac": 9, "hp": 9, "cr": "0", "speed": 20,
        "abilities": _ab(10, 5, 11, 1, 11, 3), "resist": ["cold"], "immune": ["fire", "poison"],
        "condition_immune": ["charmed", "frightened", "poisoned"],
        "attacks": [_atk("Vile Slime", 2, "1d4", "poison")],
    },
    "rat": {
        "name": "Rat", "size": "tiny", "type": "beast", "ac": 10, "hp": 1, "cr": "0", "speed": 20,
        "abilities": _ab(2, 11, 9, 2, 10, 4), "attacks": [_atk("Bite", 2, "1", "piercing")],
    },
    "noble": {
        "name": "Noble", "type": "humanoid", "ac": 15, "hp": 9, "cr": "1/8",
        "abilities": _ab(11, 12, 11, 12, 14, 16), "attacks": [_atk("Rapier", 3, "1d8+1", "piercing")],
        "specials": [PARRY],
    },
    "stirge": {
        "name": "Stirge", "size": "tiny", "type": "monstrosity", "ac": 13, "hp": 5, "cr": "1/8", "speed": 10,
        "fly": 40, "abilities": _ab(4, 16, 11, 2, 8, 6),
        "attacks": [_atk("Proboscis", 5, "1d6+3", "piercing", on_hit={"attach": "2d4"})],
    },
    "blink dog": {
        "name": "Blink Dog", "type": "fey", "ac": 13, "hp": 22, "cr": "1/4", "speed": 40,
        "abilities": _ab(12, 17, 12, 10, 13, 11), "attacks": [_atk("Bite", 5, "1d4+3", "piercing")],
    },
    "boar": {
        "name": "Boar", "type": "beast", "ac": 11, "hp": 13, "cr": "1/4", "speed": 40,
        "abilities": _ab(13, 11, 14, 2, 9, 5), "traits": ["bloodied fury"],
        "attacks": [_atk("Gore", 3, "1d6+1", "piercing", charge={"extra": "1d6", "type": "piercing",
                                                                  "max_size": "medium"})],
    },
    "dretch": {
        "name": "Dretch", "size": "small", "type": "fiend", "ac": 11, "hp": 18, "cr": "1/4", "speed": 20,
        "abilities": _ab(12, 11, 12, 5, 8, 3), "resist": ["cold", "fire", "lightning"], "immune": ["poison"],
        "condition_immune": ["poisoned"], "attacks": [_atk("Rend", 3, "1d6+1", "slashing")],
        "specials": [{"name": "Fetid Cloud", "instead": True, "uses": 1, "save": "CON", "dc": 11,
                      "area": "10-foot emanation", "condition": "poisoned", "with": "reeking", "rounds": 1}],
    },
    "pseudodragon": {
        "name": "Pseudodragon", "size": "tiny", "type": "dragon", "ac": 14, "hp": 10, "cr": "1/4", "speed": 15,
        "fly": 60, "abilities": _ab(6, 15, 13, 10, 12, 10), "traits": ["magic resistance"], "multiattack": 2,
        "attacks": [_atk("Bite", 4, "1d4+2", "piercing")],
        "specials": [{"name": "Sting", "instead": True, "save": "CON", "dc": 12, "reach": 5, "damage": "2d4",
                      "type": "poison", "condition": "poisoned", "minutes": 60, "by5": {"with": "unconscious"}}],
    },
    "steam mephit": {
        "name": "Steam Mephit", "size": "small", "type": "elemental", "ac": 10, "hp": 17, "cr": "1/4", "fly": 30,
        "abilities": _ab(5, 11, 10, 11, 10, 12), "immune": ["fire", "poison"],
        "condition_immune": ["exhaustion", "poisoned"], "traits": ["blurred form"],
        "death_burst": {"save": "DEX", "dc": 10, "damage": "2d4", "type": "fire", "area": "5-foot emanation"},
        "attacks": [_atk("Claw", 2, "1d4", "slashing", extra=[["1d4", "fire"]])],
        "specials": [{"name": "Steam Breath", "recharge": 6, "save": "CON", "dc": 10, "area": "15-foot cone",
                      "damage": "2d4", "type": "fire", "half": True, "steam": True}],
    },
    "dust mephit": {
        "name": "Dust Mephit", "size": "small", "type": "elemental", "ac": 12, "hp": 17, "cr": "1/2", "fly": 30,
        "abilities": _ab(5, 14, 10, 9, 11, 10), "vulnerable": ["fire"], "immune": ["poison"],
        "condition_immune": ["exhaustion", "poisoned"],
        "death_burst": {"save": "DEX", "dc": 10, "damage": "2d4", "type": "bludgeoning", "area": "5-foot emanation"},
        "attacks": [_atk("Claw", 4, "1d4+2", "slashing")],
        "specials": [{"name": "Blinding Breath", "instead": True, "recharge": 6, "save": "DEX", "dc": 10,
                      "area": "15-foot cone", "condition": "blinded", "its_turn": "end"},
                     {"name": "Sleep", "instead": True, "spell": True, "uses": 1, "save": "WIS", "dc": 10, "reach": 60,
                      "condition": "incapacitated", "wakes": True, "concentration": True, "unless": "elf",
                      "worse": {"condition": "unconscious", "rounds": 9, "wakes": True}}],
    },
    "ice mephit": {
        "name": "Ice Mephit", "size": "small", "type": "elemental", "ac": 11, "hp": 21, "cr": "1/2", "fly": 30,
        "abilities": _ab(7, 13, 10, 9, 11, 12), "vulnerable": ["fire"], "immune": ["cold", "poison"],
        "condition_immune": ["exhaustion", "poisoned"],
        "death_burst": {"save": "CON", "dc": 10, "damage": "2d4", "type": "cold", "area": "5-foot emanation"},
        "attacks": [_atk("Claw", 3, "1d4+1", "slashing", extra=[["1d4", "cold"]])],
        "specials": [{"name": "Frost Breath", "recharge": 6, "save": "CON", "dc": 10, "area": "15-foot cone",
                      "damage": "3d4", "type": "cold", "half": True}],
    },
    "magma mephit": {
        "name": "Magma Mephit", "size": "small", "type": "elemental", "ac": 11, "hp": 18, "cr": "1/2", "fly": 30,
        "abilities": _ab(8, 12, 12, 7, 10, 10), "vulnerable": ["cold"], "immune": ["fire", "poison"],
        "condition_immune": ["exhaustion", "poisoned"],
        "death_burst": {"save": "DEX", "dc": 11, "damage": "2d6", "type": "fire", "area": "5-foot emanation"},
        "attacks": [_atk("Claw", 3, "1d4+1", "slashing", extra=[["1d6", "fire"]])],
        "specials": [{"name": "Fire Breath", "recharge": 6, "save": "DEX", "dc": 11, "area": "15-foot cone",
                      "damage": "2d6", "type": "fire", "half": True}],
    },
    "magmin": {
        "name": "Magmin", "size": "small", "type": "elemental", "ac": 14, "hp": 13, "cr": "1/2",
        "abilities": _ab(7, 15, 12, 8, 11, 10), "immune": ["fire"],
        "death_burst": {"save": "DEX", "dc": 11, "damage": "2d6", "type": "fire", "area": "10-foot emanation"},
        "attacks": [_atk("Touch", 4, "2d4+2", "fire", on_hit={"burning": True})],
    },
    "satyr": {
        "name": "Satyr", "type": "fey", "ac": 13, "hp": 31, "cr": "1/2", "speed": 40,
        "abilities": _ab(12, 16, 11, 12, 10, 14), "traits": ["magic resistance"],
        "attacks": [_atk("Hooves", 5, "1d4+3", "bludgeoning", on_hit={"push": True, "max_size": "medium"})],
        "specials": [{"name": "Mockery", "instead": True, "afar": True, "save": "WIS", "dc": 12, "reach": 90,
                      "damage": "1d6+2", "type": "psychic"}],
    },
    "troll limb": {
        "name": "Troll Limb", "size": "small", "type": "giant", "ac": 13, "hp": 14, "cr": "1/2", "speed": 20,
        "abilities": _ab(18, 12, 10, 1, 9, 1), "regenerates": 5, "traits": ["regrows"],
        "attacks": [_atk("Rend", 6, "2d4+4", "slashing")],
    },
    "death dog": {
        "name": "Death Dog", "type": "monstrosity", "ac": 12, "hp": 39, "cr": "1", "speed": 40,
        "abilities": _ab(15, 14, 14, 3, 13, 6), "multiattack": 2,
        "condition_immune": ["blinded", "charmed", "deafened", "frightened", "stunned", "unconscious"],
        "attacks": [_atk("Bite", 4, "1d4+2", "piercing", on_hit={"condition": "poisoned", "save": "CON", "dc": 12,
                                                                 "disease": "1d10"})],
    },
    "darkmantle": {
        "name": "Darkmantle", "size": "small", "type": "aberration", "ac": 11, "hp": 22, "cr": "1/2", "speed": 10,
        "fly": 30, "abilities": _ab(16, 12, 13, 2, 10, 5),
        "attacks": [_atk("Crush", 5, "1d6+3", "bludgeoning", on_hit={"attach": {"dc": 13, "covers": True}})],
    },
    "gray ooze": {
        "name": "Gray Ooze", "type": "ooze", "ac": 9, "hp": 22, "cr": "1/2", "speed": 10,
        "abilities": _ab(12, 6, 16, 1, 6, 2), "resist": ["acid", "cold", "fire"],
        "condition_immune": ["blinded", "charmed", "deafened", "exhaustion", "frightened", "grappled", "prone",
                             "restrained"], "traits": ["corrosive form"],
        "attacks": [_atk("Pseudopod", 3, "2d8+1", "acid", on_hit={"corrode": "armor"})],
    },
    "rust monster": {
        "name": "Rust Monster", "type": "monstrosity", "ac": 14, "hp": 33, "cr": "1/2", "speed": 40,
        "abilities": _ab(13, 12, 13, 2, 13, 6), "attacks": [_atk("Bite", 3, "1d8+1", "piercing")],
        "specials": [{"name": "Antennae", "also": True, "times": 2, "corrode": True, "save": "DEX", "dc": 11,
                      "reach": 5},
                     {"name": "Reflexive Antennae", "reaction": True, "antennae": True}],
    },
    "shadow": {
        "name": "Shadow", "type": "undead", "ac": 12, "hp": 27, "cr": "1/2", "speed": 40,
        "abilities": _ab(6, 14, 13, 6, 10, 8), "resist": ["acid", "cold", "fire", "lightning", "thunder"],
        "vulnerable": ["radiant"], "immune": ["necrotic", "poison"],
        "condition_immune": ["exhaustion", "frightened", "grappled", "paralyzed", "petrified", "poisoned", "prone",
                             "restrained", "unconscious"],
        "attacks": [_atk("Draining Swipe", 4, "1d6+2", "necrotic", on_hit={"sap_str": "1d4"})],
    },
    "imp": {
        "name": "Imp", "size": "tiny", "type": "fiend", "ac": 13, "hp": 21, "cr": "1", "speed": 20, "fly": 40,
        "abilities": _ab(6, 17, 13, 11, 12, 14), "resist": ["cold"], "immune": ["fire", "poison"],
        "condition_immune": ["poisoned"], "traits": ["magic resistance"],
        "attacks": [_atk("Sting", 5, "1d6+3", "piercing", extra=[["2d6", "poison"]])],
        "specials": [{"name": "Invisibility", "instead": True, "spell": True, "invisible": True,
                      "concentration": True}],
    },
    "quasit": {
        "name": "Quasit", "size": "tiny", "type": "fiend", "ac": 13, "hp": 25, "cr": "1", "speed": 40,
        "abilities": _ab(5, 17, 10, 7, 10, 10), "resist": ["cold", "fire", "lightning"], "immune": ["poison"],
        "condition_immune": ["poisoned"], "traits": ["magic resistance"],
        "attacks": [_atk("Rend", 5, "1d4+3", "slashing", on_hit={"condition": "poisoned", "its_turn": True})],
        "specials": [{"name": "Scare", "instead": True, "uses": 1, "save": "WIS", "dc": 10, "reach": 20,
                      "condition": "frightened", "repeat": True, "rounds": 10},
                     {"name": "Invisibility", "instead": True, "spell": True, "invisible": True,
                      "concentration": True}],
    },
    "specter": {
        "name": "Specter", "type": "undead", "ac": 12, "hp": 22, "cr": "1", "fly": 50, "hover": True,
        "abilities": _ab(1, 14, 11, 10, 10, 11),
        "resist": ["acid", "bludgeoning", "cold", "fire", "lightning", "piercing", "slashing", "thunder"],
        "immune": ["necrotic", "poison"],
        "condition_immune": ["charmed", "exhaustion", "grappled", "paralyzed", "petrified", "poisoned", "prone",
                             "restrained", "unconscious"],
        "attacks": [_atk("Life Drain", 4, "2d6", "necrotic", on_hit={"drain": True})],
    },
    "sphinx of wonder": {
        "name": "Sphinx of Wonder", "size": "tiny", "type": "celestial", "ac": 13, "hp": 24, "cr": "1", "speed": 20,
        "fly": 40, "abilities": _ab(6, 17, 13, 15, 12, 11), "resist": ["necrotic", "psychic", "radiant"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Rend", 5, "1d4+3", "slashing", extra=[["2d6", "radiant"]])],
        "specials": [{"name": "Burst of Ingenuity", "reaction": True, "ingenuity": True, "uses": 2}],
    },
    "spy": {
        "name": "Spy", "type": "humanoid", "ac": 12, "hp": 27, "cr": "1",
        "abilities": _ab(10, 15, 10, 12, 14, 16), "traits": ["nimble escape"],
        "attacks": [_atk("Shortsword", 4, "1d6+2", "piercing", extra=[["2d6", "poison"]]),
                    _atk("Hand Crossbow", 4, "1d6+2", "piercing", True, extra=[["2d6", "poison"]])],
    },
    "azer sentinel": {
        "name": "Azer Sentinel", "type": "elemental", "ac": 17, "hp": 39, "cr": "2",
        "abilities": _ab(17, 12, 15, 12, 13, 10), "saves": {"CON": 4}, "immune": ["fire", "poison"],
        "condition_immune": ["poisoned"], "traits": ["fire aura"],
        "attacks": [_atk("Burning Hammer", 5, "1d10+3", "bludgeoning", extra=[["1d6", "fire"]])],
    },
    "bandit captain": {
        "name": "Bandit Captain", "type": "humanoid", "ac": 15, "hp": 52, "cr": "2", "multiattack": 2,
        "abilities": _ab(15, 16, 14, 14, 11, 14), "saves": {"STR": 4, "DEX": 5, "WIS": 2},
        "attacks": [_atk("Scimitar", 5, "1d6+3", "slashing"), _atk("Pistol", 5, "1d10+3", "piercing", True)],
        "specials": [PARRY],
    },
    "berserker": {
        "name": "Berserker", "type": "humanoid", "ac": 13, "hp": 67, "cr": "2",
        "abilities": _ab(16, 12, 17, 9, 11, 9), "traits": ["bloodied frenzy"],
        "attacks": [_atk("Greataxe", 5, "1d12+3", "slashing")],
    },
    "centaur trooper": {
        "name": "Centaur Trooper", "size": "large", "type": "fey", "ac": 16, "hp": 45, "cr": "2", "speed": 50,
        "abilities": _ab(18, 14, 14, 9, 13, 11), "multiattack": 2,
        "attacks": [_atk("Pike", 6, "1d10+4", "piercing", reach=10), _atk("Longbow", 4, "1d8+2", "piercing", True)],
        "specials": [{"name": "Trampling Charge", "bonus": True, "trample": True, "recharge": 5, "save": "STR",
                      "dc": 14, "damage": "1d6+4", "type": "bludgeoning", "condition": "prone", "reach": 5,
                      "max_size": "medium"}],
    },
    "ettercap": {
        "name": "Ettercap", "type": "monstrosity", "ac": 13, "hp": 44, "cr": "2",
        "abilities": _ab(14, 15, 13, 7, 12, 8), "multiattack": 2, "sequence": ["Bite", "Claw"],
        "attacks": [_atk("Bite", 4, "1d6+2", "piercing", extra=[["1d4", "poison"]],
                         on_hit={"condition": "poisoned", "its_turn": True}),
                    _atk("Claw", 4, "2d4+2", "slashing")],
        "specials": [{"name": "Web Strand", "recharge": 5, "save": "DEX", "dc": 12, "reach": 30,
                      "condition": "restrained", "web": WEB}],
    },
    "ghast": {
        "name": "Ghast", "type": "undead", "ac": 13, "hp": 36, "cr": "2",
        "abilities": _ab(16, 17, 10, 11, 10, 8), "saves": {"WIS": 2}, "resist": ["necrotic"], "immune": ["poison"],
        "condition_immune": ["charmed", "exhaustion", "poisoned"],
        "attacks": [_atk("Bite", 5, "1d8+3", "piercing", extra=[["2d8", "necrotic"]]),
                    _atk("Claw", 5, "2d6+3", "slashing", on_hit={"condition": "paralyzed", "save": "CON", "dc": 10,
                                                                 "rounds": 1})],
        "specials": [{"name": "Stench", "aura": True, "near": True, "uses": 1, "save": "CON", "dc": 10,
                      "condition": "poisoned", "types": ["beast", "humanoid"],
                      "desc": "the reek of rotting flesh turns your stomach."}],
    },
    "giant boar": {
        "name": "Giant Boar", "size": "large", "type": "beast", "ac": 13, "hp": 42, "cr": "2", "speed": 40,
        "abilities": _ab(17, 10, 16, 2, 7, 5), "saves": {"STR": 5}, "traits": ["bloodied fury"],
        "attacks": [_atk("Gore", 5, "2d6+3", "piercing", charge={"extra": "2d6", "type": "piercing",
                                                                  "max_size": "large"})],
    },
    "wererat": {
        "name": "Wererat", "type": "monstrosity", "ac": 13, "hp": 60, "cr": "2", "multiattack": 2,
        "abilities": _ab(10, 16, 12, 11, 10, 8),
        "attacks": [_atk("Scratch", 5, "1d6+3", "slashing"), _atk("Hand Crossbow", 5, "1d6+3", "piercing", True),
                    {**_atk("Bite", 5, "2d4+3", "piercing", on_hit={"curse": "lycanthropy", "save": "CON", "dc": 11}),
                     "one": True}],
    },
    "animated rug of smothering": {
        "name": "Animated Rug of Smothering", "size": "large", "type": "construct", "ac": 12, "hp": 27, "cr": "2",
        "speed": 10, "abilities": _ab(17, 14, 10, 1, 3, 1), "immune": ["poison", "psychic"],
        "condition_immune": ["charmed", "deafened", "exhaustion", "frightened", "paralyzed", "petrified",
                             "poisoned"], "traits": ["damage transfer"],
        "attacks": [_atk("Smother", 5, "2d6+3", "bludgeoning",
                         on_hit={"grapple": 13, "max_size": "medium", "holds": "restrained", "more": ["blinded"],
                                 "smother": "2d6+3"})],
    },
    "earth elemental": {
        "name": "Earth Elemental", "size": "large", "type": "elemental", "ac": 17, "hp": 147, "cr": "5",
        "multiattack": 2, "abilities": _ab(20, 8, 20, 5, 10, 5), "vulnerable": ["thunder"], "immune": ["poison"],
        "condition_immune": ["exhaustion", "paralyzed", "petrified", "poisoned", "unconscious"],
        "attacks": [_atk("Slam", 8, "2d8+5", "bludgeoning", reach=10),
                    _atk("Rock Launch", 8, "1d6+5", "bludgeoning", True,
                         on_hit={"condition": "prone", "max_size": "large"})],
    },
    "drider": {
        "name": "Drider", "size": "large", "type": "monstrosity", "ac": 19, "hp": 123, "cr": "6", "multiattack": 3,
        "abilities": _ab(16, 19, 18, 13, 16, 12),
        "attacks": [_atk("Foreleg", 7, "2d8+4", "piercing", reach=10),
                    _atk("Poison Burst", 6, "3d6+3", "poison", True)],
        "specials": [{"name": "Web", "bonus": True, "recharge": 5, "spell": True, "save": "DEX", "dc": 14,
                      "reach": 60, "condition": "restrained", "vines": True, "concentration": True}],
    },
    "elephant": {
        "name": "Elephant", "size": "huge", "type": "beast", "ac": 12, "hp": 76, "cr": "4", "speed": 40,
        "multiattack": 2, "abilities": _ab(22, 9, 17, 3, 11, 6),
        "attacks": [_atk("Gore", 8, "2d8+6", "piercing", charge={"max_size": "huge"})],
        "specials": [{"name": "Trample", "bonus": True, "late": True, "needs_condition": "prone", "save": "DEX",
                      "dc": 16, "reach": 5, "damage": "2d10+6", "type": "bludgeoning", "half_on_save": True}],
    },
    "fire elemental": {
        "name": "Fire Elemental", "size": "large", "type": "elemental", "ac": 13, "hp": 93, "cr": "5", "speed": 50,
        "multiattack": 2, "abilities": _ab(10, 17, 16, 6, 10, 7), "resist": ["bludgeoning", "piercing", "slashing"],
        "immune": ["fire", "poison"], "condition_immune": ELEMENTAL_IMMUNE,
        "traits": ["fire aura"], "aura_burns": True,
        "attacks": [_atk("Burn", 6, "2d6+3", "fire", on_hit={"burning": True})],
    },
    "flesh golem": {
        "name": "Flesh Golem", "type": "construct", "ac": 9, "hp": 127, "cr": "5", "multiattack": 2,
        "abilities": _ab(19, 9, 18, 6, 10, 5), "immune": ["lightning", "poison"],
        "condition_immune": ["charmed", "exhaustion", "frightened", "paralyzed", "petrified", "poisoned"],
        "traits": ["aversion to fire", "lightning absorption", "magic resistance"],
        "attacks": [_atk("Slam", 7, "2d8+4", "bludgeoning", extra=[("1d8", "lightning")])],
    },
    "gelatinous cube": {
        "name": "Gelatinous Cube", "size": "large", "type": "ooze", "ac": 6, "hp": 63, "cr": "2", "speed": 15,
        "abilities": _ab(14, 3, 20, 1, 6, 1), "immune": ["acid"],
        "condition_immune": ["blinded", "charmed", "deafened", "exhaustion", "frightened", "prone"],
        "attacks": [_atk("Pseudopod", 4, "3d6+2", "acid")],
        "specials": [{"name": "Engulf", "instead": True, "max_size": "large", "save": "DEX", "dc": 12,
                      "reach": 5, "damage": "3d6", "type": "acid", "swallow": {"acid": "3d6", "engulf": 12}}],
    },
    "ghost": {
        "name": "Ghost", "type": "undead", "ac": 11, "hp": 45, "cr": "4", "speed": 5, "fly": 40, "hover": True,
        "multiattack": 2, "abilities": _ab(7, 13, 10, 10, 12, 17),
        "resist": ["acid", "bludgeoning", "cold", "fire", "lightning", "piercing", "slashing", "thunder"],
        "immune": ["necrotic", "poison"],
        "condition_immune": ["charmed", "exhaustion", "frightened", "grappled", "paralyzed", "petrified", "poisoned",
                             "prone", "restrained"],
        "attacks": [_atk("Withering Touch", 5, "3d10+3", "necrotic")],
        "specials": [{"name": "Horrific Visage", "instead": True, "save": "WIS", "dc": 13, "area": "60-foot cone",
                      "sight": True, "shrug": True, "damage": "2d6+3", "type": "psychic", "condition": "frightened",
                      "its_turn": True}],
    },
    "gladiator": {
        "name": "Gladiator", "type": "humanoid", "ac": 16, "hp": 112, "cr": "5", "multiattack": 3,
        "abilities": _ab(18, 15, 16, 10, 12, 15), "saves": {"STR": 7, "DEX": 5, "CON": 6, "WIS": 4},
        "attacks": [_atk("Spear", 7, "2d6+4", "piercing", thrown=True)],
        "specials": [{"name": "Shield Bash", "replaces": 1, "save": "STR", "dc": 15, "reach": 5, "sees": True,
                      "cond_max_size": "medium", "damage": "2d4+4", "type": "bludgeoning", "condition": "prone"},
                     {**PARRY, "parry": 3}],
    },
    "giant ape": {
        "name": "Giant Ape", "size": "huge", "type": "beast", "ac": 12, "hp": 168, "cr": "7", "speed": 40,
        "multiattack": 2, "abilities": _ab(23, 14, 18, 5, 12, 7),
        "attacks": [_atk("Fist", 9, "3d10+6", "bludgeoning", reach=10)],
        "specials": [{"name": "Boulder Toss", "instead": True, "recharge": 6, "afar": True, "save": "DEX", "dc": 17,
                      "reach": 90, "damage": "7d6", "type": "bludgeoning", "half_on_save": True,
                      "condition": "prone", "cond_max_size": "large"}],
    },
    "gibbering mouther": {
        "name": "Gibbering Mouther", "type": "aberration", "ac": 9, "hp": 52, "cr": "2", "speed": 20, "swim": 20,
        "abilities": _ab(10, 8, 16, 3, 10, 6), "condition_immune": ["prone"],
        "attacks": [_atk("Bite", 2, "2d6", "piercing", on_hit={"condition": "prone", "max_size": "medium",
                                                                "absorbs": True})],
        "specials": [{"name": "Gibbering", "aura": True, "gibber": True, "near": True, "save": "WIS", "dc": 10,
                      "desc": "its mouths babble madness at you, and your mind slips."},
                     {"name": "Blinding Spittle", "instead": True, "recharge": 5, "save": "DEX", "dc": 10,
                      "reach": 30, "area": "10-foot-radius sphere", "damage": "2d6", "type": "radiant",
                      "condition": "blinded", "its_turn": "end"}],
    },
    "mimic": {
        "name": "Mimic", "type": "monstrosity", "ac": 12, "hp": 58, "cr": "2", "speed": 20,
        "abilities": _ab(17, 12, 15, 5, 13, 8), "immune": ["acid"], "condition_immune": ["prone"],
        "attacks": [_atk("Bite", 5, "1d8+3", "piercing", extra=[["1d8", "acid"]], adv_vs_grappled=True,
                         grappled_damage="2d8+3"),
                    _atk("Pseudopod", 5, "1d8+3", "bludgeoning", extra=[["1d8", "acid"]],
                         on_hit={"grapple": 13, "max_size": "large", "sticky": True})],
    },
    "ochre jelly": {
        "name": "Ochre Jelly", "size": "large", "type": "ooze", "ac": 8, "hp": 52, "cr": "2", "speed": 20,
        "abilities": _ab(15, 6, 14, 2, 6, 1), "resist": ["acid"], "immune": ["lightning", "slashing"],
        "condition_immune": ["charmed", "deafened", "exhaustion", "frightened", "grappled", "prone", "restrained"],
        "traits": ["split"],
        "attacks": [_atk("Pseudopod", 4, "3d6+2", "acid")],
    },
    "basilisk": {
        "name": "Basilisk", "type": "monstrosity", "ac": 15, "hp": 52, "cr": "3", "speed": 20,
        "abilities": _ab(16, 8, 15, 2, 8, 7),
        "attacks": [_atk("Bite", 5, "2d6+3", "piercing", extra=[["2d6", "poison"]])],
        "specials": [{"name": "Petrifying Gaze", "bonus": True, "recharge": 4, "save": "CON", "dc": 12,
                      "area": "30-foot cone", "condition": "restrained", "worse": {"condition": "petrified"}}],
    },
    "bearded devil": {
        "name": "Bearded Devil", "type": "fiend", "ac": 13, "hp": 58, "cr": "3", "multiattack": 2,
        "sequence": ["Beard", "Infernal Glaive"], "abilities": _ab(16, 15, 15, 9, 11, 14),
        "saves": {"STR": 5, "CON": 4, "CHA": 4}, "resist": ["cold"], "immune": ["fire", "poison"],
        "condition_immune": ["frightened", "poisoned"], "traits": ["magic resistance"],
        "attacks": [_atk("Beard", 5, "1d8+3", "piercing", on_hit={"condition": "poisoned", "its_turn": True,
                                                                  "no_heal": True}),
                    _atk("Infernal Glaive", 5, "1d10+3", "slashing", reach=10,
                         on_hit={"wound": "1d10", "save": "CON", "dc": 12})],
    },
    "air elemental": {
        "name": "Air Elemental", "size": "large", "type": "elemental", "ac": 15, "hp": 90, "cr": "5", "speed": 10,
        "fly": 90, "hover": True, "multiattack": 2, "abilities": _ab(14, 20, 14, 6, 10, 6),
        "resist": ["bludgeoning", "lightning", "piercing", "slashing"], "immune": ["poison", "thunder"],
        "condition_immune": ELEMENTAL_IMMUNE,
        "attacks": [_atk("Thunderous Slam", 8, "2d8+5", "thunder", reach=10)],
        "specials": [{"name": "Whirlwind", "instead": True, "recharge": 4, "save": "STR", "dc": 13, "reach": 5,
                      "max_size": "medium", "damage": "4d10+2", "type": "thunder", "half_on_save": True,
                      "push": True, "condition": "prone"}],
    },
    "barbed devil": {
        "name": "Barbed Devil", "type": "fiend", "ac": 15, "hp": 110, "cr": "5", "multiattack": 2,
        "abilities": _ab(16, 17, 18, 12, 14, 14), "saves": {"STR": 6, "CON": 7, "WIS": 5, "CHA": 5},
        "resist": ["cold"], "immune": ["fire", "poison"], "condition_immune": ["poisoned"],
        "traits": ["barbed hide", "magic resistance"],
        "attacks": [{**_atk("Claws", 6, "2d6+3", "piercing", on_hit={"grapple": 13, "max_size": "large"}), "one": True,
                     "first": True},
                    _atk("Tail", 6, "2d10+3", "slashing", reach=10), _atk("Hurl Flame", 5, "5d6", "fire", True)],
    },
    "black pudding": {
        "name": "Black Pudding", "size": "large", "type": "ooze", "ac": 7, "hp": 68, "cr": "4", "speed": 20,
        "abilities": _ab(16, 5, 16, 1, 6, 1), "immune": ["acid", "cold", "lightning", "slashing"],
        "condition_immune": ["charmed", "deafened", "exhaustion", "frightened", "grappled", "prone", "restrained"],
        "traits": ["corrosive form", "acid body", "split"],
        "attacks": [_atk("Dissolving Pseudopod", 5, "4d6+3", "acid", reach=10, on_hit={"corrode": "armor"})],
    },
    "bulette": {
        "name": "Bulette", "size": "large", "type": "monstrosity", "ac": 17, "hp": 94, "cr": "5", "speed": 40,
        "multiattack": 2, "abilities": _ab(19, 11, 21, 2, 10, 5),
        "attacks": [_atk("Bite", 7, "2d12+4", "piercing")],
        "specials": [{"name": "Deadly Leap", "instead": True, "save": "DEX", "dc": 15, "reach": 15,
                      "max_size": "large", "damage": "3d12", "type": "bludgeoning", "half_on_save": True,
                      "condition": "prone"}],
    },
    "chimera": {
        "name": "Chimera", "size": "large", "type": "monstrosity", "ac": 14, "hp": 114, "cr": "6", "fly": 60,
        "multiattack": 3, "abilities": _ab(19, 11, 19, 3, 14, 10), "sequence": ["Ram", "Bite", "Claw"],
        "attacks": [_atk("Ram", 7, "1d12+4", "bludgeoning", on_hit={"condition": "prone", "max_size": "medium"}),
                    {**_atk("Bite", 7, "2d6+4", "piercing"), "adv_extra": "2d6"},
                    _atk("Claw", 7, "1d6+4", "slashing")],
        "specials": [{"name": "Fire Breath", "replaces": 1, "recharge": 5, "save": "DEX", "dc": 15,
                      "area": "15-foot cone", "damage": "7d8", "type": "fire", "half": True}],
    },
    "bugbear stalker": {
        "name": "Bugbear Stalker", "type": "fey", "ac": 15, "hp": 65, "cr": "3", "multiattack": 2,
        "abilities": _ab(17, 14, 14, 11, 12, 11), "saves": {"CON": 4, "WIS": 3},
        "attacks": [_atk("Javelin", 5, "3d6+3", "piercing", thrown=True, reach=10),
                    _atk("Morningstar", 5, "2d8+3", "piercing", reach=10, adv_vs_grappled=True)],
        "specials": [{"name": "Quick Grapple", "bonus": True, "save": "DEX", "dc": 13, "grapple": 13,
                      "max_size": "medium"}],
    },
    "doppelganger": {
        "name": "Doppelganger", "type": "monstrosity", "ac": 14, "hp": 52, "cr": "3", "multiattack": 2,
        "abilities": _ab(11, 18, 14, 11, 12, 14), "condition_immune": ["charmed"],
        "attacks": [_atk("Slam", 6, "2d6+4", "bludgeoning", first_round=True)],
        "specials": [{"name": "Unsettling Visage", "also": True, "recharge": 6, "save": "WIS", "dc": 12,
                      "area": "15-foot emanation", "sight": True, "condition": "frightened", "repeat": True,
                      "minutes": 1}],
    },
    "hobgoblin captain": {
        "name": "Hobgoblin Captain", "type": "fey", "ac": 17, "hp": 58, "cr": "3", "multiattack": 2,
        "abilities": _ab(15, 14, 14, 12, 10, 13), "traits": ["aura of authority"],
        "attacks": [_atk("Greatsword", 4, "2d6+2", "slashing", extra=[["1d6", "poison"]]),
                    _atk("Longbow", 4, "1d8+2", "piercing", True, extra=[["2d4", "poison"]])],
    },
    "invisible stalker": {
        "name": "Invisible Stalker", "size": "large", "type": "elemental", "ac": 14, "hp": 97, "cr": "6",
        "speed": 50, "fly": 50, "hover": True, "multiattack": 3, "abilities": _ab(16, 19, 14, 10, 15, 11),
        "resist": ["bludgeoning", "piercing", "slashing"], "immune": ["poison"], "condition_immune": ELEMENTAL_IMMUNE,
        "traits": ["invisibility"],
        "attacks": [_atk("Wind Swipe", 7, "2d6+4", "force")],
        "specials": [{"name": "Vortex", "replaces": 1, "save": "CON", "dc": 14, "reach": 5, "max_size": "large",
                      "damage": "1d8+3", "type": "thunder", "grapple": 13, "pounds": "2d6"}],
    },
    "knight": {
        "name": "Knight", "type": "humanoid", "ac": 18, "hp": 52, "cr": "3", "multiattack": 2,
        "abilities": _ab(16, 11, 14, 11, 11, 15), "saves": {"CON": 4, "WIS": 2}, "condition_immune": ["frightened"],
        "attacks": [_atk("Greatsword", 5, "2d6+3", "slashing", extra=[["1d8", "radiant"]]),
                    _atk("Heavy Crossbow", 2, "2d10", "piercing", True, extra=[["1d8", "radiant"]])],
        "specials": [PARRY],
    },
    "gorgon": {
        "name": "Gorgon", "size": "large", "type": "construct", "ac": 19, "hp": 114, "cr": "5", "speed": 40,
        "abilities": _ab(20, 11, 18, 2, 12, 7), "condition_immune": ["exhaustion", "petrified"],
        "attacks": [_atk("Gore", 8, "2d12+5", "piercing", charge={"max_size": "large"})],
        "specials": [{"name": "Petrifying Breath", "instead": True, "recharge": 5, "save": "CON", "dc": 15,
                      "area": "30-foot cone", "condition": "restrained", "worse": {"condition": "petrified"}},
                     {"name": "Trample", "bonus": True, "late": True, "needs_condition": "prone", "save": "DEX",
                      "dc": 16, "reach": 5, "damage": "2d10+5", "type": "bludgeoning", "half_on_save": True}],
    },
    "half-dragon": {
        "name": "Half-Dragon", "type": "dragon", "ac": 18, "hp": 105, "cr": "5", "speed": 40, "multiattack": 2,
        "abilities": _ab(19, 14, 16, 10, 15, 14), "saves": {"DEX": 5, "WIS": 5}, "resist": ["fire"],
        "attacks": [_atk("Claw", 7, "1d4+4", "slashing", reach=10, extra=[("2d6", "fire")])],
        "specials": [{"name": "Dragon's Breath", "recharge": 5, "save": "DEX", "dc": 14, "area": "30-foot cone",
                      "damage": "8d6", "type": "fire", "half": True}],
    },
    "mammoth": {
        "name": "Mammoth", "size": "huge", "type": "beast", "ac": 13, "hp": 126, "cr": "6", "speed": 50,
        "multiattack": 2, "abilities": _ab(24, 9, 21, 3, 11, 6), "saves": {"STR": 10, "CON": 8},
        "attacks": [_atk("Gore", 10, "2d10+7", "piercing", reach=10, charge={"max_size": "huge"})],
        "specials": [{"name": "Trample", "bonus": True, "late": True, "needs_condition": "prone", "save": "DEX",
                      "dc": 18, "reach": 5, "damage": "4d10+7", "type": "bludgeoning", "half_on_save": True}],
    },
    "medusa": {
        "name": "Medusa", "type": "monstrosity", "ac": 15, "hp": 127, "cr": "6", "multiattack": 3,
        "abilities": _ab(10, 17, 16, 12, 13, 15), "saves": {"WIS": 4}, "or_ranged": True,
        "sequence": ["Claw", "Claw", "Snake Hair"],
        "attacks": [_atk("Claw", 6, "2d6+3", "slashing"),
                    _atk("Snake Hair", 6, "1d4+3", "piercing", extra=[("4d6", "poison")]),
                    _atk("Poison Ray", 5, "2d8+2", "poison", True)],
        "specials": [{"name": "Petrifying Gaze", "bonus": True, "recharge": 5, "save": "CON", "dc": 13,
                      "area": "30-foot cone", "condition": "restrained", "worse": {"condition": "petrified"}}],
    },
    "mummy": {
        "name": "Mummy", "type": "undead", "ac": 11, "hp": 58, "cr": "3", "speed": 20, "multiattack": 2,
        "abilities": _ab(16, 8, 15, 6, 12, 12), "saves": {"WIS": 3}, "vulnerable": ["fire"],
        "immune": ["necrotic", "poison"],
        "condition_immune": ["charmed", "exhaustion", "frightened", "paralyzed", "poisoned"],
        "attacks": [_atk("Rotting Fist", 5, "1d10+3", "bludgeoning", extra=[["3d6", "necrotic"]],
                         on_hit={"rot": True, "absorbs": "dust"})],
        "specials": [{"name": "Dreadful Glare", "also": True, "save": "WIS", "dc": 11, "reach": 60,
                      "condition": "frightened", "its_turn": "end", "shrug": True}],
    },
    "nightmare": {
        "name": "Nightmare", "size": "large", "type": "fiend", "ac": 13, "hp": 68, "cr": "3", "speed": 60,
        "fly": 90, "hover": True, "abilities": _ab(18, 15, 16, 10, 13, 15), "immune": ["fire"],
        "attacks": [_atk("Hooves", 6, "2d8+4", "bludgeoning", extra=[["3d6", "fire"]])],
    },
    "otyugh": {
        "name": "Otyugh", "size": "large", "type": "aberration", "ac": 14, "hp": 104, "cr": "5", "multiattack": 3,
        "abilities": _ab(16, 11, 19, 6, 13, 6), "saves": {"CON": 7}, "sequence": ["Bite", "Tentacle", "Tentacle"],
        "attacks": [_atk("Bite", 6, "2d8+3", "piercing",
                         on_hit={"sick": {"save": "CON", "dc": 15, "drain": "1d10"}}),
                    _atk("Tentacle", 6, "2d8+3", "piercing", reach=10, on_hit={"grapple": 13, "max_size": "medium"})],
        "specials": [{"name": "Tentacle Slam", "instead": True, "needs_grappled": True, "save": "CON", "dc": 14,
                      "reach": 10, "damage": "3d8+3", "type": "bludgeoning", "half_on_save": True,
                      "condition": "stunned", "its_turn": True}],
    },
    "pirate captain": {
        "name": "Pirate Captain", "type": "humanoid", "ac": 17, "hp": 84, "cr": "6", "multiattack": 3,
        "abilities": _ab(10, 18, 14, 10, 14, 17), "saves": {"STR": 3, "DEX": 7, "WIS": 5, "CHA": 6},
        "attacks": [{**_atk("Rapier", 7, "2d8+4", "piercing"), "then_adv": True},
                    _atk("Pistol", 7, "2d10+4", "piercing", True)],
        "specials": [{"name": "Captain's Charm", "bonus": True, "save": "WIS", "dc": 14, "reach": 30, "sees": True,
                      "condition": "charmed", "its_turn": True},
                     {"name": "Riposte", "reaction": True, "parry": 3, "riposte": "Rapier"}],
    },
    "phase spider": {
        "name": "Phase Spider", "size": "large", "type": "monstrosity", "ac": 14, "hp": 45, "cr": "3",
        "multiattack": 2, "abilities": _ab(15, 16, 12, 6, 10, 6),
        "attacks": [_atk("Bite", 5, "1d10+3", "piercing", extra=[["2d8", "poison"]], on_hit={"stabilizes": True})],
    },
    "salamander": {
        "name": "Salamander", "size": "large", "type": "elemental", "ac": 15, "hp": 90, "cr": "5", "multiattack": 2,
        "abilities": _ab(18, 14, 15, 11, 10, 12), "vulnerable": ["cold"], "immune": ["fire"],
        "traits": ["fire aura"], "aura_dice": "2d6",
        "attacks": [_atk("Flame Spear", 7, "2d8+4", "piercing", thrown=True, extra=[("2d6", "fire")])],
        "specials": [{"name": "Constrict", "replaces": 1, "save": "STR", "dc": 15, "reach": 10, "sees": True,
                      "max_size": "large", "damage": "2d6+4", "type": "bludgeoning", "extra": [("2d6", "fire")],
                      "grapple": 14, "holds": "restrained"}],
    },
    "shambling mound": {
        "name": "Shambling Mound", "size": "large", "type": "plant", "ac": 15, "hp": 110, "cr": "5", "swim": 20,
        "multiattack": 3, "abilities": _ab(18, 8, 16, 5, 10, 5), "resist": ["cold", "fire"], "immune": ["lightning"],
        "condition_immune": ["deafened", "exhaustion"], "traits": ["lightning absorption"],
        "attacks": [_atk("Charged Tendril", 7, "1d6+4", "bludgeoning", reach=10, extra=[("2d4", "lightning")],
                         on_hit={"pull": True, "max_size": "medium"})],
        "specials": [{"name": "Engulf", "replaces": 1, "save": "STR", "dc": 15, "reach": 5, "max_size": "medium",
                      "grapple": 14, "holds": "restrained", "more": ["blinded"], "shocks": "3d6"}],
    },
    "shield guardian": {
        "name": "Shield Guardian", "size": "large", "type": "construct", "ac": 17, "hp": 142, "cr": "7",
        "multiattack": 2, "abilities": _ab(18, 8, 18, 7, 10, 3), "immune": ["poison"], "regenerates": 10,
        "condition_immune": ["charmed", "exhaustion", "frightened", "paralyzed", "petrified", "poisoned"],
        "attacks": [_atk("Fist", 7, "2d6+4", "bludgeoning", reach=10, extra=[("2d6", "force")])],
    },
    "stone giant": {
        "name": "Stone Giant", "size": "huge", "type": "giant", "ac": 17, "hp": 126, "cr": "7", "speed": 40,
        "multiattack": 2, "abilities": _ab(23, 15, 20, 10, 12, 9), "saves": {"DEX": 5, "CON": 8, "WIS": 4},
        "attacks": [_atk("Stone Club", 9, "3d10+6", "bludgeoning", reach=15),
                    _atk("Boulder", 9, "2d8+6", "bludgeoning", True,
                         on_hit={"condition": "prone", "max_size": "large"})],
        "specials": [{"name": "Deflect Missile", "reaction": True, "recharge": 5, "deflect": "1d10+6", "dc": 17}],
    },
    "succubus": {
        "name": "Succubus", "type": "fiend", "ac": 15, "hp": 71, "cr": "4", "fly": 60,
        "abilities": _ab(8, 17, 13, 15, 12, 20), "resist": ["cold", "fire", "poison", "psychic"],
        "attacks": [_atk("Fiendish Touch", 7, "2d10+5", "psychic")],
        "specials": [{"name": "Draining Kiss", "also": True, "either": True, "needs_condition": "charmed",
                      "save": "CON", "dc": 15, "reach": 5, "damage": "3d8", "type": "psychic", "half_on_save": True,
                      "drain": True},
                     {"name": "Charm", "also": True, "either": True, "spell": True, "save": "WIS", "dc": 15,
                      "reach": 60, "condition": "charmed", "concentration": True, "minutes": 480, "save_adv": 1,
                      "hurt_save": {"save": "WIS", "dc": 15}}],
    },
    "troll": {
        "name": "Troll", "size": "large", "type": "giant", "ac": 15, "hp": 94, "cr": "5", "multiattack": 3,
        "abilities": _ab(18, 13, 20, 7, 9, 7), "regenerates": 15, "traits": ["regrows", "loathsome limbs"],
        "attacks": [_atk("Rend", 7, "2d6+4", "slashing", reach=10)],
    },
    "vampire spawn": {
        "name": "Vampire Spawn", "type": "undead", "ac": 16, "hp": 90, "cr": "5", "multiattack": 2,
        "abilities": _ab(16, 16, 16, 11, 10, 12), "saves": {"DEX": 6, "WIS": 3}, "resist": ["necrotic"],
        "attacks": [_atk("Claw", 6, "2d4+3", "slashing", on_hit={"grapple": 13, "max_size": "medium"})],
        "specials": [{"name": "Bite", "also": True, "needs_held": True, "save": "CON", "dc": 14, "reach": 5,
                      "damage": "1d4+3", "type": "piercing", "extra": [("3d6", "necrotic")], "drain": "necrotic",
                      "heals": True}],
    },
    "vampire familiar": {
        "name": "Vampire Familiar", "type": "humanoid", "ac": 15, "hp": 65, "cr": "3", "multiattack": 2,
        "abilities": _ab(17, 16, 15, 10, 10, 14), "saves": {"DEX": 5, "WIS": 2}, "resist": ["necrotic"],
        "condition_immune": ["charmed"],
        "attacks": [_atk("Umbral Dagger", 5, "1d4+3", "piercing", thrown=True, extra=[["3d4", "necrotic"]],
                         on_hit={"stabilizes": True})],
    },
    "warrior veteran": {
        "name": "Warrior Veteran", "type": "humanoid", "ac": 17, "hp": 65, "cr": "3", "multiattack": 2,
        "abilities": _ab(16, 13, 14, 10, 11, 10),
        "attacks": [_atk("Greatsword", 5, "2d6+3", "slashing"), _atk("Heavy Crossbow", 3, "2d10+1", "piercing", True)],
        "specials": [PARRY],
    },
    "vrock": {
        "name": "Vrock", "size": "large", "type": "fiend", "ac": 15, "hp": 152, "cr": "6", "speed": 40, "fly": 60,
        "multiattack": 2, "abilities": _ab(17, 15, 18, 8, 13, 8), "saves": {"DEX": 5, "WIS": 4, "CHA": 2},
        "resist": ["cold", "fire", "lightning"], "immune": ["poison"], "condition_immune": ["poisoned"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Shred", 6, "2d6+3", "piercing", extra=[("3d6", "poison")])],
        "specials": [{"name": "Spores", "instead": True, "recharge": 6, "save": "CON", "dc": 15,
                      "area": "20-foot emanation", "condition": "poisoned", "repeat": True, "festers": "1d10"},
                     {"name": "Stunning Screech", "instead": True, "uses": 1, "save": "CON", "dc": 15,
                      "area": "20-foot emanation", "damage": "3d6", "type": "thunder", "condition": "stunned",
                      "its_turn": "end"}],
    },
    "wereboar": {
        "name": "Wereboar", "type": "monstrosity", "ac": 15, "hp": 97, "cr": "4", "multiattack": 2,
        "abilities": _ab(17, 10, 15, 10, 11, 8),
        "attacks": [_atk("Javelin", 5, "3d6+3", "piercing", thrown=True),
                    _atk("Tusk", 5, "2d6+3", "piercing", charge={"extra": "2d6", "type": "piercing",
                                                                   "max_size": "medium"}),
                    {**_atk("Gore", 5, "2d8+3", "piercing", on_hit={"curse": "lycanthropy", "save": "CON", "dc": 12}),
                     "one": True}],
    },
    "weretiger": {
        "name": "Weretiger", "type": "monstrosity", "ac": 12, "hp": 120, "cr": "4", "multiattack": 2,
        "abilities": _ab(17, 15, 16, 10, 13, 11),
        "attacks": [_atk("Scratch", 5, "2d6+3", "slashing"), _atk("Longbow", 4, "2d8+2", "piercing", True),
                    {**_atk("Bite", 5, "2d8+3", "piercing", on_hit={"curse": "lycanthropy", "save": "CON", "dc": 13}),
                     "one": True}],
    },
    "wraith": {
        "name": "Wraith", "type": "undead", "ac": 13, "hp": 67, "cr": "5", "speed": 5, "fly": 60, "hover": True,
        "abilities": _ab(6, 16, 16, 12, 14, 15),
        "resist": ["acid", "bludgeoning", "cold", "fire", "piercing", "slashing"], "immune": ["necrotic", "poison"],
        "condition_immune": ["charmed", "exhaustion", "grappled", "paralyzed", "petrified", "poisoned", "prone",
                             "restrained", "unconscious"],
        "attacks": [_atk("Life Drain", 6, "4d8+3", "necrotic", on_hit={"drain": True})],
    },
    "xorn": {
        "name": "Xorn", "type": "elemental", "ac": 19, "hp": 84, "cr": "5", "speed": 20, "multiattack": 4,
        "abilities": _ab(17, 10, 22, 11, 10, 11), "immune": ["poison"],
        "condition_immune": ["paralyzed", "petrified", "poisoned"], "sequence": ["Bite", "Claw", "Claw", "Claw"],
        "attacks": [_atk("Bite", 6, "4d6+3", "piercing"), _atk("Claw", 6, "1d10+3", "slashing")],
    },
    "werebear": {
        "name": "Werebear", "type": "monstrosity", "ac": 15, "hp": 135, "cr": "5", "multiattack": 2,
        "abilities": _ab(19, 10, 17, 11, 12, 12),
        "attacks": [_atk("Handaxe", 7, "3d6+4", "slashing", thrown=True), _atk("Rend", 7, "2d8+4", "slashing"),
                    {**_atk("Bite", 7, "2d12+4", "piercing", on_hit={"curse": "lycanthropy", "save": "CON", "dc": 14}),
                     "one": True}],
    },
    "werewolf": {
        "name": "Werewolf", "type": "monstrosity", "ac": 15, "hp": 71, "cr": "3", "multiattack": 2,
        "abilities": _ab(16, 14, 14, 10, 11, 10), "traits": ["pack tactics"],
        "attacks": [_atk("Scratch", 5, "2d6+3", "slashing"), _atk("Longbow", 4, "2d8+2", "piercing", True),
                    {**_atk("Bite", 5, "2d8+3", "piercing", on_hit={"curse": "lycanthropy", "save": "CON", "dc": 12}),
                     "one": True}],
    },
    "will-o'-wisp": {
        "name": "Will-o'-Wisp", "size": "tiny", "type": "undead", "ac": 19, "hp": 27, "cr": "2", "speed": 5,
        "fly": 50, "hover": True, "abilities": _ab(1, 28, 10, 13, 14, 11),
        "resist": ["acid", "bludgeoning", "cold", "fire", "necrotic", "piercing", "slashing"],
        "immune": ["lightning", "poison"],
        "condition_immune": ["exhaustion", "grappled", "paralyzed", "petrified", "poisoned", "prone", "restrained",
                             "unconscious"],
        "attacks": [_atk("Shock", 4, "2d8+2", "lightning")],
        "specials": [{"name": "Consume Life", "bonus": True, "consume": "3d6", "save": "CON", "dc": 10},
                     {"name": "Vanish", "bonus": True, "invisible": True, "concentration": True}],
    },
    "assassin": {
        "name": "Assassin", "type": "humanoid", "ac": 16, "hp": 97, "cr": "8", "multiattack": 3,
        "abilities": _ab(11, 18, 14, 16, 11, 10), "saves": {"DEX": 7, "INT": 6}, "resist": ["poison"],
        "traits": ["evasion", "nimble escape"],
        "attacks": [_atk("Shortsword", 7, "1d6+4", "piercing", extra=[("5d6", "poison")],
                         on_hit={"condition": "poisoned", "its_turn": True}),
                    _atk("Light Crossbow", 7, "1d8+4", "piercing", True, extra=[("6d6", "poison")])],
    },
    "chain devil": {
        "name": "Chain Devil", "type": "fiend", "ac": 15, "hp": 85, "cr": "8", "multiattack": 2,
        "abilities": _ab(18, 15, 18, 11, 12, 14), "saves": {"CON": 7, "WIS": 4},
        "resist": ["bludgeoning", "cold", "piercing", "slashing"], "immune": ["fire", "poison"],
        "condition_immune": ["poisoned"], "traits": ["magic resistance"],
        "attacks": [_atk("Chain", 7, "2d6+4", "slashing", reach=10,
                         on_hit={"grapple": 14, "restrains": True, "max_size": "large"})],
        "specials": [{"name": "Conjure Infernal Chain", "also": True, "save": "DEX", "dc": 15, "reach": 60,
                      "damage": "2d4+4", "type": "fire", "condition": "restrained", "its_turn": "end",
                      "pull": "large", "sees": True},
                     {"name": "Unnerving Gaze", "aura": True, "gaze": True, "sight": True, "uses": 1, "save": "WIS",
                      "dc": 15, "condition": "frightened",
                      "desc": "its eyes promise you every torment of the Nine Hells."}],
    },
    "cloaker": {
        "name": "Cloaker", "size": "large", "type": "aberration", "ac": 14, "hp": 91, "cr": "8", "speed": 10,
        "fly": 40, "multiattack": 3, "sequence": ["Attach", "Tail", "Tail"], "abilities": _ab(17, 15, 12, 13, 14, 7),
        "condition_immune": ["frightened"], "traits": ["damage transfer"],
        "attacks": [_atk("Attach", 6, "3d6+3", "piercing", on_hit={"attach": {"dc": 14, "blinds": True},
                                                                   "max_size": "large"}),
                    _atk("Tail", 6, "1d10+3", "slashing", reach=10)],
        "specials": [{"name": "Phantasms", "bonus": True, "uses": 1, "images": 3},
                     {"name": "Moan", "bonus": True, "save": "WIS", "dc": 13, "reach": 60, "condition": "frightened",
                      "its_turn": "end", "shrug": True}],
    },
    "frost giant": {
        "name": "Frost Giant", "size": "huge", "type": "giant", "ac": 15, "hp": 149, "cr": "8", "speed": 40,
        "multiattack": 2, "abilities": _ab(23, 9, 21, 9, 10, 12), "saves": {"CON": 8, "WIS": 3, "CHA": 4},
        "immune": ["cold"],
        "attacks": [_atk("Frost Axe", 9, "2d12+6", "slashing", reach=10, extra=[("2d8", "cold")]),
                    _atk("Great Bow", 9, "2d10+6", "piercing", True, extra=[("2d6", "cold")],
                         on_hit={"condition": "chilled", "rounds": 1})],
        "specials": [{"name": "War Cry", "bonus": True, "recharge": 5, "war_cry": "2d10+5"}],
    },
    "hezrou": {
        "name": "Hezrou", "size": "large", "type": "fiend", "ac": 18, "hp": 157, "cr": "8", "multiattack": 3,
        "abilities": _ab(19, 17, 20, 5, 12, 13), "saves": {"STR": 7, "CON": 8, "WIS": 4},
        "resist": ["cold", "fire", "lightning"], "immune": ["poison"], "condition_immune": ["poisoned"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Rend", 7, "1d4+4", "slashing", extra=[("2d8", "poison")])],
        "specials": [{"name": "Stench", "aura": True, "near": True, "save": "CON", "dc": 16, "condition": "poisoned",
                      "desc": "its reek is so foul you can barely keep your stomach down."}],
    },
    "hydra": {
        "name": "Hydra", "size": "huge", "type": "monstrosity", "ac": 15, "hp": 184, "cr": "8", "speed": 40,
        "swim": 40, "multiattack": 5, "abilities": _ab(20, 12, 20, 2, 10, 7), "traits": ["multiple heads"],
        "condition_immune": ["blinded", "charmed", "deafened", "frightened", "stunned", "unconscious"],
        "attacks": [_atk("Bite", 8, "1d10+5", "piercing", reach=10)],
    },
    "bone devil": {
        "name": "Bone Devil", "size": "large", "type": "fiend", "ac": 16, "hp": 161, "cr": "9", "speed": 40,
        "fly": 40, "multiattack": 3, "sequence": ["Claw", "Claw", "Infernal Sting"],
        "abilities": _ab(18, 16, 18, 13, 14, 16), "saves": {"STR": 8, "INT": 5, "WIS": 6, "CHA": 7},
        "resist": ["cold"], "immune": ["fire", "poison"], "condition_immune": ["poisoned"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Claw", 8, "2d8+4", "slashing", reach=10),
                    _atk("Infernal Sting", 8, "2d10+4", "piercing", reach=10, extra=[("4d8", "poison")],
                         on_hit={"condition": "poisoned", "its_turn": True, "no_heal": True})],
    },
    "clay golem": {
        "name": "Clay Golem", "size": "large", "type": "construct", "ac": 14, "hp": 123, "cr": "9", "multiattack": 2,
        "abilities": _ab(20, 9, 18, 3, 8, 1), "resist": ["bludgeoning", "piercing", "slashing"],
        "immune": ["acid", "poison", "psychic"],
        "condition_immune": ["charmed", "exhaustion", "frightened", "paralyzed", "petrified", "poisoned"],
        "traits": ["acid absorption", "magic resistance"],
        "attacks": [_atk("Slam", 9, "1d10+5", "bludgeoning", extra=[("1d12", "acid")], on_hit={"drain": "acid"})],
        "specials": [{"name": "Hasten", "bonus": True, "recharge": 5, "hasten": True}],
    },
    "cloud giant": {
        "name": "Cloud Giant", "size": "huge", "type": "giant", "ac": 14, "hp": 200, "cr": "9", "speed": 40,
        "fly": 20, "hover": True, "multiattack": 2, "abilities": _ab(27, 10, 22, 12, 16, 16),
        "saves": {"CON": 10, "WIS": 7},
        "attacks": [_atk("Thunderous Mace", 12, "3d8+8", "bludgeoning", reach=10, extra=[("2d6", "thunder")]),
                    _atk("Thundercloud", 12, "3d6+8", "thunder", True,
                         on_hit={"condition": "incapacitated", "rounds": 1})],
        "specials": [{"name": "Misty Step", "bonus": True, "spell": True, "teleport": True, "bloodied": True}],
    },
    "fire giant": {
        "name": "Fire Giant", "size": "huge", "type": "giant", "ac": 18, "hp": 162, "cr": "9", "multiattack": 2,
        "abilities": _ab(25, 9, 23, 10, 14, 13), "saves": {"DEX": 3, "CON": 10, "CHA": 5}, "immune": ["fire"],
        "attacks": [_atk("Flame Sword", 11, "4d6+7", "slashing", reach=10, extra=[("3d6", "fire")]),
                    _atk("Hammer Throw", 11, "3d10+7", "bludgeoning", True, extra=[("1d8", "fire")],
                         on_hit={"push": True, "off_balance": True})],
    },
    "glabrezu": {
        "name": "Glabrezu", "size": "large", "type": "fiend", "ac": 17, "hp": 189, "cr": "9", "speed": 40,
        "multiattack": 2, "abilities": _ab(20, 15, 21, 19, 17, 16), "saves": {"STR": 9, "CON": 9, "WIS": 7, "CHA": 7},
        "resist": ["cold", "fire", "lightning"], "immune": ["poison"], "condition_immune": ["poisoned"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Pincer", 9, "2d10+5", "slashing", reach=10, on_hit={"grapple": 15, "max_size": "medium"})],
        "specials": [{"name": "Pummel", "also": True, "either": True, "needs_grappled": True, "save": "DEX", "dc": 17,
                      "damage": "3d6+5", "type": "bludgeoning", "half_on_save": True, "reach": 10},
                     {"name": "Power Word Stun", "also": True, "either": True, "spell": True, "uses": 1,
                      "no_save": True, "save": "CON", "dc": 16, "reach": 60, "condition": "stunned", "repeat": True,
                      "hp_limit": 150}],
    },
    "treant": {
        "name": "Treant", "size": "huge", "type": "plant", "ac": 16, "hp": 138, "cr": "9", "multiattack": 2,
        "abilities": _ab(23, 8, 21, 12, 16, 12), "resist": ["bludgeoning", "piercing"], "vulnerable": ["fire"],
        "attacks": [_atk("Slam", 10, "3d6+6", "bludgeoning"),
                    {**_atk("Hail of Bark", 10, "4d10+6", "piercing", True), "instead": True}],
    },
    "young blue dragon": {
        "name": "Young Blue Dragon", "size": "large", "type": "dragon", "ac": 18, "hp": 152, "cr": "9", "speed": 40,
        "fly": 80, "multiattack": 3, "abilities": _ab(21, 10, 19, 14, 13, 17), "saves": {"DEX": 4, "WIS": 5},
        "immune": ["lightning"],
        "attacks": [_atk("Rend", 9, "2d6+5", "slashing", reach=10, extra=[("1d10", "lightning")])],
        "specials": [{"name": "Lightning Breath", "recharge": 5, "save": "DEX", "dc": 16, "area": "60-foot line",
                      "damage": "10d10", "type": "lightning", "half": True}],
    },
    "young silver dragon": {
        "name": "Young Silver Dragon", "size": "large", "type": "dragon", "ac": 18, "hp": 168, "cr": "9",
        "speed": 40, "fly": 80, "multiattack": 3, "abilities": _ab(23, 10, 21, 14, 11, 19),
        "saves": {"DEX": 4, "WIS": 4}, "immune": ["cold"],
        "attacks": [_atk("Rend", 10, "2d8+6", "slashing", reach=10)],
        "specials": [{"name": "Cold Breath", "recharge": 5, "save": "CON", "dc": 17, "area": "30-foot cone",
                      "damage": "11d8", "type": "cold", "half": True},
                     {"name": "Paralyzing Breath", "replaces": 1, "save": "CON", "dc": 17, "area": "30-foot cone",
                      "condition": "incapacitated", "rounds": 1,
                      "worse": {"condition": "paralyzed", "rounds": 10, "repeat": True}}],
    },
    "aboleth": {
        "name": "Aboleth", "size": "large", "type": "aberration", "ac": 17, "hp": 150, "cr": "10", "speed": 10,
        "swim": 40, "multiattack": 2, "abilities": _ab(21, 9, 15, 18, 15, 18),
        "saves": {"DEX": 3, "CON": 6, "INT": 8, "WIS": 6}, "traits": ["mucus cloud"], "mucus_dc": 14,
        "attacks": [_atk("Tentacle", 9, "2d6+5", "bludgeoning", reach=15,
                         on_hit={"grapple": 14, "max_size": "large"})],
        "specials": [{"name": "Dominate Mind", "also": True, "either": True, "uses": 2, "save": "WIS", "dc": 16,
                      "reach": 30, "condition": "charmed", "until_dies": True, "sees": True,
                      "hurt_save": {"save": "WIS", "dc": 16, "adv": 0}},
                     {"name": "Consume Memories", "also": True, "either": True, "save": "INT", "dc": 16, "reach": 30,
                      "damage": "3d6", "type": "psychic", "half_on_save": True, "needs_grappled": True,
                      "or_charmed": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Psychic Drain", "special": "Consume Memories", "heal": "1d10"},
                                             {"name": "Lash", "attack": "Tentacle"}]},
        "legendary_resistance": 3,
    },
    "deva": {
        "name": "Deva", "type": "celestial", "ac": 17, "hp": 229, "cr": "10", "fly": 90, "hover": True,
        "multiattack": 2, "abilities": _ab(18, 18, 18, 17, 20, 20), "saves": {"WIS": 9, "CHA": 9},
        "resist": ["radiant"], "condition_immune": ["charmed", "exhaustion", "frightened"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Holy Mace", 8, "1d6+4", "bludgeoning", extra=[("4d8", "radiant")])],
        "specials": [{"name": "Divine Aid", "bonus": True, "spell": True, "uses": 2, "heal": "2d8+5"}],
    },
    "guardian naga": {
        "name": "Guardian Naga", "size": "large", "type": "celestial", "ac": 18, "hp": 136, "cr": "10", "speed": 40,
        "swim": 40, "multiattack": 2, "abilities": _ab(19, 18, 16, 16, 19, 18),
        "saves": {"DEX": 8, "CON": 7, "INT": 7, "WIS": 8, "CHA": 8}, "immune": ["poison"],
        "condition_immune": ["charmed", "paralyzed", "poisoned", "restrained"],
        "attacks": [_atk("Bite", 8, "2d12+4", "piercing", reach=10, extra=[("4d10", "poison")])],
        "specials": [{"name": "Poisonous Spittle", "replaces": 1, "save": "CON", "dc": 16, "reach": 60,
                      "damage": "7d8", "type": "poison", "half_on_save": True, "condition": "blinded",
                      "its_turn": True, "sees": True},
                     {"name": "Cure Wounds", "instead": True, "spell": True, "uses": 1, "heal": "12d8+4"},
                     {"name": "Flame Strike", "instead": True, "spell": True, "uses": 1, "save": "DEX", "dc": 16,
                      "reach": 60, "area": "10-foot-radius cylinder", "damage": "6d6", "type": "fire",
                      "extra": [("6d6", "radiant")], "half": True}],
    },
    "stone golem": {
        "name": "Stone Golem", "size": "large", "type": "construct", "ac": 18, "hp": 220, "cr": "10",
        "multiattack": 2, "abilities": _ab(22, 9, 20, 3, 11, 1), "immune": ["poison", "psychic"],
        "condition_immune": ["charmed", "exhaustion", "frightened", "paralyzed", "petrified", "poisoned"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Slam", 10, "2d8+6", "bludgeoning", extra=[("2d8", "force")]),
                    _atk("Force Bolt", 9, "4d10", "force", True)],
        "specials": [{"name": "Slow", "bonus": True, "recharge": 5, "spell": True, "save": "WIS", "dc": 17,
                      "reach": 120, "condition": "sluggish", "repeat": True, "rounds": 10, "concentration": True}],
    },
    "young gold dragon": {
        "name": "Young Gold Dragon", "size": "large", "type": "dragon", "ac": 18, "hp": 178, "cr": "10", "speed": 40,
        "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(23, 14, 21, 16, 13, 20),
        "saves": {"DEX": 6, "WIS": 5}, "immune": ["fire"],
        "attacks": [_atk("Rend", 10, "2d10+6", "slashing", reach=10)],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 17, "area": "30-foot cone",
                      "damage": "10d10", "type": "fire", "half": True},
                     {"name": "Weakening Breath", "replaces": 1, "save": "STR", "dc": 17, "area": "30-foot cone",
                      "condition": "weakened", "repeat": True, "rounds": 10, "weak": "1d6"}],
    },
    "young red dragon": {
        "name": "Young Red Dragon", "size": "large", "type": "dragon", "ac": 18, "hp": 178, "cr": "10", "speed": 40,
        "fly": 80, "multiattack": 3, "abilities": _ab(23, 10, 21, 14, 11, 19), "saves": {"DEX": 4, "WIS": 4},
        "immune": ["fire"],
        "attacks": [_atk("Rend", 10, "2d6+6", "slashing", reach=10, extra=[("1d6", "fire")])],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 17, "area": "30-foot cone",
                      "damage": "16d6", "type": "fire", "half": True}],
    },
    "behir": {
        "name": "Behir", "size": "huge", "type": "monstrosity", "ac": 17, "hp": 168, "cr": "11", "speed": 50,
        "abilities": _ab(23, 16, 18, 7, 14, 12), "immune": ["lightning"],
        "attacks": [_atk("Bite", 10, "2d12+6", "piercing", reach=10, extra=[("2d10", "lightning")])],
        "specials": [{"name": "Constrict", "also": True, "save": "STR", "dc": 18, "reach": 5, "sees": True,
                      "max_size": "large", "damage": "5d8+6", "type": "bludgeoning", "grapple": 16,
                      "holds": "restrained"},
                     {"name": "Lightning Breath", "recharge": 5, "save": "DEX", "dc": 16, "area": "90-foot line",
                      "damage": "12d10", "type": "lightning", "half": True},
                     {"name": "Swallow", "bonus": True, "late": True, "needs_grappled": True, "max_size": "large",
                      "save": "DEX", "dc": 18, "swallow": {"acid": "6d6", "start": True, "regurgitate": 14}}],
    },
    "djinni": {
        "name": "Djinni", "size": "large", "type": "elemental", "ac": 17, "hp": 218, "cr": "11", "fly": 90,
        "hover": True, "multiattack": 3, "abilities": _ab(21, 15, 22, 15, 16, 20), "saves": {"DEX": 6, "WIS": 7},
        "immune": ["lightning", "thunder"], "traits": ["magic resistance"],
        "attacks": [_atk("Storm Blade", 9, "2d6+5", "slashing", extra=[("2d6", "lightning")]),
                    _atk("Storm Bolt", 9, "3d8", "thunder", True, on_hit={"condition": "prone", "max_size": "large"})],
        "specials": [{"name": "Create Whirlwind", "instead": True, "save": "STR", "dc": 17, "reach": 120,
                      "condition": "restrained", "repeat": True, "concentration": True, "moves": True,
                      "festers": "6d6", "fester_type": "thunder"}],
    },
    "efreeti": {
        "name": "Efreeti", "size": "large", "type": "elemental", "ac": 17, "hp": 212, "cr": "11", "speed": 40,
        "fly": 60, "hover": True, "multiattack": 3, "abilities": _ab(22, 12, 24, 16, 15, 19),
        "saves": {"WIS": 6, "CHA": 8}, "immune": ["fire"], "traits": ["magic resistance"],
        "attacks": [_atk("Heated Blade", 10, "2d6+6", "slashing", extra=[("2d12", "fire")]),
                    _atk("Hurl Flame", 8, "7d6", "fire", True)],
        "specials": [{"name": "Wall of Fire", "instead": True, "spell": True, "uses": 1, "afar": True, "save": "DEX",
                      "dc": 16, "reach": 120, "damage": "8d8", "type": "fire", "half": True}],
    },
    "horned devil": {
        "name": "Horned Devil", "size": "large", "type": "fiend", "ac": 18, "hp": 199, "cr": "11", "fly": 60,
        "multiattack": 3, "abilities": _ab(22, 17, 21, 12, 16, 18), "saves": {"STR": 10, "DEX": 7, "WIS": 7, "CHA": 8},
        "resist": ["cold"], "immune": ["fire", "poison"], "condition_immune": ["poisoned"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Searing Fork", 10, "2d8+6", "piercing", reach=10, extra=[("2d8", "fire")]),
                    _atk("Hurl Flame", 8, "5d8+4", "fire", True)],
        "specials": [{"name": "Infernal Tail", "replaces": 1, "save": "DEX", "dc": 17, "reach": 10, "sees": True,
                      "damage": "1d8+6", "type": "necrotic", "wound": "3d6", "medicine": 17}],
    },
    "remorhaz": {
        "name": "Remorhaz", "size": "huge", "type": "monstrosity", "ac": 17, "hp": 195, "cr": "11", "speed": 40,
        "abilities": _ab(24, 13, 21, 4, 10, 5), "immune": ["cold", "fire"],
        "traits": ["fire aura"], "aura_dice": "3d10", "aura_name": "Heat Aura",
        "attacks": [_atk("Bite", 11, "2d10+7", "piercing", reach=10, extra=[("4d6", "fire")],
                         on_hit={"grapple": 17, "restrains": True, "max_size": "large"})],
        "specials": [{"name": "Swallow", "bonus": True, "late": True, "needs_grappled": True, "max_size": "large",
                      "save": "STR", "dc": 19,
                      "swallow": {"acid": "3d6", "fire": "3d6", "start": True, "regurgitate": 15}}],
    },
    "roc": {
        "name": "Roc", "size": "gargantuan", "type": "monstrosity", "ac": 15, "hp": 248, "cr": "11", "speed": 20,
        "fly": 120, "multiattack": 2, "abilities": _ab(28, 10, 20, 3, 10, 9), "saves": {"DEX": 4, "WIS": 4},
        "attacks": [_atk("Beak", 13, "3d12+9", "piercing", reach=10),
                    _atk("Talons", 13, "4d6+9", "slashing", one=True,
                         on_hit={"grapple": 19, "restrains": True, "max_size": "huge"})],
        "specials": [{"name": "Swoop", "bonus": True, "late": True, "recharge": 5, "swoop": 60}],
    },
    "sphinx of lore": {
        "name": "Sphinx of Lore", "size": "large", "type": "celestial", "ac": 17, "hp": 170, "cr": "11", "speed": 40,
        "fly": 60, "multiattack": 3, "abilities": _ab(18, 15, 16, 18, 18, 18), "resist": ["necrotic", "radiant"],
        "immune": ["psychic"], "condition_immune": ["charmed", "frightened"],
        "attacks": [_atk("Claw", 8, "3d6+4", "slashing")],
        "specials": [{"name": "Mind-Rending Roar", "instead": True, "recharge": 5, "save": "WIS", "dc": 16,
                      "reach": 300, "damage": "10d6", "type": "psychic", "condition": "incapacitated",
                      "its_turn": True},
                     {"name": "Weight of Years", "legendary_only": True, "save": "CON", "dc": 16, "reach": 120,
                      "exhaust": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Weight of Years", "special": "Weight of Years", "once": True},
                                             {"name": "Arcane Prowl", "attack": "Claw", "move": 30}]},
        "legendary_resistance": 3,
    },
    "erinyes": {
        "name": "Erinyes", "type": "fiend", "ac": 18, "hp": 178, "cr": "12", "fly": 60, "multiattack": 3,
        "abilities": _ab(18, 16, 18, 14, 14, 18), "saves": {"DEX": 7, "CON": 8, "CHA": 8}, "resist": ["cold"],
        "immune": ["fire", "poison"], "condition_immune": ["poisoned"], "traits": ["magic resistance"],
        "attacks": [_atk("Withering Sword", 8, "2d8+4", "slashing", extra=[("2d10", "necrotic")])],
        "specials": [{"name": "Entangling Rope", "also": True, "save": "STR", "dc": 16, "reach": 120,
                      "damage": "4d6", "type": "force", "condition": "restrained", "until_dies": True, "rope": True},
                     {"name": "Parry", "reaction": True, "parry": 4}],
    },
    "archmage": {
        "name": "Archmage", "type": "humanoid", "ac": 17, "hp": 170, "cr": "12", "multiattack": 4,
        "abilities": _ab(10, 14, 12, 20, 15, 16), "saves": {"INT": 9, "WIS": 6}, "immune": ["psychic"],
        "condition_immune": ["charmed"], "traits": ["magic resistance"],
        "attacks": [_atk("Arcane Burst", 9, "4d10+5", "force", thrown=True)],
        "specials": [{"name": "Lightning Bolt", "instead": True, "spell": True, "uses": 2, "save": "DEX", "dc": 17,
                      "area": "100-foot line", "damage": "12d6", "type": "lightning", "half": True},
                     {"name": "Cone of Cold", "instead": True, "spell": True, "uses": 1, "save": "CON", "dc": 17,
                      "area": "60-foot cone", "damage": "12d8", "type": "cold", "half": True},
                     {"name": "Invisibility", "instead": True, "spell": True, "invisible": True, "uses": 1,
                      "concentration": True},
                     {"name": "Misty Step", "bonus": True, "spell": True, "teleport": True, "uses": 3},
                     {"name": "Protective Magic", "reaction": True, "spell": True, "shield": True,
                      "counterspell": True, "uses": 3, "dc": 17}],
    },
    "nalfeshnee": {
        "name": "Nalfeshnee", "size": "large", "type": "fiend", "ac": 18, "hp": 184, "cr": "13", "speed": 20,
        "fly": 30, "multiattack": 3, "abilities": _ab(21, 10, 22, 19, 12, 15),
        "saves": {"CON": 11, "INT": 9, "WIS": 6, "CHA": 7}, "resist": ["cold", "fire", "lightning"],
        "immune": ["poison"], "condition_immune": ["frightened", "poisoned"], "traits": ["magic resistance"],
        "attacks": [_atk("Rend", 10, "2d10+5", "slashing", reach=10, extra=[("2d10", "force")])],
        "specials": [{"name": "Horror Nimbus", "bonus": True, "recharge": 5, "save": "WIS", "dc": 15, "reach": 15,
                      "damage": "8d6", "type": "psychic", "condition": "frightened", "rounds": 10,
                      "hurt_ends": True, "shrug": True},
                     {"name": "Pursuit", "reaction": True, "pursuit": 120}],
    },
    "rakshasa": {
        "name": "Rakshasa", "type": "fiend", "ac": 17, "hp": 221, "cr": "13", "speed": 40, "multiattack": 3,
        "abilities": _ab(14, 17, 18, 13, 16, 20), "condition_immune": ["charmed", "frightened"],
        "traits": ["greater magic resistance", "blessed bane"],
        "attacks": [_atk("Cursed Touch", 10, "2d6+5", "slashing", extra=[("3d12", "necrotic")],
                         on_hit={"condition": "forsaken", "lasting": True})],
        "specials": [{"name": "Baleful Command", "instead": True, "recharge": 5, "save": "WIS", "dc": 18,
                      "reach": 30, "area": "30-foot emanation", "damage": "8d6", "type": "psychic",
                      "condition": "frightened", "with": "incapacitated", "its_turn": True}],
    },
    "storm giant": {
        "name": "Storm Giant", "size": "huge", "type": "giant", "ac": 16, "hp": 230, "cr": "13", "speed": 50,
        "fly": 25, "hover": True, "swim": 50, "multiattack": 2, "abilities": _ab(29, 14, 20, 16, 20, 18),
        "saves": {"STR": 14, "CON": 10, "WIS": 10, "CHA": 9}, "resist": ["cold"], "immune": ["lightning", "thunder"],
        "attacks": [_atk("Storm Sword", 14, "4d6+9", "slashing", reach=10, extra=[("3d8", "lightning")]),
                    _atk("Thunderbolt", 14, "2d12+9", "lightning", True,
                         on_hit={"condition": "blinded", "with": "deafened", "its_turn": True})],
        "specials": [{"name": "Lightning Storm", "recharge": 5, "save": "DEX", "dc": 18, "reach": 500,
                      "area": "10-foot-radius cylinder", "damage": "10d10", "type": "lightning", "half": True}],
    },
    "vampire": {
        "name": "Vampire", "type": "undead", "ac": 16, "hp": 195, "cr": "13", "speed": 40,
        "abilities": _ab(18, 18, 18, 17, 15, 18), "saves": {"DEX": 9, "CON": 9, "WIS": 7, "CHA": 9},
        "resist": ["necrotic"], "multiattack": 2, "traits": ["misty escape"],
        "attacks": [_atk("Grave Strike", 9, "1d8+4", "bludgeoning", extra=[("2d6", "necrotic")],
                         on_hit={"grapple": 14, "max_size": "large"})],
        "specials": [{"name": "Bite", "also": True, "needs_held": True, "gentle": True, "save": "CON", "dc": 17,
                      "reach": 5, "damage": "1d4+4", "type": "piercing", "extra": [("3d8", "necrotic")],
                      "drain": "necrotic", "heals": True},
                     {"name": "Charm", "bonus": True, "recharge": 5, "spell": True, "humanoid": True, "save": "WIS",
                      "dc": 17, "save_adv": 1, "reach": 30, "sees": True, "condition": "charmed", "minutes": 1440,
                      "wakes": True},
                     {"name": "Beguile", "legendary_only": True, "spell": True, "save": "WIS", "dc": 17,
                      "reach": 60, "sees": True, "condition": "commanded", "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Beguile", "special": "Beguile", "once": True},
                                             {"name": "Deathless Strike", "attack": "Grave Strike", "move": 20}]},
        "legendary_resistance": 3,
    },
    "ice devil": {
        "name": "Ice Devil", "size": "large", "type": "fiend", "ac": 18, "hp": 228, "cr": "14", "speed": 40,
        "multiattack": 3, "abilities": _ab(21, 14, 18, 18, 15, 18), "saves": {"DEX": 7, "CON": 9, "WIS": 7, "CHA": 9},
        "immune": ["cold", "fire", "poison"], "condition_immune": ["poisoned"], "traits": ["magic resistance"],
        "attacks": [_atk("Ice Spear", 10, "2d8+5", "piercing", thrown=True, extra=[("3d6", "cold")],
                         on_hit={"condition": "numbed", "its_turn": "end"}),
                    _atk("Tail", 10, "3d6+5", "bludgeoning", reach=10, one=True, extra=[("4d8", "cold")])],
        "specials": [{"name": "Ice Wall", "recharge": 6, "spell": True, "save": "DEX", "dc": 17, "reach": 120,
                      "damage": "14d6", "type": "cold", "half": True}],
    },
    "mummy lord": {
        "name": "Mummy Lord", "type": "undead", "ac": 17, "hp": 187, "cr": "15", "speed": 30,
        "abilities": _ab(18, 10, 17, 11, 19, 16), "saves": {"INT": 5, "WIS": 9}, "vulnerable": ["fire"],
        "immune": ["necrotic", "poison"],
        "condition_immune": ["charmed", "exhaustion", "frightened", "paralyzed", "poisoned"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Rotting Fist", 9, "2d10+4", "bludgeoning", extra=[("3d6", "necrotic")],
                         on_hit={"rot": "withered", "absorbs": "dust"}),
                    _atk("Channel Negative Energy", 9, "6d6+4", "necrotic", True)],
        "specials": [{"name": "Dreadful Glare", "also": True, "everyone": True, "save": "WIS", "dc": 17, "reach": 60,
                      "damage": "6d6+4", "type": "psychic", "condition": "paralyzed", "its_turn": "end"},
                     {"name": "Harm", "instead": True, "spell": True, "uses": 1, "afar": True, "save": "CON", "dc": 17,
                      "reach": 60, "damage": "14d6", "type": "necrotic", "half_on_save": True, "drain": True,
                      "fail_drain": True},
                     {"name": "Insect Plague", "instead": True, "spell": True, "uses": 1, "afar": True,
                      "save": "CON", "dc": 17,
                      "reach": 300, "area": "20-foot-radius sphere", "damage": "6d10", "type": "piercing",
                      "half": True},
                     {"name": "Whirlwind of Sand", "reaction": True, "parry": 2, "any": True, "sand": True},
                     {"name": "Dread Command", "legendary_only": True, "spell": True, "save": "WIS", "dc": 17,
                      "reach": 60, "sees": True, "condition": "commanded", "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Glare", "special": "Dreadful Glare", "once": True},
                                             {"name": "Dread Command", "special": "Dread Command", "once": True},
                                             {"name": "Necrotic Strike", "attack": "Rotting Fist",
                                              "ranged": "Channel Negative Energy"}]},
        "legendary_resistance": 3,
    },
    "purple worm": {
        "name": "Purple Worm", "size": "gargantuan", "type": "monstrosity", "ac": 18, "hp": 247, "cr": "15",
        "speed": 50, "multiattack": 2, "abilities": _ab(28, 7, 22, 1, 8, 4), "saves": {"CON": 11, "WIS": 4},
        "sequence": ["Bite", "Tail Stinger"],
        "attacks": [_atk("Bite", 14, "3d8+9", "piercing", reach=10,
                         on_hit={"grapple": 19, "restrains": True, "max_size": "large"}),
                    _atk("Tail Stinger", 14, "2d6+9", "piercing", reach=10, extra=[("10d6", "poison")])],
        "specials": [{"name": "Swallow", "bonus": True, "late": True, "needs_grappled": True, "max_size": "large",
                      "save": "STR", "dc": 19, "swallow": {"acid": "5d6", "start": True, "regurgitate": 21}}],
    },
    "iron golem": {
        "name": "Iron Golem", "size": "large", "type": "construct", "ac": 20, "hp": 252, "cr": "16", "speed": 30,
        "multiattack": 2, "abilities": _ab(24, 9, 20, 3, 11, 1), "immune": ["fire", "poison", "psychic"],
        "condition_immune": ["charmed", "exhaustion", "frightened", "paralyzed", "petrified", "poisoned"],
        "traits": ["fire absorption", "magic resistance"],
        "attacks": [_atk("Bladed Arm", 12, "3d8+7", "slashing", reach=10, extra=[("3d6", "fire")]),
                    _atk("Fiery Bolt", 10, "8d8", "fire", True)],
        "specials": [{"name": "Poison Breath", "recharge": 6, "save": "CON", "dc": 18, "area": "60-foot cone",
                      "damage": "10d10", "type": "poison", "half": True}],
    },
    "marilith": {
        "name": "Marilith", "size": "large", "type": "fiend", "ac": 16, "hp": 220, "cr": "16", "speed": 40,
        "multiattack": 6, "abilities": _ab(18, 20, 20, 18, 16, 20), "saves": {"STR": 9, "CON": 10, "WIS": 8, "CHA": 10},
        "resist": ["cold", "fire", "lightning"], "immune": ["poison"], "condition_immune": ["poisoned"],
        "traits": ["magic resistance", "reactive"],
        "attacks": [_atk("Pact Blade", 10, "1d10+5", "slashing", extra=[("2d6", "necrotic")])],
        "specials": [{"name": "Constrict", "also": True, "save": "STR", "dc": 17, "reach": 5, "max_size": "medium",
                      "damage": "2d10+4", "type": "bludgeoning", "grapple": 14, "holds": "restrained"},
                     {"name": "Teleport", "bonus": True, "recharge": 5, "teleport": "toward"},
                     {"name": "Parry", "reaction": True, "parry": 5}],
    },
    "planetar": {
        "name": "Planetar", "size": "large", "type": "celestial", "ac": 19, "hp": 262, "cr": "16", "speed": 40,
        "fly": 120, "hover": True, "multiattack": 3, "abilities": _ab(24, 20, 24, 19, 22, 25),
        "saves": {"STR": 12, "CON": 12, "WIS": 11, "CHA": 12}, "resist": ["radiant"],
        "condition_immune": ["charmed", "exhaustion", "frightened"], "traits": ["magic resistance"],
        "attacks": [_atk("Radiant Sword", 12, "2d6+7", "slashing", reach=10, extra=[("4d8", "radiant")])],
        "specials": [{"name": "Holy Burst", "instead": True, "afar": True, "times": 2, "save": "DEX", "dc": 20,
                      "reach": 120, "area": "20-foot-radius sphere", "damage": "7d6", "type": "radiant", "half": True},
                     {"name": "Divine Aid", "bonus": True, "spell": True, "uses": 2, "heal": "2d8+7"}],
    },
    "dragon turtle": {
        "name": "Dragon Turtle", "size": "gargantuan", "type": "dragon", "ac": 20, "hp": 356, "cr": "17", "speed": 20,
        "swim": 50, "multiattack": 3, "abilities": _ab(25, 10, 20, 10, 12, 12), "saves": {"CON": 11, "WIS": 7},
        "resist": ["fire"],
        "attacks": [_atk("Bite", 13, "3d10+7", "piercing", reach=15, extra=[("2d6", "fire")], steam=True),
                    _atk("Tail", 13, "2d10+7", "bludgeoning", reach=15, one=True,
                         on_hit={"condition": "prone", "max_size": "huge"})],
        "specials": [{"name": "Steam Breath", "recharge": 5, "save": "CON", "dc": 19, "area": "60-foot cone",
                      "damage": "16d6", "type": "fire", "half": True, "steam": True}],
    },
    "sphinx of valor": {
        "name": "Sphinx of Valor", "size": "large", "type": "celestial", "ac": 17, "hp": 199, "cr": "17", "speed": 40,
        "fly": 60, "multiattack": 2, "abilities": _ab(22, 10, 20, 16, 23, 18),
        "saves": {"DEX": 6, "CON": 11, "INT": 9, "WIS": 12}, "resist": ["necrotic", "radiant"],
        "immune": ["psychic"], "condition_immune": ["charmed", "frightened"],
        "attacks": [_atk("Claw", 12, "4d6+6", "slashing")],
        "specials": [{"name": "First Roar", "also": True, "either": True, "everyone": True, "uses": 1,
                      "save": "WIS", "dc": 20, "reach": 500, "condition": "frightened", "rounds": 10},
                     {"name": "Second Roar", "also": True, "either": True, "everyone": True, "uses": 1,
                      "after": "First Roar", "save": "WIS", "dc": 20, "reach": 500, "condition": "paralyzed",
                      "repeat": True, "rounds": 10},
                     {"name": "Third Roar", "also": True, "either": True, "everyone": True, "uses": 1,
                      "after": "Second Roar", "save": "CON", "dc": 20, "reach": 500, "damage": "8d10",
                      "type": "thunder", "condition": "prone", "half_on_save": True},
                     {"name": "Weight of Years", "legendary_only": True, "save": "CON", "dc": 16, "reach": 120,
                      "exhaust": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Arcane Prowl", "attack": "Claw", "move": 30},
                                             {"name": "Weight of Years", "special": "Weight of Years", "once": True}]},
        "legendary_resistance": 3,
    },
    "balor": {
        "name": "Balor", "size": "huge", "type": "fiend", "ac": 19, "hp": 287, "cr": "19", "speed": 40, "fly": 80,
        "multiattack": 2, "sequence": ["Flame Whip", "Lightning Blade"], "prefers": "melee",
        "abilities": _ab(26, 15, 22, 20, 16, 22), "saves": {"CON": 12, "WIS": 9}, "resist": ["cold", "lightning"],
        "immune": ["fire", "poison"], "condition_immune": ["charmed", "frightened", "poisoned"],
        "traits": ["fire aura", "magic resistance"], "aura_dice": "3d8",
        "death_burst": {"name": "Death Throes", "save": "DEX", "dc": 20, "damage": "9d6", "type": "fire",
                        "extra": [("9d6", "force")], "area": "30-foot emanation"},
        "attacks": [_atk("Flame Whip", 14, "3d6+8", "force", reach=30, extra=[("5d6", "fire")],
                         on_hit={"pull": True, "condition": "prone", "max_size": "huge"}),
                    _atk("Lightning Blade", 14, "3d8+8", "force", reach=10, extra=[("4d10", "lightning")],
                         on_hit={"condition": "jolted", "its_turn": True})],
        "specials": [{"name": "Teleport", "bonus": True, "teleport": "toward"}],
        "legendary_resistance": 3,
    },
    "pit fiend": {
        "name": "Pit Fiend", "size": "large", "type": "fiend", "ac": 21, "hp": 337, "cr": "20", "speed": 30,
        "fly": 60, "multiattack": 4, "sequence": ["Bite", "Devilish Claw", "Devilish Claw", "Fiery Mace"],
        "abilities": _ab(26, 14, 24, 22, 18, 24), "saves": {"DEX": 8, "WIS": 10}, "resist": ["cold"],
        "immune": ["fire", "poison"], "condition_immune": ["poisoned"], "traits": ["magic resistance"],
        "attacks": [_atk("Bite", 14, "3d6+8", "piercing", reach=10,
                         on_hit={"save": "CON", "dc": 21, "condition": "poisoned", "rounds": 10, "repeat": True,
                                 "no_heal": True, "festers": "6d6",
                                 "fester_text": "The pit fiend's poison burns in your veins"}),
                    _atk("Devilish Claw", 14, "4d8+8", "necrotic", reach=10),
                    _atk("Fiery Mace", 14, "4d6+8", "force", reach=10, extra=[("6d6", "fire")])],
        "specials": [{"name": "Fear Aura", "aura": True, "near": True, "awake": True, "uses": 1, "save": "WIS",
                      "dc": 21, "condition": "frightened", "desc": "a dread so heavy it pins you where you stand."},
                     {"name": "Fireball", "instead": True, "spell": True, "recharge": 4, "afar": True, "times": 2,
                      "save": "DEX", "dc": 21, "reach": 150, "area": "20-foot-radius sphere", "damage": "10d6",
                      "type": "fire", "half": True}],
        "legendary_resistance": 4,
    },
    "lich": {
        "name": "Lich", "type": "undead", "ac": 20, "hp": 315, "cr": "21", "speed": 30, "multiattack": 3,
        "abilities": _ab(11, 16, 16, 21, 14, 16), "saves": {"DEX": 10, "CON": 10, "INT": 12, "WIS": 9},
        "resist": ["cold", "lightning"], "immune": ["necrotic", "poison"],
        "condition_immune": ["charmed", "exhaustion", "frightened", "paralyzed", "poisoned"],
        "attacks": [_atk("Eldritch Burst", 12, "4d12+5", "force", thrown=True),
                    _atk("Paralyzing Touch", 12, "3d6+5", "cold", one=True,
                         on_hit={"condition": "paralyzed", "its_turn": True})],
        "specials": [{"name": "Power Word Kill", "instead": True, "spell": True, "uses": 1, "no_save": True,
                      "reach": 60, "kill": 100, "damage": "12d12", "type": "psychic"},
                     {"name": "Finger of Death", "instead": True, "spell": True, "uses": 1, "afar": True, "save": "CON",
                      "dc": 20, "reach": 60, "damage": "7d8+30", "type": "necrotic", "half_on_save": True},
                     {"name": "Protective Magic", "reaction": True, "spell": True, "shield": True,
                      "counterspell": True, "dc": 20},
                     {"name": "Disrupt Life", "legendary_only": True, "save": "CON", "dc": 20,
                      "area": "20-foot emanation", "damage": "9d6", "type": "necrotic", "half": True},
                     {"name": "Frightening Gaze", "legendary_only": True, "spell": True, "save": "WIS", "dc": 20,
                      "reach": 30, "condition": "frightened", "rounds": 10, "concentration": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Disrupt Life", "special": "Disrupt Life", "once": True},
                                             {"name": "Frightening Gaze", "special": "Frightening Gaze",
                                              "once": True},
                                             {"name": "Deathly Teleport", "teleport": "away", "damage": "2d10",
                                              "type": "necrotic"}]},
        "legendary_resistance": 4,
    },
    "solar": {
        "name": "Solar", "size": "large", "type": "celestial", "ac": 21, "hp": 297, "cr": "21", "speed": 50,
        "fly": 150, "hover": True, "multiattack": 2, "abilities": _ab(26, 22, 26, 25, 25, 30),
        "immune": ["poison", "radiant"], "condition_immune": ["charmed", "exhaustion", "frightened", "poisoned"],
        "traits": ["magic resistance"],
        "attacks": [_atk("Flying Sword", 15, "4d6+8", "slashing", reach=10, thrown=True, extra=[("8d8", "radiant")])],
        "specials": [{"name": "Slaying Bow", "replaces": 1, "save": "DEX", "dc": 21, "reach": 600, "kill": 100,
                      "damage": "4d8+6", "type": "piercing", "extra": [("8d8", "radiant")]},
                     {"name": "Divine Aid", "bonus": True, "spell": True, "uses": 3, "heal": "4d8+10"},
                     {"name": "Blinding Gaze", "legendary_only": True, "save": "CON", "dc": 25, "reach": 120,
                      "condition": "blinded", "rounds": 10}],
        "legendary": {"uses": 3, "actions": [{"name": "Blinding Gaze", "special": "Blinding Gaze", "once": True},
                                             {"name": "Radiant Teleport", "teleport": "toward", "save": "DEX",
                                              "dc": 25, "damage": "2d10", "type": "radiant",
                                              "area": "10-foot emanation"}]},
        "legendary_resistance": 4,
    },
    "kraken": {
        "name": "Kraken", "size": "gargantuan", "type": "monstrosity", "ac": 18, "hp": 481, "cr": "23", "speed": 30,
        "swim": 120, "multiattack": 2, "abilities": _ab(30, 11, 26, 22, 18, 20),
        "saves": {"STR": 17, "DEX": 7, "CON": 15, "WIS": 11}, "immune": ["cold", "lightning"],
        "condition_immune": ["frightened", "grappled", "paralyzed", "restrained"],
        "attacks": [_atk("Tentacle", 17, "4d6+10", "bludgeoning", reach=30,
                         on_hit={"grapple": 20, "restrains": True})],
        "specials": [{"name": "Swallow", "also": True, "either": True, "everyone": True, "needs_grappled": True,
                      "max_size": "large", "save": "DEX", "dc": 25, "reach": 30, "damage": "3d8+10", "type": "piercing",
                      "swallow": {"acid": "7d6", "hero_start": True, "sighted": True, "regurgitate": 25,
                                  "gut": 50}},
                     {"name": "Lightning Strike", "also": True, "either": True, "everyone": True, "save": "DEX",
                      "dc": 23, "reach": 120, "damage": "6d10", "type": "lightning", "half_on_save": True},
                     {"name": "Toxic Ink", "legendary_only": True, "underwater": True, "save": "CON", "dc": 23,
                      "area": "15-foot emanation", "condition": "blinded", "with": "poisoned", "its_turn": "end"}],
        "legendary": {"uses": 3, "actions": [{"name": "Toxic Ink", "special": "Toxic Ink", "once": True},
                                             {"name": "Storm Bolt", "special": "Lightning Strike"}]},
        "legendary_resistance": 4,
    },
    "tarrasque": {
        "name": "Tarrasque", "size": "gargantuan", "type": "monstrosity", "ac": 25, "hp": 697, "cr": "30",
        "speed": 60, "multiattack": 4, "sequence": ["Bite", "Claw", "Claw", "Claw"], "prefers": "melee",
        "abilities": _ab(30, 11, 30, 3, 11, 11), "saves": {"DEX": 9, "INT": 5, "WIS": 9, "CHA": 9}, "resist": BPS,
        "immune": ["fire", "poison"],
        "condition_immune": ["charmed", "deafened", "frightened", "paralyzed", "poisoned"],
        "traits": ["magic resistance", "reflective carapace"],
        "attacks": [_atk("Bite", 19, "4d12+10", "piercing", reach=15,
                         on_hit={"grapple": 20, "restrains": True}),
                    _atk("Claw", 19, "4d8+10", "slashing", reach=15),
                    _atk("Tail", 19, "3d8+10", "bludgeoning", reach=30,
                         on_hit={"condition": "prone", "max_size": "huge"})],
        "specials": [{"name": "Thunderous Bellow", "recharge": 5, "save": "CON", "dc": 27, "area": "150-foot cone",
                      "damage": "12d12", "type": "thunder", "half": True, "condition": "deafened",
                      "with": "frightened", "rounds": 1},
                     {"name": "Swallow", "bonus": True, "late": True, "needs_grappled": True, "max_size": "large",
                      "save": "STR", "dc": 27,
                      "swallow": {"acid": "16d6", "start": True, "regurgitate": 20, "gut": 60}},
                     {"name": "World-Shaking Movement", "legendary_only": True, "no_save": True,
                      "area": "60-foot emanation", "condition": "prone", "cond_max_size": "medium", "quake": True}],
        "legendary": {"uses": 3, "actions": [{"name": "World-Shaking Movement", "special": "World-Shaking Movement",
                                              "once": True, "move": 60},
                                             {"name": "Onslaught", "attack": "Claw", "move": 30,
                                              "ranged": "Tail"}]},
        "legendary_resistance": 6,
    },
    # ── The adult dragons, CR 13 to 17: three Rends, a breath, spells, and legendary actions.
    "adult black dragon": {
        "name": "Adult Black Dragon", "size": "huge", "type": "dragon", "ac": 19, "hp": 195, "cr": "14", "speed": 40,
        "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(23, 14, 21, 14, 13, 19),
        "saves": {"DEX": 7, "WIS": 6}, "immune": ["acid"],
        "attacks": [_atk("Rend", 11, "2d6+6", "slashing", reach=10, extra=[("1d8", "acid")])],
        "specials": [{"name": "Acid Breath", "recharge": 5, "save": "DEX", "dc": 18, "area": "60-foot line",
                      "damage": "12d8", "type": "acid", "half": True},
                     {"name": "Acid Arrow", "replaces": 1, "spell": True, "reach": 90, "spell_attack": 9,
                      "damage": "5d4", "type": "acid", "miss_half": True,
                      "on_hit": {"condition": "acid-coated", "rounds": 1, "later": "3d4"}},
                     {"name": "Cloud of Insects", "legendary_only": True, "save": "DEX", "dc": 17, "reach": 120,
                      "sees": True, "damage": "4d10", "type": "poison", "condition": "pestered", "rounds": 1},
                     {"name": "Fear", "legendary_only": True, "spell": True, "save": "WIS", "dc": 17,
                      "area": "30-foot cone", "condition": "frightened", "rounds": 10, "concentration": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Cloud of Insects", "special": "Cloud of Insects", "once": True},
                                             {"name": "Frightful Presence", "special": "Fear", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 3,
    },
    "adult blue dragon": {
        "name": "Adult Blue Dragon", "size": "huge", "type": "dragon", "ac": 19, "hp": 212, "cr": "16", "speed": 40,
        "fly": 80, "multiattack": 3, "abilities": _ab(25, 10, 23, 16, 15, 20), "saves": {"DEX": 5, "WIS": 7},
        "immune": ["lightning"],
        "attacks": [_atk("Rend", 12, "2d8+7", "slashing", reach=10, extra=[("1d10", "lightning")])],
        "specials": [{"name": "Lightning Breath", "recharge": 5, "save": "DEX", "dc": 19, "area": "90-foot line",
                      "damage": "11d10", "type": "lightning", "half": True},
                     {"name": "Shatter", "replaces": 1, "spell": True, "save": "CON", "dc": 18, "reach": 60,
                      "area": "10-foot-radius sphere", "damage": "3d8", "type": "thunder", "half": True},
                     {"name": "Invisibility", "legendary_only": True, "spell": True, "invisible": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Cloaked Flight", "special": "Invisibility", "once": True},
                                             {"name": "Sonic Boom", "special": "Shatter", "once": True},
                                             {"name": "Tail Swipe", "attack": "Rend"}]},
        "legendary_resistance": 3,
    },
    "adult brass dragon": {
        "name": "Adult Brass Dragon", "size": "huge", "type": "dragon", "ac": 18, "hp": 172, "cr": "13", "speed": 40,
        "fly": 80, "multiattack": 3, "abilities": _ab(23, 10, 21, 14, 13, 17), "saves": {"DEX": 5, "WIS": 6},
        "immune": ["fire"],
        "attacks": [_atk("Rend", 11, "2d10+6", "slashing", reach=10, extra=[("1d8", "fire")])],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 18, "area": "60-foot line",
                      "damage": "10d8", "type": "fire", "half": True},
                     {"name": "Sleep Breath", "replaces": 1, "save": "CON", "dc": 18, "area": "60-foot cone",
                      "condition": "incapacitated", "rounds": 1,
                      "worse": {"condition": "unconscious", "minutes": 10, "wakes": True}},
                     {"name": "Scorching Ray", "replaces": 1, "spell": True, "reach": 120, "spell_attack": 8,
                      "rays": 3, "damage": "2d6", "type": "fire"},
                     {"name": "Scorching Sands", "legendary_only": True, "save": "DEX", "dc": 16, "reach": 120,
                      "sees": True, "damage": "6d8", "type": "fire", "condition": "hobbled", "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Scorching Sands", "special": "Scorching Sands", "once": True},
                                             {"name": "Blazing Light", "special": "Scorching Ray"},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 3,
    },
    "adult bronze dragon": {
        "name": "Adult Bronze Dragon", "size": "huge", "type": "dragon", "ac": 18, "hp": 212, "cr": "15",
        "speed": 40, "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(25, 10, 23, 16, 15, 20),
        "saves": {"DEX": 5, "WIS": 7}, "immune": ["lightning"],
        "attacks": [_atk("Rend", 12, "2d8+7", "slashing", reach=10, extra=[("1d10", "lightning")])],
        "specials": [{"name": "Lightning Breath", "recharge": 5, "save": "DEX", "dc": 19, "area": "90-foot line",
                      "damage": "10d10", "type": "lightning", "half": True},
                     {"name": "Repulsion Breath", "replaces": 1, "save": "STR", "dc": 19, "area": "30-foot cone",
                      "push": True, "condition": "prone"},
                     {"name": "Guiding Bolt", "replaces": 1, "spell": True, "reach": 120, "spell_attack": 10,
                      "damage": "5d6", "type": "radiant", "on_hit": {"marked": "end"}},
                     {"name": "Thunderclap", "legendary_only": True, "save": "CON", "dc": 17, "reach": 90,
                      "area": "20-foot-radius sphere", "damage": "3d6", "type": "thunder", "condition": "deafened",
                      "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Thunderclap", "special": "Thunderclap", "once": True},
                                             {"name": "Guiding Light", "special": "Guiding Bolt"},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 3,
    },
    "adult copper dragon": {
        "name": "Adult Copper Dragon", "size": "huge", "type": "dragon", "ac": 18, "hp": 184, "cr": "14",
        "speed": 40, "fly": 80, "multiattack": 3, "abilities": _ab(23, 12, 21, 18, 15, 18),
        "saves": {"DEX": 6, "WIS": 7}, "immune": ["acid"],
        "attacks": [_atk("Rend", 11, "2d10+6", "slashing", reach=10, extra=[("1d8", "acid")])],
        "specials": [{"name": "Acid Breath", "recharge": 5, "save": "DEX", "dc": 18, "area": "60-foot line",
                      "damage": "12d8", "type": "acid", "half": True},
                     {"name": "Slowing Breath", "replaces": 1, "save": "CON", "dc": 18, "area": "60-foot cone",
                      "condition": "slowed", "rounds": 1},
                     {"name": "Mind Spike", "replaces": 1, "spell": True, "save": "WIS", "dc": 17, "reach": 120,
                      "sees": True, "damage": "5d8", "type": "psychic", "half_on_save": True},
                     {"name": "Giggling Magic", "legendary_only": True, "save": "CHA", "dc": 17, "reach": 90,
                      "sees": True, "damage": "7d6", "type": "psychic", "condition": "giggling", "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Giggling Magic", "special": "Giggling Magic", "once": True},
                                             {"name": "Mind Jolt", "special": "Mind Spike", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 3,
    },
    "adult gold dragon": {
        "name": "Adult Gold Dragon", "size": "huge", "type": "dragon", "ac": 19, "hp": 243, "cr": "17", "speed": 40,
        "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(27, 14, 25, 16, 15, 24),
        "saves": {"DEX": 8, "WIS": 8}, "immune": ["fire"],
        "attacks": [_atk("Rend", 14, "2d8+8", "slashing", reach=10, extra=[("1d8", "fire")])],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 21, "area": "60-foot cone",
                      "damage": "12d10", "type": "fire", "half": True},
                     {"name": "Weakening Breath", "replaces": 1, "save": "STR", "dc": 21, "area": "60-foot cone",
                      "condition": "weakened", "repeat": True, "rounds": 10, "weak": "1d6"},
                     {"name": "Guiding Bolt", "replaces": 1, "spell": True, "reach": 120, "spell_attack": 13,
                      "damage": "5d6", "type": "radiant", "on_hit": {"marked": "end"}},
                     {"name": "Banish", "legendary_only": True, "save": "CHA", "dc": 21, "reach": 120, "sees": True,
                      "damage": "3d6", "type": "force", "condition": "banished", "its_turn": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Banish", "special": "Banish", "once": True},
                                             {"name": "Guiding Light", "special": "Guiding Bolt"},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 3,
    },
    "adult green dragon": {
        "name": "Adult Green Dragon", "size": "huge", "type": "dragon", "ac": 19, "hp": 207, "cr": "15", "speed": 40,
        "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(23, 12, 21, 18, 15, 18),
        "saves": {"DEX": 6, "WIS": 7}, "immune": ["poison"], "condition_immune": ["poisoned"],
        "attacks": [_atk("Rend", 11, "2d8+6", "slashing", reach=10, extra=[("2d6", "poison")])],
        "specials": [{"name": "Poison Breath", "recharge": 5, "save": "CON", "dc": 18, "area": "60-foot cone",
                      "damage": "16d6", "type": "poison", "half": True},
                     {"name": "Mind Spike", "replaces": 1, "spell": True, "save": "WIS", "dc": 17, "reach": 120,
                      "sees": True, "damage": "4d8", "type": "psychic", "half_on_save": True},
                     {"name": "Noxious Miasma", "legendary_only": True, "save": "CON", "dc": 17, "reach": 90,
                      "area": "20-foot-radius sphere", "damage": "2d6", "type": "poison", "condition": "choking",
                      "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Noxious Miasma", "special": "Noxious Miasma", "once": True},
                                             {"name": "Mind Invasion", "special": "Mind Spike"},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 3,
    },
    "adult red dragon": {
        "name": "Adult Red Dragon", "size": "huge", "type": "dragon", "ac": 19, "hp": 256, "cr": "17", "speed": 40,
        "fly": 80, "multiattack": 3, "abilities": _ab(27, 10, 25, 16, 13, 23), "saves": {"DEX": 6, "WIS": 7},
        "immune": ["fire"],
        "attacks": [_atk("Rend", 14, "1d10+8", "slashing", reach=10, extra=[("2d4", "fire")])],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 21, "area": "60-foot cone",
                      "damage": "17d6", "type": "fire", "half": True},
                     {"name": "Scorching Ray", "replaces": 1, "spell": True, "reach": 120, "spell_attack": 12,
                      "rays": 3, "damage": "2d6", "type": "fire"},
                     {"name": "Command", "legendary_only": True, "spell": True, "save": "WIS", "dc": 20, "reach": 60,
                      "sees": True, "condition": "commanded", "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Commanding Presence", "special": "Command", "once": True},
                                             {"name": "Fiery Rays", "special": "Scorching Ray", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 3,
    },
    "adult silver dragon": {
        "name": "Adult Silver Dragon", "size": "huge", "type": "dragon", "ac": 19, "hp": 216, "cr": "16",
        "speed": 40, "fly": 80, "multiattack": 3, "abilities": _ab(27, 10, 25, 16, 13, 22),
        "saves": {"DEX": 5, "WIS": 6}, "immune": ["cold"],
        "attacks": [_atk("Rend", 13, "2d8+8", "slashing", reach=10, extra=[("1d8", "cold")])],
        "specials": [{"name": "Cold Breath", "recharge": 5, "save": "CON", "dc": 20, "area": "60-foot cone",
                      "damage": "12d8", "type": "cold", "half": True},
                     {"name": "Paralyzing Breath", "replaces": 1, "save": "CON", "dc": 20, "area": "60-foot cone",
                      "condition": "incapacitated", "rounds": 1,
                      "worse": {"condition": "paralyzed", "rounds": 10, "repeat": True}},
                     {"name": "Ice Knife", "replaces": 1, "spell": True, "reach": 60, "spell_attack": 11,
                      "damage": "1d10", "type": "piercing",
                      "burst": {"save": "DEX", "dc": 19, "damage": "2d6", "type": "cold", "area": "5-foot emanation"}},
                     {"name": "Hold Monster", "legendary_only": True, "spell": True, "save": "WIS", "dc": 19,
                      "reach": 90, "sees": True, "condition": "paralyzed", "repeat": True, "rounds": 10,
                      "concentration": True},
                     {"name": "Cold Gale", "legendary_only": True, "save": "DEX", "dc": 19, "area": "60-foot line",
                      "damage": "4d6", "type": "cold", "half": True, "push": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Chill", "special": "Hold Monster", "once": True},
                                             {"name": "Cold Gale", "special": "Cold Gale", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 3,
    },
    "adult white dragon": {
        "name": "Adult White Dragon", "size": "huge", "type": "dragon", "ac": 18, "hp": 200, "cr": "13", "speed": 40,
        "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(22, 10, 22, 8, 12, 12),
        "saves": {"DEX": 5, "WIS": 6}, "immune": ["cold"],
        "attacks": [_atk("Rend", 11, "2d6+6", "slashing", reach=10, extra=[("1d8", "cold")])],
        "specials": [{"name": "Cold Breath", "recharge": 5, "save": "CON", "dc": 19, "area": "60-foot cone",
                      "damage": "12d8", "type": "cold", "half": True},
                     {"name": "Freezing Burst", "legendary_only": True, "save": "CON", "dc": 14, "reach": 120,
                      "area": "30-foot-radius sphere", "damage": "2d6", "type": "cold", "condition": "iced",
                      "rounds": 1},
                     {"name": "Fear", "legendary_only": True, "spell": True, "save": "WIS", "dc": 14,
                      "area": "30-foot cone", "condition": "frightened", "rounds": 10, "concentration": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Freezing Burst", "special": "Freezing Burst", "once": True},
                                             {"name": "Frightful Presence", "special": "Fear", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 3,
    },
    # ── The ancient dragons, CR 20 to 24: as the adults of their colour, bigger and stronger.
    "ancient black dragon": {
        "name": "Ancient Black Dragon", "size": "gargantuan", "type": "dragon", "ac": 22, "hp": 367, "cr": "21",
        "speed": 40, "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(27, 14, 25, 16, 15, 22),
        "saves": {"DEX": 9, "WIS": 9}, "immune": ["acid"],
        "attacks": [_atk("Rend", 15, "2d8+8", "slashing", reach=15, extra=[("2d8", "acid")])],
        "specials": [{"name": "Acid Breath", "recharge": 5, "save": "DEX", "dc": 22, "area": "90-foot line",
                      "damage": "15d8", "type": "acid", "half": True},
                     {"name": "Acid Arrow", "replaces": 1, "spell": True, "reach": 90, "spell_attack": 13,
                      "damage": "6d4", "type": "acid", "miss_half": True,
                      "on_hit": {"condition": "acid-coated", "rounds": 1, "later": "4d4"}},
                     {"name": "Cloud of Insects", "legendary_only": True, "save": "DEX", "dc": 21, "reach": 120,
                      "sees": True, "damage": "6d10", "type": "poison", "condition": "pestered", "rounds": 1},
                     {"name": "Fear", "legendary_only": True, "spell": True, "save": "WIS", "dc": 21,
                      "area": "30-foot cone", "condition": "frightened", "rounds": 10, "concentration": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Cloud of Insects", "special": "Cloud of Insects", "once": True},
                                             {"name": "Frightful Presence", "special": "Fear", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 4,
    },
    "ancient blue dragon": {
        "name": "Ancient Blue Dragon", "size": "gargantuan", "type": "dragon", "ac": 22, "hp": 481, "cr": "23",
        "speed": 40, "fly": 80, "multiattack": 3, "abilities": _ab(29, 10, 27, 18, 17, 25),
        "saves": {"DEX": 7, "WIS": 10}, "immune": ["lightning"],
        "attacks": [_atk("Rend", 16, "2d8+9", "slashing", reach=15, extra=[("2d10", "lightning")])],
        "specials": [{"name": "Lightning Breath", "recharge": 5, "save": "DEX", "dc": 23, "area": "120-foot line",
                      "damage": "16d10", "type": "lightning", "half": True},
                     {"name": "Shatter", "replaces": 1, "spell": True, "save": "CON", "dc": 22, "reach": 60,
                      "area": "10-foot-radius sphere", "damage": "4d8", "type": "thunder", "half": True},
                     {"name": "Invisibility", "legendary_only": True, "spell": True, "invisible": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Cloaked Flight", "special": "Invisibility", "once": True},
                                             {"name": "Sonic Boom", "special": "Shatter", "once": True},
                                             {"name": "Tail Swipe", "attack": "Rend"}]},
        "legendary_resistance": 4,
    },
    "ancient brass dragon": {
        "name": "Ancient Brass Dragon", "size": "gargantuan", "type": "dragon", "ac": 20, "hp": 332, "cr": "20",
        "speed": 40, "fly": 80, "multiattack": 3, "abilities": _ab(27, 10, 25, 16, 15, 22),
        "saves": {"DEX": 6, "WIS": 8}, "immune": ["fire"],
        "attacks": [_atk("Rend", 14, "2d10+8", "slashing", reach=15, extra=[("2d6", "fire")])],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 21, "area": "90-foot line",
                      "damage": "13d8", "type": "fire", "half": True},
                     {"name": "Sleep Breath", "replaces": 1, "save": "CON", "dc": 21, "area": "90-foot cone",
                      "condition": "incapacitated", "rounds": 1,
                      "worse": {"condition": "unconscious", "minutes": 10, "wakes": True}},
                     {"name": "Scorching Ray", "replaces": 1, "spell": True, "reach": 120, "spell_attack": 12,
                      "rays": 4, "damage": "2d6", "type": "fire"},
                     {"name": "Scorching Sands", "legendary_only": True, "save": "DEX", "dc": 20, "reach": 120,
                      "sees": True, "damage": "8d8", "type": "fire", "condition": "hobbled", "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Scorching Sands", "special": "Scorching Sands", "once": True},
                                             {"name": "Blazing Light", "special": "Scorching Ray"},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 4,
    },
    "ancient bronze dragon": {
        "name": "Ancient Bronze Dragon", "size": "gargantuan", "type": "dragon", "ac": 22, "hp": 444, "cr": "22",
        "speed": 40, "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(29, 10, 27, 18, 17, 25),
        "saves": {"DEX": 7, "WIS": 10}, "immune": ["lightning"],
        "attacks": [_atk("Rend", 16, "2d8+9", "slashing", reach=15, extra=[("2d8", "lightning")])],
        "specials": [{"name": "Lightning Breath", "recharge": 5, "save": "DEX", "dc": 23, "area": "120-foot line",
                      "damage": "15d10", "type": "lightning", "half": True},
                     {"name": "Repulsion Breath", "replaces": 1, "save": "STR", "dc": 23, "area": "30-foot cone",
                      "push": True, "condition": "prone"},
                     {"name": "Guiding Bolt", "replaces": 1, "spell": True, "reach": 120, "spell_attack": 14,
                      "damage": "5d6", "type": "radiant", "on_hit": {"marked": "end"}},
                     {"name": "Thunderclap", "legendary_only": True, "save": "CON", "dc": 22, "reach": 120,
                      "area": "20-foot-radius sphere", "damage": "3d8", "type": "thunder", "condition": "deafened",
                      "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Thunderclap", "special": "Thunderclap", "once": True},
                                             {"name": "Guiding Light", "special": "Guiding Bolt"},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 4,
    },
    "ancient copper dragon": {
        "name": "Ancient Copper Dragon", "size": "gargantuan", "type": "dragon", "ac": 21, "hp": 367, "cr": "21",
        "speed": 40, "fly": 80, "multiattack": 3, "abilities": _ab(27, 12, 25, 20, 17, 22),
        "saves": {"DEX": 8, "WIS": 10}, "immune": ["acid"],
        "attacks": [_atk("Rend", 15, "2d10+8", "slashing", reach=15, extra=[("2d8", "acid")])],
        "specials": [{"name": "Acid Breath", "recharge": 5, "save": "DEX", "dc": 22, "area": "90-foot line",
                      "damage": "14d8", "type": "acid", "half": True},
                     {"name": "Slowing Breath", "replaces": 1, "save": "CON", "dc": 22, "area": "90-foot cone",
                      "condition": "slowed", "rounds": 1},
                     {"name": "Mind Spike", "replaces": 1, "spell": True, "save": "WIS", "dc": 21, "reach": 120,
                      "sees": True, "damage": "6d8", "type": "psychic", "half_on_save": True},
                     {"name": "Giggling Magic", "legendary_only": True, "save": "CHA", "dc": 21, "reach": 120,
                      "sees": True, "damage": "9d6", "type": "psychic", "condition": "giggling", "rounds": 1,
                      "die": "1d8"}],
        "legendary": {"uses": 3, "actions": [{"name": "Giggling Magic", "special": "Giggling Magic", "once": True},
                                             {"name": "Mind Jolt", "special": "Mind Spike", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 4,
    },
    "ancient gold dragon": {
        "name": "Ancient Gold Dragon", "size": "gargantuan", "type": "dragon", "ac": 22, "hp": 546, "cr": "24",
        "speed": 40, "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(30, 14, 29, 18, 17, 28),
        "saves": {"DEX": 9, "WIS": 10}, "immune": ["fire"],
        "attacks": [_atk("Rend", 17, "2d8+10", "slashing", reach=15, extra=[("2d8", "fire")])],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 24, "area": "90-foot cone",
                      "damage": "13d10", "type": "fire", "half": True},
                     {"name": "Weakening Breath", "replaces": 1, "save": "STR", "dc": 24, "area": "90-foot cone",
                      "condition": "weakened", "repeat": True, "rounds": 10, "weak": "1d10"},
                     {"name": "Guiding Bolt", "replaces": 1, "spell": True, "reach": 120, "spell_attack": 16,
                      "damage": "7d6", "type": "radiant", "on_hit": {"marked": "end"}},
                     {"name": "Banish", "legendary_only": True, "save": "CHA", "dc": 24, "reach": 120, "sees": True,
                      "damage": "7d6", "type": "force", "condition": "banished", "its_turn": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Banish", "special": "Banish", "once": True},
                                             {"name": "Guiding Light", "special": "Guiding Bolt"},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 4,
    },
    "ancient green dragon": {
        "name": "Ancient Green Dragon", "size": "gargantuan", "type": "dragon", "ac": 21, "hp": 402, "cr": "22",
        "speed": 40, "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(27, 12, 25, 20, 17, 22),
        "saves": {"DEX": 8, "WIS": 10}, "immune": ["poison"], "condition_immune": ["poisoned"],
        "attacks": [_atk("Rend", 15, "2d8+8", "slashing", reach=15, extra=[("3d6", "poison")])],
        "specials": [{"name": "Poison Breath", "recharge": 5, "save": "CON", "dc": 22, "area": "90-foot cone",
                      "damage": "22d6", "type": "poison", "half": True},
                     {"name": "Mind Spike", "replaces": 1, "spell": True, "save": "WIS", "dc": 21, "reach": 120,
                      "sees": True, "damage": "6d8", "type": "psychic", "half_on_save": True},
                     {"name": "Noxious Miasma", "legendary_only": True, "save": "CON", "dc": 21, "reach": 90,
                      "area": "30-foot-radius sphere", "damage": "5d6", "type": "poison", "condition": "choking",
                      "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Noxious Miasma", "special": "Noxious Miasma", "once": True},
                                             {"name": "Mind Invasion", "special": "Mind Spike"},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 4,
    },
    "ancient red dragon": {
        "name": "Ancient Red Dragon", "size": "gargantuan", "type": "dragon", "ac": 22, "hp": 507, "cr": "24",
        "speed": 40, "fly": 80, "multiattack": 3, "abilities": _ab(30, 10, 29, 18, 15, 27),
        "saves": {"DEX": 7, "WIS": 9}, "immune": ["fire"],
        "attacks": [_atk("Rend", 17, "2d8+10", "slashing", reach=15, extra=[("3d6", "fire")])],
        "specials": [{"name": "Fire Breath", "recharge": 5, "save": "DEX", "dc": 24, "area": "90-foot cone",
                      "damage": "26d6", "type": "fire", "half": True},
                     {"name": "Scorching Ray", "replaces": 1, "spell": True, "reach": 120, "spell_attack": 15,
                      "rays": 4, "damage": "2d6", "type": "fire"},
                     {"name": "Command", "legendary_only": True, "spell": True, "save": "WIS", "dc": 23, "reach": 60,
                      "sees": True, "condition": "commanded", "rounds": 1}],
        "legendary": {"uses": 3, "actions": [{"name": "Commanding Presence", "special": "Command", "once": True},
                                             {"name": "Fiery Rays", "special": "Scorching Ray", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 4,
    },
    "ancient silver dragon": {
        "name": "Ancient Silver Dragon", "size": "gargantuan", "type": "dragon", "ac": 22, "hp": 468, "cr": "23",
        "speed": 40, "fly": 80, "multiattack": 3, "abilities": _ab(30, 10, 29, 18, 15, 26),
        "saves": {"DEX": 7, "WIS": 9}, "immune": ["cold"],
        "attacks": [_atk("Rend", 17, "2d8+10", "slashing", reach=15, extra=[("2d8", "cold")])],
        "specials": [{"name": "Cold Breath", "recharge": 5, "save": "CON", "dc": 24, "area": "90-foot cone",
                      "damage": "15d8", "type": "cold", "half": True},
                     {"name": "Paralyzing Breath", "replaces": 1, "save": "CON", "dc": 24, "area": "90-foot cone",
                      "condition": "incapacitated", "rounds": 1,
                      "worse": {"condition": "paralyzed", "rounds": 10, "repeat": True}},
                     {"name": "Ice Knife", "replaces": 1, "spell": True, "reach": 60, "spell_attack": 15,
                      "damage": "1d10", "type": "piercing",
                      "burst": {"save": "DEX", "dc": 23, "damage": "3d6", "type": "cold", "area": "5-foot emanation"}},
                     {"name": "Hold Monster", "legendary_only": True, "spell": True, "save": "WIS", "dc": 23,
                      "reach": 90, "sees": True, "condition": "paralyzed", "repeat": True, "rounds": 10,
                      "concentration": True},
                     {"name": "Cold Gale", "legendary_only": True, "save": "DEX", "dc": 23, "area": "60-foot line",
                      "damage": "4d6", "type": "cold", "half": True, "push": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Chill", "special": "Hold Monster", "once": True},
                                             {"name": "Cold Gale", "special": "Cold Gale", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 4,
    },
    "ancient white dragon": {
        "name": "Ancient White Dragon", "size": "gargantuan", "type": "dragon", "ac": 20, "hp": 333, "cr": "20",
        "speed": 40, "swim": 40, "fly": 80, "multiattack": 3, "abilities": _ab(26, 10, 26, 10, 13, 18),
        "saves": {"DEX": 6, "WIS": 7}, "immune": ["cold"],
        "attacks": [_atk("Rend", 14, "2d8+8", "slashing", reach=15, extra=[("2d6", "cold")])],
        "specials": [{"name": "Cold Breath", "recharge": 5, "save": "CON", "dc": 22, "area": "90-foot cone",
                      "damage": "14d8", "type": "cold", "half": True},
                     {"name": "Freezing Burst", "legendary_only": True, "save": "CON", "dc": 20, "reach": 120,
                      "area": "30-foot-radius sphere", "damage": "4d6", "type": "cold", "condition": "iced",
                      "rounds": 1},
                     {"name": "Fear", "legendary_only": True, "spell": True, "save": "WIS", "dc": 18,
                      "area": "30-foot cone", "condition": "frightened", "rounds": 10, "concentration": True}],
        "legendary": {"uses": 3, "actions": [{"name": "Freezing Burst", "special": "Freezing Burst", "once": True},
                                             {"name": "Frightful Presence", "special": "Fear", "once": True},
                                             {"name": "Pounce", "attack": "Rend", "move": 40}]},
        "legendary_resistance": 4,
    },
    # ── The two that never attack (CR 0, no XP): a shrieker fungus shrieks when someone comes near; a seahorse
    # darts away underwater.
    "shrieker fungus": {
        "name": "Shrieker Fungus", "type": "plant", "ac": 5, "hp": 13, "cr": "0", "xp": 0, "speed": 5,
        "abilities": _ab(1, 1, 10, 1, 3, 1), "attacks": [], "traits": ["shriek"],
        "condition_immune": ["blinded", "charmed", "deafened", "frightened"],
    },
    "seahorse": {
        "name": "Seahorse", "size": "tiny", "type": "beast", "ac": 12, "hp": 1, "cr": "0", "xp": 0, "speed": 5,
        "swim": 20, "water_only": True, "abilities": _ab(1, 12, 8, 1, 10, 2), "attacks": [],
        "traits": ["bubble dash"],
    },
}

# Older names (and the 2014 versions) still work when the GM asks for them.
ALIASES = {"goblin": "goblin warrior", "kobold": "kobold warrior", "bugbear": "bugbear warrior",
           "hobgoblin": "hobgoblin warrior", "gnoll": "gnoll warrior",
           "spider": "giant spider", "thug": "tough", "tyrannosaurus": "tyrannosaurus rex",
           "t-rex": "tyrannosaurus rex", "acolyte": "priest acolyte",
           "rat swarm": "swarm of rats", "bat swarm": "swarm of bats", "raven swarm": "swarm of ravens",
           "insect swarm": "swarm of insects", "piranha swarm": "swarm of piranhas",
           "snake swarm": "swarm of venomous snakes", "crawling claws": "swarm of crawling claws",
           "rug of smothering": "animated rug of smothering", "will-o-wisp": "will-o'-wisp",
           "will o wisp": "will-o'-wisp", "will-o’-wisp": "will-o'-wisp", "will o' wisp": "will-o'-wisp"}


def find(kind: str) -> str | None:
    q = re.sub(r"\s*\(\d+ xp\)$", "", kind.lower().strip())  # (copied from the GM's list: "seahorse (0 XP)")
    for cand in (q, q[:-1] if q.endswith("s") else None):
        if not cand:
            continue
        if cand in MONSTERS:
            return cand
        if cand in ALIASES:
            return ALIASES[cand]
    return None

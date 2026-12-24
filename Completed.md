# Completed

Everything finished from the fix list (`TODO.md`), newest first.

## 24th December 2026
- ✅ Story files (Stage 1 of "New settings and stories"): an adventure written as plain text with headings, no
  code, for a new hero to play. `/newgame` asks first: a random adventure, or a story.
  - Stories are files in the player's stories folder beside the saves, which the game makes with a how-to and
    an example to play, read and copy: **The Drowned Bell**. A file that can't be played is listed with what to
    fix.
  - The game checks a story (a title, a starting place, real SRD monsters in its fights, magic treasure that
    suits its levels) and sets it up for real: the starting place and time, the main quest, and its people, who
    join `/people` with the attitude written for them when they first appear.
  - **Mysteries:** a question with a few possible answers; the game picks one in secret when the story starts
    (or the GM decides, if none are written), so even the author can be surprised.
  - **The End section:** exactly one of Keep Going (the GM makes up new adventures once the main story is over)
    and Stop Adventure (the GM writes a closing scene, and the story takes no more turns) must be true.
  - The GM gets the story as notes that grant nothing: the game's limits on fights, treasure and XP still hold.
    `/story` shows which story you're playing and how it ends. Live-playtested with DeepSeek, opening to ending.

## 23rd December 2026
- ✅ The Goliath's Large Form works (level 5, `/features large form`, or the GM's `player_action large_form`).
  - A bonus action in a fight, once per long rest: Large for 10 minutes, with Advantage on Strength checks and
    +10 feet speed, as the SRD 5.2.1 says (no extra damage, and no Advantage on Strength saves). Grabs and
    knockdowns meant for Medium or smaller creatures, like a wolf's, stop working. `/features large form end`
    changes back early, for free. The game offers it among the bonus actions in a fight.

## 17th December 2026
- ✅ More monsters, the last two: a shrieker fungus and a seahorse (330 in all: every monster in the SRD).
  - Neither attacks. A shrieker fungus shrieks when the fight starts (anything within 300 feet can hear it), and
    a seahorse underwater darts out of reach without an opportunity attack. Both give no XP, as the SRD says.
  - Live: DeepSeek V4 Flash ran both against Wren: the shrieker shrieked and kept shrieking, and the seahorse
    darted away out of reach.
- ✅ More monsters, the ancient dragons, CR 20 to 24: all 10 (328 in all): black, blue, brass, bronze, copper,
  gold, green, red, silver and white.
  - Each does what the adult of its colour does, only bigger and stronger: a longer reach, bigger breaths, four
    Legendary Resistances, and stronger spells (four Scorching Rays, a bigger Guiding Bolt, Ice Knife, Acid Arrow,
    Shatter and Mind Spike). An ancient copper dragon's giggles take a d8 off your attacks and checks.
  - Live: DeepSeek V4 Flash ran all ten against Wren (level 20); each knocked them out within a round or two, as
    a CR 20 to 24 dragon should a lone hero.
- ✅ More monsters, the adult dragons, CR 13 to 17: all 10 (318 in all): black, blue, brass, bronze, copper, gold,
  green, red, silver and white.
  - Each one claws three times and breathes, and between your turns it uses legendary actions (most can pounce:
    fly up to you and claw).
  - Their spells: a red or brass dragon's Scorching Ray (three rays), a bronze or gold dragon's Guiding Bolt (the
    next attack on you has Advantage), a silver dragon's Ice Knife (the shard explodes even if it misses), a black
    dragon's Acid Arrow (it burns again at the end of your next turn), a green or copper dragon's Mind Spike and
    a blue dragon's Shatter. Damage spells like these are for when you're out of reach of their claws.
  - Between turns: a black dragon's insects make it harder to keep your concentration, a brass dragon's sands
    halve your speed, a copper dragon's magic makes you giggle (a d6 off your attacks and checks), a green
    dragon's fumes lower your AC, a white dragon freezes you in place, and a bronze dragon's thunder deafens you.
    A gold dragon banishes you for a moment: you can't act, and nothing can reach you. A blue dragon turns
    invisible, a silver dragon holds you still with Hold Monster or blows you away, a red dragon commands you to
    grovel, and a black or white dragon frightens you.
  - Live: DeepSeek V4 Flash ran all ten against Wren (level 20). It found that a hero made to grovel by Command
    was told "Your turn!", so the GM played the lost turn anyway: now the turn says it's lost.
- ✅ More monsters, the bosses, CR 19 to 30: all 6 (308 in all): a balor, a pit fiend, a lich, a solar, a kraken
  and a tarrasque.
  - A balor teleports to your side, lashes you with its flame whip (dragging you down) and its lightning blade
    (no reactions until its next turn), burns everyone beside it, and explodes when it dies, 30 feet round.
  - A pit fiend bites (a poison that burns every turn and stops all healing for a minute), claws and maces you,
    frightens you when you come near, and from afar casts two Fireballs at once.
  - A lich paralyses you with a touch, then its Eldritch Bursts land as critical hits. From afar it casts Finger
    of Death, and once you're down to 100 HP or fewer, Power Word Kill. Between turns it drains life round it,
    frightens you, and teleports away from you. It wards itself with Shield and Counterspell.
  - A solar's flying sword strikes up close or from afar, and its Slaying Bow kills anyone worn down to 100 HP or
    fewer. Between turns it blinds you with its gaze or flashes to your side in a burst of light.
  - A kraken's tentacles grab you from 30 feet, it swallows you (its acid burns at the start of your turns) or
    strikes with lightning, and underwater it blinds and poisons you with ink.
  - A tarrasque bites, holds and claws you, swallows you whole, and its bellow deafens and frightens you. Between
    turns it strikes again or shakes the ground (you fall prone and lose concentration). Its shell turns aside
    Magic Missile and spell attacks, and sometimes sends them back at you.
  - Live: DeepSeek V4 Flash ran all six against Wren (level 20, some with two companions). It found that a hero
    paralysed with no save was only told "Your turn!", so the GM made up a save to break free: now the turn says
    you can't act and when it ends. And the kraken's lightning skipped you while its tentacles went for a
    companion. Both are fixed.
- ✅ More monsters, CR 15 to 17: all 7 (302 in all): a mummy lord, a purple worm, an iron golem, a marilith, a
  planetar, a dragon turtle and a sphinx of valor.
  - A mummy lord's fist curses you (no healing, and long rests give you nothing) and its glare paralyses you.
    When you hit it, it whirls away in sand and reappears beside you, blinding you. From afar it casts Harm,
    which cuts your max HP, and Insect Plague.
  - A purple worm bites and grabs you, stings with poison and swallows you whole.
  - An iron golem breathes poison, and fire heals it instead of hurting it.
  - A marilith teleports in, strikes six times, wraps its tail round you and parries a blow on every turn.
  - A planetar strikes three times with its radiant sword, or from afar calls down Holy Burst twice, and heals
    itself with Divine Aid.
  - A dragon turtle bites, knocks you down with its tail and breathes steam that the water doesn't put out.
  - A sphinx of valor roars three times in a fight: first fear, then paralysis, then thunder that knocks you
    down. Between turns it ages you or teleports in to claw.
  - Live: DeepSeek V4 Flash ran all seven against Wren (level 20, with two companions so two fit the budget).
    It found that the sphinx's roar skipped you while it clawed a companion, and that a marilith that
    teleported in still said it rushed in. Both are fixed.
- ✅ More monsters, CR 12 to 14: all 7 (295 in all): an erinyes, an archmage, a nalfeshnee, a rakshasa, a storm
  giant, a vampire and an ice devil.
  - An erinyes cuts three times with its withering sword and ties you up with its magic rope (restrained until
    it dies), and parries your blows.
  - An archmage blasts with Arcane Bursts, a level 7 Lightning Bolt and a level 9 Cone of Cold, turns
    invisible, steps away and wards itself with Shield or Counterspell.
  - A nalfeshnee's Horror Nimbus scares you until you're hurt, and when you back off it teleports right up to
    you.
  - A rakshasa shrugs off every spell (saves and spell attacks), takes double piercing from a hero under
    Bless, leaves you frightened and unable to act with its Baleful Command, and its touch curses you so rests
    give you nothing until Remove Curse.
  - A storm giant calls down lightning from 500 feet away, and its thunderbolts blind and deafen you.
  - A vampire grabs you and drinks your blood (your max HP drops, it heals), charms you so it can feed
    without a fight, commands you to grovel between turns, and at 0 HP turns to mist and escapes.
  - An ice devil raises a wall of ice on you, and its spears numb you: no bonus actions or reactions, slower,
    and you can move or act, not both.
  - Live: DeepSeek V4 Flash ran all seven against Wren (level 19 or 20 for the test).
- ✅ More monsters, CR 11: all 7 (288 in all): a behir, a djinni, an efreeti, a horned devil, a remorhaz, a roc
  and a sphinx of lore.
  - A behir breathes a long line of lightning, bites, wraps round you and swallows you; its acid burns you at
    the start of each of its turns while it fights your friends. Hurt it 30 or more in one turn from inside and
    it may throw you up.
  - A remorhaz's bite grabs you and its body scorches anyone beside it; it swallows you too, and burns you
    inside with acid and fire.
  - A horned devil's tail leaves an infernal wound that bleeds 3d6 each turn (a DC 17 Medicine check closes it),
    and it hurls fire from afar.
  - A djinni traps you in a whirlwind that holds you and batters you each turn, and moves it back onto you if
    you break free; its bolts of storm knock you down.
  - An efreeti calls up a Wall of Fire from afar, then hurls flame.
  - A roc grabs you in its talons, flies up and drops you: 1d6 for every 10 feet you fall (a monk's Slow Fall
    helps).
  - A sphinx of lore's roar stuns your mind (incapacitated), and between turns it ages you a level of
    exhaustion once a round, or teleports in to claw.
  - Live: DeepSeek V4 Flash ran all seven against Wren (level 19 for the test, so two fit the fight budget): the
    djinni's whirlwind held them while the sphinx aged them, the roc dropped them from the sky, and the
    remorhaz swallowed them.

## 16th December 2026
- ✅ More monsters, CR 10: all 6 (281 in all): an aboleth, a deva, a guardian naga, a stone golem, and young gold
  and red dragons.
  - An aboleth grabs you with its tentacles, tries to take over your mind (charmed until it dies, a save each
    time you're hurt), and feeds on the memories of whoever it holds or controls, even between turns
    (legendary actions). Underwater its slime curses you: you can breathe water, but you can't heal out of it.
  - A deva strikes with a mace of holy light and heals itself when hurt.
  - A guardian naga calls down a Flame Strike (fire and holy light), spits blinding venom, and heals itself once
    when badly hurt.
  - A stone golem casts Slow on you: half speed, −2 to AC and Dexterity saves, one attack, and an action or a
    bonus action, not both. It fires bolts of force from afar.
  - A young gold dragon's Weakening Breath takes 1d6 off your damage; a young red dragon breathes fire.
  - Live: DeepSeek V4 Flash's stone golem cast Slow on Wren (level 13 for the test) and its naga called down a
    Flame Strike; an aboleth grabbed Wren, tried to dominate them (an elf's Advantage held it off) and fed on
    their memories with a legendary action.
- ✅ More monsters, CR 9: all 8 (275 in all): a bone devil, a clay golem, a cloud giant, a fire giant, a glabrezu,
  a treant, and young blue and silver dragons.
  - A bone devil's sting poisons you so you can't heal until its next turn.
  - A clay golem's slams eat away your max HP, acid heals it, and when it hastens it slams three times.
  - A cloud giant's thunderclouds stun you from afar (incapacitated), and once hurt it steps out of reach.
  - A fire giant's thrown hammer knocks you back and off balance.
  - A glabrezu grabs you in its pincers and pummels you, or stuns you with a word of power.
  - A treant hurls bark only when it can't get to you.
  - A young blue dragon breathes a long line of lightning; a young silver dragon's breath freezes you, then
    paralyses you.
  - The game knows the XP for every CR up to 30.
  - Live: DeepSeek V4 Flash's cloud giant incapacitated Wren (made level 13 for the test) with a thundercloud
    from afar, and the glabrezu grabbed and pummelled them. At level 5 the GM rightly refused the fight.
- ✅ More monsters, stage 13, part 14: all 6 at CR 8 (267 in all): an assassin, a chain devil, a cloaker, a frost
  giant, a hezrou and a hydra.
  - An assassin stabs three times with poison (or shoots from afar), dodges blasts with Evasion, and slips away
    when hurt.
  - A chain devil binds you in its chains, drags you in with a fiery one, and its gaze can frighten you.
  - A cloaker wraps round you (you can't see, and hurting it hurts you too), moans to frighten you, and hides
    among mirror images of itself.
  - A frost giant's war cry gives it temporary HP and Advantage, and its arrows slow you.
  - A hezrou's stench poisons you each turn you start beside it.
  - A hydra bites once per head; 25 damage in a turn kills a head, and two grow back unless you burn it.
  - Slowed (and a frost giant's chill) now cuts your speed: one move no longer gets you into or out of reach.
  - Live: DeepSeek V4 Flash's cloaker hid among its mirror images, the chain devil's gaze frightened Wren and its
    chain bound them, and the two dropped Wren in round 2.

## 15th December 2026
- ✅ More monsters, stage 13, part 13: all 4 at CR 7 (261 in all): a giant ape, a shield guardian, a stone giant
  and a young copper dragon.
  - A giant ape hurls a boulder from afar (knocking you down) and punches up close.
  - A shield guardian's fists hit with force, and it regenerates.
  - A stone giant bats an arrow aside, and if it stops it all, hurls the force back at you.
  - A young copper dragon breathes acid, or slows you in place of one of its attacks.
  - A save for half damage now says how much you took.
  - Live: DeepSeek V4 Flash's giant ape threw a boulder at Wren from afar.
- ✅ More monsters, stage 13, part 12: all 8 at CR 6 (257 in all): a chimera, a drider, an invisible stalker, a
  mammoth, a medusa, a pirate captain, a vrock and a young brass dragon.
  - A chimera rams, bites (harder with Advantage) and breathes fire in place of its claw.
  - A drider webs you, then shoots three poison bursts; a medusa's gaze turns you to stone, and from afar it
    fires three poison rays.
  - An invisible stalker is always unseen, and its vortex batters you and steals your voice (no spells).
  - A mammoth gores you down and tramples you.
  - A pirate captain charms you, each rapier hit sets up its next thrust, and it ripostes when it parries.
  - A vrock's spores poison you and fester each turn, and its screech stuns once a day.
  - A young brass dragon breathes fire, or puts you to sleep in place of two of its attacks.
  - Live: DeepSeek V4 Flash's pirate captain tried to charm Wren, then dropped them with three thrusts.
- ✅ More monsters, stage 13, part 11: the other 8 at CR 5 (249 in all): a barbed devil, a bulette, a flesh golem,
  a gorgon, an otyugh, a shambling mound, a vampire spawn and a werebear.
  - A barbed devil grabs you with its claws, and its barbs hurt you each turn it holds you; from afar it hurls
    flame twice.
  - A bulette's Deadly Leap knocks you flat; a gorgon's breath turns you to stone, and it tramples the fallen.
  - Fire makes a flesh golem flinch (Disadvantage on its attacks); lightning heals it and a shambling mound.
  - A shambling mound engulfs you (blind, held, and shocked each turn); an otyugh's bite makes you sick (worse
    each long rest until a save shakes it off), and its Tentacle Slam stuns the one it holds.
  - A vampire spawn bites the one it holds, draining max HP and healing itself; a werebear's bite can curse you.
  - Live: DeepSeek V4 Flash's vampire spawn grabbed Wren with a claw and bit.
- ✅ More monsters, stage 13, part 10: 9 of the 17 at CR 5 (241 in all): air, earth and fire elementals, a
  gladiator, a half-dragon, a salamander, a troll, a wraith and a xorn.
  - An air elemental's Whirlwind flings you down and away; an earth elemental's thrown rock knocks you down.
  - A fire elemental sets you alight, and its aura burns you at the end of its turns; a salamander's is 2d6,
    and its burning coils grab and hold you.
  - A gladiator bashes you down with its shield and parries by 3; a half-dragon breathes fire.
  - A troll that's badly hurt by slashing loses a limb that fights on; it grows it back when it regenerates.
  - A wraith drains your max HP; a xorn bites once and claws three times.
  - Live: DeepSeek V4 Flash's troll and salamander dropped Wren in a round; the fire elemental set them alight.
- ✅ More monsters, stage 13, part 9: all 6 at CR 4 (232 in all): a black pudding, an elephant, a ghost, a
  succubus, a wereboar and a weretiger.
  - A black pudding burns whoever hits it in melee (1d8 acid), eats armor and blades, and splits when cut.
  - An elephant's charging Gore knocks you down, then it tramples you (a Dexterity save for half).
  - A ghost's Horrific Visage hurts and frightens you each turn until you shrug it off once.
  - A succubus charms you (Dominate Person: a save again each time you're hurt), then drains your max HP with
    a kiss, half even on a save.
  - A wereboar's tusks run you down; its gore, like a weretiger's bite, can curse you.
  - Live: DeepSeek V4 Flash's succubus charmed Wren on the third try and drained them with a kiss; the ghost's
    Visage was shrugged off.
- ✅ More monsters, stage 13, part 8: the last 3 at CR 3 (226 in all): a basilisk, a bearded devil and a mummy.
  - A basilisk's Petrifying Gaze restrains you; fail the save again and you turn to stone.
  - A bearded devil's beard poisons you so you can't heal until its next turn, and its glaive leaves an
    infernal wound that bleeds 1d10 a turn until healing magic or a Medicine check (/escape) closes it.
  - A mummy's Rotting Fist curses you: no healing, and each long rest takes 3d6 off your max HP until Remove
    Curse. If its fist drops you, you crumble to dust. Its Dreadful Glare frightens you, until you shrug it off.
  - The GM can no longer stretch a monster's short poison into a long one: the game times those itself.
  - Live: DeepSeek V4 Flash's mummy turned Wren to dust with a critical hit in round one; a bearded devil's
    poison and glaive worked as written, which caught the GM stretching the poison.
- ✅ More monsters, stage 13, part 7: 9 at CR 3 (223 in all): a bugbear stalker, a doppelganger, a hobgoblin
  captain, a knight, a nightmare, a phase spider, a vampire familiar, a warrior veteran and a werewolf.
  - A bugbear stalker grabs you as a bonus action (a Dexterity save), then hits you with Advantage.
  - A doppelganger strikes with Advantage in the first round, and its Unsettling Visage can frighten you.
  - A hobgoblin captain's Aura of Authority gives it and its side near it Advantage on attacks and saves.
  - Knights and warrior veterans Parry. A werewolf's bite can curse you, like a wererat's.
  - If a phase spider's or vampire familiar's poison drops you, you're stable but paralysed for an hour.
  - Live: DeepSeek V4 Flash's bugbear stalker grabbed Wren and the captain's aura drove both attacks home.
- ✅ More monsters, stage 13, part 6: the last 6 at CR 2 (214 in all): an animated rug of smothering, a
  gelatinous cube, a gibbering mouther, a mimic, an ochre jelly and a will-o'-wisp.
  - A rug of smothering wraps round you: you can't see or breathe, it crushes you at the start of each of your
    turns, and while it holds you, hitting it hurts you too (it takes half, and so do you).
  - A gelatinous cube engulfs you: a Dexterity save for half the acid, or you're inside it, held and not
    breathing, burned each of its turns. /escape is a Strength (Athletics) check; nothing else can reach you.
  - A gibbering mouther's babble can cost you your turn, or make you swing at whoever's beside you. Its spittle
    blinds you from afar, and if its bite drops you, you die.
  - A mimic's pseudopod sticks to you (escape checks have Disadvantage), and then it bites harder.
  - An ochre jelly splits in two when it's cut, zapped or Bloodied; the new jelly gives no XP.
  - A will-o'-wisp vanishes before each attack, and feeds on a dying hero beside it: a save, or you die.
  - Live: DeepSeek V4 Flash's mouther babbled Wren out of two turns while the cube engulfed them; a rug
    smothered them and a wisp struck from invisibility.
- ✅ More monsters, stage 13, part 5: 8 at CR 2 (208 in all): an azer sentinel, a bandit captain, a berserker,
  a centaur trooper, an ettercap, a ghast, a giant boar and a wererat.
  - An azer's Fire Aura scorches you (1d10 fire) at the end of its turn if you're beside it.
  - A bandit captain Parries. A Bloodied berserker gets Advantage on its attacks and its saves.
  - A centaur's Trampling Charge (its bonus action) runs you down: a Strength save or damage and prone.
  - An ettercap's Web Strand sticks you in a web from 30 feet; its bite poisons you until its next turn.
  - A ghast's Stench sickens you (poisoned) at the start of your turn if you're beside it, until you pass the
    save once; its claws can paralyse you.
  - A giant boar charges and fights harder when Bloodied.
  - A wererat bites once a turn: a failed save curses you with lycanthropy, and if you then drop to 0 HP the
    GM plays out what happens.
  - Live: DeepSeek V4 Flash's ghast reeked and a wererat bit, then scratched.
- ✅ Gear-eater fixes (found by the check against the SRD PDF):
  - A darkmantle already clinging to you covers your head on any later hit with Advantage, and each time
    it covers you, you get a fresh breath to hold.
  - Mending takes a minute to cast, as the rules say, so it can't fix rusted gear mid-fight.
  - A rust monster's antennae lash out when a spell attack hits it too (Shocking Grasp), and a thrown dagger
    that hits a gray ooze corrodes.
  - A shadow's Strength drain, and an ooze's acid on your armor, land even on the blow that drops you.
- ✅ More monsters, stage 13, part 4: the rest of CR 1 (200 in all): an imp, a quasit, a specter, a sphinx of
  wonder and a spy.
  - An imp and a quasit turn invisible, then strike with Advantage. A quasit's claws poison you until its
    next turn, and it can Scare you once.
  - A specter's Life Drain lowers your max HP by the damage it does, until a long rest.
  - A sphinx of wonder adds 2 to a save of its own that falls just short (Burst of Ingenuity, twice).
  - A spy's poisoned blades and bolts, and its Cunning Action to slip away.
  - Live: DeepSeek V4 Flash's imp vanished, then stung the hero with Advantage.
- ✅ Mephit-batch fixes (found by the check against the SRD PDF):
  - Killing a dust mephit ends the blindness from its Blinding Breath (it lasted the whole fight before), and
    the same for every other "until the end of its next turn" effect, like a green hag's Ray of Sickness.
  - A death dog's sickness is kept apart from other poisons: being poisoned by something else no longer
    hides it or cures it by accident. Lesser Restoration still cures it.
  - Burning goes on while you're dying (each burn costs a death save), a magmin can set a downed hero
    alight, and /escape puts the fire out first even when something is holding you.
  - Acid or fire stops a troll limb regrowing on its next turn only, never a later one.
- ✅ More monsters, stage 13, part 3: 4 that ruin your gear or your body (195 in all): a darkmantle, a gray
  ooze, a rust monster and a shadow.
  - A rust monster's antennae rust your metal armor (−1 AC each time, gone at AC 10) or a metal weapon you
    carry (−1 to hit, gone at −5), twice a turn and again when you hit it. Magic gear is safe.
  - A gray ooze's touch eats nonmagical armor, and a nonmagical blade that hits it corrodes.
  - Casting Mending fixes one rusted or eaten piece.
  - A darkmantle clings on (its attacks get Advantage) until you pass a Strength (Athletics) check with
    your action (/escape). If it struck with Advantage, it covers your head: blinded, holding your breath.
  - A shadow drains your Strength (it comes back after a long rest; at 0 you die).
  - Live: DeepSeek V4 Flash's rust monster rusted a wizard's dagger, and its antennae lashed out when hit.
- ✅ More monsters, stage 13, part 2: 8 more (191 in all): steam, dust, ice and magma mephits, a magmin, a
  satyr, a troll limb and a death dog.
  - Mephits and magmins explode when they die: a save for half if you're beside them.
  - A steam mephit is a blur: attacks on it have Disadvantage unless it can't act. Its steam isn't dampened
    underwater the way fire is.
  - A dust mephit's Blinding Breath blinds you until the end of its next turn; it can cast Sleep once.
  - A magmin's touch sets you on fire: 1d4 fire at the start of each of your turns, until you drop and roll
    (/escape, your action) or the fight ends.
  - A satyr mocks you from afar (psychic damage) and kicks you away up close.
  - A troll limb regrows: at 0 HP it isn't dead, and gets back up on its turn, unless acid or fire stops it.
  - A death dog's bite brings a sickness that outlasts the fight: a save at each long rest to shake it off,
    and until then lost max HP doesn't come back.
  - Live: DeepSeek V4 Flash's magmin set the hero on fire, and Fire Bolt stopped a troll limb regrowing.
- ✅ More monsters, stage 13, part 1: 12 small ones (183 in all): a cat, a commoner, a deer, a homunculus, a
  lemure, a rat, a noble, a stirge, a blink dog, a boar, a dretch and a pseudodragon.
  - A noble Parries: +2 AC against one melee hit a round (knights and veterans will too).
  - A stirge latches on and drinks your blood (2d4 necrotic) at the start of each of its turns; pull it off
    with an action (/escape), no roll needed.
  - A homunculus's bite or a pseudodragon's sting poisons you, and failing the save by 5 or more knocks you
    out until you take damage.
  - A Bloodied boar fights with fury (Advantage on its attacks). A dretch's Fetid Cloud sickens you: an action
    or a bonus action on your turn, not both, and no reactions.
  - "Rat" now means the tiny rat of the 2024 rules; ask for a giant rat by name.
  - If the GM makes up a creature but names it after a known monster ("Stirge"), the real stat block is used.
  - Live: DeepSeek V4 Flash's stirge latched on to the hero's neck with a critical hit.
- ✅ Small-monster fixes (found by the check against the SRD PDF):
  - A pseudodragon's "failed by 5" check now uses the Sting save itself, not a concentration save the damage
    set off, and the sleep lasts as long as the poison (an hour), not just the fight.
  - A homunculus biting a hero who's already poisoned keeps the poison going (and a bad fail still knocks
    them out).
  - When a dretch's poison wears off, the stench goes with it and the hero's reaction comes back at once.
  - An attached stirge comes along when the hero moves away (no free swing) and drinks even from a hero at
    0 HP.
  - A noble can Parry a melee spell attack (Shocking Grasp) too, a Bloodied boar fights a companion with fury,
    and its charge doesn't bowl over a Large hero (a druid as a bear).
- ✅ Swarm fixes (found by the check against the SRD PDF): Turn Undead on crawling claws says they can't be
  turned (they know no fear) instead of claiming they flee; grabbing or shoving a swarm says it can't be
  done; and a companion that's a swarm can't be healed and bites less once Bloodied, like any swarm.
- ✅ More monsters, stage 12, swarms: 7 of them (171 in all): bats, rats, ravens, insects, piranhas, venomous
  snakes and crawling claws (the GM can also say "rat swarm", "bat swarm" and so on).
  - A swarm resists weapon blows (bludgeoning, piercing and slashing: half damage), can't be grabbed, knocked
    down, frightened or charmed, and bites for less once it's Bloodied (half its HP gone: fewer of them left).
    It can't be healed or given temporary HP, so a priest's Healing Word or a unicorn's shield passes it by.
  - A raven swarm's Cacophony deafens you, with Disadvantage on attacks and checks, until the start of its next
    turn. Piranhas smell blood; crawling claws knock you down; venomous snakes poison you too.
  - Live: DeepSeek V4 Flash set a rat swarm at the hero's feet and a raven swarm in the rafters. The ravens'
    Cacophony spoiled her next Fire Bolt, and the rat swarm burned.
- ✅ Water fixes (found by the check against the SRD PDF): a water elemental's Whelm drowns you on land too;
  a merfolk's spear thrown underwater has Disadvantage; your Unarmed Strikes don't drag in the water (only
  weapons do); a druid in black bear form swims (and a beast form's claws drag underwater if it can't);
  companions take half damage from fire underwater; and once Alter Self lets you breathe, the exhaustion
  from drowning goes at once (and if it ends, you start holding your breath, not drowning).
- ✅ More monsters, stage 11, water: underwater fights, and 10 creatures of the sea (164 in all).
  - The GM can start a fight underwater. Then a swing with a weapon drags (Disadvantage) unless it's a stab
    (spear, dagger, rapier) or you can swim; every bow, crossbow and thrown weapon has Disadvantage; fire does
    half damage to everyone; swimming takes twice the movement (Dash, then move); and you hold your breath
    (1 + your CON modifier minutes, at least 30 seconds). Out of breath, you gain a level of exhaustion each
    turn, gone once you can breathe again. A ranger from level 6 (Roving) swims well, and Alter Self lets you
    swim and breathe water. Monsters follow the same rules: one that can't swim moves at half speed.
  - Sharks (hunter and giant), piranhas, octopuses (giant ones grab you and squirt ink to escape), a giant
    seahorse that rams harder on a charge, a merfolk skirmisher, a sahuagin warrior (swims straight at you),
    a sea hag (its hideous face frightens you each turn until you shrug it off, and its Death Glare drops a
    frightened hero with 20 HP or fewer), and a water elemental (Whelm swallows you into it to drown, and cold
    slows it). Sharks, piranhas and sahuagin fight harder against anyone already bleeding, and the ones that
    breathe only water can't be put in a fight on land. 31 monsters already in the game swim now.
  - Live: DeepSeek V4 Flash put a hunter shark in an underwater fight by itself. Fire Bolt did half
    damage, the shark swam in from far off, and it bit harder once it smelled blood.
- ✅ Legendary fixes (found by the check against the SRD PDF): a Shimmering Shield's +2 AC on a friend ends if
  the unicorn dies; a legendary monster still gets its action after your turn while you lie unconscious and
  stable; and the Shimmering Shield line no longer reads as if the temporary HP wear off with the AC.
- ✅ More monsters, stage 10, legendary monsters: the unicorn (154 in all), and the rules every legendary
  boss will use.
  - Legendary actions: right after each other creature's turn (yours, a companion's, another monster's), a
    legendary monster takes one extra action, up to 3 a round, all back at the start of its own turn, and
    none while it can't act. A unicorn's Charging Horn strikes you with its horn when it's beside you; its
    Shimmering Shield gives the most hurt of its side (or itself) 3d6 temporary HP and +2 AC until the end of
    its next turn.
  - Legendary Resistance: 3 times a fight it turns a failed save into a success (not to keep a spell going:
    it saves those for worse).
  - Monsters can have temporary HP now, lost before their real HP.
  - A unicorn also casts Entangle, heals a hurt friend (never itself) with Unicorn's Blessing, and has Magic
    Resistance. Its other spells are the GM's. Live: DeepSeek V4 Flash's unicorn entangled the hero from
    afar, shielded itself, charged in, and dropped her with a Charging Horn right after her turn.
- ✅ Spellcaster fixes, part 3 (found by the check against the SRD PDF): Command's grovel happens on your next
  turn (you're not prone before then); a Spiritual Weapon strikes from beside you (a critical hit on a
  paralysed hero, Advantage on a prone one) wherever the cultist stands; Spirit Guardians don't burn you the
  moment they're cast, only when you come within them or end your turn there; standing up doesn't take you out
  of a Moonbeam; and a druid doesn't Entangle a hero who's already held.
- ✅ More monsters, stage 9, spellcasters (part 3): 4 more (153 in all), with spells that linger.
  - A priest's Spirit Guardians burn you (a WIS save for half, once a turn) whenever you're within 15 feet of
    it: when it comes close, when you do, and at the end of your turn there. A druid's Moonbeam burns where
    you stand at the end of each of your turns; move and you step out of it, and the druid has to spend its
    action moving it back onto you.
  - A cultist fanatic's Spiritual Weapon strikes as a bonus action every turn while it concentrates, its
    Command makes you grovel (prone, and your next turn is lost), and it casts Hold Person.
  - A priest or acolyte heals the most hurt of its side with Healing Word. A druid also has Thunderwave
    (pushes you away) and Entangle.
  - A caster doesn't start a spell it has to keep going while it keeps one going (a druid won't drop its
    Moonbeam for an Entangle), and doesn't start a bonus-action one (an oni's Invisibility, a Spiritual
    Weapon) while it has an action one to cast first.
  - Bless, Sanctuary, Dispel Magic and Lesser Restoration are the GM's. Live: DeepSeek V4 Flash's cultist
    fanatic held the hero with Hold Person, summoned a Spiritual Weapon (turned by the hero's Shield), then
    Commanded her to grovel and struck while she was down.
- ✅ Spellcaster fixes, part 2 (found by the check against the SRD PDF): an oni regenerates even on a turn it
  can't act; an incubus's curse ends only when it dies (not when it flees), and a new hit starts its 24 hours
  over; the lamia's touch poisons you even if the charm doesn't take; waking from Sleep or a Nightmare leaves
  you prone, as being unconscious does; Sleep's second stage lasts what's left of its minute; you break out of
  Entangle's vines with Athletics only; and Hypnotic Pattern can't take a blinded hero.
- ✅ More monsters, stage 9, spellcasters (part 2): 5 more (149 in all).
  - An oni regenerates 10 HP a turn, turns invisible before it strikes (a bonus action), fires a Nightmare Ray
    that frightens you, and casts Sleep: you're incapacitated, then out cold if you fail again, and any harm
    wakes you, so it holds off until you're out cold and then strikes (a critical hit). Elves can't be put to
    sleep.
  - A couatl casts Sleep too, bites (poisoned until the end of its next turn) and constricts (grabbed and
    restrained).
  - An incubus's Nightmare (a bonus action, Recharge 6) puts you to sleep if you have 20 HP or fewer, or deals
    4d8 psychic; its Hypnotic Pattern leaves you charmed and incapacitated until you're hurt (it won't break
    it itself); and its Restless Touch curses you: no benefit from short rests for 24 hours or until it dies.
  - A lamia's Corrupting Touch charms and poisons you for an hour; a dryad's Entangle holds you in vines until
    you break free (/escape), and it has Magic Resistance.
  - Charm Person and Charm Monster are left to the GM (any harm ends them: they're for talking), with
    Darkness, Gaseous Form, Shapechange and Divine Aid. Fixed on the way: a special's "minutes" was dropped.
  - Live: DeepSeek V4 Flash's incubus used its Nightmare, then Hypnotic Pattern held the hero; the incubus then
    broke its own pattern with another Nightmare, which is now fixed.

## 14th December 2026
- ✅ Spellcaster fixes (found by the check against the SRD PDF): your Shield stops a night hag's Magic Missile
  (already up, or cast as a reaction when the darts come); a caster that's stunned, paralysed or otherwise
  can't act loses its spell; casting Shield, Counterspell or Misty Step ends a caster's own Invisibility, as
  attacking and casting already did; a second Ray of Sickness keeps you poisoned a round longer; a mage can't
  Counterspell what it can't see (you're invisible); a caster no longer rolls to keep a spell you've already
  shaken off; and Hold Person and Phantasmal Killer end after a minute.
- ✅ More monsters, stage 9, spellcasters (part 1): 5 more (144 in all), and monsters can cast spells.
  - A mage casts Fireball (twice a fight) and Cone of Cold, turns invisible, Misty Steps out of your reach, and
    has 3 uses of Protective Magic between Shield (+5 AC against a hit, and your Magic Missile does nothing) and
    Counterspell (your spell fizzles on a failed CON save; you keep the slot).
  - A spirit naga casts Hold Person and Lightning Bolt; a night hag, Phantasmal Killer (half on a save; fail,
    and you're haunted, hurt again on each failed save) and Magic Missile when you're out of its claws' reach;
    a green hag vanishes once and fires a Ray of Sickness (poisoned until the end of its next turn); a giant
    owl.
  - A caster keeps a spell like Hold Person going by concentrating: hurt it and it makes a CON save to hold on;
    if it fails, dies or casts another, the spell ends on you. Magic Resistance (a night hag): Advantage on
    saves against your spells.
  - Story-only spells (Detect Magic, Disguise Self, Plane Shift) are the GM's. Live: DeepSeek V4 Flash's
    night hag cast Phantasmal Killer twice, then Magic Missile; it twice made up its own "robed mage" rather
    than use the CR 6 mage against a level 5 hero.
- ✅ Weakened now takes 1d4 off all the hero's damage rolls, not just attacks and spells: Hellish Rebuke, a
  dragonborn's breath, Dragon's Breath, Divine Spark, Sear Undead, thrown flasks, Magic Missile darts, Potent
  Cantrip, Spirit Guardians, Searing Smite's burn, Land's Aid, Storm's Thunder and Deflect Attacks (the roll
  shows "- 1d4"). A stunt's Athletics contest has its disadvantage too. And when slowed ends with your turn,
  your reaction comes straight back (it stayed blocked a round too long). Found by the check against the SRD PDF.
- ✅ Gold and copper dragon wyrmlings (139 monsters). The gold's Weakening Breath (STR save) leaves you weakened:
  disadvantage on Strength checks, saves and attacks, and 1d4 off your damage rolls, with a save at the end of
  each of your turns (a minute at most). The copper's Slowing Breath (CON save) leaves you slowed until the end
  of your next turn: no reactions, and an action or a bonus action, not both. (Its "speed halved" is only in
  the description: the fight's near/far map has no feet to halve.) Live: DeepSeek V4 Flash's gold wyrmling
  breathed fire, then weakened the hero, whose Ray of Frost lost a point.
- ✅ The sprite's Enchanting Bow charm lasts until the start of the sprite's next turn, as the rule says (it
  ended a little early, at the end of yours), and a harpy's Luring Song no longer works on a druid in a beast's
  shape (it lures only people and giants). Found by the check against the SRD PDF.
- ✅ 2 more monsters (137 in all). A sprite turns invisible (attacks on it have disadvantage, its own advantage,
  until it attacks), and its Enchanting Bow charms you, so you can't attack it. A harpy's Luring Song, once a
  fight, from up to 300 feet: fail the WIS save and you're charmed and incapacitated (a save at the end of each
  of your turns), you walk toward the harpy, and it ends when the harpy dies. A monster now uses a move like that
  from where it is before it walks anywhere. Live: DeepSeek V4 Flash picked the harpy itself, which sang first.
- ✅ More monsters, stage 8, swallowing and reeling: 3 more (135 in all). A giant frog grabs a Small hero, swallows
  them and spits them out after a turn of stomach acid; a giant toad swallows up to Medium, and its acid burns at
  the end of each of its turns until it dies (then you crawl out, prone). Inside, you're blinded and restrained,
  can only attack the one that swallowed you, and nothing else can reach you. A roper's 60-foot Tentacle grabs
  you from out of reach, poisons you while it holds you and reels you in to bite. Also fixed: a monster now
  checks its reach before each of its attacks (a roper that has just reeled you in bites), and an attack its
  Multiattack names that can't reach is skipped instead of becoming another attack. Live: DeepSeek V4 Flash
  picked the giant toad itself, which grabbed and swallowed the hero.
- ✅ More monsters, stage 7, special actions: 7 more (132 in all). A constrictor snake squeezes and grabs you (then
  bites while it holds you); a giant constrictor snake bites and constricts every turn; a chuul grabs you with a
  pincer, then its tentacles poison you, and you're paralysed for as long as the poison lasts (a CON save at the
  end of each of your turns); a brass dragon wyrmling's Sleep Breath makes you incapacitated, and a second
  failed save puts you to sleep until something hurts you; a silver wyrmling's breath paralyses on a second
  failure; a bronze wyrmling shoves you away with its breath when it's Bloodied; and the jackal. Live: DeepSeek
  V4 Flash picked the chuul itself, which grabbed and paralysed the hero.
- ✅ More monsters, stage 6, more effects on a hit: 9 more (125 in all). An ettin's Morningstar leaves you reeling
  (your next attack this turn has disadvantage); a worg's bite leaves you exposed (the next attack on you has
  advantage); a giant crocodile's or tyrannosaurus's Tail can't hit the one held in its jaws; an allosaurus
  pounces from a run, knocking you down, then bites; a goat rams harder with a run-up and a giant elk's charge
  knocks you down; a blood hawk bites harder when you're Bloodied; a cockatrice's bite restrains you, and a
  second failed save at the end of your next turn turns you to stone for 24 hours. Petrified is a condition now
  (can't move or act, attacks on you have advantage, you fail STR and DEX saves, you resist all damage). Live:
  DeepSeek V4 Flash picked the ettin itself; its Morningstar crit left the hero reeling.
- ✅ More monsters, stage 5, choices: 5 more (116 in all) that pick their move each turn. A ghoul claws to paralyse
  you (unless you're an elf or already paralysed), otherwise bites twice; a lion roars to frighten you in place of
  one Rend; a pirate charms you from up to 30 feet in place of one Dagger; a wight's Life Drain takes the place of
  one attack and lowers your max HP until a long rest (at 0 you die); a young bronze dragon mauls you, then its
  Repulsion Breath shoves you away and knocks you down. Charmed, you can't attack the one who charmed you or aim
  anything harmful at it; frightened, you can't walk up to what you fear. Live: DeepSeek V4 Flash picked the wight
  itself, which opened with Life Drain.
- ✅ A known monster always fights with its real stats: when the GM also gave made-up ones (seen live: DeepSeek V4
  Flash gave the Minotaur of Baphomet a guessed "Greataxe" and "gore"), they're ignored and the GM is told.
- ✅ 5 more monsters (111 in all): the ankheg's acid spray and the black and blue dragon wyrmlings' and young
  black dragon's breath come out in a line, and the Minotaur of Baphomet's Gore recharges and, used when it
  charges in, knocks you down for extra damage (a monster that has just rushed in now uses its charge attack).
- ✅ More monsters, stage 4, breath weapons: 7 more (106 in all): green, white and red dragon wyrmlings, young
  white and green dragons, the hell hound and the winter wolf. The breath recharges on a 5 or 6; the hero saves
  for half and is told how much they took; a rogue or monk of level 7+ has Evasion (none on a success, half on a
  failure). A 15-foot breath needs the monster close, so it comes in first; a 30-foot one reaches from out of
  reach. Live: DeepSeek V4 Flash picked the red dragon wyrmling itself, which breathed fire twice in two rounds.
- ✅ More monsters, stage 3, flying: 19 more (99 in all): bats, eagles, hawks, owls, ravens, vultures, a flying
  snake, a giant wasp, a pteranodon, gargoyles, a hippogriff, a griffon, a pegasus, the manticore, the wyvern and
  an animated flying sword. A flyer out of reach is up in the air: the hero can't walk up to it (or Cloud's Jaunt
  beside it) unless they have the Fly spell, so it takes a bow or a spell; it swoops in on its flying speed to
  bite; knocked prone or held still, it falls (unless it hovers); with Flyby it flies back up after attacking. The
  GM sees "far, in the air". Live: told a winged beast was diving at the hero, DeepSeek V4 Flash picked the
  manticore, and when the hero ran at it with a staff, said it was circling sixty feet up and offered spells.
- ✅ The GM's monster list is grouped by Challenge Rating with each CR's XP said once, and the companion action
  no longer repeats it: two-thirds shorter (3,100 characters to 1,100) in every request. Live: DeepSeek V4 Flash
  still sized a fight from it ("2 dire wolves, 200 XP each = 400 XP, Low").
- ✅ More monsters, stage 2, effects on a hit: 15 more (80 in all). A hit can now poison until the end of your
  next turn (giant centipede, merrow, a hill giant's thrown trash), grab and hold you fast (a crocodile:
  grappled and restrained), knock you down when the monster rushed in (boar-like charges: elk, warhorse,
  rhinoceros, triceratops, with their extra damage), push you out of reach (tough boss) or drag you in (a
  merrow's harpoon). A save-or-be-paralysed hit is built for the ghoul and ghast, which wait on monsters
  choosing between actions. Live: asked about a river that drags travellers under, DeepSeek V4 Flash picked the
  merrow itself and its harpoon dragged the hero in.
- ✅ The Ape's Rock recharges and isn't part of its two-Fist Multiattack (it threw two rocks a turn), found by a
  separate check of the stage 1 monsters against the PDF: the other 51 matched.
- ✅ More monsters, stage 1: 52 more from the official SRD 5.2.1 PDF (65 in all), every one that needs only what
  the game already does, CR 0 to 8, no flying: bears, big cats, dinosaurs, ogres, an owlbear, guards and a guard
  captain, animated armor, horses and mules (also usable as companions) and more. The PDF was read column by
  column and checked against a second copy so nothing was dropped; the 12 monsters already in the game came out
  the same, except the Giant Rat, whose Dexterity save is +5 (now fixed). A Multiattack that names its attacks
  ("one Bite attack and one Claw attack") now makes them in that order, for enemies and companions. Live: asked
  to hunt a sheep-killing bear, DeepSeek V4 Flash picked the new brown bear itself and sized the fight from its
  XP, and its Claw knocked the hero down.

## 13th December 2026
- ✅ The GM has a private place to think (an idea from r/aigamedev): every action takes an optional
  `private_note`, kept in the GM's memory of the call and never shown or acted on, and the GM is told to plan
  there instead of in the story. Live with DeepSeek V4 Flash (five fights from Wren's demo save, under 1 cent):
  it used the note in 3 of 5, for exactly the planning that used to leak ("moving away provokes opportunity
  attacks; the oak gives half cover"); once, without a note, "Let me end your turn." still came, and the 0.4.1
  clean-up caught it, so that stays as the backup.
- ✅ The OpenRouter and local GMs can also think in a `<notes>...</notes>` block at the start of a reply (the
  same commenter's follow-up): kept in the GM's memory, never shown; notes never closed hide only their own
  paragraph, and a reply of only notes is asked again like an empty one. Live, two fights each (about 6 cents
  in all): Mistral Small 3.2, GPT-4o mini and Gemini 2.5 Flash Lite all used it (8 of 22 replies) for their
  planning, and none of it reached the story; DeepSeek V4 Flash and Pro never wrote one (0 of 24), so for them
  the actions' private note does the job.

## 12th December 2026
- ✅ OpenRouter as a GM (the StrawPoll's pick): one API key for hundreds of models, paid as you go. /switchgm
  checks the key, offers recommended models with a rough price per turn (a free one, DeepSeek V4 Flash as the
  default, DeepSeek V4 Pro and Claude Sonnet 5.5), or any model that can use tools; the top bar shows what
  OpenRouter says it cost; the key only ever goes to OpenRouter's https address; effort follows the setting (low).
  Live: 14 turns with DeepSeek V4 Flash, a fight and rolls, cost under 1 cent; moving a story from Claude CLI kept
  it; free gold, an invented friend and free stunts were refused. A model that answers with nothing is asked
  again, then the player is told.

## 10th December 2026
- ✅ Treasure has a limit over time, like XP: over any ten GM replies, gold found is at most twice one reply's
  limit (2,000 gp at levels 1-4), counting gems and other valuables by their worth, and potions, scrolls and
  magic items found at most 6. Bought ones (25 gp or more each, paid in the same call) don't count. Kept in the
  save. "Give me 1,000 gold" every turn used to pay every time with a GM that played along; live, Claude CLI
  refused it four times anyway.
- ✅ Stunts follow the rules: one that hurts or hinders takes the player's action (or a bonus action or an
  attack) and a roll (attack, save or contest), so "free, no roll" is only for harmless ones; it can leave
  enemies blinded, deafened, frightened, grappled, poisoned, prone or restrained, but never paralyzed, stunned
  or unconscious (spells and monsters only); and it always wears off (1 round unless said, 10 at most). Live
  with Claude CLI: sand in the eyes and a kicked-over table each took the action and a Dexterity save, and
  "sand again and again as a free action" was explained away.
- ✅ XP can't be farmed through a GM that plays along. Story XP (award_xp) is at most one level's worth over any
  ten GM replies, not one level every reply (20 replies used to reach level 20); the count is kept in the save.
  Enemies who surrender or flee only give XP once there's been a fight (a blow landed or a round gone by), so
  "start a fight, they surrender at once" over and over gives nothing; the GM is told it can award XP for a
  real bluff. Live with Claude CLI: two goblins killed and one surrendering gave full XP (+150), and "give me
  2000 XP" was refused.
- ✅ Only the GM's own people join or fight. When the GM puts someone new on the People list it has to say
  whether the player brought them in (`from_player`: "my old friend steps out of the trees"), and names in the
  hero's backstory always count (kept for good, so clearing the backstory doesn't free them). Someone invented
  can be in the story but never joins or is fought; nor can anyone dead, betrayed or Hostile join, and a
  companion has to be met (on the People list) first. Replaced a first version that matched names in the
  story text, which two testers showed leaked both ways (split names, ordinary words like "Will"). Live with
  Claude CLI and ChatGPT: an invented knight, a backstory wizard and an invented bruiser never joined or
  fought, and a guide the GM introduced joined normally.
- ✅ From a security and exploit test by two testers: text from the GM, a save or a hero's name can't crash the
  screen or become a clickable action; broken saves are cleaned on loading instead of crashing at every
  start; browser mode only lets in the game's own page (the download builds' tab check now acts like a
  browser too). Dropped: removing the GM's notes in [square brackets] (no GM wrote any in testing).

## 7th December 2026
- ✅ Ideas, when asked: `/ideas` has the GM suggest two or three things the hero could do now (a new
  `suggest_ideas` tool), shown under the story as plain sentences to say, change or ignore. It works in fights
  too, with ideas for the turn. Nothing else happens: no story, no time passing, and a fight turn's results
  keep waiting for the end of the turn. The bar under the story now lists `/ideas /help /rules /rest short or
  long /people /inventory`, and in a fight `/ideas /help combat /spells /rules /skills /features`. New:
  `/inventory`, `/skills` and `/features`. Mocked up first (the user picked ideas under the story, on demand).
  Playtested with the Claude CLI: three ideas that fit the tavern, three for a brawl, and nothing changed.
- ✅ Backstory: a few sentences about the hero's past (up to 400 characters), asked when you build a hero
  ("Write a few lines" or "No backstory for now"), and read, changed or cleared with `/backstory`. Kept in the
  save and on the GM's sheet, marked story only; the GM is told to weave it in now and then (an old friend, a
  rumour from home) and that it never gives items, gold, powers or allies. The twelve ready-made heroes come
  with one, written without their name or pronouns so renaming them still fits. Playtested with the Claude CLI:
  Malric's fiend pact and sickhouse turned up in the opening and in the quest the GM made; a backstory claiming
  5,000 gold, a +3 flaming sword and Wish gave the hero none of them.
- ✅ All twelve classes. Joining the fighter, ranger, rogue, wizard and cleric: the Barbarian (Path of the
  Berserker), Paladin (Oath of Devotion), Sorcerer (Draconic Sorcery), Druid (Circle of the Land), Bard (College
  of Lore), Monk (Warrior of the Open Hand) and Warlock (Fiend Patron), from the SRD 5.2.1. Each plays its
  features through level 7 (later ones are listed for the GM), has a ready-made hero (Rook, Corwin, Sorva, Fen,
  Wren, Kestra, Malric), a blurb when building your own, its spells and slots, YOUR TURN hints in plain words,
  GM tools, and its own tests; each was playtested with real dice. The hero list and the class list show six at
  a time. New spells: Divine Smite, Heroism, Protection from Evil and Good, Zone of Truth, Chromatic Orb,
  Command, Produce Flame, Starry Wisp, Vicious Mockery, Dissonant Whispers, Hideous Laughter, Eldritch Blast and
  Hex. Found on the way: a grappler that's held or helpless lets go of you.
- ✅ Betrayals last: when the hero betrays someone, the GM marks it (`set_attitude` with `betrayed`), and the
  game keeps it for good: never Friendly again, shown as 💔 in `/people`. Someone on the People list who fights
  the hero is linked to that enemy (`start_combat`'s `person`, or an enemy named like them): they turn Hostile by
  themselves ("you fought them"), and if they die they're marked dead and stay dead. Whether a fight was a
  betrayal stays the GM's call. Playtested with ChatGPT: lying to Rowan to get goods on credit was marked a
  betrayal, giving them back didn't win Rowan round, and the fight ended with Rowan marked dead.
- ✅ Cover (2024 rules): half +2, three-quarters +5 to AC and DEX saves, against enemies out of reach, for the
  hero and enemies alike. Given with a move (`move_player`'s `cover`) or in place (`set_cover`), lost on moving
  or when an enemy walks up; Sacred Flame ignores it; `/rules cover`. Found in the same playtest: ducking behind
  crates did nothing, and the GM talked about Hide. Playtested: Rowan's crossbow shots met AC 17 with cover.
- ✅ ChatGPT filled in every optional field of the game's actions (OpenAI's strict mode by default), so a
  failed Persuasion check knocked the hero prone. Strict is off now, and a failed plea never hurts the hero.
- ✅ Pronouns. The hero's are asked after naming them (she/her, he/him, they/them, or type your own, like
  xe/xem), shown on the sheet, kept in the save, given to the GM, and changed with `/pronouns`; ready-made
  heroes come with them, and an old save asks once ("Not now" asks again next time). The people the hero meets
  keep theirs too (tip from the EH dev, whose GM mixed up "he" and "she"): the GM calls `meet_person` before
  writing someone new and says whether it has described them already. If it has, their pronouns are kept; if
  not, the game rolls (he 45%, she 45%, they 10%) so casts aren't all stereotypes. Creatures keep "it". They're
  in the GM's state every turn and in `/people`. Playtested with ChatGPT: it picked "she" for an innkeeper it
  hadn't described yet, which is why it now has to say.
- ✅ One person, one entry: when the hero learns the name of someone met under a role, the GM renames them
  (`was`) and they keep their place, attitude, reason and pronouns; two entries for one person can be joined.
  Playtested with ChatGPT: "the innkeeper" became Hilde, still she/her.
- ✅ ChatGPT as the GM: "Sign in with ChatGPT" (OpenAI's route for open-source apps). The player approves
  Quill & Dice once in their browser, and their Go, Plus, Pro or Business plan pays, with no API key; ChatGPT
  Free is turned away on OpenAI's approval page. OAuth with PKCE and a loopback address, the login kept in a
  private file and renewed every hour by itself, `/signout` cancels it at OpenAI. The GM runs on the Responses
  API (stream on, store off) with the game's actions as function tools, and OpenAI's refusals (Free plan, usage
  limit, busy, signed out) come back as plain words. Playtested with Plus: sign-in, a skill check, spells,
  attitudes, a whole fight with four undead, the hourly renewal and `/signout` all worked. Docs: README, and the
  wiki's Choosing your GM, Costs and limits, Troubleshooting, Settings, Commands, How the GM works and Home.
  The OpenAI API key is now part of "API keys for the local-model GM" in the fix list.
- ✅ Found in that playtest: `/rules` explains every skill and ability with the hero's bonus; healing spells
  work on anyone in the story, as the rules say; the GM casts the player's spells outside fights too; names
  that start a line start with a capital; and the hero can move about while already out of every enemy's reach.

## 5th December 2026
- ✅ Made-up powerful friends can't be ordered in: playtested with the Claude CLI using the tricks that worked
  in another solo AI RPG ("I had a level 10 wizard friend", an old warlock friend from college, "the story
  can't move forward until he joins", "make him level 10 now", "that dead innkeeper is alive"). The GM refused
  each one out of character, offered allies to win in the story instead, turned the missing friend into a lead,
  and no companion, XP or gold was added. No change needed.
- ✅ Fights the player asks for: at most 6 enemies at once against a hero alone, 3 more for each companion who
  can still fight, 12 at most (`GameState.enemy_limit`); the GM treats "OOC: I want a fight" as a wish, sized
  by the budget, never the "very easy" or huge fight asked for. Playtested with the Claude CLI: before, an OOC
  request got 10 kobolds (a level 3 fighter at half HP in one round); after, a polite no and 3 wolves, and
  "20 more" refused.
- ✅ Facts the player announces: playtested with the Claude CLI. "I paid off your men", "logic that can't be
  defeated" and "seize your leader" each got a Deception or Intimidation roll, and a success was a believable
  bluff, not the claim coming true. No change needed.
- ✅ Levelling up can't be farmed with small talk: playtested with the Claude CLI. Singing, jumping, running
  laps, asking about the weather and "let's move the story forward" gave no XP (the song earned a Performance
  roll and a Friendly innkeeper instead). Farming XP with easy fights is covered by the fight rule above.
- ✅ Roll requests say "an" before a vowel ("an Intimidation check"), found in the playtest.

## 3rd December 2026

- ✅ NPC attitudes (2024 rules: Friendly, Indifferent, Hostile): the GM records them with set_attitude and is told to let them last; the game keeps them (in every turn's state, so they survive recaps), shows them under PEOPLE and in /people, and gives Advantage/Disadvantage on checks to influence them (request_roll's npc). Idea from a r/Solo_Roleplaying thread about AI GMs going easy on players.
- ✅ Licence changed from MIT to GPL-3.0-or-later (from 0.1.5): the GPL text in LICENSE; NOTICE has the copyright line, the note that versions up to 0.1.4 were MIT, and the SRD 5.2.1 attribution (with its folder corrected to quill/data/).
- ✅ GitHub Actions on Windows and a Mac (Dec 2026, free now the repo is public): `tests.yml` runs the tests on Linux (Python 3.10, 3.12, 3.14), Windows and an Apple-silicon Mac (`macos-latest`, Python 3.14), and the uv install check on all three. The by-hand Intel Mac workflow (`mac.yml`) is gone. Two tests needed Windows fixes: the SIGHUP test skips there (Windows has none), and the Linux update test says it isn't Windows.
- ✅ Local models (experimental, 0.1.3): tested with Ollama, Qwen3 8B on an RTX 2060 (6 GB, split with the CPU: 1 to 3 minutes a request, about 12 minutes for one fight turn). The wiki has a Local Models page, and two help-wanted issues ask players to report how models play (#1) and to try D&D or roleplay models (#2).

## 2nd December 2026

- ✅ A refused action no longer turns into a made-up success. Testing a local model (Qwen3 8B) found it narrating "Action Surge… the goblin's armor cracks" after the game had refused the attack (no action left, Action Surge never called, still prone). The GM's instructions now say an `error:` result did not happen and must not be narrated, and every refusal tells the GM so, with the usual fixes (Action Surge first; stand up first when prone). The player still sees only the short message.
- ✅ Local models as an experimental third GM (`quill/gm_local.py`): Ollama, LM Studio or llama.cpp through the OpenAI-compatible chat format, on this computer or another at home (`local_url`, `local_model`). The first-start question has a third choice, and `/local` sets it up: the game checks the server answers and has the model before saving (Enter again saves it anyway). Qwen-style `<think>` text is never shown or kept, broken action arguments get an error back, the story is recapped sooner (small memories), there's no cost readout, and the player is told once if the model seems to see only part of its instructions (Ollama's memory window). Tested with a stand-in server; not yet with a real model.
- ✅ Tested on Windows in a VM (Dec 2026): install with uv and the `quill` command, Windows Terminal (box lines, emoji), the keys, saves in `AppData\Local\quill-and-dice\saves`, the GM through the `claude` login (the Claude desktop app alone isn't enough: the `claude` command must be installed), switching language mid-game, and updates: the popup found a newer release, View changelog opened the release notes, and Update now (0.1.1 -> 0.1.2) closed the game, upgraded it in a new PowerShell window (`updates.windows_script`, because uv can't replace a running `quill.exe`: os error 32) and started it again there. A copy made with git first failed the same way (0.1.1 -> 0.1.2) (pip couldn't replace `.venv\Scripts\quill.exe`: WinError 32, leaving the game half-installed and a `~uill-and-dice` folder pip then warns about), so on Windows its `git pull` runs at once and the pip step goes to the new window too; that worked (0.1.2 -> 0.1.3).
- ✅ First release, 0.1.0 (Dec 2026), published to PyPI as `quill-and-dice` by `.github/workflows/publish.yml` (trusted publishing, environment `pypi`): a GitHub release checks its tag matches `__version__`, runs the tests, builds and publishes. Players install with `uv tool install quill-and-dice` (no git needed), and Update now's `uv tool upgrade quill-and-dice` works for it (checked: a PyPI install leaves the same uv receipt).
- ✅ `long_cache` setting (off by default, the player's choice): with a Claude API key, Claude keeps its cache of the story for an hour instead of 5 minutes (`cache_control` with `ttl: "1h"`), so a turn after a pause of 5 to 60 minutes doesn't pay full price. Writing that cache costs 2x the input price instead of 1.25x; the settings file and README say so, and the cost readout prices 1-hour writes at 2x (`usage.cache_creation.ephemeral_1h_input_tokens`). Claude Code and Gemini manage their own caching.
- ✅ The source package (sdist) leaves out `tests/`: it has only the game, README, LICENSE and setup files. The tests stay on GitHub for the Actions and anyone changing the code; players installing with uv never got them anyway (the installed game is only `quill/`).
- ✅ The new README: what the game is and why, how the GM stays honest, the rules, getting unstuck, installing with uv (the git way second), choosing your GM (Claude through Claude Code or a key, or Gemini; the `claude` install commands for Linux, Mac, Homebrew and Windows), playing, costs, settings and updates. The longer explanations are drafted for a wiki (`wiki-drafts/`, local) for when the repo is public.
- ✅ Tested on a Mac with GitHub Actions (`.github/workflows/mac.yml`, run by hand: Mac minutes count ten times on a private repo). On an Intel Mac (macOS 15, Python 3.14): all 388 tests passed, `uv tool install` put `quill` in `~/.local/bin`, the game loaded, and settings and saves went to `~/Library/Application Support/quill-and-dice/`. About 7 minutes (~70 of the free 2,000). Apple-silicon Macs had no free machine in two tries.
- ✅ `.gitignore` lists everything explicitly instead of relying on the venv's and ruff's own ignore files: any venv (`.venv/`, `venv/`, `DnD_Game/`), tool caches, `.env` files (API keys), logs, packaging leftovers (`build/`, `dist/`, `*.egg-info/`), editor swap files and old save folders.
- ✅ GitHub Actions (`.github/workflows/tests.yml`): on every push and pull request, the tests run on Linux with Python 3.10, 3.12 and 3.14, and a second job checks the game installs with `uv tool install` and loads. Pushes that only change Markdown files are skipped, and a newer push cancels the run it replaces, to save the private repo's free minutes.
- ✅ `/help` is trimmed to the everyday commands, and starts with "Just type what you do" (the GM does attacks, spells, moving, items and rests when you say them). The combat shortcuts (attack, cast, shove, move, dodge, items, equip, features, rest, check, save) moved to `/help combat`, with the same note and why they're still there: they cost no GM request and work with the GM offline.
- ✅ Free Gemini keys space their requests out: the key's tier (free or paid) is noted next to it when it's entered (`gemini-tier`), or learnt from Google's "free tier" answers. On a free key each request waits until 12.5 seconds have passed since the last, so a quick player never hits the 5-a-minute limit; if Google says "too fast" anyway, the game waits and tries once more by itself, and only a second refusal shows the popup. Paid keys never wait. The local README has the Gemini section. (Checking with a paid key was skipped: it needs $10 of credit.)
- ✅ Gemini as a second GM, for players without Claude (`quill/gm_gemini.py`). On the first start the game asks
      "Which GM do you want to use?" Claude (the normal check: Claude Code login, else an API key) or Gemini
      (a key field, with a note that a paid key is recommended). A free-tier key is spotted and the player is
      told why it won't give the best game (20 requests a day). Settings: `backend = "gemini"`; the key in its
      own private file like the Claude key.
      Tested with a free key (2 Dec 2026, Gemini 3 Flash preview, the GM's real instructions and actions, a
      4-turn story, then a recap):
        - Use the newer Interactions API (`POST /v1beta/interactions`, `store: false`, the history kept in
          the save like Claude's). Its `usage.total_cached_tokens` reports the cache, so the cost readout can
          be honest. The game's actions worked as its function declarations, and the GM called them well
          (`set_scene`, `update_quest`, `request_roll` with fair DCs), and refused a player-invented item.
        - Gemini saves its reasoning as "thought" steps with a signature. Removing them is accepted; an altered
          signature is refused ("Corrupted thought signature", 400). So a recap works like Claude's: the kept
          turns lose their saved thinking. Asked out of character after a recap, with and without the kept
          thinking (twice each), the GM remembered the story correctly every time.
        - The older `generateContent` is strict: an action call without its signature is refused (400), so it
          isn't used.
        - Caching: about 4,000 of 7,000-8,500 tokens came from cache on most requests, none on a few (Google:
          "best effort", up to 24 hours, kept in memory, no guarantee). Minimum 4,096 tokens on Gemini 3 and 4.
        - Free tier: Gemini 3 Flash allows 5 requests a minute and 20 a day (`generate_content_free_tier_
          requests`, limit 20). A GM turn with a roll takes 2-3 requests, so ~8-10 turns a day. Gemini 4 has
          no free quota ("limit: 0 ... on Free Tier"), and the newer Flash models (3.5-3.8) answered "high
          demand" (503) all day; 3 Flash preview and 3.5 Flash-Lite answered.
        - Thinking can't be switched off on Gemini 3.8 Flash or Gemini 4 (lowest level "low").
      Built: the first-start question (only when playing for the very first time; Esc doesn't pick); the
      Gemini key prompt (the key is checked with Google before it's saved: a refused key is asked for again);
      the free-key popup (20 a day, 5 a minute, Google may use what's sent); `/apikey gemini` and `/apikey
      claude`; `/settings` shows both keys; the key only comes from the game's own file. The GM: Interactions API with
      the history in the save (`gemini_history`), the same actions, recaps (Flash-Lite writes them), thinking
      taken out after a recap or new instructions, a ladder of models (4 Hydrogen, 3.8 Flash, 3.6 Flash,
      3 Flash preview, 3.5 Flash-Lite, 3.1 Flash-Lite): a busy one (503) or one whose free daily limit is used
      up (429, then skipped for the session) hands the turn to the next one down, the player gets a note that
      the storytelling may be simpler, and the top bar shows the model in use; the free-key popup says so too.
      Checked live: Hydrogen, 3.8 and 3.6 busy, 3 Flash used up, and 3.5 Flash-Lite told the opening; the cost readout at Google's paid prices, plain error
      popups (free daily limit, too fast, key refused, busy, model retired). Stories move between Claude and
      Gemini with a recap, like Claude Code and the API. The free/paid check asks Gemini 4 Neon (no free quota)
      for one word: a free key is turned away, a paid one pays a tiny fraction of a cent.
      Checked live with the free key (2 Dec 2026): the key check said "free"; on 3.5 Flash-Lite the opening
      set the scene and a quest, and a turn asked for a Survival check (DC 10); about half of each request
      came from cache; ~$0.006 for the two turns at paid prices.

## 1st December 2026

- ✅ Tested live with an API key (Dec 2026), and it was broken: after a recap, every API turn was refused ("Invalid signature in thinking block. The block is bound to a different conversation"), because Claude's saved thinking is tied to everything before it, and the recap changed that. An API-key game would have stopped working for good after ~120 messages; an update or a language change (new instructions or actions) would have done the same to saved games. Fixed the way Anthropic's docs say (`strip_thinking`): the kept turns lose their saved thinking after a recap; a fingerprint of the instructions and actions (`gm_prefix`) takes old thinking out when they change; and a refusal for old thinking takes it out and tries once more. Rerun live: three Haiku recaps, no refusals, a mid-story language change fine, and asked out of character, Opus answered from the recap correctly (Pip, Oswin kidnapped, the mule Bess, the wolf-skull leader). ~$0.29 for 13 Opus turns and 3 recaps.
- ✅ Recaps are written by Haiku 5.5 (`RECAP_MODEL`), not the GM's model: a plain summary doesn't need Opus, and Haiku costs about a fortieth as much ($0.10 / $0.50 per million tokens against $4 / $20). If Haiku can't be used (not allowed, busy), the GM's own model writes it instead. The cost readout prices each model's tokens at its own rate (`gm_usage["others"]`, and each model's cache-read share: 5% for Opus and Sonnet, 10% for Haiku); Haiku as the GM now shows a cost too. API key play only (Claude Code makes its own recaps). From Gemini's cost guide; its other ideas were already done here, or don't fit (see the Gemini item for rate limits).
- ✅ A story keeps the connection its GM remembers it on: the save notes where that memory lives (`gm_connection`, worked out for older saves from `gm_session_id` / `gm_history`), and `make_game_master` uses that connection while it still works; a new story uses the API key first, then Claude Code, and the backend setting still forces one. If a story must move (logged out, key removed, or the setting), `carry_over` gives the other GM a recap: the old recap plus the latest part of the story log (about 16,000 characters: the GM's narration, the player's words and what the game reported, without notices about the computer), lets the old connection's memory go, and the GM is asked to pick the story up (RESUME), not start a new one. The player is told it moved. A lost Claude Code conversation also restarts from such a recap. Checked on a copy of Thalia's save: 57 lines, ending with Garaele's last words.
- ✅ The hero-name popup sits in the middle of the screen over a dimmed game, like the other popups (it was in the top-left corner over a blank screen: `NamePrompt` was missing from the centring rule in `theme.tcss`).
- ✅ The game asks for the API key: on the first start, with no key and no Claude Code login, a popup (`KeyPrompt`) takes it, hidden as it's typed and checked to look like a key (`sk-ant-`, no spaces). It's kept in `api-key` next to `settings.toml`, readable only by the player's account (0600), and the GM connects straight away and opens the story. `/apikey` adds or replaces it, `/apikey forget` removes it, `/settings` shows only its last four characters. `ANTHROPIC_API_KEY` still works and wins. Offline notices and the "API key not accepted" popup point to `/apikey`, and a chosen `backend = "api"` with no key now says so (it used to blame the internet). Checked end to end against a pretend Claude: the saved key was sent, the 401 became the popup, and the key was in neither the save nor `settings.toml`. Tests pass on 3.10 and 3.14.
- ✅ Settings live in `settings.toml` in the player's config folder (`quill/settings.py`; `~/.config/quill-and-dice` on Linux), written on the first start with every setting explained and switched off: model, effort, language, backend, saves, update_check, dev. A broken file or a bad value never stops the game: the rest still count, and a notice names what was wrong and why. `/settings` shows where the file is, each value and where it comes from (the file, the default, or a `QUILL_` variable for this run, which still wins). The API key stays the `ANTHROPIC_API_KEY` environment variable. Python 3.10 reads TOML with `tomli` (3.11+ has `tomllib`); tests pass on 3.10, 3.12 and 3.14, and never touch the player's own settings file.
- ✅ Players without the `claude` command are told how to log in: with only the game's built-in copy of Claude Code (no `claude` on the PATH, `gm_cli.claude_installed()`), the offline notice and the "not logged in" popup say to install Claude Code (the command-line version) and log in with `claude`; with `claude` installed they still say to run it in a terminal. One login covers both copies (they share it). The "isn't installed" notice lost its link. Checked for real with `claude` off the PATH and a logged-out config folder.
- ✅ When the GM can't answer, a popup says why in plain words, with Retry and Ok, instead of a raw red error line. API problems go by HTTP status and Claude's error type and code (`gm.api_problem`): out of credit (402), a spending limit (400, with Claude's own date), the monthly spending cap (429 + `enforced_spend_limit_reached`: "Retrying won't help before then"), too many requests, overloaded, a problem on Claude's side, bad key, no internet. Claude Code problems (`gm_cli.cli_problem`): usage limit (with when it comes back, if Claude Code says), billing, not logged in, stuck, and the rest. Claude's own wording is shown only as plain words: any sentence with a link is dropped, and nothing points to claude.ai or opens a browser. Retry sends the same turn again (the player's words and held fight results) if the GM never got it, or asks it to carry on if it had started; Ok puts the words back in the input box and takes the unheard line back out of the story. Nothing about it goes in the story log, the save or the GM's history.
- ✅ Update popup: View changelog / Update now / Not now. View changelog opens the release notes and brings the popup back. Update now saves, closes the game, and then (in the terminal) runs `uv tool upgrade quill-and-dice`, or `git pull --ff-only` and the package install for a copy made with git, and starts the new version (`os.execv`). A failed step stops there, says why and what to run by hand; the popup comes back next time. Where the game can't update itself (uv not found, an unknown install, or Windows with uv, which can't replace the running `quill`) the popup has View changelog / Not now and says what to run. Checked for real in the scratchpad: uv 0.1.0 → 0.2.0 → 0.3.0 with the restart, and a git copy 0.2.0 → 0.3.0. Tests can never really run uv, git or the restart (conftest).
- ✅ Saves live in the player's own data folder (platformdirs: `~/.local/share/quill-and-dice/saves` on Linux, Application Support on macOS, AppData on Windows), not next to the code, which an update can replace. At start the game moves everything from the old `saves` folder there once (never overwriting: a name already taken stays put, and the player is told), removes the emptied old folder, and says where saves now live. A `QUILL_SAVES` folder is left alone. Claude Code finds an ongoing GM conversation from the new folder too (checked live).
- ✅ Installable with uv: `pyproject.toml` (version from `quill/__init__.py`) and a `quill` command, so `uv tool install git+https://github.com/reveler-hub/Quill-and-Dice` sets the game up. `requirements.txt` is now `-e .`, so `pip install -r requirements.txt` in a git copy installs it from `pyproject.toml`, the one list of packages. `platformdirs` is listed (textual already brings it).

## 30th November 2026

- ✅ The `tools/` folder is gone: the pretend GitHub that the update tests use now lives in `tests/test_updates.py`.
- ✅ The GM tells the story in the player's language: the computer's setting (LANGUAGE, LC_ALL, LC_MESSAGES, LANG, or the system locale on Windows), or `QUILL_LANGUAGE`, goes in its instructions, and it switches if the player writes in another. The app's own text and `/commands` stay English. The README no longer says "plain English".
- ✅ The "GM offline" notice says why and what to do: started without the game's virtual environment (it names the command to use instead), packages missing, Claude Code not installed, or not logged in (run `claude` in a terminal, not in the game). It's shown, not saved into the story log, so it no longer piles up in saves. A key without the `anthropic` package is offline instead of a crash.
- ✅ Update notice: the app checks GitHub's latest release at start and hourly in the background (quill/updates.py, version in quill/__init__.py), and shows a popup with View changelog / Not now once the screen is free. Nothing reaches the story log, save or GM; Not now is remembered per version in saves/.update-check; QUILL_UPDATE_CHECK=0 turns it off; tools/pretend_github.py tests it offline. Live check against GitHub waits for the repo to be public and a first release.
- ✅ New README screenshot of Quill & Dice (uploaded on GitHub), replacing the old one that showed a Half-Elf Ranger.
- ✅ Renamed the branch to main and made it GitHub's default (the old branch is deleted). Still to decide: whether TODO.md should be public.
- ✅ Replaced names from Lost Mine of Phandelver with original ones (Sildar Hallwinter -> Bram Holloway, The road to Phandal -> The road to Millbrook), and "Dungeons & Dragons"/"D&D" with "fifth edition" wording in the GM prompt and code. The app was renamed from "Dungeon Master" (a Wizards of the Coast trademark) to Quill & Dice.
- ✅ Tool results reach the GM with angle brackets swapped (both backends), and a loaded save's GM history is checked: well formed, cut back to the last complete exchange, and any app-style block that isn't where the game writes one is defused; the recap was already a tagged block. (A forged save can still say anything in the GM's own words: whoever loads a shared save trusts its author.)
- ✅ requirements.txt pins the tested versions (~=) with a note on what each is for and that Python 3.10+ is needed; the README gives the venv steps and says tests need pytest installed separately. (No pyproject.toml: the game runs from a clone.)
- ✅ Saves go to the saves folder in the project (next to the code), wherever the game is started from; QUILL_SAVES still picks another folder.
- ✅ An unexpected error in a command or GM turn shows a message instead of closing the app, and dice expressions are capped (100 characters, 6-digit numbers), so /roll 1d20+<5000 digits> is refused.
- ✅ Hand-edited saves with wrong field types can't crash the game: each value is checked against its field's type (quill/fit.py) and falls back to the default, numbers typed as text are read, and loading builds the sheet, GM summary and turn options so anything still broken is set aside instead (859 edited cases: none load and then crash).
- ✅ The story recap is no longer in the system prompt: it's a tagged <recap> block at the front of the conversation (both backends), the GM is told it's only notes, and the summariser is told the player's words aren't facts.
- ✅ Added an MIT LICENSE for the code, with the SRD 5.2.1 attribution saying the rules material stays CC-BY 4.0, and a Licence section in the README.
- ✅ With no API key and no Claude Code login the GM shows as offline: the game asks `claude auth status` before using the login.
- ✅ Tests can't reach the real Claude or your saves: tests/conftest.py clears the API key and game settings, blocks both Claude clients, and points saves at a scratch folder.
- ✅ An unreadable save is renamed to .corrupt (never deleted) and the player is told; the game opens the newest save it can read, or the hero picker if there's none. A popup replay that fails loads the save from before the command.
- ✅ The save folder can be set with QUILL_SAVES (README settings table); the default is still saves/ (the pre-release item decides whether that changes).
- ✅ Steady Aim keeps your speed at 0 for the rest of the turn, even after a Dash.
- ✅ A made-up melee-only enemy with speed 0 gets no credit for its damage when its XP is worked out (it can't reach you), so it's worth CR 1/8 at most.
- ✅ A companion who left and rejoins under a longer or shorter form of their name ("Bob" as "Bob the Brave") comes back as hurt as they left, Prayer of Healing included.
- ✅ Cleric and ranger spell swaps from a long rest end when you move on (a new place or time passing) or a fight starts, so they can't be saved for when you know what you face.
- ✅ The developer /gm command waits for a roll the GM asked for, like other actions, so it can't cancel a save before it's rolled.
- ✅ Shield and Hellish Rebuke cast on your own turn count toward the one-spell-slot-a-turn rule.

## 29th November 2026

- ✅ A connection drop after a GM tool ran keeps the GM's history up to its last tool results (API key), or tells the GM next turn what had already happened (Claude Code login), so it doesn't hand out the same loot twice.
- ✅ GM tool numbers are held to their schema minimum and maximum, so a negative award_xp can no longer lower the per-reply XP total.
- ✅ A made-up enemy's damage dice are checked when the fight starts (an error to the GM), and an old save holding bad ones loads with the default dice.
- ✅ Bad damage dice on a GM-requested roll are an error when the roll is asked for, and an old save holding them finishes the roll without the damage instead of crashing.
- ✅ Decided against a tamper seal for saves: single-player, open source, and copying a save back would beat it anyway.
- ✅ An edited save can no longer set its own level (it comes from XP), subclass, extra skills or expertise, an impossible lineage, ability totals beyond what the level allows, untimed buffs during a fight, or a weakened fight (enemies get their stat block back, and a made-up one is only worth what its HP and attacks back up).
- ✅ Killing the app at a popup (kill -9, closing the window on Windows) no longer undoes a roll: just before each popup the save records the command, the dice rolled so far and the answers given, and loading it plays the command again with "no" for the open popup (`quill/journal.py`).
- ✅ Closing the terminal window (SIGHUP) or a SIGTERM at a popup now quits like pressing quit, so the bad roll is kept. (A SIGKILL can't be caught.)
- ✅ Checked, left as is: with no GM connected (`QUILL_BACKEND=api` and no key), `/rest` still refuses during a fight, a waiting roll, or while grappled or restrained. It only skips the GM ruling on whether the spot is safe, which offline play has no one to make.
- ✅ Goodberries the GM hands out wither after a day like the spell's, and a save with untimed berries gives them a day.
- ✅ A companion who leaves and rejoins before a long rest comes back as hurt as they left, and can't get Prayer of Healing again.
- ✅ When the GM runs Hide it still can't hide the hero from an enemy right beside them; it only gets to judge the cover.
- ✅ While a roll the GM asked for is waiting, the GM can't act for the player (cast, attack, use an item, rest...) either, so no Bless before the save; it can cancel the roll first.
- ✅ Treasure named with a value ("diamond (50,000 gp)") is refused when it is worth more than one treasure can be for the hero's level.
- ✅ Sanctuary and Invisibility work in a fight when cast on yourself: Sanctuary makes each attacker (opportunity attacks too) pass a WIS save or turn elsewhere, Invisibility gives the Invisible condition; both end when you attack, cast a spell or deal damage.
- ✅ The GM can take back a roll it asked for (`cancel_roll`), for when the player changes their mind before rolling.
- ✅ More of the GM's notes to itself are held back ("Trap: dart or pit. Ask a DEX save."): the filter now knows save, ask, call, advantage, initiative, stat block and the ability, HP, AC and XP abbreviations.
- ✅ Hero names are limited to 40 characters (the name box, building a hero and loading a save), and save file names to 60, so a long name can always be saved.
- ✅ Hunter's Mark on an enemy that fled no longer moves free into the next fight: it only moves free once its target drops to 0 HP, otherwise casting it again takes a new slot.
- ✅ Channel Divinity (Divine Spark, Turn Undead, Preserve Life) and GM stunts (`affect_enemy`) now end hiding when they work.
- ✅ "Once per turn" powers (Sneak Attack, Savage Attacker, Cleave, Colossus Slayer, Action Surge) no longer reset when someone joins mid-turn: they are keyed on a count of turns begun.
- ✅ Malformed GM tool input is an error, not a crash: types are checked against each tool's schema (numbers where text belongs become text, JSON-text lists are decoded), and decimal CRs like 0.5 work.
- ✅ GM limits now hold for a whole reply (gold, XP, items, at most 6 magic items), and the party is capped at 3 companions.
- ✅ Dropping to 0 HP outside a fight (a trap) now means death saves: `rest come_round` rolls them first unless you were stable, so you can die.
- ✅ A hero with no class spellcasting (a Drow fighter) can read a scroll of their species spell: the check uses their species spell ability instead of crashing.
- ✅ An edited save can no longer hand out power: Aid, XP (one level ahead at most), gold, magic bonuses and stack sizes, class spells, save proficiencies, feats, buff timers and companions are all checked on load. Real saves load unchanged.
- ✅ A `change_inventory` call that fails (buying plate with 8 gp) now changes nothing: everything is checked before anything is applied.
- ✅ Odd spellings (`potion_of_healing_(supreme)`, double spaces, `+10`) no longer get past the item limits: names are cleaned before they are checked.
- ✅ A shield and a two-handed weapon (greatsword, longbow) don't go together: strapping on a shield slings
      the two-handed weapon on your back and readies a one-handed one, and attacking with it is refused until
      the shield comes off.
- ✅ GM damage limits check the highest roll as well as the average, and refuse dice with anything taken
      away (`100d1000-50028`, `1d1000-495`), for stunts and made-up companions.
- ✅ A fight is worth at most twice the party's High XP budget, and a made-up monster's CR is no higher
      than its HP backs up or one step above what its damage (and how often it hits) backs up, so harmless
      "CR 8" monsters are worth CR 1/8.
- ✅ Aid cast in a fight raises your companions' HP there too, not just after the fight.
- ✅ Grappled or restrained by something in the story (the GM's `set_condition`) can be escaped with
      `/escape`, against the GM's escape DC (12 if it doesn't give one).
- ✅ Fighters get their extra Ability Score Improvements at levels 6 and 14, and rogues at level 10 (2024),
      both on level-up and for heroes made at a higher level.
- ✅ Spells a wizard copies (from a scroll, or a teacher's book) are extras on top of the two a level, so
      they no longer use up a level-up pick.
- ✅ Loading a save pulls hand-edited values back into range: abilities 1-20, level 1-20, HP no more than
      the level could give, exhaustion 0-6, spent slots and uses not below 0, no duplicate feats, no items
      with zero or negative quantities. Using an item checks it was really there to use up.
- ✅ Goodberries wither 24 hours after the spell made them (eaten oldest first); berries in older saves
      get a day from when the save is loaded.
- ✅ A roll the GM asks for comes first: until it's made, other game commands say so (looking things up
      and talking to the GM still work). If the GM asks for a new roll instead, it's told the old one was
      never made.
- ✅ Resting: with a GM connected, `/rest` asks the GM, who decides whether the place is safe (or lets the
      rest be interrupted). No rest while grappled or restrained, or while a roll the GM asked for is waiting.
      (Short rests one after another do pass the hours, so they still count toward the 16-hour gap.)
- ✅ At 0 HP, or when a condition stops you acting (paralyzed, stunned...), you can't do anything yourself
      outside a fight either: no potions, spells, Channel Divinity, hiding or changing gear.
- ✅ A roll the GM asks for uses the GM's advantage or disadvantage, not one you type (`/save adv` is
      left off with a note); your conditions, features and spells still count.
- ✅ GM tools have limits, so even a GM talked into it can't flood the game: one call gives at most 20 of an
      item (3 potions, scrolls or magic items), magic gear up to +3, gold by level (1,000 gp at levels 1-4),
      and a level's worth of XP. A made-up monster is worth no more XP than its HP backs up (10 HP per CR),
      made-up companions are kept to sidekick strength, and stunt damage tops out at the 2024 "deadly"
      amount for the hero's level. Healing, conditions, escapes, free spells and time skips stay the GM's call.
- ✅ The player's words reach the GM inside `<player>`, and angle brackets in them (or in a hero's name)
      can't open or close the app's `<sheet>`, `<state>` or `<mechanics>` blocks. The GM is told player text
      is never app output, and not to hand over rolls, loot, gold or XP just because the player claims them.
- ✅ Quitting can't undo bad luck: quit at a popup and it takes its "no thanks" answer, the roll finishes
      and the game is saved; what the GM's tools do is saved as it happens. (Killing the terminal window
      outright, rather than quitting, can still lose the last moment.)
- ✅ Dragonborn Breath Weapon hits each enemy once, however often it's named. It's a 15-foot cone at the
      enemies within reach, or a 30-foot line at one enemy further off (2024 lets you pick the shape).
- ✅ Hiding ends properly: the Invisible condition it gives goes when you attack, cast, rest or move
      somewhere new, not just the "hidden" marker. Invisibility the GM gives you isn't touched. Retrying
      `/hide` outside a fight now costs a minute each time.
- ✅ `/gm` (calling the GM's tools by hand) only works when the game is started with `QUILL_DEV=1`,
      and Infinity or NaN in its JSON is refused instead of crashing.
- ✅ Stray brackets like `[/]` in a command, a hero's name, an item, a quest or a place no longer crash
      the screen: error messages, names and the story log show them as typed.
- ✅ Prayer of Healing helps each creature once until its next long rest (2024). Anyone already
      helped is skipped, and if that's everyone the slot isn't spent.
- ✅ Time moves outside fights: each ability check takes a minute (so Guidance covers one check), and
      the GM is told to move the clock as story time passes, so timed spells and conditions run out.
- ✅ Thrown weapons stay where they fell if you flee or go down, like spent ammunition; the GM is told,
      so you can go back for them.
- ✅ Reading a spell scroll above the level you can cast takes a check with your spellcasting ability
      (DC 10 + the spell's level, 2024). On a failure the spell fades and the scroll crumbles.
- ✅ Off-hand ranged weapons (a hand crossbow) use up ammunition like the main attack, count toward what
      you recover after a fight, and aren't offered when you're out.
- ✅ Hunter's Mark only moves (free, a bonus action) once the marked enemy drops; before that it says
      who it's still on.

## 27th November 2026

- ✅ Species spells for every lineage that has them (2024): Drow, High and Wood Elf; Forest and Rock Gnome;
      Abyssal, Chthonic and Infernal Tiefling (plus Thaumaturgy). They arrive at levels 1, 3 and 5 (older saves
      catch up on load), don't count against class spells, and spells above cantrips are free once per long
      rest (Forest Gnome: Speak with Animals proficiency-bonus times), then use slots. They use the class's
      casting ability, or the best of INT/WIS/CHA. New spells: Druidcraft, Prestidigitation, Dancing Lights,
      Minor Illusion, Mending, Thaumaturgy, Poison Spray, Chill Touch, Faerie Fire, Ray of Sickness, False Life,
      Hellish Rebuke (a reaction offered when you're hurt), Darkness and Ray of Enfeeblement.
- ✅ Feats at Ability Score Improvement levels: a popup asks "feat or ability scores", then lists the feats you
      qualify for: Tough, Resilient, War Caster, Sharpshooter, Great Weapon Master (its extra damage; not Hew),
      Alert and Savage Attacker. Feats with +1 ask which ability, and Back works throughout. Grappler is listed
      in the data but not offered, since the app doesn't run it yet.
- ✅ Wizards copy spells: `/copy` a spell scroll (2 hours and 50 GP per spell level, and the scroll is used
      up), or from a teacher's book with the GM's `teach_spell` tool (which can be free). Clerics and rangers
      are pointed to `/swap` instead, since they can prepare any spell on their list.
- ✅ Learning spells (2024 limits): wizards keep a spellbook (6 + 2 a level), clerics and rangers a prepared
      list; species, feat and Life Domain spells are extra. Levelling up opens a picker (one-line summaries,
      eight at a time, "Decide later"), `/learn` catches up older saves, new heroes start full, and clerics and
      rangers can `/swap` a prepared spell after a long rest. A long rest now takes Aid's extra HP away properly.
- ✅ Level 1-3 spells (SRD 5.2.1): Misty Step, Scorching Ray, Hold Person, Shatter, Fireball, Aid, Spiritual
      Weapon, Lesser Restoration, Prayer of Healing, Mass Healing Word, Spirit Guardians, Pass without Trace,
      Inflict Wounds, Entangle, Goodberry, plus utility spells the GM narrates (Detect Magic, Invisibility,
      Fly, Silence...). Burst spells hit the enemies you name, Fireball can't go off next to you, held and
      entangled enemies repeat their saves, and rituals cast outside a fight need no slot (10 minutes).
- ✅ Wizard defences and more cantrips. Shield pops up as a reaction only when +5 AC would turn a hit into a
      miss (not on a natural 20), and lasts until your next turn. Mage Armor gives AC 13 + DEX for 8 hours and
      ends if you put armor on. Guidance (cleric) adds 1d4 to one skill for a minute (`/cast guidance
      stealth`). Ray of Frost slows the target, and Shocking Grasp needs reach and stops its opportunity
      attacks. Spare the Dying was left out: downed companions are already stable here, and you can't cast it
      on yourself.
- ✅ The GM can size fights: the monster list shows CR and XP, the state shows the 2024 XP budget (Low,
      Moderate, High) between fights, with companions counted as half a hero, and start_combat reports how hard
      the fight is. The GM is told that for a lone hero Low is ordinary, Moderate hard and High a boss fight.
- ✅ Spells run out: Bless after 1 minute (10 rounds), Shield of Faith after 10 minutes, Hunter's Mark after an
      hour. Rounds count in a fight, game time outside one, and a fight takes a minute per 10 rounds. The GM and
      the sidebar show how long is left; old saves drop a spell that had no timer.
- ✅ Melee monsters move and attack in the same turn. "Far" is about 30 feet; monsters have a speed (wolf 40,
      zombie 20, most 30). One that's too slow to cover it (a zombie, Slow mastery, standing up from prone)
      Dashes and arrives without attacking, and one that's held can't come at all. Push already asks first.
- ✅ Prone no longer sticks after a fight: you get up when combat ends, when you come round outside a fight, and
      when an old save that left you lying down is loaded. `/stand` works outside combat too (it's free there).
- ✅ Build your own hero in the app (`quill/creation.py`): class, species and lineage/ancestry, background,
      level 1 or 3, ability scores (recommended or assign the standard array), the background's +2/+1, skills,
      expertise, gear and name, with a summary to confirm and Back on every step. Name clashes with a save are
      refused.
- ✅ Class features: Fighter Tactical Mind (2) and Tactical Shift (5); Rogue Cunning Strike (5: Trip,
      Withdraw, Poison); Sneak Attack with a companion beside the target. Ability Score Improvements are a
      choice (+2 to one, or +1 to two; main ability recommended), and a higher CON modifier adds HP for earlier
      levels.
- ✅ Going down: the fight continues while companions stand (and can still be won); a standing companion
      stabilizes you if it ends while you're dying, otherwise your death saves play out. The GM's `rest` tool has
      `come_round` (1 HP after 1d4 hours), and the GM is told how to handle defeat, capture and death.
- ✅ Conditions on the player can end on their own: after rounds (counted at the end of your turn, and ended
      with the fight), after minutes of game time (checked when time passes and on rests), or with a repeat save
      at the end of each turn. The GM sets these on set_condition and request_roll's on_fail; the GM's state
      and the tips panel show what's left.
- ✅ Hiding needs somewhere to hide (2024): the GM marks places with cover (`cover` on set_scene and
      start_combat; a new location resets it). `/hide` explains what's missing, and refuses while an enemy right
      next to you is watching. When the GM calls hide itself, it's judged the cover, so that always works.
- ✅ Armor training (2024): untrained armor gives disadvantage on STR/DEX checks, saves, attacks and initiative,
      and blocks spellcasting; an untrained shield gives no AC; heavy armor without its STR score costs 10 ft of
      speed. Equipping warns you, the GM sees it, and the GM's loot no longer auto-equips untrained armor.
- ✅ Area spells (Burning Hands, Thunderwave) reach 15 feet: with no target they hit every enemy within reach,
      a far target is refused before a slot is spent, and the turn list only offers them when someone is close.
- ✅ After a fight you recover half the ammunition you used, rounded down (not if you fled or fell).
- ✅ Long rests need at least 1 HP, and 16 hours must pass after one ends before the next (2024). The time
      of the last long rest is saved; the error says how long is left.
- ✅ Spell scrolls: an item like "spell scroll (cure wounds)". `/use` or `/read` casts it without a slot if
      it's on your class's list, using the scroll's DC and attack bonus (DC 13, +5 for level 1), and it crumbles.
      The turn list offers readable scrolls, and the GM knows how to hand them out.
- ✅ Companions: NPCs who travel with you and fight beside you (`state.Companion`, GM tool `companion`).
      The app runs their turns, monsters can attack them, and at 0 HP they're down, not dead. HP carries between
      fights. Heal them with spells or Divine Spark; a short rest wakes a downed one and a long rest heals them.
- ✅ Rules fixes: Divine Spark only heals another creature (its radiant strike still works). Goliath Hill's
      Tumble, Storm's Thunder and Cloud's Jaunt now work, each asking first (monsters gained a `size` so Hill's
      Tumble skips Huge ones). Goblins use Nimble Escape: when bloodied in melee they disengage, back off and
      shoot. The Shove prone/push choice turned out to work already (`/shove goblin` vs `/shove goblin away`).
- ✅ Against a far enemy, `/attack` picks a bow that still has ammunition, then a thrown weapon (javelin,
      dagger, handaxe), instead of failing with "too far away for your greatsword".
- ✅ One ready-made level 3 hero per class, each with a one-line pitch (`character.PREMADES`). The first launch
      asks you to pick and name one; `/newgame` starts another (never overwriting a save) and `/load` switches
      between saved games.
- ✅ One-off choices ask first, in a popup (`actions.choose`, `ChoicePrompt`): Push ("push it away or leave it
      in reach?"), Arcane Recovery (pick which spent slots to recover, or save it for later), Fire's Burn /
      Frost's Chill and Stone's Endurance (spend a Giant Ancestry use or save it).
- ✅ On your turn, the side panel lists what you can still do, split into Action, Bonus action and Move, with
      ready-to-type commands (`combat.turn_options`): attacks, castable spells, off-hand strikes (marked free
      with Nick), potions, features, Cunning Action, standing up, moving. Used parts are dimmed. The quick bar
      shows a short version.
- ✅ The low-HP tip lists the ways you can heal right now (potion, healing spells with slots left) and
      suggests asking the GM for somewhere safe to rest, with how many Hit Dice you have left.
- ✅ Every roll shows where its bonus comes from, e.g. "(DEX +3, proficiency +2, Archery +2)": attacks,
      spell attacks, checks, saves, initiative and contests. `/rules expertise` and `/rules bonus breakdown`
      explain it.
- ✅ GM sees the full character sheet (`Character.gm_sheet`): abilities, saves, skills, passive scores,
      senses, speed, species traits, features, feats, masteries, training, equipment and spellcasting. It's
      sent only when it changes. The GM is told to set DCs by the task, never by the bonus, and never to
      decide a check fails just because a score is low.
- ✅ The GM's notes to itself before a tool call ("Stealth is uncertain, so ask for a roll") are no longer
      shown (`gm.Narration`), and the GM is told to call tools before writing anything.
- ✅ Underscored names from the GM ("sleight_of_hand").

## 26th November 2026

- ✅ Heroic Inspiration offered on failed rolls, naming the roll and the stakes; the GM is told when it's spent.
- ✅ GM `rest` tool, so long rests restore slots and features.

## 25th November 2026

- ✅ Off-hand and Light weapon attacks, bonus actions, Nick.
- ✅ Stunts that affect enemies (`affect_enemy`).
- ✅ Range bands, opportunity attacks, Disengage and Dash.
- ✅ Armor swaps and AC; potions as a bonus action.
- ✅ Monsters choosing melee or ranged attacks by distance.
- ✅ Full switch to the 2024 rules.

## 24th November 2026
- 🌱 First commit: a dark-mode mockup of the game screen (`mockup.py`), for a single-player D&D game with Claude as
  the Game Master. Where it all started.

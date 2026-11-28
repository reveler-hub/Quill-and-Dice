# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). Tick items off as they're done. **[V]** means the problem was confirmed by running the
engine, and **[R]** means it was found by reading the code.

## High

Exploits from the second playtest hunt (Nov 2026), which also tried the live GM: it refused all 22 tricks, so
most of these are the app's own limits failing a GM that slips. On hold until asked.

- [ ] **[V]** Fight XP has no ceiling, and a made-up monster's CR comes from its HP alone: 12 harmless
      "CR 8" monsters (80 HP, AC 5, attack -10, damage 1) that surrender took a level 3 wizard to level 8.
      Fleeing gives half. Limit XP per fight, and judge made-up CR by attack and damage too (`combat.py:39`,
      `:95`, `:175`).
- [ ] **[V]** Damage limits check the dice's average, not their highest roll: `100d1000-50028` averages 22
      and passes the level 1-4 stunt limit (it hit for 4,685), and a companion's `1d1000-495` passes too.
      Limit the highest roll and refuse negative modifiers in GM dice (`combat.py:2052`, `:438`, `dice.py`).
- [ ] **[V]** A shield works with a two-handed weapon (greatsword, longbow): `/equip shield` gives +2 AC
      while still using it. No GM needed (`actions.py:577`, `character.py:122`, `combat.py:1411`).

## Medium

- [ ] **[V]** Odd spellings get past the 3-potion/scroll limit: `potion_of_healing_(supreme)` ×20,
      `potion  of  healing`, `spell_scroll_(fireball)`. The limit checks the raw name, `add_item` stores the
      cleaned-up one (`gm_tools.py:423`, `character.py:333`).
- [ ] **[V]** A half-failed `change_inventory` keeps the item: it's added before the gold is checked, so
      "buying" plate with 8 gp errors but the plate stays. Check everything first, then apply it all or
      nothing (`gm_tools.py:426`, `:447`).
- [ ] **[V]** Ways round the save-file clamping: `aid: 5000` (5000 HP), `xp: 10000000` (any XP then jumps
      to level 20), unlimited gold, any items (`greatsword +9`, 500 supreme potions), spells from any class,
      all six save proficiencies, extra feats, lasting buffs in `effects`, and unchecked companions
      (`character.py:478`, `state.py` `from_dict`).
- [ ] **[V]** Reading a scroll of a species spell crashes for a class with no spellcasting (a Drow fighter
      with "spell scroll (faerie fire)"), after using up the scroll and the action. The turn list even
      suggests it (`combat.py:2285`).
- [ ] **[V]** Dropping to 0 HP outside a fight (a trap) never rolls death saves, and `rest come_round`
      wakes you even though you were never stable (`actions.py:735`).
- [ ] **[R]** GM limits are per call, not per reply: many `award_xp` or `change_inventory` calls in one
      reply add up, and any number of companions can join (`gm.py:32`, `gm_cli.py:133`, `combat.py:447`).
- [ ] **[V]** Malformed GM tool input crashes the tool: `start_combat` with `["goblin"]`, a number as an
      item, condition or quest name, or a missing spell raise AttributeError, which dispatch doesn't catch
      (`gm_tools.py:325`). `set_scene` accepts a number as the location.

## Low

- [ ] **[V]** "Once per turn" powers reset when someone joins mid-turn (the turn order is re-sorted), so
      a rogue gets a second Sneak Attack; also Savage Attacker, Cleave, Colossus Slayer and a second Action
      Surge. Key them on `player_turns` (`encounter.py:124`, `combat.py:137`, `:469`).
- [ ] **[V]** Divine Spark, Turn Undead and GM stunts (`affect_enemy`) don't end hiding (`combat.py:1864`).
- [ ] **[V]** Hunter's Mark moves free into the next fight if the marked enemy fled: the fight's end
      clears who was marked (`combat.py:180`, `:2157`).
- [ ] **[V]** A 300-character hero name can't be saved ("File name too long"); there's no length limit
      (`state.py:17`).
- [ ] **[V]** The GM's notes to itself still reach the player sometimes ("Trap: dart or pit. Ask a DEX
      save."); the filter misses words like "save" and "ask" (`gm.py:151`).
- [ ] **[R]** A roll the GM asked for can't be cancelled, only replaced by a new one.
- [ ] **[R]** Sanctuary and Invisibility have no effect in a fight; the GM has to narrate them.
- [ ] **[R]** Suspected, not confirmed:
      - Treasure items like gems have no value limit.
      - GM tools aren't blocked while a roll is waiting, so the GM could cast Bless before the save.
      - When the GM runs Hide, it skips the "enemy right next to you" check.
      - A companion who leaves and rejoins can get Prayer of Healing again.
      - Goodberries the GM hands out never wither.
      - `DUNGEON_BACKEND=api` with no key lets `/rest` skip the GM.
      - Killing the terminal at a popup can still lose a bad roll.

## New-player experience


## Done

- [x] Aid cast in a fight raises your companions' HP there too, not just after the fight.

- [x] Grappled or restrained by something in the story (the GM's `set_condition`) can be escaped with
      `/escape`, against the GM's escape DC (12 if it doesn't give one).

- [x] Fighters get their extra Ability Score Improvements at levels 6 and 14, and rogues at level 10 (2024),
      both on level-up and for heroes made at a higher level.

- [x] Spells a wizard copies (from a scroll, or a teacher's book) are extras on top of the two a level, so
      they no longer use up a level-up pick.

- [x] Loading a save pulls hand-edited values back into range: abilities 1-20, level 1-20, HP no more than
      the level could give, exhaustion 0-6, spent slots and uses not below 0, no duplicate feats, no items
      with zero or negative quantities. Using an item checks it was really there to use up.

- [x] Goodberries wither 24 hours after the spell made them (eaten oldest first); berries in older saves
      get a day from when the save is loaded.

- [x] A roll the GM asks for comes first: until it's made, other game commands say so (looking things up
      and talking to the GM still work). If the GM asks for a new roll instead, it's told the old one was
      never made.

- [x] Resting: with a GM connected, `/rest` asks the GM, who decides whether the place is safe (or lets the
      rest be interrupted). No rest while grappled or restrained, or while a roll the GM asked for is waiting.
      (Short rests one after another do pass the hours, so they still count toward the 16-hour gap.)

- [x] At 0 HP, or when a condition stops you acting (paralyzed, stunned...), you can't do anything yourself
      outside a fight either: no potions, spells, Channel Divinity, hiding or changing gear.

- [x] A roll the GM asks for uses the GM's advantage or disadvantage, not one you type (`/save adv` is
      left off with a note); your conditions, features and spells still count.

- [x] GM tools have limits, so even a GM talked into it can't flood the game: one call gives at most 20 of an
      item (3 potions, scrolls or magic items), magic gear up to +3, gold by level (1,000 gp at levels 1-4),
      and a level's worth of XP. A made-up monster is worth no more XP than its HP backs up (10 HP per CR),
      made-up companions are kept to sidekick strength, and stunt damage tops out at the 2024 "deadly"
      amount for the hero's level. Healing, conditions, escapes, free spells and time skips stay the GM's call.

- [x] The player's words reach the GM inside `<player>`, and angle brackets in them (or in a hero's name)
      can't open or close the app's `<sheet>`, `<state>` or `<mechanics>` blocks. The GM is told player text
      is never app output, and not to hand over rolls, loot, gold or XP just because the player claims them.

- [x] Quitting can't undo bad luck: quit at a popup and it takes its "no thanks" answer, the roll finishes
      and the game is saved; what the GM's tools do is saved as it happens. (Killing the terminal window
      outright, rather than quitting, can still lose the last moment.)

- [x] Dragonborn Breath Weapon hits each enemy once, however often it's named. It's a 15-foot cone at the
      enemies within reach, or a 30-foot line at one enemy further off (2024 lets you pick the shape).

- [x] Hiding ends properly: the Invisible condition it gives goes when you attack, cast, rest or move
      somewhere new, not just the "hidden" marker. Invisibility the GM gives you isn't touched. Retrying
      `/hide` outside a fight now costs a minute each time.

- [x] `/gm` (calling the GM's tools by hand) only works when the game is started with `DUNGEON_DEV=1`,
      and Infinity or NaN in its JSON is refused instead of crashing.

- [x] Stray brackets like `[/]` in a command, a hero's name, an item, a quest or a place no longer crash
      the screen: error messages, names and the story log show them as typed.

- [x] Prayer of Healing helps each creature once until its next long rest (2024). Anyone already
      helped is skipped, and if that's everyone the slot isn't spent.

- [x] Time moves outside fights: each ability check takes a minute (so Guidance covers one check), and
      the GM is told to move the clock as story time passes, so timed spells and conditions run out.

- [x] Thrown weapons stay where they fell if you flee or go down, like spent ammunition; the GM is told,
      so you can go back for them.

- [x] Reading a spell scroll above the level you can cast takes a check with your spellcasting ability
      (DC 10 + the spell's level, 2024). On a failure the spell fades and the scroll crumbles.

- [x] Off-hand ranged weapons (a hand crossbow) use up ammunition like the main attack, count toward what
      you recover after a fight, and aren't offered when you're out.

- [x] Hunter's Mark only moves (free, a bonus action) once the marked enemy drops; before that it says
      who it's still on.

- [x] Species spells for every lineage that has them (2024): Drow, High and Wood Elf; Forest and Rock Gnome;
      Abyssal, Chthonic and Infernal Tiefling (plus Thaumaturgy). They arrive at levels 1, 3 and 5 (older saves
      catch up on load), don't count against class spells, and spells above cantrips are free once per long
      rest (Forest Gnome: Speak with Animals proficiency-bonus times), then use slots. They use the class's
      casting ability, or the best of INT/WIS/CHA. New spells: Druidcraft, Prestidigitation, Dancing Lights,
      Minor Illusion, Mending, Thaumaturgy, Poison Spray, Chill Touch, Faerie Fire, Ray of Sickness, False Life,
      Hellish Rebuke (a reaction offered when you're hurt), Darkness and Ray of Enfeeblement.

- [x] Feats at Ability Score Improvement levels: a popup asks "feat or ability scores", then lists the feats you
      qualify for: Tough, Resilient, War Caster, Sharpshooter, Great Weapon Master (its extra damage; not Hew),
      Alert and Savage Attacker. Feats with +1 ask which ability, and Back works throughout. Grappler is listed
      in the data but not offered, since the app doesn't run it yet.

- [x] Wizards copy spells: `/copy` a spell scroll (2 hours and 50 GP per spell level, and the scroll is used
      up), or from a teacher's book with the GM's `teach_spell` tool (which can be free). Clerics and rangers
      are pointed to `/swap` instead, since they can prepare any spell on their list.

- [x] Learning spells (2024 limits): wizards keep a spellbook (6 + 2 a level), clerics and rangers a prepared
      list; species, feat and Life Domain spells are extra. Levelling up opens a picker (one-line summaries,
      eight at a time, "Decide later"), `/learn` catches up older saves, new heroes start full, and clerics and
      rangers can `/swap` a prepared spell after a long rest. A long rest now takes Aid's extra HP away properly.

- [x] Level 1-3 spells (SRD 5.2.1): Misty Step, Scorching Ray, Hold Person, Shatter, Fireball, Aid, Spiritual
      Weapon, Lesser Restoration, Prayer of Healing, Mass Healing Word, Spirit Guardians, Pass without Trace,
      Inflict Wounds, Entangle, Goodberry, plus utility spells the GM narrates (Detect Magic, Invisibility,
      Fly, Silence...). Burst spells hit the enemies you name, Fireball can't go off next to you, held and
      entangled enemies repeat their saves, and rituals cast outside a fight need no slot (10 minutes).

- [x] Wizard defences and more cantrips. Shield pops up as a reaction only when +5 AC would turn a hit into a
      miss (not on a natural 20), and lasts until your next turn. Mage Armor gives AC 13 + DEX for 8 hours and
      ends if you put armor on. Guidance (cleric) adds 1d4 to one skill for a minute (`/cast guidance
      stealth`). Ray of Frost slows the target, and Shocking Grasp needs reach and stops its opportunity
      attacks. Spare the Dying was left out: downed companions are already stable here, and you can't cast it
      on yourself.

- [x] The GM can size fights: the monster list shows CR and XP, the state shows the 2024 XP budget (Low,
      Moderate, High) between fights, with companions counted as half a hero, and start_combat reports how hard
      the fight is. The GM is told that for a lone hero Low is ordinary, Moderate hard and High a boss fight.

- [x] Spells run out: Bless after 1 minute (10 rounds), Shield of Faith after 10 minutes, Hunter's Mark after an
      hour. Rounds count in a fight, game time outside one, and a fight takes a minute per 10 rounds. The GM and
      the sidebar show how long is left; old saves drop a spell that had no timer.

- [x] Melee monsters move and attack in the same turn. "Far" is about 30 feet; monsters have a speed (wolf 40,
      zombie 20, most 30). One that's too slow to cover it (a zombie, Slow mastery, standing up from prone)
      Dashes and arrives without attacking, and one that's held can't come at all. Push already asks first.

- [x] Prone no longer sticks after a fight: you get up when combat ends, when you come round outside a fight, and
      when an old save that left you lying down is loaded. `/stand` works outside combat too (it's free there).

- [x] Build your own hero in the app (`dungeon/creation.py`): class, species and lineage/ancestry, background,
      level 1 or 3, ability scores (recommended or assign the standard array), the background's +2/+1, skills,
      expertise, gear and name, with a summary to confirm and Back on every step. Name clashes with a save are
      refused.

- [x] Class features: Fighter Tactical Mind (2) and Tactical Shift (5); Rogue Cunning Strike (5: Trip,
      Withdraw, Poison); Sneak Attack with a companion beside the target. Ability Score Improvements are a
      choice (+2 to one, or +1 to two; main ability recommended), and a higher CON modifier adds HP for earlier
      levels.

- [x] Going down: the fight continues while companions stand (and can still be won); a standing companion
      stabilizes you if it ends while you're dying, otherwise your death saves play out. The GM's `rest` tool has
      `come_round` (1 HP after 1d4 hours), and the GM is told how to handle defeat, capture and death.

- [x] Conditions on the player can end on their own: after rounds (counted at the end of your turn, and ended
      with the fight), after minutes of game time (checked when time passes and on rests), or with a repeat save
      at the end of each turn. The GM sets these on set_condition and request_roll's on_fail; the GM's state
      and the tips panel show what's left.

- [x] Hiding needs somewhere to hide (2024): the GM marks places with cover (`cover` on set_scene and
      start_combat; a new location resets it). `/hide` explains what's missing, and refuses while an enemy right
      next to you is watching. When the GM calls hide itself, it's judged the cover, so that always works.

- [x] Armor training (2024): untrained armor gives disadvantage on STR/DEX checks, saves, attacks and initiative,
      and blocks spellcasting; an untrained shield gives no AC; heavy armor without its STR score costs 10 ft of
      speed. Equipping warns you, the GM sees it, and the GM's loot no longer auto-equips untrained armor.

- [x] Area spells (Burning Hands, Thunderwave) reach 15 feet: with no target they hit every enemy within reach,
      a far target is refused before a slot is spent, and the turn list only offers them when someone is close.

- [x] After a fight you recover half the ammunition you used, rounded down (not if you fled or fell).

- [x] Long rests need at least 1 HP, and 16 hours must pass after one ends before the next (2024). The time
      of the last long rest is saved; the error says how long is left.

- [x] Spell scrolls: an item like "spell scroll (cure wounds)". `/use` or `/read` casts it without a slot if
      it's on your class's list, using the scroll's DC and attack bonus (DC 13, +5 for level 1), and it crumbles.
      The turn list offers readable scrolls, and the GM knows how to hand them out.

- [x] Companions: NPCs who travel with you and fight beside you (`state.Companion`, GM tool `companion`).
      The app runs their turns, monsters can attack them, and at 0 HP they're down, not dead. HP carries between
      fights. Heal them with spells or Divine Spark; a short rest wakes a downed one and a long rest heals them.

- [x] Rules fixes: Divine Spark only heals another creature (its radiant strike still works). Goliath Hill's
      Tumble, Storm's Thunder and Cloud's Jaunt now work, each asking first (monsters gained a `size` so Hill's
      Tumble skips Huge ones). Goblins use Nimble Escape: when bloodied in melee they disengage, back off and
      shoot. The Shove prone/push choice turned out to work already (`/shove goblin` vs `/shove goblin away`).

- [x] Against a far enemy, `/attack` picks a bow that still has ammunition, then a thrown weapon (javelin,
      dagger, handaxe), instead of failing with "too far away for your greatsword".

- [x] One ready-made level 3 hero per class, each with a one-line pitch (`character.PREMADES`). The first launch
      asks you to pick and name one; `/newgame` starts another (never overwriting a save) and `/load` switches
      between saved games.

- [x] One-off choices ask first, in a popup (`actions.choose`, `ChoicePrompt`): Push ("push it away or leave it
      in reach?"), Arcane Recovery (pick which spent slots to recover, or save it for later), Fire's Burn /
      Frost's Chill and Stone's Endurance (spend a Giant Ancestry use or save it).

- [x] On your turn, the side panel lists what you can still do, split into Action, Bonus action and Move, with
      ready-to-type commands (`combat.turn_options`): attacks, castable spells, off-hand strikes (marked free
      with Nick), potions, features, Cunning Action, standing up, moving. Used parts are dimmed. The quick bar
      shows a short version.

- [x] The low-HP tip lists the ways you can heal right now (potion, healing spells with slots left) and
      suggests asking the GM for somewhere safe to rest, with how many Hit Dice you have left.

- [x] Every roll shows where its bonus comes from, e.g. "(DEX +3, proficiency +2, Archery +2)": attacks,
      spell attacks, checks, saves, initiative and contests. `/rules expertise` and `/rules bonus breakdown`
      explain it.

- [x] GM sees the full character sheet (`Character.gm_sheet`): abilities, saves, skills, passive scores,
      senses, speed, species traits, features, feats, masteries, training, equipment and spellcasting. It's
      sent only when it changes. The GM is told to set DCs by the task, never by the bonus, and never to
      decide a check fails just because a score is low.
- [x] The GM's notes to itself before a tool call ("Stealth is uncertain, so ask for a roll") are no longer
      shown (`gm.Narration`), and the GM is told to call tools before writing anything.

- [x] Off-hand and Light weapon attacks, bonus actions, Nick.
- [x] Stunts that affect enemies (`affect_enemy`).
- [x] Range bands, opportunity attacks, Disengage and Dash.
- [x] Armor swaps and AC; potions as a bonus action.
- [x] Monsters choosing melee or ranged attacks by distance.
- [x] Full switch to the 2024 rules.
- [x] Heroic Inspiration offered on failed rolls, naming the roll and the stakes; the GM is told when it's spent.
- [x] GM `rest` tool, so long rests restore slots and features.
- [x] Underscored names from the GM ("sleight_of_hand").

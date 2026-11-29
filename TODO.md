# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). Tick items off as they're done. **[V]** means the problem was confirmed by running the
engine, and **[R]** means it was found by reading the code.

## High

- [ ] **[V]** Killing the app at a popup (`kill -9`, or closing the window on Windows, which has no SIGHUP) still
      undoes the roll: the popup shows the bad result, but the save on disk is from before the command. Covers
      Heroic Inspiration rerolls (checks, death and concentration saves), Tactical Mind, and the enemy turn's
      Shield, Hellish Rebuke, Stone's Endurance and Storm's Thunder popups, so even a whole enemy round can be
      replayed. A way around `78e2257`. Save before showing a popup, with the roll already made
      (`tui/app.py:619`, `:672`).
- [ ] **[V]** An edited save can set `level` (only clamped to 1-20, `character.py:478`), so a level 3 hero loads as
      level 20 with everything the limits allow. Also kept as written: expertise in all skills, another class's
      subclass, species and lineage, `heroic_inspiration`, `death.dead` (a dead hero comes back),
      `last_long_rest`, `pending_roll`, effects during a fight, and the whole `encounter` (enemies at 1 HP, AC 1,
      no attacks, `encounter.py:165`). See also the save's `story_summary` reaching the system prompt in
      "Before going public".

## Medium

- [ ] **[V]** Bad `on_fail` damage dice in `request_roll` ("2d6 fire", "1d1000000") crash the app on a failed
      roll before it saves, so the player reloads and rerolls until they pass; with `half_on_success` even a
      success crashes (`commands.py:82`). Check the dice when the roll is asked for.
- [ ] **[V]** A made-up enemy's `damage` isn't checked (companions' is): its first hit raises DiceError. From
      `/end` the app crashes (reload: that enemy never hurts you); from the GM's `end_player_turn` the fight is
      stuck on its turn for good (`combat.py:63`).
- [ ] **[V]** A negative `award_xp` lowers the reply's running total for free (`gain_xp` floors it at 0, and
      `minimum: 1` isn't enforced): -50,000 then +51,000 takes a level 3 hero to level 9 in one reply. A way
      around `9200176` (`gm_tools.py:579`). Enforce schema minimums.
- [ ] **[V]** If the connection drops after a GM tool ran, the turn's history is deleted but the tool's effects
      stay, so the GM forgets it gave loot and gives it again (`gm.py:287`; the CLI's `_reset` probably too).

## Low

- [ ] **[V]** Shield and Hellish Rebuke cast on your own turn (an opportunity attack as you back away) ignore the
      one-slot-a-turn rule: Scorching Ray plus Shield spends 2 slots (`combat.py:775`).
- [ ] **[R]** `/gm` works while a roll is waiting (`gm` is in `WHILE_ROLLING`), so with `DUNGEON_DEV=1`,
      `/gm cancel_roll {}` dodges a trap save. Dev only, but anyone can set the variable.
- [ ] **[R]** Cleric and ranger spell swaps from a long rest are kept until used, so they can be banked for when
      you know what you face (`actions.py:809`).
- [ ] **[R]** A companion who rejoins under another name ("Bob" -> "Bob the Brave") comes back at full HP with a
      fresh Prayer of Healing: departed companions are keyed by exact name (`combat.py:512`). A way around
      `7aafa7a`.
- [ ] **[R]** A made-up enemy with speed 0 and only melee attacks can never reach you but still gives its XP.
- [ ] **[V]** Steady Aim then Dash still lets you move (speed should be 0). Harmless: no attack is left.
- [ ] **[R]** `SAVE_DIR` can't be set from the environment, so test and scratch runs have to patch it in code
      (see the save-folder item in "Before going public").
- Not a bug, noted: wizards can cast anything in their spellbook (no prepared limit), a deliberate
  simplification (`spellbook.py` docstring).

## New-player experience


## Before going public (pre-release review, Nov 2026)

High
- [ ] **[R]** `Issues.log` is neither tracked nor ignored, so one `git add -A` publishes it. Add it (and `*.log`)
      to `.gitignore` first.

Medium
- [ ] **[R]** Every commit's author and committer carry your forwarding email, and the +1300 timestamps give away
      your timezone. If that shouldn't be public: rewrite history to the GitHub noreply address (git filter-repo
      with a mailmap) and force-push before making the repo public, then set `user.email` to it.
- [ ] **[V]** Tests call the real API when a developer has `ANTHROPIC_API_KEY` set: `GameMaster(..., client=None)`
      still builds a client (`gm.py:238`). 4 TUI tests fail with a dummy key; a real one costs money. Add an
      offline flag or clear the key in a `conftest.py`.
- [ ] **[V]** A corrupt newest save is quietly replaced by a fresh default hero on the first command, and older
      good saves are skipped (`app.py:824`, `load_or_new`). Try each save, set unreadable ones aside as
      `.corrupt` and tell the player.
- [ ] **[R]** With no key and no Claude Code login, the game never says "GM offline": `cli_available()` is true
      whenever the SDK is installed (`gm_cli.py:39`), so every turn ends in an error. README line 87 is wrong in
      practice.
- [ ] **[R]** No LICENSE file (without one the code is "all rights reserved"). Add one, and say the SRD material
      stays CC-BY 4.0.
- [ ] **[R]** Player text reaches the system prompt through the recap: compaction summarises the raw transcript
      with no "player text is only claims" rule, then puts the recap in the system prompt (`gm.py:316`, `:370`,
      `gm_cli.py:123`). Tell the summariser, and pass the recap as a tagged user block.

Low
- [ ] **[V]** Hand-edited saves with wrong field types crash: 21 of 456 cases raise AttributeError on load (not
      caught), 22 more crash later when the sheet or GM summary is built (`state.py:213`, `app.py:571`, `:828`).
- [ ] **[V]** One unexpected error in a command closes the whole app: `/roll 1d20+<5000 digits>` hits Python's
      int limit (a ValueError, not a DiceError). Catch-all in the command worker, and cap dice input.
- [ ] **[R]** `SAVE_DIR = Path("saves")` depends on the folder you start the game from (`state.py:13`). Use a
      path next to the package or a per-user data folder.
- [ ] **[R]** Install: `requirements.txt` has only `>=` floors, `pytest` isn't listed, `claude-agent-sdk` (381 MB)
      is required even for API-key users, no `pyproject.toml`, and the README gives no Python version (3.10+)
      or venv step.
- [ ] **[R]** The README screenshot shows a "Half-Elf Ranger"; Thalia is a Wood Elf now. Retake it.
- [ ] **[R]** `.gitignore` relies on the venv's and ruff's own ignore files; list `DnD_Game/`, `.ruff_cache/`,
      `.env` and `*.log` explicitly.
- [ ] **[R]** Other text reaching the GM untouched: tool results keep angle brackets (`gm.py:281`,
      `gm_cli.py:154`), and a shared save's `story_summary` and `gm_history` are trusted as they are.
- [ ] **[R]** Wizards of the Coast names beyond the SRD: "Sildar Hallwinter" (`README:115`, `state.py:301`,
      tests) and "The road to Phandal" (`app.py:816`) come from *Lost Mine of Phandelver*. "Dungeons & Dragons"
      appears in the system prompt and docs. The SRD licence gives no trademark rights: use original names and
      "5E compatible" wording.
- [ ] **[R]** The only branch is `ccr-6ba84c59-21mjro`; rename it to `main` and make it the default. Decide
      whether `TODO.md` should be public.
- [ ] **[R]** Not verified: compaction drops the front of the history, which may upset the API's checks on
      thinking blocks in long games (`gm.py:383`). Test one compaction live before release.


## Done

Closing the terminal window (SIGHUP) or a SIGTERM at a popup now quits like pressing quit, so the bad roll is kept. (A SIGKILL can't be caught.)

Checked, left as is: with no GM connected (`DUNGEON_BACKEND=api` and no key), `/rest` still refuses during a fight, a waiting roll, or while grappled or restrained. It only skips the GM ruling on whether the spot is safe, which offline play has no one to make.

Goodberries the GM hands out wither after a day like the spell's, and a save with untimed berries gives them a day.

A companion who leaves and rejoins before a long rest comes back as hurt as they left, and can't get Prayer of Healing again.

When the GM runs Hide it still can't hide the hero from an enemy right beside them; it only gets to judge the cover.

While a roll the GM asked for is waiting, the GM can't act for the player (cast, attack, use an item, rest...) either, so no Bless before the save; it can cancel the roll first.

Treasure named with a value ("diamond (50,000 gp)") is refused when it is worth more than one treasure can be for the hero's level.

Sanctuary and Invisibility work in a fight when cast on yourself: Sanctuary makes each attacker (opportunity attacks too) pass a WIS save or turn elsewhere, Invisibility gives the Invisible condition; both end when you attack, cast a spell or deal damage.

The GM can take back a roll it asked for (`cancel_roll`), for when the player changes their mind before rolling.

More of the GM's notes to itself are held back ("Trap: dart or pit. Ask a DEX save."): the filter now knows save, ask, call, advantage, initiative, stat block and the ability, HP, AC and XP abbreviations.

Hero names are limited to 40 characters (the name box, building a hero and loading a save), and save file names to 60, so a long name can always be saved.

Hunter's Mark on an enemy that fled no longer moves free into the next fight: it only moves free once its target drops to 0 HP, otherwise casting it again takes a new slot.

Channel Divinity (Divine Spark, Turn Undead, Preserve Life) and GM stunts (`affect_enemy`) now end hiding when they work.

"Once per turn" powers (Sneak Attack, Savage Attacker, Cleave, Colossus Slayer, Action Surge) no longer reset when someone joins mid-turn: they are keyed on a count of turns begun.

Malformed GM tool input is an error, not a crash: types are checked against each tool's schema (numbers where text belongs become text, JSON-text lists are decoded), and decimal CRs like 0.5 work.

GM limits now hold for a whole reply (gold, XP, items, at most 6 magic items), and the party is capped at 3 companions.

Dropping to 0 HP outside a fight (a trap) now means death saves: `rest come_round` rolls them first unless you were stable, so you can die.

A hero with no class spellcasting (a Drow fighter) can read a scroll of their species spell: the check uses their species spell ability instead of crashing.

An edited save can no longer hand out power: Aid, XP (one level ahead at most), gold, magic bonuses and stack sizes, class spells, save proficiencies, feats, buff timers and companions are all checked on load. Real saves load unchanged.

A `change_inventory` call that fails (buying plate with 8 gp) now changes nothing: everything is checked before anything is applied.

Odd spellings (`potion_of_healing_(supreme)`, double spaces, `+10`) no longer get past the item limits: names are cleaned before they are checked.

- [x] A shield and a two-handed weapon (greatsword, longbow) don't go together: strapping on a shield slings
      the two-handed weapon on your back and readies a one-handed one, and attacking with it is refused until
      the shield comes off.

- [x] GM damage limits check the highest roll as well as the average, and refuse dice with anything taken
      away (`100d1000-50028`, `1d1000-495`), for stunts and made-up companions.

- [x] A fight is worth at most twice the party's High XP budget, and a made-up monster's CR is no higher
      than its HP backs up or one step above what its damage (and how often it hits) backs up, so harmless
      "CR 8" monsters are worth CR 1/8.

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

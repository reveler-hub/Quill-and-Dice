# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). When an item is done, it moves to `Completed.md`, with a ✅. **[V]** means the problem
was confirmed by running the engine, and **[R]** means it was found by reading the code.

## High

## Medium

- **The Goliath's Large Form does nothing yet.** The sheet lists it ("from level 5, once per long rest, a bonus
  action to grow Large for 10 minutes"), but using it changes nothing. It should make the hero Large (so
  "Medium or smaller" grabs and knockdowns stop working on them, as for a druid in Wild Shape), give its other
  benefits (advantage on Strength checks and saves, extra damage and speed as the rules say: check the SRD
  wording), last 10 minutes, and come back on a long rest.

- **More API-key GMs (only if players ask).** OpenRouter is done the same way the local model works, so DeepSeek
  directly (cheapest) or an OpenAI API key would each be a preset in `gm_local.py`: an address, a key file, a
  key check and one real test each (prepaid credit: OpenAI $5 minimum).


## Low

- **More monsters from the SRD, in stages (someday).** The game has 80 of the 330 stat blocks in the official
  SRD 5.2.1 (235 in Monsters A–Z, 95 in Animals:
  https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf). The GM can make up anything else,
  but a made-up monster only hits things: no special abilities, and its toughness is the AI's guess. Copy the
  stats from the official PDF, never a fan copy. Stages 1 and 2 are done (see Completed.md); 191 more at CR 0 to
  8 wait on something the game can't do yet.
  - **One stage per new ability,** each with the monsters that need it, most useful first:
    - **Flying:** 67 need it, 10 need nothing else.
    - **Choosing an action:** a monster that picks between its Multiattack and something else (a ghoul's
      paralysing Claw, a lion's Roar, a gladiator's Shield Bash). The ghoul and ghast's save-or-be-paralysed
      hit is already built and waits on this.
    - Then special actions with a save, breath weapons (a recharge ability that does damage in an area),
      spellcasting, magic resistance, shapechanging, regeneration (trolls), swallowing or engulfing, auras and
      frightful presence, invisibility, legendary actions and resistances (bosses).
    - Hits that need more than stage 2 gave: curses (lycanthropy, a mummy's rot), draining maximum HP or
      Strength (specters, shadows), armour-eating oozes, creatures that attach (stirges), swarms.
  - The GM's monster list is grouped by Challenge Rating (each CR's XP said once), about 280 tokens for 80
    monsters; all 330 would be about 1,100. Only if it grows past that, a look-up action instead.
  - Each stage gets its tests and a real playtest fight before the next.

- **New settings and stories (someday).** Adventures with a shape, and later whole new worlds.
  - **Stage 1: story files in the fantasy world.** A small file, not code: a setting, an opening scene, the
    main people (with how they start out feeling about you), a quest and a few planned fights or secrets. The
    GM follows it as a guide, the player can still do anything, and the game keeps every rule and limit, so a
    story can't hand out loot. A "pick a story" choice next to the ready-made heroes. Some included, and
    players could share their own.
  - **Stage 2: new settings,** like a cyber city or sci-fi. A setting brings its own gear, monsters, and maybe
    species and backgrounds. The SRD has no guns, cyberware or robots. Each save records its setting.
    - **First look for an open fan-made setting built for 5th edition:** its gear and monsters come already
      balanced, which is the hard part. Its licence has to fit the game's GPL-3.0: CC BY 4.0 or CC BY-SA 4.0
      work (credit the author, like the SRD); ORC and OGL 1.0a need checking; non-commercial (CC BY-NC) and
      DMs Guild ones can't be used. Settings for other systems need converting, nearly as much work as our
      own.
    - **Only if none is good enough, make our own:** stats balanced against the SRD ones, or SRD stats under
      new names (a "vibro-knife" with dagger stats). Give it our own name, not "Cyberpunk", which is someone
      else's game.
    - Either way, new kinds of things (guns with ammo and reloading, hacking) still need the game to learn
      them, a stage each, like the monster abilities.
  - Needs the first monster stages first, so stories and settings have enough to fight.

- **Play on the itch.io page (someday).** itch.io can run a game in the page ("Run game"), with nothing to
  download or approve, which the EH dev thinks would reach more new players. A big job: Python and the game's
  screen in the browser (Pyodide), and only key GMs would work there (no Claude CLI, no ChatGPT sign-in; local
  models only after a setting). Keys and saves would sit in the browser on itch.io's shared web address,
  readable by other games there. A cheaper first step: a short video or GIF on the page of download,
  double-click and the warning popup.
  

- **Other rule systems (only if players ask).** Many people still play the 2014 rules, and some play Pathfinder.
  Each save would record its system, and the game would ask which one at startup only when more than one is
  installed. The best way to do it:
  - **2014 rules first, built into the game as an option**, not a download. It's about 90% the same game: mostly
    data (SRD 5.1, the same CC licence) plus switches where the rules differ (race instead of species, no weapon
    mastery, the older class features, exhaustion and inspiration).
  - **Pathfinder only as a separate rules package on PyPI** (e.g. `quill-rules-pathfinder`, installed with
    `uv tool install quill-and-dice --with quill-rules-pathfinder` and found by the game automatically), never as
    a folder players download and drop into the game: a system needs code, not just data, and players shouldn't
    be taught to copy downloaded code in by hand. It's close to a second game (three actions a turn, degrees of
    success), so it first needs the engine split into a shared core and per-system rules. Pathfinder 2e's ORC
    licence allows it, with attribution.
  - Ask first with a poll, like the AI one, before starting either.

- **Hand-edited or shared saves, smaller things** (found by testers). The ChatGPT, Gemini and local-model
  conversations in a save are sent to the GM unchecked (only Claude's is cleaned), so a shared save could add a
  fake instruction (ChatGPT ignored one). An "unfinished" entry runs any GM action when the save loads. Names on
  the People list have no length limit (a 5 MB name is sent to the GM every turn).

- **The local-model address accepts any `http://` address,** not only ones on this computer or network, so the
  story could travel unencrypted. Warn when it isn't local, or ask for https.

- Not a bug, noted: killing a friendly person (a shopkeeper, a bystander) pays XP like any fight. The player's
  character may have turned evil, and that's theirs to play.

- Not a bug, noted: wizards can cast anything in their spellbook (no prepared limit), a deliberate
  simplification (`spellbook.py` docstring).

## Next playtest

Nothing waiting. (Gemini wasn't tested in the last round: the key's prepaid credit ran out. The local model was
offline.)

## Pending
Waiting on something outside the code before it can be done. (The 2 open GitHub issues).


## New-player experience

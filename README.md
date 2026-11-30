# Quill & Dice

A single-player fantasy RPG in your terminal, with Claude as the Game Master. It plays by the
2024 fifth edition rules (compatible with fifth edition / "5E compatible"), using the free
System Reference Document 5.2.1.

<img width="1905" height="926" alt="quill_and_dice" src="https://github.com/user-attachments/assets/99b883e4-359e-41ed-a2a6-56c19a5d143b" />


## How the work is split

The app handles **everything mechanical** on your computer. Claude only does what needs
imagination: describing the world, voicing characters, and deciding what happens next.

| On your computer (instant, free) | Claude (the GM) |
|---|---|
| All dice rolls, advantage and disadvantage, crits | Story and narration |
| HP, damage, healing, death saves | Which checks to ask for, and how hard (DC) |
| Attacks, AC, spells, spell slots, concentration | Which monsters show up |
| Weapon mastery, sneak attack, class and species features | |
| Grapples, shoves, hiding, dodging, potions, thrown flasks | |
| How hard a fight is (the 2024 XP budget) | How hard to make it |
| Initiative, turn order, **every monster turn** | When enemies flee or surrender |
| Inventory, ammo, gold, XP, levelling up | Loot, quests, XP for clever play |
| Rests, conditions, saving and loading | |
| Beginner rules help (`/rules`, tips panel) | |

Claude never rolls a die or does maths. It calls a small set of tools
(`quill/gm_tools.py`), for example *ask for a DC 13 Perception check* or
*start a fight with 2 goblins*. The app does the mechanics and sends back a
single short line. Claude also sees your character sheet (`Character.gm_sheet`: abilities,
skills, senses, traits, features, training and gear) and a compact summary of what changes
from turn to turn (`GameState.summary_for_gm`: HP, conditions, combat, quests, slots). It
uses the sheet to pick the right skill and to know what your character can see and sense.
It's told to set every DC by how hard the task is, never by your bonus.

Ways the game keeps Claude's bill down (`quill/gm.py`):

- **Prompt caching.** The instructions, tools and earlier story are re-read from cache
  each turn at about 5% of the normal price.
- **Sheet and state only when they change.** The character sheet is sent once and again only
  when it changes (a level-up, new gear). The state summary is resent only after something changes.
- **One message per combat round.** Your attacks and spells are held until you end your
  turn (`/end` or F2). Then that round's results, including every enemy turn, go to
  Claude together.
- **Recaps.** Once the conversation gets long, older parts are folded into a short
  "story so far".
- **Low effort setting.** Narration doesn't need deep reasoning, so the GM runs at `low` effort.

The top bar shows a running estimate of what you've spent.

## Run it

You need Python 3.10 or newer. From the project folder, make a virtual environment (a private set of
packages for this game), install what it needs, and start it:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m quill
```

In the fish shell, activate it with `source .venv/bin/activate.fish` instead. Next time, just activate the
environment again and run `python -m quill`, or skip activating and run `.venv/bin/python -m quill`. If the
game says the GM is offline, the notice says why and what to do.

There are two ways to connect Claude:

- **Your Claude Code login (no key needed).** If you're logged in to the `claude` CLI, the game
  uses that through the Claude Agent SDK. Turns count against your Claude plan's usage limits.
  Anthropic doesn't allow products offered to other people to use claude.ai logins, so treat
  this as a personal option for playing on your own machine.
- **An API key.** Set `ANTHROPIC_API_KEY` (get one at https://platform.claude.com) and the game
  uses the API directly, paying per token. The top bar shows the running cost.

If both are available the API key wins. Set `QUILL_BACKEND=cli` or `QUILL_BACKEND=api` to choose.

The first time you play, you pick a hero: one ready-made level 3 character per class (a goliath fighter,
a wood elf ranger, a halfling rogue, a gnome wizard and a dwarf cleric), and give them a name. Or build your
own: class, species, background, level, ability scores, skills and gear, one question at a time
(`quill/creation.py`), with Back on every step. Claude
then opens the adventure. Type what you do in your own words ("I sneak up and shoot the goblin"), or use
`/help` to see the commands. Your game is saved automatically to the `saves` folder in this project
(wherever you start it from), and that includes the conversation with Claude, so you can pick up where you left off. `/newgame` starts another hero (the
current game stays saved, and an existing save is never overwritten), and `/load` switches between them.

| Setting | Default | |
|---|---|---|
| `QUILL_MODEL` | API: `claude-opus-5-5`; CLI: your Claude Code default | `claude-sonnet-5-5` is cheaper / lighter on limits |
| `QUILL_EFFORT` | `low` | `medium` or `high` for more considered storytelling, at a higher price |
| `QUILL_SAVES` | the `saves` folder in this project | any folder, e.g. to keep test games apart |
| `QUILL_DEV` | off | `1` turns on the developer command `/gm` |
| `QUILL_LANGUAGE` | your computer's language | the language the GM tells the story in, e.g. `Spanish` |
| `QUILL_UPDATE_CHECK` | on | `0` stops the check for new versions (see Updates) |

**Languages.** The GM tells the story in your computer's language from the first scene (or the one in
`QUILL_LANGUAGE`), and if you write in another language it switches to yours. The game's own screens, roll
results and `/commands` stay in English.

In Claude Code mode the GM is sandboxed: Claude Code's own tools (files, shell, web) are turned
off, your CLAUDE.md, hooks and MCP servers aren't loaded, and it can only use the game's tools.

If neither is available the game still runs, with the GM offline. You can play the GM's part
yourself with the developer command `/gm`, which only works when the game is started with
`QUILL_DEV=1` (it can hand out anything, so it's off in normal play). For example:

```
/gm start_combat {"enemies":[{"kind":"goblin","count":2}]}
/gm request_roll {"kind":"save","stat":"dex","dc":13,"reason":"Pit trap!","on_fail":{"damage":"2d6"}}
```

### Updates

When the game starts, and then every hour while it's open, it asks GitHub whether a newer version has
been released. If there is one, a popup says so, with a button that opens the changelog in your browser.
To update, run `git pull` in the game's folder, then `pip install -r requirements.txt`.

The check sends GitHub nothing about you or your game (GitHub does see your internet address, as with any
website). If you're offline, nothing happens. The popup and your answer never appear in the story or
reach the GM, and after "Not now" it stays quiet until an even newer version comes out. Set
`QUILL_UPDATE_CHECK=0` to turn the check off.

To try it without the internet, run the pretend GitHub in one terminal: `python tools/pretend_github.py 0.2.0`.
It prints the command that starts the game against it, checking every 10 seconds instead of every hour.

## The 2024 rules

The rules are the 2024 versions from SRD 5.2.1. The main differences from the older (2014) rules:

- **Character origins:** your background, not your species, raises your ability scores and gives you an
  origin feat (Alert, Magic Initiate, Savage Attacker, Skilled). The ready-made heroes are in
  `character.PREMADES`; Thalia Brightwind, a Wood Elf ranger (Hunter) with the Soldier background, is the default.
- **Weapon mastery:** fighters, rangers and rogues unlock special tricks for some weapons (Nick, Vex, Sap,
  Slow, Push, Topple, Graze, Cleave). The app applies them automatically. Try `/rules vex`.
- **Combat:** potions are a bonus action. Only one spell slot can be spent per turn. Surprise means
  disadvantage on initiative instead of a lost turn. Shoves and grapples are unarmed strikes that the
  target saves against. Two-weapon fighting comes from the Light property (and Nick).
- **Monsters:** stat blocks are the 2024 ones (Goblin Warrior, Bugbear Warrior and so on), with their
  tactics: Pack Tactics, a bugbear's grab, a spider's web, a zombie's Undead Fortitude.
- **Heroic Inspiration and Exhaustion** work the 2024 way: a saved reroll, and −2 per exhaustion level.

**Companions.** When an NPC agrees to travel with you, the GM can add them as a companion (using a stat block
from the monster list, such as a *tough* for a guard). They fight beside you in every fight, and the app runs
their turns. Monsters can attack them too, and at 0 HP they're down, not dead. Their HP carries between
fights. You can heal them (`/cast cure wounds on bram`, or a cleric's Divine Spark), and rests heal them.

**Spell scrolls.** A scroll of a spell on your class's list can be read (`/read spell scroll at goblin`) to cast
it without a spell slot, using the scroll's own save DC and attack bonus. Then it crumbles to dust.

**Learning spells.** Spells run from cantrips to level 3 (Fireball, Spirit Guardians, Misty Step and more).
How many you know follows the 2024 class tables. Levelling up opens a picker with a one-line summary of each
spell, and `/learn` lets an older save catch up. After a long rest a cleric or ranger can change a prepared
spell (`/swap cure wounds for entangle`). A wizard can copy a spell scroll into their spellbook (`/copy
spell scroll (fireball)`, 2 hours and 50 GP per spell level), or copy from a teacher's book when the GM
offers one.

Some species bring their own magic (2024): elves by lineage (Wood Elf: Druidcraft, then Longstrider at level 3
and Pass without Trace at 5; also High Elf and Drow), gnomes (Forest and Rock) and tieflings by legacy (with
Hellish Rebuke offered as a reaction when you're hurt). They don't count against your class's spells, and
anything above a cantrip can be cast free once per long rest, or with a spell slot.

Distance is simplified. Each enemy is either *close* (in reach) or *far*: about 30 feet off, so you need a
ranged attack, and a melee monster has to move in before it attacks. Most monsters cover that and still
attack in the same turn. A slow one (a zombie, or one hit by the Slow mastery) has to Dash and can't attack
until next turn. Features that only make sense on a battle map, such as exact ranges, are left to the GM's
narration.

## Layout

```
quill/
  dice.py        dice expressions, advantage, crits
  rules.py       abilities, skills, XP, conditions, glossary
  character.py   character sheet and derived stats
  actions.py     checks, saves, HP, items, rests, levelling
  combat.py      initiative, attacks, spells, monster AI
  commands.py    the player's /slash commands
  gm.py          the Claude connection over the API: tool loop, caching, recaps
  gm_cli.py      the Claude connection through your Claude Code login
  gm_tools.py    the tools Claude is allowed to call
  state.py       saved game + the summary Claude sees
  creation.py    build-your-own hero, one question at a time
  data/          classes, species, backgrounds, feats, equipment, spells, monsters
  tui/           Textual interface (dark theme)
  updates.py     the check for a newer version
tools/
  pretend_github.py   a stand-in GitHub, for trying the update check offline
```

To run the tests, install pytest (`pip install pytest`) and run `python -m pytest`. They never reach Claude
or touch your saves.

## Licence

The code is under the MIT License (see `LICENSE`). The game rules it uses come from the SRD 5.2.1
and stay under Creative Commons Attribution 4.0:

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1") by Wizards of
the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the
Creative Commons Attribution 4.0 International License, available at
https://creativecommons.org/licenses/by/4.0/legalcode.

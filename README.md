# Dungeon Master

A single-player D&D 5e game in your terminal, with Claude as the Game Master.

![screenshot](screenshot.png)

## How the work is split

The app handles **everything mechanical** on your computer. Claude only does what needs
imagination: describing the world, voicing characters, and deciding what happens next.

| On your computer (instant, free) | Claude (the GM) |
|---|---|
| All dice rolls, advantage and disadvantage, crits | Story and narration |
| HP, damage, healing, death saves | Which checks to ask for, and how hard (DC) |
| Attacks, AC, spells, spell slots, concentration | Which monsters show up |
| Initiative, turn order, **every monster turn** | When enemies flee or surrender |
| Inventory, ammo, gold, XP, levelling up | Loot, quests, XP for clever play |
| Rests, conditions, saving and loading | |
| Beginner rules help (`/rules`, tips panel) | |

Claude never rolls a die or does maths. It calls a small set of tools
(`dungeon/gm_tools.py`), for example *ask for a DC 13 Perception check* or
*start a fight with 2 goblins*. The app does the mechanics and sends back a
single short line. Claude also sees a compact summary of the game state
(`GameState.summary_for_gm`), not your full character sheet.

Ways the game keeps Claude's bill down (`dungeon/gm.py`):

- **Prompt caching.** The instructions, tools and earlier story are re-read from cache
  each turn at about 5% of the normal price.
- **State only when it changes.** The game-state summary is only resent after something changes.
- **One message per combat round.** Your attacks and spells are held until you end your
  turn (`/end` or F2). Then that round's results, including every enemy turn, go to
  Claude together.
- **Recaps.** Once the conversation gets long, older parts are folded into a short
  "story so far".
- **Low effort setting.** Narration doesn't need deep reasoning, so the GM runs at `low` effort.

The top bar shows a running estimate of what you've spent.

## Run it

```bash
pip install -r requirements.txt
python -m dungeon
```

There are two ways to connect Claude:

- **Your Claude Code login (no key needed).** If you're logged in to the `claude` CLI, the game
  uses that through the Claude Agent SDK. Turns count against your Claude plan's usage limits.
  Anthropic doesn't allow products offered to other people to use claude.ai logins, so treat
  this as a personal option for playing on your own machine.
- **An API key.** Set `ANTHROPIC_API_KEY` (get one at https://platform.claude.com) and the game
  uses the API directly, paying per token. The top bar shows the running cost.

If both are available the API key wins. Set `DUNGEON_BACKEND=cli` or `DUNGEON_BACKEND=api` to choose.

On a new game, Claude opens the adventure. Then type what you do in plain English ("I sneak up and
shoot the goblin"), or use `/help` to see the commands. Your game is saved automatically to
`saves/`, and that includes the conversation with Claude, so you can pick up where you left off.

| Setting | Default | |
|---|---|---|
| `DUNGEON_MODEL` | API: `claude-opus-5-5`; CLI: your Claude Code default | `claude-sonnet-5-5` is cheaper / lighter on limits |
| `DUNGEON_EFFORT` | `low` | `medium` or `high` for more considered storytelling, at a higher price |

In Claude Code mode the GM is sandboxed: Claude Code's own tools (files, shell, web) are turned
off, your CLAUDE.md, hooks and MCP servers aren't loaded, and it can only use the game's tools.

If neither is available the game still runs, with the GM offline. You can play the GM's part
yourself with the developer command `/gm`, for example:

```
/gm start_combat {"enemies":[{"kind":"goblin","count":2}]}
/gm request_roll {"kind":"save","stat":"dex","dc":13,"reason":"Pit trap!","on_fail":{"damage":"2d6"}}
```

## Layout

```
dungeon/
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
  data/          classes, equipment, spells, monsters
  tui/           Textual interface (dark theme)
```

Run the tests with `python -m pytest`.

Monster, spell and equipment data comes from the D&D 5e System Reference Document 5.1 by
Wizards of the Coast, licensed under CC BY 4.0.

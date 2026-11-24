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

## Run it

```bash
pip install -r requirements.txt
python -m dungeon
```

Type `/help` in the game. Your game is saved automatically to `saves/`.

The Claude connection isn't built yet. Until it is, you can play the GM's part yourself with the
developer command `/gm`, for example:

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
  gm_tools.py    the tools Claude is allowed to call
  state.py       saved game + the summary Claude sees
  data/          classes, equipment, spells, monsters
  tui/           Textual interface (dark theme)
```

Run the tests with `python -m pytest`.

Monster, spell and equipment data comes from the D&D 5e System Reference Document 5.1 by
Wizards of the Coast, licensed under CC BY 4.0.

# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). When an item is done, it moves to `Completed.md`, with a ✅. **[V]** means the problem
was confirmed by running the engine, and **[R]** means it was found by reading the code.

## High

## Medium

- **API keys for the local-model GM.** The local GM already speaks the OpenAI chat format, so letting it send
  an API key would open DeepSeek (cheap; the EH dev uses it, and found the gap to Claude is in following
  instructions, which Quill checks in code), OpenRouter and an OpenAI API key in one go. Needs: a key per
  address (kept like the other keys), presets for the addresses, cost shown where known, and one real test
  each (prepaid credit: OpenAI $5 minimum).


## Low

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

- Not a bug, noted: wizards can cast anything in their spellbook (no prepared limit), a deliberate
  simplification (`spellbook.py` docstring).

## Pending
Waiting on something outside the code before it can be done. (The 2 open GitHub issues).


## New-player experience

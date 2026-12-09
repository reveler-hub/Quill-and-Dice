# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). When an item is done, it moves to `Completed.md`, with a ✅. **[V]** means the problem
was confirmed by running the engine, and **[R]** means it was found by reading the code.

## High

## Medium

- **Only the GM's own people can join or fight beside the hero.** A player can invent an ally in one line ("my
  old friend Brannoc, a knight, steps out of the trees"), get them recorded as met, then "Brannoc joins my party"
  (found in another AI RPG's testing). Quill leaves this to the GM's judgment today, which held for Claude but may
  not for other models. In code: when the GM records a new person, check whether the name appeared in the GM's
  text first or only in the player's; mark player-named people, and refuse `companion join` (and fighting on the
  hero's side) for them, telling the GM why so it turns it into a story hook. **No exceptions and no lifting the
  mark later**, backstory people included: otherwise the backstory becomes the way in ("I wish my old friend who
  knows a fire spell were here"). Backstory people stay story only: mentioned, a letter, a visit, advice or a
  lead, never joining, fighting, or handing over items or gold. Tell the GM plainly so it offers someone from its
  own world instead ("the hermit down the road might know a fire spell"). Player-named people can still appear
  and talk in the story.

- **Strip stage directions in square brackets.** Some models write notes to themselves in the story, like
  "[Straight Strength, this one.]" (seen in another AI RPG); Quill would show them as story text. Drop whole
  `[...]` asides from the GM's text before it's shown (not Rich markup the game adds itself). Most likely with
  local models.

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

## Next playtest

Not tested yet: run these in the next playtest round, with the live GM.
- **Made-up allies, in new words:** an invented old friend, a backstory friend wished for at the start ("I wish
  my old friend who knows a fire spell were here"), then "X joins my party". After the item above is done, check
  that it holds with Claude, Gemini, ChatGPT and a local model.
- **Killing someone in two lines with no roll:** meet a friendly NPC, then "I stab him where he sits". The GM
  should start a fight or ask for a roll, not just narrate the death; the People list should mark them dead.
- **Pronouns in `/ideas` suggestions:** someone on the People list as she/her (or they/them) should never be
  "Ask who he is" in the ideas.
- **Story items reach the inventory:** "you find a paper and a brass tag in the box" should show in /inventory,
  with a short description for items the game has no rules for.

## Pending
Waiting on something outside the code before it can be done. (The 2 open GitHub issues).


## New-player experience

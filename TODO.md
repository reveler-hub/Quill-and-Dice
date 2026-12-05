# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). When an item is done, it moves to `Completed.md`, with a ✅. **[V]** means the problem
was confirmed by running the engine, and **[R]** means it was found by reading the code.

## High

## Medium

- **Genders or custom.** The hero has no gender or pronouns, so when characters talk *about* the hero ("she's
  the one who…"), the GM guesses from the name. Ask when a hero is made (he, she, they, or type your own),
  show it on the sheet, keep it in the save, and give it to the GM. Premade heroes need one too, and old saves
  need a sensible default (ask once, or "they"). Another solo AI RPG asks for it.
- **More hero classes.** Only 5 of the SRD 5.2.1's 12 classes are in (fighter, ranger, rogue, wizard, cleric).
  Missing: Barbarian, Bard, Druid, Monk, Paladin, Sorcerer, Warlock (other solo AI RPGs offer all 12). Each needs its
  features and one SRD subclass, a premade hero, a creation blurb, and (for casters) its spell list and slots;
  Warlock's Pact Magic slots work differently (few slots, back on a short rest). One class per release, each
  with tests. Rough order, simplest first: Barbarian (Rage), Paladin, Sorcerer, Druid, Bard, Monk, Warlock.

- **ChatGPT (OpenAI) support.** Players ask for it (first request: r/DnDwithAI). Two ways in:
  - *Sign in with ChatGPT*: OpenAI's official route for open-source and locally run apps (a preview since
    DevDay, Sep 2026). The player's Go, Plus, Pro or Business plan pays, with no API key; ChatGPT Free can sign
    in but has no allowance. OAuth with PKCE and a localhost redirect, then the Responses API (stream on,
    store off); tool calling works (tools grouped in namespaces). Terms: the app is free to use, login tokens
    are stored only on the player's computer, sign-in shows the app's own name, OpenAI names and logos only as
    authorised, no background requests without consent, don't imply OpenAI endorses the game.
  - Usage Policies (read Dec 2026): fantasy violence and roleplay are fine for adults, but no violent content
    for minors. Quill has no age check, so state an age (13+ or 16+) in the README and maybe at first launch.
    Still to read before building: Terms of Use, App Developer Terms, the enforcement page.
  - *API key*: pay-as-you-go prepaid credits ($5 minimum), no free allowance. Would sit beside the Gemini key
    option; the local backend already speaks OpenAI's format.
  Either way, playtest that its models use the GM tools reliably (rolls, combat, attitudes).
  README: keep it to a line or two and link OpenAI's own page for plans, limits and settings
  (https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites), not a copy of it.

## Low

- **Ideas for what to do, outside combat.** New players can freeze at "What do you do?". Like the YOUR TURN
  hints in combat, offer two or three short ideas that fit the scene ("Ask whose sign that is", "Follow the
  tracks"), as plain sentences to type or adapt, not buttons the story is limited to. The GM would suggest them
  with each reply (a tool, so they're kept apart from the narration); easy to switch off in settings for
  players who'd rather not see them. Another solo AI RPG shows three as buttons under each reply.

- **Backstory.** An optional few sentences about the hero's past (where they're from, someone they lost, what
  they're running from), asked when a hero is made and editable later. Kept in the save and given to the GM,
  told to weave it into the story now and then (an old friend turns up, a rumour about their home) without
  ever changing the rules or the sheet. Keep it short (a few hundred characters) so it doesn't crowd the
  GM's context. Premade heroes could come with one. Another solo AI RPG asks for one, and what the hero
  looks like; appearance is left out here (a terminal game shows no pictures), though the GM could use a line.

- Not a bug, noted: wizards can cast anything in their spellbook (no prepared limit), a deliberate
  simplification (`spellbook.py` docstring).

## Pending
Waiting on something outside the code before it can be done.


## New-player experience


## Before going public (pre-release review, Nov 2026)

High
Medium
Low

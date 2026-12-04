# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). When an item is done, it moves to `Completed.md`, with a ✅. **[V]** means the problem
was confirmed by running the engine, and **[R]** means it was found by reading the code.

## High

## Medium

- **Test levelling up: can XP be farmed?** Combat XP is automatic, but the GM can also award story XP
  (`award_xp`), capped only at one level's worth per reply. Playtest the trick that worked in Echoing Halls:
  question the same NPC over and over, and keep "pushing the story" with small talk, then see whether the GM
  hands out XP each time. If it does, tighten it, e.g. a cap per in-game day or per scene, story XP only with a
  quest step or a real milestone, and a GM instruction that talking isn't an achievement by itself.

- **Genders or custom.** The hero has no gender or pronouns, so when characters talk *about* the hero ("she's
  the one who…"), the GM guesses from the name. Ask when a hero is made (he, she, they, or type your own),
  show it on the sheet, keep it in the save, and give it to the GM. Premade heroes need one too, and old saves
  need a sensible default (ask once, or "they"). Seen in another solo AI RPG (Echoing Halls), which asks.
- **More hero classes.** Only 5 of the SRD 5.2.1's 12 classes are in (fighter, ranger, rogue, wizard, cleric).
  Missing: Barbarian, Bard, Druid, Monk, Paladin, Sorcerer, Warlock (Echoing Halls has all 12). Each needs its
  features and one SRD subclass, a premade hero, a creation blurb, and (for casters) its spell list and slots;
  Warlock's Pact Magic slots work differently (few slots, back on a short rest). One class per release, each
  with tests. Rough order, simplest first: Barbarian (Rage), Paladin, Sorcerer, Druid, Bard, Monk, Warlock.

## Low

- **Ideas for what to do, outside combat.** New players can freeze at "What do you do?". Like the YOUR TURN
  hints in combat, offer two or three short ideas that fit the scene ("Ask whose sign that is", "Follow the
  tracks"), as plain sentences to type or adapt, not buttons the story is limited to. The GM would suggest them
  with each reply (a tool, so they're kept apart from the narration); easy to switch off in settings for
  players who'd rather not see them. Seen in Echoing Halls, which shows three as buttons under each reply.

- **Backstory.** An optional few sentences about the hero's past (where they're from, someone they lost, what
  they're running from), asked when a hero is made and editable later. Kept in the save and given to the GM,
  told to weave it into the story now and then (an old friend turns up, a rumour about their home) without
  ever changing the rules or the sheet. Keep it short (a few hundred characters) so it doesn't crowd the
  GM's context. Premade heroes could come with one. Seen in Echoing Halls, which also asks what the hero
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

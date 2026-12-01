# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). Tick items off as they're done. **[V]** means the problem was confirmed by running the
engine, and **[R]** means it was found by reading the code.

## High
- [ ] README: install with uv first, the git way second for people changing the code; where saves live; Update now.
      The local copy also has the settings file, the API key prompt, which connection a story uses, and the
      monthly API credit on Max / Ultra / Team plans. Re-read all of it once more before the repo goes public.

## Medium
lets setup the openai for local models first


## Low

- Not doing, decided: local models (Ollama, LM Studio, llama.cpp) for the GM. They speak the "OpenAI-compatible"
  chat format. Small local models are much weaker at following the GM's rules and at calling the game's actions.
  Decision (Dec 2026): local models are skipped for now. If someone asks for them: supporting local models in
  general is too much work, because it depends on which models everyone uses. For the well-known Qwen ones, a
  small model (e.g. Qwen3 4B) can be tested to see whether the game's action calls work. For a custom D&D or
  roleplay model (Wayfarer, Mistral Nemo 12B roleplay models and the like), people who can run it are welcome to
  test it themselves, and a report from them would be appreciated.

- Not a bug, noted: wizards can cast anything in their spellbook (no prepared limit), a deliberate
  simplification (`spellbook.py` docstring).
  
- Wiki, for setting up Claude and Gemini, maybe throw some of the commands in there? which commands are going to use the most anyway?

## Pending
Waiting on something outside the code before it can be done.

- [ ] Add Windows and Mac to the GitHub Actions tests (`.github/workflows/tests.yml`) once the repo is public: on a
      private repo their minutes count double and ten times against the free 2,000 a month; public repos run
      free. Also install from the GitHub address there (`uv tool install git+https://…`), which needs the repo
      public.
- [ ] Test on Windows (in a VM). Checked: install with uv and the `quill` command, Windows Terminal (box lines,
      emoji), the keys, saves in `AppData\Local\quill-and-dice\saves`, the GM through the `claude` login, and
      switching language mid-game. The Claude desktop app on its own is not enough: with only the app, `claude`
      isn't on PATH, the game's own copy isn't logged in, and the game asks for an API key. Installing the
      `claude` command (`irm https://claude.ai/install.ps1 | iex`) and logging in with it fixed it (now in the
      local README). The error popups weren't seen, but they're the same code as on Linux. Still to check:
      - Update popup: with uv it offers View changelog / Not now and the `uv tool upgrade quill-and-dice`
        command. Check whether uv can in fact replace the running `quill.exe`: if it can, offer Update now on
        Windows too. Easiest once the repo is public with a first release (while it's private, GitHub won't
        answer the check). For a git copy, check Update now's `git pull` and package install (files in use may
        block pip).

## New-player experience


## Before going public (pre-release review, Nov 2026)

High
Medium
Low
- [ ] **[R]** `.gitignore` relies on the venv's and ruff's own ignore files; list `DnD_Game/`, `.ruff_cache/`,
      `.env` and `*.log` explicitly.


## Done

- [x] GitHub Actions (`.github/workflows/tests.yml`): on every push and pull request, the tests run on Linux with Python 3.10, 3.12 and 3.14, and a second job checks the game installs with `uv tool install` and loads. Pushes that only change Markdown files are skipped, and a newer push cancels the run it replaces, to save the private repo's free minutes.
- [x] `/help` is trimmed to the everyday commands, and starts with "Just type what you do" (the GM does attacks, spells, moving, items and rests when you say them). The combat shortcuts (attack, cast, shove, move, dodge, items, equip, features, rest, check, save) moved to `/help combat`, with the same note and why they're still there: they cost no GM request and work with the GM offline.
- [x] Free Gemini keys space their requests out: the key's tier (free or paid) is noted next to it when it's entered (`gemini-tier`), or learnt from Google's "free tier" answers. On a free key each request waits until 12.5 seconds have passed since the last, so a quick player never hits the 5-a-minute limit; if Google says "too fast" anyway, the game waits and tries once more by itself, and only a second refusal shows the popup. Paid keys never wait. The local README has the Gemini section. (Checking with a paid key was skipped: it needs $10 of credit.)
- [x] Gemini as a second GM, for players without Claude (`quill/gm_gemini.py`). On the first start the game asks
      "Which GM do you want to use?" Claude (the normal check: Claude Code login, else an API key) or Gemini
      (a key field, with a note that a paid key is recommended). A free-tier key is spotted and the player is
      told why it won't give the best game (20 requests a day). Settings: `backend = "gemini"`; the key in its
      own private file like the Claude key.
      Tested with a free key (2 Dec 2026, Gemini 3 Flash preview, the GM's real instructions and actions, a
      4-turn story, then a recap):
        - Use the newer Interactions API (`POST /v1beta/interactions`, `store: false`, the history kept in
          the save like Claude's). Its `usage.total_cached_tokens` reports the cache, so the cost readout can
          be honest. The game's actions worked as its function declarations, and the GM called them well
          (`set_scene`, `update_quest`, `request_roll` with fair DCs), and refused a player-invented item.
        - Gemini saves its reasoning as "thought" steps with a signature. Removing them is accepted; an altered
          signature is refused ("Corrupted thought signature", 400). So a recap works like Claude's: the kept
          turns lose their saved thinking. Asked out of character after a recap, with and without the kept
          thinking (twice each), the GM remembered the story correctly every time.
        - The older `generateContent` is strict: an action call without its signature is refused (400), so it
          isn't used.
        - Caching: about 4,000 of 7,000-8,500 tokens came from cache on most requests, none on a few (Google:
          "best effort", up to 24 hours, kept in memory, no guarantee). Minimum 4,096 tokens on Gemini 3 and 4.
        - Free tier: Gemini 3 Flash allows 5 requests a minute and 20 a day (`generate_content_free_tier_
          requests`, limit 20). A GM turn with a roll takes 2-3 requests, so ~8-10 turns a day. Gemini 4 has
          no free quota ("limit: 0 ... on Free Tier"), and the newer Flash models (3.5-3.8) answered "high
          demand" (503) all day; 3 Flash preview and 3.5 Flash-Lite answered.
        - Thinking can't be switched off on Gemini 3.8 Flash or Gemini 4 (lowest level "low").
      Built: the first-start question (only when playing for the very first time; Esc doesn't pick); the
      Gemini key prompt (the key is checked with Google before it's saved: a refused key is asked for again);
      the free-key popup (20 a day, 5 a minute, Google may use what's sent); `/apikey gemini` and `/apikey
      claude`; `/settings` shows both keys; the key only comes from the game's own file. The GM: Interactions API with
      the history in the save (`gemini_history`), the same actions, recaps (Flash-Lite writes them), thinking
      taken out after a recap or new instructions, a ladder of models (4 Hydrogen, 3.8 Flash, 3.6 Flash,
      3 Flash preview, 3.5 Flash-Lite, 3.1 Flash-Lite): a busy one (503) or one whose free daily limit is used
      up (429, then skipped for the session) hands the turn to the next one down, the player gets a note that
      the storytelling may be simpler, and the top bar shows the model in use; the free-key popup says so too.
      Checked live: Hydrogen, 3.8 and 3.6 busy, 3 Flash used up, and 3.5 Flash-Lite told the opening; the cost readout at Google's paid prices, plain error
      popups (free daily limit, too fast, key refused, busy, model retired). Stories move between Claude and
      Gemini with a recap, like Claude Code and the API. The free/paid check asks Gemini 4 Neon (no free quota)
      for one word: a free key is turned away, a paid one pays a tiny fraction of a cent.
      Checked live with the free key (2 Dec 2026): the key check said "free"; on 3.5 Flash-Lite the opening
      set the scene and a quest, and a turn asked for a Survival check (DC 10); about half of each request
      came from cache; ~$0.006 for the two turns at paid prices.
- [x] Tested live with an API key (Dec 2026), and it was broken: after a recap, every API turn was refused ("Invalid signature in thinking block. The block is bound to a different conversation"), because Claude's saved thinking is tied to everything before it, and the recap changed that. An API-key game would have stopped working for good after ~120 messages; an update or a language change (new instructions or actions) would have done the same to saved games. Fixed the way Anthropic's docs say (`strip_thinking`): the kept turns lose their saved thinking after a recap; a fingerprint of the instructions and actions (`gm_prefix`) takes old thinking out when they change; and a refusal for old thinking takes it out and tries once more. Rerun live: three Haiku recaps, no refusals, a mid-story language change fine, and asked out of character, Opus answered from the recap correctly (Pip, Oswin kidnapped, the mule Bess, the wolf-skull leader). ~$0.29 for 13 Opus turns and 3 recaps.
- [x] Recaps are written by Haiku 5.5 (`RECAP_MODEL`), not the GM's model: a plain summary doesn't need Opus, and Haiku costs about a fortieth as much ($0.10 / $0.50 per million tokens against $4 / $20). If Haiku can't be used (not allowed, busy), the GM's own model writes it instead. The cost readout prices each model's tokens at its own rate (`gm_usage["others"]`, and each model's cache-read share: 5% for Opus and Sonnet, 10% for Haiku); Haiku as the GM now shows a cost too. API key play only (Claude Code makes its own recaps). From Gemini's cost guide; its other ideas were already done here, or don't fit (see the Gemini item for rate limits).
- [x] A story keeps the connection its GM remembers it on: the save notes where that memory lives (`gm_connection`, worked out for older saves from `gm_session_id` / `gm_history`), and `make_game_master` uses that connection while it still works; a new story uses the API key first, then Claude Code, and the backend setting still forces one. If a story must move (logged out, key removed, or the setting), `carry_over` gives the other GM a recap: the old recap plus the latest part of the story log (about 16,000 characters: the GM's narration, the player's words and what the game reported, without notices about the computer), lets the old connection's memory go, and the GM is asked to pick the story up (RESUME), not start a new one. The player is told it moved. A lost Claude Code conversation also restarts from such a recap. Checked on a copy of Thalia's save: 57 lines, ending with Garaele's last words.
- [x] The hero-name popup sits in the middle of the screen over a dimmed game, like the other popups (it was in the top-left corner over a blank screen: `NamePrompt` was missing from the centring rule in `theme.tcss`).
- [x] The game asks for the API key: on the first start, with no key and no Claude Code login, a popup (`KeyPrompt`) takes it, hidden as it's typed and checked to look like a key (`sk-ant-`, no spaces). It's kept in `api-key` next to `settings.toml`, readable only by the player's account (0600), and the GM connects straight away and opens the story. `/apikey` adds or replaces it, `/apikey forget` removes it, `/settings` shows only its last four characters. `ANTHROPIC_API_KEY` still works and wins. Offline notices and the "API key not accepted" popup point to `/apikey`, and a chosen `backend = "api"` with no key now says so (it used to blame the internet). Checked end to end against a pretend Claude: the saved key was sent, the 401 became the popup, and the key was in neither the save nor `settings.toml`. Tests pass on 3.10 and 3.14.
- [x] Settings live in `settings.toml` in the player's config folder (`quill/settings.py`; `~/.config/quill-and-dice` on Linux), written on the first start with every setting explained and switched off: model, effort, language, backend, saves, update_check, dev. A broken file or a bad value never stops the game: the rest still count, and a notice names what was wrong and why. `/settings` shows where the file is, each value and where it comes from (the file, the default, or a `QUILL_` variable for this run, which still wins). The API key stays the `ANTHROPIC_API_KEY` environment variable. Python 3.10 reads TOML with `tomli` (3.11+ has `tomllib`); tests pass on 3.10, 3.12 and 3.14, and never touch the player's own settings file.
- [x] Players without the `claude` command are told how to log in: with only the game's built-in copy of Claude Code (no `claude` on the PATH, `gm_cli.claude_installed()`), the offline notice and the "not logged in" popup say to install Claude Code (the command-line version) and log in with `claude`; with `claude` installed they still say to run it in a terminal. One login covers both copies (they share it). The "isn't installed" notice lost its link. Checked for real with `claude` off the PATH and a logged-out config folder.
- [x] When the GM can't answer, a popup says why in plain words, with Retry and Ok, instead of a raw red error line. API problems go by HTTP status and Claude's error type and code (`gm.api_problem`): out of credit (402), a spending limit (400, with Claude's own date), the monthly spending cap (429 + `enforced_spend_limit_reached`: "Retrying won't help before then"), too many requests, overloaded, a problem on Claude's side, bad key, no internet. Claude Code problems (`gm_cli.cli_problem`): usage limit (with when it comes back, if Claude Code says), billing, not logged in, stuck, and the rest. Claude's own wording is shown only as plain words: any sentence with a link is dropped, and nothing points to claude.ai or opens a browser. Retry sends the same turn again (the player's words and held fight results) if the GM never got it, or asks it to carry on if it had started; Ok puts the words back in the input box and takes the unheard line back out of the story. Nothing about it goes in the story log, the save or the GM's history.
- [x] Update popup: View changelog / Update now / Not now. View changelog opens the release notes and brings the popup back. Update now saves, closes the game, and then (in the terminal) runs `uv tool upgrade quill-and-dice`, or `git pull --ff-only` and the package install for a copy made with git, and starts the new version (`os.execv`). A failed step stops there, says why and what to run by hand; the popup comes back next time. Where the game can't update itself (uv not found, an unknown install, or Windows with uv, which can't replace the running `quill`) the popup has View changelog / Not now and says what to run. Checked for real in the scratchpad: uv 0.1.0 → 0.2.0 → 0.3.0 with the restart, and a git copy 0.2.0 → 0.3.0. Tests can never really run uv, git or the restart (conftest).
- [x] Saves live in the player's own data folder (platformdirs: `~/.local/share/quill-and-dice/saves` on Linux, Application Support on macOS, AppData on Windows), not next to the code, which an update can replace. At start the game moves everything from the old `saves` folder there once (never overwriting: a name already taken stays put, and the player is told), removes the emptied old folder, and says where saves now live. A `QUILL_SAVES` folder is left alone. Claude Code finds an ongoing GM conversation from the new folder too (checked live).
- [x] Installable with uv: `pyproject.toml` (version from `quill/__init__.py`) and a `quill` command, so `uv tool install git+https://github.com/reveler-hub/Quill-and-Dice` sets the game up. `requirements.txt` is now `-e .`, so `pip install -r requirements.txt` in a git copy installs it from `pyproject.toml`, the one list of packages. `platformdirs` is listed (textual already brings it).
- [x] The `tools/` folder is gone: the pretend GitHub that the update tests use now lives in `tests/test_updates.py`.
- [x] The GM tells the story in the player's language: the computer's setting (LANGUAGE, LC_ALL, LC_MESSAGES, LANG, or the system locale on Windows), or `QUILL_LANGUAGE`, goes in its instructions, and it switches if the player writes in another. The app's own text and `/commands` stay English. The README no longer says "plain English".
- [x] The "GM offline" notice says why and what to do: started without the game's virtual environment (it names the command to use instead), packages missing, Claude Code not installed, or not logged in (run `claude` in a terminal, not in the game). It's shown, not saved into the story log, so it no longer piles up in saves. A key without the `anthropic` package is offline instead of a crash.
- [x] Update notice: the app checks GitHub's latest release at start and hourly in the background (quill/updates.py, version in quill/__init__.py), and shows a popup with View changelog / Not now once the screen is free. Nothing reaches the story log, save or GM; Not now is remembered per version in saves/.update-check; QUILL_UPDATE_CHECK=0 turns it off; tools/pretend_github.py tests it offline. Live check against GitHub waits for the repo to be public and a first release.

New README screenshot of Quill & Dice (uploaded on GitHub), replacing the old one that showed a Half-Elf Ranger.

Renamed the branch to main and made it GitHub's default (the old branch is deleted). Still to decide: whether TODO.md should be public.

Replaced names from Lost Mine of Phandelver with original ones (Sildar Hallwinter -> Bram Holloway, The road to Phandal -> The road to Millbrook), and "Dungeons & Dragons"/"D&D" with "fifth edition" wording in the GM prompt and code. The app was renamed from "Dungeon Master" (a Wizards of the Coast trademark) to Quill & Dice.

Tool results reach the GM with angle brackets swapped (both backends), and a loaded save's GM history is checked: well formed, cut back to the last complete exchange, and any app-style block that isn't where the game writes one is defused; the recap was already a tagged block. (A forged save can still say anything in the GM's own words: whoever loads a shared save trusts its author.)

requirements.txt pins the tested versions (~=) with a note on what each is for and that Python 3.10+ is needed; the README gives the venv steps and says tests need pytest installed separately. (No pyproject.toml: the game runs from a clone.)

Saves go to the saves folder in the project (next to the code), wherever the game is started from; QUILL_SAVES still picks another folder.

An unexpected error in a command or GM turn shows a message instead of closing the app, and dice expressions are capped (100 characters, 6-digit numbers), so /roll 1d20+<5000 digits> is refused.

Hand-edited saves with wrong field types can't crash the game: each value is checked against its field's type (quill/fit.py) and falls back to the default, numbers typed as text are read, and loading builds the sheet, GM summary and turn options so anything still broken is set aside instead (859 edited cases: none load and then crash).

The story recap is no longer in the system prompt: it's a tagged <recap> block at the front of the conversation (both backends), the GM is told it's only notes, and the summariser is told the player's words aren't facts.

Added an MIT LICENSE for the code, with the SRD 5.2.1 attribution saying the rules material stays CC-BY 4.0, and a Licence section in the README.

With no API key and no Claude Code login the GM shows as offline: the game asks `claude auth status` before using the login.

Tests can't reach the real Claude or your saves: tests/conftest.py clears the API key and game settings, blocks both Claude clients, and points saves at a scratch folder.

An unreadable save is renamed to .corrupt (never deleted) and the player is told; the game opens the newest save it can read, or the hero picker if there's none. A popup replay that fails loads the save from before the command.

The save folder can be set with QUILL_SAVES (README settings table); the default is still saves/ (the pre-release item decides whether that changes).

Steady Aim keeps your speed at 0 for the rest of the turn, even after a Dash.

A made-up melee-only enemy with speed 0 gets no credit for its damage when its XP is worked out (it can't reach you), so it's worth CR 1/8 at most.

A companion who left and rejoins under a longer or shorter form of their name ("Bob" as "Bob the Brave") comes back as hurt as they left, Prayer of Healing included.

Cleric and ranger spell swaps from a long rest end when you move on (a new place or time passing) or a fight starts, so they can't be saved for when you know what you face.

The developer /gm command waits for a roll the GM asked for, like other actions, so it can't cancel a save before it's rolled.

Shield and Hellish Rebuke cast on your own turn count toward the one-spell-slot-a-turn rule.

A connection drop after a GM tool ran keeps the GM's history up to its last tool results (API key), or tells the GM next turn what had already happened (Claude Code login), so it doesn't hand out the same loot twice.

GM tool numbers are held to their schema minimum and maximum, so a negative award_xp can no longer lower the per-reply XP total.

A made-up enemy's damage dice are checked when the fight starts (an error to the GM), and an old save holding bad ones loads with the default dice.

Bad damage dice on a GM-requested roll are an error when the roll is asked for, and an old save holding them finishes the roll without the damage instead of crashing.

Decided against a tamper seal for saves: single-player, open source, and copying a save back would beat it anyway.

An edited save can no longer set its own level (it comes from XP), subclass, extra skills or expertise, an impossible lineage, ability totals beyond what the level allows, untimed buffs during a fight, or a weakened fight (enemies get their stat block back, and a made-up one is only worth what its HP and attacks back up).

Killing the app at a popup (kill -9, closing the window on Windows) no longer undoes a roll: just before each popup the save records the command, the dice rolled so far and the answers given, and loading it plays the command again with "no" for the open popup (`quill/journal.py`).

Closing the terminal window (SIGHUP) or a SIGTERM at a popup now quits like pressing quit, so the bad roll is kept. (A SIGKILL can't be caught.)

Checked, left as is: with no GM connected (`QUILL_BACKEND=api` and no key), `/rest` still refuses during a fight, a waiting roll, or while grappled or restrained. It only skips the GM ruling on whether the spot is safe, which offline play has no one to make.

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

- [x] `/gm` (calling the GM's tools by hand) only works when the game is started with `QUILL_DEV=1`,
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

- [x] Build your own hero in the app (`quill/creation.py`): class, species and lineage/ancestry, background,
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

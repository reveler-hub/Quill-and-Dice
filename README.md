<img src="https://raw.githubusercontent.com/reveler-hub/Quill-and-Dice/main/assets/banner.jpg" alt="Quill &amp; Dice: a solo AI-GM tabletop RPG" width="100%">

[![PyPI](https://img.shields.io/pypi/v/quill-and-dice)](https://pypi.org/project/quill-and-dice/)
[![Python](https://img.shields.io/badge/dynamic/toml?url=https%3A%2F%2Fraw.githubusercontent.com%2Freveler-hub%2FQuill-and-Dice%2Fmain%2Fpyproject.toml&query=%24.project%5B'requires-python'%5D&label=python)](https://www.python.org/downloads/)
[![Tests](https://img.shields.io/github/actions/workflow/status/reveler-hub/Quill-and-Dice/tests.yml?branch=main&label=tests)](https://github.com/reveler-hub/Quill-and-Dice/actions/workflows/tests.yml)
[![License](https://img.shields.io/github/license/reveler-hub/Quill-and-Dice)](LICENSE)

A single-player roleplaying game in your browser or terminal, in a fantasy world or a world of your own, made for new players but also welcomes experienced players as well, with Claude, Gemini, ChatGPT, OpenRouter or a Local model as the Game Master.

For players aged 13 and up: the adventures include combat and danger (and, in the city world, guns and crime).

<img width="2293" height="1232" alt="Quill and Dice demo vid" src="https://github.com/user-attachments/assets/e8fadf7c-cbbe-45a9-bd6f-cd1a8025654f" />




## The idea

Tabletop roleplaying games are a lot of fun, but getting started is hard. You need a group, a time that suits
everyone, and someone willing to be the Game Master (the GM: the person who describes the world, plays everyone
you meet and decides what happens). Then there's a thick rulebook, and the worry of slowing everyone down while
you look things up.

Quill & Dice takes all of that away, so you can learn by playing:

- **No group needed.** Play on your own, whenever you like, for as long as you like. Your game saves itself.
- **No pressure.** Nobody is waiting on you. Take your time, try things out, and ask as many questions as you want.
- **No rulebook first.** The game does the maths. The GM explains a rule in a sentence when it first matters,
  and a tips panel shows a hint that fits what's happening.
- **You roll your own dice.** When your hero needs a roll, the dice wait in the story: press Ctrl+R, and they
  flip and land on your numbers, a d20 green for a success and red for a failure.
- **Just say what you do.** Type it in your own words, like "I sneak up and shoot the goblin", and the GM takes
  it from there.

Pick one of twelve ready-made heroes (a goliath fighter, a wood elf ranger, a halfling rogue, a gnome wizard, a
dwarf cleric, an orc barbarian, a human paladin, a dragonborn sorcerer, a gnome druid, a high elf bard, a human
monk or a tiefling warlock) or build your own one question at a time, give them a name, and the adventure begins.
You can give your hero a backstory too, a few sentences about their past, and the GM weaves it into the story now
and then (`/backstory` reads or changes it). The ready-made heroes come with one. Stuck for what to do next?
`/ideas` asks the GM for a few suggestions that fit the scene.

## How does the GM stay honest?

At a real table you trust the GM not to fudge the dice. Here the GM is an AI, and an AI can get numbers wrong or
be talked into things. So the GM never touches the numbers:

- **The game does every roll and every sum**, on your computer: attacks, damage, HP, spell slots, gold, XP and
  every monster's turn. When the roll is yours, you press the key (Ctrl+R), but the game still picks the number,
  fairly.
- **The GM can only ask the game to do things**, through a small set of actions, such as *ask for a DC 13
  Perception check* or *start a fight with two goblins*. The game carries them out, within limits: no fight far
  beyond what your hero can survive, no mountain of loot in one go.
- **Difficulty is fair.** How hard a task is (its DC) depends on the task, never on your character's bonus, so
  your strengths really feel strong.
- **Rewards are earned in the story.** Asking the GM for 1,000 gold, or telling it you rolled a 20, won't work.
- **People remember.** How each person you meet feels about you (Friendly, Indifferent or Hostile) is kept by
  the game, not left to the AI's memory, and it lasts until you give them a reason to change. Trying to win over
  a Friendly person gets Advantage; a Hostile one, Disadvantage. `/people` lists everyone you've met, and why.
- **Mysteries add up.** When the GM decides a secret (who's really behind it, where the thing really is), it
  writes it in a hidden notebook that the game keeps and shows it every turn, so the answer can't drift partway
  through the story. You never see the notebook.
- **You get a notebook too.** Press **F4** or type `/notes` to write down clues, names and hunches. Your notes are
  saved with your hero, and only you can see them: the GM never reads them.

## The rules

The game uses the 2024 fifth edition rules from the free System Reference Document 5.2.1 (the SRD). If you'd like
to read more about the rules themselves, the SRD is available at https://www.dndbeyond.com/srd.

A few things are simpler than at a real table, which experienced players may want to know:

- One hero (and, in some settings, their partner), plus any companions who join you in the story. The game plays their turns, unless you take them
  over (see [Companions](#companions)).
- No battle map. Each enemy is either *close* (within reach) or *far* (about 30 feet away).
- All twelve classes (barbarian, bard, cleric, druid, fighter, monk, paladin, ranger, rogue, sorcerer, warlock and
  wizard), each with one subclass, and all 339 spells from the SRD 5.2.1. A few spells that work outside a fight
  (like Clone or Symbol) are told by the GM rather than played out by the game.
- All 330 monsters and all 258 magic items from the SRD 5.2.1, with the official numbers. A few items that change
  the world more than a fight (like the Instant Fortress or the Well of Many Worlds) are described for the GM to
  play out.
- Areas hit everyone standing there, friend or foe: a dragon's breath or your own Thunderclap can catch your
  companions too.

## Companions

People you meet in the story can join you and fight beside you. You can tell one what to do in a fight, and they
keep doing it until you say otherwise: just say it ("Mira, guard the door!"), or use `/order` with their name:

- `/order mira hold`: stand their ground and strike the first enemy to come within reach.
- `/order mira focus goblin`: go for that enemy until it's down.
- `/order mira guard`: go for whoever attacks you.
- `/order mira back`: stay out of the fight. `/order mira free` lets them fight as they like again.

When a companion climbs a wall or talks someone round, they roll with their own skills. `/party` shows their
stats, skills, attacks and orders. To play a companion's turns in fights yourself, type `/control mira`. On their
turn, `/attack` an enemy, `/ready` or `/end`. `/control mira off` hands them back to the game.

## Stories

When you start a new hero, you can pick a written story instead of a random adventure. The game comes with an
example, **The Drowned Bell**: a bell rings at night from the bottom of a lake, and a fishing village wants it
to stop. It's a file in your `stories` folder, so you can play it, open it to see how a story is written, or copy
it to start your own. Solace Bay's story, **The Wexley Case**, is there too (don't open that one before you've
played it: its secrets are in the file).

You can write your own, too. A story is a text file whose name ends in `.md` (like `the-drowned-bell.md`), which
you can write in any text editor. Inside, it's plain text under a few headings: where it starts, the people in it
(and how they feel about you at first), a quest, some fights and treasure, and mysteries with a few possible
answers. When the story starts, the game picks one of the answers in secret, so even the person who wrote it
can be surprised. The GM follows the story as a guide, but you can still do anything, and the game's rules
decide every roll, fight and reward. Put your stories in the `stories` folder next to your saves (`/story`
shows where); the how-to there explains the rest. Each hero plays one story, and `/story` shows which.

## Settings: other worlds

Fantasy is only the first world. When you start a new hero, you pick a **setting** first (the world the story
happens in), then a story, then a hero. A setting renames what's already in the game: a line like
`Ranger = Hunter` makes a Hunter that plays exactly like a ranger. It can rename classes, skills, species,
spells, weapons, items, monsters, money and even the game's own words ("spell" can become "program"), describe
them its own way, and leave out what isn't in its world (no dragons, or no magic for heroes). The rules
underneath stay the same, and the game checks every name.

The game comes with two: **Fantasy**, the classic world, and **Solace Bay** (below). Each is a folder of text
files in your `settings` folder, next to your saves, so you can play them, open them to see how they're made,
or copy one to build your own world. The how-to there explains the rest. To share a setting, just send the
folder: it's only text.

(A setting here means a world to play in. It's nothing to do with the game's options file, `settings.toml`,
further down.)

### Solace Bay

A bright, clean, near-future city where everything works, crime keeps going down, and everyone carries a
**DigiDaemon**: a cheerful AI partner on their handheld, made by one big company. Shiny on top, rotten
underneath. You play a human hero and their DigiDaemon together. Humans fight, sneak and talk; DigiDaemons run
programs (spells), hack, and heal you through your health band. Money is credits, monsters are viruses, and
healing potions are med patches. Its first story is **The Wexley Case**: a private investigator with nothing to do
gets a visitor, because a neighbour's husband never came home and his wife seems a bit off.

## Partners

A setting can give every hero a **partner**, a second hero you make with them, who levels up with them, and
that you play too (in Solace Bay, the DigiDaemon). Press **F3** or type `/partner` to flip the sheet between
them: whoever is showing is who your commands are for. Or just say it: "Vector, open the door."

- **Fights:** each takes their own turns. A partner at 0 HP is only knocked out, never gone for good.
- **Backing up:** one of you fights while the other helps from out of reach, where enemies can't get at them:
  hacking, sending a potion (`/send`), giving Advantage on the other's next attack (`/assist`), or healing and
  protecting them. `/step out` and `/step in` switch between the two.
- **Upgrades:** partners install upgrade files found in the story (`/install`): a hacking module, a skill,
  extra toughness, a program and more. How many fit depends on their level.
- **Duels:** a rival can challenge you, for money, an upgrade or pride. Nobody dies in a duel.

In worlds with computers you can **hack** doors, cameras, lights, cars and cash machines (`/hack`). Guarded
systems take several rolls, and each failure raises the alarm. In a fight a hack can kill the lights or take
over a turret, and a partner can take over a drone or a robot and fight through it (`/ride`). Worlds with
**modern guns** have handguns, rifles and shotguns: each holds a few shots, and `/reload` is a Bonus Action.

## Stuck?

Forgot what something means? Type `/help` or `/rules` and the thing, for example `/rules advantage`, `/rules prone` or
`/rules vex`. `/rules` on its own lists every topic, and `/help` (or F1) shows every command.



Still not sure? Ask the GM, like you would at a real table: "GM, help me understand how grappling works." It
explains, then carries on with the story.

## Getting started

### Download (no install needed)

The easiest way: download the game, unzip it and double-click it. It opens in your web browser and runs only on
your computer. Get the file for your computer from the
[latest release](https://github.com/reveler-hub/Quill-and-Dice/releases/latest) (under **Assets**):

| Your computer | File to download | What to double-click |
| --- | --- | --- |
| Windows | `Quill-and-Dice-…-Windows-amd64.zip` | `Quill-and-Dice.exe`, in the `Quill-and-Dice` folder |
| Mac (M1 or newer) | `Quill-and-Dice-…-Mac-arm64.zip` | `Quill-and-Dice` (the app) |
| Linux | `Quill-and-Dice-…-Linux-x86_64.tar.gz` | Right click `Quill-and-Dice`, in the `Quill-and-Dice` folder and select `Run as executable` |

Unzip it first: running it from inside the zip doesn't work. Keep the whole folder together, since the game needs
all the files next to it.

**The first start can take a minute.** Your computer checks every file of a new program the first time. On
Windows a small black window says "Starting Quill & Dice..." while it does (leave it open while you play). Later
starts are quicker.

**Your computer may warn you about it.** The game isn't signed (signing costs money every year), so the first
time, your computer asks whether you trust it:

- **Windows:** if a blue "Windows protected your PC" box appears, click **More info**, then **Run anyway**. If a
  "Security Warning" box appears instead, untick "Always ask before opening this file" and click **Run**.
- **Mac:** if it says the app "can't be opened" or "Not Opened", click **Done**, open **System Settings →
  Privacy & Security**, scroll down and click **Open Anyway** next to Quill-and-Dice.
- **Linux:** if your file manager asks whether to run the file or open it as text, choose **Run**.

**To stop the game,** close its browser tab. The program stops by itself a few seconds later, and your game is
saved as you play.

The download is the same game as the install below, so your saves and settings are shared between them. It
doesn't update itself: when a new version is out, the game tells you, and you download the new one the same way.
Next, [choose your GM](#choose-your-gm).

### Install with uv

If you have a tool called `uv` installed and you want to play in the terminal:

1. Install the game:
   ```bash
   uv tool install quill-and-dice
   ```
2. Start it by typing `quill`. If your terminal can't find `quill`, open a new terminal window, or run
   `uv tool update-shell` once.

**Playing in your browser.** Start it with `quill --browser` instead, and the same game opens in a browser tab.
It still runs only on your computer, and it stops by itself once you close the tab. Handy if your terminal
window is too small for the game's three panels.

**Using git instead.** use the `source` command each time you want to start the game, then type `quill` (Python 3.10 or newer):

```bash
git clone https://github.com/reveler-hub/Quill-and-Dice
cd Quill-and-Dice
python3 -m venv .venv
source .venv/bin/activate        # fish: source .venv/bin/activate.fish
pip install -r requirements.txt
quill
```

**On Windows**, skip `activate`. PowerShell blocks it by default ("running scripts is disabled on this system"). Use
the game's own copy of Python instead:

```powershell
git clone https://github.com/reveler-hub/Quill-and-Dice
cd Quill-and-Dice
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\quill
```

After that, start the game from its folder with `.venv\Scripts\quill`.

### Choose your GM

The first time you start the game, it asks which GM you want. You can change it later in the game with
`/switchgm`.

- **Claude:** the strongest storyteller. Use your Claude plan through the Claude CLI (no key needed), or a Claude
  API key.
- **Gemini:** a Gemini API key from Google AI Studio. A free key works, with tight daily limits.
- **ChatGPT:** sign in with your ChatGPT account, and your Go, Plus, Pro or Business plan pays (ChatGPT Free can't
  be used). For players 18 and over, under OpenAI's rules.
- **OpenRouter:** one API key for many AI models (DeepSeek, Claude, GPT, Gemini and more), paid as you go from
  credit you add. Usually a few cents a session with the cheaper models, and some models are free, with a daily
  limit.
- **A local model:** a model running on your own computer, or another one at home. Free and private.

**[Choosing your GM](https://github.com/reveler-hub/Quill-and-Dice/wiki/Choosing-your-GM)** on the wiki has the
steps for each one, what you need and what it costs. Whichever you pick, the game does every roll itself, and the
GM is sandboxed: it only gets the game's own actions, never your files, shell or the web.

### Playing

You can write in any language. The GM tells the story in your computer's language from the first scene, and
switches if you write in another one. The game's own screens and commands stay in English.

Games are saved automatically, including the story so far, so you can stop at any time and pick up where you
left off. Saves are kept in your own folder, not with the GM.

### What it costs

The game keeps the GM's work small, so turns stay cheap. It handles every rule and number itself, so the GM's
messages are short. You can read more on the wiki:
[Costs and limits](https://github.com/reveler-hub/Quill-and-Dice/wiki/Costs-and-limits).

### Settings

The game's options (not the worlds above) live in a file, `settings.toml`, which the game makes the first time it starts:

- Linux: `~/.config/quill-and-dice/settings.toml`
- Mac: `~/Library/Application Support/quill-and-dice/settings.toml`
- Windows: `AppData\Local\quill-and-dice\settings.toml`

Type `/settings` in the game to see where it is and what each setting is now.

Every setting is explained in the file and switched off with a `#`. To use one, delete the `#` and change the
value, then restart the game. If something in the file is wrong, the game still starts, and tells you which line.

| Setting | Default | |
|---|---|---|
| `model` | Claude API: `claude-opus-5-5`; Claude CLI: your default; Gemini: `gemini-4-hydrogen`; ChatGPT: the first model your plan lists | a cheaper model, e.g. `"claude-sonnet-5-5"` or `"gemini-3.8-flash"` |
| `effort` | `"low"` | `"medium"` or `"high"` for more considered storytelling, at a higher price |
| `long_cache` | `false` | `true` keeps Claude's cache for an hour instead of 5 minutes (Claude API key only): cheaper turns after long pauses, but each cache write costs 2x instead of 1.25x |
| `language` | your computer's language | the language the GM tells the story in, e.g. `"Spanish"` |
| `backend` | `"gemini"`, `"chatgpt"`, `"openrouter"` or `"local"` if you picked them; otherwise a Claude API key if there is one, then the Claude CLI | `"gemini"`, `"chatgpt"`, `"openrouter"`, `"local"`, or for Claude `"cli"` (Claude CLI) or `"api"` (a key) |
| `openrouter_model` | `deepseek/deepseek-v4-flash` | any OpenRouter model that can use tools, e.g. `"anthropic/claude-sonnet-5.5"` (`/switchgm` sets it) |
| `local_url`, `local_model` | `http://localhost:11434/v1`, none | where your local model runs and its name (experimental; `/local` sets both) |
| `saves` | your own saves folder (see Playing) | any folder |
| `dice` | `"on roll"` | how the die in the story moves: `"always"` (its numbers keep changing while it waits) or `"still"` (no spinning) |
| `update_check` | `true` | `false` stops the check for new versions |
| `dev` | `false` | `true` turns on `/gm`, a developer command for calling the GM's actions by hand |

Your API key isn't in the settings file, so you can share or show the `Settings` file safely. It's kept in its own
file next to it (see Choose your GM), and `/settings` only ever shows its last four characters.

### Updates

When the game starts, and every hour while it's open, it asks GitHub whether a newer version is out. If one is,
a popup gives you three choices:

- **View changelog** opens the list of what's new in your browser.
- **Update now** closes the game (it's saved), installs the new version and starts it again.
- **Not now** stays quiet until an even newer version comes out.

The check sends nothing about you or your game, and neither the popup nor your answer ever appears in your story
or reaches the GM. The [download](#download-no-install-needed) can't update itself, so its popup offers only View
changelog (where the new downloads are, at the end of the page) and Not now. To update by hand, run `uv tool upgrade quill-and-dice` (or, for a git copy, `git pull` and
then `pip install -r requirements.txt`); on Windows, close the game first, since Windows won't let a program be
replaced while it's running. That's also why, on Windows, Update now carries on in a new window: it waits for the
game to close, updates it and starts it again.

## Licence

The code is under the GNU General Public License, version 3 or later (see `LICENSE` and `NOTICE`). You're free to
play, change and share the game; if you share a changed version, its code has to be shared under the same licence.
(Versions up to 0.1.4 were MIT-licensed.) The game rules it uses come from the SRD 5.2.1 and stay under Creative
Commons Attribution 4.0:

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1") by Wizards of
the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the
Creative Commons Attribution 4.0 International License, available at
https://creativecommons.org/licenses/by/4.0/legalcode.

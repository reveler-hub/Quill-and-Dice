# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). When an item is done, it moves to `Completed.md`, with a ✅. **[V]** means the problem
was confirmed by running the engine, and **[R]** means it was found by reading the code.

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
      free. The Mac job already exists by hand (`mac.yml`): move it into tests.yml, and try Apple-silicon Macs
      (`macos-latest`) again (in Dec 2026 none was free in two tries, so it runs on `macos-15-intel`). Also
      install from the GitHub address there (`uv tool install git+https://…`), which needs the repo public.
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

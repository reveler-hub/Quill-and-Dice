# Fix list

The rules are the 2024 ones (SRD 5.2.1). Items come from playtesting and from a rules review by an experienced
D&D player (Nov 2026). When an item is done, it moves to `Completed.md`, with a ✅. **[V]** means the problem
was confirmed by running the engine, and **[R]** means it was found by reading the code.

## High

## Medium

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
      local README). The error popups weren't seen, but they're the same code as on Linux. The update popup
      works on Windows (Dec 2026, a git-installed 0.1.0 finding the 0.1.1 release): it showed, and View
      changelog opened the release notes in the browser. Still to check:
      - uv can't replace the `quill.exe` that's running (checked: "The process cannot access the file because it
        is being used by another process", os error 32). So on Windows, Update now now hands over to a new
        PowerShell window (`updates.windows_script`): it waits for the game to close, runs the upgrade (up to 10
        tries, 2 seconds apart, while the launcher lets go), and starts the game again there; if it can't, it
        says what to run and waits for Enter. Not run on Windows yet: test it in the VM at the next release
        (start the game on the old version, choose Update now, watch the new window).
      - For a git copy, check Update now's `git pull` and package install (files in use may block pip).

## New-player experience


## Before going public (pre-release review, Nov 2026)

High
Medium
Low

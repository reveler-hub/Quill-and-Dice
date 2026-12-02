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
- [ ] Windows, a copy made with git: check Update now's `git pull` and package install there (files in use may
      block pip). Everything else on Windows is tested (see Completed.md).

## New-player experience


## Before going public (pre-release review, Nov 2026)

High
Medium
Low

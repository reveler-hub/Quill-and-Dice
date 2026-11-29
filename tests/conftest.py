"""Every test runs offline and away from your real saves.

Without this, a developer with ANTHROPIC_API_KEY set (or logged in to Claude Code) would have some tests talk to
the real Claude, which costs money and makes results random, and a test that saves would write into saves/.
"""

import pytest

import dungeon.state as state_mod
import dungeon.tui.app as app_mod

ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "DUNGEON_BACKEND", "DUNGEON_MODEL",
       "DUNGEON_EFFORT", "DUNGEON_DEV", "DUNGEON_SAVES")


class _NoClaude:
    def __init__(self, *args, **kwargs):
        raise RuntimeError("Tests must not reach the real Claude: pass a fake client instead.")


@pytest.fixture(autouse=True)
def offline_and_scratch_saves(monkeypatch, tmp_path):
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
    try:
        import claude_agent_sdk
        monkeypatch.setattr(claude_agent_sdk, "ClaudeSDKClient", _NoClaude)
    except ImportError:
        pass
    import anthropic
    monkeypatch.setattr(anthropic, "Anthropic", _NoClaude)
    import dungeon.gm_cli as gm_cli

    def not_logged_in():  # (not logged in to Claude Code, unless a test says so)
        return False
    not_logged_in.real = getattr(gm_cli.cli_available, "real", gm_cli.cli_available)
    monkeypatch.setattr(gm_cli, "cli_available", not_logged_in)
    folder = tmp_path / "scratch-saves"
    monkeypatch.setattr(state_mod, "SAVE_DIR", folder)
    monkeypatch.setattr(app_mod, "SAVE_DIR", folder)

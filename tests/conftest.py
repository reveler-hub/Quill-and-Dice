"""Every test runs offline and away from your real saves.

Without this, a developer with ANTHROPIC_API_KEY or GEMINI_API_KEY set (or logged in to the Claude CLI, or signed in
to ChatGPT) would have some tests talk to the real Claude, Gemini or ChatGPT, which costs money and makes results
random, and a test that saves would write into saves/.
"""

import pytest

import quill.state as state_mod
import quill.tui.app as app_mod

ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "QUILL_BACKEND", "QUILL_MODEL",
       "QUILL_EFFORT", "QUILL_DEV", "QUILL_SAVES", "QUILL_UPDATE_URL", "QUILL_UPDATE_EVERY",
       "QUILL_LANGUAGE", "QUILL_LONG_CACHE", "GEMINI_API_KEY", "GOOGLE_API_KEY")


class _NoClaude:
    def __init__(self, *args, **kwargs):
        raise RuntimeError("Tests must not reach the real Claude: pass a fake client instead.")


@pytest.fixture(autouse=True)
def offline_and_scratch_saves(monkeypatch, tmp_path):
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("QUILL_UPDATE_CHECK", "0")  # (no update checks, unless a test turns them on)
    try:
        import claude_agent_sdk
        monkeypatch.setattr(claude_agent_sdk, "ClaudeSDKClient", _NoClaude)
    except ImportError:
        pass
    import anthropic
    monkeypatch.setattr(_NoClaude, "real", anthropic.Anthropic, raising=False)  # (for a pretend Claude server)
    monkeypatch.setattr(anthropic, "Anthropic", _NoClaude)
    from quill import gm_cli

    def not_logged_in():  # (not logged in to the Claude CLI, unless a test says so)
        return False
    not_logged_in.real = getattr(gm_cli.cli_available, "real", gm_cli.cli_available)
    monkeypatch.setattr(gm_cli, "cli_available", not_logged_in)
    from quill import gm_gemini

    def no_gemini(*args, **kwargs):
        raise RuntimeError("Tests must not reach the real Gemini: pass a fake post instead.")
    monkeypatch.setattr(gm_gemini, "_post", no_gemini)
    from quill import gm_local

    def no_local(*args, **kwargs):
        raise RuntimeError("Tests must not reach a real local model: pass a fake post instead.")
    monkeypatch.setattr(gm_local, "_request", no_local)
    from quill import chatgpt_login, gm_chatgpt

    def no_openai(*args, **kwargs):
        raise RuntimeError("Tests must not reach the real OpenAI or open a browser: pass fakes instead.")
    for module, name in ((gm_chatgpt, "_open"), (chatgpt_login, "_form"), (chatgpt_login, "_discovery")):
        monkeypatch.setattr(module, name, no_openai)
    monkeypatch.setattr(chatgpt_login.webbrowser, "open", no_openai)
    from quill import updates

    def no_updating(*args, **kwargs):
        raise RuntimeError("Tests must not really update or restart the game: replace updates._run/_restart.")
    monkeypatch.setattr(updates, "_run", no_updating)
    monkeypatch.setattr(updates, "_restart", no_updating)
    monkeypatch.setattr(updates, "_hand_over", no_updating)
    from quill import settings
    monkeypatch.setattr(settings, "FILE", tmp_path / "settings.toml")  # (never the player's own settings file)
    settings.reload()
    folder = tmp_path / "scratch-saves"
    monkeypatch.setattr(state_mod, "SAVE_DIR", folder)
    monkeypatch.setattr(app_mod, "SAVE_DIR", folder)
    from quill import stories
    monkeypatch.setattr(stories, "FOLDER", tmp_path / "stories")  # (never the player's own stories folder)
    # (made without the example story, so a new game goes straight to the heroes: tests that want it set it back)
    monkeypatch.setattr(stories, "EXAMPLES", tmp_path / "no-example-stories")
    old = tmp_path / "old-saves"  # (where saves used to be kept: never the real one in a test)
    monkeypatch.setattr(state_mod, "OLD_SAVE_DIR", old)
    monkeypatch.setattr(app_mod, "OLD_SAVE_DIR", old)

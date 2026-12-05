"""The download, opened from the Mac's Finder, searches only a few system folders for programs: the game still
finds the Claude CLI where its installer puts it."""

import os
from pathlib import Path

from quill import gm_cli


def test_claude_is_found_in_its_install_folder_even_when_not_on_the_path(tmp_path, monkeypatch):
    monkeypatch.setattr(gm_cli.shutil, "which", lambda name: None)  # (as from Finder: ~/.local/bin isn't searched)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    claude = tmp_path / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude")
    elsewhere = gm_cli._find_claude()
    assert elsewhere is None or not elsewhere.startswith(str(tmp_path))  # (not there yet)
    claude.parent.mkdir(parents=True)
    claude.write_text("")
    assert gm_cli._find_claude() == str(claude)
    assert gm_cli._cli_path() == str(claude) and gm_cli.claude_installed()


def test_claude_on_the_path_comes_first(tmp_path, monkeypatch):
    monkeypatch.setattr(gm_cli.shutil, "which", lambda name: "/somewhere/on/path/claude")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert gm_cli._find_claude() == "/somewhere/on/path/claude"

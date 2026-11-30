"""Saves live in the player's own data folder, and saves from the old folder (next to the code) move there once."""

import pytest

import quill.state as state_mod
from quill.character import premade
from quill.state import GameState, move_old_saves
from quill.tui.app import DungeonApp, moved_note
from tests.test_tui import check, run


@pytest.fixture
def folders(tmp_path, monkeypatch):
    old, new = tmp_path / "project" / "saves", tmp_path / "data" / "saves"
    old.mkdir(parents=True)
    monkeypatch.setattr(state_mod, "OLD_SAVE_DIR", old)
    monkeypatch.setattr(state_mod, "SAVE_DIR", new)
    return old, new


def test_old_saves_move_over_once_and_nothing_is_overwritten(folders):
    old, new = folders
    for name, text in (("thalia.json", "thalia"), ("pip.json", "old pip"), ("pip.json.corrupt", "?"),
                       (".update-check", "{}")):
        (old / name).write_text(text)
    new.mkdir(parents=True)
    (new / "pip.json").write_text("new pip")  # a save with the same name is already there
    moved, left = move_old_saves()
    assert sorted(moved) == [".update-check", "pip.json.corrupt", "thalia.json"] and left == ["pip.json"]
    assert (new / "thalia.json").read_text() == "thalia" and not (old / "thalia.json").exists()
    assert (new / "pip.json").read_text() == "new pip" and (old / "pip.json").read_text() == "old pip"
    assert old.is_dir()  # (still holds the one it couldn't move)
    (old / "pip.json").unlink()
    assert move_old_saves() == ([], []) and not old.exists()  # nothing left: the empty old folder goes


def test_moving_is_skipped_for_a_chosen_folder_or_when_there_is_nothing_to_move(folders, monkeypatch):
    old, new = folders
    (old / "thalia.json").write_text("thalia")
    monkeypatch.setenv("QUILL_SAVES", str(new))  # the player picked a folder: leave the old one alone
    assert move_old_saves() == ([], []) and (old / "thalia.json").exists()
    monkeypatch.delenv("QUILL_SAVES")
    monkeypatch.setattr(state_mod, "SAVE_DIR", old)  # (the same folder: nothing to do)
    assert move_old_saves() == ([], []) and (old / "thalia.json").exists()
    (old / "thalia.json").unlink()
    old.rmdir()
    assert move_old_saves() == ([], [])  # no old folder at all


def test_moved_saves_load_and_the_player_is_told_where_they_went(folders, monkeypatch):
    import quill.tui.app as app_mod
    old, new = folders
    monkeypatch.setattr(app_mod, "SAVE_DIR", new)
    monkeypatch.setattr(app_mod, "OLD_SAVE_DIR", old)
    monkeypatch.setattr(state_mod, "SAVE_DIR", old)
    GameState(premade("wizard"), location="Tower").save()  # a save made by an older version, in the old folder
    monkeypatch.setattr(state_mod, "SAVE_DIR", new)
    moved = move_old_saves()
    assert moved == (["mira-thistlewick.json"], [])
    told = []
    app = DungeonApp(saves_moved=moved)
    monkeypatch.setattr(app, "notify", lambda text, **k: told.append(text))
    run(app, [check(lambda a: told.append(a.state.character.name))])
    assert any(str(new) in t and "now live in" in t for t in told) and "Mira Thistlewick" in told
    assert moved_note([], []) is None
    assert "same name" in moved_note([], ["pip.json"])

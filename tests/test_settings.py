"""The settings file: written once with everything explained, read safely (a mistake never stops the game), and
each setting reaching the part of the game it changes. QUILL_ environment variables still win, for one run."""

import os
import subprocess
import sys
from pathlib import Path

from quill import commands, settings, updates
from quill.character import premade
from quill.dice import Dice
from quill.gm import GameMaster, make_game_master, system_prompt
from quill.state import GameState
from quill.tui.app import DungeonApp
from tests.test_tui import check, run


def use(text):
    """Write the settings file (conftest points it at a scratch folder) and read it again."""
    settings.FILE.write_text(text, encoding="utf-8")
    settings.reload()


def test_the_first_file_explains_everything_and_changes_nothing():
    assert settings.write_default() and settings.FILE.exists()
    text = settings.FILE.read_text()
    for name in settings.SETTINGS:
        assert f"# {name} = " in text, name  # each one there, switched off
    assert settings.read(settings.FILE) == ({}, [])  # (all behind a #: every setting is its default)
    settings.FILE.write_text('model = "my own choice"\n')
    assert not settings.write_default() and settings.FILE.read_text() == 'model = "my own choice"\n'  # never over it


def test_each_setting_can_be_switched_on_by_deleting_its_hash():
    settings.write_default()
    text = settings.FILE.read_text()
    for name, s in settings.SETTINGS.items():
        line = next(x for x in text.splitlines() if x.startswith(f"# {name} = "))
        use(text.replace(line, line[2:]))
        assert settings.problems() == [], name
        assert settings.get(name) == (s.example if s.kind is bool else str(s.example).lower() if s.allowed
                                      else s.example), name


def test_mistakes_are_named_and_never_stop_the_game(monkeypatch):
    monkeypatch.delenv("QUILL_UPDATE_CHECK")  # (conftest's: here the file decides)
    use('model = "claude-sonnet-5-5"\neffort = "loud"\ndev = "yes"\nmodle = "x"\nupdate_check = 0\n')
    assert settings.get("model") == "claude-sonnet-5-5"  # (the good one still counts)
    assert settings.get("effort") is None and settings.get("dev") is None and settings.get("update_check") is None
    found = " ".join(settings.problems())
    assert '"low" or "medium"' in found and "true or false" in found and '"modle"' in found
    use('model = "claude-sonnet-5-5\n')  # a missing quote: the file can't be read at all
    assert settings.get("model") is None and "has a mistake" in settings.problems()[0]
    assert "line 1" in settings.problems()[0]
    settings.FILE.write_bytes(b"\xff\xfe not text")
    settings.reload()
    assert settings.get("model") is None and "Couldn't read" in settings.problems()[0]


def test_an_environment_variable_wins_for_one_run(monkeypatch):
    use('language = "French"\nupdate_check = true\n')
    assert settings.get("language") == "French" and settings.source("language") == "file"
    monkeypatch.setenv("QUILL_LANGUAGE", "Spanish")
    assert settings.get("language") == "Spanish" and settings.source("language") == "env"
    monkeypatch.setenv("QUILL_UPDATE_CHECK", "0")  # (conftest's: no update checks in tests)
    assert settings.get("update_check") is False
    monkeypatch.setenv("QUILL_UPDATE_CHECK", "1")
    assert settings.get("update_check") is True
    monkeypatch.setenv("QUILL_EFFORT", "loud")  # (not a choice it takes: the file's, or the default)
    assert settings.get("effort") is None
    assert settings.source("model") == "default"


def test_settings_reach_the_gm(monkeypatch):
    use('model = "claude-sonnet-5-5"\neffort = "high"\nlanguage = "Portuguese"\nbackend = "api"\n')
    gm = GameMaster(GameState(premade()), Dice(), client=object())
    assert gm.model == "claude-sonnet-5-5" and gm.effort == "high"
    assert "The player chose Portuguese" in system_prompt()
    monkeypatch.setattr("anthropic.Anthropic", lambda: object())  # (a stand-in: no real client in tests)
    assert make_game_master(GameState(premade()), Dice()).backend == "api"  # (api even without a key: offline)
    from quill.gm_cli import CLIGameMaster
    use('model = "claude-haiku-5-5"\nbackend = "cli"\n')
    cli = CLIGameMaster(GameState(premade()), Dice())
    assert cli.model == "claude-haiku-5-5" and make_game_master(GameState(premade()), Dice()).backend == "cli"


def test_settings_reach_updates_and_the_developer_command(monkeypatch):
    monkeypatch.delenv("QUILL_UPDATE_CHECK")  # (conftest turns checks off; here the file decides)
    use("update_check = false\n")
    assert not updates.enabled()
    use("")
    assert updates.enabled()  # (the default: on)
    state = GameState(premade(), location="Road")
    assert "dev = true in the settings file" in commands.handle(state, Dice(), "/gm grant_xp {}").events[0].text
    use("dev = true\n")
    assert "dev = true" not in commands.handle(state, Dice(), '/gm grant_xp {"amount": 10}').events[0].text


def test_the_saves_setting_picks_the_folder_and_old_saves_stay_put(tmp_path):
    config = tmp_path / "config"
    (config / "quill-and-dice").mkdir(parents=True)
    (config / "quill-and-dice" / "settings.toml").write_text(f'saves = "{(tmp_path / "my saves").as_posix()}"\n')
    env = {k: v for k, v in os.environ.items() if not k.startswith("QUILL_")}
    env.update(PYTHONPATH=str(Path(__file__).resolve().parent.parent), XDG_CONFIG_HOME=str(config))
    code = "import quill.state as s; print(s.SAVE_DIR); print(s.move_old_saves())"
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, text=True,
                         check=True).stdout.splitlines()
    if sys.platform.startswith("linux"):  # (XDG_CONFIG_HOME is where Linux keeps settings)
        assert Path(out[0]) == tmp_path / "my saves"
        assert out[1] == "([], [])"  # a chosen folder: nothing is moved into it


def test_slash_settings_shows_the_file_each_value_and_any_mistake(monkeypatch):
    use('model = "claude-sonnet-5-5"\neffort = "loud"\n')
    monkeypatch.setenv("QUILL_LANGUAGE", "Spanish")
    text = "\n".join(e.text for e in commands.handle(GameState(premade()), Dice(), "/settings").events)
    assert str(settings.FILE) in text and "claude-sonnet-5-5" in text and "set in the file" in text
    assert "QUILL_LANGUAGE, this run only" in text and "update_check" in text and "the default" in text
    assert "effort in the settings file was left at its default" in text


def test_the_game_says_where_settings_are_and_what_was_wrong(monkeypatch):
    use("effort = 5\n")
    told = []
    app = DungeonApp(state=GameState(premade(), location="Road"), settings_made=True)
    monkeypatch.setattr(app, "notify", lambda text, **k: told.append(text))
    run(app, [check(lambda a: None)])
    assert any("effort in the settings file" in t for t in told)
    assert any(str(settings.FILE) in t and "/settings" in t for t in told)

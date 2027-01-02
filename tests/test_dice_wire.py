"""The "wireframe" look for the dice in the story (settings: dice_look)."""

import random

import pytest

from quill.dice import Dice
from quill.tui import dice_wire
from quill.tui.app import DungeonApp
from tests.test_die import saves, shown_die, waiting  # noqa: F401 (saves: the fixture)
from tests.test_tui import check, keys, run


def plain(lines):
    return [line.plain for line in lines]


@pytest.mark.parametrize("sides", [4, 6, 8, 10, 12, 20, 100, 3])
def test_every_kind_of_die_has_a_shape_and_shows_its_number(sides):
    lines = plain(dice_wire.die(sides if sides < 100 else 73, sides))
    assert len(lines) == dice_wire.HEIGHT and len({len(s) for s in lines}) == 1  # (a block, every row as wide)
    assert len(lines[0]) == dice_wire.width(sides)
    drawn = "".join(lines)
    assert any("\u2800" < ch <= "\u28ff" for ch in drawn)  # (its edges, in braille dots)
    assert "".join(dice_wire.big(sides if sides < 100 else 73)[1]).strip() in lines[dice_wire.HEIGHT // 2]


def test_a_landed_die_looks_the_same_every_time_and_a_rolling_one_tumbles():
    landed = plain(dice_wire.die(7, 8))
    assert plain(dice_wire.die(7, 8)) == landed
    assert plain(dice_wire.die(7, 8, progress=1.0, seed=3.0)) == landed  # (it ends where it lands)
    frames = {tuple(plain(dice_wire.die(7, 8, progress=p, seed=3.0, number=False))) for p in (0.1, 0.3, 0.5)}
    assert len(frames) == 3  # (it turns as the roll goes on)
    assert plain(dice_wire.die(7, 8, progress=0.3, seed=3.0)) != plain(dice_wire.die(7, 8, progress=0.3, seed=4.0))


def test_several_dice_sit_side_by_side_as_many_as_fit():
    rolled = [(8, 5), (6, 2), (6, 6)]
    wide = dice_wire.dice(rolled, most=60).plain.split("\n")
    assert len(wide) == dice_wire.HEIGHT  # (one row of three)
    narrow = dice_wire.dice(rolled, most=30).plain.split("\n")
    assert len(narrow) == 2 * dice_wire.HEIGHT and max(len(s) for s in narrow) <= 30
    tumbling = dice_wire.dice(rolled, progress=0.3, seed=1.0, most=60).plain
    assert "┌" not in tumbling and "╶" not in tumbling  # (no numbers while they tumble: just the shapes)


def test_the_story_shows_wireframe_dice_with_the_setting(saves, monkeypatch):  # noqa: F811
    monkeypatch.setenv("QUILL_DICE_LOOK", "wireframe")
    waiting()
    app, seen = DungeonApp(dice=Dice(random.Random(5))), []
    run(app, [check(lambda a: seen.append(shown_die(a))), keys("ctrl+r"), lambda app, pilot: pilot.pause(1.6),
              check(lambda a: seen.append(shown_die(a)))])
    before, after = seen
    assert "press Ctrl+R to roll" in before and any("\u2800" < ch <= "\u28ff" for ch in before)
    face = int(app.state.log[-1]["text"].split("1d20 [")[1].split("]")[0])
    assert after.startswith(f"{face:>2}") and any("\u2800" < ch <= "\u28ff" for ch in after)

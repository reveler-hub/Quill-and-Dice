"""How the die in the story looks: a ring of dots, one for each side of the die (a d20 has twenty), around a big
number in Textual's 3x3 font. A number is 3 cells wide (one digit) or 7 (two, with a gap), and the ring's middle
column is in the very middle, so the number always sits exactly centred. While it rolls, the die flips like a
coin (thin as it turns edge-on) and its dots travel round."""
from __future__ import annotations

import math

from textual.renderables.digits import DIGITS, DIGITS3X3

HEIGHT = 5  # rows
WIDE = 8  # how far the ring reaches either side of the middle, in cells
WIDTH = 2 * WIDE + 3  # (a cell spare on each side)


def big(face: int | str | None) -> list[str]:
    """The number (or "-" for none) as three rows of the 3x3 font; None is a big "?"."""
    if face is None:
        return ["╭─╮", " ╭╯", " · "]
    out = ["", "", ""]
    for i, ch in enumerate(str(face)):
        at = DIGITS.index(ch) * 3
        for r in range(3):
            out[r] += (" " if i else "") + DIGITS3X3[at + r].ljust(3)
    return out


def even(v: float) -> int:
    """Rounded the same way either side of the middle (round() sends 2.5 to 2 but 3.5 to 4, which would make the
    ring lopsided)."""
    return int(math.copysign(math.floor(abs(v) + 0.5 + 1e-9), v))


def ring(face: int | str | None, sides: int = 20, turn: float = 0.0, squash: float = 1.0) -> list[str]:
    """The die as five lines of text. turn: how far round the dots have gone (1 is once round); squash: how wide
    it looks as it flips (1 face-on, 0 edge-on). The number only shows while the die is nearly face-on."""
    c, mid = WIDTH // 2, HEIGHT // 2
    grid = [[" "] * WIDTH for _ in range(HEIGHT)]
    taken: set[tuple[int, int]] = set()
    for i in range(sides):
        a = 2 * math.pi * (i / sides + turn) - math.pi / 2  # (the first dot at the top)
        col, row = c + even(WIDE * squash * math.cos(a)), mid + even(2 * math.sin(a))
        for step in (0, 1, -1, 2, -2):  # (two dots on one cell: move one along, clear of the number)
            spot = col + step
            if (row, spot) not in taken and 0 <= spot < WIDTH and (abs(row - mid) == 2 or abs(spot - c) > 3):
                col = spot
                break
        taken.add((row, col))
        grid[row][col] = "*"
    if squash > 0.75:
        number = big(face)
        for r, line in enumerate(number):
            start = c - len(line) // 2
            for k, ch in enumerate(line):
                if ch != " ":
                    grid[mid - 1 + r][start + k] = ch
    return ["".join(g) for g in grid]


def flip(progress: float, half_turns: int = 7) -> tuple[float, float, int]:
    """Where a flip is, from 0 (just pressed) to 1 (landed): (squash, turn, which half-turn it's on). It starts
    fast and slows to a stop face-on, with the dots back where they began."""
    e = 1 - (1 - min(1.0, max(0.0, progress))) ** 3
    angle = e * half_turns * math.pi
    return abs(math.cos(angle)), 2 * e, int(angle / math.pi + 0.5)

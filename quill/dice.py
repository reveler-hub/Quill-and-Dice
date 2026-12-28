"""Dice rolling. Every roll in the game happens here, on your computer."""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_DICE = 100
MAX_SIDES = 1000
MAX_LENGTH = 100  # characters in one dice expression

_EXPR = re.compile(r"[+-]?(?:\d*d\d+|\d+)(?:[+-](?:\d*d\d+|\d+))*")
_TERM = re.compile(r"([+-]?)(\d*d\d+|\d+)")


class DiceError(ValueError):
    pass


def signed(n: int) -> str:
    """Format a modifier: 3 -> '+3', -1 -> '-1', 0 -> '+0'."""
    return f"+{n}" if n >= 0 else str(n)


def parse(expr: str) -> tuple[list[tuple[int, int, int]], int]:
    """Parse '2d6+1d4-1' into ([(sign, count, sides), ...], flat_modifier)."""
    s = expr.replace(" ", "").lower()
    if len(s) > MAX_LENGTH or any(len(n) > 6 for n in re.findall(r"\d+", s)):
        raise DiceError(f"'{expr[:40]}' is too big to roll. Try something like 1d20+5 or 8d6.")
    if not s or not _EXPR.fullmatch(s):
        raise DiceError(f"Can't read the dice '{expr}'. Try something like 1d20+5 or 2d6.")
    groups: list[tuple[int, int, int]] = []
    mod = 0
    for sign, term in _TERM.findall(s):
        sg = -1 if sign == "-" else 1
        if "d" in term:
            count_s, sides_s = term.split("d")
            count = int(count_s) if count_s else 1
            sides = int(sides_s)
            if not 1 <= count <= MAX_DICE or not 2 <= sides <= MAX_SIDES:
                raise DiceError(f"'{term}' is out of range (1-{MAX_DICE} dice, 2-{MAX_SIDES} sides).")
            groups.append((sg, count, sides))
        else:
            mod += sg * int(term)
    return groups, mod


def highest(expr: str) -> int:
    """The highest an expression can roll: '2d6+3' -> 15."""
    groups, mod = parse(expr)
    return sum(sg * n * sides if sg > 0 else -n for sg, n, sides in groups) + mod


def has_minus(expr: str) -> bool:
    """Whether anything is taken away: '2d6-1' or '1d1000-495'."""
    groups, mod = parse(expr)
    return mod < 0 or any(sg < 0 for sg, _, _ in groups)


def average(expr: str) -> float:
    """The average roll of an expression: '2d6+3' -> 10.0."""
    groups, mod = parse(expr)
    return sum(sg * n * (sides + 1) / 2 for sg, n, sides in groups) + mod


@dataclass
class DieGroup:
    sign: int
    sides: int
    kept: list[int]
    dropped: list[int] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.sign * sum(self.kept)


@dataclass
class Roll:
    expr: str
    groups: list[DieGroup]
    modifier: int
    advantage: int = 0  # +1 advantage, -1 disadvantage, 0 normal

    @property
    def total(self) -> int:
        return sum(g.total for g in self.groups) + self.modifier

    @property
    def natural(self) -> int | None:
        """The d20 face that counted, if this was a single-d20 roll."""
        d20s = [g for g in self.groups if g.sides == 20]
        if len(d20s) == 1 and len(d20s[0].kept) == 1:
            return d20s[0].kept[0]
        return None

    def detail(self) -> str:
        """Plain-text breakdown, e.g. '1d20 [14] (dropped 8) +5 = 19'."""
        parts = []
        for i, g in enumerate(self.groups):
            prefix = "" if i == 0 and g.sign > 0 else ("- " if g.sign < 0 else "+ ")
            body = f"{prefix}{len(g.kept)}d{g.sides} [{', '.join(map(str, g.kept))}]"
            if g.dropped:
                body += f" (dropped {', '.join(map(str, g.dropped))})"
            parts.append(body)
        if self.modifier or not parts:
            parts.append(signed(self.modifier) if parts else str(self.modifier))
        tag = {1: " (advantage)", -1: " (disadvantage)"}.get(self.advantage, "")
        return f"{' '.join(parts)}{tag} = {self.total}"


# Called before every roll with the dice it's about to roll and the expression ([sides of each die], "2d6+3"):
# the player's own rolls wait there for them to roll (Ctrl+R; quill.actions sets it). It returns what to call with
# the Roll once it's rolled (for the die on screen to land on it), or None.
WATCH: list[Callable[[list[int], str], Callable[[Roll], None] | None] | None] = [None]


class Dice:
    """Roller with an injectable RNG so tests can be deterministic."""

    def __init__(self, rng: random.Random | None = None):
        self.rng = rng or random.Random()
        self.tape: list | None = None  # while set, every face rolled is noted here as [sides, face]

    def die(self, sides: int) -> int:
        face = self.rng.randint(1, sides)
        if self.tape is not None:
            self.tape.append([sides, face])
        return face

    def roll(self, expr: str, advantage: int = 0, crit: bool = False, floor: int = 0) -> Roll:
        """Roll an expression. `advantage` applies to a lone d20; `crit` doubles the dice.

        floor: treat damage dice below this as this (Great Weapon Fighting counts 1s and 2s as 3s).
        """
        groups, mod = parse(expr)
        watch = WATCH[0]
        landed = watch([sides for _, count, sides in groups for _ in range(count * 2 if crit else count)], expr) \
            if watch and groups else None
        out: list[DieGroup] = []
        used_adv = False
        for sign, count, sides in groups:
            if sides == 20 and count == 1 and advantage and not used_adv:
                a, b = self.die(20), self.die(20)
                hi, lo = max(a, b), min(a, b)
                kept, dropped = ([hi], [lo]) if advantage > 0 else ([lo], [hi])
                out.append(DieGroup(sign, 20, kept, dropped))
                used_adv = True
            else:
                n = count * 2 if crit else count
                faces = [self.die(sides) for _ in range(n)]
                if floor and sides != 20:
                    faces = [max(f, floor) for f in faces]
                out.append(DieGroup(sign, sides, faces))
        rolled = Roll(expr, out, mod, advantage if used_adv else 0)
        if landed:
            landed(rolled)
        return rolled

"""How the dice in the story look: each die drawn in braille dots as its real shape (a d4's pyramid, a d6's cube,
a d8, a d10, a d12 and a d20), its near edges bright and its far ones dim. It tumbles in 3D as it rolls and slows
to a stop with one face towards you, where the number shows in Textual's big 3x3 font. How it lands depends only
on the kind of die and where it is in the roll, so a landed die looks the same every time it's drawn (and in a
loaded game)."""
from __future__ import annotations

import math
import random

from rich.style import Style
from rich.text import Text
from textual.renderables.digits import DIGITS, DIGITS3X3

HEIGHT = 9  # rows
ROW_MOST = 48  # cells: dice side by side up to this wide, then the rest on the next row
FAR = "#2a2e45"  # the colour of the furthest edges
SIZE = {4: 0.9, 6: 0.72, 8: 0.78, 10: 0.86, 12: 0.9, 20: 1.0}  # (smaller dice, smaller)
PHI = (1 + 5 ** 0.5) / 2


# ── The solids: corners, and faces as rings of corners, scaled to fit a ball of radius 1 ──────────────────────

def _norm(v):
    n = math.sqrt(sum(a * a for a in v)) or 1.0
    return tuple(a / n for a in v)


def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _ico():
    v = [(-1, PHI, 0), (1, PHI, 0), (-1, -PHI, 0), (1, -PHI, 0), (0, -1, PHI), (0, 1, PHI), (0, -1, -PHI),
         (0, 1, -PHI), (PHI, 0, -1), (PHI, 0, 1), (-PHI, 0, -1), (-PHI, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
         (8, 6, 7), (9, 8, 1)]
    return v, f


def _dodeca():
    """A dodecahedron's 12 pentagons: the 5 corners nearest each of an icosahedron's corners, in order round it."""
    g = 1 / PHI
    v = ([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
         + [(0, a * g, b * PHI) for a in (-1, 1) for b in (-1, 1)]
         + [(a * g, b * PHI, 0) for a in (-1, 1) for b in (-1, 1)]
         + [(a * PHI, 0, b * g) for a in (-1, 1) for b in (-1, 1)])
    faces = []
    for n in _ico()[0]:
        n = _norm(n)
        near = sorted(range(20), key=lambda i: -_dot(_norm(v[i]), n))[:5]
        u = _norm(_cross(n, (0.3, 0.5, 0.7)))
        w = _cross(n, u)
        near.sort(key=lambda i: math.atan2(_dot(v[i], w), _dot(v[i], u)))
        faces.append(tuple(near))
    return v, faces


def _d10():
    """Two points, and a zigzag ring of ten corners between them: ten kite-shaped faces."""
    ring = [(math.cos(k * math.pi / 5), 0.11 if k % 2 == 0 else -0.11, math.sin(k * math.pi / 5)) for k in range(10)]
    v = [(0, 1.0, 0), (0, -1.0, 0)] + ring
    faces = []
    for k in range(0, 10, 2):
        faces.append((0, 2 + k, 2 + (k + 1) % 10, 2 + (k + 2) % 10))
        faces.append((1, 2 + (k + 1) % 10, 2 + (k + 2) % 10, 2 + (k + 3) % 10))
    return v, faces


def _fit(verts, faces):
    r = max(math.sqrt(_dot(v, v)) for v in verts)
    return [tuple(a / r for a in v) for v in verts], faces


SOLIDS = {
    4: _fit([(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)], [(0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)]),
    6: _fit([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)],
            [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]),
    8: _fit([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)],
            [(a, b, c) for a in (0, 1) for b in (2, 3) for c in (4, 5)]),
    10: _fit(*_d10()), 12: _fit(*_dodeca()), 20: _fit(*_ico()),
}
EDGES = {k: sorted({tuple(sorted((f[i], f[(i + 1) % len(f)]))) for f in fs for i in range(len(f))})
         for k, (_, fs) in SOLIDS.items()}


def shape(sides: int) -> int:
    """The solid a kind of die is drawn as: its own, a d10's for a d100, otherwise the nearest there is."""
    if sides in SOLIDS:
        return sides
    if sides == 100:
        return 10
    return min(SOLIDS, key=lambda k: (abs(k - sides), k))


# ── Turning them ───────────────────────────────────────────────────────────────────────────────────────────

def _turn(axis, a):
    x, y, z = _norm(axis)
    c, s, t = math.cos(a), math.sin(a), 1 - math.cos(a)
    return ((t * x * x + c, t * x * y - s * z, t * x * z + s * y),
            (t * x * y + s * z, t * y * y + c, t * y * z - s * x),
            (t * x * z - s * y, t * y * z + s * x, t * z * z + c))


def _times(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _apply(m, v):
    return tuple(_dot(m[i], v) for i in range(3))


def _face_up(n):
    """The turn that points this face's outward direction straight at you."""
    n = _norm(n)
    axis = _cross(n, (0, 0, 1))
    if _dot(axis, axis) < 1e-12:
        return _turn((1, 0, 0), 0 if n[2] > 0 else math.pi)
    return _turn(axis, math.acos(max(-1.0, min(1.0, n[2]))))


def _rest(sides: int, which: int):
    """How a die lands: one face towards you with a little twist, the same for the same kind and place in a roll."""
    verts, faces = SOLIDS[sides]
    pick = random.Random(sides * 101 + which)
    f = faces[pick.randrange(len(faces))]
    middle = tuple(sum(verts[i][k] for i in f) / len(f) for k in range(3))
    tilt = _times(_turn((1, 0, 0), -0.38), _turn((0, 1, 0), 0.42))  # (tipped a little, so it looks solid)
    return _times(tilt, _times(_turn((0, 0, 1), pick.uniform(-0.25, 0.25)), _face_up(middle)))


def _ease(p: float) -> float:
    return 1 - (1 - min(1.0, max(0.0, p))) ** 3  # (fast at first, slowing to a stop)


def turned(sides: int, which: int = 0, progress: float | None = None, seed: float = 0.0):
    """Where a die is turned to: landed (progress None or 1), or tumbling towards that as the roll goes on; seed
    (the roll's start) gives each roll its own tumble."""
    rest = _rest(sides, which)
    if progress is None or progress >= 1:
        return rest
    pick = random.Random(f"{seed}:{which}")
    axis = (pick.uniform(-1, 1), pick.uniform(-1, 1), pick.uniform(-0.3, 0.3))
    spins = pick.uniform(3.5, 5) * math.pi
    return _times(_turn(axis, (1 - _ease(progress)) * spins), rest)


# ── Drawing ────────────────────────────────────────────────────────────────────────────────────────────────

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


def half_turn(progress: float, half_turns: int = 7) -> int:
    """Which half-turn a roll is on, from 0 (just pressed) to 1 (landed), fast at first and slowing: the number
    the die shows while it rolls changes on each one."""
    return int(_ease(progress) * half_turns + 0.5)


_DOTS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))  # (a braille cell's dots, by row and column)


def _mix(a: str, b: str, t: float) -> str:
    t = min(1.0, max(0.0, t))
    x, y = (int(a[i:i + 2], 16) for i in (1, 3, 5)), (int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(p + (q - p) * t):02x}" for p, q in zip(x, y))


def width(sides: int) -> int:
    """How many cells wide a die of this kind is drawn."""
    return max(9, round(HEIGHT * 2 * SIZE[shape(sides)]) + 1)


def die(face: int | str | None, sides: int = 20, colour: str = "#c0caf5", which: int = 0,
        progress: float | None = None, seed: float = 0.0, number: bool = True) -> list[Text]:
    """One die as HEIGHT lines: its shape turned as the roll has got to, and its number (None is a big "?") in
    the middle, with the cells under it cleared so it reads. number False: just the shape, while it tumbles."""
    kind = shape(sides)
    w = width(sides)
    pw, ph = w * 2, HEIGHT * 4
    size = min(pw, ph) / 2 * SIZE[kind] - 0.5
    cx, cy = pw / 2, ph / 2
    verts = SOLIDS[kind][0]
    m = turned(kind, which, progress, seed)
    pts = [_apply(m, v) for v in verts]
    dots: dict[tuple[int, int], float] = {}  # (x, y) -> how near (the nearest edge wins the cell's colour)
    for a, b in EDGES[kind]:
        (x0, y0, z0), (x1, y1, z1) = pts[a], pts[b]
        x0, y0, x1, y1 = cx + x0 * size, cy - y0 * size, cx + x1 * size, cy - y1 * size
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 1.5) + 1
        for i in range(steps + 1):
            t = i / steps
            spot = (int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t))
            z = z0 + (z1 - z0) * t
            if 0 <= spot[0] < pw and 0 <= spot[1] < ph and z > dots.get(spot, -9):
                dots[spot] = z
    text: dict[tuple[int, int], str] = {}
    if number:
        lines = big(face)
        nw = max(len(s) for s in lines)
        left, top = (w - nw) // 2, (HEIGHT - 3) // 2
        for r, s in enumerate(lines):  # (just the number's own cells cleared: the die's edges show right up
            for k, ch in enumerate(s.ljust(nw)):  # to it, so even a small d4 keeps its shape)
                text[(left + k, top + r)] = ch
    out = []
    for row in range(HEIGHT):
        line = Text()
        for col in range(w):
            if (col, row) in text:
                ch = text[(col, row)]
                line.append(ch, Style(color=colour, bold=True) if ch != " " else None)
                continue
            bits, near = 0, None
            for dy in range(4):
                for dx in range(2):
                    z = dots.get((col * 2 + dx, row * 4 + dy))
                    if z is not None:
                        bits |= _DOTS[dy][dx]
                        near = z if near is None else max(near, z)
            if bits:
                line.append(chr(0x2800 + bits), Style(color=_mix(FAR, colour, (near + 1) / 2)))
            else:
                line.append(" ")
        out.append(line)
    return out


def dice(rolled: list[tuple[int, int | str | None]], colour: str = "#c0caf5", progress: float | None = None,
         seed: float = 0.0, most: int = ROW_MOST) -> Text:
    """Several dice side by side ([(sides, face or None), ...]), as many to a row as fit in most cells, as one
    Text. While they tumble (progress under 0.8) their numbers don't show."""
    number = progress is None or progress >= 0.8
    drawn = [die(face, sides, colour, i, progress, seed, number) for i, (sides, face) in enumerate(rolled)] \
        or [die(None, 20, colour)]
    rows: list[list[list[Text]]] = [[]]
    used = 0
    for d in drawn:
        if rows[-1] and used + len(d[0]) > most:
            rows.append([])
            used = 0
        rows[-1].append(d)
        used += len(d[0]) + 1
    out = Text()
    for n, group in enumerate(rows):
        for r in range(HEIGHT):
            if n or r:
                out.append("\n")
            for k, d in enumerate(group):
                if k:
                    out.append(" ")
                out.append_text(d[r])
    return out

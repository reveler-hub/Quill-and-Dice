"""Make a loaded save's values the types the game expects.

A save is plain JSON, so a hand edit (or a damaged file) can put text where a number belongs, or a number where
a list belongs. Each value is checked against its field's type: a list or dict keeps only the entries that fit,
and a value that doesn't fit at all is dropped, so the field takes its usual default. A required field (one with
no default, like the hero's name) that doesn't fit makes the whole save unreadable (ValueError).
"""

from __future__ import annotations

import dataclasses
import re

from .events import untagged

_BAD = object()
_SIMPLE = {"int": (int,), "float": (int, float), "str": (str,), "bool": (bool, int), "None": (type(None),),
           "Any": (object,), "object": (object,)}


def _split(text: str, sep: str) -> list[str]:
    """Split at sep, but not inside brackets: "dict[str, int] | None" -> ["dict[str, int]", "None"]."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        depth += ch == "["
        depth -= ch == "]"
        if ch == sep and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    parts.append(text[start:].strip())
    return parts


def _fit(kind: str, value):
    """The value made to fit the annotation `kind` (a list or dict keeps only the entries that fit), or _BAD."""
    for alt in _split(kind, "|"):
        name, _, args = alt.partition("[")
        args = _split(args[:-1], ",") if args else []
        if name in _SIMPLE:
            if isinstance(value, _SIMPLE[name]) and not (name in ("int", "float") and isinstance(value, bool)):
                return value
            if name == "int" and isinstance(value, str) and re.fullmatch(r"-?\d{1,9}", value.strip()):
                return int(value)  # a number typed in as text: "level": "5"
            if name == "int" and isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
                return int(value)
        elif name in ("list", "tuple"):
            if isinstance(value, list):
                if not args:
                    return value
                kept = [_fit(args[0], v) for v in value]
                return [v for v in kept if v is not _BAD]
        elif name == "dict":
            if isinstance(value, dict):
                if len(args) != 2:
                    return value
                kept = {k: _fit(args[1], v) for k, v in value.items() if isinstance(k, str)}
                return {k: v for k, v in kept.items() if v is not _BAD}
        elif isinstance(value, dict):  # a dataclass of its own (Item, DeathSaves...): its loader checks it
            return value
    return _BAD


def fit(cls, data) -> dict:
    """The entries of a saved dict that belong to the dataclass cls, each made to fit its field's type."""
    if not isinstance(data, dict):
        raise TypeError(f"{cls.__name__} should be a JSON object, not {type(data).__name__}")
    fields = {f.name: f for f in dataclasses.fields(cls)}
    out = {}
    for key, value in data.items():
        f = fields.get(key)
        if f is None:
            continue
        fitted = _fit(str(f.type), value)
        if fitted is not _BAD:
            out[key] = fitted
        elif f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING:
            raise ValueError(f"{cls.__name__}.{key} can't be {value!r}")
    return out


def fit_each(cls, items) -> list:
    """Each saved dict in a list made into a cls, leaving out any that can't be (a quest with no title...)."""
    out = []
    for item in items if isinstance(items, list) else []:
        try:
            out.append(cls(**fit(cls, item)))
        except (ValueError, TypeError):
            continue
    return out


# The app's own blocks in the player's turns, as the game writes them: the inside never has angle brackets.
_APP_BLOCK = re.compile(r"<(sheet|story|state|mechanics|player|recap)>\n[^<>]*\n</\1>", re.DOTALL)


def clean_history(history) -> list[dict]:
    """A saved conversation with the GM, as the game itself would have written it. In the player's turns, text
    that isn't one of the app's own blocks, and every tool result, has its angle brackets swapped, so a save
    passed around can't hold fake app output (a made-up <mechanics> granting gold). It's cut back to the last
    complete exchange before anything malformed (or a turn the app was closed during), so the API never
    refuses it: what's cut, the GM picks up again from the state and recap."""
    out, waiting, good = [], set(), 0
    for i, m in enumerate(history if isinstance(history, list) else []):
        content = m.get("content") if isinstance(m, dict) else None
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
        if (m.get("role") if isinstance(m, dict) else None) != ("user" if i % 2 == 0 else "assistant") \
                or not isinstance(blocks, list) or not blocks or not all(isinstance(b, dict) for b in blocks):
            break
        kept = [_clean_block(m["role"], b, waiting) for b in blocks]
        if m["role"] == "user" and None not in kept:
            kept = _in_order(kept)
        if None in kept or (m["role"] == "user" and waiting):
            break  # something the game never writes, or a tool call left without its result
        if m["role"] == "assistant":
            waiting = {b["id"] for b in kept if b.get("type") == "tool_use"}
        out.append({**m, "content": kept if not isinstance(content, str) else kept[0]["text"]})
        if m["role"] == "assistant" and not waiting:
            good = len(out)
    return out[:good]


_ORDER = {"recap": 0, "sheet": 1, "story": 2, "state": 3, "mechanics": 4, "player": 5}


def _in_order(blocks: list[dict]) -> list[dict]:
    """The game writes a player's turn as recap, sheet, story, state, mechanics, then their words, each at most once:
    an app block out of that order (a <mechanics> after the player's words) wasn't written by the game."""
    out, last = [], -1
    for b in blocks:
        tag = _APP_BLOCK.fullmatch(b["text"]) if b.get("type") == "text" else None
        rank = _ORDER[tag.group(1)] if tag else 5
        if tag and rank <= last:
            b = {**b, "text": untagged(b["text"])}
        last = max(last, rank)
        out.append(b)
    return out


def _clean_block(role: str, b: dict, waiting: set) -> dict | None:
    kind = b.get("type")
    if role == "user" and kind == "text" and isinstance(b.get("text"), str):
        text = b["text"]
        return {**b, "text": text if _APP_BLOCK.fullmatch(text) or not re.search("[<>]", text) else untagged(text)}
    if role == "user" and kind == "tool_result" and b.get("tool_use_id") in waiting \
            and isinstance(b.get("content"), str):
        waiting.discard(b["tool_use_id"])
        return {**b, "content": untagged(b["content"])}
    if role == "assistant" and (kind in ("text", "thinking", "redacted_thinking")
                                or (kind == "tool_use" and isinstance(b.get("id"), str))):
        return b
    return None

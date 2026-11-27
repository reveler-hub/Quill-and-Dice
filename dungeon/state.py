"""The whole saved game, plus the compact summary sent to the GM."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .character import Character
from .encounter import Encounter

SAVE_DIR = Path("saves")
LOG_LIMIT = 300


@dataclass
class Quest:
    title: str
    status: str = "active"  # active | completed | failed
    notes: list[str] = field(default_factory=list)


@dataclass
class GameState:
    character: Character
    encounter: Encounter | None = None
    quests: list[Quest] = field(default_factory=list)
    location: str = "Unknown"
    day: int = 1
    minutes: int = 8 * 60  # time of day, minutes after midnight
    pending_roll: dict | None = None  # a check/save the GM asked for
    log: list[dict] = field(default_factory=list)  # story entries for the TUI
    gm_history: list[dict] = field(default_factory=list)  # the conversation with Claude
    story_summary: str = ""  # recap of older story, once the history is compacted
    gm_usage: dict = field(default_factory=dict)  # token totals for the cost readout
    gm_session_id: str | None = None  # Claude Code session, when playing through the CLI login

    # ── Time ────────────────────────────────────────────────────────────────
    def advance(self, minutes: int) -> None:
        total = self.minutes + max(0, minutes)
        self.day += total // (24 * 60)
        self.minutes = total % (24 * 60)

    @property
    def time_str(self) -> str:
        h, m = divmod(self.minutes, 60)
        part = ("Night" if h < 5 else "Morning" if h < 12 else "Afternoon" if h < 17
                else "Evening" if h < 21 else "Night")
        return f"Day {self.day}, {part} ({h:02d}:{m:02d})"

    # ── Story log ───────────────────────────────────────────────────────────
    def add_log(self, kind: str, text: str) -> None:
        self.log.append({"kind": kind, "text": text})
        del self.log[:-LOG_LIMIT]

    # ── GM context ──────────────────────────────────────────────────────────
    def summary_for_gm(self) -> str:
        """A few compact lines of what changes from turn to turn. The rest is in Character.gm_sheet()."""
        c = self.character
        xp = f"XP {c.xp}/{c.xp_next}" if c.xp_next else f"XP {c.xp}"
        lines = [f"PC: {c.name}, {c.summary_line}. HP {c.hp}/{c.hp_max}"
                 + (f" (+{c.temp_hp} temp)" if c.temp_hp else "") + f", AC {c.ac}. {xp}."]
        status = list(c.conditions)
        if c.exhaustion:
            status = [x for x in status if x != "exhaustion"] + [f"exhaustion {c.exhaustion}"]
        if c.grappled_by:
            status.append(f"held by {c.grappled_by.get('name', 'something')}")
        if "hidden" in c.effects:
            status.append("hidden")
        if status:
            lines.append("Conditions: " + ", ".join(status))
        extras = [f"{n} {left}/{mx}" for n, left, mx in c.resources()]
        extras.append("Heroic Inspiration: " + ("yes" if c.heroic_inspiration else "no"))
        if extras:
            lines.append("Features: " + ", ".join(extras))
        if c.concentration:
            lines.append(f"Concentrating on: {c.concentration}")
        active = [e for e in c.effects if e != "hidden" and e != c.concentration]
        if active:
            lines.append(f"Active effects: {', '.join(active)}")
        lines.append(f"Where: {self.location}. {self.time_str}.")
        if self.encounter:
            enc = self.encounter
            def foe(e):
                bits = [e.health_word()] + ([e.range] + e.conditions if e.active else [])
                return f"{e.name} ({', '.join(bits)})"
            foes = "; ".join(foe(e) for e in enc.enemies())
            if enc.is_player_turn:
                act = "free" if not enc.action_used else (f"{enc.attacks_left} attack left" if enc.attacks_left else "used")
                turn = (f"player's turn (action {act}, bonus {'used' if enc.bonus_used else 'free'}, "
                        f"move {'free' if enc.moves_left > 0 else 'used'}"
                        + (", disengaged" if enc.disengaged else "") + ")")
            else:
                turn = f"{enc.current().name}'s turn"
            lines.append(f"COMBAT round {enc.round}, {turn}: {foes}")
        active = [q.title for q in self.quests if q.status == "active"]
        if active:
            lines.append("Quests: " + "; ".join(active))
        gear = ", ".join(f"{i.name}" + (f" x{i.qty}" if i.qty > 1 else "") for i in c.inventory)
        lines.append(f"Gear: {gear}; {c.gold_str}")
        slots = ", ".join(f"L{i + 1} {c.slots_left(i + 1)}/{m}" for i, m in enumerate(c.slots_max) if m)
        if slots:
            lines.append(f"Spell slots left: {slots}")
        if self.pending_roll:
            p = self.pending_roll
            lines.append(f"Waiting on player roll: {p['stat']} {p['kind']} DC {p['dc']}")
        return "\n".join(lines)

    # ── Persistence ─────────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return {
            "version": 1,
            "character": self.character.to_dict(),
            "encounter": self.encounter.to_dict() if self.encounter else None,
            "quests": [asdict(q) for q in self.quests],
            "location": self.location, "day": self.day, "minutes": self.minutes,
            "pending_roll": self.pending_roll, "log": self.log,
            "gm_history": self.gm_history, "story_summary": self.story_summary, "gm_usage": self.gm_usage,
            "gm_session_id": self.gm_session_id,
        }

    @classmethod
    def from_dict(cls, d: dict) -> GameState:
        return cls(
            character=Character.from_dict(d["character"]),
            encounter=Encounter.from_dict(d["encounter"]) if d.get("encounter") else None,
            quests=[Quest(**q) for q in d.get("quests", [])],
            location=d.get("location", "Unknown"), day=d.get("day", 1),
            minutes=d.get("minutes", 480), pending_roll=d.get("pending_roll"),
            log=d.get("log", []), gm_history=d.get("gm_history", []),
            story_summary=d.get("story_summary", ""), gm_usage=d.get("gm_usage", {}),
            gm_session_id=d.get("gm_session_id"),
        )

    def save_path(self) -> Path:
        slug = re.sub(r"[^a-z0-9]+", "-", self.character.name.lower()).strip("-") or "hero"
        return SAVE_DIR / f"{slug}.json"

    def save(self, path: Path | None = None) -> Path:
        path = path or self.save_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=1))
        tmp.replace(path)
        return path

    @classmethod
    def load(cls, path: Path) -> GameState:
        return cls.from_dict(json.loads(Path(path).read_text()))

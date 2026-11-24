"""Combat data: who's fighting, turn order, and whose turn it is."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Combatant:
    id: str
    name: str
    initiative: int = 0
    dex_mod: int = 0
    is_player: bool = False
    kind: str = ""
    hp: int = 0
    hp_max: int = 0
    ac: int = 10
    mods: dict[str, int] = field(default_factory=dict)  # ability modifiers, used for saves
    attacks: list[dict] = field(default_factory=list)
    multiattack: int = 1
    xp: int = 0
    resist: list[str] = field(default_factory=list)
    immune: list[str] = field(default_factory=list)
    vulnerable: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    status: str = "active"  # active | dead | fled | surrendered

    @property
    def active(self) -> bool:
        return self.status == "active"

    def health_word(self) -> str:
        if self.status != "active":
            return self.status
        r = self.hp / self.hp_max if self.hp_max else 0
        if r >= 1:
            return "unhurt"
        if r > 0.5:
            return "hurt"
        if r > 0.25:
            return "bloodied"
        return "near death"


@dataclass
class Encounter:
    combatants: list[Combatant] = field(default_factory=list)
    round: int = 1
    turn: int = 0
    action_used: bool = False
    bonus_used: bool = False
    attacks_left: int = 0
    surprised: list[str] = field(default_factory=list)
    last_target: str | None = None

    def current(self) -> Combatant:
        return self.combatants[self.turn]

    @property
    def is_player_turn(self) -> bool:
        return bool(self.combatants) and self.current().is_player

    def enemies(self) -> list[Combatant]:
        return [c for c in self.combatants if not c.is_player]

    def active_enemies(self) -> list[Combatant]:
        return [c for c in self.enemies() if c.active]

    def get(self, cid: str) -> Combatant | None:
        return next((c for c in self.combatants if c.id == cid), None)

    def find(self, query: str | None) -> Combatant | None:
        """Find an active enemy by id or name. With no query, reuse the last target or the only enemy."""
        alive = self.active_enemies()
        if not query:
            last = self.get(self.last_target) if self.last_target else None
            if last and last.active:
                return last
            return alive[0] if len(alive) == 1 else None
        q = query.lower().strip()
        for test in (lambda c: c.id == q or c.name.lower() == q,
                     lambda c: c.name.lower().startswith(q),
                     lambda c: q in c.name.lower()):
            hits = [c for c in alive if test(c)]
            if hits:
                return hits[0]
        return None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Encounter:
        d = dict(d)
        d["combatants"] = [Combatant(**c) for c in d["combatants"]]
        return cls(**d)

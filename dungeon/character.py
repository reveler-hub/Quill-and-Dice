"""The player character: stored stats plus everything derived from them."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from . import rules
from .data import classes as C
from .data import equipment as E


@dataclass
class Item:
    name: str
    qty: int = 1


@dataclass
class DeathSaves:
    successes: int = 0
    failures: int = 0
    stable: bool = False
    dead: bool = False

    def reset(self) -> None:
        self.successes = self.failures = 0
        self.stable = self.dead = False


@dataclass
class Character:
    name: str
    race: str
    cls: str
    level: int
    abilities: dict[str, int]
    hp: int
    hp_max: int
    xp: int = 0
    temp_hp: int = 0
    hit_dice: int = 1
    skill_profs: list[str] = field(default_factory=list)
    save_profs: list[str] = field(default_factory=list)
    weapon_profs: list[str] = field(default_factory=list)
    armor: str | None = None
    shield: bool = False
    weapon: str | None = None
    inventory: list[Item] = field(default_factory=list)
    copper: int = 0
    spells: list[str] = field(default_factory=list)
    slots_used: list[int] = field(default_factory=lambda: [0] * 9)
    conditions: list[str] = field(default_factory=list)
    effects: list[str] = field(default_factory=list)
    concentration: str | None = None
    marked: str | None = None
    death: DeathSaves = field(default_factory=DeathSaves)

    # ── Derived stats ───────────────────────────────────────────────────────
    def mod(self, ability: str) -> int:
        return rules.modifier(self.abilities[ability])

    @property
    def prof(self) -> int:
        return rules.proficiency_bonus(self.level)

    @property
    def hit_die(self) -> int:
        return C.CLASSES[self.cls]["hit_die"]

    @property
    def ac(self) -> int:
        dex = self.mod("DEX")
        if self.armor and self.armor in E.ARMOR:
            base, cat = E.ARMOR[self.armor]
            ac = base + {"light": dex, "medium": min(dex, 2), "heavy": 0}[cat]
        else:
            ac = 10 + dex
        if self.shield:
            ac += 2
        if "shield of faith" in self.effects:
            ac += 2
        return ac

    @property
    def initiative(self) -> int:
        return self.mod("DEX")

    def save_bonus(self, ability: str) -> int:
        return self.mod(ability) + (self.prof if ability in self.save_profs else 0)

    def skill_bonus(self, skill: str) -> int:
        return self.mod(rules.SKILLS[skill]) + (self.prof if skill in self.skill_profs else 0)

    @property
    def spell_ability(self) -> str | None:
        return C.CLASSES[self.cls]["spell_ability"]

    @property
    def spell_dc(self) -> int:
        return 8 + self.prof + self.mod(self.spell_ability) if self.spell_ability else 0

    @property
    def spell_attack(self) -> int:
        return self.prof + self.mod(self.spell_ability) if self.spell_ability else 0

    @property
    def slots_max(self) -> list[int]:
        return C.spell_slots(self.cls, self.level)

    def slots_left(self, level: int) -> int:
        return self.slots_max[level - 1] - self.slots_used[level - 1]

    @property
    def attacks_per_action(self) -> int:
        return C.attacks_per_action(self.cls, self.level)

    @property
    def is_down(self) -> bool:
        return self.hp <= 0

    def proficient_with(self, weapon: str) -> bool:
        data = E.WEAPONS.get(weapon)
        return weapon in self.weapon_profs or bool(data and data["cat"] in self.weapon_profs)

    @property
    def xp_next(self) -> int | None:
        return rules.xp_for_next(self.level)

    # ── Inventory ───────────────────────────────────────────────────────────
    def find_item(self, name: str) -> Item | None:
        q = name.lower().strip()
        for test in (lambda n: n == q, lambda n: n.startswith(q), lambda n: q in n,
                     lambda n: n.rstrip("s") == q.rstrip("s")):
            hits = [i for i in self.inventory if test(i.name.lower())]
            if hits:
                return hits[0]
        return None

    def add_item(self, name: str, qty: int = 1) -> Item:
        item = next((i for i in self.inventory if i.name.lower() == name.lower()), None)
        if item:
            item.qty += qty
        else:
            item = Item(name.lower(), qty)
            self.inventory.append(item)
        return item

    def remove_item(self, name: str, qty: int = 1) -> bool:
        item = self.find_item(name)
        if not item or item.qty < qty:
            return False
        item.qty -= qty
        if item.qty == 0:
            self.inventory.remove(item)
            if self.weapon == item.name:
                self.weapon = None
            if self.armor == item.name:
                self.armor = None
        return True

    def weapons(self) -> list[str]:
        return [i.name for i in self.inventory if i.name in E.WEAPONS]

    @property
    def gold_str(self) -> str:
        gp, rest = divmod(self.copper, 100)
        sp, cp = divmod(rest, 10)
        parts = [f"{v} {u}" for v, u in ((gp, "gp"), (sp, "sp"), (cp, "cp")) if v]
        return " · ".join(parts) or "0 gp"

    # ── Persistence ─────────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Character:
        d = dict(d)
        d["inventory"] = [Item(**i) for i in d.get("inventory", [])]
        d["death"] = DeathSaves(**d.get("death", {}))
        return cls(**d)


def build_character(name: str, race: str, cls: str, abilities: dict[str, int],
                    level: int = 1, skills: list[str] | None = None) -> Character:
    data = C.CLASSES[cls]
    con = rules.modifier(abilities["CON"])
    hd = data["hit_die"]
    hp = max(1, hd + con + (level - 1) * (hd // 2 + 1 + con))
    kit = data["kit"]
    ch = Character(
        name=name, race=race, cls=cls, level=level, abilities=dict(abilities),
        hp=hp, hp_max=hp, xp=rules.XP_THRESHOLDS[level - 1], hit_dice=level,
        skill_profs=list(skills or data["skills"]), save_profs=list(data["saves"]),
        weapon_profs=list(data["weapons"]), armor=kit["armor"], shield=kit["shield"],
        weapon=kit["weapon"], copper=1000, spells=list(data["spells"]),
    )
    if kit["armor"]:
        ch.add_item(kit["armor"])
    if kit["shield"]:
        ch.add_item("shield")
    for item, qty in kit["items"]:
        ch.add_item(item, qty)
    return ch


def premade() -> Character:
    """A ready-to-play level 3 ranger for jumping straight in."""
    return build_character(
        "Thalia Brightwind", "Half-Elf", "ranger",
        {"STR": 12, "DEX": 16, "CON": 14, "INT": 10, "WIS": 15, "CHA": 13}, level=3,
    )

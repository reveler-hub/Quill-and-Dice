"""The player character: stored stats plus everything derived from them (2024 fifth edition rules)."""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field

from . import rules
from .data import classes as C
from .data import equipment as E
from .data import items as I
from .data import monsters as M
from .data import origins as O
from .data import spells as S
from .dice import signed


def _item_name(name: str) -> str:
    return E.clean_name(name)


@dataclass
class Item:
    name: str
    qty: int = 1
    note: str = ""  # what a story item the GM made up is (a map, a letter, a key), shown in /inventory


ITEM_NOTE_MAX = 120


@dataclass
class DeathSaves:
    successes: int = 0
    failures: int = 0
    stable: bool = False
    dead: bool = False

    def reset(self) -> None:
        self.successes = self.failures = 0
        self.stable = self.dead = False



# The spells that turn the hero into another creature, and what each allows: (creature types, or None for any;
# the most Challenge Rating, or None for the hero's level; the biggest size; types it can't be)
SHAPE_SPELLS = {"polymorph": (("beast",), None, "gargantuan", ()),
                "true polymorph": (None, None, "gargantuan", ()),
                "shapechange": (None, None, "gargantuan", ("construct", "undead")),
                "animal shapes": (("beast",), 4, "large", ())}
SIZES = ("tiny", "small", "medium", "large", "huge", "gargantuan")


def cr_number(cr) -> float:
    s = str(cr)
    if "/" in s:
        a, b = s.split("/")
        return int(a) / int(b)
    try:
        return float(s)
    except ValueError:
        return 0.0


def shape_forms(spell: str, level: int) -> list[str]:
    """The monsters a shape spell can make the hero: ones that can fight in melee (a beast's body)."""
    types, top, biggest, never = SHAPE_SPELLS[spell]
    top = level if top is None else top
    return [k for k, v in M.MONSTERS.items() if (types is None or v.get("type") in types) and v.get("type") not in never
            and cr_number(v.get("cr", 0)) <= top and SIZES.index(v.get("size", "medium")) <= SIZES.index(biggest)
            and any(not a.get("ranged") and not a.get("instead") for a in v["attacks"])]


_FORMS: dict[str, dict] = {}


def monster_form(kind: str) -> dict:
    """A monster's stat block as a Wild Shape form: its AC, speed, STR/DEX/CON, size and melee attacks (its
    Multiattack spelled out)."""
    if kind not in _FORMS:
        v = M.MONSTERS[kind]
        melee = [a for a in v["attacks"] if not a.get("ranged") and not a.get("instead")]
        seq = [next((a for a in melee if a["name"] == n), None) for n in v.get("sequence", [])]
        seq = [a for a in seq if a] or [melee[0]] * max(1, v.get("multiattack", 1))
        _FORMS[kind] = {
            "cr": cr_number(v.get("cr", 0)), "ac": v["ac"], "hp": v["hp"], "speed": v.get("speed", 30),
            "swim": v.get("swim", 0), "fly": v.get("fly", 0), "size": v.get("size", "medium"),
            "abilities": tuple(v["abilities"].get(ab, 10) for ab in ("STR", "DEX", "CON")),
            "resist": list(v.get("resist", [])) + list(v.get("immune", [])), "traits": list(v.get("traits", [])),
            "attacks": [{k: a[k] for k in ("name", "bonus", "damage", "type", "extra") if k in a} for a in seq]}
    return _FORMS[kind]


@dataclass
class Character:
    name: str
    species: str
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
    wear: dict[str, int] = field(default_factory=dict)  # corroded gear (a rust monster, a gray ooze): item → penalty
    str_lost: int = 0  # Strength a shadow drained, back after a long rest
    sickness: dict = field(default_factory=dict)  # a death dog's disease: {"save", "dc"} (poisoned while it lasts)
    shield: bool = False
    weapon: str | None = None
    inventory: list[Item] = field(default_factory=list)
    copper: int = 0
    spells: list[str] = field(default_factory=list)
    slots_used: list[int] = field(default_factory=lambda: [0] * 9)
    made_slots: list[int] = field(default_factory=lambda: [0] * 9)  # Font of Magic: extra slots until a long rest
    conditions: list[str] = field(default_factory=list)
    effects: list[str] = field(default_factory=list)
    concentration: str | None = None
    concentration_until: int | None = None  # game clock (minutes) when the spell's duration runs out
    concentration_turn: int | None = None  # in a fight: the player turn it runs out at (a round is 6 seconds)
    effect_until: dict[str, int] = field(default_factory=dict)  # other spells that time out (game clock minutes)
    guidance: str | None = None  # the choice a concentration spell was cast with: Guidance's skill, Protection from
    # Energy's damage type, Enhance Ability's ability
    concentration_slot: int = 0  # the slot level the concentration spell was cast with (for its damage)
    aid: int = 0  # extra max HP from the Aid spell
    drained: int = 0  # max HP taken by a wight's Life Drain or the like, back after a long rest
    spell_swaps: int = 0  # prepared spells a cleric or ranger may still swap since their last long rest
    hide_invisible: bool = False  # the Invisible condition came from hiding, so it ends when the hiding does
    goodberries: list[list[int]] = field(default_factory=list)  # each casting: [when they wither (clock), left]
    copied_spells: list[str] = field(default_factory=list)  # wizard: copied from scrolls or books (extra spells)
    prayed: bool = False  # healed by Prayer of Healing since the last long rest (it works once per rest)
    marked: str | None = None
    enchanted: dict = field(default_factory=dict)  # Magic Weapon: {"weapon": name, "bonus": 1-3} while it lasts
    choices: dict = field(default_factory=dict)  # a lasting spell's option: {"fire shield": "warm"}
    images: int = 0  # Mirror Image: duplicates left
    # Creatures a spell made, fighting on the hero's side: [{"spell", "name", "kind", "slot", "choice", "hp",
    # "until" (game minutes; None while the spell is concentrated on)}]. Their stats come from the spell.
    summons: list = field(default_factory=list)
    death: DeathSaves = field(default_factory=DeathSaves)
    # 2024 character options
    lineage: str | None = None  # elven lineage, dragon ancestry, fiendish legacy, giant ancestry...
    background: str | None = None
    subclass: str | None = None
    pronouns: str = ""  # "she/her", "he/him", "they/them" or the player's own; "" in saves from before it was asked
    backstory: str = ""  # a few sentences about the hero's past, written by the player (optional), for the GM
    # Every name the backstory has ever had, kept when it's changed or cleared: people from it stay story only
    # (they never join or fight), so rewriting the backstory can't turn an old friend into a companion.
    backstory_names: list[str] = field(default_factory=list)
    feats: list[str] = field(default_factory=list)
    masteries: list[str] = field(default_factory=list)  # weapon kinds whose mastery you can use
    expertise: list[str] = field(default_factory=list)
    metamagic: list[str] = field(default_factory=list)  # sorcerer: the Metamagic options they know
    invocations: list[str] = field(default_factory=list)  # warlock: their Eldritch Invocations
    shape: str = ""  # druid: the beast form taken with Wild Shape (while the "wild shape" effect lasts)
    land: str = "arid"  # druid, Circle of the Land: the land type chosen at the last long rest
    land_free: bool = True  # (they may choose a new land: after a long rest, until they do)
    heroic_inspiration: bool = False
    inspiration_armed: bool = False  # reroll the next failed d20 test with Heroic Inspiration
    exhaustion: int = 0
    used: dict[str, int] = field(default_factory=dict)  # resource -> uses spent since its rest
    grappled_by: dict | None = None  # {"id": monster id, "dc": escape DC} or {"web": hp left, "ac": 10}
    # How conditions end: {"poisoned": {"until": clock minute, "rounds": n, "save": "CON", "dc": 13}}
    condition_timers: dict[str, dict] = field(default_factory=dict)
    attuned: list[str] = field(default_factory=list)  # magic items attuned to (at most 3), by inventory name
    item_hp: int = 0  # max HP an item's Constitution gives (an Amulet of Health), taken off again without it
    potions: dict[str, int] = field(default_factory=dict)  # potion effects on you -> game clock minute they end
    regen_at: int = -1  # game clock of the last tick of a Ring of Regeneration (-1: none worn)
    charges: dict[str, int] = field(default_factory=dict)  # charges left in a magic item, by inventory name (full
    # if missing); "item: spell" for a spell it casts once a day; "wind fan" counts uses since dawn
    # ("haste", "giant strength (hill)", "resistance (fire)": see items.POTION_EFFECTS)

    # ── Derived stats ───────────────────────────────────────────────────────
    def mod(self, ability: str) -> int:
        return rules.modifier(self.score(ability))

    def score(self, ability: str) -> int:
        """An ability score, from the beast's body for STR, DEX and CON while in Wild Shape."""
        form = self.form_data
        if form and ability in ("STR", "DEX", "CON"):
            return form["abilities"][("STR", "DEX", "CON").index(ability)]
        items = self.magic_items()
        base = min(30, self.abilities[ability] + self.book_bonus(ability))  # (a Manual of Gainful Exercise)
        sets = [v for ab, v in (I.score(k, c) or ("", 0) for k, _, c in items) if ab == ability]
        if any(k == "hammer of thunderbolts" for k, _, _ in items):  # (Might of Giants: a belt or gauntlets +4)
            sets += [min(30, v + 4) for ab, v in (I.score(k, c) or ("", 0) for k, _, c in items
                                                   if k in ("belt of giant strength", "gauntlets of ogre power"))
                     if ab == ability]
        up = sum(d["score_up"][1] for _, d, _ in items if (d.get("score_up") or [""])[0] == ability)
        if up and base < 20:  # (a Belt of Dwarvenkind, an Ioun Stone: +2, up to 20)
            sets.append(min(20, base + up))
        if ability == "STR":  # (a Potion of Giant Strength)
            sets += [I.GIANT_POTIONS[k][0] for k in self.potion_kinds("giant strength")]
        return max([base] + sets)  # (a Belt of Giant Strength, unless yours is higher)

    def book_bonus(self, ability: str) -> int:
        """What magic books (a Manual of Bodily Health, a Tome of Clear Thought) have added to an ability, for
        good: +2 each, kept apart so the score can pass 20 (up to 30)."""
        v = self.choices.get(f"book {ability}", 0)
        return max(0, min(10, v)) if isinstance(v, int) else 0

    def potion_kinds(self, effect: str) -> list[str]:
        """The kinds of a potion effect on you: ['fire'] for a Potion of Resistance (fire)."""
        return [k[len(effect) + 2:-1] for k in self.potions if k.startswith(effect + " (")]

    def under(self, spell: str) -> bool:
        """Whether a spell's effect is on you: one you're concentrating on, or from a potion (Haste, Enlarge)."""
        return (self.concentration == spell and spell in self.effects) or spell in self.potions

    def magic_items(self) -> list[tuple[str, dict, str | None]]:
        """The magic items working for you: (key, data, kind). Armor only while worn; ones that need attuning
        only once you're attuned."""
        out = []
        for it in self.inventory:
            found = I.find(it.name)
            if not found:
                continue
            data = I.data_for(*found)
            if (data.get("armor") and it.name != self.armor) or (data.get("attune") and it.name not in self.attuned):
                continue
            if data.get("shield") and not self.shield:  # (a magic shield works while you hold one)
                continue
            if data.get("held") and it.name != self.weapon:  # (a Frost Brand: while you hold it)
                continue
            out.append((found[0], data, found[1]))
        return out

    def item_flag(self, what: str):
        """The first magic item working for you with this property, as (titled name, its value), or None."""
        return next(((rules.titled(k), d[what]) for k, d, _ in self.magic_items() if d.get(what)), None)

    def not_dwarf_belt(self) -> bool:
        """A Belt of Dwarvenkind's extras for someone who isn't a dwarf (darkvision, resisting poison)."""
        return self.species != "dwarf" and any(d.get("dwarvenkind") for _, d, _ in self.magic_items())

    def item_parts(self, what: str) -> list[tuple[str, int]]:
        """Bonuses from magic items ("ac", "saves", "checks"), named for the roll's breakdown."""
        unarmored = not self.armor and not self.shield
        return [(rules.titled(k), d[what]) for k, d, _ in self.magic_items()
                if d.get(what) and (unarmored or not d.get("unarmored") or what != "ac")]

    def item_adv(self, what: str) -> str | None:
        """The magic item giving Advantage on this roll ("perception", "initiative", "spell saves", "poison
        saves"), or None."""
        if what == "poison saves" and self.not_dwarf_belt():
            return "Belt of Dwarvenkind"
        return next((rules.titled(k) for k, d, _ in self.magic_items() if what in d.get("adv", [])), None)

    def charges_left(self, item: str, pool: str = "") -> int:
        """Charges left in a magic item (pool: a spell it casts once a day, with its own use)."""
        found = I.find(item)
        full = 1 if pool else I.ITEMS[found[0]].get("charges", 0) if found else 0
        return self.charges.get(f"{item}: {pool}" if pool else item, full)

    def item_immune(self) -> list[str]:
        """Damage types magic items make you immune to (a Periapt of Proof against Poison)."""
        out = [t for _, d, _ in self.magic_items() for t in d.get("immune", [])]
        if "metal shell" in self.potions and any(k == "armor of invulnerability" for k, _, _ in self.magic_items()):
            out += ["bludgeoning", "piercing", "slashing"]  # (its Metal Shell, while the armor is on)
        return out

    def item_cond_immune(self, condition: str) -> str | None:
        """The magic item keeping a condition off you, or None."""
        return next((k for k, d, _ in self.magic_items() if condition in d.get("cond_immune", [])), None)

    def refresh_item_hp(self) -> int:
        """Max HP follows Constitution an item gives: +1 a level for each point of modifier it adds (and taken
        off again when it stops). Returns the change."""
        target = self.level * max(0, self.mod("CON") - rules.modifier(self.abilities["CON"]))
        target += self.level * sum(d.get("hp_per_level", 0) for _, d, _ in self.magic_items())  # (a Berserker Axe)
        change, self.item_hp = target - self.item_hp, target
        self.hp_max += change
        self.hp = max(0, min(self.hp_max, self.hp + max(0, change)))
        return change

    @property
    def form(self) -> str:
        """The beast this druid has become with Wild Shape, or the creature a spell made the hero (Polymorph,
        Shapechange...), or ''."""
        if "wild shape" in self.effects:
            return self.shape if self.shape in C.WILD_SHAPES else ""
        spell = self.shape_spell
        return self.shape if spell and self.shape in shape_forms(spell, self.level) else ""

    @property
    def shape_spell(self) -> str:
        """The spell holding the hero in another shape, or ''."""
        return next((s for s in SHAPE_SPELLS if s in self.effects), "")

    @property
    def form_data(self) -> dict | None:
        if not self.form:
            return None
        return C.WILD_SHAPES[self.form] if "wild shape" in self.effects else monster_form(self.form)

    @property
    def form_mute(self) -> bool:
        """In a shape that can't cast spells: a beast's (a druid of level 18 can: Beast Spells), or any but
        Shapechange's (you keep your Spellcasting)."""
        if not self.form:
            return False
        if "wild shape" in self.effects:
            return self.level < 18
        return self.shape_spell != "shapechange"

    @property
    def size(self) -> str:
        """How big the hero is now: their species' size, or the beast's while in Wild Shape (a brown bear is
        Large, so a wolf can't knock it down)."""
        form = self.form_data
        size = (form or {}).get("size") or O.species(self.species).get("size", "medium")
        if "large form" in self.effects and not form and SIZES.index(size) < 3:  # (a goliath's Large Form)
            size = "large"
        if (self.under("enlarge/reduce") or "enlarge" in self.potions) and size in SIZES[:-1]:
            size = SIZES[SIZES.index(size) + 1]  # (Enlarge: one size bigger)
        if "reduce" in self.potions and size in SIZES[1:]:  # (a Potion of Diminution: one smaller)
            size = SIZES[SIZES.index(size) - 1]
        return size

    @property
    def prof(self) -> int:
        return rules.proficiency_bonus(self.level) + sum(d.get("prof", 0) for _, d, _ in self.magic_items())  # (an
        # Ioun Stone of Mastery)

    @property
    def hit_die(self) -> int:
        return C.CLASSES[self.cls]["hit_die"]

    @property
    def species_data(self) -> dict:
        return O.species(self.species)

    def has_feat(self, feat: str) -> bool:
        return feat in self.feats

    @property
    def ac(self) -> int:
        slow = (2 if "sluggish" in self.conditions else 0) + (2 if "choking" in self.conditions else 0)  # (a Slow
        # spell, a green dragon's Noxious Miasma: −2 AC)
        slow -= 2 if self.concentration == "haste" or "haste" in self.potions else 0  # (Haste: +2)
        if self.form_data:  # Wild Shape: the beast's AC (spells like Shield of Faith still help)
            ac = self.form_data["ac"] + (2 if "shield of faith" in self.effects else 0) + (
                5 if "shield spell" in self.effects else 0)
            return (max(ac, 17) if "barkskin" in self.effects else ac) - slow
        dex = self.mod("DEX")
        worn = E.armor(self.armor) if self.armor else None
        if worn:
            base, cat = worn
            base -= self.wear.get(self.armor, 0)  # (eaten by a rust monster or an ooze)
            ac = base + {"light": dex, "medium": min(dex, 2), "heavy": 0}[cat]
            if self.has_feat("defense"):
                ac += 1
        else:
            ac = (13 if "mage armor" in self.effects else 10) + dex
            robe = self.item_flag("unarmored_ac")  # (a Robe of the Archmagi: 15 + DEX)
            if robe:
                ac = max(ac, robe[1] + dex)
            if self.cls == "barbarian":  # Unarmored Defense (a shield still counts)
                ac = max(ac, 10 + dex + self.mod("CON"))
            if self.cls == "monk" and not self.shield:  # Unarmored Defense
                ac = max(ac, 10 + dex + self.mod("WIS"))
            if self.subclass == "draconic" and self.level >= 3:  # Draconic Resilience
                ac = max(ac, 10 + dex + self.mod("CHA"))
        if "shield spell" in self.effects:
            ac += 5
        if self.shield and "shield" in self.armor_training:  # 2024: no AC from an untrained shield
            ac += 2 + self.shield_bonus
        if "shield of faith" in self.effects:
            ac += 2
        ac += sum(v for _, v in self.item_parts("ac"))  # (a Cloak of Protection, Bracers of Defense)
        if "barkskin" in self.effects:  # (the spell: your AC can't be less than 17)
            ac = max(ac, 17)
        return ac - slow

    @property
    def armor_training(self) -> list[str]:
        """Armor categories this character is trained with: light, medium, heavy, shield."""
        data = C.CLASSES[self.cls]
        trained = list(data["armor"])
        if self.cls == "cleric" and data.get("divine_order") == "protector":
            trained.append("heavy")
        return trained

    def trained_for(self, item: str) -> bool:
        if E.kind_of(item) == "shield":
            return "shield" in self.armor_training
        worn = E.armor(item)
        found = I.find(item)
        return not worn or worn[1] in self.armor_training or bool(found and found[0] == "elven chain")

    def armor_penalty(self, ability: str) -> int:
        """-1 (disadvantage) on STR and DEX d20 tests while wearing armor you aren't trained with."""
        return -1 if ability in ("STR", "DEX") and self.armor and not self.trained_for(self.armor) else 0

    def armor_warning(self) -> str | None:
        """What's wrong with the armor you're wearing, in plain words, or None."""
        notes = []
        if self.armor and not self.trained_for(self.armor):
            notes.append(f"you're not trained with {E.armor(self.armor)[1]} armor, so you have disadvantage on "
                         "Strength and Dexterity rolls and can't cast spells")
        if self.shield and not self.trained_for("shield"):
            notes.append("you're not trained with shields, so it gives you no AC")
        need = E.strength_needed(self.armor)
        if need and self.abilities["STR"] < need:
            notes.append(f"{self.armor} needs STR {need}, so your speed drops by 10 feet")
        return "; ".join(notes) or None

    @property
    def initiative(self) -> int:
        return sum(v for _, v in self.initiative_parts())

    @property
    def crit_on(self) -> int:
        """Lowest natural d20 that scores a critical hit with weapons and unarmed strikes."""
        if self.subclass == "champion":
            return 18 if self.level >= 15 else 19 if self.level >= 3 else 20
        return 20

    # The *_parts methods say where a bonus comes from, e.g. [("DEX", 3), ("expertise", 4)], so rolls can
    # show it; the matching bonus is just their sum.
    def save_parts(self, ability: str) -> list[tuple[str, int]]:
        parts = [(ability, self.mod(ability))] + ([("proficiency", self.prof)] if ability in self.save_profs else [])
        if self.aura:  # Aura of Protection
            parts.append(("Aura of Protection", max(1, self.mod("CHA"))))
        return parts + self.item_parts("saves")

    @property
    def aura(self) -> bool:
        """Paladin (level 6): an aura of protection, while conscious."""
        return self.cls == "paladin" and self.level >= 6 and self.hp > 0 and "unconscious" not in self.conditions

    def aura_wards(self, condition: str) -> bool:
        """Paladin auras: Devotion (level 7) against Charmed, Courage (level 10) against Frightened."""
        return self.aura and (condition == "charmed" and self.subclass == "devotion" and self.level >= 7
                              or condition == "frightened" and self.level >= 10)

    def save_bonus(self, ability: str) -> int:
        return sum(v for _, v in self.save_parts(ability))

    def skill_parts(self, skill: str) -> list[tuple[str, int]]:
        ab = rules.SKILLS[skill]
        if (self.raging and self.level >= 3 and skill in C.PRIMAL_KNOWLEDGE  # Primal Knowledge: STR instead
                and self.mod("STR") > self.mod(ab)):
            ab = "STR"
        parts = [(ab, self.mod(ab))]
        if skill in self.skill_profs:
            parts.append(("expertise", 2 * self.prof) if skill in self.expertise else ("proficiency", self.prof))
        elif self.cls == "bard" and self.level >= 2:  # Jack of All Trades
            parts.append(("jack of all trades", self.prof // 2))
        if skill in ("arcana", "nature") and self.cls == "druid" and C.CLASSES["druid"].get("primal_order") == "magician":
            parts.append(("Magician", max(1, self.mod("WIS"))))
        extra = [(rules.titled(k), d["skill_bonus"][skill]) for k, d, _ in self.magic_items()
                 if skill in d.get("skill_bonus", {})]  # (Gloves of Thievery)
        return parts + self.item_parts("checks") + extra  # (a Luckstone)

    def skill_bonus(self, skill: str) -> int:
        return sum(v for _, v in self.skill_parts(skill))

    def initiative_parts(self) -> list[tuple[str, int]]:
        return [("DEX", self.mod("DEX"))] + ([("Alert", self.prof)] if self.has_feat("alert") else []) + \
            self.item_parts("checks")  # (initiative is a Dexterity check: a Luckstone helps)

    def spell_attack_parts(self) -> list[tuple[str, int]]:
        if not self.spell_ability:
            return [("no spellcasting", 0)]
        held = [(rules.titled(k), I.spell_attack(k, c)) for k, _, c in self.magic_items() if I.spell_attack(k, c)]
        return [(self.spell_ability, self.mod(self.spell_ability)), ("proficiency", self.prof)] + held  # (a Wand of
        # the War Mage)

    @property
    def spell_ability(self) -> str | None:
        return C.CLASSES[self.cls]["spell_ability"]

    @property
    def species_spells(self) -> list[str]:
        """Spells from this hero's lineage or legacy, at their level (e.g. a Wood Elf's Druidcraft)."""
        return O.lineage_spells(self.species, self.lineage, self.level)

    @property
    def species_spell_ability(self) -> str:
        """2024: species spells use INT, WIS or CHA (the player's pick). Here: the class's casting ability if it's
        one of those, otherwise the highest of the three."""
        if self.spell_ability in ("INT", "WIS", "CHA"):
            return self.spell_ability
        return max(("WIS", "CHA", "INT"), key=lambda ab: self.abilities[ab])

    def species_spell_stats(self) -> tuple[int, list[tuple[str, int]]]:
        """(save DC, attack bonus parts) for a species spell."""
        ab = self.species_spell_ability
        return 8 + self.prof + self.mod(ab), [(ab, self.mod(ab)), ("proficiency", self.prof)]

    @property
    def spell_dc(self) -> int:
        if not self.spell_ability:
            return 0
        return 8 + self.prof + self.mod(self.spell_ability) + (1 if "innate sorcery" in self.effects else 0) + sum(
            d.get("spell_dc", 0) for _, d, _ in self.magic_items())  # (a Robe of the Archmagi)

    @property
    def spell_attack(self) -> int:
        return sum(v for _, v in self.spell_attack_parts())

    @property
    def slots_max(self) -> list[int]:
        return C.spell_slots(self.cls, self.level)

    def slots_left(self, level: int) -> int:
        return self.slots_max[level - 1] + self.made_slots[level - 1] - self.slots_used[level - 1]

    @property
    def attacks_per_action(self) -> int:
        if self.form_data:  # a beast's Multiattack
            return len(self.form_data["attacks"])
        return C.attacks_per_action(self.cls, self.level)

    @property
    def sneak_attack_dice(self) -> int:
        return math.ceil(self.level / 2) if self.cls == "rogue" else 0

    @property
    def vulnerable(self) -> list[str]:
        """Damage that hurts the hero double: an Armor of Vulnerability's curse, while attuned (worn or not)."""
        out = []
        for name in self.attuned:
            found = I.find(name)
            if found and found[0] == "armor of vulnerability" and found[1]:
                out += [t for t in ("bludgeoning", "piercing", "slashing") if t != found[1]]
        return out

    def cursed_by(self, flag: str) -> str | None:
        """The attuned item whose curse has this flag ("missile_curse": a Shield of Missile Attraction), held or
        not; or (demon armor's "curse_worn") the one worn."""
        for name in self.attuned:
            found = I.find(name)
            if found and I.ITEMS[found[0]].get(flag) and (flag != "curse_worn" or name == self.armor):
                return name
        return None

    @property
    def shield_in_hand(self) -> bool:
        """A shield taking up a hand (not an Animated Shield hovering by itself)."""
        return bool(self.shield) and "animated shield" not in self.potions

    @property
    def bloodied(self) -> bool:
        return self.hp <= self.hp_max // 2

    def proficient_with(self, weapon: str) -> bool:
        data = E.weapon(weapon)
        if not data:
            return weapon in self.weapon_profs
        if data["base"] in self.weapon_profs or data["cat"] in self.weapon_profs:
            return True
        if any(data["base"] in d.get("weapon_profs", []) for _, d, _ in self.magic_items()):  # (Bracers of Archery)
            return True
        if (I.find(weapon) or ("",))[0] == "sun blade" and self.proficient_with("shortsword"):
            return True
        return data["cat"] == "martial" and (
            "martial-finesse-or-light" in self.weapon_profs and bool({"finesse", "light"} & set(data["props"]))
            or "martial-light" in self.weapon_profs and "light" in data["props"])

    def has_mastery(self, weapon: str) -> bool:
        data = E.weapon(weapon)
        return bool(data and data["base"] in self.masteries)

    @property
    def resist(self) -> list[str]:
        sp = self.species_data
        out = list(sp.get("resist", []))
        if self.species == "dragonborn":  # Damage Resistance from Draconic Ancestry
            out.append(sp["ancestries"].get(self.lineage or "", ""))
        if self.species == "tiefling":  # Fiendish Legacy
            out.append(sp["legacies"].get(self.lineage or "", ""))
        if self.raging:
            out += ["bludgeoning", "piercing", "slashing"]
        if self.affinity:
            out.append(self.affinity)
        if self.form_data:
            out += self.form_data.get("resist", [])
        if self.concentration == "stoneskin":
            out += ["bludgeoning", "piercing", "slashing"]
        if self.concentration == "aura of life":
            out.append("necrotic")
        if "heroes' feast" in self.effects:
            out.append("poison")
        if self.concentration == "protection from energy" and self.guidance:
            out.append(self.guidance)
        if "protection from poison" in self.effects:
            out.append("poison")
        if self.concentration == "summon dragon" and self.choices.get("summon dragon"):  # (Shared Resistances)
            out.append(self.choices["summon dragon"])
        if "fire shield" in self.effects:  # (a warm shield resists cold, a chill one fire)
            out.append("cold" if self.choices.get("fire shield") == "warm" else "fire")
        out += [t for k, _, c in self.magic_items() for t in I.resists(k, c)]  # (a Ring of Resistance)
        out += self.potion_kinds("resistance")
        helm = next((n for n in self.attuned if (I.find(n) or ("",))[0] == "helm of brilliance"), None)
        if helm and self.find_item(helm):  # (while it has a ruby)
            from .finale import gems
            out += ["fire"] if gems(self, helm)["ruby"] else []
        if self.not_dwarf_belt():
            out.append("poison")
        if "invulnerability" in self.potions:  # (a Potion of Invulnerability: all damage)
            out += ["bludgeoning", "piercing", "slashing"] + I.DAMAGE_TYPES
        return list(dict.fromkeys(r for r in out if r))

    # ── Sorcerer ────────────────────────────────────────────────────────────
    @property
    def affinity(self) -> str:
        """Draconic Sorcery (level 6) Elemental Affinity: a dragonborn's breath type, otherwise fire."""
        if self.subclass != "draconic" or self.level < 6:
            return ""
        if self.species == "dragonborn":
            return self.species_data["ancestries"].get(self.lineage or "", "") or "fire"
        return "fire"

    @property
    def metamagic_count(self) -> int:
        return C._by_level(C.METAMAGIC_COUNT, self.level, 0) if self.cls == "sorcerer" else 0

    # ── Barbarian ───────────────────────────────────────────────────────────
    @property
    def raging(self) -> bool:
        return "rage" in self.effects

    @property
    def rage_damage(self) -> int:
        """Extra damage on Strength attacks while raging: +2, +3 at level 9, +4 at level 16."""
        return C.rage_damage(self.level) if self.cls == "barbarian" else 0

    @property
    def danger_sense(self) -> bool:
        """Barbarian (level 2): Advantage on DEX saves, unless incapacitated."""
        return self.cls == "barbarian" and self.level >= 2 and not rules.cannot_act(self.conditions)

    @property
    def xp_next(self) -> int | None:
        return rules.xp_for_next(self.level)

    # ── Class and species resources ─────────────────────────────────────────
    def resource_max(self, name: str) -> int:
        if name in C.RESOURCES:
            return C.resource_max(name, self.cls, self.level)
        if name == "bardic inspiration":
            return max(1, self.mod("CHA")) if self.cls == "bard" else 0
        if name == "dark one's own luck":
            return max(1, self.mod("CHA")) if self.subclass == "fiend" and self.level >= 6 else 0
        if name == "wholeness of body":
            return max(1, self.mod("WIS")) if self.subclass == "open hand" and self.level >= 6 else 0
        sp = self.species_data
        if name == "relentless endurance":
            return 1 if sp.get("relentless") else 0
        if name in ("adrenaline rush",):
            return self.prof if sp.get("adrenaline_rush") else 0
        if name == "breath weapon":
            return self.prof if self.species == "dragonborn" else 0
        if name == "giant ancestry":
            return self.prof if sp.get("giant_ancestry") else 0
        if name == "large form":
            return 1 if sp.get("giant_ancestry") and self.level >= 5 else 0
        if name == "magic initiate":
            return 1 if any(f.startswith("magic initiate") for f in self.feats) else 0
        if name.endswith(" (free)") and name[:-7] in self.species_spells:  # a lineage spell without a slot
            return O.free_casts(self.species, self.lineage, name[:-7], self.prof)
        return 0

    def uses_left(self, name: str) -> int:
        return max(0, self.resource_max(name) - self.used.get(name, 0))

    def spend_use(self, name: str) -> bool:
        if self.uses_left(name) <= 0:
            return False
        self.used[name] = self.used.get(name, 0) + 1
        return True

    @property
    def invocation_count(self) -> int:
        return C._by_level(C.INVOCATION_COUNT, self.level, 0) if self.cls == "warlock" else 0

    @property
    def martial_arts(self) -> bool:
        """A monk without armor or a shield: Martial Arts, Unarmored Movement and their focus techniques work."""
        return self.cls == "monk" and not self.armor and not self.shield

    @property
    def ma_die(self) -> int:
        """The Martial Arts die: a d6, a d8 at level 5, a d10 at 11 and a d12 at 17."""
        return 6 if self.level < 5 else 8 if self.level < 11 else 10 if self.level < 17 else 12

    def monk_weapon(self, wname: str) -> bool:
        """An Unarmed Strike, a Simple melee weapon or a Martial melee weapon with the Light property."""
        if wname == "unarmed strike":
            return True
        w = E.weapon(wname)
        return bool(w) and "ranged" not in w["props"] and (w["cat"] == "simple" or "light" in w["props"])

    @property
    def inspiration_die(self) -> int:
        """The Bardic Inspiration die: a d6, a d8 at level 5, a d10 at 10 and a d12 at 15."""
        return 6 if self.level < 5 else 8 if self.level < 10 else 10 if self.level < 15 else 12

    RESOURCE_NAMES = ("bardic inspiration", "rage", "lay on hands", "divine smite (free)", "sorcery points", "innate sorcery",
                      "sorcerous restoration", "wild shape", "natural recovery", "focus points",
                      "uncanny metabolism", "wholeness of body", "magical cunning", "dark one's own luck", "second wind", "action surge", "favored enemy", "channel divinity", "arcane recovery",
                      "relentless endurance", "adrenaline rush", "breath weapon", "giant ancestry", "large form",
                      "magic initiate")

    def resources(self) -> list[tuple[str, int, int]]:
        """(name, uses left, max) for every resource this character has."""
        names = list(self.RESOURCE_NAMES) + [f"{s} (free)" for s in self.species_spells]
        return [(n, self.uses_left(n), self.resource_max(n)) for n in names if self.resource_max(n)]

    # ── Inventory ───────────────────────────────────────────────────────────
    def find_item(self, name: str) -> Item | None:
        q = _item_name(name)
        for test in (lambda n: n == q, lambda n: n.startswith(q), lambda n: q in n,
                     lambda n: n.rstrip("s") == q.rstrip("s")):
            hits = [i for i in self.inventory if test(i.name.lower())]
            if hits:
                return hits[0]
        return None

    def add_item(self, name: str, qty: int = 1, note: str = "") -> Item:
        name = _item_name(name)  # "potion_of_healing" -> "potion of healing"
        item = next((i for i in self.inventory if i.name.lower() == name), None)
        if item:
            item.qty += qty
        else:
            item = Item(name.lower(), qty)
            self.inventory.append(item)
        note = " ".join(str(note or "").split())[:ITEM_NOTE_MAX]
        if note and not item.note:
            item.note = note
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
            if item.name in self.attuned:  # (given away or lost: the attunement ends)
                self.attuned.remove(item.name)
                self.refresh_item_hp()
            self.charges = {k: v for k, v in self.charges.items() if k != item.name
                            and not k.startswith(item.name + ": ")}
            if E.kind_of(item.name) == "shield" and not any(E.kind_of(i.name) == "shield" for i in self.inventory):
                self.shield = False
        return True

    def weapons(self) -> list[str]:
        return [i.name for i in self.inventory if E.weapon(i.name)]

    def armors(self) -> list[str]:
        return [i.name for i in self.inventory if E.armor(i.name)]

    @property
    def shield_bonus(self) -> int:
        """Magic bonus of the shield being carried (e.g. 'shield +1')."""
        names = [i.name for i in self.inventory if E.kind_of(i.name) == "shield"]
        return max((E.split_magic(n)[1] for n in names), default=0)

    @property
    def gold_str(self) -> str:
        gp, rest = divmod(self.copper, 100)
        sp, cp = divmod(rest, 10)
        parts = [f"{v} {u}" for v, u in ((gp, "gp"), (sp, "sp"), (cp, "cp")) if v]
        return " · ".join(parts) or "0 gp"

    @property
    def summary_line(self) -> str:
        """e.g. 'Wood Elf Ranger 3 (Hunter) · Soldier'"""
        who = (self.lineage.title() if self.lineage and self.species == "elf"
               else "-".join(rules.titled(p) for p in self.species.split("-")))
        sub = f" ({C.SUBCLASSES.get(self.subclass, self.subclass)})" if self.subclass and self.level >= 3 else ""
        bg = f" · {rules.titled(self.background)}" if self.background else ""
        return f"{who} {rules.titled(self.cls)} {self.level}{sub}{bg}"

    @property
    def speed(self) -> int:
        sp = self.species_data
        base = sp.get("lineages", {}).get(self.lineage or "", {}).get("speed", sp.get("speed", 30))
        need = E.strength_needed(self.armor)
        heavy = bool(self.armor) and (E.armor(self.armor) or (0, ""))[1] == "heavy"
        if self.form_data:
            return self.form_data["speed"]
        if self.cls == "barbarian" and self.level >= 5 and not heavy:  # Fast Movement
            base += 10
        if "large form" in self.effects:  # (a goliath's Large Form: +10 feet)
            base += 10
        if self.martial_arts and self.level >= 2:  # Unarmored Movement
            base += 10 if self.level < 6 else 15 if self.level < 10 else 20 if self.level < 14 else 25 \
                if self.level < 18 else 30
        boots = self.item_flag("min_speed")  # (Boots of Striding and Springing: 30 at least, armor or not)
        if boots:
            return max(base, boots[1])
        return base - 10 if need and self.abilities["STR"] < need else base

    @property
    def darkvision(self) -> int:
        sp = self.species_data
        seen = sp.get("lineages", {}).get(self.lineage or "", {}).get("darkvision", sp.get("darkvision", 0))
        seen = max(seen, 120) if "devil's sight" in self.invocations else seen
        for _, d, _ in self.magic_items():  # (Goggles of Night, a Robe of Eyes)
            seen = max(seen, d.get("darkvision", 0), seen + d.get("darkvision_plus", 0) if seen else
                       d.get("darkvision_plus", 0))
        return max(seen, 60) if self.not_dwarf_belt() else seen

    def passive(self, skill: str) -> int:
        return 10 + self.skill_bonus(skill)

    def gm_sheet(self) -> str:
        """The parts of the character sheet that rarely change, for the GM to judge scenes by."""
        sp = self.species_data
        t = rules.titled
        them = f" ({self.pronouns})" if self.pronouns else ""
        lines = [f"{self.name}{them}: {self.summary_line}. Proficiency bonus {signed(self.prof)}."]
        lines.append("Abilities: " + ", ".join(f"{ab} {self.score(ab)} ({signed(self.mod(ab))})"
                                               for ab in rules.ABILITIES))
        lines.append("Saving throws: " + ", ".join(
            f"{ab} {signed(self.save_bonus(ab))}" + ("*" if ab in self.save_profs else "") for ab in rules.ABILITIES)
            + "  (* proficient)")
        lines.append("Skills: " + ", ".join(
            f"{t(sk)} {signed(self.skill_bonus(sk))}"
            + ("**" if sk in self.expertise and sk in self.skill_profs else "*" if sk in self.skill_profs else "")
            for sk in rules.SKILLS) + "  (* proficient, ** expertise)")
        senses = [f"passive Perception {self.passive('perception')}", f"passive Insight {self.passive('insight')}",
                  f"passive Investigation {self.passive('investigation')}"]
        senses.append(f"darkvision {self.darkvision} ft" if self.darkvision else "no darkvision")
        lines.append(f"Senses: {', '.join(senses)}. Speed {self.speed} ft. Size {t(sp.get('size', 'medium'))}. "
                     f"Initiative {signed(self.initiative)}.")
        traits = list(sp.get("traits", []))
        if self.lineage:  # "Elven Lineage" -> "Elven Lineage (Wood Elf)"
            traits = [f"{tr} ({t(self.lineage)})" if tr.split()[-1] in ("Lineage", "Ancestry", "Legacy") else tr
                      for tr in traits]
        extras = [f"resistant to {', '.join(self.resist)} damage"] if self.resist else []
        if sp.get("save_adv_vs"):
            extras.append(f"advantage on saves against being {' or '.join(sp['save_adv_vs'])}")
        if sp.get("save_adv"):
            extras.append(f"advantage on {'/'.join(sp['save_adv'])} saves")
        lines.append(f"{t(self.species)} traits: {', '.join(traits)}" + (f" ({'; '.join(extras)})" if extras else "") + ".")
        feats = [f for lvl in range(1, self.level + 1) for f in C.features_at(self.cls, lvl)
                 if f != "Ability Score Improvement"]
        lines.append(f"{t(self.cls)} features: {', '.join(feats)}.")
        if self.feats:
            lines.append(f"Feats: {', '.join(t(f) for f in self.feats)}.")
        if self.masteries:
            lines.append("Weapon masteries: " + ", ".join(
                f"{t(w)} ({t(E.weapon(w)['mastery'])})" if E.weapon(w) else t(w) for w in self.masteries) + ".")
        cls = C.CLASSES[self.cls]
        armor = ", ".join(cls["armor"]) or "none"
        weapons = ", ".join(w.replace("martial-finesse-or-light", "martial (finesse or light)") for w in cls["weapons"])
        trained = f"Trained with armor: {armor}; weapons: {weapons}"
        bg = O.BACKGROUNDS.get(self.background or "", {})
        if bg.get("tool"):
            trained += f"; tools: {bg['tool']}"
        lines.append(trained + ".")
        worn = [f"{t(self.weapon)} in hand" if self.weapon else "no weapon in hand",
                f"{t(self.armor)} armor" if self.armor else "no armor"]
        if self.shield:
            worn.append("shield")
        lines.append(f"Equipped: {', '.join(worn)}.")
        if self.spells:
            lines.append(f"Spellcasting ({self.spell_ability}): spell save DC {self.spell_dc}, spell attack "
                         f"{signed(self.spell_attack)}. Spells: {', '.join(self.spells)}.")
        if self.backstory:
            lines.append(f"Backstory (story only, not rules): {self.backstory}")
        magic = [f"{it.name}: {I.describe(it.name)}" for it in self.inventory if I.find(it.name)]
        if magic:  # (what each does, and the words its powers take: use_item "gem of brightness flare"; here, not
            # in the turn-by-turn state, as it only changes when the items do)
            lines.append("Magic items carried (use_item takes a power's word after the name): " + " | ".join(magic))
        return "\n".join(lines)

    # ── Persistence ─────────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Character:
        from .fit import fit, fit_each  # (checks a hand-edited save's types)
        d = dict(d) if isinstance(d, dict) else fit(cls, d)
        if isinstance(d.get("race"), str):  # saves from before the 2024 rules
            d.setdefault("species", d.pop("race").lower())
        d = fit(cls, d)
        d["inventory"] = fit_each(Item, d.get("inventory", []))
        d["death"] = DeathSaves(**fit(DeathSaves, d.get("death", {})))
        ch = cls(**d)
        ch.sanitize()
        ch.fill_feat_grants()
        from . import spellbook
        spellbook.add_domain_spells(ch)  # (subclass spells added to the game since the save was made)
        return ch

    def fill_feat_grants(self) -> None:
        """Give a hero from an older save what their origin feats always promised: Skilled's three skills and
        Magic Initiate's two cantrips (the game used to hand out none and one)."""
        if "skilled" in self.feats:
            data = C.CLASSES[self.cls]
            usual = len(data["skills"]) + 2 + (1 if self.species_data.get("extra_skill") else 0)
            short = usual + 3 - len(self.skill_profs)
            if short > 0:
                self.skill_profs += skilled_picks(self.cls, self.skill_profs)[:min(3, short)]
        for f in self.feats:
            if f.startswith("magic initiate"):
                grant = O.MAGIC_INITIATE[f.split("(")[1].rstrip(")")]
                self.spells += [sp for sp in grant["cantrips"] if sp not in self.spells]

    def remember_backstory_names(self) -> None:
        """Add the names in the backstory to backstory_names (never taken out: see there)."""
        if not isinstance(self.backstory_names, list):
            self.backstory_names = []
        kept = [str(n).lower() for n in self.backstory_names if isinstance(n, str) and n.strip()]
        self.backstory_names = list(dict.fromkeys(kept + proper_names(self.backstory, self.name)))[
            :BACKSTORY_NAMES_MAX]

    def from_backstory(self, name: str) -> bool:
        """Is this person someone from the hero's backstory (now or ever)? Matched by name_key ("Sir Corwin")."""
        key = name_key(name)
        return bool(key) and key in set(self.backstory_names) | set(proper_names(self.backstory, self.name))

    def sanitize(self) -> None:
        """Pull values a hand-edited save could set out of range back into it, so editing the file can't give
        a score of 30, endless spell slots or a pile of extra HP. The limits are generous: real play never
        reaches them."""
        def clamp(v, lo, hi):
            return max(lo, min(hi, int(v)))
        self.name = " ".join(str(self.name).replace("[", "(").replace("]", ")").split())[:rules.NAME_MAX].strip() or "Hero"
        self.pronouns = clean_pronouns(self.pronouns) if self.pronouns else ""
        self.backstory = clean_backstory(self.backstory)
        self.remember_backstory_names()
        self.level = clamp(self.level, 1, 20)
        self.images = clamp(self.images, 0, 3) if isinstance(self.images, int) else 0
        self.choices = {str(k): v for k, v in self.choices.items() if isinstance(v, (str, int))
                        and not isinstance(v, bool)} if isinstance(self.choices, dict) else {}
        self.summons = [
            {"spell": e["spell"], "name": str(e["name"])[:40], "kind": str(e.get("kind", "")),
             "slot": clamp(e["slot"], S.SPELLS[e["spell"]]["level"] if e["spell"] in S.SPELLS else 0, 9),
             "choice": e.get("choice") if isinstance(e.get("choice"), str) else None, "hp": max(0, e["hp"]),
             "until": e.get("until") if isinstance(e.get("until"), (int, float)) else None}
            for e in (self.summons if isinstance(self.summons, list) else [])
            if isinstance(e, dict) and (S.SPELLS.get(str(e.get("spell")), {}).get("kind") in ("summon", "shape")
                                        or str(e.get("spell")) in I.ITEMS)
            and isinstance(e.get("name"), str) and isinstance(e.get("slot"), int) and isinstance(e.get("hp"), int)
            and not isinstance(e.get("hp"), bool)][:12]
        # XP up to one level ahead (a level-up cut off mid-popup), so an edited 10,000,000 can't jump you to 20
        self.xp = max(0, int(self.xp)) if self.level >= 19 else clamp(self.xp, 0, rules.XP_THRESHOLDS[self.level + 1] - 1)
        self.level = min(self.level, rules.level_for_xp(self.xp))  # levels only come from XP
        data = C.CLASSES[self.cls]
        self.subclass = data.get("subclass") if self.level >= 3 else None  # each class has one subclass here
        options = self._lineages()
        if self.lineage not in options:
            self.lineage = options[0] if options else None
        self.abilities = {ab: clamp(self.abilities.get(ab, 10), 1, 20) for ab in rules.ABILITIES}
        # the standard array (72 in all), +3 from the background and +2 for each Ability Score Improvement
        most = 72 + 3 + 2 * sum(lvl <= self.level for lvl in C.asi_levels(self.cls))
        while sum(self.abilities.values()) > most:
            top = max(self.abilities, key=self.abilities.get)
            self.abilities[top] -= 1
        self.aid = clamp(self.aid, 0, 40)  # Aid from a level 9 slot: +40
        if self.aid and "aid" not in self.effects:
            self.hp_max, self.aid = self.hp_max - self.aid, 0
        # the most HP a level can give: the hit die's top roll, CON, Tough and Dwarven Toughness, plus Aid
        most = self.level * (self.hit_die + max(0, self.mod("CON")) + 3) + max(0, int(self.aid))
        self.hp_max = clamp(self.hp_max, 1, most)
        self.hp = clamp(self.hp, 0, self.hp_max)
        self.temp_hp = clamp(self.temp_hp, 0, self.hp_max)
        self.hit_dice = clamp(self.hit_dice, 0, self.level)
        self.exhaustion = clamp(self.exhaustion, 0, 6)
        self.copper = clamp(self.copper, 0, 100 * rules.WEALTH_CAP[max(t for t in rules.WEALTH_CAP if t <= self.level)])
        slots = self.slots_max
        made = (list(self.made_slots) + [0] * 9)[:9]  # Font of Magic: up to level 5, a few at most
        self.made_slots = [clamp(int(n), 0, 4) if self.cls == "sorcerer" and i < 5 else 0 for i, n in enumerate(made)]
        self.slots_used = [clamp(u, 0, slots[i] + self.made_slots[i])
                           for i, u in enumerate((list(self.slots_used) + [0] * 9)[:9])]
        self.metamagic = [m for m in dict.fromkeys(self.metamagic) if m in C.METAMAGIC][:self.metamagic_count]
        self.invocations = [i for i in dict.fromkeys(self.invocations) if i in C.INVOCATIONS
                            and self.cls == "warlock" and C.INVOCATIONS[i][0] <= self.level][:self.invocation_count]
        self.shape = self.shape if ((self.shape in C.WILD_SHAPES and self.cls == "druid")
                                    or any(self.shape in shape_forms(s, self.level) for s in SHAPE_SPELLS)) else ""
        self.land = self.land if self.land in C.LAND_SPELLS else "arid"
        self.land_free = bool(self.land_free)
        self.used = {k: max(0, int(v)) for k, v in self.used.items()}
        self.feats = self._allowed_feats()
        # skills: the class's picks, two from the background and one from the species (three more for Skilled)
        most = len(data["skills"]) + 2 + 1 + (3 if "skilled" in self.feats else 0) + (
            3 if data.get("lore_skills") and self.level >= 3 else 0)  # (College of Lore's Bonus Proficiencies)
        self.skill_profs = [sk for sk in dict.fromkeys(self.skill_profs) if sk in rules.SKILLS][:most]
        # Only conditions and weapons the game knows (the screen looks each one up, and shows their names)
        self.conditions = [x for x in dict.fromkeys(self.conditions) if isinstance(x, str) and x in rules.CONDITIONS]
        self.condition_timers = {k: v for k, v in self.condition_timers.items() if k in self.conditions}
        self.masteries = [w for w in dict.fromkeys(self.masteries) if isinstance(w, str) and E.weapon(w)]
        self.expertise = [sk for sk in dict.fromkeys(self.expertise) if sk in self.skill_profs][:self._expertise_count()]
        self.save_profs = self._allowed_saves()
        self.inventory = [self._fair_item(i) for i in self.inventory if int(i.qty) > 0]
        for slot in ("armor", "weapon"):  # what's worn or held keeps up with any renamed item
            held = getattr(self, slot)
            if held and not self.find_item(held):
                setattr(self, slot, next((i.name for i in self.inventory if E.split_magic(i.name)[0] ==
                                          E.split_magic(held)[0]), None))
        self.death.successes = clamp(self.death.successes, 0, 3)
        self.death.failures = clamp(self.death.failures, 0, 3)
        # Charges: no more than the item holds (1 for a once-a-day spell; a Wind Fan counts its uses since dawn)
        self.charges = {str(k): max(0, min(v, I.charge_cap(k))) for k, v in (
            self.charges if isinstance(self.charges, dict) else {}).items()
            if isinstance(v, int) and not isinstance(v, bool) and any(i.name == k.split(": ")[0]
                                                                     for i in self.inventory)}
        # Only potion effects the game knows, each with a kind it comes in (the state clamps how long they last)
        kinds = {"giant strength": I.GIANT_POTIONS, "resistance": I.DAMAGE_TYPES}
        self.potions = {str(k): int(v) for k, v in (self.potions if isinstance(self.potions, dict) else {}).items()
                        if isinstance(v, int) and not isinstance(v, bool) and (
                            k in I.POTION_EFFECTS and k not in kinds or any(
                                k[len(b) + 2:-1] in ks for b, ks in kinds.items() if k.startswith(b + " (")
                                and k.endswith(")")))}

    def feat_source(self, feat: str) -> str:
        """Where a feat came from, for the player: the background ("acolyte"), the species ("human") or the class
        (a fighting style, or a feat taken instead of an Ability Score Improvement)."""
        if feat == O.BACKGROUNDS.get(self.background or "", {}).get("feat"):
            return self.background
        if feat == self.species_data.get("origin_feat"):
            return self.species
        return self.cls

    def _allowed_feats(self) -> list[str]:
        """The feats this hero could have: the background's and species' origin feats, the class's fighting style,
        and one for each Ability Score Improvement level reached."""
        bg = O.BACKGROUNDS.get(self.background or "", {}).get("feat")
        origin = {bg, self.species_data.get("origin_feat")} - {None}
        data = C.CLASSES[self.cls]
        styles = 1 if data.get("fighting_style") and self.level >= data.get("fighting_style_level", 1) else 0
        asis = sum(lvl <= self.level for lvl in C.asi_levels(self.cls))
        out = []
        for f in dict.fromkeys(self.feats):
            kind = O.FEATS.get(f, {}).get("category")
            if f in origin:
                origin.discard(f)
            elif kind == "fighting style" and styles:
                styles -= 1
            elif kind and asis:
                asis -= 1
            else:
                continue
            out.append(f)
        return out

    def _lineages(self) -> list[str]:
        """The lineages, ancestries or legacies this hero's species offers (empty if it has none)."""
        sp = self.species_data
        return list(sp.get("lineages") or sp.get("ancestries") or sp.get("legacies") or {})

    def _expertise_count(self) -> int:
        """Rogue: 2, and 2 more at level 6. Ranger: 1 at level 2 (Deft Explorer), 2 more at level 9."""
        if self.cls == "rogue":
            return 2 + (2 if self.level >= 6 else 0)
        if self.cls == "ranger":
            return (1 if self.level >= 2 else 0) + (2 if self.level >= 9 else 0)
        if self.cls == "bard":
            return (2 if self.level >= 2 else 0) + (2 if self.level >= 9 else 0)
        return 0

    def _allowed_saves(self) -> list[str]:
        """The class's saving throws, WIS and CHA for a level 15 rogue (Slippery Mind), and one from Resilient."""
        allowed = set(C.CLASSES[self.cls]["saves"]) | ({"WIS", "CHA"} if self.cls == "rogue" and self.level >= 15
                                                       else set())
        extra = 1 if "resilient" in self.feats else 0
        out = []
        for ab in dict.fromkeys(self.save_profs):
            if ab in allowed or (extra and ab in rules.ABILITIES):
                extra -= ab not in allowed
                out.append(ab)
        return out

    @staticmethod
    def _fair_item(item: Item) -> Item:
        """No magic bonus above +3, and no more than 20 of a potion, scroll or magic item in one stack (999 of
        anything else, goodberries included)."""
        base, bonus = E.split_magic(item.name)
        name = item.name if bonus <= 3 else f"{base} +3"
        rare = bonus or E.kind_of(name) in ("consumable", "scroll") and base != "goodberry"  # (they wither)
        return Item(name, max(1, min(int(item.qty), 20 if rare else 999)),
                    " ".join(str(item.note or "").split())[:ITEM_NOTE_MAX])


# Skills worth having for most heroes, best first: Skilled's picks when the player didn't choose (premades, old
# saves) come from the class's own list first, then from these.
USEFUL_SKILLS = ["perception", "insight", "athletics", "stealth", "persuasion", "investigation", "survival",
                 "medicine", "acrobatics", "deception", "intimidation", "arcana", "history", "nature", "religion",
                 "animal handling", "performance", "sleight of hand"]


def skilled_picks(cls: str, have: list[str]) -> list[str]:
    """Skills this hero doesn't have yet, in the order the Skilled feat would pick them for them."""
    mine = C.CLASSES[cls]["skill_choices"]
    order = [s for s in USEFUL_SKILLS if s in mine] + USEFUL_SKILLS
    return [s for s in dict.fromkeys(order) if s not in have]


def build_character(name: str, species: str, cls: str, abilities: dict[str, int], level: int = 1,
                    background: str = "soldier", background_bonus: dict[str, int] | None = None,
                    lineage: str | None = None, skills: list[str] | None = None,
                    species_skill: str | None = None, expertise: list[str] | None = None,
                    skilled: list[str] | None = None, masteries: list[str] | None = None, fighting_style: str | None = None,
                    background_gear: bool = True, buy: list[tuple[str, int]] | None = None) -> Character:
    """Make a character the 2024 way: class, then background (which raises ability scores), then species.

    abilities are the scores before the background's increase (e.g. the standard array 15,14,13,12,10,8).
    background_bonus: +2/+1 or +1/+1/+1 among the background's three abilities.
    """
    data = C.CLASSES[cls]
    bg = O.BACKGROUNDS[background]
    sp = O.species(species)
    scores = dict(abilities)
    bonus = background_bonus or {bg["abilities"][0]: 2, bg["abilities"][1]: 1}
    for ab, n in bonus.items():
        if ab not in bg["abilities"]:
            raise ValueError(f"The {background} background can't raise {ab}.")
        scores[ab] = min(20, scores[ab] + n)

    # Ability Score Improvements for levels already reached: +2 to the class's main ability.
    for lvl in sorted(C.asi_levels(cls)):
        if lvl <= level:
            _improve(scores, data["primary"])

    con = rules.modifier(scores["CON"])
    per_level = data["hp_per_level"] + con + sp.get("hp_per_level", 0)
    hp = max(1, data["hit_die"] + con + sp.get("hp_per_level", 0) + (level - 1) * per_level)
    if cls == "sorcerer" and level >= 3:
        hp += level  # Draconic Resilience: +1 HP per sorcerer level

    skill_list = list(skills or data["skills"])
    if not skills:  # the class's usual picks: one the background already gives is swapped for another choice
        spare = [s for s in data["skill_choices"] if s not in skill_list and s not in bg["skills"]]
        skill_list = [spare.pop(0) if s in bg["skills"] and spare else s for s in skill_list]
    for s in bg["skills"]:
        if s not in skill_list:
            skill_list.append(s)
    if level >= 3 and data.get("primal_knowledge"):  # Barbarian: one more skill at level 3
        skill_list += [s for s in data["primal_knowledge"] if s not in skill_list][:1]
    lore = data.get("lore_skills") if level >= 3 else None  # College of Lore: three more at level 3
    if sp.get("keen_senses"):
        pick = species_skill or next((s for s in sp["keen_senses"] if s not in skill_list), sp["keen_senses"][0])
        if pick not in skill_list:
            skill_list.append(pick)
    elif sp.get("extra_skill") and species_skill and species_skill not in skill_list:
        skill_list.append(species_skill)
    if lore:
        skill_list += [s for s in lore if s not in skill_list][:3]
    if "skilled" in (bg["feat"], sp.get("origin_feat")):  # Skilled: three more of your choice
        picks = [s for s in dict.fromkeys(skilled or []) if s in rules.SKILLS and s not in skill_list][:3]
        skill_list += picks + skilled_picks(cls, skill_list + picks)[:3 - len(picks)]

    weapons = list(data["weapons"])
    feats = [bg["feat"]]
    if sp.get("origin_feat"):
        feats.append(sp["origin_feat"])
    style = fighting_style or data.get("fighting_style")
    if style and level >= data.get("fighting_style_level", 1):
        feats.append(style)
    if cls == "cleric" and data.get("divine_order") == "protector":
        weapons.append("martial")  # heavy armor training comes from Character.armor_training

    spells = list(data["spells"])
    for feat in feats:
        if feat.startswith("magic initiate"):
            grant = O.MAGIC_INITIATE[feat.split("(")[1].rstrip(")")]
            spells += [s for s in grant["cantrips"] + [grant["spell"]] if s not in spells]

    kit = data["kit"]
    ch = Character(
        name=" ".join(name.split())[:rules.NAME_MAX].strip() or "Hero", species=O.species_key(species), cls=cls,
        level=level, abilities=scores,
        hp=hp, hp_max=hp, xp=rules.XP_THRESHOLDS[level - 1], hit_dice=level,
        skill_profs=skill_list, save_profs=list(data["saves"]), weapon_profs=weapons,
        armor=kit["armor"], shield=kit["shield"], weapon=kit["weapon"],
        copper=kit["gold"] * 100, spells=spells,
        lineage=lineage, background=background, subclass=data.get("subclass") if level >= 3 else None,
        feats=feats, expertise=list(expertise if expertise is not None else data.get("expertise", [])),
        masteries=list(masteries or data.get("default_masteries", []))[:C.mastery_count(cls, level)],
        metamagic=list(C.METAMAGIC)[:C._by_level(C.METAMAGIC_COUNT, level, 0)] if cls == "sorcerer" else [],
        invocations=[i for i, (need, _) in C.INVOCATIONS.items() if need <= level][
            :C._by_level(C.INVOCATION_COUNT, level, 0)] if cls == "warlock" else [],
        heroic_inspiration=bool(sp.get("heroic_inspiration")),
    )
    ch.expertise = ch.expertise[:ch._expertise_count()]  # (a bard's comes at level 2)
    if kit["armor"]:
        ch.add_item(kit["armor"])
    if kit["shield"]:
        ch.add_item("shield")
    for item, qty in kit["items"]:
        ch.add_item(item, qty)
    if background_gear:
        for item, qty in bg["kit"]:
            ch.add_item(item, qty)
        ch.copper += bg["gold"] * 100
    else:
        ch.copper += 50 * 100  # the background's 50 GP option
    for item, cost_gp in buy or []:
        ch.add_item(item)
        ch.copper -= cost_gp * 100
    from . import spellbook  # (imported here: it needs the game state module)
    spellbook.fill(ch)
    return ch


def _improve(scores: dict[str, int], ability: str) -> None:
    room = 20 - scores[ability]
    scores[ability] += min(2, room)


# Ready-to-play level 3 heroes, one per class: (name, one-line pitch, build_character arguments). Each uses the
# 2024 standard array (15, 14, 13, 12, 10, 8) before the background's +2/+1, and took the background's 50 GP
# instead of its gear to buy a Potion of Healing.
PRONOUNS = ("she/her", "he/him", "they/them")  # the choices offered; players can also type their own
PRONOUN_WORD_MAX = 15


BACKSTORY_MAX = 400  # characters: a few sentences, so it doesn't crowd the GM's context
BACKSTORY_NAMES_MAX = 40
# Words in a name that aren't the name itself ("Old Hob", "Sir Brannoc", "Captain Elsa Vey").
TITLE_WORDS = {"the", "a", "an", "old", "young", "sir", "ser", "dame", "lady", "lord", "master", "mistress", "captain",
               "sergeant", "brother", "sister", "father", "mother", "aunt", "uncle", "cousin", "granny", "gran",
               "grandpa", "grandma", "mister", "mr", "mrs", "miss", "ms", "madam", "doctor", "king", "queen",
               "prince", "princess", "elder", "little", "big"}
# Capitalised words in a backstory that aren't names (they start a sentence, mostly).
NOT_NAMES = TITLE_WORDS | {
    "i", "my", "me", "mine", "we", "our", "he", "she", "they", "it", "his", "her", "their", "its", "them", "you",
    "your", "this", "that", "these", "those", "there", "here", "then", "now", "when", "while", "after", "before",
    "since", "until", "once", "but", "and", "or", "so", "yet", "because", "though", "although", "if", "as", "at",
    "in", "on", "of", "for", "from", "with", "by", "to", "into", "about", "years", "one", "two", "three", "every",
    "all", "no", "not", "never", "ever", "still", "some", "many", "most", "both", "each", "only", "even", "also",
    "just", "long", "last", "first", "later", "soon", "what", "who", "where", "why", "how", "raised", "born",
    "grew", "left", "lost", "found", "today", "someday", "one day"}


def name_key(name: str) -> str:
    """What a person's name is known by: its first proper name, past any title ("Old Hob" -> "Hob", "Sir Brannoc
    of Hale" -> "Brannoc"), or for a description the words past "the" ("the miller's son"). Lower case."""
    words = re.findall(r"[^\W\d_][\w'’-]*", str(name or ""))
    proper = [w for w in words if w[0].isupper() and w.lower() not in TITLE_WORDS]
    if proper:
        return re.sub(r"['’]s$", "", proper[0]).lower()
    return " ".join(w for w in words if w.lower() not in ("the", "a", "an")).lower()


def proper_names(text: str, skip: str = "") -> list[str]:
    """The names in a backstory: its capitalised words that aren't titles or ordinary words, lower case, without
    the hero's own name (skip). "My old friend Corwin taught me fire" -> ["corwin"]."""
    own = {w.lower() for w in re.findall(r"[^\W\d_]+", skip)}
    found = (re.sub(r"['’]s$", "", w) for w in re.findall(r"[^\W\d_][\w'’-]*", str(text or ""))
             if w[0].isupper())
    return list(dict.fromkeys(w.lower() for w in found if w.lower() not in NOT_NAMES | own))


def clean_backstory(text) -> str:
    """The player's backstory on one line, cut to BACKSTORY_MAX characters (at a word, if it's too long)."""
    text = " ".join(str(text or "").split())
    if len(text) > BACKSTORY_MAX:
        text = text[:BACKSTORY_MAX].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return text


def clean_pronouns(text: str) -> str:
    """The player's own pronouns tidied up: " Xe / Xem " -> "xe/xem". "" if it isn't a few short words split by
    slashes (letters, with ' or - inside), so a stray sentence or markup can't end up on the sheet."""
    parts = [" ".join(p.split()).lower() for p in str(text).split("/")]
    ok = 1 <= len(parts) <= 4 and all(
        p and len(p) <= PRONOUN_WORD_MAX and p[0].isalpha() and all(c.isalpha() or c in "'-" for c in p)
        for p in parts)
    return "/".join(parts) if ok else ""


PREMADES: dict[str, tuple[str, str, dict]] = {
    "fighter": (
        "Brakka Stonehide",
        ("Goliath fighter. A tough front-line warrior with a greatsword who shrugs off blows. "
         "The easiest to play."),
        {"pronouns": "he/him",
         "backstory": ("Held a mountain pass for three winters with a mercenary company that was paid to leave and "
                       "didn't. Carries the company's broken banner, and still owes its captain a debt that was "
                       "never named."),
         "species": "goliath", "lineage": "stone", "background": "soldier", "background_bonus": {"STR": 2, "CON": 1},
         "abilities": {"STR": 15, "DEX": 13, "CON": 14, "INT": 8, "WIS": 12, "CHA": 10}},
    ),
    "ranger": (
        "Thalia Brightwind",
        ("Wood elf ranger. An archer and tracker: deadly at range, quiet in the woods, with a little "
         "nature magic."),
        {"pronouns": "she/her",
         "backstory": ("Scouted for a border legion until a patrol walked into an ambush the scouts had been told "
                       "was clear. Has been tracking the officer who gave that order ever since."),
         "species": "elf", "lineage": "wood elf", "background": "soldier", "background_bonus": {"DEX": 2, "CON": 1},
         "abilities": {"STR": 12, "DEX": 15, "CON": 13, "INT": 8, "WIS": 14, "CHA": 10},
         "skills": ["perception", "stealth", "survival"], "species_skill": "insight", "expertise": ["stealth"],
         "masteries": ["scimitar", "shortsword"], "fighting_style": "archery"},
    ),
    "rogue": (
        "Pip Underbough",
        "Halfling rogue. Quick and sneaky: big Sneak Attack damage, the best at skills, and hard to pin down.",
        {"pronouns": "he/him",
         "backstory": ("Grew up picking pockets in a river town's market for a fence called Old Mags. Left owing her"
                       " a share of the best job they ever pulled, and the share was spent long ago."),
         "species": "halfling", "background": "criminal", "background_bonus": {"DEX": 2, "CON": 1},
         "abilities": {"STR": 8, "DEX": 15, "CON": 14, "INT": 12, "WIS": 13, "CHA": 10}},
    ),
    "wizard": (
        "Mira Thistlewick",
        "Gnome wizard. Powerful spells (fire, force and thunder) but fragile: stay back and think ahead.",
        {"pronouns": "she/her",
         "backstory": ("Apprenticed to a tinkering wizard whose workshop burned down one night with the master's "
                       "spellbook inside. Not convinced it was an accident, and keeps the half-melted key from the "
                       "door."),
         "species": "gnome", "lineage": "rock gnome", "background": "sage", "background_bonus": {"INT": 2, "CON": 1},
         "abilities": {"STR": 8, "DEX": 13, "CON": 14, "INT": 15, "WIS": 12, "CHA": 10}},
    ),
    "cleric": (
        "Tamsin Ironvow",
        "Dwarf cleric. A sturdy healer in armor with a shield: heals, protects, and burns undead.",
        {"pronouns": "she/her",
         "backstory": ("Raised in a mountain temple of the forge god that was abandoned when its mine flooded. "
                       "Searching for the temple's lost relic, a hammer said to ring true in the presence of lies."),
         "species": "dwarf", "background": "acolyte", "background_bonus": {"WIS": 2, "CHA": 1},
         "abilities": {"STR": 13, "DEX": 10, "CON": 14, "INT": 8, "WIS": 15, "CHA": 12}},
    ),
    "barbarian": (
        "Rook Embertusk",
        "Orc barbarian. Fights without armor and Rages to hit harder and shrug off blows. Hard to put down.",
        {"pronouns": "they/them",
         "backstory": ("The last of a raiding band scattered by a winter storm in the northern hills. Swore an oath "
                       "at the fire to find the others, and keeps a bone token from each one."),
         "species": "orc", "background": "soldier", "background_bonus": {"STR": 2, "CON": 1},
         "abilities": {"STR": 15, "DEX": 14, "CON": 13, "INT": 8, "WIS": 12, "CHA": 10},
         "skills": ["perception", "survival"]},
    ),
    "paladin": (
        "Corwin Ashford",
        ("Human paladin. A knight in heavy armor with a shield: smites foes with holy light, heals with a touch, "
         "and protects."),
        {"pronouns": "he/him",
         "backstory": ("The younger child of a minor noble house, sworn to a holy order to escape a marriage "
                       "arranged for land. The family still writes, asking for a return home before the money runs "
                       "out."),
         "species": "human", "background": "acolyte", "background_bonus": {"CHA": 2, "WIS": 1},
         "abilities": {"STR": 15, "DEX": 10, "CON": 13, "INT": 8, "WIS": 12, "CHA": 14},
         "skills": ["athletics", "intimidation"], "species_skill": "perception"},
    ),
    "sorcerer": (
        "Sorva Flamecrest",
        ("Dragonborn sorcerer. Born with dragon magic in her blood: fire spells, bent and sped up with "
         "Metamagic, and tougher than she looks."),
        {"pronouns": "she/her",
         "backstory": ("The dragon magic woke during a fever as a child and set the family's barn on fire. A red "
                       "dragon is said to have watched from the hills that night, and the dreams of wings have never"
                       " stopped."),
         "species": "dragonborn", "lineage": "red", "background": "acolyte", "background_bonus": {"CHA": 2, "WIS": 1},
         "abilities": {"STR": 8, "DEX": 13, "CON": 14, "INT": 10, "WIS": 12, "CHA": 15},
         "skills": ["arcana", "intimidation"]},
    ),
    "bard": (
        "Wren Larkspur",
        ("High elf bard. Inspires friends, mocks foes into missing, and knows a bit of everything; magic that "
         "charms, heals and confounds."),
        {"pronouns": "they/them",
         "backstory": ("Toured the cities with a travelling theatre troupe until its lead player vanished with the "
                       "takings and the only copy of a play everyone wanted. Collects songs, and rumours of that "
                       "face."),
         "species": "elf", "lineage": "high elf", "background": "acolyte", "background_bonus": {"CHA": 2, "WIS": 1},
         "abilities": {"STR": 8, "DEX": 14, "CON": 13, "INT": 10, "WIS": 12, "CHA": 15},
         "skills": ["performance", "persuasion", "deception"], "species_skill": "perception",
         "expertise": ["performance", "persuasion"]},
    ),
    "monk": (
        "Kestra Vane",
        ("Human monk. Fights with fists and feet, fast and hard to pin down: a flurry of blows, slipping away "
         "in a blur, and catching arrows out of the air (a stunning strike comes at level 5)."),
        {"pronouns": "she/her",
         "backstory": ("Was a thief in a city gang until a monastery took in a half-starved runaway with a broken "
                       "arm. Left the monastery to find a former partner in crime, who still has the gang's ledger."),
         "species": "human", "background": "criminal", "background_bonus": {"DEX": 2, "CON": 1},
         "abilities": {"STR": 10, "DEX": 15, "CON": 13, "INT": 8, "WIS": 14, "CHA": 12},
         "skills": ["acrobatics", "insight"], "species_skill": "perception"},
    ),
    "warlock": (
        "Malric Ashgrave",
        ("Tiefling warlock with a fiend for a patron. Blasts foes with crackling eldritch beams, curses them with "
         "Hex, and grows tougher with every kill."),
        {"pronouns": "he/him",
         "backstory": ("Made a pact with a fiend while dying of plague in a temple sickhouse, and woke up cured. The"
                       " priests who nursed that recovery don't know what was promised, and the fiend has not yet "
                       "asked for payment."),
         "species": "tiefling", "lineage": "infernal", "background": "acolyte",
         "background_bonus": {"CHA": 2, "WIS": 1},
         "abilities": {"STR": 8, "DEX": 14, "CON": 13, "INT": 12, "WIS": 10, "CHA": 15},
         "skills": ["deception", "intimidation"]},
    ),
    "druid": (
        "Fen Thornwhistle",
        ("Forest gnome druid. Talks to animals and turns into one (a wolf, a panther...), and casts nature magic "
         "that heals, tangles and burns."),
        {"pronouns": "he/him",
         "backstory": ("Tended a stone circle in the old forest with a circle of druids, until loggers felled the "
                       "grove's oldest oak. The others went quiet and scattered; the forest still whispers for "
                       "someone to set it right."),
         "species": "gnome", "lineage": "forest gnome", "background": "sage", "background_bonus": {"WIS": 2, "CON": 1},
         "abilities": {"STR": 8, "DEX": 13, "CON": 14, "INT": 12, "WIS": 15, "CHA": 10},
         "skills": ["nature", "perception"]},
    ),
}


def premade(cls: str = "ranger", name: str | None = None) -> Character:
    """A ready-to-play level 3 hero for jumping straight in (see PREMADES). The default is Thalia Brightwind,
    a Wood Elf Hunter ranger who fights with a longbow (Archery) or a scimitar and shortsword together."""
    default_name, _, kw = PREMADES[cls]
    kw = dict(kw)
    pronouns, backstory = kw.pop("pronouns"), kw.pop("backstory", "")
    ch = build_character(name or default_name, kw.pop("species"), cls, kw.pop("abilities"), level=3,
                         background_gear=False, buy=[("potion of healing", 50)], **kw)
    ch.pronouns = pronouns  # (the player is asked when they name the hero, so this is only the starting choice)
    ch.backstory = backstory  # (the player can change it with /backstory)
    ch.remember_backstory_names()
    return ch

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
    timers: dict[str, int] = field(default_factory=dict)  # condition -> rounds left
    status: str = "active"  # active | dead | knocked out | fled | surrendered | down (an ally at 0 HP)
    range: str = "close"  # close (within reach of the player) | far
    reaction_used: bool = False
    prefers: str = ""  # "melee": charges in even when it could shoot
    ctype: str = ""  # creature type: beast, fey, undead, fiend...
    size: str = "medium"  # tiny, small, medium, large, huge, gargantuan
    speed: int = 30  # feet per move
    saves: dict[str, int] = field(default_factory=dict)  # save bonuses that differ from the ability modifier
    traits: list[str] = field(default_factory=list)  # pack tactics, undead fortitude, rampage...
    specials: list[dict] = field(default_factory=list)  # recharge abilities like a spider's Web
    sequence: list[str] = field(default_factory=list)  # a Multiattack's attacks in order ("one Bite and one Claw")
    fly: int = 0  # flying speed in feet (0: it can't fly)
    hover: bool = False  # it stays up even when it can't move
    condition_immune: list[str] = field(default_factory=list)
    person: str = ""  # their name on the People list, if this enemy is someone the player has met
    cover: str = ""  # "half" or "three-quarters": behind something solid, against attacks from out of reach
    flags: dict[str, list] = field(default_factory=dict)  # short effects: sapped, vexed, guided, slowed, burning...
    save_ends: dict[str, list] = field(default_factory=dict)  # condition -> [ability, DC, spell]: repeat the save
    used: list[str] = field(default_factory=list)  # once-per-day abilities spent
    concentrating: str = ""  # the spell it's keeping going (a spirit naga's Hold Person)
    regen: int = 0  # Regeneration: HP back at the start of each of its turns (an oni: 10)
    swim: int = 0  # swimming speed in feet (0: it swims at half its speed, and fights clumsily underwater)
    temp_hp: int = 0  # temporary HP (a unicorn's Shimmering Shield): lost first
    legendary: list[dict] = field(default_factory=list)  # legendary actions, one after another creature's turn
    legendary_uses: int = 0  # how many a round (regained at the start of its turn)
    legendary_left: int = 0
    resist_left: int = 0  # Legendary Resistance: fails it can turn into successes this fight
    ally: bool = False  # a companion fighting on the player's side; the app runs its turns
    true_form: dict = field(default_factory=dict)  # Polymorph: its own stats, while it's a beast ("form": which)

    @property
    def aloft(self) -> bool:
        """Up in the air, out of reach of anyone on the ground: a flyer that isn't within reach. Knocked prone or
        unable to move, it falls (unless it hovers)."""
        from . import rules
        grounded = not self.hover and ("prone" in self.conditions or rules.cannot_move(self.conditions))
        return bool(self.fly) and self.range == "far" and not grounded

    @property
    def ready_attacks(self) -> list[dict]:
        """Its attacks, without one that has to recharge first (an ape's Rock)."""
        return [a for a in self.attacks if a.get("ready", True)]

    @property
    def melee_attack(self) -> dict | None:
        return next((a for a in self.ready_attacks if not a.get("ranged") and not a.get("instead")), None)

    @property
    def ranged_attack(self) -> dict | None:
        return next((a for a in self.ready_attacks if a.get("ranged") or a.get("thrown")), None)

    def save_bonus(self, ability: str) -> int:
        limbless = 2 * self.flags["limbless"][1] if "limbless" in self.flags else 0  # (a troll missing limbs)
        return self.saves.get(ability, self.mods.get(ability, 0)) - limbless

    @property
    def bloodied(self) -> bool:
        return self.hp <= self.hp_max // 2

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
    moves_left: int = 1
    underwater: bool = False  # a fight in the water: weapons drag, fire is weak, the hero holds their breath
    breath: int = 0  # (underwater) the hero's turns of breath left before they start to drown
    drowned: int = 0  # exhaustion levels from drowning, gone once they can breathe again
    disengaged: bool = False
    tactical_shift: bool = False  # Fighter level 5: the next move after Second Wind provokes no opportunity attacks
    reaction_used: bool = False
    attack_action: bool = False  # took the Attack action this turn (needed for an off-hand attack)
    main_weapon: str | None = None
    light_attacked: bool = False  # attacked with a Light weapon this turn (allows the extra attack)
    extra_attack_used: bool = False  # the Light property's extra attack, once per turn
    slot_spell_cast: bool = False  # 2024: only one spell slot per turn
    extra_actions: int = 0  # Action Surge
    haste_action: bool = False  # Haste: one more action this turn (one attack, Dash, Disengage, Hide or Utilize)
    moved: bool = False
    stepped: bool = False  # moved to another place this turn (not just stood up): out of a Moonbeam
    dodging: bool = False
    sworn: str = ""  # an Oathbow's sworn enemy (its id)
    defender_ac: int = 0  # AC moved from a Defender's bonus, until the hero's next turn
    dancing: int = 0  # a Dancing Sword's attacks left in the air (0: in hand)
    scintillating: int = 0  # a Robe of Scintillating Colors: hero turn-ends left with attacks on them at Disadvantage
    hurt_since_turn: bool = False  # the hero took damage since their turn began (a Cloak of Displacement stops)
    player_cover: str = ""  # "half" or "three-quarters": where the hero stands, until they move
    reckless: bool = False  # Reckless Attack this turn: Advantage on Strength attacks...
    exposed: bool = False  # ...and attacks against the hero have Advantage until their next turn
    off_balance: bool = False  # the hero's next attack roll before their next turn ends: Disadvantage (an ettin)
    marked_by: str = ""  # the next attack on the hero has Advantage, until this monster's next turn (a worg's Bite)
    swallowed_by: str = ""  # the monster that has swallowed the hero (a giant toad)
    rage_fed: bool = False  # the hero attacked or forced a save this turn, which keeps a Rage going
    spare: bool = False  # /spare: the hero fights to knock foes out; a melee hit that drops one leaves them out cold
    smite_with: str = ""  # a smite spell said beforehand (Searing Smite): the next melee hit this turn casts it
    smite: int = 0  # Divine Smite said beforehand: the slot level for the next melee hit this turn (-1: the free one)
    steady_aim: bool = False
    still: bool = False  # Steady Aim: speed 0 for the rest of the turn, even after a Dash
    player_turns: int = 0  # counts the player's turns, for "until your next turn" effects
    turns_begun: int = 0  # every turn started this fight (anyone's): joining mid-turn doesn't change it
    once: dict[str, int] = field(default_factory=dict)  # once-per-turn features -> turns_begun when used
    thrown: list[str] = field(default_factory=list)  # thrown weapons to pick up after the fight
    ammo_used: dict[str, int] = field(default_factory=dict)  # arrows, bolts... shot this fight
    readied: list[str] = field(default_factory=list)  # allies standing their ground with an attack readied (ids)
    playing: str = ""  # a companion whose turn the player is playing now (their id), waiting for their commands
    ally_attacks: int = 0  # ...and the attacks they have left this turn (their Multiattack)
    ally_acted: bool = False  # ...and whether they've done anything yet (Ready takes the whole action)
    hit_hero: str = ""  # the monster that last attacked the hero (a companion told to guard them goes for it)
    quest: str = ""  # the quest this fight is part of (the GM's call): its diary gets how the fight ended

    def current(self) -> Combatant:
        return self.combatants[self.turn]

    @property
    def is_player_turn(self) -> bool:
        return bool(self.combatants) and self.current().is_player

    def enemies(self) -> list[Combatant]:
        return [c for c in self.combatants if not c.is_player and not c.ally]

    def allies(self) -> list[Combatant]:
        return [c for c in self.combatants if c.ally]

    def active_allies(self) -> list[Combatant]:
        return [c for c in self.allies() if c.active]

    def active_enemies(self) -> list[Combatant]:
        return [c for c in self.enemies() if c.active]

    def once_per_turn(self, key: str) -> bool:
        """True (and marks it used) if a once-per-turn feature hasn't been used this turn."""
        if self.once.get(key) == self.turns_begun:
            return False
        self.once[key] = self.turns_begun
        return True

    def far_enemies(self) -> list[Combatant]:
        return [c for c in self.active_enemies() if c.range == "far"]

    def close_enemies(self) -> list[Combatant]:
        """Active enemies within reach of the player."""
        return [c for c in self.active_enemies() if c.range == "close"]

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
        words = set(q.split())
        for test in (lambda c: c.id == q or c.name.lower() == q,
                     lambda c: c.name.lower().startswith(q),
                     lambda c: q in c.name.lower(),
                     lambda c: words <= set(c.name.lower().split())):  # "goblin 2" -> "Goblin Warrior 2"
            hits = [c for c in alive if test(c)]
            if hits:
                return hits[0]
        return None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Encounter:
        from .fit import fit, fit_each  # (checks a hand-edited save's types)
        d = fit(cls, d)
        d["combatants"] = fit_each(Combatant, d.get("combatants", []))
        return cls(**d)

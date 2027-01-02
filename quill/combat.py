"""Combat: initiative, turns, attacks, spells and monster turns, all run locally (2024 fifth edition rules).

Distance is kept simple. Each enemy is either "close" (within the player's reach) or "far"
(about 30 feet off: you need a bow, a thrown weapon or a spell). A melee monster at far moves
in and attacks; one slowed below 30 feet has to Dash, so it arrives without attacking.
"""

from __future__ import annotations

import contextlib
import copy
import re

from rich.markup import escape as escape_markup

from . import actions, backup, duel, hacking, naming, rules
from . import weapons as W
from . import wondrous as WI
from .actions import d20_test, gm_notes, with_notes
from .character import cr_number, monster_form, shape_forms
from .data import classes as C
from .data import equipment as E
from .data import items as I
from .data import monsters as M
from .data import spells as S
from .data.monster_skills import SKILLS as MONSTER_SKILLS
from .dice import Dice, DiceError, has_minus, signed
from .dice import average as average_dice
from .dice import highest as highest_roll
from .dice import parse as parse_dice
from .encounter import Combatant, Encounter
from .events import Event, error, info
from .rules import titled
from .state import ORDERS, Companion, GameState, order_text

HIT = "[b #9ece6a]HIT[/]"
MISS = "[dim]MISS[/dim]"
CRIT = "[b #e0af68]CRITICAL HIT![/]"

_spend = actions.spend  # shared with item use and equipping
# Protection from Evil and Good: creature types that attack you at Disadvantage
PROTECTED_FROM = ("aberration", "celestial", "elemental", "fey", "fiend", "undead")


# ── Starting & ending ───────────────────────────────────────────────────────

def _an(atk: dict) -> str:
    """An attack's name as this world shows it (a Mace is a Heavy baton in Solace Bay)."""
    return naming.shown(atk["name"])


def _cr_value(cr: str) -> float:
    num, _, den = str(cr).partition("/")
    return int(num) / int(den or 1)


# The least damage a round a monster of each CR deals (the classic monster-building table).
CR_DAMAGE = {"0": 0, "1/8": 2, "1/4": 4, "1/2": 6, "1": 9, "2": 15, "3": 21, "4": 27, "5": 33, "6": 39, "7": 45,
             "8": 51, "9": 57, "10": 63, "11": 69, "12": 75, "13": 81, "14": 87, "15": 93, "16": 99, "17": 105,
             "18": 111, "19": 117, "20": 123, "21": 141, "22": 159, "23": 177, "24": 195, "25": 213, "26": 231,
             "27": 249, "28": 267, "29": 285, "30": 303}


def _custom_cr(cr: str, hp: int, attack_bonus: int = 3, damage: str = "1d6+1", attacks: int = 1,
               reaches: bool = True) -> str:
    """A made-up monster's CR, for its XP: no more than its HP backs up (every monster in the list has at
    least 10 HP per CR), and no more than one step above what its damage backs up, so a 1 HP "dummy" or a
    harmless sleeping giant can't be worth a CR 8 monster's XP."""
    ladder = sorted(rules.CR_XP, key=_cr_value)
    cr = {"0.125": "1/8", "0.25": "1/4", "0.5": "1/2"}.get(str(cr).strip(), str(cr).strip())  # (decimal CRs)
    cr = cr if cr in rules.CR_XP else "1/4"
    by_hp = max((c for c in ladder if _cr_value(c) <= hp / 10), key=_cr_value, default="0")
    try:  # (a melee-only creature that can't move can't hurt anyone who stays out of reach)
        per_round = max(0.0, average_dice(damage)) * max(1, attacks) if reaches else 0.0
    except DiceError:
        per_round = 0.0
    hits = min(0.95, max(0.05, (attack_bonus + 6) / 20)) / 0.5  # how often it hits AC 15, against a +4 attacker
    by_damage = max((c for c in CR_DAMAGE if CR_DAMAGE[c] <= per_round * hits), key=_cr_value)
    by_damage = ladder[min(len(ladder) - 1, ladder.index(by_damage) + 1)]
    return min(cr, by_hp, by_damage, key=_cr_value)


def _dice_or(expr, default: str) -> str:
    try:
        parse_dice(str(expr))
        return str(expr)
    except DiceError:
        return default


def _partner_joins(state: GameState, dice: Dice, enc: Encounter, surprise: str) -> list[Event]:
    """The hero's partner (a second hero) fights too, with their own initiative and turns, unless they're knocked
    out. Each takes their own turns: the game acts as whoever's turn it is."""
    partner = state.the_partner
    if not partner or partner.hp <= 0:
        return []
    enc.other = {}  # (the partner's turn fields start fresh, like the hero's)
    sources = [-1 if surprise == "player_surprised" else 0, 1 if "invisible" in partner.conditions else 0,
               1 if partner.subclass == "champion" and partner.level >= 3 else 0,
               1 if partner.cls == "barbarian" and partner.level >= 7 else 0,
               1 if partner.item_adv("initiative") else 0, partner.armor_penalty("DEX")]
    was, state.encounter = state.encounter, enc  # (act_as swaps the fight's fields: it needs the fight)
    with state.acting_as("partner"):
        partner.spell_swaps = 0
        r, notes = d20_test(state, dice, partner.initiative_parts(), rules.combine(*sources), bless=False,
                            label=f"{partner.name}'s initiative (who goes first)")
    state.encounter = was
    enc.combatants.append(Combatant(id="partner", name=partner.name, initiative=r.total, dex_mod=partner.initiative,
                                    is_player=True))
    return [Event("roll", with_notes(f"🎲 [b]{escape_markup(partner.name)}'s initiative[/b] · {r.detail()}", notes),
                  f"{partner.name} (the partner) fights too, with their own turns")]


def make_monster(kind: str, name: str, cid: str, custom: dict | None = None, base: dict | None = None) -> Combatant:
    if base:  # (a summoned creature's stat block, made for this casting)
        pass
    elif custom:
        given = custom.get("damage")  # (a gun's own damage, unless the GM gave one)
        custom = {**custom, "damage": _dice_or(custom.get("damage", "1d6+1"), "1d6+1")}  # (an old save's bad dice)
        hp = max(1, int(custom.get("hp", 10)))
        reaches = bool(custom.get("ranged")) or int(custom.get("speed", 30)) > 0
        cr = _custom_cr(custom.get("cr", "1/4"), hp, int(custom.get("attack_bonus", 3)),
                        str(custom.get("damage", "1d6+1")), int(custom.get("multiattack", 1)), reaches)
        base = {
            "name": name, "ac": int(custom.get("ac", 12)), "hp": hp,
            "cr": cr, "type": custom.get("type", ""),
            "abilities": {"DEX": int(custom.get("dex", 10))},
            "attacks": [{"name": custom.get("attack_name", "Attack"), "bonus": int(custom.get("attack_bonus", 3)),
                         "damage": custom.get("damage", "1d6+1"), "type": custom.get("damage_type", "bludgeoning"),
                         "ranged": bool(custom.get("ranged", False))}],
            "multiattack": int(custom.get("multiattack", 1)),
            "traits": [t for t in custom.get("traits", []) if t in ("pack tactics",)],
            "size": str(custom.get("size", "medium")).lower(), "speed": max(0, int(custom.get("speed", 30))),
        }
        gun = naming.clean(str(custom.get("gun") or ""))
        if E.WEAPONS.get(gun, {}).get("reload"):  # (a modern gun: its shots counted, reloaded with a bonus action)
            w = E.WEAPONS[gun]
            dex = rules.modifier(int(custom.get("dex", 10)))
            base["attacks"] = [{**base["attacks"][0], "name": custom.get("attack_name") or titled(gun),
                                "damage": custom["damage"] if given else f"{w['damage']}{dex:+d}",
                                "type": custom.get("damage_type", "piercing"),
                                "ranged": True, "gun": gun, "reload": w["reload"]}]
    else:
        base = M.MONSTERS[kind]
    mods = {ab: rules.modifier(base["abilities"].get(ab, 10)) for ab in rules.ABILITIES}
    return Combatant(
        id=cid, name=name, kind=kind, hp=base["hp"], hp_max=base["hp"], ac=base["ac"],
        dex_mod=mods["DEX"], mods=mods, attacks=[dict(a) for a in base["attacks"]],
        multiattack=base.get("multiattack", 1), xp=base.get("xp", rules.CR_XP.get(base["cr"], 0)),
        resist=list(base.get("resist", [])), immune=list(base.get("immune", [])),
        vulnerable=list(base.get("vulnerable", [])), prefers=base.get("prefers", ""),
        ctype=base.get("type", ""), size=base.get("size", "medium"), speed=base.get("speed", 30),
        saves=dict(base.get("saves", {})),
        traits=list(base.get("traits", [])),
        specials=[{**s, "ready": True} for s in base.get("specials", [])],
        sequence=list(base.get("sequence", [])), fly=int(base.get("fly", 0)), hover=bool(base.get("hover")),
        condition_immune=list(base.get("condition_immune", [])), regen=int(base.get("regenerates", 0)),
        legendary=[dict(a) for a in (base.get("legendary") or {}).get("actions", [])],
        legendary_uses=int((base.get("legendary") or {}).get("uses", 0)),
        legendary_left=int((base.get("legendary") or {}).get("uses", 0)),
        resist_left=int(base.get("legendary_resistance", 0)), swim=int(base.get("swim", 0)),
        conditions=(["blurred"] if "blurred form" in base.get("traits", [])
                    else ["invisible"] if "invisibility" in base.get("traits", []) else []),
    )


def start_combat(state: GameState, dice: Dice, enemies: list[dict], surprise: str = "none",
                 underwater: bool = False) -> list[Event]:
    """enemies: [{"kind": "goblin warrior", "count": 2, "name"?: str, "range"?: "close"|"far", "custom"?: {...}}]

    2024 surprise: whoever is caught unawares rolls initiative with disadvantage. underwater: a fight in the
    water (a new fight only: monsters joining one keep it as it is).
    """
    enc = state.encounter
    joining = enc is not None
    if enc is None:
        enc = Encounter(underwater=underwater)
    for spec in enemies:  # (a shark can't fight on land)
        kind = M.find(spec.get("kind", "")) if not spec.get("custom") else None
        if kind and M.MONSTERS[kind].get("water_only") and not enc.underwater:
            return [error(f"A {M.MONSTERS[kind]['name'].lower()} can only live underwater. Start the fight with "
                          "underwater: true (the player is in the water with it), or use another creature.")]
    new: list[Combatant] = []
    real_stats: list[Event] = []
    for spec in enemies:
        custom = spec.get("custom")
        if custom and not M.find(spec.get("kind", "")) and M.find(spec.get("name", "")):  # (kind "custom", name
            spec = {**spec, "kind": spec["name"]}  # "Stirge": it's a known monster all the same)
        if custom and M.find(spec.get("kind", "")):  # (a known monster: its real stat block, not a guess)
            custom = None
            real_stats.append(Event("info", "", f"{spec['kind']} is a known monster: its real stats are used and the "
                                           "custom ones ignored"))
        kind = M.find(spec.get("kind", "")) if not custom else re.sub(r"\W+", "-", spec.get("kind", "creature").lower())
        if not kind:
            known = ", ".join(sorted(M.MONSTERS))
            return [error(f"Unknown monster '{spec.get('kind')}'. Known: {known}. Or pass custom stats.")]
        if not custom and naming.gone("monster", kind):
            return [error(f"There are no {M.MONSTERS[kind]['name']}s in this world (the setting leaves them out): "
                          "use another creature.")]
        if custom and custom.get("damage") is not None:
            try:
                parse_dice(str(custom["damage"]))
            except DiceError as e:
                return [error(f"Bad damage dice for {spec.get('kind', 'the creature')}: {e}")]
        gun = naming.clean(str(custom.get("gun") or "")) if custom else ""
        if gun and not E.WEAPONS.get(gun, {}).get("reload"):
            return [error(f"'{custom['gun']}' isn't a gun the game knows: handgun, revolver, rifle, shotgun or "
                          "automatic rifle.")]
        if gun and naming.gone("gear", gun):
            return [error(f"There are no {gun}s in this world (no \"Guns: yes\"): give it another weapon.")]
        count = max(1, min(int(spec.get("count", 1)), 12))
        rng = spec.get("range", "close")
        if rng not in ("close", "far"):
            return [error(f"Range must be close or far, not '{rng}'.")]
        display = (spec.get("name") or (custom and titled(spec.get("kind", "Creature")))
                   or naming.shown(M.MONSTERS[kind]["name"]))  # (in a setting, its name there: "Fog wolf")
        existing = sum(1 for c in enc.combatants + new if c.kind == kind)  # (for its id: one of its own)
        named = sum(1 for c in enc.combatants + new if c.name == display or c.name.startswith(f"{display} "))
        for i in range(count):
            n = existing + i + 1
            name = display if count == 1 and named == 0 else f"{display} {named + i + 1}"  # (a name of its own)
            m = make_monster(kind, name, f"{kind.replace(' ', '-')}-{n}", custom)
            if spec.get("program") is True and "program" not in m.traits:  # (code: a hack can crash or scramble it)
                m.traits.append("program")
            if enc.underwater:  # (no flying underwater)
                m.fly, m.hover = 0, False
            m.range, m.person = rng, spec.get("person", "") if count == 1 else ""
            m.cover = spec.get("cover", "") if rng == "far" and spec.get("cover") in rules.COVER else ""
            new.append(m)

    fighting = sum(1 for c in enc.enemies() if c.active) if joining else 0
    limit = state.enemy_limit()
    if fighting + len(new) > limit:
        helpers = sum(1 for c in state.companions if not c.down)
        side = "a hero alone" if not helpers else f"the hero and {helpers} companion{'s' if helpers > 1 else ''}"
        still = f" ({fighting} are still fighting)" if joining else ""
        return [error(f"Too many enemies: at most {limit} can fight {side} at once{still}, and this would make "
                      f"{fighting + len(new)}. A crowd of weak monsters is deadlier than its XP suggests. "
                      "Use fewer, tougher ones (a leader, a stronger kind), or keep the rest out of the fight "
                      "for now (they hold back, guard the door, arrive once others fall).")]

    events: list[Event] = []
    if not joining:
        state.character.spell_swaps = 0  # prepared spells are changed as you rest, not kept for a fight
        events.append(Event("combat", "[b #f7768e]⚔ Combat begins! Roll initiative.[/]", "Combat started"))
        ch = state.character
        sources = [-1 if surprise == "player_surprised" else 0,
                   1 if "invisible" in ch.conditions else 0,
                   -1 if rules.cannot_act(ch.conditions) else 0,
                   1 if ch.subclass == "champion" and ch.level >= 3 else 0,  # Remarkable Athlete
                   1 if ch.cls == "barbarian" and ch.level >= 7 else 0,  # Feral Instinct
                   1 if ch.item_adv("initiative") else 0,  # (a Rod of Alertness)
                   ch.armor_penalty("DEX")]
        r, notes = d20_test(state, dice, ch.initiative_parts(), rules.combine(*sources), bless=False,
                            label="Initiative (who goes first)")
        enc.combatants.append(Combatant(id="player", name=ch.name, initiative=r.total,
                                        dex_mod=ch.initiative, is_player=True))
        surprised = " [dim](surprised!)[/dim]" if surprise == "player_surprised" else ""
        events.append(Event("roll", with_notes(f"🎲 [b]Initiative[/b] · {r.detail()}{surprised}", notes)))
        events += _partner_joins(state, dice, enc, surprise)
        events += _uncanny_metabolism(state, dice)
        if enc.underwater:
            events += _dive(state, enc)
    if not joining:
        new_allies = summoned_allies(state)
        for ally in new_allies:
            ally.initiative = r.total  # (they act right after the hero)
            enc.combatants.append(ally)
        mate = enc.partner()
        if mate:  # (the partner's summoned creatures fight too, right after them)
            was, state.encounter = state.encounter, enc
            with state.acting_as("partner"):
                theirs = summoned_allies(state)
            state.encounter = was
            for ally in theirs:
                ally.initiative = mate.initiative
                enc.combatants.append(ally)
            new_allies += theirs
        if new_allies:
            names = ", ".join(a.name for a in new_allies)
            events.append(Event("combat", f"[#9ece6a]🛡 {names} fight{'s' if len(new_allies) == 1 else ''} at your "
                                          "side.[/]", f"{names} (summoned) fight with the PC"))
        warned = int(any(k == "weapon of warning" for k, _, _ in state.character.magic_items()))  # (allies too)
        for i, comp in enumerate(c for c in state.companions if not c.down):
            ally = _ally_combatant(comp, i + 1)
            ally.initiative = dice.roll(f"1d20{signed(ally.dex_mod)}", warned).total
            enc.combatants.append(ally)
            events.append(Event("combat", f"[#9ece6a]🛡 {ally.name} fights at your side.[/]", f"{ally.name} fights with the PC"))
    for m in new:
        adv = -1 if surprise == "enemies_surprised" and not joining else 0
        m.initiative = dice.roll(f"1d20{signed(m.dex_mod)}", adv).total
        enc.combatants.append(m)
        if joining:
            where = " from a distance" if m.range == "far" else ""
            events.append(Event("combat", f"[#f7768e]{m.name} joins the fight{where}![/]", f"{m.name} joins ({m.range})"))

    current_id = enc.current().id if joining else None
    enc.combatants.sort(key=lambda c: (-c.initiative, -c.dex_mod, not c.is_player))
    _after_player(enc)
    if current_id:
        enc.turn = next(i for i, c in enumerate(enc.combatants) if c.id == current_id)
    else:
        enc.turn = 0
        ch = state.character
        if ch.concentration and ch.concentration_until is not None:  # a spell cast beforehand: count its rounds
            ch.concentration_turn = 1 + max(0, ch.concentration_until - state.clock) * 10
    state.encounter = enc

    order = " → ".join(f"{c.name} ({c.initiative})" for c in enc.combatants)
    events.append(Event("combat", f"[dim]Turn order: {order}[/dim]", f"Turn order: {order}"))
    far = [m.name for m in new if m.range == "far"]
    if far:
        events.append(Event("combat", f"[dim]At range: {', '.join(far)}. Everyone else is within reach.[/dim]",
                            f"At range: {', '.join(far)}"))
    for m in new:  # (a shrieker fungus: someone came within 30 feet of it)
        if "shriek" in m.traits and "shrieked" not in m.used and not rules.cannot_act(m.conditions):
            m.used.append("shrieked")
            events.append(Event("combat", f"[#e0af68]🔊 {m.name} shrieks![/] [dim](Its reaction: anything within 300 "
                                          "feet can hear it, for a minute or until it dies.)[/dim]",
                                f"{m.name} shrieks (its reaction, as someone came within 30 ft): audible within 300 "
                                "ft for 1 minute or until it dies. Whether anything nearby comes is the GM's call"))
    events = real_stats + events
    if not joining:
        events += _run_until_player(state, dice)
    return events


MARK_AWAY = "away"  # ch.marked when Hunter's Mark (or Hex) is on a creature that left the fight alive
MARKS = {"hunter's mark": "force", "hex": "necrotic"}  # spells that mark one foe for extra damage on every hit
# Buffs a caster can put on someone else (here: the other of a hero and their partner, named as the target).
OTHER_BUFFS = ("bless", "shield of faith", "resistance", "heroism", "protection from evil and good", "enhance ability",
               "stoneskin", "protection from energy", "protection from poison", "death ward", "freedom of movement",
               "greater invisibility", "haste", "foresight", "mind blank")


def mark_can_move(state: GameState) -> bool:
    """Hunter's Mark moves to a new target for free only once the marked creature drops to 0 HP (2024)."""
    ch, enc = state.character, state.encounter
    if ch.concentration not in MARKS or ch.marked == MARK_AWAY:
        return False
    marked = enc.get(ch.marked) if enc and ch.marked else None
    return not ch.marked or marked is not None and marked.hp <= 0


def end_combat(state: GameState, outcome: str = "victory", award_xp: bool = True,
               dice: Dice | None = None) -> list[Event]:
    enc = state.encounter
    if not enc:
        return []
    partner_done = _partner_fight_over(state, outcome) if state.the_partner else []
    backup.end(state)  # (nobody's backing up once it's over)
    state.act_as("hero")  # (the rest of the fight's end is the hero's: the partner's is done)
    if W.reload_all(state.character):  # (time to reload, now it's quiet)
        partner_done.append(info("[dim]You reload.[/dim]", "PC reloads their guns after the fight"))
    ch = state.character
    aftermath: list[Event] = partner_done + free_swallowed(state, "You struggle free of the creature that swallowed "
                                                                  "you.")
    aftermath += _breathe_again(state)  # (once the fight's over they can get to air)
    if "burning" in ch.conditions:  # (with no one to fight, they put the fire out)
        aftermath += actions.set_condition(state, "burning", False)
    if ch.hp <= 0 and not ch.death.dead and not ch.death.stable:  # the fight is over but you're still dying
        helper = next((a.name for a in enc.active_allies()), None)
        if helper:
            ch.death.stable = True
            aftermath.append(info(f"[#9ece6a]{helper} kneels beside you and binds your wounds: you're stable.[/]",
                                  f"{helper} stabilizes the PC (0 HP, unconscious)"))
        else:  # nobody to help: the death saves go on until you stabilize, die or wake
            dice = dice or Dice()
            while ch.hp <= 0 and not ch.death.dead and not ch.death.stable:
                aftermath += actions.death_save(state, dice)
    ending = {"enemies_surrendered": "surrendered", "enemies_fled": "fled"}.get(outcome)
    if ending:  # whoever was still fighting gave up or ran, as the ending says
        for e in enc.enemies():
            if e.status == "active" and e.hp > 0:
                e.status = ending
    # Giving up or running is only worth XP once there's been a fight: a blow landed or a round gone by. Ended
    # before anyone acted ("they surrender at once"), it's a story ending, worth whatever XP the GM awards for it.
    fought = enc.round > 1 or any(e.hp < e.hp_max for e in enc.enemies())
    xp = sum(e.xp for e in enc.enemies() if e.status in ("dead", "knocked out", "banished", "petrified")
             or (e.status == "surrendered" and fought))
    if ending and fought:
        # Driving enemies off is worth half their XP; a surrender counts in full, as above.
        xp += sum(e.xp for e in enc.enemies() if e.status in ("active", "fled")) // 2
    if outcome == "walled":  # (sealed behind a wall: as good as driven off)
        xp += sum(e.xp for e in enc.enemies() if e.status == "walled off") // 2
    state.encounter = None
    aftermath += actions.end_rage(state, "as the fight ends")
    gone = enc.get(ch.marked) if ch.marked else None  # a marked enemy that got away still carries the mark
    ch.marked = MARK_AWAY if gone and gone.hp > 0 else None
    if "shield spell" in ch.effects:
        ch.effects.remove("shield spell")
    if "ethereal" in ch.effects:  # (Blink: back from the Ethereal Plane)
        ch.effects.remove("ethereal")
    if "berserk" in ch.effects:  # (a Berserker Axe's rage: no one left to fight)
        ch.effects.remove("berserk")
    actions.release_grapple(state)
    downed = []
    for a in enc.allies():
        owner = _summoner(state, a) if "summoned" in a.flags else None  # (the hero's, or the partner's)
        entry = next((e for e in owner.summons if e["name"] == a.name), None) if owner else None
        if entry:  # (a summoned creature keeps its wounds until its spell ends)
            entry["hp"] = a.hp
        comp = state.companion(a.name)
        if comp:
            comp.hp = max(0, min(a.hp, comp.hp_max))
            if comp.down:
                downed.append(comp.name)
            if comp.order == "focus":  # (the enemy they went for belonged to this fight)
                comp.order = comp.target = ""
    lost = outcome in ("player_down", "player_fled", "duel_lost")  # no time to pick anything up
    if enc.thrown and not lost:
        for name in enc.thrown:
            ch.add_item(name)
        if not ch.weapon:
            ch.weapon = enc.thrown[0]
    ch.concentration_turn = None
    state.advance(max(1, -(-enc.round // 10)))  # a round is 6 seconds
    ended = actions.expire_conditions(state, end_of_combat=True) + actions.stand_up(state)
    label = {"victory": "Victory!", "enemies_fled": "The enemies flee!", "enemies_surrendered": "The enemies surrender!",
             "player_fled": "You escape!", "player_down": "You have fallen…", "duel_lost": "The duel is over.",
             "walled": "The rest are sealed behind your wall: you can get away!"}.get(outcome, "Combat ends.")
    events = [Event("combat", f"[b #9ece6a]🏆 {label}[/]" if outcome != "player_down" else f"[b #f7768e]{label}[/]",
                    f"Combat over: {outcome}")]
    if downed:
        events.append(info(f"[#e0af68]{', '.join(downed)} {'is' if len(downed) == 1 else 'are'} down but still "
                           "breathing. Healing brings them round; so does a rest.[/]",
                           f"Companions down (0 HP, stable): {', '.join(downed)}"))
    if not lost:  # 2024: recover half your ammunition (round down)
        for ammo, used in enc.ammo_used.items():
            if used // 2:
                ch.add_item(ammo, used // 2)
                events.append(info(f"[dim]You recover {used // 2} of the {used} {ammo} you used.[/dim]",
                                   f"PC recovers {used // 2} {ammo}"))
    if enc.thrown and not lost:
        events.append(info(f"[dim]You gather up your thrown weapons ({', '.join(enc.thrown)}).[/dim]"))
    elif enc.thrown:
        events.append(info(f"[dim]Your thrown weapons ({', '.join(enc.thrown)}) are left where they fell.[/dim]",
                           f"PC's thrown weapons left on the battlefield: {', '.join(enc.thrown)}"))
    if ending and not fought and any(e.status in ("surrendered", "fled") for e in enc.enemies()):
        events.append(info("", "No fight XP: the enemies gave up before any blow or round was fought. Award XP "
                               "with award_xp if the player earned it (a clever bluff, a real threat)."))
    if award_xp and xp and outcome not in ("player_fled", "player_down", "duel_lost"):
        cap = 2 * state.fight_budget()[0][2]  # a fight is worth at most twice the High budget
        if xp > cap:
            events.append(info(f"[dim](This fight's XP is capped at {cap}, twice a High fight for you.)[/dim]",
                               f"Fight XP capped at {cap} (was {xp}): twice the party's High budget"))
            xp = cap
        events += actions.gain_xp(state, xp, "combat")
    q = state.quest_for(enc.quest)
    if q and enc.enemies():
        q.add_note(state.day, fight_story(state, enc, outcome))
    events += duel.finish(state, enc.duel, outcome)
    return aftermath + events + ended + actions.wake_partner(state)  # (knocked out: back with 1 HP)


def _plural(word: str) -> str:
    low = word.lower()
    if low.endswith(("s", "x", "ch", "sh")):
        return word + "es"
    if low.endswith("y") and low[-2:-1] not in "aeiou":
        return word[:-1] + "ies"
    if low.endswith("f"):
        return word[:-1] + "ves"
    if low.endswith("man"):
        return word[:-3] + "men"
    return word + "s"


# Words that make a made-up enemy name a description ("Cudgel Thug", "Tavern Guard"), not someone's name.
ROLE_WORDS = {"thug", "guard", "guards", "cultist", "bandit", "soldier", "warrior", "archer", "scout", "brute",
              "raider", "sentry", "mercenary", "acolyte", "villager", "bruiser", "lookout", "footpad", "cutthroat",
              "smuggler", "pirate", "zealot", "knight", "hound", "beast", "rat", "wolf", "spider", "zombie", "skeleton",
              "goblin", "kobold", "orc", "bugbear", "hobgoblin", "gnoll", "ghoul", "bear", "boar", "snake", "bat"}


def _described(base: str, kind: str) -> bool:
    """An enemy named for what it is ("Goblin Warrior", "Cudgel Thug") rather than who it is ("Rowan")."""
    monster = (M.MONSTERS.get(kind, {}).get("name", kind) or "").lower()
    last = base.lower().split()[-1] if base.split() else ""
    return base.lower() == monster or bool(last) and (last in ROLE_WORDS or last in monster.split()
                                                       or last.rstrip("s") in ROLE_WORDS)


def fight_story(state: GameState, enc, outcome: str) -> str:
    """One sentence for the quest diary on how a fight went: "You fought Rowan and killed them.", "You fought a
    bandit captain and 3 bandits: you killed 3, and 1 fled.", "You fought 2 wolves and ran away."."""
    foes = enc.enemies()
    groups: dict[str, list] = {}
    for f in foes:
        base = re.sub(r" \d+$", "", f.name)
        generic = not f.person and _described(base, f.kind)
        groups.setdefault(base.lower() if generic else base, []).append(f)
    named = []
    for base, members in groups.items():
        if len(members) > 1:
            named.append(f"{len(members)} {_plural(base)}")
        elif base.islower():
            named.append(("an " if base[0] in "aeiou" else "a ") + base)
        else:
            named.append(base)
    who = named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]
    if len(foes) == 1:
        npc = state.person(foes[0].person) if foes[0].person else None
        if npc:
            subj, _, obj = (npc.pronouns or "they/them").partition("/")
        elif next(iter(groups)).islower():  # (a monster, not someone named)
            subj, obj = "it", "it"
        else:
            subj, obj = "they", "them"
    else:
        subj, obj = "they", "them"
    if outcome == "player_down":
        return f"You fought {who} and lost."
    if outcome == "player_fled":
        return f"You fought {who} and ran away."
    counts = {s: sum(f.status == s for f in foes) for s in ("dead", "knocked out", "fled", "surrendered", "walled off",
                                                           "active")}
    if counts["dead"] == len(foes):
        return f"You fought {who} and killed {obj if len(foes) == 1 else 'them all'}."
    if counts["knocked out"] == len(foes):
        return f"You fought {who} and knocked {obj if len(foes) == 1 else 'them all'} out."
    for status, word in (("fled", "fled"), ("surrendered", "surrendered")):
        if counts[status] == len(foes):
            return f"You fought {who}, and {subj} {word}."
    parts = [f"you killed {counts['dead']}"] if counts["dead"] else []
    if counts["knocked out"]:
        parts.append(f"{'you ' if not parts else ''}knocked out {counts['knocked out']}")
    parts += [f"{counts[s]} {s}" for s in ("fled", "surrendered", "walled off") if counts[s]]
    if counts["active"]:
        parts.append(f"{counts['active']} still standing when it ended")
    return f"You fought {who}: " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]) + "."


def _your_turn(state: GameState) -> Event:
    """The prompt for the player's turn: the hero's, or (with a partner in the fight) whichever of the two it is."""
    enc = state.encounter
    if not (enc and enc.partner()):
        return Event("combat", "[b #7dcfff]▶ Your turn![/]")
    name = escape_markup(state.character.name)
    if state.acting == "partner":
        return Event("combat", f"[b #7dcfff]▶ {name}'s turn[/] [dim](your partner: the sheet on the left is "
                               f"{name}'s now)[/dim]",
                     f"{state.character.name}'s turn (the partner): the player plays it")
    return Event("combat", f"[b #7dcfff]▶ {name}'s turn[/] [dim](your hero)[/dim]",
                 f"{state.character.name}'s turn (the hero)")


def _partner_fight_over(state: GameState, outcome: str) -> list[Event]:
    """The fight's end for the hero's partner: their rage, marks, grapples and thrown weapons, as for the hero."""
    enc = state.encounter
    with state.acting_as("partner"):
        ch = state.character
        events = free_swallowed(state, f"{ch.name} struggles free of the creature that swallowed them.")
        if "burning" in ch.conditions:
            events += actions.set_condition(state, "burning", False)
        events += actions.end_rage(state, "as the fight ends")
        gone = enc.get(ch.marked) if ch.marked else None
        ch.marked = MARK_AWAY if gone and gone.hp > 0 else None
        for e in ("shield spell", "ethereal", "berserk"):
            if e in ch.effects:
                ch.effects.remove(e)
        actions.release_grapple(state)
        if enc.thrown and outcome not in ("player_down", "player_fled"):
            for name in enc.thrown:
                ch.add_item(name)
            if not ch.weapon:
                ch.weapon = enc.thrown[0]
        ch.concentration_turn = None
        W.reload_all(ch)
        if ch.hp > 0:
            events += actions.stand_up(state)
    return events


def _anyone_standing(state: GameState) -> bool:
    """Someone on the hero's side can still fight: a companion, or the partner."""
    enc = state.encounter
    partner = enc.partner() if enc else None
    return bool(enc and (enc.active_allies() or (partner and state.the_partner and state.the_partner.hp > 0)))


def _check_end(state: GameState) -> list[Event]:
    enc = state.encounter
    if enc and not enc.active_enemies() and not any(e.status == "banished" and "banished" in e.flags
                                                    for e in enc.enemies()):  # (Banishment: it comes back)
        if any(e.status == "walled off" for e in enc.enemies()):  # (the rest are sealed away: you can go)
            return end_combat(state, "walled")
        return end_combat(state, "victory")
    return []


# ── Turn flow ───────────────────────────────────────────────────────────────

def _advance(enc: Encounter) -> list[Event]:
    enc.turn += 1
    enc.turns_begun += 1
    if enc.turn >= len(enc.combatants):
        enc.turn = 0
        enc.round += 1
        return [Event("combat", f"[b #bb9af7]── Round {enc.round} ──[/]")]
    return []


def _run_until_player(state: GameState, dice: Dice) -> list[Event]:
    """Play monster turns until it's the player's turn, the hero's or their partner's (or combat ends). The game
    acts as whoever's turn it is."""
    events: list[Event] = []
    for _ in range(200):
        enc = state.encounter
        if not enc:
            if state.acting == "partner":  # (the fight is over: back to the hero)
                state.act_as("hero")
            return events
        if duel.lost(state):  # (the one(s) in the duel are down: it's over)
            return events + end_combat(state, "duel_lost", award_xp=False)
        _authority(enc)
        c = enc.current()
        state.follow_turn()
        ch = state.character
        if c.ally and c.status == "down":
            events += _aura_of_life(state, c)
        if c.id == "partner":
            c.status = "active" if ch.hp > 0 else "down"
        if c.id == "partner" and ch.hp <= 0:  # (knocked out: no turn until they're healed, or it's over)
            events += _advance(enc)
            continue
        if c.is_player:
            if ch.death.dead:
                return events + end_combat(state, "player_down", award_xp=False)
            if ch.hp <= 0:
                events += _burn(state, dice) + _smothering(state, dice) + _shock(state, dice) + _fester(state, dice)
                events += _stomach(state, dice)  # (a kraken's acid burns the dying too)
                if not ch.death.stable and not ch.death.dead:
                    events += actions.death_save(state, dice)
                if ch.death.dead or (ch.death.stable and not _anyone_standing(state)):
                    return events + end_combat(state, "player_down", award_xp=False, dice=dice)
                if ch.hp > 0:
                    events += _begin_player_turn(state)
                    return events + [_your_turn(state)]
                if ch.death.stable:  # out cold, but your companions fight on
                    events.append(Event("combat", "[dim]You lie unconscious while your companions fight on.[/dim]",
                                        "PC is unconscious and stable; companions keep fighting"))
                    events += _legendary(state, dice, None)
                else:  # still dying: one death save a turn, so the story (and anyone nearby) can act in between
                    _begin_player_turn(state)
                    return events + [Event(
                        "combat", "[b #f7768e]▶ Your turn: you're dying.[/] [dim]You can't act. /end (F2) moves on "
                                  "to your next death save, unless someone helps you first.[/dim]",
                        "PC's turn: dying at 0 HP (one death save a turn). Before the next, someone in the scene "
                        "could stabilize_player or heal_player them; the player presses /end to go on")]
            else:
                events += (_begin_player_turn(state) + _auras(state, dice) + _hound(state, dice)
                           + _break_walls(state, dice) + _storm(state, dice) + _phantasm(state, dice)
                           + _violet(state, dice) + _maze(state, dice))
                if not state.encounter:  # (the hound finished the last one)
                    return events
                over = _check_end(state)  # (a banished foe sent home for good)
                if over:
                    return events + over
                if ch.death.dead:  # (a kraken's acid or a pit fiend's poison finished you)
                    return events + end_combat(state, "player_down", award_xp=False)
                if ch.hp <= 0:  # (it dropped you: your death saves start next turn)
                    return events + [Event(
                        "combat", "[b #f7768e]▶ Your turn: you're dying.[/] [dim]You can't act. /end (F2) moves on "
                                  "to your next death save, unless someone helps you first.[/dim]",
                        "PC's turn: dropped to 0 HP at its start; the player presses /end")]
                stuck = next((k for k in ch.conditions if rules.cannot_act([k])), None) if ch.hp > 0 else None
                if stuck:  # (a lich's Paralyzing Touch: no save, it just wears off; say so, or the GM invents one)
                    note = _how_it_ends(state, stuck)
                    return events + [Event("combat", f"[b #7dcfff]▶ Your turn,[/] but you're {stuck}{note}: you can't "
                                                     "act. [dim]/end (F2) moves on.[/dim]",
                                           f"PC's turn, but they're {stuck}{note} and can't act; the player presses "
                                           "/end. Don't ask for a save the app hasn't set: it rolls any itself")]
                if "commanded" in ch.conditions:  # (a red dragon's Command: the GM mustn't play the lost turn)
                    return events + [Event("combat", "[b #7dcfff]▶ Your turn,[/] but you're groveling (Command): this "
                                                     "turn is lost. [dim]/end (F2) moves on.[/dim]",
                                           "PC's turn, but they're groveling (Command): the turn is lost, no actions "
                                           "or moves; the player presses /end")]
                return events + [_your_turn(state)] + _banished_wait(state)
        elif c.ally and "body" in c.flags:  # (a partner's machine: it moves on the partner's own turns)
            pass
        elif c.active:
            for m in enc.enemies() if c.ally else []:
                if "reactive" in m.traits:  # (a marilith: a reaction on every turn)
                    m.reaction_used = False
            if c.ally and not rules.cannot_act(c.conditions) and getattr(_companion_of(state, c), "played", False):
                if enc.playing != c.id:  # (the player plays this companion's turn: wait for their commands)
                    events += _begin_played_turn(state, c)
                return events + [_played_prompt(c)]
            stuck = None if c.ally else hacking.hacked_turn(state, dice, c)  # (shut out by a hacked door)
            if c.ally:
                events += ally_turn(state, dice, c) + hacking.turret_done(enc, c)
            elif stuck is not None:
                events += stuck
            elif "jammed" in c.flags:  # (a hacked weapon: no shots or programs this turn)
                events += _jammed_turn(state, dice, c)
            elif _goes_for_partner(state, dice, c):  # (its turn is against the partner: as if they were the hero)
                name = state.the_partner.name
                events.append(Event("combat", f"[dim]{c.name} goes for {escape_markup(name)}.[/dim]",
                                    f"{c.name}'s turn is against {name} (the partner): 'you' below means them"))
                with state.acting_as("partner"):
                    events += _about_partner(state, monster_turn(state, dice, c))
            else:
                events += monster_turn(state, dice, c)
            events += _regrow_heads(c)
            _its_turn_over(enc, c)
            events += _loathsome(state)
            if enc.active_enemies() and state.encounter:
                events += _legendary(state, dice, c)
            if not enc.active_enemies():  # the last enemy fell (to an ally, or Storm's Thunder)
                return events + end_combat(state, "victory")
        events += _advance(enc)
    return events


def _how_it_ends(state: GameState, c: str) -> str:
    """When the hero's condition ends: " until the start of the Lich's next turn", or the usual note."""
    t = state.character.condition_timers.get(c) or {}
    by = state.encounter.get(t["by"]) if t.get("by") and state.encounter else None
    if by and t.get("its_turn"):
        return f" until the start of {by.name}'s next turn"
    if by and t.get("its_turn_end") is not None:
        return f" until the end of {by.name}'s next turn"
    return state.condition_note(c)


def _begin_player_turn(state: GameState) -> list[Event]:
    enc = state.encounter
    enc.action_used = enc.bonus_used = False
    enc.attacks_left = 0
    enc.moves_left = 1
    enc.stepped = False
    enc.disengaged = enc.reaction_used = enc.attack_action = enc.tactical_shift = False
    enc.hurt_since_turn = False  # (a Cloak of Displacement works again)
    enc.defender_ac = 0  # (a Defender's AC lasts until now)
    enc.main_weapon = None
    enc.light_attacked = enc.extra_attack_used = enc.slot_spell_cast = False
    enc.haste_action = state.character.concentration == "haste" or "haste" in state.character.potions
    if "ethereal" in state.character.effects:  # (Blink: back at the start of your turn)
        state.character.effects.remove("ethereal")
    enc.extra_actions = 0
    enc.loading_fired = False
    enc.moved = enc.dodging = enc.steady_aim = enc.still = False
    enc.reckless = enc.exposed = enc.rage_fed = False
    enc.reaction_used = rules.no_reactions(state.character.conditions)  # (a copper dragon's breath: no reactions)
    enc.smite = 0
    enc.player_turns += 1
    ch = state.character
    if "shield spell" in ch.effects:  # Shield lasts until the start of your next turn
        ch.effects.remove("shield spell")
    berserk = [Event("combat", "[#f7768e]😡 You're berserk: attack the nearest creature, friend or foe![/]",
                     "PC is berserk (Berserker Axe): they must attack the nearest creature this turn")] \
        if "berserk" in ch.effects else []
    for m in enc.enemies():  # effects that last "until the start of your next turn"
        for name, (kind, n, *whose) in list(m.flags.items()):
            if kind == "start" and n < enc.player_turns and (whose or ["hero"])[0] == state.acting:
                del m.flags[name]
        if "reactive" in m.traits:  # (a marilith: a reaction on every turn)
            m.reaction_used = False
    events = berserk + actions.expire_spells(state)
    if "heroism" in ch.effects and ch.hp > 0 and ch.mod(ch.spell_ability or "CHA") > 0:
        events += actions.gain_temp_hp(state, ch.mod(ch.spell_ability or "CHA"), "Heroism")
    if "regenerate" in ch.effects and 0 < ch.hp < ch.hp_max:  # (the spell: 1 HP at the start of each turn)
        events += actions.heal_player(state, 1)
    if "commanded" in ch.conditions and "prone" not in ch.conditions and ch.hp > 0:  # (Command: you grovel now)
        ch.conditions.append("prone")
        events.append(Event("combat", "[#e0af68]You throw yourself to the ground and grovel, as commanded.[/] "
                                      "[dim](Prone, and this turn is lost: /end.)[/dim]",
                            "PC grovels (Command): prone, and loses this turn"))
    return events


def _lured(state: GameState) -> list[Event]:
    """A harpy's Luring Song: on their turn the entranced hero walks toward the singer (unless it's up in the air,
    or they can't move)."""
    ch, enc = state.character, state.encounter
    for c, t in ch.condition_timers.items():
        singer = enc.get(t["by"]) if t.get("lure") and t.get("by") and c in ch.conditions else None
        if (singer and singer.active and singer.range == "far" and not singer.aloft
                and not rules.cannot_move(ch.conditions)):
            singer.range = "close"
            return [Event("combat", f"   Entranced, you walk toward {singer.name}.",
                          f"PC walks toward {singer.name} (Luring Song)")]
    return []


def end_turn(state: GameState, dice: Dice) -> list[Event]:
    """The hero's turn ends: the rest of the round, and the start of their next turn. Rolls the hero makes in it
    (a save against a monster, a death save) wait for the player, even when they typed /end."""
    was, actions.TYPED[0] = actions.TYPED[0], False
    try:
        with actions.players(None):  # (no other dice in it are the player's to roll)
            return _end_turn(state, dice)
    finally:
        actions.TYPED[0] = was


def _end_turn(state: GameState, dice: Dice) -> list[Event]:
    enc = state.encounter
    if not enc:
        return [error("You're not in combat.")]
    if not enc.is_player_turn:
        return [error("It's not your turn.")]
    for m in enc.enemies():  # effects that last "until the end of your next turn" (the one who did it: their turn)
        for name, (kind, n, *whose) in list(m.flags.items()):
            mine = (whose or ["hero"])[0] == state.acting
            if (kind == "end" and n <= enc.player_turns and mine) or (kind == "rounds" and n <= enc.round):
                del m.flags[name]
                if name in ("dazzle", "lights out"):  # (Color Spray's blindness: until the end of your next turn;
                    # the lights a hack put out, until the end of the next round)
                    _clear_condition(m, "blinded")
    enc.scintillating = max(0, enc.scintillating - 1)  # (a robe's colors: until the end of your next turn)
    enc.off_balance = False  # (an ettin's Morningstar: only until the end of the hero's next turn)
    events = _focus_check(state) + _zones_at_turn_end(state, dice) + _lured(state) + _keep_rage(state) + _blink(
        state, dice)
    events += actions.end_of_turn_conditions(state, dice) + _hold_breath(state) + _ink_near(state)
    events += _regurgitate(state, dice) + _loathsome(state) + _legendary(state, dice, None)
    events += WI.finale.burning(state, dice)  # (a Talisman of Ultimate Evil)
    events += WI.finale.piping(state)  # (the Pipes of the Sewers: stop playing and the rats go)
    ch = state.character
    if ch.concentration == "delayed blast fireball":
        ch.choices["delayed blast fireball"] = int(ch.choices.get("delayed blast fireball", 12)) + 1
        events.append(Event("combat", f"[dim]The bead of fire swells: {ch.choices['delayed blast fireball']}d6."
                                      "[/dim]"))
    if ch.choices.get("time stop") and state.encounter:  # (another turn before anyone else moves)
        ch.choices["time stop"] -= 1
        if not ch.choices["time stop"]:
            ch.choices.pop("time stop")
        left = ch.choices.get("time stop", 0)
        return events + _begin_player_turn(state) + [Event(
            "combat", f"[b #7dcfff]▶ Time is still stopped: another turn![/] [dim]({left} more after this)"
                      "[/dim]", f"PC's turn again (Time Stop, {left} more after this)")]
    return events + _advance(enc) + _run_until_player(state, dice)


def _keep_rage(state: GameState) -> list[Event]:
    """2024 Rage lasts while the barbarian keeps fighting: at the end of their turn it goes on if they attacked
    an enemy or made one save this turn (or this is the turn it began); if not, a free bonus action keeps it
    going; otherwise it ends."""
    ch, enc = state.character, state.encounter
    if not ch.raging or enc.rage_fed:
        return []
    if not enc.bonus_used and not rules.cannot_act(ch.conditions) and "numbed" not in ch.conditions:
        enc.bonus_used = True
        return [info("[dim]🔥 You keep your Rage going (your bonus action).[/dim]",
                     "PC spends their bonus action to keep raging")]
    return actions.end_rage(state, "(you didn't attack this turn)")


def _tired(m: Combatant) -> int:
    """What Exhaustion takes off a monster's d20 rolls (a Sword of Sharpness): 2 a level."""
    return 2 * m.flags.get("exhausted", ["", 0])[1]


def _flag(state: GameState, m: Combatant, name: str, until: str) -> None:
    """until: 'start' (until the start of the player's next turn) or 'end' (before the end of it)."""
    enc = state.encounter
    m.flags[name] = [until, enc.player_turns if until == "start" else enc.player_turns + 1]
    if state.acting == "partner":  # (whose next turn: the partner keeps their own count of turns)
        m.flags[name].append("partner")


# ── Monster turns ───────────────────────────────────────────────────────────

def monster_turn(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """One enemy's turn. Close enemies fight hand to hand; far ones shoot, or close in. (A save the hero makes in
    it waits for the player.)"""
    was, actions.TYPED[0] = actions.TYPED[0], False
    try:
        with actions.players(None):  # (no other dice in it are the player's to roll)
            return _monster_turn(state, dice, m)
    finally:
        actions.TYPED[0] = was


def _monster_turn(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    ch = state.character
    m.reaction_used = "slow" in m.flags or "confused" in m.flags  # (Slow, Confusion: no reactions)
    if state.encounter.marked_by == m.id and "mark_lasts" not in m.flags:  # (a worg's mark lasts until the start
        state.encounter.marked_by = ""  # of its next turn; a Guiding Bolt's until the end of it)
    events: list[Event] = []
    m.flags.pop("shield", None)  # (a Shield lasts until the start of its next turn)
    m.flags.pop("dodging", None)  # (so does a Dodge: Bestow Curse)
    m.legendary_left = m.legendary_uses  # (its legendary actions come back)
    events += WI.finale.diamond_light(state, dice, m)  # (a Helm of Brilliance burns undead near the hero)
    if not m.active:
        return events + _check_end(state)
    m.flags.pop("poised", None)  # (a pirate's Riposte hit set up nothing for its own turn)
    m.flags.pop("snaps", None)  # (a hydra's Reactive Heads are back)
    m.flags.pop("hasted", None)  # (a clay golem's Hasten is for one turn)
    for e in state.encounter.combatants:  # (its War Cry's Advantage lasts until the start of its next turn)
        if e.flags.get("roused", [""])[0] == m.id:
            del e.flags["roused"]
    for flag in ("frozen", "averse"):  # (until the end of this turn)
        if flag in m.flags:
            m.flags[flag][1] = 1
    events += _drowning_grip(state, dice, m) + _barbed_hide(state, dice, m) + _vortex(state, dice, m)
    if _engulfed(state) is m and not ch.death.dead:  # (a gelatinous cube's acid: the start of each of its turns)
        events += _digest(state, dice, m)
    if "attached" in m.flags and isinstance(m.flags["attached"][1], str) and not ch.death.dead:  # (a stirge)
        r = dice.roll(m.flags["attached"][1])
        events.append(Event("roll", f"🦇 {m.name} drinks your blood · {r.detail()} necrotic",
                            f"{m.name} (attached) drains the PC: {r.total} necrotic"))
        return events + actions.damage_player(state, dice, r.total, "necrotic") + _tick(m, state, dice)
    for la in m.legendary:
        la.pop("spent", None)
    events += _focus_check(state)
    stopped = m.flags.pop("no_regen", None)  # (acid or fire: only this turn's regrowth)
    if m.regen and m.hp < m.hp_max and "unhealing" in m.flags:  # (a Sword of Wounding)
        events.append(Event("combat", f"   [dim]{m.name}'s wound won't let it regenerate.[/dim]",
                            f"{m.name} doesn't regenerate (Sword of Wounding)"))
    elif m.regen and m.hp < m.hp_max and stopped:  # (burned: no regrowing this turn)
        if m.hp == 0:  # (it can't come back now)
            m.status = "dead"
            _clear_condition(m, "unconscious")
            events.append(Event("combat", f"[b #9ece6a]☠ {m.name} can't regenerate, and it dies![/]",
                                f"{m.name} dies (acid or fire stopped its Regeneration)"))
            return events + _monster_gone(state, m) + _check_end(state)
        events.append(Event("combat", f"   [dim]{m.name} can't regenerate this turn (acid or fire).[/dim]",
                            f"{m.name} doesn't regenerate (acid or fire)"))
    elif m.regen and not stopped and (0 < m.hp or "regrows" in m.traits) and m.hp < m.hp_max:  # (an oni, a troll)
        up = m.hp == 0
        back = min(m.regen, m.hp_max - m.hp)
        m.hp += back
        if m.flags.pop("limbless", None):  # (a troll grows its lost limbs back)
            events.append(Event("combat", f"   [#e0af68]{m.name} grows its lost limbs back.[/]",
                                f"{m.name} regrows its limbs (no more exhaustion)"))
        events.append(Event("combat", f"   [#e0af68]{m.name} regenerates {back} HP.[/]",
                            f"{m.name} regenerates {back} HP"))
        if up:
            _clear_condition(m, "unconscious")
            events[-1].text += " [#f7768e]It rises again![/]"
    for c, t in list(ch.condition_timers.items()):  # (a sprite's charm lasts until the start of its next turn)
        if t.get("its_turn") and t.get("by") == m.id:
            events += actions.set_condition(state, c, False)
    if "burning" in m.flags:
        r = dice.roll("1d4")
        events.append(Event("roll", f"🔥 {m.name} burns · {r.detail()}", f"{m.name} burns"))
        events += damage_monster(state, dice, m, {"fire": r.total})
        if not m.active:
            return events + _check_end(state)
    if "seared" in m.flags:  # Searing Smite: it burns, then tries to put the flames out
        r = dice.roll(_hurt(state, f"{m.flags['seared'][1]}d6"))
        events.append(Event("roll", f"🔥 {m.name} burns (Searing Smite) · {r.detail()}", f"{m.name} burns"))
        events += damage_monster(state, dice, m, {"fire": r.total})
        if not m.active:
            return events + _check_end(state)
        ev, ok = _monster_save(dice, m, "CON", ch.spell_dc, magic=True)
        events.append(ev)
        if ok:
            del m.flags["seared"]
            events.append(Event("combat", f"   {m.name} smothers the flames.", f"{m.name} is no longer burning"))
    zone = _hero_zone(state, dice, m, "start") + _spirit_grip(state, dice, m)
    events += zone
    if not m.active:
        return events + _check_end(state)
    if any("retching" in (e.gm or "") for e in zone):  # (Stinking Cloud: no action this turn)
        return events + _tick(m, state, dice)
    if "ensnared" in m.flags and "restrained" in m.conditions:  # Ensnaring Strike's vines
        r = dice.roll(_hurt(state, f"{max(1, ch.concentration_slot)}d6"))
        events.append(Event("roll", f"🌿 The vines tear at {m.name} · {r.detail()}", f"{m.name} hurt by the vines"))
        events += damage_monster(state, dice, m, {"piercing": r.total})
        if not m.active:
            return events + _check_end(state)
    for sp in m.specials + [a for a in m.attacks if a.get("recharge")]:  # Recharge abilities roll a d6 at the
        if not sp.get("ready", True) and dice.roll("1d6").total >= sp.get("recharge", 6):  # start of its turn,
            sp["ready"] = True  # (even one that can't act this turn)
    if state.encounter.swallowed_by == m.id and _gulp(m).get("start") and not _engulfed(state):
        events += _digest(state, dice, m)  # (a behir's acid burns at the start of its turn, whatever else)
    if rules.cannot_act(m.conditions):
        if "turned" in m.flags and m.range == "close":
            m.range = "far"
            events.append(Event("combat", f"[dim]{m.name} flees from your holy symbol.[/dim]", f"{m.name} flees (turned)"))
        else:
            events.append(Event("combat", f"[dim]{m.name} can't act.[/dim]", f"{m.name} can't act"))
        return events + _tick(m, state, dice)
    player_down = ch.hp <= 0 or ch.death.dead
    if not m.attacks:  # (a shrieker fungus, a seahorse: no attack at all)
        return events + _harmless(state, m) + _tick(m, state, dice)
    if player_down and not state.encounter.active_allies():
        return events + _feeds(state, dice, m) + _tick(m, state, dice)  # (a will-o'-wisp feeds on the fallen)
    freed = WI.break_free(state, dice, m)  # (held by a Rope of Entanglement or Iron Bands: its action, to get out)
    if freed is not None:
        return events + freed + _tick(m, state, dice)
    if "burning" in m.flags:  # it spends its action rolling on the ground to put the fire out
        del m.flags["burning"]
        _add_condition(m, "prone")
        events.append(Event("combat", f"{m.name} throws itself down and rolls out the flames.",
                            f"{m.name} puts out the fire (now prone)"))
        return events + _tick(m, state, dice)

    if "calmed" in m.flags:  # (Calm Emotions: it has lost its will to fight)
        events.append(Event("combat", f"[dim]{m.name} stands back, calm, with no wish to fight you.[/dim]",
                            f"{m.name} is calmed (Calm Emotions): indifferent, it doesn't attack"))
        return events + _tick(m, state, dice)
    if "ruled" in m.flags and "charmed" in m.conditions:  # (a Rod of Rulership: you're its trusted leader)
        events.append(Event("combat", f"[dim]{m.name} waits for your command, charmed by your rod.[/dim]",
                            f"{m.name} is charmed (Rod of Rulership): it won't act against the PC or allies"))
        return events + _tick(m, state, dice)
    if "compelled" in m.flags and "charmed" in m.conditions:  # (Compulsion: it walks the way you point)
        if m.range == "close" and not rules.cannot_move(m.conditions):
            m.range = "far"
        events.append(Event("combat", f"[#e0af68]{m.name} walks away from you, the way your Compulsion "
                                      "points.[/]", f"{m.name} moves away (Compulsion)"))
        return events + _tick(m, state, dice)
    if "curse:dodge" in m.flags:  # (Bestow Curse: a WIS save, or it spends the turn dodging)
        ev, ok = _monster_save(dice, m, "WIS", ch.spell_dc, magic=True)
        events.append(ev)
        if not ok:
            m.flags["dodging"] = ["curse", 0]
            events.append(Event("combat", f"[#e0af68]Your curse grips {m.name}: it spends its turn dodging.[/] "
                                          "[dim](Attacks against it have Disadvantage until its next turn.)[/dim]",
                                f"{m.name} takes the Dodge action (Bestow Curse)"))
            return events + _tick(m, state, dice)
    if "fleeing" in m.flags and "frightened" in m.conditions:  # (Fear: it Dashes away from you)
        if m.range == "close" and not rules.cannot_move(m.conditions):
            m.range = "far"
            events.append(Event("combat", f"[#e0af68]{m.name} flees from you in terror.[/]", f"{m.name} flees (Fear)"))
        else:
            events.append(Event("combat", f"[dim]{m.name} cowers, keeping as far from you as it can.[/dim]",
                                f"{m.name} cowers (Fear)"))
        return events + _tick(m, state, dice)
    if "dancing" in m.flags:  # (Irresistible Dance: its action goes on trying to stop)
        ev, ok = _monster_save(dice, m, "WIS", ch.spell_dc, magic=True)
        events.append(ev)
        if ok:
            m.flags.pop("dancing")
            m.flags.pop("cond:charmed", None)
            _clear_condition(m, "charmed")
            events.append(Event("combat", f"[#e0af68]{m.name} stops dancing.[/]", f"{m.name} stops dancing"))
        else:
            events.append(Event("combat", f"[dim]{m.name} dances on, helplessly.[/dim]", f"{m.name} keeps dancing"))
        return events + _tick(m, state, dice)
    if "confused" in m.flags:
        turn, done = _confused(state, dice, m)
        events += turn
        if done:
            return events + _tick(m, state, dice)
    stood = False
    if "prone" in m.conditions and not rules.cannot_move(m.conditions):
        _clear_condition(m, "prone")  # standing up uses half its movement
        stood = True
        events.append(Event("combat", f"[dim]{m.name} gets back on its feet.[/dim]", f"{m.name} stands up"))
    near = m.range == "close"
    charged = False  # it rushed in this turn: a boar's Gore or a rhino's knocks you down

    if state.encounter.swallowed_by == m.id:  # (it can't bite while it has you inside: its stomach works on you)
        gut = [] if _engulfed(state) or _late_gut(_gulp(m)) else _digest(state, dice, m)
        if not (_late_gut(_gulp(m)) and state.encounter.active_allies() and ch.hp > 0 and not ch.death.dead):
            return events + gut + _tick(m, state, dice)  # (a behir, its acid done, fights your friends)
    standing = ch.hp > 0
    bonus = _bonus_action(state, dice, m)
    events += bonus
    near = near or m.range == "close"  # (a marilith teleported in)
    if standing and ch.hp <= 0:  # (its Nightmare dropped you)
        return events + _tick(m, state, dice)
    victim = _pick_victim(state, dice, m)  # None: the player
    if victim is None and _away(ch):  # (a gold dragon's Banish: in a demiplane, out of reach; Blink)
        where = "you've blinked into the Ethereal Plane" if "ethereal" in ch.effects else \
            "you're banished, out of this world" if "banished" in ch.conditions else "you're backing up, out of reach"
        events.append(Event("combat", f"[dim]{m.name} can't get at you: {where}.[/dim]",
                            f"{m.name} can't reach the PC ({where})"))
        return events + _tick(m, state, dice)
    if victim is None and state.encounter.swallowed_by:  # (inside another monster: out of its reach)
        victim = next(iter(state.encounter.active_allies()), None)
        if victim is None:
            gulp = state.encounter.get(state.encounter.swallowed_by)
            events.append(Event("combat", f"[dim]{m.name} can't get at you inside {gulp.name if gulp else 'it'}.[/dim]",
                                f"{m.name} can't reach the swallowed PC"))
            return events + _tick(m, state, dice)
    beam = next((s for s in m.specials if s.get("zone") == "beam" and s["name"] == m.concentrating
                 and s.get("dodged")), None)
    if beam and victim is None:  # (you stepped out of its Moonbeam: it spends its action moving it back onto you)
        beam["dodged"] = False
        events.append(Event("combat", f"{m.name} moves its {beam['name']} back onto you.",
                            f"{m.name} moves its {beam['name']} onto the PC (its action)"))
        return events + _zone(state, dice, m) + _tick(m, state, dice)
    wind = next((s for s in m.specials if s.get("moves") and s["name"] == m.concentrating), None)
    if (wind and victim is None and wind["condition"] not in ch.conditions and ch.hp > 0 and not ch.death.dead
            and not state.encounter.swallowed_by):  # (a djinni moves its whirlwind onto you, free, then attacks)
        events.append(Event("combat", f"{m.name} sweeps its whirlwind over you.",
                            f"{m.name} moves its {wind['name']} onto the PC (free, at the start of its turn)"))
        events += _use_swap(state, dice, m, wind)
        if ch.hp <= 0 or ch.death.dead:
            return events + _tick(m, state, dice)
    special = next((s for s in m.specials if s.get("recharge") and s["ready"] and not ch.grappled_by
                    and victim is None and not s.get("bonus") and not s.get("instead") and not s.get("replaces")
                    and not s.get("aura") and not s.get("also") and not s.get("reaction")
                    and not (s.get("web") and "invisible" in ch.conditions)), None)
    if (special and not near and _area_feet(special)  # (too short: come closer; a storm giant's Lightning Storm
            and max(_area_feet(special), special.get("reach", 0)) < FAR_GAP):  # strikes from 500 feet)
        if _closing(m, stood, state.encounter.underwater) == "walk" and not rules.cannot_move(m.conditions):
            events += _hero_zone(state, dice, m, "move") + _charge(m) + _spirit_guardians(state, dice, m) + _zone(
                state, dice, m) + _readied(state, dice, m)
            near = True
            if not m.active:
                return events
        else:
            special = None
    if special:
        return events + _use_special(state, dice, m, special) + _tick(m, state, dice)
    move = _choose_swap(state, m, near, instead=True) if victim is None and not near else None
    if move:  # (a whole-action move that reaches from afar, before any walking: a harpy's song)
        return events + _use_swap(state, dice, m, move) + _tick(m, state, dice)
    if not near and m.melee_attack and (m.prefers == "melee" or not _choose_attack(state, m, False)[0]):
        how = _closing(m, stood, state.encounter.underwater)
        if how == "dash" and "hasted" in m.flags:  # (Hasten already gave it a Dash)
            how = "walk"
        if how == "walk":  # it moves up and still attacks
            events += _hero_zone(state, dice, m, "move") + _charge(m) + _spirit_guardians(state, dice, m) + _zone(
                state, dice, m) + _readied(state, dice, m)
            near = charged = True
            if not m.active:
                return events
        elif how == "dash":  # too slow this turn: it spends its action catching up
            return events + _hero_zone(state, dice, m, "move") + _charge(m, dashed=True) + _readied(state, dice, m) \
                + _tick(m, state, dice)
    if (near and "nimble escape" in m.traits and m.bloodied and m.ranged_attack and not stood
            and not rules.cannot_move(m.conditions)):
        # Nimble Escape: a bonus-action Disengage, then it backs off and shoots this same turn
        m.range, near = "far", False
        events.append(Event("combat", f"{m.name} disengages and scrambles out of your reach (Nimble Escape).",
                            f"{m.name} disengages and backs off (Nimble Escape)"))

    warded = False  # Sanctuary: it failed its save, so it can't attack the player this turn
    if victim is None:
        warded, ev = _sanctuary_holds(state, dice, m)
        events += ev
        if warded:
            others = state.encounter.active_allies()
            if not others:
                return events + _tick(m, state, dice)
            victim = others[dice.roll(f"1d{len(others)}").total - 1] if len(others) > 1 else others[0]
            events.append(Event("combat", f"   It turns on {victim.name} instead.", f"{m.name} attacks {victim.name}"))
    cure = _choose_swap(state, m, near, instead=True) if victim is not None else None
    if cure and cure.get("heal"):  # (a guardian naga heals itself, whoever it's fighting)
        return events + _use_swap(state, dice, m, cure) + _tick(m, state, dice)
    count, plan, swap = max(1, m.multiattack), list(m.sequence), None
    if m.flags.pop("hasted", None):  # (a clay golem's Hasten: one more Slam)
        count += 1
    if "slow" in m.flags:  # (the Slow spell: one attack)
        count = 1
    if not near and M.MONSTERS.get(m.kind, {}).get("or_ranged"):  # (a medusa out of reach: three Poison Rays)
        plan = []
    if victim is None:
        instead = _instead_attack(state, m, near)
        move = None if instead else _choose_swap(state, m, near, instead=True)
        if move:  # (a constrictor snake's squeeze, a wyrmling's sleep breath: its whole action)
            return events + _use_swap(state, dice, m, move) + _tick(m, state, dice)
        if instead:  # (a ghoul's paralysing Claw, in place of its two Bites)
            count, plan = 1, [instead["name"]]
        else:
            swap = _choose_swap(state, m, near)
            if swap:
                count = max(0, count - swap["replaces"])
                if not swap.get("push"):  # (a push comes after its attacks: it mauls you, then shoves you off)
                    events += _use_swap(state, dice, m, swap)
                    swap = None
                    if ch.hp <= 0 or ch.death.dead:
                        return events + _tick(m, state, dice)
    gentle = next((s for s in m.specials if s.get("gentle") and condition_source(ch, "charmed") == m.id
                   and m.range == "close"), None) if victim is None and _lulled(state, m) else None
    if gentle:  # (a vampire drinks from the one it has charmed: its Bite doesn't break the charm)
        return events + _use_swap(state, dice, m, gentle) + _tick(m, state, dice)
    if victim is None and _lulled(state, m):  # (it lets its Sleep work: a blow would wake you)
        events.append(Event("combat", f"[dim]{m.name} holds back, letting its magic take hold.[/dim]",
                            f"{m.name} doesn't attack the PC, who would wake if hurt"))
        return events + _tick(m, state, dice)
    was_bloodied = ch.bloodied
    for i in range(count):
        want = plan[i] if i < len(plan) else ""
        near = m.range == "close"  # (a roper's Tentacle may have reeled you in)
        if not want and i == 0 and near:  # (a wererat swaps one attack for its cursed Bite; a barbed devil always
            want = next((a["name"] for a in m.ready_attacks if a.get("one")  # claws first, whoever it fights)
                         and (a.get("first") if victim is not None else _worth_one(state, m, a))), "")
        if victim is None and _holding(state, m) and any(a["name"] == want and a.get("not_vs_grappled")
                                                         for a in m.attacks):
            continue  # (its Tail can't reach the one held in its jaws)
        atk, adv = _choose_attack(state, m, near, want, charged)
        if want and atk and atk["name"] != want and any(a["name"] == want for a in m.ready_attacks) and i:
            continue  # (its Multiattack names this one, and it doesn't reach: no other attack in its place)
        if atk and atk.get("recharge"):
            atk["ready"] = False  # (used: it has to recharge)
        if not atk and i:  # (it threw its one rock: nothing else reaches from there)
            break
        if not atk and _holding(state, m) and victim is None:  # (a rug of smothering keeps you wrapped up)
            events.append(Event("combat", f"[dim]{m.name} keeps you wrapped up tight.[/dim]",
                                f"{m.name} keeps holding the PC"))
            break
        if not atk:
            why = " (slowed)" if "slowed" in m.flags else ""
            events.append(Event("combat", f"[dim]{m.name} can't reach you from where it is{why}.[/dim]",
                                f"{m.name} can't reach the PC"))
            break
        if victim is not None and "attached" in m.flags and atk.get("on_hit", {}).get("attach"):
            continue  # (a cloaker wrapped round the hero can't Attach to anyone else)
        if atk.get("reload"):  # (a gun: a shot fewer, reloaded with its bonus action when it's empty)
            fires, said = _gun_shot(state, m, atk)
            events += said
            if not fires:
                break
        if victim is not None:
            events += _monster_attack_ally(state, dice, m, atk, adv, victim)
            if not m.active:
                break
            if not victim.active:  # it falls: the rest of the attacks go to someone else
                victim = _pick_victim(state, dice, m)
                if victim is None and state.encounter.swallowed_by:  # (not the hero inside a stomach)
                    victim = next(iter(state.encounter.active_allies()), None)
                    if victim is None:
                        break
                if victim is None and (ch.hp <= 0 or ch.death.dead or warded or _out_of_reach(state)):
                    break
            continue
        hp_before = ch.hp
        events += _monster_attack(state, dice, m, atk, adv, charged)
        charged = False  # (only the hit right after the rush)
        if ch.hp <= 0 or not m.active:
            break
        # Rampage: after hurting someone already Bloodied, it lunges for another Rend
        if ("rampage" in m.traits and "rampage" not in m.used and was_bloodied and ch.hp < hp_before
                and near and m.melee_attack):
            m.used.append("rampage")
            events.append(Event("combat", f"[#f7768e]{m.name} smells your blood and goes on a rampage![/]",
                                f"{m.name} uses Rampage"))
            events += _monster_attack(state, dice, m, m.melee_attack)
            if ch.hp <= 0:
                break
    if swap and m.active and ch.hp > 0 and m.range == "close":
        events += _use_swap(state, dice, m, swap)
    for move in m.specials:  # ("...and uses Constrict": every turn, after its attacks)
        if (move.get("also") and (victim is None or move.get("everyone")) and m.active and ch.hp > 0
                and not ch.death.dead  # (a sphinx of valor's roar reaches the hero, whoever its claws were for)
                and not _out_of_reach(state)  # (a behir can't Constrict the hero in its stomach)
                and not (move.get("rope") and condition_source(ch, move["condition"]) == m.id)  # (an erinyes's
                # rope: not again on someone it has tied up already)
                and _reaches(state, m, move, m.range == "close") and move.get("ready", True)
                and not _spent(m, move)  # (a glabrezu's Power Word Stun: once a day)
                and not (move.get("no_save") and ch.hp > move.get("hp_limit", ch.hp))  # (no use on a tough hero)
                and not (move.get("sight") and "blinded" in ch.conditions)
                and not (move.get("shrug") and (f"{move['name']} shrugged" in m.used or "invisible" in ch.conditions))
                and not ((move.get("spell") or move.get("sees")) and "invisible" in ch.conditions)  # (a succubus's
                # Charm, a chain devil's Infernal Chain: on one it can see)
                and (move.get("condition") not in ch.conditions or _renews(ch, m, move) or move.get("damage"))
                # (a doppelganger's Unsettling Visage: not on someone already frightened; a mummy's glare renews its
                # own fear; a chain devil's fiery chain still burns someone already bound)
                and (not move.get("needs_condition") or condition_source(ch, move["needs_condition"]) == m.id)
                and (not move.get("after") or move["after"] in m.used)  # (a sphinx of valor's roars, in turn)
                and (not move.get("needs_held") or ch.grappled_by or "restrained" in ch.conditions
                     or rules.cannot_act(ch.conditions)  # (a vampire spawn bites only someone who can't fight it,
                     or condition_source(ch, "charmed") == m.id)):  # a vampire someone it has charmed: willing)
            if move.get("corrode"):  # (a rust monster's antennae, twice)
                for _ in range(move.get("times", 1)):
                    events += _antennae(state, dice, m, move)
                continue
            events += _use_swap(state, dice, m, move)
            if move.get("either"):  # (a succubus: Charm or Draining Kiss, not both)
                break
    if ("flyby" in m.traits and m.fly and m.range == "close" and m.active and not rules.cannot_move(m.conditions)
            and not (ch.grappled_by and ch.grappled_by.get("id") == m.id) and "prone" not in m.conditions):
        m.range = "far"  # Flyby: it swoops back up without an opportunity attack
        events.append(Event("combat", f"{m.name} swoops back up into the air, out of reach (Flyby).",
                            f"{m.name} flies back out of reach (Flyby)"))
    if not bonus:  # (its bonus action is still free: an elephant tramples the one it knocked down)
        bonus = _bonus_action(state, dice, m, late=True)
        events += bonus
    if not bonus:  # (a will-o'-wisp feeds on the hero it just dropped)
        events += _feeds(state, dice, m)
    return events + _tick(m, state, dice)


def _off_balance(state: GameState) -> int:
    """Disadvantage on the hero's next attack roll before the end of their next turn (an ettin's Morningstar),
    used up by that roll."""
    enc = state.encounter
    if enc and enc.off_balance:
        enc.off_balance = False
        return -1
    return 0


def _instead_attack(state: GameState, m: Combatant, near: bool) -> dict | None:
    """An attack it makes instead of its Multiattack ("instead": a ghoul's Claw), when its effect would land: the
    hero isn't already under it and isn't immune (an elf against a ghoul's paralysis)."""
    ch = state.character
    for a in m.ready_attacks:
        on = a.get("on_hit", {})
        cond = on.get("condition")
        if (not a.get("instead") or (not near and not a.get("ranged")) or (near and a.get("ranged"))
                or (cond and cond in ch.conditions)
                or (on.get("unless") and on["unless"] in ch.species.lower())):
            continue
        return a
    return None


def _reaches(state: GameState, m: Combatant, sp: dict, near: bool) -> bool:
    """The move can be used on the hero now: in range, the right size, holding them if it has to be."""
    ch = state.character
    limit = sp.get("max_size")
    if sp.get("invisible") or sp.get("heal"):  # (on itself)
        return True
    return ((near or (sp.get("reach") or _area_feet(sp)) >= FAR_GAP)
            and not (limit and SIZES.index(ch.size) > SIZES.index(limit))
            and (not sp.get("needs_grappled") or _holding(state, m)
                 or (sp.get("or_charmed") and condition_source(ch, "charmed") == m.id)))  # (an aboleth's Consume
    # Memories: on one it holds or has charmed)


def _from_afar(m: Combatant, sp: dict, near: bool) -> bool:
    """A damage move it keeps for when the hero is out of reach of its claws: one marked "afar", or an at-will
    damage spell (a mage's Magic Missile, a dragon's Scorching Ray)."""
    return bool((sp.get("afar") or (sp.get("spell") and not _limited(sp))) and near and m.melee_attack
                and sp.get("damage"))


def _choose_swap(state: GameState, m: Combatant, near: bool, instead: bool = False) -> dict | None:
    """A move that replaces some of its Multiattack's attacks (a lion's Roar, a wight's Life Drain), or with
    instead its whole action (a snake's Constrict), when it reaches and would do something: no Roar at someone
    already frightened, no squeeze on someone already held, a shove only to get away when it's Bloodied."""
    ch = state.character
    for sp in m.specials:
        if not (sp.get("instead") if instead else sp.get("replaces")) or not _reaches(state, m, sp, near):
            continue
        if _spent(m, sp) or (sp.get("recharge") and not sp.get("ready", True)):  # (a harpy's Luring Song: once a
            continue  # fight; a mage's Fireball: twice; a water elemental's Whelm: when it recharges)
        if sp.get("needs_condition") and sp["needs_condition"] not in ch.conditions:
            continue  # (a sea hag's Death Glare: only on someone frightened)
        if _spell_warded(state, m, sp):  # (an Antimagic Field, a Globe of Invulnerability)
            continue
        if ("magic circle" in ch.effects and m.ctype in WARDED_TYPES
                and sp.get("condition") in ("charmed", "frightened")):
            continue
        if sp.get("shrug") and (f"{sp['name']} shrugged" in m.used or "invisible" in ch.conditions):
            continue  # (a ghost's Horrific Visage: once shrugged off, never again)
        if (sp.get("lure") or sp.get("humanoid")) and ch.form:  # (people only: not a druid in a beast's shape)
            continue
        if sp.get("unless") and sp["unless"] in ch.species.lower():  # (an elf can't be put to sleep)
            continue
        if sp.get("sight") and "blinded" in ch.conditions:  # (a Hypnotic Pattern has to be seen)
            continue
        if sp.get("sees") and "invisible" in ch.conditions:  # (a gladiator bashes only someone it can see)
            continue
        if sp.get("concentration") and m.concentrating and not sp.get("invisible"):
            continue  # (it keeps the spell it has going: a druid's Moonbeam, not an Entangle on top)
        if _from_afar(m, sp, near):  # (an at-will Magic Missile is for when you're out of its claws' reach; an
            continue  # efreeti's Wall of Fire)
        if sp.get("wound") and "wounded" in ch.conditions:  # (a horned devil's tail: one wound at a time)
            continue
        if sp.get("kill") and ch.hp > sp["kill"]:  # (Power Word Kill, a Slaying Bow: kept for when it would kill)
            continue
        if sp.get("invisible"):  # (a sprite: invisible again after each attack)
            if "invisible" not in m.conditions:
                return sp
            continue
        if sp.get("heal"):  # (a guardian naga's Cure Wounds: its action, once it's Bloodied)
            if m.bloodied and m.hp < m.hp_max:
                return sp
            continue
        if sp.get("push") and not sp.get("damage"):  # (a shove; an air elemental's Whirlwind hurts as well)
            if near and not ch.grappled_by and (not instead or (m.bloodied and "prone" not in ch.conditions)):
                return sp
            continue
        if (sp.get("grapple") or sp.get("vines")) and ch.grappled_by:
            continue  # (already held: no Entangle on top, which they couldn't /escape)
        if any(c in ch.conditions for c in (sp.get("condition"), (sp.get("worse") or {}).get("condition")) if c):
            continue
        return sp
    return None


def _bonus_action(state: GameState, dice: Dice, m: Combatant, late: bool = False) -> list[Event]:
    """Its bonus action, before its action: a mage's Misty Step out of reach, an oni turning invisible, an
    incubus's Nightmare (Recharge 6). late: after its action instead (an elephant's Trample)."""
    if rules.cannot_act(m.conditions) or m.ally or _out_of_reach(state):
        return []
    ch = state.character
    for sp in m.specials:
        if sp.get("weapon") and m.concentrating == sp["name"]:  # (its Spiritual Weapon strikes again)
            return _spirit_blade(state, dice, m, sp)
        if not sp.get("bonus") or _spent(m, sp) or (sp.get("recharge") and not sp["ready"]):
            continue
        if sp.get("spell") and ch.concentration == "antimagic field" and m.range == "close":
            continue
        if bool(sp.get("late")) != late:
            continue
        if sp.get("needs_condition") and sp["needs_condition"] not in ch.conditions:
            continue  # (an elephant tramples only someone down)
        if sp.get("weapon"):
            if not m.concentrating and not _focus_spell_first(state, m):
                m.used.append(sp["name"])
                m.concentrating = sp["name"]
                return [Event("combat", f"[#f7768e]{m.name} casts {sp['name']}:[/] a spectral weapon of force "
                                        "appears beside you.", f"{m.name} casts {sp['name']} (concentration)")] \
                    + _spirit_blade(state, dice, m, sp)
            continue
        if sp.get("images"):  # (a cloaker's Phantasms: Mirror Image)
            if "images" not in m.flags:
                m.used.append(sp["name"])
                m.flags["images"] = ["images", sp["images"]]
                return [Event("combat", f"[#f7768e]{m.name} uses {sp['name']}:[/] {sp['images']} illusory copies of it "
                                        "flicker around it. [dim](Mirror Image: each time you hit it with an attack "
                                        "roll, a d6 for each copy, and on any 3 or higher you hit a copy instead, "
                                        "which vanishes. It can't fool you while you can't see.)[/dim]",
                              f"{m.name} uses {sp['name']} (bonus action): Mirror Image, {sp['images']} duplicates")]
            continue
        if sp.get("hasten"):  # (a clay golem's Hasten: a Dash and a Disengage, and a third Slam)
            if ch.hp > 0 and m.melee_attack:
                sp["ready"] = False
                m.flags["hasted"] = ["hasted", 0]
                return [Event("combat", f"[#f7768e]{m.name} speeds up (Hasten)![/] [dim](its bonus action: it can "
                                        "Dash and Disengage, and it slams three times this turn)[/dim]",
                              f"{m.name} uses {sp['name']} (bonus action): Dash and Disengage, three Slams")]
            continue
        if sp.get("war_cry"):  # (a frost giant's War Cry: temporary HP and Advantage, for it or a friend)
            who = next((e for e in [m] + state.encounter.active_enemies() if not e.temp_hp and e.attacks
                        and not rules.cannot_act(e.conditions)), None)
            if who and ch.hp > 0:
                sp["ready"] = False
                return _war_cry(state, dice, m, sp, who)
            continue
        if sp.get("swim_charge"):  # (a sahuagin's Aquatic Charge: it swims straight at you)
            if (state.encounter.underwater and m.range == "far" and not rules.cannot_move(m.conditions)
                    and "shut_out" not in m.flags):
                _charge(m)
                return [Event("combat", f"[#f7768e]{m.name} swims straight at you![/] [dim](its bonus action)[/dim]",
                              f"{m.name} swims to close range (Aquatic Charge)")]
            continue
        if sp.get("heal"):
            hurt = sorted((e for e in state.encounter.active_enemies() if e.bloodied
                           and not (sp.get("others") and e is m) and "swarm" not in e.traits), key=lambda e: e.hp)
            if hurt:
                return _monster_heal(state, dice, m, sp, hurt[0])
            continue
        if sp.get("consume"):  # (a will-o'-wisp feeds on a hero dying beside it)
            if _can_feed(state, m):
                return _consume_life(state, dice, m, sp)
            continue
        if sp.get("swoop"):  # (a roc flies off with the one in its talons, and lets go)
            if _holding(state, m) and ch.hp > 0 and not rules.cannot_move(m.conditions):
                sp["ready"] = False
                return _swoop(state, dice, m, sp)
            continue
        if sp.get("teleport") == "toward":  # (a marilith appears beside you)
            if m.range == "far" and m.melee_attack and ch.hp > 0 and not ch.death.dead \
                    and not state.encounter.swallowed_by and not rules.cannot_act(m.conditions):
                sp["ready"] = False
                m.range, m.cover = "close", ""
                return [Event("combat", f"[#f7768e]{m.name} teleports[/] and appears right beside you! [dim](its "
                                        "bonus action)[/dim]", f"{m.name} teleports to close range ({sp['name']})")]
        elif sp.get("teleport"):
            if m.range == "close" and not _holding(state, m) and (m.bloodied or not sp.get("bloodied")):
                return _misty_step(state, m, sp)
        elif sp.get("invisible"):
            if "invisible" not in m.conditions and not m.concentrating and not _focus_spell_first(state, m):
                return _use_swap(state, dice, m, sp)
        elif sp.get("trample"):  # (a centaur's Trampling Charge: it runs you down, no opportunity attack)
            if rules.cannot_move(m.conditions) or _holding(state, m) or "prone" in ch.conditions \
                    or SIZES.index(ch.size) > SIZES.index(sp.get("max_size", "gargantuan")):
                continue
            m.range, m.cover = "close", ""
            return [Event("combat", f"[#f7768e]{m.name} charges straight over you![/] [dim](its bonus action)[/dim]",
                          f"{m.name} uses {sp['name']} (bonus action)")] + _use_swap(state, dice, m, sp)
        elif (_reaches(state, m, sp, m.range == "close") and sp.get("condition") not in ch.conditions
              and not _lulled(state, m)  # (its Nightmare's damage would break its own Hypnotic Pattern)
              and (sp.get("worse") or {}).get("condition") not in ch.conditions  # (a basilisk: not on stone)
              and not (sp.get("sees") and "invisible" in ch.conditions)  # (a pirate's Charm: one it can see)
              and not (sp.get("humanoid") and ch.form)  # (a vampire's Charm Person: not a druid in a beast's shape)
              and not (sp.get("shrug") and f"{sp['name']} shrugged" in m.used)  # (a cloaker's Moan, once resisted)
              and not (sp.get("grapple") and (ch.grappled_by or "invisible" in ch.conditions))):  # (a bugbear's
            # Quick Grapple: not on someone already held, or that it can't see)
            sp["ready"] = not sp.get("recharge")
            return _use_swap(state, dice, m, sp)
    return []


def _swoop(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """A roc's Swoop: it flies up with the hero in its talons, without an opportunity attack, and drops them: 1d6
    bludgeoning for each 10 feet they fall, landing prone, and it's up in the air, out of reach. A monk's Slow
    Fall (their reaction) cuts the damage; a hero who can fly just stops falling."""
    ch, enc = state.character, state.encounter
    feet = sp["swoop"]
    events = [Event("combat", f"[#f7768e]{m.name} beats its wings and carries you {feet} feet into the sky, then "
                              f"lets go![/] [dim](its bonus action: {sp['name']})[/dim]",
                    f"{m.name} uses {sp['name']} (bonus action): flies {feet} ft up with the PC and drops them")]
    events += actions.release_grapple(state)
    m.range, m.cover = "far", ""
    if hero_flies(ch):
        return events + [Event("combat", "   You catch yourself in the air.", "PC flies: no fall")]
    r = dice.roll(f"{feet // 10}d6")
    fall = r.total
    events.append(Event("roll", f"   💥 You fall {feet} feet · {r.detail()} bludgeoning",
                        f"PC falls {feet} ft: {r.total} bludgeoning"))
    if (ch.cls == "monk" and ch.level >= 4 and not enc.reaction_used and ch.hp > 0
            and not rules.cannot_act(ch.conditions)):
        enc.reaction_used = True
        cut = min(fall, 5 * ch.level)
        fall -= cut
        events.append(Event("combat", f"   You twist and land softly (Slow Fall, your reaction): {cut} less.",
                            f"PC uses Slow Fall: {cut} less falling damage"))
    if not fall:
        return events
    events += actions.damage_player(state, dice, [(fall, "bludgeoning")])
    if "prone" not in ch.conditions and not ch.death.dead:
        ch.conditions.append("prone")
        events.append(Event("combat", "   You land in a heap (prone).", "PC lands prone"))
    return events


def _war_cry(state: GameState, dice: Dice, m: Combatant, sp: dict, who: Combatant) -> list[Event]:
    """A frost giant's War Cry: it or a friend gains temporary HP and Advantage on attacks until the start of the
    giant's next turn."""
    r = dice.roll(sp["war_cry"])
    who.temp_hp = max(who.temp_hp, r.total)
    who.flags["roused"] = [m.id, 0]
    target = "itself" if who is m else who.name
    return [Event("combat", f"[#f7768e]{m.name} lets out a War Cry, rousing {target}![/] {r.detail()} temporary HP, "
                            "and Advantage on its attacks until the giant's next turn. [dim](its bonus action)[/dim]",
                  f"{m.name} uses {sp['name']} (bonus action) on {target}: {who.temp_hp} temp HP and Advantage on "
                  f"attacks until the start of {m.name}'s next turn")]


ZONE_TEXT = {"aura": "Spirits swirl around {m}: they burn anyone who comes within 15 feet or ends their turn "
                     "there (a WIS save for half). Keep away, or break its focus.",
             "beam": "A silvery beam of moonlight shines down on you: it burns you at the end of each turn you stay "
                     "in it (a CON save for half). Move to step out of it."}


def _zone(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """Its lingering spell burns the hero, once a turn: Spirit Guardians if they're within its 15 feet, a
    Moonbeam where they stand. A save for half."""
    ch, enc = state.character, state.encounter
    sp = next((s for s in m.specials if s.get("zone") and s["name"] == m.concentrating), None)
    if (not sp or not m.active or ch.hp <= 0 or ch.death.dead or _away(ch)
            or (sp["zone"] == "aura" and m.range != "close")):
        return []
    stamp = [enc.round, enc.turn]
    if sp.get("burned") == stamp:  # (only once a turn)
        return []
    sp["burned"], sp["dodged"] = stamp, False
    return _breath(state, dice, m, {**sp, "half": True, "area": ""})


def _zones_at_turn_end(state: GameState, dice: Dice) -> list[Event]:
    """The end of the hero's turn: inside Spirit Guardians or a Moonbeam, it burns. Moving this turn takes them
    out of a Moonbeam (the caster has to spend its action moving it back onto them)."""
    enc, events = state.encounter, []
    for m in enc.active_enemies():
        sp = next((s for s in m.specials if s.get("zone") == "beam" and s["name"] == m.concentrating), None)
        if sp and enc.stepped:
            sp["dodged"] = True
            events.append(info(f"   You step out of {m.name}'s {sp['name']}.", f"PC moves out of {sp['name']}"))
        else:
            events += _zone(state, dice, m)
    return events


def _spirit_blade(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """Its Spiritual Weapon (a bonus action): a melee spell attack from the floating weapon."""
    atk = {"name": sp["name"], "ranged": False, "beside": True, **sp["weapon"]}
    return _monster_attack(state, dice, m, atk)


def _monster_heal(state: GameState, dice: Dice, m: Combatant, sp: dict, who: Combatant) -> list[Event]:
    """A Healing Word (a bonus action) for the most hurt of its side."""
    m.used.append(sp["name"])
    r = dice.roll(sp["heal"])
    back = min(max(1, r.total), who.hp_max - who.hp)
    who.hp += back
    if back:
        who.flags.pop("limbless", None)  # (a troll grows its lost limbs back when it regains HP)
    target = "itself" if who is m else who.name
    return [Event("combat", f"[#f7768e]{m.name} casts {sp['name']}[/] on {target}: {r.detail()}, {back} HP back.",
                  f"{m.name} casts {sp['name']} on {target}: +{back} HP ({who.hp}/{who.hp_max})")]


def hero_swims(ch) -> bool:
    """The hero has a swimming speed: a ranger's Roving (level 6), or Alter Self's gills and webbed hands."""
    return ((ch.cls == "ranger" and ch.level >= 6) or ch.concentration == "alter self"
            or bool((ch.form_data or {}).get("swim")))  # (a black bear swims)


SLOWING = ("slowed", "sluggish", "hobbled", "chilled")  # (conditions that cut the hero's speed; "numbed" takes 10
# feet off too, but with no Dash to make it up, one move still gets a numbed hero into or out of reach)


def hero_slowed(ch) -> str:
    """Why the hero's speed is under 30 feet ("slowed": a copper dragon's breath halves it; "chilled": a frost
    giant's arrow takes 10 feet off), so one move no longer gets them into or out of reach: they have to Dash.
    "" if it isn't."""
    why = [c for c in SLOWING if c in ch.conditions]
    return " and ".join(why) if why and hero_speed(ch) < FAR_GAP else ""


def hero_speed(ch) -> int:
    """The hero's speed this turn, after slowed or a Slow spell (halved) and chilled or numbed (10 feet less)."""
    speed = ch.speed // 2 if {"slowed", "sluggish", "hobbled"} & set(ch.conditions) else ch.speed
    return max(0, speed - (10 if "chilled" in ch.conditions or "numbed" in ch.conditions else 0))


def sees_invisible(ch) -> bool:
    """The hero sees invisible creatures: Truesight (a Robe of Eyes, a Gem of Seeing looked through), or a See
    Invisibility or True Seeing spell."""
    return "truesight" in ch.potions or bool({"see invisibility", "true seeing"} & set(ch.effects)) \
        or any(k == "robe of eyes" for k, _, _ in ch.magic_items())


def seen(ch, conditions: list[str]) -> list[str]:
    """A creature's conditions as the hero sees it: not invisible, if the hero sees invisible things."""
    return [c for c in conditions if c != "invisible"] if "invisible" in conditions and sees_invisible(ch) \
        else conditions


def hero_breathes_water(ch) -> bool:
    return ch.concentration == "alter self" or "slimy" in ch.conditions  # (an aboleth's curse: gills of slime)


def _water_drag(enc: Encounter | None, swims: bool, ranged: bool, dtype: str) -> int:
    """Underwater, a weapon drags: Disadvantage (-1) on a ranged weapon attack, and on a melee one that isn't a
    stab (piercing) by someone without a swimming speed. Magic (fire, radiant, force...) isn't slowed."""
    if not enc or not enc.underwater or dtype not in ("bludgeoning", "piercing", "slashing"):
        return 0
    return -1 if ranged or (not swims and dtype != "piercing") else 0


def drag_why(ranged: bool) -> str:
    return "underwater: a shot slows in the water" if ranged else "underwater: a swing drags in the water"


def _dive(state: GameState, enc: Encounter) -> list[Event]:
    """An underwater fight begins: how long the hero can hold their breath, and what the water changes."""
    ch = state.character
    enc.breath = max(5, 10 * (1 + ch.mod("CON")))  # (1 + CON minutes, at least 30 seconds)
    breath = ("You can breathe the water (Alter Self)." if hero_breathes_water(ch) else
              f"You can hold your breath for {enc.breath} turns.")
    swim = ("You swim well." if hero_swims(ch) else
            "Swimming takes twice the movement (Dash, then move), and swinging a weapon drags: Disadvantage, except "
            "with stabbing weapons (spears, daggers, rapiers...).")
    return [info(f"🌊 [b]Underwater![/b] {swim} Bows, crossbows and thrown weapons have Disadvantage. Fire does "
                 f"half damage to everyone. {breath}",
                 f"Underwater fight: {swim} {breath} Ranged weapons have disadvantage; fire is halved")]


def _hold_breath(state: GameState) -> list[Event]:
    """The end of the hero's turn underwater: a turn of breath gone; out of breath (or inside a water elemental),
    a level of exhaustion each turn, until they can breathe again."""
    enc, ch = state.encounter, state.character
    inside = (ch.grappled_by or {}).get("drowns")  # (Whelm drowns you on land too)
    covered = enc and (any(isinstance((e.flags.get("attached") or [0, 0])[1], dict)
                           and e.flags["attached"][1].get("covering") for e in enc.active_enemies())
                       or (ch.grappled_by or {}).get("smother") or _engulfed(state))  # (a rug, a cube)
    if enc and not (enc.underwater or inside or covered) and not ch.death.dead:
        return _breathe_again(state)  # (let go: they can breathe again)
    if not enc or not (enc.underwater or inside or covered) or ch.hp <= 0 or ch.death.dead:
        return []
    if hero_breathes_water(ch):  # (Alter Self: breathing again ends the exhaustion from drowning)
        return _breathe_again(state)
    if enc.breath > 0 and not inside:
        enc.breath -= 1
        if enc.breath in (1, 2):
            return [info(f"[#e0af68]🌊 Your lungs burn: {enc.breath} more turn{'s' if enc.breath > 1 else ''} of "
                         "breath.[/]", f"PC has {enc.breath} turns of breath left")]
        return []
    enc.drowned += 1
    why = "inside the water elemental, you can't breathe" if inside else "you're out of breath"
    return [info(f"[b #f7768e]🌊 You're drowning: {why}. One level of exhaustion.[/]",
                 "PC is drowning: +1 exhaustion (they lose it once they can breathe)")] + actions._exhaustion(state, 1)


def _breathe_again(state: GameState) -> list[Event]:
    """They can breathe again: the levels of exhaustion from drowning go."""
    enc = state.encounter
    if not enc or not enc.drowned:
        return []
    n, enc.drowned = enc.drowned, 0
    return actions._exhaustion(state, -n) + [info(
        f"[dim]🌊 You can breathe again: the {n} level{'s' if n > 1 else ''} of exhaustion from drowning fade.[/dim]",
        f"PC loses the {n} exhaustion from drowning (breathing again)")]


def _barbed_hide(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """A barbed devil's Barbed Hide: the start of each of its turns, 1d10 piercing to the one it holds."""
    if "barbed hide" not in m.traits or not _holding(state, m) or state.character.death.dead:
        return []
    r = dice.roll("1d10")
    return [Event("roll", f"🌵 {m.name}'s barbs dig into you · {r.detail()} piercing",
                  f"{m.name}'s Barbed Hide: {r.total} piercing to the PC it holds")] + actions.damage_player(
        state, dice, r.total, "piercing")


def _voiceless(ch) -> bool:
    """Caught in an invisible stalker's Vortex: no spells with spoken words (in the game, no spells at all)."""
    return bool((ch.grappled_by or {}).get("no_voice"))


def _vortex(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """Caught in an invisible stalker's Vortex: 2d6 thunder at the start of each of its turns."""
    ch, grip = state.character, state.character.grappled_by or {}
    if grip.get("id") != m.id or not grip.get("pounds") or ch.death.dead:
        return []
    r = dice.roll(grip["pounds"])
    return [Event("roll", f"🌪 {m.name}'s vortex batters you · {r.detail()} thunder",
                  f"{m.name}'s Vortex: {r.total} thunder to the PC it holds")] + actions.damage_player(
        state, dice, r.total, "thunder")


def _give_wound(state: GameState, m: Combatant, dice_expr: str, medicine: int = 12) -> list[Event]:
    """An infernal wound (a bearded devil's glaive, a horned devil's tail): HP lost at the start of each of the
    hero's turns for a minute, until healing magic or a Wisdom (Medicine) check closes it."""
    ch = state.character
    events = actions.set_condition(state, "wounded", True, rounds=10, hold=False)
    if "wounded" in ch.conditions:
        ch.condition_timers["wounded"].update({"wound": dice_expr, "by": m.id, "medicine": medicine})
        events[-1].text += (" [dim](It closes in a minute, when healing magic restores your HP, or with an action "
                            f"and a DC {medicine} Wisdom (Medicine) check: /escape.)[/dim]")
    return events


def _fester(state: GameState, dice: Dice) -> list[Event]:
    """A vrock's Spores: while poisoned by them, 1d10 poison at the start of each of the hero's turns. A djinni's
    whirlwind: while it holds the hero, 6d6 thunder."""
    ch, events = state.character, []
    for c, t in list(ch.condition_timers.items()):
        if t.get("festers") and c in ch.conditions and not ch.death.dead:
            r = dice.roll(t["festers"])
            kind = t.get("fester_type", "poison")
            what, log = ((f"☠ {t['fester_text']}", "Poison") if t.get("fester_text") else  # (a pit fiend's bite)
                         ("🍄 The spores in you fester", "Spores") if kind == "poison" else
                         ("🌪 The whirlwind batters you", "Whirlwind"))
            events += [Event("roll", f"{what} · {r.detail()} {kind}", f"{log}: {r.total} {kind} to the PC")] \
                + actions.damage_player(state, dice, r.total, kind)
    return events


def _deflect_missile(state: GameState, dice: Dice, t: Combatant, totals: dict[str, int]) -> list[Event]:
    """A stone giant's Deflect Missile (its reaction, Recharge 5–6): 1d10+6 off a ranged weapon hit; all of it
    stopped, and it hurls the force back (a DEX save or 1d10+6 force)."""
    sp = next((s for s in t.specials if s.get("deflect")), None)
    if not sp or not sp.get("ready", True) or t.reaction_used or rules.cannot_act(t.conditions) or not t.active:
        return []
    sp["ready"], t.reaction_used = False, True
    r = dice.roll(sp["deflect"])
    cut = r.total
    for kind in list(totals):
        take = min(cut, totals[kind])
        totals[kind] -= take
        cut -= take
    events = [Event("combat", f"   ⛰ [#f7768e]{t.name} bats the shot aside![/] {r.detail()} less damage",
                    f"{t.name} uses Deflect Missile (reaction): {r.total} less damage")]
    if any(totals.values()) or "invisible" in state.character.conditions:  # (it can't throw it at what it can't see)
        return events
    hurl = dice.roll(sp["deflect"])
    ev, ok = actions.saving_throw(state, dice, "DEX", sp["dc"], why=f"as {t.name} hurls the force back at you",
                                  stakes=f"If it fails, {hurl.total} force damage.",
                                  cover=player_cover(state, t))
    events += ev
    if not ok:  # (no half on a success, so Evasion doesn't help)
        events += [Event("roll", f"   💥 {hurl.detail()} force", f"Deflect Missile: {hurl.total} force to the PC")] \
            + actions.damage_player(state, dice, hurl.total, "force")
    return events


def _mirror_image(state: GameState, dice: Dice, t: Combatant, by: Combatant | None = None) -> tuple[bool, list[Event]]:
    """A hit on a monster with Mirror Image up (a cloaker's Phantasms): a d6 for each copy left, and on any 3 or
    higher a copy is hit instead and vanishes. Returns (still a hit, events). by: a companion attacking (else the
    hero). A blinded attacker isn't fooled."""
    images = t.flags.get("images")
    if not images or "blinded" in (by.conditions if by else state.character.conditions):
        return True, []
    rolls = [dice.roll("1d6").total for _ in range(images[1])]
    shown = " ".join(str(n) for n in rolls)
    if max(rolls) < 3:
        return True, [Event("roll", f"   👥 Mirror Image · d6 {shown}: you strike the real {t.name}.",
                            f"Mirror Image: the PC's hit lands on the real {t.name}")]
    images[1] -= 1
    if not images[1]:
        del t.flags["images"]
    left = f"{images[1]} left" if images[1] else "that was the last one"
    return False, [Event("combat", f"   👥 Mirror Image · d6 {shown}: you hit an illusory copy of {t.name}, and it "
                                   f"vanishes ({left}).",
                         f"Mirror Image: the PC's hit strikes one of {t.name}'s duplicates instead ({left})")]


def _riposte(state: GameState, dice: Dice, t: Combatant, parried: list[Event]) -> list[Event]:
    """A pirate captain's Riposte: when its Parry makes the hero's melee attack miss, it thrusts back."""
    sp = next((s for s in t.specials if s.get("riposte")), None)
    atk = next((a for a in t.attacks if sp and a["name"] == sp["riposte"]), None)
    if not parried or not atk or state.character.hp <= 0 or not t.active:
        return []
    return [Event("combat", f"   [#f7768e]{t.name} ripostes![/]", f"{t.name} ripostes (its Riposte)")] \
        + _monster_attack(state, dice, t, atk)


def _shock(state: GameState, dice: Dice) -> list[Event]:
    """Inside a shambling mound (Engulf): 3d6 lightning at the start of each of the hero's turns."""
    ch, grip = state.character, state.character.grappled_by or {}
    if not grip.get("shocks") or ch.death.dead:
        return []
    r = dice.roll(grip["shocks"])
    return [Event("roll", f"⚡ {grip.get('name', 'It')} crackles through you · {r.detail()} lightning",
                  f"{grip.get('name')} shocks the PC it engulfs: {r.total} lightning")] + actions.damage_player(
        state, dice, r.total, "lightning")


def _drowning_grip(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """A water elemental holding the hero inside it (Whelm) pounds them at the start of each of its turns."""
    ch = state.character
    grip = ch.grappled_by or {}
    if grip.get("id") != m.id or not grip.get("drowns") or ch.hp <= 0:
        return []
    r = dice.roll(grip["drowns"])
    return [Event("roll", f"🌊 {m.name}'s churning water pounds you · {r.detail()} bludgeoning",
                  f"{m.name}'s Whelm pounds the PC: {r.total}")] + actions.damage_player(state, dice, r.total,
                                                                                       "bludgeoning")


def _ink(state: GameState, m: Combatant, sp: dict) -> list[Event]:
    """An octopus's Ink Cloud: it lets go, jets out of reach and hides in the ink until it attacks again."""
    m.used.append(sp["name"])
    m.reaction_used = True
    events = actions.release_grapple(state) if _holding(state, m) else []
    m.range = "far"
    _add_condition(m, "invisible")
    return [Event("combat", f"[#f7768e]{m.name} squirts a cloud of ink and jets away![/] [dim](Out of reach and "
                            "hidden in the ink: attacks against it have Disadvantage until it attacks.)[/dim]",
                  f"{m.name} uses {sp['name']}: out of reach, unseen until it attacks")] + events


def _ink_near(state: GameState) -> list[Event]:
    """An octopus inks when someone ends their turn beside it."""
    enc, events = state.encounter, []
    if not enc or not enc.underwater:
        return []
    for m in enc.active_enemies():
        ink = _reaction_magic(m, "ink")
        if ink and ink["ink"] == "near" and m.range == "close":
            events += _ink(state, m, ink)
    return events


def _ignite(state: GameState) -> list[Event]:
    """The hero catches fire: 1d4 fire at the start of each of their turns until they put it out."""
    ch = state.character
    if "burning" in ch.conditions or ch.death.dead:
        return []
    if state.encounter and state.encounter.underwater:
        return [info("   [dim]The water puts out the flames at once.[/dim]", "PC doesn't catch fire (underwater)")]
    events = actions.set_condition(state, "burning", True, hold=False)
    if "burning" in ch.conditions:
        events[-1].text = ("   [b #f7768e]🔥 You catch fire![/] [dim](1d4 fire damage at the start of each of "
                           "your turns. Put it out with an action: /escape, dropping prone.)[/dim]")
    return events


def _burn(state: GameState, dice: Dice) -> list[Event]:
    """On fire: 1d4 fire at the start of the hero's turn (dying, a failed death save)."""
    ch = state.character
    if "burning" not in ch.conditions or ch.death.dead:
        return []
    r = dice.roll("1d4")
    return [Event("roll", f"🔥 You're on fire · {r.detail()} fire [dim](put it out: /escape)[/dim]",
                  f"PC burns: {r.total} fire")] + actions.damage_player(state, dice, r.total, "fire")


def _auras(state: GameState, dice: Dice) -> list[Event]:
    """The start of the hero's turn: a sea hag's Vile Appearance. A save or frightened until the start of their
    next turn; a success and they're used to it."""
    ch, enc, events = state.character, state.encounter, []
    events += _burn(state, dice)
    for c, t in list(ch.condition_timers.items()):
        if t.get("aura"):
            events += actions.set_condition(state, c, False)
    events += _smothering(state, dice) + _bleed(state, dice) + _shock(state, dice) + _fester(state, dice)
    events += _stomach(state, dice)
    if ch.hp <= 0 or _away(ch):  # (in a gold dragon's demiplane, or the Ethereal Plane: no aura reaches)
        return events
    for m in enc.active_enemies() if enc else []:
        for sp in m.specials:
            if (not sp.get("aura") or _spent(m, sp)
                    or ("beast" if ch.form else "humanoid") not in sp.get("types", ["beast", "humanoid"])):
                continue
            if sp.get("near") and m.range != "close":  # (a ghast's Stench: within 5 feet)
                continue
            if sp.get("awake") and rules.cannot_act(m.conditions):  # (a pit fiend's Fear Aura: not while it's
                continue  # Incapacitated)
            if sp.get("gibber"):  # (a gibbering mouther babbles, unless it can't act)
                if not rules.cannot_act(m.conditions) and "babbling" not in ch.conditions and state.encounter:
                    events += _gibber(state, dice, m, sp)
                continue
            if (sp.get("sight") and ("blinded" in ch.conditions or "invisible" in m.conditions)) \
                    or sp["condition"] in ch.conditions:
                continue  # (a hag's face has to be seen; a poison that lasts longer isn't cut short)
            if sp.get("gaze"):  # (a chain devil's Unnerving Gaze: its reaction, on someone it can see)
                if rules.cannot_act(m.conditions) or m.reaction_used or "invisible" in ch.conditions:
                    continue
                m.reaction_used = True
            lasts = "frightened of it this turn" if sp["condition"] == "frightened" else \
                f"{sp['condition']} until the start of your next turn"
            events.append(info(f"[#f7768e]{m.name}'s {sp['name']}:[/] {sp['desc']}", f"{m.name}'s {sp['name']}"))
            ev, ok = actions.saving_throw(state, dice, sp["save"], sp["dc"], vs_condition=sp["condition"],
                                          why=f"against {m.name}'s {sp['name']}",
                                          stakes=f"If it fails, you're {lasts}.")
            events += ev
            if ok:
                m.used.append(sp["name"])  # (used to it: immune for a day)
                continue
            events += actions.set_condition(state, sp["condition"], True)
            if sp["condition"] in ch.conditions:
                ch.condition_timers[sp["condition"]] = {"by": m.id, "aura": True}
    return events


def _its_turn_over(enc: Encounter, m: Combatant) -> None:
    """The end of its turn: a Shimmering Shield it gave (itself or a friend) ends, and so does any freeze."""
    if m.flags.get("frozen", [0, 0])[1]:
        del m.flags["frozen"]
    m.flags.pop("poised", None)  # (only before the end of its turn)
    if m.flags.get("averse", [0, 0])[1]:
        del m.flags["averse"]
    for e in enc.combatants:
        if e.flags.get("ac_bonus", [""])[0] == f"by:{m.id}":
            del e.flags["ac_bonus"]


def _legendary(state: GameState, dice: Dice, after: Combatant | None) -> list[Event]:
    """Right after another creature's turn (after: None for the hero), each legendary monster that can still
    act takes one legendary action, if it has a use left this round."""
    enc, events = state.encounter, []
    for m in list(enc.active_enemies()) if enc else []:
        if m is after or not m.legendary or m.legendary_left <= 0 or rules.cannot_act(m.conditions):
            continue
        done = _legendary_action(state, dice, m)
        if done:
            m.legendary_left -= 1
            events += done
        if not state.encounter or state.character.hp <= 0:
            break
    return events


def _legendary_action(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """Which legendary action: shield the most hurt of its side if one is Bloodied, else strike if it can reach
    the hero, else shield itself."""
    ch, enc = state.character, state.encounter
    if _away(ch):  # (a gold dragon's Banish, or Blink: nothing here can reach the hero)
        return []
    shields = [la for la in m.legendary if la.get("temp_hp") and not la.get("spent")]
    hurt = sorted((e for e in enc.active_enemies() if e.bloodied and "ac_bonus" not in e.flags
                   and "swarm" not in e.traits), key=lambda e: e.hp)  # (a swarm can't gain temporary HP)
    if shields and hurt:
        return _shimmer(state, dice, m, shields[0], hurt[0])
    for la in m.legendary:
        sp = next((s for s in m.specials if s["name"] == la.get("special")), None)
        if (sp and ch.hp > 0 and not ch.death.dead and not enc.swallowed_by and not la.get("spent")
                and not (sp.get("sees") and "invisible" in ch.conditions)
                and not (sp.get("condition") in ch.conditions and not sp.get("damage"))  # (no Command twice)
                and not (sp.get("underwater") and not enc.underwater)  # (a kraken's Toxic Ink)
                and not (sp.get("invisible") and "invisible" in m.conditions)  # (a blue dragon's Cloaked Flight)
                and not _from_afar(m, sp, m.range == "close")  # (a red dragon's Fiery Rays: from out of reach)
                and _reaches(state, m, sp, m.range == "close")):
            return _drain_action(state, dice, m, la, sp)  # (an aboleth's Psychic Drain, a sphinx's Weight of Years)
        if (la.get("teleport") and ch.hp > 0 and not ch.death.dead and not enc.swallowed_by and not la.get("spent")
                and (la["teleport"] != "away" or (m.range == "close" and not _holding(state, m)))):
            return _teleport_action(state, dice, m, la)  # (a lich's Deathly Teleport, a solar's Radiant Teleport)
        shoots = m.range == "far" and la.get("ranged")  # (a mummy lord's Necrotic Strike: Channel Negative Energy)
        atk = next((a for a in m.attacks if a["name"] == (la["ranged"] if shoots else la.get("attack"))), None)
        if not atk or ch.hp <= 0 or enc.swallowed_by or _lulled(state, m):  # (a vampire won't break its charm)
            continue
        if m.range == "far" and (la.get("move", 0) < FAR_GAP or "shut_out" in m.flags) and not shoots:
            continue
        head = [Event("combat", f"[#f7768e]{m.name} uses {la['name']}[/] [dim](a legendary action)[/dim]",
                      f"{m.name} uses {la['name']} (a legendary action)")]
        if m.range == "far" and not shoots:
            head += _charge(m)
        return head + _monster_attack(state, dice, m, atk)
    if shields and "ac_bonus" not in m.flags and "swarm" not in m.traits:
        return _shimmer(state, dice, m, shields[0], m)
    return []


def _teleport_action(state: GameState, dice: Dice, m: Combatant, la: dict) -> list[Event]:
    """A legendary teleport: "away" out of the hero's reach, hurting them beside the space it left (a lich's
    Deathly Teleport), or "toward" them, a DEX save for half against a burst where it lands (a solar's Radiant
    Teleport)."""
    if la.get("once"):
        la["spent"] = True
    away = la["teleport"] == "away"
    m.range, m.cover = ("far" if away else "close"), ""
    where = "vanishes and reappears out of your reach" if away else "flashes to your side in a blaze of light"
    events = [Event("combat", f"[#f7768e]{m.name} uses {la['name']}[/] [dim](a legendary action)[/dim]: it {where}.",
                    f"{m.name} uses {la['name']} (a legendary action): it teleports to {m.range} range")]
    if not away:
        return events + _breath(state, dice, m, {"name": la["name"], "half": True, **{
            k: la[k] for k in ("save", "dc", "damage", "type", "area")}})
    r = dice.roll(la["damage"])
    events.append(Event("roll", f"   💥 {la['name']}: {r.detail()} {la['type']} [dim](no save: you were beside "
                                "it)[/dim]", f"{la['name']}: {r.total} {la['type']} to the PC"))
    return events + actions.damage_player(state, dice, [(r.total, la["type"])])


def _drain_action(state: GameState, dice: Dice, m: Combatant, la: dict, sp: dict) -> list[Event]:
    """A legendary action that uses one of its specials, then heals it (an aboleth's Psychic Drain: Consume
    Memories on one it holds or has charmed, and 1d10 HP back). "once": not again until the start of its next turn
    (a sphinx of lore's Weight of Years)."""
    if la.get("once"):
        la["spent"] = True
    moved = _charge(m) if (la.get("move") and m.range == "far" and not rules.cannot_move(m.conditions)
                           and "shut_out" not in m.flags) else []
    swap = moved + _use_swap(state, dice, m, sp)  # (a tarrasque strides up to you, and the ground shakes)
    said = next((e for e in swap if e.text.endswith((f"uses {sp['name']}![/]", f"casts {sp['name']}![/]"))), None)
    if said and la["name"] == sp["name"]:  # (one line, not two: "uses Weight of Years")
        said.text += " [dim](a legendary action)[/dim]"
        said.gm = (said.gm or "") + " (a legendary action)"
        events = swap
    else:
        events = [Event("combat", f"[#f7768e]{m.name} uses {la['name']}[/] [dim](a legendary action)[/dim]",
                        f"{m.name} uses {la['name']} (a legendary action)")] + swap
    if la.get("heal") and m.active:
        r = dice.roll(la["heal"])
        back = min(r.total, m.hp_max - m.hp)
        m.hp += back
        events.append(Event("combat", f"   {m.name} feeds on your mind: {r.detail()}, {back} HP back.",
                            f"{m.name} regains {back} HP ({m.hp}/{m.hp_max})"))
    return events


def _shimmer(state: GameState, dice: Dice, m: Combatant, la: dict, who: Combatant) -> list[Event]:
    """A Shimmering Shield: temporary HP and more AC until the end of its next turn."""
    la["spent"] = True  # (not again until the start of its next turn)
    r = dice.roll(la["temp_hp"])
    if "swarm" not in who.traits:
        who.temp_hp = max(who.temp_hp, r.total)
    who.flags["ac_bonus"] = [f"by:{m.id}", la.get("ac", 0)]
    target = "itself" if who is m else who.name
    return [Event("combat", f"[#f7768e]{m.name} uses {la['name']}[/] on {target} [dim](a legendary action)[/dim]: "
                            f"{r.detail()} temporary HP, and +{la.get('ac', 0)} AC until the end of {m.name}'s "
                            "next turn.", f"{m.name} uses {la['name']} on {target}: {who.temp_hp} temp HP, "
                                     f"+{la.get('ac', 0)} AC")]


def _misty_step(state: GameState, m: Combatant, sp: dict) -> list[Event]:
    """A caster in the hero's reach teleports away (a mage's Misty Step)."""
    m.used.append(sp["name"])
    m.range = "far"
    _seen(m)
    return [Event("combat", f"[#f7768e]{m.name} casts {sp['name']}[/] and vanishes in silvery mist, reappearing out "
                            "of your reach.", f"{m.name} teleports out of reach ({sp['name']})")]


def _reaction_magic(m: Combatant, what: str) -> dict | None:
    """Its reaction spell (a mage's Protective Magic: Shield or Counterspell), if it can cast one now."""
    if m.reaction_used or not m.active or rules.cannot_act(m.conditions) or m.ally:
        return None
    return next((s for s in m.specials if s.get(what) and not _spent(m, s)), None)


def _shield_up(m: Combatant, r, ac: int, hit: bool, crit: bool) -> tuple[bool, int, list[Event]]:
    """A hit it can turn with a Shield spell (+5 AC until the start of its next turn). Not a natural 20."""
    sp = _reaction_magic(m, "shield")
    if not sp or not hit or crit or r.total >= ac + 5 or "shield" in m.flags:
        return hit, ac, []
    m.used.append(sp["name"])
    m.reaction_used = True
    m.flags["shield"] = ["its_turn", 0]
    _seen(m)
    return False, ac + 5, [Event("combat", f"   🛡 [#f7768e]{m.name} casts Shield![/] A shimmering barrier: +5 AC "
                                           f"until its next turn ({ac + 5}), so your attack misses.",
                                 f"{m.name} casts Shield (reaction): AC {ac + 5}, the attack misses")]


def _sicken(state: GameState, dice: Dice, m: Combatant, on_hit: dict) -> list[Event]:
    """A death dog's bite: the first failed save, a sickness (poisoned until a save at a long rest shakes it
    off); each one after, max HP lost (which doesn't come back while the sickness lasts)."""
    ch = state.character
    if ch.sickness:
        r = dice.roll(on_hit["disease"])
        ch.sickness["lost"] = ch.sickness.get("lost", 0) + r.total
        return [Event("roll", f"   🦠 The sickness deepens · {r.detail()} off your max HP",
                      f"PC's disease worsens: max HP -{r.total}")] + actions.drain_max_hp(
            state, r.total, f"{m.name}'s disease", "for as long as you're sick")
    ch.sickness = {"save": on_hit["save"], "dc": on_hit["dc"]}
    ch.condition_timers.pop("poisoned", None)  # (whatever else poisoned you, the sickness keeps you so)
    events = actions.set_condition(state, "poisoned", True, hold=False) if "poisoned" not in ch.conditions else []
    return events + [Event("combat", "   [#e0af68]🦠 You're sick: poisoned until you shake it off.[/] [dim](It "
                                     "lasts after the fight. Each long rest you save again; until then lost max HP "
                                     "doesn't come back.)[/dim]", f"PC is sick from {m.name}'s bite (poisoned "
                                                                  "until a CON save at a long rest)")]


def _failed_by_5(state: GameState, m: Combatant, spec: dict, total: int | None, cond: str) -> list[Event]:
    """Failed the save by 5 or more (a homunculus's or pseudodragon's poison): worse. "by5": {"rounds": a
    longer hold, "with": a condition that comes with it (unconscious, and any damage wakes you)}. total: that
    save's roll (taken before any damage, whose concentration save would roll another)."""
    ch = state.character
    worse, dc = spec.get("by5"), spec["dc"]
    if not worse or total is None or dc - total < 5 or cond not in ch.conditions or ch.hp <= 0:
        return []
    events = [info("   [#e0af68]You failed by 5 or more: it's worse.[/]", "PC failed the save by 5+")]
    timer = ch.condition_timers.setdefault(cond, {})
    timer.pop("its_turn_end", None)
    if worse.get("rounds"):
        timer["rounds"] = worse["rounds"]
    if worse.get("with"):
        timer["with"] = worse["with"]
        events += actions.set_condition(state, worse["with"], True, hold=False)
        if worse["with"] in ch.conditions:
            ch.condition_timers[worse["with"]] = {"wakes": True, "by": m.id,
                                                  **({"until": timer["until"]} if timer.get("until") else {})}
            events[-1].text += f" [dim](While you're {cond}. Any damage wakes you.)[/dim]"
    return events


def corrode(state: GameState, item: str, who: str) -> list[Event]:
    """A rust monster's antennae or an ooze eats at nonmagical armor (−1 AC, gone at AC 10) or a weapon (−1 to
    hit, gone at −5). Mending puts it right."""
    ch = state.character
    if not ch.find_item(item):
        return []
    n = ch.wear[item] = ch.wear.get(item, 0) + 1
    armor = item == ch.armor
    worn = E.armor(item) if armor else None
    if (armor and worn and worn[0] - n <= 10) or (not armor and n >= 5):
        ch.wear.pop(item, None)
        ch.remove_item(item, 1)
        if armor:
            ch.armor = None
        elif ch.weapon == item and not ch.find_item(item):
            ch.weapon = None
        return [Event("combat", f"   [b #f7768e]{who} destroys your {item}![/]", f"{who} destroys the PC's {item}")]
    what = f"−{n} AC" if armor else f"−{n} to hit"
    return [Event("combat", f"   [#e0af68]{who} eats into your {item}: {what}.[/] [dim](Mending fixes it.)[/dim]",
                  f"{who} corrodes the PC's {item} ({what})")]


def _rustable(state: GameState, metal: bool) -> str | None:
    """The nonmagical armor (first), else the weapon in hand, else another carried, a rust monster or ooze can
    eat; metal: only metal ("worn or carried")."""
    ch = state.character
    if ch.form:
        return None
    if ch.armor and not E.split_magic(ch.armor)[1] and (not metal or E.split_magic(ch.armor)[0] in E.METAL_ARMOR):
        return ch.armor
    for wname in [_default_weapon(ch, melee_only=True)] + ch.weapons():
        w = _weapon_stats(wname)
        if wname != "unarmed strike" and not w["magic"] and not I.magic_weapon(wname) \
                and (not metal or w["base"] not in E.NOT_METAL):  # (a Flame Tongue is magic, with no +1 either)
            return wname
    return None


def _antennae(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """A rust monster's Antennae: a DEX save, or a piece of the hero's metal gear rusts."""
    item = _rustable(state, True)
    if not item:
        return []
    events = [Event("combat", f"[#f7768e]{m.name}'s antennae flick at your {item}![/]",
                    f"{m.name} uses {sp['name']} on the PC's {item}")]
    ev, ok = actions.saving_throw(state, dice, sp["save"], sp["dc"], why=f"against {m.name}'s {sp['name']}",
                                  stakes=f"If it fails, your {item} rusts.")
    return events + ev + ([] if ok else corrode(state, item, m.name))


def _reflexive_antennae(state: GameState, dice: Dice, t: Combatant) -> list[Event]:
    """Hit, a rust monster's reaction: its antennae at the hero's gear."""
    sp = _reaction_magic(t, "antennae")
    if not sp or t.range != "close" or not t.active:
        return []
    t.reaction_used = True
    return _antennae(state, dice, t, next((s for s in t.specials if s.get("corrode")), sp))


def _evades(state: GameState, sp: dict) -> bool:
    """Evasion (a level 7+ rogue or monk, on a DEX save for half): none on a success, half on a failure."""
    ch = state.character
    return (sp.get("save") == "DEX" and ch.cls in ("rogue", "monk") and ch.level >= 7
            and not rules.cannot_act(ch.conditions))


def _saved_damage(t: Combatant, ability: str, ok: bool, total: int, half: bool = True) -> int:
    """The damage a monster takes from a save against it: half (or none) on a success, all on a failure. Evasion
    (an assassin), on a DEX save for half: none on a success, half on a failure, unless it can't act."""
    if half and ability == "DEX" and "evasion" in t.traits and not rules.cannot_act(t.conditions):
        return 0 if ok else total // 2
    return (total // 2 if half else 0) if ok else total


def _renews(ch, m: Combatant, move: dict) -> bool:
    """A mummy's Dreadful Glare again on the hero its last glare frightened: the old fear goes (quietly), and a
    new failed save starts it over."""
    cond = move.get("condition")
    t = ch.condition_timers.get(cond) or {}
    if not move.get("shrug") or t.get("by") != m.id or t.get("its_turn_end") is None:
        return False
    ch.conditions.remove(cond)
    ch.condition_timers.pop(cond, None)
    return True


def _acid_body(state: GameState, dice: Dice, t: Combatant) -> list[Event]:
    """A black pudding's Corrosive Form: a melee hit on it costs the hero 1d8 acid."""
    if "acid body" not in t.traits:
        return []
    r = dice.roll("1d8")
    return [Event("roll", f"   🧪 {t.name}'s acid burns you back · {r.detail()} acid",
                  f"{t.name}'s Corrosive Form burns the PC: {r.total} acid")] + actions.damage_player(
        state, dice, r.total, "acid")


def _parry(m: Combatant, r, ac: int, hit: bool, crit: bool, state: GameState | None = None,
           ranged: bool = False) -> tuple[bool, int, list[Event]]:
    """A melee hit it can turn with Parry (its reaction): +2 AC against that attack. Not a natural 20. "any": a
    ranged hit too; "sand": a mummy lord's Whirlwind of Sand, used on any hit (see _whirlwind_of_sand)."""
    sp = _reaction_magic(m, "parry")
    if not sp or not hit or (ranged and not sp.get("any")):
        return hit, ac, []
    if sp.get("sand") and state:
        return _whirlwind_of_sand(state, m, sp, r, ac, crit)
    if crit or r.total >= ac + sp["parry"]:
        return hit, ac, []
    m.reaction_used = True
    return False, ac + sp["parry"], [Event("combat", f"   ⚔ [#f7768e]{m.name} parries![/] +{sp['parry']} AC against "
                                                     f"this attack ({ac + sp['parry']}), so it misses.",
                                           f"{m.name} parries (reaction): AC {ac + sp['parry']}, the attack misses")]


def _whirlwind_of_sand(state: GameState, m: Combatant, sp: dict, r, ac: int,
                       crit: bool) -> tuple[bool, int, list[Event]]:
    """A mummy lord's Whirlwind of Sand (its reaction to any hit): +2 AC against it (not a natural 20), then it
    teleports beside the hero in a blast of sand, and they're blinded until the end of its next turn."""
    ch, enc = state.character, state.encounter
    m.reaction_used = True
    turned = not crit and r.total < ac + sp["parry"]
    events = [Event("combat", f"   🌪 [#f7768e]{m.name}'s {sp['name']}![/] +{sp['parry']} AC against this attack "
                              f"({ac + sp['parry']}), " + ("so it misses." if turned else "but it still hits."),
                    f"{m.name} uses {sp['name']} (reaction): AC {ac + sp['parry']}, "
                    + ("the attack misses" if turned else "the attack still hits"))]
    m.range, m.cover = "close", ""
    _seen(m)
    events.append(Event("combat", "   It vanishes in swirling sand and reappears right beside you.",
                        f"{m.name} teleports beside the PC"))
    if "blinded" not in ch.conditions:
        events += actions.set_condition(state, "blinded", True, hold=False)
        if "blinded" in ch.conditions:
            later = enc.combatants.index(m) > enc.turn  # (its next turn is still to come this round)
            ch.condition_timers["blinded"] = {"its_turn_end": enc.round - later, "by": m.id}
            events[-1].text += " [dim](until the end of its next turn)[/dim]"
    return not turned, ac + (sp["parry"] if turned else 0), events


def _counterspell(state: GameState, dice: Dice, key: str) -> tuple[list[Event], bool]:
    """A caster tries to stop the hero's spell (a mage's Counterspell): the hero makes a CON save. If it fails,
    the spell fizzles: the action is spent, but not the spell slot. True if it was stopped."""
    enc = state.encounter
    m = next((e for e in enc.active_enemies() if _reaction_magic(e, "counterspell")), None) if enc else None
    if not m or "invisible" in state.character.conditions:  # (it has to see you casting)
        return [], False
    sp = _reaction_magic(m, "counterspell")
    m.used.append(sp["name"])
    m.reaction_used = True
    _seen(m)
    events = [Event("combat", f"   ✋ [#f7768e]{m.name} casts Counterspell[/] to snuff out your {titled(key)}!",
                    f"{m.name} casts Counterspell (reaction) on the PC's {key}")]
    ev, ok = actions.saving_throw(state, dice, "CON", sp["dc"], why=f"against {m.name}'s Counterspell",
                                  stakes=f"If it fails, your {titled(key)} fizzles (you keep the spell slot).")
    events += ev
    if ok:
        return events + [info(f"   Your {titled(key)} pushes through.", f"PC's {key} gets through")], False
    return events + [info(f"   Your {titled(key)} fizzles. The action is spent, but the spell slot isn't.",
                          f"PC's {key} is countered: action spent, no slot")], True


def _seen(m: Combatant) -> None:
    """It attacked or cast a spell: an Invisibility it cast on itself ends (not an invisible stalker's own)."""
    if "invisible" in m.conditions and "invisibility" not in m.traits:
        _clear_condition(m, "invisible")
    if m.concentrating.lower() == "invisibility" or any(s["name"] == m.concentrating and s.get("invisible")
                                                         for s in m.specials):  # (a will-o'-wisp's Vanish)
        m.concentrating = ""


def _lasting(m: Combatant) -> bool:
    """Its spell goes on whatever the hero does: its own Invisibility, Spirit Guardians, a Moonbeam, a Spiritual
    Weapon, a djinni's whirlwind (not a spell that holds the hero, which ends when they shake it off)."""
    sp = next((s for s in m.specials if s["name"] == m.concentrating), {})
    return bool(sp.get("invisible") or sp.get("zone") or sp.get("weapon") or sp.get("moves"))


def _focus_spell_first(state: GameState, m: Combatant) -> bool:
    """It has an action spell to keep going that it would cast now (an oni's Sleep, a cultist's Hold Person):
    it doesn't start a bonus-action one (Invisibility, a Spiritual Weapon) that it would have to drop."""
    near = m.range == "close"
    return any(sp and sp.get("concentration") for sp in (_choose_swap(state, m, near, instead=True),
                                                         _choose_swap(state, m, near)))


def _focus_check(state: GameState) -> list[Event]:
    """A caster that can't act (stunned, paralysed...) loses its focus, and a caster's spell that has ended for
    the hero (a passed save) no longer needs it: keep what the hero is under in step with who's concentrating."""
    enc, ch = state.encounter, state.character
    if not enc:
        return []
    events = []
    for m in enc.combatants:
        if m.is_player or not m.concentrating:
            continue
        if not m.active or rules.cannot_act(m.conditions):
            events += end_monster_concentration(state, m, " (it can't keep its focus)" if m.active else "")
        elif not _lasting(m) and not any(
                t.get("concentration") and t.get("by") == m.id and c in ch.conditions
                for c, t in ch.condition_timers.items()):
            m.concentrating = ""  # (the hero shook it off)
    return events


def _lulled(state: GameState, m: Combatant) -> bool:
    """The hero is under its spell that any damage would break (Sleep, Hypnotic Pattern, a Nightmare): it holds
    off for now, unless they're out cold (then it strikes: Advantage, and a critical hit from within 5 feet)."""
    ch = state.character
    return any(t.get("wakes") and t.get("by") == m.id and c in ch.conditions and c != "unconscious"
               for c, t in ch.condition_timers.items())


def _limited(sp: dict) -> int:
    """How many times a fight it can use this (0: as often as it likes)."""
    return sp.get("uses") or (1 if sp.get("once") else 0)


def _spent(m: Combatant, sp: dict) -> bool:
    if sp.get("spell") and "befuddled" in m.flags:  # (Befuddlement: it can't cast spells)
        return True
    return bool(_limited(sp)) and m.used.count(sp["name"]) >= _limited(sp)


def _spell_rays(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """A spell with attack rolls: one for each ray (a red dragon's Scorching Ray: three), each a ranged spell
    attack; then an Ice Knife's shard explodes, hit or miss (a DEX save, or the cold damage)."""
    ch = state.character
    atk = {"name": sp["name"], "bonus": sp["spell_attack"], "damage": sp["damage"], "type": sp["type"],
           "ranged": True, "spell": True, **{k: sp[k] for k in ("on_hit", "miss_half") if k in sp}}
    events = []
    for _ in range(sp.get("rays", 1)):
        if ch.hp <= 0 or ch.death.dead or not m.active:
            break
        events += _monster_attack(state, dice, m, atk)
    if sp.get("burst") and not ch.death.dead and m.active:  # (it explodes even on a hero the shard dropped)
        events += _breath(state, dice, m, {"name": f"{sp['name']} (the shard explodes)", **sp["burst"]})
    return events


def _enchantment_at_one(sp: dict) -> bool:
    """A monster's Enchantment spell aimed at the hero alone (a Staff of Charming can resist or reflect it)."""
    key = S.find(sp.get("name", "")) if sp.get("spell") else None
    return bool(key and S.SPELLS[key].get("school") == "enchantment" and not sp.get("area"))


def _use_swap(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """One of those moves (see _swap_move), with saves against it marked as against a spell if it is one."""
    actions.AGAINST_SPELL[0] = bool(sp.get("spell"))
    actions.ENCHANTMENT[0] = _enchantment_at_one(sp)
    actions.SAVE_SOURCE[0] = m.kind
    try:
        soaked = WI.absorb(state, dice, m, sp)  # (a Rod of Absorption)
        if soaked:
            return soaked
        return _swap_move(state, dice, m, sp)
    finally:
        actions.AGAINST_SPELL[0] = actions.TURNED[0] = actions.FAILED_SPELL[0] = actions.ENCHANTMENT[0] = False
        actions.SAVE_SOURCE[0] = ""


def _swap_move(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """One of those moves: a saving throw, then damage (and a drain of max HP), a condition, or a push."""
    ch = state.character
    if sp.get("swallow"):
        return _swallow(state, dice, m, sp)
    countered, stopped = _hero_counterspell(state, dice, m, sp)
    if stopped:
        return countered
    if sp.get("heal"):  # (a guardian naga's Cure Wounds, on itself)
        if sp.get("spell"):
            _seen(m)
        return countered + _monster_heal(state, dice, m, sp, m)
    if _limited(sp):
        m.used.append(sp["name"])
    if sp.get("recharge"):
        sp["ready"] = False
    if sp.get("spell") and not sp.get("invisible"):
        _seen(m)  # (casting a spell ends Invisibility)
    events = countered
    if sp.get("concentration"):
        events += end_monster_concentration(state, m)
        m.concentrating = sp["name"]
    if sp.get("invisible"):
        _add_condition(m, "invisible")
        verb = f"casts {sp['name']} and vanishes" if sp.get("spell") else "turns invisible"
        return events + [Event("combat", f"[#f7768e]{m.name} {verb}![/] [dim](Attacks against it have disadvantage "
                                         "and its own have advantage, until it attacks.)[/dim]",
                               f"{m.name} turns invisible (until it attacks)")]
    verb = "casts" if sp.get("spell") else "uses"
    events.append(Event("combat", f"[#f7768e]{m.name} {verb} {sp['name']}![/]", f"{m.name} {verb} {sp['name']}"))
    if sp.get("zone"):  # (Spirit Guardians around it, a Moonbeam on you: they burn on and on)
        events.append(info(f"   [dim]{ZONE_TEXT[sp['zone']].format(m=m.name)}[/dim]", f"{m.name}'s {sp['name']}: "
                           f"{ZONE_TEXT[sp['zone']].format(m=m.name)}"))
        return events + (_zone(state, dice, m) if sp["zone"] == "beam" else [])  # (a Moonbeam appears on you)
    if sp.get("half"):  # (an area spell: a Fireball, a Lightning Bolt; a planetar's Holy Burst, twice)
        for i in range(sp.get("times", 1)):
            if i and (ch.hp <= 0 or ch.death.dead or state.encounter.swallowed_by):
                break
            events += _breath(state, dice, m, sp)
        return events
    if sp.get("spell_attack"):  # (a dragon's Scorching Ray, Guiding Bolt, Ice Knife, Acid Arrow)
        return events + _spell_rays(state, dice, m, sp)
    if sp.get("auto"):  # (Magic Missile: every dart hits)
        blocked, ev = _shield_vs_missile(state, m, sp)
        if blocked:
            return events + ev
        r = dice.roll(sp["damage"])
        events.append(Event("roll", f"   ✦ {sp['name']} · {r.detail()} {sp['type']} [dim](no roll to hit: it "
                                    "always hits)[/dim]", f"{sp['name']}: {r.total} {sp['type']}"))
        return events + actions.damage_player(state, dice, [(r.total, sp["type"])])
    cond = sp.get("condition")
    if sp.get("cond_max_size") and SIZES.index(ch.size) > SIZES.index(sp["cond_max_size"]):
        cond = None  # (a Shield Bash hurts a big hero, but doesn't knock them down)
    kills = bool(sp.get("kill")) and ch.hp <= sp["kill"]  # (Power Word Kill, a solar's Slaying Bow: 100 HP or
    rolled = dice.roll(sp["damage"]) if sp.get("damage") and not kills else None  # fewer, and you die)
    more = [(dice.roll(d), t) for d, t in sp.get("extra", [])] if rolled else []  # (a salamander's: fire too)
    if rolled:
        events.append(Event("roll", f"   💥 {sp['name']}: {rolled.detail()} {sp['type']}"
                                    + "".join(f" + {r.detail()} {t}" for r, t in more),
                            f"{sp['name']}: {rolled.total} {sp['type']}"
                            + "".join(f" + {r.total} {t}" for r, t in more)))
    lasts = " until the end of your next turn" if sp.get("rounds") == 1 else ""
    bad = [f"{rolled.total} {sp['type']} damage"] if rolled else []
    bad += ["your max HP drops by as much"] if sp.get("drain") else []
    bad += ["you're pushed out of its reach"] if sp.get("push") else []
    bad += ["you're dragged up to it"] if sp.get("pull") and m.range == "far" else []
    bad += ["you're grabbed"] if sp.get("grapple") and not ch.grappled_by else []
    bad += [f"an infernal wound: you lose {sp['wound']} HP at the start of each of your turns"] \
        if sp.get("wound") and "wounded" not in ch.conditions else []
    bad += ["a level of exhaustion (the years pile onto you)"] if sp.get("exhaust") else []
    bad += ["you lose your concentration"] if sp.get("quake") and ch.concentration else []
    bad += [f"you're {cond}{lasts}" + (f" (and {sp['with']})" if sp.get("with") else "")] \
        if cond and cond not in ch.conditions else []
    if sp.get("drops") and ch.hp <= sp["drops"]:
        bad = ["you drop to 0 HP"]
    if kills:
        bad = ["you die"]
    if sp.get("no_save"):  # (Power Word Stun: no save to resist it, only to shake it off later)
        ev, ok = [], False
    else:
        ev, ok = actions.saving_throw(state, dice, sp["save"], sp["dc"], vs_condition=cond,
                                      adv=sp.get("save_adv", 0), why=f"against {m.name}'s {sp['name']}",
                                      stakes=f"If it fails, {' and '.join(bad)}.")
    events += ev
    total = actions.LAST_SAVE.get("total")
    if not ok and sp.get("by5") and cond:  # (a pseudodragon's Sting: badly failed, you pass out)
        if rolled:
            events += actions.damage_player(state, dice, [(rolled.total, sp["type"])])
        if cond not in ch.conditions and not ch.death.dead:
            events += actions.set_condition(state, cond, True, minutes=sp.get("minutes"), hold=False)
        return events + _failed_by_5(state, m, sp, total, cond)
    if not ok and sp.get("drops") and ch.hp <= sp["drops"]:  # (a Death Glare: worn down, you drop)
        events.append(Event("combat", f"[b #f7768e]{m.name}'s glare stops your heart: you drop to 0 HP.[/]",
                            f"{m.name}'s {sp['name']} drops the PC to 0 HP"))
        return events + actions.damage_player(state, dice, ch.hp + ch.temp_hp)
    if not ok and kills:  # (no death saves: it ends your life)
        ch.hp, ch.death.dead = 0, True
        events.append(Event("combat", f"[b #f7768e]💀 {m.name}'s {sp['name']} ends your life: you had "
                                      f"{sp['kill']} HP or fewer. You have died.[/]",
                            f"PC died: {m.name}'s {sp['name']} (they had {sp['kill']} HP or fewer)"))
        return events
    if not ok and sp.get("hp_limit"):  # (a Nightmare: sleep if you're worn down, or the psychic damage)
        if ch.hp > sp["hp_limit"]:
            cond = None
        else:
            rolled = None
    if ok:
        if sp.get("shrug"):  # (a mummy's Dreadful Glare: immune to it now)
            m.used.append(f"{sp['name']} shrugged")
        if sp.get("concentration") and not sp.get("moves"):  # (the spell ends on a success; a djinni's
            m.concentrating = ""  # whirlwind stays, to be moved onto you again)
        if rolled and sp.get("half_on_save"):  # (Phantasmal Killer: half the damage, and it's over)
            evaded = _evades(state, sp)
            half = 0 if evaded else rolled.total // 2
            events.append(Event("combat", "   🌀 Evasion: you twist out of the way, and take no damage." if evaded
                                else f"   You take {half} {sp['type']} damage (half, for the save).",
                                f"PC takes {half} {sp['type']} damage from {sp['name']} (saved)"))
            if half:
                events += actions.damage_player(state, dice, [(half, sp["type"])])
            if sp.get("drain") and not sp.get("fail_drain"):  # (a succubus's Draining Kiss: max HP down even on
                # a save; Harm only on a failure)
                events += actions.drain_max_hp(state, half // 2 if sp["type"] in ch.resist else half,
                                               f"{m.name}'s {sp['name']}")
        return events
    if rolled:
        full = rolled.total // 2 if sp.get("half_on_save") and _evades(state, sp) else rolled.total
        taken = full // 2 if sp["type"] in ch.resist else full
        events += actions.damage_player(state, dice, [(full, sp["type"])] + [(r.total, t) for r, t in more],
                                        spares=m.id if sp.get("gentle") else "")  # (a vampire's charm holds)
        if isinstance(sp.get("drain"), str):  # (a vampire spawn's Bite: only the necrotic part)
            taken = sum(r.total // (2 if t in ch.resist else 1) for r, t in more if t == sp["drain"])
        if sp.get("fail_drain"):  # (Harm can't take the max HP below 1)
            taken = min(taken, ch.hp_max - 1)
        if sp.get("drain"):
            events += actions.drain_max_hp(state, taken, f"{m.name}'s {sp['name']}")
        if sp.get("heals") and taken and m.hp < m.hp_max:
            back = min(taken, m.hp_max - m.hp)
            m.hp += back
            events.append(Event("combat", f"   [#f7768e]{m.name} drinks in your life: it regains {back} HP.[/]",
                                f"{m.name} regains {back} HP"))
    if sp.get("wound") and "wounded" not in ch.conditions and ch.hp > 0 and not ch.death.dead:
        events += _give_wound(state, m, sp["wound"], sp.get("medicine", 12))  # (a horned devil's Infernal Tail)
    if sp.get("exhaust") and not ch.death.dead:  # (a sphinx of lore's Weight of Years)
        events += actions._exhaustion(state, sp["exhaust"])
        if not ch.death.dead:
            events[-1].text += " [dim](You look decades older while it lasts.)[/dim]"
    if sp.get("quake") and ch.concentration and not ch.death.dead:  # (a tarrasque's World-Shaking Movement)
        events += actions.drop_concentration(state)
    if sp.get("push") and m.range == "close" and not ch.grappled_by:
        m.range = "far"
        events.append(Event("combat", f"   The blast hurls you back, out of {m.name}'s reach.",
                            f"{m.name} pushes the PC out of reach"))
    if (sp.get("pull") and m.range == "far" and not ch.grappled_by and ch.hp > 0
            and SIZES.index(ch.size) <= SIZES.index(sp["pull"])):  # (a chain devil's Infernal Chain reels you in)
        m.range, m.cover = "close", ""
        events.append(Event("combat", f"   The chain drags you right up to {m.name}.", f"{m.name} pulls the PC close"))
    if sp.get("grapple") and not ch.grappled_by and ch.hp > 0:
        ch.grappled_by = {"id": m.id, "dc": sp["grapple"], "name": m.name}
        events += actions.set_condition(state, "grappled", True)
        events[-1].text += f" [dim](escape DC {sp['grapple']}: /escape)[/dim]"
        if sp.get("drowns"):  # (a water elemental's Whelm: inside it, you drown)
            ch.grappled_by["drowns"] = sp["drowns"]
            events[-1].text += " [dim](You can't breathe in there.)[/dim]"
        if sp.get("holds"):  # (a couatl's coils: restrained while it holds you)
            ch.grappled_by["also"] = sp["holds"]
            events += actions.set_condition(state, sp["holds"], True, hold=False)
            events[-1].text += f" [dim](For as long as {m.name} holds you.)[/dim]"
        for more in sp.get("more", []):  # (a shambling mound: blinded inside it too)
            if more not in ch.conditions:
                ch.grappled_by.setdefault("more", []).append(more)
                events += actions.set_condition(state, more, True, hold=False)
        if sp.get("pounds"):  # (an invisible stalker's Vortex: thunder at the start of its turns, and no voice)
            ch.grappled_by.update(pounds=sp["pounds"], no_voice=True)
            events[-1].text += (f" [dim]({sp['pounds']} thunder at the start of each of its turns, and the wind "
                                "steals your voice: no spells while it holds you.)[/dim]")
        if sp.get("shocks"):  # (and its lightning, at the start of each of your turns)
            ch.grappled_by["shocks"] = sp["shocks"]
            events[-1].text += f" [dim]({sp['shocks']} lightning at the start of each of your turns.)[/dim]"
    if cond and cond not in ch.conditions and not ch.death.dead:
        again = {"save": sp["save"], "dc": sp["dc"]} if sp.get("repeat") or sp.get("worse") else {}
        events += actions.set_condition(state, cond, True, rounds=sp.get("rounds"), minutes=sp.get("minutes"),
                                        hold=False, **again)
        timer = ch.condition_timers.get(cond) if cond in ch.conditions else None
        if rules.no_reactions([cond, sp.get("with") or ""]) and cond in ch.conditions:
            state.encounter.reaction_used = True
        if cond == "banished" and cond in ch.conditions and ch.grappled_by:  # (gone from the grip that held them)
            events += actions.release_grapple(state)
        if sp.get("vines") and cond in ch.conditions and not ch.grappled_by:  # (Entangle: /escape the plants)
            ch.grappled_by = {"id": None, "dc": sp["dc"], "name": "the vines", "cond": cond, "athletics": True}
            events[-1].text += f" [dim](Break free with an action: /escape, DC {sp['dc']}.)[/dim]"
        lasting = sp.get("concentration") or sp.get("wakes") or sp.get("its_turn") or sp.get("until_dies")
        if cond in ch.conditions and lasting and timer is None:
            timer = ch.condition_timers[cond] = {}  # (no clock: it lasts as long as the caster keeps it going)
        if timer is not None:
            timer["by"] = m.id  # (charmed: you can't attack it; frightened: can't come closer)
            timer.update({k: sp[k] for k in ("worse", "lure", "wakes", "concentration", "sting", "its_turn",
                                             "hurt_save", "festers", "fester_type", "weak", "until_dies",
                                             "hurt_ends", "die")
                          if sp.get(k)})  # (its_turn: until the start of its next turn)
            if sp.get("its_turn") == "end":  # (until the END of its next turn)
                del timer["its_turn"]
                timer["its_turn_end"] = state.encounter.round
            if sp.get("with") and not sp.get("both"):
                timer["with"] = sp["with"]
            if sp.get("concentration"):
                events[-1].text += f" [dim](While {m.name} keeps the spell going: hurt it to break its focus.)[/dim]"
            if sp.get("worse"):
                events[-1].text += (f" [dim](Save again at the end of your next turn: fail, and you're "
                                    f"{sp['worse']['condition']}.)[/dim]")
        if sp.get("with") and cond in ch.conditions and not sp.get("both"):
            events += actions.set_condition(state, sp["with"], True, hold=False)
            if sp["with"] in ch.conditions:
                events[-1].text += f" [dim](For as long as you're {cond}.)[/dim]"
    if sp.get("both") and sp.get("with") not in ch.conditions and not ch.death.dead:  # (a lamia: charmed AND
        events += actions.set_condition(state, sp["with"], True, minutes=sp.get("minutes"), hold=False)  # poisoned)
    return events


def _swallow(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """It swallows the hero it's holding: blinded and restrained inside it, out of everyone else's reach."""
    ch, enc = state.character, state.encounter
    gulp = sp["swallow"]
    if gulp.get("engulf"):
        return _engulf(state, dice, m, sp)
    events = []
    if sp.get("save"):  # (a behir's or remorhaz's Swallow, its bonus action: a save to keep out of its throat)
        how = " [dim](its bonus action)[/dim]" if sp.get("bonus") else ""
        events.append(Event("combat", f"[#f7768e]{m.name} tries to swallow you![/]{how}",
                            f"{m.name} uses {sp['name']}{' (bonus action)' if how else ''} on the PC it holds"))
        bite = f" ({sp['damage']} {sp['type']} and)" if sp.get("damage") else ""  # (a kraken's beak bites first)
        ev, ok = actions.saving_throw(state, dice, sp["save"], sp["dc"], why=f"against {m.name}'s {sp['name']}",
                                      stakes=f"If it fails, it{bite} swallows you whole.")
        events += ev
        if ok:
            return events + [Event("combat", "   You brace yourself against its jaws and aren't swallowed.",
                                   "PC isn't swallowed (saved)")]
        if sp.get("damage"):
            r = dice.roll(sp["damage"])
            events.append(Event("roll", f"   💥 {sp['name']}: {r.detail()} {sp['type']}",
                                f"{sp['name']}: {r.total} {sp['type']}"))
            events += actions.damage_player(state, dice, [(r.total, sp["type"])])
        if ch.death.dead:
            return events
    actions.release_grapple(state)
    enc.swallowed_by, m.range = m.id, "close"
    burns = f" and {gulp['fire']} fire" if gulp.get("fire") else ""
    whose, gut = ("your" if gulp.get("hero_start") else "its"), gulp.get("gut", 30)  # (a kraken's acid: at the
    # start of your turns)
    when = (f" Its stomach burns you ({gulp['acid']} acid{burns}) at the start of each of {whose} turns. Hurt it "
            f"{gut} or more in one turn from inside and it may throw you up.") if gulp.get("regurgitate") else ""
    held = "restrained" if gulp.get("sighted") else "blinded and restrained"  # (inside a kraken you can see)
    events.append(Event("combat", f"[#f7768e]{m.name} swallows you whole![/] [dim]Inside, you're {held}, and "
                                  "nothing outside can reach you, nor you it: you can only attack "
                                  f"{m.name}.{when}[/dim]",
                        f"{m.name} swallows the PC ({held} inside it; only it can be attacked, and "
                        "only by the PC)" + (f"; {gulp['acid']} acid{burns} at the start of each of {whose} turns; "
                                             f"{gut}+ damage from inside in a turn: a DC {gulp['regurgitate']} CON "
                                             "save or it regurgitates them" if gulp.get("regurgitate") else "")))
    for c in ("restrained",) if gulp.get("sighted") else ("blinded", "restrained"):
        if c not in ch.conditions:
            ch.conditions.append(c)
    if not gulp.get("disgorge") and not _late_gut(gulp):  # (a toad's acid burns at the end of each of its
        events += _digest(state, dice, m)  # turns, this one too; a behir's from the start of its next)
    return events


def _gulp(m: Combatant) -> dict:
    """What its Swallow does ({} if it has none)."""
    return next((s["swallow"] for s in m.specials if s.get("swallow")), {})


def _late_gut(gulp: dict) -> bool:
    """Its acid doesn't burn at the end of its turns: at the start of them (a behir) or of the hero's (a kraken),
    so on its turn it can fight the hero's friends."""
    return bool(gulp.get("start") or gulp.get("hero_start"))


def _stomach(state: GameState, dice: Dice) -> list[Event]:
    """The start of the hero's turn inside a kraken: its acid burns."""
    enc = state.encounter
    m = enc.get(enc.swallowed_by) if enc and enc.swallowed_by else None
    if not m or not m.active or not _gulp(m).get("hero_start") or state.character.death.dead:
        return []
    return _digest(state, dice, m)


def _regurgitate(state: GameState, dice: Dice) -> list[Event]:
    """The end of the hero's turn inside a behir or remorhaz: 30 or more damage from inside this turn, and it must
    pass a CON save or throw them up, prone beside it."""
    enc = state.encounter
    m = enc.get(enc.swallowed_by) if enc and enc.swallowed_by else None
    hurt = m.flags.pop("gutted", None) if m else None
    if not hurt or hurt[1] < _gulp(m).get("gut", 30) or not _gulp(m).get("regurgitate") or not m.active:
        return []
    ev, ok = _monster_save(dice, m, "CON", _gulp(m)["regurgitate"])
    if ok:
        return [ev, Event("combat", f"   {m.name} heaves, but keeps you down.", f"{m.name} keeps the PC swallowed")]
    return [ev] + free_swallowed(state, f"{m.name} retches and throws you up!")


def _digest(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """The end of its turn with the hero inside: stomach acid, and a frog then spits them out."""
    ch = state.character
    gulp = _gulp(m)
    r = dice.roll(gulp["acid"])
    heat = dice.roll(gulp["fire"]) if gulp.get("fire") else None  # (a remorhaz's belly burns too)
    what = "acid" if gulp.get("engulf") else "stomach acid"
    burn = (f" + {heat.detail()} fire", f" + {heat.total} fire") if heat else ("", "")
    events = [Event("roll", f"   🧪 {m.name}'s {what} · {r.detail()} acid{burn[0]}",
                    f"Acid inside {m.name}: {r.total}{burn[1]}")]
    events += actions.damage_player(state, dice, [(r.total, "acid")] + ([(heat.total, "fire")] if heat else []))
    if gulp.get("disgorge") and ch.hp > 0 and not ch.death.dead:
        events += free_swallowed(state, f"{m.name} spits you out.")
    return events


def _engulf(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """A gelatinous cube rolls over the hero: a DEX save for half the acid, or they're inside it (restrained, not
    breathing, burned at the start of each of its turns) until they haul themselves out or it dies."""
    ch, enc = state.character, state.encounter
    rolled = dice.roll(sp["damage"])
    events = [Event("combat", f"[#f7768e]{m.name} surges over you, trying to engulf you![/]",
                    f"{m.name} uses {sp['name']}"),
              Event("roll", f"   💥 {sp['name']}: {rolled.detail()} {sp['type']}", f"{sp['name']}: {rolled.total}")]
    ev, ok = actions.saving_throw(state, dice, sp["save"], sp["dc"], why=f"against {m.name}'s {sp['name']}",
                                  stakes=f"If it fails, {rolled.total} {sp['type']} damage and you're inside it; "
                                         "half the damage if you succeed.")
    events += ev
    evasion = ch.cls in ("rogue", "monk") and ch.level >= 7 and not rules.cannot_act(ch.conditions)
    amount = (0 if evasion else rolled.total // 2) if ok else (rolled.total // 2 if evasion else rolled.total)
    why = " (half, for the save)" if amount and amount < rolled.total else ""
    events.append(Event("combat", f"   You take {amount} {sp['type']} damage{why}." if amount else
                        "   You take no damage.", f"PC takes {amount} {sp['type']} damage from {sp['name']}"))
    if amount:
        events += actions.damage_player(state, dice, [(amount, sp["type"])])
    if ok:
        return events + [Event("combat", "   You throw yourself clear.", "PC avoids being engulfed")]
    if ch.death.dead:
        return events
    events += actions.release_grapple(state)
    enc.swallowed_by, m.range = m.id, "close"
    if "restrained" not in ch.conditions:
        ch.conditions.append("restrained")
    if not enc.underwater:
        enc.breath = max(5, 10 * (1 + ch.mod("CON")))  # (a breath to hold)
    dc = sp["swallow"]["engulf"]
    return events + [Event("combat", f"[#f7768e]You're inside {m.name}![/] [dim]Restrained, you can't breathe, and "
                                     f"its acid burns you at the start of each of its turns. Get out with /escape (an "
                                     f"action, a DC {dc} Strength (Athletics) check), or attack it from inside: "
                                     "nothing else can reach you in there.[/dim]",
                           f"{m.name} engulfs the PC: restrained, suffocating, {sp['swallow']['acid']} acid at the "
                           f"start of each of its turns; escape is an action, DC {dc} Strength (Athletics). They "
                           "can't cast spells with spoken words in there")]


def _engulfed(state: GameState) -> Combatant | None:
    """The gelatinous cube the hero is inside, if they are."""
    enc = state.encounter
    m = enc.get(enc.swallowed_by) if enc and enc.swallowed_by else None
    return m if m and any((s.get("swallow") or {}).get("engulf") for s in m.specials) else None


def _smothering(state: GameState, dice: Dice) -> list[Event]:
    """The start of the hero's turn wrapped in a rug of smothering: it crushes them."""
    ch, enc = state.character, state.encounter
    grip = ch.grappled_by or {}
    m = enc.get(grip.get("id", "")) if enc and grip.get("smother") else None
    if not m or not m.active or ch.death.dead:  # (even at 0 HP: each blow is a failed death save)
        return []
    r = dice.roll(grip["smother"])
    return [Event("roll", f"🎲 {m.name} squeezes the breath out of you · {r.detail()} bludgeoning",
                  f"{m.name} smothers the PC: {r.total}")] + actions.damage_player(state, dice, r.total,
                                                                                   "bludgeoning")


def _bleed(state: GameState, dice: Dice) -> list[Event]:
    """The start of the hero's turn with an infernal wound (a bearded devil's glaive): HP lost."""
    ch = state.character
    wound = ch.condition_timers.get("wounded", {}) if "wounded" in ch.conditions else {}
    if not wound or ch.hp <= 0 or ch.death.dead:
        return []
    r = dice.roll(wound.get("wound", "1d10"))
    return [Event("roll", f"💔 Your infernal wound bleeds · {r.detail()} HP lost",
                  f"PC's infernal wound: {r.total} HP lost")] + actions.damage_player(state, dice, r.total, "")


def _gibber(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """A gibbering mouther's babble at the start of the hero's turn: a WIS save, or a d8 decides the turn: 1-4
    nothing, 5-6 nothing but stumbling about, 7-8 a swing at whoever's in reach."""
    ch, enc = state.character, state.encounter
    events = [info(f"[#f7768e]{m.name}'s {sp['name']}:[/] {sp['desc']}", f"{m.name}'s {sp['name']}")]
    ev, ok = actions.saving_throw(state, dice, sp["save"], sp["dc"], why=f"against {m.name}'s {sp['name']}",
                                  stakes="If it fails, a d8 decides what you do this turn, and it's mostly nothing.")
    events += ev
    if ok:
        return events
    r = dice.roll("1d8")
    near = [e for e in enc.active_enemies() if e.range == "close"]
    if r.total >= 7 and near:
        t = near[dice.roll(f"1d{len(near)}").total - 1] if len(near) > 1 else near[0]
        events.append(Event("combat", f"   🎲 {r.detail()}: you lash out wildly at {t.name}.",
                            f"Gibbering: the PC attacks a random creature in reach, {t.name}, and loses the rest of "
                            "the turn"))
        events += player_attack(state, dice, t.id, _default_weapon(ch, melee_only=True))
    elif r.total >= 5:
        events.append(Event("combat", f"   🎲 {r.detail()}: you stumble about aimlessly, getting nowhere.",
                            "Gibbering: the PC wanders aimlessly and loses the turn"))
    else:
        what = "nothing in reach to swing at, you" if r.total >= 7 else "you"
        events.append(Event("combat", f"   🎲 {r.detail()}: {what} just stand there, babbling back at it.",
                            "Gibbering: the PC does nothing this turn"))
    if state.encounter and ch.hp > 0:
        events += actions.set_condition(state, "babbling", True, rounds=1, hold=False)
    return events


def _can_feed(state: GameState, m: Combatant) -> bool:
    """A will-o'-wisp can feed on the hero: down at 0 HP (alive), beside it, and seen."""
    ch = state.character
    return (ch.hp <= 0 and not ch.death.dead and m.range == "close" and m.active and "invisible" not in ch.conditions
            and "blinded" not in m.conditions and not rules.cannot_act(m.conditions)
            and not state.encounter.swallowed_by)


def _feeds(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """Consume Life as its bonus action when the hero is down: before it gives up on them, or after dropping them."""
    sp = next((s for s in m.specials if s.get("consume")), None)
    return _consume_life(state, dice, m, sp) if sp and _can_feed(state, m) else []


def _consume_life(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """A will-o'-wisp feeds on the dying hero beside it: a CON save, or they die and it heals."""
    ch = state.character
    _seen(m)  # (it ends its Vanish)
    events = [Event("combat", f"[#f7768e]{m.name} drifts down to feed on your fading life![/] [dim](its bonus "
                              "action)[/dim]", f"{m.name} uses {sp['name']} on the dying PC")]
    ev, ok = actions.saving_throw(state, dice, sp["save"], sp["dc"], why=f"against {m.name}'s {sp['name']}",
                                  stakes="If it fails, you die.")
    events += ev
    if ok or state.acting == "partner":  # (a partner is only ever knocked out)
        return events + [Event("combat", "   You cling on to life.", "PC resists Consume Life")]
    ch.death.dead = True
    r = dice.roll(sp["consume"])
    before = m.hp
    m.hp = min(m.hp_max, m.hp + r.total)
    return events + [Event("combat", f"[b #f7768e]💀 {m.name} drinks the last of your life. You have died.[/]",
                           f"PC died: {m.name}'s {sp['name']}"),
                     Event("roll", f"   💚 {m.name} regains {r.detail()} HP ({m.hp - before})",
                           f"{m.name} regains {m.hp - before} HP")]


def _loathsome(state: GameState) -> list[Event]:
    """The end of any turn: a troll that's Bloodied and took 15+ slashing damage this turn loses a limb (4 times a
    day), which drops and fights on its own, acting right after the troll. Each missing limb is a level of
    exhaustion (−2 to its attacks and saves) until it regains HP."""
    enc, events = state.encounter, []
    for m in list(enc.combatants) if enc else []:
        m.flags.pop("head_cut", None)  # (a hydra's 25 damage counts a turn at a time)
        m.flags.pop("gutted", None)  # (as does a behir's 30 from inside)
        cut = m.flags.pop("slashed", None)
        if not cut or cut[1] < 15 or not m.bloodied or m.status != "active" or m.used.count("limb") >= 4:
            continue
        m.used.append("limb")
        m.flags["limbless"] = ["limbs", m.flags.get("limbless", ["limbs", 0])[1] + 1]
        n = sum(1 for c in enc.combatants if c.kind == "troll limb") + 1
        limb = make_monster("troll limb", f"Troll Limb {n}" if n > 1 else "Troll Limb", f"troll-limb-{n}")
        limb.xp, limb.range, limb.initiative = 0, m.range, m.initiative
        i = enc.combatants.index(m)
        enc.combatants.insert(i + 1, limb)
        if enc.turn > i:
            enc.turn += 1
        events.append(Event("combat", f"[b #e0af68]A limb is hacked off {m.name}, and it crawls at you on its own![/]"
                                      f" [dim]({limb.name}: {limb.hp} HP, it acts right after {m.name}. "
                                      f"{m.name} fights worse, −2 to its attacks and saves for each lost limb, until "
                                      "it regrows them.)[/dim]",
                            f"{m.name} loses a limb (Loathsome Limbs): {limb.name} joins the fight, {limb.hp} HP, "
                            f"acting after it; {m.name} has {m.flags['limbless'][1]} exhaustion until it regains HP"))
    return events


def _behead(m: Combatant, total: int, parts: dict[str, int]) -> list[Event]:
    """A hydra's Multiple Heads: 25 or more damage in a single turn kills one of its heads (once a turn), and it
    dies with its last. Fire since its last turn stops the heads growing back."""
    if parts.get("fire") and "fire" not in m.immune:
        m.flags["cauterized"] = ["heads", 0]
    hurt = m.flags.setdefault("head_cut", ["turn", 0])
    if hurt[0] == "done" or not total:
        return []
    hurt[1] += total
    if hurt[1] < 25:
        return []
    hurt[0] = "done"
    m.multiattack = max(0, m.multiattack - 1)
    m.flags["heads_lost"] = ["heads", m.flags.get("heads_lost", ["heads", 0])[1] + 1]
    if not m.multiattack:
        m.hp = 0
        return [Event("combat", f"   [b #9ece6a]{m.name}'s last head dies![/]", f"{m.name}'s last head dies")]
    grow = ("Its stump is seared: it won't grow back." if "cauterized" in m.flags else
            "At the end of its turn it grows two in its place, unless fire burns it first.")
    return [Event("combat", f"   [b #9ece6a]One of {m.name}'s heads dies![/] [dim]({m.multiattack} left. {grow})[/dim]",
                  f"One of {m.name}'s heads dies (25+ damage this turn): {m.multiattack} heads left; it grows two "
                  "back for each at the end of its turn unless it takes fire damage first")]


def _regrow_heads(m: Combatant) -> list[Event]:
    """The end of a hydra's turn: two heads for each that died since its last turn, and 20 HP back, unless it
    took fire damage since then."""
    if "multiple heads" not in m.traits:
        return []
    lost = m.flags.pop("heads_lost", ["heads", 0])[1]
    burned = m.flags.pop("cauterized", None)
    if not lost or not m.active:
        return []
    if burned:
        return [Event("combat", f"   [dim]{m.name}'s burned stumps don't grow back.[/dim]",
                      f"{m.name} grows no new heads (fire): {m.multiattack} heads")]
    m.multiattack += 2 * lost
    back = min(20, m.hp_max - m.hp)
    m.hp += back
    return [Event("combat", f"   [#e0af68]{m.name} grows {2 * lost} new heads, {m.multiattack} now, and regains {back} "
                            "HP![/]", f"{m.name} grows {2 * lost} heads ({m.multiattack} now) and regains {back} HP")]


def _limbless(m: Combatant) -> int:
    """A troll missing limbs: 2 off its d20 rolls for each."""
    return 2 * m.flags["limbless"][1] if "limbless" in m.flags else 0


def _split(state: GameState, m: Combatant) -> list[Event]:
    """An ochre jelly's Split: two jellies a size smaller, sharing its HP. The new one gives no XP."""
    enc = state.encounter
    m.reaction_used = True
    half = m.hp // 2
    m.size = SIZES[SIZES.index(m.size) - 1]
    m.hp = m.hp_max = half
    n = sum(1 for c in enc.combatants if c.kind == m.kind) + 1
    twin = Combatant(**{**vars(m), "id": f"{m.kind.replace(' ', '-')}-{n}", "xp": 0, "person": "",
                        "name": f"{M.MONSTERS[m.kind]['name']} {n}", "conditions": list(m.conditions),
                        "flags": {k: list(v) for k, v in m.flags.items()}, "used": list(m.used),
                        "specials": [dict(s) for s in m.specials], "attacks": [dict(a) for a in m.attacks],
                        "timers": dict(m.timers), "save_ends": dict(m.save_ends)})
    i = enc.combatants.index(m)
    enc.combatants.insert(i + 1, twin)
    if enc.turn > i:
        enc.turn += 1
    word = M.MONSTERS[m.kind]["name"].split()[-1].lower()
    word = word[:-1] + "ies" if word.endswith("y") else word + "s"
    return [Event("combat", f"[#e0af68]{m.name} splits in two![/] [dim]({twin.name} wobbles away from it: two "
                            f"{m.size} {word} now, {half} HP each.)[/dim]",
                  f"{m.name} splits: {m.name} and {twin.name}, {m.size}, {half} HP each (the new one gives no XP)")]


def free_swallowed(state: GameState, how: str, prone: bool = True) -> list[Event]:
    """Out of the monster that swallowed the hero (spat out, or it died): prone, no longer blinded or held."""
    ch, enc = state.character, state.encounter
    if not enc or not enc.swallowed_by:
        return []
    enc.swallowed_by = ""
    for c in ("blinded", "restrained"):
        if c in ch.conditions and c not in ch.condition_timers:
            ch.conditions.remove(c)
    if not prone:  # (out of a gelatinous cube: on their feet beside it)
        return [Event("combat", f"[#9ece6a]{how}[/]", "PC is out of the monster that engulfed them")]
    if "prone" not in ch.conditions:
        ch.conditions.append("prone")
    return [Event("combat", f"[#9ece6a]{how}[/] [dim]You're out, on the ground (prone).[/dim]",
                  "PC is out of the monster that swallowed them, prone")]


def condition_source(ch, condition: str) -> str | None:
    """Who gave the hero this condition (a charmer, what they fear), if the game knows."""
    return ch.condition_timers.get(condition, {}).get("by") if condition in ch.conditions else None


def hero_flies(ch) -> bool:
    """The hero can fly (the Fly spell), so a flyer in the air isn't out of their reach."""
    return ch.concentration == "fly" or "fly" in ch.effects or "fly" in ch.potions


# ── Companions ──────────────────────────────────────────────────────────────

SUMMON_COUNT_NAMES = ("", "", " 2", " 3", " 4", " 5", " 6", " 7", " 8", " 9")


def summon_stats(state: GameState, key: str, slot: int, choice: str | None) -> list[tuple[str, str, dict | None]]:
    """The creatures a summoning spell makes, as (name, kind, stat block or None for the monster's own)."""
    ch = state.character
    atk = sum(v for _, v in ch.spell_attack_parts())
    mod = ch.mod(ch.spell_ability) if ch.spell_ability else 0
    abilities = {"STR": 16, "DEX": 10, "CON": 10, "INT": 3, "WIS": 3, "CHA": 1}
    if key == "giant insect":
        form = choice or "spider"
        base = {"name": f"Giant {form.title()}", "ac": 11 + slot, "hp": 30 + 10 * (slot - 4), "cr": "0", "xp": 0,
                "type": "beast", "size": "large", "speed": 40, "fly": 40 if form == "wasp" else 0,
                "abilities": {"STR": 17, "DEX": 13, "CON": 15, "INT": 4, "WIS": 14, "CHA": 3},
                "attacks": [{"name": "Poison Jab", "bonus": atk, "damage": f"1d6+{3 + slot}", "type": "piercing",
                             "extra": [("1d4", "poison")]}]
                + ([{"name": "Web Bolt", "bonus": atk, "damage": f"1d10+{3 + slot}", "type": "bludgeoning",
                     "ranged": True}] if form == "spider" else []),
                "multiattack": max(1, slot // 2)}
        return [(base["name"], "giant insect", base)]
    if key == "summon dragon":
        kind = choice or "fire"
        base = {"name": "Draconic Spirit", "ac": 14 + slot, "hp": 50 + 10 * (slot - 5), "cr": "0", "xp": 0,
                "type": "dragon", "size": "large", "speed": 30, "fly": 60, "swim": 30,
                "abilities": {"STR": 19, "DEX": 14, "CON": 17, "INT": 10, "WIS": 14, "CHA": 14},
                "resist": ["acid", "cold", "fire", "lightning", "poison"],
                "condition_immune": ["charmed", "frightened", "poisoned"],
                "attacks": [{"name": "Rend", "bonus": atk, "damage": f"1d6+{4 + slot}", "type": "piercing"}],
                "multiattack": max(1, slot // 2),
                "specials": [{"name": "Breath Weapon", "ally_breath": True, "damage": "2d6", "type": kind,
                              "dc": ch.spell_dc}]}
        return [(base["name"], "draconic spirit", base)]
    if key == "animate objects":
        n = max(1, mod)
        base = {"name": "Animated Object", "ac": 15, "hp": 10, "cr": "0", "xp": 0, "type": "construct",
                "size": "medium", "speed": 30, "abilities": abilities, "immune": ["poison", "psychic"],
                "condition_immune": ["charmed", "exhaustion", "frightened", "paralyzed", "poisoned"],
                "attacks": [{"name": "Slam", "bonus": atk, "damage": f"{1 + max(0, slot - 5)}d4+3", "type": "force"}]}
        return [(f"Animated Object{SUMMON_COUNT_NAMES[i + 1] if n > 1 else ''}", "animated object", base)
                for i in range(n)]
    if key == "animate dead":
        kind = choice or "skeleton"
        n = 1 + 2 * max(0, slot - 3)
        return [(f"{kind.title()}{SUMMON_COUNT_NAMES[min(9, i + 1)] if n > 1 else ''}", kind, None)
                for i in range(min(n, 9))]
    if key == "true polymorph" and choice in M.MONSTERS:  # (an object made a creature)
        return [(M.MONSTERS[choice]["name"], choice, None)]
    if key == "create undead":
        n = 3 + max(0, slot - 6)
        return [(f"Ghoul{SUMMON_COUNT_NAMES[i + 1]}", "ghoul", None) for i in range(n)]
    if key in I.ITEMS and choice:  # (a magic item's creature: slot is its number among the item's)
        base = GIANT_FLY if choice == "giant fly" else None
        name = (base or M.MONSTERS.get(choice, {"name": titled(choice)}))["name"]
        return [(f"{name}{SUMMON_COUNT_NAMES[min(9, slot)]}", choice, base)]
    return []


# An Ebony Fly figurine's creature (SRD 5.2.1: its own stat block).
GIANT_FLY = {"name": "Giant Fly", "ac": 11, "hp": 19, "cr": "0", "xp": 0, "type": "beast", "size": "large",
             "speed": 30, "fly": 60, "abilities": {"STR": 14, "DEX": 13, "CON": 13, "INT": 2, "WIS": 10, "CHA": 3},
             "attacks": []}


def summon_item(state: GameState, item_key: str, kind: str, count: int, minutes: int) -> list[str]:
    """A magic item's creatures (an elemental from a bowl, a figurine's griffon): they join the hero, and the fight
    right after them, for some minutes. Their names."""
    ch = state.character
    have = sum(1 for e in ch.summons if e["spell"] == item_key)
    made = []
    for i in range(count):
        slot = have + i + 1
        name, kind_, base = summon_stats(state, item_key, slot, kind)[0]
        hp = base["hp"] if base else M.MONSTERS[kind_]["hp"]
        ch.summons.append({"spell": item_key, "name": name, "kind": kind_, "slot": slot, "choice": kind, "hp": hp,
                           "until": state.clock + minutes})
        made.append(name)
    _join_fight(state, item_key, made)
    return made


def vanish_summoned(state: GameState, entries: list[dict]) -> list[Event]:
    """A magic item's creatures whose time is up: they go back (to the figurine, the bottle, their plane)."""
    enc = state.encounter
    names = [e["name"] for e in entries]
    for a in enc.allies() if enc else []:
        if a.name in names and "summoned" in a.flags and a.active:
            a.status = "gone"
    return [info(f"[dim]{', '.join(names)} {'is' if len(names) == 1 else 'are'} gone: the magic's time is up.[/dim]",
                 f"{', '.join(names)} gone (their time from the magic item is up)")]


def _join_fight(state: GameState, key: str, names: list[str]) -> None:
    """New summoned creatures step into the fight (if there is one), acting right after the hero."""
    enc = state.encounter
    if not enc:
        return
    player = next((c for c in enc.combatants if c.id == ("partner" if state.acting == "partner" else "player")),
                  None) or next(c for c in enc.combatants if c.id == "player")  # (after whoever summoned them)
    for ally in summoned_allies(state, key):
        if ally.name in names:
            ally.initiative = player.initiative
            enc.combatants.append(ally)
    current = enc.current().id
    enc.combatants.sort(key=lambda c: (-c.initiative, -c.dex_mod, not c.is_player))
    _after_player(enc)
    enc.turn = next(i for i, c in enumerate(enc.combatants) if c.id == current)


def summon(state: GameState, key: str, slot: int, choice: str | None) -> list[Event]:
    """A summoning spell: its creatures join the hero (and the fight, right after them), replacing any this spell
    made before."""
    ch = state.character
    sp = S.SPELLS[key]
    events = dismiss_summons(state, key, quiet=True)
    until = None if sp.get("concentration") else state.clock + sp.get("lasts", 24 * 60)
    made = []
    for name, kind, base in summon_stats(state, key, slot, choice):
        hp = base["hp"] if base else M.MONSTERS[kind]["hp"]
        entry = {"spell": key, "name": name, "kind": kind, "slot": slot, "choice": choice, "hp": hp, "until": until}
        ch.summons.append(entry)
        made.append(name)
    _join_fight(state, key, made)
    who = ", ".join(made)
    lasts = "while you concentrate" if until is None else "for 24 hours, then it stops obeying you"
    events.append(info(f"   🛡 {who} {'is' if len(made) == 1 else 'are'} at your command {lasts}: "
                       f"{'it fights' if len(made) == 1 else 'they fight'} at your side, taking "
                       f"{'its turn' if len(made) == 1 else 'their turns'} right after yours.",
                       f"PC summons {who} ({key}): allies that fight for the PC, acting right after them"))
    return events


SELF_WORDS = ("", "me", "myself", "self", "yourself", "you")
FORM_FIELDS = ("ac", "mods", "attacks", "multiattack", "resist", "immune", "vulnerable", "size", "speed", "saves",
               "traits", "specials", "sequence", "fly", "hover", "condition_immune", "regen", "legendary",
               "legendary_uses", "legendary_left", "resist_left", "swim", "prefers")


def _cr_of(m: Combatant) -> float:
    if m.kind in M.MONSTERS:
        return cr_number(M.MONSTERS[m.kind]["cr"])
    return max((cr_number(c) for c, xp in rules.CR_XP.items() if xp <= max(m.xp, 10)), default=0)


def _find_form(q: str, options: list[str]) -> str | None:
    q = " ".join(q.lower().split())
    q = q.removeprefix("an ").removeprefix("a ")
    for test in (lambda k: k == q or M.MONSTERS[k]["name"].lower() == q, lambda k: k.startswith(q),
                 lambda k: q in k):
        hit = next((k for k in options if test(k)), None)
        if q and hit:
            return hit
    return None


def _forms_hint(options: list[str], n: int = 8) -> str:
    best = sorted(options, key=lambda k: (-cr_number(M.MONSTERS[k]["cr"]), k))[:n]
    return ", ".join(titled(k) for k in best) + (" and more" if len(options) > n else "")


def _shape_plan(state: GameState, key: str, targets: list[str] | None) -> tuple | Event:
    """Who a shape spell changes ("self", "object", or an enemy) and into what, or why it can't."""
    ch, enc = state.character, state.encounter
    q = " ".join(" ".join(targets or []).lower().split())
    left, into, right = (("", " into ", q[5:]) if q.startswith("into ") else q.partition(" into "))
    example = {"polymorph": "/cast polymorph at the ogre (into a frog), or /cast polymorph me into brown bear",
               "true polymorph": "/cast true polymorph at the ogre, /cast true polymorph me into hill giant, or "
                                 "/cast true polymorph object into an ogre (it fights for you)",
               "shapechange": "/cast shapechange into hill giant",
               "animal shapes": "/cast animal shapes into giant elk"}[key]
    who = "self"
    if key in ("polymorph", "true polymorph") and left not in SELF_WORDS:
        if key == "true polymorph" and left in ("object", "an object", "a thing", "thing", "item"):
            who = "object"
        else:
            t = enc.find(left) if enc else None
            if t and t.ally:
                return error(f"{titled(key)} here works on an enemy or on you, not on {t.name}.")
            if t:
                who = t
            elif into:
                return error(f"There's no one called '{left}' here." if enc else
                             f"There's no fight on: outside one, {titled(key)} on someone else is told by the GM.")
            else:
                right = left  # ("/cast polymorph brown bear": you)
    elif key in ("shapechange", "animal shapes") and not into:
        right = left
    if isinstance(who, Combatant):
        top = _cr_of(who)
        options = [k for k, v in M.MONSTERS.items() if (key == "true polymorph" or v.get("type") == "beast")
                   and cr_number(v["cr"]) <= top]
        if not right:
            right = "frog"
        form = _find_form(right, options)
        if not form:
            return error(f"{who.name} can only become a {'creature' if key == 'true polymorph' else 'beast'} of "
                         f"Challenge Rating {top:g} or less: {_forms_hint(options)}.")
        return who, form
    if who == "object":
        options = [k for k, v in M.MONSTERS.items() if cr_number(v["cr"]) <= 9]
        form = _find_form(right, options)
        if not form:
            return error(f"Turn the object into what? A creature of Challenge Rating 9 or less: "
                         f"{_forms_hint(options)}. For example: {example}.")
        return who, form
    options = shape_forms(key, ch.level)
    form = _find_form(right, options)
    if not form:
        ask = "Become what?" if not right else f"You can't become a {right} with this spell."
        return error(f"{ask} You can "
                     f"take the shape of: {_forms_hint(options)}. For example: {example}.")
    return who, form


def _shape(state: GameState, dice: Dice, key: str, slot: int, plan: tuple, dc: int) -> list[Event]:
    ch = state.character
    who, form = plan
    if who == "object":
        return summon(state, key, slot, form)
    if isinstance(who, Combatant):
        ev, ok = _monster_save(dice, who, "WIS", dc, magic=True)
        if ok:
            return [ev, info(f"   {who.name} keeps its own shape.", f"{who.name} resists {key}")]
        turn_into(who, form, key)
        what = M.MONSTERS[form]["name"].lower()
        return [ev, info(f"   🐸 [b #9ece6a]{who.name} becomes a {what}[/] (AC {who.ac}, {who.temp_hp} temporary HP"
                         + (": when they're gone, it's itself again" if key == "polymorph" else "") + ").",
                         f"{who.name} is polymorphed into a {what} ({key}): its stats are the {what}'s, with "
                         f"{who.temp_hp} temp HP on top of its own HP; it can't speak or cast spells")]
    events = actions.end_wild_shape(state) + actions.end_shape(state)
    ch.shape = form
    ch.effects.append(key)
    if not S.SPELLS[key].get("concentration"):
        ch.effect_until[key] = state.clock + 24 * 60
    v = monster_form(form)
    name = M.MONSTERS[form]["name"].lower()
    attacks = " and ".join(dict.fromkeys(f"{a['name'].lower()} {a['damage']}" for a in v["attacks"]))
    events.append(info(f"🐾 [b #9ece6a]You become a {name}[/]: AC {ch.ac}, speed {ch.speed} ft., "
                       f"{len(v['attacks'])} attack{'s' if len(v['attacks']) > 1 else ''} ({attacks}). "
                       + ("[dim](You keep your spells.)[/dim]" if key == "shapechange" else
                          "[dim](No spells in this form.)[/dim]"),
                       f"PC becomes a {name} ({key}): AC {ch.ac}, STR {v['abilities'][0]}, DEX {v['abilities'][1]}, "
                       f"CON {v['abilities'][2]}; they keep their own HP, INT, WIS and CHA"
                       + ("" if key == "shapechange" else ", and can't cast spells")))
    events += actions.gain_temp_hp(state, v["hp"], titled(key))
    return events


def turn_into(m: Combatant, form: str, key: str) -> None:
    """Polymorph: an enemy takes a beast's stats (its own kept to come back to), and its HP as temporary HP."""
    if not m.true_form:
        m.true_form = {f: copy.deepcopy(getattr(m, f)) for f in FORM_FIELDS}
    beast = make_monster(form, m.name, m.id)
    for f in FORM_FIELDS:
        setattr(m, f, getattr(beast, f))
    m.true_form["form"] = M.MONSTERS[form]["name"].lower()
    m.temp_hp = beast.hp
    m.concentrating = ""
    m.flags["polymorphed"] = ["spell", key]


def revert_form(m: Combatant) -> None:
    """The spell ends: it takes back its own stats, and the beast's temporary HP are gone."""
    for f, v in m.true_form.items():
        if f in FORM_FIELDS and type(v) is type(getattr(m, f)):
            setattr(m, f, v)
    m.true_form = {}
    m.temp_hp = 0
    m.flags.pop("polymorphed", None)


def summoned_allies(state: GameState, key: str | None = None) -> list[Combatant]:
    """Fighting selves for the hero's summoned creatures (all of them, or one spell's)."""
    enc, out = state.encounter, []
    for entry in state.character.summons:
        if key and entry["spell"] != key:
            continue
        n = len(enc.combatants) + len(out) + 1 if enc else len(out) + 1
        made = {name: (kind, base) for name, kind, base in summon_stats(state, entry["spell"], entry["slot"],
                                                                        entry.get("choice"))}
        if entry["name"] not in made:
            continue
        kind, base = made[entry["name"]]  # (made again from the spell: a save holds only its slot and choice)
        tag = "summon" if state.acting == "hero" else "summon-partner"  # (the partner's: ids of their own)
        a = make_monster(kind, entry["name"], f"{tag}-{n}", base=base)
        a.ally, a.xp, a.range = True, 0, "close"
        a.hp = max(1, min(a.hp_max, entry["hp"]))
        a.flags["summoned"] = ["summon", entry["spell"], state.acting]  # (whose: the hero's or the partner's)
        out.append(a)
    return out


def dismiss_summons(state: GameState, key: str, quiet: bool = False, why: str = "") -> list[Event]:
    """A summoning spell ends: its creatures vanish (from the fight too)."""
    ch, enc = state.character, state.encounter
    gone = [e["name"] for e in ch.summons if e["spell"] == key]
    ch.summons = [e for e in ch.summons if e["spell"] != key]
    for a in enc.allies() if enc else []:
        if (a.flags.get("summoned") or [])[:2] == ["summon", key] and _summoner(state, a) is ch and a.active:
            a.status = "gone"
    if quiet or not gone:
        return []
    return [info(f"[dim]{', '.join(gone)} {'is' if len(gone) == 1 else 'are'} gone{why}.[/dim]",
                 f"{', '.join(gone)} gone ({key} ended)")]


def _owner(a: Combatant) -> str:
    """Whose summoned creature this is: "hero" or "partner"."""
    flag = a.flags.get("summoned") or []
    return flag[2] if len(flag) > 2 and flag[2] == "partner" else "hero"


def _summoner(state: GameState, a: Combatant):
    """The Character who summoned it (whoever's acting now, or the other one)."""
    return state.character if _owner(a) == state.acting else state.partner


def _after_player(enc: Encounter) -> None:
    """Summoned creatures take their turns right after their summoner's: the hero's, or the partner's."""
    summoned = [c for c in enc.combatants if "summoned" in c.flags]
    if not summoned:
        return
    rest = [c for c in enc.combatants if "summoned" not in c.flags]
    for who, cid in (("hero", "player"), ("partner", "partner")):
        mine = [c for c in summoned if _owner(c) == who]
        at = next((i for i, c in enumerate(rest) if c.id == cid), None)
        if mine and at is None:  # (the partner's, with the partner out of the fight: after the hero)
            at = next(i for i, c in enumerate(rest) if c.id == "player")
        if mine:
            rest = rest[:at + 1] + mine + rest[at + 1:]
    enc.combatants = rest


def _ally_combatant(comp: Companion, n: int) -> Combatant:
    a = make_monster(comp.kind, comp.name, f"ally-{n}", comp.custom)
    a.ally, a.xp, a.range = True, 0, "close"
    a.hp, a.hp_max = comp.hp, comp.hp_max
    return a


# The most damage one stunt can do, by the hero's level: the 2024 "deadly" improvised damage for that tier.
# What a stunt can do to an enemy (sand in the eyes, a net, a table kicked over, a war cry), and for how long at most.
# Paralyzed, stunned, unconscious and the like come only from spells and monsters' powers.
STUNT_CONDITIONS = {"blinded", "deafened", "frightened", "grappled", "poisoned", "prone", "restrained"}
STUNT_ROUNDS_MAX = 10  # a minute
STUNT_DAMAGE = {1: "4d10", 5: "10d10", 11: "18d10", 17: "24d10"}


MAX_COMPANIONS = 3  # with the hero, a party of four: the size fifth edition adventures are made for


def _companion_limits(state: GameState, custom: dict) -> tuple[dict, list[str]]:
    """Keep a made-up companion a sidekick, not a hero: HP up to twice the hero's, AC up to 18, an attack
    bonus up to the hero's proficiency +4, damage averaging up to twice the hero's level +6 (never rolling more
    than double that, or with anything taken away), and one attack
    (two from level 5). Returns the stats and what was lowered."""
    ch, out, lowered = state.character, dict(custom), []
    limits = {"hp": max(20, 2 * ch.hp_max), "ac": 18, "attack_bonus": ch.prof + 4,
              "multiattack": 2 if ch.level >= 5 else 1}
    for key, most in limits.items():
        if key in out and int(out[key]) > most:
            out[key] = most
            lowered.append(f"{key.replace('_', ' ')} {most}")
    dmg, most = out.get("damage"), 2 * ch.level + 6
    if dmg:
        try:
            too_much = has_minus(dmg) or average_dice(dmg) > most or highest_roll(dmg) > 2 * most
        except DiceError:
            too_much = True
        if too_much:
            out["damage"] = f"1d6+{most - 4}"
            lowered.append(f"damage {out['damage']}")
    return out, lowered


def companion_join(state: GameState, dice: Dice, name: str, kind: str, custom: dict | None = None) -> list[Event]:
    """An NPC joins the player. Mid-fight, they join it straight away. At most MAX_COMPANIONS at once."""
    if state.companion(name) and state.companion(name).name.lower() == name.lower():
        return [error(f"{name} is already with you.")]
    if len(state.companions) >= MAX_COMPANIONS:
        return [error(f"The hero already travels with {MAX_COMPANIONS} companions, a full party. One has to "
                      "leave (companion with action leave) before someone else can join.")]
    key = re.sub(r"\W+", "-", kind.lower()) if custom else M.find(kind)
    if not key:
        return [error(f"Unknown stat block '{kind}'. Known: {', '.join(sorted(M.MONSTERS))}. Or pass custom stats.")]
    if not custom and not M.MONSTERS[key]["attacks"]:  # (a shrieker fungus, a seahorse: they can't fight)
        return [error(f"A {M.MONSTERS[key]['name'].lower()} has no attack, so it can't fight as a companion. Use "
                      "another stat block, or keep it in the story.")]
    lowered: list[str] = []
    if custom:
        custom, lowered = _companion_limits(state, custom)
    m = make_monster(key, name, "new", custom)
    comp = Companion(name=name, kind=key, hp=m.hp, hp_max=m.hp_max, custom=custom)
    back = state.former_companions.pop(_former_key(state, name), None)
    if back:  # back again before a long rest: as hurt as when they left
        comp.hp = max(1, min(comp.hp_max, int(back.get("hp", comp.hp))))
        comp.prayed = bool(back.get("prayed"))
    state.companions.append(comp)
    note = f" (lowered to fit a companion: {', '.join(lowered)})" if lowered else ""
    events = [info(f"🛡 [b]{name}[/b] joins you ({comp.hp} HP, AC {m.ac}). They'll fight at your side.",
                   f"{name} joins the PC as a companion ({key}, {comp.hp}/{comp.hp_max} HP, AC {m.ac}){note}")]
    enc = state.encounter
    if enc:
        ally = _ally_combatant(comp, len(enc.allies()) + 1)
        ally.initiative = dice.roll(f"1d20{signed(ally.dex_mod)}").total
        current = enc.current().id
        enc.combatants.append(ally)
        enc.combatants.sort(key=lambda c: (-c.initiative, -c.dex_mod, not c.is_player))
        _after_player(enc)
        enc.turn = next(i for i, c in enumerate(enc.combatants) if c.id == current)
        events.append(Event("combat", f"[#9ece6a]{name} joins the fight![/]", f"{name} joins the fight"))
    return events


def _former_key(state: GameState, name: str) -> str | None:
    """Which companion who left this is, if any: by name, or a longer or shorter form of it ("Bob" coming back
    as "Bob the Brave", or "Bram Holloway" as "Bram"), so a new title doesn't make them fresh again."""
    words = set(re.findall(r"\w+", name.lower())) - {"the", "of", "a", "an", "sir", "lady", "lord"}
    for key in state.former_companions:
        theirs = set(re.findall(r"\w+", key)) - {"the", "of", "a", "an", "sir", "lady", "lord"}
        if key == name.lower() or (words and theirs and (words <= theirs or theirs <= words)):
            return key
    return None


def companion_leave(state: GameState, name: str) -> list[Event]:
    comp = state.companion(name)
    if not comp:
        return [error(f"No companion called '{name}'.")]
    state.companions.remove(comp)
    hp = comp.hp
    if state.encounter:
        for a in state.encounter.allies():
            if a.name == comp.name:
                a.status = "fled"
                hp = a.hp
    state.former_companions[comp.name.lower()] = {"hp": hp, "prayed": comp.prayed}
    return [info(f"{comp.name} goes their own way.", f"{comp.name} leaves the party")]


def find_ally(state: GameState, query: str | None) -> Combatant | Companion | None:
    """An ally to heal: their combatant during a fight, otherwise the companion record."""
    comp = state.companion(query)
    if not comp:
        return None
    if state.encounter:
        return next((a for a in state.encounter.allies() if a.name == comp.name), comp)
    return comp


def heal_ally(state: GameState, ally: Combatant | Companion, amount: int) -> list[Event]:
    traits = (ally.traits if isinstance(ally, Combatant)
              else M.MONSTERS.get(M.find(ally.kind) or "", {}).get("traits", []))
    if "swarm" in traits:
        return [info(f"[dim]{ally.name} is a swarm: it can't regain HP.[/dim]", f"{ally.name} can't be healed (swarm)")]
    before = ally.hp
    ally.hp = min(ally.hp_max, ally.hp + max(0, amount))
    events = [Event("info", f"[#9ece6a]💚 {ally.name} regains {ally.hp - before} HP[/] ({ally.hp}/{ally.hp_max}).",
                    f"{ally.name} healed {ally.hp - before}, now {ally.hp}/{ally.hp_max}")]
    if isinstance(ally, Combatant):
        if ally.status == "down" and ally.hp > 0:
            ally.status = "active"
            events.append(info(f"[#9ece6a]{ally.name} gets back up![/]", f"{ally.name} is back up"))
        comp = state.companion(ally.name)
        if comp:
            comp.hp = ally.hp
    elif before == 0 and ally.hp > 0:
        events.append(info(f"[#9ece6a]{ally.name} comes round.[/]", f"{ally.name} is conscious again"))
    return events


def _out_of_reach(state: GameState) -> bool:
    """Nothing in the fight can get at the hero: they're inside a monster, or banished to a gold dragon's
    demiplane."""
    return bool(state.encounter.swallowed_by) or _away(state.character)


def _harmless(state: GameState, m: Combatant) -> list[Event]:
    """The turn of a monster with no attack: a seahorse underwater darts out of reach (Bubble Dash, no opportunity
    attack); a shrieker fungus just shrieks on."""
    if ("bubble dash" in m.traits and state.encounter.underwater and m.range == "close"
            and not rules.cannot_move(m.conditions)):
        m.range = "far"
        return [Event("combat", f"{m.name} darts away in a stream of bubbles, out of reach. [dim](Bubble Dash: no "
                                "opportunity attack.)[/dim]", f"{m.name} moves out of reach (Bubble Dash, no "
                                                              "opportunity attack)")]
    if "shrieked" in m.used:
        return [Event("combat", f"[dim]{m.name} keeps shrieking.[/dim]", f"{m.name} keeps shrieking")]
    return [Event("combat", f"[dim]{m.name} does nothing.[/dim]", f"{m.name} has no attack: it does nothing")]


def _gun_shot(state: GameState, m: Combatant, atk: dict) -> tuple[bool, list[Event]]:
    """An enemy's gun, as the heroes' work: it holds Reload N shots, and once they're spent it reloads with its
    bonus action (once a turn), then shoots on. Whether it fires, and what's said."""
    fired, holds = int(atk.get("fired", 0)), int(atk["reload"])
    if fired < holds:
        atk["fired"] = fired + 1
        return True, []
    gun = titled(atk.get("gun") or atk["name"])
    if atk.get("reloaded") != state.encounter.round:
        atk["fired"], atk["reloaded"] = 1, state.encounter.round
        return True, [Event("combat", f"🔄 [dim]{m.name} reloads its {gun} (a bonus action).[/dim]",
                            f"{m.name} reloads its {gun} ({holds} shots)")]
    return False, [Event("combat", f"[dim]{m.name}'s {gun} is empty: it reloaded already this turn.[/dim]",
                         f"{m.name}'s {gun} is empty (it reloaded already this turn)")]


def _about_partner(state: GameState, events: list[Event]) -> list[Event]:
    """A monster's turn against the partner, told about them ("vs Wisp's AC"), not to "you"."""
    from . import voice
    ch = state.character  # (acting as the partner)
    return voice.about(events, ch.name, ch.pronouns)


def _jammed_turn(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """An enemy's turn with its weapon jammed by a hack: only its hand-to-hand attacks work (and no specials)."""
    del m.flags["jammed"]
    attacks, specials = m.attacks, m.specials
    m.attacks = [a for a in attacks if not a.get("ranged") and not a.get("spell")]
    m.specials = []
    events = [Event("combat", f"[dim]{m.name}'s weapon is jammed: no shots this turn.[/dim]",
                    f"{m.name} is jammed (hacked): melee only this turn")]
    try:
        if _goes_for_partner(state, dice, m):
            with state.acting_as("partner"):
                events += _about_partner(state, monster_turn(state, dice, m))
        else:
            with state.acting_as("hero"):
                events += monster_turn(state, dice, m)
    finally:
        m.attacks, m.specials = attacks, specials
    return events


def _goes_for_partner(state: GameState, dice: Dice, m: Combatant) -> bool:
    """Whether a monster spends this turn on the hero's partner: as likely as on the hero or any companion it could
    go for (and surely, if the partner is the only one of them still up)."""
    enc = state.encounter
    partner = state.the_partner
    if not enc or not enc.partner() or not partner or partner.hp <= 0 or backup.backing(partner):
        return False  # (backing up, or in a machine's body: only the machine can be hit)
    hero = state.hero
    others = (0 if hero.hp <= 0 or hero.death.dead or _away(hero) else 1) + sum(
        1 for a in enc.active_allies() if getattr(_companion_of(state, a), "order", "") != "back")
    return not others or dice.roll(f"1d{others + 1}").total == 1


def _pick_victim(state: GameState, dice: Dice, m: Combatant) -> Combatant | None:
    """Who a monster goes for: the player (None) or one of their allies. They stand together, so anyone
    the monster can reach is fair game."""
    allies = state.encounter.active_allies()
    if not allies:
        return None
    ch = state.character
    near = [a for a in allies if getattr(_companion_of(state, a), "order", "") != "back"]  # (one told to stay back
    allies = near or ([] if ch.hp > 0 and not ch.death.dead and not _away(ch) else allies)  # is left be, unless
    # there's nobody else to go for)
    if not allies:
        return None
    pool: list[Combatant | None] = ([] if ch.hp <= 0 or ch.death.dead or _away(ch)
                                    else [None]) + allies  # (a gold dragon's Banish: the hero is out of reach)
    if len(pool) == 1:
        return pool[0]
    return pool[dice.roll(f"1d{len(pool)}").total - 1]


@actions.not_players  # (a monster's or a companion's dice: never the player's to roll)
def _monster_attack_ally(state: GameState, dice: Dice, m: Combatant, atk: dict, adv: int, a: Combatant) -> list[Event]:
    near = m.range == "close"
    ch = state.character
    shield = ch.cursed_by("missile_curse")
    if shield and (atk.get("ranged") or (atk.get("thrown") and not near)) and not atk.get("spell") and ch.hp > 0 \
            and not ch.death.dead:  # (a Shield of Missile Attraction's curse: the shot swerves to the hero)
        return [Event("combat", f"[#f7768e]🧲 {m.name}'s {_an(atk)} swerves from {a.name} toward you: your "
                                f"cursed {shield} pulls it in![/]", f"{m.name}'s ranged attack at {a.name} targets "
                                                                    "PC instead (Shield of Missile Attraction)")] \
            + _monster_attack(state, dice, m, atk, adv)
    sources = [rules.condition_effect(m.conditions, "attack"), rules.attacked_effect(a.conditions, near), adv,
               _water_drag(state.encounter, bool(m.swim), bool(atk.get("ranged") or (atk.get("thrown") and not near)),
                           atk["type"]),
               1 if "blood frenzy" in m.traits and a.hp < a.hp_max else 0,
               1 if m.bloodied and ("bloodied fury" in m.traits or "bloodied frenzy" in m.traits) else 0]
    if "sapped" in m.flags:
        del m.flags["sapped"]
        sources.append(-1)
    sources += [-1] if "averse" in m.flags else []  # (a flesh golem shrinking from fire)
    if m.flags.pop("poised", None):  # (a pirate captain's Rapier hit sets up its next attack)
        sources.append(1)
    if "roused" in m.flags:  # (a frost giant's War Cry)
        sources.append(1)
    r = dice.roll(f"1d20{signed(atk['bonus'] - _limbless(m) - _tired(m))}" + ("-1d4" if "baned" in m.flags else ""),
                  rules.combine(*sources))
    _seen(m)  # (attacking ends a monster's Invisibility: this attack still had advantage)
    ch = state.character
    bonded = ("warding bond" in ch.effects and ch.choices.get("warding bond") == a.name
              and "summoned" not in a.flags and "dominated" not in a.flags)
    ac = a.ac + (1 if bonded else 0)  # (Warding Bond: +1 AC)
    hit = r.natural == 20 or (r.natural != 1 and r.total >= ac)
    if hit and atk.get("then_adv"):
        m.flags["poised"] = ["poised", 0]
    crit = hit and r.natural == 20
    events = [Event("roll", f"🗡 [#f7768e]{m.name}[/] → [#9ece6a]{a.name}[/] · {_an(atk)} · {r.detail()} "
                            f"vs AC {ac} · "
                            f"{CRIT if crit else HIT if hit else MISS}",
                    f"{m.name} attacks {a.name}: {'crit' if crit else 'hit' if hit else 'miss'}")]
    if not hit:
        return events
    base = (atk.get("weak_damage") if m.bloodied else None) or atk["damage"]  # (a Bloodied swarm bites less)
    parts = [(base, atk["type"])] + [tuple(x) for x in atk.get("extra", [])]
    rolled = [(dice.roll(expr, crit=crit), kind) for expr, kind in parts]
    wet = state.encounter.underwater  # (fire is halved underwater)
    life = ch.concentration == "aura of life" and "summoned" not in a.flags and "dominated" not in a.flags
    total = sum(max(0, rr.total) // (2 if wet and kind == "fire" else 1)
                // (2 if bonded or (life and kind == "necrotic") else 1) for rr, kind in rolled)
    a.hp = max(0, a.hp - total)
    events.append(Event("roll", "   💥 " + " + ".join(f"{rr.detail()} {kind}" for rr, kind in rolled)
                        + (" [dim](resisted: Warding Bond)[/dim]" if bonded else ""),
                        f"{a.name} takes {total} damage ({a.hp}/{a.hp_max} left)"))
    return events + _ally_hurt(state, dice, a, total, bonded)


def damage_ally(state: GameState, dice: Dice, a: Combatant, amount: int, kind: str) -> list[Event]:
    """An ally takes damage that isn't an attack (a blast, an explosion): its resistance and immunity count, then
    the same as a hit (a companion goes down, a summoned creature is destroyed, Warding Bond shares it)."""
    ch = state.character
    bonded = ("warding bond" in ch.effects and ch.choices.get("warding bond") == a.name
              and "summoned" not in a.flags and "dominated" not in a.flags)
    note = ""
    if kind in a.immune:
        amount, note = 0, f" [dim](immune to {kind})[/dim]"
    elif kind in a.resist or bonded:
        amount, note = amount // 2, f" [dim](resisted{': Warding Bond' if bonded else ''})[/dim]"
    a.hp = max(0, a.hp - amount)
    return [Event("roll", f"   💥 [#9ece6a]{a.name}[/] takes {amount} {kind} damage{note}",
                  f"{a.name} takes {amount} {kind} damage ({a.hp}/{a.hp_max} left)")] + \
        _ally_hurt(state, dice, a, amount, bonded)


def _ally_hurt(state: GameState, dice: Dice, a: Combatant, total: int, bonded: bool) -> list[Event]:
    """After an ally loses HP: Warding Bond's share, and what 0 HP means for it."""
    ch = state.character
    events: list[Event] = []
    if bonded and total and ch.hp > 0:  # (you take the same)
        events.append(Event("combat", f"   🔗 The bond carries the blow to you too: {total} damage.",
                            f"Warding Bond: the PC takes {total} damage too"))
        events += actions.damage_player(state, dice, total, "")
    if a.hp == 0 and "dominated" in a.flags:  # (a dominated enemy isn't a companion: it dies)
        a.status = "dead"
        events.append(Event("combat", f"[b #f7768e]{a.name} falls![/]", f"{a.name} dies"))
    elif a.hp == 0 and "hacked" in a.flags:  # (a hacked turret or drone: wrecked)
        a.status = "dead"
        events.append(Event("combat", f"[b #f7768e]{a.name} is wrecked![/]", f"{a.name} (hacked) wrecked"))
    elif a.hp == 0 and "body" in a.flags:  # (the machine a partner fights through: they're thrown back out)
        events += backup.wrecked(state, a)
    elif a.hp == 0 and "summoned" in a.flags:  # (a summoned creature vanishes, or falls back to bones or a chair)
        a.status = "dead"
        ch = _summoner(state, a) or state.character
        entry = next((e for e in ch.summons if e["name"] == a.name), {})
        ch.summons = [e for e in ch.summons if e["name"] != a.name]
        if entry.get("figurine"):  # (a figurine's creature: back to a figurine, resting from now)
            from . import summoning
            events.append(Event("combat", f"[b #f7768e]{a.name} falls, and shrinks back into a figurine![/]",
                                f"{a.name} (summoned) at 0 HP: reverts to the {entry['figurine']}"))
            events += summoning.reverted(state, ch, entry)
        else:
            events.append(Event("combat", f"[b #f7768e]{a.name} is destroyed![/]",
                                f"{a.name} (summoned) destroyed"))
        events += WI.staffs.fallen(state, a.flags["summoned"][1])  # (a Staff of the Python shatters)
    elif a.hp == 0:
        a.status = "down"
        events.append(Event("combat", f"[b #f7768e]{a.name} falls![/] [dim](down, not dead: heal them to get them "
                                      "back up)[/dim]", f"{a.name} is down (0 HP)"))
    elif total and "dominated" in a.flags:  # each time it's hurt it fights your control
        ev, ok = _monster_save(dice, a, "WIS", state.character.spell_dc, magic=True)
        events.append(ev)
        if ok:
            events += free_dominated(a)
    return events


def free_dominated(a: Combatant) -> list[Event]:
    """A dominated creature breaks free (or the spell ends): back on its own side."""
    a.ally = False
    for f in ("dominated", "cond:charmed"):
        a.flags.pop(f, None)
    _clear_condition(a, "charmed")
    return [Event("combat", f"[#f7768e]{a.name} breaks free of your control and turns on you![/]",
                  f"{a.name} is no longer dominated: an enemy again")]


def ally_turn(state: GameState, dice: Dice, a: Combatant) -> list[Event]:
    """A companion's turn: hit an enemy in reach, or shoot one. They go after your target when they can, or do
    what the hero told them (their standing order: focus on an enemy, guard the hero, hold their ground, stay
    back)."""
    enc = state.encounter
    a.reaction_used = False
    if a.id in enc.readied:  # (a readied attack lasts until their next turn)
        enc.readied.remove(a.id)
    events: list[Event] = []
    if rules.cannot_act(a.conditions):
        return [Event("combat", f"[dim]{a.name} can't act.[/dim]", f"{a.name} can't act")] + _tick(a)
    if "prone" in a.conditions and not rules.cannot_move(a.conditions):
        _clear_condition(a, "prone")
        events.append(Event("combat", f"[dim]{a.name} gets back on their feet.[/dim]", f"{a.name} stands up"))
    comp = _companion_of(state, a)
    order = comp.order if comp else ""
    if order == "back":
        return events + [Event("combat", f"[dim]{a.name} stays back, out of the fight, as you told them.[/dim]",
                               f"{a.name} stays back (the PC's order)")] + _tick(a)
    focus = _named_foe(enc, comp.target) if comp and order == "focus" else None
    if order == "focus" and not focus:
        events += _focus_over(comp)
        order = ""
    if order == "hold" and a.melee_attack and not any(
            e.range == "close" and "ruled" not in e.flags for e in enc.active_enemies()):
        enc.readied.append(a.id)  # (the Ready action: their reaction strikes the first enemy to come close)
        return events + [Event("combat", f"🛡 [#9ece6a]{a.name}[/] stands their ground, weapon ready for the first "
                                         "enemy to come within reach.",
                               f"{a.name} readies an attack, standing their ground (the PC's order)")] + _tick(a)
    told = False
    for i in range(max(1, a.multiattack)):
        foes = [e for e in enc.active_enemies() if "ruled" not in e.flags]  # (not one the hero's rod commands)
        close = [e for e in foes if e.range == "close"]
        if not foes:
            break
        named = next((x for x in a.attacks if i < len(a.sequence) and x["name"] == a.sequence[i]), None)
        if close and named and not named.get("ranged") and named.get("ready", True):  # (its Multiattack's order)
            atk, pool, adv = named, close, 0
        elif close and a.melee_attack:
            atk, pool, adv = a.melee_attack, close, 0
        elif a.ranged_attack:
            atk, pool = a.ranged_attack, foes
            adv = -1 if any(not rules.cannot_act(e.conditions) for e in close) else 0
        else:
            events.append(Event("combat", f"[dim]{a.name} can't reach anyone from your side.[/dim]",
                                f"{a.name} can't reach an enemy"))
            break
        mark = enc.get(enc.last_target) if enc.last_target else None
        if order == "guard":  # (whoever last attacked the hero, before the hero's own target)
            hitter = enc.get(enc.hit_hero) if enc.hit_hero else None
            mark = hitter if hitter in pool else mark
        if focus and focus.active:
            if focus not in pool and not told:
                told = True
                events.append(Event("combat", f"[dim]{a.name} can't reach {focus.name} from your side, so they "
                                              "fight who they can.[/dim]",
                                    f"{a.name} can't reach {focus.name} (their order), so attacks another enemy"))
            mark = focus if focus in pool else mark
        t = mark if mark in pool else min(pool, key=lambda e: e.hp)
        if atk.get("recharge"):
            atk["ready"] = False
        events += _ally_attack(state, dice, a, t, atk, adv)
    for sp in a.specials:  # (a Draconic Spirit's Breath Weapon, after its Rends: a 30-foot cone)
        foes = enc.active_enemies()
        if sp.get("ally_breath") and foes:
            caught = (sorted(foes, key=lambda e: e.range != "close"))[:3]
            r = dice.roll(sp["damage"])
            events.append(Event("roll", f"🐉 {a.name} breathes {sp['type']} · {r.detail()}",
                                f"{a.name} breathes {sp['type']} on {', '.join(e.name for e in caught)}"))
            for e in caught:
                ev, ok = _monster_save(dice, e, "DEX", sp["dc"], magic=True)
                events.append(ev)
                events += damage_monster(state, dice, e, {sp["type"]: _saved_damage(e, "DEX", ok, r.total)})
    if focus and not focus.active and comp and comp.order == "focus":
        events += _focus_over(comp)
    return events + _tick(a)


def _companion_of(state: GameState, a: Combatant) -> Companion | None:
    """The companion record behind an ally in a fight (not a summoned creature)."""
    return None if "summoned" in a.flags else next((c for c in state.companions if c.name == a.name), None)


def _named_foe(enc, name: str) -> Combatant | None:
    """An enemy still fighting, by name or part of it ("archer" finds "Goblin Archer")."""
    q = " ".join((name or "").lower().split())
    if not q:
        return None
    foes = enc.active_enemies()
    for test in (lambda n: n == q, lambda n: n.startswith(q), lambda n: q in n):
        hit = next((e for e in foes if test(e.name.lower())), None)
        if hit:
            return hit
    return None


def _focus_over(comp: Companion) -> list[Event]:
    """The enemy a companion was told to go for is down (or gone): back to fighting as they like."""
    gone = comp.target
    comp.order = comp.target = ""
    return [Event("combat", f"[dim]{gone} is out of the fight, so {comp.name} fights as they like now.[/dim]",
                  f"{comp.name}'s target ({gone}) is out of the fight: their order ends")]


def _readied(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """A monster comes within reach: each companion standing their ground with an attack readied strikes it
    (their reaction)."""
    enc = state.encounter
    events: list[Event] = []
    for a in [x for x in enc.allies() if x.id in enc.readied]:
        enc.readied.remove(a.id)
        if not m.active or not a.active or a.reaction_used or rules.cannot_act(a.conditions) or not a.melee_attack:
            continue
        a.reaction_used = True
        events.append(Event("combat", f"🛡 [#9ece6a]{a.name}[/] was waiting for it: they strike as {m.name} comes "
                                      "within reach!", f"{a.name}'s readied attack on {m.name} (reaction)"))
        events += _ally_attack(state, dice, a, m, a.melee_attack, 0)
    return events


def _begin_played_turn(state: GameState, a: Combatant) -> list[Event]:
    """A companion the player plays starts their turn: their reaction comes back, a readied attack lapses, and
    they get up if they're prone."""
    enc = state.encounter
    a.reaction_used = False
    if a.id in enc.readied:
        enc.readied.remove(a.id)
    enc.playing, enc.ally_attacks, enc.ally_acted = a.id, max(1, a.multiattack), False
    if "prone" in a.conditions and not rules.cannot_move(a.conditions):
        _clear_condition(a, "prone")
        return [Event("combat", f"[dim]{a.name} gets back on their feet.[/dim]", f"{a.name} stands up")]
    return []


def _played_prompt(a: Combatant) -> Event:
    attacks = ", ".join(f"{x['name']}{' (ranged)' if x.get('ranged') else ''}" for x in a.attacks)
    many = f" {a.multiattack} attacks." if a.multiattack > 1 else ""
    return Event("combat", f"[b #9ece6a]▶ {a.name}'s turn![/] [dim](you play them:{many} /attack <enemy>, or "
                           f"/attack <enemy> with <attack> ({attacks}); /ready to strike the first enemy to come "
                           "within reach; /end (F2) when they're done)[/dim]",
                 f"{a.name}'s turn: the player plays them. Wait for the player to say what {a.name} does, then "
                 "use companion attack, ready or end_turn")


def _played(state: GameState) -> Combatant | Event:
    """The companion whose turn the player is playing now, or an error."""
    enc = state.encounter
    a = enc.get(enc.playing) if enc and enc.playing else None
    if not a or enc.current() is not a:
        return error("It isn't a companion's turn that you're playing.")
    return a


def played_attack(state: GameState, dice: Dice, target: str | None = None, attack: str | None = None) -> list[Event]:
    """The player's companion attacks on their turn: with the attack named, or the one that fits the distance."""
    a = _played(state)
    if isinstance(a, Event):
        return [a]
    enc = state.encounter
    if enc.ally_attacks <= 0:
        return [error(f"{a.name} has no attacks left this turn. /end (F2) ends their turn.")]
    foes = [e for e in enc.active_enemies() if "ruled" not in e.flags]
    close = [e for e in foes if e.range == "close"]
    t = _named_foe(enc, target or "") if target else (enc.get(enc.last_target) if enc.last_target else None)
    if target and not t:
        return [error(f"No enemy called '{target}' is fighting. Enemies: {', '.join(e.name for e in foes)}.")]
    t = t if t in foes else (close or foes or [None])[0]
    if not t:
        return [error("There's no enemy left to attack.")]
    q = (attack or "").lower().strip()
    atk = next((x for x in a.attacks if x["name"].lower() == q), None) or next(
        (x for x in a.attacks if q and q in x["name"].lower()), None)
    if q and not atk:
        return [error(f"{a.name} has no attack called '{attack}'. Theirs: {', '.join(x['name'] for x in a.attacks)}.")]
    if atk and not atk.get("ready", True):
        return [error(f"{a.name}'s {_an(atk)} isn't ready again yet.")]
    if not atk:
        atk = a.melee_attack if t.range == "close" and a.melee_attack else a.ranged_attack or a.melee_attack
    ranged = bool(atk.get("ranged"))
    if t.range == "far" and not ranged and not atk.get("thrown") and atk.get("reach", 0) < FAR_GAP:
        return [error(f"{t.name} is out of reach for {a.name}'s {_an(atk)}: from your side only ranged attacks "
                      "reach far enemies.")]
    adv = -1 if ranged and any(not rules.cannot_act(e.conditions) for e in close) else 0  # (shooting in reach)
    if atk.get("recharge"):
        atk["ready"] = False
    enc.ally_attacks -= 1
    enc.ally_acted = True
    events = _ally_attack(state, dice, a, t, atk, adv)
    if not enc.active_enemies() and state.encounter:
        return events + end_combat(state, "victory")
    if enc.ally_attacks <= 0:
        events.append(Event("combat", f"[dim]That's {a.name}'s attacks for this turn. /end (F2) ends their turn."
                                      "[/dim]"))
    return events


def played_ready(state: GameState) -> list[Event]:
    """The player's companion takes the Ready action: they strike the first enemy to come within reach."""
    a = _played(state)
    if isinstance(a, Event):
        return [a]
    enc = state.encounter
    if enc.ally_acted:
        return [error(f"{a.name} has already acted this turn: readying an attack takes their whole action.")]
    if not a.melee_attack:
        return [error(f"{a.name} has no attack to make up close, so there's nothing to ready.")]
    enc.readied.append(a.id)
    enc.ally_attacks, enc.ally_acted = 0, True
    return [Event("combat", f"🛡 [#9ece6a]{a.name}[/] readies their {a.melee_attack['name']} for the first enemy to "
                            "come within reach. [dim]/end (F2) ends their turn.[/dim]",
                  f"{a.name} readies an attack (Ready action)")]


def played_end(state: GameState, dice: Dice) -> list[Event]:
    """The player ends the turn of the companion they're playing: the fight goes on to whoever's next."""
    a = _played(state)
    if isinstance(a, Event):
        return [a]
    enc = state.encounter
    enc.playing = ""
    events = _tick(a) + _regrow_heads(a)
    _its_turn_over(enc, a)
    events += _loathsome(state)
    if enc.active_enemies() and state.encounter:
        events += _legendary(state, dice, a)
    if not state.encounter:
        return events
    if not enc.active_enemies():
        return events + end_combat(state, "victory")
    return events + _advance(enc) + _run_until_player(state, dice)


def companion_play(state: GameState, name: str, on: bool = True) -> list[Event]:
    """The player plays a companion's turns in fights themselves (on), or leaves them to the game again."""
    if not state.companions:
        return [error("You have no companions.")]
    comp = state.companion(name)
    if not comp:
        return [error(f"No companion called '{name}'. Yours: {', '.join(c.name for c in state.companions)}.")]
    comp.played = on
    if on:
        return [info(f"🎭 You'll play [#9ece6a]{comp.name}[/]'s turns in fights: on their turn, /attack <enemy>, "
                     "/ready or /end. (/control " + comp.name.split()[0].lower() + " off gives them back to the "
                     "game.)", f"The player now plays {comp.name}'s turns in fights")]
    enc = state.encounter
    note = " (from their next turn)" if enc and enc.playing and enc.get(enc.playing).name == comp.name else ""
    return [info(f"🛡 The game plays [#9ece6a]{comp.name}[/]'s turns again{note}, following their order.",
                 f"The game plays {comp.name}'s turns again")]


@actions.not_players  # (a monster's or a companion's dice: never the player's to roll)
def companion_roll(state: GameState, dice: Dice, name: str, kind: str, stat: str, dc: int, adv: int = 0,
                   reason: str = "", on_fail: dict | None = None) -> list[Event]:
    """A companion's ability check or saving throw, rolled at once: their stat block's skill bonus (the SRD's
    Skills line) or else the ability's modifier; a save uses its save bonus. Their conditions count (Poisoned:
    Disadvantage on checks). A failed roll's damage comes off their HP."""
    comp = state.companion(name)
    if not comp:
        return [error(f"No companion called '{name}'. Yours: {', '.join(c.name for c in state.companions) or 'none'}.")]
    enc = state.encounter
    a = next((x for x in enc.allies() if x.name == comp.name), None) if enc else None
    a = a or make_monster(comp.kind, comp.name, "roll", comp.custom)
    hp = a.hp if enc and a.id != "roll" else comp.hp
    if hp <= 0:
        return [error(f"{comp.name} is down (0 HP) and can't roll anything until they're healed.")]
    if kind == "check":
        skill_or_ab = rules.resolve_stat(stat)
        ab = rules.SKILLS[skill_or_ab[1]] if skill_or_ab[0] == "skill" else skill_or_ab[1]
        bonus = MONSTER_SKILLS.get(comp.kind, {}).get(skill_or_ab[1], a.mods.get(ab, 0)) if skill_or_ab[0] == "skill" \
            else a.mods.get(ab, 0)
        adv = rules.combine(adv, rules.condition_effect(a.conditions, "check"))
        label = f"{rules.stat_label(*skill_or_ab)} check"
    else:
        ab = stat.upper()[:3]
        if ab in ("STR", "DEX") and rules.condition_effect(a.conditions, "fail_str_dex"):
            return [Event("roll", f"🎲 [#9ece6a]{comp.name}[/] · {ab} save · fails automatically",
                          f"{comp.name} fails the {ab} save automatically")]
        bonus = a.save_bonus(ab)
        adv = rules.combine(adv, rules.condition_effect(a.conditions, "dex_save") if ab == "DEX" else 0)
        label = f"{ab} save"
    r = dice.roll(f"1d20{signed(bonus)}", adv)
    ok = r.total >= dc
    why = f" · {reason}" if reason else ""
    events = [Event("roll", f"🎲 [#9ece6a]{comp.name}[/] · {label}{why} · {r.detail()} vs DC {dc} · "
                            f"{'[b #9ece6a]success[/]' if ok else '[#f7768e]failure[/]'}",
                    f"{comp.name}'s {label}: {r.total} vs DC {dc}, {'success' if ok else 'failure'}")]
    fail = on_fail or {}
    if fail.get("damage") and (not ok or fail.get("half_on_success")):
        rr = dice.roll(str(fail["damage"]))
        n = max(0, rr.total) // (2 if ok else 1)
        kind_ = (fail.get("damage_type") or "bludgeoning").lower()
        events.append(Event("roll", f"   🎲 Damage · {rr.detail()}" + (" (half)" if ok else "")))
        if enc and a.id != "roll":
            events += damage_ally(state, dice, a, n, kind_)
        else:
            n = 0 if kind_ in a.immune else n // 2 if kind_ in a.resist else n
            comp.hp = max(0, comp.hp - n)
            events.append(Event("combat", f"   [#f7768e]{comp.name} takes {n} {kind_} damage[/] ({comp.hp}/"
                                          f"{comp.hp_max} HP)" + (": they're down." if comp.down else "."),
                                f"{comp.name} takes {n} {kind_} damage ({comp.hp}/{comp.hp_max} HP)"
                                + (", down" if comp.down else "")))
    if fail.get("condition") and not ok:
        if enc and a.id != "roll" and _add_condition(a, fail["condition"], fail.get("rounds")):
            events.append(Event("combat", f"   [#e0af68]{comp.name} is {fail['condition']}.[/]",
                                f"{comp.name} is {fail['condition']}"))
        elif not enc:
            events.append(info("", f"(The app only tracks a companion's conditions in a fight: say in the story "
                                   f"that {comp.name} is {fail['condition']}.)"))
    return events


def companion_order(state: GameState, name: str, order: str, target: str | None = None) -> list[Event]:
    """The hero tells a companion (or 'all' of them) what to do in a fight, until told otherwise: "" or free
    (as they like), focus (an enemy, until it falls), guard (the hero), hold (their ground) or back."""
    order = {"free": "", "default": "", "attack": "focus", "protect": "guard", "stand": "hold"}.get(order, order)
    if order not in ORDERS:
        return [error(f"Unknown order '{order}'. Orders: free, focus (an enemy), guard (you), hold (their ground) "
                      "or back.")]
    if not state.companions:
        return [error("You have no companions to give orders to.")]
    who = list(state.companions) if (name or "").lower().strip() in ("all", "everyone", "both", "party") \
        else [state.companion(name)]
    if not who[0]:
        return [error(f"No companion called '{name}'. Yours: {', '.join(c.name for c in state.companions)}.")]
    enc = state.encounter
    if order == "focus":
        foe = _named_foe(enc, target or "") if enc else None
        if enc and not foe:
            foes = ", ".join(e.name for e in enc.active_enemies())
            return [error(f"Go for whom? No enemy called '{target or ''}' is fighting. Enemies: {foes or 'none'}.")]
        if not enc and not (target or "").strip():
            return [error("Go for whom? Name the enemy.")]
        target = foe.name if foe else " ".join((target or "").split())
    events = []
    for comp in who:
        comp.order, comp.target = order, (target if order == "focus" else "")
        for a in enc.allies() if enc else []:
            if a.name == comp.name and order != "hold" and a.id in enc.readied:
                enc.readied.remove(a.id)
        live = next((a for a in enc.allies() if a.name == comp.name), None) if enc else None
        down = (live.hp if live else comp.hp) <= 0
        note = " [dim](They're down, so it holds for when they're back on their feet.)[/dim]" if down else ""
        events.append(info(f"🛡 [#9ece6a]{comp.name}[/] {order_text(comp)}.{note}",
                           f"{comp.name}'s standing order: {order_text(comp)}"
                           + (f" ({comp.name} is down at 0 HP: it holds for when they're healed)" if down else "")))
    return events


@actions.not_players  # (a monster's or a companion's dice: never the player's to roll)
def _ally_attack(state: GameState, dice: Dice, a: Combatant, t: Combatant, atk: dict, adv: int) -> list[Event]:
    near = t.range == "close"
    sources = [rules.condition_effect(a.conditions, "attack"), rules.attacked_effect(t.conditions, near), _outlined(t),
               adv, _water_drag(state.encounter, bool(a.swim),
                                bool(atk.get("ranged") or (atk.get("thrown") and not near)), atk["type"])]
    r = dice.roll(f"1d20{signed(atk['bonus'])}", rules.combine(*sources))
    _seen(a)  # (attacking ends Invisibility: this attack still had advantage)
    ac, covered = _ac_against(t)
    hit = r.natural == 20 or (r.natural != 1 and r.total >= ac)
    comp = state.companion(a.name)
    boost = None
    if not hit and r.natural != 1 and comp and comp.inspired:  # Bardic Inspiration: added to a failed roll
        boost = dice.roll(f"1d{comp.inspired}")
        comp.inspired = 0
        hit = r.total + boost.total >= ac
    mirrored: list[Event] = []
    if hit:  # (a cloaker's Phantasms: a companion can be fooled too)
        hit, mirrored = _mirror_image(state, dice, t, a)
    crit = hit and (r.natural == 20 or rules.auto_crit(t.conditions, near))
    shown = f"{r.detail()} + {boost.detail()} [dim](Bardic Inspiration)[/dim] = {r.total + boost.total}" if boost \
        else r.detail()
    events = [Event("roll", f"🛡 [#9ece6a]{a.name}[/] → {t.name} · {_an(atk)} · {shown} vs AC {ac}{covered} · "
                            f"{CRIT if crit else HIT if hit else MISS}",
                    f"{a.name} attacks {t.name}{' (with Bardic Inspiration)' if boost else ''}: "
                    f"{'crit' if crit else 'hit' if hit else 'miss'}")] + mirrored
    if not hit:
        return events
    totals: dict[str, int] = {}
    details = []
    base = (atk.get("weak_damage") if a.bloodied else None) or atk["damage"]  # (a Bloodied swarm bites less)
    for expr, kind in [(base, atk["type"])] + [tuple(x) for x in atk.get("extra", [])]:
        rr = dice.roll(expr, crit=crit)
        totals[kind] = totals.get(kind, 0) + max(0, rr.total)
        details.append(f"{rr.detail()} {kind}")
    events.append(Event("roll", f"   🎲 Damage · {' + '.join(details)}"))
    return events + damage_monster(state, dice, t, totals, crit=crit)


FAR_GAP = 30  # feet: how far a "far" enemy has to move to reach you


def _closing(m: Combatant, stood: bool, water: bool = False) -> str | None:
    """How a monster at range gets to you: 'walk' (a normal move, so it can still attack), 'dash' (its whole
    turn), or None (it can't). Slow takes 10 feet off its speed; standing up from prone costs half of it.
    water: underwater, it swims (at half its speed if it has no swimming speed). Frozen (a water elemental hit
    by cold) takes 20 feet off."""
    if rules.cannot_move(m.conditions) or "rooted" in m.flags or "dancing" in m.flags or "shut_out" in m.flags:
        return None
    base = (m.swim or m.speed // 2) if water else max(m.speed, m.fly)  # (a flyer swoops in)
    speed = max(0, base - (10 if "slowed" in m.flags else 0) - (20 if "frozen" in m.flags else 0))
    if "slow" in m.flags:  # (the Slow spell: half speed)
        speed //= 2
    move = speed - (base // 2 if stood else 0)
    if move >= FAR_GAP:
        return "walk"
    return "dash" if speed and move + speed >= FAR_GAP else None


def _worth_one(state: GameState, m: Combatant, atk: dict) -> bool:
    """Is its once-a-turn attack worth it: a wererat's Bite only on a humanoid not yet cursed by its kind (or
    that shrugged it off). A werewolf's curse takes over a wererat's."""
    curse = atk.get("on_hit", {}).get("curse")
    ch = state.character
    if atk.get("on_hit", {}).get("grapple") and _holding(state, m) and not atk.get("first"):  # (a roc's Talons:
        # it has you already; a barbed devil's Claws still come first)
        return False
    into = (M.MONSTERS.get(m.kind) or {}).get("name", m.name).lower()
    mine = "cursed" in ch.conditions and ch.condition_timers.get("cursed", {}).get("into", "wererat") == into
    return not curse or not (mine or f"{atk['name']} curse" in m.used)  # (Wild Shape keeps your creature type)


def _shatter(state: GameState, dice: Dice, t: Combatant, burst: dict, extra_levels: int, dc: int) -> list[Event]:
    """Ice Knife's shard explodes: the target and anything beside it make a DEX save or take the cold damage."""
    enc = state.encounter
    near = [t] + [e for e in enc.active_enemies() if e is not t and e.range == t.range == "close"][:1] if enc else [t]
    r = dice.roll(_hurt(state, _scaled({"damage": burst["damage"], "upcast": burst.get("upcast"), "level": 1},
                                       state.character.level, extra_levels)))
    events = [Event("roll", f"   ❄ The shard explodes · {r.detail()} {burst['type']}")]
    for e in near:
        if not e.active:
            continue
        ev, ok = _monster_save(dice, e, "DEX", dc, magic=True)
        events.append(ev)
        if not ok:
            events += damage_monster(state, dice, e, {burst["type"]: r.total})
    return events


def _away(ch) -> bool:
    """Out of this world for now: banished (a gold dragon's Banish), or blinked into the Ethereal Plane; or out of
    every enemy's reach, backing up the other of a hero and their partner."""
    return "banished" in ch.conditions or "ethereal" in ch.effects or backup.backing(ch)


def _blink(state: GameState, dice: Dice) -> list[Event]:
    """Blink, at the end of the hero's turn: a d6, and on 4-6 they vanish into the Ethereal Plane until the start
    of their next turn."""
    ch = state.character
    if "blink" not in ch.effects or ch.hp <= 0:
        return []
    r = dice.roll("1d6")
    if r.total >= 4:
        ch.effects.append("ethereal")
        return [Event("roll", f"👻 Blink · {r.detail()}: you vanish into the Ethereal Plane until your next turn.",
                      "PC blinks into the Ethereal Plane: nothing can reach them until their next turn")]
    return [Event("roll", f"👻 Blink · {r.detail()}: you stay put this time.", "PC doesn't blink this turn")]


def _slain(state: GameState, t: Combatant, text: str, why: str = "Power Word Kill") -> list[Event]:
    """Power Word Kill (Divine Word): it dies, whatever its HP or resistances."""
    t.hp = t.temp_hp = 0
    t.status = "dead"
    events = [Event("combat", f"[b #9ece6a]☠ {text}[/]", f"{t.name} dies ({why})")]
    npc = state.person(t.person) if t.person else None
    if npc:
        npc.dead = True
    return events + _monster_gone(state, t)


def _control(state: GameState, t: Combatant, key: str, sp: dict) -> list[Event]:
    """A failed save against a spell that takes hold of it: Dominate (it fights for you), Flesh to Stone (it
    starts turning to stone) or Irresistible Dance (it dances)."""
    how = sp["control"]
    if how == "dominate":
        if not _add_condition(t, "charmed"):
            return [Event("combat", f"   [dim]{t.name} can't be charmed.[/dim]", f"{t.name} immune to charm")]
        t.ally = True
        t.flags["dominated"] = ["spell", key]
        t.flags["cond:charmed"] = ["spell", key]
        events = [Event("combat", f"   [#9ece6a]{t.name} is Charmed and under your control: it fights for you now.[/] "
                                  "[dim](Each time it takes damage it saves again to break free.)[/dim]",
                        f"{t.name} is dominated by the PC: it fights on the PC's side until it saves (on taking "
                        "damage) or the spell ends; the PC can give it orders")]
        return events + (actions.release_grapple(state) if _holding(state, t) else [])
    if how == "stone":
        if not _add_condition(t, "restrained"):
            return []
        t.flags["stoning"] = ["spell", key]
        t.flags["cond:restrained"] = ["spell", key]
        t.flags["stone_tally"] = ["tally", [0, 0]]
        return [Event("combat", f"   [#e0af68]{t.name}'s flesh starts to harden: Restrained.[/] [dim](A CON save at "
                                "the end of each of its turns: three failures and it turns to stone, three "
                                "successes and it shakes the spell off.)[/dim]",
                      f"{t.name} restrained (Flesh to Stone)")]
    if how == "contagion":  # (three successes and it recovers; three failures and it's sick for 7 days)
        if "poisoned" in t.condition_immune:
            return []
        t.flags["sick_tally"] = ["tally", [0, 0]]
        return [Event("combat", "   [dim](A CON save at the end of each of its turns: three successes and it "
                                "recovers, three failures and it stays sick for 7 days.)[/dim]")]
    if how == "dance":
        _add_condition(t, "charmed")
        t.flags["dancing"] = ["spell", key]
        t.flags["cond:charmed"] = ["spell", key]
        return [Event("combat", f"   [#e0af68]{t.name} bursts into a wild dance![/] [dim](It can't move, attacks "
                                "against it have Advantage, and it spends its turns trying to stop: a WIS save.)[/dim]",
                      f"{t.name} dances (Irresistible Dance): speed 0, attacks on it have Advantage, Disadvantage "
                      "on its DEX saves; it uses its action to repeat the WIS save")]
    return []


def _stone_save(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """Flesh to Stone (or Prismatic Spray's indigo ray), at the end of its turn: a CON save, counted. Three
    failures: Petrified (out of the fight). Three successes: the spell ends."""
    ch = state.character
    src = m.flags["stoning"][1]
    ev, ok = _monster_save(dice, m, "CON", ch.spell_dc, magic=True)
    tally = m.flags["stone_tally"][1]
    tally[1 if ok else 0] += 1
    events = [ev, Event("combat", f"   [dim]{titled(src)}: {tally[0]} failure{'s' if tally[0] != 1 else ''}, "
                                  f"{tally[1]} success{'es' if tally[1] != 1 else ''}.[/dim]")]
    if tally[1] >= 3 and src != "flesh to stone":  # (the indigo ray: free of it)
        _clear_condition(m, "restrained")
        for flag in ("stoning", "stone_tally", "cond:restrained"):
            m.flags.pop(flag, None)
        return events + [Event("combat", f"[#e0af68]{m.name} shakes off the indigo light: no longer Restrained.[/]",
                               f"{m.name} no longer restrained (Prismatic Spray)")]
    if tally[1] >= 3:
        return events + actions.drop_concentration(state)
    if tally[0] >= 3 and src != "flesh to stone":  # (Petrified until Greater Restoration or the like frees it)
        _clear_condition(m, "restrained")
        for flag in ("stoning", "stone_tally", "cond:restrained"):
            m.flags.pop(flag, None)
        _add_condition(m, "petrified")
        m.flags["cond:petrified"] = ["for good", src]
        m.status = "petrified"
        return events + [Event("combat", f"[b #9ece6a]{m.name} turns to stone![/] [dim](Out of the fight, until "
                                         "Greater Restoration or the like frees it.)[/dim]",
                               f"{m.name} is petrified (Prismatic Spray)")]
    if tally[0] >= 3:
        _clear_condition(m, "restrained")
        m.flags.pop("cond:restrained", None)
        _add_condition(m, "petrified")
        m.flags["cond:petrified"] = ["spell", "flesh to stone"]
        m.status = "petrified"
        events.append(Event("combat", f"[b #9ece6a]{m.name} turns to stone![/] [dim](Out of the fight. Hold your "
                                      "concentration for the full minute and it stays stone for good.)[/dim]",
                            f"{m.name} is petrified (Flesh to Stone): out of the fight; permanent if the PC keeps "
                            "concentrating for the full minute"))
    return events


def _contagion_save(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """Contagion, at the end of its turn until it has three successes or three failures: a CON save, counted."""
    tally = m.flags["sick_tally"][1]
    if max(tally) >= 3:  # (three failures: sick for the 7 days, no more saves)
        return []
    ev, ok = _monster_save(dice, m, "CON", state.character.spell_dc, magic=True)
    tally[1 if ok else 0] += 1
    events = [ev, Event("combat", f"   [dim]Contagion: {tally[0]} failure{'s' if tally[0] != 1 else ''}, "
                                  f"{tally[1]} success{'es' if tally[1] != 1 else ''}.[/dim]")]
    if tally[1] >= 3:
        _clear_condition(m, "poisoned")
        for flag in [f for f, v in m.flags.items() if v == ["spell", "contagion"] or f == "sick_tally"]:
            del m.flags[flag]
        events.append(Event("combat", f"[#e0af68]{m.name} fights off the sickness: no longer poisoned.[/]",
                            f"{m.name} recovers from Contagion"))
    elif tally[0] >= 3:
        events.append(Event("combat", f"[#9ece6a]The sickness takes hold of {m.name} for 7 days.[/]",
                            f"{m.name} is sick with Contagion for 7 days"))
    return events


def _banished_wait(state: GameState) -> list[Event]:
    """Only banished enemies left: the fight waits for them to come back. Say how long, and how to end it now."""
    ch, enc = state.character, state.encounter
    gone = [e.name for e in enc.enemies() if e.status == "banished" and "banished" in e.flags]
    if not gone or enc.active_enemies():
        return []
    left = max(1, (ch.concentration_turn or 0) - enc.player_turns)
    who = ", ".join(gone)
    return [info(f"[dim]{who} {'is' if len(gone) == 1 else 'are'} still banished, and the fight waits: "
                 f"{'it comes' if len(gone) == 1 else 'they come'} back when your "
                 f"{titled(ch.concentration or 'spell')} ends (in {left} "
                 f"round{'s' if left > 1 else ''} at most). /cast end stops concentrating and brings "
                 f"{'it' if len(gone) == 1 else 'them'} back now; /end waits a turn.[/dim]",
                 f"Only banished enemies left ({who}): the fight waits for them; the player can end the spell "
                 "(/cast end) or wait")]


def end_concentration(state: GameState) -> list[Event]:
    """Stop concentrating on purpose (no action needed, 2024 rules)."""
    ch = state.character
    if not ch.concentration:
        return [error("You aren't concentrating on a spell.")]
    spell = ch.concentration
    events = actions.drop_concentration(state)
    events[0] = Event("info", f"[#bb9af7]You stop concentrating on {titled(spell)}.[/]",
                      f"PC ends their {spell} on purpose")
    return events


def end_shape_spell(state: GameState) -> list[Event]:
    """Animal Shapes: end it on yourself, a bonus action."""
    if state.encounter:
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
    return actions.end_shape(state)


def _confused(state: GameState, dice: Dice, m: Combatant) -> tuple[list[Event], bool]:
    """Confusion: a d10 decides its turn. 1 it wanders off; 2-6 it does nothing; 7-8 one melee attack at someone
    in reach (or nothing); 9-10 it acts as it likes (False: go on with its turn)."""
    r = dice.roll("1d10")
    events = [Event("roll", f"🌀 {m.name} is confused · {r.detail()}", f"{m.name} confused: d10 {r.total}")]
    if r.total == 1:
        if m.range == "close" and not rules.cannot_move(m.conditions):
            m.range = "far"
        events.append(Event("combat", f"   {m.name} wanders off aimlessly.", f"{m.name} wanders away (no action)"))
    elif r.total <= 6:
        events.append(Event("combat", f"   {m.name} stands there, bewildered.", f"{m.name} does nothing"))
    elif r.total <= 8:
        victim = _pick_victim(state, dice, m)
        atk, adv = _choose_attack(state, m, True) if m.range == "close" else (None, 0)
        if not atk:
            events.append(Event("combat", f"   {m.name} lashes out, but no one is in reach.", f"{m.name} does nothing"))
        elif victim is None:
            events += _monster_attack(state, dice, m, atk, adv)
        else:
            events += _monster_attack_ally(state, dice, m, atk, adv, victim)
    else:
        events.append(Event("combat", f"   {m.name} shakes its head and acts as it likes this turn.",
                            f"{m.name} acts normally this turn"))
        return events, False
    return events, True


def _charge(m: Combatant, dashed: bool = False) -> list[Event]:
    m.range, m.cover = "close", ""  # (round any cover)
    m.flags.pop("zoned", None)  # (it walks out of the hero's Cloudkill or Web to get at them)
    if dashed:
        why = "slowed" if "slowed" in m.flags else "slow"
        return [Event("combat", f"[#f7768e]{m.name} dashes to reach you[/] [dim](too {why} to attack as well).[/dim]",
                      f"{m.name} dashes to close range (no attack)")]
    return [Event("combat", f"[#f7768e]{m.name} rushes in to fight you up close![/]", f"{m.name} moves to close range")]


def _choose_attack(state: GameState, m: Combatant, near: bool, want: str = "",
                   charging: bool = False) -> tuple[dict | None, int]:
    """Pick the attack that fits the distance (the one named in its Multiattack, when it fits; one made for a
    charge when it has just rushed in). Returns (attack, extra advantage)."""
    ch = state.character
    if near:
        usable = [a for a in m.ready_attacks if not a.get("ranged")]
        adv = 0
        if not usable:  # only a bow: shooting with an enemy in reach has disadvantage
            usable = [a for a in m.ready_attacks if a.get("ranged")]
            adv = 0 if rules.cannot_act(ch.conditions) else -1
    else:
        usable = [a for a in m.ready_attacks if a.get("ranged") or a.get("thrown") or a.get("reach", 0) >= FAR_GAP]
        adv = 0
    usable = [a for a in usable if (not a.get("instead") or a["name"] == want)  # (a ghoul's Claw: only by choice)
              and (not a.get("one") or a["name"] == want)  # (a wererat's Bite: once, first)
              and not (a.get("not_vs_grappled") and _holding(state, m))  # (a crocodile's Tail: not the one it holds)
              and not (a.get("on_hit", {}).get("smother") and _holding(state, m))]  # (a rug: one at a time)
    if not usable:
        return None, 0
    named = next((a for a in usable if a["name"] == want), None)
    if named:
        return named, adv
    rush = next((a for a in usable if charging and a.get("charge") is not None and not a.get("ranged")), None)
    if rush:
        return rush, adv
    holding = bool(ch.grappled_by and ch.grappled_by.get("id") == m.id)
    if near and not ch.grappled_by:
        grab = next((a for a in usable if a.get("on_hit", {}).get("grapple")), None)
        if grab:
            return grab, adv
    if holding:
        follow = next((a for a in usable if a.get("adv_vs_grappled")), None)
        if follow:
            return follow, adv
    return next((a for a in usable if not a.get("on_hit", {}).get("grapple")), usable[0]), adv


def _monster_attack(state: GameState, dice: Dice, m: Combatant, atk: dict, extra_adv: int = 0,
                    charged: bool = False) -> list[Event]:
    """A monster's attack on the hero (saves its hit forces are against that monster: Demon Armor's curse)."""
    actions.SAVE_SOURCE[0] = m.kind
    if state.encounter:
        state.encounter.hit_hero = m.id  # (a companion guarding the hero goes for it)
    try:
        return _monster_attack_roll(state, dice, m, atk, extra_adv, charged)
    finally:
        actions.SAVE_SOURCE[0] = ""


@actions.not_players  # (a monster's or a companion's dice: never the player's to roll)
def _monster_attack_roll(state: GameState, dice: Dice, m: Combatant, atk: dict, extra_adv: int = 0,
                         charged: bool = False) -> list[Event]:
    ch, enc = state.character, state.encounter
    near = m.range == "close" or atk.get("beside", False)  # (a Spiritual Weapon strikes from beside you)
    if _blown_aside(state, m.range == "far", atk["name"],
                    bool(atk.get("ranged") or (atk.get("thrown") and m.range == "far"))):
        wind = titled(ch.concentration)
        return [Event("roll", f"💨 {m.name}'s {_an(atk).lower()} is caught by your {wind} and torn away: a "
                              "miss.", f"{m.name}'s {_an(atk)} deflected by {wind} (miss)")]
    sources = [rules.condition_effect(seen(ch, m.conditions), "attack"), rules.attacked_effect(ch.conditions, near),
               extra_adv]  # (an invisible one has no Advantage if you see it: Truesight)
    if m.ctype == "elemental" and ch.item_flag("elemental_bane"):  # (a Ring of Elemental Command)
        sources.append(-1)
    why = []
    if m.flags.pop("poised", None):  # (a pirate captain's Rapier hit sets up its next attack)
        sources.append(1)
        why.append("its last thrust opened you up")
    if "pack tactics" in m.traits and any(e is not m and e.range == "close" and not rules.cannot_act(e.conditions)
                                          for e in enc.active_enemies()):
        sources.append(1)
        why.append("pack tactics")
    if atk.get("adv_vs_grappled") and ch.grappled_by and ch.grappled_by.get("id") == m.id:
        sources.append(1)
    if enc.marked_by:
        marker = enc.get(enc.marked_by)
        enc.marked_by = ""
        sources.append(1)
        why.append(f"{marker.name if marker else 'a bite'} left you exposed")
    if "sapped" in m.flags:
        del m.flags["sapped"]
        sources.append(-1)
        why.append("sapped")
    if "red-hot" in m.flags:
        sources.append(-1)
        why.append("red-hot metal")
    if "haunted" in m.flags:
        sources.append(-1)
        why.append("haunted by its worst fears")
    if "curse:dread" in m.flags:
        sources.append(-1)
        why.append("your curse")
    ward = _warded_kind(state, m)
    if ward:
        sources.append(-1)
        why.append(ward)
    if "enfeebled" in m.flags and not atk.get("ranged"):
        sources.append(-1)
        why.append("enfeebled")
    if enc.dodging and not rules.cannot_act(ch.conditions):
        sources.append(-1)
        why.append("you're dodging")
    if enc.exposed:
        sources.append(1)
        why.append("you attacked recklessly")
    if "protection from evil and good" in ch.effects and m.ctype in PROTECTED_FROM:
        sources.append(-1)
        why.append("protection from evil and good")
    for spell, on in (("blur", ch.concentration == "blur"), ("foresight", "foresight" in ch.effects),
                      ("holy aura", ch.concentration == "holy aura")):
        if on:  # (the spells: attacks against you have Disadvantage)
            sources.append(-1)
            why.append(spell)
    if m.bloodied and ("bloodied fury" in m.traits or "bloodied frenzy" in m.traits):
        sources.append(1)
        why.append("bloodied fury")
    grip = (m.flags.get("attached") or [0, None])[1]
    if "attached" in m.flags and not (isinstance(grip, dict) and grip.get("blinds")):  # (a darkmantle wrapped
        sources.append(1)  # round you; a cloaker's Advantage comes from your being blinded)
        why.append("clinging to you")
    if "blood frenzy" in m.traits and ch.hp < ch.hp_max:
        sources.append(1)
        why.append("it smells your blood")
    if atk.get("first_round") and enc.round == 1:  # (a doppelganger strikes before you know what it is)
        sources.append(1)
        why.append("the first round")
    if "authority" in m.flags:
        sources.append(1)
        why.append("aura of authority")
    if "roused" in m.flags:  # (a frost giant's War Cry)
        sources.append(1)
        why.append("war cry")
    shot = bool(atk.get("ranged") or (atk.get("thrown") and not near))  # (a merfolk's spear, thrown)
    drag = _water_drag(enc, bool(m.swim), shot, atk["type"])
    if drag:
        sources.append(drag)
        why.append(drag_why(shot))
    sources += [-1] if "averse" in m.flags else []  # (a flesh golem shrinking from fire)
    guard = ch.item_flag("spell_attacks_dis") if atk.get("spell") else None
    if guard:  # (a Spellguard Shield)
        sources.append(-1)
        why.append(guard[0].lower())
    if enc.scintillating:  # (a Robe of Scintillating Colors)
        sources.append(-1)
        why.append("your dazzling robe")
    cloak = ch.item_flag("displacement")
    if cloak and not enc.hurt_since_turn and hero_speed(ch) > 0 and not rules.cannot_move(ch.conditions) \
            and not ch.grappled_by:  # (a Cloak of Displacement, until you're hurt; off only while your Speed is 0)
        sources.append(-1)
        why.append(cloak[0].lower())
    r = dice.roll(f"1d20{signed(atk['bonus'] - _limbless(m) - _tired(m))}" + ("-1d4" if "baned" in m.flags else ""),
                  rules.combine(*sources))
    _seen(m)  # (attacking ends a monster's Invisibility: this attack still had advantage)
    shelter = "" if atk.get("beside") else player_cover(state, m)
    cover = rules.COVER.get(shelter, 0)
    if shelter:
        why.append(f"you're behind {shelter} cover: +{cover} AC")
    catcher = ch.item_flag("ranged_ac") if shot else None
    if catcher:  # (an Arrow-Catching Shield: +2 AC against ranged attacks)
        cover += catcher[1]
        why.append(f"{catcher[0].lower()}: +{catcher[1]} AC")
    if W.defender_ac(state):
        cover += W.defender_ac(state)
        why.append(f"Defender: +{W.defender_ac(state)} AC")
    ac = ch.ac + cover
    hit = r.natural == 20 or (r.natural != 1 and r.total >= ac)
    shield = _shield_spell(state, m, atk, r, cover) if hit else []
    hit = r.natural == 20 or (r.natural != 1 and r.total >= ch.ac + cover)
    cut_on, cut, cutting = _cutting_words(state, dice, m, atk, r, ch.ac + cover) if hit else ("", 0, [])
    if cut_on == "attack":
        hit = r.total - cut >= ch.ac + cover
    twirl = W.deflect(state, r.total, ch.ac + cover, r.natural == 20) if hit and not shield else 0
    if twirl:  # (a Quarterstaff of the Acrobat)
        cover += twirl
        hit = False
        why.append(f"your quarterstaff twirls: +{twirl} AC, your reaction")
    crit = hit and (r.natural == 20 or rules.auto_crit(ch.conditions, near))
    if crit and any(d.get("no_crits") for _, d, _ in ch.magic_items()):  # (Adamantine Armor)
        crit = False
        why.append("your adamantine armor turns the critical hit into a normal one")
    verdict = CRIT if crit else (HIT if hit else MISS)
    note = f" [dim]({', '.join(why)})[/dim]" if why else ""
    shown = f"{ac} → {ch.ac + cover} with Shield" if shield else f"{ac}"
    events = [Event("roll", f"🗡 [#f7768e]{m.name}[/] · {_an(atk)} · {r.detail()} vs your AC {shown} · {verdict}{note}",
                    f"{m.name} {_an(atk)}: {'crit' if crit else 'hit' if hit else 'miss'}")] + shield + cutting
    if not hit and atk.get("miss_half") and ch.hp > 0:  # (a black dragon's Acid Arrow splashes you anyway)
        r = dice.roll(atk["damage"])
        events.append(Event("roll", f"   💥 It splashes you: {r.detail()} {atk['type']}, halved to {r.total // 2}",
                            f"PC takes {r.total // 2} {atk['type']} (half, on a miss)"))
        return events + actions.damage_player(state, dice, [(r.total // 2, atk["type"])])
    if not hit:
        return events
    if ch.images and "mirror image" in ch.effects and "blinded" not in m.conditions:
        r6 = dice.roll(f"{ch.images}d6")
        if any(v >= 3 for g in r6.groups for v in g.kept):  # (Mirror Image: a duplicate takes the hit)
            ch.images -= 1
            events.append(Event("roll", f"   👥 Mirror Image · {r6.detail()}: the blow shatters one of your duplicates "
                                        f"({ch.images} left).", f"Mirror Image: a duplicate is hit instead "
                                                                f"({ch.images} left)"))
            if not ch.images:
                ch.effects.remove("mirror image")
                ch.effect_until.pop("mirror image", None)
            return events
        events.append(Event("roll", f"   👥 Mirror Image · {r6.detail()}: it finds the real you."))
    if atk.get("then_adv"):
        m.flags["poised"] = ["poised", 0]
    charge = atk.get("charge") if charged and atk.get("charge") is not None else None
    if charge and charge.get("max_size") and SIZES.index(ch.size) > SIZES.index(charge["max_size"]):
        charge = None  # (a boar's charge: "If the target is a Medium or smaller creature")
    grab = atk.get("on_hit", {})
    if (grab.get("smother") and not ch.grappled_by and ch.hp > 0
            and SIZES.index(ch.size) <= SIZES.index(grab["max_size"])):  # (a rug wraps round you instead of hitting)
        return events + _on_hit_effects(state, dice, m, atk, charge, r.advantage == 1)
    base = ((charge or {}).get("damage") or (atk.get("grappled_damage") if _holding(state, m) else None)
            or (atk.get("bloodied_damage") if ch.bloodied else None)
            or (atk.get("weak_damage") if m.bloodied else None) or atk["damage"])  # (a Bloodied swarm bites less)
    parts = [(base, atk["type"])] + [tuple(x) for x in atk.get("extra", [])]  # (a goat's run-up; a blood hawk)
    if atk.get("adv_extra") and r.advantage == 1:
        parts.append((atk["adv_extra"], atk["type"]))
    if charge and charge.get("extra"):  # (rushing in: "the target takes an extra 3 (1d6) Piercing damage")
        parts.append((charge["extra"], charge.get("type", atk["type"])))
    if parts == [("0", atk["type"])]:  # (a roper's Tentacle does no damage: it grabs)
        return events + _on_hit_effects(state, dice, m, atk, charge, r.advantage == 1)
    rolled = [(dice.roll(expr, crit=crit), kind) for expr, kind in parts]
    dealt = [(max(0, rr.total), kind) for rr, kind in rolled]
    detail = " + ".join(f"{rr.detail()} {kind}" for rr, kind in rolled)
    if "reduced" in m.flags and dealt:  # (Reduce: its shrunken weapon does 1d4 less, never under 1)
        less = dice.roll("1d4")
        dealt[0] = (max(1, dealt[0][0] - less.total), dealt[0][1])
        detail += f" − {less.detail()} [dim](reduced)[/dim]"
    if cut_on == "damage":  # Cutting Words off the damage roll
        left, cut_dealt = cut, []
        for amount, kind in dealt:
            off = min(amount, left)
            left -= off
            cut_dealt.append((amount - off, kind))
        dealt = cut_dealt
        detail += f" − {cut} [dim](Cutting Words)[/dim] = {sum(a for a, _ in dealt)}"
    events.append(Event("roll", f"   💥 {detail}", f"PC takes {sum(a for a, _ in dealt)} damage"))
    if ch.cls == "rogue" and ch.level >= 5 and not enc.reaction_used and not rules.cannot_act(ch.conditions):
        enc.reaction_used = True  # Uncanny Dodge
        dealt = [(a // 2, kind) for a, kind in dealt]
        events.append(info("   🌀 Uncanny Dodge! You twist away and halve the damage.", "PC used Uncanny Dodge"))
    if shot and not atk.get("spell"):  # (Gloves of Missile Snaring)
        dealt, snared = WI.snare(state, dice, dealt)
        events += snared
    if shot and not atk.get("spell") and ch.item_flag("ranged_resist"):  # (a Shield of Missile Attraction)
        dealt = [(a // 2, kind) for a, kind in dealt]
        events.append(info("   [dim]Your shield takes the brunt: the damage is halved.[/dim]",
                           "Shield of Missile Attraction: ranged weapon damage halved"))
    events += _deflect_attacks(state, dice, m, atk, dealt)
    events += _stone_endurance(state, dice, dealt, m.name)
    before = ch.hp + ch.temp_hp
    if atk.get("steam"):  # (a dragon turtle's bite: fire the water doesn't dampen)
        dealt = [(a, "steam" if kind == "fire" else kind) for a, kind in dealt]
    events += actions.damage_player(state, dice, dealt, crit=crit)
    if atk.get("on_hit", {}).get("stabilizes") and ch.hp <= 0 and before > 0 and not ch.death.dead:
        events += _stabilized(state, m, atk)
    if (atk.get("on_hit", {}).get("absorbs") and ch.hp <= 0 and before > 0 and not ch.death.dead
            and state.acting != "partner"):  # (a partner is only knocked out)
        ch.death.dead = True  # (a gibbering mouther's Bite, a mummy's Rotting Fist: dropped by it, you die)
        how = ("You have died, and your body crumbles to dust." if atk["on_hit"]["absorbs"] == "dust" else
               f"{m.name}'s mouths drag you down. You have died, and your body is absorbed into it, leaving only "
               "your gear behind.")
        events.append(Event("combat", f"[b #f7768e]💀 {how}[/]",
                            f"PC died: {m.name}'s {_an(atk)} dropped them to 0 HP ({how})"))
    if atk.get("on_hit", {}).get("drain"):  # (a specter's Life Drain: max HP down by all the damage taken,
        only = atk["on_hit"]["drain"]  # even past 0 HP; a clay golem's Slam: only the acid)
        taken = sum(a // 2 if kind in ch.resist else a for a, kind in dealt if only is True or kind == only)
        events += actions.drain_max_hp(state, taken, f"{m.name}'s {_an(atk)}")
    events += _storms_thunder(state, dice, m, before - ch.hp - ch.temp_hp)
    events += _hellish_rebuke(state, dice, m, before - ch.hp - ch.temp_hp)
    if not atk.get("ranged") and m.range == "close" and m.active:
        events += _strike_back(state, dice, m)
    return events + _on_hit_effects(state, dice, m, atk, charge, r.advantage == 1)


@actions.not_players  # (a monster's or a companion's dice: never the player's to roll)
def _strike_back(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """Hit in melee: a Fire Shield erupts (2d8 fire from a warm one, cold from a chill one), and Holy Aura may blind
    a fiend or undead (a CON save, until the end of its next turn)."""
    ch, events = state.character, []
    if "fire shield" in ch.effects:
        kind = "fire" if ch.choices.get("fire shield") == "warm" else "cold"
        r = dice.roll("2d8")
        events.append(Event("roll", f"   🔥 Your Fire Shield erupts at {m.name} · {r.detail()} {kind}",
                            f"Fire Shield: {r.total} {kind} to {m.name}"))
        events += damage_monster(state, dice, m, {kind: r.total})
    if (ch.concentration == "holy aura" and m.ctype in ("fiend", "undead") and m.active
            and "blinded" not in m.conditions):
        ev, ok = _monster_save(dice, m, "CON", ch.spell_dc, magic=True)
        events.append(ev)
        if not ok and _add_condition(m, "blinded", 1):
            events.append(Event("combat", f"   ✨ The holy light blinds {m.name} until the end of its next turn.",
                                f"{m.name} blinded (Holy Aura)"))
    return events


def _stabilized(state: GameState, m: Combatant, atk: dict) -> list[Event]:
    """Dropped to 0 HP by a phase spider's (or vampire familiar's) poison: stable, but poisoned for an hour, and
    paralysed while it lasts."""
    ch = state.character
    ch.death.stable = True
    events = [Event("combat", f"   [#e0af68]{m.name}'s poison keeps you alive but helpless: you're stable at 0 HP, "
                              "and poisoned and paralysed for an hour.[/]",
                    f"{m.name}'s {_an(atk)} dropped the PC: stable (no death saves), poisoned and paralyzed for "
                    "1 hour (Lesser Restoration ends it)")]
    events += actions.set_condition(state, "poisoned", True, minutes=60, hold=False)
    if "poisoned" in ch.conditions:
        ch.condition_timers.setdefault("poisoned", {})["with"] = "paralyzed"
        events += actions.set_condition(state, "paralyzed", True, hold=False)
    return events


def _authority(enc: Encounter) -> None:
    """A hobgoblin captain's Aura of Authority: Advantage on attacks and saves for it and its side within 10 feet
    (here: at the same range from the hero as it is), while it can act."""
    leaders = [e for e in enc.active_enemies()
               if "aura of authority" in e.traits and not rules.cannot_act(e.conditions)]
    for e in enc.enemies():
        near = e.active and not e.ally and any(e is c or e.range == c.range for c in leaders)
        if near:
            e.flags["authority"] = ["authority", 0]
        else:
            e.flags.pop("authority", None)


def _gear_and_body(state: GameState, dice: Dice, m: Combatant, on_hit: dict) -> list[Event]:
    """A hit's lasting harm that lands even on a hero it drops: an ooze's acid on armor, a shadow's drain."""
    ch, events = state.character, []
    if ch.death.dead:
        return events
    if on_hit.get("rot") and "rotting" not in ch.conditions:  # (a mummy's curse)
        events += actions.set_condition(state, "rotting", True, hold=False)
    if on_hit.get("rot") == "withered" and "withered" not in ch.conditions:  # (a mummy lord's: long rests too)
        events += actions.set_condition(state, "withered", True, hold=False)
    if on_hit.get("corrode"):  # (a gray ooze's pseudopod eats your armor)
        item = _rustable(state, False)
        if item and item == ch.armor:
            events += corrode(state, item, m.name)
    if on_hit.get("sap_str"):  # (a shadow's Draining Swipe)
        r = dice.roll(on_hit["sap_str"])
        lost = min(r.total, ch.abilities["STR"])
        ch.abilities["STR"] -= lost
        ch.str_lost += lost
        events.append(Event("combat", f"   [#f7768e]🌑 Your strength drains away · {r.detail()}: Strength "
                                      f"{ch.abilities['STR']}.[/] [dim](Back after a long rest.)[/dim]",
                            f"{m.name} drains the PC's Strength by {lost} (now {ch.abilities['STR']})"))
        if ch.abilities["STR"] <= 0 and state.acting == "partner":  # (never gone for good: knocked out)
            ch.abilities["STR"] += 1
            ch.str_lost -= 1
            ch.hp = 0
            events += actions.knock_out_partner(state)
        elif ch.abilities["STR"] <= 0:
            ch.death.dead = True
            ch.hp = 0
            events.append(Event("combat", "[b #f7768e]💀 Your strength is gone. You have died.[/]",
                                f"PC died: {m.name} drained their Strength to 0"))
    return events


def _on_hit_effects(state: GameState, dice: Dice, m: Combatant, atk: dict, charge: dict | None,
                    adv: bool = False) -> list[Event]:
    """What a monster's hit does besides damage (see the attack fields in data/monsters.py)."""
    ch, events = state.character, []
    on_hit = atk.get("on_hit", {})
    if on_hit.get("burning"):  # (a magmin's Touch: even on someone down)
        events += _ignite(state)
    events += _gear_and_body(state, dice, m, on_hit)
    if on_hit.get("sick") and not ch.sickness and not ch.death.dead:  # (an otyugh's bite: no save)
        ch.sickness = dict(on_hit["sick"])
        ch.condition_timers.pop("poisoned", None)
        events += actions.set_condition(state, "poisoned", True, hold=False) if "poisoned" not in ch.conditions else []
        events.append(Event("combat", "   [#e0af68]🦠 Its filthy bite makes you sick: poisoned until you shake it off."
                                      "[/] [dim](It lasts after the fight. Each long rest you save, and a failure "
                                      "costs you max HP until you're well.)[/dim]",
                            f"PC is sick from {m.name}'s bite (poisoned; a CON save at each long rest, max HP down on "
                            "a failure)"))
    if on_hit.get("curse") and _worth_one(state, m, atk) and not ch.death.dead:  # (a wererat's lycanthropy, even
        ev, ok = actions.saving_throw(state, dice, on_hit["save"], on_hit["dc"],  # on the bite that drops you)
                                      why=f"against {m.name}'s curse", stakes="If it fails, you're cursed with "
                                                                               "lycanthropy.")
        events += ev
        if ok:
            m.used.append(f"{atk['name']} curse")  # (immune to this one's curse for a day)
        else:
            events += actions.set_condition(state, "cursed", True, hold=False)
            if "cursed" in ch.conditions:  # (what they'd turn into)
                ch.condition_timers.setdefault("cursed", {})["into"] = (M.MONSTERS.get(m.kind) or {}).get(
                    "name", m.name).lower()
            events += (
                actions._cursed_falls(state) if ch.hp <= 0 else [])
    sick = on_hit.get("condition")
    if (on_hit.get("no_heal") and on_hit.get("its_turn") and ch.hp <= 0 and not ch.death.dead and sick
            and sick not in ch.conditions):  # (a bearded devil's poison: no healing even for the one it drops)
        events += actions.set_condition(state, sick, True, hold=False)
        if sick in ch.conditions:
            ch.condition_timers[sick] = {"its_turn": True, "by": m.id, "no_heal": True}
    if (on_hit.get("lasting") and sick and ch.hp <= 0 and not ch.death.dead
            and sick not in ch.conditions):  # (a rakshasa's curse: on anyone it hits, even the one it drops)
        events += actions.set_condition(state, sick, True, hold=False)
    if (on_hit.get("festers") and on_hit.get("save") and ch.hp <= 0 and not ch.death.dead and sick
            and sick not in ch.conditions):  # (a pit fiend's bite poisons even the one it drops: no healing them)
        ev, ok = actions.saving_throw(state, dice, on_hit["save"], on_hit["dc"], vs_condition=sick,
                                      why=f"against {m.name}'s {_an(atk)}", stakes=f"If it fails, you're {sick}.")
        events += ev
        if not ok:
            events += actions.set_condition(state, sick, True, rounds=on_hit.get("rounds"), save=on_hit["save"],
                                            dc=on_hit["dc"], hold=False)
            if sick in ch.condition_timers:
                ch.condition_timers[sick].update({k: on_hit[k] for k in ("festers", "fester_text", "no_heal")
                                                  if on_hit.get(k)}, by=m.id)
    if ch.hp <= 0:
        return events
    if on_hit.get("wound") and "wounded" not in ch.conditions:  # (a bearded devil's glaive)
        ev, ok = actions.saving_throw(state, dice, on_hit["save"], on_hit["dc"], why=f"against {m.name}'s "
                                      f"{_an(atk)}", stakes=f"If it fails, an infernal wound: you lose "
                                                               f"{on_hit['wound']} HP at the start of each of your "
                                                               "turns until it's closed.")
        events += ev
        if not ok:
            events += _give_wound(state, m, on_hit["wound"])
    limit = on_hit.get("max_size")
    if limit and SIZES.index(ch.size) > SIZES.index(limit):  # ("If the target is a Medium or smaller creature")
        what = "grab" if on_hit.get("grapple") or on_hit.get("attach") else "knock down"
        events.append(info(f"[dim]   You're too big for {m.name}'s {_an(atk)} to {what}.[/dim]",
                           f"PC is too big ({ch.size}) for {m.name}'s {_an(atk)} effect"))
        on_hit = {}
    if charge is not None and charge.get("prone", True) and "prone" not in ch.conditions:
        events.append(info(f"   {m.name} rushed in: the blow knocks you flat.", f"{m.name}'s charge knocks the PC prone"))
        events += actions.set_condition(state, "prone", True)
    if on_hit.get("attach") and ch.hp > 0 and isinstance(on_hit["attach"], dict):
        if "attached" not in m.flags and on_hit["attach"].get("blinds"):  # (a cloaker wraps itself round you)
            m.flags["attached"] = ["attached", dict(on_hit["attach"])]
            events.append(Event("combat", f"   [#e0af68]{m.name} wraps itself round you![/] [dim](You can't see while "
                                          "it's on you. Hurt it and it takes only half: you take the other half. "
                                          "Pull it off with an action: /escape, a Strength (Athletics) check, DC "
                                          f"{on_hit['attach']['dc']}.)[/dim]",
                                f"{m.name} attaches to the PC: blinded, and damage to it is halved and shared with "
                                "them, until they pull it off"))
            events += actions.set_condition(state, "blinded", True, hold=False)
            if "blinded" in ch.conditions:
                ch.condition_timers["blinded"] = {"by": m.id, "covered": True}
        if "attached" not in m.flags:  # (a darkmantle wraps itself round you)
            m.flags["attached"] = ["attached", dict(on_hit["attach"])]
            events.append(Event("combat", f"   [#e0af68]{m.name} clings to you![/] [dim](Its attacks on you have "
                                          "Advantage. Pull it off with an action: /escape, a Strength (Athletics) "
                                          f"check, DC {on_hit['attach']['dc']}.)[/dim]",
                                f"{m.name} attaches to the PC"))
        grip = m.flags["attached"][1]
        if (grip.get("covers") and adv and not grip.get("covering")
                and SIZES.index(ch.size) <= SIZES.index("medium")):  # (any hit with Advantage)
            grip["covering"] = True
            events += actions.set_condition(state, "blinded", True, hold=False)
            if "blinded" in ch.conditions:
                ch.condition_timers["blinded"] = {"by": m.id, "covered": True}
            events[-1].text += " [dim](It covers your head: you can't see or breathe while it's on you.)[/dim]"
            if not state.encounter.underwater:
                state.encounter.breath = max(5, 10 * (1 + ch.mod("CON")))  # (a fresh breath to hold)
    elif on_hit.get("attach") and ch.hp > 0:  # (a stirge latches on)
        m.flags["attached"] = ["attached", on_hit["attach"]]
        events.append(Event("combat", f"   [#e0af68]{m.name} latches on to you![/] [dim](It drinks {on_hit['attach']} "
                                      "necrotic at the start of each of its turns. Pull it off with an action: "
                                      "/escape.)[/dim]", f"{m.name} attaches to the PC"))
    cond = on_hit.get("condition")
    if cond and on_hit.get("save"):
        unless = on_hit.get("unless", "")
        if unless and unless in ch.species.lower():
            events.append(info(f"[dim]   As an {unless}, you can't be {cond} by {m.name}'s {_an(atk)}.[/dim]",
                               f"PC is immune ({unless}) to {m.name}'s {cond}"))
        else:
            rounds = on_hit.get("rounds")
            lasts = " until the end of your next turn" if rounds == 1 else ""
            ev, ok = actions.saving_throw(state, dice, on_hit["save"], on_hit["dc"], vs_condition=cond,
                                          why=f"against {m.name}'s {_an(atk)}",
                                          stakes=f"If it fails, you're {cond}{lasts}.")
            events += ev
            total = actions.LAST_SAVE.get("total")
            timer = ch.condition_timers.get(cond) or {}
            if not ok and on_hit.get("disease"):  # (a death dog)
                events += _sicken(state, dice, m, on_hit)
            elif not ok and cond in ch.conditions and on_hit.get("its_turn") == "end" and "its_turn_end" in timer:
                timer.update({"its_turn_end": state.encounter.round, "by": m.id})  # (bitten again: it lasts on)
                events.append(Event("combat", f"   [#e0af68]You stay {cond}, until the end of {m.name}'s next turn.[/]",
                                    f"PC stays {cond} (until the end of {m.name}'s next turn)"))
                events += _failed_by_5(state, m, on_hit, total, cond)
            elif not ok and cond not in ch.conditions and on_hit.get("worse"):  # (turning to stone: save again)
                events += actions.set_condition(state, cond, True, save=on_hit["save"], dc=on_hit["dc"], hold=False)
                if cond in ch.condition_timers:
                    ch.condition_timers[cond]["worse"] = on_hit["worse"]
                    events[-1].text += (f" [dim](Save again at the end of your next turn: fail, and you're "
                                        f"{on_hit['worse']['condition']}.)[/dim]")
            elif not ok and cond not in ch.conditions:
                again = {"save": on_hit["save"], "dc": on_hit["dc"]} if on_hit.get("repeat") else {}
                events += actions.set_condition(state, cond, True, rounds=rounds, **again)
                if cond in ch.conditions and on_hit.get("its_turn") == "end":  # (until the end of ITS next turn)
                    ch.condition_timers[cond] = {"its_turn_end": state.encounter.round, "by": m.id}
                if cond in ch.condition_timers and on_hit.get("festers"):  # (a pit fiend's poison: it burns at the
                    ch.condition_timers[cond].update(  # start of each of your turns, and nothing heals you)
                        {k: on_hit[k] for k in ("festers", "fester_text", "no_heal") if on_hit.get(k)}, by=m.id)
                    events[-1].text += (f" [dim]({on_hit['festers']} poison at the start of each of your turns"
                                        + (", and you can't regain HP" if on_hit.get("no_heal") else "")
                                        + "; save again at the end of each of your turns.)[/dim]")
                events += _failed_by_5(state, m, on_hit, total, cond)
    elif cond and on_hit.get("its_turn") and (cond not in ch.conditions or any(
            k in ch.condition_timers.get(cond, {}) for k in ("its_turn", "its_turn_end"))):
        again = cond in ch.conditions  # (hit again while poisoned: it lasts a round longer)
        if not again:
            events += actions.set_condition(state, cond, True)
        if cond in ch.conditions:
            end = on_hit["its_turn"] == "end"  # (a Ray of Sickness: until the end of the caster's next turn)
            ch.condition_timers[cond] = ({"its_turn_end": state.encounter.round, "by": m.id} if end
                                         else {"its_turn": True, "by": m.id})
            lasts = f"until the {'end' if end else 'start'} of {m.name}'s next turn"
            if again:
                events.append(Event("combat", f"   [#e0af68]You stay {cond}, now {lasts}.[/]",
                                    f"PC stays {cond}, now {lasts}"))
            else:
                events[-1].text += f" [dim]({lasts[0].upper() + lasts[1:]}.)[/dim]"
    elif cond and cond in ch.conditions and on_hit.get("minutes") and cond in ch.condition_timers:
        ch.condition_timers[cond]["until"] = state.clock + on_hit["minutes"]  # (hit again: the curse starts over)
        events.append(Event("combat", f"   [#e0af68]You stay {cond}, for another {on_hit['minutes'] // 60} hours.[/]",
                            f"PC's {cond} starts over"))
    elif cond and cond not in ch.conditions:
        events += actions.set_condition(state, cond, True, rounds=on_hit.get("rounds"), minutes=on_hit.get("minutes"))
        if on_hit.get("until_dies") and cond in ch.condition_timers:  # (an incubus's curse ends when it dies)
            ch.condition_timers[cond]["until_dies"] = True
        if on_hit.get("later") and cond in ch.condition_timers:  # (Acid Arrow: more at the end of your next turn)
            ch.condition_timers[cond]["later"] = [on_hit["later"], atk["type"]]
    if cond and on_hit.get("with") and cond in ch.conditions and on_hit["with"] not in ch.conditions:
        events += actions.set_condition(state, on_hit["with"], True)  # (a storm giant's Thunderbolt: deafened too)
        if on_hit["with"] in ch.conditions:  # (its own clock, even if the first condition had none)
            end = on_hit.get("its_turn") == "end"
            ch.condition_timers[on_hit["with"]] = ({"its_turn_end": state.encounter.round, "by": m.id} if end
                                                   else {"its_turn": True, "by": m.id}) if on_hit.get("its_turn") \
                else dict(ch.condition_timers.get(cond, {}))
    if cond and cond in ch.conditions and rules.no_reactions([cond]) and state.encounter:
        state.encounter.reaction_used = True  # (an ice devil's spear: no reactions)
    timer = ch.condition_timers.get(cond) or {}
    if on_hit.get("no_heal") and cond in ch.conditions and timer.get("its_turn") and timer.get("by") == m.id:
        timer["no_heal"] = True  # (a bearded devil's poison: no healing while it lasts)
    if cond and cond in ch.conditions and cond in ch.condition_timers:
        ch.condition_timers[cond].setdefault("by", m.id)  # (charmed by a sprite's arrow: you can't attack it)
    if on_hit.get("grapple") and not ch.grappled_by:
        ch.grappled_by = {"id": m.id, "dc": on_hit["grapple"], "name": m.name}
        events += actions.set_condition(state, "grappled", True)
        events[-1].text += f" [dim](escape DC {on_hit['grapple']}: /escape)[/dim]"
        also = on_hit.get("holds") or ("restrained" if on_hit.get("restrains") else None)
        if also:  # (a crocodile's jaws: restrained while it holds you; a roper's tentacle: poisoned)
            ch.grappled_by["also"] = also
            if also in ch.conditions:  # (already bound by a fiery chain: now it lasts as long as the grab)
                ch.condition_timers.pop(also, None)
            events += actions.set_condition(state, also, True, hold=False)
            events[-1].text += f" [dim](For as long as {m.name} holds you.)[/dim]"
        for more in on_hit.get("more", []):  # (a rug: blinded too, unless they already were)
            if more not in ch.conditions:
                ch.grappled_by.setdefault("more", []).append(more)
                events += actions.set_condition(state, more, True, hold=False)
        if on_hit.get("smother"):
            ch.grappled_by["smother"] = on_hit["smother"]
            events.append(info(f"   [#f7768e]{m.name} wraps itself round you![/] [dim](You can't see or breathe, and "
                               f"it crushes you at the start of each of your turns. Hitting it hurts you too: it "
                               f"takes half, and so do you.)[/dim]", f"{m.name} smothers the PC: blinded, restrained, "
                               "suffocating, and its damage shared with them"))
            if not state.encounter.underwater:
                state.encounter.breath = max(5, 10 * (1 + ch.mod("CON")))  # (a breath to hold)
        if on_hit.get("sticky"):  # (a mimic's glue)
            ch.grappled_by["sticky"] = True
            events[-1].text += " [dim](It's sticky: your escape checks have Disadvantage.)[/dim]"
    if on_hit.get("push") and m.range == "close" and not (ch.grappled_by and ch.grappled_by.get("id") == m.id):
        m.range = "far"
        events.append(Event("combat", f"   The blow sends you staggering back, out of {m.name}'s reach.",
                            f"{m.name} pushes the PC out of reach"))
    elif on_hit.get("pull") and m.range == "far" and (not on_hit.get("grapple") or _holding(state, m)):
        m.range = "close"
        events.append(Event("combat", f"   {m.name} drags you right up to it.", f"{m.name} pulls the PC close"))
    if on_hit.get("off_balance") and state.encounter:
        state.encounter.off_balance = True
        events.append(Event("combat", "   The blow leaves you reeling: your next attack before the end of your "
                                      "next turn has disadvantage.",
                            f"{m.name} leaves the PC reeling (their next attack before the end of their next turn "
                            "has disadvantage)"))
    if on_hit.get("marked") and state.encounter and ch.hp > 0:
        state.encounter.marked_by = m.id
        if on_hit["marked"] == "end":  # (a dragon's Guiding Bolt: until the end of its next turn, 1 if cast in its
            m.flags["mark_lasts"] = ["mark", int(state.encounter.current() is m)]  # own turn: that one doesn't count)
        events.append(Event("combat", "   It leaves you exposed: the next attack against you has advantage.",
                            f"{m.name} leaves the PC exposed (next attack on them has advantage)"))
    if charge and charge.get("then") and ch.hp > 0 and m.active:  # (an allosaurus pounces, then bites)
        follow = next((a for a in m.ready_attacks if a["name"] == charge["then"]), None)
        if follow:
            events += _monster_attack(state, dice, m, follow)
    return events


def _slot_spent_this_turn(enc) -> bool:
    """A reaction on your own turn (an opportunity attack as you back away) counts toward the 2024 rule of one
    spell slot a turn, like any other spell."""
    return enc.is_player_turn and enc.slot_spell_cast


def _shield_spell(state: GameState, m: Combatant, atk: dict, r, cover: int = 0) -> list[Event]:
    """The Shield spell: when an attack would hit, a reaction for +5 AC (until your next turn) that turns it
    into a miss. Only offered when it would work: not on a natural 20."""
    ch, enc = state.character, state.encounter
    if ("shield" not in ch.spells or enc.reaction_used or r.natural == 20 or r.total >= ch.ac + cover + 5
            or "shield spell" in ch.effects or ch.hp <= 0 or rules.cannot_act(ch.conditions) or _voiceless(ch)
            or (ch.armor and not ch.trained_for(ch.armor))):
        return []
    slot = next((lvl for lvl in range(1, 10) if ch.slots_left(lvl) > 0), None)
    if not slot or _slot_spent_this_turn(enc):
        return []
    left = ch.slots_left(slot)
    if actions.choose("🛡 Shield", f"{m.name}'s {_an(atk)} rolled {r.total}: that hits your AC {ch.ac + cover}.\n"
                      f"Cast Shield with your reaction? +5 AC until the start of your next turn (AC {ch.ac + cover + 5}), "
                      f"so this attack misses. It uses a level {slot} slot ({left} left).",
                      ["Cast Shield", "Take the hit"], default=1) != 0:
        return []
    enc.reaction_used = True
    ch.slots_used[slot - 1] += 1
    enc.slot_spell_cast = enc.slot_spell_cast or enc.is_player_turn
    ch.effects.append("shield spell")
    return [Event("info", f"   🛡 [#bb9af7]Shield![/] A barrier of force flares up: AC {ch.ac} until your next turn "
                          f"[dim](level {slot} slot)[/dim].", f"PC casts Shield (reaction, level {slot} slot): AC {ch.ac}")]


def _shield_vs_missile(state: GameState, m: Combatant, sp: dict) -> tuple[bool, list[Event]]:
    """Magic Missile at the hero: a Shield already up stops it, or they can cast Shield now (a reaction)."""
    ch, enc = state.character, state.encounter
    if "shield spell" in ch.effects:
        return True, [Event("combat", "   🛡 The darts burst harmlessly on your Shield.", "PC's Shield stops the darts")]
    brooch = next((k for k, d, _ in ch.magic_items() if d.get("missile_proof")), None)
    if brooch:
        return True, [Event("combat", f"   🛡 The darts fizzle out against your {titled(brooch)}.",
                            f"PC's {titled(brooch)} stops the darts")]
    if ("shield" not in ch.spells or enc.reaction_used or ch.hp <= 0 or rules.cannot_act(ch.conditions)
            or _voiceless(ch) or (ch.armor and not ch.trained_for(ch.armor))):
        return False, []
    slot = next((lvl for lvl in range(1, 10) if ch.slots_left(lvl) > 0), None)
    if not slot or _slot_spent_this_turn(enc):
        return False, []
    if actions.choose("🛡 Shield", f"{m.name} casts {sp['name']} at you: its darts always hit.\nCast Shield with "
                      f"your reaction? You take no damage from them, and have +5 AC until the start of your next "
                      f"turn. It uses a level {slot} slot ({ch.slots_left(slot)} left).",
                      ["Cast Shield", "Take the hit"], default=1) != 0:
        return False, []
    enc.reaction_used = True
    ch.slots_used[slot - 1] += 1
    enc.slot_spell_cast = enc.slot_spell_cast or enc.is_player_turn
    ch.effects.append("shield spell")
    return True, [Event("info", f"   🛡 [#bb9af7]Shield![/] The darts burst on a barrier of force [dim](level {slot} "
                                f"slot; AC {ch.ac} until your next turn)[/dim].",
                        f"PC casts Shield (reaction, level {slot} slot): no damage from {sp['name']}")]


def _cutting_words(state: GameState, dice: Dice, m: Combatant, atk: dict, r, ac: int) -> tuple[str, int, list[Event]]:
    """College of Lore (level 3): when an attack hits you, a reaction and a Bardic Inspiration to roll the die and
    take it off the attack roll (it may miss) or off the damage. Returns ('attack' | 'damage' | '', amount, events)."""
    ch, enc = state.character, state.encounter
    if (ch.subclass != "lore" or ch.level < 3 or enc.reaction_used or not ch.uses_left("bardic inspiration")
            or ch.hp <= 0 or rules.cannot_act(ch.conditions)):
        return "", 0, []
    die = ch.inspiration_die
    can_miss = r.natural != 20 and r.total - die < ac
    over = r.total - ac + 1  # (what the die has to roll for it to miss)
    options = ([f"Its attack roll (a {over} or more on the d{die} makes it miss)"] if can_miss else []) + [
        f"Its damage (1d{die} less)", "Save it"]
    pick = actions.choose("🗯 Cutting Words", f"{m.name}'s {_an(atk)} rolled {r.total}: that hits your AC {ac}.\n"
                          f"Use your reaction and a Bardic Inspiration ({ch.uses_left('bardic inspiration')} left) "
                          f"to heckle it? Roll a d{die} and take it off...", options, default=len(options) - 1)
    if pick >= len(options) - 1:
        return "", 0, []
    enc.reaction_used = True
    ch.spend_use("bardic inspiration")
    roll = dice.roll(f"1d{die}")
    on = "attack" if can_miss and pick == 0 else "damage"
    what = (f"its attack roll drops to {r.total - roll.total}" + (" — a miss!" if r.total - roll.total < ac else
                                                                    ", still a hit") if on == "attack"
            else f"{roll.total} off its damage")
    return on, roll.total, [Event("info", f"   🗯 [#bb9af7]Cutting Words![/] A cutting jibe throws {m.name} off · "
                                          f"{roll.detail()}: {what}.",
                                  f"PC uses Cutting Words: -{roll.total} to {m.name}'s {on} roll")]


def bardic_inspiration(state: GameState, dice: Dice, who: str | None = None) -> list[Event]:
    """Bard (level 1): a bonus action to give someone else a Bardic Inspiration die, which they add to a d20 roll
    that fails (a companion's attack; for anyone else, the GM decides). From level 5 a spell slot buys a use."""
    ch = state.character
    if ch.cls != "bard":
        return [error("Bardic Inspiration is a bard feature.")]
    q = (who or "").strip()
    if q.lower() in ("me", "myself", "self"):
        return [error("Bardic Inspiration is for someone else: a companion, or someone you're helping.")]
    comp = state.companion(q) if q else (state.companions[0] if len(state.companions) == 1 else None)
    if not comp and not q:
        names = ", ".join(c.name for c in state.companions)
        return [error("Inspire whom? " + (f"e.g. /features bardic inspiration {state.companions[0].name.lower()} "
                                          f"(your companions: {names})" if names else
                                          "Name them, e.g. /features bardic inspiration the guard. Bardic Inspiration "
                                          "is for someone else, like a companion."))]
    if comp and comp.inspired:
        return [error(f"{comp.name} already has a Bardic Inspiration die.")]
    if comp and comp.down:
        return [error(f"{comp.name} is down: heal them first.")]
    events: list[Event] = []
    slot = None
    if not ch.uses_left("bardic inspiration"):
        slot = next((lvl for lvl in range(1, 10) if ch.slots_left(lvl)), None) if ch.level >= 5 else None
        if not slot:
            return [error("No Bardic Inspiration left. A long rest brings it back"
                          + (" (a short rest too)." if ch.level >= 5 else "."))]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    if slot:  # Font of Inspiration
        ch.slots_used[slot - 1] += 1
        events.append(info(f"🎵 Font of Inspiration: a level {slot} spell slot becomes a Bardic Inspiration.",
                           f"PC spends a level {slot} slot on Bardic Inspiration"))
    else:
        ch.spend_use("bardic inspiration")
    die = ch.inspiration_die
    name = comp.name if comp else q
    if comp:
        comp.inspired = die
    left = ch.uses_left("bardic inspiration")
    events.append(info(f"🎵 [b #bb9af7]Bardic Inspiration![/] {titled(name)} gains a d{die}: when they fail a roll, "
                       f"they roll it and add it. [dim]({left} left)[/dim]",
                       f"PC gives {name} a Bardic Inspiration d{die}: within the next hour, when they fail a D20 Test "
                       f"(an attack, check or save), they add 1d{die}" + (" (the app adds it to their attacks)"
                                                                          if comp else
                                                                          ": you roll it for them when they fail")))
    return events


def _hellish_rebuke(state: GameState, dice: Dice, m: Combatant, taken: int) -> list[Event]:
    """Hellish Rebuke: when a creature damages you, a reaction to wreathe it in flames (DEX save, 2d10 fire)."""
    ch, enc = state.character, state.encounter
    key = "hellish rebuke"
    if (key not in ch.spells or enc.reaction_used or taken <= 0 or ch.hp <= 0 or not m.active
            or rules.cannot_act(ch.conditions) or _voiceless(ch) or (ch.armor and not ch.trained_for(ch.armor))):
        return []
    free = key in ch.species_spells and ch.uses_left(f"{key} (free)")
    slot = 0 if free else next((lvl for lvl in range(1, 10) if ch.slots_left(lvl) > 0), None)
    if slot is None or (slot and _slot_spent_this_turn(enc)):
        return []
    cost = "free once per long rest" if free else f"uses a level {slot} slot ({ch.slots_left(slot)} left)"
    if actions.choose("🔥 Hellish Rebuke", f"{m.name} hurt you for {taken}. Use your reaction to wreathe it in "
                      f"flames? It makes a DEX save: 2d10 fire, half if it saves. ({cost})",
                      ["Cast Hellish Rebuke", "Save it"], default=1) != 0:
        return []
    enc.reaction_used = True
    if free:
        ch.spend_use(f"{key} (free)")
    else:
        ch.slots_used[slot - 1] += 1
        enc.slot_spell_cast = enc.slot_spell_cast or enc.is_player_turn
    sp = S.SPELLS[key]
    dc = ch.species_spell_stats()[0] if key in ch.species_spells else ch.spell_dc
    dmg = dice.roll(_hurt(state, _scaled(sp, ch.level, max(0, slot - 1))))
    ev, ok = _monster_save(dice, m, "DEX", dc, cover=True, magic=True)
    return [Event("info", f"   🔥 [#bb9af7]Hellish Rebuke![/] Flames engulf {m.name}.", f"PC casts Hellish Rebuke "
                                                                                       f"at {m.name}"),
            ev, Event("roll", f"   🎲 Fire · {dmg.detail()}" + (" (halved)" if ok else ""))] + \
        damage_monster(state, dice, m, {"fire": _saved_damage(m, "DEX", ok, dmg.total)})


def _storms_thunder(state: GameState, dice: Dice, m: Combatant, taken: int) -> list[Event]:
    """Goliath (Storm Giant): when a creature damages you, a reaction to blast it with thunder."""
    ch, enc = state.character, state.encounter
    if (ch.species != "goliath" or ch.lineage != "storm" or enc.reaction_used or taken <= 0 or ch.hp <= 0
            or not m.active or not ch.uses_left("giant ancestry")):
        return []
    left = ch.uses_left("giant ancestry")
    if actions.choose("⚡ Storm's Thunder", f"{m.name} hurt you for {taken}. Use your reaction to blast it with "
                      f"1d8 thunder damage? You have {left} use{'s' if left > 1 else ''} left until a long rest.",
                      ["Use Storm's Thunder", "Save it"]) != 0:
        return []
    ch.spend_use("giant ancestry")
    enc.reaction_used = True
    r = dice.roll(_hurt(state, "1d8"))
    return [Event("roll", f"   ⚡ Storm's Thunder → {m.name} · {r.detail()} thunder", "PC uses Storm's Thunder")] + \
        damage_monster(state, dice, m, {"thunder": r.total})


def _hills_tumble(state: GameState, t: Combatant) -> list[Event]:
    """Goliath (Hill Giant): after your attack damages a Large or smaller creature, knock it prone."""
    ch = state.character
    if (ch.species != "goliath" or ch.lineage != "hill" or not t.active or "prone" in t.conditions
            or t.size in ("huge", "gargantuan") or not ch.uses_left("giant ancestry")):
        return []
    left = ch.uses_left("giant ancestry")
    if actions.choose("⛰ Hill's Tumble", f"You hurt {t.name}. Use Hill's Tumble to knock it prone? Melee attacks "
                      "against a prone creature have advantage, ranged ones disadvantage. "
                      f"You have {left} use{'s' if left > 1 else ''} left until a long rest.",
                      ["Knock it prone", "Save it"]) != 0:
        return []
    ch.spend_use("giant ancestry")
    _add_condition(t, "prone")
    return [Event("combat", f"   ⛰ Hill's Tumble: [#e0af68]{t.name} is knocked prone.[/]", f"{t.name} is prone")]


def large_form(state: GameState, end: bool = False) -> list[Event]:
    """Goliath (level 5): a bonus action to grow Large for 10 minutes, once per long rest: Advantage on Strength
    checks and +10 feet speed. Ending it early takes no action."""
    ch = state.character
    if end:
        if "large form" not in ch.effects:
            return [error("You aren't in your Large Form.")]
        ch.effects.remove("large form")
        ch.effect_until.pop("large form", None)
        return [info("You shrink back to your usual size.", "PC ends Large Form (back to Medium)")]
    if not ch.species_data.get("giant_ancestry"):
        return [error("Large Form is a goliath's power.")]
    if ch.resource_max("large form") == 0:
        return [error("Large Form comes at level 5.")]
    if "large form" in ch.effects:
        return [error("You're already in your Large Form.")]
    if ch.form:
        return [error("You can't use Large Form while in another shape.")]
    if not ch.uses_left("large form"):
        return [error("You've used your Large Form. It comes back after a long rest.")]
    if state.encounter:
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
    ch.spend_use("large form")
    ch.effects.append("large form")
    ch.effect_until["large form"] = state.clock + 10
    return [info(f"⛰ [b]Large Form![/b] You grow to the size of a giant's child, towering over everyone. For 10 "
                 f"minutes: Advantage on Strength checks, speed {ch.speed} feet, and grabs or shoves meant for "
                 "smaller creatures don't work on you. (/features large form end changes you back.)",
                 f"PC grows Large (Large Form, 10 minutes): Advantage on STR checks, speed {ch.speed} ft")]


def cloud_jaunt(state: GameState, dice: Dice, where: str | None = None) -> list[Event]:
    """Goliath (Cloud Giant): a bonus action to teleport up to 30 feet. Teleporting doesn't provoke
    opportunity attacks. 'away' takes you out of everyone's reach; an enemy's name puts you next to it."""
    enc, ch = state.encounter, state.character
    if ch.species != "goliath" or ch.lineage != "cloud":
        return [error("Cloud's Jaunt is a power of goliaths with Cloud Giant ancestry.")]
    if not ch.uses_left("giant ancestry"):
        return [error("No Giant Ancestry uses left. They come back after a long rest.")]
    if not enc:
        ch.spend_use("giant ancestry")
        return [info("☁ Cloud's Jaunt: you vanish in a wisp of mist and reappear up to 30 feet away.",
                     "PC teleports up to 30 ft (Cloud's Jaunt)")]
    q = (where or "away").lower().strip()
    away = q in ("away", "far", "back", "out")
    t = None
    if away:
        if not enc.close_enemies():
            return [error("No enemies are within reach, so there's nothing to get away from.")]
    else:
        t = _target(state, q, hostile=False)
        if isinstance(t, Event):
            return [t]
        if t.range == "close":
            return [error(f"{t.name} is already within reach.")]
        if t.aloft and not hero_flies(ch):
            return [error(f"{t.name} is up in the air: you'd appear beside it and fall.")]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    ch.spend_use("giant ancestry")
    for e in enc.close_enemies():
        e.range = "far"
        if "grappled" in e.conditions:
            _clear_condition(e, "grappled")
    events = actions.release_grapple(state) if ch.grappled_by else []
    if t:
        t.range, t.cover = "close", ""  # (round any cover)
        enc.last_target = t.id
        return events + [info(f"☁ Cloud's Jaunt: you vanish in a wisp of mist and reappear right beside {t.name}.",
                              f"PC teleports next to {t.name} (Cloud's Jaunt)")]
    return events + [info("☁ Cloud's Jaunt: you vanish in a wisp of mist and reappear 30 feet away, out of reach. "
                          "Teleporting doesn't give anyone a free attack.", "PC teleports out of reach (Cloud's Jaunt)")]


def _stone_endurance(state: GameState, dice: Dice, dealt: list[tuple[int, str]], who: str = "The hit") -> list[Event]:
    """Goliath (Stone Giant): a reaction to shrug off a hit. The player decides when it's worth it."""
    ch, enc = state.character, state.encounter
    total = sum(a for a, _ in dealt)
    if (ch.species != "goliath" or ch.lineage != "stone" or enc.reaction_used or total < 5
            or not ch.uses_left("giant ancestry")):
        return []
    big = total >= 10 or total >= ch.hp
    left = ch.uses_left("giant ancestry")
    if actions.choose("🗿 Stone's Endurance",
                      f"{who} hits you for {total} damage (you have {ch.hp} HP"
                      + (", so this would drop you" if total >= ch.hp else "") + f"). Use your reaction to reduce it "
                      f"by 1d12{signed(ch.mod('CON'))}? You have {left} use{'s' if left > 1 else ''} left until a "
                      "long rest.", ["Use Stone's Endurance", "Take the hit"], default=0 if big else 1) != 0:
        return []
    ch.spend_use("giant ancestry")
    enc.reaction_used = True
    r = dice.roll(f"1d12{signed(ch.mod('CON'))}")
    cut = max(0, r.total)
    for i, (a, kind) in enumerate(dealt):
        take = min(a, cut)
        dealt[i] = (a - take, kind)
        cut -= take
    return [Event("roll", f"   🗿 Stone's Endurance · {r.detail()} less damage", "PC used Stone's Endurance")]


def _use_special(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    actions.AGAINST_SPELL[0] = bool(sp.get("spell"))
    actions.ENCHANTMENT[0] = _enchantment_at_one(sp)
    actions.SAVE_SOURCE[0] = m.kind
    try:
        soaked = WI.absorb(state, dice, m, sp)  # (a Rod of Absorption)
        if soaked:
            return soaked
        return _special_move(state, dice, m, sp)
    finally:
        actions.AGAINST_SPELL[0] = actions.TURNED[0] = actions.FAILED_SPELL[0] = actions.ENCHANTMENT[0] = False
        actions.SAVE_SOURCE[0] = ""


def _special_move(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    sp["ready"] = False
    events = [Event("combat", f"[#f7768e]{m.name} uses {sp['name']}![/]", f"{m.name} uses {sp['name']}")]
    if sp.get("damage"):
        return events + _breath(state, dice, m, sp)
    save_events, ok = actions.saving_throw(state, dice, sp["save"], sp["dc"], vs_condition=sp.get("condition"),
                                           cover=player_cover(state, m))
    events += save_events
    if not ok and sp.get("condition"):
        ch = state.character
        events += actions.set_condition(state, sp["condition"], True, hold=not sp.get("web"))
        if sp.get("web"):
            ch.grappled_by = {"web": sp["web"]["hp"], "ac": sp["web"]["ac"], "name": "the web",
                              "vulnerable": sp["web"].get("vulnerable", []), "immune": sp["web"].get("immune", [])}
            events[-1].text += " [dim](Stuck in a web: /escape attacks the web, AC 10, 5 HP.)[/dim]"
    return events


def _area_feet(sp: dict) -> int:
    """How far an area ability reaches ("15-foot cone": 15), or 0."""
    found = re.match(r"(\d+)-foot", sp.get("area", ""))
    return int(found.group(1)) if found else 0


def _breath(state: GameState, dice: Dice, m: Combatant, sp: dict) -> list[Event]:
    """A breath weapon (or any area blast): the hero saves for half damage. Evasion (a level 7+ rogue or monk, on
    a DEX save): none on a success, half on a failure."""
    ch = state.character
    parts = [(dice.roll(sp["damage"]), sp["type"])] + [(dice.roll(d), t) for d, t in sp.get("extra", [])]
    kind = " and ".join(t for _, t in parts)  # (a Flame Strike: fire and radiant)
    total = sum(r.total for r, _ in parts)
    area = f" ({sp['area']})" if sp.get("area") else ""
    events = [Event("roll", f"   💥 {sp['name']}{area}: " + " + ".join(f"{r.detail()} {t}" for r, t in parts),
                    f"{sp['name']}: " + " + ".join(f"{r.total} {t}" for r, t in parts))]
    fear = next((c for c in (sp.get("condition"), sp.get("with")) if c in ("charmed", "frightened")),
                sp.get("condition"))  # (a halfling's Brave against a tarrasque's Bellow)
    scales = (m.kind in M.MONSTERS and M.MONSTERS[m.kind].get("type") == "dragon" and "breath" in sp["name"].lower()
              and any(d.get("dragon_breath") for _, d, _ in ch.magic_items()))  # (Dragon Scale Mail)
    save_events, ok = actions.saving_throw(
        state, dice, sp["save"], sp["dc"], adv=1 if scales else 0, vs_condition=fear,
        why=f"against {m.name}'s {sp['name']}" + (" (Advantage: your dragon scale mail)" if scales else ""),
        stakes=f"{total} {kind} damage, half if you succeed." if sp.get("half") else f"{total} {kind} damage if you "
                                                                                  "fail.",
        cover=player_cover(state, m) if sp["save"] == "DEX" else "")
    events += save_events
    evasion = (sp["save"] == "DEX" and ch.cls in ("rogue", "monk") and ch.level >= 7
               and not rules.cannot_act(ch.conditions))

    def cut(n: int) -> int:
        if ok:
            return 0 if evasion else (n // 2 if sp.get("half") else 0)
        return n // 2 if evasion else n
    taken = [(cut(r.total), t) for r, t in parts]
    taken[0] = (taken[0][0] + cut(total) - sum(n for n, _ in taken), taken[0][1])  # (half the whole: 7 + 7 → 7)
    amount = sum(n for n, _ in taken)
    if evasion:
        events.append(info("   🌀 Evasion: you twist out of the worst of it.", "PC used Evasion"))
    why = " (half, for the save)" if amount and amount < total else ""
    events.append(Event("combat", f"   You take {amount} {kind} damage{why}." if amount else "   You take no damage.",
                        f"PC takes {amount} {kind} damage from {sp['name']}"))
    if amount:
        events += actions.damage_player(state, dice, [(n, "steam" if sp.get("steam") else t) for n, t in taken if n])
    if not ok and sp.get("push") and m.range == "close" and not ch.grappled_by and ch.hp > 0:
        m.range = "far"
        events.append(Event("combat", f"   The blast hurls you back, out of {m.name}'s reach.",
                            f"{m.name}'s {sp['name']} pushes the PC out of reach"))
    for c in [sp.get("condition"), sp.get("with")] if not ok else []:  # (a tarrasque's Thunderous Bellow: deafened
        if c and c not in ch.conditions and ch.hp > 0 and not ch.death.dead:  # and frightened, to the end of your
            events += actions.set_condition(state, c, True, rounds=sp.get("rounds"), hold=False)  # next turn)
            if c in ch.condition_timers:
                ch.condition_timers[c]["by"] = m.id  # (frightened of it: you can't come closer)
    if sp.get("area"):  # (a dragon's breath, a Fireball: allies standing with the hero are caught too)
        events += _area_allies(state, dice, m, sp, parts)
    return events


def _area_allies(state: GameState, dice: Dice, m: Combatant, sp: dict, parts: list) -> list[Event]:
    """A monster's area blast reaches the hero's allies (they stand together): each saves, for half or none."""
    enc = state.encounter
    events: list[Event] = []
    ch = state.character
    aura = actions.AGAINST_SPELL[0] and any(  # (a Holy Avenger held near them: Advantage against spells)
        k == "holy avenger" and ch.weapon and I.find(ch.weapon) and I.find(ch.weapon)[0] == k
        for k, _, _ in ch.magic_items())
    for a in [x for x in enc.active_allies() if x is not m] if enc else []:
        ev, ok = _monster_save(dice, a, sp["save"], sp["dc"], adv=int(aura and a.range == "close"))
        events.append(ev)
        for r, kind in parts:
            n = (r.total // 2 if sp.get("half") else 0) if ok else r.total
            if n and a.active:
                events += damage_ally(state, dice, a, n, "fire" if sp.get("steam") else kind)
        for c in [sp.get("condition"), sp.get("with")] if not ok else []:
            if c and a.active and _add_condition(a, c, sp.get("rounds")):
                events.append(Event("combat", f"   [#e0af68]{a.name} is {c}.[/]", f"{a.name} {c} ({sp['name']})"))
    return events


def end_monster_concentration(state: GameState, m: Combatant, why: str = "") -> list[Event]:
    """It stops keeping its spell going (it lost focus, died or cast another): what the spell did to the hero
    ends, and an Invisibility it cast on itself."""
    ch = state.character
    spell, m.concentrating = m.concentrating, ""
    if not spell:
        return []
    events = [Event("combat", f"[#9ece6a]{m.name}'s {spell} ends{why}.[/]", f"{m.name}'s {spell} ends{why}")] \
        if why else []
    for c, t in list(ch.condition_timers.items()):
        if t.get("concentration") and t.get("by") == m.id and c in ch.conditions:
            events += actions.set_condition(state, c, False)
    if spell.lower() == "invisibility" or any(s["name"] == spell and s.get("invisible") for s in m.specials):
        _clear_condition(m, "invisible")  # (a will-o'-wisp's Vanish too)
    return events


def _tick(m: Combatant, state: GameState | None = None, dice: Dice | None = None) -> list[Event]:
    """The end of a creature's turn: Spirit Guardians, repeat saves (Hold Person...), then timed conditions."""
    events = []
    if "mark_lasts" in m.flags:  # (its Guiding Bolt's Advantage: gone at the end of its next turn)
        if m.flags["mark_lasts"][1]:
            m.flags["mark_lasts"][1] = 0
        else:
            del m.flags["mark_lasts"]
            if state and state.encounter and state.encounter.marked_by == m.id:
                state.encounter.marked_by = ""
    if state and state.encounter:  # (poisoned by its Ray of Sickness until the end of its next turn)
        ch = state.character
        for c, t in list(ch.condition_timers.items()):
            if t.get("by") == m.id and t.get("its_turn_end") is not None and t["its_turn_end"] < state.encounter.round:
                events += actions.set_condition(state, c, False)
    if (state and dice and m.active and "fire aura" in m.traits and m.range == "close" and not m.ally
            and not (m.kind == "azer" and rules.cannot_act(m.conditions))  # (only an azer's goes out when it can't
            and not state.character.death.dead  # act; a fire elemental's or salamander's always burns)
            and not _out_of_reach(state)):  # (inside a remorhaz or behir: total cover; banished)
        stats = M.MONSTERS.get(m.kind, {})
        r = dice.roll(stats.get("aura_dice", "1d10"))  # (a salamander's: 2d6)
        aura = stats.get("aura_name", "Fire Aura")  # (a remorhaz's Heat Aura)
        events += [Event("roll", f"🔥 {m.name}'s {aura} scorches you · {r.detail()} fire",
                         f"{m.name}'s {aura}: {r.total} fire to the PC")] + actions.damage_player(
            state, dice, r.total, "fire")
        if stats.get("aura_burns"):  # (a fire elemental sets you alight)
            events += _ignite(state)
    if state and dice and m.active and "mucus cloud" in m.traits:
        events += _mucus_cloud(state, dice, m)
    if state and dice and m.active:
        events += _spirit_guardians(state, dice, m) + _hero_zone(state, dice, m, "end")
    if state and dice and m.active and m.flags.pop("drowsy", None) and "entranced" in m.flags:  # (Sleep)
        ev, ok = _monster_save(dice, m, "WIS", state.character.spell_dc, magic=True)
        events.append(ev)
        if ok:
            m.flags.pop("entranced")
            _clear_condition(m, "incapacitated")
            events.append(Event("combat", f"[#e0af68]{m.name} fights off the drowsiness.[/]",
                                f"{m.name} shakes off Sleep"))
        elif _add_condition(m, "unconscious"):
            events.append(Event("combat", f"[#e0af68]{m.name} falls fast asleep: Unconscious until it takes "
                                          "damage or your spell ends.[/]", f"{m.name} is unconscious (Sleep)"))
    if state and dice and m.active and "acid_later" in m.flags:  # (Acid Arrow, Vitriolic Sphere)
        r = dice.roll(_hurt(state, m.flags.pop("acid_later")[1]))
        events.append(Event("roll", f"🧪 The acid burns {m.name} again · {r.detail()}", f"{m.name} burns (acid)"))
        events += damage_monster(state, dice, m, {"acid": r.total})
    if state and dice and m.active:
        if "stoning" in m.flags and "restrained" in m.conditions:
            events += _stone_save(state, dice, m)
        if "sick_tally" in m.flags and "poisoned" in m.conditions:
            events += _contagion_save(state, dice, m)
        for cond, (ab, dc, spell) in list(m.save_ends.items()):
            if not m.active or (cond not in m.conditions and cond not in m.flags):
                m.save_ends.pop(cond, None)
                continue
            sp = S.SPELLS.get(spell, {})
            if sp.get("study"):  # (Phantasmal Force: it studies the phantasm, an INT check)
                r = dice.roll(f"1d20{signed(m.mods.get('INT', 0))}")
                ok = r.total >= dc
                events.append(Event("roll", f"   {m.name} studies the phantasm · INT check {r.detail()} vs DC {dc} · "
                                            f"{'[dim]sees through it[/dim]' if ok else '[b #9ece6a]fooled[/]'}",
                                    f"{m.name} {'sees through' if ok else 'is fooled by'} the phantasm"))
            else:
                ev, ok = _monster_save(dice, m, ab, dc, magic=spell in S.SPELLS)
                events.append(ev)
            if not ok and sp.get("fail_damage") and state.character.concentration == spell:  # (Phantasmal Killer)
                ch = state.character
                expr = sp["fail_damage"] if isinstance(sp["fail_damage"], str) else (  # (Weird: 5d10)
                    _scaled(sp, ch.level, max(0, ch.concentration_slot - sp["level"])))
                r = dice.roll(_hurt(state, expr))
                events.append(Event("roll", f"   🎲 {titled(spell)}: {sp['type'].title()} · {r.detail()}"))
                events += damage_monster(state, dice, m, {sp["type"]: r.total})
            if ok and sp.get("ends_on_save") and state.character.concentration == spell:
                del m.save_ends[cond]
                m.flags.pop(cond, None)
                events += actions.drop_concentration(state)
                continue
            if ok:
                del m.save_ends[cond]
                _clear_condition(m, cond)
                m.flags.pop(cond, None)
                events.append(Event("combat", f"[#e0af68]{m.name} shakes off your {titled(spell)}: no longer "
                                              f"{cond}.[/]", f"{m.name} no longer {cond}"))
    for cond in list(m.timers):
        m.timers[cond] -= 1
        if m.timers[cond] <= 0:
            _clear_condition(m, cond)
            events.append(Event("combat", f"[dim]{m.name} is no longer {cond}.[/dim]", f"{m.name} no longer {cond}"))
    return events


def _mucus_cloud(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """The end of an aboleth's turn underwater: a CON save, or the hero beside it is cursed (slimy: they breathe
    water, and can't regain HP out of it)."""
    ch = state.character
    if (not state.encounter.underwater or m.range != "close" or m.ally or "slimy" in ch.conditions
            or ch.hp <= 0 or ch.death.dead):
        return []
    dc = M.MONSTERS.get(m.kind, {}).get("mucus_dc", 14)
    events = [Event("combat", f"[#f7768e]{m.name}'s mucus clouds the water around you.[/]",
                    f"{m.name}'s Mucus Cloud (a CON save)")]
    ev, ok = actions.saving_throw(state, dice, "CON", dc, why=f"against {m.name}'s Mucus Cloud",
                                  stakes="If it fails, you're cursed: your skin turns slimy, and you can't regain "
                                         "HP out of water.")
    events += ev
    if not ok:
        events += actions.set_condition(state, "slimy", True, hold=False)
    return events


def spell_conditions(key: str) -> list[str]:
    """The conditions one of the hero's spells puts on a creature (Sleep: incapacitated, then unconscious)."""
    sp = S.SPELLS.get(key, {})
    return sp.get("wake_conditions") or [c for c in (sp.get("condition"), sp.get("also"), sp.get("worse")) if c]


def _add_condition(m: Combatant, cond: str, rounds: int | None = None) -> bool:
    if cond in m.condition_immune:
        return False
    if cond not in m.conditions:
        m.conditions.append(cond)
    if rounds:
        m.timers[cond] = rounds
    return True


def _clear_condition(m: Combatant, cond: str) -> None:
    if cond in m.conditions:
        m.conditions.remove(cond)
    m.timers.pop(cond, None)


def _opportunity_attack(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """An enemy's reaction when the player leaves its reach. A hydra's Reactive Heads: one more opportunity attack
    for each head beyond one."""
    snaps = m.flags.get("snaps", ["snaps", 0])[1]
    spare = m.reaction_used and "multiple heads" in m.traits and snaps < m.multiattack - 1
    if not m.active or (m.reaction_used and not spare) or rules.cannot_act(m.conditions) or not m.melee_attack:
        return []
    if spare:
        m.flags["snaps"] = ["snaps", snaps + 1]
    ridden = backup.body(state) if state.acting == "partner" else None
    if backup.backing(state.character) and not ridden:  # (out of reach: nothing to swing at)
        return []
    m.reaction_used = True
    if ridden:  # (the partner's machine pulls away: the swing hits it)
        atk, _ = _choose_attack(state, m, True)
        return [Event("combat", f"[#e0af68]⚡ {m.name} strikes as {ridden.name} pulls away (opportunity attack)![/]",
                      f"{m.name} makes an opportunity attack on {ridden.name}")] + _monster_attack_ally(
            state, dice, m, atk or m.melee_attack, 0, ridden)
    warded, ev = _sanctuary_holds(state, dice, m)
    if warded:
        return ev
    atk, _ = _choose_attack(state, m, True)
    return ev + ([Event("combat", f"[#e0af68]⚡ {m.name} strikes as you pull away (opportunity attack)![/]",
                   f"{m.name} makes an opportunity attack")]
            + _monster_attack(state, dice, m, atk or m.melee_attack,
                              -1 if "boots of speed" in state.character.potions else 0))


# ── Damage to monsters ──────────────────────────────────────────────────────

def damage_monster(state: GameState, dice: Dice, m: Combatant, parts: dict[str, int] | int,
                   dtype: str | None = None, crit: bool = False, melee: bool = False) -> list[Event]:
    """Apply damage of one or more types to a monster, with immunity, resistance and vulnerability. melee: the
    hero's own melee hit, which knocks the monster out instead of killing it if they're fighting to spare."""
    if isinstance(parts, int):
        parts = {dtype or "bludgeoning": parts}
    notes, total = [], 0
    for kind, amount in parts.items():
        amount = max(0, amount)
        if kind in m.immune:
            amount = 0
            notes.append(f"immune to {kind}")
        elif kind in m.resist:
            amount //= 2
            notes.append(f"resists {kind}")
        elif kind in m.vulnerable:
            amount *= 2
            notes.append(f"vulnerable to {kind}: double")
        total += amount
    enc = state.encounter
    if (parts.get("piercing") and "blessed bane" in m.traits and enc and enc.is_player_turn
            and ("bless" in state.character.effects or "bless" in state.character.potions)):  # (a rakshasa:
        # piercing from someone under Bless)
        total += parts["piercing"] // (2 if "piercing" in m.resist else 1)
        notes.append("Bless: piercing hurts it double")
    if parts.get("fire") and enc and enc.underwater and "fire" not in m.immune + m.resist:  # (water dampens it)
        cut = parts["fire"] - parts["fire"] // 2
        total -= cut * (2 if "fire" in m.vulnerable else 1)
        notes.append("fire halved underwater")
    if parts.get("cold") and "freeze" in m.traits:  # (a water elemental slows as it freezes)
        m.flags["frozen"] = ["frozen", 0]
        notes.append("it starts to freeze: 20 feet slower")
    if parts.get("fire") and "aversion to fire" in m.traits and "fire" not in m.immune:
        m.flags["averse"] = ["averse", 0]  # (Disadvantage on its attacks until the end of its next turn)
        notes.append("it shrinks from the fire: Disadvantage on its attacks")
    drinks = next((k for k in ("lightning", "acid", "fire") if f"{k} absorption" in m.traits), "")
    soaked = parts.get(drinks, 0) if drinks else 0  # (a flesh golem's lightning, a clay golem's acid, an iron
    # golem's fire)
    if soaked:
        notes.append(f"it drinks in the {drinks}: +{soaked} HP")
    if "fire" in parts and "oiled" in m.flags:
        del m.flags["oiled"]
        if drinks == "fire":  # (an iron golem drinks the burning oil too)
            soaked += 5
            notes.append("the oil ignites: +5 fire, which it drinks in")
        elif "fire" not in m.immune:
            total += 5
            notes.append("the oil ignites: +5 fire")
    if total and "turned" in m.flags:
        del m.flags["turned"]
        for c in ("frightened", "incapacitated"):
            _clear_condition(m, c)
    if total and enc and enc.is_player_turn and state.character.choices.get("time stop"):
        notes.append("time starts again")
        state.character.choices.pop("time stop")
    if total and enc and not m.ally:  # (Calm Emotions: it, or one of its allies, gets hurt)
        calm = [e for e in enc.enemies() if e.flags.pop("calmed", None)]
        if calm:
            notes.append(f"{', '.join(e.name for e in calm)} {'is' if len(calm) == 1 else 'are'} roused to fight "
                         "again")
    if total and m.flags.pop("ruled", None):  # (harmed by you or your allies, the rod's charm breaks)
        _clear_condition(m, "charmed")
        notes.append("the rod's charm on it breaks")
    if total and "entranced" in m.flags:  # (Sleep, Hypnotic Pattern: any damage snaps it out)
        src = m.flags.pop("entranced")[1]
        m.flags.pop("drowsy", None)
        for c in spell_conditions(src):
            _clear_condition(m, c)
            m.flags.pop(f"cond:{c}", None)
        notes.append(f"it snaps out of your {titled(src)}")
    shared = 0
    if "damage transfer" in m.traits and total and (_holding(state, m) or "attached" in m.flags):  # (a rug of
        total = shared = total // 2  # smothering, a cloaker: half, and the one it wraps takes the same)
        notes.append("halved: it's wrapped round you")
    if enc and enc.swallowed_by == m.id and enc.is_player_turn and total:  # (a behir: 30 from inside in a turn,
        gut = m.flags.setdefault("gutted", ["turn", 0])  # and it may throw you up)
        gut[1] += total
    if "loathsome limbs" in m.traits and parts.get("slashing") and "slashing" not in m.immune:
        cut = m.flags.setdefault("slashed", ["turn", 0])  # (a troll: 15 slashing in a turn costs it a limb)
        cut[1] += parts["slashing"] // (2 if "slashing" in m.resist else 1)
    was_bloodied = m.bloodied
    soak = min(m.temp_hp, total)
    if soak:  # (temporary HP go first)
        m.temp_hp -= soak
        notes.append(f"{soak} taken off its temporary HP")
    m.hp = max(0, m.hp - total + soak)
    turned = []  # (Polymorph: its beast's temporary HP gone, it's itself again, and the spell ends)
    if soak and not m.temp_hp and m.flags.get("polymorphed") == ["spell", "polymorph"] and m.true_form:
        beast = m.true_form.get("form", "beast")
        revert_form(m)
        turned.append(Event("combat", f"   [#e0af68]{m.name}'s {beast} body gives out: it's itself again![/]",
                            f"{m.name} is no longer polymorphed (its beast form's HP ran out)"))
        if state.character.concentration == "polymorph":
            turned += actions.drop_concentration(state)
    heads = _behead(m, total, parts) if "multiple heads" in m.traits and m.hp else []
    if soaked and (m.hp or total < m.hp_max):  # (a flesh golem, a shambling mound: lightning heals it)
        m.hp = min(m.hp_max, m.hp + soaked)
    kinds = "/".join(k for k in parts if parts[k]) or "no"
    note = f" ({'; '.join(notes)})" if notes else ""
    events = [Event("roll", f"   💥 [b]{total}[/b] {kinds} damage to {m.name}{note}", f"{m.name} takes {total} {kinds}{note}")]
    if shared:
        events.append(Event("combat", f"   You take as much, wrapped up in {m.name}.",
                            f"PC takes {shared} too ({m.name}'s damage transfer)"))
        events += actions.damage_player(state, dice, shared, next((k for k in parts if parts[k]), "bludgeoning"))
    events += heads + turned
    if ("split" in m.traits and m.hp >= 10 and m.size in ("large", "medium") and not m.reaction_used and enc
            and not rules.cannot_act(m.conditions)
            and ((m.bloodied and not was_bloodied) or "lightning" in parts or "slashing" in parts)):
        events += _split(state, m)  # (an ochre jelly)
    if m.hp == 0 and total and "undead fortitude" in m.traits and "radiant" not in parts and not crit:
        ev, ok = _monster_save(dice, m, "CON", 5 + total)
        events.append(ev)
        if ok:
            m.hp = 1
            events.append(Event("combat", f"[#e0af68]{m.name} refuses to stay down (Undead Fortitude)![/]",
                                f"{m.name} drops to 1 HP instead (Undead Fortitude)"))
    events += _focus_check(state)
    if m.hp and total and enc and enc.underwater:  # (a giant octopus squirts ink and jets away)
        ink = _reaction_magic(m, "ink")
        if ink and ink["ink"] == "hurt":
            events += _ink(state, m, ink)
    if m.hp and total and m.concentrating:  # (a caster keeping a spell going: a CON save to hold on to it)
        dc = min(30, max(10, total // 2))  # (no Legendary Resistance spent on this: it's saved for worse)
        ev, ok = _roll_monster_save(dice, m, "CON", dc, False, 0, False)
        events.append(Event("roll", ev.text.replace("save ·", f"save to keep its {m.concentrating} going ·"), ev.gm))
        if not ok:
            events += end_monster_concentration(state, m, " (it loses its focus)")
    if m.regen and "regrows" in m.traits and any(parts.get(k) for k in ("acid", "fire")):
        m.flags["no_regen"] = ["until", 0]  # (acid or fire: a troll can't regenerate on its next turn)
    if m.hp == 0 and "regrows" in m.traits and "no_regen" not in m.flags and not (melee and enc and enc.spare):
        if "unconscious" not in m.conditions:  # (a troll at 0 HP isn't dead yet: it regrows on its turn)
            _add_condition(m, "unconscious")
            events.append(Event("combat", f"[b #e0af68]{m.name} collapses, but its flesh is already knitting back "
                                          "together![/] [dim](It gets up on its turn unless acid or fire stops it "
                                          "regenerating: burn it now to finish it.)[/dim]",
                                f"{m.name} is at 0 HP but not dead: it regenerates on its turn unless it takes "
                                "acid or fire damage first"))
        return events
    if m.hp == 0:
        ch = state.character
        enc = state.encounter
        spared = melee and enc and enc.spare and not m.ally  # 2024: a melee blow can knock out instead of kill
        dueled = bool(enc and enc.duel and not m.ally)  # (nobody dies in a duel)
        m.status = "knocked out" if spared or dueled else "dead"
        events.append(Event("combat", f"[b #9ece6a]💫 {m.name} {'crashes' if hacking.PROGRAM in m.traits else 'drops'}: "
                                      "out of the duel![/]", f"{m.name} is out of the duel (not killed)") if dueled else
                      Event("combat", f"[b #9ece6a]💤 {m.name} drops, out cold (alive)![/]", f"{m.name} is knocked out, "
                                      "not killed") if spared else
                      Event("combat", f"[b #9ece6a]☠ {m.name} falls![/]", f"{m.name} is defeated"))
        if "misty escape" in m.traits and not spared:  # (a vampire: not destroyed, it flees as mist)
            events.append(Event("combat", "   [#e0af68]…but it turns to mist and drifts away, out of the fight.[/] "
                                          "[dim](It isn't destroyed: it's making for its resting place, where it "
                                          "must get to within 2 hours.)[/dim]",
                                f"{m.name} uses Misty Escape: out of the fight as mist, not destroyed; it must reach "
                                "its resting place within 2 hours (the GM can play out hunting it, sunlight or "
                                "running water)"))
        if (ch.subclass == "fiend" and ch.level >= 3 and ch.hp > 0 and not m.ally and enc
                and (enc.is_player_turn or m.range == "close")):  # Dark One's Blessing
            events += actions.gain_temp_hp(state, max(1, ch.mod("CHA") + ch.level), "Dark One's Blessing")
        npc = state.person(m.person) if m.person and not spared else None
        if npc:
            npc.dead = True
            events.append(info("", f"{npc.name} is dead, and marked so on the People list"))
        events += _monster_gone(state, m)
        burst = (M.MONSTERS.get(m.kind) or {}).get("death_burst")
        if (burst and not spared and (m.range == "close" or _area_feet(burst) >= FAR_GAP)  # (a mephit explodes;
                and not ch.death.dead and not m.ally and not (enc and enc.swallowed_by)):  # a balor's reaches 30 feet)
            events.append(Event("combat", f"[b #f7768e]{m.name} explodes as it dies![/]", f"{m.name} explodes"))
            events += _breath(state, dice, m, {"name": "Death Burst", "half": True, **burst})
    return events


def _holding(state: GameState, m: Combatant) -> bool:
    held = state.character.grappled_by
    return bool(held and held.get("id") == m.id)


def _detach(state: GameState, m: Combatant) -> list[Event]:
    """A stirge or darkmantle comes off: you can see and breathe again."""
    ch = state.character
    grip = (m.flags.pop("attached", None) or [None, None])[1]
    events = []
    if isinstance(grip, dict) and (grip.get("covering") or grip.get("blinds")):
        if (ch.condition_timers.get("blinded") or {}).get("covered"):
            events += actions.set_condition(state, "blinded", False)
        if grip.get("covering"):  # (a cloaker leaves you your breath)
            events += _breathe_again(state)
    return events


def _monster_gone(state: GameState, m: Combatant) -> list[Event]:
    """A monster died or left: let go of anything it was holding."""
    ch = state.character
    events = _detach(state, m) if "attached" in m.flags else []
    if _holding(state, m):
        events += actions.release_grapple(state)
    if state.encounter and state.encounter.swallowed_by == m.id:
        events += free_swallowed(state, f"You crawl out of {m.name}.", prone=not _engulfed(state))
    events += end_monster_concentration(state, m)
    if state.encounter:  # (a Shimmering Shield it gave ends with it, and so does its War Cry's Advantage)
        _its_turn_over(state.encounter, m)
        for e in state.encounter.combatants:
            if e.flags.get("roused", [""])[0] == m.id:
                del e.flags["roused"]
    for c, t in list(ch.condition_timers.items()):  # (a harpy's song ends with the harpy)
        if ((t.get("lure") or t.get("its_turn") or t.get("its_turn_end") is not None
             or (t.get("until_dies") and m.status == "dead")) and t.get("by") == m.id):  # (an incubus's curse
            # ends only when it dies, not if it flees)
            events += actions.set_condition(state, c, False)
    if ch.marked == m.id and ch.concentration in MARKS:
        events.append(info(f"[dim]Your {titled(ch.concentration)} can move to a new target: /cast "
                           f"{ch.concentration} at <enemy> "
                           "(a bonus action, no slot).[/dim]"))
    return events


def _str_test(ch, ab: str) -> int:
    """Disadvantage on a Strength roll while weakened (a gold dragon's Weakening Breath)."""
    return rules.condition_effect(ch.conditions, "str_test") if ab == "STR" else 0


def _weak_die(ch) -> str:
    """The die a gold dragon's Weakening Breath takes off the hero's damage: 1d4 from a wyrmling, 1d6 from a young
    one."""
    return (ch.condition_timers.get("weakened") or {}).get("weak", "1d4")


def _hurt(state: GameState, expr: str) -> str:
    """The hero's damage dice, a die less while weakened (shown in the roll: '3d6 [..] - 1d4 [..]')."""
    ch = state.character
    return f"{expr}-{_weak_die(ch)}" if "weakened" in ch.conditions else expr


def _weaken(state: GameState, dice: Dice, totals: dict[str, int]) -> str:
    """Weakened (a gold dragon's breath): a die off the hero's damage roll, taken from its biggest part."""
    if "weakened" not in state.character.conditions or not totals:
        return ""
    die = _weak_die(state.character)
    r = dice.roll(die)
    kind = max(totals, key=lambda k: totals[k])
    totals[kind] = max(0, totals[kind] - r.total)
    return f" − {r.total} [dim](weakened: {die} off)[/dim]"


def _shrunk(state: GameState, dice: Dice, totals: dict[str, int]) -> str:
    """A Potion of Diminution: the hero's shrunken weapon does 1d4 less (never under 1), off its biggest part."""
    if "reduce" not in state.character.potions or not totals:
        return ""
    r = dice.roll("1d4")
    kind = max(totals, key=lambda k: totals[k])
    totals[kind] = max(1, totals[kind] - r.total)
    return f" − {r.detail()} [dim](reduced)[/dim]"


def _weaken_roll(state: GameState, dice: Dice, roll) -> str:
    """The same, for a damage roll of a single type."""
    if "weakened" not in state.character.conditions:
        return ""
    die = _weak_die(state.character)
    r = dice.roll(die)
    cut = min(r.total, max(0, roll.total))
    roll.modifier -= cut
    return f" − {r.total} [dim](weakened: {die} off)[/dim]"


def _roll_parts(dice: Dice, parts: list[dict], crit: bool) -> tuple[dict[str, int], str]:
    """Roll damage parts [{expr, type, floor?, twice?}] into totals by type and a readable breakdown. The player's
    own damage is one roll for them to make (a dagger's and Sneak Attack's dice, together)."""
    why = " · ".join(dict.fromkeys(str(p.get("label") or p["type"]) for p in parts if p.get("expr")))
    with actions.together([p["expr"] for p in parts], "Damage", why, crit):
        return _roll_each(dice, parts, crit)


def _roll_each(dice: Dice, parts: list[dict], crit: bool) -> tuple[dict[str, int], str]:
    totals: dict[str, int] = {}
    shown = []
    for p in parts:
        r = dice.roll(p["expr"], crit=crit, floor=p.get("floor", 0))
        extra = ""
        if p.get("twice"):  # Savage Attacker: roll the weapon's dice twice, use the higher
            r2 = dice.roll(p["expr"], crit=crit, floor=p.get("floor", 0))
            extra = f" [dim](Savage Attacker: {r.total} or {r2.total})[/dim]"
            r = max(r, r2, key=lambda x: x.total)
        if p.get("empower"):
            p["empowered"], note = _empower(dice, r, p["empower"], p.get("pay"))
            extra += note
        budget = p.get("explode", 0)  # (Sorcerous Burst: each top roll adds another die, up to a limit)
        tops = sum(1 for g in r.groups if g.sign > 0 and g.sides > 1 for v in g.kept if v == g.sides)
        sides = next((g.sides for g in r.groups if g.sides > 1), 0)
        while tops and budget:
            more = dice.roll(f"1d{sides}")
            budget -= 1
            tops += (more.total == sides) - 1
            r.modifier += more.total
            extra += f" [dim](+{more.total}: a top roll explodes)[/dim]"
        totals[p["type"]] = totals.get(p["type"], 0) + r.total
        label = f" [dim]({p['label']})[/dim]" if p.get("label") else ""
        flat = str(p["expr"]).isdigit()  # (a fixed bonus like Rage's +2: "2 slashing (rage)", not "2 = 2")
        shown.append(f"{r.total if flat else r.detail()} {p['type']}{label}{extra}")
    return totals, " + ".join(shown)


def _empower(dice: Dice, r, budget: int, pay=None) -> tuple[int, str]:
    """Empowered Spell: reroll the low damage dice (half the die or less), lowest first, up to budget. Changes r.
    pay() spends the sorcery point, only once there's something to reroll (2024: you decide after the roll)."""
    lows = sorted((v, gi, i) for gi, g in enumerate(r.groups) if g.sides > 1 and g.sign > 0
                  for i, v in enumerate(g.kept) if v <= g.sides // 2)[:max(0, budget)]
    if not lows:
        return 0, (" [dim](Empowered: no low dice to reroll, so no sorcery point spent)[/dim]"
                   if pay and budget and not pay.paid else "")
    if pay:
        pay()
    before, after = [], []
    for v, gi, i in lows:
        g = r.groups[gi]
        g.kept[i] = dice.roll(f"1d{g.sides}").total
        before.append(v)
        after.append(g.kept[i])
    return len(lows), (f" [dim](Empowered: rerolled {', '.join(map(str, before))} → "
                       f"{', '.join(map(str, after))})[/dim]")


# ── Player attacks ──────────────────────────────────────────────────────────

def _target(state: GameState, query: str | None, hostile: bool = True) -> Combatant | Event:
    """The enemy (or ally) named. hostile: for an attack, a harmful spell or a stunt, which can't be aimed at
    whoever charmed the hero."""
    enc = state.encounter
    t = enc.find(query)
    _authority(enc)
    if t:
        if enc.swallowed_by and t.id != enc.swallowed_by:
            gulp = enc.get(enc.swallowed_by)
            return error(f"You're inside {gulp.name if gulp else 'it'}: the only thing you can reach is "
                         f"{gulp.name if gulp else 'it'}.")
        if "sphered" in t.flags:  # (a Bead of Force)
            return error(f"{t.name} is shut inside a sphere of force: nothing gets in or out until it fades.")
        if hostile and condition_source(state.character, "charmed") == t.id:
            return error(f"You're charmed by {t.name}: you can't attack it or aim anything harmful at it until the "
                         "charm wears off.")
        return t
    names = ", ".join(e.name for e in enc.active_enemies())
    return error(f"Which target? {names}" if not query else f"No enemy called '{query}'. Enemies: {names}")


def _threatened(state: GameState) -> bool:
    """An able enemy is within reach, so ranged attacks have disadvantage."""
    enc = state.encounter
    return bool(enc) and any(not rules.cannot_act(e.conditions) for e in enc.close_enemies())


def _weapon_stats(name: str) -> dict:
    w = E.weapon(name)
    if not w:
        return {**E.UNARMED, "base": "unarmed strike", "magic": 0}
    magic = I.magic_weapon(name)
    data = magic[1] if magic else {}
    if data.get("thrown") or data.get("finesse") or data.get("dtype") or data.get("no_ammo"):
        w = {**w, "props": list(w["props"])}  # (a Dwarven Thrower flies back; a Sun Blade is finesse, radiant)
        if data.get("thrown") and "thrown" not in w["props"]:
            w["props"].append("thrown")
        if data.get("thrown"):
            w["returns"] = True
        if data.get("finesse") and "finesse" not in w["props"]:
            w["props"].append("finesse")
        if data.get("dtype"):
            w["type"] = data["dtype"]
        if data.get("no_ammo"):  # (an Energy Bow makes its own arrows)
            w.pop("ammo", None)
    if data.get("throw_cost"):
        w["throw_cost"] = data["throw_cost"]
    return w


def _hands_free(ch, name: str) -> bool:
    """Can the hero use this weapon now? A two-handed one (a greatsword, a bow) needs the shield off."""
    return not (ch.shield_in_hand and "two-handed" in _weapon_stats(name)["props"])


def _default_weapon(ch, melee_only: bool = False) -> str:
    names = ([ch.weapon] if ch.weapon and ch.find_item(ch.weapon) else []) + ch.weapons()
    names = [n for n in names if _hands_free(ch, n)]
    if melee_only:
        names = [n for n in names if "ranged" not in _weapon_stats(n)["props"]]
    return names[0] if names else "unarmed strike"


def _reaches_far(ch, name: str) -> bool:
    """Can this weapon hit a far enemy: a ranged weapon with ammunition left, or a thrown one?"""
    w = _weapon_stats(name)
    props = w["props"]
    if "thrown" in props:
        found = W.powers(ch, name) if w.get("throw_cost") else True
        return bool(found) and (not w.get("throw_cost") or ch.charges_left(name) >= w["throw_cost"])
    ammo = w.get("ammo")
    return "ranged" in props and (not ammo or W.ammo_left(ch, ammo))


def _redirect(state: GameState, t: Combatant) -> tuple[Combatant, list[Event]]:
    """Goblin Boss: Redirect Attack swaps an ally into the way of an attack."""
    if "redirect attack" not in t.traits or t.reaction_used or rules.cannot_act(t.conditions):
        return t, []
    ally = next((e for e in state.encounter.active_enemies() if e is not t and e.range == t.range
                 and not rules.cannot_act(e.conditions)), None)
    if not ally:
        return t, []
    t.reaction_used = True
    return ally, [Event("combat", f"[#e0af68]{t.name} yanks {ally.name} into the way (Redirect Attack)![/]",
                        f"{t.name} redirects the attack to {ally.name}")]


def player_attack(state: GameState, dice: Dice, target: str | None = None, weapon: str | None = None,
                  offhand: bool = False, unarmed: str | None = None) -> list[Event]:
    enc = state.encounter
    ch = state.character
    if not enc:
        return [error("You're not in combat. Describe what you do and the GM will respond.")]
    t = _target(state, target)
    if isinstance(t, Event):
        return [t]
    if state.acting == "partner" and backup.body(state):  # (through the machine they've hacked into)
        return backup.body_attack(state, dice, t) + _check_end(state)
    held = backup.can_harm(state)
    if held:
        return [error(held)]
    if unarmed:
        return unarmed_strike(state, dice, t, unarmed)
    if ch.form:  # Wild Shape: the beast's own attacks
        return _beast_attack(state, dice, t)
    if offhand:
        return _light_extra_attack(state, dice, t, weapon)

    if weapon:
        item = ch.find_item(weapon)
        if not item or not E.weapon(item.name):
            if weapon.lower().strip() in ("unarmed", "fist", "fists", "unarmed strike"):
                return unarmed_strike(state, dice, t, "damage")
            return [error(f"You don't have a weapon called '{weapon}'.")]
        wname = item.name
    else:
        # Default to the equipped weapon, but pick something that can reach the target.
        wname = _default_weapon(ch)
        w = _weapon_stats(wname)
        if t.range == "far" and not _reaches_far(ch, wname):
            # A bow (with ammunition) first, then something to throw, like a javelin or a handaxe.
            options = [n for n in ch.weapons() if _reaches_far(ch, n) and _hands_free(ch, n)]
            options.sort(key=lambda n: "ranged" not in _weapon_stats(n)["props"])
            wname = options[0] if options else wname
        elif t.range == "close" and "ranged" in w["props"]:
            melee = _default_weapon(ch, melee_only=True)
            if melee != "unarmed strike":  # draw a blade rather than shoot point-blank
                wname = melee
    w = _weapon_stats(wname)
    props = w["props"]
    if not _hands_free(ch, wname):
        return [error(f"Your {wname} needs both hands, and you're holding a shield. Take the shield off first "
                      "(/unequip shield), or use a one-handed weapon.")]
    thrown = "thrown" in props and t.range == "far" and _reaches_far(ch, wname)
    ranged = "ranged" in props or thrown
    if not ranged and t.range == "far":
        return [error(f"{t.name} is too far away for your {wname}" + (" (throwing it takes a charge, and it has none "
                      "left)" if w.get("throw_cost") else "") + f". Move in first (/move {t.name}) or use a ranged "
                      "weapon.")]
    ammo = w.get("ammo")
    if ammo and not W.ammo_left(ch, ammo):
        return [error(f"You're out of {ammo}!")]
    if W.magazine(wname) and not W.shots_left(ch, wname):
        return [error(f"Your {titled(wname)} is empty: /reload it (a Bonus Action).")]
    same_action = enc.is_player_turn and enc.attacks_left > 0  # (this attack is the rest of an Attack action)
    if "loading" in props and same_action and enc.loading_fired:
        return [error(f"Your {titled(wname)} is a Loading weapon: it fires once per action, however many attacks "
                      "you get. Make your other attacks with another weapon, or /end your turn.")]

    err = _spend(state, "attack")
    if err:
        return [error(err)]
    enc.loading_fired = "loading" in props or (same_action and enc.loading_fired)
    shot = W.pick_ammo(ch, ammo, t) if ammo else ""
    if shot:
        ch.remove_item(shot)
    W.fire(ch, wname)  # (a gun: one shot fewer in it)
    if thrown and w.get("throw_cost"):  # (a Hammer of Thunderbolts: a charge to hurl it)
        ch.charges[wname] = ch.charges_left(wname) - w["throw_cost"]
    if thrown and not w.get("returns"):
        ch.remove_item(wname)
        enc.thrown.append(wname)
    enc.main_weapon = wname
    if "light" in props:
        enc.light_attacked = True
    t, events = _redirect(state, t)
    enc.last_target = t.id
    events += _resolve_player_attack(state, dice, t, wname, ranged, shot=shot)
    return events + _check_end(state)


def _has_ammo(ch, name: str) -> bool:
    """A weapon that needs no ammunition, or one whose ammunition you still carry."""
    ammo = _weapon_stats(name).get("ammo")
    return not ammo or W.ammo_left(ch, ammo)


def _offhand_weapon(ch, main: str | None) -> str | None:
    """The Light weapon to use for the extra attack: a Nick one first, and not the main one unless you have two."""
    light = [n for n in ch.weapons() if E.is_light(n) and _has_ammo(ch, n)]
    nick = [n for n in light if ch.has_mastery(n) and _weapon_stats(n)["mastery"] == "nick"]
    return next((n for n in nick + [n for n in light if n not in nick] if n != main or ch.find_item(n).qty >= 2),
                None)


def turn_options(state: GameState) -> list[tuple[str, list[str]]]:
    """What the player can still do this turn, as (part of the turn, [commands]), for the screen.

    It follows the same rules as the commands themselves, so everything listed will work.
    """
    enc, ch = state.encounter, state.character
    if enc and enc.playing and enc.get(enc.playing):  # (a companion's turn, played by the player)
        a = enc.get(enc.playing)
        foes = [e for e in enc.active_enemies() if "ruled" not in e.flags]
        close = [e for e in foes if e.range == "close"]
        moves = []
        for x in a.attacks if enc.ally_attacks > 0 else []:
            pool = foes if x.get("ranged") or x.get("thrown") else close
            if pool and x.get("ready", True):
                moves.append(f"/attack {pool[0].name.lower()} with {x['name'].lower()}")
        if not enc.ally_acted and a.melee_attack:
            moves.append("/ready")
        return [(f"{a.name}'s turn" + (f" ({enc.ally_attacks} attacks left)" if enc.ally_attacks > 1 else ""),
                 moves + ["/end"])]
    if not enc or not enc.is_player_turn:
        return []
    if rules.cannot_act(ch.conditions):
        return [("You can't act this turn", ["/end"])]
    if backup.backing(ch) and not (state.acting == "partner" and backup.body(state)):
        return backup.turn_options(state)
    foes = [e for e in enc.enemies() if e.active]
    close = [e for e in foes if e.range == "close"]
    far = [e for e in foes if e.range == "far"]
    target = (close or foes or [None])[0]
    name = target.name.lower() if target else "<enemy>"
    cunning = ch.cls == "rogue" and ch.level >= 2
    monk_moves = ch.cls == "monk" and ch.level >= 2 and ch.martial_arts and not enc.bonus_used  # (free, as bonus)
    hurting = [a for a in enc.allies() if a.hp < a.hp_max and a.status in ("active", "down")]
    hurt = min(hurting, key=lambda a: a.hp).name.lower() if hurting else None  # an ally who needs healing
    offhand = None
    if enc.light_attacked and not enc.extra_attack_used and not ch.shield:
        w = _offhand_weapon(ch, enc.main_weapon)
        if w:
            nick = ch.has_mastery(w) and _weapon_stats(w)["mastery"] == "nick" and enc.attack_action
            offhand = (f"/offhand {name}" + (" (free with Nick)" if nick else ""), nick)

    first: list[str] = []  # (free, but only before the first attack)
    if ch.cls == "barbarian" and ch.level >= 2 and not enc.reckless and not enc.attack_action and close:
        first.append("/reckless (Advantage on your attacks, and on attacks against you)")
    if (ch.cls == "monk" and ch.level >= 5 and ch.martial_arts and ch.uses_left("focus points") and close
            and enc.once.get("stunning strike") != enc.turns_begun and enc.once.get("stun armed") != enc.turns_begun):
        first.append("/features stunning strike (1 Focus Point: your next hit can stun)")
    if (ch.subclass == "devotion" and ch.level >= 3 and "sacred weapon" not in ch.effects and close
            and ch.uses_left("channel divinity") and (not enc.action_used or enc.attack_action)):
        first.append("/features sacred weapon (+" + str(max(1, ch.mod("CHA"))) + " to hit for 10 minutes)")
    action: list[str] = []
    if enc.attacks_left > 0:
        n = enc.attacks_left
        action.append(f"/attack {name} ({n} more attack{'s' if n > 1 else ''})")
    elif not enc.action_used or enc.extra_actions > 0:
        n = ch.attacks_per_action
        action.append(f"/attack {name}" + (f" ({n} attacks)" if n > 1 else ""))
        if not enc.action_used:  # Action Surge's extra action can't cast spells
            action += [_cast_hint(s, name, hurt) for s in _castable(state, "action")
                       if close or not S.SPELLS[s].get("area")]
            action += [_scroll_hint(item, key, name, hurt) for item, key in _readable_scrolls(ch, "action")]
        if ch.grappled_by:
            action.append("/escape")
        throwable = next((i.name for i in ch.inventory if E.throwable(i.name)), None)
        if throwable and target and not ch.form:
            action.append(f"/throw {throwable} at {name}")
        if ch.cls == "cleric" and ch.uses_left("channel divinity") and target:
            action.append(f"/features spark {name}")
        if ch.species == "dragonborn" and ch.uses_left("breath weapon"):
            action.append("/features breath")
        if ch.subclass == "land" and ch.uses_left("wild shape") and foes and not ch.form:
            action.append("/features land's aid (2d6 necrotic around them, 2d6 healing)")
        action.append("/dodge")
        if not cunning:
            action += ([] if monk_moves else ["/dash", "/disengage"]) + ([] if hide_problem(state) else ["/hide"])
    if offhand and offhand[1]:
        action.append(offhand[0])

    bonus: list[str] = []
    if not enc.bonus_used:
        if ch.marked and target and mark_can_move(state):
            bonus.append(f"/cast {ch.concentration} at {name} (move it, free)")
        bonus += [_cast_hint(s, name, hurt) for s in _castable(state, "bonus")]
        bonus += [_scroll_hint(item, key, name, hurt) for item, key in _readable_scrolls(ch, "bonus")]
        if offhand and not offhand[1]:
            bonus.append(offhand[0])
        if any(E.potion(i.name) and "potion" in i.name for i in ch.inventory):  # (healing)
            bonus.append("/use potion")
        if ch.uses_left("second wind"):
            bonus.append("/features second wind")
        if ch.cls == "barbarian" and not ch.raging and ch.uses_left("rage"):
            bonus.append("/rage")
        if ch.cls == "sorcerer" and "innate sorcery" not in ch.effects and (
                ch.uses_left("innate sorcery") or ch.level >= 7 and ch.uses_left("sorcery points") >= 2):
            bonus.append("/features innate sorcery (+1 spell DC, Advantage on spell attacks)")
        if ch.cls == "monk" and ch.martial_arts:
            focus = ch.uses_left("focus points")
            if close:
                bonus.append(f"/features martial arts {name} (an unarmed strike, 1d{ch.ma_die})")
                if focus:
                    bonus.append(f"/flurry {name} (1 Focus Point: {3 if ch.level >= 10 else 2} unarmed strikes)")
            if focus:
                bonus += ["/features patient defense (1 Focus Point: Dodge and Disengage)",
                          "/features step of the wind (1 Focus Point: Dash and Disengage)"]
            if monk_moves:
                bonus += ["/dash", "/disengage"]
        if ch.uses_left("wholeness of body") and ch.hp < ch.hp_max:
            bonus.append("/features wholeness of body")
        if ch.cls == "bard" and (ch.uses_left("bardic inspiration") or ch.level >= 5 and any(
                ch.slots_left(lvl) for lvl in range(1, 10))):
            friend = next((c for c in state.companions if not c.inspired and not c.down), None)
            if friend:
                bonus.append(f"/inspire {friend.name.lower()} (Bardic Inspiration: d{ch.inspiration_die})")
        if ch.cls == "druid" and ch.level >= 2:
            if ch.form:
                bonus.append("/features wild shape end (back to your own form)")
            elif ch.uses_left("wild shape"):
                bonus.append("/features wild shape (become a beast)")
        if ch.cls == "paladin" and ch.uses_left("lay on hands") and (ch.hp < ch.hp_max or hurting):
            bonus.append("/features lay on hands" + (f" {hurt}" if ch.hp >= ch.hp_max and hurt else ""))
        if cunning:
            bonus += ["/dash", "/disengage"] + ([] if hide_problem(state) else ["/hide"])
            if ch.level >= 3 and not enc.moved:
                bonus.append("/features steady aim")
        if ch.uses_left("adrenaline rush"):
            bonus.append("/features adrenaline rush")
        if ch.species == "goliath" and ch.lineage == "cloud" and ch.uses_left("giant ancestry") and foes:
            bonus.append("/features jaunt away" if close else f"/features jaunt {far[0].name.lower()}")
        if ch.uses_left("large form") and "large form" not in ch.effects and not ch.form:
            bonus.append("/features large form")

    move: list[str] = []
    if enc.moves_left > 0 and not enc.still:
        if "prone" in ch.conditions:
            move.append("/stand")
        elif rules.cannot_move(ch.conditions) or ch.grappled_by:
            move.append("you can't move (speed 0)")
        elif hero_slowed(ch) and FAR_GAP > hero_speed(ch) * max(2, enc.moves_left):
            move.append(f"you're {hero_slowed(ch)}: too slow to get into or out of reach this turn")
        elif hero_slowed(ch) and enc.moves_left < 2:
            move.append(f"you're {hero_slowed(ch)}: /dash first, then move")
        else:
            if far:
                move.append(f"/move {far[0].name.lower()}")
            if close:
                move.append("/move away" + ("" if enc.disengaged else " (enemies in reach get a free attack)"))

    if state.the_partner and not enc.action_used and not backup.backing(ch):
        action.append("/step out")  # (out of reach, to back the other one up)
    out = [(part, cmds) for part, cmds in (("Before attacking", first), ("Action", action),
                                           ("Bonus action", bonus), ("Move", move)) if cmds]
    return out + [("Done", ["/end"])]


def _castable(state: GameState, time: str) -> list[str]:
    """Spells with this casting time you could cast right now (a slot left, or a free use)."""
    ch, enc = state.character, state.encounter
    out = []
    if ch.form_mute:  # (no spells in Wild Shape)
        return out
    for key in ch.spells:
        sp = S.SPELLS.get(key)
        again = (key == "spiritual weapon" or sp and sp.get("again")) and ch.concentration == key
        when = sp and (sp.get("again_time", sp["time"]) if again else sp["time"])  # (Heat Metal: a bonus action)
        if not sp or when != time or (key in MARKS and ch.concentration == key) or sp["kind"] == "smite":
            continue  # (Divine Smite: the app asks when a melee attack hits)
        if sp["level"] == 0 or again:
            out.append(key)
            continue
        free = ((key == "hunter's mark" and ch.cls == "ranger" and ch.uses_left("favored enemy"))
                or (key in ch.species_spells and ch.uses_left(f"{key} (free)"))
                or (_initiate_spell(ch) == key and ch.uses_left("magic initiate"))
                or any(C.INVOCATION_SPELLS.get(i) == key for i in ch.invocations))
        slot = not (enc and enc.slot_spell_cast) and any(ch.slots_left(lvl) for lvl in range(sp["level"], 10))
        if free or slot:
            out.append(key)
    return out


def _readable_scrolls(ch, time: str) -> list[tuple[str, str]]:
    """Spell scrolls you could read now: (item name, spell), for spells on your class's list."""
    out = []
    for item in ch.inventory:
        key = E.scroll_spell(item.name)
        if key and S.SPELLS[key]["time"] == time and (key in S.CLASS_SPELLS.get(ch.cls, []) or key in ch.spells):
            out.append((item.name, key))
    return out


def _scroll_hint(item: str, key: str, target: str, hurt_ally: str | None = None) -> str:
    return _cast_hint(key, target, hurt_ally).replace(f"/cast {key}", f"/use {item}", 1)


def _cast_hint(key: str, target: str, hurt_ally: str | None = None) -> str:
    sp = S.SPELLS[key]
    aimed = sp["kind"] in ("attack", "save", "auto") or sp.get("targeted")
    if sp["kind"] == "heal" and hurt_ally:
        return f"/cast {key} on {hurt_ally}"
    if sp.get("area"):
        return f"/cast {key} (hits every enemy within reach)"
    if sp.get("skill"):
        return f"/cast {key} <skill>"
    if sp["kind"] == "teleport":
        return f"/cast {key} (out of reach; or at an enemy to appear beside it)"
    if sp["kind"] == "cure":
        return f"/cast {key} <condition>"
    if sp.get("group"):
        return f"/cast {key} (you and your companions)"
    if sp.get("burst"):
        return f"/cast {key} at {target} (add more enemies with commas)"
    return f"/cast {key}" + (f" at {target}" if aimed else "")


def _light_extra_attack(state: GameState, dice: Dice, t: Combatant, weapon: str | None) -> list[Event]:
    """The Light property: one extra attack with a different Light weapon. Nick makes it free."""
    enc, ch = state.encounter, state.character
    if not enc.light_attacked:
        return [error("The extra attack comes after you attack with a Light weapon (like a shortsword, scimitar "
                      "or dagger) as part of the Attack action this turn. Attack with that first.")]
    if enc.extra_attack_used:
        return [error("You've already made your Light weapon extra attack this turn.")]
    if ch.shield:
        return [error("You need a free hand for a second weapon, and you're holding a shield.")]
    main = enc.main_weapon
    if weapon:
        item = ch.find_item(weapon)
        if not item or not E.is_light(item.name):
            return [error(f"The extra attack needs a Light weapon you carry, not '{weapon}'.")]
        candidates = [item.name]
        wname = next((n for n in candidates if n != main or ch.find_item(n).qty >= 2), None)
    else:
        wname = _offhand_weapon(ch, main)
    if not wname:
        return [error(f"You need a second, different Light weapon for the extra attack (you only have one {main}).")]
    w = _weapon_stats(wname)
    thrown = "thrown" in w["props"] and t.range == "far"
    ranged = "ranged" in w["props"] or thrown
    if t.range == "far" and not ranged:
        return [error(f"{t.name} is too far away for your {wname}.")]
    ammo = w.get("ammo")
    if ammo and not W.ammo_left(ch, ammo):
        return [error(f"You're out of {ammo}!")]
    if W.magazine(wname) and not W.shots_left(ch, wname):
        return [error(f"Your {titled(wname)} is empty: /reload it (a Bonus Action).")]
    nick = ch.has_mastery(wname) and w["mastery"] == "nick" and enc.attack_action
    if nick and "sluggish" in ch.conditions:  # (Nick's attack is part of the Attack action: Slow allows one)
        return [error("You're under a Slow spell: only one attack when you take the Attack action.")]
    if not nick:
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
    enc.extra_attack_used = True
    shot = W.pick_ammo(ch, ammo, t) if ammo else ""
    if shot:
        ch.remove_item(shot)
    W.fire(ch, wname)
    if thrown and not w.get("returns"):
        ch.remove_item(wname)
        enc.thrown.append(wname)
    t, events = _redirect(state, t)
    enc.last_target = t.id
    tag = "extra attack, Nick: no bonus action" if nick else "extra attack, bonus action"
    events += _resolve_player_attack(state, dice, t, wname, ranged, add_mod=ch.has_feat("two-weapon fighting"),
                                     tag=tag, shot=shot)
    return events + _check_end(state)


def _weapon_parts(ch, wname: str, w: dict, ab: str) -> list[tuple[str, int]]:
    """Where a weapon attack's bonus comes from: ability, proficiency, a magic weapon, Archery."""
    parts = [(ab, ch.mod(ab))]
    if wname == "unarmed strike" or ch.proficient_with(wname):
        parts.append(("proficiency", ch.prof))
    if w["magic"]:
        parts.append((f"+{w['magic']} weapon", w["magic"]))
    if ch.wear.get(wname):  # (rusted or eaten away)
        parts.append(("corroded", -ch.wear[wname]))
    if "ranged" in w["props"] and ch.has_feat("archery"):
        parts.append(("Archery", 2))
    if "sacred weapon" in ch.effects and "ranged" not in w["props"] and wname != "unarmed strike":
        parts.append(("Sacred Weapon", max(1, ch.mod("CHA"))))
    return parts


def _resolve_player_attack(state: GameState, dice: Dice, t: Combatant, wname: str, ranged: bool,
                           add_mod: bool = True, tag: str = "", cleave: bool = True,
                           true_strike: bool = False, shot: str = "") -> list[Event]:
    """Roll one weapon attack and its damage. Spending the action is up to the caller. true_strike: the cantrip's
    attack (your spellcasting ability, and radiant damage if that's better, with more at levels 5, 11 and 17).
    shot: the ammunition fired (already taken from the pack), magic or not."""
    ch, enc = state.character, state.encounter
    w = dict(_weapon_stats(wname))
    if wname == "unarmed strike" and ch.item_flag("claws"):  # (Demon Armor's clawed gauntlets: +1, 1d8 slashing)
        w.update(damage="1d8", type="slashing", magic=1)
    props = w["props"]
    near = t.range == "close"
    martial = ch.martial_arts and ch.monk_weapon(wname)  # Martial Arts: DEX if better, and the Martial Arts die
    if "ranged" in props:
        ab = "DEX"
    elif "finesse" in props or martial:
        ab = "DEX" if ch.mod("DEX") >= ch.mod("STR") else "STR"
    else:
        ab = "STR"
    shillelagh = "shillelagh" in ch.effects and w["base"] in ("club", "quarterstaff") and not ranged
    if (shillelagh or true_strike) and ch.spell_ability:
        ab = ch.spell_ability
    if shillelagh:  # a d8 (d10 at level 5, d12 at 11, 2d6 at 17), force if that hurts more
        w["damage"] = "2d6" if ch.level >= 17 else f"1d{8 + 2 * (ch.level >= 5) + 2 * (ch.level >= 11)}"
        w["type"] = _best_type(t, ["force"], w["type"])
    if true_strike:
        w["type"] = _best_type(t, ["radiant"], w["type"])
    if "magic weapon" in ch.effects and ch.enchanted.get("weapon") == wname:
        w["magic"] = max(w["magic"], ch.enchanted.get("bonus", 1))
    if ranged and _blown_aside(state, not near, wname):
        return [Event("roll", f"💨 Your {wname} is caught by your own {titled(ch.concentration)} and torn away: a "
                              "miss.", f"PC's {wname} deflected by their {ch.concentration} (miss)")]
    if shot and (I.ammo_of(shot) or ("", 0))[1]:  # (arrows +1)
        w["magic"] += I.ammo_of(shot)[1]
    why = []
    sources = []
    W.before_roll(state, t, wname, w, ranged, sources, why)
    bonus = _weapon_parts(ch, wname, w, ab)
    sources += [rules.condition_effect(ch.conditions, "attack"), _off_balance(state),
                rules.attacked_effect(seen(ch, t.conditions), near), _outlined(t)]
    if ab == "STR":
        sources.append(rules.condition_effect(ch.conditions, "str_test"))  # (weakened)
    if "reeling" in t.flags:  # (a Stunning Strike it shrugged off: the next attack has Advantage)
        del t.flags["reeling"]
        sources.append(1)
    if ch.armor_penalty(ab):
        sources.append(-1)
        why.append(f"untrained in {ch.armor}")
    if ranged and _threatened(state) and not ch.has_feat("sharpshooter"):
        sources.append(-1)
        why.append("enemy in reach")
    if ch.grappled_by and ch.grappled_by.get("id") not in (None, t.id):
        sources.append(-1)
        why.append("grappled")
    if "heavy" in props and ch.abilities["DEX" if "ranged" in props else "STR"] < 13:
        sources.append(-1)
        why.append("too heavy for you")
    drag = _water_drag(enc, hero_swims(ch), ranged, w["type"]) if w["base"] != "unarmed strike" else 0
    if drag:
        sources.append(drag)
        why.append(drag_why(ranged))
    for flag, label in (("vexed", "vex"), ("guided", "guiding bolt")):
        if flag in t.flags:
            del t.flags[flag]
            sources.append(1)
            why.append(label)
    if enc.steady_aim:
        enc.steady_aim = False
        sources.append(1)
        why.append("steady aim")
    if enc.helped:  # (the Help action, from the one backing them up)
        enc.helped = False
        sources.append(1)
        why.append("helped")
    if ch.cls == "ranger" and ch.level >= 17 and ch.marked == t.id:
        sources.append(1)
    if enc.reckless and ab == "STR":
        sources.append(1)
        why.append("reckless")
    enc.rage_fed = True  # (any attack on an enemy keeps a Rage going)
    ac, covered = _ac_against(t)
    if covered and enemy_cover(t) in ("half", "three-quarters") and W.ignores_cover(state, t, wname):
        ac -= rules.COVER[enemy_cover(t)]  # (an Oathbow's sworn enemy)
        covered = covered.replace(f" ({rules.cover_label(enemy_cover(t))})", " (cover ignored: sworn enemy)")
    r, notes = d20_test(state, dice, bonus, rules.combine(*sources), target=ac, attack=True,
                        label=f"Your {naming.shown(wname).lower()} attack on {t.name}" + (f" ({tag})" if tag else ""))
    crit = r.natural is not None and r.natural >= ch.crit_on
    hit = crit or (r.natural != 1 and r.total >= ac)
    hit, ac, shielded = _shield_up(t, r, ac, hit, crit)
    covered += " (Shield +5)" if shielded else ""
    hit, ac, parried = _parry(t, r, ac, hit, crit, state, ranged)
    shielded += parried + _riposte(state, dice, t, parried)
    decoy = False
    if hit:  # (a cloaker's Phantasms: the blow lands on a copy)
        hit, mirrored = _mirror_image(state, dice, t)
        shielded, crit, decoy = shielded + mirrored, crit and hit, not hit
    if hit:
        shielded += _reflexive_antennae(state, dice, t)
    if hit and not ranged:
        shielded += _acid_body(state, dice, t)
    if (hit and "ranged" not in props and "corrosive form" in t.traits and wname != "unarmed strike"
            and not w["magic"] and not I.magic_weapon(wname) and w["type"] not in t.immune):
        # (a thrown dagger touches it too; ammunition is the GM's; a blade that does it no harm isn't eaten)
        shielded += corrode(state, wname, t.name)  # (a gray ooze eats the blade that strikes it)
    crit = crit or (hit and rules.auto_crit(t.conditions, near))
    verdict = CRIT if crit else (HIT if hit else MISS)
    label = titled(wname) + (f" ({tag})" if tag else "") + (" (thrown)" if ranged and "ranged" not in props else "")
    note = f" [dim]({', '.join(why)})[/dim]" if why else ""
    events = [Event("roll", with_notes(f"🎯 [b]{label}[/b] → {t.name} · {r.detail()} vs AC {ac}{covered} · {verdict}{note}", notes),
                    gm_notes(f"PC attacks {t.name} with {wname}{f' ({tag})' if tag else ''}: "
                             f"{'crit' if crit else 'hit' if hit else 'miss'}", notes))]
    events += shielded + _reveal(state)
    if shot:  # (half is found after the fight; magic ammunition that hit is ordinary now)
        kept = (I.ammo_of(shot) or (shot,))[0] if hit else shot
        enc.ammo_used[kept] = enc.ammo_used.get(kept, 0) + 1
    mastery = w["mastery"] if ch.has_mastery(wname) else None
    mod = ch.mod(ab)
    if not hit:
        if mastery == "graze" and mod > 0 and not decoy:  # (a hit on a mirror image isn't a miss)
            events.append(Event("roll", f"   ✂ Graze: {mod} {w['type']} damage even on a miss"))
            events += damage_monster(state, dice, t, {w["type"]: mod})
        return events

    dmg_mod = (mod if add_mod or mod < 0 else 0) + w["magic"] + sum(
        d.get("weapon_damage", {}).get(w["base"], 0) for _, d, _ in ch.magic_items())  # (Bracers of Archery)
    parts = []
    if true_strike and ch.level >= 5:
        parts.append({"expr": f"{(ch.level >= 5) + (ch.level >= 11) + (ch.level >= 17)}d6", "type": "radiant",
                      "label": "true strike"})
    if w["damage"] == "1" and martial:  # a monk's unarmed strike: the Martial Arts die
        kind = _best_type(t, ["bludgeoning", "force"], "bludgeoning") if ch.level >= 6 else w["type"]  # Empowered
        parts.append({"expr": f"1d{ch.ma_die}{signed(mod) if mod else ''}", "type": kind})
    elif w["damage"] == "1":  # unarmed strike: 1 + STR
        parts.append({"expr": f"1{signed(ch.mod('STR'))}", "type": w["type"]})
    else:
        die = w["damage"]
        two_handed = "two-handed" in props or (w["base"] in E.VERSATILE and not ch.shield_in_hand
                                               and not enc.light_attacked)
        if w["base"] in E.VERSATILE and two_handed:
            die = E.VERSATILE[w["base"]]
        if martial and die.startswith("1d") and int(die[2:]) < ch.ma_die:  # the Martial Arts die, if bigger
            die = f"1d{ch.ma_die}"
        gwf = 3 if ch.has_feat("great weapon fighting") and two_handed and not ranged else 0
        savage = ch.has_feat("savage attacker") and enc.once_per_turn("savage attacker")
        parts.append({"expr": f"{die}{signed(dmg_mod) if dmg_mod else ''}", "type": w["type"], "floor": gwf,
                      "twice": savage})
        if ch.has_feat("great weapon master") and "heavy" in props and enc.is_player_turn:
            parts.append({"expr": str(ch.prof), "type": w["type"], "label": "great weapon master"})
    if ch.raging and ab == "STR":
        parts.append({"expr": str(ch.rage_damage), "type": w["type"], "label": "rage"})
        if (enc.reckless and ch.subclass == "berserker" and ch.level >= 3 and enc.is_player_turn
                and enc.once_per_turn("frenzy")):  # Frenzy: the first Strength hit after Reckless Attack
            parts.append({"expr": f"{ch.rage_damage}d6", "type": w["type"], "label": "frenzy"})
    parts += _on_hit_extras(state, t, w, r, weapon=True)
    more, spent = W.extra_damage(state, dice, t, wname, w, r, ranged)
    parts += more
    events += spent
    if "sacred weapon" in ch.effects and not ranged and "ranged" not in props:  # radiant, if that hurts it more
        for p in parts:
            if p["type"] == w["type"] and w["type"] in t.resist + t.immune and "radiant" not in t.resist + t.immune:
                p["type"] = "radiant"
    melee = not ranged and "ranged" not in props  # (Ensnaring Strike works with any weapon; smites need melee)
    smite, smite_events = (_divine_smite(state, dice, t, crit) if melee or enc.smite_with == "ensnaring strike"
                           else (None, []))
    events += smite_events
    if smite:
        parts.append(smite)
    hp_before = t.hp
    totals, detail = _roll_parts(dice, parts, crit)
    events.append(Event("roll", f"   🎲 Damage · {detail}{_weaken(state, dice, totals)}{_shrunk(state, dice, totals)}"))
    if (ranged or "ranged" in props) and w["type"] in ("bludgeoning", "piercing", "slashing"):
        events += _deflect_missile(state, dice, t, totals)  # (a stone giant bats the shot aside)
    pierce = (W.powers(ch, wname) or ("", {}))[1].get("pierces")
    resisted = pierce in t.resist and pierce not in t.immune
    if resisted:  # (a Vorpal Sword cuts through resistance to slashing)
        t.resist.remove(pierce)
    try:
        events += damage_monster(state, dice, t, totals, crit=crit, melee=not ranged and "ranged" not in props)
    finally:
        if resisted:
            t.resist.append(pierce)
    dealt = t.hp < hp_before
    events += W.after_hit(state, dice, t, wname, r, ranged, parts, totals, dealt, shot)
    cunning = next((p["cunning"] for p in parts if p.get("cunning")), None)
    if cunning:
        events += _apply_cunning_strike(state, dice, t, cunning)
    if t.active and mastery:
        events += _mastery(state, dice, t, wname, mastery, ab, dealt)
    if t.active and tag == "flurry" and ch.subclass == "open hand":
        events += _open_hand(state, dice, t)
    if t.active and ch.cls == "monk" and ch.level >= 5 and ch.monk_weapon(wname):
        events += _stunning_strike(state, dice, t)
    if dealt:
        events += _hills_tumble(state, t)
    if mastery == "cleave" and cleave and not ranged and enc.once_per_turn("cleave"):
        second = next((e for e in enc.close_enemies() if e is not t), None)
        if second:
            events.append(Event("combat", f"   ⚔ Cleave! Your swing carries on into {second.name}.", "Cleave"))
            events += _resolve_player_attack(state, dice, second, wname, False, add_mod=False, tag="cleave",
                                             cleave=False)
    return events


# ── Paladin ─────────────────────────────────────────────────────────────────

def smite_options(state: GameState) -> list[tuple[str, int]]:
    """Ways to Divine Smite right now: (label, slot level), the free use first as slot 0. Empty if you can't."""
    ch, enc = state.character, state.encounter
    if ("divine smite" not in ch.spells or not enc or not enc.is_player_turn or enc.bonus_used or _voiceless(ch)
            or "numbed" in ch.conditions):  # (an ice devil's spear: no bonus actions)
        return []
    out = [("free (Paladin's Smite, once per long rest)", 0)] if ch.uses_left("divine smite (free)") else []
    if not enc.slot_spell_cast:
        out += [(f"level {lvl} slot", lvl) for lvl in range(1, 6) if ch.slots_left(lvl)]
    return out


def arm_smite(state: GameState, slot: int | None = None) -> list[Event]:
    """Say before attacking that your next melee hit this turn will smite (for the GM, or /smite)."""
    ch, enc = state.character, state.encounter
    if "divine smite" not in ch.spells:
        return [error("You don't have Divine Smite prepared." if ch.cls == "paladin"
                      else "Divine Smite is a paladin spell.")]
    if not enc:
        return [error("Divine Smite is cast when you hit something in a fight.")]
    options = smite_options(state)
    if not options:
        why = ("It's not your turn." if not enc.is_player_turn else
               "You've already used your bonus action this turn." if enc.bonus_used else
               "You've already spent a spell slot this turn." if enc.slot_spell_cast and ch.slots_left(1) else
               "You have no spell slots left. A long rest restores them.")
        return [error(why)]
    if slot and not any(lvl == slot for _, lvl in options):
        return [error(f"You have no level {slot} slot to smite with.")]
    enc.smite = slot if slot else options[0][1] or -1
    how = (f"a level {slot} slot" if slot else "your free smite" if options[0][1] == 0 else f"a {options[0][0]}")
    return [info(f"✨ Your next melee hit this turn will smite (using {how}).", f"PC will Divine Smite on their next "
                 f"melee hit this turn ({how})")]


def arm_smite_spell(state: GameState, key: str, slot: int | None = None) -> list[Event]:
    """Searing Smite and the like: a bonus action right after a hit. Said beforehand, the next hit this turn casts it
    (a melee hit, or any weapon hit for Ensnaring Strike)."""
    ch, enc = state.character, state.encounter
    name = titled(key)
    if not enc:
        return [error(f"{name} is cast when you hit something in a fight.")]
    lowest = S.SPELLS[key]["level"]
    level = slot or next((lvl for lvl in range(lowest, 10) if ch.slots_left(lvl)), 0)
    why = (f"{name} needs at least a level {lowest} slot." if slot and slot < lowest else
           "It's not your turn." if not enc.is_player_turn else
           "You've already used your bonus action this turn." if enc.bonus_used else
           "You've already spent a spell slot this turn." if enc.slot_spell_cast else
           f"You have no level {slot} slot." if slot and not ch.slots_left(slot) else
           "You have no spell slots left. A long rest restores them." if not level else "")
    if why:
        return [error(why)]
    enc.smite_with, enc.smite = key, level
    hit = "weapon" if key == "ensnaring strike" else "melee"
    return [info(f"✨ Your next {hit} hit this turn will cast {name} (level {level} slot).",
                 f"PC will cast {name} on their next {hit} hit this turn (level {level} slot)")]


def _smite_spell(state: GameState, dice: Dice, t: Combatant) -> tuple[dict | None, list[Event]]:
    """The smite spell said beforehand (Searing Smite, Shining Smite, Ensnaring Strike) lands with this hit: the slot
    and bonus action go now."""
    ch, enc = state.character, state.encounter
    key, slot = enc.smite_with, enc.smite
    enc.smite_with, enc.smite = "", 0
    if enc.bonus_used or enc.slot_spell_cast or not ch.slots_left(slot) or "numbed" in ch.conditions:
        return None, [info(f"   [dim]{titled(key)} fizzles: no bonus action or slot left for it.[/dim]")]
    ch.slots_used[slot - 1] += 1
    enc.slot_spell_cast = enc.bonus_used = True
    if key in ("shining smite", "ensnaring strike"):
        return _concentration_smite(state, dice, t, key, slot)
    n = slot  # 1d6, and 1d6 more per slot level above 1
    t.flags["seared"] = ["until", n]
    return ({"expr": f"{n}d6", "type": "fire", "label": "searing smite"},
            [Event("combat", f"   🔥 [b #e0af68]Searing Smite![/] [dim](level {slot} slot)[/dim] {t.name} catches "
                             f"fire: {n}d6 at the start of each of its turns until it makes a CON save.",
                   f"PC casts Searing Smite (level {slot}) on {t.name}: it burns ({n}d6 fire a turn, CON save ends)")])


def _concentration_smite(state: GameState, dice: Dice, t: Combatant, key: str,
                         slot: int) -> tuple[dict | None, list[Event]]:
    """Shining Smite (2d6 radiant, and the target glows: attacks on it have Advantage) or Ensnaring Strike (a STR
    save, Advantage if it's Large or bigger, or vines Restrain it and deal 1d6 piercing at the start of each of its
    turns; it repeats the save at the end of each turn, standing in for breaking free): both last while you
    concentrate, up to a minute. Each deals 1d6 more per slot level above its own."""
    ch = state.character
    events = actions.drop_concentration(state)
    ch.concentration, ch.concentration_slot = key, slot
    actions.start_spell_timer(state, S.SPELLS[key].get("minutes"))
    if key == "shining smite":
        t.flags["outlined"] = ["spell", key]
        return ({"expr": f"{slot}d6", "type": "radiant", "label": "shining smite"},
                events + [Event("combat", f"   ✨ [b #e0af68]Shining Smite![/] [dim](level {slot} slot)[/dim] {t.name} "
                                          "glows: attacks against it have Advantage while you concentrate.",
                                f"PC casts Shining Smite (level {slot}) on {t.name}: it glows, attacks on it have "
                                "Advantage (concentration)")])
    big = t.size in ("large", "huge", "gargantuan")
    ev, ok = _monster_save(dice, t, "STR", ch.spell_dc, adv=1 if big else 0, magic=True)
    events += [Event("combat", f"   🌿 [b #e0af68]Ensnaring Strike![/] [dim](level {slot} slot)[/dim] Vines grasp at "
                               f"{t.name}.", f"PC casts Ensnaring Strike (level {slot}) on {t.name}"), ev]
    if ok or not _add_condition(t, "restrained"):
        events += actions.drop_concentration(state)
        return None, events + [Event("combat", f"   [dim]The vines shrivel away from {t.name}.[/dim]",
                                     f"{t.name} isn't ensnared")]
    t.save_ends["restrained"] = ["STR", ch.spell_dc, key]
    t.flags["ensnared"] = ["spell", key]
    return None, events + [Event("combat", f"   [#e0af68]{t.name} is restrained by the vines: {slot}d6 piercing at the "
                                           "start of each of its turns.[/] [dim](It repeats the save at the end of "
                                           "each of its turns.)[/dim]",
                                 f"{t.name} is restrained ({slot}d6 piercing a turn, STR save ends)")]


def _divine_smite(state: GameState, dice: Dice, t: Combatant, crit: bool) -> tuple[dict | None, list[Event]]:
    """After a melee hit: smite if the player said so beforehand, or (in the app) ask. Returns the damage part."""
    ch, enc = state.character, state.encounter
    if enc.smite_with and _voiceless(ch):  # (an invisible stalker's Vortex: no breath for the words)
        return None, [info(f"   [dim]The wind tears the words away: no {titled(enc.smite_with)} this time (it's still "
                           "ready for a later hit).[/dim]", "PC can't cast their smite spell in the Vortex")]
    if enc.smite_with:
        return _smite_spell(state, dice, t)
    options = smite_options(state)
    if not options:
        return None, []
    if enc.smite:
        slot = 0 if enc.smite == -1 else enc.smite
        if not any(lvl == slot for _, lvl in options):
            slot = options[0][1]
    else:
        evil = " (+1d8: it's " + t.ctype + ")" if t.ctype in ("undead", "fiend") else ""
        pick = actions.choose("✨ Divine Smite", f"You hit {t.name}{' — a critical hit, so the dice double' if crit else ''}. "
                              f"Smite it for 2d8 more radiant damage{evil}? A higher slot adds 1d8 per level. It "
                              "uses your bonus action.", [f"Smite: {label}" for label, _ in options] + ["Not now"],
                              default=len(options))
        if pick >= len(options):
            return None, []
        slot = options[pick][1]
    enc.smite = 0
    enc.bonus_used = True
    if slot:
        ch.slots_used[slot - 1] += 1
        enc.slot_spell_cast = True
    else:
        ch.spend_use("divine smite (free)")
    n = 2 + max(0, (slot or 1) - 1) + (1 if t.ctype in ("undead", "fiend") else 0)
    used = f"level {slot} slot" if slot else "free"
    return ({"expr": f"{n}d8", "type": "radiant", "label": "divine smite"},
            [Event("combat", f"   ✨ [b #e0af68]Divine Smite![/] [dim]({used})[/dim]",
                   f"PC casts Divine Smite ({used}) on {t.name}")])


def lay_on_hands(state: GameState, dice: Dice, who: str | None = None, amount: int | None = None) -> list[Event]:
    """Paladin: a bonus action. Heal yourself, a companion or anyone else you touch from a pool of 5 HP per level,
    or spend 5 to end Poisoned ("poison" as the amount, or when you're poisoned and at full HP). Someone in the
    story the game keeps no HP for gets the amount asked (5 if none), and the GM tells how it helps."""
    ch = state.character
    if ch.cls != "paladin":
        return [error("Lay on Hands is a paladin feature.")]
    pool = ch.uses_left("lay on hands")
    if not pool:
        return [error("Your Lay on Hands pool is empty. A long rest refills it.")]
    q = (who or "").lower().strip()
    ally = find_ally(state, q) if q and q not in ("me", "self", "myself") and not ch.name.lower().startswith(q) else None
    if q and not ally and q not in ("me", "self", "myself") and not ch.name.lower().startswith(q):
        other = " ".join(who.split())[:60]
        cure = amount == -1
        if cure and pool < 5:
            return [error("Ending Poisoned takes 5 points from the pool, and you have fewer left.")]
        want = 5 if cure else min(pool, max(1, amount or 5))
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
        ch.used["lay on hands"] = ch.used.get("lay on hands", 0) + want
        left = ch.uses_left("lay on hands")
        did = "the poison leaves them" if cure else f"healed by {want} HP"
        return [Event("info", f"🙌 [b]Lay on Hands[/b] [dim]({want} from the pool, {left} left)[/dim]",
                      f"PC uses Lay on Hands on {other} ({want} points, {left} left)"),
                info(f"   [#9ece6a]💚 {escape_markup(other[:1].upper() + other[1:])}: {did}.[/]",
                     f"{other}: {did} (the app keeps no HP for them; tell how it helps)")]
    hp, hp_max = (ally.hp, ally.hp_max) if ally else (ch.hp, ch.hp_max)
    cure = not ally and "poisoned" in ch.conditions and (amount == -1 or (amount is None and hp >= hp_max))
    if cure and pool < 5:
        return [error("Ending Poisoned takes 5 points from the pool, and you have fewer left.")]
    want = 5 if cure else min(pool, hp_max - hp) if amount is None else min(pool, max(1, amount))
    if not cure and hp >= hp_max:
        return [error(f"{ally.name} is already at full HP." if ally else "You're already at full HP.")]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    ch.used["lay on hands"] = ch.used.get("lay on hands", 0) + want
    left = ch.uses_left("lay on hands")
    head = Event("info", f"🙌 [b]Lay on Hands[/b] [dim]({want} from the pool, {left} left)[/dim]",
                 f"PC uses Lay on Hands ({want} points, {left} left)")
    if cure:
        return [head] + actions.cure_poison(state)
    return [head] + (heal_ally(state, ally, want) if ally else actions.heal_player(state, want))


def paladin_channel(state: GameState, power: str) -> list[Event]:
    """Paladin Channel Divinity: Divine Sense (a bonus action) or, for the Oath of Devotion, Sacred Weapon (free,
    with the Attack action)."""
    ch, enc = state.character, state.encounter
    if ch.cls != "paladin" or ch.level < 3:
        return [error("Channel Divinity is a paladin feature from level 3.")]
    if power == "sacred weapon" and ch.subclass != "devotion":
        return [error("Sacred Weapon is an Oath of Devotion feature.")]
    if not ch.uses_left("channel divinity"):
        return [error("No Channel Divinity left. A short rest brings one back.")]
    if power == "sacred weapon":
        w = ch.weapon if ch.weapon and "ranged" not in _weapon_stats(ch.weapon)["props"] else None
        if not w:
            return [error("Sacred Weapon blesses a melee weapon you're holding. Equip one first.")]
        if enc and not enc.is_player_turn:
            return [error("It's not your turn.")]
        if enc and enc.action_used and not enc.attack_action:
            return [error("Sacred Weapon comes with the Attack action, and you've used your action on something else.")]
        ch.spend_use("channel divinity")
        if "sacred weapon" not in ch.effects:
            ch.effects.append("sacred weapon")
        ch.effect_until["sacred weapon"] = state.clock + 10
        bonus = max(1, ch.mod("CHA"))
        return [info(f"☀ [b]Sacred Weapon![/b] Your {w} shines with holy light: +{bonus} to hit with it for 10 "
                     "minutes, and its hits can be radiant.", f"PC uses Sacred Weapon: +{bonus} to hit with their "
                     f"{w} for 10 minutes; it sheds bright light 20 ft")]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    ch.spend_use("channel divinity")
    return [info("👁 [b]Divine Sense[/b]: for 10 minutes you sense any celestial, fiend or undead within 60 feet, "
                 "and places blessed or desecrated.", "PC uses Divine Sense: tell them where any celestials, fiends "
                 "or undead within 60 feet are (and consecrated or desecrated ground), for the next 10 minutes")]


# ── Warlock ─────────────────────────────────────────────────────────────────

def magical_cunning(state: GameState) -> list[Event]:
    """Warlock (level 2): a 1-minute rite to get back half your Pact Magic slots (rounded up), once per long rest."""
    ch = state.character
    if ch.cls != "warlock" or ch.level < 2:
        return [error("Magical Cunning is a warlock feature (level 2).")]
    if state.encounter:
        return [error("Magical Cunning is a rite that takes a minute: not in the middle of a fight.")]
    if not ch.uses_left("magical cunning"):
        return [error("You've used Magical Cunning today. A short rest brings all your Pact Magic slots back.")]
    lvl = max(i + 1 for i, n in enumerate(ch.slots_max) if n)
    spent = ch.slots_used[lvl - 1]
    if not spent:
        return [error("Your Pact Magic slots are all there already.")]
    back = min(spent, (ch.slots_max[lvl - 1] + 1) // 2)
    ch.spend_use("magical cunning")
    ch.slots_used[lvl - 1] -= back
    state.advance(1)
    return [info(f"👁 [b]Magical Cunning[/b]: a minute's whispered rite, and {back} level {lvl} Pact Magic slot"
                 f"{'s come' if back > 1 else ' comes'} back.", f"PC uses Magical Cunning: {back} slot(s) back")]


# ── Monk ────────────────────────────────────────────────────────────────────

def _uncanny_metabolism(state: GameState, dice: Dice) -> list[Event]:
    """Monk (level 2): on rolling initiative, once per long rest, regain all Focus Points and heal (Martial Arts die
    + monk level)."""
    ch = state.character
    spent = ch.resource_max("focus points") - ch.uses_left("focus points")
    if (ch.cls != "monk" or ch.level < 2 or not ch.uses_left("uncanny metabolism") or ch.hp <= 0
            or (not spent and ch.hp >= ch.hp_max)):
        return []
    heal = f" and heal 1d{ch.ma_die} + {ch.level}" if ch.hp < ch.hp_max else ""
    if actions.choose("🌀 Uncanny Metabolism", f"Use Uncanny Metabolism? You get your {spent} spent Focus Point"
                      f"{'' if spent == 1 else 's'} back{heal}. (Once a day.)",
                      ["Use it", "Save it"], default=0) != 0:
        return []
    ch.spend_use("uncanny metabolism")
    ch.used["focus points"] = 0
    if ch.hp >= ch.hp_max:  # (no healing to roll)
        return [Event("info", "🌀 [b]Uncanny Metabolism[/b]: your Focus Points are back [dim](you're already at full "
                              "HP)[/dim]", "PC uses Uncanny Metabolism (Focus Points restored)")]
    r = dice.roll(f"1d{ch.ma_die}+{ch.level}")
    return [Event("roll", f"🌀 [b]Uncanny Metabolism[/b]: your Focus Points are back · {r.detail()} HP",
                  "PC uses Uncanny Metabolism (Focus Points restored)")] + actions.heal_player(state, r.total)


def _spend_focus(state: GameState, what: str, n: int = 1) -> str | None:
    """Spend Focus Points (a monk, level 2+, without armor or a shield). Returns an error, or None."""
    ch = state.character
    if ch.cls != "monk" or ch.level < 2:
        return f"{what} is a monk feature (level 2)."
    if not ch.martial_arts:
        return f"{what} only works without armor or a shield."
    if ch.uses_left("focus points") < n:
        return f"{what} needs {n} Focus Point{'s' if n > 1 else ''}, and you have {ch.uses_left('focus points')}. " \
               "A short rest brings them all back."
    return None


def martial_strikes(state: GameState, dice: Dice, target: str | None = None, flurry: bool = False) -> list[Event]:
    """Martial Arts: an Unarmed Strike as a bonus action. Flurry of Blows (1 Focus Point): two strikes (three from
    level 10), and with the Open Hand, each hit can topple, push or addle."""
    ch, enc = state.character, state.encounter
    if ch.cls != "monk" or not ch.martial_arts:
        return [error("Martial Arts is a monk's, without armor or a shield.")]
    if not enc:
        return [error("You're not in combat.")]
    if flurry:
        err = _spend_focus(state, "Flurry of Blows")
        if err:
            return [error(err)]
    t = _target(state, target)
    if isinstance(t, Event):
        return [t]
    if t.range == "far":
        return [error(f"{t.name} is out of reach. Move in first (/move {t.name.lower()}).")]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    events: list[Event] = []
    if flurry:
        ch.spend_use("focus points")
        left = ch.uses_left("focus points")
        events.append(info(f"👊 [b]Flurry of Blows![/b] [dim]({left} Focus Point{'' if left == 1 else 's'} left)[/dim]",
                           "PC uses Flurry of Blows"))
    for _ in range((3 if ch.level >= 10 else 2) if flurry else 1):
        if not t.active:
            t = next((e for e in enc.close_enemies() if e.active), None)
            if not t:
                break
        t, more = _redirect(state, t)
        events += more
        enc.last_target = t.id
        events += _resolve_player_attack(state, dice, t, "unarmed strike", False, tag="flurry" if flurry else "")
    return events + _check_end(state)


def monk_technique(state: GameState, kind: str) -> list[Event]:
    """Patient Defense (Disengage and Dodge) or Step of the Wind (Disengage and Dash) for 1 Focus Point, as a
    bonus action. (Without a point, /disengage or /dash is the free version.)"""
    ch, enc = state.character, state.encounter
    what = {"patient defense": "Patient Defense", "step of the wind": "Step of the Wind"}[kind]
    if not enc:
        return [error("That only matters in combat.")]
    err = _spend_focus(state, what) or _spend(state, "bonus")
    if err:
        return [error(err)]
    ch.spend_use("focus points")
    enc.disengaged = True
    if kind == "patient defense":
        enc.dodging = True
        how = "you Disengage and Dodge: attacks against you have Disadvantage until your next turn, and moving " \
              "away won't provoke"
    else:
        enc.moves_left += 1
        how = "you Disengage and Dash: you can move once more, and moving away won't provoke"
    return [info(f"💨 [b]{what}![/b] As a bonus action, {how}. [dim]({ch.uses_left('focus points')} Focus Points "
                 "left)[/dim]", f"PC uses {what}")]


def wholeness_of_body(state: GameState, dice: Dice) -> list[Event]:
    """Warrior of the Open Hand (level 6): a bonus action to heal (Martial Arts die + WIS)."""
    ch, enc = state.character, state.encounter
    if ch.subclass != "open hand" or ch.level < 6:
        return [error("Wholeness of Body is a Warrior of the Open Hand feature (monk level 6).")]
    if not ch.uses_left("wholeness of body"):
        return [error("No Wholeness of Body left. A long rest brings it back.")]
    if ch.hp >= ch.hp_max:
        return [error("You're already at full HP.")]
    if enc:
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
    ch.spend_use("wholeness of body")
    r = dice.roll(f"1d{ch.ma_die}{signed(ch.mod('WIS'))}")
    return [Event("roll", f"🌿 [b]Wholeness of Body[/b] · {r.detail()}", "PC uses Wholeness of Body")] + \
        actions.heal_player(state, max(1, r.total))


def _open_hand(state: GameState, dice: Dice, t: Combatant) -> list[Event]:
    """Open Hand Technique: a Flurry of Blows hit can topple (DEX save or Prone), push (STR save or 15 feet away)
    or addle it (no opportunity attacks until its turn)."""
    ch = state.character
    dc = 8 + ch.mod("WIS") + ch.prof
    options = [f"Topple: DEX save or it falls Prone (DC {dc})", f"Push: STR save or it's pushed out of reach (DC {dc})",
               "Addle: it can't make opportunity attacks until its turn", "Nothing"]
    pick = actions.choose("✋ Open Hand Technique", f"Your Flurry of Blows hit {t.name}. Add a technique?", options,
                          default=0)
    if pick == 3:
        return []
    if pick == 2:
        t.reaction_used = True
        return [Event("combat", f"   ✋ Addled: {t.name} can't make opportunity attacks until its turn.",
                      f"{t.name} is addled (no opportunity attacks)")]
    ev, ok = _monster_save(dice, t, "DEX" if pick == 0 else "STR", dc)
    how = "Topple: knocked Prone" if pick == 0 else "Push: shoved 15 feet away"
    events = [Event("combat", f"   ✋ {how.split(':')[0]}!", f"PC uses Open Hand Technique ({how} on a failed save)"),
              ev]
    if ok:
        return events
    if pick == 0 and _add_condition(t, "prone"):
        events.append(Event("combat", f"   ✋ [#e0af68]{t.name} is knocked Prone.[/]", f"{t.name} is prone"))
    elif pick == 1 and t.range == "close":
        t.range = "far"
        events.append(Event("combat", f"   ✋ {t.name} is thrown back 15 feet, out of your reach.", f"{t.name} pushed"))
    return events


def _stunning_strike(state: GameState, dice: Dice, t: Combatant) -> list[Event]:
    """Monk (level 5): once a turn, after a hit with a monk weapon or an unarmed strike, 1 Focus Point: CON save or
    Stunned until the start of your next turn; on a success, its next attacker has Advantage."""
    ch, enc = state.character, state.encounter
    if (not enc.is_player_turn or enc.once.get("stunning strike") == enc.turns_begun or not ch.martial_arts
            or not ch.uses_left("focus points") or "stunned" in t.conditions or "stunned" in t.condition_immune):
        return []
    dc = 8 + ch.mod("WIS") + ch.prof
    left = ch.uses_left("focus points")
    armed = enc.once.get("stun armed") == enc.turns_begun  # (/features stunning strike, or the GM, beforehand)
    if not armed and actions.choose("💫 Stunning Strike", f"You hit {t.name}. Spend a Focus Point ({left} left) on a Stunning "
                      f"Strike? It makes a CON save (DC {dc}) or is Stunned until your next turn: it can't act, and "
                      "attacks against it have Advantage.", ["Stunning Strike", "Not now"], default=1) != 0:
        return []
    enc.once_per_turn("stunning strike")
    ch.spend_use("focus points")
    ev, ok = _monster_save(dice, t, "CON", dc)
    events = [Event("info", "   💫 [b]Stunning Strike![/b]", "PC uses Stunning Strike"), ev]
    if ok:
        _flag(state, t, "reeling", "start")
        events.append(Event("combat", f"   {t.name} reels: the next attack against it has Advantage.",
                            f"{t.name} shrugs off the stun (next attack against it has advantage)"))
    elif _add_condition(t, "stunned", 1):
        events.append(Event("combat", f"   [#e0af68]{t.name} is Stunned until your next turn![/]", f"{t.name} stunned"))
        if _holding(state, t):
            events += actions.release_grapple(state)
    return events


def arm_stunning_strike(state: GameState) -> list[Event]:
    """Say beforehand that your next monk hit this turn is a Stunning Strike (the app otherwise asks after a hit)."""
    ch, enc = state.character, state.encounter
    if ch.cls != "monk" or ch.level < 5:
        return [error("Stunning Strike is a monk feature (level 5).")]
    if not enc or not enc.is_player_turn:
        return [error("You can use Stunning Strike on your turn in a fight.")]
    err = _spend_focus(state, "Stunning Strike")
    if err:
        return [error(err)]
    if enc.once.get("stunning strike") == enc.turns_begun:
        return [error("You've already used Stunning Strike this turn.")]
    enc.once["stun armed"] = enc.turns_begun
    return [info("💫 Your next hit this turn will be a Stunning Strike (1 Focus Point).",
                 "PC readies a Stunning Strike: call player_attack; a hit uses it")]


def _deflect_attacks(state: GameState, dice: Dice, m: Combatant, atk: dict, dealt: list) -> list[Event]:
    """Monk (level 3): a reaction when a bludgeoning, piercing or slashing attack hits: 1d10 + DEX + monk level less
    damage. If that brings it to 0, 1 Focus Point redirects it: 2 Martial Arts dice + DEX (DEX save)."""
    ch, enc = state.character, state.encounter
    kinds = {kind for _, kind in dealt}
    if (ch.cls != "monk" or ch.level < 3 or enc.reaction_used or rules.cannot_act(ch.conditions) or ch.hp <= 0
            or not kinds & {"bludgeoning", "piercing", "slashing"} or not sum(a for a, _ in dealt)):
        return []
    enc.reaction_used = True
    r = dice.roll(f"1d10+{ch.mod('DEX') + ch.level}")
    cut = r.total
    for i, (a, kind) in enumerate(dealt):
        take = min(a, cut)
        dealt[i] = (a - take, kind)
        cut -= take
    events = [Event("roll", f"   🖐 [b]Deflect Attacks[/b] · {r.detail()} less damage", "PC uses Deflect Attacks")]
    if sum(a for a, _ in dealt) or not ch.uses_left("focus points") or not m.active or not ch.martial_arts:
        return events
    dc = 8 + ch.mod("WIS") + ch.prof
    if actions.choose("🖐 Deflect Attacks", f"You caught all of {m.name}'s {_an(atk)}! Spend a Focus Point "
                      f"({ch.uses_left('focus points')} left) to send it back? {m.name} makes a DEX save (DC {dc}) or "
                      f"takes 2d{ch.ma_die}{signed(ch.mod('DEX'))}.", ["Send it back", "Not now"], default=1) != 0:
        return events
    ch.spend_use("focus points")
    ev, ok = _monster_save(dice, m, "DEX", dc)
    events += [Event("combat", f"   🖐 You send the {_an(atk).lower()} back at {m.name} (1 Focus Point)",
                     f"PC spends a Focus Point to send {m.name}'s {_an(atk).lower()} back at it (DEX save)"), ev]
    if not ok:
        back = dice.roll(_hurt(state, f"2d{ch.ma_die}{signed(ch.mod('DEX'))}"))
        events.append(Event("roll", f"   🖐 You send it back · {back.detail()} {atk['type']}"))
        events += damage_monster(state, dice, m, {atk["type"]: max(0, back.total)})
    return events


# ── Druid ───────────────────────────────────────────────────────────────────

SIZES = ("tiny", "small", "medium", "large", "huge", "gargantuan")


def wild_shape_forms(ch) -> list[str]:
    """The beasts this druid can become: no flyers, and up to the Challenge Rating for their level."""
    top = C._by_level(C.WILD_SHAPE_CR, ch.level, 0)
    return [k for k, v in C.WILD_SHAPES.items() if v["cr"] <= top]


def _form_label(key: str) -> str:
    v = C.WILD_SHAPES[key]
    attacks = " and ".join(dict.fromkeys(f"{a['name'].lower()} {a['damage']}" for a in v["attacks"]))
    n = len(v["attacks"])
    return f"{titled(key)}: AC {v['ac']}, speed {v['speed']}, {f'{n} attacks: ' if n > 1 else ''}{attacks}"


def wild_shape(state: GameState, dice: Dice, form: str | None = None) -> list[Event]:
    """Druid (level 2): a bonus action. Become a beast for hours (half your druid level), with temporary HP equal
    to your druid level; your own HP, INT, WIS and CHA stay. 'end' returns to your own form (a bonus action)."""
    ch, enc = state.character, state.encounter
    if ch.cls != "druid" or ch.level < 2:
        return [error("Wild Shape is a druid feature (level 2).")]
    q = " ".join((form or "").lower().split())
    if q in ("end", "stop", "leave", "off", "revert", "back", "human", "normal", "me", "myself"):
        if "wild shape" not in ch.effects:
            return [error("You're already in your own form.")]
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
        return actions.end_wild_shape(state)
    forms = wild_shape_forms(ch)
    if q:
        key = next((k for k in C.WILD_SHAPES if k == q or k.startswith(q) or q in k), None)
        if not key:
            return [error(f"No beast form '{form}'. You can become: {', '.join(titled(f) for f in forms)}.")]
        if key not in forms:
            return [error(f"A {key} is too mighty for you yet (you can take forms up to Challenge Rating "
                          f"{C._by_level(C.WILD_SHAPE_CR, ch.level, 0):g}). You can become: "
                          f"{', '.join(titled(f) for f in forms)}.")]
    else:
        pick = actions.choose("🐾 Wild Shape", "Which beast do you become? You keep your own HP and gain "
                              f"{ch.level} temporary HP; you take its body and attacks, but can't cast spells.",
                              [_form_label(f) for f in forms] + ["Not now"], default=0)
        if pick >= len(forms):
            return [info("[dim]You stay in your own form.[/dim]")]
        key = forms[pick]
    events: list[Event] = []
    if not ch.uses_left("wild shape"):
        slot = next((lvl for lvl in range(1, 10) if ch.slots_left(lvl)), None)
        if ch.level < 5 or not slot or (enc and enc.once.get("wild resurgence") == enc.turns_begun):
            return [error("No Wild Shape left. A short rest brings one back.")]
        ch.slots_used[slot - 1] += 1  # Wild Resurgence: a spell slot buys another use, once a turn
        ch.used["wild shape"] -= 1
        if enc:
            enc.once_per_turn("wild resurgence")
        events.append(info(f"🌿 Wild Resurgence: you spend a level {slot} spell slot for another Wild Shape.",
                           f"PC spends a level {slot} slot on a use of Wild Shape"))
    err = _spend(state, "bonus")
    if err:
        if events:  # (put the slot back)
            ch.slots_used[slot - 1] -= 1
            ch.used["wild shape"] += 1
        return [error(err)]
    ch.spend_use("wild shape")
    ch.shape = key
    if "wild shape" not in ch.effects:
        ch.effects.append("wild shape")
    hours = max(1, ch.level // 2)
    ch.effect_until["wild shape"] = state.clock + 60 * hours
    v = C.WILD_SHAPES[key]
    events.append(info(f"🐾 [b #9ece6a]Wild Shape![/] You become a {key}: AC {ch.ac}, speed {ch.speed} ft. "
                       f"[dim]({ch.uses_left('wild shape')} use{'s' if ch.uses_left('wild shape') != 1 else ''} left; "
                       f"up to {hours} hour{'s' if hours > 1 else ''}; no spells in this form)[/dim]",
                       f"PC uses Wild Shape and becomes a {key} (AC {ch.ac}, STR {v['abilities'][0]}, DEX "
                       f"{v['abilities'][1]}, CON {v['abilities'][2]}, speed {ch.speed}); they keep their own HP, "
                       "INT, WIS and CHA, and can't cast spells"))
    events += actions.gain_temp_hp(state, ch.level, "Wild Shape")
    return events


def _beast_attack(state: GameState, dice: Dice, t: Combatant) -> list[Event]:
    """An attack from the druid's beast form: its own attack bonus and damage (and Multiattack)."""
    ch, enc = state.character, state.encounter
    form = ch.form_data
    if t.range == "far":
        return [error(f"{t.name} is out of reach of your {ch.form} body. Move in first (/move {t.name.lower()}).")]
    err = _spend(state, "attack")
    if err:
        return [error(err)]
    attacks = form["attacks"]
    atk = attacks[min(len(attacks) - 1, max(0, ch.attacks_per_action - 1 - enc.attacks_left))]
    t, events = _redirect(state, t)
    enc.last_target = t.id
    sources = [rules.condition_effect(ch.conditions, "attack"), _off_balance(state),
               rules.attacked_effect(seen(ch, t.conditions), True), _outlined(t)]
    sources.append(_str_test(ch, "STR"))  # (a beast's bite or claws are Strength attacks)
    why = []
    drag = _water_drag(enc, hero_swims(ch), False, atk["type"])
    if drag:
        sources.append(drag)
        why.append(drag_why(False))
    if "pack tactics" in form.get("traits", []) and enc.active_allies():
        sources.append(1)
        why.append("pack tactics")
    for flag, label in (("vexed", "vex"), ("guided", "guiding bolt")):
        if flag in t.flags:
            del t.flags[flag]
            sources.append(1)
            why.append(label)
    ac, covered = _ac_against(t)
    r, notes = d20_test(state, dice, [(atk["name"], atk["bonus"])], rules.combine(*sources), target=ac, attack=True,
                        label=f"Your {_an(atk).lower()} attack on {t.name}")
    crit = r.natural == 20
    hit = crit or (r.natural != 1 and r.total >= ac)
    hit, ac, shielded = _shield_up(t, r, ac, hit, crit)
    covered += " (Shield +5)" if shielded else ""
    hit, ac, parried = _parry(t, r, ac, hit, crit, state)
    shielded += parried + _riposte(state, dice, t, parried)
    if hit:  # (a cloaker's Phantasms)
        hit, mirrored = _mirror_image(state, dice, t)
        shielded, crit = shielded + mirrored, crit and hit
    crit = crit or (hit and rules.auto_crit(t.conditions, True))
    note = f" [dim]({', '.join(why)})[/dim]" if why else ""
    events.append(Event("roll", with_notes(f"🐾 [b]{_an(atk)}[/b] → {t.name} · {r.detail()} vs AC {ac}{covered} · "
                                           f"{CRIT if crit else HIT if hit else MISS}{note}", notes),
                        gm_notes(f"PC ({ch.form}) attacks {t.name} with its {_an(atk).lower()}: "
                                 f"{'crit' if crit else 'hit' if hit else 'miss'}", notes)))
    events += shielded
    events += _reveal(state)
    if not hit:
        return events + _check_end(state)
    parts = [{"expr": atk["damage"], "type": atk["type"]}]
    if atk.get("poison"):
        parts.append({"expr": atk["poison"], "type": "poison"})
    parts += [{"expr": x[0], "type": x[1]} for x in atk.get("extra", [])]  # (a form from a spell: a monster's bite)
    parts += _on_hit_extras(state, t, {}, r, weapon=False)
    totals, detail = _roll_parts(dice, parts, crit)
    events.append(Event("roll", f"   🎲 Damage · {detail}{_weaken(state, dice, totals)}"))
    events += damage_monster(state, dice, t, totals, crit=crit, melee=True)  # (a beast's bite or claws)
    big = atk.get("prone")
    if big and t.active and SIZES.index(t.size if t.size in SIZES else "medium") <= SIZES.index(big) \
            and _add_condition(t, "prone"):
        events.append(Event("combat", f"   {t.name} is knocked Prone.", f"{t.name} is prone"))
    return events + _check_end(state)


def lands_aid(state: GameState, dice: Dice, targets: list[str] | None = None, heal: str | None = None) -> list[Event]:
    """Circle of the Land (level 3): a Magic action and a use of Wild Shape. Flowers and thorns in a 10-foot sphere:
    each enemy in it makes a CON save, 2d6 necrotic (half on a save), and one creature there regains 2d6 HP."""
    ch, enc = state.character, state.encounter
    if ch.subclass != "land":
        return [error("Land's Aid is a Circle of the Land feature (druid level 3).")]
    if not enc:
        return [error("There's nothing to strike. (Outside a fight, the GM can narrate it.)")]
    if not ch.uses_left("wild shape"):
        return [error("Land's Aid takes a use of Wild Shape, and you have none left. A short rest brings one back.")]
    if ch.form_mute:
        return [error("Land's Aid is magic: return to your own form first.")]
    chosen = []
    for q in targets or []:
        t = _target(state, q, hostile=False)
        if isinstance(t, Event):
            return [t]
        if t not in chosen:
            chosen.append(t)
    if not chosen:  # a 10-foot sphere: the enemies around the one in reach (or the nearest group)
        pool = enc.close_enemies() or enc.far_enemies()
        chosen = [e for e in pool if e.active][:3]
    if not chosen:
        return [error("There's nothing to target.")]
    patient = find_ally(state, heal) if heal and heal.lower() not in ("me", "self", "myself") else None
    err = _spend(state, "action", magic=True)
    if err:
        return [error(err)]
    ch.spend_use("wild shape")
    n = 2 + (ch.level >= 10) + (ch.level >= 14)
    dmg = dice.roll(_hurt(state, f"{n}d6"))
    events = [Event("info", f"🌸 [b]Land's Aid[/b] [dim](CON save DC {ch.spell_dc})[/dim]",
                    f"PC uses Land's Aid on {', '.join(t.name for t in chosen)}"),
              Event("roll", f"   🎲 Necrotic · {dmg.detail()}")]
    for t in chosen:
        ev, ok = _monster_save(dice, t, "CON", ch.spell_dc, magic=True)
        events.append(ev)
        events += damage_monster(state, dice, t, {"necrotic": dmg.total // 2 if ok else dmg.total})
    r = dice.roll(f"{n}d6")
    events.append(Event("roll", f"   🌸 Healing · {r.detail()}"))
    events += heal_ally(state, patient, r.total) if patient else actions.heal_player(state, r.total)
    return events + _check_end(state)


def _for_mate(state: GameState, key: str, targets: list[str] | None) -> bool:
    """A buff cast on the other of the hero and their partner (named as its target)."""
    mate = backup.other(state) if state.the_partner else None
    said = " ".join(targets or []).lower().strip().removeprefix("on ")
    return bool(mate and key in OTHER_BUFFS and said and mate.name.lower().startswith(said))


def _buff_mate(state: GameState, key: str, sp: dict, choice: str | None) -> list[Event]:
    """The buff goes on the other one. A concentration one lasts while the caster keeps it up (dropping it ends
    theirs too: actions.drop_concentration)."""
    from . import voice
    mate = backup.other(state)
    if key not in mate.effects:
        mate.effects.append(key)
    if sp.get("concentration"):
        mate.choices[f"{key} from"] = state.character.name
    elif sp.get("minutes"):
        mate.effect_until[key] = state.clock + sp["minutes"]
    if choice:
        mate.choices[key] = choice.lower()
    if key == "greater invisibility" and "invisible" not in mate.conditions:
        mate.conditions.append("invisible")
        mate.hide_invisible = False
    line = Event("info", f"   ✨ {escape_markup(mate.name)}: {S.desc(key)}" + (f" ({choice})" if choice else ""),
                 f"{mate.name} is under {titled(key)} (cast by {state.character.name})")
    return voice.about([line], mate.name, mate.pronouns)


def _use_giant_ancestry(ch, t: Combatant) -> bool:
    fire = ch.lineage == "fire"
    name, extra = ("Fire's Burn", "1d10 fire damage") if fire else ("Frost's Chill", "1d6 cold damage and slow it")
    left = ch.uses_left("giant ancestry")
    return actions.choose(f"{'🔥' if fire else '❄'} {name}",
                          f"You hit {t.name}. Use {name} to add {extra}? You have {left} use{'s' if left > 1 else ''} "
                          "left until a long rest.", [f"Use {name}", "Save it"]) == 0


def _cunning_strike(state: GameState, t: Combatant) -> str | None:
    """Rogue (level 5): trade 1d6 of Sneak Attack for a trick. Returns trip, withdraw, poison or None."""
    ch, enc = state.character, state.encounter
    if ch.cls != "rogue" or ch.level < 5:
        return None
    dc = 8 + ch.mod("DEX") + ch.prof
    options = []
    if t.size not in ("huge", "gargantuan"):
        options.append(("trip", f"Trip: it makes a DC {dc} DEX save or falls prone"))
    if enc.close_enemies():
        options.append(("withdraw", "Withdraw: you slip out of reach without opportunity attacks"))
    if ch.find_item("poisoner's kit"):
        options.append(("poison", f"Poison: it makes a DC {dc} CON save or is poisoned for a minute"))
    if not options:
        return None
    labels = [label.split(":")[0] for _, label in options] + ["Just the damage"]
    body = (f"Your Sneak Attack hits {t.name}. Give up 1d6 of its damage for a Cunning Strike?\n"
            + "\n".join(f"• {label}" for _, label in options))
    pick = actions.choose("🗡 Cunning Strike", body, labels, default=len(options))
    return options[pick][0] if pick < len(options) else None


def _apply_cunning_strike(state: GameState, dice: Dice, t: Combatant, effect: str) -> list[Event]:
    ch, enc = state.character, state.encounter
    dc = 8 + ch.mod("DEX") + ch.prof
    if effect == "withdraw":
        for e in enc.close_enemies():
            e.range = "far"
            if "grappled" in e.conditions:
                _clear_condition(e, "grappled")
        return [Event("combat", "   🗡 Cunning Strike (Withdraw): you slip out of reach, and no one gets a free "
                                "swing.", "PC withdraws out of reach (Cunning Strike)")]
    if not t.active:
        return []
    save, cond = ("DEX", "prone") if effect == "trip" else ("CON", "poisoned")
    ev, ok = _monster_save(dice, t, save, dc)
    events = [Event("combat", f"   🗡 Cunning Strike ({effect.title()}) → {t.name}"), ev]
    if not ok and _add_condition(t, cond, 10 if cond == "poisoned" else None):
        events.append(Event("combat", f"   [#e0af68]{t.name} is {cond}.[/]", f"{t.name} is {cond}"))
    return events


def _on_hit_extras(state: GameState, t: Combatant, w: dict, r, weapon: bool) -> list[dict]:
    """Extra damage that rides on a hit: Hunter's Mark, Colossus Slayer, Sneak Attack, Giant Ancestry."""
    ch, enc = state.character, state.encounter
    parts = []
    if weapon and (ch.under("enlarge/reduce") or "enlarge" in ch.potions):  # (Enlarge: +1d4)
        parts.append({"expr": "1d4", "type": w.get("type", "bludgeoning"), "label": "enlarged"})
    if "curse:wither" in t.flags:  # (Bestow Curse)
        parts.append({"expr": "1d8", "type": "necrotic", "label": "your curse"})
    if ch.marked == t.id and ch.concentration in MARKS:
        die = "1d10" if ch.cls == "ranger" and ch.level >= 20 else "1d6"
        parts.append({"expr": die, "type": MARKS[ch.concentration], "label": ch.concentration})
    if ch.concentration == "conjure minor elementals" and t.range == "close":  # (within its 15 feet)
        parts.append({"expr": f"{2 + max(0, ch.concentration_slot - 4)}d8",
                      "type": _best_type(t, ["acid", "cold", "fire", "lightning"], "fire"),
                      "label": "minor elementals"})
    if not weapon:
        return parts
    if "divine favor" in ch.effects:
        parts.append({"expr": "1d4", "type": "radiant", "label": "divine favor"})
    if ch.cls == "paladin" and ch.level >= 11 and t.range == "close" and "ranged" not in w["props"]:
        parts.append({"expr": "1d8", "type": "radiant", "label": "radiant strikes"})
    if ch.subclass == "hunter" and t.hp < t.hp_max and enc.once_per_turn("colossus slayer"):
        parts.append({"expr": "1d8", "type": w["type"], "label": "colossus slayer"})
    finesse_or_ranged = "finesse" in w["props"] or "ranged" in w["props"]
    # Sneak Attack: advantage, or an ally next to the target (and no disadvantage). Companions stand with you.
    beside = t.range == "close" and bool(enc.active_allies()) and r.advantage != -1
    if ch.sneak_attack_dice and finesse_or_ranged and (r.advantage == 1 or beside) and enc.once_per_turn("sneak attack"):
        n, effect = ch.sneak_attack_dice, _cunning_strike(state, t)
        parts.append({"expr": f"{n - (1 if effect else 0)}d6", "type": w["type"], "label": "sneak attack",
                      "cunning": effect})
    if ch.species == "goliath" and ch.lineage in ("fire", "frost") and ch.uses_left("giant ancestry") \
            and enc.once.get("giant ancestry") != enc.turns_begun and _use_giant_ancestry(ch, t) \
            and enc.once_per_turn("giant ancestry") and ch.spend_use("giant ancestry"):
        parts.append({"expr": "1d10" if ch.lineage == "fire" else "1d6",
                      "type": "fire" if ch.lineage == "fire" else "cold",
                      "label": "Fire's Burn" if ch.lineage == "fire" else "Frost's Chill"})
        if ch.lineage == "frost":
            _flag(state, t, "slowed", "start")
    return parts


def _mastery(state: GameState, dice: Dice, t: Combatant, wname: str, mastery: str, ab: str,
             dealt: bool) -> list[Event]:
    """Apply a weapon's mastery property after a hit."""
    ch = state.character
    if mastery == "sap":
        _flag(state, t, "sapped", "start")
        return [Event("combat", f"   🌀 Sap: {t.name} has disadvantage on its next attack.", f"{t.name} sapped")]
    if mastery == "slow" and dealt:
        _flag(state, t, "slowed", "start")
        return [Event("combat", f"   🐌 Slow: {t.name}'s speed drops by 10 feet until your next turn.", f"{t.name} slowed")]
    if mastery == "vex" and dealt:
        _flag(state, t, "vexed", "end")
        return [Event("combat", f"   🎯 Vex: you have advantage on your next attack against {t.name}.", f"{t.name} vexed")]
    if mastery == "push" and t.range == "close":
        left = state.encounter.attacks_left if state.encounter else 0
        more = (f" You have {left} more attack{'s' if left > 1 else ''} this turn, and you'd have to move back in "
                "to use them up close." if left else "")
        if actions.choose("💨 Push", f"Your {titled(wname)} hit {t.name}. Push it 10 feet away, out of your reach?\n"
                          "That's good for getting away from it or shooting it next, and bad if you want to keep "
                          f"hitting it up close.{more}", ["Push it away", "Leave it in reach"]) != 0:
            return []
        t.range = "far"
        return [Event("combat", f"   💨 Push: you drive {t.name} 10 feet back, out of your reach.", f"{t.name} pushed away")]
    if mastery == "topple":
        dc = 8 + ch.mod(ab) + ch.prof
        ev, ok = _monster_save(dice, t, "CON", dc)
        events = [Event("combat", f"   ⤵ Topple: {t.name} must keep its feet."), ev]
        if not ok and _add_condition(t, "prone"):
            events.append(Event("combat", f"   [#e0af68]{t.name} is knocked prone.[/]", f"{t.name} is prone"))
        return events
    return []


def _reveal(state: GameState) -> list[Event]:
    """Attacking, casting or dealing damage gives away a hidden player, and ends Invisibility and Sanctuary."""
    ch, events = state.character, []
    if actions.end_hiding(state):
        events.append(info("[dim]You're no longer hidden.[/dim]", "PC is no longer hidden"))
    if "invisibility" in ch.effects:
        actions.drop_concentration(state)
        events.append(info("[#bb9af7]You flicker back into sight: Invisibility ends.[/]", "PC's Invisibility ends"))
    if ch.potions.pop("invisibility", None) is not None:  # (a Potion of Invisibility)
        if "invisible" in ch.conditions and not ch.hide_invisible and ch.concentration != "greater invisibility":
            ch.conditions.remove("invisible")
            ch.condition_timers.pop("invisible", None)
        events.append(info("[#bb9af7]You flicker back into sight: your Potion of Invisibility ends.[/]",
                           "PC's Potion of Invisibility ends"))
    if "sanctuary" in ch.effects:
        ch.effects.remove("sanctuary")
        ch.effect_until.pop("sanctuary", None)
        events.append(info("[#bb9af7]Your Sanctuary ward fades.[/]", "PC's Sanctuary ends"))
    return events


def _sanctuary_holds(state: GameState, dice: Dice, m: Combatant) -> tuple[bool, list[Event]]:
    """Sanctuary: a monster about to attack the warded player makes a WIS save. True if it fails (it can't)."""
    ch = state.character
    if "sanctuary" not in ch.effects:
        return False, []
    ev, ok = _monster_save(dice, m, "WIS", ch.spell_dc, magic=True)
    if ok:
        return False, [ev, Event("combat", f"   {m.name} shrugs off your Sanctuary ward.", f"{m.name} resists Sanctuary")]
    return True, [ev, Event("combat", f"   [#9ece6a]{m.name} can't bring itself to strike you (Sanctuary).[/]",
                            f"{m.name} can't attack the PC (Sanctuary)")]


# ── Unarmed strikes, escaping ───────────────────────────────────────────────

def unarmed_strike(state: GameState, dice: Dice, t: Combatant, option: str) -> list[Event]:
    """2024 Unarmed Strike: damage, grapple or shove (knock prone, or push away). Replaces one attack."""
    ch, enc = state.character, state.encounter
    if option not in ("damage", "grapple", "shove", "push"):
        return [error("Unarmed strike options: damage, grapple, shove (knock prone) or push.")]
    if t.range != "close":
        return [error(f"{t.name} is out of reach. Move in first (/move {t.name}).")]
    err = _spend(state, "attack")
    if err:
        return [error(err)]
    enc.last_target = t.id
    if option == "damage":
        return _resolve_player_attack(state, dice, t, "unarmed strike", False) + _check_end(state)
    dc = 8 + ch.mod("STR") + ch.prof
    enc.rage_fed = True  # (forcing a save keeps a Rage going)
    ab = "STR" if t.save_bonus("STR") >= t.save_bonus("DEX") else "DEX"  # it picks its better save
    label = {"grapple": "Grapple", "shove": "Shove", "push": "Shove (push)"}[option]
    events = [Event("info", f"💪 [b]{label}[/b] → {t.name} [dim](it saves against DC {dc})[/dim]", f"PC tries to {option} {t.name}")]
    ev, ok = _monster_save(dice, t, ab, dc)
    events.append(ev)
    events += _reveal(state)
    if ok:
        return events
    if option == "grapple":
        if _add_condition(t, "grappled"):
            events.append(Event("combat", f"   [#e0af68]You grab {t.name}! It's grappled and can't move away.[/]",
                                f"{t.name} is grappled by the PC (escape DC {dc})"))
        else:
            events.append(Event("combat", f"   {t.name} can't be grabbed: there's nothing to get hold of.",
                                f"{t.name} is immune to being grappled"))
    elif option == "shove":
        if _add_condition(t, "prone"):
            events.append(Event("combat", f"   [#e0af68]{t.name} is knocked prone.[/]", f"{t.name} is prone"))
        else:
            events.append(Event("combat", f"   {t.name} can't be knocked down.", f"{t.name} is immune to prone"))
    else:
        t.range = "far"
        events.append(Event("combat", f"   {t.name} stumbles back out of your reach.", f"{t.name} pushed away"))
    return events


def escape(state: GameState, dice: Dice) -> list[Event]:
    """Break a grapple (action: Athletics or Acrobatics vs the escape DC) or hack out of a web (an attack)."""
    ch = state.character
    held = ch.grappled_by
    leech = next((e for e in state.encounter.active_enemies() if "attached" in e.flags), None) \
        if state.encounter else None
    if "burning" in ch.conditions:  # (stop, drop and roll: the fire first, held or not)
        err = _spend(state, "action")
        if err:
            return [error(err)]
        events = actions.set_condition(state, "burning", False)
        if "prone" not in ch.conditions:
            ch.conditions.append("prone")
        return [Event("combat", "You throw yourself down and roll, smothering the flames. [dim](Prone: standing "
                                "takes half your movement.)[/dim]", "PC puts out the fire (now prone)")] + events
    if "wounded" in ch.conditions and not held and not leech and not _engulfed(state):  # (stanching an infernal
        err = _spend(state, "action")  # wound: an action and a Wisdom (Medicine) check)
        if err:
            return [error(err)]
        dc = ch.condition_timers.get("wounded", {}).get("medicine", 12)
        events, ok = actions.ability_check(state, dice, "medicine", dc, 0)
        return events + (actions.set_condition(state, "wounded", False) if ok else [])
    cube = _engulfed(state)
    if cube and not held:  # (hauling yourself out of a gelatinous cube: an action, Strength (Athletics))
        err = _spend(state, "action")
        if err:
            return [error(err)]
        dc = next(s["swallow"]["engulf"] for s in cube.specials if (s.get("swallow") or {}).get("engulf"))
        events, ok = actions.ability_check(state, dice, "athletics", dc, 0)
        return events + (free_swallowed(state, f"You haul yourself out of {cube.name}.", prone=False) if ok else [])
    if not held and leech:  # (pulling a stirge off: an action, no roll; a darkmantle: a Strength check)
        err = _spend(state, "action")
        if err:
            return [error(err)]
        grip, events = leech.flags["attached"][1], []
        if isinstance(grip, dict):
            events, ok = actions.ability_check(state, dice, "athletics", grip["dc"], 0)
            if not ok:
                return events
        return events + [Event("combat", f"You tear {leech.name} off you.", f"PC pulls {leech.name} off (no "
                                                                            "longer attached)")] + _detach(state, leech)
    if not held:
        return [error("Nothing is holding you.")]
    if "web" in held:
        err = _spend(state, "attack")
        if err:
            return [error(err)]
        wname = _default_weapon(ch)
        w = _weapon_stats(wname)
        ab = "DEX" if "ranged" in w["props"] or ("finesse" in w["props"] and ch.mod("DEX") >= ch.mod("STR")) else "STR"
        bonus = _weapon_parts(ch, wname, w, ab)
        r, notes = d20_test(state, dice, bonus, rules.combine(rules.condition_effect(ch.conditions, "attack"), _off_balance(state),
                                                            ch.armor_penalty(ab), _str_test(ch, ab)),
                            target=held["ac"], attack=True, label="Your attack on the web holding you",
                            stakes="If it stands, you miss and stay stuck.")
        hit = r.natural == 20 or (r.natural != 1 and r.total >= held["ac"])
        events = [Event("roll", with_notes(f"🕸 You hack at the web with your {wname} · {r.detail()} vs AC {held['ac']} · "
                                           f"{HIT if hit else MISS}", notes), gm_notes(f"PC attacks the web: {'hit' if hit else 'miss'}", notes))]
        if hit:
            d = dice.roll(f"{w['damage']}{signed(ch.mod(ab))}" if w["damage"] != "1" else f"1{signed(ch.mod('STR'))}")
            cut = 0 if w["type"] in held.get("immune", []) else max(0, d.total) * (
                2 if w["type"] in held.get("vulnerable", []) else 1)
            held["web"] -= cut
            why = f" [dim](it's not hurt by {w['type']} damage)[/dim]" if not cut and d.total > 0 else ""
            events.append(Event("roll", f"   🎲 {d.detail()} · web has {max(0, held['web'])} HP left{why}"))
            if held["web"] <= 0:
                events += actions.release_grapple(state)
        return events
    err = _spend(state, "action")
    if err:
        return [error(err)]
    skill = "athletics" if ch.skill_bonus("athletics") >= ch.skill_bonus("acrobatics") else "acrobatics"
    adv = 1 if ch.species_data.get("escape_adv") else 0  # Powerful Build
    if held.get("sticky"):  # (a mimic's glue)
        adv = rules.combine(adv, -1)
    if held.get("athletics"):  # (Entangle's vines: Strength, and they restrain, they don't grapple)
        skill, adv = "athletics", 0
    events, ok = actions.ability_check(state, dice, skill, held["dc"], adv)
    if ok:
        events += actions.release_grapple(state)
    return events


# ── Moving around ───────────────────────────────────────────────────────────

def move_player(state: GameState, dice: Dice, to: str, target: str | None = None, cover: str = "") -> list[Event]:
    """to: 'close' (move up to an enemy), 'far' (back off out of reach), or 'stand' (get up from prone).
    cover: what the place moved to gives ("half", "three-quarters"); moving leaves any cover behind."""
    enc, ch = state.encounter, state.character
    if not enc:
        return [error("You're not in combat. Just describe where you go.")]
    if not enc.is_player_turn:
        return [error("It's not your turn.")]
    if ch.hp <= 0 or rules.cannot_act(ch.conditions):
        return [error("You can't move right now.")]
    if "commanded" in ch.conditions or "babbling" in ch.conditions:
        return [error(actions.cant_act(state))]
    if enc.still:
        return [error("Steady Aim set your speed to 0 for the rest of this turn.")]
    if enc.moves_left <= 0:
        return [error("You've already used your movement this turn. Dash (/dash) to move again.")]
    if "numbed" in ch.conditions and enc.action_used:  # (an ice devil's spear)
        return [error("The ice devil's spear has numbed you: you can move or take an action this turn, not both, "
                      "and you've taken an action.")]
    if to == "stand":
        if "prone" not in ch.conditions:
            return [error("You're already on your feet.")]
        if rules.cannot_move(ch.conditions):
            return [error("You can't stand up while your speed is 0.")]
        enc.moves_left -= 1
        enc.moved = True
        ch.conditions.remove("prone")
        return [info("You get back on your feet. [dim](That uses your movement this turn.)[/dim]", "PC stands up")]
    if rules.cannot_move(ch.conditions):
        hint = " Break free first (/escape)." if ch.grappled_by else ""
        return [error(f"You're held fast and can't move.{hint}")]
    if "prone" in ch.conditions:
        return [error("You're on the ground. Stand up first (/stand), which uses your movement.")]
    swimming = enc.underwater and not hero_swims(ch)  # (each foot of swimming costs 2)
    slow = hero_slowed(ch)
    cost = (2 if swimming else 1) * (-(-FAR_GAP // max(5, hero_speed(ch))) if slow else 1)  # (moves to cover 30 ft)
    if cost > enc.moves_left:
        why = (f"You're {slow}: your speed is under 30 feet, " if slow else "Swimming takes twice the movement, ")
        if cost > 2:
            more = "and swimming takes twice that: " if swimming else ""
            return [error(f"{why}{more}you can't get there this turn, even with a Dash.")]
        return [error(f"{why}so one move isn't enough to get there. Dash first (/dash), then move.")]

    if to == "close":
        t = _target(state, target, hostile=False)
        if isinstance(t, Event):
            return [t]
        if t.range == "close":
            return [error(f"{t.name} is already within reach.")]
        if t.aloft and not hero_flies(ch):
            return [error(f"{t.name} is up in the air, out of reach. Use a ranged attack or a spell, or wait for "
                          "it to swoop down to you.")]
        if condition_source(ch, "frightened") == t.id:
            return [error(f"You're too frightened of {t.name} to move any closer to it.")]
        events = _leave_reach(state, dice)
        if "shut_out" in t.flags and ch.concentration == "antilife shell":  # (you push the barrier onto it)
            events += actions.drop_concentration(state)
        if ch.hp > 0 and not rules.cannot_move(ch.conditions):  # (not if a parting blow grabbed them)
            t.range, t.cover = "close", ""  # (round any cover)
            enc.last_target = t.id
            enc.stepped = True
            events.append(info(f"🏃 You close in on {t.name}.", f"PC moves into reach of {t.name}"))
            events += _spirit_guardians(state, dice, t) + _zone(state, dice, t)
    elif to == "far":
        enc.stepped = True
        if not enc.close_enemies():  # moving about out of everyone's reach: behind a pillar, along a wall
            events = [info("🏃 You move, still out of every enemy's reach.",
                           "PC moves somewhere else out of reach (no change in range)")]
        else:
            events = _leave_reach(state, dice)
            if ch.hp > 0 and not rules.cannot_move(ch.conditions):
                events.append(info("🏃 You back away, out of reach.", "PC moves out of reach of all enemies"))
    else:
        return [error("Move where? Use close (up to an enemy), far (away from them) or stand.")]
    enc.moves_left -= cost
    enc.moved = True
    if ch.hp > 0:
        events += _take_cover(state, cover if cover in rules.COVER else "") + _pursuit(state)
    return events


def _pursuit(state: GameState) -> list[Event]:
    """A nalfeshnee's Pursuit (its reaction): when the hero ends a move within 120 feet of it, it teleports right
    up to them (its Truesight sees an invisible one)."""
    enc, events = state.encounter, []
    for m in enc.active_enemies() if enc else []:
        sp = next((s for s in m.specials if s.get("pursuit")), None)
        if (not sp or m.reaction_used or m.range != "far" or rules.cannot_act(m.conditions)
                or enc.swallowed_by):  # (its Truesight sees an invisible hero)
            continue
        m.reaction_used = True
        m.range, m.cover = "close", ""
        events.append(Event("combat", f"[#f7768e]{m.name} teleports right up to you![/] [dim](its reaction: "
                                      f"{sp['name']})[/dim]", f"{m.name} teleports into reach ({sp['name']})"))
    return events


def _take_cover(state: GameState, level: str, where: str = "") -> list[Event]:
    """The hero is behind cover of this level now ("" for none): shown when it changes."""
    enc = state.encounter
    before, enc.player_cover = enc.player_cover, level
    if level == before:
        return []
    if not level:
        return [info("[dim]You're out of cover.[/dim]", "PC has no cover now")]
    spot = f" {where}" if where else ""
    return [info(f"🛡 You're in {level} cover{spot}: +{rules.COVER[level]} AC and DEX saves against enemies out "
                 "of reach.", f"PC has {level} cover{spot} (+{rules.COVER[level]} AC and DEX saves vs enemies "
                 "out of reach)")]


def set_cover(state: GameState, who: str, level: str, where: str = "") -> list[Event]:
    """The GM's call: someone ducks behind something without moving, or their cover is gone (smashed, burnt)."""
    enc = state.encounter
    if not enc:
        return [error("Cover only matters in a fight.")]
    level = "" if level == "none" else level
    if level and level not in rules.COVER:
        return [error(f"Cover is none, half or three-quarters, not '{level}'.")]
    if who.strip().lower() in ("player", "pc", "you", state.character.name.lower()):
        return _take_cover(state, level, where)
    t = _target(state, who, hostile=False)
    if isinstance(t, Event):
        return [t]
    if level and t.range == "close":
        return [error(f"{t.name} is within the player's reach, so cover doesn't help them: give it when they're "
                      "out of reach.")]
    t.cover = level
    if not level:
        return [info(f"[dim]{t.name} is out of cover.[/dim]", f"{t.name} has no cover now")]
    return [info(f"🛡 {t.name} is in {level} cover" + (f" {where}" if where else "") + f": +{rules.COVER[level]} "
                 "AC and DEX saves against you while they're out of reach.", f"{t.name} has {level} cover")]


def _leave_reach(state: GameState, dice: Dice) -> list[Event]:
    """The player moves away from everyone in reach. Each may take an opportunity attack."""
    enc, ch = state.encounter, state.character
    events: list[Event] = []
    safe = enc.disengaged or enc.tactical_shift
    left = []
    for e in enc.close_enemies():
        if "attached" in e.flags:  # (a stirge clinging to you comes along)
            continue
        if not safe and ch.hp > 0:
            events += _opportunity_attack(state, dice, e)
            if rules.cannot_move(ch.conditions) and ch.hp > 0:  # (its blow grabbed you: you're stuck where you are)
                for o in left:
                    o.range = "close"
                enc.tactical_shift = False
                return events + [info("You're caught, and can't get away.", "PC is grabbed by the opportunity "
                                                                              "attack and stays where they are")]
        left.append(e)
        e.range = "far"
        if "grappled" in e.conditions:  # you can't hold on to it from over there
            _clear_condition(e, "grappled")
    if safe and not events:
        why = "disengaged" if enc.disengaged else "used Tactical Shift"
        events.append(info(f"[dim]You {why}, so no one gets a free swing.[/dim]"))
    enc.tactical_shift = False
    return events


def hide_problem(state: GameState, gm: bool = False) -> str | None:
    """Why the player can't Hide right now (2024: you need heavy obscurement or solid cover, out of sight).
    gm: the GM has judged the cover, so only the enemy-watching-beside-you check is left."""
    enc = state.encounter
    if not state.cover and not gm:
        return ("Hiding needs somewhere to hide: darkness, thick brush, or something solid to duck behind. "
                "Tell the GM how you hide (e.g. \"I slip behind the barrels\") and they'll decide if there's "
                "enough cover.")
    if enc and any(not rules.cannot_act(e.conditions) and "blinded" not in e.conditions for e in enc.close_enemies()):
        if gm:
            return ("The player can't hide with an enemy right next to them watching. Move them away first "
                    "(move_player away), or blind the enemy (affect_enemy) if the story does that.")
        return ("You can't hide with an enemy right next to you watching. Get away first (/disengage, then "
                "/move away), or tell the GM how you break its line of sight.")
    return None


def reload(state: GameState, name: str = "") -> list[Event]:
    """Reload a gun (the one in hand, or the one named): a Bonus Action in a fight, free outside one."""
    ch, enc = state.character, state.encounter
    guns = [i.name for i in ch.inventory if W.magazine(i.name)]
    if name:
        real = naming.real(name, "gear")
        gun = next((g for g in guns if g == real or E.split_magic(g)[0] == E.split_magic(real)[0]), None)
    else:
        gun = ch.weapon if W.magazine(ch.weapon) else (guns[0] if len(guns) == 1 else None)
    if not gun:
        return [error("Reload which gun? " + (f"({', '.join(titled(g) for g in guns)})" if guns else
                                              "You have no gun that reloads."))]
    if W.shots_left(ch, gun) == W.magazine(gun):
        return [error(f"Your {titled(gun)} is full ({W.magazine(gun)} shots).")]
    ammo = (E.weapon(gun) or {}).get("ammo")
    if ammo and not W.ammo_left(ch, ammo):
        return [error(f"You have no {ammo} left to load.")]
    if enc:
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
    W.reload_gun(ch, gun)
    how = " [dim](a Bonus Action)[/dim]" if enc else ""
    return [Event("combat" if enc else "info", f"🔄 You reload your {titled(gun)}: {W.magazine(gun)} shots.{how}",
                  f"PC reloads their {gun} ({W.magazine(gun)} shots)" + (", a bonus action" if enc else ""))]


def take_action(state: GameState, dice: Dice, kind: str, gm: bool = False) -> list[Event]:
    """Dash, Disengage, Dodge, Hide, and class/species actions like Second Wind or Steady Aim.

    gm: the GM asked for it, having judged the scene (so Hide skips the cover check, but not the enemy beside
    you)."""
    enc, ch = state.encounter, state.character
    if kind == "hide" and hide_problem(state, gm):
        return [error(hide_problem(state, gm))]
    if not enc and actions.cant_act(state):
        return [error(actions.cant_act(state))]
    if kind == "hide" and not enc:
        events, ok = actions.ability_check(state, dice, "stealth", 15)
        return events + (_become_hidden(state) if ok else [])
    if not enc:
        return [error("That only matters in combat.")]
    cunning = ch.cls == "rogue" and ch.level >= 2 and not enc.bonus_used  # Cunning Action
    retreat = ((kind == "dash" and ch.concentration == "expeditious retreat")
               or (kind == "disengage" and ch.concentration == "conjure woodland beings")) and not enc.bonus_used \
        and not cunning
    focus = (ch.cls == "monk" and ch.level >= 2 and ch.martial_arts and not enc.bonus_used
             and kind in ("dash", "disengage"))  # Step of the Wind and Patient Defense, without a Focus Point

    if kind in ("dash", "disengage", "hide"):
        err = _spend(state, "bonus" if cunning or focus or retreat else "action")
        if err:
            return [error(err)]
        how = " as a bonus action (Cunning Action)" if cunning else f" as a bonus action ({titled(ch.concentration)})" \
            if retreat else (
            f" as a bonus action ({'Step of the Wind' if kind == 'dash' else 'Patient Defense'})" if focus else "")
        if kind == "dash":
            enc.moves_left += 1
            return [info(f"💨 You Dash{how}: you can move once more this turn.", "PC dashes")]
        if kind == "disengage":
            enc.disengaged = True
            return [info(f"🛡 You Disengage{how}: moving away this turn won't provoke opportunity attacks.",
                         "PC disengages")]
        events, ok = actions.ability_check(state, dice, "stealth", 15)
        events[0].text = f"👤 You try to Hide{how}. " + events[0].text
        return events + (_become_hidden(state) if ok else [])

    if kind == "dodge":
        err = _spend(state, "action")
        if err:
            return [error(err)]
        enc.dodging = True
        return [info("🛡 You Dodge: attacks against you have disadvantage until your next turn, and you make "
                     "DEX saves with advantage.", "PC dodges")]
    if kind == "steady aim":
        if ch.cls != "rogue" or ch.level < 3:
            return [error("Steady Aim is a rogue feature (level 3).")]
        if enc.moved:
            return [error("You can only Steady Aim if you haven't moved this turn.")]
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
        enc.steady_aim = enc.still = True
        enc.moves_left = 0
        return [info("🎯 Steady Aim: advantage on your next attack this turn (you can't move now).", "PC steadies aim")]
    if kind == "second wind":
        if not ch.uses_left("second wind"):
            return [error("You have no Second Wind left. A short rest brings one back.")]
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
        ch.spend_use("second wind")
        r = dice.roll(f"1d10+{ch.level}")
        events = [Event("roll", f"🌬 [b]Second Wind[/b] · {r.detail()}", "PC uses Second Wind")] + \
            actions.heal_player(state, r.total)
        if ch.cls == "fighter" and ch.level >= 5:  # Tactical Shift
            enc.tactical_shift = True
            enc.moves_left += 1
            events.append(info("🛡 Tactical Shift: you can move once more this turn, and that move doesn't give "
                               "anyone a free attack.", "PC gets a free move without opportunity attacks"))
        return events
    if kind == "action surge":
        if not ch.uses_left("action surge"):
            return [error("You have no Action Surge left. A short rest brings it back.")]
        if not enc.is_player_turn:
            return [error("It's not your turn.")]
        if not enc.once_per_turn("action surge"):
            return [error("Only one Action Surge per turn.")]
        ch.spend_use("action surge")
        enc.extra_actions += 1
        return [info("⚡ [b]Action Surge![/b] You can take one more action this turn (not a spell).", "PC uses Action Surge")]
    if kind == "rage":
        return _start_rage(state)
    if kind in ("reckless", "reckless attack"):
        if ch.cls != "barbarian" or ch.level < 2:
            return [error("Reckless Attack is a barbarian feature (level 2).")]
        if not enc.is_player_turn:
            return [error("It's not your turn.")]
        if enc.reckless:
            return [error("You're already attacking recklessly this turn.")]
        if enc.attack_action:
            return [error("Reckless Attack is decided before your first attack of the turn. Try next turn.")]
        enc.reckless = enc.exposed = True
        return [info("😤 [b]Reckless Attack![/b] Advantage on your Strength attacks this turn, but attacks against "
                     "you have Advantage until your next turn.", "PC attacks recklessly: advantage on STR attacks "
                     "this turn, attacks against them have advantage until their next turn")]
    if kind == "adrenaline rush":
        if not ch.uses_left("adrenaline rush"):
            return [error("No Adrenaline Rush left. It comes back on a short or long rest.")]
        err = _spend(state, "bonus")
        if err:
            return [error(err)]
        ch.spend_use("adrenaline rush")
        enc.moves_left += 1
        return [info("💢 Adrenaline Rush: you Dash as a bonus action.", "PC uses Adrenaline Rush")] + \
            actions.gain_temp_hp(state, ch.prof, "Adrenaline Rush")
    return [error(f"Unknown action '{kind}'.")]


def _start_rage(state: GameState) -> list[Event]:
    """Barbarian: a bonus action. Resistance to bludgeoning, piercing and slashing; extra damage and Advantage
    with Strength; no spells or Concentration. Kept going by attacking (see _keep_rage)."""
    ch, enc = state.character, state.encounter
    if ch.cls != "barbarian":
        return [error("Rage is a barbarian feature.")]
    if ch.raging:
        return [error("You're already raging.")]
    if ch.armor and (E.armor(ch.armor) or (0, ""))[1] == "heavy":
        return [error(f"You can't rage in heavy armor ({ch.armor}).")]
    if not ch.uses_left("rage"):
        return [error("You have no Rage left. A short rest brings one back, a long rest all of them.")]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    ch.spend_use("rage")
    ch.effects.append("rage")
    enc.rage_fed = True  # (it lasts at least until the end of your next turn)
    events = [info(f"🔥 [b #f7768e]You Rage![/] +{ch.rage_damage} damage on Strength attacks, Advantage on "
                   "Strength checks and saves, and you take half damage from bludgeoning, piercing and slashing. "
                   "[dim](It lasts while you keep attacking. No spells while raging.)[/dim]",
                   f"PC rages ({ch.uses_left('rage')} left): +{ch.rage_damage} STR damage, resists B/P/S, "
                   "advantage on STR checks and saves, no spells")]
    if ch.concentration:
        events += actions.drop_concentration(state)
    if actions.mindless_rage(ch):
        for c in ("charmed", "frightened"):
            if c in ch.conditions:
                events += actions.set_condition(state, c, False)
    return events


def _become_hidden(state: GameState) -> list[Event]:
    ch = state.character
    if "hidden" not in ch.effects:
        ch.effects.append("hidden")
    if "invisible" not in ch.conditions:
        ch.conditions.append("invisible")
        ch.hide_invisible = True
    return [info("👤 You're hidden: your attacks have advantage and attacks against you have disadvantage, "
                 "until you attack, cast a spell or make noise.", "PC is hidden (Invisible)")]


# ── Class and species powers ────────────────────────────────────────────────

def breath_weapon(state: GameState, dice: Dice, targets: list[str] | None = None) -> list[Event]:
    """Dragonborn: replace one attack with a 15-foot cone (the enemies in reach, or the ones named) or a
    30-foot line (one enemy further off: a line that long catches about one creature)."""
    ch, enc = state.character, state.encounter
    if ch.concentration == "dragon's breath":
        return _dragons_breath(state, dice, targets)
    if ch.species != "dragonborn":
        return [error("Only dragonborn have a Breath Weapon.")]
    if not enc:
        return [error("You're not in combat.")]
    if not ch.uses_left("breath weapon"):
        return [error("No Breath Weapon uses left. They return on a long rest.")]
    chosen = [_target(state, q) for q in targets] if targets else [e for e in enc.close_enemies() if e.active]
    bad = [c for c in chosen if isinstance(c, Event)]
    if bad:
        return [bad[0]]
    chosen = list({c.id: c for c in chosen}.values())  # naming an enemy twice doesn't breathe on it twice
    if not chosen:
        return [error("No enemies are close enough to catch in your breath.")]
    far = [c for c in chosen if c.range == "far"]
    if far and len(chosen) > 1:
        return [error(f"{far[0].name} is too far away for the cone, which only reaches 15 feet. Breathe a line "
                      f"at {far[0].name} alone (/features breath {far[0].name.lower()}), or a cone at the enemies "
                      "within reach.")]
    err = _spend(state, "attack")
    if err:
        return [error(err)]
    ch.spend_use("breath weapon")
    dtype = ch.species_data["ancestries"].get(ch.lineage or "", "fire")
    n = 1 + (ch.level >= 5) + (ch.level >= 11) + (ch.level >= 17)
    dc = 8 + ch.mod("CON") + ch.prof
    r = dice.roll(_hurt(state, f"{n}d10"))
    shape = "a 30-foot line" if far else "a 15-foot cone"
    events = [Event("roll", f"🐉 [b]Breath Weapon[/b] ({dtype}, {shape}) · {r.detail()} "
                            f"[dim](DEX save DC {dc})[/dim]", f"PC breathes {dtype} in {shape}")]
    for t in chosen:
        ev, ok = _monster_save(dice, t, "DEX", dc, cover=True)
        events.append(ev)
        events += damage_monster(state, dice, t, {dtype: _saved_damage(t, "DEX", ok, r.total)})
    return events + _reveal(state) + _check_end(state)


def _dragons_breath(state: GameState, dice: Dice, targets: list[str] | None = None) -> list[Event]:
    """The Dragon's Breath spell: while concentrating on it, a Magic action exhales a 15-foot cone (the enemies in
    reach, or the ones named): DEX save, 3d6 (+1d6 per slot above 2), half on a success."""
    ch, enc = state.character, state.encounter
    if not enc:
        return [info("   You breathe out a gout of energy.", "PC exhales Dragon's Breath (no fight)")]
    chosen = [_target(state, q) for q in targets] if targets else [e for e in enc.close_enemies() if e.active]
    bad = [c for c in chosen if isinstance(c, Event)]
    if bad:
        return [bad[0]]
    chosen = list({c.id: c for c in chosen}.values())
    if not chosen:
        return [error("No enemies are close enough to catch in the 15-foot cone.")]
    far = [c for c in chosen if c.range == "far"]
    if far:
        return [error(f"{far[0].name} is too far away for the cone, which only reaches 15 feet.")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    dtype = ch.affinity or "fire"
    n = 3 + max(0, (ch.concentration_slot or 2) - 2)
    dc = ch.spell_dc
    r = dice.roll(_hurt(state, f"{n}d6"))
    events = [Event("roll", f"🐉 [b]Dragon's Breath[/b] ({dtype}, a 15-foot cone) · {r.detail()} "
                            f"[dim](DEX save DC {dc})[/dim]", f"PC exhales Dragon's Breath: {dtype} in a 15-foot cone")]
    for t in chosen:
        ev, ok = _monster_save(dice, t, "DEX", dc, cover=True, magic=True)
        events.append(ev)
        events += damage_monster(state, dice, t, {dtype: _saved_damage(t, "DEX", ok, r.total)})
    return events + _reveal(state) + _check_end(state)


def _revealing(events: list[Event], state: GameState) -> list[Event]:
    """A power that worked gives away a hidden player, like an attack or a spell (noted after its headline)."""
    if not events or any(e.kind == "error" for e in events):
        return events
    return events[:1] + _reveal(state) + events[1:]


def channel_divinity(state: GameState, dice: Dice, power: str, target: str | None = None) -> list[Event]:
    """Cleric Channel Divinity: divine spark (heal or harm), turn undead, preserve life."""
    return _revealing(_channel_divinity(state, dice, power, target), state)


def _channel_divinity(state: GameState, dice: Dice, power: str, target: str | None = None) -> list[Event]:
    ch, enc = state.character, state.encounter
    if ch.cls != "cleric" or ch.level < 2:
        return [error("Channel Divinity is a cleric feature (level 2).")]
    if not ch.uses_left("channel divinity"):
        return [error("No Channel Divinity left. A short rest brings one back.")]
    if power == "preserve life" and (ch.subclass != "life" or ch.level < 3):
        return [error("Preserve Life is a Life Domain feature (cleric level 3).")]
    if power not in ("spark heal", "spark harm", "turn undead", "preserve life"):
        return [error("Channel Divinity options: divine spark (heal or harm), turn undead, preserve life.")]
    if power == "preserve life" and ch.hp >= ch.hp_max // 2:
        return [error("Preserve Life only heals Bloodied creatures, up to half their maximum HP.")]
    ally = find_ally(state, target) if power in ("spark heal", "spark harm") and target else None
    if ally:
        power = "spark ally"
    if power == "spark heal":  # 2024: you point your holy symbol at *another* creature
        return [error("Divine Spark heals another creature, not you. Point it at an enemy to burn it with "
                      "radiant light instead (/features spark <enemy>), or heal a companion (/features spark <name>). "
                      "To heal yourself, use Cure Wounds or Healing Word.")]
    t = None
    if power == "spark harm":
        if not enc:
            return [error("There's nothing to strike.")]
        t = _target(state, target)
        if isinstance(t, Event):
            return [t]
    err = _spend(state, "action", magic=True)  # outside a fight this only checks you're able to act
    if err:
        return [error(err)]
    ch.spend_use("channel divinity")
    if power == "spark ally":
        n = 1 + (ch.level >= 7) + (ch.level >= 13) + (ch.level >= 18)
        r = dice.roll(f"{n}d8{signed(ch.mod('WIS'))}")
        return [Event("roll", f"✨ [b]Divine Spark[/b] → {ally.name} · {r.detail()}",
                      f"PC uses Divine Spark to heal {ally.name}")] + heal_ally(state, ally, max(0, r.total))
    if power == "spark harm":
        n = 1 + (ch.level >= 7) + (ch.level >= 13) + (ch.level >= 18)
        r = dice.roll(_hurt(state, f"{n}d8{signed(ch.mod('WIS'))}"))
        ev, ok = _monster_save(dice, t, "CON", ch.spell_dc, magic=True)
        dmg = r.total // 2 if ok else r.total
        return [Event("roll", f"✨ [b]Divine Spark[/b] → {t.name} · {r.detail()} radiant", "PC uses Divine Spark"), ev] + \
            damage_monster(state, dice, t, {"radiant": max(0, dmg)}) + _check_end(state)
    if power == "preserve life":
        cap = ch.hp_max // 2
        return [Event("info", "🌿 [b]Preserve Life[/b]", "PC uses Preserve Life")] + \
            actions.heal_player(state, min(5 * ch.level, cap - ch.hp))
    # Turn Undead: each undead in range makes a WIS save or is Frightened and Incapacitated, and flees.
    undead = [e for e in enc.active_enemies() if e.ctype == "undead"] if enc else []
    events = [Event("info", f"☀ [b]Turn Undead[/b] [dim](WIS save DC {ch.spell_dc})[/dim]", "PC uses Turn Undead")]
    if not undead:
        return events + [info("[dim]No undead here to turn.[/dim]")]
    sear = max(1, ch.mod("WIS")) if ch.level >= 5 else 0
    for u in undead:
        ev, ok = _monster_save(dice, u, "WIS", ch.spell_dc, magic=True)
        events.append(ev)
        if ok:
            continue
        scared = _add_condition(u, "frightened", 10)
        if _add_condition(u, "incapacitated", 10) or scared:
            u.flags["turned"] = ["until", 0]
            events.append(Event("combat", f"   {u.name} cowers and turns to flee.", f"{u.name} is turned"))
        else:  # (crawling claws can't be frightened or stopped)
            events.append(Event("combat", f"   {u.name} fails, but it can't be turned: it knows no fear.",
                                f"{u.name} is immune to being turned"))
        if sear:
            r = dice.roll(_hurt(state, f"{sear}d8"))
            events.append(Event("roll", f"   ☀ Sear Undead · {r.detail()}"))
            hp = u.hp
            events += damage_monster(state, dice, u, {"radiant": r.total})
            if u.active and u.hp < hp:  # the damage doesn't end the turning
                u.flags["turned"] = ["until", 0]
                _add_condition(u, "frightened", 10)
                _add_condition(u, "incapacitated", 10)
    return events + _check_end(state)


# ── Stunts and thrown items ─────────────────────────────────────────────────

def _outlined(t: Combatant) -> int:
    """Faerie Fire: attacks against a creature outlined in light have advantage (Irresistible Dance too). One
    dodging (Bestow Curse) gives Disadvantage."""
    return rules.combine(1 if "outlined" in t.flags or "dancing" in t.flags else 0, -1 if "dodging" in t.flags else 0)


def enemy_cover(t: Combatant) -> str:
    """The cover an enemy has from the hero: only from out of reach (walk up to them, and you're round it)."""
    return t.cover if t.cover in rules.COVER and t.range == "far" else ""


def player_cover(state: GameState, m: Combatant | None) -> str:
    """The cover the hero has from this enemy: only from one out of reach."""
    enc = state.encounter
    level = enc.player_cover if enc else ""
    return level if level in rules.COVER and (m is None or m.range == "far") else ""


def _ac_against(t: Combatant) -> tuple[int, str]:
    """An enemy's AC against the hero's attack, with cover, and a note for the roll line ("" if none)."""
    cover = enemy_cover(t)
    shield = 5 if "shield" in t.flags else 0  # (a mage's Shield spell)
    shimmer = t.flags["ac_bonus"][1] if "ac_bonus" in t.flags else 0  # (a unicorn's Shimmering Shield)
    slow = 2 if "slow" in t.flags else 0  # (the Slow spell)
    return (t.ac + rules.COVER.get(cover, 0) + shield + shimmer - slow,
            (f" ({rules.cover_label(cover)})" if cover else "") + (" (Shield +5)" if shield else "")
            + (f" (Shimmering Shield +{shimmer})" if shimmer else "") + (" (Slow -2)" if slow else ""))


def _monster_save(dice: Dice, t: Combatant, ability: str, dc: int, cover: bool = False,
                  adv: int = 0, magic: bool = False) -> tuple[Event, bool]:
    """cover: an effect from the hero's side that cover can block (a spell, a thrown flask, a breath).
    adv: -1 for Disadvantage (Heightened Spell). magic: a spell or other magic (Magic Resistance: Advantage).
    A legendary monster turns a failed save into a success while its Legendary Resistance lasts."""
    ev, ok = _roll_monster_save(dice, t, ability, dc, cover, adv, magic)
    if ok or t.resist_left <= 0 or not t.active:
        return ev, ok
    t.resist_left -= 1
    left = f"{t.resist_left} more this fight" if t.resist_left else "its last"
    return Event("roll", f"{ev.text} [#e0af68]… but {t.name} chooses to succeed instead (Legendary Resistance: "
                         f"{left}).[/]", f"{ev.gm}, but succeeds instead (Legendary Resistance, "
                                         f"{t.resist_left} left)"), True


def _roll_monster_save(dice: Dice, t: Combatant, ability: str, dc: int, cover: bool,
                       adv: int, magic: bool) -> tuple[Event, bool]:
    ab = ability.upper()[:3]
    if magic and "greater magic resistance" in t.traits:  # (a rakshasa: no spell touches it)
        return Event("roll", f"   {t.name} {ab} save · succeeds automatically (Greater Magic Resistance)",
                     f"{t.name} succeeds (Greater Magic Resistance)"), True
    if magic and "magic resistance" in t.traits:
        adv = rules.combine(adv, 1)
    if ("bloodied frenzy" in t.traits and t.bloodied) or "authority" in t.flags:  # (a Bloodied berserker; a
        adv = rules.combine(adv, 1)  # hobgoblin captain's aura)
    if ab in ("STR", "DEX") and rules.condition_effect(t.conditions, "fail_str_dex"):
        return Event("roll", f"   {t.name} {ab} save · automatically fails", f"{t.name} fails save"), False
    adv = rules.combine(adv, rules.condition_effect(t.conditions, "dex_save") if ab == "DEX" else 0,
                        -1 if ab == "DEX" and "dancing" in t.flags else 0,
                        -1 if ab == "STR" and "reduced" in t.flags else 0,  # (Reduce)
                        -1 if f"curse:{ab.lower()}" in t.flags else 0)  # (Bestow Curse, Contagion)
    shelter = enemy_cover(t) if cover and ab == "DEX" else ""
    slow = 2 if ab == "DEX" and "slow" in t.flags else 0  # (Slow: -2; Bane: -1d4)
    slow += _tired(t)
    r = dice.roll(f"1d20{signed(t.save_bonus(ab) + rules.COVER.get(shelter, 0) - slow)}"
                  + ("-1d4" if "baned" in t.flags else ""), adv)
    ok = r.total >= dc
    note = f" [dim]({rules.cover_label(shelter)})[/dim]" if shelter else ""
    knack = _reaction_magic(t, "ingenuity") if not ok and r.total + 2 >= dc else None
    if knack:  # (a sphinx of wonder's Burst of Ingenuity: +2, just enough)
        t.used.append(knack["name"])
        t.reaction_used = ok = True
        note += f" [#e0af68]+2 ({knack['name']})[/]"
    return Event("roll", f"   {t.name} {ab} save · {r.detail()}{note} vs DC {dc} · "
                         f"{'[dim]saves[/dim]' if ok else '[b #9ece6a]fails[/]'}",
                 f"{t.name} {'saves' if ok else 'fails save'}" + (f" ({shelter} cover)" if shelter else "")), ok


def throw_item(state: GameState, dice: Dice, name: str, target: str | None) -> list[Event]:
    """Acid, Alchemist's Fire, Holy Water or Oil: replaces one attack; the target makes a DEX save."""
    ch, enc = state.character, state.encounter
    if ch.form:
        return [error(f"A {ch.form} can't throw things. Return to your own form first (/features wild shape end).")]
    item = ch.find_item(name)
    if not item:
        return [error(f"You don't have '{name}'.")]
    data = E.throwable(item.name)
    if not data:
        return [error(f"You can't throw {item.name} for an effect.")]
    if not enc:
        return [error("Throw it at what? There's no fight going on. Describe it and the GM will respond.")]
    t = _target(state, target)
    if isinstance(t, Event):
        return [t]
    err = _spend(state, "attack")
    if err:
        return [error(err)]
    enc.rage_fed = True  # (forcing a save keeps a Rage going)
    ch.remove_item(item.name)
    dc = 8 + ch.mod("DEX") + ch.prof
    events = [Event("info", f"🏺 You throw the {item.name} at {t.name} [dim](DEX save DC {dc})[/dim]",
                    f"PC throws {item.name} at {t.name}"), ]
    ev, ok = _monster_save(dice, t, "DEX", dc, cover=True)
    events.append(ev)
    events += _reveal(state)
    if ok:
        return events
    if data.get("oiled"):
        t.flags["oiled"] = ["rounds", enc.round + 10]
        return events + [Event("combat", f"   {t.name} is drenched in oil. The next fire that touches it burns 5 hotter.",
                               f"{t.name} is covered in oil")]
    if data.get("only") and t.ctype not in data["only"]:
        return events + [Event("combat", f"   It splashes over {t.name} harmlessly.", f"{item.name} has no effect")]
    r = dice.roll(_hurt(state, data["damage"]))
    events.append(Event("roll", f"   🎲 {r.detail()} {data['type']}"))
    events += damage_monster(state, dice, t, {data["type"]: r.total})
    if data.get("burning") and t.active:
        t.flags["burning"] = ["until", 0]
        events.append(Event("combat", f"   🔥 {t.name} catches fire!", f"{t.name} is burning"))
    return events + _check_end(state)


def use_item(state: GameState, dice: Dice, name: str, target: str | None = None) -> list[Event]:
    """Use any item: throwables go at a target, potions and the rest go through actions.use_item."""
    ch = state.character
    named = target  # (all of them, for a Javelin of Lightning's line)
    if target and "," in target and state.encounter:  # ("Goblin 1, Goblin 2": aim at the first one named)
        target = target.split(",")[0].strip()
    item = ch.find_item(name)
    spell, level = None, None
    m = re.search(r"\s+(?:at\s+)?(?:level|lvl)\s+(\d)\s*$", name)  # ("wand of fireballs level 5")
    if m:
        level, name = int(m.group(1)), name[:m.start()]
        item = ch.find_item(name)
    if not item:  # ("staff of fire fireball": an item, then one of its spells)
        held = sorted((i for i in ch.inventory if name.lower().startswith(i.name + " ")), key=lambda i: -len(i.name))
        if held:
            item, spell = held[0], name[len(held[0].name):].strip()
    m = re.fullmatch(r"(.+?)\s+(\d+)(?:\s+hours?)?", name.strip())
    if not item and m and ch.find_item(m.group(1)):  # ("figurine of wondrous power 3": a short name, a number)
        item, spell = ch.find_item(m.group(1)), m.group(2)
    if item and E.throwable(item.name):
        return throw_item(state, dice, item.name, target)
    if item and E.scroll_spell(item.name):
        return cast_spell(state, dice, E.scroll_spell(item.name), [target] if target else None, scroll=item.name)
    if item and WI.power_of(item.name):  # (Boots of Speed, a Horn of Blasting, a Wand of Paralysis...)
        used = WI.use(state, dice, item.name, (spell or "") + (f" level {level}" if level else ""), target)
        if used is not None:
            return used
    if item and I.magic_weapon(item.name):  # (a Flame Tongue, a Dancing Sword, a Rod of Lordly Might's buttons)
        line = (I.find(item.name) or ("",))[0] == "javelin of lightning"
        used = W.weapon_power(state, dice, item.name, spell or "", named if line else target)
        if used is not None:
            return used
    spells = I.casts(*I.find(item.name)) if item and I.find(item.name) else {}
    if spells:  # (a wand, a staff, a ring that casts spells)
        if not spell and len(spells) > 1:
            costs = ", ".join(f"{titled(sp)}" + (f" ({c['cost']})" if c["cost"] else "") for sp, c in spells.items())
            return [error(f"Which spell? The {item.name} casts {costs}. For example: /cast {next(iter(spells))} from "
                          f"{item.name}" + (" at <target>." if target is None else f" at {target}."))]
        return cast_spell(state, dice, spell or next(iter(spells)), [target] if target else None, level,
                          device=item.name)
    if item and spell and I.find_potion(item.name):  # ("oil of sharpness arrows": what to coat)
        return actions.use_item(state, dice, item.name, on=spell)
    return actions.use_item(state, dice, name)


def affect_enemy(state: GameState, dice: Dice, targets: list[str] | str | None, *args, **kw) -> list[Event]:
    """Anything that hurts, moves or hinders enemies outside a normal attack or spell (a GM stunt). Doing it
    gives away a hidden player. See _affect_enemy for the options."""
    return _revealing(_affect_enemy(state, dice, targets, *args, **kw), state)


def _affect_enemy(state: GameState, dice: Dice, targets: list[str] | str | None, resolve: str = "auto",
                  damage: str | None = None, damage_type: str = "bludgeoning", half: bool = False,
                  condition: str | None = None, active: bool = True, rounds: int | None = None,
                  move_to: str | None = None, save: str = "DEX", dc: int | None = None,
                  ability: str | None = None, skill: str = "athletics", cost: str = "action",
                  consume_item: str | None = None, reason: str = "") -> list[Event]:
    """Anything that hurts, moves or hinders enemies outside a normal attack or spell.

    resolve: auto (just happens), attack (improvised attack roll vs AC), save (each target saves vs DC),
    contest (the player's skill check against the target's STR or DEX).
    """
    enc, ch = state.encounter, state.character
    if not enc:
        return [error("Not in combat. For enemies outside a fight, just narrate it.")]
    if resolve not in ("auto", "attack", "save", "contest"):
        return [error("resolve must be auto, attack, save or contest.")]
    if cost not in ("attack", "action", "bonus", "free"):
        return [error("cost must be attack, action, bonus or free.")]
    if condition:
        condition = condition.lower().strip()
        if condition not in rules.CONDITIONS:
            return [error(f"Unknown condition '{condition}'.")]
    if move_to not in (None, "close", "far"):
        return [error("move_to must be close or far.")]
    if isinstance(targets, str):
        targets = [targets]
    chosen: list[Combatant] = []
    for q in targets or [None]:
        t = _target(state, q)
        if isinstance(t, Event):
            return [t]
        if t not in chosen:
            chosen.append(t)
    item = None
    if consume_item:
        item = ch.find_item(consume_item)
        if not item:
            return [error(f"You don't have '{consume_item}'.")]
    if damage or (condition and active):  # (it hurts or hinders: like any attack, it takes the turn and a roll)
        if cost == "free":
            return [error("A stunt that hurts or hinders takes the player's action (cost action), a bonus action "
                          "for something quick, or one of their attacks: only harmless ones are free.")]
        if resolve == "auto":
            return [error("A stunt that hurts or hinders needs a roll: resolve attack (an improvised attack), save "
                          "(the targets resist) or contest (the player's Athletics or Acrobatics against them).")]
    if condition and active:
        if condition not in STUNT_CONDITIONS:
            return [error(f"A stunt can't leave someone {condition}: that takes a spell or a monster's power. A "
                          f"stunt can leave them {', '.join(sorted(STUNT_CONDITIONS))}.")]
        rounds = min(rounds or 1, STUNT_ROUNDS_MAX)  # (always wears off: until their next turn ends, unless said)
    if damage:
        try:
            parse_dice(damage)
        except DiceError as e:
            return [error(f"Bad damage dice '{damage}': {e}")]
        tier = max(t for t in STUNT_DAMAGE if t <= ch.level)
        most = STUNT_DAMAGE[tier]
        if has_minus(damage):
            return [error(f"Stunt damage can't take anything away ('{damage}'): use plain dice, like 2d10.")]
        if average_dice(damage) > average_dice(most) or highest_roll(damage) > highest_roll(most):
            return [error(f"{damage} is too much for a stunt at level {ch.level}: the most is "
                          f"{most} (deadly, like being struck by lightning at this level).")]
    if cost != "free":
        err = _spend(state, cost)
        if err:
            return [error(err)]
    if item:
        ch.remove_item(item.name)

    what = reason or (titled(condition) if condition else "Stunt")
    events = [Event("info", f"🤸 [b]{what}[/b]" + (f" [dim](uses your {item.name})[/dim]" if item else ""),
                    f"PC stunt: {what}" + (f", uses {item.name}" if item else ""))]
    shared = dice.roll(damage) if damage and resolve in ("auto", "save") else None
    if shared:
        events.append(Event("roll", f"   🎲 Damage · {shared.detail()}{_weaken_roll(state, dice, shared)}"))
    dc = dc or 8 + ch.prof + max(ch.mod("STR"), ch.mod("DEX"))
    for t in chosen:
        success, amount, crit = True, shared.total if shared else 0, False
        if resolve == "attack":
            near = t.range == "close"
            ab = (ability or ("STR" if near else "DEX")).upper()[:3]
            adv = rules.combine(rules.condition_effect(ch.conditions, "attack"), _off_balance(state),
                                ch.armor_penalty(ab), rules.attacked_effect(seen(ch, t.conditions), near), _outlined(t),
                                -1 if not near and _threatened(state) else 0, _str_test(ch, ab))
            ac, covered = _ac_against(t)
            r, notes = d20_test(state, dice, [(ab, ch.mod(ab))], adv, target=ac, attack=True,
                                label=f"Improvised attack on {t.name}")
            crit = r.natural == 20
            success = crit or (r.natural != 1 and r.total >= ac)
            mirrored: list[Event] = []
            if success:  # (a cloaker's Phantasms)
                success, mirrored = _mirror_image(state, dice, t)
                crit = crit and success
            events.append(Event("roll", with_notes(f"🎯 Improvised attack → {t.name} · {r.detail()} vs AC {ac}{covered} · "
                                                   f"{CRIT if crit else HIT if success else MISS}", notes),
                                gm_notes(f"{t.name}: {'crit' if crit else 'hit' if success else 'miss'}", notes)))
            events += mirrored
            if success and damage:
                d = dice.roll(damage, crit=crit)
                events.append(Event("roll", f"   🎲 Damage · {d.detail()}{_weaken_roll(state, dice, d)}"))
                amount = d.total
        elif resolve == "save":
            ev, saved = _monster_save(dice, t, save, dc, cover=True)
            events.append(ev)
            success = not saved
            amount = _saved_damage(t, save, saved, amount, half)
        elif resolve == "contest":
            mine, notes = d20_test(state, dice, ch.skill_parts(skill),
                                   rules.combine(rules.condition_effect(ch.conditions, "check"),
                                                 ch.armor_penalty(rules.SKILLS[skill]),
                                                 _str_test(ch, rules.SKILLS[skill])),
                                   bless=False)
            theirs = dice.roll(f"1d20{signed(max(t.mods.get('STR', 0), t.mods.get('DEX', 0)))}")
            success = mine.total > theirs.total
            events.append(Event("roll", with_notes(
                f"   💪 Your {titled(skill)} {mine.detail()} vs {t.name} {theirs.detail()} · "
                f"{'[b #9ece6a]you win[/]' if success else '[dim]it holds firm[/dim]'}", notes),
                f"contest vs {t.name}: {'PC wins' if success else 'PC loses'}"))
        if amount and (success or resolve == "save"):
            events += damage_monster(state, dice, t, {damage_type: max(0, amount)}, crit=crit)
        if not success or not t.active:
            continue
        if condition:
            if active and condition not in t.conditions:
                if _add_condition(t, condition, rounds):
                    events.append(Event("combat", f"   [#e0af68]{t.name} is {condition}.[/]", f"{t.name} is now {condition}"))
                else:
                    events.append(Event("combat", f"   {t.name} is immune to being {condition}.", f"{t.name} immune to {condition}"))
            elif not active and condition in t.conditions:
                _clear_condition(t, condition)
                events.append(Event("combat", f"   {t.name} is no longer {condition}.", f"{t.name} no longer {condition}"))
        if move_to and t.range != move_to:
            t.range = move_to
            where = "within your reach" if move_to == "close" else "out of reach"
            events.append(Event("combat", f"   {t.name} ends up {where}.", f"{t.name} now {move_to}"))
    return events + _check_end(state)


# ── Spells ──────────────────────────────────────────────────────────────────

def cast_spell(state: GameState, dice: Dice, spell: str, targets: list[str] | None = None,
               slot: int | None = None, scroll: str | None = None, metamagic: list[str] | None = None,
               mode: str | None = None, wish: bool = False, device: str | None = None,
               stored: str | None = None) -> list[Event]:
    """Cast a spell you know, or (scroll: the item's name) read it from a Spell Scroll, or (device: the item's
    name) cast it from a magic item, a wand or a staff (also when you don't know the spell and carry an item that
    casts it; slot is then the level, for an item that can spend more charges for more). mode: the effect picked
    for a spell with several (Eyebite: asleep, panicked or sickened). metamagic: a sorcerer's
    options for this casting ("quickened spell"...)."""
    ch = state.character
    enc = state.encounter
    key = S.find(spell)
    if not key:
        return [error(f"Unknown spell '{spell}'.")]
    if "berserk" in ch.effects and enc:
        return [error("You're berserk (the Berserker Axe's curse): no spells, only attacks on the nearest creature.")]
    held = backup.can_harm(state) if backup.harmful(key, S.SPELLS[key]) else ""
    if held:  # (backing up: only spells that help their side)
        return [error(held.replace("can't attack", "can't cast a spell at the enemies"))]
    if backup.blind(state) and _for_mate(state, key, targets):  # (shielding needs to see the fight)
        return [error(backup.no_cameras(state))]
    ring_wish = None  # (a Ring of Three Wishes asked for another spell: its Wish copies it, for a charge)
    if device and key != "wish" and ch.find_item(device):
        found = I.find(ch.find_item(device).name)
        if found and set(I.casts(*found)) == {"wish"}:
            if S.SPELLS[key]["level"] > 8:
                return [error(f"Wish can copy spells of level 8 or lower, and {titled(key)} is level "
                              f"{S.SPELLS[key]['level']}.")]
            ring_wish = _device_for(ch, "wish", device)
            if isinstance(ring_wish, Event):
                return [ring_wish]
            wish, device = True, None
    kept = WI.stored_cast(state, key, stored, slot) if stored else None  # (a Ring of Spell Storing, a Rod of
    if isinstance(kept, Event):  # Absorption's energy)
        return [kept]
    dev = _device_for(ch, key, device) if device or (not scroll and not wish and not stored and key not in ch.spells) \
        else None
    if isinstance(dev, Event):
        return [dev]
    if scroll:
        if key not in S.CLASS_SPELLS.get(ch.cls, []) and key not in ch.spells:
            return [error(f"The scroll's writing means nothing to you: {titled(key)} isn't on the {ch.cls} spell "
                          "list. Someone who casts it could use it, or you could sell it.")]
    elif wish and ring_wish:  # (the ring's charge pays: no slot, no need to know Wish)
        pass
    elif wish:  # (/cast wish fireball: Wish copies any spell of level 8 or lower, for its own level 9 slot)
        if "wish" not in ch.spells:
            return [error("You don't know Wish.")]
        if S.SPELLS[key]["level"] > 8 or key == "wish":
            return [error(f"Wish can copy spells of level 8 or lower, and {titled(key)} is level "
                          f"{S.SPELLS[key]['level']}.")]
        if ch.slots_left(9) <= 0:
            return [error("You have no level 9 spell slot left for Wish. A long rest restores it.")]
        if enc and _slot_spent_this_turn(enc):
            return [error("You've already spent a spell slot this turn. 2024 rules: one slotted spell per turn "
                          "(cantrips are fine).")]
    elif dev or (kept and kept["ring"]):
        pass
    elif key not in ch.spells:
        return [error(f"You don't know {titled(key)}. Your spells: {', '.join(titled(s) for s in ch.spells) or 'none'}.")]
    if ch.armor and not ch.trained_for(ch.armor):
        return [error(f"You can't cast spells while wearing armor you're not trained with ({ch.armor}). "
                      f"Take it off first: /unequip armor.")]
    sp = dict(S.SPELLS[key])  # (a copy: Metamagic and Elemental Affinity change it for this casting)
    if ch.raging:
        return [error("You can't cast spells while raging.")]
    if _voiceless(ch):  # (an invisible stalker's Vortex)
        return [error(f"You can't cast spells while caught in {ch.grappled_by['name']}'s vortex: the wind tears the "
                      "words from your mouth. Break free first: /escape.")]
    if ch.form_mute and not (ch.shape_spell and key == ch.shape_spell):
        back = ("/cast end" if ch.concentration == ch.shape_spell else f"/cast {ch.shape_spell} end") \
            if ch.shape_spell else "/features wild shape end, a bonus action"
        return [error(f"You can't cast spells as a {ch.form} (a spell you're concentrating on keeps going). Return "
                      f"to your own form first: {back}.")]
    if sp["kind"] == "reaction":
        return [error(f"{titled(key)} is a reaction. The app offers it when {sp.get('when', 'an attack would hit you')}.")]
    if sp["kind"] == "smite":  # cast right after a hit: say so now, and the next melee hit smites
        return arm_smite(state, slot) if key == "divine smite" else arm_smite_spell(state, key, slot)
    mm = _metamagic(state, key, sp, metamagic, bool(scroll or dev))
    if isinstance(mm, Event):
        return [mm]
    mm_cost = sum(C.METAMAGIC[m][0] for m in mm if m != "empowered spell")  # (Empowered: paid when used)
    if "quickened spell" in mm:
        sp["time"] = "bonus"
    if "distant spell" in mm:
        sp.pop("reach", None)
        if sp.get("ranged") is False:
            sp["ranged"] = "any"
    if "empowered spell" in mm:
        sp["empower"] = max(1, ch.mod("CHA"))

        def pay():  # one point for the whole casting, however many dice or targets it rerolls
            if not pay.paid:
                pay.paid = True
                ch.used["sorcery points"] = ch.used.get("sorcery points", 0) + C.METAMAGIC["empowered spell"][0]
        pay.paid = False
        sp["pay"] = pay
    if ch.affinity and sp.get("type") == ch.affinity and sp.get("damage") and ch.mod("CHA") > 0:
        sp["affinity"] = ch.mod("CHA")  # Elemental Affinity: + CHA to one damage roll
    if (ch.cls == "druid" and ch.level >= 7 and sp["level"] == 0 and sp.get("damage") and ch.mod("WIS") > 0
            and key in S.CLASS_SPELLS["druid"]):
        sp["affinity"], sp["bonus_label"] = ch.mod("WIS"), "potent spellcasting"  # Elemental Fury: + WIS
    if key in ("magic weapon", "shillelagh", "true strike"):
        held = ch.weapon and E.weapon(ch.weapon)
        if not held:
            return [error(f"{titled(key)} needs a weapon in your hand. Ready one first: /equip <weapon>.")]
        if key == "magic weapon" and held["magic"]:
            return [error(f"Your {ch.weapon} is already magic: Magic Weapon only works on an ordinary one.")]
        if key == "shillelagh" and held["base"] not in ("club", "quarterstaff"):
            return [error(f"Shillelagh needs a club or a quarterstaff in your hand, not a {ch.weapon}.")]
    if ch.concentration == "antimagic field" and key != "antimagic field":
        return [error("No spell works inside your Antimagic Field. /cast end drops it, if you need your magic.")]
    if key == "warding bond":  # (a willing companion, not yourself)
        q = " ".join(targets or []).strip()
        if not (q and state.companion(q)):
            names = ", ".join(c.name for c in state.companions)
            return [error("Warding Bond links you to a willing companion: /cast warding bond on <companion>. "
                          + (f"Your companions: {names}." if names else "You have no companions with you."))]
    if key == "mage armor" and ch.armor:
        return [error(f"Mage Armor only works while you wear no armor (you're wearing {ch.armor}).")]
    if sp.get("modes"):  # (Eyebite: one of its effects)
        mode = mode or sp.get("default_mode")  # (Calm Emotions: calm, unless you soothe yourself)
        if mode not in sp["modes"]:
            return [error(f"Pick an effect for {titled(key)}: {', '.join(sp['modes'])}. For example: /cast {key} "
                          f"{next(iter(sp['modes']))} at the ogre.")]
        sp.update(sp["modes"][mode])
    if key == "dispel evil and good" and mode in ("dismiss", "break"):
        return _dispel_evil(state, dice, mode, targets)
    choice = None  # Protection from Energy's damage type, Enhance Ability's ability
    if sp.get("choose"):
        pick = " ".join(targets or []).lower().strip()
        choice = next((o for o in sp["choose"] if pick and o.lower().startswith(pick[:3])), None)
        if not choice:
            return [error(f"Pick one for {titled(key)}: {', '.join(sp['choose'])}. For example: /cast {key} "
                          f"{sp['choose'][0].lower()}.")]
        targets = None
    guided = None  # the skill Guidance helps with
    if sp.get("skill"):
        try:
            what, guided = rules.resolve_stat(targets[0] if targets else "")
        except ValueError:
            what = None
        if what != "skill":
            return [error(f"Pick a skill for {titled(key)}, e.g. /cast {key} stealth.")]
        targets = None
    moving_mark = key in MARKS and ch.concentration == key and mark_can_move(state)  # free once its target drops
    if key in MARKS and ch.concentration == key and not moving_mark:
        marked = enc.get(ch.marked) if enc and ch.marked else None
        if marked and marked.active:
            return [error(f"Your {titled(key)} is still on {marked.name}. It can move to a new target once "
                          f"{marked.name} drops.")]
        # its target got away alive: casting it again is a new casting, with a new slot
    again = (key == "spiritual weapon" or sp.get("again")) and ch.concentration == key  # used again: no slot
    if again and sp.get("again_time"):  # (Flaming Sphere: a bonus action to ram it into someone)
        sp["time"] = sp["again_time"]
    if sp["time"] == "long" and enc:
        took = sp.get("cast_minutes", 10)
        return [error(f"{titled(key)} takes {took} minute{'s' if took > 1 else ''} to cast, so it can't be done "
                      "in a fight.")]
    ritual = sp.get("ritual") and not enc and not scroll and not dev  # outside a fight, a ritual needs no slot
    free = None  # a feature (or a scroll) that casts it without a slot
    spell_dc, attack_parts = ch.spell_dc, ch.spell_attack_parts()
    lineage = key in ch.species_spells and not scroll and not dev  # from the hero's species: their own ability
    if lineage:
        spell_dc, attack_parts = ch.species_spell_stats()
    if wish and ring_wish:  # (Wish from the ring copies it, at its own level: a charge pays)
        dev = ring_wish
        plan = _device_plan(state, dev[0], "wish", dev[1], None)
        if isinstance(plan, Event):
            return [plan]
        slot, cost = 0, plan[1]
        free = "device"
        sp["time"] = "action"
    elif wish:  # (no slot of its own, at its own level: Wish's level 9 slot pays for it)
        slot, free = 0, "wish"
        sp["time"] = "action"
    elif kept:  # (stored: the ring's spell at its caster's slot, DC and attack; or the rod's energy as your slot)
        slot, free = kept["slot"], "stored"
        if kept["ring"]:
            spell_dc, attack_parts = kept["dc"], [(titled(stored), kept["attack"])]
    elif scroll:  # no slot: the scroll is used up instead, and its level sets the DC and attack bonus
        slot, free = 0, "scroll"
        spell_dc, bonus = E.SCROLL_STATS[sp["level"]]
        attack_parts = [("scroll", bonus)]
    elif dev:  # no slot: the item's charges pay, at its level, with its DC and attack bonus if it has them
        item, spec = dev
        plan = _device_plan(state, item, key, spec, slot)
        if isinstance(plan, Event):
            return [plan]
        slot, cost = plan
        free = "device"
        spell_dc = spec.get("dc", spell_dc)
        if spec.get("attack"):
            attack_parts = [(titled(item), spec["attack"])]
        if spec.get("beasts"):
            sp["ctype"] = "beast"
        if spec.get("bead"):  # (a prayer bead's spell: a bonus action)
            sp["time"] = "bonus"
    elif sp["level"] == 0 or moving_mark or ritual:
        slot = 0
    elif again:
        slot = ch.concentration_slot
    elif key == "hunter's mark" and not slot and ch.uses_left("favored enemy"):
        slot, free = 0, "favored enemy"
    elif lineage and not slot and ch.uses_left(f"{key} (free)"):
        slot, free = 0, f"{key} (free)"
    elif lineage and not any(ch.slots_max):
        return [error(f"You've used your free casting of {titled(key)}. It comes back after a long rest.")]
    elif sp["level"] == 1 and slot in (None, 1) and ch.cls in ("cleric", "druid") and "candle" in ch.potions:
        slot, free = 1, "candle"  # (a lit Candle of Invocation: level 1 spells without slots)
    elif not slot and ch.uses_left("magic initiate") and _initiate_spell(ch) == key:
        slot, free = 0, "magic initiate"
    elif not slot and any(C.INVOCATION_SPELLS.get(i) == key for i in ch.invocations):
        slot, free = 0, next(i for i in ch.invocations if C.INVOCATION_SPELLS.get(i) == key)
    else:
        slot = slot or next((lvl for lvl in range(sp["level"], 10) if ch.slots_left(lvl) > 0), sp["level"])
        if slot < sp["level"]:
            return [error(f"{titled(key)} needs at least a level {sp['level']} slot.")]
        if slot > 9 or ch.slots_left(slot) <= 0:
            return [error(f"You have no level {slot} spell slots left. A long rest restores them.")]
    spends_slot = bool(slot) and not again and free not in ("device", "stored", "candle")
    if sp.get("more_targets") and slot:  # (Chain Lightning, Hold Monster...: one more target per slot level up)
        sp["burst"] = sp.get("burst", 1) + max(0, slot - sp["level"])

    kind = sp["kind"]
    needs_enemy = (kind in ("attack", "save", "auto", "strike", "word") or sp.get("targeted")) and not (
        sp.get("evoke") and not again)  # (Flame Blade: the first casting only puts the blade in your hand)
    chosen: list[Combatant] = []
    if needs_enemy:
        if not enc:
            return [error("There's nothing to target. Describe what you do and the GM will respond.")]
        queries = targets or [None]
        if sp.get("burst"):
            if not targets:  # nobody named: everyone it can reach, up to its size
                pool = enc.far_enemies() if sp.get("not_close") else (enc.close_enemies() or enc.far_enemies())
                chosen = [e for e in pool if e.active][: sp["burst"]]
                queries = []
                if not chosen:
                    return [error(f"No enemies at range for {titled(key)}." if sp.get("not_close") else
                                  "There's nothing to target.")]
            queries = queries[: sp["burst"]]
        elif not sp.get("area") and kind != "auto" and not sp.get("rays"):
            queries = queries[:1]
        if sp.get("area") and not targets:  # a 15-foot cone or cube: everyone within reach
            queries = []
            chosen = list(enc.close_enemies())
            if not chosen:
                return [error(f"No enemies are close enough. {titled(key)} only reaches 15 feet: enemies within "
                              "your reach.")]
        for q in queries:
            t = _target(state, q)
            if isinstance(t, Event):
                return [t]
            if kind == "strike" and t.range == "far" and "ranged" not in E.weapon(ch.weapon)["props"]:
                return [error(f"{t.name} is out of reach of your {ch.weapon}: move in first (/move "
                              f"{t.name.lower()}).")]
            if t.range == "far" and ((kind == "attack" and sp.get("ranged") is False) or sp.get("reach")):
                return [error(f"{t.name} is out of reach. {titled(key)} needs you right next to it: move in first "
                              f"(/move {t.name.lower()}).")]
            if sp.get("area") and t.range == "far":
                return [error(f"{t.name} is too far away for {titled(key)}, which only reaches 15 feet. Move in "
                              f"(/move {t.name.lower()}), or cast it at the enemies within reach.")]
            if sp.get("not_close") and t.range == "close":
                return [error(f"{t.name} is right next to you: {titled(key)} would catch you in the blast. Aim it "
                              "at enemies at range, or back off first.")]
            only = "humanoid" if sp.get("humanoid") else sp.get("ctype")  # (Dominate Beast: beasts)
            if only and t.ctype != only:
                return [error(f"{titled(key)} only works on {only}s, and {t.name} is "
                              f"{'an' if t.ctype[:1] in 'aeiou' else 'a'} {t.ctype or 'monster'}.")]
            if sp.get("no_retry") and t.flags.get("resisted") == ["spell", key]:  # (Eyebite)
                return [error(f"{t.name} has already resisted this {titled(key)}: pick another creature.")]
            if t not in chosen:
                chosen.append(t)
        if sp.get("reach") and chosen and not any(c.range == "close" for c in chosen):  # (Bestow Curse: a touch)
            return [error(f"No enemy is within your reach. {titled(key)} needs you right next to it: move in first "
                          f"(/move {chosen[0].name.lower()}).")]
        if sp.get("reach"):
            chosen = [c for c in chosen if c.range == "close"]

    # Who a healing spell is for: (None) the player, a companion, an enemy in the fight, or (their name) someone
    # in the story the game keeps no HP for, whose healing the GM tells.
    patient: Combatant | Companion | str | None = None
    if kind == "heal" and targets and not sp.get("group"):
        q = targets[0].lower().strip()
        mate = backup.other(state) if state.the_partner else None
        if mate and q and mate.name.lower().startswith(q):
            patient = "mate"  # (the other of the hero and their partner)
        elif q and q not in ("me", "self", "myself", "you", "yourself") and not ch.name.lower().startswith(q):
            patient = find_ally(state, q) or (enc.find(q) if enc else None) or " ".join(targets[0].split())[:60]
    cure = None
    if kind == "cure":
        curable = [c for c in sp["cures"] if c in ch.conditions or (c == "exhaustion" and ch.exhaustion)
                   or (c == "drained" and ch.drained)]  # (Greater Restoration: a level of exhaustion, lost max HP)
        cure = (targets[0].lower().strip() if targets else (curable[0] if len(curable) == 1 else None))
        if cure not in curable:
            return [error(f"{titled(key)} ends one of: {', '.join(sp['cures'])}. "
                          + (f"You're {', '.join(curable)}: say which, e.g. /cast {key} {curable[0]}."
                             if curable else "You have none of them."))]
    leap = None  # Misty Step: next to this enemy, or (None) out of everyone's reach
    if kind == "teleport" and enc and targets:
        leap = _target(state, targets[0])
        if isinstance(leap, Event):
            return [leap]

    walled: list[Combatant] = []
    if kind == "wall":  # Wall of Force, Wall of Stone, Wall of Ice, Forcecage, Resilient Sphere, Prismatic Wall
        walled = _wall_targets(state, key, sp, targets)
        if isinstance(walled, Event):
            return [walled]
        chosen = walled
    shape_plan = None
    if kind == "shape":  # Polymorph, True Polymorph, Shapechange, Animal Shapes: who becomes what
        shape_plan = _shape_plan(state, key, targets)
        if isinstance(shape_plan, Event):
            return [shape_plan]
        if isinstance(shape_plan[0], Combatant):
            chosen = [shape_plan[0]]
    if sp.get("once_per_rest") and ch.prayed and all(c.prayed for c in state.companions):
        return [error(f"{titled(key)} has already helped " + ("everyone" if state.companions else "you")
                      + " since your last long rest. It works on each creature once until then.")]
    if spends_slot and enc and enc.is_player_turn and enc.slot_spell_cast:
        return [error("You've already spent a spell slot this turn. 2024 rules: one slotted spell per turn "
                      "(cantrips are fine).")]
    if sp["time"] != "long":
        err = _spend(state, sp["time"], magic=sp["time"] != "bonus")
        if err:
            return [error(err)]
    elif actions.cant_act(state):
        return [error(actions.cant_act(state))]
    countered: list[Event] = []
    if enc and sp["level"] >= 1 and "subtle spell" not in mm and not again:  # (Subtle Spell can't be seen)
        countered, stopped = _counterspell(state, dice, key)
        if stopped:
            return [Event("info", f"✨ You start to cast [b #bb9af7]{titled(key)}[/]...", f"PC casts {key}")] + countered
    if spends_slot:
        ch.slots_used[slot - 1] += 1
        if enc:
            enc.slot_spell_cast = True
    if mm_cost:
        ch.used["sorcery points"] = ch.used.get("sorcery points", 0) + mm_cost
    if free == "scroll":
        ch.remove_item(scroll)
    elif free == "stored":
        WI.spend_stored(state, key, stored, slot)
    elif free == "wish":
        ch.slots_used[8] += 1
        if enc:
            enc.slot_spell_cast = True
    elif free == "device":
        spent = _spend_charges(state, dice, dev[0], key, dev[1], cost)
        if isinstance(spent, list):  # (a Wind Fan tearing, an Amulet of the Planes misfiring)
            return spent
    elif free and free != "candle":
        ch.spend_use(free)
    events: list[Event] = []
    highest = max((lvl for lvl, n in enumerate(ch.slots_max, 1) if n), default=0)
    if free == "scroll" and sp["level"] > highest:  # above your own spells: a check to read it (2024)
        dc = 10 + sp["level"]
        events, ok = actions.ability_check(state, dice, ch.spell_ability or ch.species_spell_ability, dc,
                                           why=f"reading {titled(key)} from a scroll",
                                           stakes="the spell fades from the scroll")
        if not ok:
            return events + [info(f"   The words of {titled(key)} fade from the scroll before you can finish "
                                  "them, and it crumbles to dust.", f"PC fails to cast {key} from a scroll")]
    lead = len(events)
    if key == "bestow curse" and (slot or 0) >= 5:  # (a level 5+ slot: no concentration, 8 hours or more)
        sp["concentration"] = False
    if sp.get("concentration") and not moving_mark and not again:
        events += actions.drop_concentration(state)
        ch.concentration = key
        ch.concentration_slot = slot or sp["level"]
        actions.start_spell_timer(state, sp.get("minutes"))
    if ritual or sp["time"] == "long":
        state.advance(10 if ritual else sp.get("cast_minutes", 10))
    slot_note = (f" with your {dev[0]}{spent[0]}" if free == "device" else
                 " from a scroll, which crumbles to dust" if free == "scroll" else
                 f" from your {stored} (level {slot})" if free == "stored" else
                 " through Wish (level 9 slot)" if free == "wish" else
                 " in the candle's light (no slot)" if free == "candle" else
                 " as a ritual (10 minutes, no slot)" if ritual else
                 f" ({sp.get('again_note', 'the weapon strikes again')})" if again else
                 f" (level {slot} slot)" if slot else
                 " (free, from your lineage: once per long rest)" if free and free.endswith(" (free)") else
                 f" (free: {titled(free)})" if free else "")
    mm_note = (f", {' and '.join(titled(m) for m in mm)}"
               + (f" ({mm_cost} sorcery point{'s' if mm_cost > 1 else ''}"
                  + (", and 1 more if Empowered rerolls anything)" if "empowered spell" in mm else ")")
                  if mm_cost else " (1 sorcery point if it rerolls anything)") if mm else "")
    events.insert(lead, Event("info", f"✨ You cast [b #bb9af7]{titled(key)}[/]{slot_note}{mm_note}.",
                              f"PC casts {key}{slot_note}{mm_note}" + (f" at {', '.join(c.name for c in chosen)}"
                                                                      if chosen else "")
                              + ("; Subtle Spell: no one can tell they cast it" if "subtle spell" in mm else "")
                              + ("; Careful Spell: allies in it succeed on the save and take no damage"
                                 if "careful spell" in mm else "")))
    events[lead + 1:lead + 1] = countered + (spent[1] if free == "device" else [])  # (a Counterspell it pushed
    # through; the item crumbling with its last charge)
    if kind != "teleport" and "subtle spell" not in mm:
        events += _reveal(state)
    if chosen:
        enc.last_target = chosen[0].id
        if not sp.get("bead"):  # (a Delayed Blast Fireball's bead touches no one until it explodes)
            events += _time_starts(state)

    extra_levels = max(0, slot - sp["level"]) if slot else 0
    potent = ch.subclass == "evoker" and ch.level >= 3 and sp["level"] == 0
    if kind == "attack" and sp.get("evoke") and not again:
        events.append(Event("combat", f"   {sp['evoke']} [dim](Cast it again to attack with it: "
                                      f"/cast {key} <target>, an action, no slot.)[/dim]", f"PC: {sp['evoke']}"))
    elif kind == "attack":
        rays = sp.get("rays", 1) + (extra_levels if sp.get("rays") else 0)
        if sp.get("beams"):  # Eldritch Blast: more beams, not more dice
            rays = 1 + (ch.level >= 5) + (ch.level >= 11) + (ch.level >= 17)
            if "agonizing blast" in ch.invocations:
                sp["add_mod"] = True
        for i in range(rays):
            t = chosen[i % len(chosen)]
            if not t.active:
                alive = [c for c in chosen if c.active] or enc.active_enemies()
                if not alive:
                    break
                t = alive[0]
            if rays > 1:
                events.append(Event("combat", f"   [dim]{'Beam' if sp.get('beams') else 'Ray'} {i + 1} of {rays}[/dim]"))
            events += _spell_attack(state, dice, key, sp, t, attack_parts, extra_levels, potent)
            if sp.get("shatter"):  # (Ice Knife: hit or miss, the shard explodes)
                events += _shatter(state, dice, t, sp["shatter"], extra_levels, spell_dc)
    elif kind == "save" and sp.get("bead"):
        ch.choices[key] = 12 + extra_levels  # (the d6s in the bead: one more each time your turn ends)
        for t in chosen:
            t.flags["bead"] = ["spell", key]
        events.append(Event("combat", f"   🔥 A glowing bead hangs among {', '.join(t.name for t in chosen)}: "
                                      f"{ch.choices[key]}d6 fire, growing each turn. [dim](/cast end sets it "
                                      "off.)[/dim]", f"Delayed Blast Fireball bead ({ch.choices[key]}d6) among "
                                                     f"{', '.join(t.name for t in chosen)}"))
    elif kind == "save" and sp.get("maze"):
        t = chosen[0]
        t.flags["banished"] = t.flags["mazed"] = ["spell", key]
        t.status = "banished"
        _clear_condition(t, "invisible")
        events.append(Event("combat", f"   [#e0af68]{t.name} vanishes into a maze on another plane.[/] [dim](Each "
                                      "round it tries to find the way out: a DC 20 INT check.)[/dim]",
                            f"{t.name} is in the Maze: out of the fight while the PC concentrates, or until it "
                            "escapes (DC 20 INT check each round)"))
        if _holding(state, t):
            events += actions.release_grapple(state)
        events += _banished_wait(state)
    elif kind == "save" and sp.get("divine"):
        events += _divine_word(state, dice, chosen, spell_dc)
    elif kind == "save" and sp.get("prismatic"):
        events += _prismatic_spray(state, dice, chosen, spell_dc)
    elif kind == "save":
        if key == "storm of vengeance":
            ch.choices[key] = 1  # (its first turn: the thunder; _storm counts on from here)
        if sp.get("types") and chosen:  # (Conjure Elemental: the element that hurts it most)
            sp["type"] = ch.choices[key] = _best_type(chosen[0], sp["types"], sp["type"])
        if sp.get("zone") and enc:  # a lingering area: whoever it's moved onto or placed on is in it
            if again or not sp.get("concentration"):
                for e in enc.enemies():
                    if e.flags.get("zoned") == ["spell", key]:
                        del e.flags["zoned"]
            for t in chosen:
                t.flags["zoned"] = ["spell", key]
            if not sp.get("concentration") and sp.get("minutes"):  # (Grease: a minute, no concentration)
                if key not in ch.effects:
                    ch.effects.append(key)
                ch.effect_until[key] = state.clock + sp["minutes"]
            if sp.get("zone_only") and not again:  # it bites when they start or end a turn in it, not now
                names = ", ".join(t.name for t in chosen)
                events.append(Event("combat", f"   {names} {'is' if len(chosen) == 1 else 'are'} in the "
                                              f"{titled(key)}.", f"{names} in the {key}"))
                chosen = []
        dmg = dice.roll(_scaled(sp, ch.level, extra_levels)) if sp.get("damage") and chosen else None
        if dmg:
            _, note = _empower(dice, dmg, sp.get("empower", 0), sp.get("pay"))
            bonus = sp.pop("affinity", 0)
            note += _weaken_roll(state, dice, dmg)
            events.append(Event("roll", f"   🎲 Damage · {dmg.detail()}{note}" + (
                f" + {bonus} [dim]({sp.get('bonus_label', 'elemental affinity')})[/dim] = {dmg.total + bonus}"
                if bonus else "")))
            dmg.modifier += bonus
        dmg2 = None  # a second kind of damage (Flame Strike: fire and radiant)
        if sp.get("damage2"):
            dmg2 = dice.roll(_scaled({"damage": sp["damage2"], "upcast": sp.get("upcast2"), "level": sp["level"]},
                                     ch.level, extra_levels))
            events.append(Event("roll", f"   🎲 {sp['type2'].title()} damage · {dmg2.detail()}"))
        for t in chosen:  # (Sacred Flame: "no benefit from Half Cover or Three-Quarters Cover")
            heightened = "heightened spell" in mm and t is chosen[0]
            if sp.get("sleep") and "exhaustion" in t.condition_immune:  # (Sleep: undead and constructs don't sleep)
                events.append(Event("combat", f"   [dim]{t.name} doesn't sleep: it shrugs off the spell.[/dim]",
                                    f"{t.name} unaffected (doesn't sleep)"))
                continue
            only = "humanoid" if sp.get("humanoid") else sp.get("ctype")  # (Calm Emotions: humanoids only)
            if only and t.ctype != only:
                events.append(Event("combat", f"   [dim]{t.name} isn't {'an' if only[0] in 'aeiou' else 'a'} {only}: "
                                              "the spell doesn't touch it.[/dim]", f"{t.name} unaffected"))
                continue
            if t.ctype in sp.get("immune_types", ()):  # (Flesh to Stone: constructs)
                events.append(Event("combat", f"   [dim]{t.name} is unaffected ({t.ctype}).[/dim]",
                                    f"{t.name} unaffected"))
                continue
            adv = rules.combine(-1 if heightened else 0, 1 if sp.get("fought_adv") else 0)  # (Dominate: you're
            ev, ok = _monster_save(dice, t, sp["save"], spell_dc, cover=key != "sacred flame",  # fighting it)
                                   adv=adv, magic=True)
            if heightened:
                ev.text += " [dim](Heightened: disadvantage)[/dim]"
            events.append(ev)
            if dmg:
                amount = (dmg.total // 2 if potent and not sp.get("half") else 0) if ok else dmg.total
                if sp.get("half"):  # (an assassin's Evasion)
                    amount = _saved_damage(t, sp["save"], ok, dmg.total)
                if sp.get("always"):  # (Heat Metal: the save is only against dropping it)
                    amount = dmg.total
                parts = {sp["type"]: amount}
                if amount and "curse:wither" in t.flags:  # (Bestow Curse: 1d8 more necrotic)
                    w = dice.roll("1d8")
                    events.append(Event("roll", f"   🎲 Your curse · {w.detail()} necrotic"))
                    parts["necrotic"] = parts.get("necrotic", 0) + w.total
                if dmg2:
                    parts[sp["type2"]] = parts.get(sp["type2"], 0) + _saved_damage(t, sp["save"], ok, dmg2.total)
                events += damage_monster(state, dice, t, parts)
            flag = sp.get("flag")
            if flag and not ok and t.active:
                t.flags[flag] = ["spell", key]
                if sp.get("save_ends"):
                    t.save_ends[flag] = [sp["save"], spell_dc, key]
                what = {"outlined": "is outlined in glittering light: attacks against it have advantage",
                        "enfeebled": "is weakened: its melee attacks have disadvantage",
                        "slow": "is slowed: -2 AC and DEX saves, half speed, no reactions, one attack a turn",
                        "baned": "is baned: it takes 1d4 off its attack rolls and saves",
                        "haunted": "is haunted by its worst fears: Disadvantage on its attacks",
                        "confused": "is confused: it can't react, and a d10 each turn decides what it does",
                        "banished": "vanishes to a harmless demiplane, out of the fight while you concentrate",
                        "reduced": "shrinks a size: Disadvantage on STR saves, and 1d4 less damage from its attacks",
                        "befuddled": "is befuddled: it can't cast spells",
                        "calmed": "calms down: it has no wish to fight you, until it or its allies are hurt",
                        "phantasm": "believes your phantasm is real: 2d8 psychic at the start of each of your turns",
                        "curse:dread": "is cursed: Disadvantage on its attacks against you",
                        "curse:dodge": "is cursed: a WIS save at the start of each of its turns, or it only dodges",
                        "curse:wither": "is cursed: 1d8 more necrotic whenever you hurt it with an attack or a "
                                        "spell",
                        }.get(flag) or (f"has Disadvantage on {flag[6:].upper()} saves"
                                        + (" and checks: it's cursed" if key == "bestow curse" else "")
                                        if flag.startswith("curse:") else f"is {flag}")
                if sp.get("study"):
                    what += " (it studies it at the end of each of its turns: an INT check against your DC)"
                elif sp.get("save_ends"):
                    what += " (it repeats the save at the end of each of its turns)"
                events.append(Event("combat", f"   [#e0af68]{t.name} {what}.[/]", f"{t.name} {flag}"))
                if flag in ("slow", "confused"):
                    t.reaction_used = True
                if flag == "reduced" and t.size in SIZES[1:]:
                    t.size = SIZES[SIZES.index(t.size) - 1]
                if flag == "banished":
                    t.status = "banished"
                    if enc.active_enemies():  # (with none left, _banished_wait says it all)
                        events.append(Event("combat", "   [dim](/cast end brings it back whenever you like.)[/dim]"))
                    _clear_condition(t, "invisible")
                    if _holding(state, t):
                        events += actions.release_grapple(state)
            if ok and t.active and sp.get("rooted_on_save"):  # (Flesh to Stone, Irresistible Dance)
                _flag(state, t, "rooted", "start")
                events.append(Event("combat", f"   {t.name} can't move until your next turn.", f"{t.name} speed 0"))
            if ok and sp.get("no_retry"):
                t.flags["resisted"] = ["spell", key]
            if ok and sp.get("ends_on_save") and len(chosen) == 1 and ch.concentration == key:
                events += actions.drop_concentration(state)  # (Phantasmal Killer: a success ends it)
            if not ok and t.active and sp.get("grip") and _add_condition(t, "restrained"):  # (Conjure Elemental)
                t.flags["gripped"] = ["spell", key]
                t.flags["cond:restrained"] = ["spell", key]
                events.append(Event("combat", f"   [#e0af68]The spirit engulfs {t.name}: Restrained.[/] [dim](At the "
                                              "start of each of its turns it saves again: 4d8 more on a failure, "
                                              "free on a success.)[/dim]", f"{t.name} restrained by the spirit"))
            if not ok and t.active and sp.get("control"):
                events += _control(state, t, key, sp)
            if not ok and dmg and sp.get("sap_max") and t.status in ("active", "dead"):  # (Harm: max HP down too)
                t.hp_max = max(1, t.hp_max - dmg.total)
                t.hp = min(t.hp, t.hp_max)
                if t.active:
                    events.append(Event("combat", f"   {t.name}'s max HP drops by {dmg.total}, to {t.hp_max}.",
                                        f"{t.name} max HP now {t.hp_max}"))
            if not ok and t.active and sp.get("later"):  # (Vitriolic Sphere: more acid at the end of its next turn)
                t.flags["acid_later"] = ["later", sp["later"]]
            if not ok and t.active and sp.get("heat"):  # (Heat Metal: it holds on to the red-hot metal)
                _flag(state, t, "red-hot", "start")
                events.append(Event("combat", f"   {t.name} keeps hold of the red-hot metal: Disadvantage on its "
                                              "attacks until your next turn.", f"{t.name} has Disadvantage on "
                                              "attacks until the PC's next turn (Heat Metal)"))
            cond = sp.get("condition")
            if cond and not ok and t.active:
                if _add_condition(t, cond, sp.get("rounds")):
                    if sp.get("save_ends"):
                        t.save_ends[cond] = [sp["save"], spell_dc, key]
                    if sp.get("also"):
                        _add_condition(t, sp["also"])
                        cond = f"{sp['also']} and {cond}"
                    if sp.get("hold"):  # (Eyebite: it lasts while you concentrate)
                        t.flags[f"cond:{sp['condition']}"] = ["spell", key]
                    for mark in ("wakes", "worse", "fleeing", "dazzle", "compelled"):  # (Sleep, Hypnotic Pattern,
                        # Fear, Color Spray, Compulsion)
                        if sp.get(mark):
                            t.flags[{"wakes": "entranced", "worse": "drowsy"}.get(mark, mark)] = ["spell", key]
                    if sp.get("dazzle"):  # (until the end of your next turn)
                        _flag(state, t, "dazzle", "end")
                    if sp.get("lift") and t.range == "close":  # (Levitate, Reverse Gravity: up out of reach)
                        t.range = "far"
                    if sp.get("breaks_concentration") and t.concentrating:  # (Earthquake)
                        t.concentrating = ""
                    events.append(Event("combat", f"   [#e0af68]{t.name} is {cond}.[/]" + (
                        " [dim](It repeats the save at the end of each of its turns.)[/dim]"
                        if sp.get("save_ends") else f" [dim]({sp['cond_note']})[/dim]" if sp.get("cond_note")
                        else ""), f"{t.name} is {cond}"))
                    if rules.cannot_act(t.conditions) and _holding(state, t):  # an Incapacitated grappler lets go
                        events += actions.release_grapple(state)
                else:
                    events.append(Event("combat", f"   [dim]{t.name} can't be {cond}.[/dim]", f"{t.name} immune"))
            if not ok and sp.get("sap") and t.active:
                _flag(state, t, "sapped", "start")
                events.append(Event("combat", f"   {t.name} is shaken: Disadvantage on its next attack.",
                                    f"{t.name} has Disadvantage on its next attack"))
            if not ok and sp.get("push") and t.active and t.range == "close":
                t.range = "far"
                if sp.get("flee"):
                    t.reaction_used = True
                events.append(Event("combat", f"   {t.name} " + ("flees from you in terror, out of your reach."
                                                                  if sp.get("flee") else
                                                                  "is blasted 10 feet away, out of your reach."),
                                    f"{t.name} {'flees' if sp.get('flee') else 'pushed'} away"))
        if sp.get("flag") == "banished":  # (the last one there was: the fight waits for it)
            events += _banished_wait(state)
    elif kind == "wall":
        events += _wall(state, dice, key, sp, slot or sp["level"], walled, spell_dc)
    elif kind == "shape":
        events += _shape(state, dice, key, slot or sp["level"], shape_plan, spell_dc)
    elif kind == "summon":  # Giant Insect, Summon Dragon, Animate Objects, Animate Dead, Create Undead
        if choice:
            ch.choices[key] = choice.lower()  # (Summon Dragon: you share the resistance)
        events += summon(state, key, slot or sp["level"], choice.lower() if choice else None)
    elif kind == "word":  # Power Word Stun, Power Word Kill: no save, only a limit on its HP
        for t in chosen:
            events.append(Event("combat", f"   [dim]{t.name} has {t.hp} HP: "
                                          f"{'within' if t.hp <= sp['max_hp'] else 'over'} the spell's "
                                          f"{sp['max_hp']}.[/dim]", f"{t.name} {t.hp} HP vs {sp['max_hp']}"))
            if t.hp <= sp["max_hp"] and sp.get("kills"):
                events += _slain(state, t, f"{t.name} dies at your word!")
            elif t.hp <= sp["max_hp"]:
                if _add_condition(t, sp["condition"]):
                    t.save_ends[sp["condition"]] = [sp["save"], spell_dc, key]
                    events.append(Event("combat", f"   [#e0af68]{t.name} is {sp['condition']}.[/] [dim](It makes a "
                                                  f"{sp['save']} save at the end of each of its turns.)[/dim]",
                                        f"{t.name} is {sp['condition']}"))
                else:
                    events.append(Event("combat", f"   [dim]{t.name} can't be {sp['condition']}.[/dim]"))
            elif sp.get("damage"):
                r = dice.roll(_hurt(state, sp["damage"]))
                events.append(Event("roll", f"   🎲 {sp['type'].title()} · {r.detail()}"))
                events += damage_monster(state, dice, t, {sp["type"]: r.total})
            else:
                _flag(state, t, "rooted", "start")
                events.append(Event("combat", f"   {t.name} reels: it can't move until your next turn.",
                                    f"{t.name} speed 0 until the PC's next turn"))
    elif kind == "auto":
        darts = sp["darts"] + extra_levels
        bounced: dict[str, bool] = {}  # (a tarrasque's carapace: one d6 for the spell)
        carapace = any("reflective carapace" in t.traits for t in chosen)  # (its d6 can't land among the darts)
        with (contextlib.nullcontext() if carapace else  # (the darts strike together: one roll of their dice,
              actions.together([_hurt(state, sp["damage"])] * darts, titled(key))):  # side by side)
            for i in range(darts):
                t = chosen[i % len(chosen)]
                if not t.active:
                    alive = [c for c in chosen if c.active] or enc.active_enemies()
                    if not alive:
                        break
                    t = alive[0]
                if "reflective carapace" in t.traits:
                    if t.id not in bounced:
                        bounced[t.id], ev = _carapace(dice, t)
                        events += ev
                    if bounced[t.id]:  # (a 6: the dart turns on you)
                        r = dice.roll(_hurt(state, sp["damage"]))
                        events.append(Event("roll", f"   ✦ Dart {i + 1} → you · {r.detail()} {sp['type']}",
                                            f"Reflected dart: {r.total} {sp['type']} to the PC"))
                        events += actions.damage_player(state, dice, [(r.total, sp["type"])])
                    continue
                guard = _reaction_magic(t, "shield") if "shield" not in t.flags else None
                if guard:  # (a mage's Shield stops Magic Missile's darts)
                    t.used.append(guard["name"])
                    t.reaction_used = True
                    t.flags["shield"] = ["its_turn", 0]
                    _seen(t)
                    events.append(Event("combat", f"   🛡 [#f7768e]{t.name} casts Shield![/]", f"{t.name} casts Shield"))
                if "shield" in t.flags:
                    events.append(Event("roll", f"   ✦ Dart {i + 1} → {t.name} bursts harmlessly on its Shield."))
                    continue
                r = dice.roll(_hurt(state, sp["damage"]))
                n, note = _empower(dice, r, sp.get("empower", 0), sp.get("pay"))
                sp["empower"] = sp.get("empower", 0) - n
                events.append(Event("roll", f"   ✦ Dart {i + 1} → {t.name} · {r.detail()}{note}"))
                events += damage_monster(state, dice, t, {sp["type"]: r.total})
    elif kind == "heal":
        if sp["heal"] == "all" or sp["heal"].isdigit():  # Heal: 70 HP; Power Word Heal and Mass Heal: all of it
            amount = 10 ** 6 if sp["heal"] == "all" else int(sp["heal"]) + sp.get("upcast_flat", 0) * extra_levels
            events.append(Event("roll", "   💚 Healing · " + ("all lost HP" if sp["heal"] == "all" else
                                                             f"{amount} HP")))
        else:
            dice_expr = _scaled({"damage": sp["heal"], "upcast": sp.get("upcast")}, ch.level, extra_levels)
            bonus = ch.mod(ch.spell_ability) if ch.spell_ability and not sp.get("no_mod") else 0
            if slot and ch.subclass == "life" and ch.level >= 3:
                bonus += 2 + slot  # Disciple of Life
            beacon = ch.concentration == "beacon of hope" and patient is None  # (the most it can be)
            r = dice.roll(f"{actions.max_dice(dice_expr) if beacon else dice_expr}{signed(bonus)}")
            amount = max(1, r.total)
            events.append(Event("roll", f"   🎲 Healing · {r.detail()}" + (
                f" [dim](Beacon of Hope: {dice_expr} at its most)[/dim]" if beacon else "")))
        if sp.get("regen"):  # Regenerate: 1 HP at the start of each of your turns for the hour
            if key not in ch.effects:
                ch.effects.append(key)
            ch.effect_until[key] = state.clock + sp["minutes"]
        for cond in sp.get("ends", []):  # (Heal: blinded, deafened, poisoned...)
            healed = [patient] if not sp.get("group") else [None] + list(enc.allies() if enc else [])
            for who in healed:
                if who is None and cond in ch.conditions:
                    events += actions.cure_poison(state) if cond == "poisoned" else actions.set_condition(
                        state, cond, False)
                elif isinstance(who, Combatant) and cond in who.conditions:
                    _clear_condition(who, cond)
        if sp.get("once_per_rest"):  # Prayer of Healing: each of you once until a long rest
            skipped = [ch.name] if ch.prayed else []
            if not ch.prayed:
                ch.prayed = True
                events += actions.heal_player(state, amount)
            for comp in state.companions:
                if comp.prayed:
                    skipped.append(comp.name)
                else:
                    comp.prayed = True
                    events += heal_ally(state, comp, amount)
            if skipped:
                events.append(info(f"   [dim]{', '.join(skipped)} already had this prayer's help since the last "
                                   "long rest.[/dim]"))
        elif sp.get("group") and sp.get("pool"):  # Mass Heal: up to 700 HP shared, you first
            left = amount
            for a in [None] + list(enc.allies() if enc else state.companions):
                hp, top = (ch.hp, ch.hp_max) if a is None else (a.hp, a.hp_max)
                share = min(left, max(0, top - hp))
                if share:
                    events += actions.heal_player(state, share) if a is None else heal_ally(state, a, share)
                    left -= share
        elif sp.get("group"):  # you and every companion
            events += actions.heal_player(state, amount)
            for a in (enc.allies() if enc else [c for c in state.companions]):
                events += heal_ally(state, a, amount)
        elif patient == "mate":
            events += backup.heal_other(state, amount)
        elif isinstance(patient, str):
            events.append(info(f"   [#9ece6a]💚 {escape_markup(patient)} is healed by {amount} HP.[/]",
                               f"PC healed {patient} with {titled(key)}: {amount} HP (the app keeps no HP for them; "
                               "tell how it helps)"))
        else:
            events += heal_ally(state, patient, amount) if patient else actions.heal_player(state, amount)
    elif kind == "buff" and _for_mate(state, key, targets):
        events += _buff_mate(state, key, sp, choice)
    elif kind == "buff":
        if key in MARKS:
            t = chosen[0]
            ch.marked = t.id
            events.append(info(f"   🎯 {t.name} is {'cursed' if key == 'hex' else 'marked'}: +1d6 {MARKS[key]} damage "
                               "whenever you hit it.", f"{t.name} {'hexed (Disadvantage on STR checks)' if key == 'hex' else 'marked'}"))
            if ch.subclass == "hunter" and ch.level >= 3:  # Hunter's Lore
                lore = [f"{k}: {', '.join(v)}" for k, v in (("immune", t.immune), ("resists", t.resist),
                                                             ("vulnerable", t.vulnerable)) if v]
                events.append(info(f"   [dim]Hunter's Lore: {'; '.join(lore) or 'no immunities, resistances or vulnerabilities'}.[/dim]"))
        elif key == "time stop":
            r = dice.roll("1d4+1")
            if enc:
                ch.choices[key] = r.total - 1  # (the turns still to come after this one)
            events.append(Event("roll", f"   ⏳ Time stops · {r.detail()} turns in a row for you. [dim](It ends if "
                                        "anything you do affects another creature.)[/dim]",
                                f"Time Stop: the PC takes {r.total} turns in a row; it ends if they affect anyone "
                                "else"))
        elif key == "heroes' feast":
            events += _heroes_feast(state, dice)
        elif key == "guidance":
            ch.guidance = guided
            events.append(info(f"   🙏 For the next minute you add 1d4 to {titled(guided)} checks.",
                               f"Guidance: +1d4 on {guided} checks"))
        elif key not in ch.effects:
            ch.effects.append(key)
            if not sp.get("concentration") and sp.get("minutes"):
                ch.effect_until[key] = state.clock + sp["minutes"]
            if choice:
                ch.guidance = choice
                ch.choices[key] = choice.lower()
            if key == "mirror image":
                ch.images = 3
            if key == "warding bond":
                ch.choices[key] = state.companion(" ".join(targets or [])).name
            if key == "antilife shell" and enc:
                events += _shell_out(state)
            if key == "expeditious retreat" and enc:  # (you Dash as you cast it)
                enc.moves_left += 1
            note = f" AC is now {ch.ac}." if key in ("mage armor", "barkskin") else ""
            if key == "warding bond":
                bond = state.companion(" ".join(targets or [])).name
                events.append(info(f"   🔗 A bond links you and {bond} for an hour: +1 AC, and they resist all "
                                   "damage, but you take the same damage they do.",
                                   f"Warding Bond: {bond} has +1 AC and resists all damage; the PC takes the same "
                                   "damage they do (1 hour, ends if the PC drops to 0 HP)"))
            else:
                events.append(info(f"   {S.desc(key)}{note}", f"PC is under {titled(key)}"
                                   + (f" ({choice})" if choice else "")))
            if key == "protection from poison" and "poisoned" in ch.conditions:
                events += actions.cure_poison(state)
            for cond in {"freedom of movement": ("paralyzed", "restrained"),
                         "calm emotions": ("charmed", "frightened")}.get(key, ()):
                if cond in ch.conditions:
                    events += actions.set_condition(state, cond, False)
            if key == "magic weapon":  # +1, +2 with a level 3-5 slot, +3 with level 6+
                ch.enchanted = {"weapon": ch.weapon, "bonus": 3 if slot >= 6 else 2 if slot >= 3 else 1}
                events[-1].text += f" [dim](Your {ch.weapon} is +{ch.enchanted['bonus']}.)[/dim]"
            if key == "greater invisibility" and "invisible" not in ch.conditions:
                ch.conditions.append("invisible")
                ch.hide_invisible = False
        if key == "guardian of faith":
            ch.choices[key] = 60  # (the damage it has left to deal)
        if (sp.get("aura") or key == "guardian of faith") and enc:  # it washes over everyone already in reach
            for t in enc.close_enemies():
                events += _spirit_guardians(state, dice, t)
    elif kind == "strike":  # True Strike: one attack with your weapon, guided by your spellcasting ability
        events += _resolve_player_attack(state, dice, chosen[0], ch.weapon, "ranged" in E.weapon(ch.weapon)["props"],
                                         tag="true strike", true_strike=True)
    elif kind == "teleport":
        if not enc:
            events.append(info(f"   💨 {S.desc(key)}", f"PC teleports up to {sp.get('feet', 30)} feet"))
        elif leap:
            leap.range, leap.cover = "close", ""  # (round any cover)
            enc.last_target = leap.id
            events.append(info(f"   💨 You vanish and reappear right beside {leap.name}.",
                               f"PC teleports next to {leap.name}"))
            events += _spirit_guardians(state, dice, leap)
        else:
            for e in enc.close_enemies():
                e.range = "far"
            events += actions.release_grapple(state)
            events.append(info(f"   💨 You vanish in silver mist and reappear {sp.get('feet', 30)} feet away, out of "
                               "everyone's reach. "
                               "[dim](Teleporting provokes no opportunity attacks.)[/dim]",
                               "PC teleports out of reach of every enemy"))
    elif kind == "aid":
        amount = 5 * (1 + extra_levels)
        if "aid" in ch.effects:  # it doesn't stack: the new casting just lasts longer
            ch.effect_until["aid"] = state.clock + sp["minutes"]
            events.append(info("   [dim]Aid is already on you: it now lasts another 8 hours.[/dim]"))
        else:
            ch.effects.append("aid")
            ch.effect_until["aid"] = state.clock + sp["minutes"]
            ch.aid, ch.hp_max, ch.hp = amount, ch.hp_max + amount, ch.hp + amount
            helped = []
            for c in state.companions:
                c.aid, c.hp_max, c.hp = amount, c.hp_max + amount, c.hp + amount
                a = next((x for x in enc.allies() if x.name == c.name), None) if enc else None
                if a:  # in a fight, their fighting self gets the HP too
                    a.hp_max, a.hp = a.hp_max + amount, a.hp + amount
                    c.hp = a.hp
                    if a.status == "down":
                        a.status = "active"
                helped.append(c.name)
            who = "You" + (f" and {', '.join(helped)}" if helped else "")
            events.append(info(f"   💪 {who} gain {amount} max HP and {amount} HP for 8 hours "
                               f"({ch.hp}/{ch.hp_max}).", f"Aid: +{amount} max HP to PC"
                               + (f" and {', '.join(helped)}" if helped else "")))
    elif kind == "cure" and cure == "exhaustion":
        ch.exhaustion -= 1
        events.append(info(f"   One level of exhaustion lifts ({ch.exhaustion} left).",
                           f"PC loses a level of exhaustion ({ch.exhaustion} left)"))
    elif kind == "cure" and cure == "drained":
        ch.hp_max += ch.drained
        events.append(info(f"   Your lost max HP comes back: {ch.hp_max} again.", "PC's max HP restored"))
        ch.drained = 0
    elif kind == "cure":
        events += actions.cure_poison(state) if cure == "poisoned" else actions.set_condition(state, cure, False)
    elif kind == "temphp":
        r = dice.roll(sp["heal"])
        if free == "fiendish vigor":  # the highest number on the dice
            r = dice.roll(re.sub(r"(\d+)d(\d+)", lambda g: str(int(g.group(1)) * int(g.group(2))), sp["heal"]))
        amount = r.total + sp.get("upcast", 0) * extra_levels
        events.append(Event("roll", f"   🎲 Temporary HP · {r.detail()}" + (f" +{amount - r.total}" if amount > r.total
                                                                           else "")))
        events += actions.gain_temp_hp(state, amount, titled(key))
    elif kind == "goodberry":
        ch.add_item("goodberry", 10)
        ch.goodberries.append([state.clock + 24 * 60, 10])
        events.append(info("   🍇 Ten goodberries appear in your hand. Eat one with /use goodberry (a bonus action, "
                           "1 HP each). They wither in 24 hours.", "PC has 10 goodberries (they last 24 hours)"))
    elif kind == "utility":
        if not sp.get("concentration") and sp.get("minutes"):
            if key not in ch.effects:
                ch.effects.append(key)
            ch.effect_until[key] = state.clock + sp["minutes"] + sp.get("upcast_minutes", 0) * extra_levels
        if key == "invisibility":  # on yourself: the app runs it (attacks on you have disadvantage, yours advantage)
            ch.effects.append(key)
            if "invisible" not in ch.conditions:
                ch.conditions.append("invisible")
            ch.hide_invisible = False
            events.append(info("   👤 You turn invisible: attacks against you have disadvantage and yours have "
                               "advantage. It ends if you attack, cast a spell or deal damage.",
                               "PC is invisible (Invisibility): ends if they attack, cast or deal damage"))
        elif key == "mending" and ch.wear:  # (the rust or acid damage on one piece of gear)
            item = ch.armor if ch.armor in ch.wear else next(iter(ch.wear))
            del ch.wear[item]
            events.append(info(f"   🔧 Your {item} is whole again.", f"Mending repairs the PC's {item}"))
        elif key == "contact other plane":
            events += _contact_other_plane(state, dice)
        elif key == "detect magic" and enc and not enc.cameras and hacking.on(state):  # (Detect Signals: hidden
            events.append(info(f"   {S.desc(key)}", "Detect Magic: senses the hidden cameras"))  # cameras turn up)
            events += backup.cameras_back(state, "Hidden cameras found!")
        elif key == "sanctuary":
            events.append(info("   🛡 You're warded: anyone who tries to attack you must pass a WIS save "
                               f"(DC {ch.spell_dc}) or pick another target. It ends if you attack, cast a spell "
                               "or deal damage.", "PC is warded by Sanctuary: attackers make a WIS save"))
        else:
            events.append(info(f"   {S.desc(key)}", f"{key}: {sp['desc']} The GM decides what it reveals or does."))
    events += _check_end(state)
    return events


def _spell_attack(state: GameState, dice: Dice, key: str, sp: dict, t: Combatant, attack_parts, extra_levels: int,
                  potent: bool) -> list[Event]:
    """One spell attack roll (a Fire Bolt, one Scorching Ray, a Spiritual Weapon swing...)."""
    ch, events = state.character, []
    near = t.range == "close"
    ranged = sp.get("ranged", True)
    if ranged is True and "reflective carapace" in t.traits:  # (a tarrasque: the spell glances off, or comes back;
        bounced = sp.setdefault("bounced", {})  # one d6 for the spell, not for each ray)
        if t.id not in bounced:
            bounced[t.id], events = _carapace(dice, t)
        return events + (_reflected(state, dice, key, sp, attack_parts, extra_levels) if bounced[t.id] else [])
    sources = [rules.condition_effect(ch.conditions, "attack"), _off_balance(state),
               rules.attacked_effect(seen(ch, t.conditions), near), _outlined(t),
               -1 if ranged is True and _threatened(state) else 0,
               1 if "innate sorcery" in ch.effects and key in S.CLASS_SPELLS.get(ch.cls, []) else 0]
    for flag in ("vexed", "guided"):
        if flag in t.flags:
            del t.flags[flag]
            sources.append(1)
    ac, covered = _ac_against(t)
    if enemy_cover(t) == "half" and any(k == "wand of the war mage" for k, _, _ in ch.magic_items()):
        ac -= rules.COVER["half"]  # (SRD 5.2.1: you ignore Half Cover with your spell attacks)
        covered = covered.replace(f" ({rules.cover_label('half')})", " (half cover ignored: Wand of the War Mage)")
    r, notes = d20_test(state, dice, attack_parts, rules.combine(*sources), target=ac, attack=True,
                        label=f"Your {naming.shown(titled(key))} spell attack on {t.name}")
    crit = r.natural == 20
    hit = crit or (r.natural != 1 and r.total >= ac)
    hit, ac, shielded = _shield_up(t, r, ac, hit, crit)
    covered += " (Shield +5)" if shielded else ""
    if "greater magic resistance" in t.traits and (hit or crit):  # (a rakshasa: spell attacks always miss it)
        hit = crit = False
        covered += " (Greater Magic Resistance: spell attacks miss it)"
    hit, ac, parried = _parry(t, r, ac, hit, crit, state, ranged is True)  # (a melee spell attack: a noble
    shielded += parried + _riposte(state, dice, t, parried)  # can Parry it)
    if hit:  # (a cloaker's Phantasms: the spell strikes a copy)
        hit, mirrored = _mirror_image(state, dice, t)
        shielded, crit = shielded + mirrored, crit and hit
    if hit:  # (a rust monster's antennae lash out)
        shielded += _reflexive_antennae(state, dice, t)
    if hit and ranged is not True:  # (a black pudding burns the hand that touches it)
        shielded += _acid_body(state, dice, t)
    crit = crit or (hit and rules.auto_crit(t.conditions, near))
    events.append(Event("roll", with_notes(f"🎯 Spell attack → {t.name} · {r.detail()} vs AC {ac}{covered} · "
                                           f"{CRIT if crit else HIT if hit else MISS}", notes),
                        gm_notes(f"spell attack {'crit' if crit else 'hit' if hit else 'miss'}", notes)))
    events += shielded
    expr = _scaled(sp, ch.level, extra_levels)
    if sp.get("add_mod") and ch.spell_ability:
        expr += signed(ch.mod(ch.spell_ability))
    if hit:
        dtype = _best_type(t, sp["types"], ch.affinity or sp["type"]) if sp.get("types") else sp["type"]
        parts = [{"expr": expr, "type": dtype, "empower": sp.get("empower", 0), "pay": sp.get("pay"),
                  "explode": max(0, ch.mod(ch.spell_ability)) if sp.get("explode") and ch.spell_ability else 0}]
        if sp.get("affinity") and (dtype == ch.affinity or sp.get("bonus_label")):
            parts.append({"expr": str(sp.pop("affinity")), "type": dtype,
                          "label": sp.get("bonus_label", "elemental affinity")})
        parts += _on_hit_extras(state, t, {}, r, weapon=False)
        totals, detail = _roll_parts(dice, parts, crit)
        sp["empower"] = sp.get("empower", 0) - parts[0].get("empowered", 0)
        events.append(Event("roll", f"   🎲 Damage · {detail}{_weaken(state, dice, totals)}"))
        before = t.hp
        events += damage_monster(state, dice, t, totals, crit=crit)
        if sp.get("drain"):  # (Vampiric Touch: half the damage it took comes back to you as HP)
            back = min(before - max(0, t.hp), totals.get(dtype, 0)) // 2
            if back > 0:
                events += actions.heal_player(state, back)
        if sp.get("later") and t.active:  # (Acid Arrow: more acid at the end of its next turn)
            t.flags["acid_later"] = ["later", _scaled({"damage": sp["later"], "upcast": sp.get("upcast"),
                                                       "level": sp["level"]}, ch.level, extra_levels)]
        if sp.get("slow") and t.active:
            _flag(state, t, "slowed", "start")
            events.append(Event("combat", f"   🐌 {t.name}'s speed drops by 10 feet until your next turn.",
                                f"{t.name} slowed"))
        if (sp.get("beams") and "repelling blast" in ch.invocations and t.active and t.range == "close"
                and t.size not in ("huge", "gargantuan")):
            t.range = "far"
            events.append(Event("combat", f"   💨 Repelling Blast: {t.name} is thrown 10 feet back, out of your reach.",
                                f"{t.name} pushed away"))
            if _holding(state, t):
                events += actions.release_grapple(state)
        if key == "shocking grasp" and t.active:
            t.reaction_used = True
            events.append(Event("combat", f"   ⚡ {t.name} can't make opportunity attacks until its turn.",
                                f"{t.name} has no reaction"))
        if sp.get("condition") and t.active and _add_condition(t, sp["condition"], sp.get("rounds")):
            events.append(Event("combat", f"   [#e0af68]{t.name} is {sp['condition']}.[/]",
                                f"{t.name} is {sp['condition']}"))
        if key == "guiding bolt" and t.active:
            _flag(state, t, "guided", "end")
            events.append(Event("combat", f"   ✨ {t.name} glows: the next attack against it has advantage.",
                                f"{t.name} lit up by Guiding Bolt"))
    elif potent or sp.get("miss_half"):
        d = dice.roll(_hurt(state, expr))
        events.append(Event("roll", f"   🎲 {'Potent Cantrip: half' if potent else 'It splashes for half'} damage "
                                    f"on a miss · {d.detail()}"))
        events += damage_monster(state, dice, t, {sp["type"]: d.total // 2})
    return events


def _carapace(dice: Dice, t: Combatant) -> tuple[bool, list[Event]]:
    """A tarrasque's Reflective Carapace, against a Magic Missile or a spell attack roll from range: a d6. On a 1
    to 5 the spell does nothing to it; on a 6 it bounces back at the caster."""
    r = dice.roll("1d6")
    back = r.total == 6
    what = "it bounces straight back at you!" if back else "it glances off harmlessly."
    return back, [Event("roll", f"🛡 {t.name}'s Reflective Carapace · d6 {r.total}: your spell {what}",
                        f"{t.name}'s Reflective Carapace: d6 {r.total}, the PC's spell "
                        + ("is reflected at them" if back else "does nothing"))]


def _reflected(state: GameState, dice: Dice, key: str, sp: dict, attack_parts, extra_levels: int) -> list[Event]:
    """A spell turned back on the hero: their own attack roll against their AC, and its damage on a hit."""
    ch = state.character
    r, notes = d20_test(state, dice, attack_parts, 0, target=ch.ac, attack=True,
                        label=f"Your reflected {titled(key)} against you")
    crit = r.natural == 20
    hit = crit or (r.natural != 1 and r.total >= ch.ac)
    events = [Event("roll", with_notes(f"🎯 Reflected {titled(key)} → you · {r.detail()} vs AC {ch.ac} · "
                                       f"{CRIT if crit else HIT if hit else MISS}", notes),
                    gm_notes(f"reflected spell {'crit' if crit else 'hit' if hit else 'miss'}", notes))]
    if not hit:
        return events
    expr = _scaled(sp, ch.level, extra_levels)
    if sp.get("add_mod") and ch.spell_ability:
        expr += signed(ch.mod(ch.spell_ability))
    dtype = sp["types"][0] if sp.get("types") else sp["type"]
    d = dice.roll(expr, crit=crit)
    events.append(Event("roll", f"   🎲 Damage · {d.detail()} {dtype}", f"Reflected spell: {d.total} {dtype} to the PC"))
    return events + actions.damage_player(state, dice, [(d.total, dtype)], crit=crit)


def _best_type(t: Combatant, types: list[str], prefer: str) -> str:
    """Chromatic Orb: the damage type that hurts this target most (vulnerable, then not resisted)."""
    def hurt(kind: str) -> int:
        return 3 if kind in t.vulnerable else 0 if kind in t.immune else 1 if kind in t.resist else 2
    return max([prefer] + [k for k in types if k != prefer], key=hurt)


def _device_for(ch, key: str, name: str | None) -> tuple[str, dict] | Event | None:
    """The magic item to cast a spell with: the one named, or (None named) any carried that casts it. (item name,
    how it casts it), an error, or None if nothing carried casts it."""
    if name:
        it = ch.find_item(name)
        if not it:
            return error(f"You don't have '{name}'.")
        found = I.find(it.name)
        spells = I.casts(*found) if found else {}
        if key not in spells:
            return error(f"The {it.name} can't cast {titled(key)}." + (
                f" It casts {', '.join(titled(sp) for sp in spells)}." if spells else ""))
    else:
        it = next((i for i in ch.inventory if I.find(i.name) and key in I.casts(*I.find(i.name))), None)
        if not it:
            return None
    key_item, kind = I.find(it.name)
    spec = I.casts(key_item, kind)[key]
    if spec.get("wonder") and not WI.WONDER[0]:
        return error(f"You can't choose what the {it.name} does: /use it, and see what happens.")
    if spec.get("bead") and not WI.WONDER[0]:  # (a Necklace of Prayer Beads: each bead once a day)
        return error(f"Cast it from one of the necklace's beads: /use {it.name} {key}.")
    if I.ITEMS[key_item].get("orb") and not WI.finale.controls(ch, it.name):
        return error(f"The {it.name} won't obey you until you master it: /use it (a DC 15 Charisma save).")
    if spec.get("gem") and not WI.finale.gems(ch, it.name)[spec["gem"]]:
        return error(f"The {it.name} has no {spec['gem']}s left for {titled(key)}.")
    if I.ITEMS[key_item].get("attune") and it.name not in ch.attuned:
        return error(f"Your {it.name} only works once you're attuned to it (/attune {it.name}: an hour, not in a "
                     "fight).")
    return it.name, spec


def _device_plan(state: GameState, item: str, key: str, spec: dict, level: int | None) -> tuple[int, int] | Event:
    """The level a magic item casts a spell at and the charges it costs: more charges for a higher level, if
    the item allows it (a Wand of Fireballs: up to 3, level 3 to 5)."""
    ch = state.character
    base, cost = spec.get("level", S.SPELLS[key]["level"]), spec["cost"]
    if level and level != base:
        most = spec.get("most")
        if not most:
            return error(f"The {item} casts {titled(key)} at level {base} only.")
        if level < base or cost + level - base > most:
            return error(f"The {item} can spend {cost} to {most} charges on {titled(key)}: level {base} to "
                         f"{base + most - cost}.")
        cost += level - base
    if spec.get("daily") and ch.charges_left(item, key) < 1:
        return error(f"The {item} has cast {titled(key)} today already: it can again after the next dawn (a long "
                     "rest).")
    left = ch.charges_left(item)
    if cost and left < cost:
        data = I.ITEMS[I.find(item)[0]]
        when = "It won't get any back." if data.get("used_up") or not data.get("regain") else \
            "It regains charges each dawn (a long rest)."
        return error(f"The {item} has {left} charge{'' if left == 1 else 's'} left, and {titled(key)} needs "
                     f"{cost}. {when}")
    return level or base, cost


def _spend_charges(state: GameState, dice: Dice, item: str, key: str, spec: dict, cost: int) \
        -> tuple[str, list[Event]] | list[Event]:
    """Spend a magic item's charges on a spell: (a note on what's left, events such as a wand crumbling with its
    last charge), or the events of the spell failing (a Wind Fan tearing, an Amulet of the Planes misfiring)."""
    ch = state.character
    data = I.ITEMS[I.find(item)[0]]
    events: list[Event] = []
    if spec.get("check"):  # (an Amulet of the Planes: an Arcana check to land where you meant)
        check, ok = actions.ability_check(state, dice, "arcana", spec["check"], why=f"steering the {item}",
                                          stakes="you land somewhere random")
        if not ok:
            return check + [info(f"   The {item}'s magic slips: you, and everyone and everything within 15 feet, "
                                 "are flung somewhere random (the GM rolls where).",
                                 f"{item} misfired: PC and all within 15 ft go somewhere random (1d100: 01-60 a "
                                 "random spot on the plane they named, 61-70 a random Inner Plane (1d6: Air, Earth, "
                                 "Fire, Water, the Feywild, the Shadowfell), 71-80 a random good Outer Plane, 81-90 a "
                                 "random evil Outer Plane, 91-00 the Astral Plane)")]
        events += check
    if data.get("fan"):  # (a Wind Fan: 20% more chance of tearing each use after the first before dawn)
        uses = ch.charges.get(f"{item}: uses", 0)
        if uses:
            r = dice.roll("1d100")
            if r.total <= 20 * uses:
                ch.remove_item(item)
                return [Event("roll", f"   🎲 {r.detail()} (tears on {20 * uses} or less) · [#f7768e]The {item} "
                                      "rips into useless tatters before it stirs a breath.[/]",
                              f"PC's {item} tore apart (used too often since dawn): no spell")]
            events.append(Event("roll", f"   🎲 {r.detail()} (tears on {20 * uses} or less) · the fan holds."))
        ch.charges[f"{item}: uses"] = uses + 1
        return "", events
    if spec.get("daily"):
        ch.charges[f"{item}: {key}"] = 0
    if spec.get("gem"):  # (a Helm of Brilliance: the gem crumbles)
        return "", WI.finale.spend_gem(state, item, spec["gem"])
    if not cost:
        return (" (once a day)" if spec.get("daily") else ""), events
    left = ch.charges_left(item) - cost
    ch.charges[item] = left
    note = f" ({cost} charge{'s' if cost > 1 else ''}, {left} left)"
    if left:
        return note, events
    if data.get("used_up"):
        ch.remove_item(item)
        events.append(info(f"   That was the {item}'s last charge: its magic is gone.", f"PC's {item} is used up"))
    elif data.get("last_roll"):  # (a Staff of Power or of the Magi: a 20 brings some back; a Power's 1, plain)
        events += _last_roll(state, dice, item, data["last_roll"])
    elif data.get("crumble"):
        r = dice.roll("1d20")
        if r.total > 1:
            events.append(Event("roll", f"   🎲 Last charge: {r.detail()} · the {item} holds together (on a 1 it would "
                                        "be destroyed)."))
        else:
            held = ch.weapon == item
            ch.remove_item(item)
            plain = (data.get("weapon") or [None])[0]  # (a Staff of the Woodlands: a plain quarterstaff now)
            if plain:
                ch.add_item(plain)
                if held:
                    ch.weapon = plain
            events.append(Event("roll", f"   🎲 Last charge: {r.detail()} · [#f7768e]the {item} "
                                + (f"loses its magic: it's a plain {plain} now.[/]" if plain else
                                   "is destroyed.[/]"), f"PC's {item} was destroyed (its last charge)"))
    return note, events


def _last_roll(state: GameState, dice: Dice, item: str, rolls: dict) -> list[Event]:
    """A d20 on a staff's last charge: on a 20 some come back; on a 1 (a Staff of Power) it's a plain magic
    weapon."""
    ch = state.character
    r = dice.roll("1d20")
    if r.total == 20 and "20" in rolls:
        back = dice.roll(rolls["20"])
        ch.charges[item] = back.total
        return [Event("roll", f"   🎲 Last charge: {r.detail()} · the {item} hums with power: {back.detail()} "
                              "charges come back!", f"PC's {item} regains {back.total} charges")]
    if r.total == 1 and "1" in rolls:
        plain = rolls["1"]
        held = ch.weapon == item
        ch.remove_item(item)
        ch.charges.pop(item, None)
        ch.attuned = [a for a in ch.attuned if a != item]
        ch.add_item(plain)
        if held:
            ch.weapon = plain
        return [Event("roll", f"   🎲 Last charge: {r.detail()} · [#f7768e]the {item}'s magic drains away: it's a "
                              f"{plain} now.[/]", f"PC's {item} lost its powers: now a {plain}")]
    return [Event("roll", f"   🎲 Last charge: {r.detail()} · nothing more happens. No charges until dawn.")]


def regain_charges(ch, dice: Dice) -> list[str]:
    """Each dawn (a long rest here), magic items get charges back: what came back, for the rest's summary."""
    out = []
    for entry in list(ch.charges):
        item, _, pool = entry.partition(": ")
        found = I.find(item)
        data = I.ITEMS[found[0]] if found else {}
        if pool:  # (a once-a-day spell, a Wind Fan's uses since dawn)
            del ch.charges[entry]
            continue
        regain, most = data.get("regain"), data.get("charges", 0)
        if not regain or ch.charges[entry] >= most:
            continue
        got = most if regain == "all" else dice.roll(regain).total
        ch.charges[entry] = min(most, ch.charges[entry] + got)
        out.append(f"your {item} has {ch.charges[entry]}/{most} charges")
        if ch.charges[entry] >= most:
            del ch.charges[entry]
    return out


def _metamagic(state: GameState, key: str, sp: dict, wanted: list[str] | None, scroll: bool) -> list[str] | Event:
    """Check a sorcerer's Metamagic for this casting. Returns the options (full names), or an error."""
    ch = state.character
    out = []
    for w in wanted or []:
        q = " ".join(str(w).lower().replace("_", " ").split())
        name = next((m for m in C.METAMAGIC if m == q or m.split()[0] == q.split()[0]), None)
        if not name:
            return error(f"Unknown Metamagic '{w}'. Options: {', '.join(titled(m) for m in C.METAMAGIC)}.")
        if name not in out:
            out.append(name)
    if not out:
        return []
    if ch.cls != "sorcerer" or ch.level < 2:
        return error("Metamagic is a sorcerer feature (level 2).")
    if scroll:
        return error("Metamagic works on spells you cast yourself, not on scrolls.")
    unknown = [m for m in out if m not in ch.metamagic]
    if unknown:
        return error(f"You don't know {titled(unknown[0])}. Your Metamagic: "
                     f"{', '.join(titled(m) for m in ch.metamagic) or 'none'}.")
    cost = sum(C.METAMAGIC[m][0] for m in out)
    if ch.uses_left("sorcery points") < cost:
        return error(f"That needs {cost} sorcery points, and you have {ch.uses_left('sorcery points')}. A long rest "
                     "restores them, or turn a spell slot into points (/font slot 1).")
    most = 2 if "innate sorcery" in ch.effects and ch.level >= 7 else 1  # Sorcery Incarnate
    if len([m for m in out if m != "empowered spell"]) > most:
        return error("Only one Metamagic option per spell (Empowered Spell can join another)."
                     + (" With Sorcery Incarnate, two while Innate Sorcery is active." if ch.level >= 7 else ""))
    if "quickened spell" in out and sp["time"] != "action":
        return error(f"Quickened Spell turns an action into a bonus action, and {titled(key)} isn't cast with an action.")
    if "heightened spell" in out and sp["kind"] != "save":
        return error(f"Heightened Spell needs a spell that forces a save, and {titled(key)} doesn't.")
    if "empowered spell" in out and not sp.get("damage"):
        return error(f"Empowered Spell rerolls damage dice, and {titled(key)} doesn't deal damage.")
    return out


def innate_sorcery(state: GameState) -> list[Event]:
    """Sorcerer: a bonus action, for a minute: +1 to your spell save DC and Advantage on your spell attacks.
    Twice per long rest; from level 7 (Sorcery Incarnate) 2 sorcery points start it when those are gone."""
    ch = state.character
    if ch.cls != "sorcerer":
        return [error("Innate Sorcery is a sorcerer feature.")]
    if "innate sorcery" in ch.effects:
        return [error("Your Innate Sorcery is already active.")]
    free = ch.uses_left("innate sorcery")
    if not free and not (ch.level >= 7 and ch.uses_left("sorcery points") >= 2):
        return [error("No Innate Sorcery left. A long rest brings it back.")]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    if free:
        ch.spend_use("innate sorcery")
    else:
        ch.used["sorcery points"] = ch.used.get("sorcery points", 0) + 2
    ch.effects.append("innate sorcery")
    ch.effect_until["innate sorcery"] = state.clock + 1
    paid = "" if free else " [dim](Sorcery Incarnate: 2 sorcery points)[/dim]"
    return [info(f"🌟 [b]Innate Sorcery![/b]{paid} For a minute: your spell save DC is {ch.spell_dc} (+1) and your "
                 "spell attacks have Advantage." + (" You can use two Metamagic options on a spell."
                                                     if ch.level >= 7 else ""),
                 f"PC unleashes Innate Sorcery: spell DC {ch.spell_dc}, advantage on spell attacks, for a minute")]


def font_of_magic(state: GameState, mode: str, level: int) -> list[Event]:
    """Sorcerer (level 2): turn a spell slot into sorcery points (no action), or points into a slot (a bonus
    action; the slot fades at a long rest)."""
    ch = state.character
    if ch.cls != "sorcerer" or ch.level < 2:
        return [error("Font of Magic is a sorcerer feature (level 2).")]
    if mode == "slot":
        if not 1 <= level <= 9 or ch.slots_left(level) <= 0:
            return [error(f"You have no level {level} spell slot left to turn into points.")]
        spent = ch.used.get("sorcery points", 0)
        if spent <= 0:
            return [error("Your sorcery points are already full.")]
        gain = min(level, spent)
        ch.slots_used[level - 1] += 1
        ch.used["sorcery points"] = spent - gain
        return [info(f"🔮 You turn a level {level} spell slot into {gain} sorcery point{'s' if gain > 1 else ''} "
                     f"({ch.uses_left('sorcery points')} now).", f"PC turns a level {level} slot into {gain} sorcery "
                     "points")]
    if level not in C.SLOT_COST:
        return [error("Font of Magic makes spell slots of level 1 to 5.")]
    cost, need = C.SLOT_COST[level]
    if ch.level < need:
        return [error(f"Making a level {level} slot needs sorcerer level {need}.")]
    if ch.uses_left("sorcery points") < cost:
        return [error(f"A level {level} slot costs {cost} sorcery points, and you have "
                      f"{ch.uses_left('sorcery points')}.")]
    err = _spend(state, "bonus")
    if err:
        return [error(err)]
    ch.used["sorcery points"] = ch.used.get("sorcery points", 0) + cost
    ch.made_slots[level - 1] += 1
    return [info(f"🔮 You shape {cost} sorcery points into a level {level} spell slot (it fades at your next long "
                 f"rest). {ch.uses_left('sorcery points')} points left.",
                 f"PC makes a level {level} spell slot from {cost} sorcery points")]


def _hero_zone(state: GameState, dice: Dice, m: Combatant, when: str) -> list[Event]:
    """The hero's lingering area spell (Moonbeam, Cloudkill, Web...) on an enemy in it, at the start or end of its
    turn, or ("move") as it rushes out at the hero (Spike Growth): the spell's `zone`. Once a turn: its save,
    damage (half on a success, if the spell says so) and any condition. Stinking Cloud's retching costs the
    creature its turn (the caller sees "retching")."""
    ch, enc = state.character, state.encounter
    src = (m.flags.get("zoned") or [None, None])[1]
    sp = S.SPELLS.get(src or "")
    if not sp or not enc or not m.active or m.ally or sp.get("zone") != when:
        return []
    if (ch.concentration != src) if sp.get("concentration") else (src not in ch.effects):
        m.flags.pop("zoned", None)  # (the spell is over)
        return []
    stamp = f"{enc.round}.{enc.turn}"
    if m.flags.get("zone_hit", [None, None])[1] == stamp:
        return []
    m.flags["zone_hit"] = ["turn", stamp]
    events = [Event("combat", f"   {sp.get('zone_text', 'The ' + titled(src) + ' catches')} {m.name}.")]
    ok = False  # (Wall of Fire's burning side and Spike Growth's spikes: no save)
    if not sp.get("zone_nosave"):
        ev, ok = _monster_save(dice, m, sp["save"], ch.spell_dc, magic=True)
        events.append(ev)
    if sp.get("damage"):
        dmg = dice.roll(_hurt(state, _scaled(sp, ch.level, max(0, (ch.concentration_slot or sp["level"])
                                                                - sp["level"]))))
        amount = _saved_damage(m, sp["save"], ok, dmg.total, sp.get("half", False))
        kind = sp.get("zone_type", sp["type"])  # (Wall of Thorns: piercing when it appears, slashing after)
        events.append(Event("roll", f"   🎲 {kind.title()} · {dmg.detail()}" + (" (halved)" if ok and amount
                                                                                else "")))
        events += damage_monster(state, dice, m, {kind: amount})
    cond = sp.get("condition")
    if not ok and m.active and cond and cond not in m.conditions and _add_condition(m, cond):
        if sp.get("save_ends"):  # (Web: a Strength check breaks free, stood in for by a STR save)
            m.save_ends[cond] = [sp.get("escape", sp["save"]), ch.spell_dc, src]
        events.append(Event("combat", f"   [#e0af68]{m.name} is {cond}.[/]", f"{m.name} is {cond}"))
        if sp.get("breaks_concentration") and m.concentrating:  # (Sleet Storm)
            m.concentrating = ""
    if not ok and m.active and sp.get("retch"):
        events.append(Event("combat", f"   [#e0af68]{m.name} retches and reels: it loses its turn.[/]",
                            f"{m.name} is retching (poisoned, no action or bonus action this turn)"))
    return events


def _spirit_guardians(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """The hero's aura, on an enemy in reach, once per turn: Spirit Guardians (WIS, 3d8 radiant, half on a
    success), Conjure Animals' spirit pack, Conjure Woodland Beings, or a Guardian of Faith (until it has dealt
    60 damage)."""
    ch, enc = state.character, state.encounter
    key = ch.concentration if S.SPELLS.get(ch.concentration or "", {}).get("aura") else (
        "guardian of faith" if "guardian of faith" in ch.effects else None)
    if not key or not enc or m.ally or not m.active or m.range != "close":
        return []
    now = f"{enc.round}.{enc.turn}"
    if m.flags.get("guarded", [None, None])[1] == now:
        return []
    m.flags["guarded"] = ["turn", now]
    sp = S.SPELLS[key]
    expr = sp["damage"] if sp["damage"].isdigit() else _scaled(sp, ch.level, max(0, (ch.concentration_slot or
                                                                                   sp["level"]) - sp["level"]))
    dmg = dice.roll(_hurt(state, expr))
    ev, ok = _monster_save(dice, m, sp["save"], ch.spell_dc, magic=True)
    amount = _saved_damage(m, sp["save"], ok, dmg.total, sp.get("half", False))
    events = [Event("combat", f"   {sp.get('aura_text', '👻 The guardian spirits strike')} {m.name}."), ev,
              Event("roll", f"   🎲 {sp['type'].title()} · {dmg.detail()}" + (" (halved)" if ok and amount else
                                                                             " (no damage)" if ok else ""))]
    events += damage_monster(state, dice, m, {sp["type"]: amount})
    if key == "guardian of faith":  # (it vanishes once it has dealt 60 damage)
        ch.choices[key] = ch.choices.get(key, 60) - amount
        if ch.choices[key] <= 0:
            ch.effects.remove(key)
            ch.effect_until.pop(key, None)
            ch.choices.pop(key)
            events.append(Event("combat", "   [dim]Its work done, the Guardian of Faith fades away.[/dim]",
                                "Guardian of Faith vanishes (60 damage dealt)"))
    return events


def _blown_aside(state: GameState, far: bool, name: str, ranged: bool = True) -> bool:
    """Wind Wall, between the hero and anyone at a distance: arrows, bolts and thrown weapons miss (a giant's
    boulder doesn't)."""
    if not ranged:
        return False
    if state.character.concentration == "storm of vengeance":  # (no weapon shoots through the storm)
        return True
    return (far and state.character.concentration == "wind wall"
            and not any(w in name.lower() for w in ("rock", "boulder", "stone")))


def _wall_targets(state: GameState, key: str, sp: dict, targets: list[str] | None) -> list[Combatant] | Event:
    """Who a wall shuts away: those named, or else everyone at a distance."""
    enc, wall = state.encounter, sp["wall"]
    if not enc:
        return error(f"Outside a fight, {titled(key)} is told by the GM: describe where you put it.")
    if not targets:
        chosen = enc.far_enemies() if wall.get("default") == "far" else []
        if not chosen:
            return error(f"Name who {titled(key)} shuts away: /cast {key} at the ogre"
                         + (" (with no one named, it cuts off everyone at a distance, and nobody is)."
                            if wall.get("default") == "far" else "."))
    else:
        chosen = []
        for q in targets:
            t = _target(state, q)
            if isinstance(t, Event):
                return t
            if t not in chosen:
                chosen.append(t)
    biggest = wall.get("max_size")
    too_big = [t.name for t in chosen if biggest and SIZES.index(t.size if t.size in SIZES else "medium")
               > SIZES.index(biggest)]
    if too_big:
        return error(f"{', '.join(too_big)} {'is' if len(too_big) == 1 else 'are'} too big for {titled(key)} "
                     f"({biggest.title()} or smaller).")
    if len(chosen) > wall.get("max", 99):
        most = "one creature" if wall["max"] == 1 else f"{wall['max']} creatures"
        return error(f"{titled(key)} can hold {most}.")
    return chosen


def _wall(state: GameState, dice: Dice, key: str, sp: dict, slot: int, chosen: list[Combatant],
          dc: int) -> list[Event]:
    """The wall goes up: each one named is shut away (a save first, for some), out of the fight while it lasts.
    A stone or ice wall can be hacked through (_break_walls)."""
    ch, wall = state.character, sp["wall"]
    events: list[Event] = []
    shut = []
    hurt = None
    if wall.get("damage"):  # (Wall of Ice: the ones it cuts through are hurt as they're pushed aside)
        expr = f"{wall['damage'] + 2 * max(0, slot - sp['level'])}d6"
        hurt = dice.roll(_hurt(state, expr))
        events.append(Event("roll", f"   🎲 {wall['type'].title()} · {hurt.detail()}"))
    for t in chosen:
        if hurt:
            ev, ok = _monster_save(dice, t, "DEX", dc, magic=True)
            events.append(ev)
            events += damage_monster(state, dice, t, {wall["type"]: _saved_damage(t, "DEX", ok, hurt.total)})
            if not t.active:
                continue
        if wall.get("save") and (not wall.get("save_close") or t.range == "close"):  # (Wall of Stone: only one
            ev, ok = _monster_save(dice, t, wall["save"], dc, magic=True)  # it would close round)
            events.append(ev)
            if ok:
                events.append(info(f"   {t.name} gets clear before it closes.", f"{t.name} escapes {key}"))
                continue
        t.status = "walled off"
        t.flags["walled"] = ["spell" if sp.get("concentration") else "wall", key]
        if wall.get("hp"):
            ch.choices[f"wall:{t.id}"] = wall["hp"]
        shut.append(t.name)
    if shut:
        breach = (f" It can be broken through ({wall['hp']} HP" + (f", AC {wall['ac']}" if wall.get("ac") else "")
                  + ")." if wall.get("hp") else " Nothing gets through it.")
        events.append(info(f"   🧱 {', '.join(shut)} {'is' if len(shut) == 1 else 'are'} shut away by your "
                           f"{titled(key)}, out of the fight while it lasts.{breach}",
                           f"{', '.join(shut)} walled off by {key}: can't reach or be reached"
                           + (f" (they can break through: {wall['hp']} HP)" if wall.get("hp") else "")))
    return events + _check_end(state)


def _break_walls(state: GameState, dice: Dice) -> list[Event]:
    """At the start of the hero's turn, each enemy behind a wall of stone or ice hacks at it, and breaks out once
    it has done the wall's HP in damage (through the frigid air an ice wall leaves: a CON save or 5d6 cold)."""
    ch, enc = state.character, state.encounter
    events: list[Event] = []
    for m in enc.enemies():
        pool = f"wall:{m.id}"
        if m.status != "walled off" or pool not in ch.choices or rules.cannot_act(m.conditions):
            continue
        key = m.flags.get("walled", ["", ""])[1]
        wall = S.SPELLS.get(key, {}).get("wall", {})
        hits = (average_dice(m.melee_attack["damage"]) if m.melee_attack else 0) * max(1, m.multiattack)
        if wall.get("ac") and m.melee_attack and m.melee_attack["bonus"] + 10 < wall["ac"]:
            hits //= 2  # (it struggles to land blows on the wall)
        ch.choices[pool] -= max(1, int(hits))
        if ch.choices[pool] > 0:
            events.append(Event("combat", f"[dim]{m.name} batters at your {titled(key)} "
                                          f"({ch.choices[pool]} HP of it left).[/dim]",
                                f"{m.name} hacks at the {key} ({ch.choices[pool]} HP left)"))
            continue
        ch.choices.pop(pool)
        m.status, m.range = "active", "far"
        m.flags.pop("walled", None)
        events.append(Event("combat", f"[#f7768e]{m.name} smashes through your {titled(key)}![/]",
                            f"{m.name} breaks through the {key}, back in the fight (at a distance)"))
        if wall.get("air"):  # (the sheet of frigid air where the ice was)
            ev, ok = _monster_save(dice, m, "CON", ch.spell_dc, magic=True)
            r = dice.roll(f"{wall['air'] + max(0, ch.concentration_slot - S.SPELLS[key]['level'])}d6")
            events += [ev, Event("roll", f"   🎲 Frigid air · {r.detail()}")]
            events += damage_monster(state, dice, m, {"cold": _saved_damage(m, "CON", ok, r.total)})
    return events


STORM = {2: ("4d6", "acid", None, "Acid rain pours down"),
         3: ("10d6", "lightning", "DEX", "Six bolts of lightning strike"),
         4: ("2d6", "bludgeoning", None, "Hailstones hammer down")}


def _storm(state: GameState, dice: Dice) -> list[Event]:
    """Storm of Vengeance, at the start of each of the hero's later turns: acid rain, then six lightning bolts
    (DEX for half), then hail, then freezing rain (1d6 cold) to the end, on every enemy under the cloud."""
    ch, enc = state.character, state.encounter
    if ch.concentration != "storm of vengeance" or not enc.active_enemies():
        return []
    turn = ch.choices["storm of vengeance"] = int(ch.choices.get("storm of vengeance", 1)) + 1
    expr, kind, save, text = STORM.get(turn, ("1d6", "cold", None, "Gusts and freezing rain lash the ground"))
    foes = enc.active_enemies()[:6] if save else enc.active_enemies()
    r = dice.roll(expr)
    events = [Event("roll", f"⛈ {text} · {r.detail()} {kind}", f"Storm of Vengeance turn {turn}: {r.total} {kind}")]
    for m in foes:
        ok = False
        if save:
            ev, ok = _monster_save(dice, m, save, ch.spell_dc, magic=True)
            events.append(ev)
        events += damage_monster(state, dice, m, {kind: _saved_damage(m, save or "CON", ok, r.total)})
    return events + _check_end(state)


def _phantasm(state: GameState, dice: Dice) -> list[Event]:
    """Phantasmal Force, at the start of each of the hero's turns: the phantasm hurts the one who believes in it."""
    ch, enc = state.character, state.encounter
    if ch.concentration != "phantasmal force":
        return []
    events = []
    for m in enc.active_enemies():
        if m.flags.get("phantasm") == ["spell", "phantasmal force"]:
            r = dice.roll(_hurt(state, "2d8"))
            events.append(Event("roll", f"👁 Your phantasm torments {m.name} · {r.detail()} psychic",
                                f"Phantasmal Force: {r.total} psychic to {m.name}"))
            events += damage_monster(state, dice, m, {"psychic": r.total})
    return events + (_check_end(state) if events else [])


PLANE_TYPES = ("celestial", "elemental", "fey", "fiend")  # (Divine Word sends these home)
PRISMATIC = {1: ("red", "fire"), 2: ("orange", "acid"), 3: ("yellow", "lightning"), 4: ("green", "poison"),
             5: ("blue", "cold"), 6: ("indigo", ""), 7: ("violet", "")}


def _sent_away(m: Combatant) -> None:
    """Gone to another plane for good (Divine Word, Prismatic Spray's violet ray): out of the fight, worth its XP."""
    m.status = "banished"
    m.flags.pop("banished", None)
    for c in list(m.conditions):
        _clear_condition(m, c)


def _divine_word(state: GameState, dice: Dice, chosen: list[Combatant], dc: int) -> list[Event]:
    """Divine Word: a CHA save each. A failure does what its current HP say (20 or fewer: it dies), and sends a
    celestial, elemental, fey or fiend back to its own plane."""
    events = []
    for t in chosen:
        if not t.active:
            continue
        ev, ok = _monster_save(dice, t, "CHA", dc, magic=True)
        events.append(ev)
        if ok:
            continue
        hp = t.hp
        if hp <= 20:
            events += _slain(state, t, f"{t.name} dies at your word!", "Divine Word")
            continue
        conds, rounds = (["blinded", "deafened", "stunned"], None) if hp <= 30 else (
            (["blinded", "deafened"], None) if hp <= 40 else (["deafened"], 10) if hp <= 50 else ([], None))
        got = [c for c in conds if _add_condition(t, c, rounds)]
        if t.ctype in PLANE_TYPES:
            _sent_away(t)
            events.append(Event("combat", f"[b #9ece6a]{t.name} is hurled back to its own plane, not to return "
                                          "for a day.[/]", f"{t.name} sent back to its home plane (Divine Word)"))
            events += actions.release_grapple(state) if _holding(state, t) else []
            continue
        if got:
            events.append(Event("combat", f"   [#e0af68]{t.name} is {' and '.join(got)}"
                                          f"{' for a minute' if rounds else ''}.[/]",
                                f"{t.name} is {' and '.join(got)} (Divine Word, {hp} HP)"))
            if rules.cannot_act(t.conditions) and _holding(state, t):
                events += actions.release_grapple(state)
        else:
            events.append(Event("combat", f"   [dim]{t.name} has {hp} HP: too many for the word to touch.[/dim]",
                                f"{t.name} unaffected (over 50 HP)"))
    return events


def _prismatic_spray(state: GameState, dice: Dice, chosen: list[Combatant], dc: int) -> list[Event]:
    """Prismatic Spray: for each creature a d8 picks its ray (an 8: two, rerolling 8s), then one DEX save."""
    events = []
    for t in chosen:
        if not t.active:
            continue
        first = dice.roll("1d8").total
        rays = [first]
        if first == 8:
            rays = []
            while len(rays) < 2:
                n = dice.roll("1d8").total
                if n != 8:
                    rays.append(n)
        names = " and ".join(PRISMATIC[n][0] for n in rays)
        events.append(Event("combat", f"   🌈 {'Two rays strike' if len(rays) > 1 else 'The'} {names}"
                                      f"{'' if len(rays) > 1 else ' ray strikes'} {t.name}.",
                            f"Prismatic Spray: {names} at {t.name}"))
        ev, ok = _monster_save(dice, t, "DEX", dc, cover=True, magic=True)
        events.append(ev)
        for n in rays:
            if not t.active:
                break
            color, kind = PRISMATIC[n]
            if kind:
                r = dice.roll(_hurt(state, "12d6"))
                events.append(Event("roll", f"   🎲 {color.title()} · {r.detail()} {kind}"))
                events += damage_monster(state, dice, t, {kind: _saved_damage(t, "DEX", ok, r.total)})
            elif ok:
                continue
            elif color == "indigo" and _add_condition(t, "restrained"):
                t.flags["stoning"] = ["prismatic", "prismatic spray"]
                t.flags["cond:restrained"] = ["prismatic", "prismatic spray"]
                t.flags["stone_tally"] = ["tally", [0, 0]]
                events.append(Event("combat", f"   [#e0af68]{t.name} is Restrained.[/] [dim](A CON save at the end "
                                              "of each of its turns: three failures and it turns to stone, three "
                                              "successes and it's free.)[/dim]",
                                    f"{t.name} restrained (Prismatic Spray, indigo)"))
            elif color == "violet" and _add_condition(t, "blinded"):
                t.flags["violet"] = ["prismatic", 0]
                events.append(Event("combat", f"   [#e0af68]{t.name} is Blinded.[/] [dim](A WIS save at the start "
                                              "of your next turn: free on a success, sent to another plane on a "
                                              "failure.)[/dim]", f"{t.name} blinded (Prismatic Spray, violet)"))
            if rules.cannot_act(t.conditions) and _holding(state, t):
                events += actions.release_grapple(state)
    return events


def _violet(state: GameState, dice: Dice) -> list[Event]:
    """Prismatic Spray's violet ray, at the start of the hero's next turn: a WIS save, or it's gone to another
    plane; either way the blindness ends."""
    ch, enc = state.character, state.encounter
    events = []
    for m in enc.active_enemies():
        if not m.flags.pop("violet", None):
            continue
        ev, ok = _monster_save(dice, m, "WIS", ch.spell_dc, magic=True)
        events.append(ev)
        _clear_condition(m, "blinded")
        if ok:
            events.append(Event("combat", f"[#e0af68]{m.name} blinks the violet light away: no longer Blinded.[/]",
                                f"{m.name} no longer blinded (Prismatic Spray)"))
        else:
            _sent_away(m)
            events.append(Event("combat", f"[b #9ece6a]{m.name} vanishes, swept off to another plane![/]",
                                f"{m.name} teleported to another plane (Prismatic Spray, violet): gone"))
    return events + (_check_end(state) if events else [])


WARDED_TYPES = ("celestial", "elemental", "fey", "fiend", "undead")  # (Magic Circle, Dispel Evil and Good)


def _warded_kind(state: GameState, m: Combatant) -> str:
    """Why its attacks on the hero have Disadvantage: a Magic Circle or Dispel Evil and Good against its kind."""
    ch = state.character
    if m.ctype not in WARDED_TYPES:
        return ""
    if "magic circle" in ch.effects:
        return "your magic circle"
    return "Dispel Evil and Good" if ch.concentration == "dispel evil and good" else ""


def _spell_warded(state: GameState, m: Combatant, sp: dict) -> bool:
    """A spell of its that can't touch the hero: an Antimagic Field stops every spell at them (and any spell at all
    beside them), a Globe of Invulnerability those of level 5 or lower (one more per slot level above 6)."""
    ch = state.character
    if not sp.get("spell"):
        return False
    if ch.concentration == "antimagic field":
        return m.range == "close" or not sp.get("heal")
    if ch.concentration == "globe of invulnerability" and not sp.get("heal"):
        level = S.SPELLS.get(sp["name"].lower(), {}).get("level")
        return level is not None and level <= 5 + max(0, ch.concentration_slot - 6)
    return False


def _hero_counterspell(state: GameState, dice: Dice, m: Combatant, sp: dict) -> tuple[list[Event], bool]:
    """Counterspell, the hero's reaction when an enemy casts a spell: it makes a CON save, and on a failure the
    spell fizzles (its action is wasted, its use isn't). Returns the events and whether it was stopped."""
    ch, enc = state.character, state.encounter
    if (not sp.get("spell") or "counterspell" not in ch.spells or enc.reaction_used or ch.hp <= 0
            or rules.cannot_act(ch.conditions) or _voiceless(ch) or ch.concentration == "antimagic field"
            or (ch.armor and not ch.trained_for(ch.armor))):
        return [], False
    slot = next((lvl for lvl in range(3, 10) if ch.slots_left(lvl) > 0), None)
    if not slot:
        return [], False
    if actions.choose("✋ Counterspell", f"{m.name} is casting {sp['name']}.\nCast Counterspell with your reaction? "
                      f"It makes a CON save (DC {ch.spell_dc}), and on a failure the spell fizzles. It uses a level "
                      f"{slot} slot ({ch.slots_left(slot)} left).", ["Counterspell", "Let it be"], default=1) != 0:
        return [], False
    enc.reaction_used = True
    ch.slots_used[slot - 1] += 1
    events = [Event("info", f"✋ [#bb9af7]Counterspell![/] You cut across {m.name}'s {sp['name']} [dim](level {slot} "
                            "slot)[/dim].", f"PC casts Counterspell (reaction, level {slot} slot) at {m.name}'s "
                                            f"{sp['name']}")]
    ev, ok = _monster_save(dice, m, "CON", ch.spell_dc, magic=True)
    events.append(ev)
    if ok:
        events.append(Event("combat", f"   {m.name} pushes the spell through.", f"{m.name} resists the Counterspell"))
        return events, False
    _seen(m)
    events.append(Event("combat", f"   [#9ece6a]{m.name}'s {sp['name']} fizzles to nothing: its action is wasted.[/]",
                        f"{m.name}'s {sp['name']} is countered (action wasted)"))
    return events, True


def _shell_out(state: GameState) -> list[Event]:
    """Antilife Shell: every enemy but constructs and undead is held outside it, out of reach."""
    enc = state.encounter
    pushed, events = [], []
    for e in enc.active_enemies():
        if e.ctype in ("construct", "undead"):
            continue
        e.flags["shut_out"] = ["spell", "antilife shell"]
        if e.range == "close":
            e.range = "far"
            pushed.append(e.name)
            if _holding(state, e):
                events += actions.release_grapple(state)
    if pushed:
        events.insert(0, Event("combat", f"   [#e0af68]The barrier holds {', '.join(pushed)} back, out of your "
                                         "reach.[/]", f"{', '.join(pushed)} pushed out of reach (Antilife Shell)"))
    return events


def _dispel_evil(state: GameState, dice: Dice, mode: str, targets: list[str] | None) -> list[Event]:
    """Dispel Evil and Good's two ways to end it early, each an action: break (charm or fear from a celestial,
    elemental, fey, fiend or undead ends on you) or dismiss (one of them beside you saves or is sent home)."""
    ch, enc = state.character, state.encounter
    key = "dispel evil and good"
    if ch.concentration != key:
        return [error(f"Cast Dispel Evil and Good first (/cast {key}); then {mode} ends it early.")]
    if mode == "break":
        def from_them(c: str) -> bool:
            src = condition_source(ch, c)
            who = enc.get(src) if enc and src else None
            return who is None or who.ctype in WARDED_TYPES
        conds = [c for c in ("charmed", "frightened") if c in ch.conditions and from_them(c)]
        if not conds:
            return [error("No charm or fear from a celestial, elemental, fey, fiend or undead is on you to break.")]
        err = _spend(state, "action") if enc else None
        if err:
            return [error(err)]
        events = [info("✨ You touch the light of your spell to your brow: the enchantment breaks.",
                       "PC uses Dispel Evil and Good's Break Enchantment")]
        for c in conds:
            events += actions.set_condition(state, c, False)
        return events + actions.drop_concentration(state)
    if not enc:
        return [error("There's no one to dismiss here.")]
    t = _target(state, " ".join(targets or []) or None)
    if isinstance(t, Event):
        return [t]
    if t.range != "close":
        return [error(f"{t.name} is out of reach: Dismissal needs it within 5 feet. Move in first "
                      f"(/move {t.name.lower()}).")]
    if t.ctype not in WARDED_TYPES:
        return [error(f"Dismissal only sends away celestials, elementals, fey, fiends and undead, and {t.name} is "
                      f"{'an' if t.ctype[:1] in 'aeiou' else 'a'} {t.ctype or 'creature'}.")]
    err = _spend(state, "action")
    if err:
        return [error(err)]
    events = [info(f"✨ You thrust your spell's light at {t.name}: Dismissal!", f"PC uses Dismissal on {t.name}")]
    ev, ok = _monster_save(dice, t, "CHA", ch.spell_dc, magic=True)
    events.append(ev)
    if not ok:
        held = _holding(state, t)
        _sent_away(t)
        events.append(Event("combat", f"[b #9ece6a]{t.name} is hurled back to its own plane![/]",
                            f"{t.name} sent back to its home plane (Dispel Evil and Good)"))
        events += actions.release_grapple(state) if held else []
    return events + actions.drop_concentration(state) + _check_end(state)


def _aura_of_life(state: GameState, a: Combatant) -> list[Event]:
    """Aura of Life: a companion at 0 HP starting their turn in it gets 1 HP back."""
    if (state.character.concentration != "aura of life" or a.hp > 0 or a.status != "down"
            or "summoned" in a.flags or "dominated" in a.flags):
        return []
    a.hp, a.status = 1, "active"
    return [Event("combat", f"[#9ece6a]Your Aura of Life stirs {a.name}: back up with 1 HP.[/]",
                  f"{a.name} regains 1 HP (Aura of Life)")]


def _time_starts(state: GameState) -> list[Event]:
    """Time Stop ends: the hero's spell or attack touched another creature."""
    if not state.character.choices.pop("time stop", None):
        return []
    return [Event("combat", "[#e0af68]Your magic touches another creature, and time starts again.[/]",
                  "Time Stop ends (the PC affected another creature)")]


def detonate(state: GameState, dice: Dice) -> list[Event]:
    """Delayed Blast Fireball ends: the bead explodes, a DEX save for each enemy it hung among."""
    ch, enc = state.character, state.encounter
    n = int(ch.choices.pop("delayed blast fireball", 12))
    caught = [e for e in enc.active_enemies() if e.flags.get("bead") == ["spell", "delayed blast fireball"]] \
        if enc else []
    if not caught:
        return []
    r = dice.roll(_hurt(state, f"{n}d6"))
    events = [Event("roll", f"💥 The bead explodes · {r.detail()} fire", f"Delayed Blast Fireball: {r.total} fire")]
    for m in caught:
        ev, ok = _monster_save(dice, m, "DEX", ch.spell_dc, cover=True, magic=True)
        events.append(ev)
        events += damage_monster(state, dice, m, {"fire": _saved_damage(m, "DEX", ok, r.total)})
    return events


def _maze(state: GameState, dice: Dice) -> list[Event]:
    """Maze, once a round (at the start of the hero's turn): the one inside tries a DC 20 INT check to get out."""
    enc = state.encounter
    events = []
    for m in enc.enemies():
        if m.status != "banished" or m.flags.get("mazed") != ["spell", "maze"]:
            continue
        r = dice.roll(f"1d20{signed(m.mods.get('INT', 0))}")
        ok = r.total >= 20
        events.append(Event("roll", f"🌀 {m.name} searches for a way out of the maze · INT check {r.detail()} vs DC 20"
                                    f" · {'[#f7768e]escapes[/]' if ok else '[dim]still lost[/dim]'}",
                            f"{m.name} {'escapes' if ok else 'is still lost in'} the Maze"))
        if ok:
            events += actions.drop_concentration(state)
    return events


def _heroes_feast(state: GameState, dice: Dice) -> list[Event]:
    """Heroes' Feast: an hour's eating, then 2d10 more max HP (and HP) for 24 hours for the hero and companions,
    resistance to poison, and no Frightened or Poisoned."""
    ch = state.character
    if "heroes' feast" in ch.effects:  # (a new feast replaces the last)
        actions.end_feast(state)
    else:
        ch.effects.append("heroes' feast")
    state.advance(60)
    ch.effect_until["heroes' feast"] = state.clock + 24 * 60
    r = dice.roll("2d10")
    ch.hp_max += r.total
    ch.hp += r.total
    ch.choices["heroes' feast"] = r.total
    for c in state.companions:
        c.hp_max += r.total
        c.hp += r.total
        ch.choices[f"heroes' feast:{c.name}"] = r.total
    events = [Event("roll", f"   🍗 An hour of feasting · {r.detail()} more max HP for 24 hours ({ch.hp}/{ch.hp_max})."
                            " You resist poison and can't be Frightened or Poisoned.",
                    f"Heroes' Feast: +{r.total} max HP and HP for the PC"
                    + "".join(f" and {c.name}" for c in state.companions)
                    + "; resistance to poison, immune to Frightened and Poisoned, for 24 hours")]
    for c in ("frightened", "poisoned"):
        if c in ch.conditions:
            events += actions.set_condition(state, c, False)
    return events


def _contact_other_plane(state: GameState, dice: Dice) -> list[Event]:
    """Contact Other Plane: a DC 15 INT save. Five one-word answers from the GM, or 6d6 psychic and Incapacitated
    until a long rest."""
    events, ok = actions.saving_throw(state, dice, "INT", 15, why="as an otherworldly mind brushes yours",
                                      stakes="If it fails, 6d6 psychic and you're Incapacitated until a long rest.")
    if ok:
        return events + [info("   A vast mind answers. Ask up to five questions: each answer is a single word.",
                              "Contact Other Plane worked: the PC may ask up to five questions, each answered by "
                              "the GM in one word (yes, no, maybe, never, irrelevant, unclear) or a short phrase")]
    r = dice.roll("6d6")
    events.append(Event("roll", f"   🎲 The contact sears your mind · {r.detail()} psychic"))
    events += actions.damage_player(state, dice, r.total, "psychic")
    if state.character.hp > 0:
        events += actions.set_condition(state, "incapacitated", True, hold=False)
        state.character.condition_timers.setdefault("incapacitated", {})["long_rest"] = True
    return events


def _hound(state: GameState, dice: Dice) -> list[Event]:
    """Faithful Hound, at the start of the hero's turn: it bites one enemy beside them (a DEX save or 4d8 force)."""
    ch, enc = state.character, state.encounter
    t = next((e for e in enc.close_enemies() if e.active), None) if "faithful hound" in ch.effects else None
    if not t:
        return []
    ev, ok = _monster_save(dice, t, "DEX", ch.spell_dc, magic=True)
    events = [Event("combat", f"🐕 Your phantom hound snaps at {t.name}."), ev]
    if not ok:
        r = dice.roll(_hurt(state, "4d8"))
        events.append(Event("roll", f"   🎲 Force · {r.detail()}"))
        events += damage_monster(state, dice, t, {"force": r.total})
    return events + _check_end(state)


def _spirit_grip(state: GameState, dice: Dice, m: Combatant) -> list[Event]:
    """Conjure Elemental, at the start of the creature's turn: held by the spirit, it saves again. A failure: 4d8
    more (+1d8 a slot level above 5); a success: it breaks free."""
    ch = state.character
    if "gripped" not in m.flags or "restrained" not in m.conditions or ch.concentration != m.flags["gripped"][1]:
        return []
    kind = ch.choices.get("conjure elemental", "fire")
    ev, ok = _monster_save(dice, m, "DEX", ch.spell_dc, magic=True)
    events = [Event("combat", f"🌀 The elemental spirit grinds at {m.name}."), ev]
    if ok:
        for f in ("gripped", "cond:restrained"):
            m.flags.pop(f, None)
        _clear_condition(m, "restrained")
        return events + [Event("combat", f"   {m.name} tears free of the spirit.", f"{m.name} breaks free")]
    r = dice.roll(_hurt(state, f"{4 + max(0, ch.concentration_slot - 5)}d8"))
    events.append(Event("roll", f"   🎲 {kind.title()} · {r.detail()}"))
    return events + damage_monster(state, dice, m, {kind: r.total})


def _initiate_spell(ch) -> str | None:
    from .data import origins as O
    for f in ch.all_feats:
        if f.startswith("magic initiate"):
            return O.MAGIC_INITIATE[f.split("(")[1].rstrip(")")]["spell"]
    return None


def _scaled(sp: dict, char_level: int, extra_levels: int) -> str:
    """Spell damage dice after cantrip scaling and upcasting."""
    m = re.fullmatch(r"(\d+)d(\d+)(.*)", sp["damage"])
    count, sides, rest = int(m.group(1)), int(m.group(2)), m.group(3)
    if sp.get("level") == 0 and not sp.get("beams"):
        count *= 1 + (char_level >= 5) + (char_level >= 11) + (char_level >= 17)
    if extra_levels and sp.get("upcast"):
        um = re.fullmatch(r"(\d+)d(\d+)", sp["upcast"])
        if int(um.group(2)) == sides:
            count += int(um.group(1)) * extra_levels
        else:
            rest += f"+{int(um.group(1)) * extra_levels}d{um.group(2)}"
    return f"{count}d{sides}{rest}"


def set_enemy_status(state: GameState, dice: Dice, target: str, status: str) -> list[Event]:
    enc = state.encounter
    if not enc:
        return [error("Not in combat.")]
    t = enc.find(target)
    if not t:
        return [error(f"No active enemy '{target}'.")]
    if status not in ("fled", "surrendered"):
        return [error("Status must be fled or surrendered.")]
    events: list[Event] = []
    ch = state.character
    if (status == "fled" and t.range == "close" and not enc.reaction_used and ch.hp > 0
            and not rules.cannot_act(ch.conditions)):
        # Turning to run from someone in reach gives them a free swing.
        enc.reaction_used = True
        wname = _default_weapon(ch, melee_only=True)
        events.append(Event("combat", f"[#e0af68]⚡ {t.name} turns to run, and you get a free swing "
                                      f"(opportunity attack)![/]", "PC opportunity attack"))
        events += _resolve_player_attack(state, dice, t, wname, ranged=False, tag="opportunity attack")
        if not t.active:
            return events + _check_end(state)
    t.status = status
    events.append(Event("combat", f"[#e0af68]{t.name} has {status}.[/]", f"{t.name} {status}"))
    events += _monster_gone(state, t)
    return events + _check_end(state)

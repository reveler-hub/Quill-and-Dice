"""Mechanics that affect the player directly: d20 tests, HP, items, rests and levelling (2024 rules)."""

from __future__ import annotations

import contextlib
import re
from collections.abc import Callable, Iterator

from . import dice as dice_rolls
from . import journal, naming, rules
from .data import classes as C
from .data import origins as O
from .data import equipment as E
from .data import items as I
from .data import spells as S
from .dice import Dice, DiceError, Roll, signed
from .rules import titled
from .events import Event, error, escape, info
from .state import GameState

# Asks the player whether to spend Heroic Inspiration on a failed roll. It's called with three lines:
# which roll this is, what was rolled, and what happens if the roll stands. Returns True to reroll.
# The TUI sets this; without it, only an armed /inspiration rerolls.
ask_reroll: Callable[[str], bool] | None = None

# Told of each d20 test's result as it's rolled: the face that counted (None if there wasn't one) and whether it
# beat the DC (None with no DC). The TUI sets this, for the die on screen to land on the real roll.
on_d20: Callable[[int | None, bool | None], None] | None = None

# Asks the player to pick one of several options: called with a title, an explanation and the option
# labels (the last one is always the "no thanks" choice). Returns the chosen index. The TUI sets this;
# without it, choose() uses its default.
ask_choice: Callable[[str, str, list[str]], int | None] | None = None

# Waits for the player to make one of their hero's d20 rolls themselves (Ctrl+R): called with which roll it is
# and what failing means, before it's rolled. Returns True once they have (False: it wasn't waited for). The TUI
# sets this; without it, rolls are made at once.
ask_roll: Callable[..., bool] | None = None
# A command the player typed is running: the rolls it makes are made at once (typing it was making them). A
# turn that ends and the monsters' turns that follow aren't the player's typing (combat sets this back).
TYPED = [False]
# The player's own action is happening (one of the GM's tools for the hero or the partner): every die it rolls is
# theirs to roll, so it waits for Ctrl+R too, not only the d20s. Whose: "" for the hero, "Vector: " for the
# partner; None outside it. Monsters' and companions' rolls in the middle of it aren't the player's: combat sets it
# back to None for them.
PLAYERS: list[str | None] = [None]
# Told when the player's own dice (not a d20) are rolled: the face of each, [(sides, face), ...], for the dice on
# screen to land on them. The TUI sets it.
on_dice: Callable[[list[tuple[int, int]]], None] | None = None
SHOWN_MOST = 12  # more dice than this at once roll by themselves (there's no room to show them)
_TOGETHER: list[list[Roll]] = []  # the rolls of dice rolled as one roll (together()), as they're rolled
_FOR: list[str] = []  # what the player's dice are rolled for ("Potion of Healing"), innermost last


@contextlib.contextmanager
def rolled_for(what: str) -> Iterator[None]:
    """The player's dice rolled in here are for this (their die in the story says so)."""
    _FOR.append(what)
    try:
        yield
    finally:
        _FOR.pop()


@contextlib.contextmanager
def players(whose: str | None) -> Iterator[None]:
    """The dice rolled in here are the player's own (whose: as PLAYERS), or nobody's (None: a monster's turn)."""
    was, PLAYERS[0] = PLAYERS[0], whose
    try:
        yield
    finally:
        PLAYERS[0] = was


def not_players(fn):
    """A monster's or a companion's doing: its rolls are never the player's, even in the player's action."""
    def run(*a, **k):
        with players(None):
            return fn(*a, **k)
    run.__name__, run.__doc__, run.__wrapped__ = fn.__name__, fn.__doc__, fn
    return run


def _theirs(sides: list[int]) -> bool:
    """Whether these dice (not d20s: d20_test has the player roll those) are for the player to roll now."""
    return (PLAYERS[0] is not None and not TYPED[0] and ask_roll is not None and bool(sides) and 20 not in sides
            and len(sides) <= SHOWN_MOST and max(sides) <= 20 and not journal.replaying())


def faces(rolls: list[Roll]) -> list[tuple[int, int]]:
    return [(g.sides, v) for r in rolls for g in r.groups for v in g.kept]


@contextlib.contextmanager
def together(exprs: list[str], label: str = "Damage", why: str = "", crit: bool = False) -> Iterator[None]:
    """Dice rolled as one roll (a hit's damage: the weapon's dice and Sneak Attack's): the player rolls them all
    with one Ctrl+R, and they land together."""
    from .dice import parse
    sides = [n for e in exprs if not str(e).lstrip("+-").isdigit() for _, count, n in parse(str(e))[0]
             for _ in range(count * 2 if crit else count)]
    waited = _theirs(sides) and _wait_for_roll(f"{PLAYERS[0]}{label} · {' + '.join(map(str, exprs))}", why,
                                               sides)
    rolls: list[Roll] = []
    _TOGETHER.append(rolls)
    try:
        yield
    finally:
        _TOGETHER.pop()
        if waited and on_dice:
            on_dice(faces(rolls))


def _watch(sides: list[int], expr: str) -> Callable[[Roll], None] | None:
    """dice.WATCH: the player's own dice wait for them to roll them (Ctrl+R), then land on screen."""
    if _TOGETHER:
        return _TOGETHER[-1].append  # (one of several rolled together: they land at the end)
    if not _theirs(sides) or not _wait_for_roll(f"{PLAYERS[0]}{_FOR[-1] if _FOR else 'Roll'} · {expr}", "",
                                                sides):
        return None
    return lambda r: on_dice(faces([r])) if on_dice else None


dice_rolls.WATCH[0] = _watch


def choose(title: str, body: str, options: list[str], default: int = 0, verbatim: bool = False) -> int:
    """Let the player decide a one-off choice (spend a feature, push an enemy...). Returns an option index.
    verbatim: the body is shown exactly as it is, not in a setting's own words (a bug log's preview)."""
    if ask_choice is None:
        return default
    journal.before_popup()  # killing the app at the popup can't undo the dice already rolled
    try:
        pick = ask_choice(title, body, options, verbatim=True) if verbatim else ask_choice(title, body, options)
    except Exception:  # noqa: BLE001 - a prompt that can't be shown must never break the game
        return default
    journal.answered(pick)
    return pick if isinstance(pick, int) and 0 <= pick < len(options) else default


def _wait_for_roll(label: str, stakes: str, sides: list[int] | None = None) -> bool:
    """The player makes this roll themselves: wait for them (ask_roll). True if it waited. sides: the dice, if
    they aren't one d20 ([6, 6] for 2d6)."""
    if ask_roll is None or TYPED[0] or journal.replaying():
        return False
    journal.before_popup()  # (as at a popup: killing the app here keeps the dice already rolled)
    try:
        return bool(ask_roll(label, stakes, sides) if sides else ask_roll(label, stakes))
    except Exception:  # noqa: BLE001 - a die that can't be shown must never break the game
        return False


def roll(state: GameState, dice: Dice, expr: str, adv: int = 0) -> list[Event]:
    try:
        r = dice.roll(expr, adv)
    except DiceError as e:
        return [error(str(e))]
    return [Event("roll", f"🎲 [b]{expr}[/b] · {r.detail()}")]


# ── D20 Tests ───────────────────────────────────────────────────────────────

def d20_test(state: GameState, dice: Dice, bonus: int | list[tuple[str, int]], adv: int = 0, target: int | None = None,
             attack: bool = False, bless: bool = True, label: str = "Roll",
             stakes: str = "", bonus_die: tuple[str, str] | None = None,
             save: bool = False) -> tuple[Roll, list[str]]:
    """Roll one of the player's D20 Tests (ability check, saving throw or attack roll).

    Applies Exhaustion (-2 per level), Bless (+1d4 on attacks and saves), Halfling Luck (reroll a 1)
    and Heroic Inspiration (reroll a failure, if armed or the player says yes when asked). Returns the roll
    and notes to show with it. label says which roll this is and stakes what failing means, for the question.
    bonus can be a list of (source, amount) pairs, e.g. [("DEX", 3), ("proficiency", 2)]; the roll then
    says where its bonus came from.
    """
    ch = state.character
    parts = bonus if isinstance(bonus, list) else None
    if parts is not None:
        bonus = sum(v for _, v in parts)
    cursed = save and ch.choices.get("euryale")  # (a Mysterious Deck's Euryale: -2 to saves, for good)
    bonus -= 2 if cursed else 0
    blessed = bless and ("bless" in ch.effects or "bless" in ch.potions)  # (a Potion of Heroism too)
    expr = f"1d20{signed(bonus - 2 * ch.exhaustion)}" + ("+1d4" if blessed else "")
    notes: list[str] = [breakdown(parts)] if parts else []
    if bonus_die:  # e.g. ("1d4", "Guidance")
        expr += f"+{bonus_die[0]}"
        notes.append(f"{bonus_die[1]} +{bonus_die[0]}")
    if "giggling" in ch.conditions and not save:  # (a copper dragon's Giggling Magic: attacks and checks)
        die = (ch.condition_timers.get("giggling") or {}).get("die", "1d6")  # (an ancient one's: 1d8)
        expr += f"-{die}"
        notes.append(f"giggling −{die}")
    if cursed:
        notes.append("Euryale's curse −2")
    lucky = [n for e, n in (("candle", "the candle's light"), ("jester", "the Jester")) if e in ch.potions]
    fool = "fool" in ch.potions  # (a Candle of Invocation, a Mysterious Deck's Jester: Advantage on D20 Tests;
    if lucky or fool:  # the Fool: Disadvantage)
        adv = rules.combine(adv, 1 if lucky else 0, -1 if fool else 0)
        notes += lucky[:1] + (["the Fool"] if fool else [])
    if "foresight" in ch.effects or (save and ch.concentration == "holy aura"):
        adv = rules.combine(adv, 1)
        notes.append("Foresight" if "foresight" in ch.effects else "Holy Aura")
    whose = f"{ch.name}: " if state.acting == "partner" and not label.startswith(ch.name) else ""  # (the
    # partner's roll: the player makes it too; "Vector's initiative" says whose already)
    waited = _wait_for_roll(whose + label + (f" · DC {target}" if target is not None and not attack else ""), stakes)
    r = dice.roll(expr, adv)

    def landed(r: Roll) -> Roll:  # (the die on screen shows this roll before anything rerolls it, or asks to)
        if on_d20:
            on_d20(r.natural, _passes(r, target, attack) if target is not None else None)
        return r
    if r.natural == 1 and ch.species_data.get("luck"):
        landed(r)
        r = dice.roll(expr, adv)
        notes.append("🍀 Luck: rerolled a 1")
    if target is not None and ch.heroic_inspiration and not _passes(landed(r), target, attack) and (
            ch.inspiration_armed or _offer_reroll(
                f"{label}\nRolled {r.detail()} vs {'AC' if attack else 'DC'} {target}\n"
                f"{stakes or ('If it stands, you miss.' if attack else 'If it stands, you fail.')}")):
        old = r.total
        r = dice.roll(expr, adv)
        ch.heroic_inspiration = ch.inspiration_armed = False
        notes.append(f"{INSPIRED} (was {old})")
    blade = next((k for k, d, _ in ch.magic_items() if d.get("luck")), None)
    if (target is not None and blade and not _passes(landed(r), target, attack) and ch.charges_left(blade, "luck")
            and not rules.cannot_act(ch.conditions)
            and choose("🍀 Luck Blade", f"{label}\nRolled {r.detail()} vs {'AC' if attack else 'DC'} {target}\n"
                       f"{stakes or ('If it stands, you miss.' if attack else 'If it stands, you fail.')}\n"
                       "Call on the Luck Blade's luck to reroll? (once a day)", ["Reroll", "Let it stand"],
                       default=1) == 0):
        ch.charges[f"{blade}: luck"] = 0
        old = r.total
        r = dice.roll(expr, adv)
        notes.append(f"🍀 Luck Blade: rerolled (was {old})")
    luck_left = ch.uses_left(LUCK)  # Fiend Patron (level 6): add 1d10 to a failed check or save
    if (target is not None and not attack and not _passes(landed(r), target, attack) and luck_left
            and choose("😈 Dark One's Own Luck", f"{label}\nRolled {r.detail()} vs DC {target}\n"
                       f"{stakes or 'If it stands, you fail.'}\nCall on your patron to add 1d10? "
                       f"({luck_left} left today)", ["Add 1d10", "Let it stand"], default=1) == 0):
        ch.spend_use(LUCK)
        luck = dice.roll("1d10")
        r.modifier += luck.total
        notes.append(f"😈 Dark One's Own Luck +{luck.total}")
    if ch.exhaustion:
        notes.append(f"exhaustion −{2 * ch.exhaustion}")
    if waited and on_d20:  # (the die the player rolled lands on it; a check or save lands again, exactly, after)
        on_d20(r.natural, _passes(r, target, attack) if target is not None else None)
    return r, notes


INSPIRED = "✨ Heroic Inspiration: rerolled"
LUCK = "dark one's own luck"


def breakdown(parts: list[tuple[str, int]]) -> str:
    """'(DEX +3, proficiency +2, Archery +2)': where a roll's bonus comes from."""
    shown = [(k, v) for k, v in parts if v] or parts[:1]
    return "(" + ", ".join(f"{k} {signed(v)}" for k, v in shown) + ")"


def gm_notes(gm: str, notes: list[str]) -> str:
    """Tell the GM when a roll used up Heroic Inspiration, so it doesn't think the player still has it."""
    for n in notes:
        if n.startswith(INSPIRED):
            gm += f" (after spending Heroic Inspiration to reroll a {n.split('was ')[-1].rstrip(')')}; PC no longer has it)"
    return gm


def _offer_reroll(what: str) -> bool:
    if ask_reroll is None:
        return False
    journal.before_popup()  # killing the app at the popup can't undo the roll it's asking about
    try:
        yes = bool(ask_reroll(what))
    except Exception:  # noqa: BLE001 - a prompt that can't be shown must never break the roll
        return False
    journal.answered(yes)
    return yes


def _passes(r: Roll, target: int, attack: bool) -> bool:
    if attack and r.natural == 20:
        return True
    if attack and r.natural == 1:
        return False
    return r.total >= target


def with_notes(text: str, notes: list[str]) -> str:
    return text + "".join(f"  [dim]{n}[/dim]" for n in notes)


def ability_check(state: GameState, dice: Dice, stat: str, dc: int | None = None,
                  adv: int = 0, why: str = "", stakes: str = "") -> tuple[list[Event], bool | None]:
    ch = state.character
    try:
        kind, key = rules.resolve_stat(stat)
    except ValueError as e:
        return [error(str(e))], None
    bonus = ch.skill_parts(key) if kind == "skill" else [(key, ch.mod(key))] + ch.item_parts("checks")
    sources = [adv, rules.condition_effect(ch.conditions, "check")]
    if key == "stealth" and E.stealth_disadvantage(ch.armor):
        sources.append(-1)
    sources.append(ch.armor_penalty(rules.SKILLS[key] if kind == "skill" else key))
    if kind == "skill" and ch.item_adv(key):  # (a Rod of Alertness: Perception)
        sources.append(1)
    if key == "stealth" and ch.concentration == "pass without trace":
        bonus = bonus + [("Pass without Trace", 10)]
    if key == "athletics" and ch.subclass == "champion" and ch.level >= 3:
        sources.append(1)  # Remarkable Athlete
    if ch.raging and bonus[0][0] == "STR":
        sources.append(1)  # Rage: Advantage on Strength checks
    if ch.concentration == "enhance ability" and ch.guidance == bonus[0][0]:
        sources.append(1)  # (the spell: Advantage on checks with one ability)
    if bonus[0][0] == "STR":
        sources.append(rules.condition_effect(ch.conditions, "str_test"))  # (weakened)
        sources.append(1 if "enlarge/reduce" in ch.effects or "enlarge" in ch.potions else 0)  # (Enlarge:
        # Advantage on Strength checks)
        sources.append(-1 if "reduce" in ch.potions else 0)  # (a Potion of Diminution: Disadvantage)
        sources.append(1 if "large form" in ch.effects else 0)  # (a goliath's Large Form: checks, not saves)
    label = rules.stat_label(kind, key)
    guided = kind == "skill" and ch.guidance == key and ch.concentration == "guidance"
    r, notes = d20_test(state, dice, bonus, rules.combine(*sources), dc, bless=False,
                        label=f"{label} check" + (f": {why}" if why else ""), stakes=stakes,
                        bonus_die=("1d4", "Guidance") if guided else None)
    if bonus[0][0] == "CHA" and "glibness" in ch.effects and r.natural is not None and r.natural < 15:
        die = next(g for g in r.groups if g.sides == 20)
        die.kept[0] = 15
        notes.append("Glibness: the d20 counts as 15")
    extra = _tactical_mind(state, dice, f"{label} check", r, dc, notes)
    events, ok = _resolve_d20(f"{label} check", r, dc, notes, extra)
    if not state.encounter:  # outside a fight a check takes about a minute, so timed spells run down
        state.advance(1)
        events += expire_conditions(state)
    return events, ok


def _tactical_mind(state: GameState, dice: Dice, label: str, r: Roll, dc: int | None, notes: list[str]) -> int:
    """Fighter (level 2): after a failed ability check, spend a Second Wind to add 1d10. If the check still
    fails, the Second Wind isn't used up. Returns what to add to the roll."""
    ch = state.character
    if dc is None or r.total >= dc or ch.cls != "fighter" or ch.level < 2 or not ch.uses_left("second wind"):
        return 0
    left = ch.uses_left("second wind")
    if choose("🧠 Tactical Mind", f"{label}: {r.total} vs DC {dc}, a fail. Spend a Second Wind to add 1d10? If you "
              f"still fail, you keep the Second Wind. ({left} left until a short rest.)",
              ["Add 1d10", "Keep the roll"], default=1) != 0:
        return 0
    extra = dice.roll("1d10")
    if r.total + extra.total >= dc:
        ch.spend_use("second wind")
        notes.append(f"🧠 Tactical Mind: +{extra.total} (Second Wind spent)")
    else:
        notes.append(f"🧠 Tactical Mind: +{extra.total}, still short (Second Wind kept)")
    return extra.total


LAST_SAVE: dict = {"total": None}  # the last save's total, for "failed by 5 or more"


def saving_throw(state: GameState, dice: Dice, ability: str, dc: int | None = None,
                 adv: int = 0, vs_condition: str | None = None, why: str = "", label: str = "",
                 stakes: str = "", cover: str = "") -> tuple[list[Event], bool | None]:
    """cover: the hero's cover ("half", "three-quarters") against the effect, for a DEX save."""
    ch = state.character
    ab = ability.upper()[:3]
    if ab not in rules.ABILITIES:
        return [error(f"'{ability}' isn't an ability (STR, DEX, CON, INT, WIS, CHA).")], None
    label = label or f"{rules.ABILITY_NAMES[ab]} save"
    if ab in ("STR", "DEX") and rules.condition_effect(ch.conditions, "fail_str_dex"):
        text = f"🎲 [b]{label}[/b] · automatic failure (you're incapacitated)"
        return [Event("roll", text, f"{label}: auto-fail (incapacitated)")], False
    sp = ch.species_data
    sources = [adv, ch.armor_penalty(ab)]
    if ab == "DEX":
        sources.append(rules.condition_effect(ch.conditions, "dex_save"))
        if state.encounter and state.encounter.dodging:
            sources.append(1)
        if ch.danger_sense:
            sources.append(1)  # Danger Sense
    if ab == "STR" and ch.raging:
        sources.append(1)  # Rage: Advantage on Strength saves
    if ab == "STR":
        sources.append(rules.condition_effect(ch.conditions, "str_test"))  # (weakened)
        sources.append(1 if "enlarge/reduce" in ch.effects or "enlarge" in ch.potions else 0)  # (Enlarge:
        # Advantage on Strength saves)
        sources.append(-1 if "reduce" in ch.potions else 0)  # (a Potion of Diminution: Disadvantage)
    if ab in sp.get("save_adv", []):
        sources.append(1)  # Gnomish Cunning
    if (ab == "DEX" and (ch.concentration == "haste" or "haste" in ch.potions)) or (
            ab == "WIS" and ch.concentration == "beacon of hope"):
        sources.append(1)  # (the spells)
    if vs_condition == "poisoned" and "protection from poison" in ch.effects:
        sources.append(1)
    if vs_condition and vs_condition in sp.get("save_adv_vs", []):
        sources.append(1)  # Dwarven Resilience, Fey Ancestry, Brave
    if vs_condition == "poisoned" and ch.item_adv("poison saves"):  # (a Necklace of Adaptation)
        sources.append(1)
    if AGAINST_SPELL[0] and ch.item_adv("spell saves"):  # (a Mantle of Spell Resistance)
        sources.append(1)
    if SAVE_SOURCE[0] in I.DEMONS and ch.cursed_by("curse_worn"):  # (Demon Armor: against demons' powers)
        sources.append(-1)
    parts = ch.save_parts(ab) + ([(f"{cover} cover", rules.COVER[cover])] if ab == "DEX" and cover in rules.COVER
                                 else []) + ([("Slow", -2)] if ab == "DEX" and "sluggish" in ch.conditions else [])
    r, notes = d20_test(state, dice, parts, rules.combine(*sources), dc,
                        label=label + (f": {why}" if why else ""), stakes=stakes, save=True)
    events, ok = _resolve_d20(label, r, dc, notes)
    LAST_SAVE["total"] = r.total
    enc = state.encounter
    if (ok is False and vs_condition in ("charmed", "frightened") and ch.cls == "bard" and ch.level >= 7
            and not (enc and enc.reaction_used) and not rules.cannot_act(ch.conditions)
            and choose("🎵 Countercharm", f"You failed the save against being {vs_condition}. Use your reaction to "
                       "reroll it with Advantage?", ["Reroll with Advantage", "Keep the result"], default=0) == 0):
        if enc:
            enc.reaction_used = True
        events.append(info("🎵 Countercharm! A few notes of power, and you try again.", "PC uses Countercharm"))
        r, notes = d20_test(state, dice, parts, rules.combine(*sources, 1), dc, label=label, stakes=stakes,
                            save=True)
        more, ok = _resolve_d20(label, r, dc, notes)
        LAST_SAVE["total"] = r.total
        events += more
    if ENCHANTMENT[0]:
        more, ok = _charming(state, ok)
        events += more
    FAILED_SPELL[0] = ok is False and AGAINST_SPELL[0]  # (a Helm of Brilliance may burst at its fire)
    if ok and AGAINST_SPELL[0] and ch.item_flag("turning"):  # (a Ring of Spell Turning)
        TURNED[0] = True
        events.append(info("💍 Your ring turns the spell aside: it does nothing to you.",
                           "Ring of Spell Turning: the saved-against spell has no effect on the PC"))
    if ok is False and ab == "DEX":
        from .wondrous import evasion
        ring = evasion(state)
        if ring:
            ok = True
            events.append(info(f"💍 Your {ring} flashes: you twist aside, and the save succeeds (your reaction).",
                               f"PC's {ring} turns the failed DEX save into a success"))
    return events, ok


def _resolve_d20(label: str, r: Roll, dc: int | None, notes: list[str] | None = None,
                 extra: int = 0) -> tuple[list[Event], bool | None]:
    total = r.total + extra
    text = f"🎲 [b]{label}[/b] · {r.detail()}" + (f" +{extra} = {total}" if extra else "")
    gm = f"{label}: {total}"
    success = None
    if dc is not None:
        success = total >= dc
        verdict = "[b #9ece6a]SUCCESS[/]" if success else "[b #f7768e]FAIL[/]"
        text += f" vs DC {dc} · {verdict}"
        gm += f" vs DC {dc}, {'success' if success else 'failure'}"
    if r.natural == 20:
        text += "  [b #e0af68]natural 20![/]"
        gm += " (nat 20)"
    elif r.natural == 1:
        text += "  [dim]natural 1…[/dim]"
        gm += " (nat 1)"
    if on_d20:
        on_d20(r.natural, success)
    return [Event("roll", with_notes(text, notes or []), gm_notes(gm, notes or []))], success


def arm_inspiration(state: GameState) -> list[Event]:
    ch = state.character
    if not ch.heroic_inspiration:
        return [error("You don't have Heroic Inspiration right now. Humans regain it on a long rest, "
                      "and the GM can award it.")]
    ch.inspiration_armed = not ch.inspiration_armed
    if ch.inspiration_armed:
        return [info("✨ Heroic Inspiration ready: your next failed d20 roll is rerolled without asking.", None)]
    return [info("Heroic Inspiration saved for later.", None)]


# A monster's spell is being resolved: saves against it get a Mantle of Spell Resistance's Advantage.
AGAINST_SPELL = [False]
ENCHANTMENT = [False]  # (the save is against an Enchantment spell aimed only at the hero: a Staff of Charming)
# The kind of monster whose power the hero is saving against now ("" if none): Demon Armor's curse.
SAVE_SOURCE = [""]
# A save against this monster spell succeeded with a Ring of Spell Turning: the spell does nothing to the hero.
FAILED_SPELL = [False]  # (the last save, against a spell, failed)
TURNED = [False]


# ── HP ──────────────────────────────────────────────────────────────────────

def _charming(state: GameState, ok: bool | None) -> tuple[list[Event], bool | None]:
    """A Staff of Charming against an Enchantment spell aimed at you alone: once a dawn turn a failed save into a
    success (Resist Enchantment); after a success, a reaction and 1 charge turn it back on its caster."""
    ch, enc = state.character, state.encounter
    staff = next((n for n in ch.attuned if (I.find(n) or ("",))[0] == "staff of charming" and ch.find_item(n)), None)
    if not staff:
        return [], ok
    if ok is False and ch.charges_left(staff, "resist") > 0 and choose(
            "✨ Resist Enchantment", "You failed the save against an Enchantment spell. Use your Staff of Charming "
            "to succeed instead? (Once a day.)", ["Succeed instead", "Keep the result"], default=0) == 0:
        ch.charges[f"{staff}: resist"] = 0
        return [info("✨ Your staff hums and the spell slides off your mind: you succeed instead.",
                     "PC's Staff of Charming: Resist Enchantment (failed save becomes a success)")], True
    if (ok and ch.charges_left(staff) > 0 and enc and not enc.reaction_used and not rules.cannot_act(ch.conditions)
            and choose("✨ Reflect Enchantment", "You shrugged off the Enchantment spell. Spend your reaction and 1 "
                       "of the staff's charges to turn it back on its caster?", ["Reflect it", "Let it go"],
                       default=1) == 0):
        enc.reaction_used = True
        ch.charges[staff] = ch.charges_left(staff) - 1
        return [info("✨ Your staff flares and the spell rebounds on its caster!",
                     "PC's Staff of Charming: Reflect Enchantment (reaction, 1 charge): the caster is targeted by "
                     "its own spell, as if the PC had cast it (it saves against its own DC)")], ok
    return [], ok


def _berserk(state: GameState, dice: Dice) -> list[Event]:
    """A Berserker Axe's curse: hurt in a fight, a DC 15 Wisdom save or go berserk until it's over."""
    ch = state.character
    if not state.encounter or "berserk" in ch.effects or not any(
            (I.find(n) or ("",))[0] == "berserker axe" for n in ch.attuned):
        return []
    events, ok = saving_throw(state, dice, "WIS", 15, why="the berserker axe's curse",
                              stakes="you go berserk")
    if ok is False:
        ch.effects.append("berserk")
        events.append(info("[#f7768e]😡 Red rage floods you: you're berserk! Each turn you must attack the nearest "
                           "creature, friend or foe, until the fight is over.[/]",
                           "PC goes berserk (Berserker Axe): each turn they must use their action to attack the "
                           "nearest creature (an ally if it's nearest), until no creature is within 60 ft"))
    return events


def damage_player(state: GameState, dice: Dice, amount: int | list[tuple[int, str]], dtype: str = "",
                  crit: bool = False, spares: str = "") -> list[Event]:
    """Hurt the player. amount can be a number of one type, or [(amount, type), ...] from one hit. spares: the
    monster whose damage-breaks-it conditions this doesn't break (a vampire's Bite and its charm)."""
    ch = state.character
    events: list[Event] = []
    parts = amount if isinstance(amount, list) else [(amount, dtype)]
    if TURNED[0] and AGAINST_SPELL[0]:  # (a Ring of Spell Turning: the spell they saved against does nothing)
        return events
    total = 0
    resisted = []
    burned = False
    for amt, kind in parts:
        if kind == "psychic" and "mind blank" in ch.effects:  # (the spell: Immunity to Psychic damage)
            resisted.append("psychic (immune)")
            continue
        if kind and kind in ch.item_immune():  # (a Periapt of Proof against Poison)
            resisted.append(f"{kind} (immune)")
            continue
        warmth = ch.item_flag("cold_cut") if kind == "cold" else None
        if warmth:  # (a Ring of Warmth: 2d8 less)
            r = dice.roll(warmth[1])
            amt = max(0, amt - r.total)
            events.append(info(f"[dim]Your {warmth[0]} takes {r.total} off the cold ({r.detail()}).[/dim]"))
        if (kind and kind in ch.resist) or "petrified" in ch.conditions:  # (stone resists everything)
            amt //= 2
            resisted.append(kind or "all")
        elif kind == "steam":  # (a steam mephit's breath: fire, which water doesn't dampen)
            kind = "fire"
            if kind in ch.resist:
                amt //= 2
                resisted.append(kind)
        elif kind == "fire" and state.encounter and state.encounter.underwater:  # (the water dampens it)
            amt //= 2
            resisted.append("fire (underwater)")
        if kind and kind in ch.vulnerable:  # (an Armor of Vulnerability's curse)
            amt *= 2
            events.append(info(f"[#f7768e]The curse bites: {kind} damage hurts you double.[/]",
                               f"PC is vulnerable to {kind} (cursed armor): double"))
        total += max(0, amt)
        burned = burned or (kind == "fire" and amt > 0)
    if burned and FAILED_SPELL[0] and AGAINST_SPELL[0]:  # (a failed save against a fiery spell)
        from .finale import helm_burst
        events += helm_burst(state, dice)
    if resisted:
        immune = sorted({r.split(" (")[0] for r in resisted if "immune" in r})
        halved = sorted({r for r in resisted if "immune" not in r})
        said = ([f"You resist {', '.join(halved)} damage (halved)."] if halved else []) + (
            [f"You're immune to {', '.join(immune)} damage."] if immune else [])
        events.append(info(f"[dim]{' '.join(said)}[/dim]"))
    ward = ch.choices.get("resistance") if ch.concentration == "resistance" else None
    if (ward and total > 0 and any(k == ward for _, k in parts)
            and (not state.encounter or state.encounter.once_per_turn("resistance"))):  # (the cantrip: once a turn)
        r = dice.roll("1d4")
        total = max(0, total - r.total)
        events.append(info(f"[dim]Resistance takes {r.total} off the {ward} damage ({r.detail()}).[/dim]",
                           f"Resistance: -{r.total} damage"))
    if ch.death.dead or total <= 0:
        return events
    events += _berserk(state, dice)
    if state.encounter:  # (a Cloak of Displacement stops until your next turn)
        state.encounter.hurt_since_turn = True
    absorbed = min(ch.temp_hp, total)
    ch.temp_hp -= absorbed
    total -= absorbed
    if absorbed:
        events.append(info(f"[dim]{absorbed} absorbed by temporary HP.[/dim]"))
        if not ch.temp_hp and ch.concentration == "polymorph" and ch.shape_spell == "polymorph":
            events += drop_concentration(state)  # (its beast body's HP are gone: the spell ends)
    if total <= 0:
        return events

    if ch.hp > 0:
        ch.hp -= total
        if ch.hp <= 0:
            overflow = -ch.hp
            ch.hp = 0
            if state.acting == "partner":  # (a partner is never gone for good: knocked out, no death saves)
                events += knock_out_partner(state)
            elif state.encounter and state.encounter.duel:  # (nobody dies in a duel: just out of it)
                ch.death.reset()
                ch.death.stable = True
                for c in ("unconscious", "prone"):
                    if c not in ch.conditions:
                        ch.conditions.append(c)
                events.append(Event("combat", "[b #e0af68]💫 You drop to 0 HP: you're out of the duel.[/] [dim](Nobody "
                                              "dies in one: you'll come round.)[/dim]",
                                    "PC drops to 0 HP in a duel: out of it, stable, no death saves"))
            elif overflow >= ch.hp_max:
                ch.death.dead = True
                events.append(Event("combat", "[b #f7768e]💀 The blow is overwhelming. You are killed outright.[/]",
                                    "PC killed outright by massive damage"))
            elif "death ward" in ch.effects:  # (the spell: the first drop to 0 HP leaves you on 1, then it ends)
                ch.hp = 1
                ch.effects.remove("death ward")
                ch.effect_until.pop("death ward", None)
                events.append(Event("combat", "[b #e0af68]✨ Death Ward! The blow should have felled you, but you "
                                              "stay on your feet with 1 HP.[/] [dim](The ward is spent.)[/dim]",
                                    "PC drops to 1 HP instead (Death Ward, now spent)"))
            elif ch.spend_use("relentless endurance"):
                ch.hp = 1
                events.append(Event("combat", "[b #e0af68]🔥 Relentless Endurance! You refuse to fall and stay "
                                              "on your feet with 1 HP.[/]", "PC drops to 1 HP instead (Relentless Endurance)"))
            else:
                ch.death.reset()
                ch.condition_timers.pop("unconscious", None)  # (asleep, then down: no waking up from this)
                for c in ("unconscious", "prone"):
                    if c not in ch.conditions:
                        ch.conditions.append(c)
                events += end_rage(state, "as you fall") + end_wild_shape(state, "as you fall")
                if ch.shape_spell and ch.shape_spell != ch.concentration:  # (Animal Shapes)
                    events += end_shape(state, "as you fall")
                events.append(Event("combat", "[b #f7768e]💀 You drop to 0 HP and fall unconscious![/]",
                                    "PC drops to 0 HP, unconscious, making death saves" if state.encounter else
                                    "PC drops to 0 HP outside a fight, unconscious and dying: a companion can "
                                    "heal them now, otherwise call rest come_round, which rolls their death saves"))
                events += _cursed_falls(state)
            if ch.hp <= 0 and ch.concentration:
                events += drop_concentration(state)
            if ch.hp <= 0 and "warding bond" in ch.effects:  # (it ends if you drop to 0 HP)
                ch.effects.remove("warding bond")
                ch.effect_until.pop("warding bond", None)
                events.append(info("[dim]Your Warding Bond breaks.[/dim]", "PC's Warding Bond ends (PC at 0 HP)"))
        if ch.hp > 0 and ch.concentration:
            events += _concentration_check(state, dice, total)
        for c, t in list(ch.condition_timers.items()):  # (Dominate Person: each hurt, another save)
            if t.get("hurt_save") and c in ch.conditions and ch.hp > 0:
                ev, ok = saving_throw(state, dice, t["hurt_save"]["save"], t["hurt_save"]["dc"], vs_condition=c,
                                      adv=t["hurt_save"].get("adv", 1) if state.encounter else 0,  # (Dominate
                                      # Person in a fight; an aboleth's Dominate Mind gives no Advantage)
                                      why="as the pain shakes your mind free",
                                      stakes=f"If it works, you're no longer {c}.")
                events += ev + (set_condition(state, c, False) if ok else [])
        woken = [c for c, t in ch.condition_timers.items() if (t.get("wakes") or t.get("hurt_ends"))
                 and c in ch.conditions and not (spares and t.get("by") == spares)]  # (a nalfeshnee's fear too)
        if ch.hp > 0 and woken:  # (a dragon's Sleep Breath, a Hypnotic Pattern: damage snaps you out of it)
            events.append(info("   The pain jolts you awake." if "unconscious" in woken else
                               "   The pain snaps you out of it.", "PC snaps out of " + ", ".join(woken) + " (damage)"))
            for c in woken:
                events += set_condition(state, c, False)
    elif state.acting == "partner" or (state.encounter and state.encounter.duel):  # (knocked out already:
        pass  # hitting them again does nothing more)
    else:
        ch.death.stable = False
        ch.death.failures += 2 if crit else 1
        events.append(Event("combat", f"[#f7768e]You take damage while down: {ch.death.failures}/3 death save failures.[/]",
                            f"PC hit while down, {ch.death.failures}/3 failures"))
        if ch.death.failures >= 3:
            ch.death.dead = True
            events.append(Event("combat", "[b #f7768e]💀 You have died.[/]", "PC has died"))
    return events


def knock_out_partner(state: GameState) -> list[Event]:
    """The partner (acting as them) drops to 0 HP: knocked out, never dying. They come round with 1 HP after the
    fight, after a rest, or as soon as they're healed."""
    ch = state.character
    ch.death.reset()
    ch.death.stable = True
    ch.condition_timers.pop("unconscious", None)
    for c in ("unconscious", "prone"):
        if c not in ch.conditions:
            ch.conditions.append(c)
    events = drop_concentration(state) if ch.concentration else []
    return events + [Event("combat", f"[b #e0af68]🤝 {escape(ch.name)} is knocked out![/] [dim](A partner is never "
                                     "gone for good: they're back with 1 HP after the fight, or when healed.)[/dim]",
                           f"{ch.name} (the partner) is knocked out at 0 HP: never dying, no death saves; back "
                           "with 1 HP after the fight, after a rest, or when healed")]


def wake_partner(state: GameState) -> list[Event]:
    """A knocked-out partner comes round with 1 HP (after a fight, or before a rest)."""
    partner = state.the_partner
    if not partner or partner.hp > 0:
        return []
    partner.hp = 1
    partner.death.reset()
    for c in ("unconscious", "prone"):
        if c in partner.conditions:
            partner.conditions.remove(c)
    return [info(f"🤝 {escape(partner.name)} comes round with 1 HP.", f"{partner.name} (the partner) is back with 1 HP")]


def _concentration_check(state: GameState, dice: Dice, damage: int) -> list[Event]:
    ch = state.character
    if ch.concentration == "hunter's mark" and ch.cls == "ranger" and ch.level >= 13:
        return []  # Relentless Hunter
    dc = min(30, max(10, damage // 2))
    spell = titled(ch.concentration)
    events, ok = saving_throw(state, dice, "CON", dc, adv=rules.combine(
                              1 if ch.has_feat("war caster") or "eldritch mind" in ch.invocations else 0,
                              -1 if "pestered" in ch.conditions else 0),  # (a black dragon's Cloud of Insects)
                              label="Concentration (CON save)",
                              why=f"you took {damage} damage while concentrating on {spell}",
                              stakes=f"If it stands, your {spell} ends.")
    if not ok:
        events += drop_concentration(state)
    return events


def mindless_rage(ch) -> bool:
    """Path of the Berserker (level 6): can't be charmed or frightened while raging."""
    return ch.raging and ch.subclass == "berserker" and ch.level >= 6


def end_rage(state: GameState, why: str = "") -> list[Event]:
    """The Barbarian's Rage ends (nothing happens if they aren't raging)."""
    ch = state.character
    if not ch.raging:
        return []
    ch.effects.remove("rage")
    return [info(f"[#e0af68]Your Rage ends{' ' + why if why else ''}.[/]", f"PC's Rage ends{' ' + why if why else ''}")]


def end_wild_shape(state: GameState, why: str = "") -> list[Event]:
    """A druid's Wild Shape ends: back to their own form (nothing happens if they aren't shape-shifted)."""
    ch = state.character
    if "wild shape" not in ch.effects:
        return []
    beast = ch.form
    ch.effects.remove("wild shape")
    ch.effect_until.pop("wild shape", None)
    return [info(f"[#9ece6a]🐾 You return to your own form{' ' + why if why else ''}.[/]",
                 f"PC's Wild Shape ({beast}) ends{' ' + why if why else ''}")]


def end_shape(state: GameState, why: str = "") -> list[Event]:
    """A spell's shape ends (Polymorph, Shapechange, Animal Shapes...): back to your own, and its temporary HP
    are gone."""
    ch = state.character
    spell = ch.shape_spell
    if not spell:
        return []
    ch.effects.remove(spell)
    ch.effect_until.pop(spell, None)
    ch.shape, ch.temp_hp = "", 0
    return [info(f"[#9ece6a]🐾 You return to your own form{' ' + why if why else ''}.[/]",
                 f"PC's {spell} ends: back in their own form{' ' + why if why else ''}, its temp HP gone")]


BANISHED_HOME = ("aberration", "celestial", "elemental", "fey", "fiend")  # (Banishment sends these home for good)


def drop_concentration(state: GameState, expired: bool = False) -> list[Event]:
    ch = state.character
    spell = ch.concentration
    if not spell:
        return []
    blast: list[Event] = []
    if spell == "delayed blast fireball" and state.encounter:  # (the bead explodes)
        from .combat import detonate
        from .dice import Dice
        blast = detonate(state, Dice())
    ch.concentration = ch.concentration_until = ch.concentration_turn = ch.guidance = None
    ch.concentration_slot = 0
    released, back, gone = [], [], []  # (back from Banishment, or gone home for good)
    unwalled: list[str] = []  # (a wall gone: they're back in the fight)
    gone_stone: list[str] = []  # (Flesh to Stone for the full minute)
    back_events: list[Event] = []  # (a dominated creature turning on you again)
    for m in state.encounter.combatants if state.encounter else []:  # Hold Person, Entangle, Faerie Fire...
        for cond, (_, _, src) in list(m.save_ends.items()):
            if src == spell:
                del m.save_ends[cond]
                if cond in m.conditions:
                    m.conditions.remove(cond)
                    released.append(m.name)
        for flag, (kind, src, *_) in list(m.flags.items()):
            if kind == "spell" and src == spell:
                if m.flags.pop(flag, None) is None:  # (gone already: freeing a dominated creature)
                    continue
                if flag == "entranced":  # (Sleep, Hypnotic Pattern: it wakes)
                    from .combat import spell_conditions
                    for c in spell_conditions(spell):
                        if c in m.conditions:
                            m.conditions.remove(c)
                if flag == "reduced":  # (Enlarge/Reduce: back to its size)
                    from .character import SIZES
                    if m.size in SIZES[:-1]:
                        m.size = SIZES[SIZES.index(m.size) + 1]
                if flag.startswith("cond:"):  # (a condition that lasts while you concentrate)
                    cond = flag[5:]
                    fall = S.SPELLS.get(spell, {}).get("fall")
                    if cond == "floating" and fall and m.active and state.encounter:  # (Reverse Gravity: down it
                        from .combat import damage_monster  # comes)
                        from .dice import Dice
                        r = Dice().roll(fall)
                        back_events.append(info(f"{m.name} falls back to the ground · {r.detail()}",
                                                f"{m.name} falls ({spell} ended)"))
                        back_events.extend(damage_monster(state, Dice(), m, {"bludgeoning": r.total}))
                        if m.active and "prone" not in m.conditions:
                            m.conditions.append("prone")
                    if cond == "petrified" and expired:  # (Flesh to Stone held the full minute: stone for good)
                        m.flags[flag] = ["for good", spell]
                        gone_stone.append(m.name)
                        continue
                    if cond in m.conditions:
                        m.conditions.remove(cond)
                    if cond == "petrified" and m.status == "petrified":
                        m.status = "active"
                if flag == "polymorphed" and m.true_form:  # (it takes back its own shape)
                    from .combat import revert_form
                    revert_form(m)
                    back_events.append(info(f"{m.name} takes back its own shape.", f"{m.name} no longer polymorphed"))
                    continue
                if flag == "dominated" and m.ally:
                    from .combat import free_dominated
                    back_events.extend(free_dominated(m))
                    continue
                if flag == "walled" and m.status == "walled off":  # (the wall is gone)
                    m.status = "active"
                    ch.choices.pop(f"wall:{m.id}", None)
                    unwalled.append(m.name)
                    continue
                if flag == "banished" and m.status == "banished":
                    if expired and m.ctype in BANISHED_HOME and spell == "banishment":  # (it lasted the minute:
                        # sent home for good)
                        gone.append(m.name)
                        continue
                    m.status = "active"
                    back.append(m.name)
                    continue
                if m.name not in released:
                    released.append(m.name)
    if spell == ch.shape_spell:
        back_events.extend(end_shape(state))
    if spell in ch.effects:
        ch.effects.remove(spell)
    mate = state.partner
    if mate is not None and mate.choices.pop(f"{spell} from", None):  # (cast on the other of the pair)
        if spell in mate.effects:
            mate.effects.remove(spell)
        if spell == "greater invisibility" and "invisible" in mate.conditions and not mate.hide_invisible:
            mate.conditions.remove("invisible")
            mate.condition_timers.pop("invisible", None)
        back_events.append(info(f"[#bb9af7]{mate.name} loses {titled(spell)}.[/]", f"{mate.name}'s {spell} ends"))
    if spell == "hunter's mark":
        ch.marked = None
    lethargy = []
    if spell == "haste" and state.encounter:  # (a wave of lethargy: Incapacitated until the end of your next turn)
        lethargy = [info("[#e0af68]As Haste ends, a wave of lethargy washes over you: Incapacitated until the end of "
                         "your next turn.[/]", "Haste ends: PC incapacitated until the end of their next turn")]
        lethargy += set_condition(state, "incapacitated", True, rounds=1, hold=False)
    if spell in ("invisibility", "greater invisibility") and "invisible" in ch.conditions and not ch.hide_invisible:
        ch.conditions.remove("invisible")
        ch.condition_timers.pop("invisible", None)
    freed = [info(f"[dim]{', '.join(released)} {'is' if len(released) == 1 else 'are'} free of it.[/dim]",
                  f"{', '.join(released)} freed")] if released else []
    freed += [info(f"[#f7768e]{n} reappears where it vanished![/]", f"{n} returns from Banishment") for n in back]
    if unwalled:
        freed.append(info(f"[#f7768e]Your {spell} is gone: {', '.join(unwalled)} can reach you again![/]",
                          f"{spell} ended: {', '.join(unwalled)} back in the fight"))
    freed += [info(f"[#9ece6a]{n} doesn't come back: the spell has sent it home to its own plane.[/]",
                   f"{n} is banished for good (sent to its home plane)") for n in gone]
    freed += [info(f"[#9ece6a]{n} stays stone for good: only Greater Restoration or the like could undo it.[/]",
                   f"{n} is permanently petrified") for n in gone_stone] + back_events
    freed += lethargy
    from .combat import dismiss_summons
    freed += dismiss_summons(state, spell, why=" as the spell ends")
    if expired:
        return [Event("info", f"[#bb9af7]{titled(spell)} ends: its duration is up.[/]",
                      f"PC's {spell} has expired")] + blast + freed
    return [Event("info", f"[#bb9af7]Your concentration on {titled(spell)} breaks.[/]",
                  f"PC loses concentration on {spell}")] + blast + freed


def _cursed_falls(state: GameState) -> list[Event]:
    """A hero cursed with lycanthropy dropping to 0 HP: the GM's to play out."""
    if "cursed" not in state.character.conditions:
        return []
    into = state.character.condition_timers.get("cursed", {}).get("into", "wererat")
    return [info("", "PC is cursed with lycanthropy and just dropped to 0 HP: by the rules they turn into a "
                     f"{into} with 10 HP instead. Play out what that means for the story")]


def drain_max_hp(state: GameState, amount: int, source: str, lasts: str = "until you finish a long rest") \
        -> list[Event]:
    """Lower the hero's max HP until their next long rest (a wight's Life Drain). At 0 they die."""
    ch = state.character
    if amount <= 0 or ch.death.dead:
        return []
    if ch.concentration == "aura of life":
        return [info("   [dim]Your Aura of Life keeps your max HP from dropping.[/dim]",
                     f"PC's max HP isn't lowered (Aura of Life; {source})")]
    ch.hp_max -= amount
    ch.drained += amount
    ch.hp = min(ch.hp, max(0, ch.hp_max))
    if ch.hp_max <= 0 and state.acting == "partner":  # (a partner is never gone for good: knocked out)
        ch.drained -= 1 - ch.hp_max
        ch.hp_max, ch.hp = 1, 0
        return knock_out_partner(state)
    if ch.hp_max <= 0:
        ch.death.dead = True
        ch.hp = 0
        return [Event("combat", f"[b #f7768e]💀 {source} drains the last of your life. You have died.[/]",
                      f"PC died: {source} drained their max HP to 0")]
    return [Event("combat", f"   💔 Your max HP drops by {amount}, to {ch.hp_max}, {lasts}.",
                  f"PC's max HP is down {amount} to {ch.hp_max} {lasts} ({source})")]


def cure_poison(state: GameState) -> list[Event]:
    """Lesser Restoration or Lay on Hands ends Poisoned, a sickness with it (a death dog's, an otyugh's): the max
    HP it took comes back."""
    ch = state.character
    lost = min(ch.drained, ch.sickness.get("lost", 0)) if ch.sickness else 0
    ch.sickness = {}
    events = set_condition(state, "poisoned", False)
    if lost:
        ch.hp_max += lost
        ch.drained -= lost
        events.append(info(f"[#9ece6a]The sickness is gone: your max HP is back up {lost}, to {ch.hp_max}.[/]",
                           f"PC's sickness is cured: max HP +{lost} to {ch.hp_max}"))
    return events


def end_aid(state: GameState) -> None:
    """Aid wears off: the extra max HP goes (and any HP above the new maximum)."""
    ch = state.character
    ch.hp_max -= ch.aid
    ch.hp = min(ch.hp, ch.hp_max)
    ch.aid = 0
    for c in state.companions:
        c.hp_max -= c.aid
        c.hp = min(c.hp, c.hp_max)
        c.aid = 0


def end_feast(state: GameState) -> None:
    """Heroes' Feast wears off: the extra max HP goes, from the hero and the companions who ate."""
    ch = state.character
    n = int(ch.choices.pop("heroes' feast", 0))
    ch.hp_max -= n
    ch.hp = min(ch.hp, ch.hp_max)
    for c in state.companions:
        m = int(ch.choices.pop(f"heroes' feast:{c.name}", 0))
        c.hp_max -= m
        c.hp = min(c.hp, c.hp_max)
    for k in [k for k in ch.choices if k.startswith("heroes' feast:")]:
        del ch.choices[k]


def _regenerate(state: GameState) -> list[Event]:
    """A Ring of Regeneration (1d6 HP every 10 minutes) or an Ioun Stone of Regeneration (15 an hour), as the
    game clock passes, while the hero has at least 1 HP."""
    ch = state.character
    regen = ch.item_flag("regen")
    if not regen:
        ch.regen_at = -1
        return []
    if ch.regen_at < 0 or ch.regen_at > state.clock:  # (just put on: it counts from now)
        ch.regen_at = state.clock
    (name, (heal, every)), start = regen, ch.regen_at
    ticks = (state.clock - start) // every
    if ticks <= 0:
        return []
    ch.regen_at = start + ticks * every
    if ch.hp < 1 or ch.hp >= ch.hp_max:
        return []
    r = Dice().roll(f"{ticks * int(heal[0])}{heal[1:]}" if "d" in heal else str(ticks * int(heal)))
    return [Event("roll", f"💚 Your {name} mends you as time passes · {r.detail()}")] + heal_player(state, r.total)


def start_spell_timer(state: GameState, minutes: int | None) -> None:
    """Note when a concentration spell just cast runs out."""
    ch, enc = state.character, state.encounter
    if not minutes:
        return
    ch.concentration_until = state.clock + minutes
    ch.concentration_turn = enc.player_turns + minutes * 10 if enc else None


def expire_spells(state: GameState) -> list[Event]:
    """End a concentration spell whose duration is up: by game time outside a fight, by rounds inside one."""
    ch, enc = state.character, state.encounter
    events: list[Event] = []
    for name, until in list(ch.effect_until.items()):  # spells without concentration, like Mage Armor
        if state.clock >= until or name not in ch.effects:
            del ch.effect_until[name]
            if name == "aid":
                end_aid(state)
            if name == "heroes' feast":
                end_feast(state)
            if name in ch.effects:
                ch.effects.remove(name)
                events.append(Event("info", f"[#bb9af7]{titled(name)} ends: its duration is up.[/]",
                                    f"PC's {name} has expired"))
    from .potions import expire_potions
    events += expire_potions(state) + _regenerate(state)
    lapsed = [e for e in ch.summons if e.get("until") is not None and state.clock >= e["until"]]
    if lapsed:  # (Animate Dead, Create Undead: 24 hours, then they stop obeying)
        ch.summons = [e for e in ch.summons if e not in lapsed]
        gone = [e for e in lapsed if e["spell"] in I.ITEMS]  # (a magic item's creatures: back where they came from)
        lapsed = [e for e in lapsed if e not in gone]
        if gone:
            from .combat import vanish_summoned
            events += vanish_summoned(state, gone)
        names = ", ".join(e["name"] for e in lapsed)
    if lapsed:
        events.append(info(f"[#e0af68]{names} stop{'s' if len(lapsed) == 1 else ''} obeying you: the 24 hours "
                           "are up.[/]", f"{names} no longer under the PC's control (24 hours passed): they're free "
                                         "undead now, the GM's to play"))
    if not ch.concentration:
        return events
    if enc and ch.concentration_turn is not None:
        done = enc.player_turns >= ch.concentration_turn
    else:
        done = ch.concentration_until is not None and state.clock >= ch.concentration_until
    return events + (drop_concentration(state, expired=True) if done else [])


def release_grapple(state: GameState) -> list[Event]:
    """End whatever is holding the player (a grapple or a web)."""
    ch = state.character
    held = ch.grappled_by
    if not held:
        return []
    ch.grappled_by = None
    cond = held.get("cond") or ("restrained" if "web" in held else "grappled")
    for c in (cond, held.get("also"), *held.get("more", [])):  # (also: restrained while a crocodile holds you)
        if c in ch.conditions:
            ch.conditions.remove(c)
            ch.condition_timers.pop(c, None)
    what = "the web" if "web" in held else held.get("name", "its grip")
    return [Event("info", f"[#9ece6a]You're free of {what}.[/]", f"PC no longer {cond}")]


def dry_slime(state: GameState) -> bool:
    """Cursed by an aboleth's mucus and out of water: no HP comes back."""
    wet = state.encounter.underwater if state.encounter else state.in_water
    return "slimy" in state.character.conditions and not wet


def max_dice(expr: str) -> str:
    """Every die at its highest: '2d4+2' is '8+2' (Beacon of Hope, a fiend warlock's Fiendish Vigor)."""
    return re.sub(r"(\d+)d(\d+)", lambda g: str(int(g.group(1)) * int(g.group(2))), expr)


def heal_player(state: GameState, amount: int) -> list[Event]:
    ch = state.character
    if ch.death.dead:
        return [error("The dead can't be healed by ordinary means.")]
    blocked = [c for c, t in ch.condition_timers.items() if t.get("no_heal") and c in ch.conditions]
    if dry_slime(state):
        blocked.append("slimy")
    if "rotting" in ch.conditions or blocked:  # (a mummy's rot, a bearded devil's poison, an aboleth's curse)
        why = ("a mummy's rot" if "rotting" in ch.conditions else
               "the aboleth's curse (only underwater)" if "slimy" in blocked else "the poison in you")
        return [info(f"[#f7768e]You can't regain HP: {why} stops it.[/]", f"PC can't regain HP ({why})")]
    if amount > 0 and "wounded" in ch.conditions:  # (healing closes an infernal wound)
        set_condition(state, "wounded", False)
    before = ch.hp
    ch.hp = min(ch.hp_max, ch.hp + max(0, amount))
    events = [Event("info", f"[#9ece6a]💚 You regain {ch.hp - before} HP[/] ({ch.hp}/{ch.hp_max}).",
                    f"PC healed {ch.hp - before}, now {ch.hp}/{ch.hp_max}")]
    if before == 0 and ch.hp > 0:
        ch.death.reset()
        if "unconscious" in ch.conditions:
            ch.conditions.remove("unconscious")
        if not state.encounter:  # out of a fight you just get up
            events.append(Event("info", "[b #9ece6a]You come to![/]", "PC regains consciousness"))
            return events + stand_up(state)
        if "prone" not in ch.conditions:
            ch.conditions.append("prone")  # you wake up on the ground
        events.append(Event("info", "[b #9ece6a]You come to![/] [dim](You're still prone: /stand to get up.)[/dim]",
                            "PC regains consciousness (prone)"))
    return events


def stand_up(state: GameState) -> list[Event]:
    """Outside a fight, getting up costs nothing: a conscious player who's prone stands up."""
    ch = state.character
    if state.encounter or ch.hp <= 0 or "prone" not in ch.conditions or rules.cannot_move(ch.conditions):
        return []
    ch.conditions.remove("prone")
    ch.condition_timers.pop("prone", None)
    return [info("[dim]You get back on your feet.[/dim]", "PC stands up (no longer prone)")]


def gain_temp_hp(state: GameState, amount: int, why: str) -> list[Event]:
    ch = state.character
    if amount <= ch.temp_hp:
        return [info(f"[dim]{why}: {amount} temporary HP (you keep your current {ch.temp_hp}).[/dim]")]
    ch.temp_hp = amount
    return [info(f"[#7dcfff]{why}: {amount} temporary HP.[/]", f"PC has {amount} temp HP")]


def death_save(state: GameState, dice: Dice) -> list[Event]:
    ch = state.character
    d = ch.death
    r, notes = d20_test(state, dice, 0, target=10, save=True, adv=1 if ch.concentration == "beacon of hope" else 0,
                        label=f"Death saving throw: you're at 0 HP and dying (✔ {d.successes}/3  ✘ {d.failures}/3)",
                        stakes="If it stands, you mark a death save failure (a natural 1 marks two). "
                               "Three failures and you die.")
    n = r.natural
    if n == 20:
        events = [Event("roll", f"🎲 [b]Death save[/b] · [b #e0af68]natural 20![/] You surge back to consciousness.",
                        "Death save nat 20: PC back up with 1 HP")]
        return events + heal_player(state, 1)
    closure = ch.item_flag("death_save_10") if r.total <= 9 else None  # (a Periapt of Wound Closure: a 10)
    if closure:
        notes.append(f"your {closure[0]} makes it a 10")
        d.successes += 1
    elif n == 1:
        d.failures += 2
    elif r.total >= 10:
        d.successes += 1
    else:
        d.failures += 1
    tally = f"✔ {d.successes}/3  ✘ {d.failures}/3"
    events = [Event("roll", with_notes(f"🎲 [b]Death save[/b] · {r.detail()} · {tally}", notes),
                    gm_notes(f"Death save {r.total}: {tally}", notes))]
    if d.failures >= 3:
        d.dead = True
        events.append(Event("combat", "[b #f7768e]💀 You have died.[/]", "PC has died"))
    elif d.successes >= 3:
        d.stable = True
        events.append(Event("info", "[#9ece6a]You are stable, unconscious but no longer dying.[/]", "PC is stable at 0 HP"))
    return events


# ── Turn economy ────────────────────────────────────────────────────────────

def cant_act(state: GameState) -> str | None:
    """Why the player can't do anything themselves right now (knocked out, paralyzed...), or None."""
    ch = state.character
    if ch.death.dead:
        return "You are dead."
    if ch.hp <= 0:
        return ("You're unconscious at 0 HP, so you can't do anything yourself. Someone has to heal you, or, if "
                "you're stable, you come round with 1 HP after 1d4 hours.")
    stuck = [c for c in ch.conditions if rules.CONDITIONS.get(c, {}).get("no_actions")]
    if stuck:
        return f"You can't act right now: you're {', '.join(stuck)}."
    if "commanded" in ch.conditions:  # (a Command to grovel: this turn is lost)
        return "You're groveling (Command): this turn is lost. Type /end to move on."
    if "babbling" in ch.conditions:  # (a gibbering mouther's babble)
        return "The gibbering has your mind: this turn is lost. Type /end to move on."
    return None


def spend(state: GameState, cost: str, magic: bool = False) -> str | None:
    """Spend part of the player's turn ('attack', 'action', 'bonus'). Returns an error message or None.

    magic: the action is the Magic action (casting a spell), which Action Surge can't pay for.
    """
    enc = state.encounter
    unable = cant_act(state)
    if unable:
        return unable
    if not enc:
        return None
    if not enc.is_player_turn:
        return "It's not your turn."
    if "numbed" in state.character.conditions:  # (an ice devil's spear)
        if cost == "bonus":
            return "The ice devil's spear has numbed you: no bonus actions until the end of its next turn."
        if enc.moved and not (cost == "attack" and enc.attacks_left > 0):
            return ("The ice devil's spear has numbed you: you can move or take an action this turn, not both, "
                    "and you've moved.")
    slowed = rules.one_action(state.character.conditions)
    if slowed and (enc.bonus_used if cost != "bonus" else enc.action_used):
        return (f"You can take an action or a bonus action this turn, not both, and you've used your "
                f"{'bonus action' if cost != 'bonus' else 'action'}.")
    if cost == "bonus":
        if enc.bonus_used:
            return "You've already used your bonus action this turn."
        enc.bonus_used = True
        return None
    if cost == "attack" and enc.attacks_left > 0:
        enc.attacks_left -= 1
        return None
    if enc.action_used:
        if enc.haste_action and not magic:  # (Haste: one attack only)
            enc.haste_action = False
            if cost == "attack":
                enc.attack_action = True
            enc.attacks_left = 0
            return None
        if enc.extra_actions > 0 and not magic:
            enc.extra_actions -= 1  # Action Surge
        elif enc.extra_actions > 0:
            return "Action Surge gives you an extra action, but not for casting a spell (the Magic action)."
        else:
            return "You've already used your action this turn. Type /end to end your turn."
    enc.action_used = True
    if cost == "attack":
        enc.attack_action = True
        enc.attacks_left = 0 if "sluggish" in state.character.conditions else state.character.attacks_per_action - 1
        # (a Slow spell: only one attack)
    else:
        enc.attacks_left = 0
    return None


# ── Items ───────────────────────────────────────────────────────────────────

def use_item(state: GameState, dice: Dice, name: str, on: str = "") -> list[Event]:
    """Drink a potion (a bonus action) or use another item (the Utilize action). on: what an oil goes on."""
    ch = state.character
    item = ch.find_item(name)
    if name.lower().strip() in ("potion", "a potion", "healing potion"):  # (a healing one, not a Potion of Poison)
        item = next((i for i in ch.inventory if E.potion(i.name) and "potion" in i.name), item)
    if not item:
        return [error(f"You don't have '{name}'.")]
    data = E.potion(item.name)
    unable = cant_act(state)
    if unable:
        return [error(unable)]
    if I.find_potion(item.name):  # (a magic potion or oil: potions.drink)
        from .potions import drink
        return drink(state, dice, item.name, on)
    found = I.find(item.name)
    if found and I.ITEMS[found[0]].get("book"):
        return _read_book(state, item.name, I.ITEMS[found[0]]["book"])
    if state.encounter:
        fast_hands = ch.subclass == "thief" and ch.level >= 3
        err = spend(state, "bonus" if data or fast_hands else "action")
        if err:
            return [error(err)]
    if not data:
        return [Event("info", f"You use the {rules.titled(item.name)}. [dim](The GM will decide what happens.)[/dim]",
                      f"PC uses {item.name}")]
    if not ch.remove_item(item.name):
        return [error(f"You don't have '{name}'.")]
    if item.name == "goodberry" and ch.goodberries:  # eat from the oldest batch first
        ch.goodberries[0][1] -= 1
        if ch.goodberries[0][1] <= 0:
            ch.goodberries.pop(0)
    r = dice.roll(max_dice(data["heal"]) if ch.concentration == "beacon of hope" else data["heal"])
    how = " [dim](bonus action)[/dim]" if state.encounter else ""
    verb = "eats" if data.get("eat") else "drinks"
    return [Event("roll", f"🧪 [b]{titled(item.name)}[/b]{how} · {r.detail()}", f"PC {verb} {item.name}")] + \
        heal_player(state, r.total)


def _read_book(state: GameState, name: str, ability: str) -> list[Event]:
    """Study a Manual or Tome: 48 hours over a few days, then +2 to an ability for good (up to 30), and the book's
    magic is gone (for a century)."""
    ch = state.character
    if state.encounter:
        return [error(f"The {name} takes 48 hours of study over several days: not in the middle of a fight.")]
    before = ch.score(ability)
    if ch.abilities[ability] + ch.book_bonus(ability) >= 30:
        return [error(f"Your {rules.ABILITY_NAMES[ability]} is already 30, as high as it can go.")]
    ch.choices[f"book {ability}"] = ch.book_bonus(ability) + 2
    ch.remove_item(name)
    ch.add_item(f"{name} (spent)", 1, "Its magic is gone, for a century.")
    state.advance(48 * 60)
    change = ch.refresh_item_hp() if ability == "CON" else 0
    hp = f" Max HP {ch.hp_max} (+{change})." if change > 0 else ""
    return [info(f"📖 You spend 48 hours over the next days studying the {titled(name)} and practising what it "
                 f"teaches. Your {rules.ABILITY_NAMES[ability]} rises from {before} to [b]{ch.score(ability)}[/b] "
                 f"for good.{hp} The book's magic fades.",
                 f"PC studied the {name} (48 hours passed): {ability} {before} -> {ch.score(ability)} permanently")]


ATTUNE_MAX = 3


def attune(state: GameState, name: str, end: bool = False, lifted: bool = False) -> list[Event]:
    """Attune to a magic item (an hour spent with it, as in a short rest: not in a fight), or end it (end)."""
    ch = state.character
    item = next((i for i in ch.inventory if i.name in ch.attuned and name.lower() in i.name), None) if end else None
    item = item or ch.find_item(name)
    if not item:
        return [error(f"You don't have '{name}'.")]
    found = I.find(item.name)
    data = I.ITEMS[found[0]] if found else {}
    if end:
        if item.name not in ch.attuned:
            return [error(f"You aren't attuned to the {item.name}.")]
        if (data.get("curse") or (data.get("curse_worn") and item.name == ch.armor)) and not lifted:
            return [error(f"The {titled(item.name)} is cursed: you can't bring yourself to let it go. Only Remove "
                          "Curse cast on you lets you end the attunement (the GM will do it).")]
        if ch.choices.get(f"orb: {item.name}") == "charmed" and not lifted:  # (a Dragon Orb that won)
            return [error(f"The {titled(item.name)} won't let you go: you're charmed by it, and can't even want to.")]
        ch.attuned.remove(item.name)
        change = ch.refresh_item_hp()
        hp = f" Max HP {ch.hp_max} ({change:+})." if change else ""
        return [info(f"You end your attunement to the {titled(item.name)} ({len(ch.attuned)}/{ATTUNE_MAX} "
                     f"attuned).{hp}", f"PC ends attunement to {item.name}")]
    if not data.get("attune"):
        return [error(f"The {item.name} needs no attuning: it works while you carry it"
                      + (" (armor: while you wear it)." if data.get("armor") else ".") if found else
                      f"The {item.name} isn't a magic item that needs attuning.")]
    if item.name in ch.attuned:
        return [error(f"You're already attuned to the {item.name}.")]
    if state.encounter:
        return [error("Attuning takes an hour with the item, as in a short rest: not in the middle of a fight.")]
    dwarvish = found[0] == "dwarven thrower" and any(d.get("dwarvenkind") for _, d, _ in ch.magic_items())
    if not I.may_attune(found[0], ch.cls, bool(ch.spell_ability), ch.species) and not dwarvish:
        return [error(f"Only a {I.attuners(found[0])} can attune to the {item.name}.")]
    if len(ch.attuned) >= ATTUNE_MAX:
        return [error(f"You can be attuned to at most {ATTUNE_MAX} magic items, and you are: "
                      f"{', '.join(titled(n) for n in ch.attuned)}. /unattune one of them first.")]
    ch.attuned.append(item.name)
    state.advance(60)
    change = ch.refresh_item_hp()
    hp = f" Max HP {ch.hp_max} (+{change})." if change > 0 else ""
    return [info(f"🔗 You spend an hour with the {titled(item.name)} and attune to it ({len(ch.attuned)}/"
                 f"{ATTUNE_MAX}): {I.describe(item.name).split(' Needs attuning')[0]}{hp}",
                 f"PC attunes to {item.name} (an hour passes)")]


SLOTS = {"armor": "armor", "armour": "armor", "shield": "shield", "weapon": "weapon"}


def equip(state: GameState, name: str, unequip: bool = False) -> list[Event]:
    """Wear armor, strap on a shield or ready a weapon (or take it off with unequip)."""
    ch = state.character
    before = ch.ac
    slot = SLOTS.get(name.lower().strip()) if unequip else None
    item = None
    if slot:
        kind = slot
    else:
        item = ch.find_item(name)
        if not item:
            return [error(f"You don't have '{name}'.")]
        kind = E.kind_of(item.name)
    if kind not in ("armor", "shield", "weapon"):
        return [error(f"You can't equip {item.name}.")]
    if cant_act(state):
        return [error(cant_act(state))]
    if kind == "armor" and state.encounter:
        return [error("Putting on or taking off armor takes at least a minute, so it can't be done mid-fight.")]
    if kind == "shield" and state.encounter:
        fast_hands = ch.subclass == "thief" and ch.level >= 3
        err = spend(state, "bonus" if fast_hands else "action")  # the Utilize action
        if err:
            return [error(err)]
    target = None if unequip else item.name
    demon = ch.cursed_by("curse_worn")
    if kind == "armor" and demon and target != demon:
        return [error(f"The {titled(demon)} is cursed: it won't come off. Only Remove Curse can free you (the GM "
                      "will cast it and end the attunement).")]
    ended = []
    if kind == "armor":
        ch.armor = target
        if target and "mage armor" in ch.effects:  # Mage Armor ends when you put armor on
            ch.effects.remove("mage armor")
            ch.effect_until.pop("mage armor", None)
            ended.append(info("[dim]Your Mage Armor fades as you put real armor on.[/dim]", "PC's mage armor ends"))
    elif kind == "shield":
        ch.shield = not unequip
        if ch.shield_in_hand and ch.weapon and "two-handed" in (E.weapon(ch.weapon) or {}).get("props", []):
            stowed = ch.weapon  # a shield takes a hand: a two-handed weapon goes on your back
            one_hand = [w for w in ch.weapons() if "two-handed" not in E.weapon(w)["props"]]
            ch.weapon = one_hand[0] if one_hand else None
            ended.append(info(f"[dim]Your {stowed} needs both hands, so you sling it on your back"
                              + (f" and ready your {ch.weapon}" if ch.weapon else "") + ".[/dim]",
                              f"PC stows the two-handed {stowed}" + (f", readies {ch.weapon}" if ch.weapon else "")))
    else:
        ch.weapon = target
        if target and ch.shield_in_hand and "two-handed" in (E.weapon(target) or {}).get("props", []):
            ended.append(info(f"[#e0af68]⚠ Your {target} needs both hands: you can't attack with it while you hold "
                              "a shield (/unequip shield).[/]", f"PC readies two-handed {target} but has a shield"))
    if ch.choices.get("ablaze") and ch.choices["ablaze"] != ch.weapon:  # (a Flame Tongue put away goes out)
        ch.choices.pop("ablaze")
    what = item.name if item else kind
    verb = "Took off" if unequip and kind != "weapon" else ("Put away" if unequip else
                                                             ("Readied" if kind == "weapon" else "Equipped"))
    ac = f" AC is now {ch.ac}" + (f" (was {before})" if ch.ac != before else "") + "." if kind != "weapon" else ""
    events = [info(f"{verb} {what}.{ac}", f"PC {verb.lower()} {what}" + (f", AC {before}→{ch.ac}" if ch.ac != before else ""))]
    events += ended
    warning = ch.armor_warning() if kind in ("armor", "shield") and not unequip else None
    if warning:
        events.append(info(f"[#e0af68]⚠ Careful: {warning}.[/]", f"Armor warning: {warning}"))
    return events


# ── Rest & advancement ──────────────────────────────────────────────────────

def end_hiding(state: GameState) -> bool:
    """Stop being hidden, and drop the Invisible condition that hiding gave. True if you were hidden."""
    ch = state.character
    was = "hidden" in ch.effects or ch.hide_invisible
    if "hidden" in ch.effects:
        ch.effects.remove("hidden")
    if ch.hide_invisible and "invisible" in ch.conditions:
        ch.conditions.remove("invisible")
        ch.condition_timers.pop("invisible", None)
    ch.hide_invisible = False
    return was


def rest_problem(state: GameState) -> str | None:
    """Why the player can't settle down to rest right now, or None."""
    ch = state.character
    if state.encounter:
        return "You can't rest during combat!"
    if state.pending_roll:
        p = state.pending_roll
        return f"Deal with what's happening first: the GM asked for a {titled(p['stat'])} {p['kind']} (/{p['kind']})."
    held = [c for c in ("grappled", "restrained") if c in ch.conditions]
    if held:
        return f"You can't rest while you're {' and '.join(held)}. Get free first."
    return None


def _companions_short_rest(state: GameState) -> list[str]:
    """An hour's rest for the companions: Bardic Inspiration fades, and a downed one comes round."""
    regained = []
    for comp in state.companions:
        comp.inspired = 0  # (Bardic Inspiration lasts an hour)
        if comp.down:  # an hour's rest brings a downed companion round
            comp.hp = 1
            regained.append(f"{comp.name} comes round with 1 HP")
    return regained


def _companions_long_rest(state: GameState) -> list[str]:
    """A long rest for the companions: full HP, prayers and inspiration back."""
    for comp in state.companions:
        comp.hp = comp.hp_max
        comp.prayed = False
        comp.inspired = 0
    state.former_companions.clear()  # wherever they are, they've rested too
    return ["your companions are rested too"] if state.companions else []


def _with_partner(state: GameState, rest, what: str) -> list[Event]:
    """A rest for the hero, then the same rest for their partner over the same hours (the clock moves once). A
    knocked-out partner comes round first."""
    before = (state.day, state.minutes, state.last_long_rest)
    with state.acting_as("hero"):
        events = rest()
    if not state.the_partner or any(e.kind == "error" for e in events):
        return events
    after = (state.day, state.minutes, state.last_long_rest)
    state.day, state.minutes, state.last_long_rest = before
    events += wake_partner(state)
    with state.acting_as("partner"):
        theirs = rest()
        name = state.character.name
    state.day, state.minutes, state.last_long_rest = after
    if any(e.kind == "error" for e in theirs):
        return events
    return events + [info(f"🤝 {escape(name)} rests too: {what}.", f"{name} (the partner) rests too")] + theirs[1:]


def short_rest(state: GameState, dice: Dice, spend_dice: int = 1) -> list[Event]:
    return _with_partner(state, lambda: _short_rest(state, dice, spend_dice), "an hour's break")


def _short_rest(state: GameState, dice: Dice, spend_dice: int = 1) -> list[Event]:
    ch = state.character
    if rest_problem(state):
        return [error(rest_problem(state))]
    if ch.hp <= 0:
        return [error("You need at least 1 HP to start a rest.")]
    spend_dice = max(0, min(spend_dice, ch.hit_dice))
    events = [Event("info", "⛺ [b]Short rest[/b] (1 hour)", f"PC takes a short rest, spends {spend_dice} hit dice")]
    end_hiding(state)  # an hour of rest: you're not crouched in the shadows any more
    state.advance(60)
    events += expire_conditions(state)
    curse = next((c for c in ("forsaken", "restless") if c in ch.conditions), "")  # (a rakshasa's, an incubus's)
    if curse:
        rested = _companions_short_rest(state)  # (the curse is the hero's alone)
        who = "rakshasa" if curse == "forsaken" else "incubus"
        return events + [info(f"   You rest, but the {who}'s curse gives you no ease: nothing comes back.",
                              f"PC is cursed ({curse}): the short rest restores nothing for them")] \
            + ([info(f"[dim]Regained: {', '.join(rested)}.[/dim]")] if rested else [])
    for _ in range(spend_dice):
        if ch.hp >= ch.hp_max:
            break
        r = dice.roll(f"{ch.hit_die if 'vitality' in ch.potions else '1d' + str(ch.hit_die)}"
                      f"{signed(ch.mod('CON'))}")  # (a Potion of Vitality: each die heals its most)
        ch.hit_dice -= 1
        double = ch.item_flag("double_hit_dice")  # (a Periapt of Wound Closure)
        events.append(Event("roll", f"🎲 Hit die · {r.detail()}" + (f" ×2 [dim]({double[0]})[/dim]" if double
                                                                    else "")))
        events += heal_player(state, max(1, r.total) * (2 if double else 1))
    regained = _refresh(ch, short=True) + _companions_short_rest(state)
    for pool in [k for k in ch.charges if k.endswith(": deflect")]:  # (a Quarterstaff of the Acrobat's twirl)
        del ch.charges[pool]
    if ch.cls == "wizard":
        events += _arcane_recovery(ch)
    if ch.cls == "warlock" and any(ch.slots_used):  # Pact Magic: every slot back on a short rest
        ch.slots_used = [0] * 9
        regained.append("your Pact Magic spell slots")
    if ch.subclass == "land" and ch.level >= 6:
        events += _arcane_recovery(ch, "natural recovery", "🌿 Natural Recovery")
    back = min(ch.level // 2, ch.used.get("sorcery points", 0))
    if back and ch.uses_left("sorcerous restoration"):  # Sorcerer level 5: once a day
        ch.spend_use("sorcerous restoration")
        ch.used["sorcery points"] -= back
        regained.append(f"{back} sorcery points (Sorcerous Restoration)")
    if ch.cls == "ranger" and ch.level >= 10 and ch.exhaustion:
        ch.exhaustion -= 1  # Tireless
        regained.append("one exhaustion level (Tireless)")
    if regained:
        events.append(info(f"[dim]Regained: {', '.join(regained)}.[/dim]"))
    if spend_dice == 0 or ch.hit_dice == 0:
        events.append(info(f"[dim]Hit dice left: {ch.hit_dice}/{ch.level}[/dim]"))
    return events


def _arcane_recovery(ch, name: str = "arcane recovery", title: str = "📖 Arcane Recovery") -> list[Event]:
    """Wizard (and a Circle of the Land druid's Natural Recovery): once per long rest, a short rest recovers slots
    totalling up to half your level (none above 5). The player picks which slots, or saves it for later."""
    budget = (ch.level + 1) // 2
    options = _recovery_options(ch, budget)
    if not options or not ch.uses_left(name):
        return []
    spent = ", ".join(f"{n} level {lvl}" for lvl, n in enumerate(ch.slots_used[:5], 1) if n)
    labels = [" + ".join(f"a level {lvl} slot" for lvl in combo) for combo in options]
    feature = title.split(" ", 1)[1]
    pick = choose(title,
                  f"Once a day, a short rest lets you recover spent spell slots worth up to {budget} level"
                  f"{'s' if budget > 1 else ''} in total. You've spent: {spent}.\n"
                  "Use it now, or save it for a later short rest today?",
                  labels + ["Save it for later"], default=0)
    if pick >= len(options):
        return [info(f"[dim]{title.split(' ')[0]} You save {feature} for a later short rest.[/dim]")]
    ch.spend_use(name)
    for lvl in options[pick]:
        ch.slots_used[lvl - 1] -= 1
    return [info(f"{title}: you regain {labels[pick]}.", f"PC used {feature}")]


def _recovery_options(ch, budget: int) -> list[tuple[int, ...]]:
    """Sets of spent slots Arcane Recovery could bring back, best first: as many levels as possible."""
    spent = [lvl for lvl in range(1, 6) for _ in range(ch.slots_used[lvl - 1]) if lvl <= budget]
    combos: set[tuple[int, ...]] = set()
    for mask in range(1, 2 ** len(spent)):
        combo = tuple(sorted((spent[i] for i in range(len(spent)) if mask >> i & 1), reverse=True))
        if sum(combo) > budget:
            continue
        left = list(spent)
        for lvl in combo:
            left.remove(lvl)
        if all(lvl > budget - sum(combo) for lvl in left):  # nothing else fits: no point taking less
            combos.add(combo)
    return sorted(combos, key=lambda c: (-sum(c), -c[0]))[:4]


def _refresh(ch, short: bool) -> list[str]:
    """Recharge class and species resources. Returns what came back."""
    back = []
    for name, (_, recharge) in C.RESOURCES.items():
        spent = ch.used.get(name, 0)
        if not spent:
            continue
        if not short or recharge == "short":
            ch.used[name] = 0
        elif recharge == "short1":
            ch.used[name] = spent - 1
        else:
            continue
        back.append(name)
    for name in ("wholeness of body", "dark one's own luck"):
        if ch.used.get(name) and not short:
            ch.used[name] = 0
            back.append(name)
    if ch.used.get("bardic inspiration") and (not short or ch.level >= 5):  # (Font of Inspiration: short rests too)
        ch.used["bardic inspiration"] = 0
        back.append("bardic inspiration")
    if ch.choices.pop("hat of many spells used", None):  # (its Unknown Spell: once a short or long rest)
        back.append("hat of many spells")
    for name in ("adrenaline rush",):
        if ch.used.get(name):
            ch.used[name] = 0
            back.append(name)
    if not short:
        for name in ["relentless endurance", "breath weapon", "giant ancestry", "large form", "magic initiate"] + \
                [n for n in ch.used if n.endswith(" (free)")]:
            if ch.used.get(name):
                ch.used[name] = 0
                back.append(name)
    return back


def come_round(state: GameState, dice: Dice) -> list[Event]:
    """2024: a stable creature at 0 HP regains 1 HP after 1d4 hours. The app rolls how long it takes. Someone
    still dying (they dropped outside a fight, a trap say) makes their death saves first, until they're stable,
    back up from a natural 20, or dead."""
    ch = state.character
    if state.encounter:
        return [error("Not during a fight.")]
    if ch.death.dead:
        return [error("The player is dead.")]
    if ch.hp > 0:
        return [error("The player isn't unconscious at 0 HP.")]
    events = []
    if not ch.death.stable:
        events.append(info("[#f7768e]No one tends to you, so you make your death saves.[/]",
                           "PC wasn't stable: rolling their death saves"))
        while not (ch.death.stable or ch.death.dead or ch.hp > 0):
            events += death_save(state, dice)  # (6 seconds each: too short to move the clock)
        if ch.death.dead or ch.hp > 0:
            return events
    if dry_slime(state):  # (an aboleth's curse: no HP back out of water)
        return events + [info("[#f7768e]You're stable, but the aboleth's curse keeps you from regaining even 1 HP "
                              "out of water. Get into water (the GM's set_scene, in_water), or have the curse "
                              "lifted (Remove Curse).[/]",
                              "PC is stable at 0 HP but can't come round out of water: an aboleth's curse. "
                              "Water or Remove Curse")]
    if "rotting" in ch.conditions:  # (a mummy's rot: not even 1 HP comes back)
        return events + [info("[#f7768e]You're stable, but the mummy's rot keeps you from regaining even 1 HP. "
                              "Only Remove Curse (then healing) can bring you round.[/]",
                              "PC is stable at 0 HP but can't come round: a mummy's rot stops all healing. "
                              "Remove Curse lifts it")]
    r = dice.roll("1d4")
    state.advance(r.total * 60)
    ch.hp = 1
    ch.death.reset()
    if "unconscious" in ch.conditions:
        ch.conditions.remove("unconscious")
    events += [Event("roll", f"🎲 Out cold · {r.detail()} hours", f"PC unconscious for {r.total} hours"),
               info(f"[#9ece6a]You come round with 1 HP[/] after {r.total} hour{'s' if r.total > 1 else ''}. "
                    f"[dim]{state.time_str}.[/dim]", f"PC wakes with 1 HP, {state.time_str}")]
    return events + expire_conditions(state) + stand_up(state)


LONG_REST_GAP = 16 * 60  # 2024: after a long rest ends, wait at least 16 hours before the next one


def long_rest(state: GameState, dice: Dice | None = None) -> list[Event]:
    return _with_partner(state, lambda: _long_rest(state, dice), "HP, all hit dice and spell slots restored")


def _long_rest(state: GameState, dice: Dice | None = None) -> list[Event]:
    ch = state.character
    if rest_problem(state):
        return [error(rest_problem(state))]
    if ch.death.dead:
        return [error("You are dead.")]
    if ch.hp <= 0:
        return [error("You need at least 1 HP to start a rest. Someone has to heal you, or, if you're stable, "
                      "you come round with 1 HP after 1d4 hours.")]
    if state.last_long_rest is not None and state.clock - state.last_long_rest < LONG_REST_GAP:
        wait = LONG_REST_GAP - (state.clock - state.last_long_rest)
        h, m = divmod(wait, 60)
        return [error(f"You can't take another long rest yet: you need 16 hours after the last one ends "
                      f"(another {h}h {m:02d}m). A short rest still works.")]
    curse = next((c for c in ("forsaken", "withered") if c in ch.conditions), "")
    if curse:  # (a rakshasa's curse, a mummy lord's: the hours pass, and nothing comes back)
        end_hiding(state)
        state.advance(8 * 60)
        state.last_long_rest = state.clock
        rested = _companions_long_rest(state)  # (the curse is the hero's alone)
        who = "rakshasa" if curse == "forsaken" else "mummy lord"
        events = [Event("info", f"🌙 [b]Long rest[/b] (8 hours), but the {who}'s curse gives you no benefit: no "
                                "HP, hit dice or spell slots come back. Remove Curse ends it."
                                + (" Your companions are rested, though." if rested else ""),
                        f"PC takes a long rest but is cursed ({curse}): nothing restored for them"
                        + ("; companions rested" if rested else ""))]
        if "rotting" in ch.conditions:  # (and the rot eats on)
            with players(None):  # (the curse's or the sickness's roll, not the player's)
                r = (dice or Dice()).roll("3d6")
            events += drain_max_hp(state, r.total, "The mummy's rot", "until the curse is lifted and you rest")
        return events + expire_conditions(state)
    for c, t in list(ch.condition_timers.items()):  # (Contact Other Plane's madness lasts until a long rest)
        if t.get("long_rest") and c in ch.conditions:
            ch.conditions.remove(c)
            del ch.condition_timers[c]
    sick, sick_events = ch.sickness, []
    if sick:  # (a death dog's disease: a save each day to shake it off)
        sick_events, ok = saving_throw(state, dice or Dice(), sick["save"], sick["dc"],
                                       why="to shake off the sickness", stakes="If it fails, you stay sick, "
                                                                               "and your max HP doesn't come back.")
        if ok:
            ch.sickness = {}
            sick_events += set_condition(state, "poisoned", False)
            sick = None
        elif sick.get("drain"):  # (an otyugh's bite: worse each day)
            with players(None):  # (the curse's or the sickness's roll, not the player's)
                r = (dice or Dice()).roll(sick["drain"])
            sick_events += drain_max_hp(state, r.total, "The sickness", "for as long as you're sick")
            sick["lost"] = sick.get("lost", 0) + r.total
    rot = "rotting" in ch.conditions  # (a mummy's curse: no healing, no max HP back, and less each day)
    if not rot:  # (max HP lost to a Life Drain comes back; what a sickness took waits until it's cured)
        back = ch.drained - min(ch.drained, (sick or {}).get("lost", 0))
        ch.hp_max += back
        ch.drained -= back
    if rot:
        with players(None):  # (the curse's or the sickness's roll, not the player's)
            r = (dice or Dice()).roll("3d6")
        sick_events += drain_max_hp(state, r.total, "The mummy's rot", "until the curse is lifted and you rest")
    elif dry_slime(state):  # (an aboleth's curse: the rest does nothing for your HP out of water)
        sick_events.append(info("[#f7768e]The aboleth's curse: you regain no HP from the rest, out of water.[/]",
                                "Long rest: no HP back (an aboleth's curse, out of water)"))
    else:
        ch.hp = ch.hp_max
    ch.temp_hp = 0
    if ch.str_lost:  # (a shadow's drain wears off)
        ch.abilities["STR"] += ch.str_lost
        ch.str_lost = 0
    ch.hit_dice = ch.level  # 2024: all spent Hit Point Dice come back
    ch.slots_used = [0] * 9
    ch.made_slots = [0] * 9  # (Font of Magic's slots fade)
    drop_concentration(state)
    if ch.aid:
        end_aid(state)
    end_hiding(state)
    ch.effects.clear()
    ch.effect_until.clear()
    from . import spellbook  # (imported here: it imports this module)
    ch.spell_swaps = (spellbook.allowance(ch)[1] if ch.cls in ("cleric", "druid")
                      else 1 if ch.cls in ("ranger", "paladin")
                      else ch.spell_swaps if ch.cls in spellbook.SWAP_ON_LEVEL else 0)
    ch.death.reset()
    for c in ("unconscious",):
        if c in ch.conditions:
            ch.conditions.remove(c)
    notes = ["HP, all hit dice and spell slots restored"]
    if ch.exhaustion:
        ch.exhaustion -= 1
        notes.append(f"exhaustion down to {ch.exhaustion}")
        if not ch.exhaustion and "exhaustion" in ch.conditions:
            ch.conditions.remove("exhaustion")
    _refresh(ch, short=False)
    ch.prayed = False
    ch.choices.pop("boots of speed used", None)  # (Boots of Speed: their 10 minutes come back)
    if ch.choices.get("sun"):  # (a Mysterious Deck's Sun: 10 temporary HP each dawn)
        ch.temp_hp = max(ch.temp_hp, 10)
    from .combat import regain_charges
    notes += regain_charges(ch, dice or Dice())  # (each dawn: wands, staffs and the like)
    notes += _companions_long_rest(state)
    if ch.spell_swaps:
        notes.append("you can change your prepared spells now (/swap old for new), before you move on")
    if ch.subclass == "land":
        ch.land_free = True
        notes.append(f"your land is still {ch.land} (/land to choose another: arid, polar, temperate or tropical)")
    if ch.species_data.get("heroic_inspiration") and not ch.heroic_inspiration:
        ch.heroic_inspiration = True
        notes.append("Heroic Inspiration (Resourceful)")
    state.advance(8 * 60)
    state.last_long_rest = state.clock
    expired = expire_conditions(state)
    if sick:
        notes.append(f"but you're still sick: your max HP stays {ch.hp_max}")
    if rot:
        notes.append("but the mummy's rot keeps your HP from coming back")
    return [Event("info", f"🌙 [b]Long rest[/b]: {', '.join(notes)}.", "PC takes a long rest (8h), fully restored")] \
        + sick_events + expired


def gain_xp(state: GameState, amount: int, reason: str = "") -> list[Event]:
    """XP for the hero, and the same for their partner, who levels up with them."""
    with state.acting_as("hero"):
        ch = state.character
        ch.xp += max(0, amount)
        why = f" ({reason})" if reason else ""
        events = [Event("info", f"[#9ece6a]✨ +{amount} XP{why}[/]", None)]
        while ch.level < 20 and rules.level_for_xp(ch.xp) > ch.level:
            events += level_up(state)
    if state.the_partner:
        with state.acting_as("partner"):  # (their level-up choices are theirs: the popups are asked as them)
            partner = state.character
            partner.xp += max(0, amount)
            if partner.level < 20 and rules.level_for_xp(partner.xp) > partner.level:
                events.append(info(f"🤝 [b]{escape(partner.name)}[/b] grows with you: the choices next are "
                                   f"{escape(partner.name)}'s.", f"{partner.name} (the partner) levels up too"))
            while partner.level < 20 and rules.level_for_xp(partner.xp) > partner.level:
                events += level_up(state)
    return events


def level_up(state: GameState) -> list[Event]:
    """2024 levelling: fixed HP per level, then the class features for the new level."""
    ch = state.character
    data = C.CLASSES[ch.cls]
    ch.level += 1
    notes = []
    if ch.level in C.asi_levels(ch.cls):  # Ability Score Improvement, or a feat: the player picks (main +2 by default)
        con_before = rules.modifier(ch.abilities["CON"])  # (your own: an Amulet of Health's comes below)
        feat, raised = _asi_or_feat(ch, data["primary"])
        if feat:
            ch.feats.append(feat)
            notes.append(f"feat: {titled(feat)}")
            if feat == "tough":  # +2 HP for each earlier level (this level's comes below)
                ch.hp_max += 2 * (ch.level - 1)
                ch.hp += 2 * (ch.level - 1)
            if feat == "resilient":
                ch.save_profs += [ab for ab in raised if ab not in ch.save_profs]
            if feat == "skilled":  # (three skills, or the hacking kit in a world with hacking)
                notes += _skilled_picks(state)
        for ab, n in raised.items():
            before = ch.abilities[ab]
            ch.abilities[ab] = min(20, before + n)
            notes.append(f"{ab} {before}→{ch.abilities[ab]}")
        con_after = rules.modifier(ch.abilities["CON"])
        if con_after > con_before:  # a higher CON modifier adds 1 HP for every earlier level too
            back = (con_after - con_before) * (ch.level - 1)
            ch.hp_max += back
            ch.hp += back
            notes.append(f"+{back} HP from your higher CON")
    gain = max(1, data["hp_per_level"] + rules.modifier(ch.abilities["CON"]) + ch.species_data.get("hp_per_level", 0)
               + (2 if ch.has_feat("tough") else 0))
    if ch.cls == "sorcerer" and ch.level >= 3:  # Draconic Resilience: 3 at level 3, then 1 a level
        gain += 3 if ch.level == 3 else 1
    ch.hp_max += gain
    ch.hp += gain
    ch.hit_dice += 1
    ch.refresh_item_hp()  # (an Amulet of Health: its Constitution counts for the new level too)
    notes.insert(0, f"+{gain} max HP")
    if ch.level == 3 and data.get("subclass"):
        ch.subclass = data["subclass"]
    style = data.get("fighting_style")
    if style and ch.level == data.get("fighting_style_level", 1) and style not in ch.feats:
        ch.feats.append(style)
    want = C.mastery_count(ch.cls, ch.level)
    while len(ch.masteries) < want:
        extra = next((E.weapon(w)["base"] for w in ch.weapons() if E.weapon(w)["base"] not in ch.masteries), None)
        if not extra:
            break
        ch.masteries.append(extra)
    if ch.level == 3 and data.get("primal_knowledge"):  # Barbarian: one more skill
        extra = next((s for s in data["primal_knowledge"] if s not in ch.skill_profs), None)
        if extra:
            ch.skill_profs.append(extra)
            notes.append(f"Primal Knowledge: you're now proficient in {titled(extra)}")
    if ch.level == 3 and data.get("lore_skills"):  # College of Lore: Bonus Proficiencies
        extra = [s for s in data["lore_skills"] if s not in ch.skill_profs][:3]
        ch.skill_profs += extra
        notes.append(f"Bonus Proficiencies: you're now proficient in {', '.join(titled(s) for s in extra)}")
    if ch.cls == "rogue" and ch.level == 6 or ch.cls in ("ranger", "bard") and ch.level in (2, 9):
        wanted = [s for s in data.get("expertise", []) if s in ch.skill_profs and s not in ch.expertise]
        rest = [s for s in ch.skill_profs if s not in ch.expertise and s not in wanted]
        for skill in (wanted + rest)[: 1 if ch.level == 2 and ch.cls == "ranger" else 2]:
            ch.expertise.append(skill)
            if ch.cls == "bard":
                notes.append(f"Expertise: {titled(skill)}")
    notes += C.features_at(ch.cls, ch.level)
    while len(ch.metamagic) < ch.metamagic_count:
        ch.metamagic.append(_pick_metamagic(ch))
        notes.append(f"Metamagic: {titled(ch.metamagic[-1])}")
    while len(ch.invocations) < ch.invocation_count:
        pick = _pick_invocation(ch)
        if not pick:
            break
        ch.invocations.append(pick)
        notes.append(f"Eldritch Invocation: {titled(pick)}")
    if ch.cls in ("sorcerer", "bard", "warlock"):
        ch.spell_swaps = 1  # (they change one spell when they gain a level, not after each long rest)
        notes.append("you can swap one spell for another (/swap old for new)")
    if C.spell_slots(ch.cls, ch.level) != C.spell_slots(ch.cls, ch.level - 1):
        notes.append("new spell slots")
    if ch.level in (5, 9, 13, 17):
        notes.append(f"proficiency now +{ch.prof}")
    seen = set()
    notes = [n for n in notes if not (n in seen or seen.add(n)) and n != "Ability Score Improvement"]
    from . import spellbook  # (imported here: it imports this module)
    gifts = spellbook.add_species_spells(ch)
    if gifts:
        notes.append(f"new {titled(ch.lineage or ch.species)} spell: {', '.join(titled(g) for g in gifts)}")
    return [Event("levelup", f"[b #e0af68]⬆ LEVEL UP! You are now level {ch.level}[/] · {', '.join(notes)}",
                  f"PC reached level {ch.level}: {', '.join(notes)}")] + \
        (spellbook.learn(state) if ch.cls in S.CLASS_SPELLS else [])


def _pick_invocation(ch) -> str | None:
    """A new Eldritch Invocation: the player chooses (the first open one when nobody can be asked)."""
    options = [i for i, (need, _) in C.INVOCATIONS.items() if need <= ch.level and i not in ch.invocations]
    if not options:
        return None
    pick = choose("👁 Eldritch Invocation", "You learn a new Eldritch Invocation. Which one?",
                  [f"{titled(i)}: {C.INVOCATIONS[i][1]}" for i in options], default=0)
    return options[pick if pick is not None and 0 <= pick < len(options) else 0]


def _pick_metamagic(ch) -> str:
    """Sorcerer: choose a new Metamagic option (the first not yet known, with no popup)."""
    left = [m for m in C.METAMAGIC if m not in ch.metamagic]
    i = choose("🔮 Metamagic", "Pick a way to bend your spells. Each costs sorcery points when you use it:\n" + "\n".join(
        f"• {titled(m)} ({C.METAMAGIC[m][0]} point{'s' if C.METAMAGIC[m][0] > 1 else ''}): {C.METAMAGIC[m][1]}"
        for m in left), [titled(m) for m in left], default=0)
    return left[i]


def _skilled_picks(state: GameState) -> list[str]:
    """Skilled, taken at a level-up: three skills or tools (the hacking kit, in a world with hacking)."""
    from . import hacking
    ch = state.character
    picked = []
    for n in range(3):
        options = ([hacking.KIT] if hacking.on(state) and not hacking.trained(state, ch) else []) + [
            s for s in rules.SKILLS if s not in ch.trained_skills]
        if not options:
            break
        kit = f", or with the {titled(hacking.KIT)} (for hacking)" if hacking.KIT in options else ""
        i = choose(f"⬆ Skilled: pick {3 - n} more", f"Each pick trains you in a skill{kit}.",
                   [titled(o) for o in options], default=0)
        pick = options[i if 0 <= i < len(options) else 0]
        (ch.tools if pick == hacking.KIT else ch.skill_profs).append(pick)
        picked.append(titled(pick))
    return [f"trained in {', '.join(picked)}"] if picked else []


def eligible_feats(ch) -> list[str]:
    """Feats this hero could take instead of an Ability Score Improvement. Skilled can be taken again (while
    there's a skill left to learn); in a world with hacking it's how a hero learns the hacking kit."""
    out = ["skilled"] if any(s not in ch.trained_skills for s in rules.SKILLS) else []
    for f in O.ASI_FEATS:
        need = O.FEATS[f].get("needs")
        if f in ch.feats or (need == "spellcasting" and not ch.spell_ability) or \
                (isinstance(need, dict) and any(ch.abilities[ab] < n for ab, n in need.items())):
            continue
        out.append(f)
    return out


def _asi_or_feat(ch, main: str) -> tuple[str | None, dict[str, int]]:
    """Ask whether to raise ability scores or take a feat. Returns (feat or None, ability increases)."""
    while True:
        feats = eligible_feats(ch)
        if not feats or choose("⬆ Ability Score Improvement", f"Level {ch.level}: raise your ability scores, or "
                               "take a feat (a special talent) instead.",
                               ["Take a feat instead", "Raise ability scores (recommended)"], default=1) != 0:
            return None, _choose_asi(ch, main)
        body = "Each feat is a lasting talent, and you can take each one once (Skilled, again and again).\n"
        body += "\n".join(
            f"• {titled(f)}: {naming.description('feature', f) or O.FEATS[f]['desc']}" for f in feats)
        kit = " (or the hacking kit)" if (naming.current() or {}).get("hacking") else ""
        i = choose("⬆ Pick a feat", body, [f"{titled(f)}: {O.FEAT_BRIEF.get(f, '')}{kit if f == 'skilled' else ''}"
                                          for f in feats] + ["◀ Back"],
                   default=len(feats))
        if i >= len(feats):
            continue
        f = feats[i]
        room = [ab for ab in O.FEATS[f].get("plus1", []) if ch.abilities[ab] < 20
                and not (f == "resilient" and ab in ch.save_profs)]
        if not O.FEATS[f].get("plus1") or not room:
            return f, {}
        if len(room) == 1:
            return f, {room[0]: 1}
        j = choose(f"⬆ {titled(f)}: +1 to which ability?",
                   "Resilient also makes you proficient in that ability's saving throws." if f == "resilient" else
                   "Pick the ability to raise by 1.",
                   [f"+1 {ab} ({ch.abilities[ab]}→{ch.abilities[ab] + 1})" for ab in room] + ["◀ Back"],
                   default=len(room))
        if j < len(room):
            return f, {room[j]: 1}


def _choose_asi(ch, main: str) -> dict[str, int]:
    """Ask how to spend an Ability Score Improvement: +2 to one ability or +1 to two (20 at most).
    The class's main ability is last in each list and is what Esc (or no UI) picks."""
    scores = ch.abilities
    room = [ab for ab in rules.ABILITIES if scores[ab] < 20]
    if not room:
        return {}
    order = [ab for ab in room if ab != main] + ([main] if main in room else [])

    def label(ab: str, n: int) -> str:
        tip = " (recommended)" if ab == main else ""
        return f"+{n} {ab} ({scores[ab]}→{min(20, scores[ab] + n)}){tip}"

    now = ", ".join(f"{ab} {scores[ab]}" for ab in rules.ABILITIES)
    body = (f"Level {ch.level}: raise one ability by 2, or two abilities by 1 each (20 is the most).\n"
            f"Now: {now}.\nRecommended: {main}, your class's main ability. A modifier only goes up on an even "
            "score, and a higher CON modifier also raises your HP.")
    split = len(order) >= 2
    labels = [label(ab, 2) for ab in order[:-1]] + (["+1 to two different abilities"] if split else []) + \
             [label(order[-1], 2)]
    pick = choose("⬆ Ability Score Improvement", body, labels, default=len(labels) - 1)
    if not split or pick < len(order) - 1:
        return {order[pick] if pick < len(order) - 1 else order[-1]: 2}
    if pick == len(labels) - 1:
        return {order[-1]: 2}
    first = order[choose("⬆ First +1", body, [label(ab, 1) for ab in order], default=len(order) - 1)]
    rest = [ab for ab in order if ab != first]
    second = rest[choose("⬆ Second +1", f"First +1 goes to {first}. Now pick a different ability.",
                         [label(ab, 1) for ab in rest], default=len(rest) - 1)]
    return {first: 1, second: 1}


GRAPPLE_DC = 12  # escaping a hold the GM didn't give a DC for: a typical 2024 grapple (8 + STR +2 + PB +2)


def set_condition(state: GameState, condition: str, active: bool, rounds: int | None = None,
                  minutes: int | None = None, save: str | None = None, dc: int | None = None,
                  escape_dc: int | None = None, hold: bool = True) -> list[Event]:
    """Add or remove a condition on the player. A new one can say how it ends: after some combat rounds,
    after some minutes of game time, and/or when the player succeeds on a save at the end of a turn.
    Grappled or restrained by something the app isn't tracking can be escaped (/escape) against escape_dc."""
    ch = state.character
    c = condition.lower().strip()
    if c not in rules.CONDITIONS:
        return [error(f"Unknown condition '{condition}'.")]
    if c == "exhaustion":
        return _exhaustion(state, 1 if active else -1)
    if active and c in ("charmed", "frightened") and mindless_rage(ch):
        return [info(f"[dim]Your rage keeps you from being {c} (Mindless Rage).[/dim]",
                     f"PC can't be {c} while raging (Mindless Rage)")]
    if active and ch.aura_wards(c):
        aura = "Aura of Devotion" if c == "charmed" else "Aura of Courage"
        return [info(f"[dim]Your {aura} keeps you from being {c}.[/dim]", f"PC can't be {c} ({aura})")]
    if active and c in ("paralyzed", "restrained") and ("freedom of movement" in ch.effects
                                                         or "freedom of movement" in ch.potions):
        return [info(f"[dim]Freedom of Movement keeps you from being {c}.[/dim]",
                     f"PC can't be {c} (Freedom of Movement)")]
    if active and c == "charmed" and "mind blank" in ch.effects:
        return [info("[dim]Mind Blank keeps you from being charmed.[/dim]", "PC can't be charmed (Mind Blank)")]
    shield = ch.item_cond_immune(c) if active else None
    if shield and I.ITEMS[shield].get("magic_only") and not AGAINST_SPELL[0]:  # (a Ring of Free Action: only
        shield = None  # magic can't paralyze or restrain you; a ghoul's claws or a net still can)
    if shield:
        return [info(f"[dim]Your {titled(shield)} keeps you from being {c}.[/dim]", f"PC can't be {c} ({shield})")]
    if active and c in ("frightened", "poisoned") and "heroes' feast" in ch.effects:
        return [info(f"[dim]Your Heroes' Feast keeps you from being {c}.[/dim]", f"PC can't be {c} (Heroes' Feast)")]
    if active and c in ("charmed", "frightened") and "calm emotions" in ch.effects:
        return [info(f"[dim]Calm Emotions keeps you from being {c}.[/dim]", f"PC can't be {c} (Calm Emotions)")]
    if active and c == "frightened" and "heroism" in ch.effects:
        return [info("[dim]Heroism keeps you from being frightened.[/dim]", "PC can't be frightened (Heroism)")]
    if not active and c == "poisoned" and ch.sickness and c in ch.conditions:  # (another poison wore off, but
        ch.condition_timers.pop(c, None)  # the sickness keeps them poisoned until a save at a long rest)
        return []
    if active:
        timer = {}
        if rounds:
            timer["rounds"] = int(rounds)
        if minutes:
            timer["until"] = state.clock + int(minutes)
        if save and dc:
            timer["save"], timer["dc"] = save.upper()[:3], int(dc)
        if timer:
            ch.condition_timers[c] = timer
        if c in ch.conditions:
            return [info(f"[dim]You're still {c}{state.condition_note(c)}.[/dim]", f"PC still {c}")] if timer else []
        held = ""
        if c in ("grappled", "restrained") and not ch.grappled_by and hold:  # a hold from the story: /escape it
            ch.grappled_by = {"id": None, "dc": int(escape_dc or dc or GRAPPLE_DC), "name": "what's holding you",
                              "cond": c}
            held = f" [dim](escape DC {ch.grappled_by['dc']}: /escape)[/dim]"
        ch.conditions.append(c)
        if c == "unconscious" and "prone" not in ch.conditions:  # (out cold: you fall, and stay down on waking)
            ch.conditions.append("prone")
        events = [Event("info", f"[#e0af68]⚠ You are {c}{state.condition_note(c)}.[/] "
                                f"[dim]{rules.CONDITIONS[c]['desc']}[/dim]{held}",
                        f"PC is now {c}{state.condition_note(c)}")]
        if rules.cannot_act([c]):
            events += end_rage(state, "(you're incapacitated)") + end_wild_shape(state, "(you're incapacitated)")
        if rules.cannot_act([c]) and ch.concentration:
            events += drop_concentration(state)  # Incapacitated ends Concentration
        return events
    linked = (ch.condition_timers.pop(c, None) or {}).get("with")  # (a chuul's poison: paralysed while it lasts)
    if linked and linked in ch.conditions:
        ch.conditions.remove(linked)
        ch.condition_timers.pop(linked, None)
        if rules.no_reactions([linked]) and state.encounter:  # (a dretch's stench goes with the poison)
            state.encounter.reaction_used = rules.no_reactions(ch.conditions)  # (unless something else still holds it)
    if c in ch.conditions:
        ch.conditions.remove(c)
        if c in ("grappled", "restrained") and ch.grappled_by:
            also = ch.grappled_by.get("also")
            if c == "grappled" and also in ch.conditions:  # (the hold that came with the grapple ends too)
                ch.conditions.remove(also)
            for more in ch.grappled_by.get("more", []) if c == "grappled" else []:  # (a rug's darkness)
                if more in ch.conditions:
                    ch.conditions.remove(more)
            if c == "grappled" or not also:
                ch.grappled_by = None
        if rules.no_reactions([c]) and state.encounter:  # (it ends with your turn: your reaction is back,
            state.encounter.reaction_used = rules.no_reactions(ch.conditions)  # unless you're still slowed)
        return [Event("info", f"[#9ece6a]You are no longer {c}.[/]", f"PC no longer {c}")]
    return []


def end_of_turn_conditions(state: GameState, dice: Dice) -> list[Event]:
    """At the end of the player's turn: repeat saves against conditions, and count down timed ones."""
    ch = state.character
    events: list[Event] = []
    for c, t in list(ch.condition_timers.items()):
        if c not in ch.conditions:
            del ch.condition_timers[c]
            continue
        if t.get("save"):
            ev, ok = saving_throw(state, dice, t["save"], t["dc"], vs_condition=c, why=f"to shake off being {c}",
                                  stakes=f"If it stands, you stay {c}.")
            events += ev
            if ok:
                events += set_condition(state, c, False)
                continue
            if t.get("sting"):  # (Phantasmal Killer: each failed save, the psychic damage again)
                r = dice.roll(t["sting"]["damage"])
                events.append(Event("roll", f"   🎲 {r.detail()} {t['sting']['type']}", f"{c}: {r.total} damage again"))
                events += damage_player(state, dice, [(r.total, t["sting"]["type"])])
                if c not in ch.conditions:
                    continue
            if t.get("worse"):  # (a second failed save: a cockatrice's stone, a dragon's sleep or paralysis)
                w = t["worse"]
                events += set_condition(state, c, False)
                again = {"save": t["save"], "dc": t["dc"]} if w.get("repeat") else {}
                events += set_condition(state, w["condition"], True, minutes=w.get("minutes"), rounds=w.get("rounds"),
                                        hold=False, **again)
                if w["condition"] in ch.conditions:  # (a Sleep spell: still the caster's, while it concentrates)
                    timer = ch.condition_timers.setdefault(w["condition"], {})
                    timer.update({k: True for k in ("wakes",) if w.get(k)})
                    timer.update({k: t[k] for k in ("by", "concentration") if t.get(k)})
                continue
        if t.get("rounds"):
            t["rounds"] -= 1
            if t["rounds"] <= 0:
                if t.get("later"):  # (a black dragon's Acid Arrow burns again)
                    dmg, kind = t["later"]
                    r = dice.roll(dmg)
                    events.append(Event("roll", f"🧪 The acid burns again · {r.detail()} {kind}",
                                        f"Acid Arrow: {r.total} {kind} at the end of the PC's turn"))
                    events += damage_player(state, dice, [(r.total, kind)])
                events += set_condition(state, c, False)
    return events


def expire_conditions(state: GameState, end_of_combat: bool = False) -> list[Event]:
    """Remove conditions whose time is up. Round-based ones end with the fight. For the hero and their partner:
    time passes for the one not being played too."""
    events = _expire_one(state, end_of_combat)
    mate = state.partner  # (the one not being played: the partner, or the hero while playing the partner)
    if mate is not None:
        from .voice import about
        with state.acting_as("hero" if state.acting == "partner" else "partner"):
            events += about(_expire_one(state, end_of_combat), mate.name, mate.pronouns)
    return events


def _expire_one(state: GameState, end_of_combat: bool = False) -> list[Event]:
    ch = state.character
    events: list[Event] = []
    for c, t in list(ch.condition_timers.items()):
        done = (t.get("until") is not None and state.clock >= t["until"]) or \
               (end_of_combat and any(t.get(k) is not None and t.get(k) is not False
                                      for k in ("rounds", "its_turn", "its_turn_end", "concentration", "wakes"))
                and t.get("until") is None)
        if done or c not in ch.conditions:
            events += set_condition(state, c, False)
    return events + expire_spells(state) + _wither_goodberries(state)


def _wither_goodberries(state: GameState) -> list[Event]:
    """Goodberries lose their magic 24 hours after the spell made them."""
    ch = state.character
    gone = 0
    while ch.goodberries and state.clock >= ch.goodberries[0][0]:
        _, left = ch.goodberries.pop(0)
        item = ch.find_item("goodberry")
        n = min(left, item.qty if item else 0)
        if n:
            ch.remove_item("goodberry", n)
            gone += n
    if not gone:
        return []
    return [info(f"[dim]🍇 {gone} goodberr{'y' if gone == 1 else 'ies'} wither: their magic has run out.[/dim]",
                 f"{gone} goodberries withered")]


def _exhaustion(state: GameState, delta: int) -> list[Event]:
    ch = state.character
    ch.exhaustion = max(0, min(6, ch.exhaustion + delta))
    if ch.exhaustion and "exhaustion" not in ch.conditions:
        ch.conditions.append("exhaustion")
    if not ch.exhaustion and "exhaustion" in ch.conditions:
        ch.conditions.remove("exhaustion")
    if ch.exhaustion >= 6 and state.acting == "partner":  # (never gone for good: knocked out, at level 5)
        ch.exhaustion, ch.hp = 5, 0
        return knock_out_partner(state)
    if ch.exhaustion >= 6:
        ch.death.dead = True
        ch.hp = 0
        return [Event("combat", "[b #f7768e]💀 Exhaustion overcomes you. You have died.[/]", "PC died of exhaustion")]
    return [Event("info", f"[#e0af68]⚠ Exhaustion level {ch.exhaustion}[/] [dim](−{2 * ch.exhaustion} to d20 rolls)[/dim]",
                  f"PC exhaustion level {ch.exhaustion}")]

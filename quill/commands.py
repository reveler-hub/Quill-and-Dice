"""Slash commands typed by the player. All resolved locally; no AI involved."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from rich.markup import escape

from . import (
    actions,
    backup,
    combat,
    hacking,
    journal,
    naming,
    rules,
    settings,
    spellbook,
    upgrades,
)
from .data import classes as C
from .data import equipment as E
from .data import items as I
from .data import monsters as M
from .data import spells as S
from .dice import Dice, DiceError, signed
from .events import Event, error, info
from .rules import titled
from .state import NOTES_MAX, GameState, order_text


@dataclass
class Outcome:
    events: list[Event] = field(default_factory=list)
    # True when the GM should hear about this and respond with narration.
    narrate: bool = False
    # True for mid-turn combat actions: hold the mechanics until the turn ends,
    # so the GM narrates a whole round in one go.
    batch: bool = False
    # Something to ask the GM straight away, apart from the story (/ideas), leaving held mechanics held.
    ask_gm: str | None = None


_JUST_SAY = ("[b]Just type what you do.[/b] Anything without a / is what your character says or does, and the GM "
             "takes it from there")
HELP = _JUST_SAY + """: "I sneak up and shoot the goblin", "I ask the innkeeper about the missing girl".

[b]Commands[/b]  (they run on your computer: free, no AI needed)
  [b #7aa2f7]/roll[/]  [dim](Ctrl+R)[/dim]        Roll the check or save the GM asked for   [dim](/check and /save do the same; /roll 2d6 rolls any dice)[/dim]
  [b #7aa2f7]/end[/]  [dim](F2)[/dim]             End your turn in a fight
  [b #7aa2f7]/rules advantage[/]       Explain a rule, condition or weapon mastery   [dim](/rules on its own lists them)[/dim]
  [b #7aa2f7]/ideas[/]                 Stuck? The GM suggests a few things you could do now
  [b #7aa2f7]/spells[/]                Your spells and slots
  [b #7aa2f7]/inventory[/]             What you carry and what each thing is for, and your money
  [b #7aa2f7]/attune[/]                Magic items that only work once you've spent an hour with them
  [b #7aa2f7]/abilities[/]             Your six abilities, what each is for, and how the numbers work
  [b #7aa2f7]/skills[/]                Your skills and their bonuses
  [b #7aa2f7]/quests[/]                Your quests, with a short diary of what's happened on each
  [b #7aa2f7]/notes[/]                 Your own notes, only for you   [dim](F4; /notes <a line> adds one)[/dim]
  [b #7aa2f7]/story[/]                 Your setting and story, and how it ends   [dim](picked with a new hero)[/dim]
  [b #7aa2f7]/features[/]              What each of your powers does, and the uses left   [dim](/features second wind uses one)[/dim]
{spell_lines}  [b #7aa2f7]/people[/]                How the people you've met feel about you, and why
  [b #7aa2f7]/party[/]                 Your companions: their stats, skills and orders   [dim](/order gives one)[/dim]
{control}  [b #7aa2f7]/pronouns she/her[/]      Your hero's pronouns (or your own, like xe/xem)
  [b #7aa2f7]/backstory[/]             Your hero's past, for the GM to weave in   [dim](/backstory <a few sentences> changes it)[/dim]
  [b #7aa2f7]/inspiration[/]           Have Heroic Inspiration reroll your next failed roll without asking first
  [b #7aa2f7]/help combat[/]           Shortcuts for fights, items and rests
  [b #7aa2f7]/newgame[/]               Start a new hero (this game stays saved)
  [b #7aa2f7]/load[/]                  Switch saved games
  [b #7aa2f7]/settings[/]              Where the settings file is, and what each setting is now
  [b #7aa2f7]/apikey[/]                Connect the GM with an API key   [dim](/apikey claude, gemini or openrouter picks which; /apikey forget removes it)[/dim]
  [b #7aa2f7]/switchgm[/]              Change the GM: Claude, Gemini, ChatGPT, OpenRouter or a local model   [dim](the story carries on)[/dim]{signout}"""


def example_name(state) -> str:
    """The name the companion commands' examples use: the player's own first companion's ("/control bram"), or
    <name> when they have none, so the help never names someone they've never met."""
    return state.companions[0].name.split()[0].lower() if state.companions else "<name>"


def help_text(ch, who: str = "<name>") -> str:
    """/help: the everyday commands, without the spell lines this hero can't use (or /signout when it does nothing).
    who: the companion the /control example names (example_name)."""
    from . import chatgpt_login, spellbook
    lines = []
    if ch.cls in S.CLASS_SPELLS:
        lines.append("  [b #7aa2f7]/learn[/]                 Pick spells you're owed after levelling up")
    if ch.cls in spellbook.PREPARED:
        when = "when you gain a level" if ch.cls in spellbook.SWAP_ON_LEVEL else "after a long rest"
        own = [a for a in ch.spells if a not in spellbook.granted(ch)]
        example = next(((a, b) for a in own for b in S.CLASS_SPELLS.get(ch.cls, [])
                        if S.SPELLS.get(a, {}).get("level") == S.SPELLS.get(b, {}).get("level", -1) > 0
                        and b not in ch.spells), ("cure wounds", "bless"))
        lines.append(f"  [b #7aa2f7]/swap {example[0]} for {example[1]}[/]   Change a spell you know {when}")
    if ch.cls == "wizard":
        lines.append("  [b #7aa2f7]/copy spell scroll (fireball)[/]   Copy a scroll into your spellbook (2 h, 50 GP "
                     "a level)")
    from .weapons import magazine
    if any(magazine(i.name) for i in ch.inventory):
        lines.append("  [b #7aa2f7]/reload[/]                Fill your gun again   [dim](a Bonus Action in a "
                     "fight)[/dim]")
    world = naming.current() or {}
    if world.get("partner"):
        lines.append("  [b #7aa2f7]/partner[/]               Play your partner, or your hero again   [dim](F3 does it "
                     "too)[/dim]")
    if world.get("hacking"):
        lines.append("  [b #7aa2f7]/hack[/]                  The systems you've hacked, and how far in   [dim](/hack "
                     "the door tries again)[/dim]")
    if world.get("partner"):
        lines.append("  [b #7aa2f7]/install toughness module[/] Install an upgrade file into your partner, for good")
        lines.append("  [b #7aa2f7]/step out[/], [b #7aa2f7]/step in[/]  Back the other one up out of reach, or "
                     "join the fight   [dim](your action)[/dim]")
        lines.append("  [b #7aa2f7]/assist[/]                Help the other one: advantage on their next attack")
        lines.append("  [b #7aa2f7]/send potion[/]           Pass the other one a healing potion   [dim](your "
                     "action)[/dim]")
    if world.get("partner") and world.get("hacking"):
        lines.append("  [b #7aa2f7]/ride drone[/]            Your partner hacks into a machine and fights through it "
                     "[dim](/eject leaves it)[/dim]")
    signout = ("\n  [b #7aa2f7]/signout[/]               Sign the game out of ChatGPT"
               if chatgpt_login.signed_in() else "")
    cmd = f"/control {who}"
    control = (f"  [b #7aa2f7]{escape(cmd)}[/]{' ' * max(2, 23 - len(cmd))}Play a companion's turns in fights "
               f"yourself   [dim](…{escape(who)} off undoes it)[/dim]\n")
    return HELP.format(spell_lines="".join(line + "\n" for line in lines), signout=signout, control=control)

_SHORTCUT = "  [b #7aa2f7]{}[/]"


def help_combat(ch, who: str = "<name>") -> str:
    """/help combat: the shortcuts this hero can use. Another class's powers aren't listed. who: as for help_text."""
    def line(cmd: str, what: str = "", more: str = "") -> str:
        gap = " " * max(2, 28 - len(cmd))
        what = what[:1].upper() + what[1:]
        return (_SHORTCUT.format(cmd) + gap + what + (("   " if what else "") + f"[dim]{more}[/dim]" if more else "")
                ).rstrip()

    lvl, cls = ch.level, ch.cls
    weapon = titled(ch.weapon).lower() if ch.weapon else "dagger"
    rows = [line("/attack goblin", "attack", f"(…with {weapon}; …offhand for the Light extra attack)"),
            line("/shove goblin", "knock it Prone, or push it away", "(…push goblin)"),
            line("/grapple goblin", "grab it so it can't move away"),
            line("/punch goblin", "an unarmed strike"),
            line("/spare", "knock foes out instead of killing them", "(melee hits; /spare off to stop)")]
    hurts = [s for s in ch.spells if S.SPELLS.get(s, {}).get("damage")]
    if ch.spells:
        spell = min(hurts or ch.spells, key=lambda s: S.SPELLS.get(s, {}).get("level", 9))
        target = "goblin" if spell in hurts else ""
        rows.append(line(f"/cast {spell}" + (f" at {target}" if target else ""), "cast a spell",
                         "(…level 2 to upcast: a higher slot, a stronger spell)" if any(ch.slots_max) else ""))
    rows += [line("/move goblin", "step up to an enemy"), line("/move away", "back off out of reach"),
             line("/dash", "move twice as far this turn"),
             line("/disengage", "step away without opportunity attacks"),
             line("/dodge", "attacks on you have Disadvantage until your turn"),
             line("/hide", "hide, if there's cover or darkness"), line("/stand", "get up from Prone"),
             line("/escape", "break free of a grapple or a web")]
    potion = next((i.name for i in ch.inventory if "potion" in i.name.lower()), None)
    if potion:
        rows.append(line(f"/use {potion}", "drink it", "(a bonus action)"))
    flask = next((i.name for i in ch.inventory if E.throwable(i.name)), None)
    if flask:
        rows.append(line(f"/throw {flask} at goblin", "throw it"))
    other = next((i.name for i in ch.inventory if E.WEAPONS.get(E.split_magic(i.name)[0]) and i.name != ch.weapon),
                 None)
    if other:
        rows.append(line(f"/equip {other.lower()}", "swap weapons"))
    if ch.shield:
        rows.append(line("/unequip shield", "free your hand", "(…equip shield to take it up again)"))
    usable = [k for k in ("second wind", "action surge", "steady aim", "innate sorcery", "martial arts goblin",
                          "patient defense", "stunning strike", "adrenaline rush", "breath", "sacred weapon",
                          "divine sense", "magical cunning")
              if _can_use(ch, k)]  # (Divine Spark, Lay on Hands and Wild Shape have their own lines below)
    rows.append(line("/features " + usable[0] if usable else "/features", "your class & species powers",
                     "(/features on its own explains them all)"))
    rows += [r for r, ok in (
        (line("/rage", "Rage", "(bonus action)"), cls == "barbarian"),
        (line("/reckless", "Reckless Attack, before your first attack"), cls == "barbarian" and lvl >= 2),
        (line("/smite", "Divine Smite your next melee hit", "(or wait: the app asks when you hit)"),
         "divine smite" in ch.spells),
        (line("/features lay on hands", "heal yourself", "(…lay on hands Mara 5, …lay on hands poison)"),
         cls == "paladin"),
        (line("/features spark goblin", "Divine Spark: hurt a foe or heal someone", "(…spark Mara)"),
         cls == "cleric" and lvl >= 2),
        (line("/features turn undead", "Turn Undead: make undead flee"), cls == "cleric" and lvl >= 2),
        (line("/cast quickened fire bolt at goblin", "Metamagic", "(/features lists yours)"), bool(ch.metamagic)),
        (_SHORTCUT.format("/font slot 1") + "  " + _SHORTCUT.format("/font make 2").strip()
         + "   A slot into sorcery points, or points into a slot", cls == "sorcerer" and lvl >= 2),
        (line("/flurry goblin", "Flurry of Blows", "(a Focus Point: two unarmed strikes, bonus action)"),
         cls == "monk" and lvl >= 2),
        (line("/inspire mara", "Bardic Inspiration for a companion", "(bonus action)"), cls == "bard"),
        (line("/features wild shape wolf", "become a beast", "(…wild shape end to change back)"),
         cls == "druid" and lvl >= 2),
        (line("/land polar", "choose your Circle's land after a long rest"), ch.subclass == "land"),
        (line("/cast end", "stop concentrating on your spell", "(no action needed)"),
         any(S.SPELLS.get(k, {}).get("concentration") for k in ch.spells)),
    ) if ok]
    rows += [line(escape(f"/order {who} hold"), "a standing order for a companion",
                  "(…focus goblin, guard, back, free; /order lists them)"),
             line("/end", "end your turn", "(F2)"), line("/rest short 2", "short rest, spending 2 hit dice"),
             line("/rest long", "sleep: HP, spells and powers come back", "(the GM says if it's safe)"),
             line("/check stealth", "roll a check just to see how you'd do", "(adv, dis, dc 15)"),
             line("/save dex", "the same for a saving throw", "(the story only uses rolls the GM asks for)")]
    return (_JUST_SAY + """, in a fight too: "I swing my axe at the goblin", "I drink my potion and back away". The GM does it with the same rules and dice.

[b]Combat shortcuts[/b]  (optional: they do the same thing straight away, cost no GM request, and work with the GM offline)
""" + "\n".join(rows))


def _can_use(ch, power: str) -> bool:
    """Whether /features <power> is one of this hero's (for the example in /help combat)."""
    name = power.removesuffix(" goblin").removesuffix(" wolf")
    owner = {"spark": "channel divinity", "turn undead": "channel divinity", "breath": "breath weapon"}.get(name, name)
    if name == "martial arts":
        return ch.cls == "monk"
    if name in ("patient defense", "stunning strike"):
        return ch.cls == "monk" and ch.level >= (2 if name == "patient defense" else 5)
    if name == "steady aim":
        return ch.cls == "rogue" and ch.level >= 3
    if name in ("sacred weapon", "divine sense"):
        return ch.cls == "paladin" and bool(ch.resource_max("channel divinity")) and (
            name == "divine sense" or ch.subclass == "devotion")
    if owner == "channel divinity" and ch.cls != "cleric":
        return False
    return bool(ch.resource_max(owner))


def _adv_and_dc(words: list[str]) -> tuple[list[str], int, int | None]:
    adv, dc, rest = 0, None, []
    i = 0
    while i < len(words):
        w = words[i].lower()
        if w in ("adv", "advantage"):
            adv = 1
        elif w in ("dis", "disadv", "disadvantage"):
            adv = -1
        elif w == "dc" and i + 1 < len(words) and words[i + 1].isdigit():
            dc = int(words[i + 1])
            i += 1
        else:
            rest.append(words[i])
        i += 1
    return rest, adv, dc


def _pending_context(p: dict) -> dict:
    """What the GM asked this roll for, and what failing costs, for the Heroic Inspiration question."""
    fail = p.get("on_fail") or {}
    costs = []
    if fail.get("damage"):
        costs.append(f"you take {fail['damage']} {fail.get('damage_type', '')}".rstrip() + " damage"
                     + (" (half if it succeeds)" if fail.get("half_on_success") else ""))
    if fail.get("condition"):
        costs.append(f"you're {fail['condition']}")
    stakes = ("If it stands, you fail: " + " and ".join(costs) + ".") if costs else ""
    return {"why": p.get("reason", ""), "stakes": stakes}


def _pending_followup(state: GameState, dice: Dice, kind: str, success: bool | None) -> list[Event]:
    """Apply the consequences the GM attached to a requested roll."""
    p = state.pending_roll
    state.pending_roll = None
    events: list[Event] = []
    fail = p.get("on_fail") or {}
    if success is False or (fail.get("half_on_success") and success):
        try:
            r = dice.roll(str(fail["damage"])) if fail.get("damage") else None
        except DiceError:
            r = None  # (an old save's bad dice: no damage rather than a crash)
        if r:
            amount = r.total // 2 if success else r.total
            events.append(Event("roll", f"   💥 {r.detail()}" + (" (halved)" if success else "") +
                                f" {fail.get('damage_type', '')} damage",
                                f"PC takes {amount} {fail.get('damage_type', '')}"))
            events += actions.damage_player(state, dice, amount, fail.get("damage_type", ""))
        if fail.get("condition") and success is False:
            ab = p["stat"].upper()[:3] if p["kind"] == "save" else None
            events += actions.set_condition(state, fail["condition"], True, fail.get("rounds"), fail.get("minutes"),
                                            ab if fail.get("save_ends") else None, p["dc"])
    return events


WORDED = ("spells", "cast")  # commands a world's words can rename too ("Spell = Program": /programs)


def handle(state: GameState, dice: Dice, line: str) -> Outcome:
    line = line.strip()
    if not line.startswith("/"):
        return Outcome([error("Commands start with /. Type /help.")])
    cmd, _, arg = line[1:].partition(" ")
    cmd = cmd.lower()
    arg = arg.strip()
    name = ALIASES.get(cmd, cmd)
    if name == naming.partner_word().lower() and name not in COMMANDS:  # (/digidaemon, in a world that says so)
        name = "partner"
    worded = {naming.words(c).lower(): c for c in WORDED}  # (/programs and /run, in a world whose words say so)
    if name not in COMMANDS and name in worded:
        name = worded[name]
    fn = COMMANDS.get(name)
    if not fn:
        return Outcome([error(f"Unknown command /{cmd}. Type /help.")])
    p = state.pending_roll
    if p and name not in WHILE_ROLLING:  # the roll comes first, so its result (good or bad) can't be skipped
        how = "/check" if p["kind"] == "check" else "/save"
        return Outcome([error(f"First make the {titled(p['stat'])} {p['kind']} the GM asked for ({how}, or "
                              "Ctrl+R). You can still look things up, or tell the GM what you'd rather do.")])
    enc = state.encounter
    if enc and enc.playing and name not in PLAYING and name not in WHILE_ROLLING:  # (a companion's turn)
        who = enc.get(enc.playing).name if enc.get(enc.playing) else "your companion"
        return Outcome([error(f"It's {who}'s turn, and you're playing them: /attack <enemy>, /ready, or /end (F2) "
                              "when they're done.")])
    rolls_for = "partner" if p and p.get("who") == "partner" and name in ("roll", "check", "save") else None
    noted = journal.start(state, dice, "command", line)
    try:
        if rolls_for:  # (the GM asked the partner for this roll: they make it, whoever's sheet is showing)
            with state.acting_as(rolls_for):
                return fn(state, dice, arg)
        return fn(state, dice, arg)
    finally:
        if noted:
            journal.finish()


# ── Command implementations ─────────────────────────────────────────────────

def c_help(state, dice, arg):
    """/help: the everyday commands; /help combat: the optional shortcuts for fights, items and rests."""
    if arg.strip().lower() in ("combat", "fight", "fighting", "shortcuts"):
        return Outcome([Event("system", help_combat(state.character, example_name(state)))])
    if arg.strip():  # (/help insight: a rules topic, if it is one)
        explained = c_rules(state, dice, arg)
        if explained.events and explained.events[0].kind != "error":
            return explained
    return Outcome([Event("system", help_text(state.character, example_name(state)))])


def c_roll(state, dice, arg):
    words, adv, _ = _adv_and_dc(arg.split())
    expr = "".join(words) or "1d20"
    return Outcome(actions.roll(state, dice, expr, adv))


def c_check(state, dice, arg):
    words, adv, dc = _adv_and_dc(arg.split())
    stat = " ".join(words)
    p = state.pending_roll
    if p and p["kind"] == "check" and (not stat or _same_stat(stat, p["stat"])):
        events, ok = actions.ability_check(state, dice, p["stat"], p["dc"], p.get("adv", 0), **_pending_context(p))
        return Outcome(_own_adv_ignored(adv) + events + _pending_followup(state, dice, "check", ok), narrate=True)
    if not stat:
        return Outcome([error("Check what? e.g. /check perception")])
    events, _ = actions.ability_check(state, dice, stat, dc, adv)
    return Outcome(events + _own_roll_note(events))


def c_save(state, dice, arg):
    words, adv, dc = _adv_and_dc(arg.split())
    stat = " ".join(words)
    p = state.pending_roll
    if p and p["kind"] == "save" and (not stat or _same_stat(stat, p["stat"])):
        cond = (p.get("on_fail") or {}).get("condition")
        events, ok = actions.saving_throw(state, dice, p["stat"], p["dc"], p.get("adv", 0), vs_condition=cond,
                                          **_pending_context(p))
        return Outcome(_own_adv_ignored(adv) + events + _pending_followup(state, dice, "save", ok), narrate=True)
    if not stat:
        return Outcome([error("Save against what? e.g. /save dex")])
    events, _ = actions.saving_throw(state, dice, stat, dc, adv)
    return Outcome(events + _own_roll_note(events))


def _own_roll_note(events: list[Event]) -> list[Event]:
    """A roll nobody asked for only shows your odds: the story uses the rolls the GM asks for (so rolling again
    and again until a 20 can't win anything). Say so, so it isn't a surprise."""
    if any(e.kind == "error" for e in events):
        return []
    return [Event("system", "[dim]A roll just for you: the GM didn't ask for it, so it doesn't change the story. Say "
                            "what you do, and the GM asks for a roll when one's needed.[/dim]")]


def _own_adv_ignored(adv: int) -> list[Event]:
    """A roll the GM asked for uses the GM's advantage or disadvantage (and your conditions), not your own."""
    if not adv:
        return []
    return [info("[dim]The GM decides advantage on a roll they ask for, so your adv/dis was left off. "
                 "Your conditions, features and spells still count.[/dim]")]


def _same_stat(a: str, b: str) -> bool:
    try:
        return rules.resolve_stat(a) == rules.resolve_stat(b)
    except ValueError:
        return False


def c_attack(state, dice, arg, offhand=False):
    if state.encounter and state.encounter.playing:  # (a companion's turn, played by the player)
        target, _, how = arg.partition(" with ")
        return _combat_outcome(state, combat.played_attack(state, dice, target.strip() or None, how.strip() or None))
    m = re.search(r"\s*\b(?:offhand|off-hand|off hand)\b\s*", arg)
    if m:
        offhand = True
        arg = (arg[: m.start()] + " " + arg[m.end():]).strip()
    parts = re.split(r"\s+with\s+", arg, maxsplit=1)
    target = parts[0].strip() or None
    weapon = parts[1].strip() if len(parts) > 1 else None
    if target and target.lower().startswith("with "):
        target, weapon = None, target[5:]
    unarmed = None
    if weapon and weapon.lower().strip() in ("fists", "fist", "unarmed", "unarmed strike", "bare hands"):
        weapon, unarmed = None, "damage"
    events = combat.player_attack(state, dice, target, weapon, offhand, unarmed)
    return _combat_outcome(state, events)


def c_punch(state, dice, arg):
    return _combat_outcome(state, combat.player_attack(state, dice, arg or None, unarmed="damage"))


def c_offhand(state, dice, arg):
    return c_attack(state, dice, arg, offhand=True)


def _combat_outcome(state, events):
    return Outcome(events, narrate=not _failed(events), batch=state.encounter is not None)


def c_move(state, dice, arg):
    q = arg.lower().strip()
    if q in ("away", "back", "far", "out", "retreat", "off"):
        events = combat.move_player(state, dice, "far")
    elif q in ("stand", "up"):
        return c_stand(state, dice, "")
    else:
        q = re.sub(r"^(?:to|up to|towards?|close to|in on)\s+", "", q)
        events = combat.move_player(state, dice, "close", q or None)
    return _combat_outcome(state, events)


def c_retreat(state, dice, arg):
    return _combat_outcome(state, combat.move_player(state, dice, "far"))


def c_stand(state, dice, arg):
    if not state.encounter:  # outside a fight, getting up is free
        ch = state.character
        why = "You're already on your feet." if "prone" not in ch.conditions else "You can't get up right now."
        return Outcome(actions.stand_up(state) or [error(why)], narrate=False)
    return _combat_outcome(state, combat.move_player(state, dice, "stand"))


def c_dash(state, dice, arg):
    return _combat_outcome(state, combat.take_action(state, dice, "dash"))


def c_disengage(state, dice, arg):
    return _combat_outcome(state, combat.take_action(state, dice, "disengage"))


def c_shove(state, dice, arg):
    words = arg.split()
    push = bool(words) and words[-1].lower() in ("away", "back", "push")
    target = " ".join(words[:-1] if push else words) or None
    return _combat_outcome(state, combat.player_attack(state, dice, target, unarmed="push" if push else "shove"))


def c_grapple(state, dice, arg):
    return _combat_outcome(state, combat.player_attack(state, dice, arg or None, unarmed="grapple"))


def c_escape(state, dice, arg):
    return _combat_outcome(state, combat.escape(state, dice))


def c_spare(state, dice, arg):
    """/spare: fight to knock foes out instead of killing them (2024: a melee hit that drops a creature can knock
    it out). /spare off goes back to fighting to kill."""
    enc = state.encounter
    if not enc:
        return Outcome([error("/spare is for fights: in one, it makes your melee blows knock foes out, not kill.")])
    enc.spare = arg.strip().lower() not in ("off", "no", "stop", "kill")
    return Outcome([Event("info", "💤 You fight to knock them out: a melee hit that drops a foe leaves them out "
                                  "cold, not dead (spells and ranged attacks still kill). /spare off to stop."
                          if enc.spare else "⚔ You fight to kill again.",
                          "PC fights to knock foes out, not kill" if enc.spare else "PC fights to kill again")],
                   narrate=False)


def c_reload(state, dice, arg):
    """/reload [gun]: fill a gun again (a Bonus Action in a fight)."""
    return _combat_outcome(state, combat.reload(state, arg.strip()))


def c_dodge(state, dice, arg):
    return _combat_outcome(state, combat.take_action(state, dice, "dodge"))


def c_rage(state, dice, arg):
    return _combat_outcome(state, combat.take_action(state, dice, "rage"))


def c_reckless(state, dice, arg):
    return _combat_outcome(state, combat.take_action(state, dice, "reckless"))


def c_smite(state, dice, arg):
    m = re.search(r"\d", arg)
    return _combat_outcome(state, combat.arm_smite(state, int(m.group()) if m else None))


def c_hide(state, dice, arg):
    return _combat_outcome(state, combat.take_action(state, dice, "hide"))


def c_throw(state, dice, arg):
    parts = re.split(r"\s+at\s+", arg, maxsplit=1)
    if not parts[0]:
        return Outcome([error("Throw what? e.g. /throw acid at goblin")])
    return _combat_outcome(state, combat.throw_item(state, dice, parts[0].strip(),
                                                    parts[1].strip() if len(parts) > 1 else None))


def _order_words(words: list[str]) -> tuple[str, str]:
    """A companion's order from the player's words: ("focus", "archer") for "go for the archer", ("hold", "")
    for "guard the door" or "hold", ("guard", "") for "guard me", ("back", "") for "stay back"."""
    words = [w for w in words if w not in ("the", "a", "an", "to", "on", "your", "please")]
    text = " ".join(words)
    if not words or words[0] in ("free", "default", "normal", "usual") or text.startswith(("as you like", "as they")):
        return "", ""
    for lead in ("go for", "focus on", "focus", "attack", "kill", "target", "get", "fight", "go after", "hit"):
        if text.startswith(lead + " ") and text[len(lead):].strip():
            return "focus", text[len(lead):].strip()
    if words[0] in ("back", "stay", "retreat", "hide", "away", "out", "keep") and (
            "back" in words or "away" in words or "out" in words or words[0] in ("retreat", "hide")):
        return "back", ""
    if words[0] in ("guard", "protect", "defend", "cover") and (len(words) == 1 or words[1] in ("me", "you", "us")):
        return "guard", ""
    if words[0] in ("stay", "keep") and "close" in words:
        return "guard", ""
    if words[0] in ("hold", "stand", "guard", "wait", "watch", "stay", "ready"):
        return "hold", ""
    return "?", text


def party_text(state) -> str:
    """/party: each companion's sheet: HP, AC, speed, abilities, skills, attacks and standing order."""
    from .data.monster_skills import SKILLS as MONSTER_SKILLS
    rows = []
    enc = state.encounter
    for comp in state.companions:
        a = combat.make_monster(comp.kind, comp.name, "sheet", comp.custom)
        live = next((x for x in enc.allies() if x.name == comp.name), None) if enc else None
        hp = (live.hp, live.hp_max) if live else (comp.hp, comp.hp_max)
        kind = (M.MONSTERS.get(comp.kind) or {}).get("name", comp.kind)
        down = " [#f7768e](down)[/]" if hp[0] <= 0 else ""
        rows += ["", (f"🛡 [b #9ece6a]{escape(comp.name)}[/] [dim]({escape(kind)})[/dim] · {hp[0]}/{hp[1]} HP{down} "
                      f"· AC {a.ac} · speed {a.speed} ft"),
                 "  " + "  ".join(f"{ab} {signed(m)}" for ab, m in a.mods.items())]
        skills = MONSTER_SKILLS.get(comp.kind, {})
        if skills:
            rows.append("  Skills: " + ", ".join(f"{titled(k)} {signed(v)}" for k, v in skills.items()))
        rows.append("  Attacks: " + ", ".join(
            f"{x['name']} {signed(x['bonus'])} ({x['damage']} {x['type']}{', ranged' if x.get('ranged') else ''})"
            for x in a.attacks))
        if live and live.conditions:
            rows.append("  Conditions: " + ", ".join(live.conditions))
        rows.append(f"  [dim]Order: {order_text(comp)}[/dim]")
    who = escape(example_name(state))
    rows += ["", (f"[dim]/order {who} hold (stand your ground), focus goblin, guard (you), back or free. When one "
                  "tries something, the game rolls it with their own skills.[/dim]")]
    return "[b]Companions[/b]" + "\n".join(rows)


def c_story(state, dice, arg):
    """/story: the setting and the written story this is, and how it ends (nothing the player hasn't found)."""
    from .stories import story_text
    from .worlds import setting_text
    setting = setting_text(state)
    return Outcome([Event("system", (setting + "\n" if setting else "") + story_text(state))])


def c_hack(state, dice, arg):
    """/hack: the systems hacked so far, and how far in; /hack <system> tries one again (the GM names a new one's
    security first, by the hack tool)."""
    if not hacking.on(state):
        return Outcome([error("There's no hacking in this world.")])
    if arg.strip():
        sys = hacking.system(state, arg)
        if not sys:
            return Outcome([error(f"No system called that yet: say what you hack, and the GM sets it up. "
                                  f"({', '.join(s['name'] for s in state.systems.values()) or 'none so far'})")])
        return Outcome(hacking.hack(state, dice, sys["name"]))
    ch = state.character
    kit = "has a hacking kit" if hacking.has_kit(ch) else "[#f7768e]has no hacking kit[/]"
    bonus = sum(v for _, v in hacking.bonus(state, ch))
    trained = "trained" if hacking.trained(state, ch) else "untrained"
    lines = [f"💻 [b]Hacking[/b]: {escape(ch.name)} {kit}, {trained}: {bonus:+d} to hack."]
    lines += [f"  • {escape(s['name'])}: {hacking.describe(s)}" for s in state.systems.values()] or [
        "  [dim]Nothing hacked yet. Say what you hack, like \"I hack the door\".[/dim]"]
    if state.the_partner:
        p = state.character if state.acting == "partner" else state.the_partner
        lines.append(f"  [dim]{escape(p.name)}'s upgrades ({len(p.upgrades)}/{upgrades.slots(p)} slots): "
                     f"{escape(', '.join(upgrades.shown(u) for u in p.upgrades)) or 'none yet'}[/dim]")
    return Outcome([Event("system", "\n".join(lines))])


def c_install(state, dice, arg):
    """/install <upgrade file>: the partner installs it, for good."""
    if not state.the_partner:
        return Outcome([error("Only a partner can be upgraded.")])
    if not arg.strip():
        mate = state.character if state.acting == "partner" else state.the_partner
        have = [upgrades.shown(i.name) for i in mate.inventory if upgrades.upgrade_of(i.name)]
        return Outcome([error("Install what? Like /install toughness module." + (
            f" {mate.name} has: {', '.join(have)}." if have else f" {mate.name} has no upgrade files yet."))])
    with state.acting_as("partner"):
        return Outcome(upgrades.install(state, arg.strip()))


def c_partner(state, dice, arg):
    """/partner (or F3): flip between the hero and their partner. The sheet on the left is who acts: commands,
    rolls and spells are theirs until you flip back."""
    if state.partner is None:
        return Outcome([error("Your hero has no partner in this world." if not (state.world or {}).get("partner")
                              else "Your hero has no partner yet.")])
    if state.encounter:
        return Outcome([error("In a fight, the game switches between you and your partner on each one's turn.")])
    state.act_as("partner" if state.acting == "hero" else "hero")
    ch = state.character
    who, role = ("your partner", "the partner") if state.acting == "partner" else ("your hero again", "the hero")
    return Outcome([Event("system", f"🤝 You're playing [b]{escape(ch.name)}[/b], {who}: commands, rolls and spells "
                                    "are theirs now. F3 or /partner flips back.",
                          f"The player is now acting as {ch.name} ({role})")])


def c_party(state, dice, arg):
    if not state.companions:
        return Outcome([Event("system", "You travel alone for now. People you meet in the story can join you, "
                                        "if the GM agrees.")])
    return Outcome([Event("system", party_text(state))])


def c_ready(state, dice, arg):
    if not (state.encounter and state.encounter.playing):
        who = escape(example_name(state))
        return Outcome([error(f"/ready is for a companion whose turns you play (/control {who}). For your own "
                              "hero, tell the GM what you wait for and do.")])
    return _combat_outcome(state, combat.played_ready(state))


def c_control(state, dice, arg):
    """/control bram: you play Bram's turns in fights; /control bram off gives them back to the game."""
    words = arg.lower().split()
    if not words:
        who = escape(example_name(state))
        rows = [f"{'🎭 you play' if c.played else '🛡 the game plays'} [#9ece6a]{c.name}[/]" for c in state.companions]
        return Outcome([Event("system", ("\n".join(rows) + "\n" if rows else "You have no companions.\n")
                              + f"[dim]/control {who}: you play their turns in fights. /control {who} off: the game "
                                "does again.[/dim]")])
    off = words[-1] in ("off", "stop", "no", "game")
    name = " ".join(words[:-1] if off or words[-1] == "on" else words)
    return Outcome(combat.companion_play(state, name, on=not off))


def c_order(state, dice, arg):
    """/order: what each companion does in a fight. /order bram hold (stand your ground), /order bram focus
    goblin, /order bram guard (you), /order bram back, /order bram free; /order all ... for everyone."""
    words = arg.lower().split()
    if not state.companions:
        return Outcome([error("You have no companions to give orders to.")])
    if not words:
        rows = [f"🛡 [#9ece6a]{c.name}[/] {order_text(c)}." for c in state.companions]
        who = escape(example_name(state))
        return Outcome([Event("system", "\n".join(rows) + f"\n[dim]/order {who} hold (stand your ground), /order "
                                                         f"{who} focus goblin, /order {who} guard (you), /order {who} "
                                                         f"back, /order {who} free. /order all ... for everyone."
                                                         "[/dim]")])
    name, rest = words[0], words[1:]
    if name not in ("all", "everyone", "both", "party"):
        for n in range(len(words), 0, -1):  # (the longest start that names a companion: "/order bram holloway hold")
            if state.companion(" ".join(words[:n])):
                name, rest = " ".join(words[:n]), words[n:]
                break
    order, target = _order_words(rest)
    if order == "?":
        return Outcome([error(f"What should they do? '{target}' isn't an order. Try hold, focus goblin, guard, back "
                              "or free.")])
    return Outcome(combat.companion_order(state, name, order, target))


def c_inspiration(state, dice, arg):
    if state.character.cls == "bard" and arg.strip():  # "/inspire mara": Bardic Inspiration
        return _combat_outcome(state, combat.bardic_inspiration(state, dice, arg))
    return Outcome(actions.arm_inspiration(state))


FEATURES = {
    "second wind": ("second wind", None), "sw": ("second wind", None), "action surge": ("action surge", None),
    "surge": ("action surge", None), "steady aim": ("steady aim", None), "aim": ("steady aim", None),
    "adrenaline rush": ("adrenaline rush", None), "rush": ("adrenaline rush", None),
    "breath weapon": ("breath", None), "breath": ("breath", None),
    "divine spark": ("channel", "spark heal"), "spark": ("channel", "spark heal"),
    "turn undead": ("channel", "turn undead"), "preserve life": ("channel", "preserve life"),
    "large form": ("large form", None), "grow": ("large form", None),
    "cloud's jaunt": ("jaunt", None), "clouds jaunt": ("jaunt", None), "jaunt": ("jaunt", None),
    "rage": ("rage", None), "reckless attack": ("reckless", None), "reckless": ("reckless", None),
    "lay on hands": ("lay on hands", None), "lay": ("lay on hands", None), "divine sense": ("paladin", "divine sense"),
    "sacred weapon": ("paladin", "sacred weapon"), "smite": ("smite", None), "divine smite": ("smite", None),
    "innate sorcery": ("innate sorcery", None), "innate": ("innate sorcery", None),
    "sorcery incarnate": ("innate sorcery", None),
    "wild shape": ("wild shape", None), "shape": ("wild shape", None), "land's aid": ("lands aid", None),
    "lands aid": ("lands aid", None),
    "bardic inspiration": ("bardic", None), "inspire": ("bardic", None),
    "martial arts": ("martial arts", None), "flurry of blows": ("flurry", None), "flurry": ("flurry", None),
    "patient defense": ("technique", "patient defense"), "step of the wind": ("technique", "step of the wind"),
    "wholeness of body": ("wholeness", None), "wholeness": ("wholeness", None),
    "stunning strike": ("stun", None), "stun": ("stun", None),
    "magical cunning": ("cunning rite", None),
}


_VERSION_NOTE = ("Built-in programs from your version: {}a cantrip now, and spells at levels 3 and 5 you can run once "
                 "per long rest free.")
# A partner model's traits, told as a machine's (in a world with models): the name, and a note in place of the
# species' own (None: its own note fits).
MODEL_TRAITS = {"Draconic Ancestry": ("Burst type", "It sets your Burst's and Damage Resistance's type."),
                "Breath Weapon": ("Burst", None), "Draconic Flight (level 5)": ("Flight mode (level 5)", None),
                "Dwarven Resilience": ("Virus shield", None), "Dwarven Toughness": ("Hardened", None),
                "Stonecunning": ("Structure scan", None), "Elven Lineage": ("Version", _VERSION_NOTE.format("")),
                "Fey Ancestry": ("Hard to take over", None), "Trance": ("Standby", None),
                "Gnomish Cunning": ("Logic core", None), "Gnomish Lineage": ("Version", None),
                "Giant Ancestry": ("Built-in power", None), "Halfling Nimbleness": ("Slip-through", None),
                "Fiendish Legacy": ("Version", _VERSION_NOTE.format("a damage resistance, ")),
                "Otherworldly Presence": ("Unlicensed code", None)}
MODEL_WORDS = {"Breathe your ancestry's damage": "Fire your burst's damage",
               "your ancestry's type": "your burst's type", "to grow wings and fly": "to fly",
               "A gift from your giant ancestors": "A built-in power",
               "Magic from your elf lineage": "Built into your model", "Magic from your gnome lineage":
               "Built into your model", "Magic from your fiendish legacy": "Built into your model"}


def _version_name(ch) -> str:
    """A partner model's version (its species' lineage), as the model names it: "Night", or a burst's type."""
    from .creation import BREATH, VERSIONS
    if not ch.lineage:
        return ""
    burst = next((kind for kind, colours in BREATH.items() if ch.lineage in colours), None)
    return titled(burst) if ch.species == "dragonborn" and burst else VERSIONS.get(ch.lineage, titled(ch.lineage))


def features_text(ch) -> str:
    """/features on its own: every class feature, species trait, feat, invocation, weapon mastery and Metamagic
    option the hero has, each with what it does and the uses left."""
    from .data import features as F
    from .data import origins as O
    uses = {}  # the feature or trait each limited use belongs to -> "2/2 left"
    loose = []  # uses with nothing to sit beside (a free species spell, Magic Initiate)
    for n, left, mx in ch.resources():
        if n in F.RESOURCE_OF:
            uses[F.RESOURCE_OF[n]] = f"{left}/{mx} left"
        else:
            loose.append((n, left, mx))

    def entry(name: str, text: str, extra: str = "") -> list[str]:
        left = next((u for owner, u in uses.items() if name.startswith(owner)), "")
        head = f"  [b]{escape(name)}[/b]" + (f"  [#7aa2f7]{left}[/]" if left else "") + (f"  {extra}" if extra else "")
        return [head] + ([f"      [dim]{escape(text)}[/dim]"] if text else [])

    def note(raw: str, name: str) -> str:
        text = F.note(ch.cls, raw) or F.note(ch.cls, name)
        more = {"Wild Shape": "Beasts you know: " + ", ".join(titled(f) for f in combat.wild_shape_forms(ch)) + ".",
                "Martial Arts": f"Your die: d{ch.ma_die}.",
                "Bardic Inspiration": f"Your die: d{ch.inspiration_die}."}.get(name)
        if more:  # (before the command in brackets at the end)
            body, sep, cmd = text.rpartition(" (/")
            text = f"{body} {more}{sep}{cmd}" if sep else f"{text} {more}"
        return text

    lines = [f"✨ [b]{escape(ch.name)}'s features[/b]  [dim](what each one does, and the uses left)[/dim]"]
    groups: dict[str, list[str]] = {}
    seen = set()
    for lvl in range(1, ch.level + 1):
        for raw in C.features_at(ch.cls, lvl):
            if raw == "Ability Score Improvement" or raw in seen:
                continue
            seen.add(raw)
            sub, name = F.split(raw)
            title = (f"{naming.shown(C.SUBCLASSES.get(ch.subclass, sub))} [dim](your {titled(ch.cls)} subclass)[/dim]"
                     if sub else titled(ch.cls))
            groups.setdefault(title, []).extend(entry(name, note(raw, name)))
    sp = ch.species_data
    traits = []
    model = ch.is_partner and naming.model(ch.species)  # (a model's traits, told as a machine's)
    for tr in sp.get("traits", []):
        name, said = MODEL_TRAITS.get(tr, (tr, None)) if model else (tr, None)
        version = _version_name(ch) if model else titled(ch.lineage or "")
        shown = (f"{name} ({version})" if ch.lineage and tr.split()[-1] in ("Lineage", "Ancestry", "Legacy")
                 else name)
        said = naming.description("feature", tr) or said or note(tr, tr)
        for old, new in MODEL_WORDS.items() if model else ():
            said = said.replace(old, new)
        traits += entry(shown, said)
    for n, left, mx in loose:
        if n.endswith(" (free)"):
            spell = n.removesuffix(" (free)")
            traits += [f"  [b]{titled(spell)}[/b] [dim](free)[/dim]  [#7aa2f7]{left}/{mx} left[/]",
                       (f"      [dim]A spell from your {'model' if model else 'species'} you can cast once per long "
                        "rest without a slot. "
                        f"(/cast {spell})[/dim]")]
    groups[ch.species_shown if ch.is_partner else titled(ch.species)] = traits
    feats = []
    for f in ch.feats:
        left = next((f"  [#7aa2f7]{lft}/{mx} left[/]" for n, lft, mx in loose if f.startswith(n)), "")
        source = ch.feat_source(f)
        source = naming.background(source, ch.is_partner) if source == ch.background else titled(source)
        feats += [f"  [b]{escape(titled(f))}[/b]  [dim]{source} feat[/dim]{left}",
                  f"      [dim]{escape(naming.description('feature', f) or O.FEATS.get(f, {}).get('desc', ''))}[/dim]"]
    groups["Feats"] = feats
    groups["Invocations"] = [line for i in ch.invocations for line in entry(titled(i), C.INVOCATIONS[i][1])]
    groups["Metamagic"] = [line for m in ch.metamagic for line in entry(
        titled(m), C.METAMAGIC[m][1][:1].upper() + C.METAMAGIC[m][1][1:] + ".",
        f"[dim]{C.METAMAGIC[m][0]} sorcery point{'s' if C.METAMAGIC[m][0] > 1 else ''}[/dim]")]
    masteries = []
    for w in ch.masteries:
        mastery = (E.weapon(w) or {}).get("mastery", "")
        masteries += entry(f"{titled(w)}: {titled(mastery)}", E.MASTERIES.get(mastery, ""))
    groups["Weapon masteries"] = masteries
    for title, rows in groups.items():
        if rows:
            lines += ["", f"[#bb9af7][b]{title}[/b][/]", *rows]
    lines += ["", ("[dim]/features and a name uses one, like the commands in brackets. Or just say what you do, "
                   "and the GM uses it for you.[/dim]")]
    return "\n".join(lines)


def c_feature(state, dice, arg):
    """Class and species powers: /features on its own explains them; /features second wind, /features spark
    goblin, /features breath use one."""
    ch = state.character
    q = naming.real_feature(arg.lower().strip())  # (a setting's name for it: "copy form" for wild shape)
    if not q:
        return Outcome([Event("system", features_text(ch))])
    key = next((k for k in sorted(FEATURES, key=len, reverse=True) if q == k or q.startswith(k + " ")), None)
    if not key:
        return Outcome([error(f"Unknown feature '{arg}'. Try rage, reckless, lay on hands, sacred weapon, divine "
                              "sense, wild shape, land's aid, innate sorcery, bardic inspiration, flurry, patient "
                              "defense, step of the wind, stunning strike, magical cunning, second wind, action surge, steady aim, adrenaline rush, breath, spark, turn "
                              "undead, preserve life, cloud's jaunt or large form.")])
    rest = q[len(key):].strip() or None
    kind, power = FEATURES[key]
    if kind == "jaunt":
        return _combat_outcome(state, combat.cloud_jaunt(state, dice, rest))
    if kind == "large form":
        if rest not in (None, "end", "stop", "off"):
            return Outcome([error("Use /features large form, or /features large form end to change back.")])
        return _combat_outcome(state, combat.large_form(state, end=rest is not None))
    if kind == "lay on hands":
        words = (rest or "").split()
        amount = next((int(w) for w in words if w.isdigit()), None)
        if any(w.startswith("poison") for w in words):
            amount = -1
        who = " ".join(w for w in words if not w.isdigit() and not w.startswith("poison") and w not in ("on", "for"))
        return _combat_outcome(state, combat.lay_on_hands(state, dice, who or None, amount))
    if kind == "paladin":
        return _combat_outcome(state, combat.paladin_channel(state, power))
    if kind == "smite":
        return c_smite(state, dice, rest or "")
    if kind == "innate sorcery":
        return _combat_outcome(state, combat.innate_sorcery(state))
    if kind in ("martial arts", "flurry"):
        return _combat_outcome(state, combat.martial_strikes(state, dice, rest, flurry=kind == "flurry"))
    if kind == "technique":
        return _combat_outcome(state, combat.monk_technique(state, power))
    if kind == "wholeness":
        return _combat_outcome(state, combat.wholeness_of_body(state, dice))
    if kind == "stun":
        return _combat_outcome(state, combat.arm_stunning_strike(state))
    if kind == "cunning rite":
        return _combat_outcome(state, combat.magical_cunning(state))
    if kind == "bardic":
        return _combat_outcome(state, combat.bardic_inspiration(state, dice, rest))
    if kind == "wild shape":
        return _combat_outcome(state, combat.wild_shape(state, dice, rest))
    if kind == "lands aid":  # "/features land's aid goblin, orc heal mara"
        heal = None
        if rest and re.search(r"\bheal\b", rest):
            rest, heal = [p.strip() for p in re.split(r"\bheal\b", rest, maxsplit=1)]
        targets = [t.strip() for t in re.split(r",|\band\b", rest) if t.strip()] if rest else None
        return _combat_outcome(state, combat.lands_aid(state, dice, targets, heal or None))
    if kind == "breath":
        targets = [t.strip() for t in re.split(r",|\band\b", rest)] if rest else None
        events = combat.breath_weapon(state, dice, targets)
    elif kind == "channel":
        if power == "spark heal" and rest and rest not in ("heal", "me", "self", "myself"):
            power = "spark harm"
        events = combat.channel_divinity(state, dice, power, rest)
    else:
        events = combat.take_action(state, dice, kind)
    return _combat_outcome(state, events)


def c_cast(state, dice, arg):
    metamagic = []  # "/cast quickened fire bolt at goblin", "/cast hold person on bandit heightened"
    for word in ("quickened", "empowered", "heightened", "distant", "subtle", "careful"):
        m = re.search(rf"\b{word}(\s+spell)?\b", arg, re.IGNORECASE)
        if m:
            metamagic.append(f"{word} spell")
            arg = (arg[:m.start()] + arg[m.end():]).strip()
    arg = " ".join(arg.split())
    words = arg.lower().split()
    if words and words[-1] in ("end", "stop") and (len(words) == 1 or S.find(" ".join(words[:-1]))
                                                    == state.character.concentration):
        return Outcome(combat.end_concentration(state))  # "/cast end", "/cast banishment end"
    if (words and words[-1] in ("end", "stop") and S.find(" ".join(words[:-1])) == "gaseous form"
            and "gaseous form" in state.character.potions and state.character.concentration != "gaseous form"):
        from . import potions
        return Outcome(potions.end_gaseous(state))  # "/cast gaseous form end": the potion, a bonus action
    if words and words[-1] in ("end", "stop") and S.find(" ".join(words[:-1])) == state.character.shape_spell:
        return Outcome(combat.end_shape_spell(state))  # "/cast animal shapes end": a bonus action
    first, forced = arg.split(" ", 1), None
    if first[0].lower() in ("enlarge", "reduce"):  # "/cast enlarge", "/cast reduce at the ogre": Enlarge/Reduce
        forced, arg = first[0].lower(), "enlarge/reduce" + (f" {first[1]}" if len(first) > 1 else "")
    mode = None  # "/cast eyebite asleep at ogre": the effect, for a spell with several
    for word in sorted({w for sp in S.SPELLS.values() for w in sp.get("modes", {})}):
        m = re.search(rf"(?<![\w/]){word}(?![\w/])", arg, re.IGNORECASE)  # (not inside "enlarge/reduce")
        rest = " ".join((arg[:m.start()] + arg[m.end():]).split()) if m else ""
        named = re.split(r"\s+(?:at|on|for)\s+", rest, maxsplit=1)[0] if m else ""
        key = S.find(re.sub(r"^wish\s+", "", named, flags=re.IGNORECASE)) if m else None  # (Wish copies it)
        if key and word in S.SPELLS[key].get("modes", {}):  # ("healing" only for a spell with that mode)
            mode, arg = word, rest
    mode = mode or forced
    device = None  # "/cast fireball from my wand of fireballs at the goblins": cast it with a magic item
    m = re.search(r"\s+(?:from|with|using)\s+(?:my\s+|the\s+|your\s+)?(.+?)(?=\s+(?:at|on|for)\s+|\s+(?:at\s+)?"
                  r"(?:level|lvl)\s+\d|$)", arg, re.IGNORECASE)
    held = state.character.find_item(m.group(1)) if m else None
    if held and I.find(held.name) and I.casts(*I.find(held.name)):
        device, arg = held.name, arg[:m.start()] + arg[m.end():]
    slot = None
    m = re.search(r"\s+(?:at\s+)?(?:level|lvl)\s+(\d)\s*$", arg)
    if m:
        slot = int(m.group(1))
        arg = arg[: m.start()]
    parts = re.split(r"\s+(?:at|on|for)\s+", arg, maxsplit=1)
    spell = parts[0].strip()
    targets = [t.strip() for t in re.split(r",|\band\b", parts[1])] if len(parts) > 1 else None
    wish = re.match(r"wish\s+(.+)", spell, re.IGNORECASE)  # "/cast wish fireball at the ogre": Wish copies it
    if wish and S.find(wish.group(1)) and S.find(wish.group(1)) != "wish":
        spell = wish.group(1)
    else:
        wish = None
    words = spell.split()
    if not targets and not S.find(spell):  # "/cast guidance stealth"
        cut = next((i for i in range(len(words) - 1, 0, -1) if S.find(" ".join(words[:i]))), None)
        if cut:
            spell, targets = " ".join(words[:cut]), [" ".join(words[cut:])]
    events = combat.cast_spell(state, dice, spell, [t for t in targets or [] if t] or None, slot,
                               metamagic=metamagic or None, mode=mode, wish=bool(wish), device=device)
    return Outcome(events, narrate=not _failed(events), batch=state.encounter is not None)


def c_font(state, dice, arg):
    """Sorcerer Font of Magic: /font slot 1 (a slot into points), /font make 2 (points into a slot)."""
    words = arg.lower().split()
    level = next((int(w) for w in words if w.isdigit()), None)
    if not words or level is None or not ({"slot", "make", "points"} & set(words)):
        ch = state.character
        costs = ", ".join(f"level {lvl}: {cost} points" for lvl, (cost, need) in C.SLOT_COST.items()
                          if ch.level >= need)
        n = ch.uses_left("sorcery points")
        return Outcome([Event("system", f"🔮 Font of Magic: {n} sorcery point{'' if n == 1 else 's'}. "
                              "/font slot 1 turns a level 1 slot into a point (2 for a level 2 slot...); /font make 1 "
                              f"turns points into a slot (a bonus action) — {costs or 'none yet'}.")])
    mode = "points" if "make" in words or words[0] == "points" else "slot"
    return _combat_outcome(state, combat.font_of_magic(state, mode, level))


def c_flurry(state, dice, arg):
    """Monk: Flurry of Blows, two unarmed strikes for a Focus Point (a bonus action)."""
    return _combat_outcome(state, combat.martial_strikes(state, dice, arg.strip() or None, flurry=True))


def c_land(state, dice, arg):
    """Circle of the Land: after a long rest, choose the land whose spells you have prepared."""
    ch = state.character
    if ch.subclass != "land":
        return Outcome([error("Only a Circle of the Land druid chooses a land.")])
    q = arg.lower().strip()
    lands = ", ".join(C.LAND_SPELLS)
    if not q:
        spells = sorted({s for lvl, names in C.LAND_SPELLS[ch.land].items() if ch.level >= lvl for s in names})
        return Outcome([Event("system", f"🌿 Your land is {ch.land}: {', '.join(titled(s) for s in spells)} always "
                                        f"prepared. The lands: {lands}. "
                              + ("You may choose another now: /land polar." if ch.land_free else
                                 "You can choose another after your next long rest."))])
    land = next((k for k in C.LAND_SPELLS if k.startswith(q)), None)
    if not land:
        return Outcome([error(f"No land called '{arg}'. Choose {lands}.")])
    if land == ch.land:
        return Outcome([Event("system", f"Your land is already {land}.")])
    if not ch.land_free or state.encounter:
        return Outcome([error("You choose your land when you finish a long rest.")])
    from . import spellbook
    old = set(spellbook.granted(ch))
    ch.land, ch.land_free = land, False
    ch.spells = [s for s in ch.spells if s not in old - set(spellbook.granted(ch))]
    spellbook.add_domain_spells(ch)
    spells = sorted({s for lvl, names in C.LAND_SPELLS[land].items() if ch.level >= lvl for s in names})
    return Outcome([Event("info", f"🌿 You attune to {land} lands: {', '.join(titled(s) for s in spells)} now "
                                  "always prepared.", f"PC's Circle of the Land is now {land}")])


def c_step(state, dice, arg):
    """/step in, /step out: a hero or their partner goes into the fight, or out of reach to back the other up."""
    way = arg.strip().lower()
    if way not in ("in", "out"):
        return Outcome([error("/step in (into the fight) or /step out (out of reach, to back the other up).")])
    events = backup.step_in(state) if way == "in" else backup.step_out(state, dice)
    return Outcome(events, narrate=not _failed(events), batch=True)


def _backup_cmd(do):
    def run(state, dice, arg):
        events = do(state, dice, arg.strip())
        return Outcome(events, narrate=not _failed(events), batch=state.encounter is not None)
    return run


def _ride(state, dice, kind):
    if not state.the_partner:
        return [error("Only a partner can go into a machine.")]
    if not backup.body_kind(kind):
        return [error("Which machine? /ride drone, /ride robot or /ride heavy machine (a loader, a forklift).")]
    return hacking.hack(state, dice, f"the {backup.body_kind(kind)}", "open", "ride", kind)


def _send(state, dice, name):
    if not state.the_partner:
        return [error("There's nobody to send it to.")]
    return backup.send(state, dice, name)


c_assist = _backup_cmd(lambda s, d, a: backup.assist(s))
c_eject = _backup_cmd(lambda s, d, a: backup.eject(s))
c_ride = _backup_cmd(_ride)
c_send = _backup_cmd(_send)


def c_use(state, dice, arg):
    if not arg:
        return Outcome([error("Use what? e.g. /use potion")])
    parts = re.split(r"\s+(?:at|on)\s+", arg, maxsplit=1)
    mate = backup.other(state) if state.the_partner else None
    if mate and len(parts) > 1 and mate.name.lower().startswith(parts[1].strip().lower() or "\0"):
        return c_send(state, dice, parts[0])  # (a potion for the other of the pair)
    events = combat.use_item(state, dice, parts[0].strip(), parts[1].strip() if len(parts) > 1 else None)
    return Outcome(events, narrate=not _failed(events), batch=state.encounter is not None)


def c_equip(state, dice, arg):
    if not arg:
        return Outcome([error("Equip what? e.g. /equip longsword")])
    return Outcome(actions.equip(state, arg))


def c_unequip(state, dice, arg):
    if not arg:
        return Outcome([error("Take off what? e.g. /unequip shield")])
    return Outcome(actions.equip(state, arg, unequip=True))


def c_attune(state, dice, arg):
    """/attune: the magic items you're attuned to; /attune cloak of protection: attune to one (an hour)."""
    ch = state.character
    if not arg.strip():
        waiting = [i.name for i in ch.inventory if (I.find(i.name) and I.ITEMS[I.find(i.name)[0]].get("attune")
                                                    and i.name not in ch.attuned)]
        lines = [f"🔗 [b]Attuned[/b] ({len(ch.attuned)}/{actions.ATTUNE_MAX}): "
                 + (", ".join(titled(n) for n in ch.attuned) or "nothing yet")]
        if waiting:
            lines.append(f"  Not yet attuned: {', '.join(titled(n) for n in waiting)}")
        lines.append("[dim]Some magic items only work once you're attuned to them: an hour with the item, outside "
                     "a fight. You can be attuned to three at most; /unattune frees a place.[/dim]")
        return Outcome([Event("system", "\n".join(lines))])
    return Outcome(actions.attune(state, arg.strip()))


def c_unattune(state, dice, arg):
    if not arg.strip():
        return Outcome([error("End your attunement to what? e.g. /unattune cloak of protection")])
    return Outcome(actions.attune(state, arg.strip(), end=True))


def c_end(state, dice, arg):
    if state.encounter and state.encounter.playing:  # (the companion's turn the player is playing)
        events = combat.played_end(state, dice)
        return Outcome(events, narrate=not _failed(events))
    events = combat.end_turn(state, dice)
    return Outcome(events, narrate=not _failed(events))


# Set by the app while a GM is connected: then /rest asks the GM, who decides whether it's safe to rest here.
gm_online = False


def c_rest(state, dice, arg):
    words = arg.lower().split()
    if not words or words[0] not in ("short", "long"):
        return Outcome([error("/rest short [hit dice]  or  /rest long")])
    if gm_online:
        problem = actions.rest_problem(state)
        if problem:
            return Outcome([error(problem)])
        n = int(words[1]) if words[0] == "short" and len(words) > 1 and words[1].isdigit() else 1
        how = f"kind {words[0]}" + (f", hit_dice {n}" if words[0] == "short" else "")
        return Outcome([info(f"⛺ You look for somewhere to take a {words[0]} rest…",
                             f"PC wants to take a {words[0]} rest here. Decide whether they can rest undisturbed: "
                             f"if so call rest ({how}); if not, narrate what stops them or interrupts the rest.")],
                       narrate=True)
    if words[0] == "long":
        events = actions.long_rest(state, dice)
    else:
        n = int(words[1]) if len(words) > 1 and words[1].isdigit() else 1
        events = actions.short_rest(state, dice, n)
    return Outcome(events, narrate=not _failed(events))


def c_spells(state, dice, arg):
    ch = state.character
    if not ch.spells:
        return Outcome([info("You don't know any spells.")])
    if ch.spell_ability:
        lines = [f"[b]Spells[/b] · attack {ch.spell_attack:+d} · save DC {ch.spell_dc}"]
    else:
        dc, parts = ch.species_spell_stats()
        lines = [f"[b]Spells[/b] ({ch.species_spell_ability}) · attack {sum(v for _, v in parts):+d} · save DC {dc}"]
    slots = [f"L{i + 1} {ch.slots_left(i + 1)}/{m}" for i, m in enumerate(ch.slots_max) if m]
    lines.append("[b]Slots[/b]  " + ("  ·  ".join(slots) if slots else "none yet"))
    model = ch.is_partner and naming.model(ch.species)  # (a partner model: "Logic model, Animal link")
    origin = f"{model}, {_version_name(ch)}" if model and ch.lineage else model or titled(ch.lineage or ch.species)
    for level in sorted({S.SPELLS[s]["level"] for s in ch.spells}):  # cantrips, then level 1, 2, ...
        lines.append("\n[b]" + ("Cantrips" if level == 0 else f"Level {level}") + "[/b]")
        for s in sorted(s for s in ch.spells if S.SPELLS[s]["level"] == level):
            extra = ""
            if s in ch.species_spells:
                free = ch.resource_max(f"{s} (free)")
                extra = f"  [dim]({origin}" + (f": {ch.uses_left(f'{s} (free)')}/{free} free per long rest" if free
                                               else "") + ")[/dim]"
            lines.append(f"  [b #bb9af7]{titled(s)}[/]{extra}")
            lines.append(f"    {S.desc(s)}")
    note = spellbook.learn_note(ch) if ch.cls in S.CLASS_SPELLS else ""
    if note:
        lines.append(f"\n[#e0af68]📖 {note}[/]")
    lines.append("\n[dim]/features has special character based ones you can also use.[/dim]")
    return Outcome([Event("system", "\n".join(lines))])


def c_people(state, dice, arg):
    if not state.npcs:
        return Outcome([info("You haven't got to know anyone yet. As you meet people, the GM notes how they feel "
                             "about you, and it shows here.")])
    style = {"friendly": "#9ece6a", "indifferent": "dim", "hostile": "#f7768e"}
    lines = ["[b]People[/b]  [dim](Friendly: Advantage when you try to sway them · Hostile: Disadvantage)[/dim]"]
    for n in reversed(state.npcs):
        them = f" [dim]({escape(n.pronouns)})[/dim]" if n.pronouns else ""
        if n.dead:
            how = "[dim]☠ Dead[/dim]"
        else:
            how = f"[{style[n.attitude]}]{n.attitude.title()}[/]" + ("  [#f7768e]💔 Betrayed[/]" if n.betrayed else "")
        lines.append(f"  [b]{escape(n.shown)}[/b]{them}  {how}")
        if n.why:
            lines.append(f"    [dim]{escape(n.why[:1].upper() + n.why[1:])}[/dim]")  # (on a line of its own)
    return Outcome([Event("system", "\n".join(lines))])


def c_pronouns(state, dice, arg):
    """/pronouns: what they are; /pronouns she/her (or the player's own, like xe/xem): change them."""
    from .character import clean_pronouns
    ch = state.character
    if not arg.strip():
        now = f"are {ch.pronouns}" if ch.pronouns else "aren't set yet"
        return Outcome([info(f"{escape(ch.name)}'s pronouns {now}. To change them: /pronouns she/her, "
                             "/pronouns he/him, /pronouns they/them, or your own, like /pronouns xe/xem.")])
    chosen = clean_pronouns(arg)
    if not chosen:
        return Outcome([error("Pronouns are a few words split by /, like she/her, they/them or xe/xem.")])
    ch.pronouns = chosen
    return Outcome([info(f"{escape(ch.name)}'s pronouns are {chosen} now. The GM uses them from here on.")])


IDEAS_ASK = ("(The player asks for ideas: call suggest_ideas with a few things they could do now, and write "
             "nothing else.)")


def c_ideas(state, dice, arg):
    """/ideas: the GM suggests two or three things the hero could do now (shown under the story)."""
    if not gm_online:
        return Outcome([error("Ideas come from the GM, and it isn't connected. /switchgm sets one up.")])
    return Outcome([info("[dim]💡 Asking the GM for ideas…[/dim]")], ask_gm=IDEAS_ASK)


def c_inventory(state, dice, arg):
    """/inventory: everything the hero carries, what's equipped, and their money."""
    from .data import equipment as E
    ch = state.character
    lines = [f"🎒 [b]{escape(ch.name)}'s inventory[/b]"]
    rows = []
    for item in ch.inventory:
        worn = item.name in (ch.weapon, ch.armor) or (item.name == "shield" and ch.shield)
        name = titled(item.name) + (f" ×{item.qty}" if item.qty > 1 else "")
        found = I.find(item.name)
        most = I.ITEMS[found[0]].get("charges", 0) if found else 0
        marks = [m for m, on in (("equipped", worn), ("attuned", item.name in ch.attuned),
                                 (f"{ch.charges_left(item.name)}/{most} charges", most)) if on]
        rows.append((name, f" ({', '.join(marks)})" if marks else "", E.describe(item.name) or item.note))
    width = max((len(n) + len(w) for n, w, _ in rows), default=0)
    for name, worn, note in rows:
        pad = " " * (width - len(name) - len(worn))
        lines.append(f"  {escape(name)}" + (f"[#e0af68]{worn}[/]" if worn else "")
                     + (f"{pad}  [dim]{escape(note)}[/dim]" if note else ""))
    if len(lines) == 1:
        lines.append("  [dim]nothing[/dim]")
    lines.append(f"  💰 {ch.gold_str}")
    lines.append("[dim]/use, /equip and /unequip work with these; /throw for flasks and vials.[/dim]")
    return Outcome([Event("system", "\n".join(lines))])


PASSIVE_SKILLS = ("perception", "insight", "investigation")  # the ones the GM checks without a roll


def c_skills(state, dice, arg):
    """/skills: every skill, its ability and bonus, marked proficient or expertise; and the passive scores."""
    ch = state.character
    lines = [(f"🎯 [b]{escape(ch.name)}'s skills[/b]  [dim](● proficient, ◆ expertise: roll a d20 and add the "
              "bonus)[/dim]")]
    for sk in rules.SKILLS:
        mark = ("◆" if sk in ch.expertise else "●") if sk in ch.skill_profs else " "
        bonus = ch.skill_bonus(sk)
        passive = f"  Passive {ch.passive(sk)}" if sk in PASSIVE_SKILLS else ""
        lines.append(f"  {mark} {titled(sk):<16} {'+' if bonus >= 0 else ''}{bonus}{passive}")
    lines.append("[dim]Passive: Your score for noticing things without rolling. The GM checks it for things you "
                 "didn't ask about, like a hidden trap, a lie or a clue that doesn't add up. /rules and a skill "
                 "name explains it; /check skill name rolls one. /abilities shows which ability each skill uses.[/dim]")
    return Outcome([Event("system", "\n".join(lines))])


ABILITY_USES = {  # what each ability is for, in plain words
    "STR": "muscle: lifting, pushing, climbing, swimming, and hitting with most melee weapons",
    "DEX": "speed and balance: dodging, sneaking, bows and light blades, going first in a fight, and AC in light "
           "armor",
    "CON": "toughness: your HP, shrugging off poison, and keeping your focus on a spell when you're hit",
    "INT": "knowledge and reasoning: remembering lore, working out clues; wizards cast spells with it",
    "WIS": "awareness and good sense: noticing things, reading people, finding your way; clerics, druids and "
           "rangers cast spells with it",
    "CHA": "force of personality: talking people round, lying, performing; bards, paladins, sorcerers and warlocks "
           "cast spells with it",
}


def c_abilities(state, dice, arg):
    """/abilities: the six abilities, what each is for and which skills use it, and how a score becomes a bonus."""
    ch = state.character
    lines = [(f"💪 [b]{escape(ch.name)}'s abilities[/b]  [dim](the big number is what you add to a d20; the small "
              "one is the score it comes from)[/dim]")]
    for ab in rules.ABILITIES:
        skills = [titled(sk) for sk, a in rules.SKILLS.items() if a == ab]
        save = f"Save {signed(ch.save_bonus(ab))}" + (" [#e0af68]•[/]" if ab in ch.save_profs else "  ")
        cast = "  [#bb9af7]your spellcasting ability[/]" if ab == ch.spell_ability else ""
        lines.append(f"  [b]{ab}  {signed(ch.mod(ab)):>2}[/b]  [dim]score[/dim] {ch.score(ab):>2}   {save}  "
                     f"{rules.ABILITY_NAMES[ab]}{cast}")
        lines.append(f"      [dim]{ABILITY_USES[ab][0].upper() + ABILITY_USES[ab][1:]}."
                     + (f" Skills: {', '.join(skills)}." if skills else "") + "[/dim]")
    best = max(rules.ABILITIES, key=ch.score)
    lines += [
        "",
        "[b]How they work[/b]",
        "  The big number is the one you use: whenever a roll uses an ability, you roll a d20 and add it.",
        ("  The small number, the score, is where it comes from. 10 or 11 gives +0. Every 2 points above that adds "
         "1 (12-13 is +1, 14-15 is +2, 16-17 is +3), and every 2 below takes 1 off (8-9 is -1)."),
        (f"  So your {rules.ABILITY_NAMES[best]} score of {ch.score(best)} gives {signed(ch.mod(best))}. A score "
         "only goes up at certain levels (level 4 is the first), so it's the bonus you'll watch."),
        ("  [b]Save[/b] is your saving throw: a roll to resist something done to you, like poison, a spell or a "
         f"trap. The ones marked [#e0af68]•[/] also add your proficiency bonus ({signed(ch.prof)}): your class "
         "trained you in them."),
    ]
    return Outcome([Event("system", "\n".join(lines))])


def c_notes(state, dice, arg):
    """/notes <a line>: add it to the player's own notes, which only they see (/notes alone, or F4, opens them in
    the app). The line isn't repeated on screen: the story log can be sent to a GM as a recap, and notes never are."""
    line = " ".join(arg.split())
    if not line:
        return Outcome([info("📝 Your notes open in their own panel: press [b]F4[/b], or type [b #7aa2f7]/notes[/] "
                             "on its own. [b #7aa2f7]/notes <a line>[/] adds a line.")])
    notes = (state.notes.rstrip() + "\n" if state.notes.strip() else "") + line
    if len(notes) > NOTES_MAX:
        return Outcome([error(f"Your notes are full ({NOTES_MAX} characters): open them with F4 and tidy them up "
                              "first.")])
    state.notes = notes
    return Outcome([info("📝 Added to your notes. Only you can see them: F4 opens them.")])


QUEST_ICONS = {"active": ("◆", "b"), "completed": ("✅", "dim"), "failed": ("❌", "dim")}


def c_quests(state, dice, arg):
    """/quests: each quest with a short diary of what has happened and what was found on it."""
    if not state.quests:
        return Outcome([info("No quests yet. The GM hands you one when the story gives you a reason to go "
                             "somewhere or find something.")])
    lines = ["📜 [b]Quests[/b]  [dim](a diary of each one: what has happened and what you've found)[/dim]"]
    order = sorted(state.quests, key=lambda q: q.status != "active")  # (the ones still going first)
    for q in order:
        icon, style = QUEST_ICONS.get(q.status, QUEST_ICONS["active"])
        status = "" if q.status == "active" else f" [dim]({q.status})[/dim]"
        lines.append(f"\n{icon} [{style}]{escape(q.title)}[/{style}]{status}")
        for note in q.notes:
            day, sep, text = note.partition(": ")
            if sep and day.startswith("Day ") and day[4:].isdigit():
                lines.append(f"   [#7aa2f7]{day}[/]  {escape(text)}")
            else:
                lines.append(f"   {escape(note)}")
        if not q.notes:
            lines.append("   [dim]Nothing written yet.[/dim]")
    return Outcome([Event("system", "\n".join(lines))])


def c_backstory(state, dice, arg):
    """/backstory: show it; /backstory <a few sentences>: change it; /backstory clear: remove it."""
    from .character import BACKSTORY_MAX, clean_backstory
    ch = state.character
    text = arg.strip()
    if not text:
        if not ch.backstory:
            return Outcome([info(f"{escape(ch.name)} has no backstory yet. To give them one: /backstory and a few "
                                 "sentences about their past (where they're from, someone they lost, what they're "
                                 f"running from), up to {BACKSTORY_MAX} characters. The GM weaves it into the "
                                 "story now and then; it doesn't change your sheet.")])
        return Outcome([info(f"📜 {escape(ch.name)}'s backstory: {escape(ch.backstory)}\n[dim]/backstory and new "
                             "sentences replaces it; /backstory clear removes it.[/dim]")])
    if text.lower() in ("clear", "none", "remove", "delete"):
        ch.backstory = ""
        return Outcome([info(f"{escape(ch.name)}'s backstory is gone. The GM won't bring it up from here on.")])
    ch.backstory = clean_backstory(text)
    ch.remember_backstory_names()
    cut = " (cut to fit: a backstory is a few sentences)" if len(" ".join(text.split())) > BACKSTORY_MAX else ""
    return Outcome([info(f"📜 {escape(ch.name)}'s backstory is set{cut}: {escape(ch.backstory)}\n"
                         "[dim]The GM weaves it into the story from here on.[/dim]")])


def c_learn(state, dice, arg):
    if state.encounter:
        return Outcome([error("Not during a fight.")])
    ch = state.character
    if ch.cls in S.CLASS_SPELLS and not any(spellbook.owed(ch)) and not spellbook.add_domain_spells(ch):
        return Outcome([info("You know all the spells you can for now. You learn more as you level up"
                             + (", or by copying a spell scroll into your spellbook (/copy)." if ch.cls == "wizard"
                                else "; right after a long rest you can swap one (/swap old for new)."))])
    return Outcome(spellbook.learn(state))


def c_copy(state, dice, arg):
    if not arg:
        return Outcome([error("Copy which scroll? e.g. /copy spell scroll (fireball)")])
    events = spellbook.copy_scroll(state, arg)
    return Outcome(events, narrate=not _failed(events))


def c_swap(state, dice, arg):
    parts = re.split(r"\s+(?:for|with|to)\s+", arg, maxsplit=1)
    if len(parts) != 2:
        return Outcome([error("Swap which spell for which? e.g. /swap cure wounds for entangle")])
    return Outcome(spellbook.swap(state, parts[0].strip(), parts[1].strip()))


def c_rules(state, dice, arg):
    q = arg.lower().strip()
    if not q:
        topics = ", ".join(sorted(rules.GLOSSARY) + sorted(rules.CONDITIONS) + sorted(E.MASTERIES))
        skills = ", ".join(sorted(rules.SKILLS))
        abilities = ", ".join(n.lower() for n in rules.ABILITY_NAMES.values())
        return Outcome([Event("system", f"[b]Rules topics:[/b] {topics}\n[b]Skills:[/b] {skills}\n"
                                        f"[b]Abilities:[/b] {abilities}")])
    if q in rules.CONDITIONS:
        return Outcome([Event("system", f"💡 [b]{titled(q)}[/b]: {rules.CONDITIONS[q]['desc']}")])
    if q in E.MASTERIES:
        return Outcome([Event("system", f"💡 [b]{titled(q)}[/b] (weapon mastery): {E.MASTERIES[q]}")])
    if explained := _skill_or_ability(state, q):
        return Outcome([Event("system", explained)])
    hits = sorted((k for k in rules.GLOSSARY if q in k), key=lambda k: (k != q, not k.startswith(q)))
    if hits:
        return Outcome([Event("system", f"💡 [b]{titled(hits[0])}[/b]: {rules.glossary(hits[0])}")])
    return Outcome([error(f"No rules entry for '{arg}'. Ask the GM: they know everything else.")])


def _skill_or_ability(state, q: str) -> str | None:
    """/rules insight or /rules wisdom: what it's for, and the hero's own bonus."""
    ch = state.character
    ability = next((a for a, name in rules.ABILITY_NAMES.items() if q in (a.lower(), name.lower())), None)
    if ability:
        return (f"💡 [b]{rules.ABILITY_NAMES[ability]}[/b] ({ability}): {rules.ABILITY_USES[ability]} "
                f"Yours: {ch.abilities[ability]} ({signed(ch.mod(ability))}).")
    q = naming.real(q, "skill")  # (a world's name for it: /rules tech)
    skill = q if q in rules.SKILLS else None
    if not skill and len(q) >= 3 and not any(k.startswith(q) for k in rules.GLOSSARY):  # (/rules percep)
        skill = next((k for k in rules.SKILLS if k.startswith(q)), None)
    if not skill:
        return None
    parts = ", ".join(f"{n} {signed(v)}" for n, v in ch.skill_parts(skill))
    own = naming.note("skill", skill)  # (a world's own skill: what it's for there)
    uses = own[:1].upper() + own[1:].rstrip(".") + "." if own else rules.SKILL_USES[skill]
    return (f"💡 [b]{titled(skill)}[/b] ({rules.SKILLS[skill]} skill): {uses} "
            f"Yours: {signed(ch.skill_bonus(skill))} ({parts}). The GM asks for it when the outcome is uncertain; "
            f"/check {titled(skill).lower()} rolls it just to see how you'd do.")


def c_settings(state, dice, arg):
    """Where the settings file is, and what each setting is now (and where that comes from)."""
    from .state import SAVE_DIR
    made = "" if settings.FILE.exists() else ", not made yet"
    lines = [f"[b]⚙ Settings[/b]  [dim]{escape(str(settings.FILE))}{made}[/dim]"]
    for s in settings.SETTINGS.values():
        value, where = settings.get(s.name), settings.source(s.name)
        if s.name == "saves":
            shown = str(SAVE_DIR)
        elif s.kind is bool:
            shown = "on" if (value if value is not None else s.name == "update_check") else "off"
        elif value:
            shown = value
        elif s.name == "language":
            from .gm import player_language
            found = player_language()
            shown = f"your computer's ({found[0]})" if found else "the player's (the GM follows yours)"
        else:
            shown = {"model": "Opus 5.5 with a Claude API key, Claude CLI's own, or Gemini 4 Hydrogen",
                     "effort": "low",
                     "backend": "a Claude API key if there is one, otherwise the Claude CLI, otherwise Gemini",
                     "local_url": "http://localhost:11434/v1", "local_model": "none (/switchgm sets one)",
                     "openrouter_model": "deepseek/deepseek-v4-flash", "dice": "on roll",
                     "dice_look": "ring"}[s.name]
        note = {"env": f"QUILL_{s.name.upper()}, this run only", "file": "set in the file",
                "default": "the default"}[where]
        lines.append(f"  [b]{s.name:<16}[/b] {escape(str(shown))}  [dim]({note})[/dim]")
    from .gm import api_key_source
    from .gm_gemini import key_source as gemini_key_source
    for kind, label, env, where in (("claude", "api key", "ANTHROPIC_API_KEY", api_key_source()),
                                    ("gemini", "gemini key", "", gemini_key_source()),
                                    ("openrouter", "openrouter key", "",
                                     "file" if settings.saved_key("openrouter") else None)):
        key = {"env": f"from {env}", None: f"none (/apikey {kind} adds one)"}.get(where)
        if key is None:
            saved = settings.saved_key(kind) or ""
            key = (f"saved, ending …{saved[-4:]}  [dim](/apikey {kind} replaces it, /apikey {kind} forget removes "
                   "it)[/dim]")
        lines.append(f"  [b]{label:<16}[/b] {key}")
    from . import chatgpt_login
    who = chatgpt_login.account()
    if chatgpt_login.signed_in():
        chatgpt = (f"signed in{f' as {escape(who)}' if who else ''}"
                   + ("" if chatgpt_login.plan_allowed() else ", but not allowed to use your plan")
                   + "  [dim](/signout signs it out)[/dim]")
    else:
        chatgpt = "not signed in  [dim](/switchgm, then ChatGPT, signs in)[/dim]"
    lines.append(f"  [b]{'chatgpt':<16}[/b] {chatgpt}")
    lines.append("[dim]To change a setting, edit the file (every setting is explained in it), then restart the "
                 "game.[/dim]")
    events = [Event("system", "\n".join(lines))]
    events += [error(escape(problem)) for problem in settings.problems()]
    return Outcome(events)


def c_gm(state, dice, arg):
    """Developer tool: call a GM tool by hand, e.g. /gm start_combat {"enemies":[{"kind":"goblin","count":2}]}.

    It can hand out anything, so it only works with dev = true in the settings.
    """
    from . import gm_tools
    if not settings.get("dev"):
        return Outcome([error("/gm is a developer command, for testing the GM's tools by hand. Turn it on with "
                              "dev = true in the settings file (/settings shows where it is).")])
    name, _, payload = arg.partition(" ")

    def no_infinity(word):
        raise ValueError(f"{word} isn't a number the game can use")
    try:
        args = json.loads(payload, parse_constant=no_infinity) if payload.strip() else {}
    except ValueError as e:  # bad JSON, or Infinity / NaN
        return Outcome([error(f"Bad JSON: {e}")])
    result, events = gm_tools.dispatch(state, dice, name, args)
    return Outcome(events + [Event("system", f"[dim]GM tool result: {result}[/dim]")])


def _failed(events: list[Event]) -> bool:
    return bool(events) and all(e.kind == "error" for e in events)


COMMANDS = {
    "help": c_help, "roll": c_roll, "check": c_check, "save": c_save, "attack": c_attack,
    "cast": c_cast, "use": c_use, "equip": c_equip, "end": c_end, "rest": c_rest,
    "spells": c_spells, "people": c_people, "rules": c_rules, "gm": c_gm, "offhand": c_offhand, "move": c_move,
    "retreat": c_retreat, "stand": c_stand, "dash": c_dash, "disengage": c_disengage, "shove": c_shove,
    "grapple": c_grapple, "unequip": c_unequip, "punch": c_punch, "escape": c_escape, "dodge": c_dodge, "spare": c_spare, "rage": c_rage,
    "reckless": c_reckless, "smite": c_smite, "font": c_font, "land": c_land, "flurry": c_flurry,
    "hide": c_hide, "throw": c_throw, "inspiration": c_inspiration, "features": c_feature,
    "learn": c_learn, "swap": c_swap, "pronouns": c_pronouns, "backstory": c_backstory,
    "ideas": c_ideas, "inventory": c_inventory, "skills": c_skills, "copy": c_copy, "settings": c_settings,
    "abilities": c_abilities, "quests": c_quests, "attune": c_attune, "unattune": c_unattune, "order": c_order,
    "party": c_party, "ready": c_ready, "control": c_control, "story": c_story, "partner": c_partner,
    "hack": c_hack, "install": c_install, "reload": c_reload, "step": c_step, "assist": c_assist,
    "eject": c_eject, "ride": c_ride, "send": c_send, "notes": c_notes,
}
# Commands that work on a companion's turn that the player is playing (with the look-ups while rolling).
PLAYING = {"attack", "end", "ready", "order", "party", "control", "people", "help"}
# Commands that are fine while a roll the GM asked for is waiting: the roll itself and looking things up.
WHILE_ROLLING = {"help", "party", "order", "story", "partner", "roll", "check", "save", "spells", "people",
                 "pronouns", "backstory",
                 "inventory",
                 "skills", "abilities", "quests", "rules", "inspiration",
                 "settings", "notes"}
ALIASES = {"r": "roll", "a": "attack", "c": "cast", "h": "help", "?": "help",
           "inv": "inventory", "i": "inventory", "idea": "ideas", "skill": "skills",
           "ability": "abilities", "stats": "abilities", "quest": "quests", "diary": "quests", "e": "end", "rule": "rules",
           "m": "move", "approach": "move", "back": "retreat", "remove": "unequip", "takeoff": "unequip",
           "f": "features", "inspire": "inspiration", "breakfree": "escape", "drink": "use", "read": "use",
           "prepare": "swap", "orders": "order", "tell": "order", "companions": "party", "companion": "party",
           "note": "notes"}

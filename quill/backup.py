"""Backing up: in a world with partners, each of the pair is, in every fight, either in it (attacking and attacked)
or backing up (out of every enemy's reach, still taking their own turns, but only to help their side: hacks, the
Help action, a healing potion or spell for the other one). The GM says who's backing up when it starts a fight,
from the story; on their own turn either can step in or out, which takes their action (and stepping out of
reach gives the enemies beside them a free swing, as running from a fight does).

In a world with hacking, a partner backing up can borrow a machine's body (a drone, a security robot, a heavy
machine) by hacking it: they fight through it, with their own skill and spells, and only the machine gets hurt.
Wrecked, it throws them back out to backing up."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rich.markup import escape

from .events import Event, error

if TYPE_CHECKING:
    from .dice import Dice
    from .state import GameState

EFFECT = "backing up"  # (on the Character: out of reach, like a banished hero, for every monster's attack)
# The machines a partner can borrow, with set numbers (HP is so many per level of the partner).
BODIES = {
    "drone": {"ac": 13, "hp": 4, "attack": "Zap", "damage": "1d8", "type": "lightning", "ranged": True,
              "what": "a small flying drone"},
    "robot": {"ac": 16, "hp": 7, "attack": "Punch", "damage": "1d10", "type": "bludgeoning", "ranged": False,
              "what": "a security robot"},
    "heavy machine": {"ac": 14, "hp": 10, "attack": "Crush", "damage": "2d8", "type": "bludgeoning",
                      "ranged": False, "what": "a heavy machine (a loader, a forklift)"},
}
_BODY_NAMES = {"drone": "drone", "security drone": "drone", "robot": "robot", "security robot": "robot",
               "bot": "robot", "heavy machine": "heavy machine", "loader": "heavy machine",
               "forklift": "heavy machine", "machine": "heavy machine"}
# Spells that hurt or hinder enemies: not from someone backing up (unless they're in a machine's body).
HARMFUL = ("attack", "save", "auto", "smite", "word", "strike")
HARMFUL_SPELLS = ("hex", "hunter's mark", "hellish rebuke")


def backing(ch) -> bool:
    return bool(ch) and EFFECT in ch.effects


def _set(ch, on: bool) -> None:
    if on and EFFECT not in ch.effects:
        ch.effects.append(EFFECT)
    elif not on and EFFECT in ch.effects:
        ch.effects.remove(EFFECT)


def other(state: GameState):
    """The one of the pair not acting now."""
    return state.the_partner if state.acting == "hero" else state.hero


def body(state: GameState):
    """The machine the partner is fighting through, if they're in one."""
    enc = state.encounter
    return next((a for a in enc.allies() if "body" in a.flags and a.active), None) if enc else None


def body_kind(name: str) -> str:
    """Which of the three a machine is: "drone", "robot" or "heavy machine" ("the delivery bot": a robot), or ""."""
    words = str(name or "").lower().replace("_", " ").split()
    said = " ".join(words[1:] if words[:1] in (["the"], ["a"], ["an"]) else words)
    return _BODY_NAMES.get(said) or next((kind for word, kind in _BODY_NAMES.items()
                                          if word in said.split() and word != "machine"), "")


NO_CAMERAS = ("{who} can't see the fight: there are no cameras here. Hack the camera system (/hack the cameras), or "
              "find hidden ones ({detect}). Healing and hacks still work.")


def no_cameras(state: GameState) -> str:
    from .rules import titled
    return NO_CAMERAS.format(who=state.character.name, detect=titled("detect magic"))


def blind(state: GameState) -> bool:
    """The one acting is backing up in a fight with no cameras: they can't see it to shield or help."""
    from . import hacking
    enc = state.encounter
    return bool(enc and not enc.cameras and backing(state.character) and hacking.on(state))


def cameras_back(state: GameState, why: str) -> list[Event]:
    """The cameras are found (Detect Signals), or hacked: the one backing up can see the fight again."""
    enc = state.encounter
    if not enc or enc.cameras:
        return []
    enc.cameras = True
    return [Event("combat", f"📷 [b]{why}[/b] Whoever's backing up can see the fight again: shielding and help are "
                            "back.", f"Cameras back ({why}): the one backing up can shield and help again")]


def can_harm(state: GameState) -> str:
    """Why the one acting can't attack enemies (backing up, and not in a machine), or ""."""
    ch = state.character
    if not state.encounter or not backing(ch) or (state.acting == "partner" and body(state)):
        return ""
    mate = other(state)
    heal = f" a healing spell or potion for {mate.name}," if mate else ""
    return (f"{ch.name} is backing up, out of reach: they can't attack from there. They can hack, /assist "
            f"(advantage on {mate.name if mate else 'their side'}'s next attack),{heal} or /step in (their action).")


def harmful(key: str, sp: dict) -> bool:
    return sp.get("kind") in HARMFUL or key in HARMFUL_SPELLS


# ── At the start and end of a fight ─────────────────────────────────────────

def begin(state: GameState, who: str) -> list[Event]:
    """The GM's word, starting a fight: who's backing up ("hero", "partner"), or nobody (both in it)."""
    if not state.the_partner or who not in ("hero", "partner"):
        return []
    ch = state.hero if who == "hero" else state.the_partner
    _set(ch, True)
    mate = state.the_partner if who == "hero" else state.hero
    return [Event("combat", f"[dim]🛰 {escape(ch.name)} is backing {escape(mate.name)} up, out of the enemies' "
                            f"reach: on their turns they help (hacks, /assist, healing).[/dim]",
                  f"{ch.name} is backing up this fight (out of reach; only helps: hacks, assist, healing, step_in)")]


def backing_name(state: GameState) -> str:
    """Who's backing up now (a name), or ""."""
    return next((c.name for c in (state.hero, state.the_partner) if c and backing(c)), "")


def end(state: GameState) -> None:
    """The fight is over: both are just themselves again."""
    for ch in (state.hero, state.the_partner):
        if ch:
            _set(ch, False)


# ── On their turn ───────────────────────────────────────────────────────────

def step_out(state: GameState, dice: Dice) -> list[Event]:
    """Out of the fight, to back the other one up: their action, and a free swing from each enemy beside them."""
    from . import actions, combat
    ch, enc = state.character, state.encounter
    if not state.the_partner:
        return [error("Backing up is for a hero and their partner.")]
    if not enc:
        return [error("You're not in a fight.")]
    if backing(ch):
        return [error(f"{ch.name} is already backing up.")]
    err = actions.spend(state, "action")
    if err:
        return [error(err)]
    events: list[Event] = []
    if not (enc.disengaged or enc.tactical_shift):
        for e in enc.close_enemies():
            if ch.hp > 0:
                events += combat._opportunity_attack(state, dice, e)
    if ch.hp <= 0:
        return events
    _set(ch, True)
    mate = other(state)
    return events + [Event("combat", f"🛰 [b]{escape(ch.name)} pulls back[/b] to back {escape(mate.name)} up, out of "
                                     "the enemies' reach. [dim](Hacks, /assist and healing from here; /step in "
                                     "to fight again.)[/dim]", f"{ch.name} steps out of the fight to back up")]


def step_in(state: GameState) -> list[Event]:
    from . import actions, hacking
    ch, enc = state.character, state.encounter
    if not enc:
        return [error("You're not in a fight.")]
    if not backing(ch):
        return [error(f"{ch.name} is in the fight already.")]
    if hacking.on(state) and enc.backed == state.acting:  # (the partner lives in the handheld; the hero can't go
        mate = other(state)                                 # into a network)
        return [error(f"{ch.name} lives in the handheld: in this fight they can only join through a machine "
                      "(/ride drone, robot or heavy machine)." if state.acting == "partner" else
                      f"{ch.name} can't go into the network: they can only back {mate.name} up from outside.")]
    err = actions.spend(state, "action")
    if err:
        return [error(err)]
    _set(ch, False)
    return [Event("combat", f"⚔ [b]{escape(ch.name)} steps into the fight.[/b] [dim](The enemies can reach them "
                            "now.)[/dim]", f"{ch.name} steps into the fight (can be attacked now)")]


def turn_options(state: GameState) -> list[tuple[str, list[str]]]:
    """What the one backing up can do this turn, for the screen (combat.turn_options)."""
    from . import combat, hacking
    from .data import equipment as E
    from .data import spells as S
    ch, enc = state.character, state.encounter
    action: list[str] = []
    if not enc.action_used:
        action += [] if blind(state) else ["/assist"]
        if any((E.potion(i.name) or {}).get("heal") and "potion" in i.name for i in ch.inventory):
            action.append("/send potion")
        if hacking.on(state) and hacking.has_kit(ch):
            action.append("/hack ")
            if state.acting == "partner":
                action.append("/ride ")
        if not (hacking.on(state) and enc.backed == state.acting):
            action.append("/step in")
    mate = other(state)
    on = f" on {mate.name.split()[0].lower()}" if mate else ""

    def helpful(time: str) -> list[str]:  # (healing, and buffs that can go on someone else: on the other one)
        return [f"/cast {k}{'' if k == 'detect magic' else on}" for k in combat._castable(state, time)
                if S.SPELLS[k]["kind"] == "heal" or k in combat.OTHER_BUFFS and not blind(state)
                or k == "detect magic" and blind(state)]
    bonus = helpful("bonus") if not enc.bonus_used else []
    action += helpful("action") if not enc.action_used else []
    out = [(part, cmds) for part, cmds in (("Action", action), ("Bonus action", bonus)) if cmds]
    return out + [("Done", ["/end"])]


def assist(state: GameState) -> list[Event]:
    """The Help action, for the other one: advantage on their next attack roll."""
    from . import actions
    enc, mate = state.encounter, other(state)
    if not mate:
        return [error("There's nobody to help.")]
    if not enc:
        return [error("You're not in a fight. (Out of one, tell the GM how you help.)")]
    if mate.hp <= 0:
        return [error(f"{mate.name} is down: heal them first.")]
    if blind(state):
        return [error(no_cameras(state))]
    err = actions.spend(state, "action")
    if err:
        return [error(err)]
    enc.other["helped"] = True  # (the other one's own turn fields, set aside while this one acts)
    return [Event("combat", f"🤝 {escape(state.character.name)} helps {escape(mate.name)}: advantage on their next "
                            "attack roll.", f"{state.character.name} helps {mate.name}: advantage on their next attack")]


def send(state: GameState, dice: Dice, name: str) -> list[Event]:
    """A healing potion (a med patch, in some worlds) from one of the pair to the other: their action (the
    Utilize action, as giving anyone a potion is), and the other one heals."""
    from . import actions
    from .data import equipment as E
    ch, mate = state.character, other(state)
    if not mate:
        return [error("There's nobody to send it to.")]
    item = ch.find_item(name)
    if (name or "").lower().strip() in ("potion", "a potion", "healing potion", ""):
        item = next((i for i in ch.inventory if (E.potion(i.name) or {}).get("heal") and "potion" in i.name), item)
    data = E.potion(item.name) if item else None
    if not item or not data or data.get("eat"):
        return [error(f"{ch.name} has no healing potion called '{name}'." if name else
                      f"{ch.name} has no healing potion.")]
    if mate.death.dead:
        return [error(f"{mate.name} is beyond a potion's help.")]
    if state.encounter:
        err = actions.spend(state, "action")
        if err:
            return [error(err)]
    ch.remove_item(item.name)
    r = dice.roll(data["heal"])
    events = [Event("roll", f"🧪 [b]{escape(ch.name)} sends {escape(mate.name)} a {escape(item.name)}[/b] · "
                            f"{r.detail()}", f"{ch.name} gives {mate.name} a {item.name}")]
    return events + heal_other(state, r.total)


def heal_other(state: GameState, amount: int) -> list[Event]:
    """The other of the pair regains HP (told about them, not to "you")."""
    from . import actions, voice
    with state.acting_as("partner" if state.acting == "hero" else "hero") as mate:
        return voice.about(actions.heal_player(state, amount), mate.name, mate.pronouns)


# ── A machine's body ────────────────────────────────────────────────────────

def ride(state: GameState, kind: str) -> list[Event]:
    """The partner, hacked into a machine: they fight through it from their next turn."""
    from . import combat
    ch, enc = state.character, state.encounter
    kind = body_kind(kind)
    b = BODIES[kind]
    hp = b["hp"] * ch.level
    n = len(enc.combatants) + 1
    a = combat.make_monster(kind, f"{ch.name}'s {kind}", f"body-{n}", custom={
        "ac": b["ac"], "hp": hp, "attack_bonus": 0, "damage": b["damage"], "damage_type": b["type"],
        "ranged": b["ranged"], "attack_name": b["attack"], "type": "construct",
        "size": "small" if kind == "drone" else "large" if kind == "heavy machine" else "medium"})
    a.ally, a.xp, a.range = True, 0, "close"
    a.flags["body"] = ["partner", 0]
    old = body(state)
    if old:
        old.status = "left"
    enc.combatants.insert(enc.turn + 1, a)
    return [Event("combat", f"🤖 [b]{escape(ch.name)} is in the {kind}![/b] They fight through it from their next "
                            f"turn: AC {b['ac']}, {hp} HP (only the machine gets hurt). [dim](/eject to leave it.)"
                            "[/dim]", f"{ch.name} rides {b['what']} (AC {b['ac']}, {hp} HP, {b['attack']} "
                                      f"{b['damage']} {b['type']}): from their next turn they fight through it; "
                                      "damage goes to the machine")]


def eject(state: GameState) -> list[Event]:
    """The partner leaves their machine, on their turn (free): backing up again."""
    a = body(state)
    if state.acting != "partner" or not a:
        return [error(f"{state.character.name} isn't in a machine.")]
    a.status = "fled"  # (out of the fight: nobody drives it now)
    return [Event("combat", f"[dim]{escape(state.character.name)} leaves the {a.kind}: backing up again.[/dim]",
                  f"{state.character.name} leaves the {a.kind} (backing up again)")]


def wrecked(state: GameState, a) -> list[Event]:
    a.status = "dead"
    name = state.the_partner.name if state.the_partner else "The partner"
    return [Event("combat", f"[b #f7768e]{escape(a.name)} is wrecked![/] {escape(name)} is thrown back out, unhurt, "
                            "to backing up.", f"{a.name} wrecked: {name} is backing up again (unhurt)")]


def body_attack(state: GameState, dice: Dice, t) -> list[Event]:
    """The partner's attack through their machine: its attack, with their own Intelligence and training."""
    from . import actions, combat, hacking
    ch, a = state.character, body(state)
    b = BODIES[a.kind]
    if t.range == "far" and not b["ranged"]:
        return [error(f"{t.name} is out of the {a.kind}'s reach (it hits up close).")]
    err = actions.spend(state, "attack")
    if err:
        return [error(err)]
    bonus = ch.mod("INT") + (ch.prof if hacking.trained(state, ch) else 0)
    helped = state.encounter.helped
    state.encounter.helped = False
    atk = {"name": b["attack"], "bonus": bonus, "damage": f"{b['damage']}{ch.mod('INT'):+d}" if ch.mod("INT")
           else b["damage"], "type": b["type"], "ranged": b["ranged"]}
    return combat._ally_attack(state, dice, a, t, atk, 1 if helped else 0)


def gm_text(state: GameState) -> str:
    if not state.the_partner:
        return ""
    from . import hacking
    lines = [("In every fight, each of the pair is either in it (attacks, can be attacked) or backing up (out of "
              "every enemy's reach; on their turns they only help: hacks, the Help action (assist), a healing potion "
              "or spell for the other, stepping in). You decide who's backing up when you start the fight, from the "
              "story (start_combat backing); either can step in or out on their turn (player_action step_in, "
              "step_out: their action). When the player pulls one of them back to let the other handle it, that's "
              "step_out, not a move.")]
    if hacking.on(state):
        kinds = "; ".join(f"{k}: {b['what']}, AC {b['ac']}, {b['hp']} HP per level" for k, b in BODIES.items())
        lines.append("Here the partner lives in the hero's handheld: in the real world they can't be in a fight "
                     "except through a machine's body, and in a network fight the human can only back up. To borrow "
                     "a machine in the scene, the partner hacks it (security open, effect ride, target the kind): "
                     f"{kinds}. Only the machine gets hurt; wrecked, they're backing up again (player_action eject "
                     "to leave it). So in the real world start fights with the partner backing up (never offer "
                     "them to step in: the app refuses), and in a network with the hero backing up (they can't "
                     "go in).")
        lines.append("Cameras: the one backing up in the real world sees the fight through cameras. Start a fight "
                     "with no_cameras true when there are none they can use (a back alley, an old building, an "
                     "ambush somewhere off the grid); then they can't shield or help (no /assist, no Shield of "
                     "Faith or Bless on the other), only heal (the med-band) and hack. Hacking the camera system "
                     "(effect cameras) or casting Detect Magic (Detect Signals) finds them and brings that back; if "
                     "a search by the hero turns up a hidden camera, set_scene cameras true.")
    return " ".join(lines)

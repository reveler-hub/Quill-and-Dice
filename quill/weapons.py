"""Magic weapons with powers (SRD 5.2.1, CC BY 4.0): a Flame Tongue's fire, a Vorpal Sword's 20, a Dancing Sword
flying on its own, magic ammunition. The weapons themselves are in data/items.ITEMS (`bases`, or `weapon` for a
staff or rod fought with); combat._resolve_player_attack calls in here at each step of an attack."""

from __future__ import annotations

from . import actions, rules
from .data import equipment as E
from .data import items as I
from .dice import Dice
from .encounter import Combatant
from .events import Event, error, info
from .rules import titled
from .state import GameState


def powers(ch, wname: str) -> tuple[str, dict] | None:
    """The magic weapon's key and data if its powers work for you now (attuned, if it needs it)."""
    found = I.magic_weapon(wname)
    if not found or (found[1].get("attune") and wname not in ch.attuned):
        return None
    return found


def daily(ch, key: str, power: str) -> bool:
    """Spend a once-a-day power (back at dawn: a long rest). False if it's been used."""
    if ch.charges_left(key, power) < 1:
        return False
    ch.charges[f"{key}: {power}"] = 0
    return True


def _ask(title: str, body: str, options: list[str], default: int = 0) -> int:
    return actions.choose(title, body, options, default)


# ── Before the roll ─────────────────────────────────────────────────────────

def before_roll(state: GameState, t: Combatant, wname: str, w: dict, ranged: bool, sources: list[int],
                why: list[str]) -> None:
    """Change the weapon's stats and the roll's Advantage for its powers (or a curse, or an oath)."""
    ch, enc = state.character, state.encounter
    found, magic = powers(ch, wname), I.magic_weapon(wname)
    if magic and not found:  # (not attuned: just a weapon)
        w["magic"] -= (I.weapon_of(wname) or ("", 0))[1]
    axe = next((n for n in ch.attuned if (I.find(n) or ("",))[0] == "berserker axe"), None)
    if axe and axe != wname:
        sources.append(-1)
        why.append("the berserker axe's curse")
    sworn = enc.get(enc.sworn) if enc.sworn else None
    if sworn and sworn.active and not (found and found[1].get("oath")):
        sources.append(-1)
        why.append("your sworn enemy lives")
    if t.kind in I.DEMONS and ch.cursed_by("curse_worn"):  # (Demon Armor's curse)
        sources.append(-1)
        why.append("your demon armor's curse")
    bane = ch.item_flag("elemental_bane")
    if bane and t.ctype == "elemental":  # (a Ring of Elemental Command)
        sources.append(1)
        why.append(f"your {bane[0]}")
    if not found:
        return
    key, data = found
    if key == "mace of smiting" and t.ctype == "construct":
        w["magic"] += 2
        why.append("+3 against a construct")
    if data.get("lightning") and "lightning" not in t.resist + t.immune:  # (a Javelin of Lightning)
        w["type"] = "lightning"
    if data.get("oath") and ranged and not (sworn and sworn.active) and ch.charges_left(wname, "oath") and _ask(
            "🏹 Oathbow", f"Swear {t.name} your sworn enemy? Against it: Advantage, its cover doesn't help, and 3d6 "
            "more damage; other weapons attack with Disadvantage while it lives.", ["Swear it", "Not this one"],
            default=1) == 0:
        enc.sworn = t.id
        ch.charges[f"{wname}: oath"] = 0  # (once it dies, a new one only after the next dawn)
    if data.get("oath") and ranged and enc.sworn == t.id:
            sources.append(1)
            why.append("sworn enemy")
    if data.get("defender") and enc.is_player_turn and enc.once_per_turn("defender"):
        top = w["magic"]
        pick = _ask("🛡 Defender", f"Move some of the Defender's +{top} to your AC until your next turn?",
                    [f"Keep +{top} to hit and damage"] + [f"+{n} AC (+{top - n} to hit)" for n in range(1, top + 1)])
        enc.defender_ac = pick
        w["magic"] -= pick
        if pick:
            why.append(f"+{pick} AC from the Defender")


def ignores_cover(state: GameState, t: Combatant, wname: str) -> bool:
    """An Oathbow's shot at its sworn enemy: half and three-quarters cover don't help it."""
    found = powers(state.character, wname)
    return bool(found and found[1].get("oath") and state.encounter.sworn == t.id)


# ── Damage on a hit ─────────────────────────────────────────────────────────

def extra_damage(state: GameState, dice: Dice, t: Combatant, wname: str, w: dict, r,
                 ranged: bool) -> tuple[list[dict], list[Event]]:
    """The weapon's extra damage on a hit, as damage parts, and what spending a charge on it says."""
    ch, enc = state.character, state.encounter
    found = powers(ch, wname)
    parts: list[dict] = []
    events: list[Event] = []
    from .finale import flames
    if flames(ch) and not ranged and wname == ch.weapon:  # (a Helm of Brilliance's fire opal)
        parts.append({"expr": "1d6", "type": "fire", "label": "helm's flames"})
    if not found:
        return parts, events
    key, data = found
    for expr, kind, vs, label in data.get("extra", []):
        if vs is None or t.ctype in vs:
            parts.append({"expr": expr, "type": w["type"] if kind == "weapon" else kind, "label": label})
    if key == "flame tongue" and ch.choices.get("ablaze") == wname:
        parts.append({"expr": "2d6", "type": "fire", "label": "flame tongue"})
    if key == "rod of lordly might" and (I.find(wname) or ("", None))[1] in ("longsword", "shortsword"):
        parts.append({"expr": "2d6", "type": "fire", "label": "fiery blade"})
    if key == "dwarven thrower" and ranged:
        parts.append({"expr": "2d8" if t.ctype == "giant" else "1d8", "type": "force", "label": "dwarven thrower"})
    if data.get("oath") and enc.sworn == t.id and ranged:
        parts.append({"expr": "3d6", "type": "piercing", "label": "sworn enemy"})
    n = r.natural
    if data.get("crit") == "smiting" and n == 20:
        parts.append({"expr": "14" if t.ctype == "construct" else "7", "type": "bludgeoning", "label": "smiting"})
    if data.get("crit") == "life stealing" and n == 20 and t.ctype not in ("construct", "undead"):
        parts.append({"expr": "15", "type": "necrotic", "label": "life stealing"})
    if data.get("crit") == "sharpness" and n == 20:
        parts.append({"expr": "14", "type": "slashing", "label": "sharpness"})
    if data.get("hit") == "striking" and not ranged and ch.charges_left(wname):
        most = min(3, ch.charges_left(wname))
        pick = _ask("✨ Staff of Striking", f"Spend charges for 1d6 force damage each? ({ch.charges_left(wname)} left)",
                    [f"{k} charge{'s' if k > 1 else ''}" for k in range(1, most + 1)] + ["None"])
        if pick < most:
            spent = pick + 1
            ch.charges[wname] = ch.charges_left(wname) - spent
            parts.append({"expr": f"{spent}d6", "type": "force", "label": "staff of striking"})
            events += _crumble(state, dice, key, wname)
    if data.get("hit") == "withering" and not ranged and ch.charges_left(wname) and _ask(
            "✨ Staff of Withering", f"Spend a charge for 2d10 necrotic damage and a weakening curse? "
            f"({ch.charges_left(wname)} left)", ["Spend one", "No"]) == 0:
        ch.charges[wname] = ch.charges_left(wname) - 1
        parts.append({"expr": "2d10", "type": "necrotic", "label": "withering", "withering": True})
    if data.get("hit") == "thunder and lightning" and not ranged:
        options = [o for o, p in (("Lightning: 2d6 lightning", "lightning"), ("Thunder: stun it", "thunder"),
                                  ("Both (your bonus action)", "both")) if ch.charges_left(key, p)
                   and (p != "both" or not enc.bonus_used)]
        if options:
            pick = _ask("⚡ Staff of Thunder and Lightning", "Use one of its powers on this hit (each once a day)?",
                        options + ["Neither"], default=len(options))
            choice = options[pick].split(":")[0].split(" ")[0].lower() if pick < len(options) else ""
            if choice == "both":
                enc.bonus_used = True
            if choice:
                ch.charges[f"{key}: {choice}"] = 0
            if choice in ("lightning", "both"):
                parts.append({"expr": "2d6", "type": "lightning", "label": "lightning"})
            if choice in ("thunder", "both"):
                parts.append({"expr": "0", "type": "thunder", "label": "thunder", "stun": True})
    return parts, events


def _crumble(state: GameState, dice: Dice, key: str, wname: str) -> list[Event]:
    """A staff's last charge: a 1 on a d20 and its magic is gone."""
    ch = state.character
    if ch.charges_left(wname) or not I.ITEMS[key].get("crumble"):
        return []
    r = dice.roll("1d20")
    if r.total != 1:
        return [info(f"   [dim]The {titled(key)}'s last charge · d20 {r.total}: it holds.[/dim]")]
    ch.remove_item(wname)
    ch.add_item("quarterstaff")
    if ch.weapon in (wname, None):
        ch.weapon = "quarterstaff"
    return [info(f"   The {titled(key)}'s last charge · d20 1: its magic is gone, and it's a plain quarterstaff.",
                 f"PC's {key} lost its magic (now a quarterstaff)")]


# ── After the damage ────────────────────────────────────────────────────────

def after_hit(state: GameState, dice: Dice, t: Combatant, wname: str, r, ranged: bool, parts: list[dict],
              totals: dict[str, int], dealt: bool, shot: str = "") -> list[Event]:
    """What the weapon (or the ammunition) does once its damage is in: saves, conditions, a head cut off."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    events: list[Event] = []
    slaying = I.ammo_of(shot) if shot else None
    if slaying and slaying[2] and dealt and t.active and t.ctype == slaying[2]:
        ev, ok = C._monster_save(dice, t, "CON", 17, magic=True)
        hurt = dice.roll("6d10")
        amt = hurt.total // 2 if ok else hurt.total
        events += [Event("roll", f"   🏹 Ammunition of slaying ({slaying[2]})!"), ev,
                   Event("roll", f"   🎲 Force · {hurt.detail()}" + (" (halved)" if ok else ""))]
        events += C.damage_monster(state, dice, t, {"force": amt})
    found = powers(ch, wname)
    if not found:
        return events
    key, data = found
    hit, crit = data.get("hit"), data.get("crit")

    def save(ability: str, dc: int) -> bool:
        ev, ok = C._monster_save(dice, t, ability, dc, magic=True)
        events.append(ev)
        return ok

    def say(text: str, gm: str) -> None:
        events.append(Event("combat", text, gm))

    if crit == "life stealing" and r.natural == 20 and t.ctype not in ("construct", "undead"):
        gained = 0 if "necrotic" in t.immune else 7 if "necrotic" in t.resist else 15
        if gained:
            events += actions.gain_temp_hp(state, gained, titled(key))
    if crit == "sharpness" and r.natural == 20 and t.active:
        t.flags["exhausted"] = ["exhausted", t.flags.get("exhausted", ["", 0])[1] + 1]
        say(f"   [#e0af68]{t.name} is worn down: 1 Exhaustion level.[/]", f"{t.name}: 1 Exhaustion level (sharpness)")
    if crit == "vorpal" and r.natural == 20 and t.active:
        events += _vorpal(state, dice, t)
    if crit == "smiting" and r.natural == 20 and t.active and t.ctype == "construct" and t.hp <= 25:
        say(f"[b #9ece6a]💥 The mace shatters {t.name}![/]", f"{t.name} destroyed (Mace of Smiting)")
        events += _slay(state, t)
    if crit == "nine lives" and r.natural == 20 and t.active and t.hp < 100 and ch.charges_left(wname):
        auto = t.ctype in ("construct", "undead")
        if auto:
            events.append(Event("roll", f"   {t.name} can't have its life torn out ({t.ctype})."))
        elif not save("CON", 15):
            ch.charges[wname] = ch.charges_left(wname) - 1
            say(f"[b #9ece6a]☠ The Nine Lives Stealer tears out {t.name}'s life![/] [dim]({ch.charges_left(wname)} "
                f"charges left)[/dim]", f"{t.name} slain (Nine Lives Stealer, {ch.charges_left(wname)} charges left)")
            events += _slay(state, t)
    if (crit == "giants bane" and r.natural == 20 and t.active and t.ctype == "giant" and _giants_might(ch)
            and not save("CON", 17)):
        say(f"[b #9ece6a]☠ The hammer's blow kills {t.name} outright![/]", f"{t.name} dies (Giants' Bane)")
        events += _slay(state, t)
    if not t.active:
        return events
    if hit == "venom" and int(ch.choices.get("venom", -1)) >= state.clock:
        ch.choices.pop("venom", None)
        if not save("CON", 15):
            hurt = dice.roll("2d10")
            events.append(Event("roll", f"   🐍 Poison · {hurt.detail()}"))
            events += C.damage_monster(state, dice, t, {"poison": hurt.total})
            if t.active and C._add_condition(t, "poisoned", 10):
                say(f"   [#e0af68]{t.name} is poisoned for a minute.[/]", f"{t.name} poisoned (Dagger of Venom)")
        else:
            say("   [dim]The poison is wiped away without taking hold.[/dim]", "Venom resisted")
    if hit == "giant slayer" and t.ctype == "giant" and not save("STR", 15) and C._add_condition(t, "prone"):
        say(f"   [#e0af68]{t.name} crashes to the ground: prone.[/]", f"{t.name} prone (Giant Slayer)")
    if hit == "disruption" and t.ctype in ("fiend", "undead") and t.hp <= 25:
        if not save("WIS", 15):
            say(f"[b #9ece6a]✨ The mace's light destroys {t.name}![/]", f"{t.name} destroyed (Mace of Disruption)")
            events += _slay(state, t)
        elif C._add_condition(t, "frightened", 1):
            say(f"   [#e0af68]{t.name} is frightened until the end of your next turn.[/]", f"{t.name} frightened")
    if hit == "wounding" and "unhealing" not in t.flags and not save("CON", 15):
        t.flags["unhealing"] = ["spell", key]
        t.save_ends["unhealing"] = ["CON", 15, key]
        say(f"   [#e0af68]{t.name}'s wound won't close: it can't heal until it shakes it off.[/]",
            f"{t.name} can't regain HP (Sword of Wounding; CON 15 at the end of its turns)")
    if any(p.get("withering") for p in parts) and t.active and not save("CON", 15):
        for ab in ("str", "con"):
            t.flags[f"curse:{ab}"] = ["rounds", enc.round + 600]
        say(f"   [#e0af68]{t.name} withers: Disadvantage on Strength and Constitution checks and saves for an "
            "hour.[/]", f"{t.name}: Disadvantage on STR and CON checks and saves for an hour (Staff of Withering)")
    if any(p.get("stun") for p in parts) and t.active and not save("CON", 17) and C._add_condition(t, "stunned", 1):
        say(f"   [#e0af68]Thunder cracks: {t.name} is stunned until the end of your next turn.[/]",
            f"{t.name} stunned (staff's Thunder)")
    if key == "hammer of thunderbolts" and ranged:
        say("   ⚡ [b]The hammer unleashes a thunderclap![/]", "Hammer of Thunderbolts thunderclap")
        for m in [t] + [e for e in enc.active_enemies() + enc.active_allies()  # (allies near it too)
                        if e is not t and e.range == t.range]:
            ev, ok = C._monster_save(dice, m, "CON", 17, magic=True)
            events.append(ev)
            if not ok and C._add_condition(m, "stunned", 1):
                say(f"   [#e0af68]{m.name} is stunned until the end of your next turn.[/]", f"{m.name} stunned")
    if hit == "lordly" and not ranged:
        events += _lordly(state, dice, t, key)
    return events


def _lordly(state: GameState, dice: Dice, t: Combatant, key: str) -> list[Event]:
    """A Rod of Lordly Might's once-a-day powers on a hit: Drain Life or Paralyze."""
    from . import combat as C
    ch = state.character
    options = [o for o, p in (("Drain Life: 4d6 necrotic, you heal half", "drain life"),
                              ("Paralyze it", "paralyze")) if ch.charges_left(key, p)]
    if not options:
        return []
    pick = _ask("👑 Rod of Lordly Might", "Use one of its powers on this hit (each once a day)?",
                options + ["Neither"], default=len(options))
    if pick >= len(options):
        return []
    power = "drain life" if options[pick].startswith("Drain") else "paralyze"
    ch.charges[f"{key}: {power}"] = 0
    ev, ok = C._monster_save(dice, t, "CON", 17, magic=True)
    events = [ev]
    if ok:
        return events
    if power == "drain life":
        hurt = dice.roll("4d6")
        events.append(Event("roll", f"   💀 Drain Life · {hurt.detail()} necrotic"))
        events += C.damage_monster(state, dice, t, {"necrotic": hurt.total})
        return events + actions.heal_player(state, hurt.total // 2)
    if C._add_condition(t, "paralyzed", 10):
        t.save_ends["paralyzed"] = ["CON", 17, key]
        events.append(Event("combat", f"   [#e0af68]{t.name} is paralyzed (it tries again each turn).[/]",
                            f"{t.name} paralyzed (Rod of Lordly Might; CON 17 at the end of its turns)"))
    return events


def _vorpal(state: GameState, dice: Dice, t: Combatant) -> list[Event]:
    """A Vorpal Sword's 20: off with its head, unless it has none to lose (30 more damage instead)."""
    from . import combat as C
    headless = (t.ctype in ("ooze", "elemental", "plant") or "slashing" in t.immune or t.size == "gargantuan"
                or "hydra" in t.kind or "headless" in t.traits)
    if not headless and t.resist_left > 0:
        t.resist_left -= 1
        events = [Event("combat", f"   [#e0af68]{t.name} twists away from the killing stroke (Legendary "
                                  "Resistance).[/]", f"{t.name} uses Legendary Resistance against the Vorpal Sword")]
        headless = True
    else:
        events = []
    if headless:
        return events + [Event("roll", "   ⚔ Vorpal: 30 more slashing damage")] + C.damage_monster(
            state, dice, t, {"slashing": 30})
    events.append(Event("combat", f"[b #9ece6a]⚔ The Vorpal Sword takes off {t.name}'s head![/]",
                        f"Vorpal Sword beheads {t.name}"))
    return events + _slay(state, t)


def _slay(state: GameState, t: Combatant) -> list[Event]:
    """It dies outright, whatever its HP (a head cut off, its life torn out)."""
    from . import combat as C
    t.hp, t.status = 0, "dead"
    t.conditions = [c for c in t.conditions if c != "unconscious"]
    return C._monster_gone(state, t)


def _giants_might(ch) -> bool:
    """Attuned to a Belt of Giant Strength or Gauntlets of Ogre Power too (a Hammer of Thunderbolts' extras)."""
    return any(k in ("belt of giant strength", "gauntlets of ogre power") for k, _, _ in ch.magic_items())


# ── Magic ammunition ────────────────────────────────────────────────────────

def ammo_left(ch, ammo: str) -> bool:
    """Any of this ammunition, plain or magic ('arrows +1', 'arrows of slaying (dragon)')."""
    return bool(ch.find_item(ammo)) or any((I.ammo_of(i.name) or ("",))[0] == ammo for i in ch.inventory)


def pick_ammo(ch, ammo: str, t: Combatant) -> str:
    """The shot to take: slaying ammunition made for this target, then the best magic, then plain."""
    magic = [(i.name, I.ammo_of(i.name)) for i in ch.inventory]
    magic = [(n, a) for n, a in magic if a and a[0] == ammo]
    slayer = next((n for n, a in magic if a[2] == t.ctype), None)
    if slayer:
        return slayer
    best = max((a[1], n) for n, a in magic) if magic else (0, "")
    plain = any(i.name == ammo for i in ch.inventory)  # (find_item would take "arrows +1" for arrows)
    return best[1] if best[0] or not plain else ammo


# ── /use: a weapon's own powers ─────────────────────────────────────────────

def weapon_power(state: GameState, dice: Dice, name: str, what: str = "", target: str | None = None) \
        -> list[Event] | None:
    """Use a magic weapon's power (/use flame tongue). None if the item has no power to use."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    item = ch.find_item(name)
    found = I.magic_weapon(item.name) if item else None
    if not found or not found[1].get("power"):
        return None
    key, data = found
    if data.get("attune") and item.name not in ch.attuned:
        return [error(f"The {titled(item.name)} has to be attuned to first (/attune).")]
    power, what = data["power"], what.strip().lower()

    def spend(kind: str) -> str | None:
        return actions.spend(state, kind) if enc else None

    if power == "ignite":
        lit = ch.choices.get("ablaze") == item.name
        if ch.weapon != item.name:
            return [error(f"Ready the {item.name} first (/equip {item.name}).")]
        err = spend("bonus")
        if err:
            return [error(err)]
        if lit:
            ch.choices.pop("ablaze")
            return [info(f"🔥 The flames along your {titled(item.name)} go out.", f"PC's {key} goes out")]
        ch.choices["ablaze"] = item.name
        return [info(f"🔥 You speak the command word and flames roar along your {titled(item.name)}: 2d6 more fire "
                     "damage on a hit, and light 40 feet around.", f"PC's {key} bursts into flame")]
    if power == "button":
        forms = {"mace": "", "longsword": "longsword", "sword": "longsword", "shortsword": "shortsword",
                 "battleaxe": "battleaxe", "axe": "battleaxe", "spear": "spear", "normal": ""}
        if what == "terrify":
            return _terrify(state, dice, key, "WIS", 17, daily_power="terrify")
        if what not in forms:
            return [error("Press which button? /use rod of lordly might longsword, shortsword, battleaxe, spear or mace "
                          "(or terrify). Its ladder, ram and compass are the GM's: just say what you do.")]
        form = forms[what]
        new = f"{key} ({form})" if form else key
        if new == item.name:
            return [error(f"It's already a {form or 'mace'}.")]
        err = spend("bonus")
        if err:
            return [error(err)]
        _rename(ch, item.name, new)
        blade = form in ("longsword", "shortsword")
        shape = ("flaming " if blade else "") + (form or "mace")
        gets = "2d6 fire on a hit" if blade else "+3"
        return [info(f"👑 Click: the rod becomes a {shape} ({gets}).", f"PC's rod of lordly might is now a {shape} "
                                                                       f"({gets})")]
    if not enc and power not in ("venom", "thunder"):
        return [error(f"The {titled(item.name)}'s power is for a fight.")]
    if power == "venom":
        err = None if ch.charges_left(key, "venom") else "The dagger's poison is spent until dawn (a long rest)."
        err = err or spend("bonus")
        if err:
            return [error(err)]
        daily(ch, key, "venom")
        ch.choices["venom"] = state.clock + 1
        return [info("🐍 Poison beads along the blade: the next creature it hits in the next minute makes a DC 15 "
                     "Constitution save or takes 2d10 poison damage and is poisoned.", "PC coats the dagger of venom")]
    if power in ("speed", "dance"):
        t = C._target(state, target or (enc.get(enc.last_target).name if enc.get(enc.last_target) else None))
        if isinstance(t, Event):
            return [t]
        if power == "speed" and t.range != "close":
            return [error(f"{t.name} is out of reach of your scimitar.")]
        err = spend("bonus")
        if err:
            return [error(err)]
        tag = "bonus action"
        if power == "dance":
            enc.dancing = (enc.dancing or 4) - 1
            tag = "dancing" + ("" if enc.dancing else ", its last: it flies back to you")
        enc.last_target = t.id
        return C._resolve_player_attack(state, dice, t, item.name, False, tag=tag) + C._check_end(state)
    if power == "terror":
        if not ch.charges_left(item.name):
            return [error("The mace has no charges left (1d3 come back at dawn).")]
        return _terrify(state, dice, key, "WIS", 15, charge=item.name)
    if power == "bolt":  # (a 5-foot line to the target: the target first, then anyone else in it, with commas)
        line: list[Combatant] = []
        for query in [q.strip() for q in (target or "").split(",") if q.strip()][:LINE_MOST] or [None]:
            t = C._target(state, query)
            if isinstance(t, Event):
                return [t]
            if t not in line:
                line.append(t)
        if not ch.charges_left(key, "bolt"):
            return [error("The javelin's lightning is spent until dawn (a long rest).")]
        err = spend("attack")
        if err:
            return [error(err)]
        daily(ch, key, "bolt")
        caught = f" It crackles through {', '.join(t.name for t in line[1:])} on the way." if line[1:] else ""
        return _blast(state, dice, line, "DEX", 13, "4d6", "lightning",
                      f"⚡ The javelin becomes a bolt of lightning at {line[0].name}!{caught} Then it's back in "
                      "your hand.")
    if power == "thunder":
        quake = what == "earthquake"
        if quake and not ch.charges_left(key, "earthquake"):
            return [error("The earthquake is spent until dawn (a long rest).")]
        err = spend("action")
        if err:
            return [error(err)]
        if not enc:
            if quake:
                daily(ch, key, "earthquake")
            return [info("You strike the club against the ground: " + ("the earth heaves and cracks open around you."
                                                                       if quake else "a clap of thunder booms out."),
                         f"PC uses the thunderous greatclub ({'earthquake' if quake else 'clap'}) outside a fight")]
        if quake:
            daily(ch, key, "earthquake")
            return _topple(state, dice, enc.active_enemies() + enc.active_allies(), "DEX", 20,  # (allies too)
                           "🌋 The ground heaves and splits!", quake=True)
        return _topple(state, dice, enc.close_enemies(), "STR", 15, "💥 A clap of thunder bursts from the club!")
    if power == "storm":
        if what.startswith("lightning"):
            t = C._target(state, target or what[9:].strip() or None)
            if isinstance(t, Event):
                return [t]
            if not ch.charges_left(key, "lightning strike"):
                return [error("Lightning Strike is spent until dawn (a long rest).")]
            err = spend("action")
            if err:
                return [error(err)]
            daily(ch, key, "lightning strike")
            return _blast(state, dice, [t], "DEX", 17, "9d6", "lightning", "⚡ A bolt of lightning leaps from the staff!")
        if what == "thunderclap":
            if not ch.charges_left(key, "thunderclap"):
                return [error("Thunderclap is spent until dawn (a long rest).")]
            err = spend("action")
            if err:
                return [error(err)]
            daily(ch, key, "thunderclap")
            return _blast(state, dice, enc.active_enemies() + enc.active_allies(), "CON", 17, "2d6", "thunder",
                          "💥 The staff booms with thunder!", condition="deafened")
        return [error("Which power? /use staff of thunder and lightning lightning <target>, or thunderclap.")]
    return None


def _rename(ch, old: str, new: str) -> None:
    """A weapon that changes shape (a Rod of Lordly Might): its name in the pack, attunement and hand follow."""
    item = ch.find_item(old)
    item.name = new
    ch.attuned = [new if n == old else n for n in ch.attuned]
    if ch.weapon == old:
        ch.weapon = new


def _terrify(state: GameState, dice: Dice, key: str, ability: str, dc: int, charge: str = "",
             daily_power: str = "") -> list[Event]:
    """A wave of terror (a Mace of Terror, a Rod of Lordly Might's Terrify): enemies within 30 feet save or are
    frightened for a minute, saving again at the end of each of their turns."""
    from . import combat as C
    ch, enc = state.character, state.encounter
    if not enc:
        return [error("That's for a fight.")]
    if daily_power and not ch.charges_left(key, daily_power):
        return [error(f"Its {daily_power.title()} is spent until dawn (a long rest).")]
    err = actions.spend(state, "action")
    if err:
        return [error(err)]
    if charge:  # (the item's name: its charges)
        ch.charges[charge] = ch.charges_left(charge) - 1
    if daily_power:
        daily(ch, key, daily_power)
    events = [Event("combat", f"😱 A wave of terror rolls out from your {titled(key)}!", f"PC uses the {key}'s terror")]
    near = enc.active_enemies() + (enc.active_allies() if daily_power == "terrify" else [])  # (a Rod of Lordly
    for m in near:  # Might frightens every creature it can see; far is about 30 feet off: all within the wave)
        ev, ok = C._monster_save(dice, m, ability, dc, magic=True)
        events.append(ev)
        if not ok and C._add_condition(m, "frightened", 10):
            m.save_ends["frightened"] = [ability, dc, key]
            events.append(Event("combat", f"   [#e0af68]{m.name} is frightened and flees from you.[/]",
                                f"{m.name} frightened ({ability} {dc} at the end of its turns)"))
    return events + C._check_end(state)


LINE_MOST = 4  # (a Javelin of Lightning's bolt: its target and up to three others in the line)


def _blast(state: GameState, dice: Dice, targets: list[Combatant], ability: str, dc: int, expr: str, kind: str,
           text: str, condition: str = "") -> list[Event]:
    """Damage with a save for half (and a condition on a failure, for a minute)."""
    from . import combat as C
    events = [Event("combat", text, text)]
    hurt = dice.roll(expr)
    events.append(Event("roll", f"   🎲 {kind.title()} · {hurt.detail()}"))
    for t in targets:
        ev, ok = C._monster_save(dice, t, ability, dc, magic=True)
        events.append(ev)
        dealt = hurt.total // 2 if ok else hurt.total
        events += C.damage_ally(state, dice, t, dealt, kind) if t.ally else C.damage_monster(state, dice, t,
                                                                                             {kind: dealt})
        if condition and not ok and t.active and C._add_condition(t, condition, 10):
            events.append(Event("combat", f"   [#e0af68]{t.name} is {condition} for a minute.[/]",
                                f"{t.name} {condition}"))
    return events + C._check_end(state)


def _topple(state: GameState, dice: Dice, targets: list[Combatant], ability: str, dc: int, text: str,
            quake: bool = False) -> list[Event]:
    """A Thunderous Greatclub's clap (or earthquake): a save or prone (and an earthquake shakes concentration)."""
    from . import combat as C
    events = [Event("combat", text, text)]
    for t in targets:
        if t.aloft:
            continue
        ev, ok = C._monster_save(dice, t, ability, dc, magic=True)
        events.append(ev)
        if not ok and C._add_condition(t, "prone"):
            events.append(Event("combat", f"   [#e0af68]{t.name} is knocked prone.[/]", f"{t.name} prone"))
        if quake and t.concentrating:
            ev, ok = C._monster_save(dice, t, "CON", 20)
            events.append(ev)
            if not ok:
                events.append(Event("combat", f"   [#e0af68]{t.name} loses its {t.concentrating}.[/]",
                                    f"{t.name} loses concentration"))
                t.concentrating = ""
    return events + C._check_end(state)


# ── Defence ─────────────────────────────────────────────────────────────────

def defender_ac(state: GameState) -> int:
    """AC moved from a Defender's bonus this turn, while you hold it."""
    ch, enc = state.character, state.encounter
    found = powers(ch, ch.weapon) if ch.weapon else None
    return enc.defender_ac if found and found[1].get("defender") else 0


def deflect(state: GameState, total: int, ac: int, crit: bool) -> int:
    """A Quarterstaff of the Acrobat twirls (your reaction, once a short rest): +5 AC against a hit that would then
    miss. Returns the AC bonus (0 if it isn't used)."""
    ch, enc = state.character, state.encounter
    found = powers(ch, ch.weapon) if ch.weapon else None
    bonus = found[1].get("deflect", 0) if found else 0
    if not bonus or crit or enc.reaction_used or total >= ac + bonus or not ch.charges_left(found[0], "deflect"):
        return 0
    if rules.cannot_act(ch.conditions):
        return 0
    enc.reaction_used = True
    ch.charges[f"{found[0]}: deflect"] = 0
    return bonus


# ── Guns: Reload N ──────────────────────────────────────────────────────────

def magazine(wname: str | None) -> int:
    """How many shots a gun holds (its Reload N), or 0 for anything else."""
    return int((E.weapon(wname or "") or {}).get("reload", 0))


def shots_left(ch, wname: str) -> int:
    n = magazine(wname)
    return n - min(n, ch.fired.get(E.split_magic(wname)[0], 0))


def fire(ch, wname: str) -> None:
    if magazine(wname):
        base = E.split_magic(wname)[0]
        ch.fired[base] = ch.fired.get(base, 0) + 1


def reload_gun(ch, wname: str) -> int:
    """Fill a gun again: the shots it took."""
    took = magazine(wname) - shots_left(ch, wname)
    ch.fired.pop(E.split_magic(wname)[0], None)
    return took


def reload_all(ch) -> list[str]:
    """After a fight, there's time to reload every gun: the ones reloaded."""
    done = [g for g in ch.fired if ch.fired[g]]
    ch.fired.clear()
    return done

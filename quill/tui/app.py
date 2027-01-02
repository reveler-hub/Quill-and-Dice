"""The terminal interface. It shows the game state and sends commands to the engine."""

from __future__ import annotations

import asyncio
import contextlib
import os
import random
import re
import signal
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from rich.console import Group
from rich.errors import MarkupError
from rich.markup import escape, render
from rich.padding import Padding
from rich.table import Table
from rich.text import Text
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.markup import MarkupError as TextualMarkupError
from textual.markup import to_content
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, Footer, Input, Label, ProgressBar, Static, TextArea

from .. import (
    __version__,
    actions,
    backup,
    browser,
    bug_log,
    chatgpt_login,
    combat,
    commands,
    creation,
    gm_local,
    naming,
    rules,
    settings,
    spellbook,
    stories,
    updates,
    upgrades,
    worlds,
)
from .. import weapons as W
from ..character import (
    BACKSTORY_MAX,
    PREMADES,
    PRONOUNS,
    Character,
    clean_backstory,
    clean_pronouns,
    premade,
)
from ..data import equipment as E
from ..data import origins as O
from ..data import spells as S
from ..dice import Dice
from ..events import Event, error
from ..gm import (
    MODEL_NAMES,
    GameMaster,
    TurnResult,
    api_key_available,
    api_key_source,
    make_game_master,
    offline_reason,
)
from ..gm_gemini import FREE_TIER_NOTE
from ..gm_gemini import check_key as gemini_check_key
from ..gm_gemini import key_source as gemini_key_source
from ..gm_gemini import save_tier as gemini_save_tier
from ..rules import titled
from ..state import (
    NOTES_MAX,
    OLD_SAVE_DIR,
    SAVE_DIR,
    GameState,
    move_old_saves,
    save_path_for,
)
from . import dice_art, dice_wire

PEOPLE_SHOWN = 6  # people listed in the side panel (/people lists them all, with why)
ICONS = {"weapon": "⚔", "armor": "🛡", "shield": "🛡", "consumable": "🧪", "throwable": "🏺", "scroll": "📜",
         "gear": "•"}


def gm_markup(text: str) -> str:
    """Make Claude's prose safe for Rich markup, turning *emphasis* into italics."""
    return re.sub(r"\*([^*\n]+)\*", r"[i]\1[/i]", escape(text.strip()))


ORDER_LABELS = {"focus": "focus", "guard": "guards you", "hold": "holds", "back": "stays back"}  # (a companion's
# standing order, in the side panel)


def _short(name: str, width: int = 13) -> str:
    """Fit a name in the sidebar, keeping a trailing number: 'Goblin Warrior 12' -> 'Goblin Warr…12'."""
    if len(name) <= width:
        return name
    head, _, num = name.rpartition(" ")
    if head and num.isdigit():
        return head[: width - len(num) - 1].rstrip() + "…" + num
    return name[: width - 1] + "…"


def _ordinal(n: int) -> str:
    """1 -> '1st', 2 -> '2nd', 11 -> '11th'."""
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _combat_row(mark: str, name: str, place: str, health: str) -> Table:
    """One line of the combat list: the name gets all the room on the left (cut with … only if it must be);
    the turn order and health sit in fixed columns against the right edge."""
    row = Table.grid(expand=True, padding=(0, 1))
    row.add_column(width=1, no_wrap=True)
    row.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
    row.add_column(width=4, justify="right", no_wrap=True)
    row.add_column(width=11, no_wrap=True)
    row.add_row(mark, Text.from_markup(name), Text.from_markup(f"[dim]{place}[/dim]") if place else "",
                Text.from_markup(health))
    return row


def _bar(ratio: float, width: int = 5) -> str:
    full = max(0, min(width, round(ratio * width)))
    if ratio > 0:  # (alive shows at least one box: a goblin on 1 HP of 10 isn't drawn as dead)
        full = max(full, 1)
    return "■" * full + "□" * (width - full)


class CharacterSheet(VerticalScroll):
    def __init__(self, state: GameState):
        super().__init__()
        self.state = state
        self.border_title = "Character"

    def compose(self) -> ComposeResult:
        c = self.state.character
        partnered = self.state.partner is not None  # (the other one of the pair, whichever this is)
        self.border_title = ((naming.partners_named("Partner") if self.state.acting == "partner" else "Hero")
                             if partnered else "Character")
        self.border_subtitle = "F3 flips" if partnered and not self.state.encounter else ""  # (a fight: each turn's)
        yield Static(f"[b]{escape(c.name)}[/b]", classes="char-name")
        if c.pronouns:
            yield Static(escape(c.pronouns), classes="muted")
        yield Static(escape(c.summary_line), classes="muted")

        temp = f" [#7dcfff]+{c.temp_hp} temp[/]" if c.temp_hp else ""
        yield Static(f"[b]HP[/b]  {c.hp} / {c.hp_max}{temp}", classes="stat-label")
        hp = ProgressBar(total=c.hp_max, show_eta=False, show_percentage=False, id="hp-bar")
        hp.progress = c.hp
        yield hp
        if c.raging:  # (up top: it changes every hit)
            yield Static(f"🔥 [b #f7768e]Raging[/] [dim]+{c.rage_damage} damage[/dim]", classes="row")

        if c.xp_next:
            yield Static(f"[b]XP[/b]  {c.xp} / {c.xp_next}", classes="stat-label")
            xp = ProgressBar(total=c.xp_next, show_eta=False, show_percentage=False, id="xp-bar")
            xp.progress = c.xp
            yield xp

        with Horizontal(classes="badges"):
            for label, val in [("AC", c.ac), ("INIT", f"{c.initiative:+d}"),
                               ("PROF", f"+{c.prof}"), ("HD", f"{c.hit_dice}/{c.level}")]:
                yield Static(f"[dim]{label}[/dim]\n[b]{val}[/b]", classes="badge")

        yield Static("/ABILITIES", classes="section-title")
        for row in (rules.ABILITIES[:3], rules.ABILITIES[3:]):
            with Horizontal(classes="abilities"):
                for ab in row:
                    star = "[#e0af68]•[/]" if ab in c.save_profs else " "
                    yield Static(f"[dim]{ab}[/dim]{star}\n[b]{c.mod(ab):+d}[/b]\n[dim]{c.score(ab)}[/dim]",
                                 classes="ability")

        yield Static("/SKILLS", classes="section-title")
        for skill in c.trained_skills:
            yield Static(f"[#e0af68]•[/] {titled(skill):<16} [b]{c.skill_bonus(skill):+d}[/b]", classes="row")
        if c.upgrades or self.state.acting == "partner":  # (a partner: code, upgraded)
            yield Static(f"/UPGRADES [dim]{len(c.upgrades)}/{upgrades.slots(c)}[/dim]", classes="section-title")
            for up in c.upgrades:
                yield Static(f"[#7dcfff]💾[/] {escape(upgrades.shown(up))}", classes="row")

        res = c.resources()
        # (a feat with uses, like Magic Initiate's free spell, is already a line above: listed once)
        feats = [f for f in c.feats if not any(f.startswith(name) for name, *_ in res)]
        if res or c.heroic_inspiration or c.masteries or feats:
            yield Static("/FEATURES", classes="section-title")
            # (the dots start one space past the longest name, so they all line up: at least under the skill bonuses)
            said = {name: naming.in_text(titled(name)) for name, *_ in res}  # (a setting's words: "Code Recovery")
            pad = min(20, max([19] + [len(n) for n in said.values()]))
            for name, left, mx in res:
                uses = (f"[b #7aa2f7]{left}[/][dim]/{mx}[/dim]" if mx > 6  # (a pool: Lay on Hands, sorcery points)
                        else f"[b #7aa2f7]{'● ' * left}[/][dim]{'○ ' * (mx - left)}[/dim]")
                yield Static(f"{said[name]:<{pad}} {uses}", classes="row")
            if c.heroic_inspiration:
                armed = " [dim](ready)[/dim]" if c.inspiration_armed else ""
                yield Static(f"[#e0af68]✦ Heroic Inspiration[/]{armed}", classes="row")
            for w in c.masteries:
                mastery = E.WEAPONS[w]["mastery"] if w in E.WEAPONS else "?"
                yield Static(f"[dim]Mastery[/dim] {escape(titled(w))} [#bb9af7]{escape(titled(mastery))}[/]", classes="row")
            for f in feats:
                source = c.feat_source(f)
                source = naming.background(source, c.is_partner) if source == c.background else titled(source)
                yield Static(naming.in_text(f"{escape(titled(f))} [dim]{escape(source)} feat[/dim]"), classes="row")

        s = self.state
        if s.npcs:  # how the people in the story feel about you: the latest changes first
            yield Static("/PEOPLE", classes="section-title")
            for n in reversed(s.npcs[-PEOPLE_SHOWN:]):
                style = {"friendly": "#9ece6a", "indifferent": "dim", "hostile": "#f7768e"}[n.attitude]
                how = "[dim]Dead[/dim]" if n.dead else f"[{style}]{n.attitude.title()}[/]" + (" 💔" if n.betrayed else "")
                yield Static(f"{escape(_short(n.shown, 17))} {how}", classes="row")
            if len(s.npcs) > PEOPLE_SHOWN:
                yield Static(f"[dim]…and {len(s.npcs) - PEOPLE_SHOWN} more (/people)[/dim]", classes="row")

        if c.conditions or c.death.successes or c.death.failures:
            yield Static("CONDITIONS", classes="section-title")
            for cond in c.conditions:
                label = f"Exhaustion {c.exhaustion}" if cond == "exhaustion" else titled(cond)
                yield Static(f"☠ {escape(label)}", classes="condition")
            if c.hp == 0 and not c.death.dead:
                yield Static(f"Death saves  [#9ece6a]{'●' * c.death.successes}{'○' * (3 - c.death.successes)}[/]  "
                             f"[#f7768e]{'●' * c.death.failures}{'○' * (3 - c.death.failures)}[/]", classes="row")
        cover = s.encounter.player_cover if s.encounter else ""
        if cover:  # (only against enemies out of reach)
            yield Static(f"🛡 {cover.capitalize()} cover [dim]+{rules.COVER[cover]} AC vs enemies out of reach[/dim]",
                         classes="row")


class SidePanel(VerticalScroll):
    def __init__(self, state: GameState):
        super().__init__()
        self.state = state
        self.border_title = "Adventure"

    def compose(self) -> ComposeResult:
        s = self.state
        c = s.character
        enc = s.encounter
        if enc:
            yield Static(f"⚔ COMBAT · Round {enc.round}", classes="section-title combat-title")
            place = 0  # turn order among those still in the fight: 1st, 2nd...
            for i, cb in enumerate(enc.combatants):
                mark = "▶" if i == enc.turn else " "
                if not (cb.is_player or cb.ally or cb.active):  # defeated: no place in the order
                    yield Static(_combat_row(" ", f"[dim]{escape(cb.name)}[/dim]", "", f"[dim]{cb.status}[/dim]"),
                                 classes="combatant")
                    continue
                if cb.ally and "body" in cb.flags:  # (the machine a partner rides: it moves on their turns)
                    yield Static(_combat_row(" ", f"[#9ece6a]{escape(cb.name)}[/]", "", f"{cb.hp}/{cb.hp_max}"),
                                 classes="combatant")
                    continue
                place += 1
                if cb.is_player:  # (the hero, or their partner: each one's own HP)
                    who = c if (cb.id == "partner") == (s.acting == "partner") else s.partner
                    hp = f"{who.hp}/{who.hp_max}" if who and who.hp > 0 or cb.id == "player" else "knocked out"
                    out = who and backup.backing(who) and not (cb.id == "partner" and backup.body(s))
                    yield Static(_combat_row(mark, escape(cb.name.split()[0]) + (" [dim]backing[/dim]" if out
                                                                                 else ""), _ordinal(place), hp),
                                 classes="combatant player")
                elif cb.ally:
                    hp = f"{cb.hp}/{cb.hp_max}" if cb.active else cb.status
                    comp = next((m for m in s.companions if m.name == cb.name), None)
                    label = ORDER_LABELS.get(comp.order, "ally") if comp else "ally"
                    yield Static(_combat_row(mark, f"[#9ece6a]{escape(cb.name)}[/]", _ordinal(place),
                                             f"{hp} [dim]{label}[/dim]"), classes="combatant")
                else:
                    where = "[#f7768e]close[/]" if cb.range == "close" else "[#7dcfff]far[/]"
                    yield Static(_combat_row(mark, escape(cb.name), _ordinal(place),
                                             f"{_bar(cb.hp / cb.hp_max)} {where}"), classes="combatant enemy")
                    if cb.conditions:
                        yield Static(f"[dim]    {escape(', '.join(cb.conditions))}[/dim]", classes="combatant")
            if enc.playing and enc.get(enc.playing):  # (a companion's turn that the player plays)
                mate = enc.get(enc.playing)
                yield Static(f"{escape(mate.name.split()[0].upper())}'S TURN", classes="section-title turn-title")
                yield Static(f"[dim]You play {escape(mate.name)}. Say what they do:[/dim]", classes="row")
                for part, cmds in combat.turn_options(s):
                    yield Static(f"[#9ece6a]●[/] [b]{escape(part)}[/b]", classes="row")
                    said = []
                    for cmd in cmds:
                        if cmd.startswith("/attack "):
                            foe, _, how = cmd[8:].partition(" with ")
                            said.append(f"  {escape(mate.name.split()[0])} attacks {escape(foe)} [dim]({escape(how)})"
                                        "[/dim]")
                        elif cmd == "/ready":
                            said.append(f"  {escape(mate.name.split()[0])} waits for an enemy to come close "
                                        "[dim](/ready)[/dim]")
                        else:
                            said.append("  [dim]/end (F2) when they're done[/dim]")
                    yield Static("\n".join(said), classes="turn-cmds")
            if enc.is_player_turn:
                yield Static("YOUR TURN" if not enc.partner() else f"{escape(c.name.split()[0].upper())}'S TURN",
                             classes="section-title turn-title")
                yield Static("[dim]Say what you do, in your own words:[/dim]", classes="row")
                options = dict(combat.turn_options(s))
                if "Before attacking" in options:  # (free, so it's never shown as used)
                    yield Static("[#e0af68]●[/] [b]Before you attack[/b]", classes="row")
                    said = list(dict.fromkeys(_say(c) for c in options["Before attacking"]))
                    yield Static("\n".join(fmt_say(t) for t in said), classes="turn-cmds")
                backing = backup.backing(c) and not (s.acting == "partner" and backup.body(s))
                if backing:
                    yield Static("[dim]Backing up, out of reach: you can only help.[/dim]", classes="row")
                    if backup.blind(s):
                        yield Static("[#e0af68]📷 No cameras: you can't see the fight. Heal or hack only (hack the "
                                     f"cameras, or cast {titled('detect magic')}, to see again).[/]", classes="row")
                for part in ("Action", "Bonus action", "Move"):
                    if backing and part not in options:  # (nothing to help with: not "used")
                        continue
                    if part in options:
                        yield Static(f"[#9ece6a]●[/] [b]{part}[/b]", classes="row")
                        said = list(dict.fromkeys(_say(c) for c in options[part]))
                        yield Static("\n".join(fmt_say(t) for t in said), classes="turn-cmds")
                    else:
                        yield Static(f"[dim]○ {part} (used)[/dim]", classes="row")
                yield Static("[dim]Shortcuts: /help combat[/dim]", classes="row")

        other = s.partner  # (the one whose sheet isn't showing: the partner, or the hero while acting as the partner)
        if other and not enc:
            yield Static(naming.partners_named("PARTNER") if s.acting == "hero" else "HERO", classes="section-title")
            hp = f"{other.hp}/{other.hp_max} HP" if other.hp > 0 else "[#f7768e]knocked out[/]"
            yield Static(f"🤝 [#9ece6a]{escape(_short(other.name, 18))}[/] {hp} [dim]· F3 to play them[/dim]",
                         classes="row")
        if s.companions and not enc:
            yield Static("COMPANIONS", classes="section-title")
            for comp in s.companions:
                hp = f"{comp.hp}/{comp.hp_max} HP" if not comp.down else "[#f7768e]down[/]"
                told = f" [dim]· {ORDER_LABELS[comp.order]}[/dim]" if comp.order in ORDER_LABELS else ""
                yield Static(f"🛡 [#9ece6a]{escape(_short(comp.name, 18))}[/] {hp}{told}", classes="row")

        if any(c.slots_max) or c.spells:
            yield Static("/" + naming.words("SPELLS"), classes="section-title")
            for lvl, mx in enumerate(c.slots_max, 1):
                if mx:
                    left = c.slots_left(lvl)
                    yield Static(f"L{lvl} slots  [b #7aa2f7]{'● ' * left}[/][dim]{'○ ' * (mx - left)}[/dim]", classes="row")
            if c.concentration:
                left = self.state.spell_time_left()
                yield Static(f"[#bb9af7]◎ {titled(c.concentration)}[/] [dim](concentrating"
                             f"{', ' + left if left else ''})[/dim]", classes="row")

        yield Static("/INVENTORY", classes="section-title")
        for item in c.inventory:
            kind = E.kind_of(item.name)
            equipped = item.name in (c.weapon, c.armor) or (item.name == "shield" and c.shield)
            qty = f" ×{item.qty}" if item.qty > 1 else ""
            eq = " [#e0af68](equipped)[/]" if equipped else ""
            mag = W.magazine(item.name)  # (a gun: the shots left in it)
            shots = W.shots_left(c, item.name) if mag else 0
            eq += (f" [{'#f7768e' if not shots else 'dim'}]{shots}/{mag} shots[/]" if mag else "")
            yield Static(f"{ICONS[kind]} {escape(titled(item.name))}[dim]{qty}[/dim]{eq}", classes="row")
        yield Static(f"[dim]💰 {c.gold_str}[/dim]", classes="row")

        if s.quests:
            yield Static("/QUESTS", classes="section-title")
            for q in s.quests:
                icon, style = {"active": ("◆", "b"), "completed": ("✓", "dim"), "failed": ("✗", "dim")}[q.status]
                yield Static(f"[{style}]{icon} {escape(q.title)}[/{style}]", classes="row")

        title, tip = (naming.in_text(t) for t in self.tip())  # (a setting's names and words)
        yield Static(f"💡 {title}", classes="section-title tip-title")
        yield Static(safe_markup(tip), classes="tip")

    def tip(self) -> tuple[str, str]:
        """Pick a beginner tip that fits what's happening right now. No AI needed."""
        s = self.state
        c = s.character
        if s.pending_roll:
            key = "saving throw" if s.pending_roll["kind"] == "save" else "ability check"
            return key.upper(), rules.GLOSSARY[key] + " Press Ctrl+R to roll."
        if c.hp == 0 and not c.death.dead:
            return "DEATH SAVES", rules.GLOSSARY["death saves"]
        for cond in c.conditions:
            ends = s.condition_note(cond).strip(" ()")
            return cond.upper(), (rules.CONDITIONS[cond]["desc"] + (" /escape to break free." if c.grappled_by else "")
                                  + (f" Ends: {ends}." if ends else ""))
        if s.encounter:
            return "HOW TURNS WORK", rules.GLOSSARY["turn"] + " What you can still do is listed under YOUR TURN above."
        if c.hp < c.hp_max // 2:
            return "LOW ON HP?", low_hp_tip(c)
        note = spellbook.learn_note(c) if c.cls in S.CLASS_SPELLS else ""
        if note:
            return "NEW SPELLS", f"{note}. A popup lists the spells you can pick, with what each one does."
        keys = sorted(rules.GLOSSARY)
        key = keys[len(s.log) % len(keys)]
        return key.upper(), rules.glossary(key)


# How each command is shown under YOUR TURN: as something to say, in the player's own words, with what to fill in
# (new players read the panel as how to play, so it doesn't teach slash commands; /help combat lists those).
_SAY = [("/attack ", "I attack <enemy name>"), ("/offhand ", "I attack with my other weapon"),
        ("/throw ", "I throw <item> at <enemy name>"), ("/cast ", "I cast <spell name>"),
        ("/use spell scroll", "I read a spell scroll"), ("/use potion", "I drink a potion"), ("/use ", "I use <item>"),
        ("/move away", "I move away"), ("/move ", "I move to <enemy name>"), ("/escape", "I break free (of the grapple)"),
        ("/dodge", "I dodge (harder to hit)"), ("/dash", "I dash (move twice as far)"),
        ("/disengage", "I disengage (back off safely)"), ("/hide", "I hide"), ("/stand", "I stand up"),
        ("/features spark ", "I use Divine Spark on <enemy name>"), ("/features breath", "I use my breath weapon"),
        ("/features second wind", "I use Second Wind"), ("/features steady aim", "I use Steady Aim"),
        ("/features adrenaline rush", "I use Adrenaline Rush"), ("/features jaunt", "I use Cloud's Jaunt"),
        ("/rage", "I rage"), ("/features lay on hands", "I use Lay on Hands (heals me or a companion)"),
        ("/features sacred weapon", "I use Sacred Weapon (+CHA to hit for 10 minutes)"),
        ("/features innate sorcery", "I use Innate Sorcery (+1 spell DC, Advantage on spell attacks)"),
        ("/inspire ", "I inspire <companion> (Bardic Inspiration)"),
        ("/features martial arts ", "I strike <enemy name> again with my fists (Martial Arts)"),
        ("/flurry ", "I use Flurry of Blows on <enemy name>"),
        ("/features patient defense", "I use Patient Defense (Dodge and Disengage)"),
        ("/features step of the wind", "I use Step of the Wind (Dash and Disengage)"),
        ("/features stunning strike", "I try a Stunning Strike with my next hit"),
        ("/features wholeness of body", "I use Wholeness of Body (heal)"),
        ("/features wild shape end", "I change back to my own form"),
        ("/features wild shape", "I turn into a beast (Wild Shape)"),
        ("/features land's aid", "I use Land's Aid (thorns hurt enemies, flowers heal me)"),
        ("/reckless", "I attack recklessly (Advantage, but enemies get it against me too)"),
        ("/assist", "I help them (Advantage on their next attack)"),
        ("/send potion", "I send them a healing potion"), ("/hack ", "I hack <system>"),
        ("/ride ", "I hack into a drone, robot or heavy machine (and fight through it)"),
        ("/step in", "I join the fight"), ("/step out", "I pull back to back them up (out of reach)")]


def _say(cmd: str) -> str:
    """'/attack goblin warrior (2 more attacks)' -> 'I attack <enemy name>'; '/move away (enemies in reach get a free
    attack)' keeps its note: 'I move away (enemies in reach get a free attack)'."""
    bare, _, note = cmd.partition(" (")
    said = next((say for prefix, say in _SAY if bare.startswith(prefix) or bare == prefix.strip()), cmd)
    if said == "I move away" and note:
        said += f" ({note}"
    if said == "I drink a potion" and _healing_named():  # (a setting's own: Solace Bay's "I use a med patch")
        said = f"I use a {_healing_named().lower()}"
    return said


def _healing_named() -> str:
    """This world's name for a Potion of Healing, if it has one of its own ("Med patch"), or ""."""
    named = naming.shown("potion of healing")
    return "" if named.lower() == "potion of healing" else named


def fmt_say(text: str) -> str:
    """What to say in plain text, the parts to fill in and the notes dimmed: 'I attack [dim]enemy name[/dim]'."""
    said, _, note = text.partition(" (")
    out = escape(said)
    for hole in re.findall(r"<[^<>]+>", said):
        out = out.replace(escape(hole), f"[dim]{escape(hole[1:-1])}[/dim]")
    return f"  {out}" + (f" [dim]({escape(note)}[/dim]" if note else "")


QUICK = ["/ideas", "/help", "/rules", "/rest short[/] [dim]or[/dim] [b #7aa2f7]long", "/people", "/inventory"]
QUICK_COMBAT = ["/ideas", "/help combat", "/spells", "/rules", "/skills", "/features"]


def quick_bar(in_combat: bool) -> str:
    """The bar under the story: a few handy commands, a different few in a fight."""
    return "Quick: " + "  ".join(f"[b #7aa2f7]{c}[/]" for c in (QUICK_COMBAT if in_combat else QUICK))


def low_hp_tip(c) -> str:
    """Ways to heal right now, then the safe option: asking the GM for somewhere to rest."""
    ways = []
    potion = next((i for i in c.inventory if E.potion(i.name) and "potion" in i.name), None)
    if potion:
        named = naming.shown(potion.name).lower()  # (in a setting, "use your med patch")
        ways.append(f"{'drink' if named == potion.name.lower() else 'use'} your {named} (/use potion)")
    if any(c.slots_left(lvl) for lvl in range(1, 10)):
        ways += [f"cast {titled(sp)} (/cast {sp})" for sp in c.spells if S.SPELLS.get(sp, {}).get("kind") == "heal"]
    rest = ("tell the GM you want to rest somewhere safe, e.g. \"I find a quiet spot and rest for an hour.\" "
            f"A short rest lets you spend Hit Dice to heal ({c.hit_dice} left); a long rest (a night's sleep) "
            "heals you fully.")
    if not ways:
        return f"You're at {c.hp}/{c.hp_max} HP. " + rest[0].upper() + rest[1:]
    return f"You're at {c.hp}/{c.hp_max} HP. You could {', '.join(ways)}, or {rest}"


# A markup tag with an action in it ("[@click=app.quit]"): the game never writes one, so one in the story came from
# a name or a hand-edited save, and is shown as typed instead of becoming a clickable action.
_ACTION_TAG = re.compile(r"\[[^\[\]]*@[^\[\]]*\]")


def safe_markup(text: str) -> str:
    """The text as it is if its markup is sound, or shown literally if a stray bracket (from something the
    player or the GM typed, like "[/]" or "[x=$y]") would break it, so the screen never crashes on it. Checked
    by both Rich and Textual, which read markup a little differently. Never a clickable action."""
    text = _ACTION_TAG.sub(lambda m: escape(m.group()), str(text))
    try:
        render(text)
        to_content(text)
        return text
    except (MarkupError, TextualMarkupError):
        return escape(text)


def hanging(text: str) -> str | Group:
    """Lines that start with spaces keep that indent when they wrap (/help, /spells), instead of the wrapped part
    going back to the left edge, where it would hide the next command or spell name."""
    if not text.startswith(" ") and "\n " not in text:
        return text
    lines = []
    for line in render(text).split("\n", allow_blank=True):
        n = len(line.plain) - len(line.plain.lstrip(" "))
        lines.append(Padding(line[n:], (0, 0, 0, n)) if n else line)
    return Group(*lines)


class StoryLog(VerticalScroll):
    def on_mount(self) -> None:
        self.anchor()  # stay pinned to the newest text as the story grows

    def add(self, kind: str, text: str) -> None:
        text = safe_markup(text)
        if kind == "gm":
            w = Static(f"[b]📓 Game Master[/b]\n{text}", classes="msg msg-gm")
        elif kind == "player":
            w = Static(f"[b]🧝 You[/b]\n{text}", classes="msg msg-player")
        elif kind in ("roll", "combat", "levelup"):
            w = Static(hanging(text), classes=f"msg-{kind}")
        elif kind == "error":
            w = Static(hanging(text), classes="msg-error")
        else:
            w = Static(hanging(text), classes="msg-info")
        self.mount(w)
        self.scroll_end(animate=False)

    def add_die(self, entry: dict) -> DieView:
        """A die for a roll the GM asked for, in the story where the request was made (entry: its line in the log)."""
        w = DieView(entry)
        self.mount(w)
        self.scroll_end(animate=False)
        return w

    def remove_said(self, state, text: str) -> None:
        """Take the player's last line back out of the story, if it's still the last thing in it (the GM never
        got it, and it goes back in the box to be sent again)."""
        last = self.children[-1] if self.children else None
        if (state.log and state.log[-1] == {"kind": "player", "text": text} and last is not None
                and last.has_class("msg-player")):
            state.log.pop()
            last.remove()

    def start_gm(self) -> Static:
        w = Static("[b]📓 Game Master[/b]\n", classes="msg msg-gm")
        self.mount(w)
        self.scroll_end(animate=False)
        return w


def wireframe() -> bool:
    """settings: dice_look "wireframe" (each die its real shape, tumbling in 3D) rather than the ring of dots."""
    return (settings.get("dice_look") or "ring") == "wireframe"


def _tumble(live: dict | None) -> tuple[float | None, float]:
    """How far a rolling die's tumble has got (None: still) and which roll it is, for dice_wire."""
    if live and live.get("phase") == "rolling":
        return live.get("progress", 0.0), live.get("seed", 0.0)
    return None, 0.0


class DieView(Horizontal):
    """A die in the story for a roll the GM asked for: it waits for the roll, lands on it and keeps its colour. Its
    line in the log keeps what it shows ("die": label, why, and once it's rolled, face and ok), for the save."""

    def __init__(self, entry: dict):
        super().__init__(classes="die")
        self.entry, self._live = entry, None
        self.face, self.words = Static("", classes="die-face"), Static("", classes="die-words")
        self.draw()

    def compose(self) -> ComposeResult:
        yield self.face
        yield self.words

    def draw(self, live: dict | None = None) -> None:
        """live: how the die is doing while it waits for this roll ({"phase": "waiting" or "rolling", "face": the
        number it shows, or None}). Without it, the die shows how it landed, or that it was never rolled."""
        self._live = live
        d = self.entry.get("die") if isinstance(self.entry.get("die"), dict) else {}
        label = str(d.get("label") or Text.from_markup(str(self.entry.get("text", ""))).plain.lstrip("🎲 "))
        why = str(d.get("why") or "")
        face = d.get("face") if isinstance(d.get("face"), int) else None
        sides = [int(n) for n in d.get("sides") or [] if str(n).isdigit()]
        if sides:  # (the player's other dice: 2d6 is two d6s, landing on how they rolled)
            self._draw_dice(d, label, why, sides, live)
            return
        squash, turn = 1.0, 0.0
        if d.get("landed"):
            colour = {True: "#9ece6a", False: "#f7768e"}.get(d.get("ok"), "#c0caf5")
            hint, shown = "", face or "-"  # (no words beside it: its line under it says how it went)
        elif live:
            colour, shown = "#e0af68", live.get("face")
            hint = "[dim]rolling…[/dim]" if live.get("phase") == "rolling" else "[#e0af68]press Ctrl+R to roll[/]"
            squash, turn = live.get("squash", 1.0), live.get("turn", 0.0)
        else:  # (cancelled, or the GM asked for something else first)
            colour, hint, shown = "#565f89", "[dim]not rolled[/dim]", "-"
        self.number = f"{shown:>2}" if isinstance(shown, int) else (" ?" if shown is None else " –")  # (for tests)
        if wireframe():
            self.face.update(dice_wire.dice([(20, shown)], colour, *_tumble(live)))
            return self._words(label, hint, why)
        self.face.update(Text("\n".join(dice_art.ring(shown, turn=turn, squash=squash)), style=colour))
        self._words(label, hint, why)

    def _draw_dice(self, d: dict, label: str, why: str, sides: list[int], live: dict | None) -> None:
        squash, turn = 1.0, 0.0
        if d.get("landed"):
            rolled = [(int(a), int(b)) for a, b in d.get("faces") or []] or [(n, None) for n in sides]
            colour, hint = "#c0caf5", ""
        elif live:
            shown = list(live.get("faces") or [])
            rolled = [(n, shown[i] if i < len(shown) else None) for i, n in enumerate(sides)]
            colour = "#e0af68"
            hint = "[dim]rolling…[/dim]" if live.get("phase") == "rolling" else "[#e0af68]press Ctrl+R to roll[/]"
            squash, turn = live.get("squash", 1.0), live.get("turn", 0.0)
        else:
            rolled, colour, hint = [(n, "-") for n in sides], "#565f89", "[dim]not rolled[/dim]"
        self.number = " + ".join(str(f) for _, f in rolled)  # (for tests)
        if wireframe():
            self.face.update(dice_wire.dice(rolled, colour, *_tumble(live), most=self._room()))
        else:
            self.face.update(Text("\n".join(dice_art.dice(rolled, turn=turn, squash=squash, most=self._room())),
                                  style=colour))
        self._words(label, hint, why)

    WORDS_MOST = 22  # cells kept for the words beside the dice

    def _room(self) -> int:
        """How wide the dice may go, side by side, before the rest go on the next row: the story's width less room
        for the words (before it's laid out, the usual width)."""
        inner = self.size.width - 2  # (its padding)
        return max(dice_art.WIDTH, inner - self.WORDS_MOST) if inner > 0 else dice_art.ROW_MOST

    def on_resize(self, event) -> None:
        self.draw(self._live)

    def _words(self, label: str, hint: str, why: str) -> None:
        """What the roll is, beside the dice while they wait. Once they've landed, nothing: the roll's own lines
        under them say what it was and how it went."""
        d = self.entry.get("die") if isinstance(self.entry.get("die"), dict) else {}
        self.words.display = not d.get("landed")
        self.words.update("" if d.get("landed") else f"[b]{escape(label)}[/b]\n{hint}" +
                          (f"\n[dim]{escape(why)}[/dim]" if why else ""))


class ChoicePrompt(ModalScreen[int]):
    """Asks the player to pick one of several options. Number keys pick, y/n work for two options,
    and Esc picks the last option (always the "no thanks" one), unless there is none (escape=False)."""

    def __init__(self, title: str, body: str, options: list[str], escape: bool = True, verbatim: bool = False):
        super().__init__()
        title = naming.in_text(title)  # (in a setting, its names, its word for partners)
        body = body if verbatim else naming.in_text(body)  # (a bug log's preview: just as the file will be)
        options = [naming.in_text(o) for o in options]
        self.title_text, self.body, self.options, self.escape = title, body, options, escape

    def compose(self) -> ComposeResult:
        with Vertical(id="choice"):
            yield Static(f"[b #e0af68]{escape(self.title_text)}[/]")
            yield Static(escape(self.body), id="choice-body")
            with Vertical(id="choice-buttons"):
                for i, label in enumerate(self.options):
                    yes_no = len(self.options) == 2 and self.escape
                    key = ("y" if i == 0 else "n") if yes_no else "0" if i == 9 else str(i + 1)
                    hint = f"  ({key})" if i < 10 else ""
                    yield Button(f"{label}{hint}", id=f"opt{i}", variant="warning" if i == 0 else "default")

    def on_mount(self) -> None:
        self._fit()
        self.query_one("#opt0", Button).focus()

    def on_resize(self, event) -> None:
        self._fit()

    def _fit(self) -> None:
        """Wide enough for the longest option (a model's name and price), as far as the screen allows: past that,
        an option wraps onto a second line rather than being cut off."""
        longest = max((len(str(b.label)) for b in self.query(Button)), default=0)
        self.query_one("#choice").styles.width = max(72, min(longest + 8, self.size.width - 4))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(int(event.button.id[3:]))

    def on_key(self, event) -> None:
        n = len(self.options)
        pick = {"escape": n - 1}.get(event.key) if self.escape else None
        if n == 2 and self.escape:
            pick = {"y": 0, "n": 1}.get(event.key, pick)
        if event.key.isdigit() and (int(event.key) or 10) <= n:
            pick = (int(event.key) or 10) - 1  # 1-9, and 0 for the 10th
        if pick is not None:
            event.stop()
            self.dismiss(pick)


class NamePrompt(ModalScreen[str | None]):
    """Name your new hero. Enter starts the game, Esc goes back to the list."""

    def __init__(self, default: str, what: str):
        super().__init__()
        self.default, self.what = default, what

    def compose(self) -> ComposeResult:
        with Vertical(id="choice"):
            yield Static(f"[b #e0af68]Name your {escape(naming.partners_named(self.what))}[/]")
            yield Input(value=self.default[:rules.NAME_MAX], id="name", max_length=rules.NAME_MAX)
            yield Static("[dim]Enter to start the adventure · Esc to go back[/dim]")

    def on_mount(self) -> None:
        self.query_one("#name", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        typed = event.value.replace("[", "(").replace("]", ")")  # (a name is never read as screen markup)
        self.dismiss(" ".join(typed.split())[:rules.NAME_MAX].strip() or self.default)

    def on_key(self, event) -> None:
        if event.key == "escape":
            event.stop()
            self.dismiss(None)


class ParagraphBox(TextArea):
    """A box for a few sentences that wraps onto new lines as you type: Enter is done, not a new line."""

    class Done(Message):
        pass

    async def _on_key(self, event) -> None:
        if event.key == "enter":
            event.stop()
            event.prevent_default()
            self.post_message(self.Done())
            return
        await super()._on_key(event)


class BackstoryPrompt(ModalScreen[str | None]):
    """Type a few sentences about the hero's past, in a box that shows them all. Enter goes on, Esc goes back to
    the choices."""

    def __init__(self, name: str, text: str = ""):
        super().__init__()
        self.hero, self.text = name, text

    def compose(self) -> ComposeResult:
        with Vertical(id="choice"):
            yield Static(f"[b #e0af68]{escape(self.hero)}'s backstory[/]")
            yield ParagraphBox(self.text, id="backstory", soft_wrap=True, show_line_numbers=False,
                               placeholder="e.g. Grew up on a river barge; left after the flood took my sister, and "
                                           "still dream of the drowned village.")
            yield Static("", id="backstory-count")
            yield Static(f"[dim]A few sentences, up to {BACKSTORY_MAX} characters · Enter to go on · Esc to go "
                         "back[/dim]")

    def on_mount(self) -> None:
        self._count()
        self.query_one("#backstory", ParagraphBox).focus()

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        self._count()

    def _count(self) -> None:
        n = len(" ".join(self.query_one("#backstory", ParagraphBox).text.split()))
        style = "#f7768e" if n > BACKSTORY_MAX else "dim"
        self.query_one("#backstory-count", Static).update(f"[{style}]{n}/{BACKSTORY_MAX} characters[/]")

    def on_paragraph_box_done(self, event: ParagraphBox.Done) -> None:
        event.stop()
        text = " ".join(self.query_one("#backstory", ParagraphBox).text.split())
        if len(text) > BACKSTORY_MAX:
            self.app.notify(f"That's {len(text)} characters: cut it down to {BACKSTORY_MAX}.", severity="warning")
        elif clean_backstory(text):
            self.dismiss(clean_backstory(text))
        else:
            self.app.notify("Write a sentence or two, or press Esc and pick \"No backstory for now\".",
                            severity="warning")

    def on_key(self, event) -> None:
        if event.key == "escape":
            event.stop()
            self.dismiss(None)


class NotesPrompt(ModalScreen[str | None]):
    """/notes or F4: the player's own notes, in a big box to type in freely (Enter is a new line). Esc saves and
    closes. Only the player sees them: the GM never does."""

    def __init__(self, text: str = ""):
        super().__init__()
        self.text = text

    def compose(self) -> ComposeResult:
        with Vertical(id="choice", classes="notes"):
            yield Static("[b #e0af68]📝 Your notes[/]  [dim]Only you can see these: the GM never reads them.[/dim]")
            yield TextArea(self.text, id="notes", soft_wrap=True, show_line_numbers=False,
                           placeholder="Clues, names, places, hunches... e.g. The miller lied about the night of "
                                       "the fire. Ask the ferryman about the lantern.")
            yield Static("", id="notes-count")
            yield Static("[dim]Type anything · Enter starts a new line · Esc saves and closes[/dim]")

    def on_mount(self) -> None:
        self._count()
        box = self.query_one("#notes", TextArea)
        box.focus()
        box.move_cursor(box.document.end)  # (ready to add to the end)

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        self._count()

    def _count(self) -> None:
        n = len(self.query_one("#notes", TextArea).text.rstrip())
        style = "#f7768e" if n > NOTES_MAX else "dim"
        self.query_one("#notes-count", Static).update(f"[{style}]{n}/{NOTES_MAX} characters[/]")

    def on_key(self, event) -> None:
        if event.key == "escape":
            event.stop()
            text = self.query_one("#notes", TextArea).text.rstrip()
            if len(text) > NOTES_MAX:
                self.app.notify(f"That's {len(text)} characters: cut it down to {NOTES_MAX} to save it.",
                                severity="warning")
            else:
                self.dismiss(text)


class PronounPrompt(ModalScreen[str | None]):
    """Type the hero's own pronouns (xe/xem). Enter goes on, Esc goes back to the choices."""

    def __init__(self, name: str):
        super().__init__()
        self.hero = name

    def compose(self) -> ComposeResult:
        with Vertical(id="choice"):
            yield Static(f"[b #e0af68]Type {escape(self.hero)}'s pronouns[/]")
            yield Input(placeholder="e.g. xe/xem", id="pronouns", max_length=60)
            yield Static("[dim]Words split by /, like xe/xem or ze/hir · Enter to go on · Esc to go back[/dim]")

    def on_mount(self) -> None:
        self.query_one("#pronouns", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        chosen = clean_pronouns(event.value)
        if chosen:
            self.dismiss(chosen)
        elif event.value.strip():
            self.app.notify("Pronouns are a few words split by /, like xe/xem or ze/hir.", severity="warning")

    def on_key(self, event) -> None:
        if event.key == "escape":
            event.stop()
            self.dismiss(None)


GM_QUESTION = ("The GM is the AI that tells the story, plays everyone you meet and decides what happens. The game "
               "itself does every roll and sum.\n\n"
               "Claude: uses your Claude CLI login, or a Claude API key.\n\n"
               "Gemini: uses a Gemini API key from Google AI Studio. A paid key is recommended.\n\n"
               "ChatGPT: uses your ChatGPT plan (Go, Plus, Pro or Business): you sign in through your browser.\n\n"
               "OpenRouter: one API key for many AI models (DeepSeek, Claude, GPT and more), paid as you go, "
               "usually a few cents a session. Some models are free, with a daily limit.\n\n"
               "A local model (experimental): a model running on your own computer, or another one at home, with "
               "Ollama, LM Studio or llama.cpp. Free, but how well it plays depends on the model.\n\n"
               "You can change this later with /switchgm.")

GM_OPTIONS = ["Claude", "Gemini", "ChatGPT", "OpenRouter (API key)", "A local model (experimental)"]
CLAUDE_MODEL_QUESTION = ("Which Claude tells the story? With a Claude API key each turn costs money; with the Claude "
                         "CLI login it uses some of your plan's limit. A bigger model tells a better story, but costs "
                         "more (or uses your limit faster). You can change it any time with /switchgm.")
# (each option, and the model it sets)
CLAUDE_MODELS = [("Sonnet: better storyteller, a bit more expensive (recommended)", "claude-sonnet-5-5"),
                 ("Haiku: OK at storytelling, cheaper", "claude-haiku-5-5"),
                 ("Opus: the best storyteller, twice Sonnet's price", "claude-opus-5-5")]

CHATGPT_SIGN_IN = ("The game opens ChatGPT in your browser. Sign in there, and allow Quill & Dice to use your "
                   "ChatGPT plan. The GM's turns then count toward your plan's usage limits, like using ChatGPT "
                   "itself; no API key is needed.\n\n"
                   "It needs a Go, Plus, Pro or Business plan. Free accounts can't be used.\n\n"
                   "The game keeps the login on this computer only, and never sees your password. /signout signs "
                   "it out.")
CHATGPT_WELCOME = ("The GM's turns use your ChatGPT plan's included usage, like using ChatGPT itself. You can see "
                   f"your usage, and set a limit for Quill & Dice, at {chatgpt_login.USAGE_PAGE}")

GEMINI_KEY_TEXT = ("The GM needs Gemini to tell the story. Paste your Gemini API key below (you can make one in "
                   "Google AI Studio). It's kept in a private file that only your account can read, and only this "
                   "game uses it.\n\nA paid key is recommended. A free key works, but Google's free tier allows only "
                   "about 20 GM requests a day (roughly 8 to 10 turns), and Google may use what you send to improve "
                   "its products.")


OPENROUTER_KEY_TEXT = ("One OpenRouter key lets the GM use many AI models, paid as you go from credit you add on "
                       "openrouter.ai. Paste your key below (make one on OpenRouter's Keys page: it starts with "
                       "sk-or-). It's kept in a private file that only your account can read, and only this game "
                       "uses it. When you make the key, you can give it a spending limit, so it can never spend "
                       "more than that.\n\nFree models work without credit, but only for a few turns a day, and the "
                       "companies running them may keep what you send.")


class KeyPrompt(ModalScreen[str | None]):
    """Asks for the player's Claude (or Gemini) API key. What they type is hidden; Enter saves it, Esc is "not
    now"."""

    def __init__(self, kind: str = "claude", problem: str = ""):
        super().__init__()
        self.kind, self.problem = kind, problem

    def compose(self) -> ComposeResult:
        with Vertical(id="choice"):
            yield Static("[b #e0af68]🔑 Connect the GM[/]")
            if self.kind == "gemini":
                yield Static(GEMINI_KEY_TEXT, id="choice-body")
            elif self.kind == "openrouter":
                yield Static(OPENROUTER_KEY_TEXT, id="choice-body")
            else:
                yield Static("The GM needs Claude to tell the story. Paste your Claude API key below (it starts with "
                             "sk-ant-). It's kept in a private file that only your account can read, and only this "
                             "game uses it.\n\nYou can make a key in your Claude API account (the Claude Console). "
                             "Each GM turn is paid from it.\n\nHave a Claude plan instead? Choose Not now, log in to the "
                             "Claude CLI with `claude`, and start the game again.", id="choice-body")
            yield Input(placeholder={"gemini": "AIza…", "openrouter": "sk-or-…"}.get(self.kind, "sk-ant-…"),
                        password=True, id="key")
            yield Static(f"[#f7768e]{escape(self.problem)}[/]" if self.problem else "", id="key-problem")
            with Vertical(id="choice-buttons"):
                yield Button("Save key  (Enter)", id="save", variant="warning")
                yield Button("Not now  (Esc)", id="later")

    def on_mount(self) -> None:
        self.query_one("#key", Input).focus()

    def _try(self) -> None:
        key = self.query_one("#key", Input).value.strip()
        if settings.looks_like_key(key, self.kind):
            self.dismiss(key)
        elif self.kind == "gemini":
            self.query_one("#key-problem", Static).update(
                "[#f7768e]That doesn't look like a Gemini API key: one long word of letters and numbers, no "
                "spaces.[/]")
        elif self.kind == "openrouter":
            self.query_one("#key-problem", Static).update(
                "[#f7768e]That doesn't look like an OpenRouter key: they start with sk-or- and have no spaces.[/]")
        else:
            self.query_one("#key-problem", Static).update(
                "[#f7768e]That doesn't look like a Claude API key: they start with sk-ant- and have no spaces.[/]")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self._try()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "save":
            self._try()
        else:
            self.dismiss(None)

    def on_key(self, event) -> None:
        if event.key == "escape":
            event.stop()
            self.dismiss(None)


class LocalPrompt(ModalScreen[tuple[str, str] | None]):
    """Asks where the local model runs and what it's called (experimental). Enter checks it, Esc is "not now"."""

    def __init__(self, address: str, name: str, problem: str = ""):
        super().__init__()
        self.address, self.model_name, self.problem = address, name, problem

    def compose(self) -> ComposeResult:
        with Vertical(id="choice"):
            yield Static("[b #e0af68]🖥 Connect a local model (experimental)[/]")
            yield Static("The address of the program running the model, ending in /v1. Ollama on this computer is "
                         "http://localhost:11434/v1; on another computer at home, use its address, like "
                         "http://192.168.1.50:11434/v1. Then the model's name, like qwen3:8b.", id="choice-body")
            yield Input(value=self.address, placeholder="http://localhost:11434/v1", id="url")
            yield Input(value=self.model_name, placeholder="qwen3:8b", id="model")
            yield Static(f"[#f7768e]{escape(self.problem)}[/]" if self.problem else "", id="key-problem")
            with Vertical(id="choice-buttons"):
                yield Button("Connect  (Enter)", id="save", variant="warning")
                yield Button("Not now  (Esc)", id="later")

    def on_mount(self) -> None:
        self.query_one("#url" if not self.address else "#model", Input).focus()

    def _try(self) -> None:
        address = self.query_one("#url", Input).value.strip().rstrip("/")
        name = self.query_one("#model", Input).value.strip()
        if not gm_local.valid_url(address):
            self.query_one("#key-problem", Static).update(
                "[#f7768e]That doesn't look like an address: it starts with http:// and ends in /v1.[/]")
        elif not name or any(c.isspace() for c in name):
            self.query_one("#key-problem", Static).update("[#f7768e]Type the model's name, like qwen3:8b.[/]")
        else:
            self.dismiss((address, name))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self._try()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "save":
            self._try()
        else:
            self.dismiss(None)

    def on_key(self, event) -> None:
        if event.key == "escape":
            event.stop()
            self.dismiss(None)


class ModelPrompt(ModalScreen[str | None]):
    """Asks for an OpenRouter model's name, as OpenRouter writes it. Enter checks it, Esc goes back."""

    def __init__(self, name: str, problem: str = ""):
        super().__init__()
        self.model_name, self.problem = name, problem

    def compose(self) -> ComposeResult:
        with Vertical(id="choice"):
            yield Static("[b #e0af68]Type an OpenRouter model[/]")
            yield Static("The model's name as OpenRouter writes it on its Models page, like "
                         "deepseek/deepseek-v4-flash. It must be one that can use tools (the game's actions).",
                         id="choice-body")
            yield Input(value=self.model_name, placeholder="deepseek/deepseek-v4-flash", id="model")
            yield Static(f"[#f7768e]{escape(self.problem)}[/]" if self.problem else "", id="key-problem")
            with Vertical(id="choice-buttons"):
                yield Button("Use it  (Enter)", id="save", variant="warning")
                yield Button("Back  (Esc)", id="later")

    def on_mount(self) -> None:
        self.query_one("#model", Input).focus()

    def _try(self) -> None:
        name = self.query_one("#model", Input).value.strip()
        if name and not any(c.isspace() for c in name):
            self.dismiss(name)
        else:
            self.query_one("#key-problem", Static).update(
                "[#f7768e]Type the model's name, like deepseek/deepseek-v4-flash.[/]")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self._try()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "save":
            self._try()
        else:
            self.dismiss(None)

    def on_key(self, event) -> None:
        if event.key == "escape":
            event.stop()
            self.dismiss(None)


class RerollPrompt(ModalScreen[bool]):
    """Offers Heroic Inspiration after a failed roll."""

    BINDINGS = [("y", "answer(True)", "Reroll"), ("n,escape", "answer(False)", "Keep the roll")]

    def __init__(self, what: str):
        super().__init__()
        self.what = what

    def compose(self) -> ComposeResult:
        which, _, rest = self.what.partition("\n")
        rolled, _, stakes = rest.partition("\n")
        with Vertical(id="reroll"):
            yield Static("[b #e0af68]✨ Use Heroic Inspiration on this roll?[/]")
            yield Static(f"[b]{escape(which)}[/b]\n{escape(rolled)} · [b #f7768e]FAIL[/]\n"
                         f"[#e0af68]{escape(stakes)}[/]\n\nReroll it? [dim]Inspiration is used up and you must keep the new roll.[/dim]")
            with Horizontal(id="reroll-buttons"):
                yield Button("Reroll  (y)", id="yes", variant="warning")
                yield Button("Keep it, save Inspiration  (n)", id="no")

    def on_mount(self) -> None:
        self.query_one("#yes", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")

    def action_answer(self, yes: bool) -> None:
        self.dismiss(yes)


class DungeonApp(App):
    TITLE = "Quill & Dice"
    CSS_PATH = Path(__file__).with_name("theme.tcss")
    BINDINGS = [
        ("ctrl+r", "roll", "Roll"),
        ("f2", "end_turn", "End turn"),
        ("ctrl+s", "save", "Save"),
        ("f1", "help", "Help"),
        ("f3", "partner", "Partner"),
        ("f4", "notes", "Notes"),
        ("ctrl+q", "quit", "Quit"),
    ]

    def _name_partner_key(self) -> None:
        """F3's label in the footer: this world's word for a partner ("DigiDaemon")."""
        import dataclasses
        word = naming.partner_word()
        keys = self._bindings.key_to_bindings
        keys["f3"] = [dataclasses.replace(b, description=word[:1].upper() + word[1:]) if b.action == "partner" else b
                      for b in keys.get("f3", [])]

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """In a browser tab there's no Quit (the footer leaves it out): Ctrl+Q quits the whole browser on Linux, and
        closing the tab stops the game anyway."""
        if action == "quit" and browser.in_tab():
            return False
        if action == "partner" and (self.state.partner is None or self.state.encounter):  # (only in a game with a
            return False  # partner, and not in a fight: there, whose turn it is decides)
        return super().check_action(action, parameters)

    def __init__(self, state: GameState | None = None, dice: Dice | None = None, gm: GameMaster | None = None,
                 saves_moved: tuple[list[str], list[str]] = ([], []), settings_made: bool = False):
        super().__init__()
        self.saves_moved = saves_moved  # (moved, left behind) when saves moved to the new folder at start
        self.settings_made = settings_made  # the settings file was written just now (the first start)
        # The die on screen (only a show: the game's own dice pick every number). phase: "waiting" (for Ctrl+R),
        # "rolling" (spinning), "landed" (on the roll: face, ok); {} when there's none.
        self.die: dict = {}
        self._die_view: DieView | None = None  # (the die in the story that this is about)
        self._go: threading.Event | None = None  # (a roll in the middle of something waits for Ctrl+R: set to go on)
        self._quick_was = None  # (what the bar under the story said before a roll waited)
        self._gm_turn = False  # (the GM is taking its turn)
        self._die_later: str | None = None  # (a roll the GM asked for in its turn: its die goes in after its words)
        self._landing = False  # (the roll the GM asked for is being made: the die lands on it)
        # First time here (no saves): Thalia is a stand-in until the player picks a hero.
        self.unreadable: list[str] = []
        if state is None:
            state, self.unreadable = load_or_new()
            self.placeholder = state is None
        else:
            self.placeholder = False
        self.state = state or GameState(premade(), location=START_LOCATION)
        worlds.use(self.state)  # (its setting's names for things)
        self.dice = dice or Dice()
        self.gm = gm or make_game_master(self.state, self.dice)
        self.held_mechanics: list[str] = []  # combat results waiting for the end of the player's turn
        self.busy = False
        self.update_waiting: updates.Release | None = None  # a newer version to tell the player about
        self.update_offered: str | None = None  # the version whose popup is showing or was shown
        self._update_retry = None
        self.update_on_exit: str | None = None  # "Update now": the version to install once the game has closed
        self._why_offline: str | None = None
        self._local_failed: tuple[str, str] | None = None  # the local model that just failed its check
        self._chatgpt_waiting: threading.Event | None = None  # set to stop waiting for a ChatGPT sign-in
        self._gm_widget: Static | None = None
        self._gm_buf = ""
        self.quiet_turn = False  # True while the GM answers /ideas
        self._story: stories.Story | None = None  # the story picked for the new hero being made
        self._world: worlds.World | None = None  # and the setting (None: plain Fantasy)
        self._first_new = False  # (making the first hero, at the start: backing out starts the placeholder)

    def compose(self) -> ComposeResult:
        with Horizontal(id="topbar"):
            yield Label("⚔  QUILL & DICE", classes="title")
            yield Label("", id="meta")
        with Horizontal(id="main"):
            yield CharacterSheet(self.state)
            with Vertical(id="center"):
                log = StoryLog(id="story")
                log.border_title = "The Story"
                yield log
                yield Static("", id="quick")
                yield Input(placeholder="What do you do?  (or /help for commands)")
            yield SidePanel(self.state)
        yield Footer()

    def on_mount(self) -> None:
        actions.ask_reroll = self.ask_reroll
        actions.ask_choice = self.ask_choice
        actions.on_d20 = self._d20_rolled
        actions.on_dice = self._dice_rolled
        actions.ask_roll = self.ask_roll
        self._die_timer = self.set_interval(1 / 30, self._die_tick, pause=True)
        # Closing the terminal window (SIGHUP) or being told to stop (SIGTERM) quits like pressing quit: a popup
        # takes its "no" answer and the command finishes and saves, so it can't undo a bad roll.
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGHUP, signal.SIGTERM) if hasattr(signal, "SIGHUP") else ():
            with contextlib.suppress(NotImplementedError, RuntimeError):  # (not on every platform)
                loop.add_signal_handler(sig, self.exit)
        if self.unreadable:
            self.notify(unreadable_note(self.unreadable), severity="error", timeout=20)
        for problem in settings.problems():
            self.notify(escape(problem), severity="warning", timeout=20)
        if self.settings_made:
            self.notify(escape(f"Your settings are in {settings.FILE}. Type /settings to see them."), timeout=15)
        self._note_story_moved()
        if note := moved_note(*self.saves_moved):
            self.notify(escape(note), severity="warning" if self.saves_moved[1] else "information", timeout=20)
        if updates.enabled():
            self._check_for_update()
            self.set_interval(updates.every(), self._check_for_update)
        if self.placeholder:  # the story starts once a hero is chosen
            if self.settings_made:  # (playing for the first time: which GM first)
                self.choose_gm(lambda: self.new_game(first=True))
            else:
                self.new_game(first=True)
            return
        self._show_story()
        self._ensure_pronouns(self._open_story)

    def _open_story(self) -> None:
        """A new story's first scene, once the GM is there."""
        if self.gm.online and not self.gm.started:
            self.ask_gm(None, opening=True)

    def _show_story(self) -> None:
        log = self.query_one(StoryLog)
        log.remove_children()
        self.die, self._die_view = {}, None
        if not self.state.log:
            self.state.add_log("system", f"[b]Welcome, {escape(self.state.hero.name)}.[/b] Type [b #7aa2f7]/help[/] "
                                         "to see what you can do. Dice and rules are handled here on your computer.")
        for entry in self.state.log:
            if entry["kind"] == "die":
                view = log.add_die(entry)
                landed = isinstance(entry.get("die"), dict) and entry["die"].get("landed")
                self._die_view = None if landed else view  # (the newest die not yet rolled waits for the roll)
            else:
                log.add(entry["kind"], entry["text"])
        if self._die_view is not None and self.state.pending_roll:
            self.die = {"phase": "waiting", "face": None}
        else:
            self._die_view = None
        if not self.gm.online:  # (shown, not kept in the story: it's about this computer, not the game)
            self.query_one(StoryLog).add("info", self.offline_note())
            if self.settings_made and needs_a_key():  # (the first start: offer it once; /apikey any time)
                self.settings_made = False
                self.api_key()
        self.refresh_panels()
        self.query_one(Input).focus()

    # ── Choosing and switching games ────────────────────────────────────────
    STORIES_SHOWN = 8  # (with a random adventure and Cancel, the popup's number keys still reach them all)

    def new_game(self, first: bool = False) -> None:
        """A new hero: pick a setting (the world), then a story (what happens), then a hero (who's in it). A
        step with nothing to choose is skipped."""
        if self.busy:
            self.notify("Wait for the GM to finish first.")
            return
        self._first_new = first
        every = worlds.found()
        playable = [f for f in every if f.world and not f.problems]
        broken = [f for f in every if f.problems]
        if len(playable) <= 1 and not broken:  # (just Fantasy, or none: no question)
            self._use_world(playable[0].world if playable else None)
            self._pick_story(first)
            return
        body = "\n\n".join(f"{f.world.title}: {f.world.blurb or 'a world someone wrote.'}" for f in playable)
        for f in broken[:3]:
            body += f"\n\n✗ {f.path.name} can't be played yet: {' '.join(f.problems[:2])}"
        if len(broken) > 3:
            body += f"\n\n✗ {len(broken) - 3} more settings have problems too."
        body += f"\n\nMake your own settings in {worlds.FOLDER} (the how-to there explains how)."
        labels = ([f.world.title for f in playable]
                  + [f"Cancel (start as {self.state.character.name})" if first else "Cancel"])

        def picked(i: int | None) -> None:
            if i is None or i >= len(playable):
                self._cancel_new_game(first)
                return
            self._use_world(playable[i].world)
            self._pick_story(first)

        self.push_screen(ChoicePrompt("🌍 Choose a setting", body.strip(), labels), picked)

    def _use_world(self, world: worlds.World | None) -> None:
        """The setting the new hero is being made in: its names show from the story list on."""
        self._world = world
        naming.use(world.as_saved() if world else None)

    def _cancel_new_game(self, first: bool) -> None:
        """Backed out of making a new hero: the game being played shows in its own world's names again."""
        self._world = None
        worlds.use(self.state)
        if first:
            self._start_placeholder()

    def _pick_story(self, first: bool) -> None:
        """Pick a story written for this setting, or a random adventure."""
        every = [f for f in stories.found() if not f.story or stories.fits(f.story, self._world)]
        if not every:  # (no story files: straight to the heroes)
            self._story = None
            self._pick_hero(first)
            return
        playable = [f for f in every if f.story and not f.problems][:self.STORIES_SHOWN]
        broken = [f for f in every if f.problems]
        folder = stories.FOLDER
        body = "A random adventure: the GM makes one up as you go, from your hero and their backstory."
        for f in playable:
            levels = f" ({f.story.levels_text})" if f.story.levels_text else ""
            body += f"\n\n{f.story.title}{levels}: {f.story.blurb or 'a written story.'}"
        for f in broken[:3]:
            body += f"\n\n✗ {f.path.name} can't be played yet: {' '.join(f.problems[:2])}"
        if len(broken) > 3:
            body += f"\n\n✗ {len(broken) - 3} more story files have problems too."
        body += f"\n\nWrite your own stories in {folder} (the how-to there explains how)."
        labels = (["A random adventure"] + [f.story.title for f in playable]
                  + [f"Cancel (start as {self.state.character.name})" if first else "Cancel"])

        def picked(i: int | None) -> None:
            if i is None or i > len(playable):
                self._cancel_new_game(first)
                return
            self._story = playable[i - 1].story if i else None
            self._pick_hero(first)

        self.push_screen(ChoicePrompt("📖 Choose a story", body, labels), picked)

    def _begin(self, state: GameState) -> None:
        """Start the new hero's game, in the setting and story they picked (if any). In a setting with partners,
        the partner is made first."""
        if self._world and self._world.partner and not state.partner:
            self._pick_partner(state)
            return
        worlds.begin(state, self._world)
        if self._story:
            stories.begin(state, self._story, self.dice)
        self.switch_game(state)

    def _pick_partner(self, state: GameState) -> None:
        """Choose the hero's partner (one of the setting's ready-made partners, or build one), then name them."""
        hero = state.character
        ready = self._world.partners if self._world else []
        if not ready:
            self._build_partner(state)
            return
        body = "\n\n".join(f"{i}. {titled(p.cls)}: {p.name}" + (f" ({naming.model(p.species)})" if
                                                                   naming.model(p.species) else "")
                           + f". {p.backstory.split('. ')[0].rstrip('.')}." for i, p in enumerate(ready, 1))
        body = (f"{hero.name} has a partner: a second hero who levels up with them, and that you play too. "
                f"Flip between them with F3 or /partner.\n\n{body}\n\nOr build your own partner.")
        labels = [f"{titled(p.cls)}: {p.name}" for p in ready] + ["Build your own partner", "Cancel"]

        def picked(i: int | None) -> None:
            if i is None or i > len(ready):
                self._cancel_new_game(self._first_new)
                return
            if i == len(ready):
                self._build_partner(state)
                return
            self._name_partner(state, ready[i])

        self.push_screen(ChoicePrompt(f"🤝 Choose {hero.name}'s partner", body, labels), picked)

    def _name_partner(self, state: GameState, ready: worlds.Hero, name: str | None = None) -> None:
        def named(chosen: str | None) -> None:
            if not chosen:
                self._pick_partner(state)
                return
            if chosen.lower() == state.character.name.lower():
                self.notify(naming.partners_named("Your partner needs a name of their own."), severity="warning")
                self._name_partner(state, ready, chosen)
                return

            def with_pronouns(pronouns: str | None) -> None:
                if not pronouns:
                    self._name_partner(state, ready, chosen)
                    return
                partner = worlds.make_hero(ready, chosen, level=state.character.level)
                partner.pronouns = pronouns
                state.partner = partner
                self._begin(state)

            self.choose_pronouns(chosen, with_pronouns)

        self.push_screen(NamePrompt(name or ready.name, "partner"), named)

    @work(thread=True, exclusive=True, group="create")
    def _build_partner(self, state: GameState) -> None:
        """Build-your-own for the partner, at the hero's level, off the UI thread like the hero's."""
        self.call_from_thread(self.notify, f"Now make {state.character.name}'s partner.", timeout=6)
        ch = creation.build_your_own(self.ask_choice, lambda default: self._ask(NamePrompt(default, "partner"), None),
                                     lambda name: self._ask(PronounPrompt(name), None),
                                     lambda name, text: self._ask(BackstoryPrompt(name, text), None),
                                     level=state.character.level, who="partner")
        if ch is None:  # backed out: to the ready-made partners (or out, if there are none)
            if self._world and self._world.partners:
                self.call_from_thread(self._pick_partner, state)
            else:
                self.call_from_thread(self._cancel_new_game, self._first_new)
            return
        state.partner = ch
        self.call_from_thread(self._begin, state)

    def _heroes(self) -> list[tuple[str, str, str, Callable[[str], Character]]]:
        """The ready-made heroes on offer, as (class shown, name, what they're like, make one named this): the
        setting's own, or the game's whose class and species are in its world."""
        if self._world and self._world.heroes:
            out = []
            for h in self._world.heroes:
                classes = [titled(c) for c in h.classes or [h.cls]]
                kind = classes[0] if len(classes) == 1 else f"{', '.join(classes[:-1])} or {classes[-1]}"
                who = f"{titled(h.lineage if h.species == 'elf' and h.lineage else h.species)} {kind}"
                about = (f"{who}" + ("" if len(classes) > 1 else f", {titled(h.background)}")  # (versions: it's
                         + f". {h.backstory.split('. ')[0].rstrip('.')}.")  # their label already)
                name = " / ".join(n.split()[0] for n, _ in h.names) if len(h.names) > 1 else h.name
                out.append((h.label or (classes[0] if len(classes) == 1 else titled(h.background)), name, about,
                            lambda n, h=h, **pick: worlds.make_hero(h, n, **pick)))
            return out
        out = []
        for cls, (name, about, kw) in PREMADES.items():
            if not naming.allowed("class", cls) or not naming.allowed("species", kw["species"]):
                continue
            if naming.active():  # ("Goliath fighter. A tough..." in the world's names)
                kind = kw.get("lineage") if kw["species"] == "elf" else kw["species"]
                about = f"{titled(kind)} {titled(cls)}. {about.split('. ', 1)[-1]}"
            out.append((titled(cls), name, about, lambda n, cls=cls: premade(cls, n)))
        return out

    def _pick_hero(self, first: bool = False, page: int = 0) -> None:
        """Pick one of the ready-made heroes (six to a page), then name them."""
        heroes = self._heroes()
        book = creation.pages(list(range(len(heroes))))
        if not book:  # (a setting that leaves out every ready-made hero: build one)
            self._build_hero(first)
            return
        page = min(page, len(book) - 1)
        order = book[page]
        flip = creation.flip_label(page, len(book))
        body = "\n\n".join(f"{i}. {heroes[h][0]}: {heroes[h][2]}" for i, h in enumerate(order, 1))
        body += ("\n\nAll are level 3, with a healing potion." if first
                 else "\n\nYour current game stays saved: /load switches back to it.")
        if page < len(book) - 1:
            body += f"\nMore on the next page: {', '.join(heroes[h][0] for h in book[page + 1])}."
        species = [sp for sp in O.SPECIES if naming.allowed("species", sp)]
        body += ("\nOr build your own: choose " + ("species, " if len(species) > 1 else "")
                 + "background, scores and skills.")
        labels = [f"{heroes[h][0]}: {heroes[h][1]}" for h in order] + ([flip] if flip else [])
        labels.append("Build your own hero")
        labels.append(f"Cancel (start as {self.state.character.name})" if first else "Cancel")
        build = len(labels) - 2

        def picked(i: int | None) -> None:
            if flip and i == len(order):
                self._pick_hero(first, (page + 1) % len(book))
                return
            if i == build:
                self._build_hero(first)
                return
            if i is None or i > build:
                self._cancel_new_game(first)
                return
            self._hero_versions(order[i], first)

        self.push_screen(ChoicePrompt("⚔ Choose your hero", body, labels), picked)

    def _setting_hero(self, hero: int):
        """The setting's ready-made hero behind this place in the list (None: one of the game's own)."""
        heroes = self._world.heroes if self._world and self._world.heroes else []
        return heroes[hero] if hero < len(heroes) else None

    def _hero_versions(self, hero: int, first: bool, pick: dict | None = None) -> None:
        """A ready-made hero who comes in versions: the pronouns (and so the name), then the class."""
        h, pick = self._setting_hero(hero), dict(pick or {})
        back = (lambda: self._pick_hero(first, hero // creation.PER_PAGE))
        if h and len(h.names) > 1 and "who" not in pick:
            def chose(i: int | None) -> None:
                if i is None or i >= len(h.names):
                    back()
                    return
                self._hero_versions(hero, first, {**pick, "who": i})
            self.push_screen(ChoicePrompt("👤 Who are they?", "The same hero, with the pronouns you'd like:",
                                          [f"{n} ({p})" for n, p in h.names] + ["◀ Back"]), chose)
            return
        if h and len(h.classes) > 1 and "cls" not in pick:
            def chose_class(i: int | None) -> None:
                if i is None or i >= len(h.classes):
                    if len(h.names) > 1:
                        self._hero_versions(hero, first, {k: v for k, v in pick.items() if k != "who"})
                    else:
                        back()
                    return
                self._hero_versions(hero, first, {**pick, "cls": h.classes[i]})
            body = "\n\n".join(f"{i}. {titled(c)}: {naming.note('class', c) or creation.CLASS_BLURBS[c]}"
                                for i, c in enumerate(h.classes, 1))
            self.push_screen(ChoicePrompt("⚔ Which class?", body, [titled(c) for c in h.classes] + ["◀ Back"]),
                             chose_class)
            return
        self._name_hero(hero, first, pick=pick)

    def _name_hero(self, hero: int, first: bool, name: str | None = None, pick: dict | None = None) -> None:
        shown, default, _about, make = self._heroes()[hero]
        h, pick = self._setting_hero(hero), dict(pick or {})
        if h:
            default = h.names[pick.get("who", 0)][0]

        def named(chosen: str | None) -> None:
            if not chosen:
                if h and (len(h.names) > 1 or len(h.classes) > 1):
                    self._hero_versions(hero, first)
                else:
                    self._pick_hero(first, hero // creation.PER_PAGE)
                return
            state = GameState(make(chosen, **pick) if h else make(chosen), location=start_location())
            if state.save_path().exists():
                self.notify(f"There's already a saved game for {chosen}. Use /load to continue it, or pick "
                            "another name.", severity="warning", timeout=8)
                self._name_hero(hero, first, chosen, pick)
                return

            def with_pronouns(pronouns: str | None) -> None:
                if not pronouns:
                    self._name_hero(hero, first, chosen, pick)  # back to the name
                    return
                state.character.pronouns = pronouns
                self._begin(state)

            if "who" in pick:  # (picked already, with the name that goes with them)
                self._begin(state)
                return
            self.choose_pronouns(chosen, with_pronouns)

        self.push_screen(NamePrompt(name or default, shown), named)

    @work(thread=True, exclusive=True, group="create")
    def _build_hero(self, first: bool) -> None:
        """Build-your-own runs off the UI thread, so each question can wait for its answer."""
        ch = creation.build_your_own(self.ask_choice, self._ask_new_name,
                                     lambda name: self._ask(PronounPrompt(name), None),
                                     lambda name, text: self._ask(BackstoryPrompt(name, text), None))
        if ch is None:  # backed out: to the list of heroes (or out, if the setting has none to list)
            self.call_from_thread(self._pick_hero if self._heroes() else self._cancel_new_game, first)
            return
        self.call_from_thread(self._begin, GameState(ch, location=start_location()))

    def _ask_new_name(self, default: str) -> str | None:
        """Ask for a name no saved game uses yet."""
        while True:
            name = self._ask(NamePrompt(default, "hero"), None)
            if not name or not save_path_for(name).exists():
                return name
            self.call_from_thread(self.notify, f"There's already a saved game for {name}. Pick another name, "
                                  "or use /load to continue it.", severity="warning", timeout=8)
            default = name

    def choose_pronouns(self, name: str, done: Callable[[str | None], None], intro: str = "",
                        back: str = creation.BACK) -> None:
        """Ask how people should refer to the hero (or let them type their own), then done(pronouns), or
        done(None) if they go back."""
        title, body, options = creation.pronoun_question(name)

        def picked(i: int | None) -> None:
            if i is not None and i < len(PRONOUNS):
                done(PRONOUNS[i])
            elif i == len(PRONOUNS):
                self.push_screen(PronounPrompt(name), lambda own: done(own) if own else
                                 self.choose_pronouns(name, done, intro, back))
            else:
                done(None)

        self.push_screen(ChoicePrompt(title, intro + body, options + [back]), picked)

    def _ensure_pronouns(self, then: Callable[[], None]) -> None:
        """A hero saved before pronouns were asked: ask once (Not now asks again next time), then carry on."""
        ch = self.state.character
        if ch.pronouns:
            then()
            return

        def done(pronouns: str | None) -> None:
            if pronouns:
                ch.pronouns = pronouns
                self.state.save()
                self.refresh_panels()
            then()

        self.choose_pronouns(ch.name, done, intro="The game now asks for your hero's pronouns, so the GM gets them "
                             "right. ", back="Not now")

    def _start_placeholder(self) -> None:
        self.placeholder = False
        self.state.save()
        self._show_story()
        if self.gm.online and not self.gm.started:
            self.ask_gm(None, opening=True)

    def load_game(self) -> None:
        """Switch to another saved game. The current one is saved first."""
        if self.busy:
            self.notify("Wait for the GM to finish first.")
            return
        here = self.state.save_path().resolve()
        games, unreadable = [], []
        for path in saved_games()[:8]:
            st = try_load(path, unreadable) if path.resolve() != here else self.state
            if st is None:
                continue
            now = " (playing now)" if path.resolve() == here else ""
            games.append((path, (f"{st.character.name}, {st.character.summary_line.split(' · ')[0]}, "
                                 f"{st.time_str.split(' (')[0]}{now}")))
        if unreadable:
            self.notify(unreadable_note(unreadable), severity="error", timeout=20)
        if not games:
            self.notify("There are no saved games yet.")
            return

        def picked(i: int | None) -> None:
            if i is None or i >= len(games) or games[i][0].resolve() == here:
                return
            st = try_load(games[i][0], unreadable := [])
            if st is None:
                self.notify(unreadable_note(unreadable), severity="error", timeout=20)
                return
            self.switch_game(st)

        self.push_screen(ChoicePrompt("📂 Load a saved game", "Your current game is saved before switching.",
                                      [label for _, label in games] + ["Cancel"]), picked)

    def switch_game(self, state: GameState) -> None:
        """Save this game and carry on with another one, with its own GM conversation."""
        if not self.placeholder:
            self.state.save()
        self.placeholder = False
        self.gm.close()
        self.state = state
        worlds.use(state)
        self.gm = make_game_master(state, self.dice)
        self.refresh_bindings()  # (F3 shows only in a game with a partner)
        self._note_story_moved()
        self.held_mechanics = []
        self.query_one(CharacterSheet).state = state
        self.query_one(SidePanel).state = state
        state.save()
        self._show_story()
        self._ensure_pronouns(self._open_story)

    def on_unmount(self) -> None:
        if actions.ask_reroll == self.ask_reroll:
            actions.ask_reroll = None
        if actions.ask_choice == self.ask_choice:
            actions.ask_choice = None
        if actions.ask_roll == self.ask_roll:
            actions.ask_roll = None
        if actions.on_dice == self._dice_rolled:
            actions.on_dice = None
        self.gm.close()

    def ask_reroll(self, what: str) -> bool:
        """Ask the player about Heroic Inspiration."""
        return bool(self._ask(RerollPrompt(what), False))

    def ask_choice(self, title: str, body: str, options: list[str], verbatim: bool = False) -> int | None:
        """Ask the player to pick an option (spend a feature, push an enemy...)."""
        return self._ask(ChoicePrompt(title, body, options, verbatim=verbatim), None)

    def ask_roll(self, label: str, stakes: str, sides: list[int] | None = None) -> bool:
        """actions.ask_roll, from a worker: one of the hero's rolls waits for the player to make it (Ctrl+R), as a
        die in the story (sides: the dice, if not one d20). If the app closes first, the roll is made anyway, as
        quitting at a popup answers it."""
        if threading.current_thread() is threading.main_thread():
            return False
        go = threading.Event()
        self.call_from_thread(self._roll_waits, label, stakes, go, sides)
        while not go.wait(0.25):
            if not self.is_running:
                return False
        return True

    def _roll_waits(self, label: str, stakes: str, go: threading.Event, sides: list[int] | None = None) -> None:
        self._gm_finish_block()  # (the GM's words after it go below the die)
        self._landing = False
        if self._die_view is not None and self.die.get("phase") == "waiting" and self.state.pending_roll:
            old, self._die_view, self.die = self._die_view, None, {}  # (the GM's check waits: it comes back after
            self.state.log[:] = [e for e in self.state.log if e is not old.entry]  # this one, below it)
            old.remove()
        self._new_die(f"🎲 {escape(label)}", label, stakes, sides)
        self.die = {"phase": "waiting", "face": None, **({"sides": list(sides)} if sides else {})}
        self._go = go
        quick = self.query_one("#quick", Static)
        self._quick_was = quick.render()  # (what it said: the GM thinking, say; it says that again after)
        quick.update("[#e0af68]● Waiting for your roll…[/]")
        self._show_die()

    def _release_roll(self) -> None:
        """The player rolled the die that was waiting in the middle of something: it goes on, and lands."""
        go, self._go = self._go, None
        if go is not None:
            self._landing = True
            self.query_one("#quick", Static).update(self._quick_was)
            go.set()

    def _ask(self, screen: ModalScreen, fallback):
        """Show a question and wait for the answer. Called from a worker thread (commands and the GM run
        in one), which waits; on the UI thread itself waiting would freeze the screen, so it gives up."""
        if threading.current_thread() is threading.main_thread():
            return fallback
        answered = threading.Event()
        answer: list = []

        def done(result) -> None:
            answer.append(result)
            answered.set()

        self.call_from_thread(self.push_screen, screen, done)
        while not answered.wait(0.25):
            if not self.is_running:
                return fallback
        return answer[0]

    # ── Input ───────────────────────────────────────────────────────────────
    def on_input_submitted(self, event: Input.Submitted) -> None:
        line = event.value.strip()
        event.input.value = ""
        if not line:
            return
        if self.die.get("phase") == "landed" and not self.state.pending_roll:  # (it stays in the story, landed)
            self.die, self._die_view = {}, None
        if line.split()[0].lower() in ("/notes", "/note"):  # (even while the GM is talking: nothing to wait for)
            if line.split()[1:]:
                self.show_events(commands.c_notes(self.state, self.dice, line.split(None, 1)[1]).events)
                if not self.busy:
                    self.state.save()
            else:
                self.action_notes()
            return
        if self.busy:
            event.input.value = line
            self.notify("The GM is still talking…")
            return
        if line.startswith("/"):
            self.run_command(line)
            return
        if stories.over(self.state):  # (Stop Adventure: the closing scene was the last one)
            self.query_one(StoryLog).add("info", f"[dim]{escape(self.state.story['title'])} is over, so the story "
                                                 "takes no more turns. Commands still work, and /newgame starts a "
                                                 "new hero and story.[/dim]")
            return
        self.show("player", escape(line))
        if self.gm.online:
            self.ask_gm(line)
        else:
            self.query_one(StoryLog).add("info", self.offline_note(heard=False))

    def offline_note(self, heard: bool = True) -> str:
        first = "The GM is offline, so nobody hears that" if not heard else "The GM is offline"
        if self._why_offline is None:  # (worked out once: it can ask the Claude CLI, which takes a moment)
            self._why_offline = offline_reason()
        return (f"[dim]{first}: {escape(self._why_offline)} Commands like /roll and /check work without "
                f"the GM.[/dim]")

    def run_command(self, line: str) -> None:
        if self.busy:
            self.notify("The GM is still talking…")
            return
        word = line.split()[0].lower()
        if word in ("/newgame", "/new"):
            self.new_game()
            return
        if word == "/load":
            self.load_game()
            return
        if word in ("/switchgm", "/local"):  # (/local was its own command in 0.1.3)
            if word == "/local":
                self.notify("/local is part of /switchgm now: pick \"A local model\".", timeout=8)
            self.switch_gm()
            return
        if word == "/signout":
            self.sign_out_chatgpt()
            return
        if word == "/apikey":
            words = [w.lower() for w in line.split()[1:]]
            kind = next((k for k in ("gemini", "openrouter", "claude") if k in words), None)
            self.api_key(forget="forget" in words, kind=kind)
            return
        self.busy = True
        commands.gm_online = self.gm.online  # /rest asks the GM when there is one
        self._command_worker(line)

    @work(thread=True, exclusive=True, group="command")
    def _command_worker(self, line: str) -> None:
        # Off the UI thread, so a roll can stop and ask about Heroic Inspiration.
        actions.TYPED[0] = True  # (the player typed it, or pressed its key: its own rolls are made at once)
        try:
            outcome = commands.handle(self.state, self.dice, line)
        except Exception as e:  # noqa: BLE001 - one bad command must never close the whole game
            outcome = commands.Outcome([error(unexpected(e))])
        finally:
            actions.TYPED[0] = False
            self._to_screen(setattr, self, "busy", False)
        self._to_screen(self._command_done, outcome)

    def _to_screen(self, fn, *args) -> None:
        """Run fn on the UI thread. If the player quit while a worker was busy (say at a popup, which then takes
        its "no" answer), the work still finishes and is saved, so quitting can't undo a bad roll."""
        if self.is_running:
            try:
                self.call_from_thread(fn, *args)
                return
            except RuntimeError:  # the app closed in between
                pass
        self.state.save()

    def _command_done(self, outcome: commands.Outcome) -> None:
        self._landing = False
        self.show_events(outcome.events)
        self.state.save()
        self.refresh_panels()
        if outcome.ask_gm and self.gm.online:  # (/ideas: apart from the story, so a turn's held mechanics wait)
            self.ask_gm(outcome.ask_gm, keep_held=True)
        elif outcome.narrate and self.gm.online:
            self.held_mechanics += [e.gm for e in outcome.events if e.gm]
            if not outcome.batch:
                self.ask_gm(None)

    def _note_story_moved(self) -> None:
        """Say so when this story had to move to the other connection (its GM there got a recap)."""
        came = getattr(self.gm, "moved_from", None)
        if came:
            was = {"cli": "your Claude CLI login", "api": "a Claude API key", "gemini": "Gemini",
                   "local": "a local model", "chatgpt": "ChatGPT", "openrouter": "OpenRouter"}
            now = {"cli": "your Claude CLI login", "api": "your Claude API key", "gemini": "Gemini",
                   "local": "your local model", "chatgpt": "your ChatGPT plan", "openrouter": "OpenRouter"}
            self.notify(f"This story was played through {was[came]}, and carries on with {now[self.gm.backend]} "
                        "now. The GM has been given a recap of the story so far, to pick up where you left off.",
                        timeout=15)

    # ── The API key ─────────────────────────────────────────────────────────
    # The key is never shown in full, logged in the story, saved in the game or sent to the GM.
    def api_key(self, forget: bool = False, kind: str | None = None) -> None:
        """/apikey: add, replace or forget the key for the GM in use (or the one named: claude, gemini or openrouter)."""
        using = settings.get("backend") or getattr(self.gm, "backend", "")
        kind = kind or (using if using in ("gemini", "openrouter") else "claude")
        name = {"gemini": "Gemini API key", "openrouter": "OpenRouter key"}.get(kind, "API key")
        if forget:
            if kind == "gemini":
                gemini_save_tier(None)
            if settings.forget_key(kind):
                self.notify(f"Your saved {name} is gone." + (" The GM goes offline from the next start."
                                                             if self.gm.online else ""))
            else:
                self.notify(f"There's no saved {name} to forget.")
            return
        if kind == "gemini":
            self.ask_gemini_key()
            return
        if kind == "openrouter":
            self.ask_openrouter_key()
            return
        if api_key_source() == "env":
            self.notify("Your API key comes from ANTHROPIC_API_KEY, which wins over a saved one. Change it there.",
                        timeout=12)
            return

        def answered(key: str | None) -> None:
            if not key:
                return
            try:
                settings.save_key(key)
            except OSError as e:
                self.notify(escape(f"Couldn't save the key ({e})."), severity="error", timeout=15)
                return
            if self.gm.online:  # (playing through the Claude CLI: this story stays there, so the GM remembers it)
                self.notify(f"API key saved (…{key[-4:]}). This story carries on through the Claude CLI, where the GM "
                            "remembers it; new stories use the key.", timeout=15)
                return
            self.gm.close()
            self.gm = make_game_master(self.state, self.dice)
            self._note_story_moved()
            self._why_offline = None
            self.refresh_panels()
            if not self.gm.online:
                self.notify("Key saved, but the GM still can't connect.", severity="warning")
                return
            self.notify(f"API key saved (…{key[-4:]}). The GM is connected.", timeout=10)
            if not self.placeholder and not self.gm.started and not self.busy:
                self.ask_gm(None, opening=True)

        self.push_screen(KeyPrompt(), answered)

    # ── Which GM: Claude, Gemini, ChatGPT, OpenRouter or a local model ─────
    def choose_gm(self, then: Callable[[], None]) -> None:
        """The first start: Claude (its usual check follows), Gemini (the key), ChatGPT (signing in) or a local model
        (its address). Then carry on with then()."""
        def picked(i: int | None) -> None:
            if i == 1:
                self.use_gemini(then)
            elif i == 2:
                self.settings_made = False  # (so no Claude key popup follows)
                self.use_chatgpt(then)
            elif i == 3:
                self.settings_made = False
                self.use_openrouter(then)
            elif i == 4:
                self.settings_made = False
                self.ask_local(then)
            else:
                self.ask_claude_model(then)

        self.push_screen(ChoicePrompt("📓 Which GM do you want to use?", GM_QUESTION, GM_OPTIONS, escape=False),
                         picked)

    def switch_gm(self) -> None:
        """/switchgm: the first start's question, any time. The story moves to the GM picked, with a recap."""
        def picked(i: int | None) -> None:
            if i == 0:
                self.ask_claude_model(self.use_claude, cancel=True)
            elif i == 1:
                self.use_gemini()
            elif i == 2:
                self.use_chatgpt()
            elif i == 3:
                self.use_openrouter()
            elif i == 4:
                self.ask_local()

        self.push_screen(ChoicePrompt("📓 Which GM do you want to use?", GM_QUESTION, [*GM_OPTIONS, "Cancel"]),
                         picked)

    def ask_claude_model(self, then: Callable[[], None], cancel: bool = False) -> None:
        """Which Claude model tells the story (saved as the model setting), then then(). Cancel: nothing changes."""
        def picked(i: int | None) -> None:
            if i is None or i >= len(CLAUDE_MODELS):
                if not cancel:
                    then()
                return
            try:
                settings.set_value("model", CLAUDE_MODELS[i][1])
            except OSError as e:
                self.notify(escape(f"Couldn't write the settings file ({e})."), severity="error", timeout=15)
                return
            then()

        options = [label for label, _ in CLAUDE_MODELS] + (["Cancel"] if cancel else [])
        self.push_screen(ChoicePrompt("📓 Which Claude?", CLAUDE_MODEL_QUESTION, options, escape=cancel), picked)

    def use_claude(self) -> None:
        """Claude: through the API key if there is one, as a new story would, otherwise the Claude CLI login."""
        backend = "api" if api_key_available() else "cli"
        try:
            settings.set_value("backend", backend)
        except OSError as e:
            self.notify(escape(f"Couldn't write the settings file ({e})."), severity="error", timeout=15)
            return
        self._reconnect_gm()
        if self.gm.online:
            how = "your Claude API key" if backend == "api" else "your Claude CLI login"
            model = MODEL_NAMES.get(settings.get("model") or "", "")
            self.notify(f"The GM is Claude{f' ({model})' if model else ''} now, through {how}.", timeout=10)

    # ── ChatGPT: the player's plan, after signing in through their browser ──
    # The login is never shown, logged in the story, saved in the game or sent to the GM (chatgpt_login).
    def use_chatgpt(self, then: Callable[[], None] | None = None) -> None:
        """ChatGPT: straight away if the game is signed in with the plan allowed, otherwise sign in first."""
        if chatgpt_login.plan_allowed():
            self._chatgpt_ready(then)
            return

        def answered(i: int | None) -> None:
            if i == 0:
                self._start_chatgpt_sign_in(then)
            elif then:
                then()

        self.push_screen(ChoicePrompt("Sign in with ChatGPT", CHATGPT_SIGN_IN, ["Continue with ChatGPT", "Cancel"]),
                         answered)

    def _start_chatgpt_sign_in(self, then: Callable[[], None] | None) -> None:
        if self._chatgpt_waiting:
            self._chatgpt_waiting.set()  # (an earlier sign-in still waiting: stop it, this one replaces it)
        self._chatgpt_waiting = threading.Event()
        self.notify("Opening ChatGPT in your browser. Sign in there and allow Quill & Dice, then come back here.",
                    timeout=20)
        self._chatgpt_sign_in(self._chatgpt_waiting, then)

    @work(thread=True, group="chatgpt-sign-in")
    def _chatgpt_sign_in(self, cancelled: threading.Event, then: Callable[[], None] | None) -> None:
        try:
            chatgpt_login.sign_in(cancelled=cancelled)  # (off the UI thread: it waits for the browser)
            problem = ""
        except chatgpt_login.SignInError as e:
            problem = str(e)
        except Exception as e:  # noqa: BLE001 - never let the sign-in close the game
            problem = f"Signing in didn't work ({type(e).__name__}). Try again."
        if not cancelled.is_set():
            self._to_screen(self._chatgpt_signed_in, problem, then)

    def _chatgpt_signed_in(self, problem: str, then: Callable[[], None] | None) -> None:
        self._chatgpt_waiting = None
        if problem:
            self.notify(escape(problem), severity="warning", timeout=15)
        elif not chatgpt_login.plan_allowed():
            self.notify("You're signed in, but Quill & Dice wasn't allowed to use your ChatGPT plan, so the GM can't "
                        "use it. To allow it, pick ChatGPT in /switchgm again.", severity="warning", timeout=20)
        else:
            self._chatgpt_ready(then)
            return
        if then:
            then()

    def _chatgpt_ready(self, then: Callable[[], None] | None) -> None:
        try:
            settings.set_value("backend", "chatgpt")
        except OSError as e:
            self.notify(escape(f"Couldn't write the settings file ({e}), so ChatGPT is only used until you quit."),
                        severity="warning", timeout=15)
            os.environ["QUILL_BACKEND"] = "chatgpt"
        self._reconnect_gm()
        who = chatgpt_login.account()
        if self.gm.online:
            self.notify(escape("The GM is ChatGPT now, through your ChatGPT plan" + (f" ({who})." if who else ".")),
                        timeout=12)
        if not chatgpt_login.load().get("welcomed"):  # (shown once: the first time the plan is used)
            chatgpt_login.mark_welcomed()
            self.push_screen(ChoicePrompt("You're using your ChatGPT plan", CHATGPT_WELCOME, ["Got it"]),
                             lambda _: then() if then else None)
            return
        if then:
            then()

    def sign_out_chatgpt(self) -> None:
        """/signout: sign the game out of ChatGPT (revoked at OpenAI, then forgotten here)."""
        if not chatgpt_login.signed_in():
            self.notify("The game isn't signed in to ChatGPT.")
            return
        self.notify("Signing out of ChatGPT…", timeout=5)
        self._chatgpt_sign_out()

    @work(thread=True, group="chatgpt-sign-out")
    def _chatgpt_sign_out(self) -> None:
        who = chatgpt_login.account()
        confirmed = chatgpt_login.sign_out()  # (off the UI thread: it asks OpenAI)
        self._to_screen(self._chatgpt_signed_out, who, confirmed)

    def _chatgpt_signed_out(self, who: str, confirmed: bool) -> None:
        name = f" ({who})" if who else ""
        if confirmed:
            self.notify(escape(f"Signed out of ChatGPT{name}."), timeout=10)
        else:
            self.notify(escape(f"Signed out of ChatGPT{name} on this computer, but OpenAI didn't confirm it. To be "
                               "sure, disconnect Quill & Dice in ChatGPT's settings."), severity="warning", timeout=20)
        if getattr(self.gm, "backend", "") == "chatgpt":
            self._reconnect_gm()

    # ── OpenRouter: an API key, then a model ────────────────────────────────
    # The key is never shown in full, logged in the story, saved in the game or sent anywhere but OpenRouter.
    def use_openrouter(self, then: Callable[[], None] | None = None) -> None:
        """OpenRouter: the key (if there isn't one yet), then which model, then switch the GM to it."""
        if gm_local.openrouter_key():
            self._choose_openrouter_model(then)
        else:
            self.ask_openrouter_key(then, choose_model=True)

    def ask_openrouter_key(self, then: Callable[[], None] | None = None, problem: str = "",
                           choose_model: bool = False) -> None:
        def answered(key: str | None) -> None:
            if not key:
                if then:
                    then()
                return
            self.notify("Checking the key with OpenRouter…", timeout=5)
            self._check_openrouter_key(key, then, choose_model)

        self.push_screen(KeyPrompt("openrouter", problem), answered)

    @work(thread=True, exclusive=True, group="openrouter-key")
    def _check_openrouter_key(self, key: str, then: Callable[[], None] | None, choose_model: bool) -> None:
        found = gm_local.check_openrouter_key(key)  # (off the UI thread: it asks OpenRouter)
        self._to_screen(self._openrouter_key_checked, key, found, then, choose_model)

    def _openrouter_key_checked(self, key: str, found: str, then: Callable[[], None] | None,
                                choose_model: bool) -> None:
        if found == "bad":
            self.ask_openrouter_key(then, "OpenRouter didn't accept that key. Check it, and paste it again.",
                                    choose_model)
            return
        try:
            settings.save_key(key, "openrouter")
        except OSError as e:
            self.notify(escape(f"Couldn't save the key ({e})."), severity="error", timeout=15)
            if then:
                then()
            return
        if found == "unknown":
            self.notify("The game couldn't check the key with OpenRouter just now. If it's wrong, the GM will say "
                        "so.", severity="warning", timeout=12)
        if choose_model:
            self._choose_openrouter_model(then)
            return
        if getattr(self.gm, "backend", "") == "openrouter" or settings.get("backend") == "openrouter":
            self._reconnect_gm()
            if self.gm.online:
                self.notify(f"OpenRouter key saved (…{key[-4:]}). The GM is connected.", timeout=10)
        else:
            self.notify(f"OpenRouter key saved (…{key[-4:]}). To play with it, type /switchgm.", timeout=12)
        if then:
            then()

    def _choose_openrouter_model(self, then: Callable[[], None] | None) -> None:
        self.notify("Asking OpenRouter which models it has…", timeout=5)
        self._load_openrouter_models(then)

    @work(thread=True, exclusive=True, group="openrouter-models")
    def _load_openrouter_models(self, then: Callable[[], None] | None) -> None:
        try:
            models = gm_local.models_list()  # (off the UI thread: it asks OpenRouter)
        except (gm_local.LocalError, ConnectionError):
            models = None
        self._to_screen(self._pick_openrouter_model, models, then)

    def _pick_openrouter_model(self, models: dict | None, then: Callable[[], None] | None) -> None:
        """The recommended models (with their price), the one in use, or typing another."""
        current = settings.get("openrouter_model")
        names = [n for n, _ in gm_local.RECOMMENDED if models is None or models.get(n, {}).get("tools")]
        words = dict(gm_local.RECOMMENDED)
        if current and current not in names:
            names.insert(0, current)
            words[current] = "the one you use now"

        def label(name: str) -> str:
            price = gm_local.price_guess(models[name]) if models and name in models else ""
            price = "" if not price or price in words.get(name, "") else f", {price}"  # (not "free, …, free")
            return f"{name}: {words[name]}{price}"

        body = ("Which model tells the story? Prices are a rough guess for one turn of the story; OpenRouter "
                "charges what each model costs, and the top bar shows what you've spent.")
        if models is None:
            body += "\n\nThe game couldn't reach OpenRouter to check the models or their prices just now."

        def picked(i: int | None) -> None:
            if i is not None and i < len(names):
                self._use_openrouter_model(names[i], models, then)
            elif i == len(names):
                self._type_openrouter_model(models, then)
            elif then:
                then()

        self.push_screen(ChoicePrompt("Pick an OpenRouter model", body,
                                      [*map(label, names), "Type another model", "Cancel"]), picked)

    def _type_openrouter_model(self, models: dict | None, then: Callable[[], None] | None,
                               problem: str = "", name: str = "") -> None:
        def typed(name: str | None) -> None:
            if not name:
                self._pick_openrouter_model(models, then)  # (back to the list)
                return
            info = models.get(name) if models is not None else None
            if models is not None and info is None:
                self._type_openrouter_model(models, then, f"OpenRouter has no model called {name}. Check the "
                                            "spelling on its Models page.", name)
            elif info is not None and not info["tools"]:
                self._type_openrouter_model(models, then, f"{name} can't use tools (the game's actions), which "
                                            "the GM needs. Pick another.", name)
            else:
                self._use_openrouter_model(name, models, then)

        self.push_screen(ModelPrompt(name or settings.get("openrouter_model") or "", problem), typed)

    def _use_openrouter_model(self, name: str, models: dict | None, then: Callable[[], None] | None) -> None:
        try:
            for setting, value in (("openrouter_model", name), ("backend", "openrouter")):
                settings.set_value(setting, value)
        except OSError as e:
            self.notify(escape(f"Couldn't write the settings file ({e})."), severity="error", timeout=15)
            if then:
                then()
            return
        self._reconnect_gm()
        if self.gm.online:
            price = f" ({gm_local.price_guess(models[name])})" if models and name in models else ""
            self.notify(escape(f"The GM is {name} through OpenRouter{price}."), timeout=12)
        if then:
            then()

    # ── A local model (experimental) ────────────────────────────────────────
    def ask_local(self, then: Callable[[], None] | None = None, problem: str = "",
                  address: str | None = None, name: str | None = None) -> None:
        """Ask where the local model runs and what it's called, check it answers, and switch the GM to it."""
        def answered(pair: tuple[str, str] | None) -> None:
            if not pair:
                if then:
                    then()
                return
            if pair == self._local_failed:  # (the same again after a failed check: the player wants it anyway)
                self._local_checked(pair, ("ok", ""), then)
                return
            self.notify(f"Checking {pair[0]}…", timeout=5)
            self._check_local(pair, then)

        self.push_screen(LocalPrompt(address or gm_local.url(), name or gm_local.model() or "qwen3:8b", problem),
                         answered)

    @work(thread=True, exclusive=True, group="local-check")
    def _check_local(self, pair: tuple[str, str], then: Callable[[], None] | None) -> None:
        found = gm_local.check(*pair)  # (off the UI thread: it asks the other computer)
        self._to_screen(self._local_checked, pair, found, then)

    def _local_checked(self, pair: tuple[str, str], found: tuple[str, str], then: Callable[[], None] | None) -> None:
        (address, name), (status, detail) = pair, found
        if status != "ok":
            self._local_failed = pair
            why = (f"{address} has no model called {name}. It has: {detail}. For Ollama, run `ollama pull {name}` "
                   "on that computer." if status == "no-model" else
                   f"Couldn't reach {address} ({detail}). Is the program running, and does that computer accept "
                   "connections from your network?")
            self.ask_local(then, why + " Press Enter again to use it anyway.", address, name)
            return
        self._local_failed = None
        try:
            for setting, value in (("local_url", address), ("local_model", name), ("backend", "local")):
                settings.set_value(setting, value)
        except OSError as e:
            self.notify(escape(f"Couldn't write the settings file ({e})."), severity="error", timeout=15)
            if then:
                then()
            return
        self._reconnect_gm()
        if self.gm.online:
            self.notify(f"The GM is {name} on {address} (experimental). A turn can take a while on an ordinary "
                        "computer.", timeout=12)
        if then:
            then()

    def use_gemini(self, then: Callable[[], None] | None = None) -> None:
        try:
            settings.set_value("backend", "gemini")
        except OSError as e:
            self.notify(escape(f"Couldn't write the settings file ({e}), so Gemini is only used until you quit."),
                        severity="warning", timeout=15)
            os.environ["QUILL_BACKEND"] = "gemini"
        self.settings_made = False  # (so no Claude key popup follows)
        if gemini_key_source():
            self._reconnect_gm()
            if then:
                then()
            return
        self.ask_gemini_key(then)

    def ask_gemini_key(self, then: Callable[[], None] | None = None, problem: str = "") -> None:
        def answered(key: str | None) -> None:
            if not key:
                self._why_offline = None
                if then:
                    then()
                return
            self.notify("Checking the key with Google…", timeout=5)
            self._check_gemini_key(key, then)

        self.push_screen(KeyPrompt("gemini", problem), answered)

    @work(thread=True, exclusive=True, group="gemini-key")
    def _check_gemini_key(self, key: str, then: Callable[[], None] | None) -> None:
        tier = gemini_check_key(key)  # (off the UI thread: it asks Google)
        self._to_screen(self._gemini_key_checked, key, tier, then)

    def _gemini_key_checked(self, key: str, tier: str, then: Callable[[], None] | None) -> None:
        if tier == "bad":
            self.ask_gemini_key(then, "Google didn't accept that key. Check it, and paste it again.")
            return
        try:
            settings.save_key(key, "gemini")
            gemini_save_tier(tier)  # (free: the GM spaces its requests out)
        except OSError as e:
            self.notify(escape(f"Couldn't save the key ({e})."), severity="error", timeout=15)
            if then:
                then()
            return
        if self.gm.online and getattr(self.gm, "backend", "") != "gemini" and settings.get("backend") != "gemini":
            self.notify(f"Gemini key saved (…{key[-4:]}). This story carries on with Claude. To play with Gemini, "
                        "type /switchgm.", timeout=15)
        else:
            self._reconnect_gm()
            if self.gm.online:
                self.notify(f"Gemini key saved (…{key[-4:]}). The GM is connected.", timeout=10)
        if tier == "unknown":
            self.notify("The game couldn't check the key with Google just now. If it's wrong, the GM will say so.",
                        severity="warning", timeout=12)
        if tier == "free":
            self.push_screen(ChoicePrompt("🆓 This is a free Gemini key", FREE_TIER_NOTE, ["Ok"]),
                             lambda _: then() if then else None)
        elif then:
            then()

    def _reconnect_gm(self) -> None:
        """Connect the GM again (after a key or the GM choice changed), and start the story if it's waiting."""
        self.gm.close()
        self.gm = make_game_master(self.state, self.dice)
        self._note_story_moved()
        self._why_offline = None
        self.refresh_panels()
        if not self.gm.online:
            self.notify(escape(f"The GM can't connect: {offline_reason()}"), severity="warning", timeout=15)
            return
        if not self.placeholder and not self.gm.started and not self.busy:
            self.ask_gm(None, opening=True)

    # ── Telling the player about a newer version ───────────────────────────
    # Only popups and toasts: none of it goes in the story log, the save or anything sent to the GM.
    @work(thread=True, exclusive=True, group="updates")
    def _check_for_update(self) -> None:
        release = updates.newer_release()  # (in the background: the game never waits on the internet)
        if release and self.is_running:
            with contextlib.suppress(RuntimeError):  # (the app closed in between)
                self.call_from_thread(self._update_found, release)

    def _update_found(self, release: updates.Release) -> None:
        if release.version != self.update_offered:
            self.update_waiting = release
            if self._update_retry is None:  # (else the popup is already waiting for the screen to be free)
                self._offer_update()

    def _offer_update(self) -> None:
        """Show the update popup once the screen is free: never in the middle of a roll, a popup or the GM."""
        self._update_retry = None
        release = self.update_waiting
        if release is None:
            return
        if self.busy or isinstance(self.screen, ModalScreen):
            self._update_retry = self.set_timer(2, self._offer_update)
            return
        self.update_waiting, self.update_offered = None, release.version
        self._update_popup(release)

    def _update_popup(self, release: updates.Release) -> None:
        can_update = not browser.in_tab() and updates.update_steps() is not None  # (a tab can't restart the game)
        body = f"Quill & Dice {release.version} is out (you have {__version__}).\n\n"
        if can_update:
            body += "Update now closes the game (it's saved), installs the new version and starts it again."
        elif updates.how_installed() == "download":
            body += "To update, download the new version: View changelog opens its page, with the downloads at the end."
        else:
            body += f"To update, run: {updates.by_hand()}"
        options = ["View changelog", "Update now", "Not now"] if can_update else ["View changelog", "Not now"]

        def answered(pick: int | None) -> None:
            choice = options[pick] if pick is not None else "Not now"
            if choice == "View changelog":
                self.open_url(release.url)
                self.notify(f"Opening the changelog in your browser. If it doesn't open: {release.url}", timeout=12)
                self.call_later(self._update_popup, release)  # back to the choice: update now, or not now
            elif choice == "Update now":
                if not self.placeholder:
                    self.state.save()
                self.update_on_exit = release.version
                self.exit()  # (main() installs the update once the game has closed, then starts it again)
            else:
                updates.remember(release.version)  # not again for this version

        self.push_screen(ChoicePrompt("🆕 Update available", body, options), answered)

    # ── Talking to the GM ───────────────────────────────────────────────────
    def ask_gm(self, text: str | None, opening: bool = False, keep_held: bool = False) -> None:
        mechanics, self.held_mechanics = ([], self.held_mechanics) if keep_held else (self.held_mechanics, [])
        self.quiet_turn = keep_held  # (/ideas: the ideas show under the story, and any words the GM adds don't)
        self.busy = True
        self._gm_turn = True
        inp = self.query_one(Input)
        inp.disabled = True
        self.query_one("#quick", Static).update("[#bb9af7]● The GM is thinking…[/]")
        self._gm_worker(text, mechanics, opening)

    @work(thread=True, exclusive=True)
    def _gm_worker(self, text: str | None, mechanics: list[str], opening: bool) -> None:
        callbacks = dict(
            on_text_start=lambda: self._to_screen(self._gm_start),
            on_text=lambda t: self._to_screen(self._gm_text, t),
            on_events=lambda ev: self._to_screen(self._gm_events, ev),
        )
        try:
            if opening:
                result = self.gm.opening(**callbacks)
            else:
                result = self.gm.turn(text, mechanics, **callbacks)
        except Exception as e:  # noqa: BLE001 - nor one bad GM turn
            result = TurnResult(error=unexpected(e), error_title="Something went wrong")
        self._to_screen(self._gm_done, result, mechanics, text, opening)

    def _gm_start(self) -> None:
        self._gm_finish_block()
        self._gm_widget = self.query_one(StoryLog).start_gm()

    def _gm_text(self, text: str) -> None:
        if self.quiet_turn:
            return
        if not self._gm_widget:
            self._gm_start()
        self._gm_buf += text
        self._gm_widget.update(f"[b]📓 Game Master[/b]\n{gm_markup(self._gm_buf)}")
        self.query_one(StoryLog).scroll_end(animate=False)

    def _gm_finish_block(self) -> None:
        if self._gm_buf.strip():
            self.state.add_log("gm", gm_markup(self._gm_buf))
        self._gm_buf = ""
        self._gm_widget = None

    def _gm_events(self, events: list[Event]) -> None:
        self._gm_finish_block()
        self.show_events(events)
        self.state.save()  # what the GM's tools did is kept even if the app closes before the GM finishes
        self.refresh_panels()

    def _gm_done(self, result: TurnResult, mechanics: list[str], text: str | None = None,
                 opening: bool = False) -> None:
        self._gm_finish_block()
        unfixed = bug_log.still_refused(self.state)  # (a refusal the GM didn't put right: it says why, in words;
        if unfixed and not (result.text or "").strip() and not result.error:  # only if it said nothing, the ✗)
            self.show_events(unfixed)
        self.quiet_turn = False
        self._landing = False
        later, self._die_later, self._gm_turn = self._die_later, None, False
        if later and self.state.pending_roll:  # (after all the GM said, above the roll's result to come)
            self._new_die(later)
        if result.error and result.unheard:
            self.held_mechanics = mechanics + self.held_mechanics  # not delivered; sent with the next turn
        self.busy = False
        self.state.save()
        self.refresh_panels()
        inp = self.query_one(Input)
        inp.disabled = False
        inp.focus()
        if result.note:  # (about the connection, not the story: a toast, never the log)
            self.notify(escape(result.note), severity="warning", timeout=15)
        if result.error:
            self._gm_problem(result, text, opening)

    def _gm_problem(self, result: TurnResult, text: str | None, opening: bool) -> None:
        """The GM couldn't answer: say why in a popup, with Retry and Ok. It's about this computer and Claude, not
        the story, so like the update popup none of it goes in the story log, the save or anything sent to the GM.
        """
        words = text if result.unheard and text else None
        body = result.error
        if words:
            body += ("\n\nThe GM didn't get your last message. Retry sends it again; Ok puts it back in the box "
                     "below, so you can send it when you're ready.")
        elif not result.unheard:
            body += "\n\nRetry asks the GM to carry on from where it stopped."

        def answered(pick: int | None) -> None:
            if pick == 0:  # Retry: the same turn again (fight results waiting to be told go with it)
                if self.busy:
                    return
                if result.unheard:
                    self.ask_gm(text, opening=opening)
                else:
                    self.ask_gm(None)
            elif words:  # Ok: keep their words, so nothing has to be typed again
                self.query_one(StoryLog).remove_said(self.state, escape(words))
                self.state.save()
                inp = self.query_one(Input)
                if not inp.value:
                    inp.value = words
                    inp.cursor_position = len(words)

        self.push_screen(ChoicePrompt(f"⚠ {result.error_title}", body, ["Retry", "Ok"]), answered)

    def show_events(self, events: list[Event]) -> None:
        for e in events:
            if e.text:
                self.show(e.kind, e.text)

    def show(self, kind: str, text: str) -> None:
        if kind != "player":  # (the player's own words stay as they wrote them: "drink" isn't made "take")
            text = naming.in_text(text)  # (in a setting, its names: "20 gp" shows as "20 Crowns")
        if kind == "die" and self._gm_turn:  # (the GM often asks before it's done talking: the die goes after)
            self._die_later = text
            return
        if kind == "die":
            self._new_die(text)
            return
        self.state.add_log(kind, text)
        self.query_one(StoryLog).add(kind, text)

    def refresh_panels(self) -> None:
        self.query_one(CharacterSheet).refresh(recompose=True)
        self.query_one(SidePanel).refresh(recompose=True)
        s = self.state
        if s.partner is not None:  # (F3 comes and goes as fights start and end)
            self._name_partner_key()
            self.refresh_bindings()
        if self.gm.online:
            cost = self.gm.cost()
            spend = ("" if cost is None else " · under 1¢" if 0 < cost < 0.005  # (not "$0.00", which reads as free)
                     else f" · ${cost:.2f}")
            gm = f"[#9ece6a]● GM: {escape(self.gm.label)}{spend}[/]"
        else:
            gm = "[#e0af68]● GM offline[/]"
        self.query_one("#meta", Label).update(f"📍 {escape(s.location)}  ·  {s.time_str}  ·  {gm}")
        if self.busy:
            return
        quick = self.query_one("#quick", Static)
        quick.update(quick_bar(bool(s.encounter)))  # (a roll waiting is the die's to say, in the story)
        waits = self.die.get("phase") in ("waiting", "rolling")
        if s.pending_roll and (self._die_view is None or not waits):  # (an older save, from before the die; or
            self._new_die(f"🎲 {die_label(s.pending_roll)}")  # another roll came first: it waits below that)
        elif not s.pending_roll and waits and self._die_view is not None and self._go is None and not self.die.get(
                "then"):  # (not a reroll's spin: the roll was made)
            view, self.die, self._die_view = self._die_view, {}, None
            view.draw()  # (the roll was cancelled: "not rolled")
        self._show_die()

    # ── The die on screen ───────────────────────────────────────────────────
    ROLL_TIME = 1.4  # seconds the die flips before the roll is made and shown

    def _new_die(self, text: str, label: str | None = None, why: str = "", sides: list[int] | None = None) -> None:
        """A roll to make: a die in the story, where it was asked for, waiting for Ctrl+R. Without a label, it's
        the roll the GM asked for (pending_roll)."""
        if self._die_view is not None and self.die.get("phase") != "landed":  # (asked again, or something else)
            old, self._die_view = self._die_view, None
            old.draw()
        p = None if label else self.state.pending_roll
        self.state.add_log("die", text)
        entry = self.state.log[-1]
        if label:
            entry["die"] = {"label": naming.in_text(label), "why": naming.in_text(why)}
            if sides:
                entry["die"]["sides"] = list(sides)
        elif p:
            why = " · ".join(naming.in_text(str(t)) for t in (p.get("reason"), p.get("swayed")) if t)
            entry["die"] = {"label": naming.in_text(die_label(p)), "why": why}
        self._die_view = self.query_one(StoryLog).add_die(entry)
        self.die = {"phase": "waiting", "face": None} if p or label else {}
        self._show_die()

    def _show_die(self) -> None:
        view, d = self._die_view, self.die
        mode = settings.get("dice") or "on roll"
        spinning = d.get("phase") == "rolling" or (d.get("phase") == "waiting" and mode == "always")
        (self._die_timer.resume if spinning and view is not None else self._die_timer.pause)()
        if view is None:
            return
        if d.get("phase") in ("waiting", "rolling"):
            view.draw({"phase": d["phase"], "face": d.get("face") if spinning else None,
                       "faces": d.get("faces") if spinning else None,
                       "squash": d.get("squash", 1.0) if d["phase"] == "rolling" else 1.0,
                       "turn": d.get("turn", 0.0) if d["phase"] == "rolling" else 0.0,
                       "progress": d.get("progress", 0.0), "seed": d.get("start", 0.0)})
        else:
            view.draw()  # (landed: its line in the log has the roll)

    def _die_tick(self) -> None:
        """A new face while the die spins: quick at first, then slower, and when the time's up, the real roll."""
        d = self.die
        now = time.monotonic()
        if d.get("phase") == "rolling":
            gone = now - d["start"]
            if gone >= self.ROLL_TIME:
                self._die_timer.pause()
                if d.get("then"):  # (a reroll's spin: it lands on the new roll)
                    self.die = {}
                    self._land(*d["then"])
                    return
                d["phase"] = "waiting"  # (until the roll lands: _d20_rolled)
                (self._release_roll if self._go is not None else self._make_roll)()
                return
            d["squash"], d["turn"], half = dice_art.flip(gone / self.ROLL_TIME)
            d["progress"] = gone / self.ROLL_TIME
            if half == d.get("half"):  # (a new number each time it turns face-on again)
                self._show_die()
                return
            d["half"] = half
        elif now < d.get("next", 0):
            return
        else:
            d["next"] = now + 0.12
        d["face"] = _SPIN.choice([n for n in range(1, 21) if n != d.get("face")])
        if d.get("sides"):  # (several dice: each shows a face of its own kind)
            d["faces"] = [_SPIN.randint(1, n) for n in d["sides"]]
        self._show_die()

    def _make_roll(self) -> None:
        p = self.state.pending_roll
        if p:
            self._landing = True
            self.run_command("/check" if p["kind"] == "check" else "/save")

    def _d20_rolled(self, natural: int | None, ok: bool | None) -> None:
        """actions.on_d20, from the command's thread: the roll the GM asked for is made; the die lands on it (and
        again on a reroll, like Heroic Inspiration's)."""
        if self._landing:
            self._to_screen(self._land, natural, ok)

    def _dice_rolled(self, rolled: list[tuple[int, int]]) -> None:
        """actions.on_dice, from the command's thread: the player's dice (not a d20) are rolled; they land on it."""
        if self._landing:
            self._to_screen(self._land_dice, rolled)

    def _land_dice(self, rolled: list[tuple[int, int]]) -> None:
        self.die = {"phase": "landed", "faces": [list(r) for r in rolled]}
        if self._die_view is not None:
            self._die_view.entry.setdefault("die", {}).update(faces=[list(r) for r in rolled], landed=True)
        self._show_die()

    def _land(self, natural: int | None, ok: bool | None) -> None:
        d = self.die
        if d.get("then"):  # (spinning again for a reroll: it lands on the newest)
            d["then"] = (natural, ok)
            return
        if d.get("phase") == "landed" and d.get("face") != natural:  # (a reroll, as Heroic Inspiration's: it spins
            self.die = {"phase": "rolling", "start": time.monotonic(), "face": d.get("face"), "then": (natural, ok)}
            self._show_die()  # again, then lands on the new roll)
            return
        self.die = {"phase": "landed", "face": natural, "ok": ok}
        if self._die_view is not None:
            self._die_view.entry.setdefault("die", {}).update(face=natural, ok=ok, landed=True)
        self._show_die()

    # ── Key actions ─────────────────────────────────────────────────────────
    def action_roll(self) -> None:
        if self._go is not None:  # (a roll in the middle of something: the GM's turn, or a monster's)
            if self.die.get("phase") == "rolling":
                return
            if (settings.get("dice") or "on roll") == "still":
                self._release_roll()
                return
            self.die = {"phase": "rolling", "start": time.monotonic(), "face": self.die.get("face"),
                        **({"sides": self.die["sides"]} if self.die.get("sides") else {})}  # (2d4: two d4s spin)
            self._show_die()
            return
        p = self.state.pending_roll
        if p:
            if self.busy or self.die.get("phase") == "rolling":
                return
            if (settings.get("dice") or "on roll") == "still":
                self._make_roll()
                return
            self.die = {"phase": "rolling", "start": time.monotonic(), "face": self.die.get("face")}
            self._show_die()
        else:
            inp = self.query_one(Input)
            inp.value = "/roll "
            inp.cursor_position = len(inp.value)
            inp.focus()

    def action_end_turn(self) -> None:
        self.run_command("/end")

    def action_partner(self) -> None:
        """F3: flip between the hero and the partner (the sheet on the left is who acts)."""
        if self.busy:
            self.notify("Wait for the GM to finish first.")
            return
        self.show_events(commands.handle(self.state, self.dice, "/partner").events)
        self.refresh_panels()

    def action_help(self) -> None:
        self.run_command("/help")

    def action_notes(self) -> None:
        """F4 (or /notes): the player's own notes, in their panel. It opens even while the GM is talking, so a
        clue can be written down as it's heard; only over the game itself, not over another popup."""
        if len(self.screen_stack) > 1:
            return
        def closed(text: str | None) -> None:
            if text is None or text == self.state.notes:
                return
            self.state.notes = text
            if not self.busy:  # (while the GM is talking, its own save at the end of the reply keeps them)
                self.state.save()
            self.notify("📝 Notes saved.")
        self.push_screen(NotesPrompt(self.state.notes), closed)

    def action_save(self) -> None:
        path = self.state.save()
        self.notify(f"Saved to {path}")


_SPIN = random.Random()  # (the spinning die's faces: never the game's own dice)


def die_label(p: dict) -> str:
    """What a roll the GM asked for is, under the die: "Wisdom (Insight) check · DC 12 · with Advantage"."""
    stat = str(p["stat"])
    if stat.upper()[:3] in rules.ABILITY_NAMES and (p["kind"] == "save" or stat.upper() in rules.ABILITY_NAMES):
        name = rules.ABILITY_NAMES[stat.upper()[:3]]
    elif stat.lower() in rules.SKILLS:
        name = f"{rules.ABILITY_NAMES[rules.SKILLS[stat.lower()]]} ({titled(stat.lower())})"
    else:
        name = titled(stat)
    kind = "saving throw" if p["kind"] == "save" else "check"
    edge = {1: " · with Advantage", -1: " · with Disadvantage"}.get(p.get("adv", 0), "")
    whose = f" · {p['whose']} rolls" if p.get("whose") else ""
    return f"{name} {kind}{whose} · DC {p['dc']}{edge}"


START_LOCATION = "The road to Millbrook"
START_PLACES = (  # (a random adventure starts in one of these, not on a road: the GM's own story grows from it)
    "A ferry crossing a wide river", "A market town on fair day", "A lighthouse on a stormy coast",
    "A mountain monastery", "A border fort in the hills", "A crowded city dock", "A village at harvest time",
    "A travelling circus camp", "A fishing island", "A walled city's lower quarter", "A hilltop shrine",
    "A marsh village on stilts", "A desert oasis town", "A lord's manor on a feast day", "A riverside mill town")


def start_location() -> str:
    """Where a new hero starts a random adventure, until the GM says: in a setting, its name ("Solace Bay")."""
    world = naming.current()
    return world["title"] if world and world.get("title") else random.choice(START_PLACES)


def unexpected(e: Exception) -> str:
    """What to tell the player when something in the game itself went wrong."""
    return (f"Something went wrong in the game ({type(e).__name__}: {str(e)[:200]}), so that may not have finished. "
            "You can carry on playing. If it keeps happening, please report it.")


def saved_games() -> list[Path]:
    """Save files, most recently played first."""
    return sorted(SAVE_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)


def set_aside(path: Path) -> Path:
    """Move a save the game can't read out of the way (renamed, never deleted), so it isn't overwritten."""
    bad, n = path.with_name(path.name + ".corrupt"), 1
    while bad.exists():
        n += 1
        bad = path.with_name(f"{path.name}.corrupt{n}")
    path.replace(bad)
    return bad


def try_load(path: Path, unreadable: list[str]) -> GameState | None:
    """Load a save, or set it aside and note its new name if it can't be read."""
    try:
        return GameState.load(path)
    except Exception:  # noqa: BLE001 - a broken file can fail in any way; the game must still open
        try:
            unreadable.append(str(set_aside(path)))
        except OSError:
            unreadable.append(str(path))
        return None


def load_or_new() -> tuple[GameState | None, list[str]]:
    """The most recently played save that can be read (None if there's none), and any set aside on the way."""
    unreadable: list[str] = []
    for path in saved_games():
        st = try_load(path, unreadable)
        if st:
            return st, unreadable
    return None, unreadable


def unreadable_note(paths: list[str]) -> str:
    return (f"Couldn't read {'this save' if len(paths) == 1 else 'these saves'}, so "
            f"{'it was' if len(paths) == 1 else 'they were'} set aside (renamed, not deleted): {', '.join(paths)}")


def main() -> None:
    download = getattr(sys, "frozen", False)  # the double-click download (PyInstaller) opens in the browser
    options = [a for a in sys.argv[1:] if not a.startswith("-psn_")]  # (older macOS adds -psn_… from Finder)
    if options[:1] == ["--browser"] or (download and not options):  # `quill --browser`: in a browser tab
        raise SystemExit(browser.serve())
    made = settings.write_default()  # (the first start: every setting explained, all switched off)
    moved = move_old_saves()  # (saves used to be kept next to the code)
    app = DungeonApp(saves_moved=moved, settings_made=made)
    app.run()
    if browser.in_tab() and browser.WINDOWS:
        browser.finish(app.return_code or 0)  # (Textual's input thread would keep the tab's game open forever)
    if app.update_on_exit:  # the player chose "Update now": install it now that nothing is using the game's files
        updates.update_and_restart(app.update_on_exit)


def needs_a_key() -> bool:
    """Whether an API key is the missing piece: the game's packages are there, but there's no key, and Claude
    Code can't be used (or the player chose the API)."""
    from .. import gm as gm_mod
    if settings.get("backend") in ("gemini", "local", "chatgpt", "openrouter"):
        return False  # (Gemini and OpenRouter ask for their own keys; a local model and ChatGPT need none)
    if api_key_source() or not gm_mod._installed("anthropic") or settings.get("backend") == "cli":
        return False
    from ..gm_cli import cli_available
    return settings.get("backend") == "api" or not cli_available()


def moved_note(moved: list[str], left: list[str]) -> str | None:
    """What to tell the player after their saves were moved to the new folder, if anything was."""
    if not moved and not left:
        return None
    note = f"Your saved games now live in {SAVE_DIR}" if moved else ""
    if left:
        note += (". " if note else "") + (f"These stayed in {OLD_SAVE_DIR}, because a file with the same name is "
                                          f"already in {SAVE_DIR}: {', '.join(left)}")
    return note + "."

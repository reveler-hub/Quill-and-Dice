"""
Mockup of the single-player D&D TUI, with Claude as the Game Master.

All data here is placeholder. Nothing is connected to Claude yet. This file
only shows the layout and look. Run it with:  python mockup.py
"""

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Footer, Input, Label, ProgressBar, Static

# ── Placeholder game state ───────────────────────────────────────────────────

CHARACTER = {
    "name": "Thalia Brightwind",
    "race": "Half-Elf",
    "cls": "Ranger",
    "level": 3,
    "hp": 19, "hp_max": 28,
    "ac": 15, "speed": 30, "init": "+3", "prof": "+2",
    "xp": 1450, "xp_next": 2700,
    "abilities": [("STR", 12), ("DEX", 16), ("CON", 14),
                  ("INT", 10), ("WIS", 15), ("CHA", 13)],
    "conditions": ["Poisoned"],
}

INVENTORY = [
    ("⚔", "Longbow", "1d8 piercing"),
    ("🗡", "Shortsword ×2", "1d6 piercing"),
    ("🏹", "Arrows", "×17"),
    ("🧪", "Potion of Healing", "×2"),
    ("🪢", "Rope (50 ft)", ""),
    ("🔦", "Torch", "×3"),
]

COMBAT = [
    ("▶", "Thalia", "you", "19/28", "player"),
    (" ", "Goblin Boss", "18", "■■■■□", "enemy"),
    (" ", "Goblin", "12", "■■□□□", "enemy"),
    (" ", "Goblin", "7", "■■■■■", "enemy"),
]

QUESTS = [
    ("◆", "Find the missing caravan", True),
    ("◇", "Return the amulet to Mira", False),
]

STORY = [
    ("gm", "The torchlight trembles as you step into the collapsed mine shaft. "
           "Somewhere ahead, metal scrapes against stone. Then comes a guttural "
           "laugh. Three goblins burst from behind a rusted ore cart, and the "
           "largest snarls: [i]\"Fresh meat for the boss!\"[/i]"),
    ("roll", "Initiative · d20 + 3 → [b]16[/b] + 3 = [b]19[/b]   You act first!"),
    ("player", "I draw my longbow and shoot the goblin boss."),
    ("roll", "Attack · d20 + 5 → [b]14[/b] + 5 = [b]19[/b] vs AC 17 · [b green]HIT[/b green]"),
    ("roll", "Damage · 1d8 + 3 → [b]6[/b] + 3 = [b]9[/b] piercing"),
    ("gm", "Your arrow takes the goblin boss in the shoulder. It staggers back "
           "into the cart with a howl of rage. The two smaller goblins look at "
           "each other nervously. Then they charge you, scimitars raised.\n\n"
           "[b]What do you do?[/b]"),
]

TIP = ("[b]Armor Class (AC)[/b] is how hard you are to hit. An attacker must "
       "roll [i]equal to or higher[/i] than your AC. Yours is 15.")


def mod(score: int) -> str:
    m = (score - 10) // 2
    return f"+{m}" if m >= 0 else str(m)


# ── Widgets ──────────────────────────────────────────────────────────────────

class CharacterSheet(VerticalScroll):
    def compose(self) -> ComposeResult:
        c = CHARACTER
        yield Static(f"[b]{c['name']}[/b]", classes="char-name")
        yield Static(f"{c['race']} {c['cls']} · Level {c['level']}", classes="muted")

        yield Static(f"[b]HP[/b]  {c['hp']} / {c['hp_max']}", classes="stat-label")
        hp = ProgressBar(total=c["hp_max"], show_eta=False, show_percentage=False, id="hp-bar")
        hp.progress = c["hp"]
        yield hp

        yield Static(f"[b]XP[/b]  {c['xp']} / {c['xp_next']}", classes="stat-label")
        xp = ProgressBar(total=c["xp_next"], show_eta=False, show_percentage=False, id="xp-bar")
        xp.progress = c["xp"]
        yield xp

        with Horizontal(classes="badges"):
            for label, val in [("AC", c["ac"]), ("SPD", c["speed"]),
                               ("INIT", c["init"]), ("PROF", c["prof"])]:
                yield Static(f"[dim]{label}[/dim]\n[b]{val}[/b]", classes="badge")

        yield Static("ABILITIES", classes="section-title")
        for row in (c["abilities"][:3], c["abilities"][3:]):
            with Horizontal(classes="abilities"):
                for name, score in row:
                    yield Static(f"[dim]{name}[/dim]\n[b]{mod(score)}[/b]\n[dim]{score}[/dim]",
                                 classes="ability")

        yield Static("CONDITIONS", classes="section-title")
        for cond in c["conditions"]:
            yield Static(f"☠ {cond}  [dim]disadv. on attacks[/dim]", classes="condition")


class StoryLog(VerticalScroll):
    def compose(self) -> ComposeResult:
        for kind, text in STORY:
            if kind == "gm":
                yield Static(f"[b]🐉 Game Master[/b]\n{text}", classes="msg msg-gm")
            elif kind == "player":
                yield Static(f"[b]🧝 You[/b]\n{text}", classes="msg msg-player")
            else:
                yield Static(f"🎲 {text}", classes="msg msg-roll")
        yield Static("[dim]● Claude is thinking…[/dim]", classes="thinking")


class SidePanel(VerticalScroll):
    def compose(self) -> ComposeResult:
        yield Static("⚔ COMBAT · Round 1", classes="section-title combat-title")
        for turn, name, init, hp, kind in COMBAT:
            yield Static(f"{turn} {name:<12} [dim]{init:>3}[/dim]  {hp}",
                         classes=f"combatant {kind}")

        yield Static("SPELL SLOTS", classes="section-title")
        yield Static("1st  [b #7aa2f7]● ● ○[/]   [dim]Hunter's Mark[/dim]", classes="row")

        yield Static("INVENTORY", classes="section-title")
        for icon, item, note in INVENTORY:
            yield Static(f"{icon} {item}  [dim]{note}[/dim]", classes="row")
        yield Static("[dim]🪙 42 gp · 15 sp[/dim]", classes="row")

        yield Static("QUESTS", classes="section-title")
        for icon, quest, active in QUESTS:
            style = "b" if active else "dim"
            yield Static(f"[{style}]{icon} {quest}[/{style}]", classes="row")

        yield Static("💡 NEW PLAYER TIP", classes="section-title tip-title")
        yield Static(TIP, classes="tip")


class DnDApp(App):
    TITLE = "Dungeon Master"
    CSS = """
    Screen { background: #0f111a; color: #c0caf5; }

    #topbar {
        height: 1; background: #1a1b26; color: #bb9af7; padding: 0 1;
    }
    #topbar .title { width: 1fr; text-style: bold; }
    #topbar .meta  { width: auto; color: #565f89; }

    #main { height: 1fr; }

    CharacterSheet, SidePanel {
        width: 34; background: #13141f; padding: 0 1;
        border: round #2a2e45; border-title-color: #bb9af7;
        scrollbar-size-vertical: 1;
    }
    SidePanel { width: 38; }

    #center { width: 1fr; }
    StoryLog {
        height: 1fr; padding: 0 1; background: #0f111a;
        border: round #2a2e45; border-title-color: #e0af68;
        scrollbar-size-vertical: 1;
    }

    .char-name    { color: #e0af68; margin-top: 1; }
    .muted        { color: #565f89; margin-bottom: 1; }
    .stat-label   { margin-top: 0; }
    ProgressBar   { margin-bottom: 1; }
    ProgressBar Bar { width: 30; }
    #hp-bar Bar > .bar--bar { color: #f7768e; background: #2a1a22; }
    #xp-bar Bar > .bar--bar { color: #9ece6a; background: #1c2618; }

    .badges   { height: 4; }
    .badge    {
        width: 1fr; height: 4; content-align: center middle; text-align: center;
        border: round #2a2e45; color: #7dcfff;
    }
    .abilities { height: 5; }
    .ability {
        width: 1fr; height: 5; text-align: center; content-align: center middle;
        border: round #2a2e45; color: #c0caf5;
    }

    .section-title { color: #bb9af7; text-style: bold; margin-top: 1; }
    .combat-title  { color: #f7768e; }
    .condition     { color: #9ece6a; }
    .row           { color: #c0caf5; }
    .combatant.player { color: #7dcfff; text-style: bold; }
    .combatant.enemy  { color: #f7768e; }
    .tip-title     { color: #e0af68; }
    .tip { background: #1f1d2b; color: #a9b1d6; padding: 0 1; border-left: thick #e0af68; }

    .msg        { margin: 1 0 0 0; padding: 0 1; }
    .msg-gm     { border-left: thick #bb9af7; color: #c0caf5; }
    .msg-player { border-left: thick #7dcfff; color: #a9d8ff; background: #141a26; }
    .msg-roll   { color: #e0af68; background: #1c1a14; margin: 0; padding: 0 2; }
    .thinking   { margin-top: 1; padding: 0 1; }

    #quick { height: 1; padding: 0 1; color: #565f89; }
    Input {
        background: #13141f; border: round #7aa2f7; color: #c0caf5;
    }
    Input:focus { border: round #bb9af7; }
    Footer { background: #1a1b26; }
    """

    BINDINGS = [
        ("ctrl+r", "mock('roll')", "Roll dice"),
        ("f2", "mock('inventory')", "Inventory"),
        ("f3", "mock('journal')", "Journal"),
        ("ctrl+s", "mock('save')", "Save"),
        ("f1", "mock('rules')", "Rules help"),
        ("ctrl+q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        with Horizontal(id="topbar"):
            yield Label("⚔  DUNGEON MASTER  ·  The Lost Mine", classes="title")
            yield Label("Session 4  ·  Day 3, Evening  ·  🟢 Claude connected", classes="meta")

        with Horizontal(id="main"):
            sheet = CharacterSheet()
            sheet.border_title = "Character"
            yield sheet

            with Vertical(id="center"):
                log = StoryLog()
                log.border_title = "The Story"
                yield log
                yield Static("Quick: [b #7aa2f7]/roll 1d20+5[/]  [b #7aa2f7]/attack[/]  "
                             "[b #7aa2f7]/cast[/]  [b #7aa2f7]/check stealth[/]  "
                             "[b #7aa2f7]/ask[/] [dim]rules Q[/dim]",
                             id="quick")
                yield Input(placeholder="What do you do?  (e.g. \"I dodge behind the ore cart\")")

            panel = SidePanel()
            panel.border_title = "Adventure"
            yield panel

        yield Footer()

    def action_mock(self, feature: str) -> None:
        self.notify(f"Mockup only: '{feature}' is not wired up yet.")


if __name__ == "__main__":
    DnDApp().run()

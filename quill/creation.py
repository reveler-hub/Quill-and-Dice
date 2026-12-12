"""Build your own hero, one question at a time (2024 fifth edition rules).

The questions go through callbacks, so the same steps run in the TUI (as popups) and in tests (as a
script): ask(title, body, options) returns the chosen index (or None to give up), ask_name(default) returns a
name (or None), ask_pronouns(name), if given, returns pronouns the player typed (or None), and
ask_backstory(name, text), if given, returns the backstory the player wrote (or None to go back). Every
question ends with "◀ Back", which returns to the step before.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from . import rules
from .character import (
    PREMADES,
    PRONOUNS,
    Character,
    build_character,
    clean_backstory,
    clean_pronouns,
)
from .data import classes as C
from .data import origins as O
from .rules import titled

Ask = Callable[[str, str, list[str]], "int | None"]
AskName = Callable[[str], "str | None"]
AskPronouns = Callable[[str], "str | None"]
AskBackstory = Callable[[str, str], "str | None"]

BACK = "◀ Back"
ARRAY = [15, 14, 13, 12, 10, 8]  # the 2024 standard array

CLASS_BLURBS = {
    "fighter": "a master of weapons and armor. Tough and simple to play, and hits hard.",
    "ranger": "an archer and tracker with a little nature magic. Deadly at range.",
    "rogue": "a sneaky expert at skills who strikes for big damage with Sneak Attack.",
    "wizard": "a spellcaster with powerful magic but few hit points.",
    "cleric": "a divine caster in armor who heals and protects, and burns undead.",
    "barbarian": "a furious warrior who fights without armor. Rages to hit harder and shrug off blows.",
    "paladin": "a holy knight in heavy armor. Smites foes with radiant power and heals with a touch.",
    "sorcerer": "a born spellcaster with magic in the blood. Fewer spells, but bends them with Metamagic.",
    "bard": "a performer whose music is magic. Inspires friends, mocks foes, and is good at every skill.",
    "monk": "a martial artist who fights unarmored with fists and feet. Fast, hard to hit, strikes many times.",
    "warlock": "a spellcaster with power from a pact. Few spell slots, back on a short rest, and a deadly blast.",
    "druid": "a nature priest who casts healing and wild magic, and can turn into a beast (a wolf, a bear...).",
}
SPECIES_BLURBS = {
    "dragonborn": "breathes fire (or acid, cold...) and resists that damage",
    "dwarf": "tough (extra HP), sees in the dark, resists poison",
    "elf": "keen senses, sees in the dark, can't be charmed easily",
    "gnome": "small and clever: advantage on INT, WIS and CHA saves",
    "goliath": "big and strong, with a giant's power",
    "halfling": "small and lucky: rerolls 1s, hard to frighten",
    "human": "versatile: an extra skill, an extra feat, Heroic Inspiration every day",
    "orc": "fierce: gets back up once when knocked out, dashes as a bonus action",
    "tiefling": "fiendish heritage: resists fire, necrotic or poison, and knows a little magic",
}
LINEAGE_BLURBS = {
    "drow": "darkvision out to 120 feet", "high elf": "an extra wizard cantrip", "wood elf": "faster: 35 ft speed",
    "forest gnome": "talks to small animals", "rock gnome": "a tinkerer with clockwork gadgets",
    "abyssal": "resists poison", "chthonic": "resists necrotic", "infernal": "resists fire, knows Fire Bolt",
}
BREATH = {"acid": ["black", "copper"], "lightning": ["blue", "bronze"], "fire": ["brass", "gold", "red"],
          "poison": ["green"], "cold": ["silver", "white"]}


def build_your_own(ask: Ask, ask_name: AskName, ask_pronouns: AskPronouns | None = None,
                   ask_backstory: AskBackstory | None = None) -> Character | None:
    """Walk through making a character. Returns it, or None if the player backs out of the first step."""
    steps = [_class, _species, _background, _level, _scores, _bonus, _skills, _gear, _name,
             partial(_pronouns, ask_pronouns=ask_pronouns), partial(_backstory, ask_backstory=ask_backstory),
             _confirm]
    choices: dict = {}
    i, way = 0, 1
    while 0 <= i < len(steps):
        went = steps[i](choices, ask, ask_name)
        if went is not None:  # (None: a step with nothing to ask, passed in the direction we're going)
            way = 1 if went else -1
        i += way
    return choices.get("character") if i >= len(steps) else None


def _pick(ask: Ask, title: str, body: str, options: list[str]) -> int | None:
    """Ask, with "◀ Back" added at the end. Returns the index, or None for Back (or giving up)."""
    i = ask(title, body, options + [BACK])
    return i if i is not None and 0 <= i < len(options) else None


# ── Steps: each returns True to go on, False to go back ─────────────────────

PER_PAGE = 6  # classes (and ready-made heroes) shown at a time: twelve don't fit on one screen


def pages(order: list[str]) -> list[list[str]]:
    return [order[i:i + PER_PAGE] for i in range(0, len(order), PER_PAGE)]


def flip_label(page: int, count: int) -> str | None:
    """The button that turns the page: 'More ▶' on the first pages, '◀ The first six' on the last."""
    if count < 2:
        return None
    return "More ▶" if page < count - 1 else f"◀ The first {PER_PAGE}"


def _class(c: dict, ask: Ask, _name: AskName) -> bool:
    book = pages(list(PREMADES))
    page = next((n for n, p in enumerate(book) if c.get("cls") in p), 0)
    while True:
        order = book[page]
        flip = flip_label(page, len(book))
        body = "\n\n".join(f"{i}. {titled(cls)}: {CLASS_BLURBS[cls]}" for i, cls in enumerate(order, 1))
        i = _pick(ask, "⚔ Build your hero: class", body, [titled(cls) for cls in order] + ([flip] if flip else []))
        if i is None:
            return False
        if i == len(order):
            page = (page + 1) % len(book)
            continue
        c["cls"] = order[i]
        return True


def _species(c: dict, ask: Ask, _name: AskName) -> bool:
    while True:
        order = list(O.SPECIES)
        body = "\n\n".join(f"{i}. {titled(sp)}: {SPECIES_BLURBS[sp]}" for i, sp in enumerate(order, 1))
        i = _pick(ask, "🧝 Species", body, [titled(sp) for sp in order])
        if i is None:
            return False
        sp = order[i]
        lineage = _lineage(ask, sp)
        if lineage is not False:
            c["species"], c["lineage"] = sp, lineage
            return True


def _lineage(ask: Ask, sp: str) -> str | None | bool:
    """The species' lineage or ancestry, None if it has none, or False to go back to the species list."""
    data = O.SPECIES[sp]
    if sp == "dragonborn":
        kinds = list(BREATH)
        i = _pick(ask, "🐉 Draconic ancestry", "What does your breath weapon do? You also resist that damage.",
                  [titled(k) for k in kinds])
        if i is None:
            return False
        colours = BREATH[kinds[i]]
        if len(colours) == 1:
            return colours[0]
        j = _pick(ask, "🐉 Dragon colour", f"Which kind of {kinds[i]} dragon is your ancestor?",
                  [titled(col) for col in colours])
        return False if j is None else colours[j]
    if sp == "goliath":
        order = list(data["ancestries"])
        labels = [f"{titled(a)}: {data['ancestries'][a]}" for a in order]
        i = _pick(ask, "⛰ Giant ancestry", "Which giant's power do you carry? (It works a few times per long rest.)",
                  labels)
        return False if i is None else order[i]
    options = data.get("lineages") or data.get("legacies")
    if not options:
        return None
    order = list(options)
    title = "🌿 Lineage" if data.get("lineages") else "🔥 Fiendish legacy"
    i = _pick(ask, title, f"Which {titled(sp)} {title.split()[-1].lower()}?",
              [f"{titled(o)}: {LINEAGE_BLURBS.get(o, '')}".rstrip(": ") for o in order])
    return False if i is None else order[i]


def _background(c: dict, ask: Ask, _name: AskName) -> bool:
    order = list(O.BACKGROUNDS)
    lines = []
    for i, bg in enumerate(order, 1):
        b = O.BACKGROUNDS[bg]
        lines.append(f"{i}. {titled(bg)}: raises {'/'.join(b['abilities'])}; skills {', '.join(b['skills'])}; "
                     f"feat {titled(b['feat'])}")
    i = _pick(ask, "📜 Background", "What did you do before adventuring?\n\n" + "\n\n".join(lines),
              [titled(bg) for bg in order])
    if i is None:
        return False
    c["background"] = order[i]
    return True


def _level(c: dict, ask: Ask, _name: AskName) -> bool:
    i = _pick(ask, "⭐ Starting level",
              "Level 3 is recommended when you play alone: more HP and your subclass. Level 1 is the classic "
              "start, and fragile.", ["Level 3 (recommended)", "Level 1"])
    if i is None:
        return False
    c["level"] = 3 if i == 0 else 1
    return True


def _scores(c: dict, ask: Ask, _name: AskName) -> bool:
    cls = c["cls"]
    recommended = PREMADES[cls][2]["abilities"]
    shown = ", ".join(f"{ab} {recommended[ab]}" for ab in rules.ABILITIES)
    i = _pick(ask, "🎲 Ability scores", f"Your scores are the standard array: {', '.join(map(str, ARRAY))}.\n"
              f"Recommended for a {cls}: {shown}.", ["Use the recommended scores", "Assign them myself"])
    if i is None:
        return False
    if i == 0:
        c["abilities"] = dict(recommended)
        return True
    scores: dict[str, int] = {}
    left = list(rules.ABILITIES)
    for value in ARRAY:
        if len(left) == 1:
            scores[left[0]] = value
            break
        j = _pick(ask, f"🎲 Which ability gets the {value}?",
                  f"So far: {', '.join(f'{ab} {v}' for ab, v in scores.items()) or 'nothing yet'}.\n"
                  f"Your class's main ability is {C.CLASSES[cls]['primary']}.",
                  [f"{ab} ({rules.ABILITY_NAMES[ab]})" for ab in left])
        if j is None:
            return _scores(c, ask, _name)  # start this step again
        scores[left.pop(j)] = value
    c["abilities"] = scores
    return True


def _bonus(c: dict, ask: Ask, _name: AskName) -> bool:
    bg = O.BACKGROUNDS[c["background"]]
    abs3 = bg["abilities"]
    main = C.CLASSES[c["cls"]]["primary"]
    options: list[dict[str, int]] = [{a: 2, b: 1} for a in abs3 for b in abs3 if a != b] + [{a: 1 for a in abs3}]
    best = max(range(len(options)), key=lambda k: (options[k].get(main, 0), options[k].get("CON", 0)))
    now = c["abilities"]
    labels = [", ".join(f"+{n} {ab} ({now[ab]}→{min(20, now[ab] + n)})" for ab, n in o.items())
              + (" (recommended)" if k == best else "") for k, o in enumerate(options)]
    i = _pick(ask, f"📈 {titled(c['background'])} ability boost",
              f"Your background raises {', '.join(abs3)}: +2 to one and +1 to another, or +1 to all three.", labels)
    if i is None:
        return False
    c["bonus"] = options[i]
    return True


def _skills(c: dict, ask: Ask, _name: AskName) -> bool:
    data = C.CLASSES[c["cls"]]
    bg_skills = O.BACKGROUNDS[c["background"]]["skills"]
    count = len(data["skills"])
    chosen: list[str] = []
    for n in range(count):
        options = [s for s in data["skill_choices"] if s not in chosen and s not in bg_skills]
        if not options:
            break
        i = _pick(ask, f"🧰 Class skill {n + 1} of {count}",
                  f"Your background already gives you {', '.join(bg_skills)}."
                  + (f" Picked so far: {', '.join(chosen)}." if chosen else ""), [titled(s) for s in options])
        if i is None:
            return False
        chosen.append(options[i])
    have = chosen + bg_skills
    sp = O.SPECIES[c["species"]]
    species_skill = None
    pool = ([s for s in sp["keen_senses"] if s not in have] if sp.get("keen_senses")
            else [s for s in rules.SKILLS if s not in have] if sp.get("extra_skill") else [])
    if pool:
        why = "Keen Senses (elf)" if sp.get("keen_senses") else "Skillful (human)"
        i = _pick(ask, f"🧰 {why}", "Your species gives you one more skill.", [titled(s) for s in pool])
        if i is None:
            return False
        species_skill = pool[i]
        have.append(species_skill)
    skilled: list[str] = []
    if "skilled" in (O.BACKGROUNDS[c["background"]]["feat"], sp.get("origin_feat")):
        for n in range(3):
            pool = [s for s in rules.SKILLS if s not in have]
            i = _pick(ask, f"🧰 Skilled (feat), skill {n + 1} of 3",
                      "Your Skilled feat gives you three more skills of your choice."
                      + (f" Picked so far: {', '.join(skilled)}." if skilled else ""), [titled(s) for s in pool])
            if i is None:
                return False
            skilled.append(pool[i])
            have.append(pool[i])
    expertise: list[str] = []
    n_exp = (2 if c["cls"] == "rogue" or c["cls"] == "bard" and c["level"] >= 2
             else 1 if c["cls"] == "ranger" and c["level"] >= 2 else 0)
    for n in range(n_exp):
        options = [s for s in have if s not in expertise]
        i = _pick(ask, f"🎯 Expertise {n + 1} of {n_exp}",
                  "Expertise doubles your proficiency bonus with a skill. Pick your best ones.",
                  [titled(s) for s in options])
        if i is None:
            return False
        expertise.append(options[i])
    c["skills"], c["species_skill"], c["expertise"], c["skilled"] = chosen, species_skill, expertise, skilled
    return True


def _gear(c: dict, ask: Ask, _name: AskName) -> bool:
    bg = O.BACKGROUNDS[c["background"]]
    kit = ", ".join(f"{item}" + (f" ×{n}" if n > 1 else "") for item, n in bg["kit"])
    i = _pick(ask, "🎒 Background gear", f"You get your class's weapons and armor either way. Your background "
              f"adds either its gear ({kit}) and {bg['gold']} GP, or 50 GP to spend however you like.",
              ["The background's gear", "50 GP instead"])
    if i is None:
        return False
    c["background_gear"] = i == 0
    return True


def _name(c: dict, ask: Ask, ask_name: AskName) -> bool:
    name = ask_name(c.get("name") or PREMADES[c["cls"]][0])
    if not name:
        return False
    c["name"] = " ".join(name.replace("[", "(").replace("]", ")").split())  # (never read as screen markup)
    return True


def pronoun_question(name: str) -> tuple[str, str, list[str]]:
    """The question (title, body, options) asked when a hero is made: the choices, then "Type your own"."""
    body = (f"How should people in the story refer to {name}? The GM uses this whenever someone talks about your "
            "hero. You can change it later with /pronouns.")
    return "🗣 Pronouns", body, [p.capitalize() for p in PRONOUNS] + ["Type your own"]


def _pronouns(c: dict, ask: Ask, _name: AskName, ask_pronouns: AskPronouns | None = None) -> bool:
    title, body, options = pronoun_question(c["name"])
    if not ask_pronouns:
        options = options[:len(PRONOUNS)]
    while True:
        i = _pick(ask, title, body, options)
        if i is None:
            return False
        if i < len(PRONOUNS):
            c["pronouns"] = PRONOUNS[i]
            return True
        own = clean_pronouns(ask_pronouns(c["name"]) or "") if ask_pronouns else ""
        if own:
            c["pronouns"] = own
            return True


BACKSTORY_HELP = ("A few sentences about your hero's past, if you like: where they're from, someone they lost, "
                  "what they're running from. The GM weaves it into the story now and then (an old friend turns "
                  "up, a rumour from home). It's story only: it doesn't change your sheet. You can change it "
                  "later with /backstory.")


def _backstory(c: dict, ask: Ask, _name: AskName, ask_backstory: AskBackstory | None = None) -> bool | None:
    if not ask_backstory:
        return None  # (nobody to type one: tests, or a screen that can't)
    while True:
        i = _pick(ask, "📜 Backstory", BACKSTORY_HELP, ["Write a few lines", "No backstory for now"])
        if i is None:
            return False
        if i == 1:
            c["backstory"] = ""
            return True
        text = ask_backstory(c["name"], c.get("backstory", ""))
        if text is not None and clean_backstory(text):
            c["backstory"] = clean_backstory(text)
            return True


def _confirm(c: dict, ask: Ask, _name: AskName) -> bool:
    ch = build_character(c["name"], c["species"], c["cls"], c["abilities"], level=c["level"],
                         background=c["background"], background_bonus=c["bonus"], lineage=c["lineage"],
                         skills=c["skills"], species_skill=c["species_skill"], expertise=c["expertise"],
                         skilled=c.get("skilled"), background_gear=c["background_gear"])
    ch.pronouns = c.get("pronouns", "")
    ch.backstory = c.get("backstory", "")
    ch.remember_backstory_names()
    scores = ", ".join(f"{ab} {ch.abilities[ab]} ({'+' if ch.mod(ab) >= 0 else ''}{ch.mod(ab)})"
                       for ab in rules.ABILITIES)
    them = f" ({ch.pronouns})" if ch.pronouns else ""
    body = (f"{ch.name}{them}: {ch.summary_line}\nHP {ch.hp}, AC {ch.ac}, speed {ch.speed} ft\n{scores}\n"
            f"Skills: {', '.join(titled(s) for s in ch.skill_profs)}"
            + (f" (expertise: {', '.join(titled(s) for s in ch.expertise)})" if ch.expertise else "")
            + (f"\nSpells: {', '.join(titled(s) for s in ch.spells)}" if ch.spells else "")
            + (f"\nBackstory: {ch.backstory}" if ch.backstory else ""))
    if _pick(ask, "✅ Your hero", body, ["Start the adventure"]) is None:
        return False
    c["character"] = ch
    return True

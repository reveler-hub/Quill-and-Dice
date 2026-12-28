"""Core rules (2024 fifth edition rules, SRD 5.2.1): abilities, skills, proficiency, XP, conditions, glossary.

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1")
by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1
is licensed under the Creative Commons Attribution 4.0 International License.
"""

from __future__ import annotations

from . import naming

ABILITIES = ("STR", "DEX", "CON", "INT", "WIS", "CHA")
ABILITY_NAMES = {
    "STR": "Strength", "DEX": "Dexterity", "CON": "Constitution",
    "INT": "Intelligence", "WIS": "Wisdom", "CHA": "Charisma",
}

SKILLS = {
    "acrobatics": "DEX", "animal handling": "WIS", "arcana": "INT",
    "athletics": "STR", "deception": "CHA", "history": "INT",
    "insight": "WIS", "intimidation": "CHA", "investigation": "INT",
    "medicine": "WIS", "nature": "INT", "perception": "WIS",
    "performance": "CHA", "persuasion": "CHA", "religion": "INT",
    "sleight of hand": "DEX", "stealth": "DEX", "survival": "WIS",
}

# What each skill and ability is for, in plain words (/rules insight, /rules wisdom).
SKILL_USES = {
    "acrobatics": "Keeping your balance and footing: crossing a narrow ledge or icy floor, tumbling, flips, "
                  "slipping out of a grapple.",
    "animal handling": "Calming, steadying or reading an animal: soothing a spooked horse, guessing what a dog will "
                       "do, coaxing a beast to let you pass.",
    "arcana": "Knowing about magic: spells, magic items, strange symbols, other planes and magical creatures.",
    "athletics": "Raw physical effort: climbing, jumping, swimming against a current, forcing a door, grappling.",
    "deception": "Lying convincingly: a false story, a disguise that has to talk, a bluff, hiding what you're up to.",
    "history": "Knowing the past: old kingdoms, wars, famous people, ruins, and the stories behind old things.",
    "insight": "Reading people: is someone lying, scared, hiding something? What do they really want? It's about "
               "the person in front of you, not the world.",
    "intimidation": "Getting your way by threats or a frightening presence.",
    "investigation": "Working things out from clues: searching a room for a hidden catch, finding the weak point of "
                     "a trap, piecing together what happened here.",
    "medicine": "Treating and judging wounds and illness: stopping bleeding, steadying someone who's dying, telling "
                "what killed someone or what's wrong with them.",
    "nature": "Knowing the natural world: plants, animals, weather, terrain, and what lives where.",
    "perception": "Noticing things with your senses: spotting an ambush, hearing footsteps, catching a smell. "
                  "Your passive Perception is what you notice without trying.",
    "performance": "Entertaining an audience: music, dance, storytelling, acting.",
    "persuasion": "Winning someone over honestly: friendly words, a fair deal, a good argument, good manners.",
    "religion": "Knowing about gods and faiths: holy symbols, rites, prayers, temples and their orders, and the "
                "undead and other unholy things.",
    "sleight of hand": "Quick, careful hands: picking a pocket, palming an object, planting something on someone.",
    "stealth": "Not being seen or heard: sneaking past guards, hiding, moving quietly.",
    "survival": "Living off the land: following tracks, hunting, finding your way, finding shelter and water, "
                "reading the weather.",
}
ABILITY_USES = {
    "STR": "Physical power. Used for Athletics, most hand-to-hand attacks, and lifting or breaking things.",
    "DEX": "Agility and quick reflexes. Used for Acrobatics, Sleight of Hand, Stealth, ranged and finesse attacks, "
           "your AC in light armour, and initiative.",
    "CON": "Toughness. Adds to your hit points, and to keeping concentration on a spell when you're hurt.",
    "INT": "Memory and reasoning. Used for Arcana, History, Investigation, Nature and Religion, and a wizard's "
           "spells.",
    "WIS": "Awareness and good judgement. Used for Animal Handling, Insight, Medicine, Perception and Survival, and "
           "a cleric's or ranger's spells.",
    "CHA": "Force of personality. Used for Deception, Intimidation, Performance and Persuasion.",
}


# Total XP needed to reach each level (index 0 = level 1).
XP_THRESHOLDS = [0, 300, 900, 2700, 6500, 14000, 23000, 34000, 48000, 64000,
                 85000, 100000, 120000, 140000, 165000, 195000, 225000,
                 265000, 305000, 355000]

CR_XP = {"0": 10, "1/8": 25, "1/4": 50, "1/2": 100, "1": 200, "2": 450,
         "3": 700, "4": 1100, "5": 1800, "6": 2300, "7": 2900, "8": 3900, "9": 5000, "10": 5900, "11": 7200,
         "12": 8400, "13": 10000, "14": 11500, "15": 13000, "16": 15000, "17": 18000, "18": 20000, "19": 22000,
         "20": 25000, "21": 33000, "22": 41000, "23": 50000, "24": 62000, "25": 75000, "26": 90000,
         "27": 105000, "28": 120000, "29": 135000, "30": 155000}


# 2024 encounter XP budget per character, by level: (Low, Moderate, High)
XP_BUDGET = {
    1: (50, 75, 100), 2: (100, 150, 200), 3: (150, 225, 400), 4: (250, 375, 500), 5: (500, 750, 1100),
    6: (600, 1000, 1400), 7: (750, 1300, 1700), 8: (1000, 1700, 2100), 9: (1300, 2000, 2600),
    10: (1600, 2300, 3100), 11: (1900, 2900, 4100), 12: (2200, 3700, 4700), 13: (2600, 4200, 5400),
    14: (2900, 4900, 6200), 15: (3300, 5400, 7800), 16: (3800, 6100, 9800), 17: (4500, 7200, 11700),
    18: (5000, 8700, 14200), 19: (5500, 10700, 17200), 20: (6400, 13200, 22000),
}


def xp_budget(level: int, members: float = 1.0) -> tuple[int, int, int]:
    return tuple(int(b * members) for b in XP_BUDGET[max(1, min(20, level))])


def fight_difficulty(xp: int, budget: tuple[int, int, int]) -> str:
    """How hard a fight is: its enemies' total XP against the party's budget."""
    low, moderate, high = budget
    if xp < low // 2:
        return "Trivial"
    if xp <= low:
        return "Low"
    if xp <= moderate:
        return "Moderate"
    if xp <= high:
        return "High"
    return "Deadly (over the High budget)"


def modifier(score: int) -> int:
    return (score - 10) // 2


def proficiency_bonus(level: int) -> int:
    return 2 + (level - 1) // 4


NAME_MAX = 40  # characters in a hero's name

# The most gold a hero of a level tier could plausibly own: ten times the most one treasure can give (the GM's
# change_inventory limit), so a save file edited to hold a fortune is brought back down.
WEALTH_CAP = {1: 10_000, 5: 100_000, 11: 500_000, 17: 2_000_000}


def level_for_xp(xp: int) -> int:
    level = 1
    for i, need in enumerate(XP_THRESHOLDS):
        if xp >= need:
            level = i + 1
    return level


def xp_for_next(level: int) -> int | None:
    return XP_THRESHOLDS[level] if level < 20 else None


def resolve_stat(text: str) -> tuple[str, str]:
    """Turn user text into ('skill', 'stealth') or ('ability', 'DEX')."""
    q = naming.real(" ".join(text.lower().replace("_", " ").split()), "skill")  # (a world's name: "tech")
    if not q:
        raise ValueError("Which skill or ability? e.g. stealth, perception, STR.")
    for ab, full in ABILITY_NAMES.items():
        if q in (ab.lower(), full.lower()):
            return "ability", ab
    if q in SKILLS:
        return "skill", q
    matches = [s for s in SKILLS if s.startswith(q) or naming.shown(s).lower().startswith(q)]
    if len(matches) == 1:
        return "skill", matches[0]
    matches = [ab for ab, full in ABILITY_NAMES.items() if full.lower().startswith(q)]
    if len(matches) == 1:
        return "ability", matches[0]
    raise ValueError(f"'{text}' isn't a skill or ability I know.")


def stat_label(kind: str, key: str) -> str:
    return ABILITY_NAMES[key] if kind == "ability" else titled(key)


# ── Advantage ───────────────────────────────────────────────────────────────

def combine(*sources: int) -> int:
    """Any advantage and any disadvantage cancel out, no matter how many of each."""
    adv = any(s > 0 for s in sources)
    dis = any(s < 0 for s in sources)
    return 0 if adv == dis else (1 if adv else -1)


# ── Conditions (2024 Rules Glossary) ────────────────────────────────────────
# attack:      effect on this creature's attack rolls
# attacked:    effect on attack rolls against this creature
# check:       effect on its ability checks
# dex_save:    effect on its DEX saves
# no_actions:  it can't take actions, bonus actions or reactions (Incapacitated)
# fail_str_dex: it automatically fails STR and DEX saves
# crit_near:   any hit from within 5 feet is a critical hit
# speed0:      it can't move
# str_test:    effect on its Strength checks, saves and attacks
# Cover (2024): something solid between you and an attack. A bonus to AC and DEX saves against attacks and
# effects from out of reach (someone who comes within reach has got round it). Total cover is the GM's: no line
# of sight, no attack.
COVER = {"half": 2, "three-quarters": 5}


def cover_label(level: str) -> str:
    return f"{level} cover +{COVER[level]}" if level in COVER else ""


CONDITIONS: dict[str, dict] = {
    "blinded": {"attack": -1, "attacked": 1,
                "desc": "You can't see. Your attacks have disadvantage, and attacks against you have advantage."},
    "charmed": {"desc": "You can't attack the charmer, and it has advantage on social checks against you."},
    "cursed": {"desc": "Cursed with lycanthropy by a wererat's or werewolf's bite: if you drop to 0 HP, you turn "
                       "into one (the GM plays out what that means). Remove Curse ends it."},
    "wounded": {"desc": "An infernal wound from a devil (a bearded devil's glaive: 1d10, a horned devil's tail: "
                        "3d6): you lose HP at the start of each of your turns. It closes after a minute, when "
                        "healing magic restores your HP, or with an action and a Wisdom (Medicine) check, DC 12 "
                        "or 17 (/escape)."},
    "rotting": {"desc": "Cursed with a mummy's rot: you can't regain HP, a long rest doesn't bring back lost max HP, "
                        "and each long rest your max HP drops by 3d6. Remove Curse ends it. If a mummy's fist "
                        "drops you to 0 HP, you crumble to dust."},
    "babbling": {"desc": "Lost in a gibbering mouther's babble: this turn you can't do anything."},
    "commanded": {"desc": "Commanded to grovel: on your next turn you throw yourself to the ground, and that turn "
                          "is lost."},
    "deafened": {"desc": "You can't hear, and automatically fail checks that need hearing."},
    "exhaustion": {"desc": "Each level takes 2 off every d20 roll you make and 5 feet off your speed. "
                           "A long rest removes one level. At 6 levels you die."},
    "frightened": {"attack": -1, "check": -1,
                   "desc": "Disadvantage on attacks and checks while you can see the source of your fear. "
                           "You can't move closer to it."},
    "grappled": {"speed0": True,
                 "desc": "Your speed is 0, and you have disadvantage on attacks against anyone except the grappler. "
                         "Spend your action to escape with an Athletics or Acrobatics check."},
    "numbed": {"one_action": True,
               "desc": "Numbed by an ice devil's spear: no bonus actions or reactions, 10 feet less speed, and on "
                       "your turn you can move or take one action, not both (until the end of its next turn)."},
    "forsaken": {"desc": "A rakshasa's curse: you get nothing from short or long rests (no HP, hit dice or spell "
                         "slots back) until Remove Curse or similar magic ends it."},
    "withered": {"desc": "A mummy lord's curse, on top of its rot: a long rest gives you nothing at all (no HP, hit "
                         "dice or spell slots back), and your max HP still drops by 3d6. Remove Curse ends both."},
    "jolted": {"no_reactions": True,
               "desc": "Jolted by a balor's Lightning Blade: you can't take reactions (no opportunity attacks, no "
                       "Shield) until the start of its next turn."},
    "reeking": {"one_action": True,
                "desc": "Sickened by a dretch's stench: on your turn, an action or a bonus action, not both, and no "
                        "reactions."},
    "blurred": {"attacked": -1,
                "desc": "A steam mephit's Blurred Form: attacks against it have Disadvantage, unless it's "
                        "Incapacitated."},
    "burning": {"desc": "On fire: 1d4 fire damage at the start of each of your turns. Put it out with an action "
                        "(/escape: you drop prone and roll on the ground); water puts it out too."},
    "rattled": {"attack": -1, "check": -1,
                "desc": "Deafened by a swarm's racket: Disadvantage on attack rolls and ability checks while it "
                        "lasts."},
    "haunted": {"attack": -1, "check": -1,
                "desc": "Disadvantage on attack rolls and ability checks, and a WIS save at the end of each of "
                        "your turns: fail, and the psychic damage hits you again; succeed, and it ends. "
                        "(Phantasmal Killer.)"},
    "incapacitated": {"no_actions": True,
                      "desc": "You can't take actions, bonus actions or reactions, your concentration breaks, "
                              "and you can't speak."},
    "invisible": {"attack": 1, "attacked": -1,
                  "desc": "You can't be seen. Your attacks have advantage, and attacks against you have disadvantage. "
                          "Advantage on initiative."},
    "paralyzed": {"no_actions": True, "attacked": 1, "fail_str_dex": True, "crit_near": True, "speed0": True,
                  "desc": "You can't move or act. You fail STR and DEX saves, attacks against you have advantage, "
                          "and hits from within 5 feet are critical hits."},
    "petrified": {"no_actions": True, "attacked": 1, "fail_str_dex": True, "speed0": True,
                  "desc": "You're turned to stone: you can't move or act. You fail STR and DEX saves, attacks "
                          "against you have advantage, and you resist all damage."},
    "poisoned": {"attack": -1, "check": -1, "desc": "Disadvantage on attack rolls and ability checks."},
    "prone": {"attack": -1,
              "desc": "You're on the ground. Your attacks have disadvantage. Attacks against you have advantage "
                      "from within 5 feet and disadvantage from farther away. Standing up costs half your movement."},
    "restrained": {"attack": -1, "attacked": 1, "dex_save": -1, "speed0": True,
                   "desc": "Your speed is 0. Disadvantage on attacks and DEX saves, and attacks against you have "
                           "advantage."},
    "restless": {"desc": "Cursed: you get nothing from short rests (no hit dice, nothing back), for 24 hours or "
                         "until the incubus that cursed you dies."},
    "chilled": {"desc": "Your speed drops by 10 feet, so one move may not get you into or out of reach: Dash "
                        "first. (A frost giant's arrow, until the end of your next turn.)"},
    "slowed": {"one_action": True,
               "desc": "You can't take reactions, your speed is halved, and on your turn you can take an action or "
                       "a bonus action, not both. (A copper dragon's Slowing Breath.)"},
    "sluggish": {"one_action": True,
                 "desc": "Under a Slow spell: your speed is halved, −2 to your AC and DEX saves, no reactions, an "
                         "action or a bonus action on your turn (not both), and only one attack when you take the "
                         "Attack action. A save at the end of each of your turns ends it. (A stone golem's Slow.)"},
    "slimy": {"desc": "Cursed by an aboleth's mucus: your skin is slimy, you can breathe water as well as air, and "
                      "you can't regain HP unless you're underwater. Out of water, you take 1d12 acid every 10 "
                      "minutes unless you wet your skin (the GM keeps track). Remove Curse ends it."},
    "stunned": {"no_actions": True, "attacked": 1, "fail_str_dex": True,
                "desc": "You can't act. You fail STR and DEX saves, and attacks against you have advantage."},
    "unconscious": {"no_actions": True, "attacked": 1, "fail_str_dex": True, "crit_near": True, "speed0": True,
                    "desc": "You're knocked out: incapacitated and prone. You fail STR and DEX saves, attacks against "
                            "you have advantage, and hits from within 5 feet are critical hits."},
    "acid-coated": {"desc": "Acid from a black dragon's Acid Arrow clings to you: it burns again at the end of "
                            "your next turn."},
    "hobbled": {"desc": "Your speed is halved (a brass dragon's Scorching Sands), so one move may not get you into "
                        "or out of reach: Dash first. Until the end of your next turn."},
    "pestered": {"desc": "Biting insects swarm you (a black dragon's Cloud of Insects): Disadvantage on saves to "
                         "keep your Concentration, until the end of your next turn."},
    "giggling": {"desc": "Fits of magical giggles (a copper dragon's Giggling Magic): a d6 (a d8 from an ancient "
                         "one) comes off each of your attack rolls and ability checks, until the end of your next "
                         "turn."},
    "banished": {"no_actions": True,
                 "desc": "Banished to a harmless demiplane by a gold dragon: you can't act, and nothing in the fight "
                         "can reach you, until the start of its next turn, when you reappear."},
    "floating": {"speed0": True,
                 "desc": "Hanging in the air (Levitate, Reverse Gravity): you can't move except by pulling yourself "
                         "along something solid, and no one on the ground can reach you to strike, nor you them."},
    "iced": {"speed0": True,
             "desc": "Frozen in place by a white dragon's Freezing Burst: your speed is 0 until the end of your "
                     "next turn."},
    "choking": {"desc": "Choking fumes (a green dragon's Noxious Miasma): −2 to your AC until the end of your next "
                       "turn."},
    "weakened": {"str_test": -1,
                 "desc": "Disadvantage on Strength checks, Strength saves and Strength attacks, and a die comes off "
                         "your damage rolls (1d4 from a wyrmling, more from an older dragon). (A gold dragon's "
                         "Weakening Breath.)"},
}


def condition_effect(conditions: list[str], key: str) -> int:
    return combine(*(CONDITIONS.get(c, {}).get(key, 0) for c in conditions))


def attacked_effect(conditions: list[str], near: bool) -> int:
    """Advantage on attacks against a creature with these conditions. near: attacker within 5 feet."""
    vals = []
    for c in conditions:
        if c in ("prone", "unconscious"):
            vals.append(1 if near else -1)
        if c == "blurred" and cannot_act(conditions):  # (a mephit that can't act stops blurring)
            continue
        if c != "prone":
            vals.append(CONDITIONS.get(c, {}).get("attacked", 0))
    return combine(*vals)


def one_action(conditions: list[str]) -> bool:
    """Slowed, or sickened by a dretch: an action or a bonus action a turn, not both, and no reactions."""
    return any(CONDITIONS.get(c, {}).get("one_action") for c in conditions)


def no_reactions(conditions: list[str]) -> bool:
    """No reactions: slowed, sickened by a dretch, or jolted by a balor's Lightning Blade."""
    return one_action(conditions) or any(CONDITIONS.get(c, {}).get("no_reactions") for c in conditions)


def cannot_act(conditions: list[str]) -> bool:
    return any(CONDITIONS.get(c, {}).get("no_actions") for c in conditions)


def cannot_move(conditions: list[str]) -> bool:
    return any(CONDITIONS.get(c, {}).get("speed0") for c in conditions)


def auto_crit(conditions: list[str], near: bool) -> bool:
    return near and any(CONDITIONS.get(c, {}).get("crit_near") for c in conditions)


# ── Beginner glossary (answered locally, no AI needed) ──────────────────────

GLOSSARY = {
    "range": "In this app, each enemy is either close (within reach, so you can hit it hand to hand) or far (you need a bow, a thrown weapon or a spell). /move goblin steps up to one; /move away backs off.",
    "opportunity attack": "When you move out of an enemy's reach, it gets one free swing at you using its reaction. Disengage first (/disengage) to avoid it. You get the same free swing when an enemy runs from you.",
    "reaction": "One quick response per round, even on someone else's turn, like an opportunity attack. It comes back at the start of your turn.",
    "companions": "People who travel with you and fight beside you; the game plays their turns. Tell one what to do "
                  "and they keep doing it until you say otherwise (it takes no action). Use their name, so for a "
                  "companion called Mira: /order mira focus goblin (go for that enemy until it's down), /order mira "
                  "guard (go for whoever attacks you), /order mira hold (stand their ground: they ready an attack and "
                  "strike the first enemy to come within reach, like guarding a door), /order mira back (stay out of "
                  "the fight) or /order mira free (fight as they like). Or just say it: \"Mira, guard the door!\" "
                  "To play a companion's turns yourself, /control mira: on their turn, /attack an enemy, /ready or "
                  "/end. /party shows your companions and their stats.",
    "ready": "Waiting for something to happen, then acting the moment it does, using your reaction: a companion told "
             "to hold their ground readies an attack for the first enemy to come within reach.",
    "bonus action": "A small extra thing you can do on your turn if something gives you one, like hunter's mark, healing word, or an off-hand attack. One per turn, alongside your action.",
    "two-weapon fighting": "Attack with a Light weapon (shortsword, dagger, scimitar) and you can make one extra attack with a different Light weapon as a bonus action: /attack goblin offhand. That extra hit doesn't add your ability modifier to damage, unless you have the Two-Weapon Fighting style. With the Nick mastery it doesn't even cost your bonus action.",
    "weapon mastery": "Some classes can use a weapon's mastery property: a special trick that happens when you hit (or miss). Nick, Vex, Sap, Slow, Push, Topple, Graze and Cleave. /rules nick explains each one. The app applies them for you.",
    "heroic inspiration": "A reroll you can save up. Humans get it after every long rest; the GM can award it too. When a d20 roll fails, the app asks whether to spend it on a reroll (you keep the new roll). /inspiration spends it on your next failure without asking.",
    "exhaustion": "Each level of exhaustion takes 2 off every d20 roll you make. A long rest removes one level. Six levels kills you.",
    "bloodied": "A creature is Bloodied when it's at half its hit points or fewer. Some abilities care about that.",
    "species": "Your character's people: human, elf, dwarf, halfling, gnome, orc, dragonborn, goliath or tiefling. In the 2024 rules it gives special traits but not ability score bonuses; those come from your background.",
    "background": "What your character did before adventuring (acolyte, criminal, sage, soldier). It raises your ability scores, and gives you two skills and an origin feat.",
    "feat": "A special talent. Everyone gets an origin feat from their background, like Alert or Savage Attacker. Fighting styles are feats too.",
    "dodge": "Spend your action so attacks against you have disadvantage until your next turn, and you make DEX saves with advantage.",
    "hide": "Spend your action on a DC 15 Stealth check while out of sight. Succeed and you're Invisible: advantage on your attacks, disadvantage against you, until you attack or make noise.",
    "sneak attack": "Rogues deal extra damage once per turn when they hit with a finesse or ranged weapon and have advantage on the attack.",
    "cover": "Something solid between you and an attacker. Half cover (crates, a low wall, a table) gives +2 AC and DEX saves; three-quarters cover (an arrow slit, a thick tree) gives +5. It only counts against enemies out of reach: one who walks up to you gets round it. Ducking behind cover is part of your move, not an action; say what you duck behind and the GM gives it. Enemies can have cover too.",
    "disengage": "Spend your action so that moving away this turn doesn't provoke opportunity attacks. Rogues (Cunning Action) and goblins can do it as a bonus action.",
    "dash": "Spend your action to move a second time this turn. Rogues can do it as a bonus action.",
    "shove": "An Unarmed Strike option that replaces one attack: the enemy makes a STR or DEX save (its choice) against 8 + your STR modifier + proficiency. If it fails, it's knocked prone.",
    "grapple": "An Unarmed Strike option that replaces one attack: the enemy makes a STR or DEX save against 8 + your STR modifier + proficiency. If it fails, it's Grappled and can't move. It ends if you move away.",
    "escape": "If something grapples you, spend your action on an Athletics or Acrobatics check against its escape DC. Caught in a web? Attack the web to break it.",
    "movement": "Each turn you get one move as well as your action: step up to an enemy, back off, or stand up from prone. Dash gives you another.",
    "ability check": "Roll a d20 and add a modifier to see whether you succeed at something uncertain. Meet or beat the DC to succeed.",
    "attitude": "How someone in the story feels about you: Friendly (inclined to help; you have Advantage when you try to persuade, trick or intimidate them), Indifferent (the usual: no wish to help or hinder) or Hostile (inclined to hinder; Disadvantage on those rolls). What you do changes it, and they remember. /people lists everyone you've met.",
    "influence": "Getting someone to do something. If it's what they want anyway, they just do it; if it goes against everything they care about, they refuse. If they're unsure, the GM asks for a check that fits how you go about it (Persuasion, Deception, Intimidation, Performance, or Animal Handling for an animal), usually DC 15, with Advantage if they're Friendly and Disadvantage if they're Hostile. If it fails, the same plea won't work on them again for a day.",
    "advantage": "Roll two d20s and keep the higher. Disadvantage: keep the lower. If you have both, they cancel out.",
    "ac": "Armor Class. How hard you are to hit. An attack hits if its roll is equal to or higher than your AC.",
    "attack": "Roll a d20 and add your attack bonus. If that meets the target's AC, roll damage. A natural 20 is a critical hit, which rolls double dice.",
    "upcast": "Casting a spell with a higher-level slot than it needs, to make it stronger: more damage or healing, or more targets, as the spell says. /cast cure wounds level 2 uses a level 2 slot.",
    "concentration": "Some spells last only while you concentrate. Casting another such spell ends the first. When you take damage you make a CON save (DC 10 or half the damage, whichever is higher) to keep concentrating.",
    "dc": "Difficulty Class. The number you need to reach on a check or save. 10 is easy, 15 medium, 20 hard.",
    "death saves": "At 0 HP you roll a d20 each turn. 10 or more is a success, 9 or less a failure. 3 successes and you're stable; 3 failures and you die. A natural 20 brings you back with 1 HP.",
    "hit dice": "A pool you spend on a short rest to heal. Each one heals one die roll plus your CON modifier.",
    "hp": "Hit Points. Damage takes them away. At 0 you fall unconscious.",
    "initiative": "Decides turn order in combat. Everyone rolls a d20 and adds their DEX modifier. Anyone caught by surprise rolls with disadvantage.",
    "surprise": "If you're caught unawares when a fight starts, you roll initiative with disadvantage. (In the 2024 rules you no longer lose your first turn.)",
    "expertise": "Double your proficiency bonus on a skill you're especially good at. Rogues and rangers get it, "
                 "so their best skills climb fast.",
    "bonus breakdown": "Every roll shows where its bonus comes from, e.g. (DEX +3, proficiency +2, Archery +2): "
                       "your ability modifier, your proficiency bonus if you're trained, and any feat or magic item.",
    "modifier": "A bonus that comes from an ability score: (score - 10) / 2, rounded down. A 16 gives +3.",
    "proficiency": "A bonus (+2 at levels 1-4) added to things you're trained in, such as your skills, weapons and some saving throws.",
    "long rest": "8 hours of sleep. Restores all HP, all your hit dice and all spell slots, and removes one level of exhaustion.",
    "saving throw": "A d20 roll to resist something bad, such as poison, a fireball or a trap.",
    "short rest": "An hour's break. You can spend hit dice to heal, and some features (like a fighter's Second Wind) come back.",
    "potion": "Drinking a potion, or giving one to someone next to you, is a bonus action. A Potion of Healing restores 2d4+2 HP.",
    "spell slot": "Fuel for spells. Casting a spell of level 1 or higher uses up a slot. They come back after a long rest. Cantrips (level 0) are free.",
    "turn": "On your turn you can move, take one action (attack, cast a spell, dash, dodge, hide…) and possibly a bonus action.",
}

# A setting's wording for the entries that name Fantasy's things: a world may have no bows, arrow slits or elves.
IN_A_WORLD = {
    "range": "In this app, each enemy is either close (within reach, so you can hit it hand to hand) or far (you need "
             "a ranged weapon, a thrown weapon or a spell). /move goblin steps up to one; /move away backs off.",
    "cover": "Something solid between you and an attacker. Half cover (crates, a low wall, a table) gives +2 AC "
             "and DEX saves; three-quarters cover (a narrow window, a thick pillar) gives +5. It only counts against enemies "
             "out of reach: one who walks up to you gets round it. Ducking behind cover is part of your move, not an "
             "action; say what you duck behind and the GM gives it. Enemies can have cover too.",
}


def glossary(key: str) -> str:
    """A rules entry, as it fits the world in use. Fantasy keeps its own words; a setting gets them without
    Fantasy's bows and arrow slits, and its own list of species (and of its partners' models)."""
    if not naming.current():
        return GLOSSARY[key]
    if key == "species":
        return _species_here()
    return IN_A_WORLD.get(key, GLOSSARY[key])


def _species_here() -> str:
    """The species entry with this world's own species: "here, every hero is human", and its partners' models."""
    from .data.origins import SPECIES
    heroes = [naming.shown(s) for s in SPECIES if naming.allowed("species", s)]
    said = (f"Your character's people (here, every hero is {heroes[0]})" if len(heroes) == 1 else
            "Your character's people: " + ", ".join(heroes[:-1]) + f" or {heroes[-1]}") + "."
    models = [m for s in SPECIES if naming.allowed("species", s, "partner") and (m := naming.model(s))]
    if (naming.current() or {}).get("partner") and models:
        word = naming.partner_word(True)
        said += f" {word[:1].upper() + word[1:]} come in models instead: " + ", ".join(models) + "."
    return (said + " In the 2024 rules it gives special traits but not ability score bonuses; those come from your "
            "background.")


def titled(text: str) -> str:
    """Title-case that leaves apostrophes alone: "hunter's mark" -> "Hunter's Mark", "sleight_of_hand" -> "Sleight of Hand"."""
    small = {"of", "the", "and", "a", "an", "to", "in", "on"}
    words = text.replace("_", " ").split(" ")
    return naming.shown(" ".join(w if i and w in small else w[:1].upper() + w[1:] for i, w in enumerate(words)))

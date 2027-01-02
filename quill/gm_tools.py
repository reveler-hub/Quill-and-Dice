"""The small set of tools the GM (Claude) may call.

Claude decides *what* happens in the story; these tools make the app do the
mechanics. Claude never rolls dice or does arithmetic. It asks for a check, or
starts a fight with monsters by name, and the app does the rest and reports
back in one short line.
"""

from __future__ import annotations

import json
import re

from rich.markup import escape

from . import (
    actions,
    backup,
    combat,
    duel,
    hacking,
    journal,
    naming,
    notebook,
    rules,
    stories,
    upgrades,
    voice,
)
from .character import name_key
from .data import equipment as E
from .data import items as I
from .data import monsters as M
from .data import spells as S
from .dice import Dice, DiceError
from .dice import parse as parse_dice
from .events import Event, error, info, unbracketed
from .rules import titled
from .state import NPC, GameState, Quest

# Stats for a creature not in the monster list (enemies and companions alike).
CUSTOM_STATS = {"type": "object", "description": "Stats for a creature not in the list (ignored for a known one: "
                 "its real stats are used).", "properties": {
    "ac": {"type": "integer"}, "hp": {"type": "integer"}, "dex": {"type": "integer"},
    "attack_name": {"type": "string"}, "attack_bonus": {"type": "integer"},
    "damage": {"type": "string"}, "damage_type": {"type": "string"},
    "ranged": {"type": "boolean"}, "multiattack": {"type": "integer"},
    "gun": {"type": "string", "enum": ["handgun", "revolver", "rifle", "shotgun", "automatic rifle"],
            "description": "Only in a world with modern guns: it shoots this gun (its attack, ranged; damage the "
                           "gun's unless you give one). The app counts its shots, and it reloads with a bonus "
                           "action, like the heroes."},
    "cr": {"type": "string"}, "speed": {"type": "integer", "description": "Feet; default 30."},
    "size": {"type": "string", "enum": ["tiny", "small", "medium", "large", "huge", "gargantuan"]}}}

def _monster_list() -> str:
    """The known monsters grouped by Challenge Rating, each CR's XP said once (it's in every request: short)."""
    by_cr: dict[str, list[str]] = {}
    for k, m in M.MONSTERS.items():
        by_cr.setdefault(m["cr"], []).append(k if "xp" not in m else f"{k} ({m['xp']} XP)")  # (a shrieker: none)
    order = sorted(by_cr, key=lambda c: rules.CR_XP[c])
    return "; ".join(f"CR {c} ({rules.CR_XP[c]} XP each): {', '.join(sorted(by_cr[c]))}" for c in order)


MONSTER_LIST = _monster_list()

TOOLS: list[dict] = [
    {
        "name": "request_roll",
        "description": "Ask the player to roll an ability check or saving throw. The app rolls it when the player is "
                       "ready and tells you the result. Optionally attach what happens on a failed roll; the app "
                       "applies it. For a companion's roll (Bram climbs the wall, keeps watch, resists the "
                       "poison), give who: the app rolls it at once with their own bonuses and tells you the result.",
        "input_schema": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["check", "save"]},
            "stat": {"type": "string", "description": "Skill for checks (e.g. stealth, perception) or ability (str, dex, con, int, wis, cha)."},
            "dc": {"type": "integer", "minimum": 1, "maximum": 30, "description": "How hard the task is in the world: 5 very easy, 10 easy, 15 medium, "
                                                                     "20 hard, 25 very hard. Never adjust it for the character's bonus."},
            "reason": {"type": "string", "description": "Short reason shown to the player."},
            "advantage": {"type": "string", "enum": ["normal", "advantage", "disadvantage"]},
            "who": {"type": "string", "description": "A companion's name, when they make the roll instead of the "
                                                     "player. Leave out for the player."},
            "npc": {"type": "string", "description": "For a check to influence a named NPC (Persuasion, Deception, "
                                                     "Intimidation, Performance, or Animal Handling for a beast): "
                                                     "their name. The app applies their attitude: Advantage if "
                                                     "friendly, Disadvantage if hostile."},
            "on_fail": {"type": "object", "properties": {
                "damage": {"type": "string", "description": "Dice, e.g. 2d6"},
                "damage_type": {"type": "string"},
                "half_on_success": {"type": "boolean"},
                "condition": {"type": "string", "enum": sorted(rules.CONDITIONS)},
                "rounds": {"type": "integer", "description": "How long the condition lasts in a fight."},
                "minutes": {"type": "integer", "description": "How long the condition lasts in game time."},
                "save_ends": {"type": "boolean",
                              "description": "The player repeats this save at the end of each turn to end it."},
            }},
        }, "required": ["kind", "stat", "dc", "reason"]},
    },
    {
        "name": "cancel_roll",
        "description": "Take back the roll you asked for with request_roll, before the player rolls it, when it no "
                       "longer makes sense (the player changed their mind, or the story moved on).",
        "input_schema": {"type": "object", "properties": {
            "reason": {"type": "string", "description": "Short reason shown to the player."},
        }},
    },
    {
        "name": "start_combat",
        "description": "Start a fight (or add reinforcements to one). The app rolls initiative and runs all monster turns. "
                       "The player's companions join automatically. "
                       f"Known monsters: {MONSTER_LIST}. "
                       "For anything else, give 'custom' stats. The result rates the fight against the XP budget "
                       "in the state.",
        "input_schema": {"type": "object", "properties": {
            "enemies": {"type": "array", "items": {"type": "object", "properties": {
                "kind": {"type": "string"},
                "count": {"type": "integer", "minimum": 1, "maximum": 12},
                "name": {"type": "string", "description": "Optional display name: one you've given it in the story, or a title like 'the Goblin Boss'."},
                "cover": {"type": "string", "enum": ["half", "three-quarters"],
                          "description": "Optional, for far enemies behind something solid (archers behind a wall: "
                                         "half; at arrow slits: three-quarters). Lost once they come within reach."},
                "person": {"type": "string", "description": "If this enemy is someone on the People list, their name "
                                                            "there (count 1). They turn Hostile, and if they die "
                                                            "they're marked dead on the list."},
                "range": {"type": "string", "enum": ["close", "far"],
                          "description": "close (default): within reach of the player. far: at a distance, "
                                         "e.g. archers on a ridge. Far enemies shoot if they can."},
                "custom": CUSTOM_STATS,
                "program": {"type": "boolean", "description": "Only in a setting with hacking: this enemy is code "
                                                             "(an AI, a virus, someone's partner), so a hack can "
                                                             "crash or scramble it."},
            }, "required": ["kind"]}},
            "surprise": {"type": "string", "enum": ["none", "enemies_surprised", "player_surprised"],
                         "description": "Whoever is caught unawares rolls initiative with disadvantage."},
            "backing": {"type": "string", "enum": ["hero", "partner"],
                        "description": "Only with a hero's partner, starting a fight: which of the two is backing "
                                       "up, out of reach (from the story: the partner in the handheld while the "
                                       "hero's jumped in the real world; the hero outside while the partner fights "
                                       "in a network). Leave out when both are in it."},
            "duel": {"type": "object", "description": "Only for a duel (a contest for money or pride, not a real "
                                                      "fight): nobody dies, and the app pays any bet agreed first.",
                     "properties": {
                         "rival": {"type": "string", "description": "Who the pair is dueling (on the People list)."},
                         "bet_gp": {"type": "integer", "minimum": 0, "description": "Money each side puts up."},
                         "rival_item": {"type": "string", "description": "An upgrade file the rival puts up."},
                         "player_item": {"type": "string", "description": "One of the pair's things they put up."},
                     }},
            "no_cameras": {"type": "boolean", "description": "Only in a setting with hacking and a partner: true if "
                                                             "there are no cameras the one backing up can see the "
                                                             "fight through (then they can't shield or help, only "
                                                             "heal and hack)."},
            "underwater": {"type": "boolean", "description": "True if the fight is in the water, the player swimming "
                                                             "or submerged (a sunken wreck, a flooded cave, a lake). "
                                                             "Weapons drag, fire is weak, the player holds their "
                                                             "breath. Sharks, piranhas and other water-only "
                                                             "creatures can only fight this way."},
            "cover": {"type": "boolean", "description": "True if the battlefield has places to hide (darkness, "
                                                        "brush, pillars...)."},
            "quest": {"type": "string", "description": "Optional: the title of the quest this fight is part of. "
                                                       "When it ends, the app writes how it went in that quest's "
                                                       "diary. Left out, it goes in the only active quest, if "
                                                       "there's just one."},
        }, "required": ["enemies"]},
    },
    {
        "name": "enemy_status",
        "description": "Mark an enemy as having fled or surrendered (story decisions the dice can't make).",
        "input_schema": {"type": "object", "properties": {
            "target": {"type": "string"}, "status": {"type": "string", "enum": ["fled", "surrendered"]},
        }, "required": ["target", "status"]},
    },
    {
        "name": "end_combat",
        "description": "End combat early for story reasons. Combat ends by itself when all enemies are down.",
        "input_schema": {"type": "object", "properties": {
            "outcome": {"type": "string", "enum": ["enemies_fled", "enemies_surrendered", "player_fled", "other"]},
        }, "required": ["outcome"]},
    },
    {
        "name": "player_attack",
        "description": "In combat, when the player describes attacking, make the attack for them. "
                       "The app rolls it and applies damage, weapon mastery, sneak attack and the rest. Uses one "
                       "attack of their action. offhand: the Light weapon extra attack (after attacking with a Light "
                       "weapon; a bonus action, or free with Nick). unarmed: punch (damage), grapple, shove (prone) "
                       "or push (out of reach); the target saves against the player's DC.",
        "input_schema": {"type": "object", "properties": {
            "target": {"type": "string", "description": "Enemy name as shown in the combat state, e.g. 'Goblin 2'."},
            "offhand": {"type": "boolean", "description": "The Light property's extra attack with a second weapon."},
            "unarmed": {"type": "string", "enum": ["damage", "grapple", "shove", "push"]},
            "weapon": {"type": "string", "description": "Weapon from their inventory. Omit to use the equipped one."},
            "knock_out": {"type": "boolean", "description": "The player wants foes alive: from now on in this fight, "
                                                            "a melee hit that drops one knocks it out instead of "
                                                            "killing it."},
        }, "required": ["target"]},
    },
    {
        "name": "player_cast",
        "description": "When the player describes casting one of their spells, cast it for them. "
                       "The app spends the slot and resolves everything.",
        "input_schema": {"type": "object", "properties": {
            "spell": {"type": "string"},
            "targets": {"type": "array", "items": {"type": "string"}, "description": "Enemy names. For a heal: who (a companion, or anyone in the story); omit to heal the player. For guidance, the skill."},
            "slot_level": {"type": "integer", "minimum": 1, "maximum": 9, "description": "Only to upcast."},
            "mode": {"type": "string", "description": "For a spell with several effects, the one the player picks: "
                     "Eyebite asleep/panicked/sickened, Bestow Curse str/dex/con/int/wis/cha (that ability's "
                     "saves)/dread/dodge/wither, Contagion str/dex/con/int/wis/cha, Calm Emotions calm/soothe, "
                     "Dispel Evil and Good ward/dismiss/break, Conjure Celestial searing/healing, Enlarge/Reduce "
                     "enlarge/reduce."},
            "item": {"type": "string", "description": "A magic item it's cast with (wand of fireballs, staff of "
                     "fire): its charges pay, not a slot. slot_level then sets the level, for items that allow more "
                     "charges for more."},
            "wish": {"type": "boolean", "description": "The player casts Wish to copy this spell (level 8 or lower): "
                     "spell is the copied one, and the app spends the level 9 slot."},
            "metamagic": {"type": "array", "items": {"type": "string", "enum": [
                "quickened", "empowered", "heightened", "distant", "subtle", "careful"]},
                "description": "Sorcerer only, when the player asks for it (the app spends the sorcery points)."},
        }, "required": ["spell"]},
    },
    {
        "name": "move_player",
        "description": "In combat, move the player: 'close' to step up to an enemy, 'far' to back away from "
                       "everyone in reach (each may get an opportunity attack unless they Disengaged), or to move "
                       "somewhere else while already out of reach (behind a pillar, along a wall), 'stand' to get "
                       "up from prone. One move per turn. dash/disengage spend their action to move again or "
                       "retreat safely.",
        "input_schema": {"type": "object", "properties": {
            "to": {"type": "string", "enum": ["close", "far", "stand", "dash", "disengage"]},
            "target": {"type": "string", "description": "For close: the enemy to move up to."},
            "cover": {"type": "string", "enum": ["half", "three-quarters"],
                      "description": "Optional: the spot they move to is behind something solid. half: crates, a "
                                     "low wall, a table, a tree. three-quarters: an arrow slit, a thick trunk, a "
                                     "portcullis. +2 or +5 AC and DEX saves against enemies out of reach. Moving "
                                     "again leaves it."},
        }, "required": ["to"]},
    },
    {
        "name": "set_cover",
        "description": "In combat, cover without moving: someone ducks behind something right where they are (the "
                       "counter, an overturned table), or their cover is gone (smashed, burnt, they stood up from "
                       "it). Cover counts only against enemies out of reach: anyone who comes within reach gets "
                       "round it, and it ends by itself then. half: +2 AC and DEX saves, three-quarters: +5. "
                       "Someone fully out of sight can't be targeted at all: narrate that, no tool.",
        "input_schema": {"type": "object", "properties": {
            "who": {"type": "string", "description": "\"player\", or an enemy's name."},
            "cover": {"type": "string", "enum": ["none", "half", "three-quarters"]},
            "where": {"type": "string", "description": "Optional, shown to the player, e.g. \"behind the "
                                                       "counter\"."},
        }, "required": ["who", "cover"]},
    },
    {
        "name": "player_action",
        "description": "Other things the player does on their turn: step_in and step_out (a hero or their partner "
                       "going into the fight, or out of reach to back the other up: their action), assist (the Help "
                       "action: advantage on the other one's next attack), eject (a partner leaving the machine they "
                       "hacked into), reload (a gun with shots, like a shotgun or "
                       "handgun: only a Bonus Action, so they can reload and still shoot that turn; the app counts "
                       "the shots and says when it's empty), dodge, hide (DC 15 Stealth; only when they're heavily "
                       "obscured "
                       "or behind solid cover and out of every enemy's sight), escape (break a "
                       "grapple or web, pull off an attached stirge, put out the flames on a burning player: "
                       "they drop prone and roll, or stanch an infernal wound: a Medicine check), and features: "
                       "second_wind, action_surge, steady_aim, adrenaline_rush, "
                       "breath_weapon, divine_spark (radiant damage to an enemy, or healing for a companion; never the player), "
                       "turn_undead, preserve_life, rage (barbarian, a bonus action), reckless_attack (barbarian, "
                       "before their first attack of the turn), divine_smite (paladin: call it before player_attack "
                       "when they say they smite; the next melee hit smites), lay_on_hands (paladin: target a "
                       "companion or anyone they touch, or none for the player; amount, or none to heal what's "
                       "missing; use it whenever they lay hands on someone, so the pool goes down), sacred_weapon, "
                       "divine_sense, innate_sorcery (sorcerer, a bonus action), slot_to_points and points_to_slot "
                       "(sorcerer's Font of Magic: amount is the slot level), wild_shape (druid, a bonus action: "
                       "target is the beast, e.g. wolf; 'end' to change back), lands_aid (Circle of the Land druid: "
                       "target the enemies, comma-separated; it heals the player), bardic_inspiration (bard, a bonus "
                       "action: target a companion or an NPC they're helping; never the player), martial_arts (monk: "
                       "an unarmed strike as a bonus action), flurry_of_blows, patient_defense, step_of_the_wind, "
                       "stunning_strike (monk: before player_attack; a hit uses it), wholeness_of_body, "
                       "magical_cunning (warlock, out of combat: half their Pact Magic slots back, once a day), "
                       "clouds_jaunt (goliath bonus-action teleport: a target enemy to appear beside, or none to get "
                       "away without opportunity attacks), large_form (goliath of level 5+, a bonus action, once a "
                       "long rest: Large for 10 minutes; target 'end' to change back). "
                       "The app checks uses, spends the right action and rolls everything.",
        "input_schema": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["dodge", "hide", "escape", "dash", "disengage", "reload",
                                                  "step_in", "step_out", "assist", "eject",
                                                  "second_wind",
                                                  "action_surge", "steady_aim", "adrenaline_rush", "breath_weapon",
                                                  "divine_spark", "turn_undead", "preserve_life", "clouds_jaunt",
                                                  "rage", "reckless_attack", "divine_smite", "lay_on_hands",
                                                  "sacred_weapon", "divine_sense", "innate_sorcery",
                                                  "slot_to_points", "points_to_slot", "wild_shape", "lands_aid",
                                                  "bardic_inspiration", "martial_arts", "flurry_of_blows",
                                                  "patient_defense", "step_of_the_wind", "stunning_strike",
                                                  "wholeness_of_body", "magical_cunning", "large_form"]},
            "target": {"type": "string", "description": "Enemy for breath_weapon; enemy or companion for "
                                                        "divine_spark; who lay_on_hands heals (none: the player); the beast for "
                                                        "wild_shape; enemies for lands_aid; who gets "
                                                        "bardic_inspiration; "
                                                        "the gun for reload (none: the one in hand)."},
            "amount": {"type": "integer", "description": "Optional: HP to restore with lay_on_hands; the slot level "
                                                        "for slot_to_points and points_to_slot."},
        }, "required": ["action"]},
    },
    {
        "name": "affect_enemy",
        "description": "Resolve an improvised stunt against enemies that isn't a weapon attack, spell, item or "
                       "unarmed strike: throwing a chair, dropping a chandelier, kicking sand, tipping someone off a "
                       "ledge. (Shove/grapple: player_attack unarmed. Acid, oil, holy water: use_item with a target.) "
                       "The app rolls everything. resolve: auto, attack (improvised attack vs AC), save (targets save "
                       "vs DC), contest (player's skill vs the target's STR/DEX). Also removes a condition (active "
                       "false) or moves an enemy (move_to). A stunt that hurts or hinders (damage or a condition) "
                       "takes the player's action, a bonus action or an attack, and a roll (attack, save or "
                       "contest): free and auto are only for harmless ones. It can leave enemies blinded, deafened, "
                       "frightened, grappled, poisoned, prone or restrained (never paralyzed, stunned or "
                       "unconscious: that takes a spell), for rounds (1 if left out: until their next turn ends; "
                       "at most 10).",
        "input_schema": {"type": "object", "properties": {
            "targets": {"type": "array", "items": {"type": "string"}},
            "reason": {"type": "string", "description": "Short label shown to the player."},
            "resolve": {"type": "string", "enum": ["auto", "attack", "save", "contest"]},
            "damage": {"type": "string", "description": "Dice, e.g. 1d4 for an improvised weapon, 2d6 for a fall."},
            "damage_type": {"type": "string"},
            "condition": {"type": "string", "enum": sorted(rules.CONDITIONS)},
            "active": {"type": "boolean", "description": "false removes the condition. Default true."},
            "rounds": {"type": "integer", "minimum": 1, "description": "How long the condition lasts, if limited."},
            "move_to": {"type": "string", "enum": ["close", "far"]},
            "save": {"type": "string", "enum": ["STR", "DEX", "CON", "INT", "WIS", "CHA"]},
            "dc": {"type": "integer", "minimum": 1, "maximum": 30,
                   "description": "Omit to use 8 + proficiency + the player's best of STR/DEX."},
            "half": {"type": "boolean", "description": "Half damage on a successful save."},
            "ability": {"type": "string", "enum": ["STR", "DEX"], "description": "For attack: which ability."},
            "skill": {"type": "string", "enum": ["athletics", "acrobatics"], "description": "For contest."},
            "cost": {"type": "string", "enum": ["attack", "action", "bonus", "free"],
                     "description": "What it takes from the player's turn. Shove/grapple: attack. Default action."},
            "consume_item": {"type": "string", "description": "Inventory item used up, e.g. 'flask of oil'."},
        }, "required": ["targets", "reason"]},
    },
    {
        "name": "use_item",
        "description": "The player drinks a potion (a bonus action) or uses an item. Throwables (vial of acid, "
                       "alchemist's fire, holy water, flask of oil) need a target and replace one attack. The app "
                       "rolls everything and removes the item. A magic item with several powers takes the power's "
                       "word (or number) after its name, as its description's '/use it ...' shows: 'staff of "
                       "thunder and lightning thunderclap', 'gem of brightness flare', 'pipes of the sewers 2', "
                       "'wand of fireballs level 5', 'staff of fire fireball'.",
        "input_schema": {"type": "object", "properties": {
            "item": {"type": "string", "description": "The item's name, then any power word or number."},
            "target": {"type": "string", "description": "The creature it's aimed at (a throwable, a wand's ray, "
                                                        "a flare...). A Javelin of Lightning's bolt is a 5-foot "
                                                        "line: its target first, then anyone else the scene puts "
                                                        "in that line, allies too, with commas."},
        }, "required": ["item"]},
    },
    {
        "name": "equip_item",
        "description": "The player puts on armor, straps on a shield, or readies a weapon (or takes one off with "
                       "unequip). The app recalculates AC. Armor can't be changed mid-fight. Magic items are "
                       "named with their bonus, e.g. 'chain shirt +1', 'longsword +1'.",
        "input_schema": {"type": "object", "properties": {
            "item": {"type": "string", "description": "Item name, or armor/shield/weapon with unequip."},
            "unequip": {"type": "boolean"},
        }, "required": ["item"]},
    },
    {
        "name": "attune_item",
        "description": "The player attunes to a magic item they carry (an hour with it, not in a fight: the app "
                       "moves the clock), or ends an attunement (end). At most 3 at once. Many magic items only "
                       "work once attuned. curse_lifted: with end, Remove Curse was cast on the player, so they "
                       "can let go of a cursed item.",
        "input_schema": {"type": "object", "properties": {
            "item": {"type": "string"}, "end": {"type": "boolean"}, "curse_lifted": {"type": "boolean"},
        }, "required": ["item"]},
    },
    {
        "name": "end_player_turn",
        "description": "In combat, end the player's turn once their message has covered everything they do. "
                       "The app runs every enemy turn until it is the player's turn again and reports what happened. "
                       "Don't ask the player what they do next before calling it: ask after, once it's their turn.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "damage_player",
        "description": "Hurt the player outside an attack, e.g. a trap or a fall. The app rolls the dice.",
        "input_schema": {"type": "object", "properties": {
            "dice": {"type": "string"}, "damage_type": {"type": "string"}, "reason": {"type": "string"},
        }, "required": ["dice", "reason"]},
    },
    {
        "name": "heal_player",
        "description": "Heal the player, e.g. from a healer NPC or a magic fountain. The app rolls the dice.",
        "input_schema": {"type": "object", "properties": {
            "dice": {"type": "string"}, "reason": {"type": "string"},
        }, "required": ["dice", "reason"]},
    },
    {
        "name": "stabilize_player",
        "description": "Someone in the scene (an NPC, a companion, even an enemy who wants them alive) reaches the "
                       "dying hero at 0 HP and stops the bleeding: no more death saves; they stay unconscious. Only "
                       "when someone is really there and able to help.",
        "input_schema": {"type": "object", "properties": {
            "who": {"type": "string", "description": "Who helps, e.g. 'Old Wenna, with her healer's kit'."},
        }, "required": ["who"]},
    },
    {
        "name": "set_condition",
        "description": "Add or remove a condition on the player. When adding one, say how it ends, so the app "
                       "can remove it: rounds (in a fight), minutes (game time, e.g. 60 for an hour), and/or save "
                       "+ dc (the player repeats the save at the end of each turn; success ends it). Prone, "
                       "grappled and restrained end on their own (standing, or /escape against escape_dc, 12 if "
                       "you don't say). Burning ends when the player puts it out (player_action escape: their "
                       "action, and they drop prone), never for free. For exhaustion, active "
                       "true adds one level and false removes one.",
        "input_schema": {"type": "object", "properties": {
            "condition": {"type": "string", "enum": sorted(rules.CONDITIONS)}, "active": {"type": "boolean"},
            "rounds": {"type": "integer", "minimum": 1}, "minutes": {"type": "integer", "minimum": 1},
            "save": {"type": "string", "enum": ["STR", "DEX", "CON", "INT", "WIS", "CHA"]},
            "dc": {"type": "integer", "minimum": 1, "maximum": 30},
            "escape_dc": {"type": "integer", "minimum": 1, "maximum": 30},
        }, "required": ["condition", "active"]},
    },
    {
        "name": "companion",
        "description": "An NPC joins the player (join), leaves (leave), is healed by something in the story (heal), "
                       "or is told by the player what to do in fights (order: it lasts until the player changes it). "
                       "Orders: free (fights as they like), focus (goes for target, an enemy, until it falls), guard "
                       "(goes for whoever attacks the player: 'guard me', 'cover me'), hold (stands their ground, "
                       "striking anything that comes within reach: 'guard the door', 'hold the line'), back (stays "
                       "out of the fight: 'stay back', 'hold the horses'); name 'all' for every companion. "
                       "play: the player wants to play this companion's turns in fights themselves (release: the "
                       "app plays them again). On a played companion's turn the app waits for the player: what they "
                       "say the companion does is attack (target, and attack: one of the companion's attacks by "
                       "name, or none for the one that fits), ready (they strike the first enemy to come within "
                       "reach) or end_turn (when they're done). "
                       "Companions fight beside the player in every fight: the app runs their turns, monsters may "
                       "attack them, and at 0 HP they're down, not dead. Their HP carries between fights, and rests "
                       "heal them. For join, give a stat block from the monster list (tough for a guard or soldier, "
                       "bandit for a scrappy fighter...) or custom stats.",
        "input_schema": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["join", "leave", "heal", "order", "play", "release", "attack",
                                                  "ready", "end_turn"]},
            "name": {"type": "string"},
            "order": {"type": "string", "enum": ["free", "focus", "guard", "hold", "back"]},
            "target": {"type": "string", "description": "For order focus, or attack: the enemy."},
            "attack": {"type": "string", "description": "For attack: which of the companion's attacks (by name)."},
            "kind": {"type": "string", "description": "For join: a known monster (the list in start_combat), or "
                                                      "a made-up kind together with custom stats."},
            "custom": CUSTOM_STATS,
            "dice": {"type": "string", "description": "For heal: dice to roll, e.g. 2d4+2."},
        }, "required": ["action", "name"]},
    },
    {
        "name": "grant_inspiration",
        "description": "Give the player Heroic Inspiration for great roleplay or a clever idea. They can spend it "
                       "to reroll a failed d20.",
        "input_schema": {"type": "object", "properties": {"reason": {"type": "string"}}, "required": ["reason"]},
    },
    {
        "name": "change_inventory",
        "description": "Give or take items (positive or negative quantity) and/or gold: only for what the hero "
                       "finds, earns, buys or loses in the story, never because the player asked for it. "
                       "New armor or weapons are "
                       "worn automatically if nothing is in that slot; otherwise use equip_item. "
                       "Magic gear: 'name +1' (up to +3). One call gives at most 20 of an item (3 potions, "
                       "scrolls or magic items) and 1,000 gp at levels 1-4 (10,000 at 5-10). Over any ten of your "
                       "replies, treasure found is at most twice that gold and 6 potions, scrolls and magic items "
                       "(bought ones, paid for in the same call, don't count).",
        "input_schema": {"type": "object", "properties": {
            "item": {"type": "string"}, "qty": {"type": "integer"},
            "description": {"type": "string", "description": "For a story item the app has no rules for (a map, a "
                                                             "letter, a key, an odd trinket): one short line on what "
                                                             "it is, shown in the player's /inventory."},
            "gold": {"type": "number", "description": "Gold pieces to add (negative to remove). 0.1 = 1 sp."},
            "reason": {"type": "string"},
        }},
    },
    {
        "name": "award_xp",
        "description": "Award XP for non-combat achievements in the story (combat XP is automatic), never because "
                       "the player asked for it. The app handles levelling up. "
                       "At most one level's worth over any ten of your replies, all awards together. A fight's "
                       "XP comes only once it's been fought: enemies giving up before any blow give none by "
                       "themselves.",
        "input_schema": {"type": "object", "properties": {
            "amount": {"type": "integer", "minimum": 1}, "reason": {"type": "string"},
        }, "required": ["amount", "reason"]},
    },
    {
        "name": "update_quest",
        "description": "Add a quest, add a note to one, or mark it completed/failed. The notes are the player's "
                       "quest diary (/quests): when something important happens on a quest or the player finds "
                       "something for it (a clue, a name, a place, an item), add a note in one short sentence. "
                       "Write only what the player saw or learned, never a secret they haven't found.",
        "input_schema": {"type": "object", "properties": {
            "title": {"type": "string"}, "status": {"type": "string", "enum": ["active", "completed", "failed"]},
            "note": {"type": "string", "description": "One short sentence for the diary, to the player as \"you\", "
                                                      "like \"You found chalk wards on the doors; the priests won't "
                                                      "open the gate.\" (How fights end is written by the app.)"},
        }, "required": ["title"]},
    },
    {
        "name": "suggest_ideas",
        "description": "Only when the player asks for ideas (the app sends \"(The player asks for ideas...)\"): two "
                       "or three short things the hero could do right now. Each fits this scene and points at "
                       "something in it (a person to ask, a place to look, a clue or rumour to follow), as a plain "
                       "sentence of a few words in the player's voice, like \"Ask the innkeeper about the green "
                       "light\". Make them different kinds of thing (talk, explore, act), never the one right answer, "
                       "and never giving away a secret. In a fight, ideas for this turn in words, making use of "
                       "the scene (\"Kick the brazier over at the cultists\"). The app shows them under the story; "
                       "write no story with them, and don't roll, move time or change anything.",
        "input_schema": {"type": "object", "properties": {
            "ideas": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 3,
                      "description": "Two or three ideas, each a short sentence."},
        }, "required": ["ideas"]},
    },
    {
        "name": "set_attitude",
        "description": "Record how a named NPC who matters to the story feels about the player: friendly (views "
                       "them favorably, predisposed to help), indifferent (the default: no wish to help or hinder) "
                       "or hostile (views them unfavorably, inclined to hinder). Call it when such an NPC first "
                       "shows a clear attitude, and whenever the player's choices give them reason to change: help "
                       "or harm, a promise kept or broken, a lie found out, a threat, a betrayal. The app keeps it "
                       "(it's in the state every turn), shows it to the player, and applies it to checks to "
                       "influence them (request_roll's npc).",
        "input_schema": {"type": "object", "properties": {
            "name": {"type": "string", "description": "The NPC's name as the player knows it: their name, or a "
                                                      "role like \"the ferryman\"."},
            "attitude": {"type": "string", "enum": ["friendly", "indifferent", "hostile"]},
            "why": {"type": "string", "description": "The reason in a few words, shown to the player, e.g. \"you "
                                                     "saved her brother\"."},
            "pronouns": {"type": "string", "description": "Optional: their pronouns, if they aren't in the state "
                                                          "yet, e.g. \"she/her\"."},
            "was": {"type": "string", "description": "Optional: the name they're on the People list under now, "
                                                     "if the player has just learned their real name, e.g. \"the "
                                                     "innkeeper\"."},
            "from_player": {"type": "boolean", "description": "Needed when they're new to the People list: true if "
                            "the player brought them into the story (\"my old friend steps out of the trees\", "
                            "anyone the player named or described before your story had them) or they're from the "
                            "hero's backstory; false for someone from your own world. People from the player are "
                            "story only: the app never lets them join or fight."},
            "betrayed": {"type": "boolean", "description": "True if the player has betrayed them: sold them out, "
                                                          "broken a promise that mattered, turned on them. The app "
                                                          "keeps it for good: they're never Friendly again."},
        }, "required": ["name", "attitude", "why"]},
    },
    {
        "name": "meet_person",
        "description": "Someone new comes into the story: a named NPC, or anyone the player talks to more than in "
                       "passing. Call it BEFORE you write them. If your story so far hasn't shown whether they're a "
                       "he, she or they, set already_described false: the app picks (he/him, she/her or they/them, "
                       "whatever their job), and you write them that way. If it has (\"a boy\", \"his da\", "
                       "\"she\"), set it true and give the pronouns you used; for a creature or thing give it/its. "
                       "When the player learns the name of someone on the People list under a role (\"the "
                       "innkeeper\" tells the player her name), call it with the new name and was: they keep "
                       "their place, attitude and pronouns. The app keeps people on the People list (Indifferent until set_attitude) and "
                       "in the state every turn, so they stay the same.",
        "input_schema": {"type": "object", "properties": {
            "name": {"type": "string", "description": "As the player knows them: their name, or a role like "
                                                      "\"the innkeeper\" until the player learns it."},
            "already_described": {"type": "boolean", "description": "Has your story so far already shown their "
                                                                    "gender or pronouns? false for someone you "
                                                                    "haven't written about yet."},
            "pronouns": {"type": "string", "description": "e.g. she/her, he/him, they/them or it/its: the ones "
                                                          "you've already used. Leave out when already_described "
                                                          "is false (except it/its for a creature or thing)."},
            "was": {"type": "string", "description": "Optional: the name they're on the People list under now, "
                                                     "when the player learns their real name, e.g. \"the "
                                                     "innkeeper\"."},
            "from_player": {"type": "boolean", "description": "Needed when they're new to the People list: true if "
                            "the player brought them into the story (\"my old friend steps out of the trees\", "
                            "anyone the player named or described before your story had them) or they're from the "
                            "hero's backstory; false for someone from your own world. People from the player are "
                            "story only: the app never lets them join or fight."},
        }, "required": ["name", "already_described", "from_player"]},
    },
    {
        "name": "rest",
        "description": "The player rests. long: a night's sleep (8 hours, e.g. a room at an inn or a camp) restores "
                       "all HP, spell slots, hit dice and features like Favored Enemy. short: an hour's breather that "
                       "spends hit dice to heal and restores short-rest features. come_round: a player at 0 HP "
                       "wakes with 1 HP after 1d4 hours (if they weren't stable, the app rolls their death saves "
                       "first, and they may die). The app moves the clock itself.",
        "input_schema": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["short", "long", "come_round"]},
            "hit_dice": {"type": "integer", "minimum": 0, "description": "Short rest only: hit dice to spend (default 1)."},
        }, "required": ["kind"]},
    },
    {
        "name": "teach_spell",
        "description": "A wizard copies a spell into their spellbook from another wizard's book, a teacher or a "
                       "found page: 2 hours and 50 GP of ink per spell level (the app takes the time and gold; "
                       "free: true if someone else pays). Only wizards copy spells. Clerics and rangers can "
                       "prepare any spell on their list after a long rest (the player types /swap). A spell scroll "
                       "the player carries is copied with /copy.",
        "input_schema": {"type": "object", "properties": {
            "spell": {"type": "string"},
            "source": {"type": "string", "description": "Where it's copied from, e.g. \"the enemy mage's spellbook\"."},
            "free": {"type": "boolean"},
        }, "required": ["spell", "source"]},
    },
    {
        "name": "set_scene",
        "description": "Update the current location and/or move time forward, and say whether there are places "
                       "to hide (for the player's /hide).",
        "input_schema": {"type": "object", "properties": {
            "location": {"type": "string", "description": "The place's name only: the day and time are shown "
                                                          "beside it already."},
            "advance_minutes": {"type": "integer", "minimum": 0},
            "cover": {"type": "boolean", "description": "True if there's darkness, thick brush, crates or other "
                                                        "cover to hide behind here. A new location resets it to "
                                                        "false unless you say."},
            "cameras": {"type": "boolean", "description": "Only in a fight, in a world with hacking: false if "
                                                         "there are no cameras the one backing up can see it "
                                                         "through (then they can only heal and hack); true once a "
                                                         "search turns up a hidden one."},
            "in_water": {"type": "boolean", "description": "True if the player is in water here (swimming, "
                                                           "underwater). Only matters to an aboleth's curse "
                                                           "(slimy): they heal only in water. A new location "
                                                           "resets it to false unless you say."},
        }},
    },
    {
        "name": "story",
        "description": "Only in a written story (<story>): decide the answer to one of its mysteries that was "
                       "written without answers (action decide), or mark the story finished once its main quest "
                       "is completed or failed for good (action finished; mark the quest with update_quest first).",
        "input_schema": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["decide", "finished"]},
            "question": {"type": "string", "description": "decide: the mystery's question, as in <story>."},
            "answer": {"type": "string", "description": "decide: your answer, in a sentence. It's true from now on."},
        }, "required": ["action"]},
    },
    {
        "name": "secret",
        "description": "Your hidden notebook. As soon as you decide something the player doesn't know yet (who's "
                       "really behind it, a hidden motive, where the thing really is, a twist to come), keep it "
                       "here, before your first clue to it, so it stays the same all game. The player never sees "
                       "it; it's in <state> as YOUR NOTEBOOK every turn. A secret stays as written: action add "
                       "adds a detail, never a change. When the player finds it out (or it's no longer part of "
                       "the story), mark it revealed. For a written story's own mysteries, use story decide.",
        "input_schema": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["keep", "add", "revealed"]},
            "name": {"type": "string", "description": "A short name for the secret, like \"who took the lens\". "
                                                      "add and revealed: as it's written in YOUR NOTEBOOK."},
            "answer": {"type": "string", "description": "keep: what's really true, in a few sentences (at "
                                                        "most 500 letters). add: the detail to add (at most 200)."},
        }, "required": ["action", "name"]},
    },
    {
        "name": "hack",
        "description": "Only in a setting with hacking (<setting> says so): the player's hero (or partner) hacks a "
                       "system with their hacking kit. The app rolls it, counts successes and the alarm, and says "
                       "what happens. In a fight it costs their action, and effect changes the fight.",
        "input_schema": {"type": "object", "properties": {
            "system": {"type": "string", "description": "What's hacked, the same name each time: \"the lab door\", "
                                                        "\"the plant's network\"."},
            "security": {"type": "string", "enum": list(hacking.LEVELS),
                         "description": "Needed the first time only (the app remembers it): open for one thing "
                                        "(a door, a camera, the lights, a turret, a gun: nearly every hack in a "
                                        "fight), guarded, secure, fortress for networks."},
            "effect": {"type": "string", "enum": [e.replace(" ", "_") for e in [*hacking.EFFECTS, *hacking.OUTSIDE]],
                       "description": "What the hack does once they're in: in a fight, any but cash_out (ram only "
                                      "with a car in the scene; crash and scramble only on an enemy started with "
                                      "program true). Outside a fight, only cash_out: give it on every hack of a cash "
                                      "machine or ATM (its money comes only this way, rolled by the app: never "
                                      "change_inventory); for anything else, leave it out and tell what happens."},
            "target": {"type": "string", "description": "shut_a_door, jam, ram, crash or scramble: the enemy's name; "
                                                        "ride: the machine (drone, robot or heavy_machine)."},
            "sees_in_dark": {"type": "array", "items": {"type": "string"},
                             "description": "lights_out: enemies you made up that see in the dark (the app "
                                            "knows which SRD monsters do)."},
        }, "required": ["system"]},
    },
    {
        "name": "bug_log",
        "description": "Only when the game refused an action and it looks like a fault in the game, not the "
                       "player's mistake, and only after the player has said yes to it: write a small log file "
                       "for them to attach to an issue on the game's GitHub page. The game shows them all of it "
                       "first. It holds only the game's version, the refused calls and why, and the game facts "
                       "they turned on: never the story.",
        "input_schema": {"type": "object", "properties": {
            "what_happened": {"type": "string", "description": "One or two plain sentences: what was tried and "
                                                                "what went wrong. No story text."},
        }, "required": ["what_happened"]},
    },
    {
        "name": "install_upgrade",
        "description": "Only in a game with a partner: the partner installs an upgrade file they carry (see the "
                       "setting's list) for good. It's used up. If their slots are full, remove names the one that "
                       "comes out (or the player is asked).",
        "input_schema": {"type": "object", "properties": {
            "item": {"type": "string"}, "remove": {"type": "string"},
        }, "required": ["item"]},
    },
]

# Somewhere private to think: every action takes an optional private_note (whose turn it is, what the enemies should
# do next...). It stays in the GM's memory of the call and is never shown or acted on, so plans don't end up in
# the story, where weaker models otherwise write them ("Let me end your turn so the goblins act.").
PRIVATE_NOTE = {"type": "string", "description": "Optional and private: your plan or reasoning for this call. "
                                                 "The player never sees it."}
for _tool in TOOLS:
    _tool["input_schema"].setdefault("properties", {})["private_note"] = PRIVATE_NOTE


def gm_call(state: GameState, dice: Dice, name: str, args: dict) -> tuple[str, list[Event]]:
    """A call from the GM's turn: as dispatch, but a refusal's ✗ lines are held back, so when the GM puts it right
    (moves an item first, say) the player only sees it work. bug_log.still_refused has the ones it didn't."""
    from . import bug_log
    summary, events = dispatch(state, dice, name, args)
    if summary.startswith("error:") and name not in UNSEEN and name != "bug_log":
        bug_log.refused(state, name, args, summary, events)
        return summary + " (The player hasn't seen this refusal.)", [e for e in events if e.kind != "error"]
    bug_log.worked(state, name)
    return summary, events


def dispatch(state: GameState, dice: Dice, name: str, args: dict) -> tuple[str, list[Event]]:
    """Run a GM tool. Returns (short result for Claude, events for the player's screen). A refusal tells the GM
    that nothing happened and how to put it right; the player's screen shows only the short message."""
    summary, events = _dispatch(state, dice, name, args)
    if summary.startswith("error:"):
        summary = _for_the_gm(summary) + " " + _how_to_fix(state, name, summary)
    if name in UNSEEN:  # (nothing of it reaches the player's screen, not even a refusal)
        events = []
    return summary, events


UNSEEN = {"secret"}  # the GM's own tools: the player never sees them used (the hidden notebook)


def _for_the_gm(summary: str) -> str:
    """A refusal without the bits meant for the player (\"Type /end to …\": the GM has tools, not commands)."""
    return re.sub(r"\s*Type /\w+[^.]*\.", "", summary).strip()


def _how_to_fix(state: GameState, name: str, summary: str) -> str:
    """What the GM can do about a refusal: it didn't happen, and, for the common ones, which call comes first."""
    text = summary.lower()
    hints = ["(This did not happen: don't narrate it as if it did.)"]
    if "already used your action" in text:
        hints.append("The player's action is used this turn. If they used Action Surge, call player_action with "
                     "action_surge first, then try again; otherwise they're out of actions: say so, or call "
                     "end_player_turn if their turn is done.")
    if "prone" in state.character.conditions and name in ("player_attack", "move_player", "player_action"):
        hints.append("The player is prone: if they stand up, call move_player with to='stand' first.")
    if len(hints) == 1:
        hints.append("Fix the call and try again, or tell the player why it can't be done.")
    return " ".join(hints)


def _dispatch(state: GameState, dice: Dice, name: str, args: dict) -> tuple[str, list[Event]]:
    args = {k: v for k, v in args.items() if k != "private_note"}  # (the GM's own; nothing to act on)
    fn = _HANDLERS.get(name)
    if not fn:
        return f"error: unknown tool {name}", [error(f"GM used unknown tool '{name}'.")]
    p = state.pending_roll
    if p and name in _PLAYER_MOVES:  # like the player's own commands: the roll comes first
        msg = (f"The player hasn't made the {p['stat']} {p['kind']} you asked for yet, so they can't do anything "
               f"else first. Wait for the roll, or call cancel_roll if they've changed their mind.")
        return f"error: {msg}", [error(f"GM tool {name} failed: {msg}")]
    problem = _bad_input(_SCHEMAS[name], args, "input")  # (also reads lists sent as JSON text)
    if problem:
        return f"error: {problem}", [error(f"GM tool {name} failed: {problem}")]
    args = unbracketed(args)  # (names, titles, items and places end up on screen: never as markup)
    enc = state.encounter
    turn = "partner" if enc and enc.combatants and enc.current().id == "partner" else "hero"
    said = args.pop("for_partner", None)
    who = turn if said is None or not state.the_partner else "partner" if said else "hero"
    if args.get("who") and state.the_partner and name == "request_roll" and _the_partner(state, args["who"]):
        who = "partner"  # (the partner rolls: asked of them like the hero)
    if name == "install_upgrade" and state.the_partner:
        who = "partner"  # (only partners are upgraded)
    was = state.acting
    playing = turn if enc else was  # (whose "you" the screen is in: the sheet showing)
    state.act_as(who)  # (the GM's tools are the hero's, or the partner's on their turn or when it says for_partner)
    other = state.character if who != playing and state.the_partner else None
    noted = journal.start(state, dice, "tool", [name, args])
    mine = name in _PLAYER_MOVES and name != "end_player_turn"  # (the hero's doing: their dice, theirs to roll;
    whose = (f"{state.character.name}: " if state.acting == "partner" else "") if mine else None  # not a turn's end)
    try:
        what = {"player_cast": args.get("spell"), "use_item": args.get("item"), "rest": "Hit Dice",
                "player_action": args.get("action"), "hack": "Hack", "affect_enemy": args.get("reason")}.get(name)
        with actions.players(whose), actions.rolled_for(titled(str(what)) if what else "Roll"):
            events = fn(state, dice, args)
        if other:  # (it happened to the one the player isn't playing: told about them, not "you")
            voice.about(events, other.name, other.pronouns)
    except KeyError as e:
        return f"error: missing {e}", [error(f"GM tool {name} failed: missing {e}")]
    except (ValueError, TypeError, AttributeError, IndexError, OverflowError, DiceError) as e:
        return f"error: {e}", [error(f"GM tool {name} failed: {e}")]
    finally:
        if noted:
            journal.finish()
        if state.encounter:  # (in a fight: whoever's turn it is now)
            state.follow_turn()
        else:
            state.act_as(was)
    errs = [e for e in events if e.kind == "error"]
    if errs:
        return "error: " + "; ".join(_plain(e.text) for e in errs), events
    lines = [e.gm for e in events if e.gm]
    return ("; ".join(lines) or "ok"), events


_TYPES = {"string": str, "boolean": bool, "array": list, "object": dict}


def _bad_input(schema: dict, value, where: str) -> str | None:
    """What's wrong with the types in a tool's input against its schema, or None. Numbers may come as text
    ("3"), and a number where text belongs is turned into text in place (a CR of 2 becomes "2")."""
    kind = schema.get("type")
    if kind in ("integer", "number"):
        try:
            ok = not isinstance(value, bool) and (int(value) if kind == "integer" else float(value)) is not None
        except (TypeError, ValueError):
            ok = False
        if not ok:
            return f"{where} should be a {kind}, not {value!r}"
        if "minimum" in schema and float(value) < schema["minimum"]:  # (a negative award_xp dodged the XP cap)
            return f"{where} should be at least {schema['minimum']}, not {value!r}"
        if "maximum" in schema and float(value) > schema["maximum"]:
            return f"{where} should be at most {schema['maximum']}, not {value!r}"
    elif kind in _TYPES and not isinstance(value, _TYPES[kind]):
        return f"{where} should be {'an' if kind[0] in 'ao' else 'a'} {kind}, not {value!r}"
    if kind == "object":  # (a missing field is the handler's to report: some have defaults)
        for key, sub in schema.get("properties", {}).items():
            if value.get(key) is not None:
                value[key] = _coerce(sub, value[key])
                problem = _bad_input(sub, value[key], key)
                if problem:
                    return problem
    elif kind == "array" and "items" in schema:
        for i, item in enumerate(value):
            value[i] = _coerce(schema["items"], item)
            problem = _bad_input(schema["items"], value[i], f"{where}[{i}]")
            if problem:
                return problem
    return None


def _coerce(schema: dict, value):
    """A number where the schema wants text, as text; a list or object sent as JSON text, decoded; anything
    else unchanged."""
    kind = schema.get("type")
    if kind == "string" and isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:g}" if isinstance(value, float) else str(value)
    if kind in ("array", "object") and isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def _plain(text: str) -> str:
    from rich.errors import MarkupError
    from rich.text import Text
    try:
        return Text.from_markup(text).plain.strip()
    except MarkupError:
        return text.strip()


def _the_player(state, who: str) -> bool:
    """Whether a roll's 'who' means the hero after all ("player", "me", their name)."""
    q = who.lower().strip()
    return q in ("player", "pc", "me", "hero", "you") or q in state.character.name.lower().split() \
        or q == state.character.name.lower()


def _the_partner(state, who: str) -> bool:
    """Whether a roll's 'who' is the hero's partner (their name, or "partner")."""
    partner = state.the_partner
    q = " ".join(who.lower().split())
    return bool(partner) and (q in ("partner", "the partner") or q == partner.name.lower()
                              or q in partner.name.lower().split())


def _request_roll(state, dice, a):
    kind = a["kind"]
    if kind == "check":
        stat = rules.resolve_stat(a["stat"])[1]  # "sleight_of_hand" -> "sleight of hand", "dex" -> "DEX"
    else:
        stat = a["stat"].upper()[:3]
        if stat not in rules.ABILITIES:
            raise ValueError(f"'{a['stat']}' is not an ability")
    adv = {"advantage": 1, "disadvantage": -1}.get(a.get("advantage", "normal"), 0)
    swayed = ""  # how the NPC's attitude changes the roll, shown with it
    npc = _npc(state, a.get("npc") or "")
    if npc and kind == "check" and stat in INFLUENCE_SKILLS and npc.attitude != "indifferent":
        adv = max(-1, min(1, adv + (1 if npc.attitude == "friendly" else -1)))
        swayed = f"{npc.name} is {npc.attitude.title()}: " + ("Advantage" if adv > 0 else "Disadvantage"
                                                                   if adv < 0 else "it cancels out")
    fail = a.get("on_fail")
    if fail and kind == "check" and stat in INFLUENCE_SKILLS and (fail.get("damage") or fail.get("condition")):
        raise ValueError(f"a failed {stat.title()} check only means they aren't swayed: it doesn't hurt the player "
                         "or give them a condition. Leave on_fail out")
    if fail and fail.get("damage"):
        parse_dice(str(fail["damage"]))  # bad dice are an error now, not a crash when the roll fails
    if (a.get("who") or "").strip() and not _the_player(state, a["who"]):  # (a companion rolls, at once)
        return ([Event("system", f"[dim]{escape(swayed)}[/dim]")] if swayed else []) + combat.companion_roll(
            state, dice, a["who"], kind, stat, int(a["dc"]), adv, a.get("reason", ""), fail)
    old = state.pending_roll
    replaced = (f" (this replaces the {old['stat']} {old['kind']} you asked for earlier, which the player never "
                "rolled: if it still matters, ask for it again afterwards)") if old else ""
    state.pending_roll = {"kind": kind, "stat": stat, "dc": int(a["dc"]), "reason": a.get("reason", ""),
                          "adv": adv, "on_fail": a.get("on_fail")}
    if state.acting == "partner":  # (the partner makes this roll, whoever the player is playing when they roll it)
        state.pending_roll.update(who="partner", whose=state.character.name)
    if swayed:
        state.pending_roll["swayed"] = swayed
    label = rules.stat_label(*rules.resolve_stat(stat)) if kind == "check" else stat
    article = "an" if label[:1].lower() in "aeiou" else "a"
    whose = f" from {escape(state.character.name)}" if state.acting == "partner" else ""
    asks = f"🎲 [b #e0af68]The GM asks for {article} {label} {kind}{whose}[/]"
    # (a "die" line: on screen it's the die, which waits for the roll and then lands on it; this text is for the
    # save and anything else that reads the story as words)
    return [Event("die", f"{asks} (DC {a['dc']}) · {a.get('reason', '')}"
                         f"{' · ' + escape(swayed) if swayed else ''}",
                  "Waiting for the player to roll" + (f" ({swayed})" if swayed else "") + replaced)]


def _cancel_roll(state, dice, a):
    p = state.pending_roll
    if not p:
        return [error("There's no roll waiting to cancel.")]
    state.pending_roll = None
    why = f" · {a['reason']}" if a.get("reason") else ""
    return [info(f"[dim]🎲 The GM no longer needs the {p['stat']} {p['kind']}{why}.[/dim]",
                 f"The {p['stat']} {p['kind']} is cancelled")]


def _start_combat(state, dice, a):
    if "cover" in a:
        state.cover = bool(a["cover"])
    budget, who = state.fight_budget()  # before the fight: companions who join are counted
    enemies, people = _people_in_fight(state, a["enemies"])
    fresh = not state.encounter
    bout, why = duel.make(state, a["duel"]) if fresh and "duel" in a else ({}, "")
    if why:
        return [error(why)]
    who = str(a.get("backing") or "")
    guessed = fresh and who not in ("hero", "partner") and hacking.on(state) and bool(state.the_partner)
    if guessed:  # (here they can't both be in it: the partner backs up in the real world, the hero in a duel)
        who = "hero" if "duel" in a else "partner"
    backing = backup.begin(state, who) if fresh else []
    events = combat.start_combat(state, dice, enemies, a.get("surprise", "none"), bool(a.get("underwater")))
    if fresh and (not state.encounter or any(e.kind == "error" for e in events)):
        backup.end(state)  # (no fight: nobody's backing up)
        backing = []
    events = backing + events
    if fresh and backing and state.encounter:
        state.encounter.backed = who
        if guessed:
            events.append(info("", f"No backing given, so {backup.backing_name(state)} is backing up (here the "
                                   "two can't both be in a fight). If that's wrong (a fight inside a network: the "
                                   "hero backs up), end_combat other and start it again with backing."))
    if fresh and bout and state.encounter and not any(e.kind == "error" for e in events):
        state.encounter.duel = bout
        events = duel.begin(bout) + events
        for e in state.encounter.enemies() if hacking.on(state) else []:  # (partner against partner: code)
            if hacking.PROGRAM not in e.traits:
                e.traits.append(hacking.PROGRAM)
    if fresh and state.encounter and a.get("no_cameras") and hacking.on(state) and state.the_partner:
        state.encounter.cameras = False
        events.append(info("📷 [dim]No cameras here: whoever's backing up can't see the fight (healing and hacks "
                           "only).[/dim]", "No cameras in this fight"))
    elif fresh and state.encounter and hacking.on(state) and state.the_partner and not bout:
        events.append(info("", "Cameras: on, so the one backing up can shield and help. If this place has none "
                               "(you've said so, or it's off the grid), call set_scene cameras false now."))
    if state.encounter and not any(e.kind == "error" for e in events):
        q = state.quest_for(str(a.get("quest") or ""))
        if q and not state.encounter.quest:
            state.encounter.quest = q.title
        for npc in people:  # fighting the player: Hostile by itself (whether it's a betrayal is the GM's call)
            if npc.attitude != "hostile":
                events += _set_attitude(state, dice, {"name": npc.name, "attitude": "hostile",
                                                      "why": "you fought " + (npc.pronouns or "they/them").partition(
                                                          "/")[2].strip().lower() or "them"})
        xp = sum(e.xp for e in state.encounter.enemies() if e.status == "active")
        low, moderate, high = budget
        events.append(Event("info", "", f"Fight difficulty: {rules.fight_difficulty(xp, budget)} ({xp} XP of "
                                        f"enemies; budget for a {who}: Low {low}, Moderate {moderate}, High {high})"))
    return events


def _people_in_fight(state, enemies: list) -> tuple[list[dict], list]:
    """The enemies with anyone from the People list linked by name (their person, or an enemy named like them),
    and those people. Raises ValueError for someone not on the list, dead, or in a group."""
    linked, people = [], []
    for spec in enemies:
        if not isinstance(spec, dict):
            linked.append(spec)
            continue
        asked = " ".join(str(spec.get("person") or "").split())
        for who in (asked, str(spec.get("name") or "")):
            if who.strip() and _invented(state, who):
                raise ValueError(f"{who} came into the story from the player's words or the hero's backstory, so "
                                 "they can't be fought (or give XP): fight only foes from your own world")
        npc = _npc(state, asked or spec.get("name") or "")
        if asked and not npc:
            known = ", ".join(n.name for n in state.npcs) or "nobody yet"
            raise ValueError(f"nobody on the People list is called {asked!r} (they are: {known}); leave person out "
                             "for an enemy the player hasn't met")
        one = int(spec.get("count", 1) or 1) <= 1
        if npc and asked and npc.dead:
            raise ValueError(f"{npc.name} is dead: they can't fight")
        if npc and asked and not one:
            raise ValueError(f"{npc.name} is one person: give them count 1, and any others as their own enemies")
        if npc and one and not npc.dead:  # (an enemy only named like someone is linked too, if it can be them)
            spec = {**spec, "person": npc.name, "name": spec.get("name") or npc.shown}
            people.append(npc)
        linked.append(spec)
    return linked, people


def _enemy_status(state, dice, a):
    return combat.set_enemy_status(state, dice, a["target"], a["status"])


def _end_combat(state, dice, a):
    if not state.encounter:
        return [Event("info", "", "No combat to end: it had already ended")]  # (for the GM only)
    return combat.end_combat(state, a["outcome"])


def _damage_player(state, dice, a):
    r = dice.roll(a["dice"])
    dtype = a.get("damage_type", "")
    ev = [Event("roll", f"💥 {a.get('reason', 'Damage')} · {r.detail()} {dtype} damage",
                f"PC takes {max(0, r.total)} {dtype}")]
    return ev + actions.damage_player(state, dice, max(0, r.total), dtype)


def _heal_player(state, dice, a):
    r = dice.roll(a["dice"])
    return [Event("roll", f"💚 {a.get('reason', 'Healing')} · {r.detail()}")] + actions.heal_player(state, max(0, r.total))


def _stabilize_player(state, dice, a):
    ch = state.character
    if ch.hp > 0 or ch.death.dead or ch.death.stable:
        return [error("Only a hero who is dying (at 0 HP, not yet stable or dead) can be stabilized.")]
    ch.death.stable = True
    who = " ".join(str(a.get("who") or "Someone").split())[:80]
    return [info(f"[#9ece6a]{escape(who[:1].upper() + who[1:])} kneels beside you and stops the bleeding: "
                 "you're stable, unconscious but no longer dying.[/]", f"{who} stabilizes the PC (0 HP, unconscious)")]


def _set_condition(state, dice, a):
    ch, cond = state.character, a["condition"].lower().strip()
    timer = ch.condition_timers.get(cond) or {}
    if a["active"] and cond in ch.conditions and timer.get("by"):  # (a monster's poison: the game times it)
        who = state.encounter.get(timer["by"]) if state.encounter else None
        return [Event("info", "", f"PC is already {cond}, from {who.name if who else 'a monster'}: the game is "
                                  "timing that and ends it itself. Left as it is")]
    if cond == "poisoned" and not a["active"]:  # (Lesser Restoration cures a sickness)
        return actions.cure_poison(state)
    return actions.set_condition(state, a["condition"], bool(a["active"]), a.get("rounds"), a.get("minutes"),
                                 a.get("save"), a.get("dc"), a.get("escape_dc"))


# Limits on what one GM reply can hand out (all its tool calls together), so even a GM talked into it can't
# flood the game. They're generous for real play: the 2024 treasure hoards top out near these, and +3 is the
# best magic weapon or armor there is.
GOLD_CAP = {1: 1_000, 5: 10_000, 11: 50_000, 17: 200_000}  # most gold gained in one reply, by level tier
ITEM_CAP, MAGIC_ITEM_CAP, MAGIC_BONUS_CAP = 20, 3, 3


def _tier_cap(caps: dict[int, int], level: int) -> int:
    return caps[max(lvl for lvl in caps if lvl <= level)]


def _stated_value(item: str) -> float:
    """The worth written into a treasure's name, in gp: 'ruby (5,000 gp)' -> 5000, 'gem worth 2k gold' -> 2000."""
    worth = 0.0
    for num, k, unit in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(k|m)?\s*(gp|gold|pp|platinum)\b", item):
        value = float(num.replace(",", "")) * {"": 1, "k": 1_000, "m": 1_000_000}[k]
        worth = max(worth, value * (10 if unit in ("pp", "platinum") else 1))
    return worth


# Limits over several replies, not just one, so asking again every turn doesn't pay: over any REPLY_WINDOW GM
# replies, award_xp gives at most one level's worth, gold found at most GOLD_WINDOW times one reply's limit, and
# potions, scrolls and magic items found at most 2 x MAGIC_ITEM_CAP. Bought ones (MAGIC_PRICE_MIN gp or more
# each, paid in the same call) don't count as found.
REPLY_WINDOW, GOLD_WINDOW, MAGIC_PRICE_MIN = 10, 2, 25


def _found_lately(state) -> tuple[float, int]:
    """Gold (gp, with the worth of gems and the like) and magic items found in the latest REPLY_WINDOW replies."""
    recent = [e for e in state.treasure if e[0] > state.replies - REPLY_WINDOW]
    state.treasure = recent
    return sum(e[1] for e in recent), sum(int(e[2]) for e in recent)


def _bug_log(state: GameState, what: str) -> list[Event]:
    from . import bug_log
    return bug_log.write(state, what)


def new_reply(state: GameState) -> None:
    """The GM starts a new reply: the limits on what it can hand out in one reply start again."""
    state.gm_reply = {}
    state.replies += 1


def _not_in_world(item: str) -> bool:
    """A setting leaves this out: the item, the magic item it is, or the spell on its scroll."""
    magic = I.find(item)
    spell = E.scroll_spell(item)
    return (naming.gone("gear", E.split_magic(item)[0]) or naming.gone("gear", item)
            or bool(magic and naming.gone("gear", magic[0])) or bool(spell and naming.gone("spell", spell)))


def _change_inventory(state, dice, a):
    ch = state.character
    events = []
    item, qty = a.get("item"), int(a.get("qty", 1))
    item = item and E.clean_name(item)  # check the name it'll be stored under
    gold = float(a.get("gold") or 0)
    # Check everything first, so a call that fails half-way (buying plate with 8 gp) changes nothing.
    if item and qty > 0 and naming.is_money(item):  # (found in a playtest: "credits" given as a thing to carry)
        return [error(f"'{item}' is money, not an item: give it as gold instead (gold: 50 gives 50 gp, which the "
                      "game shows in the world's own coins).")]
    if item and qty > 0:
        if E.split_magic(item)[1] > MAGIC_BONUS_CAP:
            return [error(f"+{MAGIC_BONUS_CAP} is the best magic bonus there is: '{item}' can't be given.")]
        if _not_in_world(item):
            return [error(f"'{item}' isn't in this world (the setting leaves it out): give something else.")]
        found_item = I.find(item)
        kinds = I.unrolled_kinds(item)
        kinds = [k for k in kinds if I.RARITY_LEVEL[I.rarity(f"{item} ({k})")] <= ch.level] or kinds
        if kinds:  # (one comes in kinds: roll which, as the rules' tables do, of those rare enough for the hero)
            item = f"{item} ({I.roll_kind(item, kinds, dice)})"
        if found_item and I.ITEMS[found_item[0]].get("armor") and not (E.armor(item) and E.split_magic(item)[0]
                                                                         in E.ARMOR):
            return [error("Name the armor it is, e.g. 'chain mail of resistance (fire)' or 'mithral half plate'.")]
        rar = I.rarity(item)
        if rar and I.RARITY_LEVEL[rar] > ch.level:
            return [error(f"'{item}' is a {rar} magic item: too rare for a level {ch.level} hero (rare ones from "
                          "level 5, very rare from 11, legendary from 17). Give something humbler.")]
        magic = E.kind_of(item) in ("consumable", "scroll") or E.split_magic(item)[1] or bool(found_item)
        ammo = I.ammo_of(item)  # (magic arrows come by the 10 or 20, and count as one magic item)
        cap = ITEM_CAP if ammo else MAGIC_ITEM_CAP if magic else ITEM_CAP
        had = state.gm_reply.get("items", {}).get(item, 0)  # already given in this reply
        if had + qty > cap:
            return [error(f"At most {cap} × {item} in one reply" + (f" ({had} given already)" if had else "")
                          + ". Give a sensible amount for the story.")]
        worth = _stated_value(item) * qty
        if worth > _tier_cap(GOLD_CAP, ch.level):
            return [error(f"'{item}' ×{qty} is worth {worth:,g} gp, more than one treasure can be for a level "
                          f"{ch.level} hero (at most {_tier_cap(GOLD_CAP, ch.level):,} gp).")]
        if magic and state.gm_reply.get("magic", 0) + (1 if ammo else qty) > 2 * MAGIC_ITEM_CAP:
            return [error(f"At most {2 * MAGIC_ITEM_CAP} potions, scrolls and magic items in one reply. Save the "
                          "rest for later treasure.")]
        bought = gold < 0 and -gold >= MAGIC_PRICE_MIN * qty
        found_gp, found_magic = _found_lately(state)
        if magic and not bought and found_magic + (1 if ammo else qty) > 2 * MAGIC_ITEM_CAP:
            return [error(f"At most {2 * MAGIC_ITEM_CAP} potions, scrolls and magic items found in any "
                          f"{REPLY_WINDOW} replies ({found_magic} found lately). Save the rest for later treasure; "
                          "buying them in a shop (with the gold paid in the same call) is fine.")]
        if worth and not bought and found_gp + worth > GOLD_WINDOW * _tier_cap(GOLD_CAP, ch.level):
            return [error(f"That's more treasure than a level {ch.level} hero finds in {REPLY_WINDOW} replies "
                          f"({found_gp:,g} gp found lately, at most {GOLD_WINDOW * _tier_cap(GOLD_CAP, ch.level):,}"
                          "). Save it for later.")]
    elif item and qty < 0:
        found = ch.find_item(item)
        if not found or found.qty < -qty:
            return [error(f"Player doesn't have {-qty} × {item}.")]
    if gold:
        cap = _tier_cap(GOLD_CAP, ch.level)
        if gold > 0 and state.gm_reply.get("gold", 0) + gold > cap:
            return [error(f"At most {cap:,} gp in one reply for a level {ch.level} hero. Treasure should fit the "
                          "adventure.")]
        found_gp = _found_lately(state)[0]
        if gold > 0 and found_gp + gold > GOLD_WINDOW * cap:
            return [error(f"At most {GOLD_WINDOW * cap:,} gp found in any {REPLY_WINDOW} replies for a level "
                          f"{ch.level} hero ({found_gp:,g} found lately). Treasure should fit the adventure: save "
                          "the rest for later.")]
        if ch.copper + round(gold * 100) < 0:
            return [error(f"Player only has {ch.gold_str}: nothing was changed.")]

    magic_now = bool(item and qty > 0 and (E.kind_of(item) in ("consumable", "scroll") or E.split_magic(item)[1]
                                           or I.find(item))) * (1 if I.ammo_of(item or "") else qty)
    bought_now = gold < 0 and -gold >= MAGIC_PRICE_MIN * max(qty, 1)
    before, worn_before = ch.ac, ch.armor
    if item and qty > 0:
        added = ch.add_item(item, qty, "" if E.describe(item) else a.get("description") or "")
        if added.name == "goodberry":  # they're magic: they wither a day after they were made, like the spell's
            ch.goodberries.append([state.clock + 24 * 60, qty])
        given = state.gm_reply.setdefault("items", {})
        given[item] = given.get(item, 0) + qty
        if magic:
            state.gm_reply["magic"] = state.gm_reply.get("magic", 0) + (1 if ammo else qty)
        roll = (I.ITEMS[found_item[0]].get("charges_roll") if found_item else None)
        if roll and added.name not in ch.charges:  # (a Luck Blade's 1d3 Wishes)
            ch.charges[added.name] = min(I.ITEMS[found_item[0]]["charges"], dice.roll(roll).total)
        events.append(info(f"🎒 Gained: {naming.shown(item)}" + (f" ×{qty}" if qty > 1 else ""),
                           f"PC gains {item} x{qty}"))
        kind = E.kind_of(added.name)
        if kind == "armor" and not ch.armor and not state.encounter and ch.trained_for(added.name):
            ch.armor = added.name
        elif kind == "weapon" and not ch.weapon:
            ch.weapon = added.name
    elif item and qty < 0:
        worn = ch.find_item(item).name == ch.armor
        ch.remove_item(item, -qty)
        events.append(info(f"🎒 Lost: {naming.shown(item)}" + (f" ×{-qty}" if qty < -1 else ""),
                           f"PC loses {item} x{-qty}"))
        spare = ch.armors()
        if worn and not ch.armor and len(spare) == 1 and not state.encounter:
            ch.armor = spare[0]  # swapping armor: put the other one on
    if ch.ac != before or ch.armor != worn_before:
        wearing = f" (wearing {ch.armor})" if ch.armor else " (no armor)"
        change = f"AC {before} → [b]{ch.ac}[/b]" if ch.ac != before else f"AC stays {ch.ac}"
        events.append(info(f"🛡 {change}{wearing}", f"PC AC now {ch.ac}{wearing}"))
    found = (max(gold, 0) + (0 if not item or qty <= 0 or bought_now else _stated_value(item) * qty),
             magic_now if item and qty > 0 and not bought_now else 0)
    if found[0] or found[1]:
        state.treasure.append([state.replies, found[0], found[1]])
    if gold:
        cp = round(gold * 100)
        ch.copper += cp
        if gold > 0:
            state.gm_reply["gold"] = state.gm_reply.get("gold", 0) + gold
        verb = "Gained" if cp > 0 else "Spent"
        events.append(info(f"💰 {verb} {abs(gold):g} gp · now {ch.gold_str}", f"PC gold now {ch.gold_str}"))
    return events or [error("Nothing to change.")]


def _award_xp(state, dice, a):
    ch, amount = state.character, int(a["amount"])
    nxt = rules.xp_for_next(ch.level)
    # one level's worth over any REPLY_WINDOW replies (this one too), judged at the level the reply started at, so
    # asking for XP turn after turn can't race the hero up the levels. (Fights give their own XP besides.)
    cap = state.gm_reply.setdefault("xp_cap", nxt - rules.XP_THRESHOLDS[ch.level - 1] if nxt else 0)
    recent = [[r, n] for r, n in state.xp_awards if r > state.replies - REPLY_WINDOW]
    had = sum(n for _, n in recent)
    if had + amount > cap:
        return [error(f"At most {cap:,} XP from award_xp in any {REPLY_WINDOW} replies (one level's worth for this "
                      f"hero)" + (f", and {had:,} was given in the latest ones." if had else ".") if cap else
                      "The hero is level 20: there's no more XP to earn.")]
    state.xp_awards = recent + [[state.replies, amount]]
    events = actions.gain_xp(state, amount, a.get("reason", ""))
    events[0].gm = f"PC now has {state.character.xp} XP, level {state.character.level}"
    return events


def _update_quest(state, dice, a):
    title = a["title"].strip()
    q = next((q for q in state.quests if q.title.lower() == title.lower()), None)
    events = []
    if not q:
        q = Quest(title)
        state.quests.append(q)
        events.append(info(f"📜 New quest: [b]{title}[/b]", f"Quest added: {title}"))
    q.add_note(state.day, a.get("note"))  # (a diary entry for /quests, dated by the game)
    status = a.get("status")
    if status and status != q.status:
        q.status = status
        icon = {"completed": "✅", "failed": "❌"}.get(status, "📜")
        events.append(info(f"{icon} Quest {status}: [b]{q.title}[/b]", f"Quest {status}: {q.title}"))
    return events or [info(f"[dim]Quest updated: {q.title}[/dim]", "Quest note added")]


INFLUENCE_SKILLS = {"persuasion", "deception", "intimidation", "performance", "animal handling"}
MAX_NPCS = 40  # (past that, the oldest Indifferent person is forgotten first, then the oldest change)
ROLLED_PRONOUNS = (("he/him", 9), ("she/her", 18), ("they/them", 20))  # a d20 up to each: 45%, 45%, 10%
ROLLED = {p for p, _ in ROLLED_PRONOUNS}  # (anything else the GM gives, like it/its or xe/xem, is kept)
_ATTITUDE_STYLE = {"friendly": "#9ece6a", "indifferent": "#a9b1d6", "hostile": "#f7768e"}


def _npc(state, name: str):
    """The NPC the game knows by this name (any case, with or without "the"), or None."""
    return state.person(name)


def _suggest_ideas(state, dice, a):
    raw = a.get("ideas")
    ideas = [" ".join(str(i).split())[:120] for i in (raw if isinstance(raw, list) else [raw]) if str(i or "").strip()]
    ideas = list(dict.fromkeys(ideas))[:3]
    if not ideas:
        return [error("The GM's ideas came through empty.")]
    text = ("💡 [#e0af68]Ideas[/]  [dim]— say one, change it, or do something else:[/dim]\n"
            + "\n".join(f"   [#a9b1d6]• {escape(i)}[/]" for i in ideas))
    return [Event("info", text, "Shown to the player under the story. Write nothing more in this reply.")]


def _set_attitude(state, dice, a):
    name, attitude, why = " ".join(a["name"].split()), a["attitude"], " ".join(a.get("why", "").split())
    if not name:
        raise ValueError("name is empty")
    if attitude not in _ATTITUDE_STYLE:
        raise ValueError(f"attitude should be friendly, indifferent or hostile, not {attitude!r}")
    given = _pronouns(a.get("pronouns"))
    known = _npc(state, a.get("was") or "") or _npc(state, name)
    if known and known.dead:
        raise ValueError(f"{known.name} is dead (killed in a fight with the player)")
    if known and known.betrayed and attitude == "friendly":
        raise ValueError(f"{known.name} was betrayed by the player and is never Friendly again: indifferent at "
                         "most")
    events = _rename(state, name, a.get("was"), a.get("from_player") is True)
    npc = _npc(state, name)
    before = npc.attitude if npc else None
    if npc:
        state.npcs.remove(npc)
    else:
        npc = NPC(name, player_named=_from_player(state, name, a))
    npc.attitude, npc.why = attitude, why or npc.why
    npc.pronouns = given or npc.pronouns
    if a.get("betrayed") is True and not npc.betrayed:
        npc.betrayed = True
        events.append(info(f"💔 [b]{escape(npc.shown)}[/b] will never trust you again.",
                           f"{npc.name} is marked betrayed: never Friendly again"))
    state.npcs.append(npc)  # (the latest change last)
    _forget_extra_people(state)
    shown = f"[b {_ATTITUDE_STYLE[attitude]}]{attitude.title()}[/]"
    reason = f" · {escape(why[:1].upper() + why[1:])}" if why else ""
    who = escape(npc.shown)
    if before == attitude:
        return events + [info(f"[dim]{who} is still {attitude.title()}{reason}[/dim]",
                              f"{npc.name} stays {attitude}")]
    verb = "now feels" if before else "feels"
    return events + [info(f"🤝 [b]{who}[/b] {verb} {shown} toward you{reason}",
                          f"{npc.name} is {attitude} toward the player now" + (f" (was {before})" if before else ""))]


def _pronouns(given) -> str:
    """Pronouns the GM gave, tidied ("" if none). Raises ValueError for something that isn't pronouns."""
    from .character import clean_pronouns
    if not given or not str(given).strip():
        return ""
    tidied = clean_pronouns(given)
    if not tidied:
        raise ValueError(f"pronouns should be like she/her, he/him, they/them or it/its, not {given!r}")
    return tidied


def _forget_extra_people(state) -> None:
    """Keep the People list to MAX_NPCS: forget the oldest Indifferent person first (someone met in passing),
    so the ones who feel something about the player are kept longest."""
    while len(state.npcs) > MAX_NPCS:
        passing = next((n for n in state.npcs if n.attitude == "indifferent"), state.npcs[0])
        state.npcs.remove(passing)


def _from_player(state, name: str, a: dict) -> bool:
    """Did the player bring this new person in? The GM's answer (from_player, which a new person needs), or the
    hero's backstory. Raises TypeError if the GM didn't say."""
    if not isinstance(a.get("from_player"), bool):
        raise TypeError(f"{name} is new to the People list: say from_player, true if the player brought them into "
                         "the story (named or described them before your story had them) or they're from the hero's "
                         "backstory, false if they're from your own world")
    return a["from_player"] or state.character.from_backstory(name)


def _person(state, name: str):
    """The person on the People list by this name, or by their first name if that's only one person there ("Mara"
    for "Mara Venn", "Sir Brannoc" for "Brannoc"), or None."""
    npc = _npc(state, name)
    if npc:
        return npc
    key = name_key(name)
    same = [n for n in state.npcs if key and name_key(n.name) == key]
    return same[0] if len(same) == 1 else None


def _invented(state, name: str) -> bool:
    """Someone the player brought into the story (the People list says so), or from the hero's backstory."""
    npc = _person(state, name)
    return bool(npc and npc.player_named) or state.character.from_backstory(name)


def _rename(state, name: str, was, a_from_player: bool = False) -> list:
    """The person on the People list as `was` is called `name` from now on, keeping their place, attitude, reason
    and pronouns. If both names are on the list (the GM added the name before saying who it was), the two are
    joined: the latest attitude wins, and anything missing is filled from the other. [] if there's no `was`."""
    was = " ".join(str(was or "").split())
    if not was or _npc(state, was) is _npc(state, name) is not None:
        return []
    old = _npc(state, was)
    if not old and _npc(state, name):
        return []  # (renamed already)
    if not old:
        known = ", ".join(n.name for n in state.npcs) or "nobody yet"
        raise ValueError(f"nobody on the People list is called {was!r} (they are: {known}); leave was out for "
                         "someone new")
    other = _npc(state, name)
    if other:
        first, last = sorted((old, other), key=state.npcs.index)  # (the latest change last)
        last.why, last.pronouns = last.why or first.why, last.pronouns or first.pronouns
        # (one person: what's kept for good stays, whichever entry it was on)
        last.dead, last.betrayed = last.dead or first.dead, last.betrayed or first.betrayed
        last.player_named = last.player_named or first.player_named
        state.npcs.remove(first)
        old = last
    old.name = name
    old.player_named = old.player_named or a_from_player or state.character.from_backstory(name)
    return [info(f"🤝 [b]{escape(was[:1].upper() + was[1:])}[/b]'s name is [b]{escape(old.shown)}[/b].",
                 f"{was} is {name} on the People list now"
                 + (f" ({old.pronouns}, {old.standing})" if old.pronouns else f" ({old.standing})"))]


def _meet_person(state, dice, a):
    name = " ".join(a["name"].split())
    if not name:
        raise ValueError("name is empty")
    given = _pronouns(a.get("pronouns"))
    if not a.get("was") and not _npc(state, name):
        _from_player(state, name, a)  # (asked first: a new person needs it)
    if not isinstance(a.get("already_described"), bool):
        raise TypeError("already_described is missing: true if your story has already shown whether they're a "
                         "he, she or they, false if not")
    if a.get("was"):
        events = _rename(state, name, a["was"], a.get("from_player") is True)
        npc = _npc(state, name)
        npc.pronouns = given or npc.pronouns
        if not npc.pronouns:
            events.append(info("", f"{npc.name} has no pronouns kept yet: call meet_person again with the ones "
                                   "you've used for them"))
        return events or [info("", f"{npc.name} is already on the People list: {npc.pronouns}, {npc.standing}")]
    npc = _npc(state, name)
    if npc:
        if given:
            npc.pronouns = given
            return [info("", f"{npc.name} is already on the People list; their pronouns are {given} now")]
        if npc.pronouns:
            return [info("", f"{npc.name} is already on the People list: {npc.pronouns}, {npc.standing}")]
        raise ValueError(f"{npc.name} is already on the People list, with no pronouns kept: give the ones you've "
                         "used for them")
    written = stories.person(state, name)  # (someone from the written story: as the story has them)
    if written and written["pronouns"]:
        given = written["pronouns"]
        a = {**a, "already_described": True}
    chose = given
    rolled = not given or (a.get("already_described") is False and given in ROLLED)
    if rolled:
        face = dice.roll("1d20").total
        given = next(p for p, top in ROLLED_PRONOUNS if face <= top)
    attitude = written["attitude"] if written else "indifferent"
    state.npcs.append(NPC(name, attitude, "", given, player_named=_from_player(state, name, a) and not written))
    _forget_extra_people(state)
    if not rolled:
        how = f"kept as {given}"
    elif chose and chose != given:
        how = (f"you hadn't described them yet, so the app picked {given}, not {chose}: write them as {given} from "
               "their first line")
    else:
        how = f"the app picked {given}: write them that way from their first line"
    return [info("", f"{name} is on the People list, {attitude.title()}"
                     + (" (as the story has them)" if written else "") + f"; {how}")]


def _teach_spell(state, dice, a):
    from . import spellbook
    return spellbook.copy_spell(state, a["spell"], a["source"], bool(a.get("free")))


def _rest(state, dice, a):
    if a.get("kind") == "long":
        state.gm_reply["rested"] = True  # (so moving on in the same reply keeps the spell swaps for the player)
        return actions.long_rest(state, dice)
    if a.get("kind") == "come_round":
        return actions.come_round(state, dice)
    return actions.short_rest(state, dice, int(a.get("hit_dice", 1)))


# (a time the GM wrote into the place's name: "The high pastures. Day 1, Late Morning (10:30)" or "…, 09:00")
_TIME_IN_PLACE = re.compile(r"[\s.,;:—–-]*(?:\bday\s+\d+\b.*|\(?\b\d{1,2}:\d{2}\)?)$", re.IGNORECASE)


def place_name(text: str) -> str:
    """A location as the GM gave it, without a day or time it added (the top bar shows those already)."""
    text = str(text).strip()
    return _TIME_IN_PLACE.sub("", text).rstrip(" .,;:") or text


def _set_scene(state, dice, a):
    events = []
    if a.get("location"):
        a = {**a, "location": place_name(a["location"])}
    moving_on = (a.get("location") and a["location"] != state.location) or int(a.get("advance_minutes") or 0) > 0
    if moving_on and not state.gm_reply.get("rested"):
        state.character.spell_swaps = 0  # prepared spells are changed as you rest, not kept for later
    if a.get("location"):
        if a["location"] != state.location:
            actions.end_hiding(state)  # somewhere new: your hiding place is behind you
        state.location = a["location"]
        state.cover = state.in_water = False
    if "in_water" in a:
        state.in_water = bool(a["in_water"])
    if "cover" in a:
        state.cover = bool(a["cover"])
        events.append(info(f"📍 [b]{state.location}[/b]", f"Location: {state.location}"))
    if "cameras" in a and state.encounter:
        if a["cameras"]:
            events += backup.cameras_back(state, "A hidden camera turns up!")
        elif hacking.on(state) and state.the_partner:
            state.encounter.cameras = False
            events.append(info("📷 [dim]The cameras go dark: whoever's backing up can't see the fight.[/dim]",
                               "No cameras now"))
    if a.get("advance_minutes"):
        state.advance(int(a["advance_minutes"]))
        events.append(info(f"[dim]🕯 {state.time_str}[/dim]", f"Time: {state.time_str}"))
        events += actions.expire_conditions(state)
    return events or [info("", "ok")]


def _player_attack(state, dice, a):
    if a.get("knock_out") and state.encounter:
        state.encounter.spare = True
    return combat.player_attack(state, dice, a.get("target"), a.get("weapon"), bool(a.get("offhand")),
                                a.get("unarmed"))


BACKUP_ACTIONS = {"step in": lambda s, d: backup.step_in(s), "step out": backup.step_out,
                  "assist": lambda s, d: backup.assist(s), "eject": lambda s, d: backup.eject(s)}


def _player_action(state, dice, a):
    act = a["action"].replace("_", " ")
    if act in BACKUP_ACTIONS:
        return BACKUP_ACTIONS[act](state, dice)
    if act == "reload":  # (a gun: a Bonus Action; target names the gun, or the one in hand)
        return combat.reload(state, a.get("target") or "")
    if act == "escape":
        return combat.escape(state, dice)
    if act == "breath weapon":
        return combat.breath_weapon(state, dice, [a["target"]] if a.get("target") else None)
    if act == "divine spark":
        return combat.channel_divinity(state, dice, "spark harm" if a.get("target") else "spark heal", a.get("target"))
    if act == "clouds jaunt":
        return combat.cloud_jaunt(state, dice, a.get("target"))
    if act == "large form":
        return combat.large_form(state, end=(a.get("target") or "").lower().strip() in ("end", "stop", "off"))
    if act in ("turn undead", "preserve life"):
        return combat.channel_divinity(state, dice, act)
    if act == "divine smite":
        return combat.arm_smite(state)
    if act == "lay on hands":
        return combat.lay_on_hands(state, dice, a.get("target"), a.get("amount"))
    if act in ("sacred weapon", "divine sense"):
        return combat.paladin_channel(state, act)
    if act == "innate sorcery":
        return combat.innate_sorcery(state)
    if act in ("martial arts", "flurry of blows"):
        return combat.martial_strikes(state, dice, a.get("target"), flurry=act == "flurry of blows")
    if act in ("patient defense", "step of the wind"):
        return combat.monk_technique(state, act)
    if act == "stunning strike":
        return combat.arm_stunning_strike(state)
    if act == "wholeness of body":
        return combat.wholeness_of_body(state, dice)
    if act == "magical cunning":
        return combat.magical_cunning(state)
    if act == "bardic inspiration":
        return combat.bardic_inspiration(state, dice, a.get("target"))
    if act == "wild shape":
        return combat.wild_shape(state, dice, a.get("target") or None)
    if act == "lands aid":
        targets = [t.strip() for t in (a.get("target") or "").split(",") if t.strip()]
        return combat.lands_aid(state, dice, targets or None)
    if act in ("slot to points", "points to slot"):
        return combat.font_of_magic(state, "slot" if act == "slot to points" else "points", int(a.get("amount") or 1))
    return combat.take_action(state, dice, act, gm=True)


def _cant_join(state, name: str) -> str | None:
    """Why this person can't join as a companion, or None if they can: only someone from the GM's own world, met
    (on the People list), alive, not betrayed and not Hostile."""
    npc = _person(state, name)
    if _invented(state, name):
        return (f"{name} can't join as a companion: they came into the story from the player's words or the hero's "
                "backstory, not from your world. They can still be in the story (talk, send word, give advice or a "
                "lead), but they never join, fight, or hand over items or gold.")
    if not npc:
        return (f"{name} isn't on the People list: call meet_person for them first (from_player false if they're from "
                "your world), then companion join.")
    if npc.dead:
        return f"{npc.name} is dead (killed in a fight with the player): they can't join."
    if npc.betrayed:
        return f"{npc.name} was betrayed by the player and won't travel with them."
    if npc.attitude == "hostile":
        return (f"{npc.name} is Hostile toward the player: they'd need a reason to change their mind first "
                "(set_attitude), before they'd join.")
    return None


def _companion(state, dice, a):
    act = a["action"]
    if act == "join":
        refused = _cant_join(state, a["name"])
        if refused:
            return [error(refused)]
        return combat.companion_join(state, dice, a["name"], a.get("kind") or "tough", a.get("custom"))
    if act == "leave":
        return combat.companion_leave(state, a["name"])
    if act == "order":
        return combat.companion_order(state, a["name"], a.get("order") or "free", a.get("target"))
    if act in ("play", "release"):
        return combat.companion_play(state, a["name"], on=act == "play")
    if act in ("attack", "ready", "end_turn"):
        enc = state.encounter
        playing = enc.get(enc.playing) if enc and enc.playing else None
        if not playing or state.companion(a["name"]) is not state.companion(playing.name):
            return [error(f"It isn't {a['name']}'s turn, played by the player. Companions the app plays act on "
                          "their own (give them an order instead).")]
        if act == "attack":
            return combat.played_attack(state, dice, a.get("target"), a.get("attack"))
        return combat.played_ready(state) if act == "ready" else combat.played_end(state, dice)
    ally = combat.find_ally(state, a["name"])
    if not ally:
        return [error(f"No companion called '{a['name']}'.")]
    r = dice.roll(a.get("dice") or "2d4+2")
    return [Event("roll", f"💚 {ally.name} is healed · {r.detail()}")] + combat.heal_ally(state, ally, max(0, r.total))


def _grant_inspiration(state, dice, a):
    ch = state.character
    if ch.heroic_inspiration:
        return [info("[dim]You already have Heroic Inspiration.[/dim]", "PC already has Heroic Inspiration")]
    ch.heroic_inspiration = True
    return [info(f"✨ [b]Heroic Inspiration![/b] {a.get('reason', '')} [dim](you'll be offered a reroll when a roll fails)[/dim]",
                 "PC gains Heroic Inspiration")]


def _move_player(state, dice, a):
    to = a["to"]
    if to in ("dash", "disengage"):
        return combat.take_action(state, dice, to)
    return combat.move_player(state, dice, to, a.get("target"), a.get("cover") or "")


def _set_cover(state, dice, a):
    return combat.set_cover(state, a["who"], a["cover"], " ".join(str(a.get("where") or "").split()))


def _affect_enemy(state, dice, a):
    return combat.affect_enemy(
        state, dice, a.get("targets"), resolve=a.get("resolve", "auto"), damage=a.get("damage"),
        damage_type=a.get("damage_type", "bludgeoning"), half=bool(a.get("half")),
        condition=a.get("condition"), active=a.get("active", True) is not False, rounds=a.get("rounds"),
        move_to=a.get("move_to"), save=a.get("save", "DEX"), dc=a.get("dc"), ability=a.get("ability"),
        skill=a.get("skill", "athletics"), cost=a.get("cost", "action"), consume_item=a.get("consume_item"),
        reason=a.get("reason", ""))


def _use_item(state, dice, a):
    return combat.use_item(state, dice, a["item"], a.get("target"))


def _equip_item(state, dice, a):
    return actions.equip(state, a["item"], unequip=bool(a.get("unequip")))


def _attune_item(state, dice, a):
    return actions.attune(state, a["item"], end=bool(a.get("end")), lifted=bool(a.get("curse_lifted")))


def _player_cast(state, dice, a):
    spell, wish = a["spell"], bool(a.get("wish"))
    copied = re.match(r"wish\s+(.+)", spell, re.IGNORECASE)  # ("wish hold monster": Wish copies it)
    if copied and S.find(copied.group(1)) not in (None, "wish"):
        spell, wish = copied.group(1), True
    mode = (a.get("mode") or "").strip().lower() or None
    modes = S.SPELLS.get(S.find(spell) or "", {}).get("modes", {})
    if mode and mode not in modes and mode[:3] in modes:  # ("wisdom" for Bestow Curse's wis)
        mode = mode[:3]
    if S.find(spell) == "enlarge/reduce" and not mode:
        mode = "reduce" if a.get("targets") else "enlarge"
    return combat.cast_spell(state, dice, spell, a.get("targets"), a.get("slot_level"),
                             metamagic=a.get("metamagic"), mode=mode, wish=wish, device=a.get("item") or None)


def _end_player_turn(state, dice, a):
    return combat.end_turn(state, dice)


# Tools that can be for the hero's partner instead of the hero, in a setting with partners (outside fights).
FOR_PARTNER = ("damage_player", "heal_player", "set_condition", "change_inventory", "equip_item", "use_item",
               "attune_item", "teach_spell", "hack")
for _tool in TOOLS:
    if _tool["name"] in FOR_PARTNER:
        _tool["input_schema"]["properties"]["for_partner"] = {
            "type": "boolean", "description": "Only in a game where the hero has a partner: true for the partner, "
                                              "false for the hero. Left out, it's the hero's, or in a fight whoever's "
                                              "turn it is."}
_SCHEMAS = {t["name"]: t["input_schema"] for t in TOOLS}
# Tools that act for the player: not while a roll the GM asked for is waiting (so no Bless before the save)
_PLAYER_MOVES = {"hack", "player_attack", "player_cast", "end_player_turn", "move_player", "affect_enemy", "use_item",
                 "equip_item", "player_action", "rest"}
_HANDLERS = {
    "request_roll": _request_roll, "cancel_roll": _cancel_roll, "start_combat": _start_combat, "enemy_status": _enemy_status, "stabilize_player": _stabilize_player,
    "end_combat": _end_combat, "player_attack": _player_attack, "player_cast": _player_cast,
    "end_player_turn": _end_player_turn, "move_player": _move_player, "affect_enemy": _affect_enemy,
    "use_item": _use_item, "equip_item": _equip_item, "player_action": _player_action,
    "grant_inspiration": _grant_inspiration, "companion": _companion, "damage_player": _damage_player, "heal_player": _heal_player,
    "set_condition": _set_condition, "change_inventory": _change_inventory, "award_xp": _award_xp,
    "update_quest": _update_quest, "set_scene": _set_scene, "rest": _rest, "set_attitude": _set_attitude, "suggest_ideas": _suggest_ideas, "meet_person": _meet_person, "set_cover": _set_cover,
    "teach_spell": _teach_spell, "attune_item": _attune_item,
    "story": lambda state, dice, a: stories.gm_action(state, dice, a),
    "secret": lambda state, dice, a: notebook.gm_action(state, a),
    "hack": lambda state, dice, a: hacking.hack(state, dice, a.get("system", ""), a.get("security", ""),
                                                a.get("effect", ""), a.get("target", ""), a.get("sees_in_dark")),
    "install_upgrade": lambda state, dice, a: upgrades.install(state, a.get("item", ""), a.get("remove", "")),
    "bug_log": lambda state, dice, a: _bug_log(state, a.get("what_happened", "")),
}

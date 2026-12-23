"""/help shows the everyday commands; the optional combat shortcuts are on /help combat. Both start by saying the
player can just type what they do."""

import re

from rich.text import Text

from quill import commands
from quill.character import premade
from quill.dice import Dice
from quill.state import GameState


def shown(line):
    return "\n".join(Text.from_markup(e.text).plain for e in commands.handle(GameState(premade()), Dice(), line).events)


def test_help_is_the_everyday_commands_and_points_to_the_combat_shortcuts():
    text = shown("/help")
    assert text.startswith("Just type what you do.")
    for cmd in ("/roll", "/end", "/rules", "/spells", "/learn", "/swap", "/inspiration", "/help combat",
                "/newgame", "/load", "/settings", "/apikey"):
        assert cmd in text, cmd
    for cmd in ("/attack", "/cast", "/shove", "/dodge", "/use potion", "/equip", "/rest", "/copy"):
        assert cmd not in text, cmd


def test_help_only_lists_the_spell_commands_this_hero_can_use():
    def plain(cls):
        return Text.from_markup(commands.help_text(premade(cls))).plain

    assert "/copy" in plain("wizard") and "/swap" not in plain("wizard")
    assert not {"/learn", "/swap", "/copy"} & set(plain("fighter").split())
    assert "/swap" in plain("paladin") and "Cleric/ranger" not in plain("paladin")


def test_help_combat_lists_the_shortcuts_with_the_same_note():
    text = shown("/help combat")
    assert text.startswith("Just type what you do.") and "in a fight too" in text and "optional" in text
    for cmd in ("/attack", "/shove", "/grapple", "/move", "/dodge", "/hide", "/use potion", "/throw",
                "/equip", "/features", "/end", "/rest", "/check", "/save"):
        assert cmd in text, cmd
    assert shown("/help shortcuts") == text and shown("/help nonsense") == shown("/help")


def help_combat(cls):
    return Text.from_markup(commands.help_combat(premade(cls))).plain


def test_help_combat_only_shows_the_heros_own_powers():
    fighter = help_combat("fighter")
    assert "/features second wind" in fighter and "/cast" not in fighter  # (no spells)
    for other in ("/rage", "/smite", "/flurry", "/inspire", "wild shape", "/font", "spark", "/land"):
        assert other not in fighter, other
    cleric = help_combat("cleric")
    assert "/cast sacred flame at goblin" in cleric and cleric.count("/features spark goblin") == 1
    assert "/features turn undead" in cleric and "/rage" not in cleric and "lay on hands" not in cleric
    assert "/rage" in help_combat("barbarian") and "/flurry goblin" in help_combat("monk")
    assert "/smite" in help_combat("paladin") and "/inspire mara" in help_combat("bard")
    assert "/font slot 1" in help_combat("sorcerer") and "/land polar" in help_combat("druid")
    assert re.search(r"/rest long +Sleep: HP, spells and powers come back +\(the GM says", fighter)
    assert "/throw flask of oil at goblin" in fighter and "/unequip shield" not in fighter  # (what they carry)
    assert "/unequip shield" in help_combat("paladin") and "/features sacred weapon" in help_combat("paladin")


def test_rules_explains_a_skill_with_the_heros_own_bonus():
    hero = premade()
    state = GameState(hero)
    text = "\n".join(Text.from_markup(e.text).plain for e in commands.handle(state, Dice(), "/rules insight").events)
    assert text.startswith("💡 Insight (WIS skill): Reading people")
    assert f"Yours: {'+' if hero.skill_bonus('insight') >= 0 else ''}{hero.skill_bonus('insight')} (WIS" in text
    assert "/check insight" in text
    assert shown("/rules religion").startswith("💡 Religion (INT skill): Knowing about gods")
    assert shown("/rules sleight").startswith("💡 Sleight of Hand")
    assert shown("/rules attack").startswith("💡 Attack:")  # (not Opportunity Attack; the glossary wins over skills)


def test_rules_explains_an_ability_by_its_name_or_short_form():
    assert shown("/rules wisdom").startswith("💡 Wisdom (WIS): Awareness") and "Yours: " in shown("/rules wisdom")
    assert shown("/rules wis") == shown("/rules wisdom")


def test_help_with_a_rules_topic_explains_it():
    assert shown("/help insight") == shown("/rules insight")
    assert shown("/help advantage") == shown("/rules advantage")
    assert "Skills:" in shown("/rules") and "sleight of hand" in shown("/rules") and "wisdom" in shown("/rules")


def test_a_roll_nobody_asked_for_says_it_doesnt_change_the_story():
    s = GameState(premade("paladin"), location="Chapel")
    o = commands.handle(s, Dice(), "/check religion")
    assert not o.narrate and "doesn't change the story" in o.events[-1].text
    assert "doesn't change the story" not in commands.handle(s, Dice(), "/check").events[-1].text  # (an error)


def test_the_companion_examples_name_your_own_companion_or_none():
    """/help's /control line and the companion commands' examples never name someone the player hasn't met."""
    from tests.test_companions import with_bram

    def plain(state, cmd):
        return "\n".join(Text.from_markup(e.text).plain for e in commands.handle(state, Dice(), cmd).events)

    alone = GameState(premade("fighter"))
    for cmd in ("/help", "/help combat", "/control", "/ready"):
        assert "bram" not in plain(alone, cmd).lower(), cmd
    assert "/control <name>" in plain(alone, "/help") and "/order <name> hold" in plain(alone, "/help combat")
    s, _ = with_bram()
    assert "/control bram " in plain(s, "/help") and "…bram off undoes it" in plain(s, "/help")
    assert "/order bram hold" in plain(s, "/help combat") and "/order bram hold" in plain(s, "/order")
    assert "/control bram:" in plain(s, "/control") and "/order bram hold" in plain(s, "/party")
    assert "bram" not in commands.rules.GLOSSARY["companions"].lower()

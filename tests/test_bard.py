"""The Bard (SRD 5.2.1): Bardic Inspiration, Spellcasting, Expertise, Jack of All Trades, Font of Inspiration and
Countercharm, with the College of Lore (Bonus Proficiencies, Cutting Words, Magical Discoveries)."""

from rich.text import Text

from quill import actions, combat, commands, gm_tools
from quill.character import build_character, premade
from quill.state import GameState
from tests.test_tactics import Recording


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def wren(level=3):
    ch = premade("bard") if level == 3 else build_character(
        "Wren", "elf", "bard", {"STR": 8, "DEX": 14, "CON": 13, "INT": 10, "WIS": 12, "CHA": 15},
        level=level, lineage="high elf", background="acolyte", background_bonus={"CHA": 2, "WIS": 1},
        species_skill="perception")
    return GameState(ch, location="Millbrook")


def fight(s, *faces, kind="bandit", **more):
    d = Recording(20, 1, *faces)  # (initiative: the hero first)
    combat.start_combat(s, d, [{"kind": kind, **more}])
    assert s.encounter.is_player_turn
    return d


def answer(monkeypatch, pick):
    asked = []

    def ask(title, body, options):
        asked.append((title, options))
        return pick(options) if callable(pick) else pick
    monkeypatch.setattr(actions, "ask_choice", ask)
    return asked


def test_wren_is_ready_to_play():
    ch = premade("bard")
    assert (ch.name, ch.pronouns, ch.species, ch.subclass) == ("Wren Larkspur", "they/them", "elf", "lore")
    assert (ch.hp, ch.ac, ch.spell_dc) == (21, 13, 13)
    assert ch.uses_left("bardic inspiration") == 3 and ch.inspiration_die == 6 and ch.slots_max[:2] == [4, 2]
    assert ch.expertise == ["performance", "persuasion"] and len(ch.skill_profs) == 9  # (3 from Lore)
    assert {"vicious mockery", "dissonant whispers", "hideous laughter"} <= set(ch.spells)
    assert ch.find_item("dagger").qty == 2 and ch.find_item("lute")
    assert "High Elf Bard 3 (College of Lore)" in ch.gm_sheet()


def test_jack_of_all_trades_adds_half_proficiency_to_unskilled_checks():
    ch = premade("bard")
    assert ("jack of all trades", 1) in ch.skill_parts("athletics")
    assert all(n != "jack of all trades" for n, _ in ch.skill_parts("arcana"))  # (proficient)
    assert ("expertise", 4) in ch.skill_parts("persuasion")


def test_bardic_inspiration_helps_a_companion_hit():
    s = wren()
    d = Recording()
    combat.companion_join(s, d, "Mara", "tough")
    events = commands.handle(s, d, "/inspire mara").events
    assert "Bardic Inspiration!" in plain(events) and s.companions[0].inspired == 6
    assert s.character.uses_left("bardic inspiration") == 2
    assert "already has" in plain(combat.bardic_inspiration(s, d, "mara"))
    d = fight(s, 4, 6)  # (Mara's initiative; then her attack misses by a little, and the d6 rolls 6)
    mara = next(a for a in s.encounter.allies())
    events = combat._ally_attack(s, d, mara, s.encounter.find("bandit"), mara.attacks[0], 0)
    assert "Bardic Inspiration" in plain(events) and s.companions[0].inspired == 0


def test_bardic_inspiration_is_for_someone_else_and_comes_back_on_rests():
    s = wren()
    assert "someone else" in plain(combat.bardic_inspiration(s, Recording(), "me"))
    commands.handle(s, Recording(), "/features bardic inspiration the gate guard")
    ch = s.character
    assert ch.uses_left("bardic inspiration") == 2
    actions.short_rest(s, Recording(), 0)
    assert ch.uses_left("bardic inspiration") == 2  # (a short rest only from level 5)
    actions.long_rest(s)
    assert ch.uses_left("bardic inspiration") == 3
    s = wren(level=5)
    s.character.used["bardic inspiration"] = 4  # (CHA 19 by level 5: four uses)
    actions.short_rest(s, Recording(), 0)
    assert s.character.uses_left("bardic inspiration") == 4 and s.character.inspiration_die == 8


def test_font_of_inspiration_turns_a_slot_into_inspiration():
    s = wren(level=5)
    ch = s.character
    ch.used["bardic inspiration"] = 4
    events = combat.bardic_inspiration(s, Recording(), "the guard")
    assert "Font of Inspiration" in plain(events) and ch.slots_left(1) == 3
    s = wren()
    s.character.used["bardic inspiration"] = 3
    assert "No Bardic Inspiration left" in plain(combat.bardic_inspiration(s, Recording(), "the guard"))


def test_cutting_words_can_turn_a_hit_into_a_miss(monkeypatch):
    s = wren()
    d = fight(s, 14, 6, kind="bandit")  # the bandit's attack: 14 + 3 = 17 vs AC 13; the d6 rolls 6
    s.encounter.find("bandit").range = "close"
    asked = answer(monkeypatch, 0)
    bandit = s.encounter.find("bandit")
    hp = s.character.hp
    events = combat._monster_attack(s, d, bandit, bandit.attacks[0])
    assert asked[0][0] == "🗯 Cutting Words" and "a miss!" in plain(events) and s.character.hp == hp
    assert s.encounter.reaction_used and s.character.uses_left("bardic inspiration") == 2


def test_cutting_words_can_cut_the_damage_and_isnt_used_unasked(monkeypatch):
    s = wren()
    d = fight(s, 19, 5, 6, kind="bandit")  # a big hit (it can't be made to miss); the d6 rolls 5; damage 1d6: 6
    bandit = s.encounter.find("bandit")
    bandit.range = "close"
    answer(monkeypatch, 0)
    hp = s.character.hp
    events = combat._monster_attack(s, d, bandit, bandit.attacks[0])
    assert "Cutting Words" in plain(events) and hp - s.character.hp == 6 + 1 - 5
    monkeypatch.setattr(actions, "ask_choice", None)
    s = wren()
    d = fight(s, 14, 4, kind="bandit")
    bandit = s.encounter.find("bandit")
    events = combat._monster_attack(s, d, bandit, bandit.attacks[0])  # (no popup: the GM, tests)
    assert "Cutting Words" not in plain(events) and s.character.uses_left("bardic inspiration") == 3


def test_vicious_mockery_and_dissonant_whispers():
    s = wren()
    d = fight(s, 2, 3)  # the bandit fails the WIS save; 1d6 psychic
    events = combat.cast_spell(s, d, "vicious mockery", ["bandit"])
    bandit = s.encounter.find("bandit")
    assert "Disadvantage on its next attack" in plain(events) and "sapped" in bandit.flags
    s = wren()
    d = fight(s, 2, 3, 3, 3, kind="bugbear warrior")
    s.encounter.find("bugbear").range = "close"
    events = combat.cast_spell(s, d, "dissonant whispers", ["bugbear"])
    assert "flees from you" in plain(events) and s.encounter.find("bugbear").range == "far"


def test_hideous_laughter_knocks_down_and_holds():
    s = wren()
    d = fight(s, 2)
    events = combat.cast_spell(s, d, "hideous laughter", ["bandit"])
    bandit = s.encounter.find("bandit")
    assert {"prone", "incapacitated"} <= set(bandit.conditions) and "prone and incapacitated" in plain(events)
    assert s.character.concentration == "hideous laughter"


def test_a_grappler_who_cant_act_lets_go():
    s = wren()
    d = fight(s, 2, kind="bugbear warrior")
    bugbear = s.encounter.find("bugbear")
    s.character.grappled_by = {"id": bugbear.id, "dc": 12, "name": bugbear.name}
    s.character.conditions.append("grappled")
    events = combat.cast_spell(s, d, "hideous laughter", ["bugbear"])
    assert "free of Bugbear Warrior" in plain(events) and not s.character.grappled_by
    assert "grappled" not in s.character.conditions


def test_countercharm_rerolls_a_failed_save_at_level_7(monkeypatch):
    s = wren(level=7)
    answer(monkeypatch, 0)
    d = Recording(2, 2, 18)
    events, ok = actions.saving_throw(s, d, "WIS", 13, vs_condition="frightened")
    assert "Countercharm!" in plain(events) and ok and d.calls[-1][1] == 1


def test_levelling_brings_expertise_lore_skills_and_discoveries():
    s = wren(level=1)
    ch = s.character
    assert ch.expertise == [] and len(ch.skill_profs) == 6
    ch.xp = 300
    events = actions.level_up(s)
    assert ch.expertise == ["performance", "persuasion"] and "Expertise: Performance" in plain(events)
    ch.xp = 900
    events = actions.level_up(s)
    assert ch.subclass == "lore" and len(ch.skill_profs) == 9 and "Bonus Proficiencies" in plain(events)
    assert {"shield", "guiding bolt"} <= set(wren(level=6).character.spells)


def test_the_hints_and_the_gm_offer_inspiration():
    s = wren()
    d = Recording()
    combat.companion_join(s, d, "Mara", "tough")
    d = fight(s)
    hints = dict(combat.turn_options(s))
    assert any(h.startswith("/inspire mara") for h in hints["Bonus action"])
    gm, _ = gm_tools.dispatch(s, d, "player_action", {"action": "bardic_inspiration", "target": "Mara"})
    assert not gm.startswith("error") and s.companions[0].inspired == 6


def test_build_your_own_bard():
    from quill.creation import build_your_own
    from tests.test_creation import script
    ask, ask_name, _ = script("More", "Bard", "Dwarf", "Acolyte", "Level 3", "Use the recommended",
                              "+2 CHA (15→17), +1 WIS", "Performance", "Persuasion", "Stealth",
                              "Performance", "Stealth", "50 GP", "He/him", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.cls == "bard" and ch.subclass == "lore" and set(ch.expertise) == {"performance", "stealth"}
    assert len(ch.skill_profs) == 8  # (3 + 2 from the background + 3 from Lore)

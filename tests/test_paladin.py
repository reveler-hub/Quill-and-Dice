"""The Paladin (SRD 5.2.1): Lay on Hands, Spellcasting, Fighting Style, Paladin's Smite (Divine Smite), Channel
Divinity (Divine Sense), Extra Attack, Aura of Protection and Radiant Strikes, with the Oath of Devotion (Sacred
Weapon, Oath spells, Aura of Devotion)."""

from rich.text import Text

from quill import actions, combat, commands, gm_tools
from quill.character import build_character, premade
from quill.state import GameState
from tests.test_tactics import Recording


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def corwin(level=3):
    ch = premade("paladin") if level == 3 else build_character(
        "Corwin", "human", "paladin", {"STR": 15, "DEX": 10, "CON": 13, "INT": 8, "WIS": 12, "CHA": 14},
        level=level, background="acolyte", background_bonus={"CHA": 2, "WIS": 1}, species_skill="perception")
    return GameState(ch, location="Millbrook")


def fight(s, *faces, kind="bugbear warrior", **more):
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


def test_corwin_is_ready_to_play():
    ch = premade("paladin")
    assert (ch.name, ch.pronouns, ch.species, ch.subclass) == ("Corwin Ashford", "he/him", "human", "devotion")
    assert (ch.hp, ch.ac) == (25, 19)  # chain mail 16, shield 2, Defense 1
    assert ch.uses_left("lay on hands") == 15 and ch.uses_left("channel divinity") == 2
    assert ch.uses_left("divine smite (free)") == 1 and ch.slots_max[:2] == [3, 0]
    assert {"divine smite", "protection from evil and good", "shield of faith"} <= set(ch.spells)
    assert "defense" in ch.feats and ch.weapon == "longsword" and ch.find_item("javelin").qty == 6
    assert "Human Paladin 3 (Oath of Devotion)" in ch.gm_sheet()


def test_the_app_asks_to_smite_after_a_melee_hit(monkeypatch):
    s = corwin()
    d = fight(s, 15, 5)  # a hit, the longsword's d8 (one-handed: a shield)
    asked = answer(monkeypatch, 0)  # the first choice: the free smite
    events = combat.player_attack(s, d, "bugbear", "longsword")
    assert asked and asked[0][0] == "✨ Divine Smite" and "free" in asked[0][1][0]
    assert "Divine Smite!" in plain(events) and ("2d8", 0) in d.calls
    ch = s.character
    assert ch.uses_left("divine smite (free)") == 0 and ch.slots_left(1) == 3 and s.encounter.bonus_used
    asked.clear()
    s.encounter.attacks_left = 1
    combat.player_attack(s, d, "bugbear", "longsword")  # (no bonus action left: not asked again)
    assert not asked


def test_a_slot_smite_and_no_smite_without_asking():
    s = corwin()
    d = fight(s, 15, 5)
    events = combat.player_attack(s, d, "bugbear", "longsword")  # no popup (the GM, tests): no smite
    assert "Divine Smite" not in plain(events) and s.character.slots_left(1) == 3
    s = corwin()
    s.character.used["divine smite (free)"] = 1
    d = fight(s, 15, 5)
    assert "level 1 slot" in plain(commands.handle(s, d, "/smite").events)
    events = combat.player_attack(s, d, "bugbear", "longsword")
    assert "Divine Smite!" in plain(events) and s.character.slots_left(1) == 2 and s.encounter.slot_spell_cast


def test_smiting_undead_adds_a_die_and_a_thrown_javelin_cant_smite():
    s = corwin()
    d = fight(s, 15, 5, kind="zombie")
    combat.arm_smite(s)
    events = combat.player_attack(s, d, "zombie", "longsword")
    assert "Divine Smite!" in plain(events) and ("3d8", 0) in d.calls
    s = corwin()
    d = fight(s, 15, 3, kind="bandit", range="far")
    combat.arm_smite(s)
    events = combat.player_attack(s, d, "bandit", "javelin")
    assert "Divine Smite" not in plain(events) and s.character.uses_left("divine smite (free)") == 1


def test_casting_divine_smite_says_it_comes_on_the_next_hit():
    s = corwin()
    d = fight(s)
    events = commands.handle(s, d, "/cast divine smite").events
    assert "next melee hit" in plain(events) and s.encounter.smite == -1
    s.encounter.bonus_used = True
    s.encounter.smite = 0
    assert "bonus action" in plain(combat.arm_smite(s))


def test_lay_on_hands_heals_from_a_pool_and_can_end_poison():
    s = corwin()
    ch = s.character
    ch.hp = 10
    events = commands.handle(s, Recording(), "/features lay on hands 6").events
    assert ch.hp == 16 and ch.uses_left("lay on hands") == 9 and "6 from the pool" in plain(events)
    commands.handle(s, Recording(), "/features lay on hands")
    assert ch.hp == 25 and ch.uses_left("lay on hands") == 0
    assert "pool is empty" in plain(commands.handle(s, Recording(), "/features lay on hands").events)
    actions.long_rest(s)
    ch.conditions.append("poisoned")
    commands.handle(s, Recording(), "/features lay on hands poison")
    assert "poisoned" not in ch.conditions and ch.uses_left("lay on hands") == 10
    assert "full HP" in plain(combat.lay_on_hands(s, Recording()))


def test_lay_on_hands_is_a_bonus_action_and_can_heal_a_companion():
    s = corwin()
    d = Recording()
    combat.companion_join(s, d, "Mara", "tough")
    s.companions[0].hp = 3
    combat.lay_on_hands(s, d, "mara", 4)
    assert s.companions[0].hp == 7 and s.character.uses_left("lay on hands") == 11
    s.character.hp = 10
    d = fight(s)
    combat.lay_on_hands(s, d, None, 2)
    assert "already used your bonus action" in plain(combat.lay_on_hands(s, d, None, 2))


def test_sacred_weapon_adds_charisma_to_hit_and_lasts_ten_minutes(tmp_path):
    s = corwin()
    d = fight(s, 10, 5)
    events = commands.handle(s, d, "/features sacred weapon").events
    assert "Sacred Weapon!" in plain(events) and s.character.uses_left("channel divinity") == 1
    events = combat.player_attack(s, d, "bugbear", "longsword")
    assert "Sacred Weapon +3" in plain(events)  # (CHA 16)
    back = GameState.load(s.save(tmp_path / "corwin.json"))
    assert "sacred weapon" in back.character.effects
    combat.end_combat(s)
    s.advance(11)
    actions.expire_spells(s)
    assert "sacred weapon" not in s.character.effects


def test_divine_sense_tells_the_gm_and_uses_channel_divinity():
    s = corwin()
    events = combat.paladin_channel(s, "divine sense")
    assert "Divine Sense" in plain(events) and "undead within 60 feet" in events[0].gm
    assert s.character.uses_left("channel divinity") == 1


def test_auras_at_levels_6_7_and_10():
    s = corwin(level=6)
    ch = s.character
    assert ("Aura of Protection", 3) in ch.save_parts("DEX")
    ch.hp = 0
    assert all(name != "Aura of Protection" for name, _ in ch.save_parts("DEX"))  # (only while conscious)
    s = corwin(level=7)
    assert "Aura of Devotion" in plain(actions.set_condition(s, "charmed", True))
    assert "charmed" not in s.character.conditions
    actions.set_condition(s, "frightened", True)
    assert "frightened" in s.character.conditions
    s = corwin(level=10)
    actions.set_condition(s, "frightened", True)
    assert "frightened" not in s.character.conditions


def test_heroism_gives_temp_hp_each_turn_and_protection_from_undead():
    s = corwin()
    d = fight(s, 2, 2, 2, 2, kind="zombie")  # (the zombie misses)
    combat.cast_spell(s, d, "protection from evil and good")
    assert s.character.concentration == "protection from evil and good"
    zombie = s.encounter.find("zombie")
    zombie.range = "close"
    d.calls.clear()
    combat._monster_attack(s, d, zombie, zombie.attacks[0])
    assert d.calls[0][1] == -1  # (Disadvantage)
    s = corwin()
    d = fight(s)
    combat.cast_spell(s, d, "heroism")
    combat._begin_player_turn(s)
    assert s.character.temp_hp == 3
    actions.set_condition(s, "frightened", True)
    assert "frightened" not in s.character.conditions


def test_radiant_strikes_at_level_11():
    s = corwin(level=11)
    d = fight(s, 15, 5, kind="bandit")
    events = combat.player_attack(s, d, "bandit", "longsword")
    assert "radiant strikes" in plain(events)


def test_levelling_brings_smite_then_the_oath():
    s = corwin(level=1)
    ch = s.character
    assert "divine smite (free)" not in [n for n, *_ in ch.resources()] and "defense" not in ch.feats
    ch.xp = 300
    actions.level_up(s)
    assert "divine smite" in ch.spells and "defense" in ch.feats and ch.uses_left("divine smite (free)") == 1
    ch.xp = 900
    events = actions.level_up(s)
    assert ch.subclass == "devotion" and "protection from evil and good" in ch.spells
    assert "always prepared" in plain(events)
    actions.long_rest(s)
    assert ch.spell_swaps == 1


def test_the_gm_can_smite_and_lay_on_hands():
    s = corwin()
    d = fight(s, 15, 5)
    gm, _ = gm_tools.dispatch(s, d, "player_action", {"action": "divine_smite"})
    assert not gm.startswith("error") and s.encounter.smite
    s.character.hp = 20
    s.encounter.bonus_used = False
    s.encounter.smite = 0
    gm, _ = gm_tools.dispatch(s, d, "player_action", {"action": "lay_on_hands", "amount": 3})
    assert not gm.startswith("error") and s.character.hp == 23


def test_the_hints_offer_lay_on_hands_and_sacred_weapon():
    s = corwin()
    fight(s)
    s.encounter.find("bugbear").range = "close"
    s.character.hp = 10
    hints = dict(combat.turn_options(s))
    assert any("sacred weapon" in h for h in hints["Before attacking"])
    assert "/features lay on hands" in hints["Bonus action"]


def test_build_your_own_paladin():
    from quill.creation import build_your_own
    from tests.test_creation import script
    ask, ask_name, _ = script("More", "Paladin", "Dwarf", "Soldier", "Level 3", "Use the recommended",
                              "+2 STR (15→17), +1 CON", "Persuasion", "Religion", "50 GP", "She/her", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.cls == "paladin" and ch.subclass == "devotion" and "divine smite" in ch.spells
    assert ch.armor == "chain mail" and ch.shield and ch.ac == 19


def test_lay_on_hands_heals_anyone_in_the_story_from_the_pool():
    s = corwin()
    ch = s.character
    o = commands.handle(s, Recording(), "/features lay on hands the shepherd 5")
    assert ch.uses_left("lay on hands") == 10
    assert "The shepherd: healed by 5 HP" in plain(o.events) and "tell how it helps" in " ".join(e.gm for e in o.events)
    commands.handle(s, Recording(), "/features lay on hands Father Aldous")  # (no amount: 5)
    assert ch.uses_left("lay on hands") == 5
    gm_tools.dispatch(s, Recording(), "player_action", {"action": "lay_on_hands", "target": "Aldous", "amount": 9})
    assert ch.uses_left("lay on hands") == 0  # (only what's left in the pool)


def test_searing_smite_said_beforehand_lands_with_the_next_melee_hit_and_keeps_burning():
    s = corwin()
    ch = s.character
    ch.spells.append("searing smite")
    d = fight(s, 18, *[3] * 12)  # a hit, then threes for every die
    events = commands.handle(s, d, "/cast searing smite").events
    assert "next melee hit" in plain(events) and sum(ch.slots_used) == 0  # (nothing spent until it lands)
    bugbear = s.encounter.find("bugbear")
    events = combat.player_attack(s, d, "bugbear")
    assert "Searing Smite!" in plain(events) and "searing smite" in plain(events)
    assert bugbear.flags.get("seared") == ["until", 1] and sum(ch.slots_used) == 1 and s.encounter.bonus_used
    d.rng.faces += [3, 1] + [10] * 20  # it burns for 3, then fails its CON save
    events = combat.monster_turn(s, d, bugbear)
    assert "burns (Searing Smite)" in plain(events) and "seared" in bugbear.flags


def test_divine_favor_adds_radiant_damage_to_weapon_hits():
    s = corwin()
    ch = s.character
    ch.spells.append("divine favor")
    d = fight(s, *[3] * 12)
    commands.handle(s, d, "/cast divine favor")
    assert "divine favor" in ch.effects and s.encounter.bonus_used
    d.rng.faces[:0] = [18]
    assert "divine favor" in plain(combat.player_attack(s, d, "bugbear"))


def test_subclass_spells_from_the_srd_are_always_prepared():
    from quill.state import GameState as GS
    assert {"alter self", "dragon's breath"} <= set(premade("sorcerer").spells)
    assert "suggestion" in premade("warlock").spells
    old = premade("warlock").to_dict()  # a save from before the spell was added
    old["spells"] = [x for x in old["spells"] if x != "suggestion"]
    assert "suggestion" in GS.from_dict({**GS(premade("warlock"), location="x").to_dict(),
                                         "character": old}).character.spells


def test_dragons_breath_exhales_a_cone_while_you_concentrate():
    from tests.test_sorcerer import fight as sfight
    from tests.test_sorcerer import sorva
    s = sorva()
    d = sfight(s, *[4] * 20, range="close")
    combat.cast_spell(s, d, "dragon's breath")
    assert s.character.concentration == "dragon's breath"
    events = commands.handle(s, d, "/features breath").events
    assert "Dragon's Breath" in plain(events) and "15-foot cone" in plain(events) and s.encounter.action_used

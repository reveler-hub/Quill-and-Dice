"""The Monk (SRD 5.2.1): Martial Arts, Unarmored Defense, Monk's Focus (Flurry of Blows, Patient Defense, Step of
the Wind), Unarmored Movement, Uncanny Metabolism, Deflect Attacks, Extra Attack, Stunning Strike and Empowered
Strikes, with the Warrior of the Open Hand (Open Hand Technique, Wholeness of Body)."""

from rich.text import Text

from quill import actions, combat, commands, gm_tools
from quill.character import build_character, premade
from quill.state import GameState
from tests.test_tactics import Recording


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def kestra(level=3):
    ch = premade("monk") if level == 3 else build_character(
        "Kestra", "human", "monk", {"STR": 10, "DEX": 15, "CON": 13, "INT": 8, "WIS": 14, "CHA": 12},
        level=level, background="criminal", background_bonus={"DEX": 2, "CON": 1}, species_skill="perception")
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


def test_kestra_is_ready_to_play():
    ch = premade("monk")
    assert (ch.name, ch.pronouns, ch.species, ch.subclass) == ("Kestra Vane", "she/her", "human", "open hand")
    assert (ch.hp, ch.ac, ch.speed) == (24, 15, 40)  # AC 10 + DEX 3 + WIS 2; Unarmored Movement +10
    assert ch.uses_left("focus points") == 3 and ch.ma_die == 6 and ch.weapon == "spear"
    assert ch.find_item("dagger").qty == 5 and ch.proficient_with("shortsword") and not ch.proficient_with("longsword")
    assert ch.find_item("spear")
    assert "Human Monk 3 (Warrior of the Open Hand)" in ch.gm_sheet()


def test_every_class_carries_its_starting_weapon():
    from quill.data import classes as C
    for cls, data in C.CLASSES.items():
        assert data["kit"]["weapon"] in [name for name, _ in data["kit"]["items"]], cls


def test_armor_or_a_shield_turns_martial_arts_off():
    ch = premade("monk")
    ch.shield = True
    assert not ch.martial_arts and ch.speed == 30 and ch.ac == 10 + 3  # (no Unarmored Defense; an untrained shield)
    ch.shield, ch.armor = False, "leather"
    assert not ch.martial_arts and ch.ac == 11 + 3


def test_unarmed_strikes_use_dex_and_the_martial_arts_die():
    s = kestra()
    d = fight(s, 15, 4)
    events = commands.handle(s, d, "/punch bandit").events
    assert ("1d20+5", 0) in d.calls and ("1d6+3", 0) in d.calls and "Unarmed Strike" in plain(events)
    s = kestra()
    d = fight(s, 15, 3)
    combat.player_attack(s, d, "bandit", "dagger")  # (a d4 dagger: the d6 is bigger)
    assert ("1d6+3", 0) in d.calls


def test_a_bonus_unarmed_strike_and_flurry_of_blows():
    s = kestra()
    d = fight(s, 15, 2, 15, 2, 15, 2, kind="bugbear warrior")
    combat.player_attack(s, d, "bugbear", unarmed="damage")
    events = commands.handle(s, d, "/features martial arts bugbear").events
    assert "Unarmed Strike" in plain(events) and s.encounter.bonus_used
    assert s.character.uses_left("focus points") == 3  # (free)
    s = kestra()
    d = fight(s, 15, 2, 15, 2, 15, 2, kind="bugbear warrior")
    events = commands.handle(s, d, "/flurry bugbear").events
    assert "Flurry of Blows!" in plain(events) and plain(events).count("Unarmed Strike (flurry)") == 2
    assert s.character.uses_left("focus points") == 2 and s.encounter.bonus_used and not s.encounter.action_used


def test_open_hand_technique_topples_on_a_flurry_hit(monkeypatch):
    s = kestra()
    d = fight(s, 15, 2, 2, 15, 2, kind="bugbear warrior")  # a hit, damage, its DEX save fails; another hit...
    asked = answer(monkeypatch, 0)
    events = combat.martial_strikes(s, d, "bugbear", flurry=True)
    assert asked[0][0] == "✋ Open Hand Technique" and "knocked Prone" in plain(events)
    assert any("Open Hand Technique (Topple" in (e.gm or "") for e in events)  # (the GM hears which technique)


def test_patient_defense_and_step_of_the_wind():
    s = kestra()
    d = fight(s)
    events = commands.handle(s, d, "/disengage").events
    assert "Patient Defense" in plain(events) and s.encounter.bonus_used and not s.encounter.action_used
    s = kestra()
    d = fight(s)
    events = commands.handle(s, d, "/features patient defense").events
    assert s.encounter.dodging and s.encounter.disengaged and s.character.uses_left("focus points") == 2
    s = kestra()
    d = fight(s)
    commands.handle(s, d, "/features step of the wind")
    assert s.encounter.moves_left == 2 and s.encounter.disengaged


def test_deflect_attacks_cuts_weapon_damage_and_can_send_it_back(monkeypatch):
    s = kestra()
    d = fight(s, 15, 6, 1, kind="bandit")  # the bandit hits for 1d6+1 = 7; the d10 rolls 1: 1 + 3 + 3 = 7 less
    bandit = s.encounter.find("bandit")
    answer(monkeypatch, 0)
    d.rng.faces += [2, 6, 6]  # (its DEX save fails; the 2d6 comes back at it)
    hp = s.character.hp
    events = combat._monster_attack(s, d, bandit, bandit.attacks[0])
    assert "Deflect Attacks" in plain(events) and s.character.hp == hp and s.encounter.reaction_used
    assert "You send it back" in plain(events) and s.character.uses_left("focus points") == 2
    assert any("spends a Focus Point to send" in (e.gm or "") for e in events)


def test_stunning_strike_at_level_5(monkeypatch):
    s = kestra(level=5)
    d = fight(s, 15, 4, 2, kind="bugbear warrior")  # a hit, damage, its CON save fails
    answer(monkeypatch, 0)
    events = combat.player_attack(s, d, "bugbear", unarmed="damage")
    bugbear = s.encounter.find("bugbear")
    assert "Stunning Strike!" in plain(events) and "stunned" in bugbear.conditions
    assert s.character.uses_left("focus points") == 4
    monkeypatch.setattr(actions, "ask_choice", None)
    s = kestra(level=5)
    d = fight(s, 15, 4, kind="bugbear warrior")
    events = combat.player_attack(s, d, "bugbear", unarmed="damage")  # (no popup: no stun)
    assert "Stunning Strike" not in plain(events)


def test_the_gm_can_arm_a_stunning_strike():
    s = kestra(level=5)
    d = fight(s, 15, 4, 2, kind="bugbear warrior")
    gm, _ = gm_tools.dispatch(s, d, "player_action", {"action": "stunning_strike"})
    assert not gm.startswith("error")
    events = combat.player_attack(s, d, "bugbear", unarmed="damage")
    assert "stunned" in s.encounter.find("bugbear").conditions and "Stunning Strike!" in plain(events)


def test_uncanny_metabolism_on_initiative():
    s = kestra()
    ch = s.character
    ch.used["focus points"] = 3
    ch.hp = 10
    events = combat.start_combat(s, Recording(20, 4, 1), [{"kind": "bandit"}])  # (the d6 before its initiative)
    assert "Uncanny Metabolism" in plain(events) and ch.uses_left("focus points") == 3 and ch.hp == 10 + 4 + 3
    assert ch.uses_left("uncanny metabolism") == 0


def test_wholeness_of_body_and_empowered_strikes_at_level_6():
    s = kestra(level=6)
    ch = s.character
    assert ch.uses_left("wholeness of body") == 2 and ch.speed == 45
    ch.hp = 10
    commands.handle(s, Recording(5), "/features wholeness of body")
    assert ch.hp == 10 + 5 + 2
    ch.used["uncanny metabolism"] = 1
    d = fight(s, 15, 4, kind="skeleton")  # (skeletons are vulnerable to bludgeoning: it stays bludgeoning)
    skeleton = s.encounter.find("skeleton")
    events = combat.player_attack(s, d, "skeleton", unarmed="damage")
    assert "bludgeoning" in plain(events)
    skeleton.vulnerable, skeleton.resist = [], ["bludgeoning"]
    assert combat._best_type(skeleton, ["bludgeoning", "force"], "bludgeoning") == "force"


def test_level_5_hits_twice_with_a_bigger_die():
    ch = kestra(level=5).character
    assert ch.attacks_per_action == 2 and ch.ma_die == 8


def test_the_hints_offer_flurry_and_the_free_moves():
    s = kestra()
    fight(s)
    s.encounter.find("bandit").range = "close"
    hints = dict(combat.turn_options(s))
    assert any(h.startswith("/flurry bandit") for h in hints["Bonus action"])
    assert "/disengage" in hints["Bonus action"] and "/disengage" not in hints["Action"]


def test_build_your_own_monk():
    from quill.creation import build_your_own
    from tests.test_creation import script
    ask, ask_name, _ = script("More", "Monk", "Dwarf", "Soldier", "Level 1", "Use the recommended",
                              "+2 DEX (15→17), +1 CON", "Acrobatics", "Stealth", "50 GP", "They/them", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.cls == "monk" and ch.armor is None and ch.ac == 10 + ch.mod("DEX") + ch.mod("WIS")


def test_uncanny_metabolism_at_full_hp_only_brings_focus_back():
    s = kestra()
    s.character.used["focus points"] = 2
    events = combat._uncanny_metabolism(s, Recording())
    assert "already at full HP" in plain(events) and "regain" not in plain(events)
    assert s.character.uses_left("focus points") == 3

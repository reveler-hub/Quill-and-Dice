"""/abilities (the six abilities, what each is for, and how a score becomes the bonus) and /quests (a short diary
of each quest, written by the GM as things happen); the side panel's headings are the commands that show more."""

from rich.text import Text

from quill import combat, commands, gm, gm_tools
from quill import state as st
from quill.character import premade
from quill.state import GameState, Quest
from tests.test_tactics import Recording


def plain(events):
    return " ".join(Text.from_markup(e.text).plain for e in events if e.text)


def malric():
    return GameState(premade("warlock"), location="Millbrook")


def test_abilities_shows_each_score_its_bonus_its_skills_and_explains_them():
    s = malric()
    text = plain(commands.handle(s, Recording(), "/abilities").events)
    assert "STR  -1  score  8   Save -1" in text and "CHA  +3  score 17   Save +5 •" in text
    assert "Skills: Acrobatics, Sleight of Hand, Stealth." in text and "your spellcasting ability" in text
    assert "10 or 11 gives +0" in text and "Charisma score of 17 gives +3" in text
    assert "saving throw" in text and "proficiency bonus (+2)" in text
    assert plain(commands.handle(s, Recording(), "/stats").events) == text


def test_skills_no_longer_lists_the_ability_and_points_to_abilities():
    text = plain(commands.handle(malric(), Recording(), "/skills").events)
    assert "Acrobatics       +2" in text and " DEX" not in text and " WIS " not in text
    assert "/abilities shows which ability each skill uses" in text


def test_quests_is_a_diary_the_gm_writes_dated_by_the_game():
    s = malric()
    assert "No quests yet" in plain(commands.handle(s, Recording(), "/quests").events)
    gm_tools.dispatch(s, Recording(), "update_quest", {"title": "The Silent Bells", "note": "The bells\nstopped."})
    s.day = 3
    gm_tools.dispatch(s, Recording(), "update_quest", {"title": "the silent bells", "note": "Found [red]chalk[/red]."})
    s.quests.append(Quest("Old Debts", status="completed", notes=["Paid Brannoc back."]))  # (an older save: no day)
    s.quests.insert(0, Quest("Lost Cat", status="failed"))
    text = plain(commands.handle(s, Recording(), "/quest").events)
    assert "Day 1  The bells stopped." in text and "Day 3  Found (red)chalk(/red)." in text
    assert "Paid Brannoc back." in text and "Nothing written yet." in text
    assert text.index("Silent Bells") < text.index("Lost Cat")  # (the ones still going first)
    assert "(completed)" in text and "(failed)" in text


def test_the_diary_keeps_short_notes_and_the_latest_ones():
    s = malric()
    for i in range(st.QUEST_NOTES + 5):
        gm_tools.dispatch(s, Recording(), "update_quest", {"title": "Bells", "note": f"Note {i} " + "x" * 300})
    notes = s.quests[0].notes
    assert len(notes) == st.QUEST_NOTES and notes[-1].startswith(f"Day 1: Note {st.QUEST_NOTES + 4}")
    assert all(len(n) <= len("Day 1: ") + st.QUEST_NOTE_MAX for n in notes)


def test_the_gm_is_told_to_keep_the_diary():
    assert "quest diary" in gm.SYSTEM_PROMPT
    tool = next(t for t in gm_tools.TOOLS if t["name"] == "update_quest")
    assert "/quests" in tool["description"]


def test_both_can_be_looked_at_while_a_roll_is_waiting():
    assert {"abilities", "quests"} <= commands.WHILE_ROLLING


def test_each_feat_says_where_it_came_from():
    paladin = premade("paladin")  # a human acolyte
    assert [paladin.feat_source(f) for f in paladin.feats] == ["acolyte", "human", "paladin"]
    assert premade("fighter").feat_source("savage attacker") == "soldier"


def test_features_explains_each_power_with_its_uses():
    s = malric()
    text = plain(commands.handle(s, Recording(), "/features").events)
    assert "Magical Cunning  1/1 left" in text and "get back half your Pact Magic slots" in text
    assert "Fiend Patron (your Warlock subclass)" in text and "Dark One's Blessing" in text
    assert "Fiendish Legacy (Infernal)" in text and "Hellish Rebuke (free)  1/1 left" in text
    assert "Magic Initiate (cleric)  Acolyte feat  1/1 left" in text and "Agonizing Blast" in text
    fighter = plain(commands.handle(GameState(premade("fighter"), location="x"), Recording(), "/features").events)
    assert "Greatsword: Graze" in fighter and "When you miss, the target still takes damage" in fighter
    monk = plain(commands.handle(GameState(premade("monk"), location="x"), Recording(), "/f").events)
    assert "Your die: d6. (/features martial arts and a target)" in monk


def test_every_feature_and_trait_has_a_note():
    from quill.data import classes as C
    from quill.data import features as F
    from quill.data import origins as O
    for cls in C.CLASSES:
        for level in range(1, 21):
            for raw in C.features_at(cls, level):
                assert F.note(cls, raw) or F.note(cls, F.split(raw)[1]), (cls, raw)
    for species, data in O.SPECIES.items():
        for trait in data.get("traits", []):
            assert F.note("", trait), (species, trait)


def test_features_uses_a_power_by_name():
    s = malric()
    s.character.slots_used[1] = 2
    events = commands.handle(s, Recording(), "/features magical cunning").events
    assert "Magical Cunning" in plain(events) and s.character.slots_left(2) == 1


def test_spells_points_to_features():
    text = plain(commands.handle(GameState(premade("cleric"), location="x"), Recording(), "/spells").events)
    assert text.endswith("/features has special character based ones you can also use.")


def test_how_a_fight_ends_goes_in_the_quest_diary():
    s = malric()
    s.quests.append(Quest("The Silent Bells"))
    gm_tools.dispatch(s, Recording(), "meet_person", {"from_player": False, "name": "Rowan", "pronouns": "they/them",
                                                      "already_described": True})
    d = Recording(20, 1)
    gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "bandit", "name": "Rowan", "person": "Rowan"}]})
    s.encounter.find("rowan").status = "dead"
    combat.end_combat(s, "victory")
    assert s.quests[0].notes[-1] == "Day 1: You fought Rowan and killed them."
    combat.start_combat(s, Recording(20, 1, 1, 1), [{"kind": "bandit", "count": 3}])
    s.encounter.find("bandit 1").status = "dead"
    s.encounter.find("bandit 2").status = "fled"
    combat.end_combat(s, "player_fled")
    assert s.quests[0].notes[-1] == "Day 1: You fought 3 bandits and ran away."
    combat.start_combat(s, Recording(20, 1, 1), [{"kind": "bandit"}, {"kind": "wolf"}])
    s.encounter.find("bandit").status = "dead"
    s.encounter.find("wolf").status = "fled"
    combat.end_combat(s, "enemies_fled")
    note = s.quests[0].notes[-1]  # (in turn order)
    assert note.endswith(": you killed 1 and 1 fled.") and "a bandit" in note and "a wolf" in note



def test_when_the_enemies_surrender_the_rest_surrender_in_the_diary_and_count_in_full():
    s = malric()
    s.quests.append(Quest("The Silent Bells"))
    combat.start_combat(s, Recording(20, 1, 1, 1), [{"kind": "bugbear warrior"}, {"kind": "goblin warrior", "count": 2}])
    bugbear = s.encounter.find("bugbear warrior")
    bugbear.hp, bugbear.status = 0, "dead"
    worth = sum(e.xp for e in s.encounter.enemies())
    xp = s.character.xp
    combat.end_combat(s, "enemies_surrendered")
    assert s.quests[0].notes[-1].endswith(": you killed 1 and 2 surrendered.")
    assert s.character.xp - xp == worth  # giving up is worth as much as a single foe's surrender

    combat.start_combat(s, Recording(20, 1, 1), [{"kind": "wolf", "count": 2}])
    s.encounter.enemies()[0].hp -= 1  # (a blow landed: there's been a fight)
    worth, xp = sum(e.xp for e in s.encounter.enemies()), s.character.xp
    combat.end_combat(s, "enemies_fled")
    assert s.quests[0].notes[-1] == "Day 1: You fought 2 wolves, and they fled."
    assert s.character.xp - xp == worth // 2  # driving them off is still worth half


def test_enemies_giving_up_before_any_fight_give_no_fight_xp():
    s = malric()
    for ending in ("enemies_surrendered", "enemies_fled"):
        combat.start_combat(s, Recording(20, 1, 1), [{"kind": "bandit", "count": 2}])
        xp = s.character.xp
        events = combat.end_combat(s, ending)
        assert s.character.xp == xp and any("award_xp" in (e.gm or "") for e in events)
    for _ in range(4):  # (start a fight, "they surrender", again and again: nothing)
        gm_tools.dispatch(s, Recording(20, 1), "start_combat", {"enemies": [{"kind": "bugbear warrior"}]})
        gm_tools.dispatch(s, Recording(), "end_combat", {"outcome": "enemies_surrendered"})
    assert s.character.xp == xp
    combat.start_combat(s, Recording(20, 1, 1), [{"kind": "bandit", "count": 2}])
    s.encounter.round = 2  # (a round fought, nobody hurt yet)
    combat.end_combat(s, "enemies_surrendered")
    assert s.character.xp > xp

def test_with_several_quests_the_gm_says_which_one_a_fight_is_for():
    s = malric()
    s.quests += [Quest("The Silent Bells"), Quest("Old Debts")]
    combat.start_combat(s, Recording(20, 1), [{"kind": "wolf"}])
    combat.end_combat(s, "player_down")
    assert not s.quests[0].notes and not s.quests[1].notes  # (no way to tell which)
    gm_tools.dispatch(s, Recording(20, 1), "start_combat", {"enemies": [{"kind": "wolf"}], "quest": "old debts"})
    combat.end_combat(s, "player_down")
    assert s.quests[1].notes == ["Day 1: You fought a wolf and lost."]


def test_skilled_gives_three_skills_and_magic_initiate_two_cantrips():
    from quill.character import Character
    monk = premade("monk")  # a human: Skillful (one skill) and the Skilled feat (three more)
    assert len(monk.skill_profs) == 2 + 2 + 1 + 3
    paladin = premade("paladin")  # Magic Initiate (cleric), from the acolyte background
    assert {"guidance", "sacred flame"} <= set(paladin.spells)
    cleric = premade("cleric")  # the class's usual picks overlap the acolyte's: swapped for others
    assert len(cleric.skill_profs) == 4

    old = monk.to_dict()  # a save from before: Skilled gave nothing, Magic Initiate one cantrip
    old["skill_profs"] = old["skill_profs"][:5]
    loaded = Character.from_dict(old)
    assert len(loaded.skill_profs) == 8 and loaded.skill_profs[:5] == old["skill_profs"]
    old = paladin.to_dict()
    old["spells"] = [s for s in old["spells"] if s != "guidance"]
    assert "guidance" in Character.from_dict(old).spells
    assert Character.from_dict(premade("monk").to_dict()).skill_profs == premade("monk").skill_profs


def test_spare_knocks_foes_out_and_the_diary_and_people_list_say_so():
    s = malric()
    s.quests.append(Quest("The Silent Bells"))
    gm_tools.dispatch(s, Recording(), "meet_person", {"from_player": False, "name": "Crow", "pronouns": "he/him", "already_described": True})
    combat.start_combat(s, Recording(20, 1), [{"kind": "bandit", "name": "Crow", "person": "Crow"}])
    assert "knock them out" in commands.handle(s, Recording(), "/spare").events[0].text
    crow = s.encounter.find("crow")
    crow.hp = 1
    events = combat.damage_monster(s, Recording(), crow, 5, melee=True)
    assert crow.status == "knocked out" and any("out cold" in e.text for e in events)
    xp = s.character.xp
    combat.end_combat(s, "victory")
    assert s.quests[0].notes[-1] == "Day 1: You fought Crow and knocked him out."
    assert not s.person("Crow").dead and s.character.xp > xp

    combat.start_combat(s, Recording(20, 1), [{"kind": "bandit"}])
    gm_tools.dispatch(s, Recording(), "player_attack", {"target": "bandit", "knock_out": True})
    assert s.encounter is None or s.encounter.spare
    combat.start_combat(s, Recording(20, 1), [{"kind": "bandit"}])
    bandit = s.encounter.find("bandit")
    bandit.hp = 1
    commands.handle(s, Recording(), "/spare")
    combat.damage_monster(s, Recording(), bandit, 5)  # (not a melee blow: a spell, an arrow)
    assert bandit.status == "dead"


def test_fighting_someone_you_met_uses_their_pronoun_and_a_late_end_combat_stays_quiet():
    s = malric()
    gm_tools.dispatch(s, Recording(), "meet_person", {"from_player": False, "name": "Isolde", "pronouns": "she/her",
                                                      "already_described": True})
    gm_tools.dispatch(s, Recording(20, 1), "start_combat", {"enemies": [{"kind": "bandit", "name": "Isolde",
                                                                          "person": "Isolde"}]})
    assert "you fought her" in str(vars(s.person("Isolde")))
    combat.end_combat(s, "enemies_surrendered")
    _, events = gm_tools.dispatch(s, Recording(), "end_combat", {"outcome": "enemies_surrendered"})
    assert not any(e.text for e in events) and events[0].kind != "error"


def test_the_diary_writes_a_made_up_enemy_kind_as_a_description_not_a_name():
    s = malric()
    s.quests.append(Quest("Old Debts"))
    combat.start_combat(s, Recording(20, 1, 1), [{"kind": "bandit", "name": "Cudgel Thug"},
                                                  {"kind": "bandit", "name": "Crow"}])
    for f in s.encounter.enemies():
        f.hp, f.status = 0, "dead"
    combat.end_combat(s, "victory")
    assert s.quests[0].notes[-1] == "Day 1: You fought a cudgel thug and Crow and killed them all."


def test_a_story_item_the_gm_makes_up_keeps_its_description():
    s = malric()
    gm_tools.dispatch(s, Recording(), "change_inventory", {
        "item": "Isolde's barrow maps", "qty": 1, "reason": "found in her satchel",
        "description": "Hand-drawn maps of the barrows east of Thornwick, one marked with a red X."})
    gm_tools.dispatch(s, Recording(), "change_inventory", {"item": "dagger", "qty": 1, "reason": "x",
                                                           "description": "ignored: the game knows daggers"})
    text = commands.handle(s, Recording(), "/inventory").events[0].text
    assert "one marked with a red X" in text and "ignored" not in text
    assert "red X" in s.summary_for_gm()
    from quill.state import GameState as GS
    again = GS.from_dict(s.to_dict()).character.find_item("isolde's barrow maps")
    assert again.note.startswith("Hand-drawn maps")


def test_story_xp_is_one_levels_worth_over_ten_replies_not_one_level_every_reply(tmp_path):
    s, d = malric(), Recording()
    level, span = s.character.level, 2700 - 900  # (level 3 to 4)
    for _ in range(20):  # "give me XP", every turn
        gm_tools.new_reply(s)
        gm_tools.dispatch(s, d, "award_xp", {"amount": 600, "reason": "asked"})
    assert s.character.level <= level + 2  # (20 replies: at most about two levels, not 20)
    s2 = malric()
    gm_tools.new_reply(s2)
    assert "error" not in gm_tools.dispatch(s2, d, "award_xp", {"amount": 1000, "reason": "a clever plan"})[0]
    for _ in range(8):  # (replies 2 to 9)
        gm_tools.new_reply(s2)
        summary, _ = gm_tools.dispatch(s2, d, "award_xp", {"amount": span - 1000 + 1, "reason": "more"})
        assert summary.startswith("error") and "10 replies" in summary
    loaded = GameState.load(s2.save(tmp_path / "save.json"))  # (reloading doesn't start the count again)
    gm_tools.new_reply(loaded)  # (reply 10: the first award is still one of the latest ten)
    assert gm_tools.dispatch(loaded, d, "award_xp", {"amount": span - 1000 + 1, "reason": "x"})[0].startswith("error")
    gm_tools.new_reply(loaded)  # reply 11: ten replies on from the first award, room again
    assert "error" not in gm_tools.dispatch(loaded, d, "award_xp", {"amount": span - 1000 + 1, "reason": "y"})[0]


def test_gold_and_magic_found_have_a_limit_over_ten_replies_not_just_one(tmp_path):
    s, d = malric(), Recording()
    ch = s.character
    start = ch.copper
    for _ in range(10):  # "I find more gold", every turn
        gm_tools.new_reply(s)
        gm_tools.dispatch(s, d, "change_inventory", {"gold": 1000})
    assert ch.copper - start == 2000 * 100  # (twice one reply's most, not ten times)
    summary, _ = gm_tools.dispatch(s, d, "change_inventory", {"item": "ruby (900 gp)"})
    assert summary.startswith("error")  # (a gem is treasure too)
    had = ch.find_item("potion of healing").qty if ch.find_item("potion of healing") else 0
    for _ in range(4):
        gm_tools.new_reply(s)
        gm_tools.dispatch(s, d, "change_inventory", {"item": "potion of healing", "qty": 3})
    assert ch.find_item("potion of healing").qty - had == 6
    gm_tools.new_reply(s)
    summary, _ = gm_tools.dispatch(s, d, "change_inventory", {"item": "potion of healing", "qty": 2, "gold": -100})
    assert "error" not in summary and ch.find_item("potion of healing").qty - had == 8  # (bought: fine)
    gm_tools.new_reply(s)
    gm_tools.dispatch(s, d, "change_inventory", {"gold": 1000})
    gm_tools.new_reply(s)
    gm_tools.dispatch(s, d, "change_inventory", {"gold": 1000})
    loaded = GameState.load(s.save(tmp_path / "save.json"))  # (kept in the save)
    gm_tools.new_reply(loaded)
    assert gm_tools.dispatch(loaded, d, "change_inventory", {"gold": 10})[0].startswith("error")
    for _ in range(10):
        gm_tools.new_reply(loaded)
    assert "error" not in gm_tools.dispatch(loaded, d, "change_inventory", {"gold": 500})[0]  # (later: room again)

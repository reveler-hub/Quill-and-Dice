"""The 2024 rules (SRD 5.2.1): monsters, masteries, class and species features, items, rests."""

from dungeon import actions, combat, commands, gm_tools
from dungeon.character import Character, build_character, premade
from dungeon.data import monsters as M
from dungeon.dice import Dice
from dungeon.state import GameState
from tests.test_engine import Scripted, game
from tests.test_tactics import Recording, enemy, texts

ARRAY = {"STR": 15, "DEX": 14, "CON": 13, "INT": 10, "WIS": 12, "CHA": 8}


def hero(cls="fighter", species="human", level=3, **kw) -> Character:
    return build_character("Test", species, cls, dict(ARRAY), level=level, **kw)


def fight(ch, kinds, *faces, recording=False, **spec):
    s = GameState(ch, location="Test")
    d = Recording(*faces) if recording else Dice(Scripted(list(faces)))
    combat.start_combat(s, d, [{"kind": k, **spec} for k in kinds])
    return s, d


# ── Monsters ────────────────────────────────────────────────────────────────

def test_monster_stats_come_from_the_2024_srd():
    gob = M.MONSTERS[M.find("goblin")]
    assert gob["name"] == "Goblin Warrior" and gob["hp"] == 10 and gob["ac"] == 15
    assert M.find("bugbear") == "bugbear warrior" and M.find("orc") is None
    assert M.MONSTERS["zombie"]["hp"] == 15 and M.MONSTERS["skeleton"]["ac"] == 14


def test_pack_tactics():
    s, d = fight(premade(), ["wolf", "wolf"], 1, 20, 19, recording=True)
    wolf_attacks = [adv for expr, adv in d.calls if expr == "1d20+4"]
    assert wolf_attacks and wolf_attacks[0] == 1


def test_goblin_deals_an_extra_d4_with_advantage():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    s.character.conditions.append("prone")  # melee attacks against you have advantage
    d = Recording(19, 19)
    combat.end_turn(s, d)
    assert ("1d20+4", 1) in d.calls and ("1d4", 0) in d.calls


def test_wolf_bite_knocks_you_prone():
    s, d = fight(premade(), ["wolf"], 1, 20, 19)
    assert "prone" in s.character.conditions


def test_bugbear_grabs_then_hammers_with_advantage_and_you_escape():
    s, d = fight(premade(), ["bugbear"], 1, 20, 19, recording=True)
    ch = s.character
    assert "grappled" in ch.conditions and ch.grappled_by["dc"] == 12
    assert commands.handle(s, d, "/move away").events[0].kind == "error"  # speed 0
    combat.end_turn(s, d)
    assert ("1d20+4", 1) in d.calls  # Light Hammer has advantage against the creature it holds
    assert s.encounter.is_player_turn and "grappled" in ch.conditions
    out = commands.handle(s, Dice(Scripted([20])), "/escape")  # Athletics 20 + 3 vs DC 12
    assert "grappled" not in ch.conditions, texts(out.events)
    assert s.encounter.action_used  # escaping takes your action


def test_spider_web_restrains_until_you_cut_it():
    s, d = fight(premade(), ["giant spider"], 1, 20, 1)  # you roll a 1 on the DEX save
    ch = s.character
    assert "restrained" in ch.conditions and "web" in ch.grappled_by
    out = commands.handle(s, Dice(Scripted([15, 6, 6])), "/escape")
    assert "restrained" not in ch.conditions, texts(out.events)


def test_zombie_undead_fortitude():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "zombie"}])
    z = enemy(s)
    combat.damage_monster(s, Dice(Scripted([20])), z, {"slashing": 15})  # CON save 20 + 3 vs DC 20
    assert z.hp == 1 and z.active
    combat.damage_monster(s, Dice(Scripted([20])), z, {"radiant": 5})  # radiant can't be shrugged off
    assert not z.active


def test_surprise_means_disadvantage_on_initiative_not_a_lost_turn():
    s = GameState(premade())
    d = Recording(20, 20, 1)
    events = combat.start_combat(s, d, [{"kind": "goblin"}], surprise="player_surprised")
    assert ("1d20+3", -1) in d.calls
    assert "lose" not in texts(events)


# ── Turn economy ────────────────────────────────────────────────────────────

def test_potion_is_a_bonus_action_so_you_can_still_attack():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    s.character.hp = 10
    commands.handle(s, d, "/use potion")
    assert s.encounter.bonus_used and not s.encounter.action_used
    out = commands.handle(s, d, "/attack goblin")
    assert out.events[0].kind != "error"


def test_one_spell_slot_per_turn():
    cleric = hero("cleric", "dwarf", ARRAY and 3)
    s, d = fight(cleric, ["bugbear"], 20, 1)
    s.character.hp -= 5
    commands.handle(s, d, "/cast healing word")
    out = commands.handle(s, d, "/cast guiding bolt at bugbear")
    assert out.events[0].kind == "error" and "one" in out.events[0].text
    assert not any(e.kind == "error" for e in commands.handle(s, d, "/cast sacred flame at bugbear").events)


def test_favored_enemy_mark_doesnt_count_as_the_turns_spell_slot():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "bugbear"}])
    s.character.hp -= 5
    commands.handle(s, d, "/cast hunter's mark")  # free (Favored Enemy), bonus action
    out = commands.handle(s, d, "/cast cure wounds")  # a slot, action
    assert not any(e.kind == "error" for e in out.events)
    assert s.character.slots_used[0] == 1


def test_action_surge_gives_another_action_but_not_for_spells():
    s, d = fight(hero("fighter", level=2), ["bugbear"], 20, 1)
    commands.handle(s, d, "/attack bugbear")
    assert commands.handle(s, d, "/attack bugbear").events[0].kind == "error"
    commands.handle(s, d, "/feature action surge")
    assert commands.handle(s, d, "/attack bugbear").events[0].kind != "error"
    assert s.character.uses_left("action surge") == 0


def test_second_wind_heals_as_a_bonus_action():
    s, d = fight(hero("fighter", level=1), ["bugbear", ], 20, 1, 7)
    s.character.hp = 3
    commands.handle(s, d, "/feature second wind")
    assert s.character.hp == 3 + 7 + 1 and s.encounter.bonus_used


# ── Weapon mastery & class features ─────────────────────────────────────────

def test_graze_deals_damage_on_a_miss():
    s, d = fight(hero("fighter", level=1), ["bugbear"], 20, 1, 2)  # greatsword attack roll 2: miss
    hp = enemy(s).hp
    out = commands.handle(s, d, "/attack bugbear with greatsword")
    assert "Graze" in texts(out.events) and enemy(s).hp == hp - 3  # STR 17 (Soldier +2): +3


def test_sap_gives_the_monster_disadvantage():
    s, d = fight(hero("fighter", level=1), ["bugbear"], 20, 1, 18)
    commands.handle(s, d, "/attack bugbear with flail")
    assert "sapped" in enemy(s).flags
    d = Recording()
    combat.end_turn(s, d)
    assert any(expr == "1d20+4" and adv == -1 for expr, adv in d.calls)


def test_champion_crits_on_19():
    s, d = fight(hero("fighter", level=3), ["bugbear"], 20, 20, 1, 19)  # Remarkable Athlete: initiative with advantage
    out = commands.handle(s, d, "/attack bugbear with greatsword")
    assert "CRITICAL" in texts(out.events)


def test_sneak_attack_with_advantage():
    rogue = build_character("Nim", "halfling", "rogue", {"STR": 8, "DEX": 15, "CON": 14, "INT": 13, "WIS": 12,
                                                         "CHA": 10}, level=3, background="criminal",
                            background_bonus={"DEX": 2, "CON": 1})
    s, d = fight(rogue, ["bugbear"], 20, 1, 15, recording=True)
    enemy(s).conditions.append("prone")  # advantage from up close
    commands.handle(s, d, "/attack bugbear with shortsword")
    assert ("2d6", 0) in d.calls  # level 3 rogue: 2d6 sneak attack


def test_uncanny_dodge_halves_a_hit():
    rogue = build_character("Nim", "elf", "rogue", dict(ARRAY), level=5, background="criminal")
    s = GameState(rogue)
    events = combat.start_combat(s, Dice(Scripted([1, 20, 19, 6, 6])), [{"kind": "bugbear"}])  # Grab: 2d6+2 = 14
    assert "Uncanny Dodge" in texts(events)
    assert rogue.hp == rogue.hp_max - 14 // 2


def test_steady_aim_and_hide():
    rogue = build_character("Nim", "elf", "rogue", dict(ARRAY), level=3, background="criminal")
    s, d = fight(rogue, ["bugbear"], 20, 1, 15, recording=True, range="far")
    commands.handle(s, d, "/feature steady aim")
    assert s.encounter.moves_left == 0
    commands.handle(s, d, "/attack bugbear with shortbow")
    assert ("1d20+5", 1) in d.calls  # DEX 16 (Criminal +2): +3, proficiency +2, with advantage
    assert ("2d6", 0) in d.calls  # and that advantage turns on Sneak Attack


def test_hiding_gives_advantage_until_you_attack():
    s, d = game(20, 1, 20)
    s.cover = True  # the GM says there's somewhere to hide
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    commands.handle(s, d, "/hide")
    assert "invisible" in s.character.conditions


def test_hiding_needs_cover_and_no_enemy_watching_up_close():
    s, d = game(20, 1, 20)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    assert "needs somewhere to hide" in commands.handle(s, d, "/hide").events[0].text
    s.cover = True
    assert "enemy right next to you" in commands.handle(s, d, "/hide").events[0].text
    assert "/hide" not in dict(combat.turn_options(s))["Action"]
    s.encounter.enemies()[0].range = "far"
    assert "/hide" in dict(combat.turn_options(s))["Action"]
    gm_tools.dispatch(s, d, "set_scene", {"location": "Open field"})
    assert not s.cover  # a new place resets it


def test_the_gm_can_judge_cover_itself():
    s, d = game(20)
    gm_tools.dispatch(s, d, "player_action", {"action": "hide"})
    assert "invisible" in s.character.conditions


def test_divine_spark_and_turn_undead():
    cleric = hero("cleric", "human", level=2)
    s, d = fight(cleric, ["zombie", "skeleton"], 20, 1, 1, 1, 1)
    out = commands.handle(s, d, "/feature turn undead")
    assert "Turn Undead" in texts(out.events)
    turned = [e for e in s.encounter.enemies() if "turned" in e.flags]
    assert turned and all("incapacitated" in e.conditions for e in turned)
    assert cleric.uses_left("channel divinity") == 1


# ── Unarmed strikes & items ─────────────────────────────────────────────────

def test_grapple_is_a_saving_throw_and_push_sends_it_away():
    s, d = game(20, 1, 1)
    combat.start_combat(s, d, [{"kind": "bugbear"}])
    commands.handle(s, d, "/grapple bugbear")
    assert "grappled" in enemy(s).conditions
    s, d = game(20, 1, 1)
    combat.start_combat(s, d, [{"kind": "bugbear"}])
    commands.handle(s, d, "/shove bugbear away")
    assert enemy(s).range == "far"


def test_acid_and_alchemists_fire():
    s, d = game(20, 1, 1, 6, 6)
    s.character.add_item("vial of acid")
    combat.start_combat(s, d, [{"kind": "bugbear"}])
    commands.handle(s, d, "/throw acid at bugbear")
    assert enemy(s).hp == 33 - 12 and not s.character.find_item("acid")
    s, d = game(20, 1, 1, 4)
    s.character.add_item("alchemist's fire")
    combat.start_combat(s, d, [{"kind": "bugbear"}])
    commands.handle(s, d, "/use alchemist's fire on bugbear")
    assert "burning" in enemy(s).flags and enemy(s).hp == 33 - 4


def test_holy_water_only_hurts_undead_and_fiends():
    s, d = game(20, 1, 1, 1, 8, 8)
    s.character.add_item("holy water", 2)
    combat.start_combat(s, d, [{"kind": "skeleton"}, {"kind": "bandit"}])
    commands.handle(s, d, "/throw holy water at skeleton")
    assert s.encounter.get("skeleton-1").status == "dead"


# ── Species, inspiration, exhaustion, rests, levels ─────────────────────────

def test_heroic_inspiration_rerolls_a_failure():
    s = GameState(hero("fighter", "human"))
    assert s.character.heroic_inspiration
    commands.handle(s, Dice(), "/inspiration")
    events, ok = actions.ability_check(s, Dice(Scripted([1, 20])), "history", 12)
    assert ok and not s.character.heroic_inspiration and "Heroic Inspiration" in events[0].text


def test_failed_roll_asks_about_heroic_inspiration(monkeypatch):
    asked = []
    monkeypatch.setattr(actions, "ask_reroll", lambda what: asked.append(what) or True)
    s = GameState(hero("fighter", "human"))
    events, ok = actions.ability_check(s, Dice(Scripted([2, 20])), "history", 12)
    assert asked == ["History check\nRolled 1d20 [2] = 2 vs DC 12\nIf it stands, you fail."]
    assert ok and not s.character.heroic_inspiration and "rerolled (was 2)" in events[0].text
    assert "PC no longer has it" in events[0].gm


def test_saying_no_keeps_heroic_inspiration(monkeypatch):
    monkeypatch.setattr(actions, "ask_reroll", lambda what: False)
    s = GameState(hero("fighter", "human"))
    _, ok = actions.ability_check(s, Dice(Scripted([2, 20])), "history", 12)
    assert ok is False and s.character.heroic_inspiration


def test_no_question_on_a_success_or_without_inspiration(monkeypatch):
    asked = []
    monkeypatch.setattr(actions, "ask_reroll", lambda what: asked.append(what) or True)
    s = GameState(hero("fighter", "human"))
    actions.ability_check(s, Dice(Scripted([15])), "history", 12)
    s.character.heroic_inspiration = False
    actions.ability_check(s, Dice(Scripted([2])), "history", 12)
    assert asked == []


def test_attack_miss_offers_heroic_inspiration(monkeypatch):
    asked = []
    monkeypatch.setattr(actions, "ask_reroll", lambda what: asked.append(what) or True)
    s, d = game(10, 1, 2, 18, 5, 5, 5, 5)
    s.character.heroic_inspiration = True
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    combat.player_attack(s, d, "goblin")
    assert asked and asked[0].startswith("Your longbow attack on Goblin Warrior\n")
    assert not s.character.heroic_inspiration


def test_reroll_question_names_concentration_and_death_saves(monkeypatch):
    asked = []
    monkeypatch.setattr(actions, "ask_reroll", lambda what: asked.append(what) or False)
    s, d = game(3, 5)
    s.character.heroic_inspiration = True
    s.character.concentration = "hunter's mark"
    actions.damage_player(s, d, 8)
    assert asked[0].startswith("Concentration (CON save): you took 8 damage while concentrating on Hunter's Mark\n")
    assert asked[0].endswith("If it stands, your Hunter's Mark ends.")
    s.character.hp = 0
    s.character.conditions = ["unconscious"]
    actions.death_save(s, d)
    assert asked[1].startswith("Death saving throw: you're at 0 HP and dying")
    assert "Three failures and you die." in asked[1]


def test_requested_roll_question_says_why_and_what_failing_costs(monkeypatch):
    asked = []
    monkeypatch.setattr(actions, "ask_reroll", lambda what: asked.append(what) or False)
    s, d = game(2)
    s.character.heroic_inspiration = True
    gm_tools.dispatch(s, d, "request_roll", {"kind": "save", "stat": "dex", "dc": 13, "reason": "the floor gives way",
                                             "on_fail": {"damage": "2d6", "damage_type": "bludgeoning"}})
    commands.handle(s, d, "/save")
    assert asked[0].startswith("Dexterity save: the floor gives way\n")
    assert asked[0].endswith("If it stands, you fail: you take 2d6 bludgeoning damage.")


def test_gm_rest_tool_restores_slots_and_features():
    s, d = game()
    ch = s.character
    ch.slots_used[0] = 2
    ch.spend_use("favored enemy")
    ch.spend_use("favored enemy")
    ch.hp = 10
    day = s.day
    summary, _ = gm_tools.dispatch(s, d, "rest", {"kind": "long"})
    assert ch.slots_used[0] == 0 and ch.uses_left("favored enemy") == 2 and ch.hp == ch.hp_max
    assert "long rest" in summary and (s.day > day or s.minutes >= 16 * 60)


def test_gm_state_always_says_whether_player_has_inspiration():
    s, _ = game()
    s.character.heroic_inspiration = False
    assert "Heroic Inspiration: no" in s.summary_for_gm()
    s.character.heroic_inspiration = True
    assert "Heroic Inspiration: yes" in s.summary_for_gm()


def test_halfling_luck_rerolls_ones():
    s = GameState(hero("rogue", "halfling"))
    events, ok = actions.ability_check(s, Dice(Scripted([1, 18])), "stealth", 15)
    assert ok and "Luck" in events[0].text


def test_exhaustion_and_long_rest():
    s, d = game()
    gm_tools.dispatch(s, d, "set_condition", {"condition": "exhaustion", "active": True})
    gm_tools.dispatch(s, d, "set_condition", {"condition": "exhaustion", "active": True})
    assert s.character.exhaustion == 2
    events, _ = actions.ability_check(s, Dice(Scripted([10])), "stealth")
    assert "= 13" in events[0].text  # 10 + 7 - 4
    s.character.hit_dice = 0
    actions.long_rest(s)
    assert s.character.exhaustion == 1 and s.character.hit_dice == 3  # all hit dice back


def test_dwarf_resists_poison_and_orc_endures():
    s = GameState(hero("fighter", "dwarf"))
    hp = s.character.hp
    actions.damage_player(s, Dice(), 10, "poison")
    assert s.character.hp == hp - 5
    s = GameState(hero("fighter", "orc"))
    actions.damage_player(s, Dice(), s.character.hp)
    assert s.character.hp == 1 and s.character.uses_left("relentless endurance") == 0


def test_level_up_uses_fixed_hp_and_improves_main_ability():
    s, d = game()
    dex = s.character.abilities["DEX"]
    actions.gain_xp(s, 2700 - s.character.xp)
    ch = s.character
    assert ch.level == 4 and ch.hp_max == 28 + 6 + 2 and ch.abilities["DEX"] == min(20, dex + 2)


def test_ranger_level_1_has_spell_slots_now():
    ranger = build_character("R", "elf", "ranger", dict(ARRAY), level=1)
    assert ranger.slots_max[0] == 2 and ranger.uses_left("favored enemy") == 2


def test_old_2014_saves_still_load():
    data = premade().to_dict()
    data["race"] = "Half-Elf"
    for key in ("species", "lineage", "background", "subclass", "feats", "masteries", "expertise",
                "heroic_inspiration", "inspiration_armed", "exhaustion", "used", "grappled_by"):
        data.pop(key)
    ch = Character.from_dict(data)
    assert ch.species == "half-elf" and ch.summary_line.startswith("Half-Elf Ranger 3")
    assert ch.ac == 15 and ch.feats == []


def test_short_names_still_find_2024_monsters():
    s, d = game(20, 1, 1)
    combat.start_combat(s, d, [{"kind": "goblin", "count": 2, "range": "far"}])
    assert s.encounter.find("goblin 2").name == "Goblin Warrior 2"
    assert s.encounter.find("warrior 1").name == "Goblin Warrior 1"


def test_gm_skill_names_with_underscores_display_cleanly():
    s, d = game()
    _, events = gm_tools.dispatch(s, d, "request_roll", {"kind": "check", "stat": "sleight_of_hand", "dc": 20,
                                                          "reason": "Wriggle free of the manacles"})
    assert "Sleight of Hand check" in events[0].text and "_" not in events[0].text
    assert s.pending_roll["stat"] == "sleight of hand"


def test_gm_item_and_spell_names_with_underscores_work():
    s, d = game()
    gm_tools.dispatch(s, d, "change_inventory", {"item": "potion_of_healing", "qty": 1})
    assert s.character.find_item("potion of healing").qty == 2
    from dungeon.data import spells as S
    assert S.find("hunters_mark") == "hunter's mark"
    assert S.find("cure_wounds") == "cure wounds"


def test_rolls_show_where_their_bonus_comes_from():
    s, d = game(14, 3, 12, 15, 6)
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    attack = combat.player_attack(s, d, "goblin")[0].text
    assert "(DEX +3, proficiency +2, Archery +2)" in attack
    events, _ = actions.ability_check(s, d, "stealth", 12)
    assert "(DEX +3, expertise +4)" in events[0].text
    events, _ = actions.saving_throw(s, d, "CHA")
    assert "(CHA +0)" in events[0].text
    # the parts always add up to the bonus the sheet shows
    ch = s.character
    for sk in ("stealth", "perception", "history"):
        assert sum(v for _, v in ch.skill_parts(sk)) == ch.skill_bonus(sk)


def test_low_hp_tip_offers_real_ways_to_heal_and_asking_the_gm_to_rest():
    from dungeon.tui.app import low_hp_tip
    c = premade()
    c.hp = 9
    tip = low_hp_tip(c)
    assert "/use potion" in tip and "/cast cure wounds" in tip and "tell the GM you want to rest" in tip
    c.remove_item("potion of healing", 1)
    c.slots_used[0] = 3
    tip = low_hp_tip(c)
    assert "/use" not in tip and "/cast" not in tip and tip.startswith("You're at 9/28 HP. Tell the GM")


# ── Asking before one-off choices ───────────────────────────────────────────

def _answer(monkeypatch, *picks):
    asked = []
    picks = list(picks)
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: asked.append((title, options))
                        or picks.pop(0))
    return asked


def test_push_asks_and_respects_no(monkeypatch):
    for pick, where in ((1, "close"), (0, "far")):
        asked = _answer(monkeypatch, pick)
        ch = hero("fighter")
        ch.add_item("warhammer")
        ch.masteries.append("warhammer")
        ch.weapon = "warhammer"
        s, d = fight(ch, ["goblin"], 20, 1, 1, 18, 5, 5)  # a Champion rolls initiative with advantage
        combat.player_attack(s, d, "goblin", "warhammer")
        assert asked[0][0] == "💨 Push" and asked[0][1] == ["Push it away", "Leave it in reach"]
        assert s.encounter.enemies()[0].range == where


def test_arcane_recovery_offers_the_best_sets_or_saving_it(monkeypatch):
    ch = hero("wizard", level=5)
    ch.slots_used[:3] = [2, 1, 0]
    asked = _answer(monkeypatch, 2)  # save it
    s = GameState(ch, location="Test")
    actions.short_rest(s, Dice(Scripted([4])), 0)
    assert asked[0][1] == ["a level 2 slot + a level 1 slot", "a level 1 slot + a level 1 slot", "Save it for later"]
    assert ch.slots_used[:2] == [2, 1] and ch.uses_left("arcane recovery") == 1
    _answer(monkeypatch, 0)
    actions.short_rest(s, Dice(Scripted([4])), 0)
    assert ch.slots_used[:2] == [1, 0] and ch.uses_left("arcane recovery") == 0


def test_fires_burn_asks_and_declining_keeps_the_use(monkeypatch):
    asked = _answer(monkeypatch, 1)
    ch = hero("fighter", "goliath", lineage="fire")
    s, d = fight(ch, ["bandit"], 20, 1, 1, 18, 5, 5, 5)
    combat.player_attack(s, d, "bandit")
    assert asked and asked[0][0] == "🔥 Fire's Burn"
    assert ch.uses_left("giant ancestry") == ch.prof


def test_stones_endurance_asks_with_the_damage(monkeypatch):
    asked = []
    monkeypatch.setattr(actions, "ask_choice", lambda t, body, o: asked.append(body) or 1)
    ch = hero("fighter", "goliath", lineage="stone")
    s, _ = fight(ch, ["bugbear"], 1, 1, 20, 18, 6, 6, 6, 6)  # the bugbear goes first and hits hard
    assert asked and "hits you for" in asked[0] and ch.uses_left("giant ancestry") == ch.prof
    assert s.encounter.round == 1


# ── Low-priority rules fixes ────────────────────────────────────────────────

def test_divine_spark_cannot_heal_the_cleric_but_still_strikes():
    ch = hero("cleric", "dwarf")
    ch.hp = 5
    s, d = fight(ch, ["goblin"], 20, 1, 6, 1)
    events = combat.channel_divinity(s, d, "spark heal")
    assert events[0].kind == "error" and "another creature" in events[0].text and ch.hp == 5
    assert ch.uses_left("channel divinity") == 2
    events = combat.channel_divinity(s, d, "spark harm", "goblin")
    assert "Divine Spark" in events[0].text and ch.uses_left("channel divinity") == 1


def test_hills_tumble_knocks_a_hurt_target_prone_but_not_a_huge_one(monkeypatch):
    monkeypatch.setattr(actions, "ask_choice", lambda t, b, o: 0)
    ch = hero("fighter", "goliath", lineage="hill")
    s, d = fight(ch, ["tough", "tough"], 20, 1, 1, 1, 18, 3, 3, 3, 3, 18, 3, 3, 3, 3)  # Savage Attacker rolls twice
    combat.player_attack(s, d, "tough")
    first, second = s.encounter.enemies()
    assert "prone" in first.conditions and ch.uses_left("giant ancestry") == ch.prof - 1
    second.size = "huge"
    s.encounter.attacks_left = 1
    combat.player_attack(s, d, "tough 2")
    assert second.hp < second.hp_max and "prone" not in second.conditions  # hurt, but too big to tumble


def test_storms_thunder_strikes_back_and_can_end_the_fight(monkeypatch):
    monkeypatch.setattr(actions, "ask_choice", lambda t, b, o: 0)
    ch = hero("fighter", "goliath", lineage="storm")
    s, _ = fight(ch, ["giant rat"], 1, 1, 20, 18, 4, 8)  # the rat goes first and bites; thunder rolls 8
    assert s.encounter is None or not s.encounter.active_enemies()
    assert ch.uses_left("giant ancestry") == ch.prof - 1


def test_clouds_jaunt_gets_away_without_opportunity_attacks():
    ch = hero("fighter", "goliath", lineage="cloud")
    s, d = fight(ch, ["goblin", "goblin"], 20, 1, 1, 1)
    hp = ch.hp
    events = commands.handle(s, d, "/feature jaunt away").events
    assert all(e.range == "far" for e in s.encounter.enemies()) and ch.hp == hp
    assert "Cloud's Jaunt" in events[0].text and s.encounter.bonus_used and s.encounter.moves_left == 1
    assert "/feature jaunt" not in " ".join(dict(combat.turn_options(s)).get("Bonus action", []))


def test_bloodied_goblin_uses_nimble_escape_to_back_off_and_shoot():
    s, d = fight(premade(), ["goblin"], 20, 1, 15, 4, 18, 3)
    g = s.encounter.enemies()[0]
    g.hp = 4
    events = combat.end_turn(s, d)
    text = " ".join(e.text for e in events)
    assert "Nimble Escape" in text and g.range == "far" and "Shortbow" in text


# ── Spell scrolls ───────────────────────────────────────────────────────────

def test_scroll_names_are_recognised():
    from dungeon.data import equipment as E
    assert E.scroll_spell("spell scroll (cure wounds)") == "cure wounds"
    assert E.scroll_spell("Scroll of Magic Missile") == "magic missile"
    assert E.kind_of("spell scroll (bless)") == "scroll" and E.scroll_spell("scroll case") is None


def test_reading_a_scroll_casts_without_a_slot_and_uses_it_up():
    s, d = game(20, 1, 4, 4)
    ch = s.character
    ch.hp = 10
    ch.add_item("spell scroll (cure wounds)")
    events = commands.handle(s, d, "/read spell scroll").events
    assert "from a scroll, which crumbles to dust" in events[0].text
    assert ch.hp > 10 and ch.slots_used[0] == 0 and not ch.find_item("spell scroll")


def test_a_scroll_off_your_class_list_means_nothing_to_you():
    s, d = game()
    s.character.add_item("spell scroll (magic missile)")
    events = commands.handle(s, d, "/use spell scroll").events
    assert events[0].kind == "error" and "isn't on the ranger spell list" in events[0].text
    assert s.character.find_item("spell scroll (magic missile)")


def test_a_scroll_uses_its_own_attack_bonus_and_save_dc():
    ch = hero("cleric", "dwarf")
    ch.add_item("spell scroll (guiding bolt)")
    s, d = fight(ch, ["goblin", "goblin"], 20, 1, 1, 15, 4, 4, 4, 4)
    opts = dict(combat.turn_options(s))
    assert "/use spell scroll (guiding bolt) at goblin warrior" in opts["Action"]
    events = commands.handle(s, d, "/use spell scroll (guiding bolt) at goblin warrior").events
    assert "(scroll +5)" in events[1].text and ch.slots_used[0] == 0


def test_long_rest_needs_1_hp_and_16_hours_since_the_last_one(tmp_path):
    s, _ = game()
    s.character.hp = 0
    assert actions.long_rest(s)[0].kind == "error"
    s.character.hp = 5
    assert "Long rest" in actions.long_rest(s)[0].text and s.character.hp == s.character.hp_max
    s.character.hp = 5
    again = actions.long_rest(s)[0]
    assert again.kind == "error" and "another 16h 00m" in again.text and s.character.hp == 5
    s.advance(16 * 60)
    assert "Long rest" in actions.long_rest(s)[0].text
    assert GameState.load(s.save(tmp_path / "x.json")).last_long_rest == s.last_long_rest


def test_area_spells_hit_only_enemies_within_reach():
    s, d = fight(premade("wizard"), ["goblin", "goblin", "goblin"], 20, 1, 1, 1, 6, 6, 6, 1, 1)
    near, near2, far = s.encounter.enemies()
    far.range = "far"
    bad = commands.handle(s, d, "/cast burning hands at goblin warrior 3").events[0]
    assert bad.kind == "error" and "too far away for Burning Hands" in bad.text and s.character.slots_used[0] == 0
    assert "/cast burning hands (hits every enemy within reach)" in dict(combat.turn_options(s))["Action"]
    commands.handle(s, d, "/cast burning hands")
    assert near.hp < near.hp_max and near2.hp < near2.hp_max and far.hp == far.hp_max


def test_area_spell_with_no_one_in_reach_is_refused():
    s, d = fight(premade("wizard"), ["goblin"], 20, 1, range="far")
    assert "No enemies are close enough" in commands.handle(s, d, "/cast thunderwave").events[0].text
    assert not any(c.startswith("/cast thunderwave") for c in dict(combat.turn_options(s))["Action"])


def test_untrained_armor_means_disadvantage_and_no_spells():
    s = GameState(premade("wizard"), location="T")
    ch = s.character
    ch.add_item("plate")
    events = actions.equip(s, "plate")
    assert "not trained with heavy armor" in events[-1].text and ch.ac == 18
    assert "Speed 20 ft" in ch.gm_sheet()  # plate needs STR 15
    assert "armor trouble" in s.summary_for_gm()
    rec = Recording(15, 3)
    actions.saving_throw(s, rec, "DEX", 10)
    assert rec.calls[0][1] == -1  # disadvantage on the DEX save
    rec = Recording(15, 3)
    actions.saving_throw(s, rec, "CON", 10)  # (not WIS: gnomes have advantage on those)
    assert rec.calls[0][1] == 0
    s2, d = fight(ch, ["goblin"], 20, 1)
    assert "can't cast spells while wearing armor" in commands.handle(s2, d, "/cast fire bolt at goblin").events[0].text


def test_untrained_shield_gives_no_ac_and_the_gm_doesnt_force_armor_on():
    s = GameState(premade("wizard"), location="T")
    ch = s.character
    ac = ch.ac
    ch.add_item("shield")
    events = actions.equip(s, "shield")
    assert ch.ac == ac and "gives you no AC" in events[-1].text
    gm_tools.dispatch(s, Dice(), "change_inventory", {"item": "chain mail", "qty": 1})
    assert ch.armor is None and ch.find_item("chain mail")


# ── Conditions that end on their own ────────────────────────────────────────

def test_a_condition_with_a_duration_wears_off_as_time_passes():
    s, d = game()
    gm_tools.dispatch(s, d, "set_condition", {"condition": "poisoned", "active": True, "minutes": 60})
    assert "poisoned (1h 00m more)" in s.summary_for_gm()
    gm_tools.dispatch(s, d, "set_scene", {"advance_minutes": 30})
    assert "poisoned" in s.character.conditions
    _, events = gm_tools.dispatch(s, d, "set_scene", {"advance_minutes": 30})
    assert "poisoned" not in s.character.conditions and any("no longer poisoned" in e.text for e in events)


def test_a_repeat_save_at_the_end_of_your_turn_ends_a_condition():
    s, d = game(20, 1, 2, 18)  # first save fails (2), the second succeeds (18)
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    actions.set_condition(s, "frightened", True, save="WIS", dc=13)
    s.encounter.combatants[1].attacks = []  # keep the goblin quiet
    combat.end_turn(s, d)
    assert "frightened" in s.character.conditions
    events = combat.end_turn(s, d)
    assert "frightened" not in s.character.conditions and any("Wisdom save" in e.text for e in events)


def test_round_based_conditions_count_down_and_end_with_the_fight():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin", "range": "far"}])
    s.encounter.combatants[1].attacks = []
    actions.set_condition(s, "blinded", True, rounds=2)
    actions.set_condition(s, "deafened", True, rounds=5)
    combat.end_turn(s, d)
    assert "blinded" in s.character.conditions
    combat.end_turn(s, d)
    assert "blinded" not in s.character.conditions and "deafened" in s.character.conditions
    combat.end_combat(s, "victory")
    assert "deafened" not in s.character.conditions


def test_a_failed_requested_save_can_set_a_condition_the_save_ends():
    s, d = game(2)
    gm_tools.dispatch(s, d, "request_roll", {"kind": "save", "stat": "wis", "dc": 14, "reason": "The hag's glare",
                                             "on_fail": {"condition": "frightened", "save_ends": True}})
    commands.handle(s, d, "/save")
    assert s.character.condition_timers["frightened"] == {"save": "WIS", "dc": 14}


# ── Class features: Fighter ─────────────────────────────────────────────────

def test_tactical_mind_adds_1d10_and_only_costs_second_wind_on_a_success(monkeypatch):
    monkeypatch.setattr(actions, "ask_choice", lambda t, b, o: 0)
    s = GameState(hero("fighter", level=2), location="T")
    ch = s.character
    left = ch.uses_left("second wind")
    events, ok = actions.ability_check(s, Dice(Scripted([5, 9])), "history", 12)  # 5 +0, then +9 = 14
    assert ok and ch.uses_left("second wind") == left - 1 and "Tactical Mind: +9" in events[0].text
    events, ok = actions.ability_check(s, Dice(Scripted([2, 3])), "history", 12)  # 2 + 3 = 5: still fails
    assert ok is False and ch.uses_left("second wind") == left - 1 and "Second Wind kept" in events[0].text


def test_tactical_shift_lets_a_fighter_slip_away_after_second_wind():
    ch = hero("fighter", level=5)
    ch.hp = 10
    s, d = fight(ch, ["goblin"], 20, 1, 1, 5)
    commands.handle(s, d, "/feature second wind")
    hp = ch.hp
    events = commands.handle(s, d, "/move away").events
    assert s.encounter.enemies()[0].range == "far" and ch.hp == hp
    assert any("Tactical Shift" in e.text for e in events)


# ── Class features: Rogue ───────────────────────────────────────────────────

def _rogue5_with_advantage(*faces):
    ch = hero("rogue", "halfling", level=5)
    s, d = fight(ch, ["tough", "goblin"], 20, 1, 1, *faces)
    ch.conditions.append("invisible")  # unseen: advantage, so Sneak Attack applies
    return s, d


def test_cunning_strike_trip_trades_a_sneak_attack_die_for_prone(monkeypatch):
    asked = []
    monkeypatch.setattr(actions, "ask_choice", lambda t, b, o: asked.append(o) or 0)
    s, d = _rogue5_with_advantage(15, 15, 3, 3, 3, 3, 1)  # attack (adv), damage, then the tough's DEX save: 1
    text = " ".join(e.text for e in combat.player_attack(s, d, "tough"))
    assert asked[0][:2] == ["Trip", "Withdraw"] and asked[0][-1] == "Just the damage"
    assert "2d6" in text and "Cunning Strike (Trip)" in text
    assert "prone" in s.encounter.find("tough").conditions


def test_cunning_strike_withdraw_slips_out_of_reach(monkeypatch):
    monkeypatch.setattr(actions, "ask_choice", lambda t, b, o: o.index("Withdraw"))
    s, d = _rogue5_with_advantage(15, 15, 3, 3, 3, 3)
    combat.player_attack(s, d, "tough")
    assert all(e.range == "far" for e in s.encounter.active_enemies())


def test_no_cunning_strike_keeps_all_the_sneak_attack_dice():
    s, d = _rogue5_with_advantage(15, 15, 3, 3, 3, 3, 3, 3)
    text = " ".join(e.text for e in combat.player_attack(s, d, "tough"))
    assert "3d6" in text and "Cunning Strike" not in text


# ── Ability Score Improvement ───────────────────────────────────────────────

def _to_level_4():
    s, _ = game()
    ch = s.character
    return s, ch, actions.gain_xp(s, 2700 - ch.xp)


def test_asi_defaults_to_the_main_ability():
    _, ch, events = _to_level_4()
    assert ch.level == 4 and ch.abilities["DEX"] == 19 and "DEX 17→19" in " ".join(e.text for e in events)


def test_asi_can_go_to_con_and_raises_hp_for_earlier_levels(monkeypatch):
    asked = []
    def pick(title, body, options):
        if "Raise ability scores (recommended)" in options:
            return options.index("Raise ability scores (recommended)")
        asked.append(options)
        return next(i for i, o in enumerate(options) if o.startswith("+2 CON"))
    monkeypatch.setattr(actions, "ask_choice", pick)
    hp_max = premade().hp_max
    _, ch, events = _to_level_4()
    assert asked[0][-1] == "+2 DEX (17→19) (recommended)" and "+1 to two different abilities" in asked[0]
    assert ch.abilities["CON"] == 16 and ch.abilities["DEX"] == 17
    # level 4 at the new CON +3 (6 + 3 = 9), plus 1 for each of the 3 earlier levels
    assert ch.hp_max == hp_max + 9 + 3 and "+3 HP from your higher CON" in " ".join(e.text for e in events)


def test_asi_split_gives_plus_one_to_two_abilities(monkeypatch):
    picks = iter([None, "STR", "WIS"])
    def pick(title, body, options):
        if "Raise ability scores (recommended)" in options:
            return options.index("Raise ability scores (recommended)")
        want = next(picks)
        if want is None:
            return options.index("+1 to two different abilities")
        return next(i for i, o in enumerate(options) if o.startswith(f"+1 {want}"))
    monkeypatch.setattr(actions, "ask_choice", pick)
    _, ch, _ = _to_level_4()
    assert (ch.abilities["STR"], ch.abilities["WIS"], ch.abilities["DEX"]) == (13, 15, 17)


def test_a_feat_instead_of_an_asi(monkeypatch):
    from dungeon.data import origins as O
    answers = iter(["Take a feat instead", "Tough", "Raise ability scores (recommended)"])

    def pick(title, body, options):
        want = next(answers)
        return next(i for i, o in enumerate(options) if o.startswith(want))
    monkeypatch.setattr(actions, "ask_choice", pick)
    hp_max = premade().hp_max
    _, ch, events = _to_level_4()
    assert "tough" in ch.feats and ch.abilities["DEX"] == 17
    assert ch.hp_max == hp_max + 6 + 2 + 2 * 4  # level 4's HP, plus 2 for every level with Tough
    assert "feat: Tough" in " ".join(e.text for e in events)
    assert "war caster" in actions.eligible_feats(premade("wizard")) and "tough" not in actions.eligible_feats(ch)
    assert set(actions.eligible_feats(premade("wizard"))) <= set(O.ASI_FEATS)


def test_resilient_raises_an_ability_and_adds_its_save(monkeypatch):
    answers = iter(["Take a feat instead", "Resilient", "+1 CON"])

    def pick(title, body, options):
        want = next(answers)
        return next(i for i, o in enumerate(options) if o.startswith(want))
    monkeypatch.setattr(actions, "ask_choice", pick)
    _, ch, _ = _to_level_4()
    assert ch.abilities["CON"] == 15 and "CON" in ch.save_profs


def test_back_from_the_feat_list_returns_to_the_first_question(monkeypatch):
    answers = iter(["Take a feat instead", "◀ Back", "Raise ability scores (recommended)", "+2 DEX"])

    def pick(title, body, options):
        want = next(answers)
        return next(i for i, o in enumerate(options) if o.startswith(want))
    monkeypatch.setattr(actions, "ask_choice", pick)
    _, ch, _ = _to_level_4()
    assert ch.abilities["DEX"] == 19 and not {"tough", "resilient"} & set(ch.feats)


def test_sharpshooter_and_war_caster_and_great_weapon_master():
    from tests.test_tactics import Recording
    s, _ = game()
    s.character.feats.append("sharpshooter")
    d = Recording(20, 1, 15, 5)
    combat.start_combat(s, d, [{"kind": "goblin"}])
    events = commands.handle(s, d, "/attack goblin with longbow").events
    assert "enemy in reach" not in " ".join(e.text for e in events)
    assert ("1d20+7", -1) not in d.calls

    w = GameState(premade("wizard"), location="T")
    w.character.feats.append("war caster")
    w.character.concentration = "fog cloud"
    d = Recording(5, 15)
    actions._concentration_check(w, d, 10)
    assert d.calls[0][1] == 1  # advantage on the save

    f = GameState(premade("fighter"), location="T")
    f.character.feats.append("great weapon master")
    d = Dice(Scripted([20, 20, 1, 18, 5, 5, 5, 5]))  # (Remarkable Athlete: initiative with advantage)
    combat.start_combat(f, d, [{"kind": "tough"}])
    events = commands.handle(f, d, "/attack tough").events
    assert "great weapon master" in " ".join(e.text for e in events)

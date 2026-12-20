"""The spells added from the SRD 5.2.1: each kind of effect works in a fight, and the data is sound."""

from quill import commands
from quill.data import spells as S
from tests.test_spells import caster, fight
from tests.test_tactics import texts


def test_every_spell_has_a_known_kind_time_and_school_and_is_on_a_class_list():
    kinds = {"attack", "save", "auto", "heal", "buff", "reaction", "utility", "teleport", "aid", "cure",
             "goodberry", "temphp", "smite", "strike", "word", "summon", "shape", "wall"}
    listed = {s for spells in S.CLASS_SPELLS.values() for s in spells}
    for key, sp in S.SPELLS.items():
        assert sp["kind"] in kinds and sp["time"] in ("action", "bonus", "reaction", "long") and sp["school"], key
        assert 0 <= sp["level"] <= 9 and sp["desc"], key
        assert sp["time"] != "long" or sp.get("cast_minutes") or key == "prayer of healing", key
        assert key in listed or key == "thaumaturgy", key  # (a tiefling's, not a class's)
    assert all(s in S.SPELLS for spells in S.CLASS_SPELLS.values() for s in spells)


def test_narrated_spells_spend_the_slot_and_keep_concentration():
    s, d = caster("wizard", 9)
    events = commands.handle(s, d, "/cast arcane eye").events
    assert "You cast" in texts(events) and s.character.concentration == "arcane eye"
    assert s.character.slots_left(4) == s.character.slots_max[3] - 1
    clock = s.clock
    commands.handle(s, d, "/cast fabricate")  # 10 minutes to cast
    assert s.clock == clock + 10


def test_lightning_bolt_hits_enemies_near_and_far():
    s, d = caster("wizard", 5, 20, 1, 1, 1, *([6] * 8), 1, 1, 1)  # initiative, 8d6, the saves
    gobs = fight(s, d, {"kind": "goblin warrior", "count": 2}, {"kind": "goblin warrior", "range": "far"})
    commands.handle(s, d, "/cast lightning bolt at " + ", ".join(g.name for g in gobs))
    assert all(not g.active for g in gobs)


def test_chain_lightning_leaps_to_one_more_target_per_slot_level_up():
    s, d = caster("wizard", 13, 20, 1, *([1] * 6), *([8] * 30))
    gobs = fight(s, d, {"kind": "goblin warrior", "count": 6, "range": "far"})
    commands.handle(s, d, "/cast chain lightning level 7")
    assert sum(not g.active for g in gobs) == 5


def test_disintegrate_does_nothing_on_a_save():
    s, d = caster("wizard", 11, 20, 1, *([6] * 10), 20)  # initiative, 10d6, and the ogre saves
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast disintegrate at ogre")
    assert ogre.hp == ogre.hp_max


def test_hold_monster_holds_a_non_humanoid_and_more_with_a_higher_slot():
    s, d = caster("wizard", 11, 20, 1, 1, 1, 1)
    a, b = fight(s, d, {"kind": "ogre", "count": 2})
    commands.handle(s, d, "/cast hold monster level 6")
    assert "paralyzed" in a.conditions and "paralyzed" in b.conditions


def test_sunburst_blinds_those_who_fail():
    s, d = caster("wizard", 15, 20, 1, 1, *([1] * 6))
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast sunburst")
    assert "blinded" in ogre.conditions and ogre.save_ends["blinded"][2] == "sunburst"


def test_mass_cure_wounds_heals_you():
    s, d = caster("cleric", 9)
    s.character.hp = 5
    commands.handle(s, d, "/cast mass cure wounds")
    assert s.character.hp > 5 + 5  # 5d8 + WIS


def test_a_new_cantrip_scales_with_level():
    s, d = caster("wizard", 11, 20, 1, 6, 6, 6, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    events = commands.handle(s, d, "/cast acid splash at ogre").events
    assert "3d6" in texts(events) and ogre.hp == ogre.hp_max - 18


def test_flame_strike_deals_fire_and_radiant():
    s, d = caster("cleric", 9, 20, 1, *([6] * 10), 1)  # initiative, 5d6 + 5d6, the ogre fails
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    events = commands.handle(s, d, "/cast flame strike at ogre").events
    assert "Radiant damage" in texts(events) and ogre.hp == ogre.hp_max - 60


def test_shining_smite_makes_the_target_glow_while_you_concentrate():
    from quill import actions
    s, d = caster("paladin", 5, 20, 1, 20, *([3] * 10))
    ogre, = fight(s, d, {"kind": "ogre"})
    assert "level 2 slot" in texts(commands.handle(s, d, "/cast shining smite").events)
    commands.handle(s, d, "/attack ogre")
    assert ogre.flags.get("outlined") == ["spell", "shining smite"] and s.character.concentration == "shining smite"
    assert s.character.slots_left(2) == s.character.slots_max[1] - 1
    actions.drop_concentration(s)
    assert "outlined" not in ogre.flags


def test_ensnaring_strike_restrains_and_the_vines_hurt_each_turn():
    from quill import combat
    s, d = caster("ranger", 5, 20, 1, 20, *([3] * 6), 1)  # initiative, the hit and damage, then the save fails
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast ensnaring strike")
    commands.handle(s, d, "/attack ogre with longbow")
    assert "restrained" in ogre.conditions and s.character.concentration == "ensnaring strike"
    hp = ogre.hp
    d.rng.faces[:] = [4] + [1] * 20  # the vines' 1d6, then 1s: its attacks miss and its repeat save fails
    combat.monster_turn(s, d, ogre)
    assert ogre.hp == hp - 4 and "restrained" in ogre.conditions


def test_dimension_door_gets_you_out_of_reach():
    s, d = caster("wizard", 7, 20, 1, 1)
    gobs = fight(s, d, {"kind": "goblin warrior", "count": 2})
    events = commands.handle(s, d, "/cast dimension door").events
    assert all(g.range == "far" for g in gobs) and "500 feet" in texts(events)


def test_heal_restores_70_and_ends_poison_and_power_word_heal_restores_everything():
    from quill import actions
    s, d = caster("cleric", 11)
    s.character.hp = 1
    actions.set_condition(s, "poisoned", True)
    commands.handle(s, d, "/cast heal")
    assert s.character.hp == min(s.character.hp_max, 71) and "poisoned" not in s.character.conditions
    s, d = caster("cleric", 17)
    s.character.hp = 1
    commands.handle(s, d, "/cast power word heal")
    assert s.character.hp == s.character.hp_max


def test_mass_heal_shares_700_hp_and_regenerate_heals_each_turn():
    s, d = caster("cleric", 17)
    s.character.hp = 1
    commands.handle(s, d, "/cast mass heal")
    assert s.character.hp == s.character.hp_max
    s, d = caster("cleric", 13, *([4] * 4), 20, 1)
    s.character.hp = 1
    commands.handle(s, d, "/cast regenerate")
    healed = 1 + 4 * 4 + 15 + 2 + 7  # 4d8 + 15, and Disciple of Life (a Life cleric): 2 + the slot level
    assert s.character.hp == healed and "regenerate" in s.character.effects
    fight(s, d, {"kind": "goblin warrior", "range": "far"})
    assert s.character.hp == healed + 1  # its first turn


def test_the_dead_are_raised_in_the_story():
    s, d = caster("cleric", 9)
    events = commands.handle(s, d, "/cast raise dead").events
    assert "You cast" in texts(events) and s.character.slots_left(5) == s.character.slots_max[4] - 1


def test_barkskin_and_stoneskin():
    s, d = caster("druid", 7)
    s.character.armor = None
    commands.handle(s, d, "/cast barkskin")
    assert s.character.ac == 17
    commands.handle(s, d, "/cast stoneskin")
    assert {"bludgeoning", "piercing", "slashing"} <= set(s.character.resist)


def test_protection_from_energy_asks_which_type():
    s, d = caster("wizard", 5)
    assert "Pick one" in texts(commands.handle(s, d, "/cast protection from energy").events)
    commands.handle(s, d, "/cast protection from energy fire")
    assert "fire" in s.character.resist and s.character.guidance == "fire"
    from quill import actions
    actions.drop_concentration(s)
    assert "fire" not in s.character.resist


def test_death_ward_leaves_you_on_1_hp_once():
    from quill import actions
    s, d = caster("cleric", 7)
    commands.handle(s, d, "/cast death ward")
    actions.damage_player(s, d, s.character.hp + 5, "slashing")
    assert s.character.hp == 1 and "death ward" not in s.character.effects


def test_freedom_of_movement_and_mind_blank_block_conditions():
    from quill import actions
    s, d = caster("cleric", 7)
    commands.handle(s, d, "/cast freedom of movement")
    actions.set_condition(s, "restrained", True)
    assert "restrained" not in s.character.conditions
    w, d = caster("wizard", 15)
    commands.handle(w, d, "/cast mind blank")
    hp = w.character.hp
    actions.damage_player(w, d, 10, "psychic")
    actions.set_condition(w, "charmed", True)
    assert w.character.hp == hp and "charmed" not in w.character.conditions


def test_blur_and_foresight_give_attackers_disadvantage():
    from quill import combat
    s, d = caster("wizard", 3, 20, 1)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    commands.handle(s, d, "/cast blur")
    d.rng.faces[:] = [20, 1] + [1] * 10  # disadvantage keeps the 1
    events = combat.monster_turn(s, d, gob)
    assert "blur" in texts(events)


def test_greater_invisibility_lasts_through_your_attacks():
    s, d = caster("wizard", 7, 20, 1, 1, *([10] * 10))
    fight(s, d, {"kind": "goblin warrior", "count": 2, "range": "far"})  # (two: the fight goes on)
    commands.handle(s, d, "/cast greater invisibility")
    assert "invisible" in s.character.conditions
    s.encounter.slot_spell_cast = s.encounter.action_used = False
    commands.handle(s, d, "/cast fire bolt at goblin")
    assert "invisible" in s.character.conditions


def test_enhance_ability_gives_advantage_on_its_checks():
    from quill import actions
    s, d = caster("wizard", 3, 2, 18)
    commands.handle(s, d, "/cast enhance ability int")
    events, ok = actions.ability_check(s, d, "arcana", 15)
    assert "advantage" in texts(events) and ok


def test_magic_weapon_makes_your_weapon_plus_one_or_more():
    s, d = caster("paladin", 9)
    commands.handle(s, d, "/cast magic weapon level 3")
    assert s.character.enchanted == {"weapon": s.character.weapon, "bonus": 2}


def test_shillelagh_uses_your_spellcasting_ability_and_a_d8():
    s, d = caster("druid", 3, 20, 1, 15, 8)
    s.character.weapon = "quarterstaff"
    s.character.add_item("quarterstaff")
    fight(s, d, {"kind": "goblin warrior"})
    commands.handle(s, d, "/cast shillelagh")
    events = commands.handle(s, d, "/attack goblin").events
    assert "WIS +3" in texts(events) and "1d8" in texts(events)  # (force only when it hurts more)


def test_true_strike_attacks_with_your_weapon():
    s, d = caster("wizard", 5, 20, 1, 15, 4, 6)
    s.character.weapon = "dagger"
    s.character.add_item("dagger")
    fight(s, d, {"kind": "ogre"})
    events = commands.handle(s, d, "/cast true strike at ogre").events
    assert "INT" in texts(events) and "true strike" in texts(events) and s.encounter.action_used


def test_moonbeam_burns_at_the_end_of_its_turn_and_moves_without_a_slot():
    from quill import combat
    s, d = caster("druid", 3, 20, 1, 5, 5, 1)  # initiative, 2d10, then a failed save
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast moonbeam at ogre")
    assert ogre.hp == ogre.hp_max - 10 and ogre.flags["zoned"] == ["spell", "moonbeam"]
    slots = s.character.slots_left(2)
    ogre.conditions.append("paralyzed")  # (it stays put)
    d.rng.faces[:] = [1, 5, 5]  # its save at the end of its turn, then 2d10
    combat.monster_turn(s, d, ogre)
    assert ogre.hp == ogre.hp_max - 20
    s.encounter.action_used = s.encounter.slot_spell_cast = False
    events = commands.handle(s, d, "/cast moonbeam at ogre").events
    assert "move the beam" in texts(events) and s.character.slots_left(2) == slots


def test_web_restrains_at_the_start_of_a_turn_and_stinking_cloud_costs_the_turn():
    from quill import combat
    s, d = caster("wizard", 5, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    events = commands.handle(s, d, "/cast web at ogre").events
    assert "in the Web" in texts(events) and "restrained" not in ogre.conditions
    d.rng.faces[:] = [1] * 30
    combat.monster_turn(s, d, ogre)
    assert "restrained" in ogre.conditions and ogre.save_ends["restrained"][0] == "STR"
    s, d = caster("wizard", 5, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast stinking cloud at ogre")
    d.rng.faces[:] = [1] * 30
    events = combat.monster_turn(s, d, ogre)
    assert "loses its turn" in texts(events) and ogre.range == "far"


def test_flaming_sphere_rams_as_a_bonus_action_and_a_charging_enemy_leaves_a_cloud():
    s, d = caster("wizard", 3, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast flaming sphere at ogre")
    assert ogre.hp == ogre.hp_max  # (no damage until it ends a turn by it, or is rammed)
    s.encounter.action_used = True
    d.rng.faces[:] = [3, 3, 1]
    events = commands.handle(s, d, "/cast flaming sphere at ogre").events
    assert "roll the sphere" in texts(events) and ogre.hp == ogre.hp_max - 6 and s.encounter.bonus_used
    from quill import combat
    combat._charge(ogre)
    assert "zoned" not in ogre.flags


def test_wall_of_fire_burns_with_no_save_when_a_creature_ends_its_turn_there():
    from quill import combat
    s, d = caster("druid", 7, 20, 1, 1, 1, 1, 1, 1, 1)  # initiative, 5d8, then a failed DEX save
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast wall of fire at ogre")
    assert ogre.hp == ogre.hp_max - 5
    ogre.conditions.append("incapacitated")  # (it stays put)
    d.rng.faces[:] = [2] * 5  # no save this time: 5d8
    events = combat.monster_turn(s, d, ogre)
    assert ogre.hp == ogre.hp_max - 15 and "wall of fire sears" in texts(events)


def test_wall_of_thorns_pierces_then_slashes():
    from quill import combat
    s, d = caster("druid", 11, 20, 1, *([1] * 7), 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast wall of thorns at ogre")
    assert ogre.hp == ogre.hp_max - 7
    ogre.conditions.append("incapacitated")
    d.rng.faces[:] = [1] + [2] * 7  # a failed save, then 7d8
    events = combat.monster_turn(s, d, ogre)
    assert ogre.hp == ogre.hp_max - 21 and "Slashing" in texts(events)


def test_black_tentacles_hurt_and_restrain_on_a_failure():
    s, d = caster("wizard", 7, 20, 1, 2, 2, 2, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast black tentacles at ogre")
    assert ogre.hp == ogre.hp_max - 6 and "restrained" in ogre.conditions
    assert ogre.save_ends["restrained"][0] == "STR"


def test_spike_growth_hurts_a_creature_that_rushes_out_of_it():
    from quill import combat
    s, d = caster("druid", 3, 20, 1)
    wolf, = fight(s, d, {"kind": "wolf", "range": "far"})
    commands.handle(s, d, "/cast spike growth at wolf")
    assert wolf.hp == wolf.hp_max and wolf.flags["zoned"] == ["spell", "spike growth"]
    d.rng.faces[:] = [1, 1, 1, 1] + [1] * 20  # 4d4 as it crosses, then its attack misses
    events = combat.monster_turn(s, d, wolf)
    assert "spikes rip" in texts(events) and wolf.hp == wolf.hp_max - 4 and wolf.range == "close"


def test_sunbeam_blinds_until_your_next_turn_and_shines_again_without_a_slot():
    s, d = caster("cleric", 11, 20, 1, *([1] * 6), 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast sunbeam at ogre")
    assert ogre.hp == ogre.hp_max - 6 and "blinded" in ogre.conditions and ogre.timers["blinded"] == 1
    slots = s.character.slots_left(6)
    s.encounter.action_used = s.encounter.slot_spell_cast = False
    d.rng.faces[:] = [1] * 6 + [20]
    events = commands.handle(s, d, "/cast sunbeam at ogre").events
    assert "new line of sunlight" in texts(events) and s.character.slots_left(6) == slots


def test_heat_metal_burns_even_on_a_save_and_again_as_a_bonus_action():
    from quill import combat
    s, d = caster("bard", 3, 20, 1, 1, 1, 20)  # 2d8, then a successful save
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast heat metal at ogre")
    assert ogre.hp == ogre.hp_max - 2 and "red-hot" not in ogre.flags
    assert "heat metal" in combat._castable(s, "bonus") and "heat metal" not in combat._castable(s, "action")
    s.encounter.slot_spell_cast = False
    d.rng.faces[:] = [1, 1, 1]
    events = commands.handle(s, d, "/cast heat metal at ogre").events
    assert "sears again" in texts(events) and s.encounter.bonus_used
    assert ogre.hp == ogre.hp_max - 4 and "red-hot" in ogre.flags


def test_vampiric_touch_heals_you_half_the_damage():
    s, d = caster("wizard", 5, 20, 1, 19, 6, 6, 6)
    ogre, = fight(s, d, {"kind": "ogre"})
    s.character.hp -= 20
    hp = s.character.hp
    commands.handle(s, d, "/cast vampiric touch at ogre")
    assert ogre.hp == ogre.hp_max - 18 and s.character.hp == hp + 9


def test_flame_blade_appears_then_attacks_when_cast_again():
    s, d = caster("druid", 3, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    events = commands.handle(s, d, "/cast flame blade").events
    assert "blade of fire" in texts(events) and s.encounter.bonus_used and ogre.hp == ogre.hp_max
    d.rng.faces[:] = [19, 1, 1, 1]
    events = commands.handle(s, d, "/cast flame blade at ogre").events
    assert "swing the fiery blade" in texts(events)
    assert ogre.hp == ogre.hp_max - 3 - s.character.mod("WIS")


def test_arcane_sword_strikes_at_range():
    s, d = caster("wizard", 13, 20, 1, 19, 1, 1, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast arcane sword at ogre")
    assert ogre.hp == ogre.hp_max - 4 - s.character.mod("INT")


def test_acid_arrow_burns_again_at_the_end_of_its_next_turn_and_splashes_on_a_miss():
    from quill import combat
    s, d = caster("wizard", 3, 20, 1, 19, 1, 1, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast acid arrow at ogre")
    assert ogre.hp == ogre.hp_max - 4 and ogre.flags["acid_later"] == ["later", "2d4"]
    ogre.conditions.append("incapacitated")
    d.rng.faces[:] = [1, 1]
    events = combat.monster_turn(s, d, ogre)
    assert ogre.hp == ogre.hp_max - 6 and "acid burns" in texts(events) and "acid_later" not in ogre.flags
    s, d = caster("wizard", 3, 20, 1, 2, 2, 2, 2, 2)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast acid arrow at ogre")
    assert ogre.hp == ogre.hp_max - 4 and "acid_later" not in ogre.flags


def test_vitriolic_sphere_burns_again_only_those_who_fail():
    from quill import combat
    s, d = caster("wizard", 7, 20, 1, *([1] * 10), 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast vitriolic sphere at ogre")
    assert ogre.hp == ogre.hp_max - 10 and ogre.flags["acid_later"] == ["later", "5d4"]
    ogre.conditions.append("incapacitated")
    d.rng.faces[:] = [1] * 5
    combat.monster_turn(s, d, ogre)
    assert ogre.hp == ogre.hp_max - 15


def test_sleep_incapacitates_then_puts_to_sleep_and_damage_wakes_it():
    from quill import combat
    s, d = caster("wizard", 3, 20, 1, 1)  # initiative, then a failed WIS save
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast sleep at ogre")
    assert "incapacitated" in ogre.conditions and "drowsy" in ogre.flags
    d.rng.faces[:] = [1]  # it fails again at the end of its turn
    combat.monster_turn(s, d, ogre)
    assert "unconscious" in ogre.conditions
    combat.damage_monster(s, d, ogre, {"fire": 1})
    assert "unconscious" not in ogre.conditions and "incapacitated" not in ogre.conditions


def test_sleep_doesnt_touch_the_sleepless():
    s, d = caster("wizard", 3, 20, 1)
    zombie, = fight(s, d, {"kind": "zombie", "range": "far"})
    events = commands.handle(s, d, "/cast sleep at zombie").events
    assert "doesn't sleep" in texts(events) and "incapacitated" not in zombie.conditions


def test_color_spray_blinds_until_the_end_of_your_next_turn():
    from quill import combat
    s, d = caster("wizard", 3, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast color spray")
    assert "blinded" in ogre.conditions
    d.rng.faces[:] = [1] * 40  # (its attacks miss)
    combat.end_turn(s, d)
    assert "blinded" in ogre.conditions  # (still, through its turn and into yours)
    combat.end_turn(s, d)
    assert "blinded" not in ogre.conditions


def test_hypnotic_pattern_charms_until_damaged():
    from quill import combat
    s, d = caster("wizard", 5, 20, 1, 1, 1, 1)
    gobs = fight(s, d, {"kind": "goblin warrior", "count": 2, "range": "far"})
    commands.handle(s, d, "/cast hypnotic pattern")
    assert all("charmed" in g.conditions and "incapacitated" in g.conditions for g in gobs)
    combat.damage_monster(s, d, gobs[0], {"fire": 1})
    assert "charmed" not in gobs[0].conditions and "charmed" in gobs[1].conditions
    from quill import actions
    actions.drop_concentration(s)
    assert "incapacitated" not in gobs[1].conditions


def test_fear_makes_it_flee():
    from quill import combat
    s, d = caster("wizard", 5, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast fear at ogre")
    assert "frightened" in ogre.conditions
    d.rng.faces[:] = [1]  # its save at the end of its turn fails
    events = combat.monster_turn(s, d, ogre)
    assert "flees" in texts(events) and ogre.range == "far" and "frightened" in ogre.conditions


def test_slow_lowers_ac_and_dex_saves_and_allows_one_attack():
    from quill import combat
    s, d = caster("wizard", 5, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast slow at ogre")
    assert ogre.flags["slow"] == ["spell", "slow"] and ogre.reaction_used
    assert combat._ac_against(ogre)[0] == ogre.ac - 2
    assert combat._closing(ogre, False) == "dash"  # (half of 40 feet isn't enough to close and attack)


def test_bane_takes_a_d4_off_its_saves():
    from quill import combat
    s, d = caster("cleric", 3, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast bane at ogre")
    assert "baned" in ogre.flags
    d.rng.faces[:] = [10, 4]
    ev, ok = combat._monster_save(d, ogre, "WIS", 10)
    assert "1d4 [4]" in ev.text and not ok


def test_banishment_takes_it_out_of_the_fight_until_the_spell_ends():
    from quill import actions
    s, d = caster("cleric", 7, 20, 1, 1, 1)
    _, ogre = fight(s, d, {"kind": "ogre", "range": "far"}, {"kind": "goblin warrior", "range": "far"})
    commands.handle(s, d, "/cast banishment at ogre")
    assert ogre.status == "banished" and not ogre.active and s.encounter
    events = actions.drop_concentration(s)
    assert ogre.status == "active" and "reappears" in texts(events)


def test_a_fiend_banished_for_the_full_minute_is_gone_for_good():
    from quill import actions
    s, d = caster("cleric", 7, 20, 1, 1)
    imp, = fight(s, d, {"kind": "imp", "range": "far"})
    imp.resist_left = 0
    commands.handle(s, d, "/cast banishment at imp")
    assert imp.status == "banished" and s.encounter  # (the fight waits for it)
    events = actions.drop_concentration(s, expired=True)
    assert imp.status == "banished" and "doesn't come back" in texts(events)
    from quill import combat
    assert combat._check_end(s) and s.encounter is None  # (that's the fight won)


def test_confusion_rolls_its_turn():
    from quill import combat
    s, d = caster("wizard", 7, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast confusion at ogre")
    assert "confused" in ogre.flags
    d.rng.faces[:] = [4, 20]  # stands there; then it saves at the end of its turn
    events = combat.monster_turn(s, d, ogre)
    assert "bewildered" in texts(events) and "confused" not in ogre.flags


def test_cast_end_stops_concentrating_and_brings_a_banished_foe_back():
    s, d = caster("cleric", 7, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    events = commands.handle(s, d, "/cast banishment at ogre").events
    assert ogre.status == "banished" and "the fight waits" in texts(events) and s.encounter
    events = commands.handle(s, d, "/cast banishment end").events
    assert ogre.status == "active" and "reappears" in texts(events) and not s.character.concentration
    assert "aren't concentrating" in texts(commands.handle(s, d, "/cast end").events)


def test_power_word_stun_stuns_only_up_to_150_hp():
    s, d = caster("wizard", 15, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast power word stun at ogre")
    assert "stunned" in ogre.conditions and ogre.save_ends["stunned"][0] == "CON"
    s, d = caster("wizard", 15, 20, 1)
    giant, = fight(s, d, {"kind": "storm giant", "range": "far"})
    commands.handle(s, d, "/cast power word stun at storm giant")
    assert "stunned" not in giant.conditions and "rooted" in giant.flags


def test_power_word_kill_kills_up_to_100_hp_and_hurts_the_rest():
    s, d = caster("wizard", 17, 20, 1, 1)
    ogre, gob = fight(s, d, {"kind": "ogre", "range": "far"}, {"kind": "goblin warrior", "range": "far"})
    if ogre.kind != "ogre":
        ogre, gob = gob, ogre
    events = commands.handle(s, d, "/cast power word kill at ogre").events
    assert ogre.status == "dead" and "dies at your word" in texts(events)
    s, d = caster("wizard", 17, 20, 1, *([1] * 12))
    giant, = fight(s, d, {"kind": "storm giant", "range": "far"})
    commands.handle(s, d, "/cast power word kill at storm giant")
    assert giant.active and giant.hp == giant.hp_max - 12


def test_flesh_to_stone_petrifies_after_three_failed_saves():
    from quill import combat
    s, d = caster("wizard", 11, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast flesh to stone at ogre")
    assert "restrained" in ogre.conditions
    for _ in range(3):
        d.rng.faces[:] = [1]
        combat._tick(ogre, s, d)
    assert "petrified" in ogre.conditions and ogre.status == "petrified" and s.encounter is not None
    assert combat._check_end(s) and s.encounter is None  # (the fight's won)


def test_flesh_to_stone_ends_after_three_successes():
    from quill import combat
    s, d = caster("wizard", 11, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast flesh to stone at ogre")
    for _ in range(3):
        d.rng.faces[:] = [20]
        combat._tick(ogre, s, d)
    assert "restrained" not in ogre.conditions and not s.character.concentration


def test_eyebite_asks_for_an_effect_and_puts_to_sleep():
    s, d = caster("wizard", 11, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    assert "Pick an effect" in texts(commands.handle(s, d, "/cast eyebite at ogre").events)
    commands.handle(s, d, "/cast eyebite asleep at ogre")
    assert "unconscious" in ogre.conditions
    from quill import combat
    combat.damage_monster(s, d, ogre, {"fire": 1})
    assert "unconscious" not in ogre.conditions


def test_eyebite_cant_try_again_on_one_that_resisted():
    s, d = caster("wizard", 11, 20, 1, 20)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast eyebite sickened at ogre")
    assert "poisoned" not in ogre.conditions
    s.encounter.action_used = False
    assert "already resisted" in texts(commands.handle(s, d, "/cast eyebite sickened at ogre").events)


def test_phantasmal_killer_hurts_again_on_each_failed_save():
    from quill import combat
    s, d = caster("wizard", 7, 20, 1, *([1] * 4), 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast phantasmal killer at ogre")
    assert ogre.hp == ogre.hp_max - 4 and "haunted" in ogre.flags
    d.rng.faces[:] = [1] + [2] * 4
    combat._tick(ogre, s, d)
    assert ogre.hp == ogre.hp_max - 12
    d.rng.faces[:] = [20]
    combat._tick(ogre, s, d)
    assert "haunted" not in ogre.flags and not s.character.concentration


def test_dominate_person_turns_an_enemy_to_your_side_until_hurt():
    from quill import combat
    s, d = caster("wizard", 9, 20, 1, 1, 1, 1)  # (Advantage on its save: two dice)
    bandit, gob = fight(s, d, {"kind": "bandit", "range": "far"}, {"kind": "goblin warrior", "range": "far"})
    if bandit.kind != "bandit":
        bandit, gob = gob, bandit
    events = commands.handle(s, d, "/cast dominate person at bandit").events
    assert bandit.ally and "charmed" in bandit.conditions and "fights for you" in texts(events)
    assert bandit not in s.encounter.enemies() and s.encounter  # (the goblin's still fighting)
    d.rng.faces[:] = [15, 1, 20]  # the goblin hits it (lightly), and it saves
    events = combat._monster_attack_ally(s, d, gob, gob.attacks[0], 0, bandit)
    assert not bandit.ally and "breaks free" in texts(events)


def test_dominate_beast_only_works_on_beasts():
    s, d = caster("druid", 7, 20, 1)
    fight(s, d, {"kind": "ogre", "range": "far"})
    assert "only works on beasts" in texts(commands.handle(s, d, "/cast dominate beast at ogre").events)


def test_irresistible_dance_makes_it_dance_and_easy_to_hit():
    from quill import combat
    s, d = caster("wizard", 11, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast irresistible dance at ogre")
    assert "dancing" in ogre.flags and combat._outlined(ogre) and combat._closing(ogre, False) is None
    d.rng.faces[:] = [20]
    events = combat.monster_turn(s, d, ogre)
    assert "stops dancing" in texts(events) and "dancing" not in ogre.flags


def test_a_dominated_creature_turns_on_you_when_the_spell_ends():
    from quill import actions
    s, d = caster("wizard", 9, 20, 1, 1, 1, 1)
    foes = fight(s, d, {"kind": "bandit", "range": "far"}, {"kind": "goblin warrior", "range": "far"})
    bandit = next(e for e in foes if e.kind == "bandit")
    commands.handle(s, d, "/cast dominate person at bandit")
    assert bandit.ally and s.encounter  # (the goblin fights on)
    events = actions.drop_concentration(s)
    assert not bandit.ally and "charmed" not in bandit.conditions and "turns on you" in texts(events)


def test_haste_gives_ac_dex_advantage_and_one_more_attack_then_lethargy():
    from quill import actions
    s, d = caster("wizard", 5, 20, 1)
    fight(s, d, {"kind": "ogre"})
    ac = s.character.ac
    commands.handle(s, d, "/cast haste")
    assert s.character.ac == ac + 2
    enc = s.encounter
    enc.haste_action = True  # (from the start of your next turn)
    assert actions.spend(s, "attack") is None  # (the action's already gone on the spell: Haste's own action)
    assert enc.attacks_left == 0 and actions.spend(s, "attack")
    actions.drop_concentration(s)
    assert "incapacitated" in s.character.conditions


def test_mirror_image_duplicates_take_hits():
    from quill import combat
    s, d = caster("wizard", 3, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast mirror image")
    assert s.character.images == 3
    hp = s.character.hp
    d.rng.faces[:] = [20, 5, 1, 1]  # a hit (a crit), then 3d6: one 3+
    events = combat._monster_attack(s, d, ogre, ogre.attacks[0])
    assert s.character.hp == hp and s.character.images == 2 and "shatters one of your duplicates" in texts(events)


def test_blink_takes_you_out_of_reach_until_your_turn():
    from quill import combat
    s, d = caster("wizard", 5, 20, 1)
    fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast blink")
    d.rng.faces[:] = [6] + [10] * 20  # the d6 at the end of your turn, then whatever the ogre rolls
    hp = s.character.hp
    events = combat.end_turn(s, d)
    assert "Ethereal Plane" in texts(events) and s.character.hp == hp
    assert "ethereal" not in s.character.effects  # (back at the start of your turn)


def test_fire_shield_burns_a_melee_attacker_and_resists():
    from quill import combat
    s, d = caster("wizard", 7, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast fire shield warm")
    assert "cold" in s.character.resist
    d.rng.faces[:] = [19, 1, 1, 4, 4]  # its hit, 2d8 damage, then the shield's 2d8
    combat._monster_attack(s, d, ogre, ogre.attacks[0])
    assert ogre.hp == ogre.hp_max - 8


def test_holy_aura_blinds_an_undead_that_hits_you():
    from quill import combat
    s, d = caster("cleric", 15, 20, 1)
    wight, = fight(s, d, {"kind": "wight"})
    commands.handle(s, d, "/cast holy aura")
    atk = next(a for a in wight.attacks if not a.get("ranged"))
    d.rng.faces[:] = [20, 20, 1, 1, 1, 1, 20, 20, 1]  # a hit, damage, your concentration save, its CON save
    combat._monster_attack(s, d, wight, atk)
    assert "blinded" in wight.conditions


def test_resistance_takes_a_d4_off_once_a_turn():
    from quill import actions
    s, d = caster("cleric", 3, 20, 1)
    fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast resistance fire")
    hp = s.character.hp
    d.rng.faces[:] = [3]
    actions.damage_player(s, d, 5, "fire")
    assert s.character.hp == hp - 2
    actions.damage_player(s, d, 5, "fire")
    assert s.character.hp == hp - 7  # (only once a turn)


def test_beacon_of_hope_maximises_healing():
    s, d = caster("cleric", 5, 20, 1)
    fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast beacon of hope")
    s.character.hp = 1
    s.encounter.slot_spell_cast = False
    s.encounter.bonus_used = False
    events = commands.handle(s, d, "/cast healing word").events
    assert "Beacon of Hope: 2d4 at its most" in texts(events) and s.character.hp == 1 + 8 + 7  # (WIS 4, Life 3)


def test_expeditious_retreat_dashes_as_a_bonus_action():
    s, d = caster("wizard", 3, 20, 1)
    fight(s, d, {"kind": "ogre", "range": "far"})
    moves = s.encounter.moves_left
    commands.handle(s, d, "/cast expeditious retreat")
    assert s.encounter.moves_left == moves + 1
    s.encounter.bonus_used = False
    events = commands.handle(s, d, "/dash").events
    assert "Expeditious Retreat" in texts(events) and not s.encounter.action_used


def test_greater_restoration_lifts_exhaustion_and_drained_max_hp():
    s, d = caster("cleric", 9)
    s.character.exhaustion = 2
    commands.handle(s, d, "/cast greater restoration exhaustion")
    assert s.character.exhaustion == 1
    s.character.hp_max -= 7
    s.character.drained = 7
    s.character.slots_used = [0] * 9
    commands.handle(s, d, "/cast greater restoration drained")
    assert s.character.drained == 0


def test_harm_lowers_max_hp():
    s, d = caster("cleric", 11, 20, 1, *([2] * 14), 1)
    ogre, = fight(s, d, {"kind": "storm giant", "range": "far"})
    commands.handle(s, d, "/cast harm at storm giant")
    assert ogre.hp_max < 230 and ogre.hp == ogre.hp_max


def test_ice_knife_bursts_hit_or_miss():
    s, d = caster("wizard", 3, 20, 1, 2, 3, 3, 1)  # a miss, then 2d6 cold, then its failed save
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    events = commands.handle(s, d, "/cast ice knife at ogre").events
    assert "shard explodes" in texts(events) and ogre.hp == ogre.hp_max - 6


def test_sorcerous_burst_explodes_on_an_8():
    s, d = caster("sorcerer", 1, 20, 1, 15, 8, 3)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    events = commands.handle(s, d, "/cast sorcerous burst at ogre").events
    assert "explodes" in texts(events) and ogre.hp == ogre.hp_max - 11


def test_conjure_animals_tears_at_an_enemy_in_reach():
    from quill import combat
    s, d = caster("druid", 5, 20, 1, 2, 2, 2, 1)  # initiative, then 3d10 and its failed save as you cast
    ogre, = fight(s, d, {"kind": "ogre"})
    events = commands.handle(s, d, "/cast conjure animals").events
    assert "spirit pack tears" in texts(events) and ogre.hp == ogre.hp_max - 6
    d.rng.faces[:] = [5, 5, 5, 20]  # next turn: 3d10, and it saves (no damage)
    ogre.flags.pop("guarded")
    combat._spirit_guardians(s, d, ogre)
    assert ogre.hp == ogre.hp_max - 6


def test_spirit_guardians_still_works():
    s, d = caster("cleric", 5, 20, 1, 2, 2, 2, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    events = commands.handle(s, d, "/cast spirit guardians").events
    assert "guardian spirits strike" in texts(events) and ogre.hp == ogre.hp_max - 6


def test_conjure_woodland_beings_lets_you_disengage_as_a_bonus_action():
    s, d = caster("druid", 7, 20, 1, 1, 1, 1, 1, 1, 20)
    fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast conjure woodland beings")
    events = commands.handle(s, d, "/disengage").events
    assert "Conjure Woodland Beings" in texts(events) and s.encounter.bonus_used


def test_conjure_minor_elementals_adds_2d8_to_your_hits_in_reach():
    s, d = caster("druid", 7, 20, 1)
    fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast conjure minor elementals")
    s.encounter.action_used = False
    d.rng.faces[:] = [19, 1, 1, 1]  # your hit, your weapon die, then 2d8
    events = commands.handle(s, d, "/attack ogre").events
    assert "minor elementals" in texts(events)


def test_conjure_elemental_engulfs_and_grinds_each_turn():
    from quill import combat
    s, d = caster("wizard", 9, 20, 1, *([1] * 8), 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast conjure elemental at ogre")
    assert "restrained" in ogre.conditions and ogre.hp == ogre.hp_max - 8
    d.rng.faces[:] = [1] + [1] * 4 + [1] * 10  # its save at the start of its turn fails: 4d8
    combat.monster_turn(s, d, ogre)
    assert ogre.hp == ogre.hp_max - 12


def test_conjure_fey_strikes_and_frightens():
    s, d = caster("druid", 11, 20, 1, 19, 1, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast conjure fey at ogre")
    assert "frightened" in ogre.conditions and ogre.hp == ogre.hp_max - 3 - s.character.mod("WIS")


def test_conjure_celestial_sears_or_heals():
    s, d = caster("cleric", 13, 20, 1, *([1] * 6), 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    assert "Pick an effect" in texts(commands.handle(s, d, "/cast conjure celestial at ogre").events)
    commands.handle(s, d, "/cast conjure celestial searing at ogre")
    assert ogre.hp == ogre.hp_max - 6 and ogre.flags["zoned"] == ["spell", "conjure celestial"]
    s, d = caster("cleric", 13)
    s.character.hp = 1
    d.rng.faces[:] = [1] * 4
    commands.handle(s, d, "/cast conjure celestial healing")
    assert s.character.hp > 1


def test_a_heal_word_isnt_taken_for_a_mode():
    s, d = caster("cleric", 5)
    s.character.hp = 1
    d.rng.faces[:] = [1, 1]
    events = commands.handle(s, d, "/cast healing word").events
    assert "Healing Word" in texts(events) and s.character.hp > 1


def test_guardian_of_faith_vanishes_after_60_damage():
    from quill import combat
    s, d = caster("cleric", 7, 20, 1, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast guardian of faith")
    assert ogre.hp == ogre.hp_max - 20 and s.character.choices["guardian of faith"] == 40
    for _ in range(2):
        ogre.flags.pop("guarded")
        ogre.hp = ogre.hp_max
        d.rng.faces[:] = [1]
        combat._spirit_guardians(s, d, ogre)
    assert "guardian of faith" not in s.character.effects


def test_faithful_hound_bites_at_the_start_of_your_turn():
    from quill import combat
    s, d = caster("wizard", 7, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast faithful hound")
    d.rng.faces[:] = [1, 2, 2, 2, 2]
    events = combat._hound(s, d)
    assert "phantom hound" in texts(events) and ogre.hp == ogre.hp_max - 8


def test_arcane_hand_strikes_again_as_a_bonus_action():
    s, d = caster("wizard", 9, 20, 1, 19, *([1] * 5))
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    commands.handle(s, d, "/cast arcane hand at ogre")
    assert ogre.hp == ogre.hp_max - 5
    d.rng.faces[:] = [19] + [1] * 5
    events = commands.handle(s, d, "/cast arcane hand at ogre").events
    assert "hand strikes again" in texts(events) and s.encounter.bonus_used and ogre.hp == ogre.hp_max - 10


def test_giant_insect_fights_right_after_you_and_vanishes_with_the_spell():
    from quill import actions, combat
    s, d = caster("druid", 7, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    events = commands.handle(s, d, "/cast giant insect spider").events
    spider = next(a for a in s.encounter.allies() if a.name == "Giant Spider")
    order = [c.id for c in s.encounter.combatants]
    assert order.index(spider.id) == order.index("player") + 1 and "at your command" in texts(events)
    assert spider.ac == 15 and spider.hp == 30 and spider.multiattack == 2
    d.rng.faces[:] = [19, 1, 1, 19, 1, 1]  # two Poison Jabs that hit
    combat.ally_turn(s, d, spider)
    assert ogre.hp == ogre.hp_max - 2 * (1 + 3 + 4 + 1)
    actions.drop_concentration(s)
    assert spider.status == "gone" and not s.character.summons


def test_summon_dragon_breathes_and_shares_its_resistance():
    from quill import combat
    s, d = caster("wizard", 9, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast summon dragon cold")
    assert "cold" in s.character.resist
    spirit = next(a for a in s.encounter.allies() if a.name == "Draconic Spirit")
    d.rng.faces[:] = [1, 1, 3, 3, 1]  # two Rends miss, a 2d6 breath, and the ogre fails its save
    events = combat.ally_turn(s, d, spirit)
    assert "breathes cold" in texts(events) and ogre.hp == ogre.hp_max - 6


def test_a_summoned_creature_joins_the_next_fight_and_keeps_its_wounds():
    s, d = caster("druid", 7)
    commands.handle(s, d, "/cast giant insect wasp")
    s.character.summons[0]["hp"] = 12
    d.rng.faces[:] = [20, 1]
    fight(s, d, {"kind": "ogre"})
    wasp = next(a for a in s.encounter.allies() if a.name == "Giant Wasp")
    assert wasp.hp == 12 and wasp.fly == 40


def test_a_summoned_creature_at_0_hp_is_destroyed_not_down():
    from quill import combat
    s, d = caster("druid", 7, 20, 1)
    ogre, gob = fight(s, d, {"kind": "ogre"}, {"kind": "goblin warrior"})
    commands.handle(s, d, "/cast giant insect spider")
    spider = next(a for a in s.encounter.allies() if a.name == "Giant Spider")
    spider.hp = 1
    d.rng.faces[:] = [19, 6, 6]
    combat._monster_attack_ally(s, d, ogre if ogre.kind == "ogre" else gob, (ogre if ogre.kind == "ogre" else
                                                                             gob).attacks[0], 0, spider)
    assert spider.status == "dead" and not s.character.summons


def test_animate_objects_makes_one_per_point_of_your_modifier():
    s, d = caster("wizard", 9, 20, 1)
    fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast animate objects")
    objects = [a for a in s.encounter.allies() if a.name.startswith("Animated Object")]
    assert len(objects) == s.character.mod("INT") and all(o.hp == 10 and o.ac == 15 for o in objects)


def test_animate_dead_serves_for_24_hours():
    from quill import actions
    s, d = caster("wizard", 5)
    commands.handle(s, d, "/cast animate dead zombie")
    assert [e["name"] for e in s.character.summons] == ["Zombie"]
    s.advance(24 * 60)
    events = actions.expire_spells(s)
    assert not s.character.summons and "stop" in texts(events)


def test_animate_dead_with_a_higher_slot_makes_more():
    s, d = caster("wizard", 9)
    commands.handle(s, d, "/cast animate dead skeleton level 5")
    assert len(s.character.summons) == 5


def test_create_undead_raises_three_ghouls():
    s, d = caster("cleric", 11)
    commands.handle(s, d, "/cast create undead")
    assert [e["kind"] for e in s.character.summons] == ["ghoul"] * 3


def test_the_gm_is_told_about_summoned_creatures():
    s, d = caster("wizard", 5)
    commands.handle(s, d, "/cast animate dead skeleton")
    assert "Summoned, obeying the PC: Skeleton (animate dead" in s.summary_for_gm()


def test_polymorph_turns_an_enemy_into_a_frog_until_its_hp_run_out():
    s, d = caster("wizard", 7, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]  # the ogre fails its WIS save
    events = commands.handle(s, d, "/cast polymorph at ogre").events
    assert "becomes a frog" in texts(events)
    assert ogre.ac == 11 and ogre.temp_hp == 1 and ogre.attacks[0]["damage"] == "1" and ogre.hp == ogre.hp_max
    from quill import combat
    combat.damage_monster(s, d, ogre, {"fire": 5})
    assert ogre.attacks[0]["name"] == "Greatclub" and not ogre.true_form and ogre.hp == ogre.hp_max - 4
    assert s.character.concentration is None


def test_polymorph_is_resisted_on_a_save_and_picks_a_named_beast():
    s, d = caster("wizard", 7, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [20]
    commands.handle(s, d, "/cast polymorph at ogre into rat")
    assert not ogre.true_form
    s.character.slots_used = [0] * 9
    s.encounter.action_used = False
    s.encounter.slot_spell_cast = False
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast polymorph at ogre into rat")
    assert ogre.true_form["form"] == "rat" and ogre.ac == 10


def test_polymorph_ends_when_you_stop_concentrating():
    from quill import actions
    s, d = caster("wizard", 7, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast polymorph at ogre")
    actions.drop_concentration(s)
    assert ogre.attacks[0]["name"] == "Greatclub" and not ogre.temp_hp and "polymorphed" not in ogre.flags


def test_polymorph_on_yourself_gives_a_beasts_body_and_no_spells():
    s, d = caster("wizard", 7)
    events = commands.handle(s, d, "/cast polymorph me into brown bear").events
    ch = s.character
    assert ch.form == "brown bear" and ch.temp_hp == 22 and ch.ac == 11 and "No spells" in texts(events)
    assert "can't cast spells" in texts(commands.handle(s, d, "/cast fire bolt").events)
    commands.handle(s, d, "/cast end")
    assert not ch.form and ch.temp_hp == 0


def test_polymorph_on_yourself_ends_when_the_beasts_hp_are_gone():
    from quill import actions
    s, d = caster("wizard", 7)
    commands.handle(s, d, "/cast polymorph me into brown bear")
    actions.damage_player(s, d, 30, "slashing")
    assert not s.character.form and s.character.concentration is None


def test_shapechange_keeps_your_spells():
    s, d = caster("wizard", 17)
    commands.handle(s, d, "/cast shapechange into hill giant")
    assert s.character.form == "hill giant" and not s.character.form_mute


def test_shapechange_refuses_undead_and_too_strong_forms():
    s, d = caster("wizard", 17)
    assert "can't become" in texts(commands.handle(s, d, "/cast shapechange into zombie").events)
    assert not s.character.form


def test_animal_shapes_lasts_a_day_and_ends_as_a_bonus_action():
    s, d = caster("druid", 15)
    assert "can't become" in texts(commands.handle(s, d, "/cast animal shapes into giant elk").events)  # (Huge)
    commands.handle(s, d, "/cast animal shapes into brown bear")
    ch = s.character
    assert ch.form == "brown bear" and ch.concentration is None
    commands.handle(s, d, "/cast animal shapes end")
    assert not ch.form


def test_true_polymorph_turns_an_object_into_an_ally():
    s, d = caster("wizard", 17, 20, 1)
    fight(s, d, {"kind": "goblin warrior"})
    commands.handle(s, d, "/cast true polymorph object into an ogre")
    assert any(a.name == "Ogre" and "summoned" in a.flags for a in s.encounter.allies())


def test_a_form_attacks_with_the_monsters_bite_and_its_extra_damage():
    s, d = caster("druid", 15, 20, 1)
    fight(s, d, {"kind": "goblin warrior"})
    commands.handle(s, d, "/cast animal shapes into giant spider")
    s.encounter.action_used = False
    d.rng.faces[:] = [19, 4, 4, 4]
    events = commands.handle(s, d, "/attack goblin").events
    assert "Bite" in texts(events) and "poison" in texts(events)


def test_wall_of_force_shuts_away_the_enemies_at_a_distance_and_ends_the_fight_if_none_are_left():
    s, d = caster("wizard", 9, 20, 1, 1)
    a, b = fight(s, d, {"kind": "goblin warrior"}, {"kind": "goblin warrior"})
    for g in (a, b):
        g.range = "far"
    events = commands.handle(s, d, "/cast wall of force").events
    assert a.status == b.status == "walled off" and "sealed behind your wall" in texts(events)
    assert s.encounter is None


def test_a_wall_lets_its_enemies_back_when_concentration_ends():
    from quill import actions
    s, d = caster("wizard", 9, 20, 1, 1)
    ogre, _gob = sorted(fight(s, d, {"kind": "ogre"}, {"kind": "goblin warrior"}), key=lambda c: c.kind != "ogre")
    commands.handle(s, d, "/cast wall of force at ogre")
    assert ogre.status == "walled off" and s.encounter
    events = actions.drop_concentration(s)
    assert ogre.status == "active" and "can reach you again" in texts(events)


def test_wall_of_stone_gives_one_beside_you_a_save_and_can_be_battered_through():
    from quill import combat
    s, d = caster("wizard", 9, 20, 1, 1)
    ogre, _gob = sorted(fight(s, d, {"kind": "ogre"}, {"kind": "goblin warrior"}), key=lambda c: c.kind != "ogre")
    d.rng.faces[:] = [1]  # the ogre (beside you) fails its DEX save
    commands.handle(s, d, "/cast wall of stone at ogre")
    assert ogre.status == "walled off" and s.character.choices[f"wall:{ogre.id}"] == 180
    s.character.choices[f"wall:{ogre.id}"] = 5
    events = combat._break_walls(s, d)
    assert ogre.status == "active" and ogre.range == "far" and "smashes through" in texts(events)


def test_wall_of_ice_hurts_those_it_cuts_through():
    s, d = caster("wizard", 11, 20, 1, 1)
    ogre, _gob = sorted(fight(s, d, {"kind": "ogre"}, {"kind": "goblin warrior"}), key=lambda c: c.kind != "ogre")
    d.rng.faces[:] = [3] * 10 + [1]  # 30 cold, and the ogre fails its save
    commands.handle(s, d, "/cast wall of ice at ogre")
    assert ogre.hp == ogre.hp_max - 30 and ogre.status == "walled off"


def test_resilient_sphere_holds_one_and_a_save_keeps_it_out():
    s, d = caster("wizard", 9, 20, 1, 1)
    _ogre, gob = sorted(fight(s, d, {"kind": "ogre"}, {"kind": "goblin warrior"}), key=lambda c: c.kind != "ogre")
    assert "one creature" in texts(commands.handle(s, d, "/cast resilient sphere at ogre and goblin").events)
    d.rng.faces[:] = [20]
    commands.handle(s, d, "/cast resilient sphere at goblin")
    assert gob.status == "active"


def test_wind_wall_blows_arrows_aside():
    from quill import combat
    s, d = caster("druid", 5, 20, 1)
    archer, = fight(s, d, {"kind": "bandit"})
    archer.range = "far"
    d.rng.faces[:] = [1, 1, 1, 1, 20]  # a weak gust, and the bandit saves
    commands.handle(s, d, "/cast wind wall at bandit")
    assert archer.active
    bow = next(a for a in archer.attacks if a.get("ranged"))
    hp = s.character.hp
    events = combat._monster_attack(s, d, archer, bow)
    assert "Wind Wall" in texts(events) and s.character.hp == hp


def test_telekinesis_restrains_and_can_grip_again_without_a_slot():
    s, d = caster("wizard", 9, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast telekinesis at ogre")
    assert "restrained" in ogre.conditions
    used = list(s.character.slots_used)
    s.encounter.action_used = False
    s.encounter.slot_spell_cast = False
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast telekinesis at ogre")
    assert s.character.slots_used == used


def test_levitate_lifts_an_enemy_out_of_reach_until_the_spell_ends():
    from quill import actions, rules
    s, d = caster("wizard", 5, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast levitate at ogre")
    assert "floating" in ogre.conditions and ogre.range == "far" and rules.cannot_move(ogre.conditions)
    actions.drop_concentration(s)
    assert "floating" not in ogre.conditions and ogre.hp == ogre.hp_max


def test_reverse_gravity_drops_them_when_it_ends():
    from quill import actions
    s, d = caster("wizard", 13, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast reverse gravity at ogre")
    assert "floating" in ogre.conditions
    actions.drop_concentration(s)
    assert ogre.hp < ogre.hp_max and "prone" in ogre.conditions


def test_gust_of_wind_pushes_out_of_reach():
    s, d = caster("wizard", 5, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast gust of wind at ogre")
    assert ogre.range == "far"


def test_earthquake_knocks_prone_and_breaks_concentration():
    s, d = caster("cleric", 15, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    ogre.concentrating = "something"
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast earthquake at ogre")
    assert "prone" in ogre.conditions and not ogre.concentrating


def test_storm_of_vengeance_rains_acid_on_your_next_turn():
    from quill import combat
    s, d = caster("druid", 17, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    ogre.hp = ogre.hp_max = 200
    d.rng.faces[:] = [1, 1, 1]  # 2 thunder, a failed save
    commands.handle(s, d, "/cast storm of vengeance at ogre")
    assert "deafened" in ogre.conditions and ogre.hp == 198
    d.rng.faces[:] = [2, 2, 2, 2]
    events = combat._storm(s, d)
    assert "Acid rain" in texts(events) and ogre.hp == 190
    assert combat._blown_aside(s, False, "longbow")


def test_enlarge_makes_you_bigger_and_stronger():
    s, d = caster("wizard", 5)
    commands.handle(s, d, "/cast enlarge")
    ch = s.character
    assert ch.concentration == "enlarge/reduce" and ch.size == "medium"  # (a gnome: Small to Medium)


def test_reduce_shrinks_an_enemy_and_its_blows():
    from quill import actions, combat
    s, d = caster("wizard", 5, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast reduce at ogre")
    assert ogre.size == "medium" and "reduced" in ogre.flags
    hp = s.character.hp
    d.rng.faces[:] = [19, 1, 1, 4]  # a hit for 1 + 1 + 4 = 6, less 4
    combat._monster_attack(s, d, ogre, ogre.attacks[0])
    assert hp - s.character.hp == 2
    actions.drop_concentration(s)
    assert ogre.size == "large"


def test_bestow_curse_withers_dreads_and_needs_a_touch():
    from quill import combat
    s, d = caster("wizard", 9, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    ogre.range = "far"
    events = commands.handle(s, d, "/cast bestow curse wither at ogre").events
    assert "out of reach" in texts(events)
    ogre.range = "close"
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast bestow curse wither at ogre")
    assert "curse:wither" in ogre.flags and s.character.concentration == "bestow curse"
    assert any(p["label"] == "your curse" for p in combat._on_hit_extras(s, ogre, {}, None, weapon=False))


def test_bestow_curse_on_an_ability_and_without_concentration_from_a_level_5_slot():
    from quill import combat
    s, d = caster("wizard", 9, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast bestow curse wis at ogre level 5")
    assert "curse:wis" in ogre.flags and s.character.concentration is None
    d.rng.faces[:] = [20, 1]  # Disadvantage: the 1 counts
    _, ok = combat._monster_save(d, ogre, "WIS", 5)
    assert not ok


def test_bestow_curse_dodge_and_dread():
    from quill import combat
    s, d = caster("wizard", 9, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    ogre.flags["curse:dodge"] = ["spell", "bestow curse"]
    d.rng.faces[:] = [1]
    events = combat.monster_turn(s, d, ogre)
    assert "dodging" in texts(events) and combat._outlined(ogre) == -1
    ogre.flags["curse:dread"] = ["spell", "bestow curse"]
    d.rng.faces[:] = [20, 1, 1, 1, 1]
    events = combat._monster_attack(s, d, ogre, ogre.attacks[0])
    assert "your curse" in texts(events)


def test_contagion_sickens_until_three_saves():
    from quill import combat
    s, d = caster("cleric", 9, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1] * 12  # 11d8, then a failed save
    commands.handle(s, d, "/cast contagion wis at ogre")
    assert ogre.hp == ogre.hp_max - 11 and "poisoned" in ogre.conditions and "curse:wis" in ogre.flags
    for _ in range(3):
        d.rng.faces[:] = [20]
        combat._tick(ogre, s, d)
    assert "poisoned" not in ogre.conditions and "curse:wis" not in ogre.flags


def test_befuddlement_stops_its_spells():
    from quill import combat
    s, d = caster("wizard", 15, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1] * 11
    commands.handle(s, d, "/cast befuddlement at ogre")
    assert ogre.hp == ogre.hp_max - 10 and combat._spent(ogre, {"name": "Fireball", "spell": True})


def test_calm_emotions_calms_humanoids_until_one_is_hurt():
    from quill import combat
    s, d = caster("cleric", 3, 20, 1, 1, 1)
    b1, b2, _ogre = fight(s, d, {"kind": "bandit", "count": 2}, {"kind": "ogre"})
    d.rng.faces[:] = [1, 1]
    events = commands.handle(s, d, "/cast calm emotions").events
    assert "calmed" in b1.flags and "calmed" in b2.flags and "isn't a humanoid" in texts(events)
    assert "stands back" in texts(combat.monster_turn(s, d, b1))
    combat.damage_monster(s, d, b2, {"fire": 1})
    assert "calmed" not in b1.flags and "calmed" not in b2.flags


def test_calm_emotions_soothes_you():
    from quill import actions
    s, d = caster("cleric", 3)
    actions.set_condition(s, "frightened", True)
    commands.handle(s, d, "/cast calm emotions soothe")
    assert "frightened" not in s.character.conditions
    actions.set_condition(s, "charmed", True)
    assert "charmed" not in s.character.conditions


def test_compulsion_walks_them_away():
    from quill import combat
    s, d = caster("bard", 7, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    commands.handle(s, d, "/cast compulsion at ogre")
    assert "charmed" in ogre.conditions
    d.rng.faces[:] = [1]
    events = combat.monster_turn(s, d, ogre)
    assert ogre.range == "far" and "walks away" in texts(events) and "charmed" in ogre.conditions


def test_mass_suggestion_stops_them_until_hurt():
    from quill import combat
    s, d = caster("wizard", 11, 20, 1, 1)
    b1, b2 = fight(s, d, {"kind": "bandit", "count": 2})
    d.rng.faces[:] = [1, 1]
    commands.handle(s, d, "/cast mass suggestion")
    assert all("incapacitated" in b.conditions and "charmed" in b.conditions for b in (b1, b2))
    assert s.character.concentration is None
    combat.damage_monster(s, d, b1, {"fire": 1})
    assert "charmed" not in b1.conditions and "charmed" in b2.conditions


def test_divine_word_kills_the_weak_stuns_others_and_sends_fiends_home():
    s, d = caster("cleric", 13, 20, 1, 1, 1)
    foes = {e.kind: e for e in fight(s, d, {"kind": "bandit"}, {"kind": "ogre"}, {"kind": "imp"})}
    bandit, ogre, imp = foes["bandit"], foes["ogre"], foes["imp"]
    ogre.hp = 25
    d.rng.faces[:] = [1] * 6
    commands.handle(s, d, "/cast divine word")
    assert bandit.status == "dead" and imp.status == "banished" and s.encounter.bonus_used
    assert all(c in ogre.conditions for c in ("blinded", "deafened", "stunned"))


def test_weird_frightens_and_hurts_again_until_saved():
    from quill import combat
    s, d = caster("wizard", 17, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    ogre.hp = ogre.hp_max = 200
    d.rng.faces[:] = [1] * 11
    commands.handle(s, d, "/cast weird at ogre")
    assert ogre.hp == 190 and "frightened" in ogre.conditions
    d.rng.faces[:] = [1] * 6  # a failed save, 5d10
    combat._tick(ogre, s, d)
    assert ogre.hp == 185
    ogre.save_ends["frightened"][1] = 10  # (a DC it can beat)
    d.rng.faces[:] = [20]
    combat._tick(ogre, s, d)
    assert "frightened" not in ogre.conditions and s.character.concentration == "weird"


def test_phantasmal_force_hurts_each_turn_until_seen_through():
    from quill import combat
    s, d = caster("wizard", 3, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1, 1, 1]  # 2d8, a failed save
    commands.handle(s, d, "/cast phantasmal force at ogre")
    assert ogre.hp == ogre.hp_max - 2 and "phantasm" in ogre.flags
    d.rng.faces[:] = [3, 3]
    combat._phantasm(s, d)
    assert ogre.hp == ogre.hp_max - 8
    d.rng.faces[:] = [20]
    events = combat._tick(ogre, s, d)
    assert "sees through" in texts(events) and s.character.concentration is None


def test_prismatic_spray_rays():
    from quill import combat
    s, d = caster("wizard", 13, 20, 1, 1)
    o1, o2 = fight(s, d, {"kind": "ogre", "count": 2})
    o1.hp = o1.hp_max = o2.hp = o2.hp_max = 300
    d.rng.faces[:] = [1, 1, *([1] * 12), 8, 6, 8, 7, 1]  # red, a failed save, 12d6; an 8: indigo and violet
    commands.handle(s, d, f"/cast prismatic spray at {o1.name}, {o2.name}")
    assert o1.hp == 288 and "restrained" in o2.conditions and "blinded" in o2.conditions
    for _ in range(3):
        d.rng.faces[:] = [1]
        combat._stone_save(s, d, o2)
    assert o2.status == "petrified"
    o2.status = "active"
    d.rng.faces[:] = [1]
    combat._violet(s, d)
    assert o2.status == "banished"


def test_antimagic_field_stops_spells_both_ways():
    from quill import combat
    s, d = caster("wizard", 15, 20, 1)
    mage, = fight(s, d, {"kind": "mage", "range": "far"})
    mage.used += ["Protective Magic"] * 3  # (no Counterspell of its own left)
    commands.handle(s, d, "/cast antimagic field")
    s.encounter.action_used = False
    assert "Antimagic Field" in texts(commands.handle(s, d, "/cast fire bolt at mage").events)
    assert combat._choose_swap(s, mage, False, instead=True) is None


def test_globe_of_invulnerability_blocks_spells_up_to_level_5():
    from quill import combat
    s, d = caster("wizard", 11, 20, 1)
    mage, = fight(s, d, {"kind": "mage", "range": "far"})
    mage.used += ["Protective Magic"] * 3  # (no Counterspell of its own left)
    commands.handle(s, d, "/cast globe of invulnerability")
    assert combat._spell_warded(s, mage, mage.specials[0])  # Fireball, level 3
    assert not combat._spell_warded(s, mage, {"name": "Meteor Swarm", "spell": True})


def test_magic_circle_lasts_and_hinders_fiends():
    from quill import combat
    s, d = caster("cleric", 7)
    clock = s.clock
    commands.handle(s, d, "/cast magic circle level 4")
    ch = s.character
    assert "magic circle" in ch.effects and ch.effect_until["magic circle"] == clock + 1 + 120
    d.rng.faces[:] = [20, 1]
    imp, = fight(s, d, {"kind": "imp"})
    assert combat._warded_kind(s, imp) == "your magic circle"


def test_aura_of_life_resists_necrotic_guards_max_hp_and_raises_the_fallen():
    from quill import actions, combat
    s, d = caster("cleric", 7)
    combat.companion_join(s, d, "Mara", "tough")
    d.rng.faces[:] = [20, 1, 1]
    fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast aura of life")
    ch = s.character
    hp_max = ch.hp_max
    actions.drain_max_hp(s, 5, "a wight")
    assert "necrotic" in ch.resist and ch.hp_max == hp_max
    mara = s.encounter.allies()[0]
    mara.hp, mara.status = 0, "down"
    combat._aura_of_life(s, mara)
    assert mara.hp == 1 and mara.status == "active"


def test_antilife_shell_holds_them_back_until_you_walk_up():
    from quill import combat
    s, d = caster("druid", 9, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    commands.handle(s, d, "/cast antilife shell")
    assert ogre.range == "far" and combat._closing(ogre, False) is None
    commands.handle(s, d, "/move ogre")
    assert s.character.concentration is None and ogre.range == "close"


def test_warding_bond_shares_the_blows():
    from quill import combat
    s, d = caster("cleric", 3)
    assert "companion" in texts(commands.handle(s, d, "/cast warding bond on nobody").events)
    combat.companion_join(s, d, "Mara", "tough")
    commands.handle(s, d, "/cast warding bond on mara")
    assert s.character.choices["warding bond"] == "Mara"
    d.rng.faces[:] = [20, 1, 1]
    ogre, = fight(s, d, {"kind": "ogre"})
    mara = s.encounter.allies()[0]
    hp, mhp = s.character.hp, mara.hp
    d.rng.faces[:] = [19, 6, 6]
    events = combat._monster_attack_ally(s, d, ogre, ogre.attacks[0], 0, mara)
    lost = mhp - mara.hp
    assert lost and "Warding Bond" in texts(events) and hp - s.character.hp == lost


def test_counterspell_stops_an_enemy_spell(monkeypatch):
    from quill import actions, combat
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: 0)
    s, d = caster("wizard", 5, 20, 1)
    mage, = fight(s, d, {"kind": "mage", "range": "far"})
    hp = s.character.hp
    d.rng.faces[:] = [1]
    events = combat._use_swap(s, d, mage, mage.specials[0])
    assert "fizzles" in texts(events) and s.character.hp == hp and "Fireball" not in mage.used
    assert s.character.slots_left(3) == s.character.slots_max[2] - 1 and s.encounter.reaction_used


def test_dispel_evil_and_good_hinders_and_dismisses():
    from quill import combat
    s, d = caster("cleric", 9, 20, 1)
    imp, = fight(s, d, {"kind": "imp"})
    commands.handle(s, d, "/cast dispel evil and good")
    assert combat._warded_kind(s, imp) == "Dispel Evil and Good"
    s.encounter.action_used = False
    d.rng.faces[:] = [1, 1]
    commands.handle(s, d, "/cast dispel evil and good dismiss at imp")
    assert imp.status == "banished" and s.character.concentration is None


def test_dispel_evil_and_good_breaks_a_charm():
    from quill import actions
    s, d = caster("cleric", 9)
    commands.handle(s, d, "/cast dispel evil and good")
    actions.set_condition(s, "charmed", True)
    commands.handle(s, d, "/cast dispel evil and good break")
    assert "charmed" not in s.character.conditions and s.character.concentration is None


def test_delayed_blast_fireball_grows_and_explodes_when_it_ends():
    from quill import combat
    s, d = caster("wizard", 13, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    ogre.hp = ogre.hp_max = 300
    commands.handle(s, d, "/cast delayed blast fireball at ogre")
    ch = s.character
    assert ch.choices["delayed blast fireball"] == 12 and ogre.hp == 300
    ch.choices["delayed blast fireball"] = 14
    d.rng.faces[:] = [1] * 14 + [1]  # 14d6, a failed save
    events = combat.detonate(s, d)
    assert "explodes" in texts(events) and ogre.hp == 286
    commands.handle(s, d, "/cast end")
    assert ch.concentration is None and "delayed blast fireball" not in ch.choices


def test_time_stop_gives_turns_in_a_row_until_you_touch_someone():
    from quill import combat
    s, d = caster("wizard", 17, 20, 1)
    _ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    d.rng.faces[:] = [3]  # 1d4+1 = 4 turns
    commands.handle(s, d, "/cast time stop")
    ch = s.character
    assert ch.choices["time stop"] == 3
    hp = ch.hp
    events = combat.end_turn(s, d)
    assert "Time is still stopped" in texts(events) and s.encounter.is_player_turn and ch.hp == hp
    assert ch.choices["time stop"] == 2
    d.rng.faces[:] = [15, 5]
    commands.handle(s, d, "/cast fire bolt at ogre")
    assert "time stop" not in ch.choices


def test_a_delayed_blast_fireball_bead_doesnt_end_time_stop_until_it_explodes():
    from quill import combat
    s, d = caster("wizard", 17, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    d.rng.faces[:] = [3]
    commands.handle(s, d, "/cast time stop")
    combat.end_turn(s, d)
    commands.handle(s, d, "/cast delayed blast fireball at ogre")
    assert s.character.choices.get("time stop") and ogre.hp == ogre.hp_max
    d.rng.faces[:] = [6] * 12 + [1]
    commands.handle(s, d, "/cast end")
    assert ogre.hp < ogre.hp_max and "time stop" not in s.character.choices


def test_maze_takes_it_out_until_it_finds_the_way():
    from quill import combat
    s, d = caster("wizard", 15, 20, 1, 1)
    ogre = next(e for e in fight(s, d, {"kind": "ogre"}, {"kind": "goblin warrior"}) if e.kind == "ogre")
    commands.handle(s, d, "/cast maze at ogre")
    assert ogre.status == "banished" and not ogre.active
    d.rng.faces[:] = [5]
    combat._maze(s, d)
    assert ogre.status == "banished"
    d.rng.faces[:] = [20]  # INT -3: 17, still lost
    combat._maze(s, d)
    assert ogre.status == "banished"
    ogre.mods["INT"] = 5
    d.rng.faces[:] = [20]
    combat._maze(s, d)
    assert ogre.active and s.character.concentration is None


def test_heroes_feast_adds_max_hp_that_stacks_with_aid_and_wears_off():
    from quill import actions, combat
    s, d = caster("cleric", 11)
    combat.companion_join(s, d, "Mara", "tough")
    ch = s.character
    base = s.companions[0].hp_max
    commands.handle(s, d, "/cast aid")
    hp_max, mara = ch.hp_max, s.companions[0].hp_max
    d.rng.faces[:] = [5, 5]
    commands.handle(s, d, "/cast heroes' feast")
    assert ch.hp_max == hp_max + 10 and s.companions[0].hp_max == mara + 10
    assert "poison" in ch.resist and "aid" in ch.effects
    actions.set_condition(s, "frightened", True)
    assert "frightened" not in ch.conditions
    s.advance(24 * 60)
    actions.expire_spells(s)
    assert "heroes' feast" not in ch.effects and s.companions[0].hp_max == base  # (Aid's 8 hours are up too)


def test_wish_copies_a_spell_with_its_level_9_slot():
    s, d = caster("wizard", 17, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    s.character.spells.remove("hold monster")
    d.rng.faces[:] = [1]
    events = commands.handle(s, d, "/cast wish hold monster at ogre").events
    assert "through Wish" in texts(events) and "paralyzed" in ogre.conditions
    assert s.character.slots_left(9) == 0 and s.character.slots_left(5) == s.character.slots_max[4]


def test_contact_other_plane_can_break_your_mind_until_a_long_rest():
    from quill import actions
    s, d = caster("wizard", 9, 1, 1, *([1] * 6))  # (a gnome: Advantage on INT saves)
    s.character.hp = s.character.hp_max = 80
    commands.handle(s, d, "/cast contact other plane")
    assert s.character.hp == 74 and "incapacitated" in s.character.conditions
    actions.long_rest(s, d)
    assert "incapacitated" not in s.character.conditions


def test_glibness_counts_a_low_charisma_roll_as_15():
    from quill import actions
    s, d = caster("bard", 15, 2)
    commands.handle(s, d, "/cast glibness")
    events, _ = actions.ability_check(s, d, "persuasion")
    assert "Glibness" in texts(events) and "[15]" in texts(events)


def test_the_gm_can_cast_through_wish_and_pick_a_spells_effect():
    from quill import gm_tools
    s, d = caster("wizard", 17, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    gm_tools.dispatch(s, d, "player_cast", {"spell": "hold monster", "targets": ["ogre"], "wish": True})
    assert "paralyzed" in ogre.conditions and s.character.slots_left(9) == 0
    s, d = caster("wizard", 17, 20, 1)
    ogre, = fight(s, d, {"kind": "ogre"})
    d.rng.faces[:] = [1]
    gm_tools.dispatch(s, d, "player_cast", {"spell": "bestow curse", "targets": ["ogre"], "mode": "wisdom"})
    assert "curse:wis" in ogre.flags

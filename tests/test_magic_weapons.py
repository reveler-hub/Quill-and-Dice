"""Magic weapons with powers (SRD 5.2.1): Flame Tongue, Vorpal Sword, Dancing Sword, magic ammunition..."""

from quill import actions, combat, commands, gm_tools
from quill.data import equipment as E
from quill.data import items as I
from tests.test_items import hero
from tests.test_spells import fight
from tests.test_tactics import texts

START = [20] * 5  # (the hero wins initiative; the rest of the fight's opening rolls)


def armed(name, *faces, cls="fighter", attune=True):
    s, d = hero(cls, 1, *faces)
    ch = s.character
    ch.add_item(name)
    if attune and I.find(name) and I.ITEMS[I.find(name)[0]].get("attune"):
        ch.attuned.append(name)
    actions.equip(s, name)
    return s, d


def attack(s, d, t):
    return texts(commands.handle(s, d, f"/attack {t.name}").events)


def say(monkeypatch, pick):
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: pick)


def test_a_magic_weapon_is_the_weapon_it_is_named_after():
    w = E.weapon("vorpal sword (greatsword)")
    assert w["base"] == "greatsword" and w["magic"] == 3 and I.rarity("vorpal sword (greatsword)") == "legendary"
    assert E.weapon("staff of striking")["base"] == "quarterstaff" and I.rarity("arrows +2") == "rare"
    assert I.unrolled_kinds("frost brand") == ["glaive", "greatsword", "longsword", "rapier", "scimitar", "shortsword"]
    assert not I.unrolled_kinds("rod of lordly might") and E.weapon("rod of lordly might")["base"] == "mace"
    s, d = hero("fighter", 5, 3)
    gm_tools.dispatch(s, d, "change_inventory", {"item": "flame tongue"})
    gm_tools.dispatch(s, d, "change_inventory", {"item": "arrows +1", "qty": 20})
    assert s.character.find_item("flame tongue (") and s.character.find_item("arrows +1").qty == 20


def test_a_flame_tongue_burns_while_lit_and_goes_out_when_put_away():
    s, d = armed("flame tongue (longsword)", *START, *[15] * 30)
    ch = s.character
    commands.handle(s, d, "/use flame tongue")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    assert "fire [dim](flame tongue)" in attack(s, d, gob)
    ch.add_item("dagger")
    actions.equip(s, "dagger")
    assert "ablaze" not in ch.choices


def test_an_unattuned_weapon_is_just_a_weapon():
    s, d = armed("vorpal sword (longsword)", *START, *[10] * 30, attune=False)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    assert "+3 weapon" not in attack(s, d, gob)
    s.character.attuned.append("vorpal sword (longsword)")
    s.encounter.attack_action = False
    s.encounter.actions_used = 0
    combat._begin_player_turn(s)
    assert "+3 weapon" in texts(combat._resolve_player_attack(s, d, gob, "vorpal sword (longsword)", False))


def test_slayers_hurt_their_own_kind_more():
    s, d = armed("dragon slayer (longsword)", *START, *[15] * 30)
    fight(s, d, {"kind": "goblin warrior"}, {"kind": "red dragon wyrmling"})
    gob, wyrm = (next(e for e in s.encounter.enemies() if e.kind == k)
                 for k in ("goblin warrior", "red dragon wyrmling"))
    gob.hp = gob.hp_max = 200
    assert "dragon slayer" not in texts(combat._resolve_player_attack(s, d, gob, "dragon slayer (longsword)", False))
    assert "dragon slayer" in texts(combat._resolve_player_attack(s, d, wyrm, "dragon slayer (longsword)", False))


def test_a_vorpal_sword_takes_a_head_on_a_20():
    s, d = armed("vorpal sword (greatsword)", *START, 20, *[3] * 30)
    ogre, = fight(s, d, {"kind": "ogre"})
    out = attack(s, d, ogre)
    assert "takes off Ogre's head" in out and ogre.status == "dead"


def test_a_mace_of_disruption_destroys_weak_undead():
    s, d = armed("mace of disruption", *START, 15, 1, 1, 1, 15, 1, 1, 1, 1, cls="cleric")
    zombie, = fight(s, d, {"kind": "zombie"})
    zombie.hp = 200
    zombie.hp_max = 200
    out = texts(combat._resolve_player_attack(s, d, zombie, "mace of disruption", False))
    assert "radiant [dim](disruption)" in out and "destroy" not in out
    zombie.hp = 20
    out = texts(combat._resolve_player_attack(s, d, zombie, "mace of disruption", False))
    assert "destroys Zombie" in out and not zombie.active


def test_a_sword_of_life_stealing_gives_temporary_hp_on_a_20():
    s, d = armed("sword of life stealing (longsword)", *START, 20, *[3] * 30)
    ogre, = fight(s, d, {"kind": "ogre"})
    attack(s, d, ogre)
    assert s.character.temp_hp == 15


def test_a_hammer_of_thunderbolts_is_thrown_for_a_charge():
    s, d = armed("hammer of thunderbolts (warhammer)", *START, 15, *[1] * 40)
    ch = s.character
    ogre, = fight(s, d, {"kind": "ogre", "range": "far"})
    out = attack(s, d, ogre)
    assert "thunderclap" in out and "stunned" in ogre.conditions
    assert ch.charges_left("hammer of thunderbolts (warhammer)") == 4 and ch.find_item("hammer of thunderbolts")


def test_a_dancing_sword_attacks_four_times_then_returns():
    s, d = armed("dancing sword (longsword)", *START, *[15] * 60)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 500
    out = texts(commands.handle(s, d, "/use dancing sword").events)
    assert "(dancing)" in out and s.encounter.dancing == 3 and s.encounter.bonus_used
    for _ in range(3):
        s.encounter.bonus_used = False
        out = texts(commands.handle(s, d, "/use dancing sword").events)
    assert "flies back to you" in out and s.encounter.dancing == 0


def test_a_scimitar_of_speed_attacks_as_a_bonus_action():
    s, d = armed("scimitar of speed", *START, *[15] * 30)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    out = texts(commands.handle(s, d, "/use scimitar of speed").events)
    assert "bonus action" in out and "+2 weapon" in out and s.encounter.bonus_used


def test_an_oathbow_and_its_sworn_enemy(monkeypatch):
    say(monkeypatch, 0)
    s, d = armed("oathbow (longbow)", *START, *[15] * 30)
    s.character.add_item("arrows", 20)
    fight(s, d, {"kind": "goblin warrior", "range": "far"}, {"kind": "goblin warrior"})
    gob, other = sorted(s.encounter.enemies(), key=lambda e: e.range != "far")
    gob.hp = gob.hp_max = 200
    out = attack(s, d, gob)
    assert s.encounter.sworn == gob.id and "sworn enemy" in out and "piercing [dim](sworn enemy)" in out
    s.character.add_item("dagger")
    out = texts(combat._resolve_player_attack(s, d, other, "dagger", False))
    assert "your sworn enemy lives" in out
    gob.hp, gob.status = 0, "dead"  # (it dies: a new oath only after the next dawn)
    attack(s, d, other)
    assert s.encounter.sworn == gob.id


def test_a_defender_moves_its_bonus_to_ac(monkeypatch):
    say(monkeypatch, 2)
    s, d = armed("defender (longsword)", *START, *[15] * 30)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    out = attack(s, d, gob)
    assert "+1 weapon" in out and s.encounter.defender_ac == 2
    assert "Defender: +2 AC" in texts(combat._monster_attack(s, d, gob, gob.attacks[0]))


def test_magic_arrows_go_first_and_are_ordinary_once_they_hit():
    s, d = armed("longbow", *START, *[15] * 40)
    ch = s.character
    ch.add_item("arrows", 10)
    ch.add_item("arrows +1", 1)
    ch.add_item("arrows of slaying (giant)", 1)
    fight(s, d, {"kind": "ogre", "range": "far"}, {"kind": "goblin warrior", "range": "far"})
    ogre, gob = (next(e for e in s.encounter.enemies() if e.kind == k) for k in ("ogre", "goblin warrior"))
    out = attack(s, d, ogre)
    assert "Ammunition of slaying (giant)" in out and not ch.find_item("arrows of slaying")
    s.encounter.attack_action = False
    s.encounter.actions_used = 0
    combat._begin_player_turn(s)
    out = attack(s, d, gob)
    assert "+1 weapon" in out and not ch.find_item("arrows +1")
    assert s.encounter.ammo_used == {"arrows": 2}


def test_a_staff_of_striking_spends_charges_for_force_damage(monkeypatch):
    say(monkeypatch, 1)
    s, d = armed("staff of striking", *START, *[15] * 30, cls="wizard")
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    out = attack(s, d, gob)
    assert "force [dim](staff of striking)" in out and s.character.charges_left("staff of striking") == 8


def test_a_luck_blade_rerolls_a_failed_save_once_a_day(monkeypatch):
    say(monkeypatch, 0)
    s, d = hero("fighter", 17, 2, 2, 19)
    gm_tools.dispatch(s, d, "change_inventory", {"item": "luck blade (longsword)"})
    ch = s.character
    assert ch.charges_left("luck blade (longsword)") == 2
    ch.attuned.append("luck blade (longsword)")
    events, ok = actions.saving_throw(s, d, "WIS", 15)
    assert ok and "Luck Blade: rerolled" in texts(events) and ("Luck Blade", 1) in ch.save_parts("WIS")
    events, ok = actions.saving_throw(s, d, "WIS", 25)
    assert "Luck Blade: rerolled" not in texts(events)


def test_a_berserker_axe_is_cursed():
    s, d = armed("berserker axe (greataxe)", *START, *[15] * 30)
    ch = s.character
    ch.refresh_item_hp()
    assert ch.item_hp == ch.level
    out = texts(commands.handle(s, d, "/unattune berserker axe").events)
    assert "cursed" in out and ch.attuned
    gob, = fight(s, d, {"kind": "goblin warrior"})
    ch.add_item("dagger")
    assert "berserker axe's curse" in texts(combat._resolve_player_attack(s, d, gob, "dagger", False))
    assert "berserker axe's curse" not in texts(combat._resolve_player_attack(s, d, gob, "berserker axe (greataxe)",
                                                                                False))
    gm_tools.dispatch(s, d, "attune_item", {"item": "berserker axe", "end": True, "curse_lifted": True})
    assert not ch.attuned


def test_items_that_change_you_while_held():
    s, _d = armed("frost brand (longsword)")
    ch = s.character
    assert "fire" in ch.resist
    ch.add_item("dagger")
    actions.equip(s, "dagger")
    assert "fire" not in ch.resist
    s, _d = armed("thunderous greatclub")
    assert s.character.score("STR") == 20
    s, _d = armed("sun blade", cls="rogue")
    assert s.character.proficient_with("sun blade") and E.weapon("sun blade")["base"] == "longsword"
    assert combat._weapon_stats("sun blade")["type"] == "radiant" and "finesse" in combat._weapon_stats("sun blade")[
        "props"]


def test_a_javelin_of_lightnings_bolt_hits_everyone_named_in_its_line():
    s, d = armed("javelin of lightning", *START, *[10] * 40)
    foes = fight(s, d, {"kind": "goblin warrior", "count": 3, "range": "far"})
    for g in foes:
        g.hp = g.hp_max = 200
    a, b, c = foes
    out = texts(commands.handle(s, d, f"/use javelin of lightning at {a.name}, {b.name}").events)
    assert f"crackles through {b.name}" in out and out.count("DC 13") == 2
    assert a.hp < 200 and b.hp < 200 and c.hp == 200  # (the third wasn't in the line)
    s, d = armed("javelin of lightning", *START, *[10] * 40)
    foe, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    gm, _ = gm_tools.dispatch(s, d, "use_item", {"item": "javelin of lightning", "target": f"{foe.name}, Nobody"})
    assert "Nobody" in gm and s.character.charges_left("javelin of lightning", "bolt")  # (a wrong name: not spent)


def test_powers_used_in_a_fight():
    s, d = armed("javelin of lightning", *START, 1, 6, 6, 6, 6, *[10] * 30)
    gob, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    gob.hp = gob.hp_max = 200
    out = texts(commands.handle(s, d, f"/use javelin of lightning at {gob.name}").events)
    assert "bolt of lightning" in out and gob.hp < 200
    assert "spent until dawn" in texts(commands.handle(s, d, f"/use javelin of lightning at {gob.name}").events)
    s, d = armed("mace of terror", *START, *[1] * 30)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    commands.handle(s, d, "/use mace of terror")
    assert "frightened" in gob.conditions and s.character.charges_left("mace of terror") == 2


def test_a_rod_of_lordly_might_changes_shape():
    s, d = armed("rod of lordly might", *START, *[15] * 30)
    ch = s.character
    commands.handle(s, d, "/use rod of lordly might longsword")
    assert ch.weapon == "rod of lordly might (longsword)" and ch.attuned == ["rod of lordly might (longsword)"]
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 200
    out = attack(s, d, gob)
    assert "fire [dim](fiery blade)" in out and "+3 weapon" not in out  # (the blade has no +3: SRD 5.2.1)
    assert E.weapon(ch.weapon)["magic"] == 0 and E.weapon("rod of lordly might")["magic"] == 3
    assert E.weapon("rod of lordly might (spear)")["magic"] == 3 and E.weapon("rod of lordly might (battleaxe)")[
        "magic"] == 3


def test_a_quarterstaff_of_the_acrobat_twirls_once_a_short_rest():
    s, d = armed("quarterstaff of the acrobat", *START, *[15] * 30)
    ch = s.character
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.attacks[0]["bonus"] = ch.ac - 15 + 1  # (a 15 hits by 1)
    out = texts(combat._monster_attack(s, d, gob, gob.attacks[0]))
    assert "your quarterstaff twirls" in out and "MISS" in out


def test_a_sword_of_wounding_stops_regeneration():
    s, d = armed("sword of wounding (longsword)", *START, 15, *[1] * 40)
    troll, = fight(s, d, {"kind": "troll"})
    attack(s, d, troll)
    assert "unhealing" in troll.flags
    troll.hp = 50
    out = texts(combat.monster_turn(s, d, troll))
    assert "won't let it regenerate" in out and troll.hp <= 50

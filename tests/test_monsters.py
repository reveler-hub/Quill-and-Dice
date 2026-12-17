"""The monster list: every stat block works in a fight, and spot checks against the SRD 5.2.1 PDF."""
from quill import actions, combat, gm_tools, rules
from quill.data import monsters as M
from quill.dice import Dice, parse
from tests.test_engine import Scripted, game
from tests.test_tactics import enemy, texts

DAMAGE_TYPES = {"acid", "bludgeoning", "cold", "fire", "force", "lightning", "necrotic", "piercing", "poison",
                "psychic", "radiant", "slashing", "thunder"}


def test_every_monster_is_complete_and_its_numbers_work():
    assert len(M.MONSTERS) >= 65
    for key, m in M.MONSTERS.items():
        assert key == m["name"].lower() and m["cr"] in rules.CR_XP, key
        assert m["attacks"] or {"shriek", "bubble dash"} & set(m.get("traits", [])), key  # (the two that never attack)
        assert set(m["abilities"]) == set(rules.ABILITIES), key
        for a in m["attacks"]:
            parse(a["damage"])
            for dice, kind in a.get("extra", []):
                parse(dice)
                assert kind in DAMAGE_TYPES, (key, kind)
            assert a["type"] in DAMAGE_TYPES, (key, a["type"])
        names = {a["name"] for a in m["attacks"]}
        assert len(names) == len(m["attacks"]), key  # (each attack once: Multiattack says how many)
        assert set(m.get("sequence", [])) <= names and len(m.get("sequence", [])) in (0, m.get("multiattack", 1))
        for a in m["attacks"]:
            assert set(a.get("on_hit", {})) <= {"condition", "rounds", "save", "dc", "unless", "grapple", "restrains",
                                                 "push", "pull", "max_size", "off_balance", "marked", "worse",
                                                 "holds", "its_turn", "minutes", "until_dies", "attach",
                                                 "by5", "burning", "disease", "sick", "corrode", "sap_str", "drain",
                                                 "curse", "more", "smother", "sticky", "absorbs", "stabilizes",
                                                 "no_heal", "wound", "rot", "with", "lasting", "repeat",
                                                 "festers", "fester_text"}, key
            assert set(a.get("charge") or {}) <= {"extra", "type", "damage", "prone", "then", "max_size"}, key
            assert not (a.get("charge") or {}).get("then") or (a["charge"]["then"] in names), key
            for k in ("bloodied_damage", "weak_damage", "grappled_damage"):
                if a.get(k):
                    parse(a[k])
            if (a.get("charge") or {}).get("extra"):
                parse(a["charge"]["extra"])
        assert set(m.get("traits", [])) <= {"pack tactics", "nimble escape", "rampage", "undead fortitude",
                                            "redirect attack", "flyby", "magic resistance", "blood frenzy",
                                            "freeze", "swarm", "bloodied fury", "bloodied frenzy",
                                            "blurred form", "regrows", "corrosive form",
                                            "fire aura", "damage transfer", "split", "aura of authority",
                                            "acid body", "loathsome limbs",
                                            "barbed hide", "aversion to fire", "lightning absorption",
                                            "invisibility", "evasion", "multiple heads", "acid absorption",
                                            "mucus cloud", "greater magic resistance", "blessed bane",
                                            "misty escape", "fire absorption", "reactive",
                                            "reflective carapace", "shriek", "bubble dash"}, key
        assert "regrows" not in m.get("traits", []) or m.get("regenerates"), key
        burst = m.get("death_burst")
        assert not burst or (burst["save"] in rules.ABILITIES and burst["type"] in DAMAGE_TYPES
                             and combat._area_feet(burst) and parse(burst["damage"])), key
        assert ("flyby" not in m.get("traits", []) or m.get("fly")) and ("hover" not in m or m.get("fly")), key
        for sp in m.get("specials", []):
            assert (any(sp.get(k) for k in ("swallow", "invisible", "auto", "teleport", "reaction", "heal", "weapon",
                                                "swim_charge", "parry", "antennae", "ingenuity", "images",
                                                "war_cry", "hasten", "swoop", "pursuit", "no_save",
                                                "spell_attack"))
                    or (sp["save"] in rules.ABILITIES and sp["dc"] >= 8)), key
            whole = sp.get("bonus") or sp.get("instead") or sp.get("replaces") or sp.get("reaction")
            kinds = [2 <= sp.get("recharge", 0) <= 6 and not whole and not sp.get("also"),
                     bool(sp.get("replaces")), bool(sp.get("instead")), bool(sp.get("also")), bool(sp.get("bonus")),
                     bool(sp.get("reaction")), bool(sp.get("aura")), bool(sp.get("legendary_only"))]
            assert kinds.count(True) == 1, key  # (recharges, replaces some attacks, its whole action, as well,
            #                                       a bonus action, or a reaction)
            assert not sp.get("concentration") or sp.get("spell") or sp.get("invisible") or sp.get("moves"), key
            assert not sp.get("sting") or (sp.get("repeat") and sp.get("concentration")), key
            assert not sp.get("worse") or set(sp["worse"]) <= {"condition", "rounds", "minutes", "repeat", "wakes"}
            assert not sp.get("replaces") or sp["replaces"] < m["multiattack"], key
            assert not sp.get("spell_attack") or (sp.get("spell") and sp.get("reach")), key
            assert set(sp.get("on_hit", {})) <= {"condition", "rounds", "later", "marked"}, key
            if sp.get("burst"):
                assert sp["burst"]["save"] in rules.ABILITIES and parse(sp["burst"]["damage"]), key
            if sp.get("damage"):
                parse(sp["damage"])
                assert sp["type"] in DAMAGE_TYPES and (combat._area_feet(sp) or sp.get("reach")), key
        combat.make_monster(key, m["name"], "x")


def test_spot_checks_against_the_official_srd():
    bear, rat, owlbear = M.MONSTERS["brown bear"], M.MONSTERS["giant rat"], M.MONSTERS["owlbear"]
    assert (bear["ac"], bear["hp"], bear["cr"], bear["sequence"]) == (11, 22, "1", ["Bite", "Claw"])
    assert rat["saves"] == {"DEX": 5}  # (Dex 16, +3, but its save is +5)
    assert (owlbear["ac"], owlbear["hp"], owlbear["cr"], owlbear["speed"], owlbear["multiattack"]) == (13, 59, "3", 40, 2)
    assert owlbear["attacks"] == [{"name": "Rend", "bonus": 7, "damage": "2d8+5", "type": "slashing", "ranged": False}]


def test_a_multiattack_that_names_its_attacks_uses_them_in_order():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "brown bear"}])
    bear = enemy(s)
    s.character.hp = s.character.hp_max = 200
    d.rng.faces = [15, 4, 15, 2]  # two hits
    text = texts(combat.monster_turn(s, d, bear))
    assert text.index("Bite") < text.index("Claw")


def test_the_gm_gets_every_monster_once_grouped_by_challenge_rating():
    listed = gm_tools.MONSTER_LIST
    assert listed.startswith("CR 0 (10 XP each): ") and "; CR 1 (200 XP each): " in listed
    assert all(listed.count(f" {k},") + listed.count(f" {k};") + listed.count(f" {k} (") + listed.endswith(f" {k}")
               >= 1 for k in M.MONSTERS)
    one = listed.split("; CR 1 (200 XP each): ")[1].split(";")[0]
    assert "brown bear" in one and "owlbear" not in one  # (an owlbear is CR 3)
    companion = next(t for t in gm_tools.TOOLS if t["name"] == "companion")
    assert "brown bear" not in str(companion)  # (not repeated: it points to start_combat's list)


def test_an_attack_that_recharges_is_used_once_then_waits():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "ape", "range": "far"}])
    ape = enemy(s)
    s.character.hp = s.character.hp_max = 200
    d.rng.faces = [15, 3, 3]  # the Rock hits
    first = texts(combat.monster_turn(s, d, ape))
    assert first.count("Rock") == 1 and "can't reach" not in first  # (one throw, never two)
    rock = next(a for a in ape.attacks if a["name"] == "Rock")
    assert rock["ready"] is False
    d.rng.faces = [1]  # no recharge (it needs a 6): it comes in to punch instead
    second = texts(combat.monster_turn(s, d, ape))
    assert "Rock" not in second and ape.range == "close"
    d.rng.faces = [6]  # recharged at the start of its turn; up close it punches, so the Rock stays ready
    combat.monster_turn(s, d, ape)
    assert rock["ready"] is True


# ── Stage 2: effects on a hit ────────────────────────────────────────────────

def _hit_by(kind, faces, rng="close", species=None):
    s, d = game(20, 1)
    if species:
        s.character.species = species
    combat.start_combat(s, d, [{"kind": kind, "range": rng}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    d.rng.faces = list(faces)
    return s, m, texts(combat.monster_turn(s, d, m))


def test_a_centipedes_poison_lasts_until_the_end_of_your_next_turn():
    s, _, _ = _hit_by("giant centipede", [15, 2])
    assert "poisoned" in s.character.conditions and s.character.condition_timers["poisoned"]["rounds"] == 1


def test_a_ghast_like_paralysis_comes_with_a_save():
    from quill.data.monsters import MONSTERS
    MONSTERS["test claw"] = {**MONSTERS["giant centipede"], "name": "Test Claw", "attacks": [
        {"name": "Claw", "bonus": 9, "damage": "1d4", "type": "slashing", "ranged": False,
         "on_hit": {"save": "CON", "dc": 10, "condition": "paralyzed", "rounds": 1, "unless": "elf"}}]}
    try:
        s, _, text = _hit_by("test claw", [15, 2, 1], species="human")  # the save fails
        assert "paralyzed" in s.character.conditions and "Constitution" in text
        s, _, _ = _hit_by("test claw", [15, 2, 20], species="human")  # the save succeeds
        assert "paralyzed" not in s.character.conditions
        s, _, text = _hit_by("test claw", [15, 2], species="elf")  # an elf can't be
        assert "paralyzed" not in s.character.conditions and "As an elf" in text
    finally:
        del MONSTERS["test claw"]


def test_a_crocodile_holds_you_fast_until_you_get_free():
    s, _, _ = _hit_by("crocodile", [15, 2])
    ch = s.character
    assert {"grappled", "restrained"} <= set(ch.conditions) and ch.grappled_by["also"] == "restrained"
    from quill import actions
    actions.release_grapple(s)
    assert "grappled" not in ch.conditions and "restrained" not in ch.conditions


def test_a_charge_knocks_you_down_and_hits_harder_but_only_after_a_rush():
    s, m, text = _hit_by("rhinoceros", [15, 2, 2, 2], rng="far")
    assert m.range == "close" and "prone" in s.character.conditions and "knocks you flat" in text
    assert text.count("piercing") >= 2  # (the Gore, and the charge's extra 2d8)
    s, _, text = _hit_by("rhinoceros", [15, 2, 2, 2], rng="close")
    assert "prone" not in s.character.conditions and "knocks you flat" not in text


def test_pushes_and_pulls_change_the_distance():
    _, m, text = _hit_by("tough boss", [15, 2, 2, 1])  # one Warhammer hit, then a miss
    assert m.range == "far" and "out of Tough Boss's reach" in text
    _, m, text = _hit_by("merrow", [15, 2, 2, 1], rng="far")  # the Harpoon drags you in
    assert m.range == "close" and "drags you right up to it" in text


def test_a_large_hero_is_too_big_for_medium_sized_grabs_and_knockdowns():
    for kind in ("wolf", "crocodile"):
        s, d = game(20, 1)
        ch = s.character
        ch.shape, ch.effects = "brown bear", ch.effects + ["wild shape"]  # (a druid who has become a brown bear)
        assert ch.size == "large"
        combat.start_combat(s, d, [{"kind": kind}])
        ch.hp = ch.hp_max = 300
        d.rng.faces = [15, 2]
        text = texts(combat.monster_turn(s, d, enemy(s)))
        assert "too big" in text and not {"prone", "grappled", "restrained"} & set(ch.conditions)
    s, _, _ = _hit_by("wolf", [15, 2])  # (in their own Medium body, the wolf still knocks them down)
    assert "prone" in s.character.conditions


# ── Stage 3: flying ──────────────────────────────────────────────────────────

def test_a_flyer_in_the_air_is_out_of_reach_until_it_comes_down():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "giant eagle", "range": "far"}])
    eagle = enemy(s)
    assert eagle.aloft and "far, in the air" in s.summary_for_gm()
    text = texts(combat.move_player(s, d, "close", eagle.name))
    assert "up in the air, out of reach" in text and eagle.range == "far"
    eagle.conditions.append("prone")  # (knocked down, it falls: now it can be reached)
    assert not eagle.aloft
    eagle.conditions.remove("prone")
    s.character.concentration = "fly"  # (the Fly spell: the hero goes up after it)
    assert "You close in" in texts(combat.move_player(s, d, "close", eagle.name)) and eagle.range == "close"


def test_a_flyer_swoops_in_on_its_flying_speed():
    _, m, text = _hit_by("giant bat", [15, 2], rng="far")  # walking speed 10, flying 60
    assert m.range == "close" and "Bite" in text


def test_flyby_swoops_in_attacks_and_flies_back_up():
    _, m, text = _hit_by("hippogriff", [15, 2, 15, 2], rng="far")
    assert "Flyby" in text and m.range == "far" and m.aloft
    _, m, _ = _hit_by("giant eagle", [15, 2, 15, 2], rng="far")  # (no Flyby: it stays to fight)
    assert m.range == "close"


def test_a_hovering_flyer_stays_up_even_when_held():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "animated flying sword", "range": "far"}])
    sword = enemy(s)
    sword.conditions.append("restrained")
    assert sword.aloft


# ── Stage 4: breath weapons ──────────────────────────────────────────────────

def test_a_short_breath_weapon_comes_close_first_then_save_for_half():
    s, m, text = _hit_by("hell hound", [6, 6, 6, 6, 6, 1], rng="far")  # 30 fire, the DEX save fails
    assert m.range == "close" and "Fire Breath" in text and s.character.hp == 300 - 30
    assert not m.specials[0]["ready"]  # (it has to recharge: 5 or 6 on a d6)
    s, m, text = _hit_by("hell hound", [6, 6, 6, 6, 6, 20])
    assert s.character.hp == 300 - 15 and "You take 15 fire damage (half, for the save)." in text


def test_a_long_breath_weapon_reaches_from_out_of_reach():
    s, m, text = _hit_by("young white dragon", [1] * 9 + [1], rng="far")  # a 30-foot cone: 9 cold
    assert m.range == "far" and "Cold Breath (30-foot cone)" in text and s.character.hp == 300 - 9


def test_evasion_takes_none_on_a_success_and_half_on_a_failure():
    for roll, hurt in ((20, 0), (1, 15)):
        s, d = game(20, 1)
        s.character.cls, s.character.level = "rogue", 7
        combat.start_combat(s, d, [{"kind": "hell hound"}])
        s.character.hp = s.character.hp_max = 300
        d.rng.faces = [6, 6, 6, 6, 6, roll]
        text = texts(combat.monster_turn(s, d, enemy(s)))
        assert "Evasion" in text and s.character.hp == 300 - hurt


def test_a_line_breath_reaches_like_a_cone():
    s, m, text = _hit_by("black dragon wyrmling", [1] * 5 + [1], rng="far")  # a 15-foot line: it comes in first
    assert m.range == "close" and "Acid Breath (15-foot line)" in text and s.character.hp == 300 - 5
    s, m, text = _hit_by("blue dragon wyrmling", [1] * 6 + [1], rng="far")  # 30 feet: it breathes from there
    assert m.range == "far" and s.character.hp == 300 - 6


def test_a_recharging_charge_attack_is_used_when_it_rushes_in():
    s, m, text = _hit_by("minotaur of baphomet", [15] + [3] * 7 + [1], rng="far")  # Gore: 4d6+4 and 3d6, prone
    assert "Gore" in text and "prone" in s.character.conditions and s.character.hp == 300 - (12 + 4 + 9)
    assert not next(a for a in m.attacks if a["name"] == "Gore")["ready"]  # (it has to recharge: 5 or 6)


def test_a_known_monster_keeps_its_real_stats_even_if_the_gm_makes_some_up():
    s, d = game(20, 1)
    events = combat.start_combat(s, d, [{"kind": "minotaur of baphomet", "name": "the Minotaur", "custom": {
        "ac": 14, "hp": 85, "attack_name": "gore", "attack_bonus": 6, "damage": "2d8+4", "multiattack": 2}}])
    m = enemy(s)
    assert m.name == "the Minotaur" and [a["name"] for a in m.attacks] == ["Abyssal Glaive", "Gore"]
    assert any("real stats are used" in (e.gm or "") and not e.text for e in events)


# ── Stage 5: choices ─────────────────────────────────────────────────────────

def test_a_ghoul_claws_to_paralyse_then_bites_and_never_claws_an_elf():
    s, _, text = _hit_by("ghoul", [15, 2, 1], species="human")  # Claw hits, the CON save fails
    assert "Claw" in text and "Bite" not in text and "paralyzed" in s.character.conditions
    _, _, text2 = _hit_by("ghoul", [15, 2, 2, 15, 2, 2], species="elf")  # (an elf can't be paralysed by it)
    assert "Claw" not in text2 and text2.count("Bite") == 2


def test_a_paralysed_hero_gets_bitten_instead():
    s, d = game(20, 1)
    s.character.species = "human"
    combat.start_combat(s, d, [{"kind": "ghoul"}])
    s.character.hp = s.character.hp_max = 300
    s.character.conditions.append("paralyzed")
    d.rng.faces = [15, 2, 2, 15, 2, 2]
    text = texts(combat.monster_turn(s, d, enemy(s)))
    assert "Claw" not in text and text.count("Bite") == 2


def test_a_lions_roar_frightens_and_you_cant_walk_up_to_it():
    s, m, text = _hit_by("lion", [1, 15, 3], species="human")  # the WIS save fails, then one Rend (not two)
    assert "Roar" in text and text.count("Rend") == 1 and "frightened" in s.character.conditions
    assert text.index("Roar") < text.index("Rend")
    m.range = "far"
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    assert "too frightened" in texts(combat.move_player(s, combat.Dice(), "close", m.name))
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "lion"}])
    s.character.hp = s.character.hp_max = 300
    s.character.conditions.append("frightened")  # (no Roar at someone already frightened: two Rends)
    d.rng.faces = [15, 3, 15, 3]
    text = texts(combat.monster_turn(s, d, enemy(s)))
    assert "Roar" not in text and text.count("Rend") == 2


def test_a_pirate_charms_from_afar_and_you_cant_attack_it():
    s, m, text = _hit_by("pirate", [1, 15, 2], rng="far", species="human")  # the WIS save fails, one Dagger
    assert "Enthralling Panache" in text and text.count("Dagger") == 1
    assert combat.condition_source(s.character, "charmed") == m.id
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    assert "charmed by" in texts(combat.player_attack(s, combat.Dice(), m.name))


def test_a_wights_life_drain_lowers_max_hp_until_a_long_rest():
    s, _, text = _hit_by("wight", [4, 1, 1])  # 1d8+2 = 6 necrotic, the CON save fails, then the Sword misses
    ch = s.character
    assert "Life Drain" in text and text.count("Necrotic Sword") == 1
    assert (ch.hp, ch.hp_max, ch.drained) == (294, 294, 6)
    s.encounter = None
    actions.long_rest(s)
    assert (ch.hp, ch.hp_max, ch.drained) == (300, 300, 0)


def test_a_bronze_dragon_mauls_you_then_its_breath_shoves_you_away():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "young bronze dragon"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.specials[0]["ready"] = False  # (its Lightning Breath is spent: a 1 on the recharge roll)
    d.rng.faces = [1, 15, 1, 1, 15, 1, 1, 1]  # two Rends hit, then the STR save fails
    text = texts(combat.monster_turn(s, d, m))
    assert text.count("Rend") == 2 and text.index("Rend") < text.index("Repulsion Breath")
    assert m.range == "far" and "prone" in s.character.conditions


# ── Stage 6: more effects on a hit ───────────────────────────────────────────

def _players_turn(s):
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)


def test_an_ettins_morningstar_puts_your_next_attack_at_disadvantage():
    s, m, text = _hit_by("ettin", [1, 15, 1, 1])  # the Battleaxe misses, the Morningstar hits
    assert s.encounter.off_balance and "reeling" in text
    _players_turn(s)
    text = texts(combat.player_attack(s, Dice(Scripted([20, 1, 1, 1, 1, 1])), m.name))
    assert "disadvantage" in text and not s.encounter.off_balance


def test_a_worgs_bite_leaves_you_open_to_the_next_attack():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "worg", "count": 2}])
    s.character.hp = s.character.hp_max = 300
    first, second = s.encounter.enemies()[:2]
    d.rng.faces = [15, 2, 15, 15, 2]  # the first bites; the second rolls with advantage
    combat.monster_turn(s, d, first)
    assert s.encounter.marked_by == first.id
    text = texts(combat.monster_turn(s, d, second))
    assert "left you exposed" in text and s.encounter.marked_by == second.id  # (and it marks you again)


def test_a_giant_crocodiles_tail_cant_hit_the_one_in_its_jaws():
    s, _, text = _hit_by("giant crocodile", [15, 1, 1, 1, 30])  # the Bite grabs you; no Tail after
    assert "grappled" in s.character.conditions and "Tail" not in text
    s2, _, text2 = _hit_by("giant crocodile", [1, 15, 1, 1, 1])  # (the Bite misses: the Tail comes round)
    assert "Tail" in text2 and "prone" in s2.character.conditions


def test_an_allosaurus_pounces_knocks_you_down_and_bites():
    s, _, text = _hit_by("allosaurus", [15, 1, 15, 1, 1], rng="far")
    assert text.index("Claws") < text.index("Bite") and "prone" in s.character.conditions
    _, _, text = _hit_by("allosaurus", [15, 1, 1])  # (no run-up: just a Bite)
    assert "Bite" in text and "Claws" not in text


def test_a_goat_rams_harder_with_a_run_up_but_doesnt_knock_you_down():
    s, _, _ = _hit_by("goat", [15, 4], rng="far")
    assert s.character.hp == 300 - 4 and "prone" not in s.character.conditions
    s, _, _ = _hit_by("goat", [15])
    assert s.character.hp == 300 - 1


def test_a_blood_hawk_bites_harder_when_you_are_bloodied():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "blood hawk"}])
    s.character.hp_max, s.character.hp = 300, 100
    d.rng.faces = [15, 8]
    combat.monster_turn(s, d, enemy(s))
    assert s.character.hp == 100 - 10  # (1d8+2, not 1d4+2)


def test_a_cockatrice_bite_restrains_then_turns_you_to_stone():
    s, _, text = _hit_by("cockatrice", [15, 1, 1], species="human")  # it bites, the CON save fails
    ch = s.character
    assert "restrained" in ch.conditions and not ch.grappled_by and "Save again" in text
    _players_turn(s)
    combat.end_turn(s, Dice(Scripted([1] * 10)))
    assert "petrified" in ch.conditions and "restrained" not in ch.conditions
    assert ch.condition_timers["petrified"]["until"] == s.clock + 1440
    s, _, _ = _hit_by("cockatrice", [15, 1, 1], species="human")
    _players_turn(s)
    combat.end_turn(s, Dice(Scripted([20] + [1] * 10)))  # (the second save succeeds: free)
    assert "restrained" not in s.character.conditions and "petrified" not in s.character.conditions


# ── Stage 7: special actions ─────────────────────────────────────────────────

def test_a_constrictor_snake_squeezes_and_grabs_then_bites_the_one_it_holds():
    s, m, text = _hit_by("constrictor snake", [2, 2, 2, 1], species="human")  # 3d4 = 6, the STR save fails
    ch = s.character
    assert "uses Constrict" in text and "· Bite ·" not in text and ch.grappled_by["id"] == m.id and ch.hp == 294
    text = texts(combat.monster_turn(s, Dice(Scripted([15, 3])), m))  # (already held: it bites)
    assert "· Bite ·" in text and "uses Constrict" not in text


def test_a_giant_constrictor_snake_bites_and_constricts_every_turn():
    s, m, text = _hit_by("giant constrictor snake", [15, 2, 2, 1, 1, 1], species="human")
    assert text.index("· Bite ·") < text.index("uses Constrict") and s.character.grappled_by["id"] == m.id


def test_a_chuul_grabs_then_its_tentacles_paralyse_while_the_poison_lasts():
    s, _, text = _hit_by("chuul", [15, 1, 1, 1, 1], species="human")  # a Pincer grabs, the second misses, CON fails
    ch = s.character
    assert "Paralyzing Tentacles" in text and {"poisoned", "paralyzed"} <= set(ch.conditions)
    assert "For as long as you're poisoned" in text
    actions.end_of_turn_conditions(s, Dice(Scripted([20])))  # (the save at the end of your turn succeeds)
    assert "poisoned" not in ch.conditions and "paralyzed" not in ch.conditions
    _, _, text = _hit_by("chuul", [1, 1, 1, 1], species="human")  # (nobody held: no tentacles)
    assert "Paralyzing Tentacles" not in text


def test_a_brass_wyrmlings_sleep_breath_and_waking_up():
    s, d = game(20, 1)
    s.character.species = "human"
    combat.start_combat(s, d, [{"kind": "brass dragon wyrmling"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.specials[0]["ready"] = False  # (its Fire Breath is spent)
    d.rng.faces = [1, 1]  # no recharge; the CON save fails
    text = texts(combat.monster_turn(s, d, m))
    ch = s.character
    assert "Sleep Breath" in text and "incapacitated" in ch.conditions
    _players_turn(s)
    combat.end_turn(s, Dice(Scripted([1] * 30)))  # the second save fails: asleep (and its Rend misses)
    assert "unconscious" in ch.conditions and ch.condition_timers["unconscious"]["wakes"]
    combat.monster_turn(s, Dice(Scripted([1, 15, 15, 5, 5])), m)  # (asleep: it just bites, and that wakes you)
    assert "unconscious" not in ch.conditions and ch.hp < 300


def test_a_silver_wyrmlings_breath_paralyses_on_a_second_failure():
    s, d = game(20, 1)
    s.character.species = "human"
    combat.start_combat(s, d, [{"kind": "silver dragon wyrmling"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.specials[0]["ready"] = False
    d.rng.faces = [1, 1]
    combat.monster_turn(s, d, m)
    _players_turn(s)
    combat.end_turn(s, Dice(Scripted([1] * 30)))
    t = s.character.condition_timers.get("paralyzed", {})
    assert "paralyzed" in s.character.conditions and t.get("save") == "CON" and t.get("rounds")


def test_a_bronze_wyrmling_only_shoves_you_away_when_bloodied():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "bronze dragon wyrmling"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.specials[0]["ready"] = False
    d.rng.faces = [1, 15, 1, 15, 1]
    assert "Repulsion" not in texts(combat.monster_turn(s, d, m))  # (two Rends)
    m.hp = 10
    m.range = "close"
    d.rng.faces = [1, 1]  # no recharge; the STR save fails
    text = texts(combat.monster_turn(s, d, m))
    assert "Repulsion Breath" in text and m.range == "far" and "prone" in s.character.conditions


# ── Stage 8: swallowing, and a roper's tentacles ──────────────────────────────

def test_a_giant_frog_grabs_a_small_hero_swallows_them_then_spits_them_out():
    s, m, _ = _hit_by("giant frog", [15, 2], species="halfling")  # the Bite hits and grabs
    ch, enc = s.character, s.encounter
    assert ch.grappled_by["id"] == m.id
    text = texts(combat.monster_turn(s, Dice(Scripted([1])), m))
    assert "swallows you whole" in text and enc.swallowed_by == m.id and not ch.grappled_by
    assert {"blinded", "restrained"} <= set(ch.conditions)
    text = texts(combat.monster_turn(s, Dice(Scripted([2, 2])), m))  # its next turn: 2d4 acid, then out
    assert "stomach acid" in text and "spits you out" in text and ch.hp == 300 - 4 - 4  # (the Bite, the acid)
    assert not enc.swallowed_by and "prone" in ch.conditions and "blinded" not in ch.conditions


def test_a_giant_frog_cant_swallow_a_medium_hero():
    s, m, _ = _hit_by("giant frog", [15, 2], species="human")
    text = texts(combat.monster_turn(s, Dice(Scripted([15, 2])), m))
    assert "swallows" not in text and "Bite" in text


def test_inside_a_giant_toad_only_it_can_be_reached_and_its_death_frees_you():
    s, d = game(20, 1)
    s.character.species = "human"
    combat.start_combat(s, d, [{"kind": "giant toad"}, {"kind": "goblin warrior"}])
    toad = next(e for e in s.encounter.enemies() if e.kind == "giant toad")
    goblin = next(e for e in s.encounter.enemies() if e.kind != "giant toad")
    ch = s.character
    ch.hp = ch.hp_max = 300
    d.rng.faces = [15, 2, 2, 2]
    combat.monster_turn(s, d, toad)  # the Bite grabs
    text = texts(combat.monster_turn(s, Dice(Scripted([3, 3, 3])), toad))  # swallowed: 3d6 acid at once
    assert "swallows you whole" in text and ch.hp == 300 - 8 - 9  # (the Bite with its poison, the acid)
    assert "can't get at you" in texts(combat.monster_turn(s, Dice(Scripted([20, 20])), goblin))
    _players_turn(s)
    assert "only thing you can reach" in texts(combat.player_attack(s, Dice(Scripted([20, 5])), goblin.name))
    assert "swallowed by Giant Toad" in s.summary_for_gm()
    text = texts(combat.damage_monster(s, Dice(), toad, 100, "slashing"))
    assert "crawl out" in text and not s.encounter.swallowed_by and "restrained" not in ch.conditions


def test_a_ropers_bites_cant_reach_from_afar_and_dont_become_more_tentacles():
    _, m, text = _hit_by("roper", [1, 1], rng="far")
    assert text.count("Tentacle") == 2 and "Bite" not in text and m.range == "far"


def test_a_ropers_tentacle_grabs_from_afar_poisons_reels_you_in_and_it_bites():
    s, m, text = _hit_by("roper", [15, 1, 15, 2, 2, 2, 1], rng="far")  # a Tentacle grabs, one misses, two Bites
    ch = s.character
    assert ch.grappled_by["id"] == m.id and "poisoned" in ch.conditions and m.range == "close"
    assert text.count("· Bite ·") == 2 and ch.hp == 300 - (2 + 2 + 2 + 4)
    ch.grappled_by["dc"] = 1
    _players_turn(s)
    combat.escape(s, Dice(Scripted([10])))
    assert not ch.grappled_by and "poisoned" not in ch.conditions


def test_a_sprite_turns_invisible_then_its_arrow_charms_you_and_it_reappears():
    s, m, text = _hit_by("sprite", [], rng="far", species="human")
    assert "turns invisible" in text and "invisible" in m.conditions
    text = texts(combat.monster_turn(s, Dice(Scripted([2, 15])), m))  # (with advantage: 2 and 15)
    assert "Enchanting Bow" in text and "advantage" in text and "invisible" not in m.conditions
    assert combat.condition_source(s.character, "charmed") == m.id
    _players_turn(s)
    assert "charmed by" in texts(combat.player_attack(s, Dice(Scripted([20, 5])), m.name))
    actions.end_of_turn_conditions(s, Dice(Scripted([10] * 10)))  # (your turn ends: still charmed)
    assert "charmed" in s.character.conditions
    combat.monster_turn(s, Dice(Scripted([1, 1])), m)  # (it ends when the sprite's turn starts)
    assert combat.condition_source(s.character, "charmed") != m.id


def test_a_harpys_song_entrances_you_you_walk_to_it_and_it_ends_when_the_harpy_dies():
    s, d = game(20, 1)
    s.character.species = "human"
    combat.start_combat(s, d, [{"kind": "harpy", "range": "far"}])
    m = enemy(s)
    ch = s.character
    ch.hp = ch.hp_max = 300
    m.fly = 0  # (on the ground, not up in the air: you can walk to it)
    d.rng.faces = [1]  # the WIS save fails
    text = texts(combat.monster_turn(s, d, m))
    assert "Luring Song" in text and {"charmed", "incapacitated"} <= set(ch.conditions) and m.range == "far"
    _players_turn(s)
    text = texts(combat.end_turn(s, Dice(Scripted([1] * 20))))  # (the save at the end of the turn fails again)
    assert "Entranced, you walk toward Harpy" in text and m.range == "close"
    assert "Luring Song" not in text.split("walk toward")[1]  # (once a fight: then it claws)
    combat.damage_monster(s, Dice(), m, 100, "slashing")
    assert "charmed" not in ch.conditions and "incapacitated" not in ch.conditions


def test_a_harpys_song_doesnt_lure_a_druid_in_a_beasts_shape():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "harpy", "range": "far"}])
    s.character.shape = "wolf"
    s.character.effects.append("wild shape")
    assert s.character.form == "wolf"
    assert combat._choose_swap(s, enemy(s), False, instead=True) is None


def _wyrmling_turn(kind, faces):
    """Its fire or acid breath used up, so it uses its other breath."""
    s, d = game(20, 1)
    s.character.species = "human"
    combat.start_combat(s, d, [{"kind": kind, "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    next(sp for sp in m.specials if sp.get("recharge"))["ready"] = False
    d.rng.faces = list(faces)
    return s, m, texts(combat.monster_turn(s, d, m))


def test_a_gold_wyrmlings_weakening_breath_hampers_strength_and_takes_1d4_off_your_damage():
    s, m, text = _wyrmling_turn("gold dragon wyrmling", [1, 1, 1])  # (no recharge; the STR save fails)
    ch = s.character
    assert "Weakening Breath" in text and "weakened" in ch.conditions
    assert ch.condition_timers["weakened"]["save"] == "STR"
    events, _ = actions.saving_throw(s, Dice(Scripted([15, 3])), "STR")
    assert "disadvantage" in texts(events)
    _players_turn(s)
    s.encounter.action_used = False
    hp = m.hp
    text = texts(combat.player_attack(s, Dice(Scripted([19, 6, 3, 2])), m.name))  # a hit for 9 (Savage
    assert "weakened: 1d4 off" in text and hp - m.hp == 7  # Attacker: 9 or 6), then 2 off


def test_a_copper_wyrmlings_slowing_breath_takes_your_reaction_and_your_bonus_action():
    s, _, text = _wyrmling_turn("copper dragon wyrmling", [1, 1, 1])
    ch, enc = s.character, s.encounter
    assert "Slowing Breath" in text and "slowed" in ch.conditions and enc.reaction_used
    _players_turn(s)
    combat._begin_player_turn(s)
    assert enc.reaction_used and actions.spend(s, "action") is None
    assert "not both" in actions.spend(s, "bonus")


def test_weakened_takes_1d4_off_a_thrown_vial_of_acid_too():
    s, m, _ = _wyrmling_turn("gold dragon wyrmling", [1, 1, 1])
    assert "weakened" in s.character.conditions
    _players_turn(s)
    s.encounter.action_used = False
    s.character.add_item("vial of acid")
    hp = m.hp
    text = texts(combat.throw_item(s, Dice(Scripted([1, 4, 4, 3])), "vial of acid", m.name))
    assert "- 1d4 [3]" in text and hp - m.hp == 5


def test_your_reaction_comes_back_when_slowed_ends_with_your_turn():
    s, _, _ = _wyrmling_turn("copper dragon wyrmling", [1, 1, 1])
    assert s.encounter.reaction_used
    actions.end_of_turn_conditions(s, Dice(Scripted([10] * 5)))  # (the end of your next turn)
    assert "slowed" not in s.character.conditions and not s.encounter.reaction_used



# ── Stage 9: spellcasters ─────────────────────────────────────────────────────

def _caster(kind, faces, rng="far", species="human"):
    s, d = game(20, 1)
    s.character.species = species
    combat.start_combat(s, d, [{"kind": kind, "range": rng}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    d.rng.faces = list(faces)
    return s, m, texts(combat.monster_turn(s, d, m))


def test_a_mage_casts_fireball_twice_then_cone_of_cold_then_falls_back_on_arcane_bursts():
    s, m, text = _caster("mage", [6] * 9 + [1])  # 9d6 = 54, the DEX save fails
    assert "casts Fireball" in text and s.character.hp == 300 - 54
    combat.monster_turn(s, Dice(Scripted([1] * 20)), m)
    text = texts(combat.monster_turn(s, Dice(Scripted([8] * 8 + [1])), m))
    assert "casts Cone of Cold" in text and "64 cold" in text
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 20)), m))
    assert "Fireball" not in text and "Cone" not in text


def test_a_mage_in_your_reach_misty_steps_away():
    _, m, text = _caster("mage", [1] * 30, rng="close")
    assert "casts Misty Step" in text and m.range == "far" and m.used.count("Misty Step") == 1


def test_a_mages_shield_turns_a_hit_and_counterspell_stops_a_spell():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "mage", "range": "close"}])
    m = enemy(s)
    _players_turn(s)
    s.encounter.action_used = False
    text = texts(combat.player_attack(s, Dice(Scripted([12, 5, 5])), m.name))  # 12 + 5 = 17 hits AC 15, not 20
    assert "casts Shield" in text and "MISS" in text and "shield" in m.flags
    assert m.used.count("Protective Magic") == 1


def test_a_mages_counterspell_stops_your_spell_but_you_keep_the_slot():
    from quill.character import premade
    from quill.state import GameState
    s = GameState(premade("wizard"), location="Test")
    combat.start_combat(s, Dice(Scripted([20, 1])), [{"kind": "mage", "range": "far"}])
    m = enemy(s)
    _players_turn(s)
    ch = s.character
    spell = next(k for k in ch.spells if k == "magic missile")
    used = list(ch.slots_used)
    text = texts(combat.cast_spell(s, Dice(Scripted([1])), spell, [m.name]))  # the CON save fails
    assert "casts Counterspell" in text and "fizzles" in text and ch.slots_used == used
    assert s.encounter.action_used and m.used.count("Protective Magic") == 1


def test_magic_resistance_gives_advantage_on_saves_against_spells():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "night hag"}])
    m = enemy(s)
    ev, _ = combat._monster_save(Dice(Scripted([3, 15])), m, "WIS", 14, magic=True)
    assert "advantage" in ev.text
    ev, _ = combat._monster_save(Dice(Scripted([3, 15])), m, "WIS", 14)
    assert "advantage" not in ev.text


def test_a_spirit_nagas_hold_person_lasts_while_it_concentrates_and_hurting_it_can_break_it():
    s, m, text = _caster("spirit naga", [1])  # the WIS save fails
    ch = s.character
    assert "casts Hold Person" in text and "paralyzed" in ch.conditions and m.concentrating == "Hold Person"
    text = texts(combat.damage_monster(s, Dice(Scripted([1])), m, 30, "fire"))  # DC 15 CON save: 1 + 5 fails
    assert "loses its focus" in text and "paralyzed" not in ch.conditions and not m.concentrating


def test_hold_person_doesnt_work_on_a_druid_in_a_beasts_shape():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "spirit naga", "range": "far"}])
    s.character.shape = "wolf"
    s.character.effects.append("wild shape")
    sp = combat._choose_swap(s, enemy(s), False, instead=True)
    assert sp["name"] == "Lightning Bolt"


def test_a_night_hags_phantasmal_killer_hurts_again_on_each_failed_save():
    s, _, text = _caster("night hag", [5, 5, 5, 5, 1])  # 4d10 = 20, the WIS save fails
    ch = s.character
    assert "casts Phantasmal Killer" in text and "haunted" in ch.conditions and ch.hp == 280
    actions.end_of_turn_conditions(s, Dice(Scripted([1, 4, 4, 4, 4])))  # fails again: 16 more
    assert ch.hp == 264 and "haunted" in ch.conditions
    actions.end_of_turn_conditions(s, Dice(Scripted([20])))
    assert "haunted" not in ch.conditions


def test_a_night_hags_magic_missile_only_from_out_of_reach():
    s, m, text = _caster("night hag", [1] * 30, rng="far")
    m.used += ["Phantasmal Killer"] * 2
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 30)), m))
    assert "casts Magic Missile" in text and "always hits" in text
    m.range = "close"
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 30)), m))
    assert "Magic Missile" not in text and "Claw" in text


def test_a_green_hags_ray_of_sickness_poisons_you_until_the_end_of_its_next_turn():
    s, m, text = _caster("green hag", [1] * 20)
    assert "Invisibility" in text and "invisible" in m.conditions
    text = texts(combat.monster_turn(s, Dice(Scripted([10, 15, 2, 2, 2, 2])), m))  # with advantage: a hit
    ch = s.character
    assert "Ray of Sickness" in text and "poisoned" in ch.conditions and "invisible" not in m.conditions
    actions.end_of_turn_conditions(s, Dice(Scripted([20] * 5)))  # your turn ends: still poisoned
    s.encounter.round += 1
    assert "poisoned" in ch.conditions
    combat.monster_turn(s, Dice(Scripted([1] * 20)), m)  # the end of its next turn
    assert "poisoned" not in ch.conditions


def test_a_saved_phantasmal_killer_still_does_half_and_ends():
    s, m, _ = _caster("night hag", [5, 5, 5, 5, 20])  # 4d10 = 20, the WIS save succeeds
    assert s.character.hp == 290 and "haunted" not in s.character.conditions and not m.concentrating


def test_your_shield_stops_a_night_hags_magic_missile(monkeypatch):
    from quill.character import premade
    from quill.state import GameState
    from tests.test_rules2024 import _answer
    s = GameState(premade("wizard"), location="Test")
    if "shield" not in s.character.spells:
        s.character.spells.append("shield")
    combat.start_combat(s, Dice(Scripted([20, 1])), [{"kind": "night hag", "range": "far"}])
    m = enemy(s)
    m.used += ["Phantasmal Killer"] * 2
    hp = s.character.hp
    asked = _answer(monkeypatch, 0)  # cast Shield
    text = texts(combat.monster_turn(s, Dice(Scripted([4] * 10)), m))
    assert asked and "darts burst" in text and s.character.hp == hp and "shield spell" in s.character.effects


def test_a_stunned_caster_loses_its_spell():
    s, m, _ = _caster("spirit naga", [1])  # Hold Person: the save fails
    assert "paralyzed" in s.character.conditions
    combat._add_condition(m, "stunned", 1)
    text = texts(combat._focus_check(s))
    assert "can't keep its focus" in text and "paralyzed" not in s.character.conditions and not m.concentrating


def test_a_caster_stops_concentrating_once_you_shake_off_its_spell():
    s, m, _ = _caster("spirit naga", [1])
    actions.end_of_turn_conditions(s, Dice(Scripted([20])))
    assert "paralyzed" not in s.character.conditions
    text = texts(combat.damage_monster(s, Dice(Scripted([1])), m, 30, "fire"))
    assert "keep its" not in text and not m.concentrating


def test_an_invisible_mage_that_casts_shield_can_be_seen_again():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "mage", "range": "close"}])
    m = enemy(s)
    combat._add_condition(m, "invisible")
    m.concentrating = "Invisibility"
    _players_turn(s)
    s.encounter.action_used = False
    text = texts(combat.player_attack(s, Dice(Scripted([19, 12, 5, 5])), m.name))  # (disadvantage: 12 + 5 = 17)
    assert "casts Shield" in text and "invisible" not in m.conditions and not m.concentrating


def test_no_counterspell_against_an_invisible_hero():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "mage", "range": "far"}])
    s.character.conditions.append("invisible")
    assert combat._counterspell(s, Dice(Scripted([1])), "fireball") == ([], False)


def test_a_second_ray_of_sickness_keeps_you_poisoned_longer():
    s, m, _ = _caster("green hag", [1] * 20)  # (it vanishes first)
    combat.monster_turn(s, Dice(Scripted([10, 15, 2, 2, 2, 2])), m)
    assert s.character.condition_timers["poisoned"]["its_turn_end"] == s.encounter.round
    s.encounter.round += 1
    m.range = "far"
    combat.monster_turn(s, Dice(Scripted([15, 2, 2, 2, 2])), m)  # hit again: still poisoned after this turn
    assert "poisoned" in s.character.conditions



def test_an_onis_regeneration_and_its_invisibility_before_it_strikes():
    s, m, _ = _caster("oni", [20] * 30, rng="close")  # (the hero saves against its Sleep: it keeps attacking)
    m.hp -= 30
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 30)), m))
    assert "regenerates 10 HP" in text and m.hp == m.hp_max - 20
    assert "casts Invisibility" in text


def test_an_onis_sleep_then_it_holds_off_and_strikes_you_once_youre_out_cold():
    s, m, text = _caster("oni", [1] * 30, rng="close")  # the WIS save fails
    ch = s.character
    assert "casts Sleep" in text and "incapacitated" in ch.conditions and "holds back" in text
    actions.end_of_turn_conditions(s, Dice(Scripted([1])))  # fails again: out cold
    assert "unconscious" in ch.conditions and ch.condition_timers["unconscious"].get("concentration")
    text = texts(combat.monster_turn(s, Dice(Scripted([15, 15] + [4] * 20)), m))
    assert "CRIT" in text and "unconscious" not in ch.conditions  # (the blow wakes you)


def test_an_elf_cant_be_put_to_sleep():
    s, d = game(20, 1)
    s.character.species = "elf"
    combat.start_combat(s, d, [{"kind": "couatl"}])
    assert combat._choose_swap(s, enemy(s), True, instead=True)["name"] == "Constrict"


def test_a_couatls_coils_grab_and_restrain_you():
    s, m, _ = _caster("couatl", [20, 1, 3], rng="close")  # Sleep saved; then Constrict: STR save fails
    m.used.append("Sleep")
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 3])), m))
    ch = s.character
    assert "Constrict" in text and ch.grappled_by["id"] == m.id and "restrained" in ch.conditions


def test_an_incubus_nightmare_puts_a_worn_down_hero_to_sleep_and_its_curse_spoils_short_rests():
    s, m, _ = _caster("incubus", [20] * 40, rng="close")  # (the hero saves against everything)
    ch = s.character
    ch.hp = 15
    next(sp for sp in m.specials if sp["name"] == "Nightmare")["ready"] = True
    m.used.append("Hypnotic Pattern")
    text = texts(combat.monster_turn(s, Dice(Scripted([6, 1] + [1] * 20)), m))  # recharged; the save fails
    assert "Nightmare" in text and "unconscious" in ch.conditions and ch.hp == 15
    ch.condition_timers.pop("unconscious")
    ch.conditions.remove("unconscious")
    ch.hp = 100
    combat.monster_turn(s, Dice(Scripted([1, 15, 2, 2, 2, 1])), m)  # no recharge; a Restless Touch hits
    assert "restless" in ch.conditions
    combat.damage_monster(s, Dice(), m, 100, "radiant")
    assert "restless" not in ch.conditions


def test_a_lamias_corrupting_touch_charms_and_poisons_you_for_an_hour():
    s, m, text = _caster("lamia", [1] * 30, rng="close")
    ch = s.character
    assert "Corrupting Touch" in text and {"charmed", "poisoned"} <= set(ch.conditions)
    assert combat.condition_source(ch, "charmed") == m.id


def test_a_dryads_entangle_holds_you_until_you_break_free():
    s, _, text = _caster("dryad", [1] * 10)
    ch = s.character
    assert "casts Entangle" in text and "restrained" in ch.conditions and ch.grappled_by["name"] == "the vines"
    _players_turn(s)
    combat.escape(s, Dice(Scripted([20])))
    assert "restrained" not in ch.conditions and not ch.grappled_by



def test_an_incubus_doesnt_break_its_own_hypnotic_pattern_with_a_nightmare():
    s, m, text = _caster("incubus", [1] * 10, rng="close")  # no Nightmare yet (no recharge); the pattern holds
    ch = s.character
    assert "Hypnotic Pattern" in text and "charmed" in ch.conditions
    next(sp for sp in m.specials if sp["name"] == "Nightmare")["ready"] = True
    text = texts(combat.monster_turn(s, Dice(Scripted([6] + [1] * 20)), m))
    assert "Nightmare" not in text and "charmed" in ch.conditions



def test_an_oni_regenerates_even_on_a_turn_it_cant_act():
    s, m, _ = _caster("oni", [20] * 30, rng="close")
    m.hp -= 30
    combat._add_condition(m, "stunned", 2)
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 10)), m))
    assert "regenerates 10 HP" in text


def test_an_incubus_curse_lasts_if_it_flees_and_starts_over_on_a_new_hit():
    s, m, _ = _caster("incubus", [20] * 40, rng="close")
    ch = s.character
    m.used.append("Hypnotic Pattern")
    combat.monster_turn(s, Dice(Scripted([1, 15, 2, 2, 2, 1])), m)  # a Restless Touch hits
    assert "restless" in ch.conditions
    s.advance(600)
    combat.monster_turn(s, Dice(Scripted([1, 15, 2, 2, 2, 1])), m)  # hit again: 24 hours from now
    assert ch.condition_timers["restless"]["until"] == s.clock + 1440
    m.status = "fled"
    combat._monster_gone(s, m)
    assert "restless" in ch.conditions


def test_a_lamias_poison_lands_even_if_the_charm_doesnt():
    s, d = game(20, 1)
    s.character.species = "human"
    combat.start_combat(s, d, [{"kind": "lamia"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    s.character.condition_timers["charmed"] = {}
    s.character.conditions.append("charmed")  # (already charmed: the touch adds the poison anyway)
    sp = m.specials[0]
    combat._use_swap(s, Dice(Scripted([1] * 10)), m, sp)
    assert "poisoned" in s.character.conditions and "poisoned" not in s.character.condition_timers.get(
        "charmed", {}).get("with", "")


def test_waking_from_sleep_leaves_you_prone_and_vines_need_athletics():
    s, _, _ = _caster("oni", [1] * 30, rng="close")
    actions.end_of_turn_conditions(s, Dice(Scripted([1])))
    ch = s.character
    assert {"unconscious", "prone"} <= set(ch.conditions)
    actions.damage_player(s, Dice(), [(5, "slashing")])
    assert "unconscious" not in ch.conditions and "prone" in ch.conditions
    s2, _, _ = _caster("dryad", [1] * 10)
    assert s2.character.grappled_by.get("athletics")


def test_hypnotic_pattern_cant_take_a_blinded_hero():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "incubus", "range": "far"}])
    s.character.conditions.append("blinded")
    assert combat._choose_swap(s, enemy(s), False, instead=True) is None



def test_a_priests_spirit_guardians_burn_you_while_you_stay_close():
    s, m, text = _caster("priest", [4, 4, 4, 1], rng="close")
    ch = s.character
    assert "casts Spirit Guardians" in text and ch.hp == 300 and m.concentrating == "Spirit Guardians"  # (not yet)
    _players_turn(s)
    s.encounter.round += 1
    text = texts(combat.end_turn(s, Dice(Scripted([4, 4, 4, 20] + [1] * 30))))  # you end your turn there: half
    assert "Spirit Guardians" in text and ch.hp <= 294


def test_spirit_guardians_only_once_a_turn_and_not_from_afar():
    s, m, _ = _caster("priest", [4, 4, 4, 1], rng="close")
    assert combat._zone(s, Dice(Scripted([4, 4, 4, 1])), m)  # (ending your turn there, say)
    hp = s.character.hp
    assert combat._zone(s, Dice(Scripted([4, 4, 4, 1])), m) == []  # (already burned this turn)
    m.range = "far"
    s.encounter.round += 1
    assert combat._zone(s, Dice(Scripted([4, 4, 4, 1])), m) == [] and s.character.hp == hp


def test_a_priest_heals_its_hurt_friend_with_healing_word():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "priest", "range": "far"}, {"kind": "bandit"}])
    priest = next(e for e in s.encounter.enemies() if e.kind == "priest")
    bandit = next(e for e in s.encounter.enemies() if e.kind != "priest")
    bandit.hp = 2
    text = texts(combat._bonus_action(s, Dice(Scripted([3, 3])), priest))
    assert "Healing Word" in text and bandit.hp == 2 + 9


def test_a_druids_moonbeam_follows_you_when_you_step_out():
    s, m, text = _caster("druid", [5, 5, 1])  # 2d10 = 10, the CON save fails
    ch = s.character
    assert "casts Moonbeam" in text and ch.hp == 290
    _players_turn(s)
    s.encounter.moved = True  # (only stood up: still in the beam)
    s.encounter.round += 1
    assert "Moonbeam" in texts(combat._zones_at_turn_end(s, Dice(Scripted([1, 1, 20])))) and ch.hp == 289
    s.encounter.stepped = True
    text = texts(combat._zones_at_turn_end(s, Dice()))
    assert "step out" in text
    s.encounter.round += 1
    text = texts(combat.monster_turn(s, Dice(Scripted([5, 5, 1])), m))
    assert "moves its Moonbeam back onto you" in text and ch.hp == 279 and "Verdant Wisp" not in text


def test_a_druid_keeps_its_moonbeam_rather_than_entangle_you():
    s, m, _ = _caster("druid", [5, 5, 1])
    assert combat._choose_swap(s, m, False, instead=True) is None  # (Entangle would end its Moonbeam)


def test_a_cultists_command_makes_you_grovel_and_lose_your_turn():
    s, m, text = _caster("cultist fanatic", [20, 1], species="elf")  # (an elf: Hold Person saved), Command fails
    ch = s.character
    m.used.append("Hold Person")
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 10)), m))
    assert "casts Command" in text and "commanded" in ch.conditions and "prone" not in ch.conditions
    _players_turn(s)
    assert "grovel" in texts(combat._begin_player_turn(s)) and "prone" in ch.conditions
    s.encounter.action_used = False
    assert "groveling" in texts(combat.player_attack(s, Dice(Scripted([20, 5])), m.name))
    actions.end_of_turn_conditions(s, Dice())
    assert "commanded" not in ch.conditions and "prone" in ch.conditions


def test_a_cultists_spiritual_weapon_strikes_each_turn_once_hold_person_is_spent():
    s, m, _ = _caster("cultist fanatic", [20] * 10)  # Hold Person: the save succeeds
    assert m.used == ["Hold Person"] and not m.concentrating
    text = texts(combat._bonus_action(s, Dice(Scripted([15, 4])), m))
    assert "casts Spiritual Weapon" in text and "HIT" in text and m.concentrating == "Spiritual Weapon"
    text = texts(combat._bonus_action(s, Dice(Scripted([15, 4])), m))
    assert "Spiritual Weapon" in text and m.used.count("Spiritual Weapon") == 1



def test_a_spiritual_weapon_strikes_from_beside_you_even_when_the_cultist_is_far():
    s, m, _ = _caster("cultist fanatic", [1] * 10)  # Hold Person: paralyzed
    m.concentrating = "Spiritual Weapon"
    text = texts(combat._bonus_action(s, Dice(Scripted([15, 15, 4])), m))  # (advantage; a hit from beside: a crit)
    assert m.range == "far" and "CRIT" in text


def test_no_entangle_on_a_hero_already_held():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "dryad", "range": "far"}])
    s.character.grappled_by = {"id": "x", "dc": 10, "name": "a bear"}
    assert combat._choose_swap(s, enemy(s), False, instead=True) is None


def _unicorn(rng="close", *others):
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "unicorn", "range": rng}, *others])
    u = next(e for e in s.encounter.enemies() if e.kind == "unicorn")
    s.character.hp = s.character.hp_max = 300
    return s, u


def test_a_unicorn_strikes_with_its_horn_right_after_your_turn():
    s, u = _unicorn()
    _players_turn(s)
    text = texts(combat.end_turn(s, Dice(Scripted([15, 5] + [1] * 40))))
    assert text.index("Charging Horn") < text.index("Unicorn casts Entangle")  # (before its own turn)
    assert u.legendary_left == 3  # (and none after its own turn)


def test_legendary_actions_run_out_come_back_at_its_turn_and_stop_while_it_cant_act():
    s, u = _unicorn()
    for _ in range(3):
        assert "Charging Horn" in texts(combat._legendary(s, Dice(Scripted([1])), None))
    assert u.legendary_left == 0 and combat._legendary(s, Dice(Scripted([1])), None) == []
    combat.monster_turn(s, Dice(Scripted([1] * 40)), u)
    assert u.legendary_left == 3
    u.conditions.append("stunned")
    assert combat._legendary(s, Dice(Scripted([1])), None) == []
    assert combat._legendary(s, Dice(Scripted([1])), u) == []


def test_a_unicorns_shimmering_shield_guards_its_hurt_friend_until_its_next_turn_ends():
    s, u = _unicorn("close", {"kind": "bandit"})
    b = next(e for e in s.encounter.enemies() if e.kind != "unicorn")
    b.hp = 2
    text = texts(combat._legendary(s, Dice(Scripted([3, 3, 3])), None))
    assert "Shimmering Shield" in text and b.temp_hp == 9 and combat._ac_against(b)[0] == b.ac + 2
    assert "Charging Horn" in texts(combat._legendary(s, Dice(Scripted([1])), None))  # (the shield: once a round)
    combat.damage_monster(s, Dice(), b, 10, "slashing")
    assert b.temp_hp == 0 and b.hp == 1
    combat._its_turn_over(s.encounter, u)
    assert "ac_bonus" not in b.flags


def test_a_unicorn_shields_itself_when_it_cant_reach_you():
    s, u = _unicorn("far")
    assert "on itself" in texts(combat._legendary(s, Dice(Scripted([3, 3, 3])), None))
    assert u.temp_hp == 9 and combat._legendary(s, Dice(Scripted([1])), None) == []


def test_legendary_resistance_turns_three_failed_saves_into_successes():
    _, u = _unicorn()
    for _ in range(3):
        ev, ok = combat._monster_save(Dice(Scripted([1])), u, "CON", 20)
        assert ok and "Legendary Resistance" in ev.text
    assert combat._monster_save(Dice(Scripted([1])), u, "CON", 20)[1] is False


def test_a_unicorns_blessing_heals_a_friend_but_never_itself():
    s, u = _unicorn("close", {"kind": "bandit"})
    b = next(e for e in s.encounter.enemies() if e.kind != "unicorn")
    u.hp = 10
    assert "Blessing" not in texts(combat._bonus_action(s, Dice(Scripted([4, 4])), u))
    b.hp = 2
    assert "Unicorn's Blessing" in texts(combat._bonus_action(s, Dice(Scripted([4, 4])), u)) and b.hp == b.hp_max



def test_a_shimmering_shield_on_a_friend_ends_when_the_unicorn_dies():
    s, u = _unicorn("close", {"kind": "bandit"})
    b = next(e for e in s.encounter.enemies() if e.kind != "unicorn")
    b.hp = 2
    combat._legendary(s, Dice(Scripted([3, 3, 3])), None)
    combat.damage_monster(s, Dice(), u, 500, "slashing")
    assert u.status == "dead" and "ac_bonus" not in b.flags and b.temp_hp == 9


def _wet(kind, rng="close", *others):
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": kind, "range": rng}, *others], underwater=True)
    m = next(e for e in s.encounter.enemies() if e.kind == kind)
    s.character.hp = s.character.hp_max = 300
    return s, m


def test_a_shark_can_only_fight_underwater():
    s, d = game(20, 1)
    assert "only live underwater" in texts(combat.start_combat(s, d, [{"kind": "hunter shark"}]))
    s, d = game(20, 1)
    events = gm_tools._start_combat(s, d, {"enemies": [{"kind": "hunter shark"}], "underwater": True})
    assert s.encounter.underwater and "Underwater!" in texts(events)
    assert "hold your breath for 30 turns" in texts(events)
    assert "underwater" in s.summary_for_gm()


def test_underwater_a_swing_drags_but_a_stab_and_magic_dont():
    s, m = _wet("hunter shark")
    enc = s.encounter
    assert combat._water_drag(enc, False, False, "slashing") == -1  # (a scimitar)
    assert combat._water_drag(enc, False, False, "piercing") == 0  # (a spear)
    assert combat._water_drag(enc, True, False, "slashing") == 0  # (a swimmer)
    assert combat._water_drag(enc, True, True, "piercing") == -1  # (any shot)
    assert combat._water_drag(enc, False, True, "radiant") == 0  # (magic)
    text = texts(combat.player_attack(s, Dice(Scripted([15, 3, 4, 4])), m.name, "scimitar"))
    assert "a swing drags" in text and "disadvantage" in text


def test_fire_is_halved_underwater_for_everyone():
    s, m = _wet("hunter shark")
    combat.damage_monster(s, Dice(), m, {"fire": 10})
    assert m.hp == 40
    actions.damage_player(s, Dice(), 10, "fire")
    assert s.character.hp == 295


def test_swimming_takes_twice_the_movement():
    s, m = _wet("hunter shark")
    s.character.level = 3  # (no Roving yet: a ranger swims from level 6)
    s.encounter.moves_left = 1
    assert "Dash first" in texts(combat.move_player(s, Dice(), "far"))
    s.encounter.moves_left = 2
    combat.move_player(s, Dice(Scripted([1] * 5)), "far")
    assert m.range == "far" and s.encounter.moves_left == 0


def test_you_hold_your_breath_then_drown_until_you_can_breathe_again():
    s, _ = _wet("hunter shark")
    s.encounter.breath = 1
    assert combat._hold_breath(s) == [] or s.encounter.breath == 0
    assert "drowning" in texts(combat._hold_breath(s)) and s.character.exhaustion == 1
    combat.end_combat(s, "victory")
    assert s.character.exhaustion == 0


def test_a_shark_smells_blood_and_swims_in_fast():
    s, m = _wet("hunter shark", "far")
    s.character.hp = 299
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 15, 3, 3, 3])), m))
    assert "rushes in" in text and "smells your blood" in text and "advantage" in text


def test_a_landlubber_swims_slowly_and_swings_clumsily_underwater():
    s, _ = _wet("hunter shark", "close", {"kind": "bandit", "range": "far"})
    b = next(e for e in s.encounter.enemies() if e.kind == "bandit")
    assert combat._closing(b, False, True) == "dash" and combat._closing(b, False, False) == "walk"
    b.range = "close"
    assert "swing drags" in texts(combat._monster_attack(s, Dice(Scripted([10, 10, 3])), b, b.attacks[0]))


def test_a_giant_octopus_squirts_ink_and_lets_go_when_hurt():
    s, m = _wet("giant octopus")
    s.character.grappled_by = {"id": m.id, "dc": 13, "name": m.name}
    s.character.conditions += ["grappled", "restrained"]
    text = texts(combat.damage_monster(s, Dice(), m, 5, "slashing"))
    assert "ink" in text and m.range == "far" and "invisible" in m.conditions and not s.character.grappled_by
    assert combat.damage_monster(s, Dice(), m, 5, "slashing") and m.used.count("Ink Cloud") == 1


def test_an_octopus_inks_when_you_end_your_turn_beside_it():
    s, m = _wet("octopus")
    assert "ink" in texts(combat._ink_near(s)) and m.range == "far"


def test_a_sahuagin_swims_straight_in_with_its_bonus_action():
    s, m = _wet("sahuagin warrior", "far")
    assert "swims straight at you" in texts(combat._bonus_action(s, Dice(), m)) and m.range == "close"


def test_a_sea_hags_vile_appearance_frightens_you_each_turn_until_you_shrug_it_off():
    s, m = _wet("sea hag")
    ch = s.character
    m.used = []  # (it was rolled once already, as your first turn began)
    combat._auras(s, Dice(Scripted([1])))
    assert "frightened" in ch.conditions and combat.condition_source(ch, "frightened") == m.id
    combat._auras(s, Dice(Scripted([20])))
    assert "frightened" not in ch.conditions and "Vile Appearance" in m.used
    assert combat._auras(s, Dice(Scripted([1]))) == []


def test_a_sea_hags_death_glare_drops_a_frightened_worn_down_hero():
    s, m = _wet("sea hag")
    ch = s.character
    assert combat._choose_swap(s, m, True, instead=True) is None  # (not frightened: no glare)
    ch.conditions.append("frightened")
    ch.hp = 15
    text = texts(combat._use_swap(s, Dice(Scripted([4, 4, 4, 1])), m, combat._choose_swap(s, m, True, instead=True)))
    assert "stops your heart" in text and ch.hp == 0
    assert not m.specials[1]["ready"]


def test_a_water_elementals_whelm_holds_you_inside_it_to_drown():
    s, m = _wet("water elemental")
    ch = s.character
    sp = combat._choose_swap(s, m, True, instead=True)
    text = texts(combat._use_swap(s, Dice(Scripted([5, 5, 5, 5, 1])), m, sp))
    assert ch.hp == 300 - 24 and {"grappled", "restrained"} <= set(ch.conditions) and "can't breathe" in text
    assert "drowning" in texts(combat._hold_breath(s)) and s.encounter.breath == 30
    assert "pounds you" in texts(combat._drowning_grip(s, Dice(Scripted([4, 4])), m)) and ch.hp == 268
    assert combat._choose_swap(s, m, True, instead=True) is None  # (it has to recharge)


def test_cold_slows_a_water_elemental_until_the_end_of_its_next_turn():
    s, m = _wet("water elemental", "far")
    s.encounter.underwater = False
    combat.damage_monster(s, Dice(), m, 5, "cold")
    assert "frozen" in m.flags and combat._closing(m, False, False) is None  # (30 - 20 = 10 feet: not enough)
    combat._its_turn_over(s.encounter, m)
    assert "frozen" in m.flags  # (not its next turn yet)
    combat.monster_turn(s, Dice(Scripted([1] * 20)), m)
    combat._its_turn_over(s.encounter, m)
    assert "frozen" not in m.flags


def test_whelm_drowns_you_even_on_land():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "water elemental"}])
    s.character.grappled_by = {"id": enemy(s).id, "dc": 14, "name": "Water Elemental", "drowns": "2d8"}
    assert "drowning" in texts(combat._hold_breath(s)) and s.character.exhaustion == 1


def test_a_merfolk_spear_thrown_underwater_drags_and_a_punch_doesnt():
    s, m = _wet("merfolk skirmisher", "far")
    text = texts(combat._monster_attack(s, Dice(Scripted([15, 15, 3, 2])), m, m.attacks[0]))
    assert "a shot slows" in text
    m.range = "close"
    text = texts(combat.player_attack(s, Dice(Scripted([15, 3, 4, 4])), m.name, unarmed="damage"))
    assert "drags" not in text


def test_a_druid_as_a_black_bear_swims():
    s, _ = _wet("hunter shark")
    s.character.shape = "black bear"
    s.character.effects.append("wild shape")
    assert combat.hero_swims(s.character)
    s.character.shape = "wolf"
    assert not combat.hero_swims(s.character)


def test_breathing_again_with_alter_self_ends_the_drowning():
    s, _ = _wet("hunter shark")
    s.encounter.breath = 0
    combat._hold_breath(s)
    assert s.character.exhaustion == 1
    s.character.concentration = "alter self"
    assert "breathe again" in texts(combat._hold_breath(s)) and s.character.exhaustion == 0


def test_a_swarm_bites_less_once_its_bloodied():
    s, m, _ = _caster("swarm of rats", [], rng="close")
    hp = s.character.hp
    combat._monster_attack(s, Dice(Scripted([15, 4, 4])), m, m.attacks[0])
    assert s.character.hp == hp - 8
    m.hp = 5
    combat._monster_attack(s, Dice(Scripted([15, 4])), m, m.attacks[0])
    assert s.character.hp == hp - 12


def test_a_swarm_shrugs_off_weapons_and_grabs_and_cant_be_healed():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "rat swarm"}, {"kind": "priest", "range": "far"}])
    swarm = next(e for e in s.encounter.enemies() if e.kind == "swarm of rats")
    priest = next(e for e in s.encounter.enemies() if e.kind == "priest")
    combat.damage_monster(s, Dice(), swarm, 6, "slashing")
    assert swarm.hp == 11 and not combat._add_condition(swarm, "prone")
    swarm.hp = 2
    assert "Healing Word" not in texts(combat._bonus_action(s, Dice(Scripted([4, 4])), priest)) and swarm.hp == 2


def test_a_raven_swarms_cacophony_deafens_and_rattles_you_until_its_next_turn():
    s, m, text = _caster("swarm of ravens", [1], rng="close")
    ch = s.character
    assert "Cacophony" in text and {"deafened", "rattled"} <= set(ch.conditions)
    assert rules.condition_effect(ch.conditions, "attack") == -1
    combat.monster_turn(s, Dice(Scripted([1] * 10)), m)  # (the start of its next turn)
    assert "deafened" not in ch.conditions and "rattled" not in ch.conditions


def test_crawling_claws_cant_be_turned_and_a_swarm_cant_be_grabbed():
    from quill.character import premade
    from quill.state import GameState
    s = GameState(premade("cleric"), location="Test")
    d = Dice(Scripted([20, 1]))
    combat.start_combat(s, d, [{"kind": "crawling claws"}])
    m = enemy(s)
    text = texts(combat.channel_divinity(s, Dice(Scripted([1, 1])), "turn undead"))
    assert "can't be turned" in text and "turned" not in m.flags
    s.encounter.action_used = False
    text = texts(combat.unarmed_strike(s, Dice(Scripted([1, 1, 1])), m, "grapple"))
    assert "can't be grabbed" in text


def test_a_noble_parries_one_melee_hit_a_round():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "noble"}])
    m = enemy(s)
    text = texts(combat.player_attack(s, Dice(Scripted([11, 4, 4])), m.name, "scimitar"))  # 11 + 5 = 16 vs AC 15 + 2
    assert "parries" in text and m.hp == 9 and m.reaction_used


def test_a_stirge_latches_on_drinks_each_turn_and_can_be_pulled_off():
    s, m, text = _caster("stirge", [15, 3], rng="close")
    ch = s.character
    assert "latches on" in text and "attached" in m.flags and ch.hp == 300 - 6
    text = texts(combat.monster_turn(s, Dice(Scripted([2, 2])), m))
    assert "drinks your blood" in text and ch.hp == 290 and "Proboscis" not in text
    _players_turn(s)
    s.encounter.action_used = False
    assert "tear" in texts(combat.escape(s, Dice())) and "attached" not in m.flags


def test_a_homunculus_bite_poisons_and_a_bad_fail_knocks_you_out():
    s, _, text = _caster("homunculus", [15, 5], rng="close")  # the CON save: 5 + 2 = 7, 5 short of DC 12
    ch = s.character
    assert "poisoned" in ch.conditions and "unconscious" in ch.conditions and "worse" in text
    actions.damage_player(s, Dice(), 1, "slashing")
    assert "unconscious" not in ch.conditions and "poisoned" in ch.conditions


def test_a_pseudodragon_sting_poisons_and_a_bad_fail_puts_you_to_sleep():
    s, m, _ = _caster("pseudodragon", [], rng="close")
    ch = s.character
    sp = combat._choose_swap(s, m, True, instead=True)
    combat._use_swap(s, Dice(Scripted([2, 2, 9])), m, sp)  # 9 + 2 = 11 vs DC 12: poisoned, not asleep
    assert "poisoned" in ch.conditions and "unconscious" not in ch.conditions and ch.hp == 296


def test_a_bloodied_boar_fights_with_fury():
    s, m, _ = _caster("boar", [1, 1], rng="close")
    m.hp = 5
    assert "bloodied fury" in texts(combat._monster_attack(s, Dice(Scripted([1, 1, 1])), m, m.attacks[0]))


def test_a_dretchs_fetid_cloud_leaves_you_one_action_and_no_reactions():
    s, _, text = _caster("dretch", [1], rng="close")
    ch = s.character
    assert "Fetid Cloud" in text and {"poisoned", "reeking"} <= set(ch.conditions) and s.encounter.reaction_used
    _players_turn(s)
    s.encounter.action_used, s.encounter.bonus_used = True, False
    assert "not both" in (actions.spend(s, "bonus") or "")


def test_a_made_up_creature_named_after_a_known_monster_gets_its_real_stats():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "custom", "name": "Stirge", "count": 2,
                                "custom": {"ac": 14, "hp": 7, "attack_bonus": 5, "damage": "1d4"}}])
    assert [e.kind for e in s.encounter.enemies()] == ["stirge", "stirge"] and enemy(s).hp == 5


def test_a_homunculus_bite_on_a_poisoned_hero_keeps_the_poison_going():
    s, m, _ = _caster("homunculus", [15, 12], rng="close")  # (12 + 2 = 14: it saves the first bite)
    ch = s.character
    actions.set_condition(s, "poisoned", True)
    ch.condition_timers["poisoned"] = {"its_turn_end": 0, "by": m.id}
    text = texts(combat._monster_attack(s, Dice(Scripted([15, 9])), m, m.attacks[0]))  # save 9 + 2 = 11
    assert "You stay poisoned" in text and ch.condition_timers["poisoned"]["its_turn_end"] == s.encounter.round
    assert "unconscious" not in ch.conditions


def test_the_fail_by_5_check_uses_the_poison_save_not_a_concentration_save():
    s, m, _ = _caster("pseudodragon", [], rng="close")
    ch = s.character
    ch.concentration = "bless"
    sp = combat._choose_swap(s, m, True, instead=True)
    combat._use_swap(s, Dice(Scripted([4, 4, 1, 20])), m, sp)  # Sting save 1 + 2 = 3; concentration 20
    assert "unconscious" in ch.conditions and ch.condition_timers["unconscious"].get("until")


def test_the_dretch_stench_ends_with_the_poison_and_the_reaction_comes_back():
    s, _, _ = _caster("dretch", [1], rng="close")
    actions.set_condition(s, "poisoned", False)
    assert "reeking" not in s.character.conditions and not s.encounter.reaction_used


def test_an_attached_stirge_comes_along_without_a_swing():
    s, m, _ = _caster("stirge", [15, 3], rng="close")
    assert "attached" in m.flags
    assert "Proboscis" not in texts(combat._leave_reach(s, Dice(Scripted([20, 6])))) and m.range == "close"


def test_a_boar_charge_doesnt_bowl_over_a_large_hero():
    s, m, _ = _caster("boar", [1, 1], rng="close")
    s.character.shape = "brown bear"
    s.character.effects.append("wild shape")
    text = texts(combat._monster_attack(s, Dice(Scripted([15, 2, 2])), m, m.attacks[0], charged=True))
    assert "prone" not in s.character.conditions and "knocks you flat" not in text


def test_a_mephit_explodes_when_it_dies_beside_you():
    s, m, _ = _caster("magma mephit", [1] * 9, rng="close")
    ch = s.character
    hp = ch.hp
    text = texts(combat.damage_monster(s, Dice(Scripted([6, 6, 1])), m, 99, "slashing"))  # 2d6 = 12; the save: 1
    assert "explodes" in text and ch.hp == hp - 12


def test_a_steam_mephit_is_blurred_unless_it_cant_act():
    _, m, _ = _caster("steam mephit", [1] * 9, rng="close")
    assert rules.attacked_effect(m.conditions, True) == -1
    assert rules.attacked_effect(m.conditions + ["paralyzed"], True) == 1


def test_steam_isnt_dampened_underwater_but_fire_is():
    s, _, _ = _caster("steam mephit", [1] * 9, rng="close")
    ch = s.character
    s.encounter.underwater = True
    hp = ch.hp
    actions.damage_player(s, Dice(), 8, "steam")
    assert ch.hp == hp - 8
    hp = ch.hp
    actions.damage_player(s, Dice(), 8, "fire")
    assert ch.hp == hp - 4


def test_a_magmin_sets_you_on_fire_and_you_drop_and_roll():
    s, _, text = _caster("magmin", [15, 2, 2], rng="close")
    ch = s.character
    assert "catch fire" in text and "burning" in ch.conditions
    _players_turn(s)
    hp = ch.hp
    text = texts(combat._auras(s, Dice(Scripted([3]))))
    assert "on fire" in text and ch.hp == hp - 3
    s.encounter.action_used = False
    combat.escape(s, Dice())
    assert "burning" not in ch.conditions and "prone" in ch.conditions


def test_a_satyr_mocks_from_afar_and_kicks_up_close():
    _, _, text = _caster("satyr", [1, 4])
    assert "Mockery" in text
    _, _, text = _caster("satyr", [15, 2])
    assert "Hooves" in text or "Mockery" in text
    _, _, text = _caster("satyr", [15, 2], rng="close")
    assert "Hooves" in text and "Mockery" not in text


def test_a_troll_limb_wont_stay_down_unless_its_burned():
    s, m, _ = _caster("troll limb", [1, 1, 1], rng="close")
    text = texts(combat.damage_monster(s, Dice(), m, 99, "slashing"))
    assert m.active and m.hp == 0 and "unconscious" in m.conditions and "knitting" in text
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m))
    assert "rises again" in text and m.hp == 5 and "unconscious" not in m.conditions
    combat.damage_monster(s, Dice(), m, 99, "slashing")
    combat.damage_monster(s, Dice(), m, 3, "fire")
    assert m.status == "dead"


def test_fire_stops_a_troll_limb_regrowing_for_a_turn():
    s, m, _ = _caster("troll limb", [1, 1, 1], rng="close")
    combat.damage_monster(s, Dice(), m, 5, "fire")
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m))
    assert "can't regenerate" in text and m.hp == 9
    combat.damage_monster(s, Dice(), m, 4, "acid")
    combat.damage_monster(s, Dice(), m, 99, "slashing")
    assert m.status == "dead"  # (burned, then cut down: it can't regrow, so it's dead now)


def test_a_death_dogs_bite_brings_a_sickness_that_lasts():
    s, m, _ = _caster("death dog", [15, 2, 1, 1], rng="close")  # bite, poisoned (1 + 2), then a miss
    ch = s.character
    assert "poisoned" in ch.conditions and ch.sickness == {"save": "CON", "dc": 12}
    combat._monster_attack(s, Dice(Scripted([15, 2, 1, 7])), m, m.attacks[0])  # fails again: 7 off max HP
    assert ch.hp_max == 293
    combat.end_combat(s, "victory")
    assert "poisoned" in ch.conditions
    s.last_long_rest = None
    actions.long_rest(s, Dice(Scripted([2])))  # (2 + 2: still sick)
    assert ch.hp_max == 293 and "poisoned" in ch.conditions
    s.last_long_rest = -10_000
    actions.long_rest(s, Dice(Scripted([18])))
    assert ch.hp_max == 300 and "poisoned" not in ch.conditions


def test_a_dust_mephits_blinding_breath_lasts_until_the_end_of_its_next_turn():
    s, m, _ = _caster("dust mephit", [], rng="close")
    sp = next(x for x in m.specials if x["name"] == "Blinding Breath")
    combat._use_swap(s, Dice(Scripted([1])), m, sp)
    ch = s.character
    assert "blinded" in ch.conditions and "its_turn_end" in ch.condition_timers["blinded"]


def test_a_rust_monster_rusts_your_metal_armor():
    s, m, text = _caster("rust monster", [1, 1, 1], rng="close")  # (studded leather: it goes for the scimitar)
    ch = s.character
    assert text.count("antennae flick at your scimitar") == 2 and ch.wear == {"scimitar": 2}
    ch.wear.clear()
    ch.add_item("chain shirt")
    ch.armor = "chain shirt"
    ac = ch.ac
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m))  # the bite misses; both saves fail
    assert text.count("antennae flick at your chain shirt") == 2 and ch.wear == {"chain shirt": 2}
    assert ch.ac == ac - 2


def test_a_rust_monster_rusts_the_blade_that_hits_it():
    s, d = game(15, 4, 4)
    combat.start_combat(s, d, [{"kind": "rust monster", "range": "close"}])
    m = enemy(s)
    text = texts(combat.player_attack(s, Dice(Scripted([15, 4, 4, 1])), m.name, "scimitar"))  # DEX save: 1
    assert "antennae flick" in text and s.character.wear == {"scimitar": 1} and m.reaction_used


def test_rusted_armor_falls_apart_at_ac_10_and_a_weapon_at_minus_5():
    s, m, _ = _caster("rust monster", [1, 1, 1], rng="close")
    ch = s.character
    ch.wear.clear()
    ch.add_item("chain shirt")
    ch.armor = "chain shirt"
    for _ in range(3):
        combat.corrode(s, "chain shirt", m.name)
    assert ch.armor is None and not ch.find_item("chain shirt") and "chain shirt" not in ch.wear
    for _ in range(4):
        combat.corrode(s, "scimitar", m.name)
    assert ch.wear["scimitar"] == 4 and ch.find_item("scimitar")
    assert ("corroded", -4) in combat._weapon_parts(ch, "scimitar", combat._weapon_stats("scimitar"), "DEX")
    assert "destroys" in texts(combat.corrode(s, "scimitar", m.name)) and not ch.find_item("scimitar")


def test_a_rust_monster_ignores_leather_and_wood():
    s, _, _ = _caster("rust monster", [1, 1, 1], rng="close")
    ch = s.character
    ch.armor = "leather"
    for item in list(ch.inventory):
        if item.name in ("scimitar", "shortsword"):
            ch.remove_item(item.name, item.qty)
    ch.add_item("quarterstaff")
    assert combat._rustable(s, True) is None and combat._rustable(s, False) == "leather"


def test_hitting_a_gray_ooze_eats_your_blade_and_its_touch_eats_your_armor():
    s, d = game(15, 4, 4)
    combat.start_combat(s, d, [{"kind": "gray ooze", "range": "close"}])
    m = enemy(s)
    combat.player_attack(s, Dice(Scripted([15, 4, 4])), m.name, "scimitar")
    assert s.character.wear.get("scimitar") == 1
    ch = s.character
    ch.add_item("leather")
    ch.armor = "leather"
    combat._monster_attack(s, Dice(Scripted([19, 1, 1])), m, m.attacks[0])
    assert ch.armor is None  # (leather: AC 11, so −1 leaves 10 and it's gone)


def test_a_darkmantle_that_strikes_with_advantage_covers_your_head():
    s, m, _ = _caster("darkmantle", [1, 1], rng="close")
    ch = s.character
    ch.conditions.append("prone")
    text = texts(combat._monster_attack(s, Dice(Scripted([15, 15, 3])), m, m.attacks[0]))
    assert "clings to you" in text and "blinded" in ch.conditions and s.encounter.breath > 0
    assert "clinging to you" in texts(combat._monster_attack(s, Dice(Scripted([2, 2])), m, m.attacks[0]))
    _players_turn(s)
    s.encounter.action_used = False
    combat.escape(s, Dice(Scripted([20])))
    assert "attached" not in m.flags and "blinded" not in ch.conditions


def test_a_shadow_drains_strength_until_a_long_rest():
    s, m, _ = _caster("shadow", [1, 1], rng="close")
    ch = s.character
    strength = ch.abilities["STR"]
    text = texts(combat._monster_attack(s, Dice(Scripted([15, 3, 3])), m, m.attacks[0]))
    assert "strength drains" in text and ch.abilities["STR"] == strength - 3 and ch.str_lost == 3
    combat.end_combat(s, "victory")
    s.last_long_rest = None
    actions.long_rest(s, Dice())
    assert ch.abilities["STR"] == strength and not ch.str_lost


def test_a_shadow_that_drains_your_last_strength_kills_you():
    s, m, _ = _caster("shadow", [1, 1], rng="close")
    ch = s.character
    ch.abilities["STR"] = 2
    text = texts(combat._monster_attack(s, Dice(Scripted([15, 3, 4])), m, m.attacks[0]))
    assert "died" in text and ch.death.dead


def test_mending_mends_a_rusted_dagger():
    from quill.character import premade
    from quill.state import GameState
    s = GameState(premade("wizard"), location="Test")
    ch = s.character
    ch.spells.append("mending")
    ch.add_item("dagger")
    ch.wear = {"dagger": 2}
    text = texts(combat.cast_spell(s, Dice(), "mending"))
    assert "whole again" in text and not ch.wear


def test_a_rust_monster_finds_the_dagger_in_a_wizards_belt():
    s, _, _ = _caster("rust monster", [1, 1, 1], rng="close")
    ch = s.character
    ch.armor = "leather"
    ch.wear.clear()
    for item in ("scimitar", "shortsword"):
        ch.remove_item(item, 1)
    ch.add_item("quarterstaff")
    ch.add_item("dagger")
    ch.weapon = "quarterstaff"
    assert combat._rustable(s, True) == "dagger"


def test_a_death_dogs_sickness_isnt_cured_by_another_poison_wearing_off():
    s, m, _ = _caster("death dog", [1, 1, 1, 1], rng="close")
    ch = s.character
    actions.set_condition(s, "poisoned", True, rounds=1)  # (a dretch's cloud, say)
    combat._monster_attack(s, Dice(Scripted([15, 2, 1])), m, m.attacks[0])  # first failure: sick, no HP lost
    assert ch.sickness and ch.hp_max == 300
    actions.set_condition(s, "poisoned", True, rounds=1)
    actions.set_condition(s, "poisoned", False)  # (that one wears off)
    assert "poisoned" in ch.conditions and ch.sickness


def test_a_blinding_breath_ends_when_the_mephit_dies():
    s, m, _ = _caster("dust mephit", [], rng="close")
    sp = next(x for x in m.specials if x["name"] == "Blinding Breath")
    combat._use_swap(s, Dice(Scripted([1])), m, sp)
    combat.damage_monster(s, Dice(Scripted([1, 1, 20])), m, 99, "slashing")
    assert "blinded" not in s.character.conditions


def test_a_dying_hero_still_burns():
    s, _, _ = _caster("magmin", [1, 1], rng="close")
    ch = s.character
    ch.hp = 0
    ch.conditions.append("unconscious")
    actions.set_condition(s, "burning", True)
    assert "on fire" in texts(combat._burn(s, Dice(Scripted([2])))) and ch.death.failures == 1


def test_a_held_hero_can_still_put_the_fire_out():
    s, _, _ = _caster("magmin", [1, 1], rng="close")
    ch = s.character
    actions.set_condition(s, "burning", True)
    ch.grappled_by = {"id": "x", "dc": 12, "name": "a bear"}
    ch.conditions.append("grappled")
    _players_turn(s)
    s.encounter.action_used = False
    combat.escape(s, Dice())
    assert "burning" not in ch.conditions and ch.grappled_by


def test_a_troll_limbs_burn_only_stops_its_next_turn():
    s, m, _ = _caster("troll limb", [1, 1, 1], rng="close")
    combat.damage_monster(s, Dice(), m, 3, "fire")
    m.hp = m.hp_max  # (healed back up before its turn)
    combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m)
    m.hp = 5
    assert "regenerates" in texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m))


def test_a_specters_touch_drains_max_hp():
    s, m, _ = _caster("specter", [1, 1], rng="close")
    ch = s.character
    text = texts(combat._monster_attack(s, Dice(Scripted([15, 4, 3])), m, m.attacks[0]))
    assert "max HP drops by 7" in text and ch.hp_max == 293


def test_a_quasits_claws_poison_you_until_its_next_turn():
    s, m, _ = _caster("quasit", [1, 1], rng="close")
    ch = s.character
    combat._monster_attack(s, Dice(Scripted([15, 2])), m, m.attacks[0])
    assert "poisoned" in ch.conditions and ch.condition_timers["poisoned"] == {"its_turn": True, "by": m.id}
    combat.monster_turn(s, Dice(Scripted([1, 1, 1, 1])), m)
    assert "poisoned" not in ch.conditions  # (its turn came round, and its claws missed)


def test_a_quasit_scares_you_once():
    s, m, _ = _caster("quasit", [], rng="close")
    sp = next(x for x in m.specials if x["name"] == "Scare")
    combat._use_swap(s, Dice(Scripted([1])), m, sp)
    ch = s.character
    assert "frightened" in ch.conditions and ch.condition_timers["frightened"].get("save") == "WIS"
    assert combat._spent(m, sp)


def test_an_imp_turns_invisible_then_stings():
    _, m, text = _caster("imp", [1, 1, 1])
    assert "Invisibility" in text and "invisible" in m.conditions


def test_a_sphinx_of_wonder_nudges_its_own_failed_save():
    _, m, _ = _caster("sphinx of wonder", [1, 1], rng="close")
    ev, ok = combat._roll_monster_save(Dice(Scripted([10])), m, "DEX", 14, False, 0, False)  # 10 + 3 = 13
    assert ok and "Burst of Ingenuity" in ev.text and m.used.count("Burst of Ingenuity") == 1
    m.reaction_used = False
    _, ok = combat._roll_monster_save(Dice(Scripted([5])), m, "DEX", 14, False, 0, False)  # 8: too far short
    assert not ok and m.used.count("Burst of Ingenuity") == 1


def test_a_darkmantle_already_clinging_covers_your_head_on_a_hit_with_advantage():
    s, m, _ = _caster("darkmantle", [1, 1], rng="close")
    ch = s.character
    combat._monster_attack(s, Dice(Scripted([15, 3])), m, m.attacks[0])  # no Advantage: it only clings
    assert "attached" in m.flags and "blinded" not in ch.conditions
    combat._monster_attack(s, Dice(Scripted([15, 15, 3])), m, m.attacks[0])  # (Advantage: it's clinging)
    assert "blinded" in ch.conditions and s.encounter.breath > 0


def test_mending_takes_a_minute_so_not_in_a_fight():
    from quill.character import premade
    from quill.state import GameState
    s = GameState(premade("wizard"), location="Test")
    s.character.spells.append("mending")
    combat.start_combat(s, Dice(Scripted([10, 10])), [{"kind": "rat"}])
    assert "1 minute to cast" in texts(combat.cast_spell(s, Dice(), "mending"))


def test_a_rust_monster_lashes_out_at_a_spell_attack_too():
    s, m, _ = _caster("rust monster", [1, 1, 1], rng="close")
    s.character.wear.clear()
    _players_turn(s)
    sp = {"damage": "1d8", "type": "lightning", "ranged": False}
    combat._spell_attack(s, Dice(Scripted([18, 3, 1])), "shocking grasp", sp, m, [("INT", 5)], 0, False)
    assert s.character.wear and m.reaction_used


def test_a_shadows_drain_lands_on_the_blow_that_drops_you():
    s, m, _ = _caster("shadow", [1, 1], rng="close")
    ch = s.character
    ch.hp = 3
    strength = ch.abilities["STR"]
    combat._monster_attack(s, Dice(Scripted([15, 3, 2])), m, m.attacks[0])
    assert ch.hp == 0 and ch.abilities["STR"] == strength - 2


def test_an_azer_scorches_you_at_the_end_of_its_turn():
    s, _, text = _caster("azer sentinel", [1, 4], rng="close")  # a miss, then the aura: 4
    assert "Fire Aura scorches you" in text and s.character.hp == 296


def test_a_bloodied_berserker_has_advantage_on_saves():
    _, m, _ = _caster("berserker", [1, 1], rng="close")
    m.hp = 30
    ev, _ = combat._roll_monster_save(Dice(Scripted([2, 18])), m, "DEX", 15, False, 0, False)
    assert "18" in ev.text and "saves" in ev.text


def test_a_centaur_tramples_you_from_afar():
    s, m, text = _caster("centaur trooper", [1] * 9)
    assert "charges straight over you" in text
    s.character.conditions.remove("prone")
    m.range = "far"
    for sp in m.specials:
        sp["ready"] = True
    text = texts(combat._bonus_action(s, Dice(Scripted([3, 3, 1])), m))  # damage 3 + 4, the STR save: 1
    assert "charges straight over you" in text and "prone" in s.character.conditions and m.range == "close"


def test_a_ghasts_stench_only_reaches_beside_it():
    s, m, _ = _caster("ghast", [1, 1])
    m.range = "far"
    assert "Stench" not in texts(combat._auras(s, Dice(Scripted([1]))))
    m.range = "close"
    combat._auras(s, Dice(Scripted([1])))
    assert "poisoned" in s.character.conditions


def test_a_wererat_bites_once_and_a_failed_save_curses_you():
    s, m, text = _caster("wererat", [15, 3, 3, 1, 15, 3], rng="close")  # Bite hits, the curse save fails
    assert "Bite" in text and "Scratch" in text and "cursed" in s.character.conditions
    text = texts(combat.monster_turn(s, Dice(Scripted([15, 3, 15, 3])), m))
    assert "Bite" not in text  # (already cursed: two Scratches)
    s.character.hp = 1
    text = " ".join(e.gm for e in actions.damage_player(s, Dice(), 5, "slashing"))
    assert "lycanthropy" in text


def test_an_ettercaps_web_strand_holds_you_in_a_web():
    s, _, text = _caster("ettercap", [1])
    assert "Web Strand" in text and "restrained" in s.character.conditions and s.character.grappled_by["web"] == 5


def test_life_drain_takes_the_full_damage_off_max_hp_even_past_zero():
    s, m, _ = _caster("specter", [1, 1], rng="close")
    ch = s.character
    ch.hp = 3
    combat._monster_attack(s, Dice(Scripted([15, 4, 3])), m, m.attacks[0])
    assert ch.hp == 0 and ch.hp_max == 293


def test_a_wererats_bite_that_drops_you_still_curses_you():
    s, m, _ = _caster("wererat", [1, 1, 1], rng="close")
    ch = s.character
    ch.hp = 2
    events = combat._monster_attack(s, Dice(Scripted([15, 3, 3, 1])), m, m.attacks[2])
    assert ch.hp == 0 and "cursed" in ch.conditions and "lycanthropy" in " ".join(e.gm for e in events)


def test_a_ghasts_stench_reaches_a_blinded_hero_but_a_sea_hags_face_does_not():
    s, m, _ = _caster("ghast", [1, 1], rng="close")
    ch = s.character
    ch.conditions, m.used = ["blinded"], []
    combat._auras(s, Dice(Scripted([1])))
    assert "poisoned" in ch.conditions
    s, m = _wet("sea hag")
    s.character.conditions = ["blinded"]
    m.used = []
    assert combat._auras(s, Dice(Scripted([1]))) == []


def test_a_ghasts_stench_doesnt_cut_a_longer_poison_short():
    s, _, _ = _caster("ghast", [1, 1], rng="close")
    ch = s.character
    ch.conditions = ["poisoned"]
    ch.condition_timers = {"poisoned": {"rounds": 5}}
    assert "Stench" not in texts(combat._auras(s, Dice(Scripted([1]))))
    assert ch.condition_timers["poisoned"] == {"rounds": 5}


def test_a_web_shrugs_off_bludgeoning_and_has_no_escape_dc(monkeypatch):
    s, _, text = _caster("ettercap", [1])
    assert "escape DC" not in text
    monkeypatch.setattr(combat, "_default_weapon", lambda ch: "mace")
    text = texts(combat.escape(s, Dice(Scripted([19, 19, 6]))))  # (restrained: Disadvantage)
    assert "not hurt by bludgeoning" in text and s.character.grappled_by["web"] == 5
    s, _, _ = _caster("ettercap", [1])
    monkeypatch.setattr(combat, "_default_weapon", lambda ch: "scimitar")
    combat.escape(s, Dice(Scripted([19, 19, 6])))
    assert not s.character.grappled_by and "restrained" not in s.character.conditions


def test_an_ettercap_cant_web_a_hero_it_cant_see():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "ettercap", "range": "far"}])
    m = enemy(s)
    s.character.conditions.append("invisible")
    combat.monster_turn(s, Dice(Scripted([1] * 9)), m)
    assert "restrained" not in s.character.conditions and m.specials[0]["ready"]


def test_a_centaur_cant_trample_a_large_hero():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "centaur trooper", "range": "far"}])
    m = enemy(s)
    s.character.shape = "brown bear"
    s.character.effects.append("wild shape")
    assert s.character.size == "large"
    assert "charges straight over you" not in texts(combat._bonus_action(s, Dice(Scripted([1] * 9)), m))


def test_a_rug_of_smothering_wraps_you_up_crushes_you_each_turn_and_shares_your_blows():
    s, m, text = _caster("animated rug of smothering", [15], rng="close")
    ch = s.character
    assert "wraps itself round you" in text and ch.hp == 300
    assert {"grappled", "restrained", "blinded"} <= set(ch.conditions) and s.encounter.breath > 0
    assert "keeps you wrapped up" in texts(combat.monster_turn(s, Dice(Scripted([15])), m))
    combat._auras(s, Dice(Scripted([4, 4])))
    assert ch.hp == 300 - 11
    combat.damage_monster(s, Dice(), m, 10, "slashing")
    assert m.hp == 27 - 5 and ch.hp == 300 - 16
    actions.release_grapple(s)
    assert not {"grappled", "restrained", "blinded"} & set(ch.conditions)


def test_a_gelatinous_cube_engulfs_you_and_you_haul_yourself_out():
    s, m, text = _caster("gelatinous cube", [3, 3, 3, 1], rng="close")  # 3d6 = 9, the DEX save fails
    ch = s.character
    assert "inside Gelatinous Cube" in text and ch.hp == 291 and s.encounter.swallowed_by == m.id
    assert "restrained" in ch.conditions and "blinded" not in ch.conditions
    combat.monster_turn(s, Dice(Scripted([2, 2, 2])), m)
    assert ch.hp == 285
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)
    text = texts(combat.escape(s, Dice(Scripted([20]))))
    assert "haul yourself out" in text and not s.encounter.swallowed_by
    assert "restrained" not in ch.conditions and "prone" not in ch.conditions


def test_a_gelatinous_cube_does_half_on_a_save_and_no_engulfing():
    s, _, _ = _caster("gelatinous cube", [3, 3, 4, 20], rng="close")
    assert s.character.hp == 295 and not s.encounter.swallowed_by


def test_a_gibbering_mouther_can_cost_you_your_turn():
    s, m, _ = _caster("gibbering mouther", [1, 1], rng="close")
    ch = s.character
    combat._auras(s, Dice(Scripted([1, 2])))  # the WIS save fails, the d8: 2
    assert "babbling" in ch.conditions and "turn is lost" in actions.cant_act(s)
    actions.end_of_turn_conditions(s, Dice())
    assert "babbling" not in ch.conditions
    m.range = "far"
    assert "Gibbering" not in texts(combat._auras(s, Dice(Scripted([1, 2]))))


def test_a_gibbering_mouthers_babble_can_make_you_swing_at_it():
    s, _, _ = _caster("gibbering mouther", [1, 1], rng="close")
    combat._begin_player_turn(s)
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    text = texts(combat._auras(s, Dice(Scripted([1, 8, 1, 1]))))  # the save fails, the d8: 8, then a miss
    assert "lash out wildly at Gibbering Mouther" in text and "babbling" in s.character.conditions


def test_a_gibbering_mouthers_bite_that_drops_you_absorbs_you():
    s, m, _ = _caster("gibbering mouther", [1, 1], rng="close")
    ch = s.character
    ch.hp = 5
    combat._monster_attack(s, Dice(Scripted([19, 6, 6])), m, m.attacks[0])
    assert ch.death.dead


def test_a_gibbering_mouthers_spittle_blinds_you_from_afar():
    s, _, text = _caster("gibbering mouther", [3, 3, 1])
    assert "Blinding Spittle" in text and "blinded" in s.character.conditions and s.character.hp == 294


def test_a_mimic_sticks_to_you_then_bites_harder():
    s, m, text = _caster("mimic", [15, 4, 4], rng="close")
    ch = s.character
    assert ch.grappled_by and ch.grappled_by["sticky"] and "sticky" in text
    text = texts(combat.monster_turn(s, Dice(Scripted([15, 15, 8, 8, 4])), m))
    assert "Bite" in text and ch.hp == 300 - (4 + 3 + 4) - (8 + 8 + 3 + 4)


def test_an_ochre_jelly_splits_when_cut_and_the_new_one_gives_no_xp():
    s, m, _ = _caster("ochre jelly", [1], rng="close")
    text = texts(combat.damage_monster(s, Dice(), m, 8, "slashing"))
    jellies = [c for c in s.encounter.enemies() if c.kind == "ochre jelly"]
    assert "splits in two" in text and len(jellies) == 2 and m.hp == 26
    assert all(j.size == "medium" and j.hp == 26 for j in jellies) and jellies[1].xp == 0
    combat.damage_monster(s, Dice(), m, 8, "slashing")  # (its reaction is spent this round)
    assert len([c for c in s.encounter.enemies() if c.kind == "ochre jelly"]) == 2


def test_an_ochre_jelly_splits_when_bloodied():
    s, m, _ = _caster("ochre jelly", [1], rng="close")
    combat.damage_monster(s, Dice(), m, 30, "bludgeoning")
    assert len(s.encounter.enemies()) == 2 and m.hp == 11


def test_a_will_o_wisp_vanishes_then_feeds_on_a_dying_hero():
    s, m, text = _caster("will-o'-wisp", [15, 4, 4], rng="close")
    ch = s.character
    assert "turns invisible" in text and "invisible" not in m.conditions and not m.concentrating
    ch.hp = 0
    text = texts(combat._bonus_action(s, Dice(Scripted([1, 3, 3, 3])), m))
    assert "drinks the last of your life" in text and ch.death.dead


def test_escaping_a_mimic_has_disadvantage_and_a_rug_takes_your_breath():
    s, _, _ = _caster("mimic", [15, 4, 4], rng="close")
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)
    text = texts(combat.escape(s, Dice(Scripted([20, 1]))))
    assert "disadvantage" in text.lower() and s.character.grappled_by
    s, _, _ = _caster("animated rug of smothering", [15], rng="close")
    held = s.encounter.breath
    combat._hold_breath(s)
    assert s.encounter.breath == held - 1
    actions.release_grapple(s)
    s.encounter.drowned = 1
    combat._hold_breath(s)
    assert s.encounter.drowned == 0


def test_a_bugbear_stalker_grabs_you_then_hits_with_advantage():
    s, m, text = _caster("bugbear stalker", [1] + [15] * 12, rng="close")
    assert "Quick Grapple" in text and s.character.grappled_by and "(advantage)" in text
    assert "Quick Grapple" not in texts(combat._bonus_action(s, Dice(Scripted([1])), m))  # (already held)


def test_a_doppelganger_strikes_first_then_unsettles_you():
    s, m, text = _caster("doppelganger", [15, 15, 3, 3, 15, 15, 3, 3, 1], rng="close")
    assert text.count("(advantage") == 2 and "Unsettling Visage" in text and "frightened" in s.character.conditions
    assert not m.specials[0]["ready"]


def test_a_hobgoblin_captains_aura_gives_its_side_advantage():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "hobgoblin captain", "range": "close"}, {"kind": "goblin warrior",
                                                                                "range": "close"},
                               {"kind": "goblin warrior", "range": "far"}])
    cap = next(e for e in s.encounter.enemies() if e.kind == "hobgoblin captain")
    near, far = (next(e for e in s.encounter.enemies() if e.kind == "goblin warrior" and e.range == r)
                 for r in ("close", "far"))
    combat._authority(s.encounter)
    assert "authority" in cap.flags and "authority" in near.flags and "authority" not in far.flags
    ev, _ = combat._roll_monster_save(Dice(Scripted([2, 18])), near, "DEX", 15, False, 0, False)
    assert "18" in ev.text
    cap.conditions.append("stunned")
    combat._authority(s.encounter)
    assert "authority" not in near.flags


def test_a_werewolfs_curse_would_make_you_a_werewolf():
    s, _, _ = _caster("werewolf", [15, 3, 3, 1, 15, 3], rng="close")
    ch = s.character
    assert "cursed" in ch.conditions and ch.condition_timers["cursed"]["into"] == "werewolf"
    assert "werewolf with 10 HP" in actions._cursed_falls(s)[0].gm


def test_a_phase_spiders_bite_that_drops_you_leaves_you_stable_and_paralysed():
    s, m, _ = _caster("phase spider", [1] * 4, rng="close")
    ch = s.character
    ch.hp = 5
    combat._monster_attack(s, Dice(Scripted([19, 5, 4, 4])), m, m.attacks[0])
    assert ch.hp == 0 and ch.death.stable and {"poisoned", "paralyzed"} <= set(ch.conditions)
    actions.heal_player(s, 10)
    assert "paralyzed" in ch.conditions
    actions.set_condition(s, "poisoned", False)
    assert "paralyzed" not in ch.conditions


def test_a_will_o_wisp_feeds_on_a_hero_already_down_or_one_it_just_dropped():
    s, m, _ = _caster("will-o'-wisp", [1, 1, 1], rng="close")
    ch = s.character
    ch.hp = 0
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 3, 3, 3])), m))
    assert "drinks the last of your life" in text and ch.death.dead
    s, m, _ = _caster("will-o'-wisp", [1, 1, 1], rng="close")
    ch = s.character
    ch.hp = 5
    m.concentrating, m.conditions = "Vanish", ["invisible"]  # (already vanished: its bonus action is free)
    text = texts(combat.monster_turn(s, Dice(Scripted([15, 15, 8, 8, 1, 3, 3, 3])), m))
    assert "Shock" in text and "drinks the last of your life" in text and ch.death.dead


def test_a_will_o_wisp_that_loses_concentration_reappears():
    s, m, _ = _caster("will-o'-wisp", [1, 1, 1], rng="close")
    m.concentrating, m.conditions = "Vanish", ["invisible"]
    combat.end_monster_concentration(s, m)
    assert "invisible" not in m.conditions


def test_a_cubes_acid_burns_even_when_it_cant_act_and_you_get_out_on_your_feet():
    s, m, _ = _caster("gelatinous cube", [3, 3, 3, 1], rng="close")
    ch = s.character
    m.conditions.append("stunned")
    combat.monster_turn(s, Dice(Scripted([2, 2, 2] + [1] * 5)), m)
    assert ch.hp == 291 - 6
    combat.damage_monster(s, Dice(), m, 100, "fire")
    assert not s.encounter.swallowed_by and "prone" not in ch.conditions


def test_a_rug_smothers_a_dying_hero_and_leaves_an_earlier_blindness_alone():
    s, m, _ = _caster("animated rug of smothering", [15], rng="close")
    ch = s.character
    ch.hp = 0
    combat._smothering(s, Dice(Scripted([1, 1])))
    assert ch.death.failures >= 1
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "animated rug of smothering", "range": "close"}])
    m = enemy(s)
    s.character.hp = 300
    actions.set_condition(s, "blinded", True, rounds=3, hold=False)
    combat._monster_attack(s, Dice(Scripted([15])), m, m.attacks[0])
    actions.release_grapple(s)
    assert "blinded" in s.character.conditions


def test_no_quick_grapple_on_an_unseen_hero_and_a_werewolf_curse_takes_over_a_wererats():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "bugbear stalker", "range": "close"}])
    m = enemy(s)
    s.character.conditions.append("invisible")
    assert "Quick Grapple" not in texts(combat._bonus_action(s, Dice(Scripted([1])), m))
    s, m, _ = _caster("werewolf", [1] * 9, rng="close")
    ch = s.character
    ch.conditions.append("cursed")
    ch.condition_timers["cursed"] = {"into": "wererat"}
    combat.monster_turn(s, Dice(Scripted([15, 3, 3, 1, 15, 3])), m)
    assert ch.condition_timers["cursed"]["into"] == "werewolf"


def test_a_basilisks_gaze_restrains_you_then_turns_you_to_stone():
    s, _, text = _caster("basilisk", [1])
    ch = s.character
    assert "Petrifying Gaze" in text and "restrained" in ch.conditions
    actions.end_of_turn_conditions(s, Dice(Scripted([1])))
    assert "petrified" in ch.conditions and "restrained" not in ch.conditions


def test_a_bearded_devils_beard_stops_healing_and_its_glaive_leaves_a_bleeding_wound():
    s, _, _ = _caster("bearded devil", [15, 3, 15, 5, 1], rng="close")  # Beard hits, Glaive hits, CON save 1
    ch = s.character
    assert {"poisoned", "wounded"} <= set(ch.conditions)
    assert "can't regain HP" in texts(actions.heal_player(s, 10))
    hp = ch.hp
    combat._auras(s, Dice(Scripted([7])))
    assert ch.hp == hp - 7
    actions.set_condition(s, "poisoned", False)
    actions.heal_player(s, 5)
    assert "wounded" not in ch.conditions


def test_stanching_an_infernal_wound_with_medicine():
    s, _, _ = _caster("bearded devil", [1] * 9, rng="close")
    actions.set_condition(s, "wounded", True, rounds=10, hold=False)
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)
    combat.escape(s, Dice(Scripted([20])))
    assert "wounded" not in s.character.conditions


def test_a_mummys_rot_stops_healing_and_eats_max_hp_each_long_rest():
    s, _, _ = _caster("mummy", [15, 3, 3, 3, 3, 1, 1, 1], rng="close")  # one Fist hits, a miss, the glare: 1
    ch = s.character
    assert "rotting" in ch.conditions and "frightened" in ch.conditions
    assert "can't regain HP" in texts(actions.heal_player(s, 10))
    combat.end_combat(s, "fled", award_xp=False)
    hp, top = ch.hp, ch.hp_max
    actions.long_rest(s, Dice(Scripted([2, 2, 2])))
    assert ch.hp_max == top - 6 and ch.hp == min(hp, ch.hp_max)


def test_a_mummys_glare_shrugged_off_wont_work_again_and_its_fist_turns_you_to_dust():
    s, m, text = _caster("mummy", [1, 1, 20], rng="close")
    assert "Dreadful Glare" in text and "frightened" not in s.character.conditions
    assert "Dreadful Glare" not in texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m))
    s.character.hp = 3
    combat._monster_attack(s, Dice(Scripted([15, 3, 3, 3, 3])), m, m.attacks[0])
    assert s.character.death.dead


def test_the_gm_cant_turn_a_monsters_short_poison_into_a_long_one():
    s, _, _ = _caster("bearded devil", [15, 3, 1], rng="close")
    ch = s.character
    assert ch.condition_timers["poisoned"].get("its_turn")
    gm_tools._set_condition(s, Dice(), {"condition": "poisoned", "active": True, "save": "CON", "dc": 12})
    assert ch.condition_timers["poisoned"].get("its_turn") and "save" not in ch.condition_timers["poisoned"]


def test_hitting_a_black_pudding_burns_you_and_a_blade_splits_it():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "black pudding", "range": "close"}])
    m = enemy(s)
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)
    hp = s.character.hp
    text = texts(combat.player_attack(s, Dice(Scripted([19, 5, 3, 3])), m.id, "scimitar"))
    assert "acid burns you back" in text and s.character.hp == hp - 5 and "splits in two" in text


def test_an_elephant_knocks_you_down_then_tramples_you():
    s, _, text = _caster("elephant", [15, 4, 4, 15, 15, 4, 4, 5, 5, 1])  # (the second Gore: prone, Advantage)
    assert "prone" in s.character.conditions and "Trample" in text
    assert s.character.hp == 300 - 14 - 14 - 16


def test_a_ghosts_horrific_visage_until_you_shrug_it_off():
    s, m, text = _caster("ghost", [3, 3, 1])
    ch = s.character
    assert "Horrific Visage" in text and "frightened" in ch.conditions and ch.hp == 291
    actions.set_condition(s, "frightened", False)
    combat.monster_turn(s, Dice(Scripted([3, 3, 20] + [1] * 6)), m)
    assert "Horrific Visage shrugged" in m.used
    assert "Horrific Visage" not in texts(combat.monster_turn(s, Dice(Scripted([1] * 6)), m))


def test_a_succubus_charms_you_then_drains_you_with_a_kiss():
    s, m, text = _caster("succubus", [1, 1], rng="close")
    ch = s.character
    assert "Charm" in text and "charmed" in ch.conditions and m.concentrating == "Charm"
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 4, 4, 4, 1, 1])), m))
    assert "Draining Kiss" in text and "Charm" not in text.replace("charm", "")
    assert ch.hp == 288 and ch.hp_max == 288


def test_a_dominated_hero_gets_a_save_each_time_they_are_hurt():
    s, _, _ = _caster("succubus", [1, 1], rng="close")
    actions.damage_player(s, Dice(Scripted([20])), 5, "slashing")
    assert "charmed" not in s.character.conditions


def test_a_weretigers_curse_would_make_you_a_weretiger():
    s, _, _ = _caster("weretiger", [15, 3, 3, 1, 15, 3], rng="close")
    assert s.character.condition_timers["cursed"]["into"] == "weretiger"


def test_a_basilisk_bites_and_gazes_in_one_turn_but_not_at_stone():
    s, m, text = _caster("basilisk", [1, 15, 3, 3, 3, 3], rng="close")  # the gaze's CON save: 1, then a Bite
    assert "Petrifying Gaze" in text and "Bite" in text and "restrained" in s.character.conditions
    s.character.conditions = ["petrified"]
    m.specials[0]["ready"] = True
    assert "Petrifying Gaze" not in texts(combat._bonus_action(s, Dice(Scripted([1])), m))


def test_a_mummys_glare_keeps_you_frightened_turn_after_turn():
    s, m, _ = _caster("mummy", [1, 1, 1], rng="close")
    ch = s.character
    assert "frightened" in ch.conditions
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m))
    assert "Dreadful Glare" in text and "frightened" in ch.conditions


def test_a_bearded_devils_beard_that_drops_you_still_stops_healing():
    s, m, _ = _caster("bearded devil", [1] * 4, rng="close")
    ch = s.character
    ch.hp = 2
    combat._monster_attack(s, Dice(Scripted([15, 5])), m, m.attacks[0])
    assert ch.hp == 0 and "can't regain HP" in texts(actions.heal_player(s, 10))


def test_a_mummys_rot_keeps_a_stable_hero_from_coming_round():
    s, _, _ = _caster("mummy", [15, 3, 3, 3, 3, 1, 1, 1], rng="close")
    ch = s.character
    combat.end_combat(s, "fled", award_xp=False)
    ch.hp, ch.death.stable = 0, True
    assert "can't come round" in " ".join(e.gm for e in actions.come_round(s, Dice()))
    assert ch.hp == 0


def test_dominate_person_in_a_fight_gives_advantage_and_elves_keep_fey_ancestry():
    s, _, text = _caster("succubus", [1, 20], rng="close")  # the Charm save: 1 and 20, with Advantage
    assert "Charm" in text and "(advantage)" in text and "charmed" not in s.character.conditions
    s, _, _ = _caster("succubus", [1, 1], rng="close")
    events = actions.damage_player(s, Dice(Scripted([1, 20])), 5, "slashing")  # the repeat: Advantage too
    assert "charmed" not in s.character.conditions and "advantage" in texts(events)


def test_a_succubus_wont_charm_someone_it_cant_see():
    s, m, _ = _caster("succubus", [1, 1], rng="far")
    actions.set_condition(s, "charmed", False)
    m.concentrating = ""
    s.character.conditions.append("invisible")
    assert "Charm" not in texts(combat.monster_turn(s, Dice(Scripted([1] * 8)), m))


def test_evasion_against_an_elephants_trample():
    s, m, _ = _caster("elephant", [1, 1])
    ch = s.character
    ch.cls, ch.level, ch.conditions = "rogue", 7, ["prone"]
    hp = ch.hp
    combat._bonus_action(s, Dice(Scripted([5, 5, 20])), m, late=True)
    assert ch.hp == hp


def test_a_slashing_blade_isnt_eaten_by_a_black_pudding_and_it_splits_into_puddings():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "black pudding", "range": "close"}])
    m = enemy(s)
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)
    text = texts(combat.player_attack(s, Dice(Scripted([19, 5, 3, 3])), m.id, "scimitar"))
    assert "eats into your" not in text and "puddings now" in text


def test_an_air_elementals_whirlwind_flings_you_down_and_away():
    s, m, text = _caster("air elemental", [5, 5, 5, 5, 1], rng="close")
    assert "Whirlwind" in text and "prone" in s.character.conditions and s.character.hp == 278
    assert m.range == "far"


def test_an_earth_elementals_rock_knocks_you_down():
    s, _, text = _caster("earth elemental", [15, 3] + [1] * 6)
    assert "Rock Launch" in text and "prone" in s.character.conditions


def test_a_fire_elemental_sets_you_alight_and_its_aura_burns():
    s, _, text = _caster("fire elemental", [15, 3, 3, 1, 4], rng="close")
    assert "catch fire" in text and "Fire Aura" in text and "burning" in s.character.conditions
    assert s.character.hp == 300 - 9 - 4


def test_a_salamander_spears_then_crushes_you_in_its_burning_coils():
    s, _, text = _caster("salamander", [3, 3, 3, 3, 1, 15, 15, 3, 3, 3, 3, 3, 3], rng="close")  # (Constrict first)
    ch = s.character
    assert "Constrict" in text and "grappled" in ch.conditions and "restrained" in ch.conditions
    assert ch.hp == 300 - 16 - 16 - 6


def test_a_gladiator_bashes_you_down_and_parries_by_three():
    s, m, text = _caster("gladiator", [1, 1, 1] + [1] * 4, rng="close")  # (the Bash first, then two Spears)
    assert "Shield Bash" in text and "prone" in s.character.conditions and s.character.hp == 294
    hit, ac, _ = combat._parry(m, type("R", (), {"total": 18})(), 16, True, False)
    assert not hit and ac == 19


def test_a_half_dragon_breathes_fire():
    s, _, text = _caster("half-dragon", [3] * 8 + [1])
    assert "Dragon's Breath" in text and s.character.hp == 276


def test_a_troll_loses_a_limb_that_fights_on_and_grows_it_back():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "troll", "range": "close"}])
    m = enemy(s)
    combat.damage_monster(s, d, m, {"slashing": 50})
    text = texts(combat._loathsome(s))
    limb = next(c for c in s.encounter.combatants if c.kind == "troll limb")
    assert "hacked off" in text and limb.xp == 0
    assert s.encounter.combatants.index(limb) == s.encounter.combatants.index(m) + 1
    assert m.save_bonus("STR") == 4 - 2
    combat.damage_monster(s, d, m, {"bludgeoning": 30})
    assert not combat._loathsome(s)  # (no slashing this turn: no limb)
    assert "grows its lost limbs back" in texts(combat.monster_turn(s, Dice(Scripted([1] * 8)), m))
    assert "limbless" not in m.flags


def test_a_wraith_drains_your_max_hp_and_a_xorn_bites_then_claws_thrice():
    s, _, _ = _caster("wraith", [15, 3, 3, 3, 3], rng="close")
    assert s.character.hp_max == 300 - 15
    _, _, text = _caster("xorn", [15, 3, 3, 3, 3, 15, 3, 15, 3, 15, 3], rng="close")
    assert text.count("Claw") == 3 and text.count("Bite") == 1


def test_a_barbed_devil_claws_and_tails_up_close_and_its_hide_hurts_the_one_it_holds():
    s, m, text = _caster("barbed devil", [15, 3, 3, 15, 5, 5], rng="close")
    assert "Claws" in text and "Tail" in text and s.character.grappled_by["id"] == m.id
    assert "barbs dig into you" in texts(combat.monster_turn(s, Dice(Scripted([4] + [1] * 6)), m))
    _, _, text = _caster("barbed devil", [15, 3, 3, 3, 3, 3, 15, 3, 3, 3, 3, 3])
    assert text.count("Hurl Flame") == 2


def test_a_bulettes_deadly_leap_knocks_you_flat():
    s, _, text = _caster("bulette", [3, 3, 3, 1], rng="close")
    assert "Deadly Leap" in text and "prone" in s.character.conditions and s.character.hp == 291


def test_fire_makes_a_flesh_golem_flinch_and_lightning_heals_it():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "flesh golem", "range": "close"}])
    m = enemy(s)
    combat.damage_monster(s, d, m, {"fire": 5})
    assert "averse" in m.flags
    assert "(disadvantage)" in texts(combat.monster_turn(s, Dice(Scripted([15] * 12)), m))
    combat._its_turn_over(s.encounter, m)  # (the end of its next turn: it's over the fright)
    assert "averse" not in m.flags
    hp = m.hp
    combat.damage_monster(s, d, m, {"slashing": 20})
    combat.damage_monster(s, d, m, {"lightning": 8})
    assert m.hp == hp - 20 + 8


def test_a_gorgon_turns_you_to_stone_and_tramples_the_fallen():
    s, _, text = _caster("gorgon", [1])
    assert "Petrifying Breath" in text and "restrained" in s.character.conditions
    s, d = game(20, 1)
    s.character.hp = s.character.hp_max = 300
    combat.start_combat(s, d, [{"kind": "gorgon", "range": "far"}])
    m = enemy(s)
    m.specials[0]["ready"] = False
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 15, 3, 3, 5, 5, 1])), m))
    assert "prone" in s.character.conditions and "Trample" in text and s.character.hp == 300 - 11 - 15


def test_an_otyughs_bite_sickens_you_and_its_slam_stuns_the_one_it_holds():
    s, m, _ = _caster("otyugh", [15, 3, 3, 15, 3, 3, 15, 3, 3], rng="close")
    ch = s.character
    assert ch.sickness and "poisoned" in ch.conditions and ch.grappled_by["id"] == m.id
    text = texts(combat.monster_turn(s, Dice(Scripted([3, 3, 3, 1])), m))
    assert "Tentacle Slam" in text and "stunned" in ch.conditions
    combat.end_combat(s, "fled", award_xp=False)
    ch.hp, ch.conditions, s.last_long_rest = 100, ["poisoned"], None
    top = ch.hp_max
    actions.long_rest(s, Dice(Scripted([1, 4])))
    assert ch.hp_max == top - 4 and ch.sickness


def test_a_shambling_mound_engulfs_you_blind_and_shocks_you_each_turn():
    s, _, text = _caster("shambling mound", [1] + [1] * 6, rng="close")
    ch = s.character
    assert "Engulf" in text and {"grappled", "restrained", "blinded"} <= set(ch.conditions)
    hp = ch.hp
    assert "crackles through you" in texts(combat._shock(s, Dice(Scripted([3, 3, 3]))))
    assert ch.hp == hp - 9
    actions.release_grapple(s)
    assert not {"grappled", "restrained", "blinded"} & set(ch.conditions)


def test_a_vampire_spawn_bites_the_one_it_holds_and_drinks_the_necrotic_part():
    s, _, text = _caster("vampire spawn", [15, 2, 2, 1, 2, 2, 2, 2, 1], rng="close")
    ch = s.character
    assert "Bite" in text and ch.hp_max == 300 - 6
    assert ch.hp == 300 - 7 - 5 - 6


def test_a_werebears_bite_would_make_you_a_werebear():
    s, _, _ = _caster("werebear", [15, 3, 3, 1, 15, 3, 3], rng="close")
    assert s.character.condition_timers["cursed"]["into"] == "werebear"


def test_a_stunned_fire_elementals_aura_still_burns():
    s, m, _ = _caster("fire elemental", [1, 1, 1], rng="close")
    m.conditions.append("stunned")
    assert "Fire Aura" in texts(combat._tick(m, s, Dice(Scripted([4]))))


def test_a_gladiator_wont_bash_someone_it_cant_see_but_will_bash_a_big_hero(monkeypatch):
    s, d = game(20, 1)
    s.character.conditions.append("invisible")
    combat.start_combat(s, d, [{"kind": "gladiator", "range": "close"}])
    assert "Shield Bash" not in texts(combat.monster_turn(s, Dice(Scripted([1] * 8)), enemy(s)))
    s, d = game(20, 1)
    monkeypatch.setattr(type(s.character), "size", property(lambda _: "large"))  # (a druid as a brown bear)
    combat.start_combat(s, d, [{"kind": "gladiator", "range": "close"}])
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 8)), enemy(s)))
    assert "Shield Bash" in text and "prone" not in s.character.conditions


def test_healing_word_regrows_a_trolls_limbs():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "troll", "range": "close"}])
    m = enemy(s)
    m.hp, m.flags["limbless"] = 20, ["limbs", 1]
    combat._monster_heal(s, Dice(Scripted([4])), m, {"name": "Healing Word", "heal": "1d4"}, m)
    assert "limbless" not in m.flags


def test_curing_an_otyughs_sickness_gives_back_its_max_hp_and_other_drains_return_at_a_rest():
    s, _, _ = _caster("otyugh", [15, 3, 3] + [1] * 6, rng="close")
    ch = s.character
    combat.end_combat(s, "fled", award_xp=False)
    actions.drain_max_hp(s, 5, "a wraith")
    top, s.last_long_rest = ch.hp_max, None
    actions.long_rest(s, Dice(Scripted([1, 4])))  # (the save fails: 4 more off)
    assert ch.hp_max == top + 5 - 4 and ch.sickness
    text = texts(actions.cure_poison(s))
    assert "back up 4" in text and ch.hp_max == top + 5 and not ch.sickness and "poisoned" not in ch.conditions


def test_a_barbed_devil_claws_a_companion_first_too():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "barbed devil", "range": "close"}])
    m = enemy(s)
    friend = combat.make_monster("guard", "Mara", "ally-1")
    friend.ally, friend.range, friend.hp = True, "close", 100
    s.encounter.combatants.append(friend)
    s.character.hp, s.character.death.stable = 0, True  # (out cold: it turns on the companion)
    text = texts(combat.monster_turn(s, Dice(Scripted([15] * 12)), m))
    assert "Claws" in text and "Tail" in text and "Mara" in text


def test_a_chimera_breathes_fire_in_place_of_its_claw():
    _, _, text = _caster("chimera", [4] * 7 + [1] + [15, 6] + [15, 15, 3, 3, 3, 3], rng="close")
    assert "Fire Breath" in text and "Ram" in text and "Bite" in text and "Claw" not in text


def test_a_drider_webs_you_then_shoots_thrice():
    s, _, text = _caster("drider", [1] + [15, 15, 3, 3, 3] * 3)
    assert "restrained" in s.character.conditions and text.count("Poison Burst") == 3


def test_an_invisible_stalker_stays_unseen_and_its_vortex_steals_your_voice():
    s, m, text = _caster("invisible stalker", [1, 1, 1] + [15, 3, 3] * 2, rng="close")
    ch = s.character
    assert "Vortex" in text and ch.grappled_by["id"] == m.id and "invisible" in m.conditions
    assert "batters you" in texts(combat._vortex(s, Dice(Scripted([3, 3])), m))
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)
    ch.spells.append("fire bolt")
    assert "vortex" in texts(combat.cast_spell(s, Dice(), "fire bolt", [m.id]))


def test_a_mammoth_gores_you_down_and_tramples_you():
    s, _, text = _caster("mammoth", [15, 4, 4, 15, 15, 4, 4, 5, 5, 5, 5, 1])
    assert "prone" in s.character.conditions and "Trample" in text


def test_a_medusa_out_of_reach_fires_three_poison_rays():
    _, _, text = _caster("medusa", [20] + [15, 3, 3] * 3)
    assert text.count("Poison Ray") == 3


def test_a_pirate_captains_rapier_sets_up_the_next_thrust_and_it_ripostes():
    s, m, text = _caster("pirate captain", [20, 15, 3, 3] + [10, 10, 3, 3] * 2, rng="close")
    assert "Captain's Charm" in text and "its last thrust opened you up" in text
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "pirate captain", "range": "close"}])
    m = enemy(s)
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)
    text = texts(combat.player_attack(s, Dice(Scripted([12, 15, 3, 3])), m.id, "scimitar"))
    assert "ripostes" in text and "Rapier" in text


def test_a_vrocks_spores_fester_and_its_screech_stuns():
    s, m, text = _caster("vrock", [1], rng="close")
    ch = s.character
    assert "Spores" in text and "poisoned" in ch.conditions
    assert "fester" in texts(combat._fester(s, Dice(Scripted([4]))))
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 3, 3, 3, 1])), m))
    assert "Stunning Screech" in text and "stunned" in ch.conditions


def test_a_young_brass_dragons_sleep_breath_takes_two_of_its_attacks():
    s, d = game(20, 1)
    s.character.hp = s.character.hp_max = 300
    combat.start_combat(s, d, [{"kind": "young brass dragon", "range": "close"}])
    m = enemy(s)
    m.specials[0]["ready"] = False
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1] + [15, 3, 3] * 3)), m))
    assert "Sleep Breath" in text and text.count("Rend") == 1 and "incapacitated" in s.character.conditions


def test_a_giant_ape_tosses_a_boulder_from_afar_but_punches_up_close():
    s, _, text = _caster("giant ape", [3] * 7 + [1])
    assert "Boulder Toss" in text and "prone" in s.character.conditions and s.character.hp == 279
    _, _, text = _caster("giant ape", [15, 3, 3, 3] * 2, rng="close")
    assert "Boulder Toss" not in text and text.count("Fist") == 2


def test_a_shield_guardian_hits_with_force_and_regenerates():
    s, m, _ = _caster("shield guardian", [15, 3, 3, 3, 3] * 2, rng="close")
    assert s.character.hp == 300 - 2 * 16
    m.hp = 100
    assert "regenerates 10" in texts(combat.monster_turn(s, Dice(Scripted([1] * 4)), m))


def test_a_stone_giant_bats_an_arrow_aside_and_hurls_it_back():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "stone giant", "range": "far"}])
    m = enemy(s)
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)
    hp = s.character.hp
    text = texts(combat.player_attack(s, Dice(Scripted([18, 3, 10, 5, 1, 4])), m.id, "longbow"))
    assert "bats the shot aside" in text and m.hp == m.hp_max and s.character.hp == hp - 7
    assert not m.specials[0]["ready"] and m.reaction_used


def test_a_young_copper_dragons_slowing_breath():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "young copper dragon", "range": "close"}])
    m = enemy(s)
    m.specials[0]["ready"] = False
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1] + [1] * 6)), m))
    assert "Slowing Breath" in text and "slowed" in s.character.conditions and text.count("Rend") == 2


def test_a_riposte_hit_sets_up_nothing_for_the_pirates_own_turn():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "pirate captain", "range": "close"}])
    m = enemy(s)
    m.flags["poised"] = ["poised", 0]  # (its Riposte Rapier hit on the hero's turn)
    text = texts(combat.monster_turn(s, Dice(Scripted([20] + [10] * 12)), m))
    assert text.split("Rapier")[1].split("HIT")[0].count("advantage") == 0


def test_no_shield_or_smite_spells_inside_a_vortex():
    s, m, _ = _caster("invisible stalker", [1, 1, 1] + [1] * 6, rng="close")
    ch = s.character
    assert combat._voiceless(ch)
    ch.spells.append("shield")
    assert not combat._shield_spell(s, m, m.attacks[0], type("R", (), {"natural": 15, "total": 15})())


def test_a_stone_giant_doesnt_try_its_reaction_as_its_action():
    _, _, text = _caster("stone giant", [15, 3, 3, 15, 3, 3])
    assert text.count("Boulder") == 2 and "Deflect" not in text


def test_a_monster_that_cant_act_still_rolls_to_recharge():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "young copper dragon", "range": "close"}])
    m = enemy(s)
    m.specials[0]["ready"] = False
    m.conditions.append("stunned")
    text = texts(combat.monster_turn(s, Dice(Scripted([5])), m))
    assert "can't act" in text and m.specials[0]["ready"]


def test_a_slowed_hero_has_to_dash_to_close_in():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "stone giant", "range": "far"}])
    m = enemy(s)
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)
    s.character.conditions.append("slowed")
    assert "Dash first" in texts(combat.move_player(s, d, "close", m.name)) and m.range == "far"
    assert any("/dash first" in c for _, cmds in combat.turn_options(s) for c in cmds)
    combat.take_action(s, d, "dash")
    assert "You close in" in texts(combat.move_player(s, d, "close", m.name)) and m.range == "close"


def _hero_turn(s):
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    combat._begin_player_turn(s)


def test_an_assassin_stabs_three_times_with_poison_or_shoots_from_afar():
    s, _, text = _caster("assassin", [15, 3, 3, 3, 3, 3, 3] * 3, rng="close")
    assert text.count("Shortsword") == 3 and s.character.hp == 300 - 3 * 22
    assert "poisoned" in s.character.conditions and s.character.condition_timers["poisoned"].get("its_turn")
    s, _, text = _caster("assassin", [15, 3] + [3] * 6 + [15, 3] + [3] * 6 + [15, 3] + [3] * 6)
    assert text.count("Light Crossbow") == 3 and s.character.hp == 300 - 3 * 25


def test_an_assassins_evasion():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "assassin"}])
    m = enemy(s)
    assert (combat._saved_damage(m, "DEX", True, 30), combat._saved_damage(m, "DEX", False, 30)) == (0, 15)
    assert combat._saved_damage(m, "CON", False, 30) == 30
    m.conditions.append("stunned")
    assert combat._saved_damage(m, "DEX", True, 30) == 15


def test_a_chain_devil_binds_you_with_chains_and_a_fiery_one():
    s, m, text = _caster("chain devil", [15, 3, 3, 15, 15, 3, 3, 2, 2, 20, 20], rng="close")
    assert text.count("Chain ·") == 2 and s.character.hp == 280 and "restrained" in s.character.conditions
    assert s.character.grappled_by["dc"] == 14 and "Conjure Infernal Chain" in text  # (held, it still burns)
    s, m, text = _caster("chain devil", [1, 1, 2, 2, 1], rng="close")
    assert "Conjure Infernal Chain" in text and s.character.hp == 292 and "restrained" in s.character.conditions
    assert "its_turn_end" in s.character.condition_timers["restrained"]
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "chain devil", "range": "far"}])
    m = enemy(s)
    sp = next(x for x in m.specials if x.get("pull"))
    text = texts(combat._use_swap(s, Dice(Scripted([2, 2, 1])), m, sp))
    assert "drags you right up" in text and m.range == "close"


def test_a_chain_devils_unnerving_gaze_is_its_reaction():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "chain devil", "range": "far"}])
    m = enemy(s)
    _hero_turn(s)
    m.used, m.reaction_used = [], False  # (as the fight began, it may already have glared)
    s.character.conditions = []
    text = texts(combat._auras(s, Dice(Scripted([1]))))
    assert "Unnerving Gaze" in text and "frightened" in s.character.conditions and m.reaction_used
    m.reaction_used = False
    s.character.conditions.append("invisible")
    combat._begin_player_turn(s)
    assert "Unnerving Gaze" not in texts(combat._auras(s, Dice(Scripted([1]))))


def test_a_cloaker_wraps_round_you_and_shares_the_damage():
    s, m, text = _caster("cloaker", [15, 3, 3, 3] + [15, 15, 5] * 2, rng="close")
    assert "Phantasms" in text and m.flags["images"][1] == 3
    assert "wraps itself round you" in text and "blinded" in s.character.conditions and "attached" in m.flags
    assert s.character.hp == 300 - 12 - 8 - 8 and text.count("Tail") == 2
    hp = s.character.hp
    combat.damage_monster(s, Dice(Scripted([])), m, 20, "slashing")
    assert m.hp == m.hp_max - 10 and s.character.hp == hp - 10
    _hero_turn(s)
    text = texts(combat.escape(s, Dice(Scripted([20]))))
    assert "attached" not in m.flags and "blinded" not in s.character.conditions


def test_a_cloakers_mirror_images_take_the_hits():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "cloaker", "range": "far"}])
    m = enemy(s)
    m.flags["images"] = ["images", 3]
    _hero_turn(s)
    text = texts(combat.player_attack(s, Dice(Scripted([18, 1, 1, 4])), m.id, "longbow"))
    assert "illusory copy" in text and m.hp == m.hp_max and m.flags["images"][1] == 2
    s.encounter.action_used, s.encounter.attacks_left = False, 0
    text = texts(combat.player_attack(s, Dice(Scripted([18, 1, 2, 5, 5])), m.id, "longbow"))
    assert "the real Cloaker" in text and m.hp < m.hp_max


def test_a_cloakers_moan_frightens_until_shrugged_off():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "cloaker", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.used.append("Phantasms")
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1, 1])), m))
    assert "Moan" in text and "frightened" in s.character.conditions
    s.character.conditions.remove("frightened")
    s.character.condition_timers.pop("frightened", None)
    combat.monster_turn(s, Dice(Scripted([20, 1, 1, 1])), m)
    assert "Moan shrugged" in m.used
    assert "Moan" not in texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m))


def test_a_frost_giants_war_cry_and_chilling_arrows():
    s, m, text = _caster("frost giant", [5, 5] + [15, 15, 3, 3, 3, 3] * 2, rng="close")
    assert "War Cry" in text and m.temp_hp == 15 and "war cry" in text and s.character.hp == 300 - 36
    s, m, text = _caster("frost giant", [5, 5] + [15, 15, 3, 3, 3, 3] * 2)
    assert text.count("Great Bow") == 2 and s.character.hp == 300 - 36 and "chilled" in s.character.conditions
    assert combat.hero_slowed(s.character) == "chilled"
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "frost giant", "range": "close"}])
    m = enemy(s)
    m.flags["roused"], m.specials[0]["ready"] = [m.id, 0], False
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 5)), m))
    assert "roused" not in m.flags and "war cry" not in text  # (its Advantage ends at the start of its next turn)


def test_a_hezrous_stench_poisons_you_every_turn_it_can():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "hezrou", "range": "close"}])
    _hero_turn(s)
    assert "Stench" in texts(combat._auras(s, Dice(Scripted([1])))) and "poisoned" in s.character.conditions
    combat._begin_player_turn(s)
    combat._auras(s, Dice(Scripted([20])))
    assert "poisoned" not in s.character.conditions
    combat._begin_player_turn(s)
    assert "Stench" in texts(combat._auras(s, Dice(Scripted([1]))))  # (no immunity for a success)
    s, _, text = _caster("hezrou", [15, 3, 3, 3] * 3, rng="close")
    assert text.count("Rend") == 3 and s.character.hp == 300 - 3 * 13


def test_a_hydra_loses_heads_and_grows_two_back_unless_burned():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "hydra", "range": "close"}])
    m = enemy(s)
    m.hp = 150
    text = texts(combat.damage_monster(s, d, m, 15) + combat.damage_monster(s, d, m, 15))
    assert "heads dies" in text and m.multiattack == 4
    combat.damage_monster(s, d, m, 30)
    assert m.multiattack == 4  # (once a turn)
    combat._loathsome(s)
    assert "grows 2 new heads" in texts(combat._regrow_heads(m)) and m.multiattack == 6 and m.hp == 110
    combat.damage_monster(s, d, m, {"fire": 30})
    combat._loathsome(s)
    assert "don't grow back" in texts(combat._regrow_heads(m)) and m.multiattack == 5
    s.character.hp = s.character.hp_max = 300
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 5)), m))
    assert text.count("Bite") == 5
    m.multiattack = 1
    combat.damage_monster(s, d, m, 30)
    assert m.status == "dead"


def test_a_hydras_reactive_heads_make_more_opportunity_attacks():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "hydra", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.reaction_used = True
    assert "opportunity attack" in texts(combat._opportunity_attack(s, Dice(Scripted([1])), m))
    m.multiattack, m.flags = 1, {}
    assert not combat._opportunity_attack(s, Dice(Scripted([1])), m)


def test_a_chain_devils_grab_keeps_you_restrained_after_the_fiery_chain_ends():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "chain devil", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    actions.set_condition(s, "restrained", True, hold=False)
    s.character.condition_timers["restrained"] = {"its_turn_end": s.encounter.round, "by": m.id}
    combat.monster_turn(s, Dice(Scripted([15, 15, 3, 3, 1, 1, 2, 2, 20, 20])), m)
    assert s.character.grappled_by and "restrained" in s.character.conditions
    s.character.conditions.append("invisible")
    assert "Infernal Chain" not in texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m))


def test_a_frost_giants_war_cry_ends_when_it_dies():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "frost giant"}, {"kind": "hezrou"}])
    giant = next(e for e in s.encounter.enemies() if e.kind == "frost giant")
    friend = next(e for e in s.encounter.enemies() if e.kind == "hezrou")
    friend.flags["roused"] = [giant.id, 0]
    combat.damage_monster(s, d, giant, 999)
    assert "roused" not in friend.flags


def test_mirror_images_dont_fool_a_blinded_companion():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "cloaker"}])
    m = enemy(s)
    m.flags["images"] = ["images", 3]
    pal = combat.make_monster("hezrou", "Pal", "pal")
    pal.conditions.append("blinded")
    assert combat._mirror_image(s, Dice(Scripted([6, 6, 6])), m, pal) == (True, [])
    assert not combat._mirror_image(s, Dice(Scripted([6, 6, 6])), m)[0]


def test_slowed_and_chilled_is_too_slow_to_reach_even_with_a_dash():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "stone giant", "range": "far"}])
    m = enemy(s)
    _hero_turn(s)
    s.character.conditions += ["slowed", "chilled"]
    combat.take_action(s, d, "dash")
    assert "can't get there this turn" in texts(combat.move_player(s, d, "close", m.name)) and m.range == "far"


def test_a_young_blue_dragon_breathes_a_long_line_of_lightning():
    s, _, text = _caster("young blue dragon", [5] * 10 + [1])
    assert "Lightning Breath" in text and s.character.hp == 250


def test_a_bone_devils_sting_poisons_so_you_cant_heal():
    s, _, text = _caster("bone devil", [15, 3, 3, 15, 3, 3, 15, 3, 3, 3, 3, 3, 3], rng="close")
    assert text.index("Claw") < text.index("Infernal Sting") and s.character.hp == 300 - 42
    timer = s.character.condition_timers["poisoned"]
    assert timer.get("no_heal") and timer.get("its_turn")


def test_a_clay_golem_drinks_acid_hastens_and_its_slams_take_max_hp():
    s, m, text = _caster("clay golem", [15, 5, 6] * 3, rng="close")
    assert "Hasten" in text and text.count("Slam ·") == 3
    assert s.character.hp == 300 - 48 and s.character.hp_max == 300 - 18
    m.hp = 100
    combat.damage_monster(s, Dice(Scripted([])), m, {"acid": 10})
    assert m.hp == 110


def test_a_cloud_giant_incapacitates_from_afar_and_steps_away_when_hurt():
    s, _, text = _caster("cloud giant", [15, 3, 3, 3] * 2)
    assert text.count("Thundercloud") == 2 and s.character.hp == 300 - 34
    assert "incapacitated" in s.character.conditions
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "cloud giant", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    assert "Misty Step" not in texts(combat.monster_turn(s, Dice(Scripted([1, 1])), m))
    m.hp = 90
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1])), m))
    assert "Misty Step" in text and m.range == "far" and "Thundercloud" in text


def test_a_fire_giants_hammer_knocks_you_back_and_off_balance():
    s, _, text = _caster("fire giant", [15, 3, 3, 3, 3] * 2)
    assert text.count("Hammer Throw") == 2 and s.character.hp == 300 - 38 and s.encounter.off_balance


def test_a_glabrezu_pummels_the_one_it_holds_or_stuns_with_a_word():
    s, m, text = _caster("glabrezu", [15, 3, 3, 15, 3, 3, 3, 3, 3, 1], rng="close")
    assert s.character.grappled_by and "Pummel" in text and "Power Word" not in text
    assert s.character.hp == 300 - 36
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "glabrezu", "range": "close"}])
    m = enemy(s)
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1])), m))
    assert "Power Word Stun" in text and "stunned" in s.character.conditions and "Power Word Stun" in m.used
    assert s.character.condition_timers["stunned"].get("save") == "CON"


def test_a_young_silver_dragons_paralyzing_breath_takes_one_attack():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "young silver dragon", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.specials[0]["ready"] = False
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1] + [15, 3, 3] * 2)), m))
    assert "Paralyzing Breath" in text and text.count("Rend") == 2 and "incapacitated" in s.character.conditions


def test_a_treant_slams_up_close_and_hurls_bark_only_when_it_cant_get_there():
    s, _, text = _caster("treant", [15, 3, 3, 3] * 2, rng="close")
    assert text.count("Slam") == 2 and "Hail of Bark" not in text
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "treant", "range": "far"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.conditions.append("restrained")
    text = texts(combat.monster_turn(s, Dice(Scripted([15, 15, 3, 3, 3, 3])), m))
    assert text.count("Hail of Bark") == 1 and "Slam" not in text and s.character.hp == 282


def test_a_glabrezus_power_word_stun_is_once_a_day_and_not_on_a_tough_hero():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "glabrezu", "range": "close"}])
    m = enemy(s)
    combat.monster_turn(s, Dice(Scripted([1, 1])), m)
    actions.set_condition(s, "stunned", False)
    assert "Power Word Stun" not in texts(combat.monster_turn(s, Dice(Scripted([1, 1])), m))
    s, m, text = _caster("glabrezu", [1, 1], rng="close")
    assert "Power Word Stun" not in text and not m.used


def test_a_young_red_dragon_breathes_fire_then_rends_three_times():
    s, m, text = _caster("young red dragon", [6] * 16 + [1])
    assert "Fire Breath" in text and s.character.hp == 300 - 96
    s, m, text = _caster("young red dragon", [1] + [15, 3, 3, 3] * 3, rng="close")
    m.specials[0]["ready"] = False
    text = texts(combat.monster_turn(s, Dice(Scripted([1] + [15, 3, 3, 3] * 3)), m))
    assert text.count("Rend") == 3


def test_a_young_gold_dragons_weakening_breath_takes_a_d6_off_your_damage():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "young gold dragon", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.specials[0]["ready"] = False
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1] + [15, 3, 3] * 2)), m))
    assert "Weakening Breath" in text and text.count("Rend") == 2 and s.character.hp == 300 - 24
    assert "weakened" in s.character.conditions and s.character.condition_timers["weakened"]["weak"] == "1d6"
    assert combat._hurt(s, "1d8+3") == "1d8+3-1d6"
    assert "Weakening Breath" not in texts(combat.monster_turn(s, Dice(Scripted([1] + [15, 3, 3] * 3)), m))


def test_a_stone_golem_casts_slow_on_you_then_force_bolts_from_afar():
    s, d = game(20, 1)
    ac = s.character.ac
    combat.start_combat(s, d, [{"kind": "stone golem", "range": "far"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    text = texts(combat.monster_turn(s, Dice(Scripted([1] + [15, 3, 3, 3, 3] * 2)), m))
    assert "casts Slow" in text and text.count("Force Bolt") == 2 and s.character.hp == 300 - 24
    ch = s.character
    assert "sluggish" in ch.conditions and ch.ac == ac - 2 and combat.hero_speed(ch) == ch.speed // 2
    timer = ch.condition_timers["sluggish"]
    assert timer.get("concentration") and timer.get("save") == "WIS" and m.concentrating == "Slow"
    ev, _ = actions.saving_throw(s, Dice(Scripted([10])), "DEX", 10)
    assert "Slow" in texts(ev)
    _hero_turn(s)
    assert s.encounter.reaction_used
    actions.spend(s, "attack")
    assert s.encounter.attacks_left == 0


def test_an_aboleth_grabs_dominates_then_feeds_on_your_memories():
    s, m, text = _caster("aboleth", [15, 3, 3, 15, 3, 3, 1], rng="close")
    ch = s.character
    assert text.count("Tentacle") == 2 and ch.hp == 300 - 22 and ch.grappled_by
    assert "Dominate Mind" in text and "charmed" in ch.conditions and "Consume Memories" not in text
    # (each hit lets a charmed hero save again: these fail)
    text = texts(combat.monster_turn(s, Dice(Scripted([15, 3, 3, 1, 15, 3, 3, 1, 3, 3, 3, 1, 1])), m))
    assert "uses Dominate Mind" not in text and "Consume Memories" in text and ch.hp == 300 - 22 - 22 - 9
    assert "charmed" in ch.conditions
    m.hp = 100
    text = texts(combat._legendary_action(s, Dice(Scripted([3, 3, 3, 20, 1, 5])), m))
    assert "Psychic Drain" in text and m.hp == 105 and ch.hp == 300 - 53 - 4
    combat.damage_monster(s, Dice(Scripted([])), m, {"force": 999})
    assert "charmed" not in ch.conditions


def test_an_aboleth_lashes_as_a_legendary_action_at_someone_free():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "aboleth", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    text = texts(combat._legendary_action(s, Dice(Scripted([15, 3, 3])), m))
    assert "Lash" in text and "Psychic Drain" not in text and s.character.grappled_by


def test_an_aboleths_mucus_curses_you_underwater_so_you_cant_heal_on_land():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "aboleth", "range": "close"}])
    m = enemy(s)
    s.encounter.underwater = True
    text = texts(combat._tick(m, s, Dice(Scripted([1]))))
    ch = s.character
    assert "mucus clouds the water" in text and "slimy" in ch.conditions and combat.hero_breathes_water(ch)
    ch.hp = 10
    actions.heal_player(s, 5)
    assert ch.hp == 15
    s.encounter.underwater = False
    assert "curse" in texts(actions.heal_player(s, 5)) and ch.hp == 15


def test_a_guardian_naga_flame_strikes_spits_venom_and_heals_itself_when_hurt():
    s, m, text = _caster("guardian naga", [6] * 12 + [1], rng="close")
    assert "Flame Strike" in text and "fire" in text and "radiant" in text and s.character.hp == 300 - 72
    text = texts(combat.monster_turn(s, Dice(Scripted([3] * 7 + [1] + [15, 15, 3, 3, 3, 3, 3, 3])), m))
    assert "Poisonous Spittle" in text and text.count("Bite") == 1 and "blinded" in s.character.conditions
    assert s.character.hp == 300 - 72 - 21 - 22
    m.hp = 60
    text = texts(combat.monster_turn(s, Dice(Scripted([4] * 12)), m))
    assert "Cure Wounds" in text and m.hp == 112 and "Bite" not in text


def test_a_deva_heals_itself_with_divine_aid_and_strikes_with_radiance():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "deva", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    m.hp = 100
    text = texts(combat.monster_turn(s, Dice(Scripted([4, 4] + [15, 3, 3, 3, 3, 3] * 2)), m))
    assert "Divine Aid" in text and m.hp == 113 and text.count("Holy Mace") == 2 and s.character.hp == 300 - 38


def test_under_slow_nick_gives_no_second_attack():
    from quill import commands
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "goblin boss"}])
    actions.set_condition(s, "sluggish", True, hold=False)
    commands.handle(s, d, "/attack boss with shortsword")
    assert "Slow" in texts(commands.handle(s, d, "/attack boss offhand").events)


def test_an_aboleths_curse_lets_you_heal_in_water_outside_a_fight():
    s, d = game(20, 1)
    ch = s.character
    actions.set_condition(s, "slimy", True, hold=False)
    ch.hp = 5
    actions.heal_player(s, 3)
    assert ch.hp == 5
    gm_tools.dispatch(s, d, "set_scene", {"in_water": True})
    actions.heal_player(s, 3)
    assert ch.hp == 8 and s.in_water
    gm_tools.dispatch(s, d, "set_scene", {"location": "The Dry Shore"})
    assert not s.in_water


def test_a_guardian_naga_heals_itself_while_it_fights_a_companion():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "guardian naga", "range": "close"}])
    m = enemy(s)
    friend = combat.make_monster("guard", "Mara", "ally-1")
    friend.ally, friend.range, friend.hp = True, "close", 100
    s.encounter.combatants.append(friend)
    s.character.hp, s.character.death.stable = 0, True  # (out cold: it fights the companion)
    m.hp = 60
    text = texts(combat.monster_turn(s, Dice(Scripted([4] * 12)), m))
    assert "Cure Wounds" in text and m.hp == 112 and "Bite" not in text


def test_a_saved_flame_strike_halves_the_whole_damage():
    s, _, text = _caster("guardian naga", [1, 1, 1, 1, 1, 2] + [1, 1, 1, 1, 1, 2] + [20], rng="close")
    assert "You take 7 fire and radiant damage" in text and s.character.hp == 293


def test_a_weakened_heros_own_penalty_doesnt_shrink_a_stirges_drink():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "stirge", "range": "close"}])
    m = enemy(s)
    actions.set_condition(s, "weakened", True, hold=False)
    m.flags["attached"] = [s.character.name, "1d4+3"]
    hp = s.character.hp
    combat.monster_turn(s, Dice(Scripted([4, 4])), m)
    assert s.character.hp == hp - 7


def test_a_behir_breathes_then_bites_constricts_and_swallows_you():
    s, m, text = _caster("behir", [1] * 12 + [1], rng="close")
    ch = s.character
    assert "Lightning Breath" in text and ch.hp == 300 - 12
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 15, 1, 1, 1, 1, 1] + [1] * 6 + [1])), m))
    assert "Bite" in text and "Constrict" in text and "swallows you whole" in text
    assert s.encounter.swallowed_by == m.id and ch.hp == 300 - 12 - 10 - 11 and not ch.grappled_by
    assert {"blinded", "restrained"} <= set(ch.conditions)
    text = texts(combat.monster_turn(s, Dice(Scripted([1] + [2] * 6)), m))
    assert "stomach acid" in text and ch.hp == 267 - 12 and "Bite" not in text


def test_hurting_a_behir_30_from_inside_can_make_it_throw_you_up():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "behir", "range": "close"}])
    m = enemy(s)
    s.encounter.swallowed_by = m.id
    _hero_turn(s)
    combat.damage_monster(s, d, m, {"slashing": 29})
    assert combat._regurgitate(s, Dice(Scripted([1]))) == [] and s.encounter.swallowed_by == m.id
    combat.damage_monster(s, d, m, {"slashing": 16})
    combat.damage_monster(s, d, m, {"slashing": 15})
    text = texts(combat._regurgitate(s, Dice(Scripted([1]))))
    assert "throws you up" in text and not s.encounter.swallowed_by and "prone" in s.character.conditions


def test_a_swallowed_heros_behir_still_fights_a_companion():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "behir", "range": "close"}])
    m = enemy(s)
    friend = combat.make_monster("guard", "Mara", "ally-1")
    friend.ally, friend.range, friend.hp = True, "close", 100
    s.encounter.combatants.append(friend)
    s.character.hp = s.character.hp_max = 300
    s.encounter.swallowed_by = m.id
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 6 + [1, 15, 1, 1, 1, 1])), m))  # (a d2: who it goes for)
    assert "stomach acid" in text and s.character.hp == 294 and "Mara" in text and friend.hp == 90


def test_a_remorhaz_bites_swallows_and_burns_inside_and_out():
    s, m, text = _caster("remorhaz", [2, 1, 1, 1], rng="close")
    assert "Heat Aura" in text and s.character.hp == 297
    s, m, text = _caster("remorhaz", [15, 1, 1, 1, 1, 1, 1, 1], rng="close")
    ch = s.character
    assert "swallows you whole" in text and s.encounter.swallowed_by == m.id and ch.hp == 300 - 13
    assert "Heat Aura" not in text
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1, 2, 2, 2])), m))
    assert "3 acid" in text and "6 fire" in text and ch.hp == 287 - 9 and "Heat Aura" not in text


def test_a_horned_devils_tail_leaves_an_infernal_wound_that_needs_a_dc_17_check():
    s, m, text = _caster("horned devil", [1, 1] + [15, 1, 1, 1, 1] * 2, rng="close")
    ch = s.character
    assert "Infernal Tail" in text and text.count("Searing Fork") == 2 and ch.hp == 300 - 7 - 20
    assert ch.condition_timers["wounded"]["wound"] == "3d6" and ch.condition_timers["wounded"]["medicine"] == 17
    text = texts(combat._auras(s, Dice(Scripted([2, 2, 2]))))
    assert "infernal wound" in text and ch.hp == 273 - 6
    text = texts(combat.monster_turn(s, Dice(Scripted([5] * 15)), m))
    assert "Infernal Tail" not in text and text.count("Searing Fork") == 3
    _hero_turn(s)
    assert "17" in texts(combat.escape(s, Dice(Scripted([10]))))


def test_a_djinnis_whirlwind_holds_and_batters_you_and_it_moves_it_back():
    s, m, text = _caster("djinni", [1])
    ch = s.character
    assert "Create Whirlwind" in text and "restrained" in ch.conditions and m.concentrating == "Create Whirlwind"
    text = texts(combat._auras(s, Dice(Scripted([1] * 6))))
    assert "whirlwind batters you" in text and ch.hp == 294
    text = texts(combat.monster_turn(s, Dice(Scripted([5] * 20)), m))
    assert "Create Whirlwind" not in text and text.count("Storm Bolt") == 3
    actions.set_condition(s, "restrained", False)
    text = texts(combat.monster_turn(s, Dice(Scripted([1] + [5] * 20)), m))
    assert "sweeps its whirlwind over you" in text and "restrained" in ch.conditions
    assert text.count("Storm Bolt") == 3  # (moving it is free: it still attacks)


def test_saving_against_a_djinnis_whirlwind_doesnt_end_it():
    s, m, text = _caster("djinni", [20])
    assert "Create Whirlwind" in text and "restrained" not in s.character.conditions
    assert m.concentrating == "Create Whirlwind"


def test_an_efreeti_casts_wall_of_fire_only_from_afar():
    s, m, text = _caster("efreeti", [5] * 20, rng="close")
    assert "Wall of Fire" not in text and text.count("Heated Blade") == 3
    s, m, text = _caster("efreeti", [1] * 8 + [1])
    assert "Wall of Fire" in text and s.character.hp == 292
    text = texts(combat.monster_turn(s, Dice(Scripted([5] * 20)), m))
    assert "Wall of Fire" not in text and text.count("Hurl Flame") == 3


def test_a_roc_grabs_you_in_its_talons_and_drops_you_from_the_sky():
    s, m, text = _caster("roc", [15, 1, 1, 1, 1, 15, 15, 1, 1, 1] + [1] * 6, rng="close")
    ch = s.character
    assert "Talons" in text and "Beak" in text and "Swoop" in text
    assert ch.hp == 300 - 13 - 12 - 6 and "prone" in ch.conditions and not ch.grappled_by and m.range == "far"


def test_a_sphinx_of_lore_roars_then_ages_you_once_a_round_and_prowls():
    s, m, text = _caster("sphinx of lore", [1] * 10 + [1], rng="close")
    ch = s.character
    assert "Mind-Rending Roar" in text and ch.hp == 290 and "incapacitated" in ch.conditions
    text = texts(combat._legendary_action(s, Dice(Scripted([1])), m))
    assert text.count("Weight of Years") == 1 and "legendary action" in text and ch.exhaustion == 1
    text = texts(combat._legendary_action(s, Dice(Scripted([15, 1, 1, 1])), m))
    assert "Arcane Prowl" in text and ch.exhaustion == 1 and ch.hp == 283


def test_a_barbed_devil_holding_you_still_claws_then_whips_its_tail():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "barbed devil", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    s.character.grappled_by = {"id": m.id, "dc": 15, "name": m.name}
    text = texts(combat.monster_turn(s, Dice(Scripted([5] * 30)), m))
    assert "Claws" in text and "Tail" in text


def test_a_behir_that_kills_a_companion_doesnt_constrict_the_hero_in_its_stomach():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "behir", "range": "close"}])
    m = enemy(s)
    friend = combat.make_monster("guard", "Mara", "ally-1")
    friend.ally, friend.range, friend.hp = True, "close", 5
    s.encounter.combatants.append(friend)
    s.character.hp = s.character.hp_max = 300
    s.encounter.swallowed_by = m.id
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 6 + [1, 15, 1, 1, 1, 1] + [1] * 10)), m))
    assert not friend.active and "Constrict" not in text and not s.character.grappled_by
    assert s.character.hp == 294


def test_a_behirs_acid_burns_a_hero_down_inside_it_with_no_one_else_left():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "behir", "range": "close"}])
    m = enemy(s)
    ch = s.character
    s.encounter.swallowed_by = m.id
    ch.hp, ch.death.stable = 0, True
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 6)), m))
    assert "stomach acid" in text and ch.death.failures >= 1


def test_an_erinyes_cuts_three_times_then_ties_you_up_until_it_dies():
    s, m, text = _caster("erinyes", [15, 1, 1, 1, 1] * 3 + [1, 1, 1, 1, 1], rng="close")
    ch = s.character
    assert text.count("Withering Sword") == 3 and "Entangling Rope" in text and ch.hp == 300 - 24 - 4
    assert "restrained" in ch.conditions
    text = texts(combat.monster_turn(s, Dice(Scripted([5] * 30)), m))
    assert "Entangling Rope" not in text
    combat.damage_monster(s, Dice(Scripted([])), m, {"force": 999})
    assert "restrained" not in ch.conditions
    assert {"name": "Parry", "reaction": True, "parry": 4} in M.MONSTERS["erinyes"]["specials"]


def test_an_archmage_opens_with_a_level_7_lightning_bolt():
    s, _, text = _caster("archmage", [1] * 12 + [1])
    assert "casts Lightning Bolt" in text and s.character.hp == 288


def test_a_nalfeshnees_horror_nimbus_frightens_until_you_are_hurt_and_it_pursues_you():
    s, m, text = _caster("nalfeshnee", [1] * 8 + [1] + [15, 1, 1, 1, 1] * 3, rng="close")
    ch = s.character
    assert "Horror Nimbus" in text and "snaps you out of it" in text and "frightened" not in ch.conditions
    assert ch.hp == 300 - 8 - 27
    _hero_turn(s)
    s.encounter.disengaged = True  # (an opportunity attack would use up its reaction)
    text = texts(combat.move_player(s, Dice(Scripted([1] * 10)), "far"))
    assert "teleports right up to you" in text and m.range == "close" and m.reaction_used


def test_a_rakshasa_commands_curses_your_rest_and_shrugs_off_spells():
    s, m, text = _caster("rakshasa", [1] * 8 + [1], rng="close")
    ch = s.character
    assert "Baleful Command" in text and {"frightened", "incapacitated"} <= set(ch.conditions) and ch.hp == 292
    text = texts(combat.monster_turn(s, Dice(Scripted([1] + [15, 1, 1, 1, 1, 1] * 3)), m))
    assert text.count("Cursed Touch") == 3 and "forsaken" in ch.conditions and ch.hp == 292 - 30
    assert combat._monster_save(Dice(Scripted([1])), m, "DEX", 30, magic=True)[1]
    _hero_turn(s)
    s.character.effects.append("bless")
    assert "hurts it double" in texts(combat.damage_monster(s, Dice(Scripted([])), m, {"piercing": 10}))
    assert m.hp == m.hp_max - 20
    s.encounter = None
    hp, s.last_long_rest = ch.hp, None
    assert "no benefit" in texts(actions.long_rest(s)) and ch.hp == hp


def test_a_storm_giant_calls_lightning_from_afar_and_its_thunderbolt_blinds_and_deafens():
    s, m, text = _caster("storm giant", [1] * 10 + [1])
    ch = s.character
    assert "Lightning Storm" in text and m.range == "far" and ch.hp == 290
    text = texts(combat.monster_turn(s, Dice(Scripted([1] + [15, 1, 1] + [5, 5])), m))
    assert "Thunderbolt" in text and {"blinded", "deafened"} <= set(ch.conditions)


def test_a_vampire_charms_you_then_only_bites_and_other_harm_breaks_the_charm():
    s, m, text = _caster("vampire", [1, 1] + [1, 1, 1, 1] + [1], rng="close")
    ch = s.character
    assert "Charm" in text and "Bite" in text and "Grave Strike" not in text
    assert "charmed" in ch.conditions and ch.hp_max == 297 and ch.hp == 300 - 8
    text = texts(combat._legendary_action(s, Dice(Scripted([1])), m))
    assert text.count("Beguile") == 1 and "commanded" in ch.conditions
    assert "Grave Strike" not in texts(combat._legendary_action(s, Dice(Scripted([15, 1, 1, 1])), m))
    actions.damage_player(s, Dice(Scripted([])), 5, "fire")
    assert "charmed" not in ch.conditions
    assert "turns to mist" in texts(combat.damage_monster(s, Dice(Scripted([])), m, {"radiant": 999}))


def test_an_ice_devils_wall_then_tail_and_spears_that_numb_you():
    s, m, text = _caster("ice devil", [1] * 14 + [1], rng="close")
    ch = s.character
    assert "Ice Wall" in text and ch.hp == 286
    text = texts(combat.monster_turn(s, Dice(Scripted([1] + [15, 1, 1, 1, 1, 1, 1, 1] + [15, 1, 1, 1, 1, 1] * 2)), m))
    assert "Tail" in text and text.count("Ice Spear") == 2 and ch.hp == 286 - 12 - 20
    assert "numbed" in ch.conditions and s.encounter.reaction_used
    _hero_turn(s)
    assert "bonus" in actions.spend(s, "bonus") and s.encounter.reaction_used
    assert "back away" in texts(combat.move_player(s, Dice(Scripted([1] * 10)), "far"))  # (one move, no Dash)
    assert "not both" in actions.spend(s, "action")


def test_a_parting_blow_that_grabs_you_stops_you_backing_away():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "vampire", "range": "close"}, {"kind": "goblin warrior", "range": "close"}])
    vampire, goblin = (next(e for e in s.encounter.enemies() if e.kind == k) for k in ("vampire", "goblin warrior"))
    s.character.hp = s.character.hp_max = 300
    _hero_turn(s)
    goblin_first = s.encounter.close_enemies()[0] is goblin
    text = texts(combat.move_player(s, Dice(Scripted(([1] if goblin_first else []) + [15, 1, 1, 1, 15, 3])), "far"))
    assert "can't get away" in text and "back away" not in text
    assert ("Goblin" in text) == goblin_first  # (no swing from it if the vampire grabbed you first)
    assert vampire.range == goblin.range == "close" and s.character.grappled_by


def test_a_numbed_hero_can_still_make_one_move_but_no_smite():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "ice devil", "range": "close"}])
    ch = s.character
    ch.hp = ch.hp_max = 300
    _hero_turn(s)
    actions.set_condition(s, "numbed", True, hold=False)
    s.encounter.disengaged = True
    assert "back away" in texts(combat.move_player(s, Dice(Scripted([1] * 5)), "far"))
    ch.spells.append("divine smite")
    assert combat.smite_options(s) == []


def test_truesight_finds_an_invisible_hero_but_a_vampire_must_see_you():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "erinyes", "range": "close"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    s.character.conditions.append("invisible")
    text = texts(combat.monster_turn(s, Dice(Scripted([5] * 6 + [1, 1, 1, 1, 1])), m))
    assert "Entangling Rope" in text
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "vampire", "range": "close"}])
    m = enemy(s)
    s.character.conditions.append("invisible")
    assert "Beguile" not in texts(combat._legendary_action(s, Dice(Scripted([1] * 5)), m))
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "nalfeshnee", "range": "close"}])
    m = enemy(s)
    _hero_turn(s)
    s.character.conditions.append("invisible")
    s.encounter.disengaged = True
    combat.move_player(s, Dice(Scripted([1] * 5)), "far")
    assert m.range == "close"


def test_a_rakshasa_curses_even_the_hero_it_drops_and_companions_still_rest():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "rakshasa", "range": "close"}])
    m = enemy(s)
    ch = s.character
    ch.hp = 5
    combat._monster_attack(s, Dice(Scripted([15, 1, 1, 1, 1, 1])), m, m.attacks[0])
    assert ch.hp == 0 and not ch.death.dead and "forsaken" in ch.conditions
    from quill.state import Companion
    s.encounter = None
    ch.hp, ch.death.stable, s.last_long_rest = 1, True, None
    s.companions.append(Companion("Mara", "guard", 0, 11))
    assert "comes round" in texts(actions.short_rest(s, Dice(Scripted([3])))) and ch.hp == 1
    s.companions[0].hp = 3
    assert "companions are rested" in texts(actions.long_rest(s)) and s.companions[0].hp == 11 and ch.hp == 1


def test_a_thunderbolt_deafens_on_its_own_clock():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "storm giant", "range": "far"}])
    m = enemy(s)
    ch = s.character
    ch.hp = ch.hp_max = 300
    actions.set_condition(s, "blinded", True, hold=False)
    ch.condition_timers.pop("blinded", None)
    combat._monster_attack(s, Dice(Scripted([15, 1, 1])), m, m.attacks[1])
    assert ch.condition_timers["deafened"].get("its_turn")


def _sp(m, name):
    return next(sp for sp in m.specials if sp["name"] == name)


def test_a_mummy_lords_fist_withers_you_and_its_glare_paralyzes():
    s, _, text = _caster("mummy lord", [15, 1, 1, 1, 1, 1] + [1] * 6 + [1], rng="close")
    ch = s.character
    assert "Rotting Fist" in text and "Dreadful Glare" in text and ch.hp == 300 - 9 - 10
    assert {"rotting", "withered", "paralyzed"} <= set(ch.conditions)
    s.encounter = None
    ch.conditions.remove("paralyzed")
    ch.condition_timers.pop("paralyzed", None)
    s.last_long_rest = None
    text = texts(actions.long_rest(s, Dice(Scripted([2, 2, 2]))))
    assert "mummy lord's curse" in text and ch.hp == 281 and ch.hp_max == 294


def test_a_mummy_lords_harm_drains_max_hp_only_on_a_failed_save():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "mummy lord", "range": "far"}])
    m = enemy(s)
    ch = s.character
    ch.hp = ch.hp_max = 300
    combat._use_swap(s, Dice(Scripted([2] * 14 + [20])), m, _sp(m, "Harm"))
    assert ch.hp == 300 - 14 and ch.hp_max == 300
    m.used.clear()
    combat._use_swap(s, Dice(Scripted([1] * 14 + [1])), m, _sp(m, "Harm"))
    assert ch.hp == 286 - 14 and ch.hp_max == 286


def test_a_mummy_lords_whirlwind_of_sand_answers_an_arrow_and_blinds_you():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "mummy lord", "range": "far"}])
    m = enemy(s)
    text = texts(combat.player_attack(s, Dice(Scripted([18, 1])), m.name, "longbow"))
    assert "Whirlwind of Sand" in text and m.reaction_used and m.range == "close"
    assert "blinded" in s.character.conditions


def test_a_purple_worm_bites_stings_and_swallows_you():
    s, m, text = _caster("purple worm", [15, 1, 1, 1, 15, 1, 1] + [1] * 10 + [1], rng="close")
    ch = s.character
    assert "Bite" in text and "Tail Stinger" in text and "swallows you whole" in text
    assert s.encounter.swallowed_by == m.id and ch.hp == 300 - 12 - 21


def test_an_iron_golem_breathes_poison_and_fire_heals_it():
    s, m, text = _caster("iron golem", [1] * 10 + [1], rng="close")
    assert "Poison Breath" in text and s.character.hp == 290
    m.hp = 200
    combat.damage_monster(s, Dice(Scripted([1])), m, {"fire": 20})
    assert m.hp == 220


def test_a_marilith_teleports_in_strikes_six_times_constricts_and_parries_every_turn():
    s, m, text = _caster("marilith", [1] * 6 + [1, 1] + [1])
    ch = s.character
    assert "teleports" in text and m.range == "close" and text.count("Pact Blade") == 6
    assert "Constrict" in text and ch.hp == 294 and "restrained" in ch.conditions
    m.reaction_used = True
    combat._begin_player_turn(s)
    assert not m.reaction_used


def test_a_planetar_bursts_twice_from_afar():
    s, _, text = _caster("planetar", [1] * 7 + [1] + [1] * 7 + [1])
    assert text.count("Holy Burst") >= 2 and s.character.hp == 300 - 14


def test_a_dragon_turtles_steam_and_bite_burn_underwater():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "dragon turtle", "range": "close"}], underwater=True)
    m = enemy(s)
    ch = s.character
    ch.hp = ch.hp_max = 300
    combat._monster_attack(s, Dice(Scripted([15, 1, 1, 1, 1, 1])), m, m.attacks[0])
    assert ch.hp == 300 - 10 - 2


def test_a_sphinx_of_valor_roars_three_ways_in_turn():
    s, m, text = _caster("sphinx of valor", [1, 1, 1], rng="close")
    ch = s.character
    assert "First Roar" in text and "Second Roar" not in text and "frightened" in ch.conditions
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1, 1])), m))
    assert "Second Roar" in text and "Third Roar" not in text and "paralyzed" in ch.conditions
    for c in ("paralyzed", "frightened"):
        ch.conditions.remove(c)
        ch.condition_timers.pop(c, None)
    text = texts(combat.monster_turn(s, Dice(Scripted([1, 1] + [1] * 8 + [1])), m))
    assert "Third Roar" in text and ch.hp == 292 and "prone" in ch.conditions
    assert "Roar" not in texts(combat.monster_turn(s, Dice(Scripted([1, 1])), m))


def test_a_sphinx_of_valor_roars_at_the_hero_while_clawing_a_companion():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "sphinx of valor", "range": "close"}])
    m = enemy(s)
    friend = combat.make_monster("guard", "Mara", "ally-1")
    friend.ally, friend.range, friend.hp = True, "close", 100
    s.encounter.combatants.append(friend)
    s.character.hp = s.character.hp_max = 300
    text = texts(combat.monster_turn(s, Dice(Scripted([2, 1, 1, 1])), m))  # (2: it goes for Mara)
    assert "Mara" in text and "First Roar" in text and "frightened" in s.character.conditions


def test_a_marilith_that_teleports_in_doesnt_rush_in_as_well():
    _, _, text = _caster("marilith", [1] * 6 + [1, 1] + [20])
    assert "teleports" in text and "rushes in" not in text


def test_a_planetar_up_close_uses_its_swords():
    _, _, text = _caster("planetar", [1] * 6, rng="close")
    assert "Radiant Sword" in text and "Holy Burst" not in text


def test_harm_never_takes_max_hp_below_1():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "mummy lord", "range": "far"}])
    m = enemy(s)
    ch = s.character
    ch.hp = ch.hp_max = 40
    combat._use_swap(s, Dice(Scripted([4] * 14 + [1])), m, _sp(m, "Harm"))
    assert ch.hp_max == 1 and ch.hp == 0 and not ch.death.dead


def test_burning_oil_heals_an_iron_golem():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "iron golem", "range": "close"}])
    m = enemy(s)
    m.hp, m.flags["oiled"] = 200, ["oiled", 0]
    combat.damage_monster(s, Dice(Scripted([1])), m, {"fire": 10})
    assert m.hp == 215


def test_a_mummy_lords_legendary_glare_once_then_a_strike_from_afar():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "mummy lord", "range": "far"}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    text = texts(combat._legendary_action(s, Dice(Scripted([1] * 6 + [20])), m))
    assert "Glare" in text and "paralyzed" not in s.character.conditions
    text = texts(combat._legendary_action(s, Dice(Scripted([1] * 6 + [20])), m))
    assert "Dread Command" in text
    text = texts(combat._legendary_action(s, Dice(Scripted([15] + [1] * 6)), m))
    assert "Channel Negative Energy" in text and m.range == "far"


def test_a_balors_whip_knocks_you_down_and_its_blade_takes_your_reactions():
    whip, blade = [15] + [1] * 8, [15, 15] + [1] * 7  # (prone: its blade has Advantage)
    s, m, text = _caster("balor", whip + blade + [1, 1, 1], rng="close")
    ch = s.character
    assert "Flame Whip" in text and "Lightning Blade" in text and "Fire Aura" in text
    assert ch.hp == 300 - 16 - 15 - 3 and {"prone", "jolted"} <= set(ch.conditions)
    _hero_turn(s)
    assert s.encounter.reaction_used  # (no opportunity attacks, no Shield)
    combat.monster_turn(s, Dice(Scripted([1] * 30)), m)
    assert "jolted" not in ch.conditions


def test_a_balor_teleports_to_you_and_explodes_when_it_dies():
    s, m, text = _caster("balor", [1] * 30)
    assert "teleports" in text and m.range == "close"
    m.range, m.hp = "far", 1
    text = texts(combat.damage_monster(s, Dice(Scripted([1] * 18 + [1])), m, {"force": 10}))
    assert "explodes" in text and s.character.hp < 300 - 18 + 3  # (30 feet: it reaches you out of its reach)


def test_a_pit_fiends_bite_poisons_burns_and_stops_healing_and_its_aura_frightens():
    bite, claw, mace = [15, 1, 1, 1, 1], [15] + [1] * 4, [15] + [1] * 10
    s, _, text = _caster("pit fiend", bite + claw + claw + mace, rng="close")
    ch = s.character
    assert ch.hp == 300 - 11 - 12 - 12 - 18 and "poisoned" in ch.conditions
    timer = ch.condition_timers["poisoned"]
    assert timer["festers"] == "6d6" and timer["no_heal"] and timer["save"] == "CON" and timer["rounds"] == 10
    text = texts(combat._auras(s, Dice(Scripted([1] * 6 + [1]))))
    assert "poison burns" in text and ch.hp == 247 - 6 and "Fear Aura" in text and "frightened" in ch.conditions
    assert "can't regain HP" in texts(actions.heal_player(s, 10)) and ch.hp == 241


def test_a_pit_fiend_far_off_casts_two_fireballs():
    s, _, text = _caster("pit fiend", [1] * 10 + [1] + [1] * 10 + [1])
    assert text.count("Fireball (20-foot-radius sphere)") == 2 and s.character.hp == 280


def test_a_lich_paralyses_you_then_its_bursts_crit():
    s, _, text = _caster("lich", [15, 1, 1, 1] + ([15, 15] + [1] * 8) * 2, rng="close")
    assert "Paralyzing Touch" in text and "Finger of Death" not in text
    assert s.character.hp == 300 - 8 - 13 - 13 and "paralyzed" in s.character.conditions


def test_power_word_kill_waits_until_it_would_kill():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "lich", "range": "far"}])
    m = enemy(s)
    ch = s.character
    ch.hp_max, ch.hp = 140, 101
    m.used.append("Finger of Death")
    assert "Power Word Kill" not in texts(combat.monster_turn(s, Dice(Scripted([1] * 30)), m))
    ch.hp = 100
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 30)), m))
    assert "Power Word Kill" in text and ch.death.dead and ch.hp == 0


def test_a_lichs_legendary_actions():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "lich", "range": "close"}])
    m = enemy(s)
    ch = s.character
    ch.hp = ch.hp_max = 300
    text = texts(combat._legendary_action(s, Dice(Scripted([1] * 9 + [1])), m))
    assert "Disrupt Life" in text and ch.hp == 291
    text = texts(combat._legendary_action(s, Dice(Scripted([1])), m))
    assert "Frightening Gaze" in text and "frightened" in ch.conditions
    text = texts(combat._legendary_action(s, Dice(Scripted([3, 3])), m))
    assert "Deathly Teleport" in text and m.range == "far" and ch.hp == 285
    assert not combat._legendary_action(s, Dice(Scripted([1] * 10)), m)  # (far: nothing left to do)


def test_a_solars_slaying_bow_kills_only_the_worn_down():
    s, _, text = _caster("solar", [1] * 40)
    assert "Slaying Bow" not in text and "Flying Sword" in text
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "solar", "range": "far"}])
    s.character.hp = 100
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 30)), enemy(s)))
    assert "Slaying Bow" in text and s.character.death.dead


def test_a_solars_legendary_gaze_and_radiant_teleport():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "solar", "range": "far"}])
    m = enemy(s)
    ch = s.character
    ch.hp = ch.hp_max = 300
    assert "Blinding Gaze" in texts(combat._legendary_action(s, Dice(Scripted([1])), m))
    assert "blinded" in ch.conditions and ch.condition_timers["blinded"]["rounds"] == 10
    text = texts(combat._legendary_action(s, Dice(Scripted([5, 5, 1])), m))
    assert "Radiant Teleport" in text and m.range == "close" and ch.hp == 290


def test_a_kraken_grabs_swallows_and_digests_you_at_the_start_of_your_turns():
    s, m, text = _caster("kraken", [15, 1, 1, 1, 1] + [15, 15, 1, 1, 1, 1] + [1, 1] + [1, 1, 1])  # (restrained:
    # its tentacle has Advantage, and your DEX save Disadvantage)
    ch = s.character
    assert "swallows you" in text and s.encounter.swallowed_by == m.id and ch.hp == 300 - 14 - 14 - 13
    assert "restrained" in ch.conditions and "blinded" not in ch.conditions
    text = texts(combat._auras(s, Dice(Scripted([1] * 7))))
    assert "acid" in text and ch.hp == 252
    m.flags["gutted"] = ["turn", 49]
    assert not combat._regurgitate(s, Dice(Scripted([1])))
    m.flags["gutted"], m.resist_left = ["turn", 50], 0  # (else it would spend a Legendary Resistance)
    assert "throws you up" in texts(combat._regurgitate(s, Dice(Scripted([1]))))
    assert not s.encounter.swallowed_by


def test_a_kraken_that_holds_no_one_strikes_with_lightning_and_inks_only_underwater():
    s, m, text = _caster("kraken", [1, 1] + [1] * 6 + [1])
    assert "Lightning Strike" in text and s.character.hp == 294
    m.range = "close"
    assert "Storm Bolt" in texts(combat._legendary_action(s, Dice(Scripted([1] * 7)), m))
    s.encounter.underwater = True
    assert "Toxic Ink" in texts(combat._legendary_action(s, Dice(Scripted([1])), m))
    assert {"blinded", "poisoned"} <= set(s.character.conditions)


def test_a_tarrasques_bellow_deafens_and_frightens_you():
    s, _, text = _caster("tarrasque", [1] * 12 + [1], rng="close")
    assert "Thunderous Bellow" in text and s.character.hp == 288
    assert {"deafened", "frightened"} <= set(s.character.conditions)


def test_a_tarrasque_bites_claws_and_swallows_you():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "tarrasque", "range": "close"}])
    m = enemy(s)
    ch = s.character
    ch.hp = ch.hp_max = 300
    _sp(m, "Thunderous Bellow")["ready"] = False
    claw = [15, 15, 1, 1, 1, 1]
    text = texts(combat.monster_turn(s, Dice(Scripted([1] + [15, 1, 1, 1, 1] + claw * 3 + [1])), m))
    assert text.count("Claw") == 3 and "swallows you" in text and ch.hp == 300 - 14 - 42
    assert s.encounter.swallowed_by == m.id and {"blinded", "restrained"} <= set(ch.conditions)


def test_a_tarrasques_shock_wave_knocks_you_down_and_breaks_your_concentration():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "tarrasque", "range": "far"}])
    m = enemy(s)
    s.character.concentration = "hunter's mark"
    text = texts(combat._legendary_action(s, Dice(Scripted([1] * 10)), m))
    assert "World-Shaking Movement" in text and "prone" in s.character.conditions and m.range == "close"
    assert not s.character.concentration


def test_a_tarrasques_carapace_turns_spells_aside_or_back():
    from quill import commands
    from quill.state import GameState
    from tests.test_engine import premade
    for six, hurt in ((1, False), (6, True)):
        s = GameState(premade("wizard"), location="Test")
        d = Dice(Scripted([20, 1, six, 15, 5] + [1] * 10))
        combat.start_combat(s, d, [{"kind": "tarrasque", "range": "far"}])
        before = s.character.hp
        text = texts(commands.handle(s, d, "/cast fire bolt at tarrasque").events)
        assert "Reflective Carapace" in text and enemy(s).hp == 697
        assert (s.character.hp < before) == hurt, text


def test_a_hero_who_cant_act_is_told_so_and_when_it_ends():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "lich", "range": "close"}])
    ch = s.character
    ch.hp = ch.hp_max = 300
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if not c.is_player)
    s.encounter.combatants[s.encounter.turn].used.append("Finger of Death")
    text = texts(combat._run_until_player(s, Dice(Scripted([15, 1, 1, 1] + [1] * 40))))
    assert "but you're paralyzed until the start of Lich's next turn: you can't act" in text


def test_a_krakens_lightning_reaches_the_hero_while_its_tentacles_go_for_a_companion():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "kraken", "range": "far"}])
    m = enemy(s)
    friend = combat.make_monster("guard", "Mara", "ally-1")
    friend.ally, friend.range, friend.hp = True, "close", 100
    s.encounter.combatants.append(friend)
    s.character.hp = s.character.hp_max = 300
    text = texts(combat.monster_turn(s, Dice(Scripted([2] + [1, 1] + [1] * 6 + [1])), m))  # (2: it goes for Mara)
    assert "Mara" in text and "Lightning Strike" in text and s.character.hp == 294


def test_a_dying_hero_inside_a_kraken_still_burns():
    s, _, _ = _caster("kraken", [15, 1, 1, 1, 1] + [15, 15, 1, 1, 1, 1] + [1, 1] + [1, 1, 1])
    ch = s.character
    ch.hp = 0
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    text = texts(combat._run_until_player(s, Dice(Scripted([1] * 7 + [10]))))
    assert "acid" in text and ch.death.failures >= 1


def test_acid_at_the_start_of_your_turn_that_drops_you_doesnt_say_your_turn():
    s, _, _ = _caster("kraken", [15, 1, 1, 1, 1] + [15, 15, 1, 1, 1, 1] + [1, 1] + [1, 1, 1])
    s.character.hp = 5
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    text = texts(combat._run_until_player(s, Dice(Scripted([1] * 7))))
    assert "you're dying" in text and "Your turn!" not in text


def test_a_pit_fiends_bite_poisons_even_the_hero_it_drops():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "pit fiend", "range": "close"}])
    m = enemy(s)
    s.character.hp = 5
    combat._monster_attack(s, Dice(Scripted([15, 1, 1, 1, 1])), m, m.attacks[0])
    assert s.character.hp == 0 and "poisoned" in s.character.conditions
    assert "can't regain HP" in texts(actions.heal_player(s, 10))


def test_a_brave_halfling_gets_advantage_against_a_tarrasques_bellow():
    _, _, text = _caster("tarrasque", [1] * 12 + [1, 20], rng="close", species="halfling")
    assert "(dropped 1)" in text  # (Brave: the save is rolled twice; even a 20 can't make DC 27)


def test_a_tarrasque_lashes_its_tail_from_afar_between_turns():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "tarrasque", "range": "far"}])
    m = enemy(s)
    combat._legendary_action(s, Dice(Scripted([1] * 20)), m)  # (World-Shaking Movement brings it close)
    m.range = "far"
    text = texts(combat._legendary_action(s, Dice(Scripted([15, 1, 1, 1])), m))
    assert "Tail" in text and m.range == "far"


def test_a_lichs_fear_has_no_save_to_shake_it():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "lich", "range": "far"}])
    m = enemy(s)
    combat._use_swap(s, Dice(Scripted([1])), m, _sp(m, "Frightening Gaze"))
    assert "save" not in s.character.condition_timers["frightened"]


# ── The adult dragons ───────────────────────────────────────────────────────

def _dragon(kind, rng="far"):
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": kind, "range": rng}])
    m = enemy(s)
    s.character.hp = s.character.hp_max = 300
    return s, m


def test_a_red_dragons_scorching_ray_is_three_spell_attacks():
    s, m = _dragon("adult red dragon")
    text = texts(combat._use_swap(s, Dice(Scripted([15, 1, 1] * 3)), m, _sp(m, "Scorching Ray")))
    assert text.count("Scorching Ray ·") == 3 and s.character.hp == 294


def test_a_dragon_keeps_its_at_will_damage_spells_for_when_youre_out_of_reach():
    s, m = _dragon("adult red dragon", "close")
    m.legendary[0]["spent"] = True  # (Commanding Presence used this round)
    text = texts(combat._legendary_action(s, Dice(Scripted([15, 1, 1, 1])), m))
    assert "Pounce" in text and "Scorching Ray" not in text
    m.range = "far"
    text = texts(combat._legendary_action(s, Dice(Scripted([15, 1, 1] * 3)), m))
    assert "Fiery Rays" in text and "Scorching Ray ·" in text and m.range == "far"


def test_a_black_dragons_acid_arrow_burns_again_at_the_end_of_your_next_turn_and_splashes_on_a_miss():
    s, m = _dragon("adult black dragon")
    ch = s.character
    combat._use_swap(s, Dice(Scripted([15] + [1] * 5)), m, _sp(m, "Acid Arrow"))
    assert ch.hp == 295 and "acid-coated" in ch.conditions
    text = texts(actions.end_of_turn_conditions(s, Dice(Scripted([2, 2, 2]))))
    assert "burns again" in text and ch.hp == 289 and "acid-coated" not in ch.conditions
    combat._use_swap(s, Dice(Scripted([1] + [2] * 5)), m, _sp(m, "Acid Arrow"))  # (a miss: half of 10)
    assert ch.hp == 284 and "acid-coated" not in ch.conditions


def test_a_silver_dragons_ice_knife_explodes_even_when_it_misses():
    s, m = _dragon("adult silver dragon")
    text = texts(combat._use_swap(s, Dice(Scripted([1, 3, 3, 1])), m, _sp(m, "Ice Knife")))
    assert "explodes" in text and s.character.hp == 294


def test_a_gold_dragon_banishes_you_out_of_reach_until_its_next_turn():
    s, m = _dragon("adult gold dragon")
    ch = s.character
    text = texts(combat._legendary_action(s, Dice(Scripted([1, 1, 1, 1])), m))
    assert "Banish" in text and "banished" in ch.conditions and ch.hp == 297
    assert combat._legendary_action(s, Dice(Scripted([15, 1, 1, 1])), m) == []  # (no Pounce at someone gone)
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 20)), m))
    assert "banished" not in ch.conditions  # (it ends at the start of the dragon's turn, which then fights on)


def test_a_banished_hero_is_out_of_reach_of_the_other_monsters():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "adult gold dragon", "range": "far"}, {"kind": "goblin warrior",
                                                                               "range": "close"}])
    gob = next(e for e in s.encounter.enemies() if e.kind == "goblin warrior")
    actions.set_condition(s, "banished", True)
    text = texts(combat.monster_turn(s, Dice(Scripted([20] * 5)), gob))
    assert "can't get at you" in text and s.character.hp == s.character.hp_max


def test_a_copper_dragons_giggles_take_a_d6_off_attacks_and_checks_but_not_saves():
    s, _ = _dragon("adult copper dragon")
    actions.set_condition(s, "giggling", True, rounds=1)
    r, notes = actions.d20_test(s, Dice(Scripted([10, 4])), 0, attack=True)
    assert r.total == 6 and "giggling −1d6" in notes
    r, notes = actions.d20_test(s, Dice(Scripted([10, 4])), 0, save=True)
    assert r.total == 10


def test_a_green_dragons_miasma_lowers_your_ac_and_a_white_dragons_burst_freezes_you():
    s, m = _dragon("adult green dragon")
    ch = s.character
    ac = ch.ac
    combat._use_swap(s, Dice(Scripted([1, 1, 1])), m, _sp(m, "Noxious Miasma"))
    assert "choking" in ch.conditions and ch.ac == ac - 2 and ch.condition_timers["choking"]["rounds"] == 1
    s, m = _dragon("adult white dragon")
    combat._use_swap(s, Dice(Scripted([1, 1, 1])), m, _sp(m, "Freezing Burst"))
    assert "iced" in s.character.conditions and rules.cannot_move(s.character.conditions)


def test_a_brass_dragons_sands_halve_your_speed_and_a_black_dragons_insects_shake_your_focus():
    s, m = _dragon("adult brass dragon")
    combat._use_swap(s, Dice(Scripted([1] * 7)), m, _sp(m, "Scorching Sands"))
    assert "hobbled" in s.character.conditions and combat.hero_speed(s.character) == 17
    assert combat.hero_slowed(s.character) == "hobbled"
    s, m = _dragon("adult black dragon")
    combat._use_swap(s, Dice(Scripted([1] * 5)), m, _sp(m, "Cloud of Insects"))
    s.character.concentration = "hunter's mark"
    text = texts(actions._concentration_check(s, Dice(Scripted([20, 1])), 10))
    assert "pestered" in s.character.conditions and "(dropped 20)" in text


def test_a_blue_dragon_turns_invisible_once_then_booms_from_afar():
    s, m = _dragon("adult blue dragon")
    text = texts(combat._legendary_action(s, Dice(Scripted([1] * 5)), m))
    assert "Invisibility" in text and "invisible" in m.conditions
    m.legendary[0]["spent"] = False  # (its next turn: still invisible, so no second casting)
    text = texts(combat._legendary_action(s, Dice(Scripted([1] * 5)), m))
    assert "Sonic Boom" in text and "Shatter" in text


def test_a_commanded_heros_turn_says_its_lost_not_your_turn():
    s, m = _dragon("adult red dragon")
    combat._use_swap(s, Dice(Scripted([1])), m, _sp(m, "Command"))
    s.encounter.turn = next(i for i, c in enumerate(s.encounter.combatants) if c.is_player)
    text = texts(combat._run_until_player(s, Dice(Scripted([1] * 5))))
    assert "this turn is lost" in text and "Your turn!" not in text and "prone" in s.character.conditions


def test_a_gold_dragons_guiding_bolt_gives_advantage_until_the_end_of_its_next_turn():
    s, m = _dragon("adult gold dragon")
    m.legendary[0]["spent"] = True  # (Banish used)
    combat._legendary_action(s, Dice(Scripted([15, 1, 1, 1, 1, 1])), m)  # (Guiding Light, after the hero's turn)
    assert s.encounter.marked_by == m.id
    _sp(m, "Fire Breath")["ready"] = False  # (no recharge on the 1: it claws)
    text = texts(combat.monster_turn(s, Dice(Scripted([1] * 30)), m))  # (its own turn: the first attack has it)
    assert "left you exposed" in text and s.encounter.marked_by == ""


def test_a_banished_hero_isnt_hit_by_the_rest_of_a_multiattack_when_a_companion_falls():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "ogre", "range": "close"}])
    m = enemy(s)
    friend = combat.make_monster("guard", "Mara", "ally-1")
    friend.ally, friend.range, friend.hp = True, "close", 1
    s.encounter.combatants.append(friend)
    s.character.hp = s.character.hp_max = 300
    actions.set_condition(s, "banished", True)
    combat.monster_turn(s, Dice(Scripted([20] * 20)), m)
    assert s.character.hp == 300


def test_banish_frees_a_grabbed_hero_and_an_ice_knife_explodes_on_a_hero_it_drops():
    s, m = _dragon("adult gold dragon")
    s.character.grappled_by = {"id": None, "dc": 10, "name": "a rope", "cond": "grappled"}
    s.character.conditions.append("grappled")
    combat._use_swap(s, Dice(Scripted([1] * 4)), m, _sp(m, "Banish"))
    assert "banished" in s.character.conditions and not s.character.grappled_by
    s, m = _dragon("adult silver dragon")
    s.character.hp = 3
    text = texts(combat._use_swap(s, Dice(Scripted([15, 5, 3, 3])), m, _sp(m, "Ice Knife")))
    assert "explodes" in text and s.character.death.failures >= 1


def test_a_silver_dragon_cant_hold_an_invisible_hero_it_cant_see():
    s, m = _dragon("adult silver dragon")
    s.character.conditions.append("invisible")
    text = texts(combat._legendary_action(s, Dice(Scripted([1] * 10)), m))
    assert "Hold Monster" not in text


# ── The ancient dragons ─────────────────────────────────────────────────────

def test_an_ancient_copper_dragons_giggles_take_a_d8_off():
    s, m = _dragon("ancient copper dragon")
    combat._use_swap(s, Dice(Scripted([1] * 11)), m, _sp(m, "Giggling Magic"))
    assert s.character.condition_timers["giggling"]["die"] == "1d8"
    r, notes = actions.d20_test(s, Dice(Scripted([10, 8])), 0, attack=True)
    assert r.total == 2 and "giggling −1d8" in notes


def test_an_ancient_red_dragons_scorching_ray_has_four_rays():
    s, m = _dragon("ancient red dragon")
    text = texts(combat._use_swap(s, Dice(Scripted([15, 1, 1] * 4)), m, _sp(m, "Scorching Ray")))
    assert text.count("Scorching Ray ·") == 4 and s.character.hp == 292


def test_the_ancient_dragons_match_the_srd():
    gold, white = M.MONSTERS["ancient gold dragon"], M.MONSTERS["ancient white dragon"]
    assert (gold["ac"], gold["hp"], gold["cr"], gold["size"], gold["legendary_resistance"]) == (22, 546, "24",
                                                                                               "gargantuan", 4)
    sp = {s["name"]: s for s in gold["specials"] + white["specials"]}
    assert gold["attacks"][0]["reach"] == 15 and sp["Weakening Breath"]["weak"] == "1d10"
    assert (white["hp"], sp["Fear"]["dc"], sp["Freezing Burst"]["damage"]) == (333, 18, "4d6")


# ── The two that never attack ───────────────────────────────────────────────

def test_a_shrieker_fungus_shrieks_when_the_fight_starts_and_never_attacks():
    s, d = game(20, 1)
    text = texts(combat.start_combat(s, d, [{"kind": "shrieker fungus", "range": "close"}]))
    m = enemy(s)
    assert "shrieks" in text and m.xp == 0
    assert "keeps shrieking" in texts(combat.monster_turn(s, d, m)) and s.character.hp == s.character.hp_max


def test_a_seahorse_darts_out_of_reach_underwater():
    s, d = game(20, 1)
    combat.start_combat(s, d, [{"kind": "seahorse", "range": "close"}], underwater=True)
    m = enemy(s)
    assert "Bubble Dash" in texts(combat.monster_turn(s, d, m)) and m.range == "far"
    assert "does nothing" in texts(combat.monster_turn(s, d, m))
    s2, d2 = game(20, 1)
    assert "only live underwater" in texts(combat.start_combat(s2, d2, [{"kind": "seahorse"}]))


def test_the_gm_is_told_the_harmless_two_give_no_xp_and_cant_make_them_companions():
    assert "seahorse (0 XP)" in gm_tools.MONSTER_LIST and "shrieker fungus (0 XP)" in gm_tools.MONSTER_LIST
    s, d = game(20, 1)
    assert "no attack" in texts(combat.companion_join(s, d, "Spore", "shrieker fungus")) and not s.companions
    assert M.find("Seahorse (0 XP)") == "seahorse"  # (copied from the list as written)

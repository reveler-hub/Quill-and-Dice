"""Standing orders for companions: the hero tells them what to do in a fight, and they keep doing it until told
otherwise (free, focus on an enemy, guard the hero, hold their ground, stay back)."""

from quill import combat, commands, gm_tools
from quill.commands import _order_words
from quill.dice import Dice
from quill.state import GameState
from tests.test_companions import with_bram
from tests.test_engine import Scripted
from tests.test_tactics import texts


def bram_fight(*foes, faces=(15,) * 60):
    s, d = with_bram(*faces)
    combat.start_combat(s, d, [f if isinstance(f, dict) else {"kind": f} for f in foes])
    return s, d, s.encounter.allies()[0]


def say(s, line):
    return texts(commands.handle(s, Dice(Scripted([10] * 10)), line).events)


def test_the_players_words_become_orders():
    cases = {"guard the door": ("hold", ""), "hold": ("hold", ""), "stand your ground": ("hold", ""),
             "guard me": ("guard", ""), "guard": ("guard", ""), "cover me": ("guard", ""),
             "stay close": ("guard", ""), "go for the archer": ("focus", "archer"), "attack goblin": ("focus", "goblin"),
             "stay back": ("back", ""), "keep out of it": ("back", ""), "free": ("", ""),
             "as you like": ("", ""), "dance": ("?", "dance")}
    for words, want in cases.items():
        assert _order_words(words.split()) == want, words


def test_an_order_is_kept_saved_and_shown_to_the_gm(tmp_path):
    s, _ = with_bram()
    out = say(s, "/order bram guard the door")
    assert "stands their ground" in out and s.companions[0].order == "hold"
    assert "order: stands their ground" in s.summary_for_gm()
    assert GameState.load(s.save(tmp_path / "save.json")).companions[0].order == "hold"
    assert "Bram Holloway" in say(s, "/order") and "stands their ground" in say(s, "/order")
    say(s, "/order bram free")
    assert s.companions[0].order == "" and "order:" not in s.summary_for_gm()
    assert "isn't an order" in say(s, "/order bram dance")
    assert "No companion" in texts(combat.companion_order(s, "mara", "hold"))


def test_holding_their_ground_they_wait_then_strike_whatever_comes_within_reach():
    s, d, bram = bram_fight({"kind": "wolf", "range": "far"})
    combat.companion_order(s, "bram", "hold")
    out = texts(combat.ally_turn(s, d, bram))
    assert "stands their ground" in out and "→" not in out and bram.id in s.encounter.readied
    wolf = s.encounter.enemies()[0]
    out = texts(combat.monster_turn(s, d, wolf))
    assert "was waiting for it" in out and "Bram Holloway[/] → Wolf" in out and bram.reaction_used
    assert not s.encounter.readied


def test_holding_with_an_enemy_already_in_reach_they_just_fight():
    s, d, bram = bram_fight("goblin")
    combat.companion_order(s, "bram", "hold")
    out = texts(combat.ally_turn(s, d, bram))
    assert "→ Goblin Warrior" in out and not s.encounter.readied


def test_focus_goes_for_the_named_enemy_and_ends_when_it_falls():
    s, d, bram = bram_fight("goblin", "goblin")
    assert "No enemy called" in texts(combat.companion_order(s, "bram", "focus", "dragon"))
    combat.companion_order(s, "bram", "focus", "goblin warrior 2")
    out = texts(combat.ally_turn(s, d, bram))
    assert "→ Goblin Warrior 2 ·" in out
    s.encounter.enemies()[1].hp, s.encounter.enemies()[1].status = 0, "dead"
    out = texts(combat.ally_turn(s, d, bram))
    assert "fights as they like now" in out and s.companions[0].order == ""


def test_focus_on_an_enemy_out_of_reach_says_so_and_fights_who_they_can():
    s, d, bram = bram_fight("goblin", {"kind": "wolf", "range": "far"})
    bram.attacks = [x for x in bram.attacks if not x.get("ranged")]  # (no crossbow: the mace only)
    combat.companion_order(s, "bram", "focus", "wolf")
    out = texts(combat.ally_turn(s, d, bram))
    assert "can't reach Wolf" in out and "→ Goblin Warrior" in out


def test_guarding_the_hero_they_go_for_whoever_attacked_them():
    s, d, bram = bram_fight("goblin", "goblin")
    combat.companion_order(s, "bram", "guard")
    s.encounter.hit_hero = s.encounter.enemies()[1].id
    assert "→ Goblin Warrior 2 ·" in texts(combat.ally_turn(s, d, bram))


def test_a_monster_attacking_the_hero_is_remembered():
    s, d, _ = bram_fight("goblin")
    g = s.encounter.enemies()[0]
    combat._monster_attack(s, d, g, g.melee_attack)
    assert s.encounter.hit_hero == g.id


def test_staying_back_they_dont_fight_and_enemies_leave_them_be_unless_nobody_else_is_left():
    s, d, bram = bram_fight("goblin")
    combat.companion_order(s, "bram", "back")
    out = texts(combat.ally_turn(s, d, bram))
    assert "stays back" in out and "→" not in out
    g = s.encounter.enemies()[0]
    assert all(combat._pick_victim(s, Dice(Scripted([n])), g) is None for n in (1, 2))
    s.character.hp = 0
    assert combat._pick_victim(s, Dice(Scripted([1])), g) is bram


def test_the_gm_gives_orders_too_and_all_of_them_at_once():
    s, d, _ = bram_fight("goblin")
    gm_tools.dispatch(s, d, "companion", {"action": "order", "name": "Bram", "order": "focus",
                                          "target": "goblin warrior"})
    assert (s.companions[0].order, s.companions[0].target) == ("focus", "Goblin Warrior")
    gm_tools.dispatch(s, d, "companion", {"action": "order", "name": "all", "order": "guard"})
    assert s.companions[0].order == "guard"


def test_a_focus_order_ends_with_the_fight_but_others_last():
    s, _, _ = bram_fight("goblin")
    combat.companion_order(s, "bram", "focus", "goblin")
    combat.end_combat(s, "victory")
    assert s.companions[0].order == ""
    s, _, _ = bram_fight("goblin")
    combat.companion_order(s, "bram", "hold")
    combat.end_combat(s, "victory")
    assert s.companions[0].order == "hold"


def test_giving_an_order_takes_no_action():
    s, _, _ = bram_fight("goblin", faces=(20, 1) + (15,) * 60)
    assert s.encounter.is_player_turn
    say(s, "/order bram hold")
    assert not s.encounter.action_used and not s.encounter.bonus_used and s.encounter.is_player_turn


def test_an_order_to_a_downed_companion_says_it_waits_for_them():
    s, _, bram = bram_fight("goblin")
    bram.hp = 0
    out = texts(combat.companion_order(s, "bram", "back"))
    assert "they're back on their feet" in out and s.companions[0].order == "back"

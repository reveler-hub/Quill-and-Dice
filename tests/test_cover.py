"""Cover (2024): half +2, three-quarters +5 to AC and DEX saves, against attacks and effects from out of reach.
Someone who comes within reach has got round it."""

from rich.text import Text

from quill import combat, gm_tools
from quill.character import premade
from quill.dice import Dice
from quill.gm import SYSTEM_PROMPT
from quill.state import GameState
from tests.test_engine import Scripted


def fight(enemies, faces=(), cls="cleric"):
    s = GameState(premade(cls), location="Rowan's shop")
    d = Dice(Scripted([10, 1, *faces]))  # (initiative: the hero first)
    gm, _ = gm_tools.dispatch(s, d, "start_combat", {"enemies": enemies})
    assert not gm.startswith("error"), gm
    assert s.encounter.is_player_turn
    return s, d


def plain(events):
    return [Text.from_markup(e.text).plain for e in events if e.text]


def test_ducking_behind_crates_on_the_move_gives_cover_until_the_next_move():
    s, d = fight([{"kind": "bandit", "name": "Rowan"}])
    _, events = gm_tools.dispatch(s, d, "move_player", {"to": "far", "cover": "half"})
    assert s.encounter.player_cover == "half"
    assert any("You're in half cover: +2 AC and DEX saves against enemies out of reach." in t for t in plain(events))
    assert "the player is in half cover" in s.summary_for_gm()
    s.encounter.moves_left = 1
    _, events = gm_tools.dispatch(s, d, "move_player", {"to": "far"})  # (along the wall: out of the crates)
    assert s.encounter.player_cover == "" and "You're out of cover." in plain(events)


def test_cover_turns_a_hit_into_a_miss_only_from_out_of_reach():
    s, d = fight([{"kind": "bandit", "name": "Rowan", "range": "far"}])
    ac = s.character.ac
    combat.set_cover(s, "player", "half")
    rowan = s.encounter.find("Rowan")
    bolt = next(a for a in rowan.attacks if a.get("ranged"))
    d.rng.faces = [ac - bolt["bonus"] + 1]  # (hits the hero's own AC by 1)
    events = combat._monster_attack(s, d, rowan, bolt)
    assert f"vs your AC {ac + 2}" in plain(events)[0] and "MISS" in plain(events)[0]
    assert "you're behind half cover: +2 AC" in plain(events)[0]
    rowan.range = "close"  # (they came round the crates)
    blade = next(a for a in rowan.attacks if not a.get("ranged"))
    d.rng.faces = [ac - blade["bonus"] + 1, 1]
    events = combat._monster_attack(s, d, rowan, blade)
    assert f"vs your AC {ac} " in plain(events)[0] and "HIT" in plain(events)[0]


def test_an_enemy_in_cover_is_harder_to_hit_until_you_walk_up_to_them():
    s, d = fight([{"kind": "bandit", "name": "Archer", "range": "far", "cover": "three-quarters"}], cls="ranger")
    archer = s.encounter.find("Archer")
    assert archer.cover == "three-quarters" and "Archer (unhurt, far, three-quarters cover)" in s.summary_for_gm()
    d.rng.faces = [10, 1, 1, 1]
    events = combat.player_attack(s, d, "Archer", "longbow")
    assert f"vs AC {archer.ac + 5} (three-quarters cover +5)" in plain(events)[0]
    s.encounter.moves_left = 1
    combat.move_player(s, d, "close", "Archer")
    assert archer.cover == "" and archer.range == "close"


def test_cover_helps_dex_saves_but_not_against_sacred_flame():
    s, d = fight([{"kind": "bandit", "name": "Rowan", "range": "far"}])
    rowan = s.encounter.find("Rowan")
    combat.set_cover(s, "Rowan", "half", "behind the counter")
    ev, _ = combat._monster_save(d, rowan, "DEX", 30, cover=True)
    assert "(half cover +2)" in Text.from_markup(ev.text).plain
    ev, _ = combat._monster_save(d, rowan, "DEX", 30)
    assert "cover" not in Text.from_markup(ev.text).plain
    events = combat.cast_spell(s, d, "sacred flame", "Rowan")
    assert not any("cover" in t for t in plain(events))


def test_the_gm_can_set_and_clear_cover_but_not_for_someone_in_reach():
    s, d = fight([{"kind": "bandit", "name": "Rowan"}])
    gm, _ = gm_tools.dispatch(s, d, "set_cover", {"who": "Rowan", "cover": "half"})
    assert gm.startswith("error") and "within the player's reach" in gm
    _, events = gm_tools.dispatch(s, d, "set_cover", {"who": "player", "cover": "half", "where": "behind the counter"})
    assert s.encounter.player_cover == "half" and "behind the counter" in plain(events)[0]
    gm_tools.dispatch(s, d, "set_cover", {"who": "player", "cover": "none"})
    assert s.encounter.player_cover == ""
    assert "Ducking behind cover is part of a move, not the Hide action" in SYSTEM_PROMPT


def test_the_heros_panel_shows_their_cover():
    import asyncio

    from textual.app import App
    from textual.widgets import Static

    from quill.tui import app as appmod
    s, _ = fight([{"kind": "bandit", "name": "Rowan", "range": "far"}])
    combat.set_cover(s, "player", "three-quarters")

    class Panel(App):
        def compose(self):
            yield appmod.CharacterSheet(s)

    async def rows():
        app = Panel()
        async with app.run_test():
            return [str(w.render()) for w in app.query(Static)]

    assert any("Three-quarters cover" in r and "+5 AC" in r for r in asyncio.run(rows()))


def test_a_wand_of_the_war_mage_ignores_half_cover_for_spell_attacks():
    s, d = fight([{"kind": "bandit", "name": "Archer", "range": "far", "cover": "half"}], cls="wizard")
    archer = s.encounter.find("Archer")
    d.rng.faces = [10, 1, 1, 1]
    events = combat.cast_spell(s, d, "fire bolt", ["Archer"])
    assert f"vs AC {archer.ac + 2} (half cover +2)" in " ".join(plain(events))
    s.character.add_item("wand of the war mage (+1)")
    s.character.attuned.append("wand of the war mage (+1)")
    d.rng.faces = [10, 1, 1, 1]
    s.encounter.action_used = False
    events = combat.cast_spell(s, d, "fire bolt", ["Archer"])
    assert f"vs AC {archer.ac} (half cover ignored: Wand of the War Mage)" in " ".join(plain(events))
    archer.cover = "three-quarters"  # (it ignores only half cover)
    s.encounter.action_used = False
    d.rng.faces = [10, 1, 1, 1]
    assert f"vs AC {archer.ac + 5} (three-quarters cover +5)" in " ".join(plain(combat.cast_spell(s, d, "fire bolt",
                                                                                                   ["Archer"])))

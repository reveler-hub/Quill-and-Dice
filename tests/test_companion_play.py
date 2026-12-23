"""Playing a companion's turns yourself (/control bram): the fight waits on their turn for /attack, /ready or
/end, as it does for the hero's."""

from quill import combat, commands, gm_tools
from quill.state import GameState
from tests.test_companions import with_bram
from tests.test_tactics import texts


def played_fight(*foes, faces=(20, 10, 1) + (15,) * 80):
    """Thalia first, then Bram (played by the player), then the enemies."""
    s, d = with_bram(*faces)
    commands.handle(s, d, "/control bram")
    combat.start_combat(s, d, [f if isinstance(f, dict) else {"kind": f} for f in foes])
    return s, d


def run(s, d, line):
    return texts(commands.handle(s, d, line).events)


def test_the_fight_waits_on_a_played_companions_turn():
    s, d = played_fight("goblin")
    assert s.encounter.is_player_turn
    out = run(s, d, "/end")
    assert "Bram Holloway's turn!" in out and s.encounter.playing and not s.encounter.is_player_turn
    assert "→" not in out.split("Bram Holloway's turn!")[1]  # (the game didn't play them)
    assert "It's Bram Holloway's turn" in run(s, d, "/dodge")
    assert "played by the player" in s.summary_for_gm()


def test_attacking_with_a_named_attack_then_ending_the_turn():
    s, d = played_fight("goblin")
    run(s, d, "/end")
    out = run(s, d, "/attack goblin with mace")
    assert "Bram Holloway[/] → Goblin Warrior · Mace" in out and "That's Bram Holloway's attacks" in out
    assert "no attacks left" in run(s, d, "/attack goblin")
    out = run(s, d, "/end")
    assert not s.encounter or s.encounter.is_player_turn or "Goblin" in out
    assert not s.encounter or not s.encounter.playing


def test_out_of_reach_and_unknown_attacks_are_refused():
    s, d = played_fight({"kind": "wolf", "range": "far"})
    run(s, d, "/end")
    assert "out of reach" in run(s, d, "/attack wolf with mace")
    assert "no attack called" in run(s, d, "/attack wolf with fireball")
    assert "Heavy Crossbow" in run(s, d, "/attack wolf")  # (the one that reaches)


def test_ready_then_the_enemy_walks_into_it():
    s, d = played_fight({"kind": "wolf", "range": "far"})
    run(s, d, "/end")
    out = run(s, d, "/ready")
    assert "readies their Mace" in out
    out = run(s, d, "/end")
    assert "was waiting for it" in out


def test_control_off_gives_their_turns_back_to_the_game():
    s, d = played_fight("goblin")
    assert "you play" in run(s, d, "/control")
    run(s, d, "/control bram off")
    assert not s.companions[0].played
    out = run(s, d, "/end")
    assert "Bram Holloway[/] →" in out and not (s.encounter and s.encounter.playing)


def test_the_gm_plays_the_companion_from_the_players_words():
    s, d = played_fight("goblin")
    run(s, d, "/end")
    _, ev = gm_tools.dispatch(s, d, "companion", {"action": "attack", "name": "Bram", "target": "goblin"})
    assert "Bram Holloway[/] → Goblin Warrior" in texts(ev)
    _, ev = gm_tools.dispatch(s, d, "companion", {"action": "end_turn", "name": "Bram"})
    assert not s.encounter or not s.encounter.playing
    s2, d2 = with_bram()
    gm_tools.dispatch(s2, d2, "companion", {"action": "play", "name": "Bram"})
    assert s2.companions[0].played
    _, ev = gm_tools.dispatch(s2, d2, "companion", {"action": "attack", "name": "Bram"})
    assert "isn't Bram's turn" in texts(ev)


def test_a_played_companion_who_cant_act_is_skipped_and_it_saves(tmp_path):
    s, d = played_fight("goblin")
    s.encounter.allies()[0].conditions.append("stunned")
    out = run(s, d, "/end")
    assert "can't act" in out and not s.encounter.playing
    s, d = played_fight("goblin")
    run(s, d, "/end")
    back = GameState.load(s.save(tmp_path / "save.json"))
    assert back.encounter.playing == s.encounter.playing and back.companions[0].played

"""Only the GM's own people join or fight: when the GM puts someone on the People list it says whether the player
brought them in (from_player), and anyone from the hero's backstory counts too. They stay story only."""

from quill import commands, gm_tools
from quill.character import name_key, premade
from quill.dice import Dice
from quill.state import NPC, GameState


def game(backstory=""):
    hero = premade()
    hero.backstory = backstory
    hero.remember_backstory_names()
    return GameState(hero, location="Road"), Dice()


def meet(s, d, name, from_player=False, **more):
    return gm_tools.dispatch(s, d, "meet_person", {"name": name, "pronouns": "he/him", "already_described": True,
                                                   "from_player": from_player, **more})


def join(s, d, name):
    return gm_tools.dispatch(s, d, "companion", {"action": "join", "name": name, "kind": "tough"})


def fight(s, d, **enemy):
    return gm_tools.dispatch(s, d, "start_combat", {"enemies": [{"kind": "bandit", **enemy}]})


def test_a_new_person_needs_the_gm_to_say_where_they_came_from():
    s, d = game()
    summary, _ = gm_tools.dispatch(s, d, "meet_person", {"name": "Mara", "pronouns": "she/her",
                                                         "already_described": True})
    assert summary.startswith("error") and "from_player" in summary and s.npcs == []
    summary, _ = gm_tools.dispatch(s, d, "set_attitude", {"name": "Mara", "attitude": "friendly", "why": "x"})
    assert summary.startswith("error") and s.npcs == []
    meet(s, d, "Mara")
    assert gm_tools.dispatch(s, d, "meet_person", {"name": "Mara", "already_described": True})[0]  # (known: fine)


def test_someone_from_the_gms_world_can_join_once_met():
    s, d = game()
    summary, _ = join(s, d, "Mara")
    assert summary.startswith("error") and "meet_person" in summary and s.companions == []
    meet(s, d, "Mara Venn")
    join(s, d, "Mara")  # (her first name is enough)
    assert [c.name for c in s.companions] == ["Mara"]


def test_someone_the_player_brought_in_never_joins_or_fights():
    s, d = game()
    meet(s, d, "Brannoc", from_player=True)
    assert s.person("Brannoc").player_named
    for name in ("Brannoc", "Sir Brannoc", "brannoc"):
        summary, events = join(s, d, name)
        assert summary.startswith("error") and "never join" in events[0].text
    for enemy in ({"person": "Brannoc"}, {"name": "Brannoc the Ox"}):
        summary, _ = fight(s, d, **enemy)
        assert summary.startswith("error") and "can't be fought" in summary and not s.encounter
    assert s.companions == []


def test_backstory_people_stay_story_only_even_after_the_backstory_is_cleared():
    s, d = game("I grew up beside my old friend Corwin, a hedge wizard who knows a fire spell.")
    assert "corwin" in s.character.backstory_names
    commands.handle(s, d, "/backstory clear")
    assert s.character.backstory == "" and "corwin" in s.character.backstory_names
    meet(s, d, "Corwin")  # (the GM says he's from its world: the backstory still counts)
    assert s.person("Corwin").player_named
    assert join(s, d, "Corwin")[0].startswith("error") and s.companions == []
    assert fight(s, d, name="Corwin")[0].startswith("error") and not s.encounter


def test_ordinary_words_the_player_says_dont_block_the_gms_people():
    s, d = game()
    commands.handle(s, d, "I look for a blacksmith, and I hope Will is around.")
    meet(s, d, "the blacksmith")
    meet(s, d, "Ash Venner", was="the blacksmith")
    meet(s, d, "Will")
    join(s, d, "Ash Venner")
    join(s, d, "Will")
    assert [c.name for c in s.companions] == ["Ash Venner", "Will"]


def test_a_stranger_renamed_into_the_players_friend_is_marked():
    s, d = game()
    meet(s, d, "the hooded stranger")
    meet(s, d, "Liss", was="the hooded stranger", from_player=True)
    assert s.person("Liss").player_named and join(s, d, "Liss")[0].startswith("error")


def test_dead_betrayed_or_hostile_people_dont_join():
    s, d = game()
    s.npcs += [NPC("Oskar", dead=True), NPC("Wenna", "indifferent", betrayed=True), NPC("Kael", "hostile")]
    for name, why in (("Oskar", "dead"), ("Wenna", "betrayed"), ("Kael", "Hostile")):
        summary, _ = join(s, d, name)
        assert summary.startswith("error") and why in summary
    gm_tools.dispatch(s, d, "set_attitude", {"name": "Kael", "attitude": "indifferent", "why": "you spared him"})
    join(s, d, "Kael")  # (a beaten foe who's had a change of heart)
    assert [c.name for c in s.companions] == ["Kael"]


def test_merging_two_entries_keeps_what_is_kept_for_good():
    s, d = game()
    s.npcs += [NPC("Oskar", dead=True, betrayed=True), NPC("Brannoc", player_named=True), NPC("the hooded stranger")]
    gm_tools.dispatch(s, d, "set_attitude", {"name": "Oskar", "was": "the hooded stranger", "attitude": "friendly",
                                             "why": "he survived"})
    oskar = s.person("Oskar")
    assert oskar is None or oskar.dead  # (refused, or merged and still dead)
    s.npcs.append(NPC("a cloaked knight"))
    meet(s, d, "Brannoc", was="a cloaked knight")
    assert s.person("Brannoc").player_named


def test_kept_in_the_save(tmp_path):
    s, d = game("Taught by Corwin.")
    meet(s, d, "Brannoc", from_player=True)
    loaded = GameState.load(s.save(tmp_path / "save.json"))
    assert loaded.person("Brannoc").player_named and "corwin" in loaded.character.backstory_names
    old = s.to_dict()
    old["npcs"][0].pop("player_named")
    del old["character"]["backstory_names"]
    back = GameState.from_dict(old)  # saves from before this still load
    assert not back.person("Brannoc").player_named and "corwin" in back.character.backstory_names


def test_names_are_known_by_their_first_proper_name():
    assert [name_key(n) for n in ("Old Hob", "Sir Brannoc of Hale", "Ser Aldric", "Elder Maren", "the miller's son")] \
        == ["hob", "brannoc", "aldric", "maren", "miller's son"]

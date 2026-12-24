"""Story files: a written adventure for a new hero, read from plain text, checked, set up for real (place, time,
quest, people, the mysteries' secret answers), sent to the GM as <story>, and ended as its End section says."""

import pytest
from rich.text import Text

from quill import commands, gm_tools, stories
from quill.character import premade
from quill.dice import Dice
from quill.fit import clean_history
from quill.gm import STORY_OPENING, opening_prompt, user_blocks
from quill.state import GameState
from quill.tui.app import DungeonApp
from tests.test_engine import Scripted
from tests.test_tui import check, keys, name_hero, run, type_command

BELL = (stories.Path(stories.__file__).parent / "data" / "stories" / "the-drowned-bell.md").read_text()
END = ("## End\nKeep Going = {} (if true, once the main story is over the GM will make up new ones)\n"
       "Stop Adventure = {} (if true, the GM will write a closing scene)\n")


@pytest.fixture
def saves(tmp_path, monkeypatch):
    from quill import state as st
    from quill.gm import GameMaster
    from quill.tui import app as appmod
    folder = tmp_path / "saves"
    monkeypatch.setattr(st, "SAVE_DIR", folder)
    monkeypatch.setattr(appmod, "SAVE_DIR", folder)
    monkeypatch.setattr(appmod, "make_game_master", lambda s, d: GameMaster(s, d, client=None))  # stay offline
    return folder


def small(end=None, extra=""):
    end = END.format("false", "true") if end is None else end
    return (f"# The Lost Cat\nFind the miller's cat.\nLevels: 1\n\n## Start\nPlace: Oakford mill\nTime: Morning\n\n"
            f"## People\n- Wenna, the miller (she/her): hostile. Shouts a lot.\n\n## Quest: Find the cat\n"
            f"1. Search the barn.\n{extra}\n{end}")


def bell_game(*faces):
    story, problems = stories.parse(BELL, "the-drowned-bell.md")
    assert not problems
    s = GameState(premade())
    stories.begin(s, story, Dice(Scripted(list(faces) or [1])))
    return s


def test_the_drowned_bell_reads_with_no_problems():
    story, problems = stories.parse(BELL)
    assert problems == [] and story.title == "The Drowned Bell" and story.levels == (1, 3)
    assert story.place == "Millbrook, a fishing village beside Greywater Lake" and story.time == 18 * 60
    assert story.quest == "Silence the Drowned Bell" and story.stop and not story.keep_going
    assert [(p.name, p.attitude, p.pronouns) for p in story.people][:2] == [("Hesk", "friendly", "he/him"),
                                                                           ("Old Marra", "hostile", "she/her")]
    assert story.mysteries[0][0] == "Why does the bell ring?" and len(story.mysteries[0][1]) == 3
    assert "## Places" in story.guide and "## Fights" in story.guide
    assert "Mysteries" not in story.guide and "Old Fen" not in story.guide  # (only the picked answer goes)
    assert "Keep Going" not in story.guide


def test_exactly_one_ending_must_be_true():
    assert stories.parse(small())[1] == []
    assert stories.parse(small(END.format("true", "false")))[1] == []
    both = stories.parse(small(END.format("true", "true")))[1]
    assert both == ["End: Keep Going and Stop Adventure are both true. Edit the file so just one is true."]
    neither = stories.parse(small(END.format("false", "false")))[1]
    assert neither == ["End: Keep Going and Stop Adventure are both false. Edit the file so one of them is true."]
    assert "needs an ## End section" in stories.parse(small(end=""))[1][0]


def test_monsters_must_be_real_and_treasure_must_suit_the_levels():
    fights = "## Fights\n- Barn: 3 zombis, two giant rats and a goblin boss (the leader) by the door.\n"
    loot = "## Treasure\n- Loft: a staff of power.\n- Mill: a silver locket and 5 GP.\n- Shelf: a potion of healing.\n"
    problems = stories.parse(small(extra=fights + loot))[1]
    assert problems == ['Fights: the game doesn\'t know a monster called "zombis". Did you mean zombie?',
                        ('Treasure: "staff of power" is a very rare magic item, too rare for a story for level 1 '
                         "(rare ones from level 5, very rare from 11, legendary from 17).")]
    assert "first line" in stories.parse("Just some words\n" + END.format("true", "false"))[1][0]
    assert "## Start section" in " ".join(stories.parse("# Nowhere\n\n" + END.format("true", "false"))[1])


def test_a_story_sets_up_the_place_time_quest_and_a_secret_answer():
    s = bell_game(3)  # (the d3 for the mystery: the third answer)
    assert s.location == "Millbrook, a fishing village beside Greywater Lake" and s.minutes == 18 * 60
    assert [q.title for q in s.quests] == ["Silence the Drowned Bell"] and s.npcs == []
    assert s.story["mysteries"][0]["answer"].startswith("Marra rings it herself")
    assert bell_game(1).story["mysteries"][0]["answer"].startswith("The drowned bell-ringer")
    loaded = GameState.from_dict(s.to_dict())
    assert loaded.story == s.story and opening_prompt(loaded) == STORY_OPENING
    assert opening_prompt(GameState(premade())) != STORY_OPENING  # (a random adventure starts as before)


def test_the_gm_gets_the_guide_and_the_answer_and_the_player_never_does():
    s = bell_game(2)
    text = stories.gm_text(s)
    assert "The Drowned Bell" in text and "## Places" in text and "Answer: Brother Aldric leads a small cult" in text
    assert "Old Fen" not in text and "stolen church silver" not in text  # (the answers not picked aren't sent)
    assert "People who haven't appeared yet" in text and "Old Marra (hostile)" in text
    assert "write a closing scene" in text and "never force them" in text
    shown = Text.from_markup(commands.handle(s, Dice(), "/story").events[0].text).plain
    assert "The Drowned Bell" in shown and "closing scene" in shown and "Aldric" not in shown
    assert str(stories.FOLDER) in shown  # (where to write your own)
    assert "random adventure" in Text.from_markup(commands.handle(GameState(premade()), Dice(),
                                                                "/story").events[0].text).plain


def test_the_story_block_is_sent_when_it_changes_and_kept_in_a_save():
    s = bell_game(1)
    blocks, sent = user_blocks(s, None, "I look around", None)
    tags = [b["text"].split(">")[0] for b in blocks]
    assert tags == ["<sheet", "<story", "<state", "<player"]
    blocks, sent = user_blocks(s, sent, "I order a drink", None)
    assert not any(b["text"].startswith("<story>") for b in blocks)  # (unchanged: not sent again)
    gm_tools.dispatch(s, Dice(), "meet_person", {"name": "Hesk", "from_player": False, "already_described": False})
    blocks, sent = user_blocks(s, sent, "Hello Hesk", None)
    story = next(b["text"] for b in blocks if b["text"].startswith("<story>"))
    assert "Hesk (friendly)" not in story  # (he's met now)
    history = [{"role": "user", "content": blocks}, {"role": "assistant", "content": [{"type": "text", "text": "Hi"}]}]
    assert clean_history(history)[0]["content"] == blocks  # (a save keeps the game's own <story> block as it is)


def test_written_people_join_with_their_attitude_and_pronouns():
    s = bell_game(1)
    text, _ = gm_tools.dispatch(s, Dice(), "meet_person", {"name": "Old Marra", "from_player": False,
                                                           "pronouns": "he/him", "already_described": False})
    marra = s.person("Old Marra")
    assert marra.attitude == "hostile" and marra.pronouns == "she/her" and "as the story has them" in text
    gm_tools.dispatch(s, Dice(), "meet_person", {"name": "Hesk the innkeeper", "from_player": False,
                                                 "already_described": True, "pronouns": "he/him"})
    assert s.person("Hesk the innkeeper").attitude == "friendly"
    gm_tools.dispatch(s, Dice(Scripted([1])), "meet_person", {"name": "A fisherman", "from_player": False,
                                                              "already_described": False})
    assert s.person("A fisherman").attitude == "indifferent"  # (not from the story: as before)


def test_the_story_ends_only_once_its_quest_is_done():
    s = bell_game(1)
    text, _ = gm_tools.dispatch(s, Dice(), "story", {"action": "finished"})
    assert text.startswith("error:") and "still active" in text and not s.story["over"]
    gm_tools.dispatch(s, Dice(), "update_quest", {"title": "Silence the Drowned Bell", "status": "completed"})
    text, events = gm_tools.dispatch(s, Dice(), "story", {"action": "finished"})
    assert s.story["over"] and stories.over(s) and "closing scene now" in text
    assert "The End." in events[0].text and "/newgame" in events[0].text
    assert "The adventure has ended" in stories.gm_text(s)
    keep = GameState(premade())
    stories.begin(keep, stories.parse(small(END.format("true", "false")))[0], Dice())
    gm_tools.dispatch(keep, Dice(), "update_quest", {"title": "Find the cat", "status": "failed"})
    text, _ = gm_tools.dispatch(keep, Dice(), "story", {"action": "finished"})
    assert keep.story["over"] and not stories.over(keep) and "carry on" in text
    assert "make up new adventures" in stories.gm_text(keep)
    assert gm_tools.dispatch(GameState(premade()), Dice(), "story", {"action": "finished"})[0].startswith("error:")


def test_the_gm_decides_a_mystery_written_without_answers():
    s = GameState(premade())
    stories.begin(s, stories.parse(small(extra="## Mysteries\nWho took the cat?\n"))[0], Dice())
    assert "Not decided yet" in stories.gm_text(s)
    text, _ = gm_tools.dispatch(s, Dice(), "story", {"action": "decide", "question": "Who took the cat?",
                                                     "answer": "The miller's own son, to sell it."})
    assert "Keep it true" in text and "Answer: The miller's own son" in stories.gm_text(s)
    again, _ = gm_tools.dispatch(s, Dice(), "story", {"action": "decide", "question": "Who took the cat?",
                                                      "answer": "A fox."})
    assert again.startswith("error:") and "decided already" in again
    assert s.story["mysteries"][0]["answer"] == "The miller's own son, to sell it."


def test_a_hand_edited_story_in_a_save_is_checked():
    s = bell_game(1)
    d = s.to_dict()
    d["story"]["people"].append({"name": 5})
    d["story"]["people"][0]["attitude"] = "adoring"
    d["story"]["end"] = "forever"
    loaded = GameState.from_dict(d).story
    assert len(loaded["people"]) == 4 and loaded["people"][0]["attitude"] == "indifferent"
    assert loaded["end"] == "keep going"
    d["story"] = {"title": ["not text"]}
    assert GameState.from_dict(d).story == {}


def test_a_new_hero_picks_a_story_first(saves, monkeypatch):
    monkeypatch.setattr(stories, "EXAMPLES", stories.Path(stories.__file__).parent / "data" / "stories")
    stories.make_folder()  # (the first time: with the example)
    (stories.FOLDER / "broken.md").write_text(small(END.format("false", "false")))
    seen = []
    app = DungeonApp()
    run(app, [check(lambda a: seen.append((a.screen.title_text, a.screen.body, a.screen.options))),
              keys("2"),  # The Drowned Bell
              check(lambda a: seen.append(a.screen.title_text)),
              keys("1"), name_hero("Ada Reed"), keys("2")])  # (a ready-made hero; she/her)
    title, body, options = seen[0]
    assert title == "📖 Choose a story" and options[:2] == ["A random adventure", "The Drowned Bell"]
    assert "The Drowned Bell (levels 1–3): A bell rings at night" in body
    assert "✗ broken.md can't be played yet: End: Keep Going and Stop Adventure are both false" in body
    assert str(stories.FOLDER) in body and (stories.FOLDER / stories.HOW_TO).exists()
    assert seen[1] == "⚔ Choose your hero"
    assert app.state.character.name == "Ada Reed" and app.state.story["title"] == "The Drowned Bell"
    assert app.state.location.startswith("Millbrook") and app.state.quests[0].title == "Silence the Drowned Bell"


def test_after_the_closing_scene_the_story_takes_no_more_turns(saves):
    s = bell_game(1)
    s.story["over"] = True
    app = DungeonApp(state=s)
    seen = []
    run(app, [type_command("I go fishing"),
              check(lambda a: seen.extend(str(w.render()) for w in a.query_one("#story").children))])
    shown = [Text.from_markup(e["text"]).plain for e in app.state.log]
    assert not any("I go fishing" in t for t in shown)  # (never sent to the GM)
    assert any("is over, so the story takes no more turns" in t for t in seen)


def test_a_new_stories_folder_gets_the_example_once(monkeypatch):
    """The Drowned Bell is an example in the player's own stories folder, to play, read and copy: put there when the
    folder is made, and never again, so one the player deletes stays deleted."""
    monkeypatch.setattr(stories, "EXAMPLES", stories.Path(stories.__file__).parent / "data" / "stories")
    assert not stories.FOLDER.exists()
    assert [f.path.name for f in stories.found()] == ["the-drowned-bell.md"]  # (found() makes the folder)
    example = stories.FOLDER / "the-drowned-bell.md"
    assert example.read_text() == BELL and (stories.FOLDER / stories.HOW_TO).exists()
    example.unlink()
    assert stories.found() == [] and not example.exists()  # (deleted: not put back)

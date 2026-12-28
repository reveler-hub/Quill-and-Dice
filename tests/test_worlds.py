"""Settings: a whole world written in plain text (a folder of Markdown files), read, checked, and played with its
own names ("Ranger = Hunter" shows Hunter and plays as a ranger) while the rules underneath stay the D&D ones."""

import shutil
from pathlib import Path

from quill import gm_tools, naming, worlds
from quill.character import premade
from quill.dice import Dice
from quill.rules import titled
from quill.state import GameState
from tests.test_engine import Scripted

MARCHES = Path(__file__).parent / "data" / "settings" / "The Grey Marches"


def marches(tmp_path=None, **files):
    """The test setting (a copy, with any file replaced: files={"monsters.md": "..."})."""
    if not files:
        return worlds.read(MARCHES)
    folder = tmp_path / "The Grey Marches"
    shutil.copytree(MARCHES, folder)
    for name, text in files.items():
        (folder / name.replace("_", ".")).write_text(text)
    return worlds.read(folder)


def in_marches(ch=None):
    world, problems = marches()
    assert problems == []
    s = GameState(ch or premade())
    worlds.begin(s, world)
    return s


def test_the_grey_marches_reads_with_no_problems():
    world, problems = marches()
    assert problems == [] and world.title == "The Grey Marches"
    assert world.blurb.startswith("A land of fog and old graves")
    assert "## The world" in world.guide and "## Tone" in world.guide and "Money" not in world.guide
    shown = {(r.kind, r.old): r.new for r in world.renames}
    assert shown[("class", "ranger")] == "Hunter" and shown[("monster", "wolf")] == "Fog wolf"
    assert shown[("species", "elf (wood elf)")] == "Fae-touched" and world.lineages == {"elf": ["wood elf"]}
    assert shown[("gear", "leather")] == "Waxed long coat" and shown[("spell", "chill touch")] == "Grave Chill"
    assert world.money == {"gp": "Crowns", "sp": "Shillings", "cp": "Pennies"}
    assert "druid" in world.removed["class"] and "dragonborn" in world.removed["species"]
    assert "fireball" in world.removed["spell"] and "carpet of flying" in world.removed["gear"]
    assert "adult red dragon" in world.removed["monster"] and "hill giant" in world.removed["monster"]
    mara = world.heroes[0]
    assert (mara.name, mara.cls, mara.species, mara.background, mara.pronouns) == (
        "Mara Vell", "ranger", "human", "criminal", "she/her")
    assert mara.abilities["DEX"] == 15 and mara.backstory.startswith("Spent ten years")


def test_a_wrong_name_says_what_it_might_be(tmp_path):
    _, problems = marches(tmp_path, monsters_md="# Monsters\n## Renamed\n- Wolff = Fog wolf\n"
                                               "## Not in this world\n- all robots\n")
    assert any('a monster called "Wolff". Did you mean wolf' in p for p in problems)
    assert any('"all robots"' in p for p in problems)
    _, problems = marches(tmp_path / "2", gear_md="- Flying Carpet = Rug\n")
    assert any("Did you mean carpet of flying?" in p for p in problems)


def test_names_that_would_muddle_the_game_are_problems(tmp_path):
    _, problems = marches(tmp_path, monsters_md="- Wolf = Dire Wolf\n")
    assert any("already the name of another monster" in p for p in problems)
    _, problems = marches(tmp_path / "2", monsters_md="- Wolf = Grey one\n- Dire Wolf = Grey one\n")
    assert any("new name of both wolf and dire wolf" in p for p in problems)
    _, problems = marches(tmp_path / "3", spells_md="- Light = Glow\n- Light = Shine\n")
    assert any("renamed twice" in p for p in problems)
    _, problems = marches(tmp_path / "4", world_md="# Somewhere\n## Money\n- Rubies = Gems\n")
    assert any("isn't a coin" in p for p in problems)


def test_a_ready_made_hero_must_be_fair(tmp_path):
    hero = ("## Ready-made heroes\n### Ser Bold\nSellsword, Marcher, Militia (he/him)\n"
            "Abilities: STR 18, DEX 15, CON 15, INT 10, WIS 14, CHA 8\n")
    heroes = (MARCHES / "heroes.md").read_text().split("## Ready-made heroes")[0] + hero
    _, problems = marches(tmp_path, heroes_md=heroes)
    assert any("15, 14, 13, 12, 10 and 8" in p for p in problems)
    druid = heroes.replace("Sellsword, Marcher", "Druid, Marcher").replace("STR 18, DEX 15, CON 15",
                                                                          "STR 13, DEX 15, CON 12")
    _, problems = marches(tmp_path / "2", heroes_md=druid)
    assert any("Not in this world" in p for p in problems)


def test_a_setting_needs_a_world_file(tmp_path):
    (tmp_path / "Empty").mkdir()
    world, problems = worlds.read(tmp_path / "Empty")
    assert world is None and "world.md" in problems[0]


def test_the_game_shows_the_worlds_names_and_keeps_the_dnd_rules():
    s = in_marches()  # (Thalia: a wood elf ranger)
    ch = s.character
    assert ch.cls == "ranger" and titled(ch.cls) == "Hunter"
    assert ch.summary_line.startswith("Fae-touched Hunter 3")
    assert titled("chill touch") == "Grave Chill" and titled("dagger") == "Hunting knife"
    assert titled("leather armor") == "Waxed long coat" and titled("dagger +1") == "Hunting knife +1"
    assert titled("goblin") == "Goblin"  # (not renamed: its D&D name)
    ch.copper = 1201
    assert ch.gold_str == "12 Crowns · 1 Penny"
    naming.use(None)  # (back in Fantasy, nothing is renamed)
    assert titled(ch.cls) == "Ranger" and ch.gold_str == "12 gp · 1 cp"


def test_the_gm_and_the_player_can_use_the_worlds_names():
    s = in_marches()
    gm_tools.dispatch(s, Dice(Scripted([10] * 10)), "start_combat", {"enemies": [{"kind": "fog wolf", "count": 2}]})
    wolves = list(s.encounter.enemies())
    assert [c.kind for c in wolves] == ["wolf", "wolf"] and wolves[0].name == "Fog wolf 1"
    s.encounter = None
    gm_tools.dispatch(s, Dice(), "change_inventory", {"item": "Hunting knife", "qty": 1, "reason": "found"})
    knife = s.character.find_item("dagger")
    assert knife and knife.name == "dagger" and titled(knife.name) == "Hunting knife"
    from quill.data import spells as S
    assert S.find("grave chill") == "chill touch" and S.find("chill touch") == "chill touch"


def test_a_game_keeps_its_setting_in_its_save(tmp_path):
    s = in_marches()
    s.save()
    naming.use(None)
    back = GameState.load(s.save_path())
    assert back.world["title"] == "The Grey Marches" and back.world["money"]["gp"] == "Crowns"
    worlds.use(back)
    assert titled("ranger") == "Hunter"
    s.world = {"title": "Odd", "renames": [{"kind": "spaceship", "old": "x", "new": "y"}, "junk"],
               "removed": {"class": ["druid", 3]}, "money": {"gp": 7}}
    s.save()
    odd = GameState.load(s.save_path())
    assert odd.world["renames"] == [] and odd.world["removed"] == {"class": ["druid"]} and odd.world["money"] == {}


def test_the_gm_gets_the_worlds_guide_names_and_what_isnt_in_it():
    s = in_marches()
    text = worlds.gm_text(s)
    assert "The Grey Marches" in text and "Church of the Last Candle" in text
    assert "- class: ranger = Hunter (tracks what comes out of the fog, for money.)" in text
    assert "- money: gp = Crowns" in text and "fireball" in text
    assert worlds.gm_text(GameState(premade())) == ""


def test_a_new_settings_folder_gets_the_examples_once(monkeypatch, tmp_path):
    monkeypatch.setattr(worlds, "EXAMPLES", Path(worlds.__file__).parent / "data" / "settings")
    every = worlds.found()
    assert [f.world.title for f in every] == ["Fantasy", "Solace Bay"] and not any(f.problems for f in every)
    assert (worlds.FOLDER / worlds.HOW_TO).exists()
    shutil.rmtree(worlds.FOLDER / "Fantasy")
    assert [f.world.title for f in worlds.found()] == ["Solace Bay"]  # (deleted: not put back)


def test_a_new_hero_picks_a_setting_then_a_story_then_a_hero(monkeypatch, tmp_path):
    """Setting is the world, story is what happens, and the hero is who's in it. Only stories written for the
    setting are offered (one that doesn't say is Fantasy's), and the setting's own ready-made heroes."""
    from quill import state as st
    from quill import stories
    from quill.gm import GameMaster
    from quill.tui import app as appmod
    from tests.test_tui import check, keys, name_hero, run
    monkeypatch.setattr(appmod, "make_game_master", lambda s, d: GameMaster(s, d, client=None))  # stay offline
    monkeypatch.setattr(st, "SAVE_DIR", tmp_path / "saves")
    monkeypatch.setattr(appmod, "SAVE_DIR", tmp_path / "saves")
    monkeypatch.setattr(worlds, "EXAMPLES", Path(worlds.__file__).parent / "data" / "settings")
    shutil.copytree(MARCHES, worlds.make_folder() / "The Grey Marches")
    stories.make_folder()
    bell = (Path(stories.__file__).parent / "data" / "stories" / "the-drowned-bell.md").read_text()
    (stories.FOLDER / "bell.md").write_text(bell)  # (a Fantasy story: says no setting)
    (stories.FOLDER / "fog.md").write_text(bell.replace("# The Drowned Bell", "# The Fog Bell\nSetting: The Grey "
                                                        "Marches (written for it)"))
    seen = []
    app = appmod.DungeonApp()
    run(app, [check(lambda a: seen.append((a.screen.title_text, a.screen.body, a.screen.options))),
              keys("3"),  # The Grey Marches
              check(lambda a: seen.append((a.screen.title_text, a.screen.options))),
              keys("1"),  # a random adventure
              check(lambda a: seen.append((a.screen.title_text, a.screen.body, a.screen.options))),
              keys("1"), name_hero("Mara Vell"), keys("2")])  # (she/her)
    title, body, options = seen[0]
    assert title == "🌍 Choose a setting" and options[:3] == ["Fantasy", "Solace Bay", "The Grey Marches"]
    assert "The Grey Marches: A land of fog and old graves" in body and str(worlds.FOLDER) in body
    assert seen[1] == ("📖 Choose a story", ["A random adventure", "The Fog Bell", "Cancel (start as Thalia Brightwind)"])
    title, body, options = seen[2]
    assert title == "⚔ Choose your hero" and options[0] == "Hunter: Mara Vell"
    assert "Marcher Hunter, Gravedigger. Spent ten years burying plague dead" in body
    s = app.state
    assert s.character.name == "Mara Vell" and s.character.cls == "ranger" and s.world["title"] == "The Grey Marches"
    assert titled(s.character.cls) == "Hunter" and "Crowns" in s.character.gold_str and not s.story


def test_a_setting_with_no_heroes_of_its_own_offers_the_games_that_fit(monkeypatch, tmp_path):
    from quill.tui import app as appmod
    heroes = (MARCHES / "heroes.md").read_text().split("## Ready-made heroes")[0]
    world, problems = marches(tmp_path, heroes_md=heroes)
    assert problems == [] and world.heroes == []
    app = appmod.DungeonApp()
    app._use_world(world)
    offered = {name: about for _cls, name, about, _make in app._heroes()}
    assert "Thalia Brightwind" in offered and offered["Thalia Brightwind"].startswith("Fae-touched Hunter. ")
    assert "Brakka Stonehide" not in offered  # (a goliath: not in this world)
    assert all("Druid" not in cls for cls, *_ in app._heroes())


def test_building_a_hero_offers_only_whats_in_the_world():
    from quill import creation
    in_marches()
    asked = []

    def ask(title, body, options):
        asked.append((title, body, options))
        want = {"⚔ Build your hero: class": "Hunter", "🧝 Species": "Fae-touched"}.get(title)
        return options.index(want) if want else 0

    c = {}
    assert creation._class(c, ask, None) and c["cls"] == "ranger"
    _title, body, options = asked[0]
    assert options[:-1] == ["Sellsword", "Hunter", "Cutpurse", "Scholar", "Candle-priest", "Hedge-witch"]
    assert "2. Hunter: tracks what comes out of the fog, for money." in body
    assert creation._species(c, ask, None) and (c["species"], c["lineage"]) == ("elf", "wood elf")  # (no question)
    assert asked[-1][2][:-1] == ["Fae-touched", "Hillfolk", "Marcher"]
    assert creation._background(c, ask, None) and asked[-1][2][:-1] == ["Novice of the Candle", "Gravedigger",
                                                                         "Archivist", "Militia"]


def test_whats_not_in_the_world_is_refused():
    s = in_marches()
    text, _ = gm_tools.dispatch(s, Dice(), "start_combat", {"enemies": [{"kind": "red dragon wyrmling"}]})
    assert text.startswith("error:") and "no Red Dragon Wyrmlings in this world" in text and not s.encounter
    text, _ = gm_tools.dispatch(s, Dice(), "change_inventory", {"item": "bag of holding", "qty": 1})
    assert text.startswith("error:") and "isn't in this world" in text and not s.character.find_item("bag of holding")
    text, _ = gm_tools.dispatch(s, Dice(), "change_inventory", {"item": "spell scroll (fireball)", "qty": 1})
    assert text.startswith("error:")
    from quill import spellbook
    wizard = in_marches(premade("wizard")).character
    assert "fireball" not in spellbook.choices(wizard, False)
    wizard.level = 5
    assert "fireball" not in spellbook.choices(wizard, False) and "lightning bolt" in spellbook.choices(wizard, False)


def test_the_setting_goes_to_the_gm_once_in_its_own_block():
    from quill.fit import clean_history
    from quill.gm import user_blocks
    s = in_marches()
    blocks, sent = user_blocks(s, None, "I look around", None)
    texts = [b["text"] for b in blocks]
    assert [t.split(">")[0] for t in texts] == ["<sheet", "<setting", "<state", "<player"]
    assert "Grave Chill" in texts[1] and "Hunter" in texts[0]  # (the sheet in the world's names too)
    blocks, sent = user_blocks(s, sent, "I walk on", None)
    assert not any(b["text"].startswith("<setting>") for b in blocks)
    history = [{"role": "user", "content": [{"type": "text", "text": t} for t in texts]},
               {"role": "assistant", "content": [{"type": "text", "text": "Fog rolls in."}]}]
    assert clean_history(history)[0]["content"][1]["text"] == texts[1]  # (kept as the game's own block)
    assert user_blocks(GameState(premade()), None, "hi", None)[1][3] == ""  # (Fantasy: no setting block)


def test_story_says_which_setting_this_is():
    from quill import commands
    out = commands.handle(in_marches(), Dice(), "/story")
    text = out.events[0].text
    assert text.startswith("[b]🌍 The Grey Marches[/b]: A land of fog") and "random adventure" in text
    assert "🌍" not in commands.handle(GameState(premade()), Dice(), "/story").events[0].text


def test_the_games_own_text_uses_the_worlds_longer_names_and_coins():
    s = in_marches()
    assert naming.in_text("Hunter's Mark is always prepared. It costs 5 gp.") == ("Mark the Quarry is always prepared. "
                                                                                 "It costs 5 Crowns.")
    assert naming.in_text("Dim light everywhere") == "Dim light everywhere"  # (one word: could be an ordinary one)
    _, events = gm_tools.dispatch(s, Dice(), "change_inventory", {"item": "grave salt", "qty": 2, "reason": "found"})
    assert events[0].text == "🎒 Gained: Grave salt ×2" and s.character.find_item("holy water").qty == 2


def test_an_enemys_attack_shows_the_worlds_name_for_its_weapon():
    from quill import combat, commands
    folder = Path(worlds.__file__).parent / "data" / "settings" / "Solace Bay"
    s = GameState(premade(), location="Test")
    worlds.begin(s, worlds.read(folder)[0])
    d = Dice(Scripted([20, 1] + [10] * 200))  # (the hero first)
    combat.start_combat(s, d, [{"kind": "thug"}])
    s.encounter.action_used = True
    texts = [e.text for e in commands.handle(s, d, "/end").events]
    assert any("Thug[/] · Heavy baton ·" in t for t in texts) and not any("· Mace ·" in t for t in texts)


SOLACE = Path(worlds.__file__).parent / "data" / "settings" / "Solace Bay"


def test_a_worlds_words_show_in_the_games_text_and_work_as_commands():
    from quill import commands
    w, problems = worlds.read(SOLACE)
    assert not problems and w.words["spell"] == "Program" and w.as_saved()["words"] == w.words
    s = GameState(premade(), location="Test")
    worlds.begin(s, w)
    said = naming.in_text("Cast any ritual spell in your spellbook. SPELLS: 2 cantrips, half your wizard level.")
    assert said == "Run any ritual program in your program library. PROGRAMS: 2 small programs, half your Hacker level."
    assert naming.in_text("Expertise in Arcana or Religion.") == "Expertise in Tech or Belief."
    said = naming.in_text("  [b]/spells[/]      Yours (/cast fire bolt)")
    assert said == "  [b]/programs[/]    Yours (/run burn packet)"  # (the program's name here too)
    assert naming.real("program scroll (firebomb)", "gear") == "spell scroll (fireball)"
    assert naming.real("program library", "gear") == "spellbook"
    assert naming.real("eldritch blast", "spell") == "eldritch blast"  # (only an item's name is read back)
    d = Dice()
    assert [e.text for e in commands.handle(s, d, "/programs").events] == \
        [e.text for e in commands.handle(s, d, "/spells").events]
    assert "Unknown command" not in commands.handle(s, d, "/run fire bolt").events[0].text
    s.save()
    back = GameState.load(s.save_path())
    assert back.world["words"] == w.words
    worlds.begin(s, None)
    assert naming.in_text("cast a spell") == "cast a spell" and "Unknown command" in \
        commands.handle(s, d, "/programs").events[0].text


def test_a_word_that_isnt_one_is_a_problem(tmp_path):
    folder = tmp_path / "Odd"
    shutil.copytree(MARCHES, folder)
    (folder / "world.md").write_text((folder / "world.md").read_text() + "\n## Words\n- Spell = 3 things!\n")
    w, problems = worlds.read(folder)
    assert any("world.md, Words" in p for p in problems) and not w.words


def test_a_partners_feat_says_its_own_background():
    from quill import commands
    w, _ = worlds.read(SOLACE)
    s = GameState(premade(), location="Test")
    worlds.begin(s, w)
    s = GameState(worlds.make_hero(w.heroes[0]), location="Test")
    worlds.begin(s, w)
    s.partner = worlds.make_hero(w.partners[0])  # (Vector, trained as a sage: Systems training)
    s.act_as("partner")
    text = naming.in_text("\n".join(e.text for e in commands.handle(s, Dice(), "/features").events))
    assert "Systems training feat" in text and "Engineer feat" not in text
    assert "Built into your model" in text and "gnome" not in text.lower()
    assert not any(w_ in text.lower() for w_ in ("wizard", "cantrip", "spell", "arcana"))


def test_a_setting_describes_things_its_own_way_and_renames_features():
    from quill import commands
    from quill.data import equipment as E
    from quill.data import features as F
    from quill.data import spells as S
    w, problems = worlds.read(SOLACE)
    assert not problems and w.as_saved()["descriptions"] == w.descriptions
    assert E.describe("potion of healing").startswith("Drink")  # (plain Fantasy: the game's own words)
    s = GameState(premade(), location="Test")
    worlds.begin(s, w)
    assert E.describe("potion of healing").startswith("Use it for 2d4+2 HP")
    assert S.desc("conjure animals").startswith("A pack of animal-shaped viruses")
    assert S.desc("fire bolt") != S.SPELLS["fire bolt"]["desc"]
    assert S.desc("aid") == S.SPELLS["aid"]["desc"]  # (not described: the game's)
    assert F.note("rogue", "Thieves' Cant").startswith("You know street slang")
    said = naming.in_text("Wild Shape (/features wild shape and a beast)")
    assert said == "Copy Form (/features copy form and a beast)"
    assert naming.real_feature("copy form wolf") == "wild shape wolf"
    assert naming.in_text("An Arcane Lock") == "A Code Lock"
    s = GameState(worlds.make_hero(w.heroes[0]), location="Test")
    worlds.begin(s, w)
    s.partner = worlds.make_hero(w.partners[0])
    s.act_as("partner")
    assert "Unknown feature" not in commands.handle(s, Dice(), "/features copy form").events[0].text
    s.save()
    assert GameState.load(s.save_path()).world["descriptions"] == w.descriptions


def test_treasure_has_the_worlds_names_and_words():
    from quill.data import equipment as E
    from quill.data import items as I
    assert E.describe("armor of resistance") == ""  # (no armour named yet: nothing, not a crash)
    w, problems = worlds.read(SOLACE)  # (the Mace of Disruption is its own item, not a second name for a mace)
    assert not problems
    s = GameState(premade(), location="Test")
    worlds.begin(s, w)
    assert naming.shown("mace of disruption") == "Disruptor baton" and naming.shown("mace") == "Heavy baton"
    assert naming.gone("gear", "bag of beans") and naming.real("disruptor baton", "gear") == "mace of disruption"
    assert I.describe("stone of good luck").startswith("A polished keyring")  # (what /attune says)
    assert I.describe("ioun stone (protection)").startswith("+1 AC")  # (each kind still says what it does)
    assert naming.in_text("You drink the Potion of Speed.") == "You take the Speed shot."


def test_a_description_must_name_something_the_game_has(tmp_path):
    folder = tmp_path / "Odd"
    shutil.copytree(MARCHES, folder)
    (folder / "gear.md").write_text("# Gear\n\n## Descriptions\n- Flying Toaster: it flies.\n- Dagger:\n")
    w, problems = worlds.read(folder)
    assert len(problems) == 2 and "Flying Toaster" in problems[0] and not w.descriptions


def test_a_game_going_gets_its_settings_newest_names_when_it_loads():
    """Found in a playtest: a game begun before Solace Bay had swaps and city names kept the old copy for good."""
    shutil.copytree(Path("quill/data/settings/Solace Bay"), worlds.FOLDER / "Solace Bay")
    world, _ = worlds.read(worlds.FOLDER / "Solace Bay")
    s = GameState(premade("rogue"))
    s.world = dict(world.as_saved(), swaps={}, renames=world.as_saved()["renames"][:5])  # (an old copy)
    worlds.use(s)
    assert s.world["swaps"] and len(s.world["renames"]) == len(world.renames)
    assert naming.shown("shortbow") != "shortbow"
    kept = dict(s.world, title="Another Bay", swaps={})  # (a setting with another title now: not this game's)
    s.world = kept
    worlds.use(s)
    assert s.world is kept
    shutil.rmtree(worlds.FOLDER / "Solace Bay")  # (and one that's gone: the game keeps its copy)
    worlds.use(s)
    assert s.world is kept
    naming.use(None)


def test_a_game_going_gets_an_updated_example_setting_without_a_new_game(monkeypatch, tmp_path):
    """The settings folder took an update's changed example only when a new game began: a game going kept the old."""
    examples = tmp_path / "examples"
    shutil.copytree(Path("quill/data/settings/Solace Bay"), examples / "Solace Bay")
    monkeypatch.setattr(worlds, "EXAMPLES", examples)
    worlds.make_folder()  # (the player's copy, as an older game put it there)
    world, _ = worlds.read(worlds.FOLDER / "Solace Bay")
    s = GameState(premade("rogue"))
    s.world = world.as_saved()
    page = examples / "Solace Bay" / "world.md"  # (an update changes the example)
    page.write_text(page.read_text().replace("## Tone", "A new line from an update.\n\n## Tone"))
    worlds.use(s)
    assert "A new line from an update." in s.world["guide"]
    assert "A new line from an update." in (worlds.FOLDER / "Solace Bay" / "world.md").read_text()
    naming.use(None)


def test_the_tips_say_a_settings_things_and_fantasy_keeps_its_own():
    from quill import rules
    naming.use(None)  # (Fantasy: word for word as before)
    assert all(rules.glossary(k) == rules.GLOSSARY[k] for k in ("range", "cover", "species", "disengage"))
    w, _ = worlds.read(SOLACE)
    worlds.begin(GameState(premade(), location="Test"), w)
    said = {k: naming.in_text(rules.glossary(k)) for k in ("range", "cover", "species", "disengage")}
    assert "bow" not in said["range"] and "ranged weapon" in said["range"] and "program" in said["range"]
    assert "arrow slit" not in said["cover"] and "+5" in said["cover"]
    assert "every hero is human" in said["species"] and "DigiDaemons come in models instead" in said["species"]
    assert "Burst model" in said["species"] and not any(x in said["species"] for x in ("elf", "dwarf", "orc"))
    assert said["disengage"] == naming.in_text(rules.GLOSSARY["disengage"])  # (goblins can be viruses here)


def test_the_players_own_words_arent_put_in_the_worlds_words(tmp_path, monkeypatch):
    """Found in a playtest: "I drink my med patch" showed as "I take my med patch" in the story."""
    from quill import state as st
    from quill.tui import app as appmod
    from quill.tui.app import DungeonApp
    from tests.test_tui import check, run
    monkeypatch.setattr(st, "SAVE_DIR", tmp_path / "saves")
    monkeypatch.setattr(appmod, "SAVE_DIR", tmp_path / "saves")
    s = GameState(premade(), location="Test")
    worlds.begin(s, worlds.read(SOLACE)[0])
    s.save()
    app, seen = DungeonApp(), []

    def look(a):
        a.show("player", "I drink my med patch and cast a spell.")
        a.show("info", "You drink the med patch.")
        seen.extend(e["text"] for e in a.state.log[-2:])
    run(app, [check(look)])
    worlds.begin(s, None)
    assert seen == ["I drink my med patch and cast a spell.", "You take the med patch."]


def test_the_turn_panel_says_a_settings_own_healing_potion():
    from quill.tui import app as appmod
    s = GameState(premade("rogue"), location="Test")
    s.character.add_item("potion of healing")
    assert appmod._say("/use potion") == "I drink a potion" and "drink your potion of healing" in \
        appmod.low_hp_tip(s.character)
    worlds.begin(s, worlds.read(SOLACE)[0])
    try:
        assert appmod._say("/use potion") == "I use a med patch"
        assert "use your med patch (/use potion)" in appmod.low_hp_tip(s.character)
    finally:
        worlds.begin(s, None)

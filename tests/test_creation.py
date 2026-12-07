"""Building your own hero, driven by scripted answers."""

from quill.creation import BACK, build_your_own


def script(*answers, name="Kestrel"):
    """ask() that picks the option starting with each answer in turn (or Back). Records every question."""
    queue, asked = list(answers), []

    def ask(title, body, options):
        asked.append((title, options))
        want = queue.pop(0)
        return next(i for i, o in enumerate(options) if o.startswith(want))

    return ask, (lambda default: name), asked


def test_build_a_tiefling_rogue_by_hand():
    ask, ask_name, asked = script(
        "Rogue", "Tiefling", "Infernal", "Criminal", "Level 3",
        "Assign them myself", "DEX", "CON", "WIS", "INT", "CHA",  # 15, 14, 13, 12, 10 (STR gets the 8)
        "+2 DEX (15→17), +1 CON",
        "Acrobatics", "Deception", "Insight", "Perception",          # four class skills
        "Stealth", "Perception",                                      # expertise
        "50 GP", "They/them", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.name == "Kestrel" and ch.pronouns == "they/them" and ch.cls == "rogue" and ch.species == "tiefling" and ch.lineage == "infernal"
    assert ch.abilities == {"STR": 8, "DEX": 17, "CON": 15, "INT": 12, "WIS": 13, "CHA": 10}
    assert set(ch.skill_profs) == {"acrobatics", "deception", "insight", "perception", "sleight of hand", "stealth"}
    assert ch.expertise == ["stealth", "perception"] and "fire bolt" in ch.spells and "fire" in ch.resist
    assert ch.level == 3 and ch.subclass == "thief" and ch.copper == (8 + 50) * 100  # class kit + 50 GP
    assert all(BACK in opts for _, opts in asked)  # every question can go back


def test_recommended_scores_and_dragonborn_breath():
    ask, ask_name, _ = script("Fighter", "Dragonborn", "Fire", "Red", "Soldier", "Level 1",
                              "Use the recommended", "+2 STR (15→17), +1 CON", "Acrobatics", "Insight",
                              "The background's gear", "He/him", "Start")
    ch = build_your_own(ask, ask_name)
    assert ch.lineage == "red" and ch.level == 1 and ch.abilities["STR"] == 17
    assert ch.find_item("gaming set") and "fire" in ch.resist  # the soldier's gear


def test_back_goes_to_the_previous_step_and_backing_out_of_the_first_gives_up():
    ask, ask_name, asked = script("Wizard", BACK, BACK)
    assert build_your_own(ask, ask_name) is None
    assert [t for t, _ in asked] == ["⚔ Build your hero: class", "🧝 Species", "⚔ Build your hero: class"]


def test_human_and_elf_get_their_extra_skill():
    ask, ask_name, asked = script("Cleric", "Elf", "High", "Acolyte", "Level 3", "Use the recommended",
                                  "+2 WIS", "History", "Medicine", "Perception", "The background", "She/her",
                                  "Start")
    ch = build_your_own(ask, ask_name)
    assert "perception" in ch.skill_profs and any(t.startswith("🧰 Keen Senses") for t, _ in asked)



FIGHTER = ("Fighter", "Dragonborn", "Fire", "Red", "Soldier", "Level 1", "Use the recommended",
           "+2 STR (15→17), +1 CON", "Acrobatics", "Insight", "The background's gear")


def test_pronouns_are_asked_after_the_name_and_can_be_typed():
    ask, ask_name, asked = script(*FIGHTER, "Type your own", "Type your own", "Start")
    bodies = []

    def ask_and_note(title, body, options):
        bodies.append(body)
        return ask(title, body, options)

    typed = iter([None, "Xe / Xem"])  # Esc first (back to the choices), then typed
    ch = build_your_own(ask_and_note, ask_name, lambda name: next(typed))
    assert ch.pronouns == "xe/xem" and bodies[-1].startswith("Kestrel (xe/xem): ")
    titles = [t for t, _ in asked]
    assert titles.count("🗣 Pronouns") == 2 and titles[-1] == "✅ Your hero"
    assert asked[-2][1] == ["She/her", "He/him", "They/them", "Type your own", BACK]
    assert "refer to Kestrel" in bodies[-2] and "/pronouns" in bodies[-2]


def test_without_a_way_to_type_them_only_the_three_choices_are_offered():
    ask, ask_name, asked = script(*FIGHTER, "She/her", "Start")
    assert build_your_own(ask, ask_name).pronouns == "she/her"
    assert next(o for t, o in asked if t == "🗣 Pronouns") == ["She/her", "He/him", "They/them", BACK]


def test_back_from_pronouns_goes_to_the_name():
    names = iter(["Kestrel", "Ash"])
    ask, _, asked = script(*FIGHTER, BACK, "They/them", "Start")
    assert build_your_own(ask, lambda default: next(names)).name == "Ash"
    assert [t for t, _ in asked].count("🗣 Pronouns") == 2  # (asked again after the new name)

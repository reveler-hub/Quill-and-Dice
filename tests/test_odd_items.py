"""Storage and odd magic items (SRD 5.2.1): the bags and holes, Feather Tokens, the Candle of Invocation, the Ring
of Elemental Command, the Hat of Many Spells, the Robe of Useful Items, and the Decks of Illusions and Mystery."""

from quill import actions, commands, potions
from quill.data import items as I
from tests.test_spells import caster, fight
from tests.test_tactics import texts

START = [20]


def has(name, *faces, cls="wizard", level=9):
    s, d = caster(cls, level, *faces)
    s.character.add_item(name)
    s.character.attuned.append(name)
    return s, d


def use(s, d, what):
    return texts(commands.handle(s, d, f"/use {what}").events)


def test_the_bags_and_holes_say_what_they_do():
    for name in ("bag of holding", "handy haversack", "portable hole", "bag of devouring", "sovereign glue",
                 "universal solvent", "marvelous pigments"):
        assert I.describe(name) and I.rarity(name)
    assert "Astral Plane" in I.describe("bag of holding")


def test_switched_on_effects_last_through_a_reload():
    assert I.potion_most("boots of speed") > 60 and I.potion_most("candle") > 60


def test_a_feather_token_whip_lashes_as_a_bonus_action():
    s, d = has("feather token (whip)", *START, *[20] * 10)
    gob, = fight(s, d, {"kind": "goblin warrior"})
    gob.hp = gob.hp_max = 100
    assert "floating whip" in use(s, d, "feather token")
    out = use(s, d, f"feather token at {gob.name}")
    assert "Feather whip" in out and gob.hp < 100
    s.character.potions["feather whip"] = 0
    potions.expire_potions(s)
    assert not s.character.find_item("feather token (whip)")


def test_other_feather_tokens_are_used_up():
    s, d = has("feather token (tree)", *[10] * 5)
    assert "oak tree" in use(s, d, "feather token")
    assert not s.character.find_item("feather token (tree)")


def test_a_candle_of_invocation_gives_advantage_and_free_level_1_spells():
    s, d = has("candle of invocation", *[10] * 40, cls="cleric", level=5)
    ch = s.character
    assert "lucky" in use(s, d, "candle of invocation")
    assert "candle" in ch.potions
    out = texts(actions.ability_check(s, d, "WIS", 10)[0])
    assert "candle's light" in out
    used = list(ch.slots_used)
    out = texts(commands.handle(s, d, "/cast cure wounds").events)
    assert "candle's light (no slot)" in out and ch.slots_used == used
    assert "snuff" in use(s, d, "candle of invocation out")
    assert "candle" not in ch.potions and ch.choices["candle minutes"] < 240
    assert "Gate works only the first time" in use(s, d, "candle of invocation gate")
    use(s, d, "candle of invocation")
    ch.potions["candle"] = 0
    potions.expire_potions(s)
    assert not ch.find_item("candle of invocation")


def test_a_candle_lit_for_the_first_time_can_open_a_gate():
    s, d = has("candle of invocation", 50)
    assert "Elysium" in use(s, d, "candle of invocation gate")
    assert not s.character.find_item("candle of invocation")


def test_a_ring_of_elemental_command_by_its_plane():
    s, d = has("ring of elemental command (fire)", *START, *[10] * 60)
    ch = s.character
    assert "fire" in ch.item_immune()
    hp = ch.hp
    actions.damage_player(s, d, 10, "fire")
    assert ch.hp == hp
    el, = fight(s, d, {"kind": "fire elemental", "range": "far"})
    el.hp = el.hp_max = 300
    out = use(s, d, f"ring of elemental command (fire) fireball at {el.name}")
    assert "Fireball" in out and ch.charges_left("ring of elemental command (fire)") == 3


def test_the_ring_compels_an_elemental():
    s, d = has("ring of elemental command (air)", *START, 1, *[10] * 20)
    el, = fight(s, d, {"kind": "air elemental"})
    out = use(s, d, f"ring of elemental command (air) at {el.name}")
    assert "charmed" in el.conditions, out


def test_the_hat_of_many_spells_tries_a_spell_you_dont_know():
    s, d = has("hat of many spells", *[20] * 40)
    ch = s.character
    spell = "mage armor"
    ch.spells.remove(spell)
    out = use(s, d, f"hat of many spells {spell} level 1")
    assert "Arcana" in out and ch.slots_used[0] == 1 and spell not in ch.spells
    assert ch.choices.get("hat of many spells used") == 1
    assert "again after a short or long rest" in use(s, d, f"hat of many spells {spell} level 1")
    ch.spells.remove("simulacrum")
    assert "more than 1,000 gp" in use(s, d, "hat of many spells simulacrum level 7")


def test_a_failed_hat_spell_spends_the_slot_and_goes_wrong():
    s, d = has("hat of many spells", 1, 66, *[10] * 20)
    ch = s.character
    spell = "grease"
    ch.spells.remove(spell)
    out = use(s, d, f"hat of many spells {spell} level 1")
    assert "poisoned" in ch.conditions and ch.slots_used[0] == 1, out
    assert not ch.choices.get("hat of many spells used")


def test_a_robe_of_useful_items_patches_become_real():
    s, d = has("robe of useful items", 1, 1, 1, 1, 10, 10, 10, 10)
    ch = s.character
    out = use(s, d, "robe of useful items")
    assert "dagger ×2" in out and "silver coffer ×4" in out
    use(s, d, "robe of useful items dagger")
    assert ch.find_item("dagger") and ch.choices["robe of useful items: patches"].count("dagger") == 1


def test_a_deck_of_illusions_draws_a_creature():
    s, d = has("deck of illusions", 20, 2)
    out = use(s, d, "deck of illusions")
    assert "Adult Red Dragon" in out and s.character.choices["deck of illusions: cards"] == 14


def test_a_mysterious_deck_must_be_declared_then_drawn(monkeypatch):
    s, d = has("mysterious deck", 1, 1, 1, 77)
    ch = s.character
    assert "First say how many" in use(s, d, "mysterious deck")
    out = use(s, d, "mysterious deck draw 2")  # (declaring draws the first card)
    assert "declare" in out and "Euryale" in out and ch.choices["euryale"]
    assert "already said how many" in use(s, d, "mysterious deck draw 3")
    out = texts(actions.saving_throw(s, d, "CON", 10)[0])
    assert "Euryale's curse" in out
    monkeypatch.setattr(actions, "ask_choice", lambda title, body, options: 0)
    strength = ch.abilities["STR"]
    out = use(s, d, "mysterious deck")
    assert "Star" in out and ch.abilities["STR"] == min(24, strength + 2)
    assert "First say how many" in use(s, d, "mysterious deck")


def test_a_failed_hat_spell_in_a_fight_really_casts_the_random_spell():
    s, d = has("hat of many spells", 20, 10, 1, 5, 4, *[3] * 30)  # (a failed check; 5: a spell; 4: Fireball)
    ch = s.character
    gob, = fight(s, d, {"kind": "goblin warrior", "range": "far"})
    gob.hp = gob.hp_max = 200
    ch.spells.remove("grease")
    out = use(s, d, f"hat of many spells grease level 1 at {gob.name}")
    assert "Fireball" in out and gob.hp < 200 and "at the spot you chose" not in out, out
    assert s.encounter.action_used

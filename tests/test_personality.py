"""Tests for drawing a personality from the trait and quirk tables.

Components
----------
- how: How is drawing a personality checked?
- how_parent: personality.PersonalityEntity
"""
from story_simulator.personality import PersonalityEntity


def test_tables_hold_every_row():
    assert {k: len(v) for k, v in PersonalityEntity().pools.items()} == {"good": 166, "bad": 174, "quirks": 68}


def test_draw_rate_select():
    p = PersonalityEntity()
    run = p(count=3, seed=1)
    assert run["options"] == PersonalityEntity()(count=3, seed=1)["options"]
    assert all(len(set(o["good"] + o["bad"] + o["quirks"])) == 6 for o in run["options"])
    p(ratings=[{"option_id": "o2", "pros": ["a"], "cons": []}])
    assert p(option_id="o2", entity_id="settler_1")["selection"]["bad"] == run["options"][1]["bad"]

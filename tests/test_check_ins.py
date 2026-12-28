"""Tests for code-side check-in scheduling (story_simulator.core's
check_in_duration / schedule_next_check_in / schedule_untimed_check_ins).

The draw itself is tested against a stand-in registrar (fast); scheduling
writes go through a real one and are marked slow.

Components
----------
- how: How is code-side check-in timing checked?
- how_parent: story_sim_simulation_tests
"""

import pytest

from emc2p.mcp_server import SOURCE_KEY
from emc2p.registrar import Registrar

from story_simulator import core
from story_simulator.config import MANIFEST_DIR


class _Scalar:
    """A stand-in GetterResult holding one value.

    Components
    ----------
    - how_parent: story_sim_check_in_draw_tests
    """

    def __init__(self, value):
        self.value = value

    def to_scalar(self):
        """The held value.

        Components
        ----------
        - how_parent: story_sim_check_in_draw_tests
        """
        return self.value


class _FakeRegistrar:
    """Answers `safe_view_current(column, entity).to_scalar()` from a dict.

    Components
    ----------
    - how_parent: story_sim_check_in_draw_tests
    """

    def __init__(self, values=None):
        self.values = values or {}

    def safe_view_current(self, column, entity=None):
        """The value stored for (column, entity), else None.

        Components
        ----------
        - how_parent: story_sim_check_in_draw_tests
        """
        return _Scalar(self.values.get((column, entity)))


def _seeded(seed, extra=None):
    """A stand-in registrar whose world entity holds `seed`.

    Components
    ----------
    - how_parent: story_sim_check_in_draw_tests
    """
    return _FakeRegistrar({("random_seed.value", core.WORLD_CLOCK_ALIAS): seed, **(extra or {})})


def test_same_seed_gives_the_same_durations():
    """Same seed, character and index always give the same draw; another seed differs.

    Components
    ----------
    - how_parent: story_sim_check_in_draw_tests
    """
    a = [core.check_in_duration(_seeded(42), "dolris", i) for i in range(1, 20)]
    b = [core.check_in_duration(_seeded(42), "dolris", i) for i in range(1, 20)]
    c = [core.check_in_duration(_seeded(43), "dolris", i) for i in range(1, 20)]
    assert a == b
    assert a != c
    assert len(set(a)) > 1  # varies with the index


def test_draws_stay_in_the_default_range_and_spread_across_it():
    """Default draws lie in [0.15, 0.25] and cover the range, not one point.

    Components
    ----------
    - how_parent: story_sim_check_in_draw_tests
    """
    draws = [core.check_in_duration(_seeded(1), who, i) for who in ("a", "b") for i in range(500)]
    assert min(draws) >= 0.15 and max(draws) <= 0.25
    assert min(draws) < 0.16 and max(draws) > 0.24


def test_character_interval_overrides_the_default_range():
    """A character's own check_in_interval sets the range.

    Components
    ----------
    - how_parent: story_sim_check_in_draw_tests
    """
    registrar = _seeded(
        1, {("check_in_interval.min", "owzek"): 1.0, ("check_in_interval.max", "owzek"): 1.5}
    )
    draws = [core.check_in_duration(registrar, "owzek", i) for i in range(200)]
    assert min(draws) >= 1.0 and max(draws) <= 1.5


def test_missing_seed_defaults_to_zero():
    """No random_seed row behaves exactly like seed 0.

    Components
    ----------
    - how_parent: story_sim_check_in_draw_tests
    """
    assert core.check_in_duration(_FakeRegistrar(), "x", 3) == core.check_in_duration(_seeded(0), "x", 3)


def _registrar_from_yaml(yaml_text: str) -> Registrar:
    """A fresh in-memory registrar holding the world schema plus `yaml_text`.

    Components
    ----------
    - how_parent: story_sim_check_in_schedule_tests
    """
    registrar = Registrar()
    registrar.update(input_dirs=[str(MANIFEST_DIR)], yaml_strings={SOURCE_KEY: yaml_text})
    return registrar


def _timing(registrar, alias):
    """(start_time, duration) of `alias`'s fully timed event row.

    Components
    ----------
    - how_parent: story_sim_check_in_schedule_tests
    """
    df = registrar.view_current(["event.start_time", "event.duration"], alias).to_pandas()
    row = df.dropna(subset=["event.start_time", "event.duration"]).iloc[0]
    return float(row["event.start_time"]), float(row["event.duration"])


@pytest.mark.slow
def test_schedule_next_check_in_creates_the_next_index_at_now():
    """With no alias, creates <who>_check_in_<n+1>, starting now, with the drawn duration.

    Components
    ----------
    - how_parent: story_sim_check_in_schedule_tests
    """
    registrar = _registrar_from_yaml(
        "simulation_clock:\n    - random_seed:\n        value: 5\n"
        "ann_check_in_2:\n    - event:\n        start_time: 0.0\n        duration: 0.2\n"
    )
    alias = core.schedule_next_check_in(registrar, "ann", 3.0)
    assert alias == "ann_check_in_3"
    assert _timing(registrar, alias) == (3.0, core.check_in_duration(registrar, "ann", 3))
    assert core.pop_event(registrar) == "ann_check_in_2"


@pytest.mark.slow
def test_untimed_check_ins_are_filled_but_explicit_timing_wins():
    """An untimed check-in gets now + a draw; a partly timed one keeps what
    it gave; a fully timed one is left alone; a non-check-in is ignored.

    Components
    ----------
    - how_parent: story_sim_check_in_schedule_tests
    """
    registrar = _registrar_from_yaml(
        "bob_check_in_1:\n    - object:\n        type: event\n    - event_state:\n        value: planned\n"
        "ann_check_in_4:\n    - event:\n        start_time: 9.0\n    - event_state:\n        value: planned\n"
        "cy_check_in_2:\n    - event:\n        start_time: 1.0\n        duration: 5.0\n"
        "reading:\n    - object:\n        type: event\n"
    )
    assert core.schedule_untimed_check_ins(registrar, 2.0) == ["ann_check_in_4", "bob_check_in_1"]
    assert _timing(registrar, "bob_check_in_1") == (2.0, core.check_in_duration(registrar, "bob", 1))
    assert _timing(registrar, "ann_check_in_4") == (9.0, core.check_in_duration(registrar, "ann", 4))
    assert _timing(registrar, "cy_check_in_2") == (1.0, 5.0)
    assert core.schedule_untimed_check_ins(registrar, 2.0) == []


@pytest.mark.slow
def test_pop_event_tie_breaks_by_earlier_start_then_alias():
    """Equal end_times pop the earlier-started event first, then by alias.

    Components
    ----------
    - how_parent: story_sim_check_in_schedule_tests
    """
    registrar = _registrar_from_yaml(
        "b_check_in_1:\n    - event:\n        start_time: 4.0\n        duration: 1.0\n"
        "a_check_in_1:\n    - event:\n        start_time: 4.0\n        duration: 1.0\n"
        "z_reading:\n    - event:\n        start_time: 2.0\n        duration: 3.0\n"
    )
    assert core.pop_event(registrar) == "z_reading"
    registrar.update(yaml_strings={SOURCE_KEY: "z_reading:\n    - event_state:\n        value: complete\n"})
    assert core.pop_event(registrar) == "a_check_in_1"


def test_continue_lines_name_the_characters_to_keep_polling():
    """`continue: <who>[, <who>...]` lines, anywhere in a plan answer, case-insensitive.

    Components
    ----------
    - how_parent: story_sim_check_in_draw_tests
    """
    answer = "Ann keeps watching.\ncontinue: ann\n  Continue: bob, cy \nNothing else continues: here."
    assert core.continue_characters(answer) == ["ann", "bob", "cy"]
    assert core.continue_characters("Nothing new needed.") == []
    assert core.continue_characters("continue: ann\ncontinue: ann") == ["ann"]


@pytest.mark.parametrize("answer, asked", [
    ("It hits with up to 200 J. continue: enemy_3 in 0.22 s", {"enemy_3": 0.22}),
    ("I step sideways, so my store refills. Continue: enemy_2 in 0.5 s.", {"enemy_2": 0.5}),
    ('"I wait." continue: ann, bob in 2 s\nThen more.', {"ann": None, "bob": 2.0}),
    ("continue: ann in 0.4 s.", {"ann": 0.4}),
    ("It kept him polling (continue: ann), so nothing changed.", {}),
    ("They want to continue: ann", {}),
    ("The duel is over. Continue: the walk goes on", {}),
])
def test_continue_is_also_read_at_the_end_of_a_line_after_a_sentence(answer, asked):
    """An answer often puts its `continue:` right after its last sentence; mid-sentence mentions stay words.

    Components
    ----------
    - how: How is a request to keep polling found when it isn't on its own line?
    """
    assert core.continue_requests(answer) == asked


@pytest.mark.slow
def test_schedule_next_check_in_writes_description_state_and_involved_entity():
    """A code-created check-in is complete on its own: description,
    planned state and its character as involved entity.

    Components
    ----------
    - how_parent: story_sim_check_in_schedule_tests
    """
    registrar = _registrar_from_yaml("ann:\n    - object:\n        type: character\n")
    alias = core.schedule_next_check_in(registrar, "ann", 1.0)
    assert alias == "ann_check_in_1"
    assert registrar.view_current("event_state.value", alias).to_scalar() == "planned"
    involved = registrar.view_current("involved_entity.value", alias).to_scalar()
    assert involved in ("ann", registrar.get_entity_id("ann"))
    assert "ann" in registrar.view_current("description.value", alias).to_scalar()

"""Tests for story_simulator.core -- the event-driven simulation kernel
that works with no optional module (character, npc, physics, terrain, spatial) active.

Components
----------
- how: How are kernel pieces checked?
- how_parent: story_sim_simulation_tests
"""

import math
from unittest.mock import MagicMock

import pytest
from emc2p.mcp_server import SOURCE_KEY
from emc2p.registrar import Registrar

from conftest import next_event
from story_simulator import core
from story_simulator.config import MANIFEST_DIR

# Every test here drives a real Registrar through update()/load_manifest --
# the Hamilton driver construction that goes through dominates regardless
# of input size (see pyproject.toml's own `slow` marker docstring).
pytestmark = pytest.mark.slow


def _registrar_from_yaml(yaml_text: str) -> Registrar:
    """A fresh in-memory registrar holding the world schema plus `yaml_text`."""
    registrar = Registrar()
    registrar.update(input_dirs=[str(MANIFEST_DIR)], yaml_strings={SOURCE_KEY: yaml_text})
    return registrar


def test_next_event_returns_none_with_no_event_component():
    """Pop event returns none with no event component.

    Components
    ----------
    - how_parent: story_sim_due_event_tests
    """
    registrar = _registrar_from_yaml("thing:\n    - description: Just a thing.\n")
    assert next_event(registrar) is None


def test_next_event_finds_a_scheduled_event_with_no_event_state_row_yet():
    """event_state is optional for the schedule's own purposes -- an event with
    start_time/duration set is a candidate regardless of its lifecycle state.

    Components
    ----------
    - how_parent: story_sim_due_event_tests
    """
    registrar = _registrar_from_yaml(
        "gizmo_event:\n"
        "    - event:\n"
        "        start_time: 1.0\n"
        "        duration: 2.0\n"
    )
    assert next_event(registrar) == "gizmo_event"


def test_next_event_returns_soonest_end_time():
    """end_time is start_time + duration, not either alone -- the later-
    starting, shorter event here actually has the earlier end_time.

    Components
    ----------
    - how_parent: story_sim_due_event_tests
    """
    registrar = _registrar_from_yaml(
        "ball_event:\n"
        "    - event:\n"
        "        start_time: 0.0\n"
        "        duration: 5.0\n"
        "domino_event:\n"
        "    - event:\n"
        "        start_time: 2.0\n"
        "        duration: 1.0\n"
    )
    assert next_event(registrar) == "domino_event"


def test_next_event_excludes_events_missing_start_time_or_duration():
    """An event not yet fully scheduled (either field still null) isn't a
    candidate, even if its event_state row already exists (e.g. "not started").

    Components
    ----------
    - how_parent: story_sim_due_event_tests
    """
    registrar = _registrar_from_yaml(
        "scheduled_event:\n"
        "    - event:\n"
        "        start_time: 100.0\n"
        "        duration: 1.0\n"
        "unscheduled_event:\n"
        "    - event:\n"
        "        start_time: 0.0\n"
        "    - event_state:\n"
        "        value: not started\n"
    )
    assert next_event(registrar) == "scheduled_event"


def test_next_event_treats_complete_as_permanently_done():
    """Pop event treats complete as permanently done.

    Components
    ----------
    - how_parent: story_sim_finished_event_tests
    """
    registrar = _registrar_from_yaml(
        "finished_event:\n"
        "    - event:\n"
        "        start_time: 0.0\n"
        "        duration: 0.0\n"
        "    - event_state:\n"
        "        value: complete\n"
    )
    assert next_event(registrar) is None


def test_next_event_treats_interrupted_as_permanently_done_too():
    """Pop event treats interrupted as permanently done too.

    Components
    ----------
    - how_parent: story_sim_finished_event_tests
    """
    registrar = _registrar_from_yaml(
        "cut_short_event:\n"
        "    - event:\n"
        "        start_time: 0.0\n"
        "        duration: 0.0\n"
        "    - event_state:\n"
        "        value: interrupted\n"
    )
    assert next_event(registrar) is None


def test_update_registry_backfills_time_for_a_scenario_local_time_dimension_field(tmp_path):
    """A component type's own time_dimension field, declared only once (in
    the scenario's own seed YAML, not manifest/builtins.yaml), must still
    get backfilled on a *later* update_registry write that doesn't
    redeclare it -- mirroring race_placement.time in
    tests/test_human_validated/test_scenarios/race/scenario.yaml, only ever loaded at
    start_world time, not by every later per-turn write.
    """
    save_dir = tmp_path / "test_save"
    registrar = Registrar()
    # Declares manifest/builtins.yaml's own schemas (component_type, field,
    # description, ...) -- the same call start_world makes before ever
    # merging a scenario's own seed YAML.
    registrar.update(input_dirs=[str(MANIFEST_DIR)])

    session = MagicMock()  # a WeakKeyDictionary key -- plain object() can't be weakly referenced
    core.registrar_sessions.set_registrar(session, registrar, export_dir=save_dir)

    # Seed load: declares race_placement's own schema (time_dimension'd
    # "time" field), the same way start_world merges a scenario's seed YAML.
    core.registrar_sessions.update_registry(
        session,
        "race_placement:\n"
        "    - component_type\n"
        "    - field:\n"
        "        value:\n"
        "            description: 1-indexed finishing position.\n"
        "            type: int\n"
        "        time:\n"
        "            description: World time this placement was recorded at.\n"
        "            type: float\n"
        "            nullable: true\n"
        "            time_dimension: true\n"
        "\n"
        "car_a:\n"
        "    - object:\n"
        "        type: car\n",
    )

    # A later, separate write -- like a real per-turn update_registry call --
    # that only writes race_placement's value, never redeclaring its schema.
    core.registrar_sessions.update_registry(session, "car_a:\n    - race_placement:\n        value: 1\n")

    df = registrar.safe_view_current("race_placement.time", "car_a").to_pandas()
    assert not df.empty
    assert not math.isnan(df.iloc[-1]["race_placement.time"])


def test_next_event_skips_a_terminal_event_in_favor_of_a_pending_one():
    """Pop event skips a terminal event in favor of a pending one.

    Components
    ----------
    - how_parent: story_sim_finished_event_tests
    """
    registrar = _registrar_from_yaml(
        "finished_event:\n"
        "    - event:\n"
        "        start_time: 0.0\n"
        "        duration: 0.0\n"
        "    - event_state:\n"
        "        value: complete\n"
        "pending_event:\n"
        "    - event:\n"
        "        start_time: 1.0\n"
        "        duration: 0.0\n"
        "    - event_state:\n"
        "        value: planned\n"
    )
    assert next_event(registrar) == "pending_event"

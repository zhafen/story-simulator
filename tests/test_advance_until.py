"""Tests for advance_until: advance_simulation, repeated until a condition holds.

The condition is checked only between events, so it never cuts one short;
any resolve or plan step that needs an answer still pauses with the
normal input_required result.

Components
----------
- how: How is advancing to a condition checked?
- how_parent: story_sim_simulation_tests
"""

import asyncio
import re

import pytest

from conftest import update_registry
from story_simulator import core
from story_simulator.mcp_server import advance_until
from test_event_loop import _mark_resolved, _schedule_event, _world

pytestmark = pytest.mark.slow


def _answer_both_steps(ctx, result, **until) -> dict:
    """Answer the resolve and plan pauses of `result`'s event, via advance_until.

    Components
    ----------
    - how_parent: story_sim_loop_test_helpers
    """
    assert result["step"] == "resolve"
    _mark_resolved(ctx, result["event"])
    result = asyncio.run(advance_until(ctx, resume_token=result["resume_token"], answer="Done.", **until))
    assert result["step"] == "plan"
    return asyncio.run(advance_until(ctx, resume_token=result["resume_token"], answer="Nothing new.", **until))


def _clock(ctx) -> float:
    """The world clock's current value.

    Components
    ----------
    - how_parent: story_sim_loop_test_helpers
    """
    return core._next_time_stamp(core.registrar_sessions.get_registrar(ctx.request_context.session))


def test_until_time_pauses_normally_then_stops_before_the_first_later_event(tmp_path):
    """until_time: resolve/plan pauses come back as usual; the call stops,
    status "reached", before the first event ending after that time.

    Components
    ----------
    - tests:
          value: core.advance_until
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    _schedule_event(ctx, "a_event", 0, 1)
    _schedule_event(ctx, "b_event", 0, 3)
    result = asyncio.run(advance_until(ctx, until_time=2))
    assert result["status"] == "input_required"
    assert (result["step"], result["event"]) == ("resolve", "a_event")
    result = _answer_both_steps(ctx, result, until_time=2)
    assert result["status"] == "reached"
    assert result["next_event"] == "b_event"
    assert _clock(ctx) == 1


def test_until_character_stops_before_their_next_event(tmp_path):
    """until_character: stops before the next event involving that character
    (its check-in or decision), without advancing the clock to it.

    Components
    ----------
    - tests:
          value: core.advance_until
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    update_registry("ann:\n    - object:\n        type: character\n", ctx=ctx)
    _schedule_event(ctx, "x_event", 0, 1)
    _schedule_event(ctx, "ann_check_in_1", 0, 2)
    update_registry("ann_check_in_1:\n    - involved_entity: ann\n", ctx=ctx)
    result = asyncio.run(advance_until(ctx, until_character="ann"))
    assert result["event"] == "x_event"
    result = _answer_both_steps(ctx, result, until_character="ann")
    assert (result["status"], result["next_event"]) == ("reached", "ann_check_in_1")
    assert _clock(ctx) == 1
    # Already there: a fresh call stops at once, with no pause.
    again = asyncio.run(advance_until(ctx, until_character="ann"))
    assert (again["status"], again["next_event"]) == ("reached", "ann_check_in_1")


def test_until_event_stops_once_that_event_has_finished(tmp_path):
    """until_event: stops right after the named event's plan step, before the next one.

    Components
    ----------
    - tests:
          value: core.advance_until
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    for alias, end in (("a_event", 1), ("b_event", 2), ("c_event", 3)):
        _schedule_event(ctx, alias, 0, end)
    result = asyncio.run(advance_until(ctx, until_event="b_event"))
    result = _answer_both_steps(ctx, result, until_event="b_event")
    assert result["event"] == "b_event"
    result = _answer_both_steps(ctx, result, until_event="b_event")
    assert (result["status"], result["next_event"]) == ("reached", "c_event")


def test_until_time_includes_an_event_ending_on_it_despite_float_rounding(tmp_path):
    """An event ending at 3.2 + 0.2 = 3.4000000000000004 still counts as
    ending at until_time=3.4, so it plays rather than being left unstarted.

    Components
    ----------
    - tests:
          value: core.until_condition
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    _schedule_event(ctx, "a_event", 3.2, 0.2)
    result = asyncio.run(advance_until(ctx, until_time=3.4))
    assert (result["status"], result["event"]) == ("input_required", "a_event")
    result = _answer_both_steps(ctx, result, until_time=3.4)
    assert result["status"] == "done"


def test_empty_schedule_is_done_and_bad_conditions_raise(tmp_path):
    """Nothing left to play returns "done"; exactly one condition is required,
    and a named event or character must exist.

    Components
    ----------
    - tests:
          value: core.advance_until
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    assert asyncio.run(advance_until(ctx, until_time=5))["status"] == "done"
    with pytest.raises(ValueError):
        asyncio.run(advance_until(ctx))
    with pytest.raises(ValueError):
        asyncio.run(advance_until(ctx, until_time=5, until_event="a_event"))
    with pytest.raises(ValueError):
        asyncio.run(advance_until(ctx, until_event="no_such_event"))
    with pytest.raises(ValueError):
        asyncio.run(advance_until(ctx, until_character="nobody"))


def test_in_process_responder_plays_several_events_in_one_call(tmp_path, monkeypatch):
    """With an in-process responder (keyed_subagent) nothing pauses, so one
    call plays every event up to the condition.

    Components
    ----------
    - tests:
          value: core.advance_until
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    for alias, end in (("a_event", 1), ("b_event", 2), ("c_event", 5)):
        _schedule_event(ctx, alias, 0, end)
    monkeypatch.setenv("STORY_SIM_RESPONDER", "keyed_subagent")
    asked = []

    async def fake_keyed_subagent(prompt, session, origin=None, character=""):
        """Answer as a responder would, marking the event resolved."""
        alias = re.search(r"(\w+)'s end_time", prompt)
        if origin == "resolve_event":
            asked.append(alias[1])
            _mark_resolved(ctx, alias[1])
        return "Done."

    monkeypatch.setattr("story_simulator.keyed_subagent.call_keyed_subagent", fake_keyed_subagent)
    result = asyncio.run(advance_until(ctx, until_time=3))
    assert (result["status"], result["next_event"]) == ("reached", "c_event")
    assert asked == ["a_event", "b_event"]
    assert _clock(ctx) == 2

"""Going somewhere on foot and what it takes from the store.

Components
----------
- how: How is it checked that a walk is paid for?
- how_parent: tests
"""
import pytest

from story_simulator.movement import hop_power, turn_cost, walk


def _of(rows, kind):
    """The rows of one component type.

    Components
    ----------
    - how: How are the rows of one kind picked out of a walk?
    """
    return [r[kind] for r in rows if kind in r]


def test_an_easy_walk_is_timed_and_paid_for():
    """10 m at 1 m/s: 10 s; 37.5 J to start, the same to stop, and the steps between; the store ends full.

    Components
    ----------
    - how: Does a short, slow stroll take the expected time and energy?
    """
    rows, arrival, spent = walk(100.0, [(0, 0), (10, 0)], 1.0)
    assert arrival == 110.0
    assert spent == pytest.approx(75 + 10 * hop_power(), abs=0.1)
    store = [r["store"] for r in _of(rows, "character_energy")]
    assert min(store) == 562.5 and store[-1] == 600.0
    assert _of(rows, "velocity")[-1]["x"] == 0 and _of(rows, "position")[-1]["x"] == 10


def test_a_pace_the_store_cannot_pay_for_is_slowed():
    """Asking for 20 m/s gives a speed whose start and stop fit in 600 J.

    Components
    ----------
    - how: What becomes of a pace beyond somebody's means?
    """
    rows, _, _ = walk(0.0, [(0, 0), (50, 0)], 20.0)
    assert 3.8 < _of(rows, "velocity")[0]["x"] <= 4.0
    assert min(r["store"] for r in _of(rows, "character_energy")) >= 0


def test_turning_costs_what_it_takes_away_and_adds():
    """Straight on is free, a right angle costs a stop and a start, and turning back the same.

    Components
    ----------
    - how: Is a change of course charged by its angle?
    """
    assert turn_cost((1, 0), (1, 0)) == 0
    assert turn_cost((1, 0), (0, 1)) == turn_cost((1, 0), (-1, 0)) == 75
    assert turn_cost((2, 0), (0, 0)) == turn_cost((0, 0), (2, 0)) == 150

"""Actions without a rule of their own: too late always fails, in time compares energies.

Components
----------
- how_parent: story_sim_judgment_tests
"""
from unittest.mock import MagicMock

import pytest

from story_simulator import contest


def _seeded(seed):
    registrar = MagicMock()
    registrar.safe_view_current.return_value.to_scalar.return_value = seed
    return registrar


def test_time_follows_distance_and_energy():
    """The strike formula: a 300 J cane swing over 1.035 m takes 0.1996 s."""
    assert contest.action_time(1.035, 5.58, 300) == pytest.approx(0.1996, abs=1e-4)
    assert contest.action_time(0.0, 5.58, 0) > 1e9


def test_too_late_never_succeeds_and_in_time_compares_energies():
    """The cutoff is sharp: at the deadline counts, just past it doesn't, whatever the energy."""
    assert contest.success_chance(0.2001, 0.2, 600, 0) == 0.0
    assert contest.success_chance(0.2, 0.2, 200, 200) == 0.5
    assert contest.success_chance(0.1, 0.2, 300, 100) == 0.75
    assert contest.success_chance(0.1, 0.2, 50) == 1.0
    assert contest.success_chance(0.1, 0.2, 0, 100) == 0.0


def test_materials_weigh_the_energies_by_stiffness():
    """A steel shield stops a rawhide cord far more often than a bare arm stops steel; lateness still fails."""
    steel, rawhide, body = 5e6, 2e5, 5e4
    assert contest.success_chance(0.1, 0.2, 50, 400, steel, rawhide) == pytest.approx(0.758, abs=1e-3)
    assert contest.success_chance(0.1, 0.2, 60, 588, body, steel) == pytest.approx(0.001, abs=1e-4)
    assert contest.success_chance(0.1, 0.2, 100, 100, steel, steel) == 0.5
    assert contest.success_chance(0.3, 0.2, 600, 1, steel, body) == 0.0


def test_attempts_replay_the_same_and_match_their_chance():
    """The same event draws the same number; over many events the share that succeeds is the chance."""
    r = _seeded(7)
    assert contest.attempt(r, "grab_1", 0.1, 0.2, 300, 100) == contest.attempt(r, "grab_1", 0.1, 0.2, 300, 100)
    wins = sum(contest.attempt(r, f"grab_{i}", 0.1, 0.2, 300, 100)["succeeds"] for i in range(4000))
    assert wins / 4000 == pytest.approx(0.75, abs=0.03)
    assert not any(contest.attempt(r, f"grab_{i}", 0.3, 0.2, 600)["succeeds"] for i in range(50))
    assert contest.draw(r, "grab_1") != contest.draw(_seeded(8), "grab_1")


def test_hold_time_grows_with_the_root_of_energy():
    from story_simulator.contest import hold_time
    assert hold_time(5, 50) == pytest.approx(0.456, abs=1e-3)
    assert hold_time(7.05, 200) == pytest.approx(2 * hold_time(7.05, 50))

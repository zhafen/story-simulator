"""Actions without a rule of their own: too late always fails, in time compares energies.

Components
----------
- how_parent: story_sim_judgment_tests
"""
import math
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


def test_weights_are_the_odds_at_equal_energies():
    """With equal energies the chance is the weight's share, and only the ratio of the weights counts."""
    assert contest.success_chance(0.1, 0.2, 100, 100, 3, 1) == 0.75
    assert contest.success_chance(0.1, 0.2, 50, 300, 0.6, 0.2) == pytest.approx(contest.success_chance(0.1, 0.2, 50, 300, 3, 1))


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


def test_a_stronger_action_is_harder_to_read_and_a_sensor_reads_it_better():
    """The spread is the contest rule, against ten times the total for a sensor."""
    assert contest.misreading(300, 2100) == 0.125
    assert contest.misreading(600, 2100) == pytest.approx(0.222, abs=1e-3)
    assert contest.misreading(300, 2100, sensor=True) == pytest.approx(0.0141, abs=1e-4)


def test_estimates_center_on_the_truth_and_tie_energy_to_time():
    """Half the readings are too high, about 68% lie within one spread, and reading it stronger means sooner."""
    r = _seeded(7)
    seen = [contest.estimate(r, f"swing_{i}", "player", 300, 0.38, 2100) for i in range(4000)]
    assert sum(e["energy"] > 300 for e in seen) / 4000 == pytest.approx(0.5, abs=0.03)
    assert sum(abs(math.log(e["energy"] / 300)) < 0.125 for e in seen) / 4000 == pytest.approx(0.683, abs=0.03)
    assert all(e["time_left"] == pytest.approx(0.38 * math.sqrt(300 / e["energy"])) for e in seen)
    assert contest.estimate(r, "swing_1", "player", 300, 0.38, 2100) == seen[1]
    assert contest.estimate(r, "swing_1", "owzek", 300, 0.38, 2100) != seen[1]

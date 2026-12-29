"""The world explorer's data: packing, and where water goes when seas rise."""
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("skimage")
pytest.importorskip("h5py")
pytest.importorskip("matplotlib")
sys.path[:0] = [str(Path(__file__).parents[1] / "apps/cosmic_web"), str(Path(__file__).parents[1] / "scripts")]
import build_world as w  # noqa: E402


def test_packing_loses_nothing():
    values = np.random.default_rng(0).integers(0, 65535, (8, 6, 4)).astype("u2")
    assert (w.unpacked(w.packed(values, (0, 0, 1)), "u2", values.shape, (0, 0, 1)) == values).all()
    small = values.astype("u1")
    assert (w.unpacked(w.packed(small, (2,)), "u1", small.shape, (2,)) == small).all()


def test_steps_come_back_within_half_a_step():
    values = np.linspace(-226.5, 9.3, 1000)
    whole, (low, size) = w.steps(values, 65535)
    assert np.abs(low + whole * size - values).max() <= size / 2 * 1.001


def test_a_place_goes_to_the_middle_and_back():
    box, middle = 25.0, np.array([9.8, 11.9, 8.3])
    town = np.array([9.148, 23.9, 15.449])
    at = np.array(w.told(town, np.eye(3), middle, box)["at"])
    assert (np.abs(at) <= box / 2).all()
    assert np.allclose((at + middle) % box, town, atol=1e-4)


def two_basins():
    """Two valleys, floors at 0 and 2, with a pass at 5 between them on one side and walls of 9 elsewhere; and a dry hollow behind a sill at 7."""
    line = np.array([9, 4, 0, 4, 5, 3, 2, 6, 7, 6.5, 8, 9], float)
    high = np.broadcast_to(line[:, None, None], (12, 12, 12)).copy()
    return high, np.ones(high.shape, bool), (high <= 2.5)


def test_seas_know_their_pass_and_what_lies_behind_a_sill():
    high, free, water = two_basins()
    whose, behind, levels, passes = w.seas(high, free, water, 10)
    assert len(levels) == 2
    assert passes[0, 1] == passes[1, 0] == 5
    assert whose[2, 0, 0] != whose[6, 0, 0]
    assert behind[9, 0, 0] == pytest.approx(0.5)  # the hollow at 6.5 floods only when the sea is over 7
    assert behind[1, 0, 0] == 0

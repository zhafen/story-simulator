"""The land and seas past the faces of the simulated box, which repeats."""
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("skimage")
from scipy.ndimage import gaussian_filter  # noqa: E402

sys.path.insert(0, str(Path(__file__).parents[1] / "apps/cosmic_web"))
import haze  # noqa: E402
import repeats  # noqa: E402

CELLS = 32


@pytest.fixture(scope="module")
def field():
    """Blobs in a box that repeats, some of them across its faces."""
    noise = gaussian_filter(np.random.default_rng(3).standard_normal((CELLS,) * 3), 3, mode="wrap")
    return np.exp(noise / noise.std())


def copies(field, count, step=1):
    """The surface in all copies out to `count`, with the same corners made one."""
    corners, faces = repeats.outline(repeats.thinned(field, step), np.log(2), step)
    shifts = [np.array(v) * CELLS for v in np.ndindex(*(count,) * 3)]
    corners_, faces_ = np.vstack([corners + v for v in shifts]), np.vstack([faces + n * len(corners) for n in range(len(shifts))])
    _, first, same = np.unique(corners_.round(5), axis=0, return_index=True, return_inverse=True)
    return corners_[first], same.reshape(-1)[faces_]


def loose(faces):
    """Edges with a face on one side only."""
    ends = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    pairs, times = np.unique(np.sort(ends, axis=1), axis=0, return_counts=True)
    return pairs[times == 1]


def area(corners, faces):
    a, b, c = (corners[faces[:, k]] for k in range(3))
    return np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2


@pytest.mark.parametrize("step", repeats.STEPS)
def test_copies_fit_together_without_a_seam(field, step):
    corners, faces = copies(field, 2, step)
    ends = corners[loose(faces)]
    assert len(faces) and len(ends)
    assert ((np.abs(ends) < 1e-4) | (np.abs(ends - 2 * CELLS) < 1e-4)).any(axis=2).all()  # open only at the outside, not where the copies meet


def test_the_surface_looks_out_of_the_land():
    far = np.linalg.norm(np.moveaxis(np.indices((CELLS,) * 3), 0, -1) - CELLS / 2, axis=-1)
    corners, faces = repeats.outline(repeats.thinned(np.exp(8 - far), 1), 0.0, 1)
    a, b, c = (corners[faces[:, k]] - CELLS / 2 for k in range(3))
    assert (a * np.cross(b, c)).sum() / 6 == pytest.approx(4 / 3 * np.pi * 8**3, rel=0.03)


def test_nothing_is_left_inside_the_cube_and_the_edge_is_sewn_on(field):
    corners, faces = repeats.outline(repeats.thinned(field, 1), np.log(2), 1)
    corners = corners - CELLS / 2
    half = 8.0
    rng = np.random.default_rng(0)
    crossing = [corners[i] + (corners[j] - corners[i]) * (half - np.abs(corners[i]).max()) / max(np.abs(corners[j]).max() - np.abs(corners[i]).max(), 1e-9)
                for i, j in faces[:, :2] if np.abs(corners[i]).max() < half <= np.abs(corners[j]).max()]
    rim = np.array(crossing)[rng.permutation(len(crossing))]
    moved, kept = repeats.opened(corners, faces, half, rim)
    assert 0 < len(kept) < len(faces)
    middles = np.abs(moved[kept].mean(axis=1)).max(axis=1)
    assert middles.min() > half - 1  # a face across an edge of the cube cuts the corner
    assert (middles > half - 0.1).mean() > 0.99
    outside = np.abs(corners[faces]).max(axis=2).min(axis=1) >= half
    assert area(moved, kept).sum() >= area(corners, faces[outside]).sum()  # all that lies wholly outside is still there


def test_a_sea_across_a_face_is_one_sea():
    wet = np.zeros((8, 8, 8), bool)
    wet[0, 2:4, 2:4] = wet[7, 2:4, 2:4] = wet[4, 6, 6] = True
    names, count = repeats.named_apart(wet)
    assert count == 2
    assert names[0, 2, 2] == names[7, 3, 3] != names[4, 6, 6]
    assert (names[~wet] == 0).all()


def test_the_copies_around_the_city():
    assert [v.tolist() for v, _ in repeats.spread(0)] == [[0, 0, 0]]
    around = repeats.spread(2)
    assert {tuple(v): detail for v, detail in around}[(0, 0, 0)] == 0
    assert {tuple(v): detail for v, detail in around}[(1, -1, 1)] == 1
    assert {tuple(v): detail for v, detail in around}[(2, 0, 0)] == 2
    assert all(tuple(-v) in {tuple(u) for u, _ in around} for v, _ in around)


def test_coarser_land_is_the_same_land(field):
    fine, coarse = (repeats.outline(repeats.thinned(field, step), np.log(2), step) for step in (1, 2))
    assert area(*coarse).sum() == pytest.approx(area(*fine).sum(), rel=0.2)


def test_copies_of_different_detail_meet_without_a_slit(field):
    fine, coarse = (repeats.outline(repeats.thinned(field, step), np.log(2), step) for step in (1, 2))
    there = coarse[0][np.abs(coarse[0][:, 0] - CELLS) < 1e-3]
    corners, faces = repeats.sewn(*fine, {(0, CELLS): there})
    before, after = (np.sort(v, axis=1) for v in (loose(coarse[1]), loose(faces)))
    pairs = lambda corners, ends: {frozenset(map(tuple, corners[e].round(4))) for e in ends if (np.abs(corners[e, 0] - CELLS) < 1e-3).all()}
    wanted, found = pairs(coarse[0], before), pairs(corners, after)
    assert len(wanted & found) > 0.9 * len(wanted)  # the same line, corner for corner
    assert repeats.size(corners, faces).sum() == pytest.approx(repeats.size(*fine).sum(), rel=0.02)


def test_only_copies_that_can_be_seen_are_drawn():
    middle = np.full((1, 3), 0.5)
    assert [v.tolist() for v, _ in repeats.seen(middle, 0.4)] == [[0, 0, 0]]
    assert len(repeats.seen(middle, 0.6)) == 7
    assert [1, 0, 0] in [v.tolist() for v, _ in repeats.seen(np.array([[0.5] * 3, [0.9, 0.5, 0.5]]), 0.2)]


def test_the_haze_hides_what_is_left_out():
    assert haze.clearness(0.0, 100) == 1
    assert haze.clearness(100.0, 100) == pytest.approx(haze.LEFT)
    assert haze.clearness(np.inf, 100) == 0
    assert (np.diff(haze.clearness(np.linspace(0, 200, 50), 100)) < 0).all()


def test_nothing_is_drawn_past_what_one_can_see(field):
    corners, faces = repeats.outline(repeats.thinned(field, 1), np.log(2), 1)
    eyes = np.array([[4.0, 4, 4], [20, 20, 20]])
    used, left = haze.within(corners, faces, eyes, 9.0)
    off = lambda places: np.linalg.norm(places[..., None, :] - eyes, axis=-1).min(axis=-1)
    assert 0 < len(left) < len(faces) and set(left.ravel()) == set(range(len(used)))
    assert off(corners[used][left]).min(axis=1).max() < 9
    assert (off(corners[faces]).min(axis=1) < 9).sum() == len(left)  # and all that is nearer is still there

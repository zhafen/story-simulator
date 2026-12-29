"""The flat map of the land around Shore city."""
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("skimage")

sys.path.insert(0, str(Path(__file__).parents[1] / "apps/cosmic_web"))
import city_map as c  # noqa: E402

EAST, NORTH = np.eye(3)[:2]


def plane(half=1.0, cell=0.04):
    """A level sheet of uneven triangles, facing up."""
    n = int(2 * half / cell) + 1
    line = np.linspace(-half, half, n)
    at = np.stack(np.meshgrid(line, line, indexing="ij"), -1).reshape(-1, 2) + np.random.default_rng(1).uniform(-0.2, 0.2, (n * n, 2)) * cell
    here = np.arange(n * n).reshape(n, n)
    a, b_, c_, d = (v.ravel() for v in (here[:-1, :-1], here[1:, :-1], here[1:, 1:], here[:-1, 1:]))
    return np.c_[at, np.zeros(len(at))], np.concatenate([np.stack([a, b_, c_], 1), np.stack([a, c_, d], 1)])


def off(one, other):
    """How far apart two directions are."""
    return np.abs((one - other + np.pi) % (2 * np.pi) - np.pi)


def test_distance_and_direction_are_kept_on_a_plane():
    corners, faces = plane()
    reach, way, _ = c.travelled(corners, faces, np.zeros(3), EAST, NORTH, 0.95)
    known = np.isfinite(reach) & (np.hypot(*corners.T[:2]) > 0.1)
    assert np.abs(reach / np.linalg.norm(corners, axis=1) - 1)[known].max() < 0.01
    assert off(way, np.arctan2(corners[:, 1], corners[:, 0]))[known].max() < 0.03


def test_distance_and_direction_are_kept_on_a_ball():
    corners, faces = c.surface(lambda p: 1 - np.linalg.norm(p, axis=1), np.zeros(3), 1.2, 0.05)
    assert np.abs(np.linalg.norm(corners, axis=1) - 1).max() < 0.002
    reach, way, _ = c.travelled(corners, faces, np.array([0, 0, 1.0]), EAST, NORTH, 9)
    true = np.arccos(np.clip(corners[:, 2], -1, 1))
    known = (true > 0.2) & (true < 2.5)
    assert np.abs(reach / true - 1)[known].max() < 0.015
    assert np.quantile(off(way, np.arctan2(corners[:, 1], corners[:, 0]))[known], 0.99) < 0.05
    flat = c.laid_out(reach, way)
    _, big, small = c.pulled(corners, faces, flat)
    ring = np.isclose(true[faces].mean(axis=1), np.pi / 2, atol=0.1)
    assert np.median((big * small)[ring]) == pytest.approx(np.pi / 2, rel=0.05)  # the known stretch of this projection a quarter of the way round


@pytest.fixture(scope="module")
def walled():
    """A plane with a wall north of the middle, open only at its east end."""
    corners, faces = plane(1.5)
    middle = corners[faces].mean(axis=1)
    faces = faces[~((np.abs(middle[:, 1] - 0.3) < 0.05) & (middle[:, 0] < 0.4))]
    reach, way, past = c.travelled(corners, faces, np.zeros(3), EAST, NORTH, 1.4)
    turn, straight = c.in_turn(corners, faces, reach, way, past)
    return corners, faces, reach, way, c.spread(corners, faces, reach, turn, straight, 0.3)


def test_ways_go_round_a_wall(walled):
    corners, _, reach, way, _ = walled
    ends = np.array([[0.4, 0.25], [0.4, 0.35]])  # corners of the wall's end
    behind = np.isfinite(reach) & (corners[:, 1] > 0.45) & (corners[:, 0] < 0.1)
    true = np.linalg.norm(ends[0]) + 0.1 + np.linalg.norm(corners[behind, :2] - ends[1], axis=1)
    assert behind.sum() > 50
    assert np.abs(reach[behind] / true - 1).max() < 0.05
    assert off(way[behind], way[behind][0]).max() < 0.1  # all of them leave the start the same way, which would draw them on a line


def test_places_behind_a_wall_are_spread_without_folds(walled):
    corners, faces, reach, _, bearing = walled
    flat = c.laid_out(reach, bearing)
    known = np.isfinite(reach)
    assert np.allclose(np.linalg.norm(flat, axis=1)[known], reach[known])  # the distance from the city is kept
    there = known[faces].all(axis=1)
    size, big, small = c.pulled(corners, faces, flat)
    assert size[there & (small <= 0)].sum() < 0.005 * size[there].sum()
    behind = there & (corners[faces][:, :, 1].min(axis=1) > 0.5) & (corners[faces][:, :, 0].max(axis=1) < 0)
    assert np.median((big * small)[behind]) == pytest.approx(1, abs=0.35)
    _, _, times = c.pixels(c.on_page(flat, 1.4, 600), faces[there & (small > 0) & (big < c.TORN)], 600)
    assert (times > 1).sum() < 0.005 * (times > 0).sum()


class Ridge:
    """Level ground with a steep ridge north of the city, broken by a gap to the east."""
    city = np.zeros(3)

    def __init__(self):
        site = c.LocalFrame.of(c.rows_of(c.SHORE, "local_frame")["shore_site"][0])
        self.way = np.array([site.east, site.north, site.up])

    def ground(self, places):
        x, y, z = (places @ self.way.T).T
        ridge = np.maximum(0, 0.3 - 2 * np.abs(y - 0.5)) * np.clip((0.4 - x) / 0.1, 0, 1)
        return (ridge - z) / 2

    inside = ground
    climb = c.Land.climb

    def down(self, places):
        return np.broadcast_to(-self.way[2], places.shape)

    def wet(self, places):
        return np.zeros(len(places), bool)

    def height(self, places):
        return places @ self.way[2] * c.b.SCALE


def test_nothing_too_steep_is_crossed_and_each_place_is_drawn_once():
    land = Ridge()
    walk, over = c.Map(land, 6.0, 0.04, 45), c.Map(land, 6.0, 0.04, None)
    assert walk.lean[walk.kept].max() <= 45 < over.lean[over.kept].max()
    beyond = walk.nearest(land.way.T @ [-0.3, 0.8, 0])
    assert walk.reach[beyond] > 1.1 * over.reach[beyond]
    assert np.allclose(np.linalg.norm(walk.flat, axis=1)[np.isfinite(walk.reach)], walk.reach[np.isfinite(walk.reach)])
    _, _, times = c.pixels(c.on_page(walk.flat, 6.0, 800), walk.faces[walk.kept], 800)
    assert (times > 1).sum() < 0.002 * (times > 0).sum()
    line = walk.road(beyond)
    assert np.allclose(line[[0, -1]], [walk.flat[beyond], [0, 0]])
    edges, rise = c.beyond(land, walk.corners, walk.faces, walk.open, walk.there)
    assert np.median(rise[np.unique(edges)]) == pytest.approx(0.3 * c.b.SCALE, rel=0.4)  # as high as the ridge


def test_a_scene_is_checked_for_one_up_and_nothing_overhead():
    class Ball:  # ground in a ball around nothing, 5 km across a unit, with a lid over its top
        inside = staticmethod(lambda p: np.maximum(1 - np.linalg.norm(p, axis=1), 0.01 - np.abs(np.linalg.norm(p, axis=1) - 1.1) - (np.abs(p[:, 0]) > 0.03)))
        down = staticmethod(lambda p: -p / np.linalg.norm(p, axis=1, keepdims=True))

    frame = c.LocalFrame((0, 0, 1), (0, 1, 0), (0, 0, 1), 5000)
    turned, covered = c.one_up(Ball, frame, 200)
    assert turned == pytest.approx(np.degrees(np.sqrt(2) * 100 / 5000), rel=0.02) and covered == 0  # the lid is higher than the scene is wide
    turned, covered = c.one_up(Ball, frame, 1000)
    assert turned > 5 and 0 < covered < 1


def test_the_maps_named_for_shore_are_there_and_around_the_city():
    site, around = (c.LocalFrame.of(c.rows_of(c.SHORE, "local_frame")[who][0]) for who in ("shore_site", "shore_city_map"))
    assert np.linalg.norm(site.inward(around.origin)) == pytest.approx(740, abs=2)
    for row in c.rows_of(c.SHORE, "flat_map")["shore_city_map"]:
        assert (c.HERE.parents[1] / row["file"]).is_file()

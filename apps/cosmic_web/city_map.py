"""A flat map of the land and water around Shore city, by how far away places are for people who walk and sail.

    python apps/cosmic_web/city_map.py LAND.json OUT.png
    python apps/cosmic_web/city_map.py --viewer LAND.json SAVE_DIR   # the files its flat_map rows name, for the World Viewer

LAND.json is what build_world.py wrote, so the ground, the lowered sea and the glow are the Allsides explorer's. The ground is folded
and hangs over itself, so a view from above hides much of it. Here each place on the surface, dry ground or the top of the water, is
drawn as far from the middle as the shortest way there is long, going round ground too steep to walk on. Neighbours are kept together as
well as the page allows. OUT_compare.png shows it beside the azimuthal equidistant projection of maps of the Earth, measured on this
ground as if cliffs were no trouble, and a view from above. Lengths are in Mpc/h, one of which is build.SCALE km, except in Map, where
they are in km.

Components
----------
- how: How is the folded ground around Shore city put on a flat page?
- how_parent: story_sim_flat_map
"""
from __future__ import annotations

import base64
import heapq
import io
import json
import sys
from collections.abc import Callable
from math import atan2, pi, sqrt as root
from pathlib import Path

import numpy as np
import yaml
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, map_coordinates, maximum_filter
from skimage.measure import marching_cubes

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import build as b  # noqa: E402
import build_world as w  # noqa: E402
import ocean  # noqa: E402
from story_simulator.local_frame import LocalFrame  # noqa: E402

SHORE = HERE.parents[1] / "data/shore"
TORN = 5.0  # a piece of surface drawn more than this many times too long lies across a tear


def rows_of(save: Path, component: str) -> dict[str, list[dict]]:
    """The rows of one component type in a save as it is now, by the entity they are on.

    Components
    ----------
    - how: How does the flat map read what the world says about its places?
    - how_parent: city_map.bearings
    """
    found = {}
    for file in sorted((Path(save) / "world").glob("*.yaml")):
        for who, rows in yaml.safe_load(file.read_text()).items():
            if mine := [row[component] for row in rows if isinstance(row, dict) and component in row]:
                found.setdefault(who, []).extend(mine)
    return found


def surface(inside: Callable[[np.ndarray], np.ndarray], middle: np.ndarray, half: float, cell: float) -> tuple[np.ndarray, np.ndarray]:
    """Corners and triangles where `inside` is nothing, in a cube around `middle`, its triangles evened out so that ways across them are measured well.

    `inside` is about how far inside ground or water a place is, below nothing in the open.

    Components
    ----------
    - how: How do ground and water become one skin of triangles to travel on?
    """
    count = int(np.ceil(2 * half / cell)) + 1
    line = (np.arange(count) - (count - 1) / 2) * cell
    values = np.concatenate([inside(np.stack(np.meshgrid(part, line, line, indexing="ij"), -1).reshape(-1, 3) + middle) for part in np.array_split(line, 8)])
    corners, faces, *_ = marching_cubes(values.reshape((count,) * 3).astype("f4"), 0, gradient_direction="ascent", allow_degenerate=False)
    corners = corners * cell + line[0] + middle
    ends = np.unique(np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1), axis=0)
    ends = np.concatenate([ends, ends[:, ::-1]])
    share = 1 / np.maximum(np.bincount(ends[:, 0], minlength=len(corners)), 1)[:, None]
    steps = np.eye(3) * cell / 4
    for _ in range(6):
        mean = np.stack([np.bincount(ends[:, 0], corners[ends[:, 1], k], len(corners)) for k in range(3)], 1) * share
        corners = corners + 0.6 * (mean - corners)
        slope = np.stack([inside(corners + s) - inside(corners - s) for s in steps], 1) / (cell / 2)
        back = inside(corners)[:, None] * slope / np.maximum((slope**2).sum(axis=1, keepdims=True), 0.05)
        corners = corners - back * np.minimum(1, 0.5 * cell / np.maximum(np.linalg.norm(back, axis=1, keepdims=True), 1e-12))
    return corners, faces


def travelled(corners: np.ndarray, faces: np.ndarray, start: np.ndarray, east: np.ndarray, north: np.ndarray, far: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """How long the shortest way along the surface from `start` to each corner is, and the direction it leaves in, from east toward north.

    It spreads from corner to corner, the nearest first. Across each triangle the way runs straight, as if from one place, and the
    direction is what the ways to its other two corners have between them (Melvaer and Reimers, Geodesic polar coordinates on polygonal
    meshes, 2012). Corners further than `far` stay without a way. Last comes the corner each way came past just before, -1 for the first.

    Components
    ----------
    - how: How are distance and direction measured along folded ground?
    """
    apart = np.linalg.norm(corners - start, axis=1)
    size = np.median(np.linalg.norm(corners[faces[:, 0]] - corners[faces[:, 1]], axis=1))
    flat = (corners - start) @ np.stack([east, north], 1)
    first = np.intersect1d(np.flatnonzero(apart < 2.5 * size), faces)
    reach, way, past = [np.inf] * len(corners), [0.0] * len(corners), [-1] * len(corners)
    queue = []
    for i in first.tolist():
        reach[i], way[i] = float(apart[i]), float(np.arctan2(flat[i, 1], flat[i, 0]))
        queue.append((reach[i], i))
    heapq.heapify(queue)
    around = [[] for _ in corners]
    turn = faces[:, [0, 1, 2]], faces[:, [1, 2, 0]], faces[:, [2, 0, 1]]
    for t in turn:  # for each corner: the other two, how far each is, and how far they are from each other
        one, two, three = (corners[t[:, k]] for k in range(3))
        rows = zip(t[:, 0].tolist(), t[:, 1].tolist(), t[:, 2].tolist(), *(np.linalg.norm(p - q, axis=1).tolist() for p, q in ((one, two), (one, three), (two, three))))
        for a, c, d, ac, ad, cd in rows:
            around[a].append((c, d, ac, ad, cd))
    while queue:
        now, j = heapq.heappop(queue)
        if now > reach[j]:
            continue
        for a, c, ja, jc, ac in around[j]:
            for k, i, jk, ji, ki in ((a, c, ja, jc, ac), (c, a, jc, ja, ac)):
                best, bearing, by = now + ji, way[j], j
                other = reach[k]
                if other < np.inf and jk > 0:
                    turned = (way[k] - way[j] + pi) % (2 * pi) - pi
                    sx = (now * now - other * other + jk * jk) / (2 * jk)
                    below = now * now - sx * sx
                    if below > 0 and abs(turned) * now < TORN * jk:
                        sy = -root(below)
                        x = (ji * ji - ki * ki + jk * jk) / (2 * jk)
                        y = root(max(ji * ji - x * x, 0))
                        cross = sx - (x - sx) * sy / (y - sy)
                        if 0 <= cross <= jk:
                            best = root((x - sx) ** 2 + (y - sy) ** 2)
                            by = j if cross < jk / 2 else k
                            whole = atan2(jk - sx, -sy) - atan2(-sx, -sy)
                            bearing = way[j] + turned * (atan2(cross - sx, -sy) - atan2(-sx, -sy)) / whole
                if best < reach[i] * (1 - 1e-6) and best < far:
                    reach[i], way[i], past[i] = best, bearing, by
                    heapq.heappush(queue, (best, i))
    return np.array(reach), np.array(way), np.array(past)


def laid_out(reach: np.ndarray, way: np.ndarray) -> np.ndarray:
    """Where on the page each corner goes: as far from the middle as it takes to get there, in the direction one leaves.

    Components
    ----------
    - how: How does a way over folded ground become a place on a flat page?
    - how_parent: city_map.travelled
    """
    return np.where(np.isfinite(reach), reach, 0)[:, None] * np.stack([np.cos(way), np.sin(way)], 1)


def pulled(corners: np.ndarray, faces: np.ndarray, flat: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For each triangle: its true area, and the most and least it is drawn too long, the least below nothing where it is drawn mirrored.

    Components
    ----------
    - how: How much does a flat page stretch the ground?
    - how_parent: city_map.drawing
    """
    one, two = (corners[faces[:, k]] - corners[faces[:, 0]] for k in (1, 2))
    a, c = (flat[faces[:, k]] - flat[faces[:, 0]] for k in (1, 2))
    along = np.linalg.norm(one, axis=1)
    x = (one * two).sum(axis=1) / np.maximum(along, 1e-12)
    y = np.linalg.norm(np.cross(one, two), axis=1) / np.maximum(along, 1e-12)
    p = a / np.maximum(along, 1e-12)[:, None]
    q = (c - x[:, None] * p) / np.maximum(y, 1e-12)[:, None]
    turned = p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]
    total = (p**2).sum(axis=1) + (q**2).sum(axis=1)
    big, small = np.sqrt(np.maximum(total + 2 * turned, 0)), np.sqrt(np.maximum(total - 2 * turned, 0))
    return along * y / 2, (big + small) / 2, (big - small) / 2


class Land:
    """The explorer's ground, gravity and seas, at any place in the simulation's own Mpc/h.

    Components
    ----------
    - how: How do the explorer and the flat page show the same hills and sea?
    """

    def __init__(self, path: str):
        data = json.loads(Path(path).read_text())
        self.box, self.middle, self.patch = data["box"], np.array(data["middle"]), data["patch"]
        self.city = self.middle + data["city"]["at"]
        whole = lambda name, cells, across: w.unpacked(data[name]["data"], "u2" if name == "high" else "u1", (cells,) * 3, across).astype("f4") * data[name]["steps"][1] + data[name]["steps"][0]
        coarse = w.GRID // 2
        self.logs = (w.unpacked(data["land"], "u1", (w.GRID,) * 3).astype("f4") - 128) / 127 * w.BAND
        self.finer = (w.unpacked(self.patch["land"], "u1", (self.patch["grid"],) * 3).astype("f4") - 128) / 127 * w.BAND
        self.high, self.slant = whole("high", coarse, (0, 0, 1)), whole("slant", w.GRID, ())
        levels = np.array(data["levels"]) + w.LOWERED
        for _ in levels:  # a sea that stands over a pass spills into the lower one beyond it, as in the page
            before = levels.copy()
            for i, j, over in data["passes"]:
                over = max(over, data["levels"][i], data["levels"][j])
                levels[i], levels[j] = min(levels[i], max(over, levels[j])), min(levels[j], max(over, levels[i]))
            if (levels == before).all():
                break
        behind = w.unpacked(data["behind"]["data"], "u1", (coarse,) * 3, (2,)) * data["behind"]["steps"][1]
        water = levels[w.unpacked(data["whose"], "u1", (coarse,) * 3)] - self.high
        self.water = np.where((behind > 0.02) & (water < behind), np.minimum(water, water - behind), water)
        self.level = levels[0]

    def at(self, field: np.ndarray, places: np.ndarray) -> np.ndarray:
        # a field of the whole box at places
        return map_coordinates(field, ((places - self.middle) / self.box + 0.5).T * len(field) - 0.5, order=1, mode="grid-wrap")

    def ground(self, places: np.ndarray) -> np.ndarray:
        """How dense it is, over nothing in the ground, with the finer land near the city."""
        inside = ((places - self.middle - self.patch["at"]) + self.box / 2) % self.box - self.box / 2
        inside /= self.patch["across"]
        blend = np.clip((0.48 - np.abs(inside).max(axis=1)) / 0.08, 0, 1)
        blend = blend**2 * (3 - 2 * blend)
        return self.at(self.logs, places) * (1 - blend) + blend * map_coordinates(self.finer, (inside + 0.5).T * len(self.finer) - 0.5, order=1, mode="nearest")

    def climb(self, field: Callable[[np.ndarray], np.ndarray], places: np.ndarray, step: float = 0.05) -> np.ndarray:
        # which way a field grows, and how fast
        return np.stack([field(places + s) - field(places - s) for s in np.eye(3) * step], 1) / (2 * step)

    def inside(self, places: np.ndarray) -> np.ndarray:
        """About how far inside ground or water places are."""
        return np.maximum(self.ground(places) / 3, self.at(self.water, places) / self.pull).clip(-0.3, 0.3)

    @property
    def pull(self) -> float:
        # how fast the potential grows with height at the city: heights on the map are in steps of it
        return float(np.linalg.norm(self.climb(lambda p: self.at(self.high, p), self.city[None], 0.1)))

    def down(self, places: np.ndarray) -> np.ndarray:
        # which way gravity pulls
        way = -self.climb(lambda p: self.at(self.high, p), places, 0.1)
        return way / np.linalg.norm(way, axis=1, keepdims=True)

    def deep(self, places: np.ndarray, step: float = 0.03, most: int = 60) -> np.ndarray:
        """How far down the ground lies under places on the water."""
        here, gone, going = places.copy(), np.zeros(len(places)), np.arange(len(places))
        for _ in range(most):
            going = going[self.ground(here[going]) < 0]
            here[going] += self.down(here[going]) * step
            gone[going] += step
        return gone

    def height(self, places: np.ndarray) -> np.ndarray:
        # how high above the sea, in km, by the potential of gravity over its pull at the city
        return (self.at(self.high, places) - self.level) / self.pull * b.SCALE

    def wet(self, places: np.ndarray) -> np.ndarray:
        # whether places on the surface are on water
        return self.at(self.water, places) / self.pull > self.ground(places) / 3


def leaning(land: Land, corners: np.ndarray, faces: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For each triangle, how many degrees the ground there is from level, over 90 where it hangs over, and whether it is water, which is always level.

    Components
    ----------
    - how: How is ground too steep to walk on told apart?
    - how_parent: story_sim_flat_map_walk
    """
    one, two, three = (corners[faces[:, k]] for k in range(3))
    middle = (one + two + three) / 3
    out = np.cross(two - one, three - one)
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-15)
    out *= np.sign(-(out * land.climb(land.inside, middle)).sum(axis=1, keepdims=True))
    wet = land.wet(middle)
    return np.where(wet, 0, np.degrees(np.arccos(np.clip(-(out * land.down(middle)).sum(axis=1), -1, 1)))), wet


def bearings(land: Land, spot: np.ndarray) -> np.ndarray:
    """East, north and up at `spot`: those of the Shore save, tipped over by as much as its up and the one here differ.

    Components
    ----------
    - how: How does the flat map get the same directions as the Shore save?
    - how_parent: city_map.Land
    """
    site = LocalFrame.of(rows_of(SHORE, "local_frame")["shore_site"][0])
    up, old, north = -land.down(spot[None])[0], np.array(site.up), np.array(site.north)
    axis = np.cross(old, up)
    north = north + np.cross(axis, north) + np.cross(axis, np.cross(axis, north)) / (1 + old @ up)
    north -= north @ up * up
    north /= np.linalg.norm(north)
    return np.stack([np.cross(north, up), north, up])


def in_turn(corners: np.ndarray, faces: np.ndarray, reach: np.ndarray, way: np.ndarray, past: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The place of each corner in the order one meets the shortest ways going round once, -1 where there is no way, and its direction without jumps along ways.

    The shortest ways make a tree that never crosses itself, so its branches have one order around the start, also those that turn off
    at the same corner of a cliff and so leave the start in the same direction.

    Components
    ----------
    - how: How are places behind the same corner told apart?
    - how_parent: story_sim_flat_map_walk
    """
    out = np.zeros_like(corners)
    across = np.cross(corners[faces[:, 1]] - corners[faces[:, 0]], corners[faces[:, 2]] - corners[faces[:, 0]])
    for k in range(3):
        np.add.at(out, faces[:, k], across)
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-15)
    going = np.flatnonzero(np.isfinite(reach))
    after = [[] for _ in corners]
    roots = []
    for i in going.tolist():
        (after[past[i]] if past[i] >= 0 else roots).append(i)
    straight = way.copy()
    turn, count = np.full(len(corners), -1), 0
    waiting = sorted(roots, key=lambda i: -way[i])
    while waiting:
        i = waiting.pop()
        turn[i], count = count, count + 1
        if past[i] >= 0:
            straight[i] = straight[past[i]] + (way[i] - way[past[i]] + pi) % (2 * pi) - pi
        if len(after[i]) > 1:
            back = corners[past[i]] - corners[i] if past[i] >= 0 else -(corners[after[i]].mean(axis=0) - corners[i])
            side = np.cross(out[i], back)
            to = corners[after[i]] - corners[i]
            angle = np.arctan2(to @ side, to @ back) % (2 * pi)  # from the way back, turning from east toward north
            after[i] = [after[i][n] for n in np.argsort(-angle)]
        waiting.extend(after[i])
    return turn, straight


def spread(corners: np.ndarray, faces: np.ndarray, reach: np.ndarray, turn: np.ndarray, straight: np.ndarray, near: float, rounds: int = 300) -> np.ndarray:
    """Directions on the page for each corner, so that neighbours stay as far apart as they are while nothing folds or lies over something else.

    How far a corner is from the middle is left alone. Within a triangle, going at right angles to the shortest ways should turn the
    page's direction by one over the distance. That is fitted by least squares over the surface, with more weight within `near`,
    while directions may never run against `turn` on any ring around the middle. Triangles that would have to be drawn over TORN times
    too long lie where two ways round meet, and are let go.

    Components
    ----------
    - how: How are places behind a cliff laid out on the page?
    - how_parent: story_sim_flat_map_walk
    """
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import splu

    used = np.flatnonzero(turn >= 0)
    small = np.full(len(corners), -1)
    small[used] = np.arange(len(used))
    count, r, begin = len(used), reach[used], straight[used]
    f = small[faces[(turn[faces] >= 0).all(axis=1)]]
    p = corners[used][f]
    one, two = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    long = np.maximum(np.linalg.norm(one, axis=1), 1e-12)
    ax = one / long[:, None]
    out = np.cross(one, two)
    twice = np.maximum(np.linalg.norm(out, axis=1), 1e-12)
    ay = np.cross(out / twice[:, None], ax)
    x2, y2 = (two * ax).sum(axis=1), np.maximum((two * ay).sum(axis=1), 1e-9)
    # how a number at the three corners changes along ax and ay
    gx = np.stack([-1 / long, 1 / long, 0 * long], 1)
    gy = np.stack([(x2 / long - 1) / y2, -x2 / long / y2, 1 / y2], 1)
    grow = np.stack([(gx * r[f]).sum(axis=1), (gy * r[f]).sum(axis=1)], 1)
    grow /= np.maximum(np.linalg.norm(grow, axis=1, keepdims=True), 1e-9)
    middle = r[f].mean(axis=1)
    jump = np.round((begin[f] - begin[f[:, :1]]) / (2 * pi)) * 2 * pi  # triangles across the direction the count starts from
    rows = np.repeat(np.arange(len(f)), 3)
    ways = {}
    for name, (u, v) in {"across": (-grow[:, 1], grow[:, 0]), "along": (grow[:, 0], grow[:, 1])}.items():
        parts = (gx * u[:, None] + gy * v[:, None]) * middle[:, None]
        ways[name] = coo_matrix((parts.ravel(), (rows, f.ravel())), (len(f), count)).tocsr(), -(parts * jump).sum(axis=1)
    size = twice / 2 * np.maximum(1, near / np.maximum(middle, near / 5)) ** 2
    # rings: everything at one distance, in the order it is met
    width = np.median(long) * 0.7
    ring = np.floor(r / width).astype(int)
    order = np.lexsort((turn[used], ring))
    same = ring[order][1:] == ring[order][:-1]
    a, c = order[:-1][same], order[1:][same]
    first, last = order[np.r_[True, ~same]], order[np.r_[~same, True]]
    pairs = len(a) + len(first)
    left, right = np.r_[a, last], np.r_[c, first]
    beyond = np.r_[np.zeros(len(a)), np.full(len(first), 2 * pi)]
    scale = np.r_[r[a], r[first]]
    apart = coo_matrix((np.r_[-scale, scale], (np.tile(np.arange(pairs), 2), np.r_[left, right])), (pairs, count)).tocsr()
    more = beyond * scale  # next + a full turn at the end of a ring - this one must not be below nothing
    G, g0 = ways["across"]
    H, h0 = ways["along"]
    theta = begin.copy()
    hold = size.mean() * 0.5
    keep = np.ones(len(f))
    slack, pull = np.maximum(apart @ theta + more, 0), np.zeros(pairs)
    for again in range(5):
        weight = diags(size * keep)
        base = G.T @ weight @ G + H.T @ weight @ H + 1e-9 * size.mean() * diags(np.ones(count))
        aim = G.T @ (weight @ (1 - g0)) - H.T @ (weight @ h0) + 1e-9 * size.mean() * begin
        solve = splu((base + hold * apart.T @ apart).tocsc(), permc_spec="MMD_AT_PLUS_A", options=dict(SymmetricMode=True))
        for _ in range(rounds):
            theta = solve.solve(aim + hold * (apart.T @ (slack - pull - more)))
            now = apart @ theta + more
            slack = np.maximum(now + pull, 0)
            pull += now - slack
        stretch = np.hypot(G @ theta + g0, H @ theta + h0)
        keep = 1 / (1 + (stretch / 2) ** 4)
    close = r < near
    theta -= np.mean((theta - begin)[close])  # the page as a whole is not turned
    result = straight.copy()
    result[used] = theta
    return result


def beyond(land: Land, corners: np.ndarray, faces: np.ndarray, open_: np.ndarray, reached: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The edges where walked ground ends at ground too steep to walk on, and how much higher the cliff there goes, below nothing where it drops, in km.

    From each edge the steepest way up and the steepest way down are followed until the ground can be walked on again. The longer one counts.

    Components
    ----------
    - how: How is the height of a cliff known on the flat map?
    - how_parent: story_sim_flat_map_walk
    """
    key = lambda f: np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    steep = key(faces[~open_])
    code = lambda e: e[:, 0].astype("i8") * len(corners) + e[:, 1]
    edges = key(faces[open_ & reached])
    edges = edges[np.isin(code(edges), code(steep))]
    high = np.full(len(corners), np.nan)
    touched = np.unique(steep)
    high[touched] = land.height(corners[touched])
    result = np.zeros((2, len(corners)))
    walked = np.zeros(len(corners), bool)
    walked[faces[open_]] = True
    ends = np.concatenate([steep, steep[:, ::-1]])
    for n, sign in enumerate((1, -1)):
        order = np.lexsort((sign * high[ends[:, 1]], ends[:, 0]))
        best = np.arange(len(corners))
        best[ends[order, 0]] = ends[order, 1]  # the last one stays: the highest, or the lowest
        best = np.where(sign * (high[best] - high) > 0, best, np.arange(len(corners)))
        here = np.arange(len(corners))
        for step in range(200):
            going = best[here]
            here = np.where((step > 0) & walked[here], here, going)
        result[n] = np.nan_to_num(high[here] - high)
    rise = np.where(result[0] > -result[1], result[0], result[1])
    return edges, rise


def pixels(page: np.ndarray, faces: np.ndarray, size: int, high: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For each pixel of a square picture: the triangle there (-1 for none), what share each of its corners has, and how many triangles are there.

    `page` is where corners are, in pixels. Where several triangles are, the one that is highest by `high` is taken.

    Components
    ----------
    - how: How does a surface of triangles become a picture?
    - how_parent: city_map.painted
    """
    corner = page[faces]
    low = np.clip(np.ceil(corner.min(axis=1) - 0.5), 0, size).astype(int)
    wide = np.clip(np.floor(corner.max(axis=1) - 0.5) + 1, 0, size).astype(int) - low
    which, share = np.full(size * size, -1), np.zeros((size * size, 3), "f4")
    times, top = np.zeros(size * size, int), np.full(size * size, -np.inf)
    side = lambda p, q, r: (q[:, 0] - p[:, 0]) * (r[:, 1] - p[:, 1]) - (q[:, 1] - p[:, 1]) * (r[:, 0] - p[:, 0])
    whole = side(*corner.transpose(1, 0, 2))
    drawn = np.flatnonzero((wide > 0).all(axis=1) & (np.abs(whole) > 1e-9))
    amount = wide[drawn].prod(axis=1)
    for part in np.array_split(drawn, max(1, int(amount.sum() // 4_000_000))):
        many = wide[part].prod(axis=1)
        tri = np.repeat(part, many)
        nth = np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many)
        x, y = low[tri, 0] + nth % wide[tri, 0], low[tri, 1] + nth // wide[tri, 0]
        at, (p, q, r) = np.stack([x, y], 1) + 0.5, corner[tri].transpose(1, 0, 2)
        parts = np.stack([side(q, r, at), side(r, p, at), side(p, q, at)], 1) / whole[tri][:, None]
        hit = (parts > 0).all(axis=1)
        tri, parts, spot = tri[hit], parts[hit], (y * size + x)[hit]
        np.add.at(times, spot, 1)
        above = (parts * high[faces[tri]]).sum(axis=1) if high is not None else np.zeros(len(tri))
        order = np.argsort(above, kind="stable")
        tri, parts, spot, above = tri[order], parts[order], spot[order], above[order]
        best = above >= top[spot]
        which[spot[best]], share[spot[best]], top[spot[best]] = tri[best], parts[best], above[best]
    return which.reshape(size, size), share.reshape(size, size, 3), times.reshape(size, size)


PAPER, INK, RED = np.array([247, 243, 234.0]), (62, 52, 44), (178, 52, 44)
LOWLAND, HIGHLAND = np.array([240, 226, 194.0]), np.array([196, 160, 114.0])
SHALLOW, DEEP = np.array([176, 214, 201.0]), np.array([70, 140, 148.0])
STEEP, GLOW, ROCK = np.array([190, 118, 104.0]), np.array([255, 243, 160.0]), (112, 74, 58)


def painted(land: Land, corners: np.ndarray, faces: np.ndarray, page: np.ndarray, size: int, step: float, most: float, high: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """A picture of the surface and how many times each pixel was drawn: land by height with lines every `step` km, water by depth, where it glows, and in red where it is steeper than `most`.

    Components
    ----------
    - how: How do height, water, light and steepness show on the flat map?
    """
    used = np.unique(faces)
    lean, under = np.zeros(len(corners)), np.zeros(len(corners))
    out = -land.climb(land.ground, corners[used])
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
    lean[used] = np.degrees(np.arccos(np.clip(-(out * land.down(corners[used])).sum(axis=1), -1, 1)))
    wet = used[land.wet(corners[used])]
    under[wet] = land.deep(corners[wet]) * b.SCALE
    which, share, times = pixels(page, faces, size, high)
    seen = which >= 0
    mix = lambda values: np.einsum("pc,pc...->p...", share[seen], values[faces[which[seen]]])
    place = mix(corners)
    water, height = land.wet(place), land.height(place)
    fade = lambda values, low, top: np.clip((values - low) / (top - low), 0, 1)[:, None]
    blend = lambda one, other, much: one + (other - one) * much
    tilt = mix(lean)
    dry = blend(LOWLAND, HIGHLAND, fade(height, 0, 6))
    dry = blend(dry, dry * 0.80, fade(tilt, 10, 60))
    meets = np.degrees(np.arcsin(np.clip(np.abs(land.at(land.slant, place)), 0, 1)))
    dry = blend(dry, GLOW, 0.8 * (1 - fade(meets, 6 - b.FADE, 6)))
    dry = blend(dry, STEEP, 0.7 * fade(tilt, most + 2, most + 6))
    colour = np.full((size, size, 3), PAPER)
    colour[seen] = np.where(water[:, None], blend(SHALLOW, DEEP, fade(mix(under), 0, 5) ** 0.7), dry)
    level, sea = np.full((2, size, size), np.nan)
    level[seen], sea[seen] = height, water
    slope = np.hypot(*np.gradient(level))
    for every, dark, wide in ((step, 0.4, size / 3200), (5 * step, 0.7, size / 1900)):
        off = np.abs(level - np.round(level / every) * every) / np.maximum(slope, 1e-9)
        line = np.clip(1.5 * wide - off, 0, 1) * dark * (sea == 0) * (np.round(level / every) > 0) * (slope < every / 6)
        colour = blend(colour, np.array([120, 88, 60.0]), np.nan_to_num(line)[..., None])
    colour[(maximum_filter(sea == 1, 5) & maximum_filter(sea == 0, 5)) & seen] = (52, 92, 98)
    return colour, times


def on_page(flat: np.ndarray, far: float, size: int) -> np.ndarray:
    # pixels on a square picture `size` wide for places in km from its middle, `far` km being just inside its edge
    return flat * (1, -1) / far * size / 2 * 0.985 + size / 2


class Map:
    """The surface around the city laid flat out to `far` km. With `most`, ground steeper than that many degrees can't be crossed.

    Components
    ----------
    - how: How does every place within reach get a spot on the page?
    - how_parent: city_map.drawing
    """

    def __init__(self, land: Land, far: float, cell: float, most: float | None, by_boat: bool = True, spread_out: bool = True):
        self.land, self.far = land, far
        way = bearings(land, land.city)
        self.corners, self.faces = surface(land.inside, land.city, far / b.SCALE * 1.06, cell)
        self.lean, self.wet = leaning(land, self.corners, self.faces)
        self.open = (np.ones(len(self.faces), bool) if most is None else self.lean <= most) & (by_boat | ~self.wet)
        near = np.linalg.norm(self.corners - land.city, axis=1)
        start = self.corners[near.argmin()]
        reach, bearing, self.past = travelled(self.corners, self.faces[self.open], start, way[0], way[1], far / b.SCALE * 1.03)
        self.straight = bearing
        if most is not None and spread_out:
            turn, going = in_turn(self.corners, self.faces[self.open], reach, bearing, self.past)
            bearing = spread(self.corners, self.faces[self.open], reach, turn, going, 1.0)
        self.reach, self.bearing, self.flat = reach * b.SCALE, bearing, laid_out(reach, bearing) * b.SCALE
        self.size, self.big, self.small = pulled(self.corners * b.SCALE, self.faces, self.flat)
        # which way round triangles go on the page, as seen there
        self.hand = 1 if np.median(np.linalg.det(np.stack([on_page(self.flat, far, 100)[self.faces[:, k]] - on_page(self.flat, far, 100)[self.faces[:, 0]] for k in (1, 2)], 1))[self.open & (self.small > 0)]) > 0 else -1
        self.there = self.open & np.isfinite(reach[self.faces]).all(axis=1)
        self.kept = self.there & (self.big < TORN) & (self.small > 0)
        if most is not None and spread_out:
            self.once()

    def once(self, size: int = 2000) -> None:
        """Leave out triangles that are mostly drawn over by ones drawn truer, so that each place on the page is one place on the ground."""
        for _ in range(3):
            some = np.flatnonzero(self.kept)
            page, score = on_page(self.flat, self.far, size), np.zeros(len(self.corners))
            worst = np.where(self.kept, self.big, 0)
            for k in range(3):
                np.maximum.at(score, self.faces[some, k], worst[some])
            which, _, times = pixels(page, self.faces[some], size, -score)
            if not (times > 1).any():
                break
            won = np.bincount(which[which >= 0], minlength=len(some))
            size_ = np.abs(self.size * self.big * self.small)[some] * (size / 2 * 0.985 / self.far) ** 2
            crowded = np.zeros(len(some), bool)
            crowded[np.unique(which[times > 1])] = True
            near = np.isin(self.faces[some], np.unique(self.faces[some][crowded])).any(axis=1)
            self.kept[some[(won < size_ * 0.5) & (size_ > 1) & (near | (won == 0))]] = False

    def nearest(self, place: np.ndarray) -> int:
        """The corner nearest to a place among those with a way."""
        return int(np.where(np.isfinite(self.reach), np.linalg.norm(self.corners - place, axis=1), np.inf).argmin())

    def road(self, corner: int) -> np.ndarray:
        """The shortest way from the city to a corner, on the page in km."""
        line = [corner]
        while self.past[line[-1]] >= 0:
            line.append(self.past[line[-1]])
        way = np.vstack([self.flat[line], [[0, 0]]])
        for _ in range(12):
            way[1:-1] = (way[:-2] + 2 * way[1:-1] + way[2:]) / 4
        return way

    def picture(self, size: int, step: float, most: float, cliffs: bool) -> tuple[np.ndarray, np.ndarray]:
        """The map twice as large as `size`, made small, with the cliffs around the ground that was walked."""
        from PIL import Image, ImageDraw

        full = 2 * size
        page = on_page(self.flat, self.far, full)
        colour, times = painted(self.land, self.corners, self.faces[self.kept], page, full, step, most)
        if cliffs:
            marks = Image.new("L", (full, full), 0)
            draw = ImageDraw.Draw(marks)
            free = maximum_filter(times == 0, 7)
            room = distance_transform_edt(times == 0)
            for line, side, high in self.rims(page):
                draw.line([tuple(p) for p in line], fill=255, width=full // 700)
                for foot, out, rise in zip(line, side, high):
                    long = np.clip(abs(rise) * TICK, 0.008 * self.far, 0.08 * self.far) * full / 2 * 0.985 / self.far
                    along = foot + out * np.arange(4, long, 4)[:, None]
                    at = np.clip(along.astype(int), 0, full - 1)
                    space = room[at[:, 1], at[:, 0]]
                    back = np.flatnonzero(space < np.maximum.accumulate(space) - 3)  # nearer to the ground beyond than to this one
                    tip = along[back[0] if len(back) else -1] if len(along) else foot
                    thick = np.array([-out[1], out[0]]) * full / 1000
                    top, low = (foot, tip) if rise < 0 else (tip, foot)  # the thick end is up
                    draw.polygon([tuple(top - thick), tuple(top + thick), tuple(low)], fill=255)
            much = np.asarray(marks)[..., None] / 255 * free[..., None]
            colour = colour + (np.array(ROCK) - colour) * much
        line = np.arange(full) - full / 2 + 0.5
        colour[np.hypot(line, line[:, None]) > full / 2 * 0.985] = PAPER
        return np.asarray(Image.fromarray(np.clip(colour, 0, 255).astype("u1")).resize((size, size), Image.LANCZOS)), times

    def rims(self, page: np.ndarray, apart: float = 0.011) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
        """The edges of cliffs as smooth lines of points a set way apart: where they are, which way is off the walked ground, and how much higher the cliff goes."""
        edges, rise = beyond(self.land, self.corners, self.faces, self.open, self.there)
        here = self.faces[self.kept]
        ends = np.concatenate([here[:, [0, 1]], here[:, [1, 2]], here[:, [2, 0]]])
        code = lambda e: np.sort(e, axis=1) @ np.array([len(self.corners), 1])
        ends = ends[np.isin(code(ends), code(np.unique(edges, axis=0)))]  # each keeps the way round its triangle
        after = {}
        for one, two in ends.tolist():
            after.setdefault(one, []).append(two)
        starts = [one for one in after if one not in set(ends[:, 1].tolist())] + list(after)
        lines = []
        step = apart * np.ptp(page[:, 0]) / 2
        for one in starts:
            chain = [one]
            while after.get(chain[-1]):
                chain.append(after[chain[-1]].pop())
            if len(chain) < 3:
                continue
            line, high = page[chain], rise[chain]
            gone = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
            count = max(3, int(gone[-1] / step) + 1)
            if gone[-1] < step:
                continue
            at = np.linspace(0, gone[-1], 4 * count)
            fine = np.stack([np.interp(at, gone, line[:, k]) for k in range(2)], 1)
            shut = chain[0] == chain[-1]
            wide = "wrap" if shut else "nearest"
            fine, high = gaussian_filter1d(fine, 1.5, axis=0, mode=wide), gaussian_filter1d(np.interp(at, gone, high), 6, mode=wide)
            ahead = gaussian_filter1d(np.gradient(fine, axis=0), 4, axis=0, mode=wide)
            out = np.stack([ahead[:, 1], -ahead[:, 0]], 1) * self.hand
            out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
            lines.append((fine[::4], out[::4], high[::4]))
        return lines


TICK = 0.35  # km on the page for each km a cliff is high


class Page:
    """A sheet of paper with maps and words on it.

    Components
    ----------
    - how: How do names stay easy to read over the flat map?
    - how_parent: city_map.drawing
    """

    def __init__(self, wide: int, tall: int):
        from PIL import Image, ImageDraw

        self.sheet = Image.new("RGB", (wide, tall), tuple(PAPER.astype(int)))
        self.pen = ImageDraw.Draw(self.sheet)

    def say(self, at, text: str, size: int = 34, kind: str = "Serif", anchor: str = "mm", fill=INK, halo: int = 6, under=tuple(PAPER.astype(int)), align: str = "center") -> None:
        """Words, with an edge of paper around them."""
        from PIL import ImageFont

        font = ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVu{kind}.ttf", size)
        self.pen.text(tuple(at), text, font=font, anchor=anchor, fill=fill, stroke_width=halo, stroke_fill=under, align=align, spacing=size * 0.35)

    def place(self, picture: np.ndarray, at: tuple[int, int]) -> None:
        """A picture on the page."""
        from PIL import Image

        self.sheet.paste(Image.fromarray(picture), at)

    def dot(self, at, colour, size: int = 12) -> None:
        """A mark on a place."""
        x, y = at
        self.pen.ellipse([x - size, y - size, x + size, y + size], fill=colour, outline=(255, 255, 255), width=max(3, size // 4))

    def dotted(self, line: np.ndarray, colour, size: float, apart: float) -> None:
        """A line of dots."""
        gone = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        for at in np.arange(0, gone[-1], apart):
            x, y = (np.interp(at, gone, line[:, k]) for k in range(2))
            self.pen.ellipse([x - size, y - size, x + size, y + size], fill=colour)

    def rings(self, corner: tuple[int, int], size: int, far: float, every: float, bearing: float, words: int) -> None:
        """Rings of equal travel around the middle of a map."""
        middle = np.array(corner) + size / 2
        for n in range(1, int(np.ceil(far / every))):
            half = n * every / far * size / 2 * 0.985
            turn = np.radians(np.arange(0, 360, 360 / max(12, round(2 * pi * half / 22))))
            for a in turn:
                p = middle + half * np.array([np.cos(a), np.sin(a)])
                q = middle + half * np.array([np.cos(a + 9 / half), np.sin(a + 9 / half)])
                self.pen.line([*p, *q], fill=(88, 78, 70), width=2)
            at = middle + half * np.array([np.cos(np.radians(bearing)), np.sin(np.radians(bearing))])
            self.say(at, f"{n * every:g} km", words, halo=5)


def long_ways(walk: Map, over: Map, count: int = 2, most: float = 14.5, apart: float = 8.0) -> list[tuple[int, float, float]]:
    """The dry places whose way is lengthened most by cliffs, far apart on the page: the corner, the way there, and the way over the cliffs, in km.

    Components
    ----------
    - how: How are the ways that cliffs lengthen most found?
    - how_parent: city_map.drawing
    """
    extra = np.where(np.isfinite(walk.reach) & (walk.reach < most) & ~walk.land.wet(walk.corners), walk.reach - np.where(np.isfinite(over.reach), over.reach, 1e9), -np.inf)
    extra[~np.isin(np.arange(len(extra)), walk.faces[walk.kept])] = -np.inf
    found = []
    for _ in range(count):
        one = int(extra.argmax())
        found.append((one, float(walk.reach[one]), float(over.reach[one])))
        extra[np.linalg.norm(walk.flat - walk.flat[one], axis=1) < apart] = -np.inf
    return found


def told(it: Map, over: Map, within: float = 15.0) -> dict:
    """How much of the ground within `within` km over the surface can be reached, what is cut off, and how much longer ways get.

    Components
    ----------
    - how: How are limits on steepness compared?
    - how_parent: story_sim_flat_map_walk
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    around = ~it.wet & (over.reach[it.faces].max(axis=1) <= within)
    all_ = it.size[around].sum()
    f = it.faces[it.open]
    _, piece = connected_components(coo_matrix((np.ones(3 * len(f)), (f.ravel(), np.roll(f, 1, axis=1).ravel())), (len(it.corners),) * 2), directed=False)
    home = piece[np.flatnonzero(it.reach == it.reach.min())[0]]
    joined = piece[it.faces[:, 0]] == home
    both = np.isfinite(it.reach) & np.isfinite(over.reach) & (over.reach > 1)
    share = lambda which: round(float(it.size[around & it.open & which].sum() / all_), 3)
    apart = np.bincount(piece[it.faces[:, 0]][around & it.open & ~joined], it.size[around & it.open & ~joined])
    strait = it.nearest(ocean.WATCHED)
    return {"ground, km2": round(float(all_)), "too steep": round(float(it.size[around & ~it.open].sum() / all_), 3), "reached within the same way": share(it.reach[it.faces].max(axis=1) <= within),
            "joined to the city, by a way of any length": share(joined), "gentle enough, but cut off": share(~joined), "largest piece cut off, km2": round(float(apart.max()) if len(apart) else 0, 1),
            "ways longer by, median and one in ten": np.percentile((it.reach / over.reach)[both] - 1, [50, 90]).round(3).tolist(), "to the strait, km": [round(float(it.reach[strait]), 1), round(float(np.linalg.norm(it.corners[strait] - ocean.WATCHED) * b.SCALE), 1)]}


def bands(it: Map, shown: np.ndarray, big: np.ndarray, small: np.ndarray, reach: np.ndarray) -> list[str]:
    """How much is shown at growing distances, and the middle values of how the map changes areas and angles there.

    Components
    ----------
    - how: How do size and shape change further out on the page?
    - how_parent: city_map.drawing
    """
    rows, far = [], reach[it.faces].max(axis=1)
    for low, top in ((0, 1), (1, 3), (3, 5), (5, 7), (7, 10), (10, 13), (13, 16)):
        band = it.open & (far > low) & (far <= top)
        some = band & shown
        order = lambda v: v[some][np.argsort(v[some])][np.searchsorted(np.cumsum(it.size[some][np.argsort(v[some])]), it.size[some].sum() / 2)]
        rows.append(f"{low}-{top} km: shows {it.size[some].sum() / it.size[band].sum():.0%} of {it.size[band].sum():.0f} km2, areas x{order(big * small):.2f}, angles off by up to {order(np.degrees(2 * np.arcsin(np.clip((big - small) / np.maximum(big + small, 1e-9), 0, 1)))):.0f} degrees")
    return rows


def from_above(over: Map, size: int, most: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """The surface seen from straight above the city, which triangles show there, and how much each is drawn too long.

    Components
    ----------
    - how: How much of the ground is hidden when looked at from the sky?
    - how_parent: story_sim_flat_map_above
    """
    from PIL import Image

    place = (over.corners - over.land.city) @ bearings(over.land, over.land.city).T * b.SCALE
    page = on_page(place[:, :2], over.far, 2 * size)
    colour, _ = painted(over.land, over.corners, over.faces, page, 2 * size, 1.0, most, place[:, 2])
    line = np.arange(2 * size) - size + 0.5
    colour[np.hypot(line, line[:, None]) > size * 0.985] = PAPER
    which = pixels(page, over.faces, 2 * size, place[:, 2])[0]
    top = np.full(which.shape, -np.inf)
    top[which >= 0] = place[over.faces[which[which >= 0]]].mean(axis=1)[:, 2]
    middle = place[over.faces].mean(axis=1)
    at = np.clip(on_page(middle[:, :2], over.far, 2 * size).astype(int), 0, 2 * size - 1)
    shows = middle[:, 2] > top[at[:, 1], at[:, 0]] - 0.2
    _, big, small = pulled(over.corners * b.SCALE, over.faces, place[:, :2])
    return np.asarray(Image.fromarray(np.clip(colour, 0, 255).astype("u1")).resize((size, size), Image.LANCZOS)), shows, big, np.abs(small)


WHOLE, CLOSE, MOST = 16.0, 3.0, 45.0  # km from the city to the edges of the two maps, and the steepest ground people cross, in degrees


def names(page: Page, walk: Map, corner: tuple[int, int], size: int, words: int) -> None:
    # the names of the places the maps share, at where they are on this map
    at = lambda place: on_page(walk.flat[walk.nearest(place)][None], walk.far, size)[0] + corner
    strait, middle = at(ocean.WATCHED), np.array(corner) + size / 2
    page.dot(strait, (40, 60, 70), words // 3)
    page.say(strait + (-words * 0.6, -words * 0.8), "the strait", words, anchor="rm")
    page.dot(middle, RED, words // 3)
    page.say(middle + (-words * 0.7, 0), "Shore city", words, "Serif-Bold", "rm")


def drawing(path: str, out: str, most: float = MOST) -> dict:
    """The walking map with the nearest land larger, and beside `out` a comparison of three ways to lay the land flat. Returns the numbers.

    Components
    ----------
    - how: How are different ways to flatten the ground compared in pictures and numbers?
    """
    land = Land(path)
    over = Map(land, WHOLE, 0.045, None)
    walk = Map(land, WHOLE, 0.045, most)
    close = Map(land, CLOSE, 0.016, most)
    report = {"limits": {f"{limit:g} degrees, {'by boat too' if boat else 'on foot only'}": told(walk if (limit, boat) == (most, True) else Map(land, WHOLE, 0.045, limit, boat, False), over) for limit in (30.0, 45.0, 60.0) for boat in (True, False)}}
    size, left, top = 1900, 50, 240
    colour, times = walk.picture(size, 1.0, most, True)
    page = Page(2000, 3270)
    page.say((1000, 72), "Shore city and the land around it", 64, "Serif-Bold")
    page.say((1000, 168), f"The distance from the city is the length of the shortest way there, by land or boat,\ngoing round ground steeper than {most:g}°", 40)
    page.place(colour, (left, top))
    page.rings((left, top), size, WHOLE, 5, 78, 38)
    report["ways"] = []
    ways = [(walk.nearest(ocean.WATCHED), None, None), *long_ways(walk, over)]
    for one, _, _ in ways:
        page.dotted(on_page(walk.road(one), WHOLE, size) + (left, top), RED, 4.5, 17)
        long, short = float(walk.reach[one]), float(over.reach[one])
        report["ways"].append({"to": (walk.corners[one] % land.box).round(2).tolist(), "km": round(long, 1), "over the cliffs, km": round(short, 1)})
    names(page, walk, (left, top), size, 50)
    spots = [on_page(walk.flat[one][None], WHOLE, size)[0] + (left, top) for one, _, _ in ways]
    page.say(spots[0] + (-28, 28), f"{report['ways'][0]['km']:g} km", 38, "Serif-Bold", "rm", RED)
    for spot, way in zip(spots[1:], report["ways"][1:]):
        page.dot(spot, RED, 10)
        page.say(spot + (0, 66), f"{way['km']:g} km\n({way['over the cliffs, km']:g} km over cliffs)", 38, "Serif-Bold", "mm", RED)
    white = dict(fill=(255, 255, 255), halo=0)
    page.say((left + 800, top + 330), "the channel\nthat leaves the box", 54, **white)
    page.say((left + 850, top + 1570), "the central sea", 54, **white)
    page.say((left + 1262, top + 1130), "too steep\nto walk", 44, fill=(130, 110, 98))
    page.say((left + 330, top + 985), "too steep\nto walk", 44, fill=(130, 110, 98))
    page.say((150, 330), "N", 48, "Serif-Bold")
    page.pen.line([(150, 470), (150, 385)], fill=INK, width=6)
    page.pen.polygon([(150, 362), (132, 404), (168, 404)], fill=INK)
    page.say((60, 505), "by convention,\ntoward\nthe water", 32, anchor="la", align="left")

    low = 2300
    page.say((500, low - 38), "The nearest 3 km", 44, "Serif-Bold")
    page.place(close.picture(900, 0.1, most, True)[0], (50, low))
    page.rings((50, low), 900, CLOSE, 1, 60, 38)
    site = np.array(LocalFrame.of(rows_of(SHORE, "local_frame")["shore_site"][0]).origin)
    save, middle = close.nearest(site), np.array([500, low + 450])
    spot = on_page(close.flat[save][None], CLOSE, 900)[0] + (50, low)
    half = b.FOOTING * b.SCALE / CLOSE * 450 * 0.985
    page.pen.ellipse([*(middle - half), *(middle + half)], outline=RED, width=5)
    page.dotted(on_page(close.road(save), CLOSE, 900) + (50, low), RED, 4, 15)
    page.say(middle + (-half - 14, 0), "Shore city", 42, "Serif-Bold", "rm")
    page.dot(spot, (40, 60, 70), 11)
    page.say(spot + (24, -20), f"site of the Shore save\n{close.reach[save] * 1000:.0f} m", 38, anchor="lm", align="left")
    report["save, km"] = [round(float(close.reach[save]), 2), round(float(np.linalg.norm(close.corners[save] - site) * b.SCALE), 2)]

    x, y = 1000, low - 20
    line = lambda text, down=0: page.say((x + 76, y + 18 + down), text, 36, anchor="lm", halo=0)
    for fill, text in (((LOWLAND + HIGHLAND) / 2, "land, a line for each km of height"), (GLOW, "ground that glows"), ((SHALLOW + DEEP) / 2, "water, darker where deeper")):
        page.pen.rectangle([x, y, x + 56, y + 36], fill=tuple(np.array(fill).astype(int)), outline=(120, 110, 96), width=2)
        line(text)
        if text.startswith("land"):
            line("(100 m in the small map)", 50)
            y += 50
        y += 66
    page.pen.line([x, y + 4, x + 56, y + 4], fill=ROCK, width=4)
    for n in range(4):
        page.pen.polygon([(x + 4 + 15 * n, y + 6), (x + 12 + 15 * n, y + 6), (x + 8 + 15 * n, y + 38)], fill=ROCK)
    line("cliff: strokes are thick at the top,")
    line("thin at the foot, longer if higher", 50)
    y += 116
    page.dotted(np.array([[x, y + 18], [x + 60, y + 18]]), RED, 4.5, 17)
    line("shortest way from the city")
    page.say((x, y + 74), "True: how far each place is from the city.\nApproximate: directions, and sizes far out.\n\nBlank: too steep, cut off by cliffs, or further.\nThe page has less room than this folded land,\nso some neighbours are drawn apart.\n\nThe simulation shows nothing smaller than\nabout 900 m, so small cliffs are missing.\nHeights are by gravity's pull at the city.", 36, anchor="la", halo=0, align="left")
    page.sheet.save(out, optimize=True)

    # three ways to lay it flat
    small = 940
    three = Page(3000, 1330)
    above, shows, big, thin = from_above(over, small, most)
    within = over.reach[over.faces].max(axis=1) <= WHOLE
    hidden = 1 - over.size[within & shows].sum() / over.size[within].sum()
    torn = 1 - over.size[within & over.kept].sum() / over.size[within].sum()
    pictures = ((walk.picture(small, 1.0, most, True)[0], "Walking", f"distance along ways that avoid ground over {most:g}°,\nneighbours kept together"),
                (over.picture(small, 1.0, most, False)[0], "Straight over everything", f"direction and distance as if cliffs were no trouble;\nleaves out {torn:.0%} of the surface, squeezes the rest"),
                (above, "From straight above", f"no distances along the ground;\nhides {hidden:.0%} of the surface within 16 km of travel"))
    three.say((1500, 60), "The same 16 km around Shore city, laid flat in three ways", 54, "Serif-Bold")
    for n, (picture, title, note) in enumerate(pictures):
        corner = (45 + 985 * n, 270)
        three.place(picture, corner)
        three.say((corner[0] + small / 2, 150), title, 44, "Serif-Bold")
        three.say((corner[0] + small / 2, 218), note, 28)
        if n < 2:
            three.rings(corner, small, WHOLE, 5, 78, 24)
            names(three, (walk, over)[n], corner, small, 30)
        else:
            three.dot((corner[0] + small / 2, corner[1] + small / 2), RED, 10)
            three.say((corner[0] + small / 2 - 22, corner[1] + small / 2), "Shore city", 30, "Serif-Bold", "rm")
    three.pen.rectangle([1130, 1252, 1175, 1284], fill=tuple((LOWLAND + 0.7 * (STEEP - LOWLAND)).astype(int)), outline=(120, 110, 96), width=2)
    three.say((1195, 1268), f"steeper than {most:g}°, or hanging over, where drawn", 30, anchor="lm")
    three.sheet.save(str(Path(out).with_name(Path(out).stem + "_compare.png")), optimize=True)
    report |= {"drawn more than once": round(float((times > 1).sum() / (times > 0).sum()), 5), "hidden from above": round(float(hidden), 3), "left out by the plain map": round(float(torn), 3),
               "directions off within 1, 3 and 5 km, half and nine in ten": [np.degrees(np.percentile(np.abs((walk.bearing - walk.straight + pi) % (2 * pi) - pi)[walk.reach < k], [50, 90])).round(1).tolist() for k in (1, 3, 5)],
               "walking": bands(walk, walk.kept, walk.big, walk.small, walk.reach), "plain": bands(over, over.kept, over.big, over.small, over.reach), "above": bands(over, shows, big, thin, over.reach)}
    return report


def one_up(land: Land, frame: LocalFrame, wide: float) -> tuple[float, float]:
    """How far up turns from the middle's within a square scene `wide` metres across, in degrees, and the share of it with ground or water under other ground.

    A spot counts as covered when the way straight down over it, from the scene's own width above to as much below, enters ground or
    water more than once.

    Components
    ----------
    - how: How is it checked that a scene is small enough for a 3/4 view?
    - how_parent: story_sim_flat_map
    """
    line = np.linspace(-wide / 2, wide / 2, 17)
    drop = np.arange(wide, -wide, -min(wide / 20, 25.0))
    x, y, z = np.meshgrid(line, line, drop, indexing="ij")
    axes = np.array([frame.east, frame.north, frame.up])
    solid = land.inside(np.array(frame.origin) + np.stack([x, y, z], -1).reshape(-1, 3) @ axes / frame.metres_per_unit).reshape(x.shape) > 0
    enters = solid[..., 0] + (solid[..., 1:] & ~solid[..., :-1]).sum(axis=-1)
    first = np.where(solid.any(axis=-1), solid.argmax(axis=-1), len(drop) // 2)  # the ground or water one stands on
    stood = np.array(frame.origin) + np.stack([x[..., 0], y[..., 0], drop[first]], -1).reshape(-1, 3) @ axes / frame.metres_per_unit
    turned = np.degrees(np.arccos(np.clip(land.down(stood) @ land.down(np.array(frame.origin)[None])[0], -1, 1)))
    return float(turned.max()), float((enters > 1).mean())


def for_viewer(path: str, save: str) -> list[str]:
    """Draw every map the save's `flat_map` rows name, into the files they name: the picture, names and ways on it, and the page spot of many places.

    Lengths on the page are in km from the middle, x east-like and y north-like; places are in the box's units.

    Components
    ----------
    - how: How does the World Viewer get a map that knows where every place is?
    - how_parent: city_map.drawing
    """
    from PIL import Image

    land, written = Land(path), []
    frames = rows_of(Path(save), "local_frame")
    for who, rows in rows_of(Path(save), "flat_map").items():
        middle = np.array(LocalFrame.of(frames[who][0]).origin)
        assert np.linalg.norm(middle - land.city) < 1e-4, f"{who} is not around the city that {path} was made for"
        for row in rows:
            far, most = float(row["radius"]), row.get("steepest")
            cell = 0.045 * (far / WHOLE) ** 0.62
            walk = Map(land, far, cell, most)
            whole = far >= WHOLE
            colour, _ = walk.picture(2800 if whole else 1800, 1.0 if whole else 0.1, most or 90.0, most is not None)
            drawn = io.BytesIO()
            Image.fromarray(colour).save(drawn, "WEBP", quality=88, method=6)
            used = np.unique(walk.faces[walk.kept])
            _, some = np.unique(np.floor(walk.corners[used] * b.SCALE / (far / 45)).astype(int), axis=0, return_index=True)
            some = used[some]
            strait = walk.nearest(ocean.WATCHED)
            ways, names = [], []
            if whole:
                names = [{"text": "the strait", "at": walk.flat[strait].round(2).tolist(), "dot": True}, *NAMES]
                for one, _, straight in [(strait, 0, None), *long_ways(walk, Map(land, far, cell, None))]:
                    ways.append({"line": walk.road(one)[::4].round(2).tolist(), "km": round(float(walk.reach[one]), 1), "over": straight and round(straight, 1)})
            told_ = {"radius": far, "edge": 0.985, "city": round(b.FOOTING * b.SCALE, 3), "names": names, "ways": ways, "image": "data:image/webp;base64," + base64.b64encode(drawn.getvalue()).decode(),
                     "places": walk.corners[some].round(4).tolist(), "page": walk.flat[some].round(3).tolist()}
            out = HERE.parents[1] / row["file"]
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(told_, separators=(",", ":")) + "\n")
            written.append(f"{out} {out.stat().st_size // 1024} KB, {len(some)} places, picture {drawn.tell() // 1024} KB")
    return written


NAMES = [{"text": "the channel that\nleaves the box", "at": [-2.6, 10.4], "sea": True}, {"text": "the central sea", "at": [-1.7, -10.6], "sea": True},
         {"text": "too steep to walk", "at": [5.4, -3.0], "soft": True}, {"text": "too steep to walk", "at": [-10.4, -0.8], "soft": True}]  # where there is room for them on the walking map


if __name__ == "__main__":
    if sys.argv[1] == "--viewer":
        print("\n".join(for_viewer(*sys.argv[2:4])))
    else:
        print(json.dumps(drawing(*sys.argv[1:3]), indent=1))

"""Build the page where Allsides' scale, sea, light and city can be changed and looked at in 3D.

    python apps/cosmic_web/build_world.py SNAPSHOT_DIR OCEAN_DIR OUT_DIR

OCEAN_DIR is what ocean.py wrote its ocean and town to. Heat and speed are measured there the first time, which takes a few minutes.
Writes index.html, and land.json and regions.json (regions.py), which are served beside it. Lengths are in Mpc/h, one of which is build.SCALE km.
Everything is moved so that the deepest place of the sea is in the middle: the box repeats, so any place can be.

Components
----------
- how: How is everything the page shows prepared?
- how_parent: story_sim_world_explorer
"""
from __future__ import annotations

import base64
import gzip
import json
import shutil
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt, label, map_coordinates, maximum_filter, minimum_filter
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes
from skimage.morphology import reconstruction
from skimage.segmentation import watershed

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "scripts")]
import build as b  # noqa: E402

GRID = 256  # cells across the box for the land; height, heat and speed get half as many
BAND = 0.5  # how far from the surface, in the logarithm of the density, the land is told apart
PATCH, PATCH_GRID = 4.0, 128  # Mpc/h across the finer land around Shore city, and its cells
MEASURED = 24_000  # places on the ground, every piece of it equally likely, on which the page measures depths and shares
POND = 200  # cells: smaller waters are left out, as in render.still
LOWERED = -1.5712  # how much lower the seas stand in the page than in the water that was let fall, in the potential of gravity, as in world.html
SEEDS = {"few": 3636, "middle": 1}  # the draws of spots in the pictures of the new Shore city
PRESETS = {"few": 0.10, "middle": 0.18}  # how far each kind reaches, as in render.SPOTS


def packed(values: np.ndarray, across: tuple[int, ...] = ()) -> str:
    """A field of whole numbers, as differences between neighbours along the axes in `across`, its bytes sorted by weight, compressed.

    Components
    ----------
    - how: How does a big field of numbers get small?
    - how_parent: story_sim_world_packing
    """
    for axis in across:
        values = np.diff(values, axis=axis, prepend=np.zeros_like(np.take(values, [0], axis)))
    raw = values.ravel().view("u1").reshape(-1, values.itemsize).T
    return base64.b64encode(gzip.compress(raw.tobytes(), 9, mtime=0)).decode()


def unpacked(text: str, kind: str, shape: tuple[int, ...], across: tuple[int, ...] = ()) -> np.ndarray:
    """What `packed` was given. The page does the same in its own way.

    Components
    ----------
    - how: How are big fields checked after being made small?
    - how_parent: story_sim_world_packing
    """
    raw = np.frombuffer(gzip.decompress(base64.b64decode(text)), "u1").reshape(np.dtype(kind).itemsize, -1).T
    values = np.ascontiguousarray(raw).view(kind).reshape(shape)
    for axis in reversed(across):
        values = np.cumsum(values, axis=axis, dtype=kind)
    return values


def steps(values: np.ndarray, count: int) -> tuple[np.ndarray, list[float]]:
    """Numbers as whole steps from 0 to `count`, and the first number and the size of a step.

    Components
    ----------
    - how: How exactly is a height or a temperature kept?
    - how_parent: story_sim_world_packing
    """
    low, size = float(values.min()), float(values.max() - values.min()) / count
    return np.round((values - low) / size).astype("u2" if count > 255 else "u1"), [low, size]


def halved(field: np.ndarray, how=np.mean) -> np.ndarray:
    """A field on half as many cells each way.

    Components
    ----------
    - how: How are fields without fine detail made coarser?
    - how_parent: story_sim_world_packing
    """
    n = len(field) // 2
    return how(field.reshape(n, 2, n, 2, n, 2), axis=(1, 3, 5))


def seas(high: np.ndarray, free: np.ndarray, water: np.ndarray, pond: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Which sea's water each cell would get if seas rose, how high it must stand to get there, each sea's level now, and the lowest pass between any two.

    `high` is the potential of gravity, `free` where there is no ground, `water` where there is water now. The box repeats. Sea 0 is the largest.
    Water reaches a place once its level is above the highest point of the lowest way there.

    Components
    ----------
    - how: How does rising water spread over the land?
    """
    names, count = label(water & free)
    parent = np.arange(count + 1)

    def root(a: int) -> int:
        while parent[a] != a:
            a = parent[a]
        return a

    for axis in range(3):
        first, last = np.take(names, 0, axis), np.take(names, -1, axis)
        both = (first > 0) & (last > 0)
        for one, other in set(zip(first[both].tolist(), last[both].tolist())):
            parent[root(one)] = root(other)
    names = np.array([root(a) for a in range(count + 1)])[names]
    sizes = np.bincount(names.ravel())
    sizes[0] = 0
    kept = [n for n in np.argsort(-sizes) if sizes[n] >= pond][:250]
    levels = np.array([np.percentile(high[names == n], 97) for n in kept])
    marks = np.zeros(high.shape, "i4")
    for k, n in enumerate(kept):
        marks[names == n] = k + 1
    pad = len(high) // 4
    around = lambda v: np.pad(v, pad, mode="wrap")
    walled = np.where(free, high, high.max() + 1)
    middle = (slice(pad, -pad),) * 3
    begin = np.where(marks > 0, walled, walled.max())
    pour = reconstruction(around(begin), around(walled), method="erosion")[middle]
    whose = watershed(around(walled), around(marks), mask=around(free))[middle]
    known = (whose > 0) & free
    at = tuple(distance_transform_edt(~known, return_distances=False, return_indices=True))  # into the ground, so that the sea meets it cleanly
    behind = np.maximum(pour - walled, 0)[at]
    whose = whose[at] - 1
    passes = np.full((len(kept),) * 2, np.inf)
    for axis in range(3):
        there = [np.roll(v, -1, axis) for v in (whose, pour, free)]
        edge = free & there[2] & (whose != there[0])
        low = np.maximum(pour, there[1])[edge]
        np.minimum.at(passes, (whose[edge], there[0][edge]), low)
        np.minimum.at(passes, (there[0][edge], whose[edge]), low)
    return whose, behind, levels, passes


def slants(flow: np.ndarray, field: np.ndarray) -> np.ndarray:
    """How steeply matter leaves the ground around each cell: the sine of the angle to it, below nothing for matter that goes in.

    The page blends neighbouring cells. Where the ground bends, their ways out differ, and blended they come out too short, which would
    make matter look too flat along the ground. So each cell is given more, by how short they come out on the ground around it.

    Components
    ----------
    - how: How is the angle at which matter meets the ground kept?
    - how_parent: story_sim_world_packing
    """
    grid, out = len(field), b.facing(field)
    corners, faces, *_ = marching_cubes(np.log(np.pad(field, (0, 1), mode="wrap") / b.SURFACE), 0)
    at = corners[faces].mean(axis=1)
    size = np.linalg.norm(np.cross(*(corners[faces[:, k]] - corners[faces[:, 0]] for k in (1, 2))), axis=1)
    short = np.linalg.norm([map_coordinates(v, at.T, order=1, mode="grid-wrap") for v in out], axis=0)
    first, sums = np.floor(at).astype(int), np.zeros((2, grid**3))
    for corner in np.ndindex(2, 2, 2):
        weight = size * np.prod(np.where(corner, at - first, 1 - at + first), axis=1)
        cell = np.ravel_multi_index(((first + corner) % grid).T, field.shape)
        sums += [np.bincount(cell, weight * v, grid**3) for v in (short, np.ones_like(short))]
    short = np.where(sums[1] > 0, sums[0] / np.maximum(sums[1], 1e-30), 1).reshape(field.shape)
    return np.clip((flow * out).sum(axis=0) / np.maximum(np.linalg.norm(flow, axis=0) * short, 1e-9), -1, 1)


def told(town: np.ndarray, way: np.ndarray, middle: np.ndarray, box: float) -> dict:
    """Shore city's place from the middle of the page's box, and its own directions: east, north and up.

    Components
    ----------
    - how: How does the page know where Shore city stands?
    """
    return {"at": ((town - middle + box / 2) % box - box / 2).round(5).tolist(), "way": np.asarray(way).round(5).tolist()}


def lie(logs: np.ndarray, across: float, way: np.ndarray, reach: float = b.FOOTING) -> tuple[float, float]:
    """How much the ground under a city slopes as a whole, in degrees, and how far its lowest place is below its highest.

    `logs` is over nothing in the ground of a cube `across` wide around the city, `way` the city's east, north and up, and `reach` how far it goes.

    Components
    ----------
    - how: How is ground found level enough to build a city on?
    - how_parent: story_sim_shore_city_level
    """
    line, heights = np.linspace(-reach, reach, 41), np.linspace(1.5 * reach, -1.5 * reach, 121)
    x, y = (v[np.hypot(*np.meshgrid(line, line)) <= reach] for v in np.meshgrid(line, line))
    at = (x[:, None, None] * way[0] + y[:, None, None] * way[1] + heights[:, None] * way[2]).reshape(-1, 3)
    solid = map_coordinates(logs, (at / across + 0.5).T * len(logs) - 0.5, order=1).reshape(len(x), -1) > 0
    ground = np.where(solid.any(axis=1), heights[solid.argmax(axis=1)], -1.5 * reach)  # from above, so that nothing hangs over it
    sides = np.stack([x, y, np.ones_like(x)], 1)
    east, north, _ = np.linalg.lstsq(sides, ground, rcond=None)[0]
    return float(np.degrees(np.arctan(np.hypot(east, north)))), float(np.ptp(ground))


def in_sight(logs: Callable[[np.ndarray], np.ndarray], eye: np.ndarray, places: np.ndarray) -> np.ndarray:
    """Whether the straight line from `eye` to each place is free of ground, where `logs` is over nothing.

    Components
    ----------
    - how: How is a clear view from Shore city to the strait checked?
    - how_parent: story_sim_shore_city_watch
    """
    far = np.linspace(0, 1, 2 + int(np.linalg.norm(places - eye, axis=1).max() / 0.02))
    return np.array([(logs(eye + far[:, None] * (place - eye)) <= 0).all() for place in places])


def spots(field: np.ndarray, box: float, middle: np.ndarray) -> list[list[float]]:
    """The cream spots of the pictures: place from the middle, reach, and brightness against the brightest kind.

    Both kinds give off the same light in all, as in render.py.

    Components
    ----------
    - how: How does the page begin with the same glowing ground as the pictures?
    """
    import render

    ground = marching_cubes(np.log(np.pad(field, (0, 1), mode="wrap") / b.SURFACE), 0)[:2]
    a, c, d = (ground[0][ground[1][:, k]] for k in range(3))
    upto = np.cumsum(np.linalg.norm(np.cross(c - a, d - a), axis=1) / 2, dtype="f8")
    found, sent = {}, {}
    for kind, seed in SEEDS.items():
        found[kind] = render.scattered(ground, upto, box / len(field), render.SPOTS[kind][0], seed)[0][:: len(SEEDS)]
        sent[kind] = len(found[kind]) * PRESETS[kind] ** 2
    most = max(1 / v for v in sent.values())
    return [[*((p - middle + box / 2) % box - box / 2).round(4).tolist(), PRESETS[kind], round(1 / sent[kind] / most, 5)] for kind in found for p in found[kind]]


def buildings(seed: int = 7) -> list[list[float]]:
    """The towers of render.towers: how far each stands from the middle of the city, how wide it is from its middle, and how tall, in km.

    Components
    ----------
    - how: How does the page's city get the same towers as the pictures?
    """
    import render

    walls = render.towers(lambda x, y: 0.0, seed)[0].reshape(-1, 8, 3)
    return [[*w[:, :2].mean(axis=0).round(4).tolist(), round(float(np.ptp(w[:, 0]) / 2), 4), round(float(w[:, 2].max()), 4)] for w in walls]


def main(directory: str, ocean_dir: str, out: str) -> None:
    """Put everything the page needs into one file beside it.

    Components
    ----------
    - how: How are land, sea, light and city put together for the page?
    """
    import ocean

    field, pull, area, aligned, box = land = ocean.setting(directory, ocean_dir)
    kept, settled, high = np.load(f"{ocean_dir}/water.npz"), np.load(f"{ocean_dir}/settled_{ocean.AMOUNT[2]}.npy"), ocean.heights(field, box)
    cells = np.argwhere((area > 0) & (aligned > 0.1))
    deep = ocean.depths(settled, land, starts=(cells + 0.5) * box / GRID)[0]
    deepest = cells[deep.argmax()]
    cell = deepest // 2 * 2  # even, so that coarser cells stay whole
    middle = cell * box / GRID
    print(f"deepest {deep.max() * b.SCALE:.1f} km, at {middle.round(3)}")
    moved = lambda v: np.roll(v, tuple(GRID // 2 - cell), (0, 1, 2))
    logs = np.log(np.maximum(field, 1e-6) / b.SURFACE)
    coarse_high, free = halved(moved(high)), halved(moved(logs), np.min) < 0
    whose, behind, levels, passes = seas(coarse_high, free, halved(moved(settled)) > 0.5, POND // 8)
    levels[0] = float(kept["level"])
    print(f"{len(levels)} seas, the largest at {levels[0]:.3f}")
    town = ocean.SITE
    way = b.upright(pull, box, town, 0.1)
    points = b.load(Path(directory))[0]
    reach = cKDTree(points, boxsize=box).query(points, k=[b.NEIGHBOURS], workers=-1)[0][:, 0]
    b.ZOOM_GRID = PATCH_GRID
    finer = np.log(np.maximum(b.zoomed(points, reach, box, town, PATCH), 1e-6) / b.SURFACE)
    slope, relief = lie(finer, PATCH, way)
    above = (map_coordinates(high, town[:, None] / box * GRID - 0.5, order=1, mode="grid-wrap")[0] - levels[0] - LOWERED) / np.linalg.norm(
        [map_coordinates(part, town[:, None] / box * GRID - 0.5, order=1, mode="grid-wrap")[0] for part in np.gradient(high, box / GRID)])
    print(f"Shore city {town} on ground that slopes {slope:.1f} degrees, {relief * b.SCALE * 1000:.0f} m from lowest to highest, {above * b.SCALE * 1000:.0f} m above the sea")
    assert slope < 13 and above > 0, "Shore city needs dry, level ground"
    turned = np.degrees(np.arccos(way[2] @ b.upright(pull, box, ocean.WANTED, 0.1)[2]))
    assert turned < 40, "Shore city needs to be on the side of the land the user chose"
    ground = lambda p: map_coordinates(logs, p.T / box * GRID - 0.5, order=1, mode="grid-wrap")
    line = np.linspace(-0.25, 0.25, 7)
    strait = ocean.WATCHED + np.stack(np.meshgrid(line, line, line), -1).reshape(-1, 3)
    strait = strait[ground(strait) < 0]
    share = in_sight(ground, town + 0.03 * way[2], strait).mean()
    print(f"its up is turned {turned:.0f} degrees from that where the user put it, and {share:.0%} of the strait is in sight from 150 m above it")
    assert share > 0.2, "Shore city needs to see the strait"
    near = lambda v: np.round(np.clip(v, -BAND, BAND) / BAND * 127 + 128).astype("u1")
    data = {"box": box, "scale": b.SCALE, "middle": middle.tolist(), "deepest": ((deepest + 0.5 - cell) * box / GRID).tolist(), "grid": GRID, "land": packed(near(moved(logs)))}
    upto = area.ravel().cumsum(dtype="f8")
    chosen = (upto / upto[-1]).searchsorted(np.random.default_rng(0).random(MEASURED), side="right")
    kinds = {"high": coarse_high}
    for kind in ("heat", "speed"):
        path = Path(ocean_dir) / f"{kind}.npy"
        if not path.exists():
            import render

            np.save(path, render.averaged(directory, kind, box, GRID).astype("f4"))
        kinds[kind] = halved(moved(np.log(np.load(path))))
    path = Path(ocean_dir) / "velocity.npy"
    if not path.exists():
        import render

        np.save(path, render.averaged(directory, "velocity", box, GRID).astype("f4"))
    flow = np.load(path)
    against, crossing = b.rising(flow, pull), slants(flow, field)
    solid = field > b.SURFACE
    mixed = lambda width: maximum_filter(solid, width, mode="wrap") != minimum_filter(solid, width, mode="wrap")
    off = np.abs((np.moveaxis(np.indices(solid.shape), 0, -1) + 0.5) * box / GRID - town)
    around = (np.minimum(off, box - off) < PATCH / 2).all(axis=-1)  # the finer land there strays further from these cells' ground
    crossing[~(mixed(3) | mixed(5) & around)] = 0  # only what is next to the ground is ever shown
    # finer steps near nothing, coarser ones for the strongest; the faintest that rises is far weaker than most that falls
    small = {"rising": b.least_rise(against.ravel()[chosen]), "vertical": float(np.quantile(np.abs(against).ravel()[chosen], 0.95)) / 5}
    kinds["vertical"] = np.arcsinh(halved(moved(np.abs(against))) / small["vertical"])
    kinds["rising"] = np.arcsinh(np.maximum(moved(against) / small["rising"], -3))  # on all cells, as patches of rising matter are small; how fast matter falls is left out
    for kind, values in kinds.items():
        whole, how = steps(values, 65535 if kind == "high" else 255 if kind in small else 127)
        data[kind] = {"steps": how, "data": packed(whole, {"high": (0, 0, 1), "rising": ()}.get(kind, (2,)))}
    data["slant"] = {"steps": [-1, 1 / 127], "data": packed(np.round((moved(crossing) + 1) * 127).astype("u1"))}  # on all cells, and in or out told apart, as both change from one side of a thin strand to the other
    whole, how = steps(np.minimum(behind, 4), 255)
    data |= {"whose": packed(whose.astype("u1")), "behind": {"steps": how, "data": packed(whole)}, "levels": levels.round(5).tolist(),
             "passes": [[i, j, round(float(passes[i, j]), 5)] for i in range(len(levels)) for j in range(i) if np.isfinite(passes[i, j])]}
    data |= {"patch": {"at": told(town, way, middle, box)["at"], "across": PATCH, "grid": PATCH_GRID, "land": packed(near(finer))}}
    where = (np.stack(np.unravel_index(chosen, area.shape), 1) + GRID // 2 - cell) % GRID
    data["against"] = small
    data |= {"ground": {"area": round(float(area.sum()), 1), "at": packed(where.astype("u1")), "level": packed(np.round(np.where(aligned > 0.1, aligned, 0).ravel()[chosen] * 255).astype("u1"))}}
    data |= {"city": told(town, way, middle, box) | {"watched": told(ocean.WATCHED, way, middle, box)["at"], "homes": told(ocean.HOMES, way, middle, box)["at"]}, "towers": buildings(), "spots": spots(field, box, middle)}
    Path(out).mkdir(parents=True, exist_ok=True)
    (Path(out) / "land.json").write_text(json.dumps(data))
    shutil.copy(HERE / "world.html", Path(out) / "index.html")
    shutil.copy(HERE / "regions.json", out)
    print({k: round(len(json.dumps(v)) / 1e6, 2) for k, v in data.items() if len(json.dumps(v)) > 1e4}, "MB")


if __name__ == "__main__":
    main(*sys.argv[1:4])

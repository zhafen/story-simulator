"""Fill the whole box with an ocean of a wanted mean depth, and measure how deep it lies.

    python apps/cosmic_web/ocean.py SNAPSHOT_DIR WATER.npz OUT_DIR estimate
    python apps/cosmic_web/ocean.py SNAPSHOT_DIR WATER.npz OUT_DIR run DROPS SIZE SECONDS [START.npy]
    python apps/cosmic_web/ocean.py SNAPSHOT_DIR WATER.npz OUT_DIR settle DROPS SIZE SHARE START.npy
    python apps/cosmic_web/ocean.py SNAPSHOT_DIR WATER.npz OUT_DIR town SHARE

WATER.npz is the file build.py keeps, and is only read. `settle` levels the seas START's
drops lie in, with SHARE of their water, and lays them out again in drops a third as wide.
`town` then moves Shore city to the new coast, and keeps the ocean and the cities in OUT_DIR/water.npz, which render.py takes in place
of WATER.npz. Lengths are in Mpc/h, one of which is build.SCALE km.

Components
----------
- how: How is the box given as much water as the Pacific?
- how_parent: story_sim_water_collides
"""
from __future__ import annotations

import sys
from heapq import heappop, heappush
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, label, map_coordinates, minimum_filter, minimum_position
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as b  # noqa: E402

DEPTH = 4.28 / b.SCALE  # mean depth of the Pacific Ocean
SHORE = np.array([9.03, 7.88, 15.06])  # where the user wants Shore city now that its old place is drowned: on a large dry land by the sea. Finer ground shows it just under water, so the city stands on the nearest ground that fits, about 2 km off
WANTED = np.array([12.6645, 8.9423, 4.3314])  # where the user put Shore city in the Allsides explorer, "approximate"
HOMES = np.array([12.4488, 8.6975, 3.7899])  # the middle of the row of houses in data/shore, a few steps from the sea
SITE = np.array([12.4648, 8.7838, 3.8645])  # the middle of Shore city: 550 m straight inland of HOMES, half its width and some more, so that it begins behind the houses and no tower stands in the sea. It is dry only with the sea lowered as in the explorer, so the pictures keep the place by SHORE until ocean and city are laid out anew for them
WATCHED = np.array([11.5723, 9.4238, 1.3184])  # the narrowest place, about 1 km wide, of the water between the central sea and the channel that leaves the box; the citizens keep watch over it
AMOUNT = (323_000, 0.15, 0.8)  # the ocean picked: this many drops, this wide, let fall for 100 s, and the share of their water kept
PACKED = 0.6  # share of space that drops at rest fill


def setting(directory: str, out: str) -> tuple:
    """The density, gravity, ground area and how straight gravity runs into the ground, kept in `out` after the first time.

    Components
    ----------
    - how: How is the land under an ocean kept between runs?
    """
    path = Path(out) / "land.npz"
    if not path.exists():
        points, box, _ = b.load(Path(directory))
        field = b.density(points, box, b.PULL_GRID)
        pull = b.gravity(field, box)
        area, aligned, _ = b.level_ground(field, pull, box)
        np.savez(path, field=field, pull=pull, area=area, aligned=aligned, box=box)
    kept = np.load(path)
    return tuple(kept[k] for k in ("field", "pull", "area", "aligned")) + (float(kept["box"]),)


def heights(field: np.ndarray, box: float) -> np.ndarray:
    """The potential of gravity in each cell: still water in one sea has its surface where this is the same.

    Components
    ----------
    - how: How is up and down told apart far from each other?
    - how_parent: story_sim_ocean_measure
    """
    grid = len(field)
    k = 2 * np.pi * np.fft.fftfreq(grid, box / grid)
    waves = np.meshgrid(k, k, k[: grid // 2 + 1], indexing="ij", sparse=True)
    squared = sum(w**2 for w in waves)
    squared[0, 0, 0] = np.inf
    return np.fft.irfftn(-np.fft.rfftn(field - 1) / squared, s=field.shape, axes=(0, 1, 2)).astype("f4")


def fullness(drops: np.ndarray, size: float, field: np.ndarray, box: float) -> np.ndarray:
    """How full of water the open space around each cell is, 1 where drops lie packed.

    Components
    ----------
    - how: How are drops turned into a body of water?
    - how_parent: story_sim_ocean_measure
    """
    grid = len(field)
    counts = np.bincount(np.ravel_multi_index((drops / box * grid).astype(int).T % grid, field.shape), minlength=field.size).reshape(field.shape).astype("f4")
    return smooth(counts * np.float32(np.pi / 6 * (size / box * grid) ** 3 / PACKED), field, max(1.0, 0.7 * size / box * grid))


def smooth(amount: np.ndarray, field: np.ndarray, blur: float = 1.0) -> np.ndarray:
    """An amount in each cell, averaged over the open space around it, so that water stays full right down to the ground.

    Components
    ----------
    - how: How is the bed of a sea kept from looking dry?
    - how_parent: story_sim_ocean_measure
    """
    room = gaussian_filter((field < b.SURFACE).astype("f4"), blur, mode="wrap")
    return gaussian_filter(amount.astype("f4"), blur, mode="wrap") / np.maximum(room, 0.2)


def depths(water: np.ndarray, land: tuple, most: int = 60_000, starts: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """How far up against gravity water reaches from places on the ground, and the level area each stands for.

    `water` is above 0.5 where there is water. The places are cells of
    ground that gravity holds things to, or `starts`. Up is followed as it bends.

    Components
    ----------
    - how: How deep is water when down points every way?
    - how_parent: story_sim_ocean_measure
    """
    field, pull, area, aligned, box = land
    grid, step = len(field), 0.25 * box / len(field)
    if starts is None:
        cells = np.argwhere((area > 0) & (aligned > 0.1))
        some = np.random.default_rng(0).permutation(len(cells))[:most]
        level = (area * aligned)[tuple(cells.T)]
        places, level = (cells[some] + 0.5) * box / grid, level[some] * level.sum() / level[some].sum()
    else:
        places, level = starts.copy(), np.ones(len(starts))
    at = lambda what, p: map_coordinates(what, (p / box * grid - 0.5).T, order=1, mode="grid-wrap")

    def up(p: np.ndarray) -> np.ndarray:
        way = -np.stack([at(part, p) for part in pull], axis=1)
        return way / np.linalg.norm(way, axis=1, keepdims=True)

    logs = np.log(np.maximum(field, 1e-6) / b.SURFACE).astype("f4")
    for _ in range(12):  # out onto the ground
        places += (at(logs, places) > 0)[:, None] * up(places) * step
    deep, going = np.zeros(len(places)), np.arange(len(places))
    for _ in range(int(0.4 * box / step)):
        here = places[going]
        going = going[(at(water, here) > 0.5) & (at(logs, here) < 0.35)]
        if not len(going):
            break
        places[going] += up(places[going]) * step
        deep[going] += step
    return deep, level


def told(name: str, water: np.ndarray, land: tuple, volume: float, cities: np.ndarray) -> dict:
    """Print and return what there is to say about one filling.

    Components
    ----------
    - how: How are two oceans compared?
    - how_parent: story_sim_ocean_measure
    """
    field, _, area, aligned, box = land
    deep, level = depths(water, land)
    wet = deep > 0
    spots = depths(water, land, starts=cities)[0]
    found = {"mean_m": 1000 * b.SCALE * np.average(deep[wet], weights=level[wet]), "median_m": 1000 * b.SCALE * np.median(deep[wet]), "wet": level[wet].sum() / level.sum(),
             "check_m": 1000 * b.SCALE * volume / level[wet].sum(), "of_open": ((water > 0.5) & (field < b.SURFACE)).mean() / (field < b.SURFACE).mean(), "volume": volume}
    print(name, {k: round(float(v), 3) for k, v in found.items()}, "cities under m", (spots * 1000 * b.SCALE).round(0), flush=True)
    return found


def settled(drops: np.ndarray, size: float, land: tuple, share: float = 1.0) -> np.ndarray:
    """The same seas with level surfaces: each one's water filled in again from its lowest place, always into the lowest open cell beside it, spilling over where it can.

    Drops come to a stop before they are quite level, and squash under their own weight. Here each sea gets the room its drops would take
    unsquashed, times `share`, so amounts can be compared without letting drops fall again.

    Components
    ----------
    - how: How does a sea look once the water has gone still?
    """
    field, box = land[0], land[4]
    grid, high, free = len(field), heights(field, box).ravel(), (field < b.SURFACE).ravel()
    names, count = label((fullness(drops, size, field, box) > 0.5) & free.reshape(field.shape))
    full = np.zeros(field.size, bool)
    held = np.bincount(names[tuple((drops / box * grid).astype(int).T % grid)], minlength=count + 1)
    amounts = held / held[1:].sum() * len(drops) * np.pi / 6 * (size / box * grid) ** 3 / PACKED * share  # those few not in a sea shared out too
    seeds = minimum_position(high.reshape(field.shape), names, np.arange(1, count + 1))
    for amount, seed in sorted(zip(amounts[1:], seeds), key=lambda pair: -pair[0]):
        seed = int(np.ravel_multi_index(seed, field.shape))
        front, met, left = [(high[seed], seed)], {seed}, int(amount)
        while left and front:
            _, cell = heappop(front)
            if not full[cell]:
                full[cell], left = True, left - 1
            x, y, z = cell // grid**2, cell // grid % grid, cell % grid
            for i, j, k in ((x - 1, y, z), (x + 1, y, z), (x, y - 1, z), (x, y + 1, z), (x, y, z - 1), (x, y, z + 1)):
                beside = (i % grid) * grid**2 + (j % grid) * grid + k % grid
                if free[beside] and beside not in met:
                    met.add(beside)
                    heappush(front, (high[beside], beside))
    return smooth(full.reshape(field.shape), field)


def laid(water: np.ndarray, field: np.ndarray, box: float, size: float) -> np.ndarray:
    """Drops `size` wide laid evenly through the water, already at rest: letting drops this fine fall squashes them.

    Components
    ----------
    - how: How is the ocean made of finer drops than were let fall?
    """
    apart = size * (np.pi / 6 / PACKED) ** (1 / 3)
    line, rng, found = (np.arange(int(box / apart)) + 0.5) * box / int(box / apart), np.random.default_rng(3), []
    for x in line:
        places = np.stack(np.meshgrid([x], line, line, indexing="ij"), axis=-1).reshape(-1, 3) + rng.uniform(-0.2, 0.2, (len(line) ** 2, 3)) * apart
        at = lambda what: map_coordinates(what, (places / box * len(field) - 0.5).T, order=1, mode="grid-wrap")
        found.append(places[(at(water) > 0.5) & (at(field) < b.SURFACE)])
    return np.concatenate(found) % box


def sea_level(water: np.ndarray, land: tuple, spot: np.ndarray) -> tuple[float, float]:
    """The potential of gravity at the surface of the largest sea near `spot`, and how much it varies.

    Read between the cells on either side of the surface, away from the ground, as cells are far too coarse to say what is dry at the shore.

    Components
    ----------
    - how: How high does a sea stand?
    - how_parent: story_sim_ocean_town
    """
    field, box = land[0], land[4]
    high, names = heights(field, box), label((water > 0.5) & (field < b.SURFACE))[0]
    offs = np.abs((np.moveaxis(np.indices(field.shape), 0, -1) + 0.5) * box / len(field) - spot)
    near = (np.minimum(offs, box - offs) < 2).all(axis=-1)
    sea = np.bincount(names[near & (names > 0)]).argmax()
    clear = minimum_filter((field < b.SURFACE).astype("u1"), 5, mode="wrap") > 0
    found = []
    for axis in range(3):
        beyond = [np.roll(v, -1, axis) for v in (water, high, clear, names)]
        edge = ((water > 0.5) != (beyond[0] > 0.5)) & clear & beyond[2] & ((names == sea) | (beyond[3] == sea))
        part = (0.5 - water[edge]) / (beyond[0][edge] - water[edge])
        found.append(high[edge] + part * (beyond[1][edge] - high[edge]))
    return float(np.median(np.concatenate(found))), float(np.concatenate(found).std())


def filled(points: np.ndarray, reach: np.ndarray, land: tuple, high: np.ndarray, level: float, spot: np.ndarray, way: np.ndarray, across: float, size: float) -> np.ndarray:
    """Drops `size` wide laid through the sea in a cube around `spot`, up to its `level` and against the ground in full detail.

    Components
    ----------
    - how: How does a sea meet the land where a city stands?
    - how_parent: story_sim_ocean_town
    """
    field, pull, _, _, box = land
    ground = np.log(np.maximum(b.zoomed(points, reach, box, spot, across, way), 1e-3) / b.SURFACE)
    apart = size * (np.pi / 6 / PACKED) ** (1 / 3)
    line, rng, found = (np.arange(int(across / apart)) + 0.5) * across / int(across / apart) - across / 2, np.random.default_rng(3), []
    for x in line:
        here = np.stack(np.meshgrid([x], line, line, indexing="ij"), axis=-1).reshape(-1, 3) + rng.uniform(-0.2, 0.2, (len(line) ** 2, 3)) * apart
        here = here[map_coordinates(ground, ((here / across + 0.5) * len(ground) - 0.5).T, order=1, mode="nearest") < 0]
        cells = lambda p: (p / box * len(field) - 0.5).T
        places = spot + here @ way
        under = level - map_coordinates(high, cells(places), order=1, mode="grid-wrap")
        found.append(places[under > 0])
    return np.concatenate(found) % box


def shores(drops: np.ndarray, size: float, water: np.ndarray, land: tuple, count: int = 3, apart: float = 3.0) -> list[dict]:
    """The best dry, level places by open water in the whole box, at least `apart` from each other, by the test build.cities uses for its shore city.

    Components
    ----------
    - how: How are sites for a city found along a new coast?
    """
    field, pull, area, aligned, box = land
    grid = len(field)
    cells = np.argwhere(area > 0)
    places = (cells + 0.5) * box / grid
    ground, straight = area[tuple(cells.T)], aligned[tuple(cells.T)]
    way = -pull[(slice(None), *cells.T)].T
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    tree, all_ground = cKDTree(drops, boxsize=box), cKDTree(places, boxsize=box)
    shore = tree.query(places)[0] - size / 2
    fit = (straight > 0.93) & (shore > 0.1) & (shore < 0.3)
    for far in np.arange(0.2, 2, 0.07):
        above = ((places + way * far) / box * grid).astype(int) % grid
        fit &= ~(area[tuple(above.T)] > 0) & ~(water[tuple(above.T)] > 0.5)
    held = np.zeros(len(places))
    held[fit] = tree.query_ball_point(places[fit], 0.6, return_length=True) * np.pi / 6 * size**3 / PACKED
    able = np.flatnonzero(held > 0.1)  # open water rather than a pond: a ninth of all space within 3 km
    around = all_ground.query_ball_point(places[able], 0.2)
    share = np.array([(ground[i] * (straight[i] > b.LEVEL)).sum() / ground[i].sum() for i in around])
    chosen: list[dict] = []
    for i in np.lexsort((-held[able], -share.round(1))):
        spot = places[able[i]]
        if len(chosen) == count:
            break
        if any(np.linalg.norm((spot - c["place"] + box / 2) % box - box / 2) < apart for c in chosen):
            continue
        steps = np.linspace(-0.2, 0.2, 81)  # from the middle of the cell onto the ground itself
        solid = map_coordinates(field, ((spot + way[able[i]] * steps[:, None]) / box * grid - 0.5).T, order=1, mode="grid-wrap") > b.SURFACE
        leaves = np.flatnonzero(solid[:-1] & ~solid[1:])
        spot = spot + way[able[i]] * steps[leaves[np.abs(steps[leaves]).argmin()]] if len(leaves) else spot
        beside = all_ground.query_ball_point(spot, 1.0)
        deep = depths(water, land, starts=places[beside])[0]
        foot = all_ground.query_ball_point(spot, b.FOOTING)
        chosen.append({"place": spot.round(2), "level_share": round(float(share[i]), 2), "slope": round(float(np.degrees(np.arccos(straight[able[i]]))), 1),
                       "steepest": round(float(np.degrees(np.arccos(straight[foot].min()))), 1), "to_water_m": round(1000 * b.SCALE * float(shore[able[i]])),
                       "sea_within_5km_m": (1000 * b.SCALE * np.percentile(deep[deep > 0], [50, 100])).round().tolist() if (deep > 0).any() else None,
                       "wet_within_5km": round(float((deep > 0).mean()), 2)})
        print(chosen[-1], "of", len(able), flush=True)
    return chosen


def town(directory: str, saved: dict, out: str, share: str, land: tuple) -> None:
    """Move Shore city to fit ground near SHORE, by the ocean settled with `share`, and keep all render.py needs in water.npz.

    The other two cities stay where they were, and are marked as drowned.

    Components
    ----------
    - how: How does a city follow the coast when the sea rises?
    - how_parent: story_sim_ocean_town
    """
    field, pull, _, _, box = land
    points = b.load(Path(directory))[0]
    reach = cKDTree(points, boxsize=box).query(points, k=[b.NEIGHBOURS], workers=-1)[0][:, 0]
    high, (level, spread) = heights(field, box), sea_level(np.load(f"{out}/settled_{share}.npy"), land, SHORE)
    way, fine = b.upright(pull, box, SHORE, 0.1), b.DROP / b.SPLIT
    steep = lambda p: np.linalg.norm([map_coordinates(part, p[:, None] / box * len(field) - 0.5, order=1, mode="grid-wrap")[0] for part in np.gradient(high, box / len(field))])
    near = filled(points, reach, land, high, level + 0.02 * steep(SHORE), SHORE, way, 1.6, 2 * fine)  # 100 m higher, to keep the city's edge clear of the sea
    b.ZOOM_GRID = 96
    spot, line = b.footing(b.zoomed(points, reach, box, SHORE, 1.2, way), 1.2, SHORE, way, pull, box, cKDTree(near, boxsize=box), True)
    way = b.upright(pull, box, spot, 0.1)
    print("Shore city", spot.round(3), f"{np.linalg.norm(spot - SHORE) * b.SCALE:.2f} km from where it was wanted,", line)
    b.ZOOM_GRID = 256
    small = filled(points, reach, land, high, level, spot, way, 4.1, fine)
    drops = np.load(f"{out}/fine_{share}.npy").astype(float)
    drops = drops[np.abs(((drops - spot + box / 2) % box - box / 2) @ way.T).max(axis=1) > 2.05]
    drops = np.concatenate([drops, filled(points, reach, land, high, level, spot, way, 4.1, b.DROP)])
    towns, ways = np.vstack([spot, saved["towns"][1:]]), np.concatenate([way[None], saved["ways"][1:]])
    np.savez(f"{out}/water.npz", drops=drops.astype("f4"), small=small.astype("f4"), towns=towns, ways=ways, drowned=np.array([False, True, True]), level=level)
    print(len(drops), "drops", b.DROP, "wide,", len(small), "drops", fine, f"wide; the sea stands at {level:.3f}, give or take {1000 * b.SCALE * spread / steep(spot):.0f} m")


def main(directory: str, kept: str, out: str, what: str, drops: str = "0", size: str = "0", seconds: str = "0", start: str = "") -> None:
    """Estimate how much water is needed, or let it fall and measure it.

    Components
    ----------
    - how: How is the right amount of water found?
    """
    land = setting(directory, out)
    field, pull, area, _, box = land
    saved = np.load(kept)
    if what == "estimate":
        told("now", fullness(saved["drops"], b.DROP, field, box), land, len(saved["drops"]) * np.pi / 6 * b.DROP**3 / PACKED, saved["towns"])
        high = heights(field, box)
        level = np.sort(high[field < b.SURFACE])
        for share in (0.002, 0.01, 0.03, 0.05, 0.07, 0.1, 0.3):
            told(f"still water in {share} of the open space", smooth((high < level[int(share * len(level))]) & (field < b.SURFACE), field), land, share * len(level) * (box / len(field)) ** 3, saved["towns"])
        return
    if what == "town":
        town(directory, dict(saved), out, drops, land)
        return
    count, wide = int(drops), float(size)
    b.DROPS = count
    if what == "settle":
        share = float(seconds)
        water = settled(np.load(start).astype(float) % box, wide, land, share)
        volume = count * np.pi / 6 * wide**3 / PACKED * share
        told(f"settled, {share} of the water", water, land, volume, saved["towns"])
        np.save(f"{out}/settled_{share}.npy", water)
        fine = laid(water, field, box, wide / 3)
        np.save(f"{out}/fine_{share}.npy", fine.astype("f4"))
        told(f"{len(fine)} drops {wide / 3:.3f} wide", fullness(fine, wide / 3, field, box), land, len(fine) * np.pi / 6 * (wide / 3) ** 3 / PACKED, saved["towns"])
        return
    before = np.column_stack([np.load(start), np.zeros(count)]) if start else None
    places = b.flood(field, pull, area, box, wide, float(seconds), before)
    np.save(f"{out}/drops_{count}_{wide}_{seconds}{'_more' if start else ''}.npy", places.astype("f4"))
    told(f"{count} drops {wide} wide after {seconds} s", fullness(places, wide, field, box), land, count * np.pi / 6 * wide**3 / PACKED, saved["towns"])


if __name__ == "__main__":
    main(*sys.argv[1:])

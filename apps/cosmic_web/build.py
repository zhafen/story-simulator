"""Build the page that shows surfaces of constant density in the simulated dark matter.

    uv run --with h5py --with scipy --with matplotlib python apps/cosmic_web/build.py SNAPSHOT_DIR OUT.html [WATER.npz]

Components
----------
- how: How does everything found end up in one file?
- how_parent: story_sim_matter_explorer
"""
from __future__ import annotations

import base64
import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.ndimage import minimum_filter, maximum_filter, gaussian_filter, label, uniform_filter, map_coordinates
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from plot_cosmic_web import NEIGHBOURS, load  # noqa: E402

GRID = 128  # cells along the box: one per particle on average
HALO = 100  # times the average density: cells this dense count as halos
SURFACE = 2.0  # times the average density: the surface of the worlds
FADE = 4  # degrees over which ground lit by matter sliding along it gets dark, below the largest angle, as in world.html
MIDDAY = 100_000  # lux the midday sun brings to level ground on Earth, https://en.wikipedia.org/wiki/Daylight; the same in world.html
ZOOMS = (8.0, 3.0, 1.0)  # Mpc/h across, around the most level ground of that size
ZOOM_GRID, MARGIN = 96, 1.0  # cells across a zoom, Mpc/h of matter taken in around it
HALF = 2.0  # Mpc/h across the box that holds one side of the chosen piece
POOL_REACH, CLOSE_RISE = 0.25, 0.2  # Mpc/h: drops this close count as one place; widths of the view: how far its middle is above the water in close views
CITY_VIEW = 0.3  # Mpc/h across the close view of a city
DETAIL, SCALE = 0.25, 5.0  # Mpc/h across the finest bumps of the ground, its hills, and km in one Mpc/h
FOOTING = 0.5 / SCALE  # Mpc/h from the middle of a city to its edge
SPLIT, FINER_SECONDS = 4, 8  # how many times narrower drops are near the cities, and how long those run
DROPS, DROP, SECONDS = 200_000, 0.05, 60  # drops of water let go in the whole box, how wide each is in Mpc/h, and for how long
LEVEL = 0.9  # ground is level where gravity runs this close to straight into it (1 is exactly, 0.9 is 26 degrees off)
OMEGA, HUBBLE = 0.238, 0.73  # the simulation's matter density and h
PULL_GRID, LINE_GRID = 256, 32  # cells for solving gravity, and points across a zoom where the page has it
CITY_LAND = (1.2, 4.8, 9.6)  # Mpc/h: wider and coarser cubes around each city, so that its land goes on past the picture. Each is CITY_VIEW times a power of 2, so that particles get the same blurs in all of them
CITY_RANGE = (-0.1, 0.7)  # the same, in the close views of cities
LOG_RANGE = (-2.0, 2.0)  # log10 of times the average, as stored in the page


def density(points: np.ndarray, box: float, grid: int = GRID) -> np.ndarray:
    """Density in each cell over the average, each particle blurred over its distance to its neighbours.

    Components
    ----------
    - how: How much matter is in every part of the box?
    - how_parent: story_sim_matter_explorer_density
    """
    reach = cKDTree(points, boxsize=box).query(points, k=[NEIGHBOURS], workers=-1)[0][:, 0]
    cell = box / grid
    level = np.clip(np.round(2 * np.log2(reach / cell)), -2, 12).astype(int)
    flat = np.ravel_multi_index((points / cell).astype(int).T % grid, (grid,) * 3)
    total = np.zeros((grid,) * 3)
    for step in np.unique(level):
        counts = np.bincount(flat[level == step], minlength=grid**3).reshape((grid,) * 3).astype(float)
        total += gaussian_filter(counts, 0.5 * 2 ** (step / 2), mode="wrap")
    return total / total.mean()


def most_common(field: np.ndarray, width: float = 0.02) -> float:
    """The density found in the most cells: the peak of the histogram of its logarithm.

    Components
    ----------
    - how: How empty is most of space?
    - how_parent: story_sim_matter_explorer_density
    """
    counts, edges = np.histogram(np.log10(field), np.arange(-3, 4, width))
    return float(10 ** (edges[gaussian_filter(counts.astype(float), 3).argmax()] + width / 2))


def largest_piece(inside: np.ndarray) -> np.ndarray:
    """The cells of the largest connected piece, joined across the box's edges, since the box repeats.

    Components
    ----------
    - how: How much of the ground is joined up?
    - how_parent: story_sim_matter_explorer_density
    """
    labels, count = label(inside)
    parent = list(range(count + 1))

    def root(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for axis in range(3):
        first, last = np.take(labels, 0, axis).ravel(), np.take(labels, -1, axis).ravel()
        for a, b in set(zip(first[(first > 0) & (last > 0)], last[(first > 0) & (last > 0)])):
            parent[root(a)] = root(b)
    pieces = np.array([root(i) for i in range(count + 1)])[labels]
    sizes = np.bincount(pieces.ravel())
    sizes[0] = 0
    return pieces == sizes.argmax()


def zoomed(points: np.ndarray, reach: np.ndarray, box: float, spot: np.ndarray, across: float, turn: np.ndarray = np.eye(3)) -> np.ndarray:
    """Density over the average in a cube `across` Mpc/h wide around `spot`, measured anew on finer cells.

    Each particle keeps the blur it has in the whole box, about the distance
    to its neighbours, so nothing finer than that shows up. The rows of
    `turn` are the directions the cube's sides run in.

    Components
    ----------
    - how: How is a small part of the box seen in more detail?
    - how_parent: story_sim_matter_explorer_density
    """
    cell = across / ZOOM_GRID
    pad = int(np.ceil(MARGIN / cell))
    grid = ZOOM_GRID + 2 * pad
    place = ((points - spot + box / 2) % box - box / 2) @ turn.T + grid * cell / 2
    near = ((place >= 0) & (place < grid * cell)).all(axis=1)
    level = np.clip(np.round(2 * np.log2(reach[near] / cell)), -2, None).astype(int)
    spots = place[near] / cell - pad
    total = np.zeros((ZOOM_GRID,) * 3, "f4")
    for step in np.unique(level):
        blur = 0.5 * 2 ** (step / 2)
        coarse = max(1, int(blur / 3))  # wide blurs need no fine cells
        edge = min(int(3 * blur / coarse) + 2, -(-pad // coarse))  # and no matter from further than they reach
        size = -(-ZOOM_GRID // coarse) + 2 * edge
        bins = np.floor(spots[level == step] / coarse).astype(int) + edge
        bins = bins[((bins >= 0) & (bins < size)).all(axis=1)]
        counts = np.bincount(np.ravel_multi_index(bins.T, (size,) * 3), minlength=size**3).reshape((size,) * 3).astype("f4") / coarse**3
        at = (np.arange(ZOOM_GRID) + 0.5) / coarse - 0.5 + edge
        total += map_coordinates(gaussian_filter(counts, blur / coarse, mode="constant", truncate=3), np.meshgrid(at, at, at, indexing="ij"), order=1)
    return total / (len(points) / box**3 * cell**3)


def gravity(field: np.ndarray, box: float) -> np.ndarray:
    """Gravity in m/s^2 (three components) from all the matter in the repeating box, given its density over the average.

    Solves Poisson's equation with a Fourier transform. The pull of the
    average density is left out, as it goes into the expansion of space.
    The dark matter stands in for all matter.

    Components
    ----------
    - how: How is the way down known at any point of the box?
    - how_parent: story_sim_matter_explorer_ground
    """
    metre = 3.0857e22 / HUBBLE  # in one Mpc/h
    strength = 4 * np.pi * 6.674e-11 * OMEGA * 1.878e-26 * HUBBLE**2 * metre
    grid = len(field)
    k = 2 * np.pi * np.fft.fftfreq(grid, box / grid)
    waves = np.meshgrid(k, k, k[: grid // 2 + 1], indexing="ij", sparse=True)
    squared = sum(w**2 for w in waves)
    squared[0, 0, 0] = np.inf
    source = np.fft.rfftn(field - 1) * strength / squared
    return np.stack([np.fft.irfftn(1j * w * source, s=field.shape, axes=(0, 1, 2)).astype("f4") for w in waves])


def rising(flow: np.ndarray, pull: np.ndarray) -> np.ndarray:
    """How strongly matter moves against gravity: minus the velocity in km/s dotted with gravity in m/s^2, three components each.

    Gravity points down, so matter that falls gives less than nothing, and matter that rises more.

    Components
    ----------
    - how: How is ground found where matter moves with or against the pull of gravity?
    - how_parent: render.past
    """
    return -(flow * pull).sum(axis=0)


def facing(field: np.ndarray) -> np.ndarray:
    """The way straight out of the ground around each cell, one long: the way the density falls fastest.

    Components
    ----------
    - how: How is the direction straight away from a piece of ground worked out?
    - how_parent: build.through
    """
    logs = np.log(np.maximum(field, 1e-6)).astype("f4")
    out = np.stack([np.roll(logs, 1, a) - np.roll(logs, -1, a) for a in range(3)])
    return out / (np.linalg.norm(out, axis=0) + 1e-12)


def through(flow: np.ndarray, field: np.ndarray) -> np.ndarray:
    """How fast matter moves straight out of the ground, in the units of `flow` (three components), or below nothing for into it.

    Matter that slides along the ground gives nothing.

    Components
    ----------
    - how: How is ground found where matter flows in or out?
    - how_parent: render.past
    """
    return (flow * facing(field)).sum(axis=0)


def along(flow: np.ndarray, field: np.ndarray) -> np.ndarray:
    """How fast matter slides along the ground, whichever way, in the units of `flow` (three components): the size of flow crossed with the way out of the ground.

    Components
    ----------
    - how: How is ground found where matter streams past without going in or out?
    - how_parent: render.past
    """
    return np.sqrt(np.maximum((flow**2).sum(axis=0) - through(flow, field) ** 2, 0))


def sliding(flow: np.ndarray, field: np.ndarray, most: float = 45) -> np.ndarray:
    """What `along` gives where matter moves at less than `most` degrees to the ground, 0 being flat along it and 90 straight through, and nothing elsewhere.

    It fades out over the last FADE degrees, so that the lit ground has a soft edge.

    Components
    ----------
    - how: How does ground that matter hits too steeply stay dark?
    - how_parent: build.along
    """
    slides = along(flow, field)
    return slides * np.clip((most - np.degrees(np.arctan2(np.abs(through(flow, field)), slides))) / FADE, 0, 1)


def least_rise(values: np.ndarray) -> float:
    """The smallest value of `rising` that glows, a twentieth of the middle one of all places that rise. Matter falls on most ground, so a share of it can ask for more than rises.

    Components
    ----------
    - how: How does falling matter stay dark when little ground has matter that rises?
    - how_parent: render.past
    """
    return 0.05 * float(np.median(values[values > 0]))


def as_midday(glow: np.ndarray, area: np.ndarray, most: float = 4) -> float:
    """What to multiply `glow` by, for pieces of ground of these areas, so that all ground gives off 1 on average, dark ground too: as many times MIDDAY.

    Less glowing ground is thus brighter. No glow counts for more than `most` before, as in world.html.

    Components
    ----------
    - how: How is a glow scaled to a set average over all ground?
    - how_parent: story_sim_light_amount
    """
    mean = float((np.minimum(glow, most) * area).sum() / area.sum())
    return 1 / mean if mean > 0 else 0.0


def level_ground(field: np.ndarray, pull: np.ndarray, box: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Area of the worlds' surface in each cell, and how straight into the ground gravity points there.

    The second is the dot product of the directions of gravity and of the
    inward normal: 1 straight down, 0 along the ground, below 0 off it.
    The third is that inward normal. Area comes from the crossings of the surface between neighbouring
    cells: a patch is crossed |nx| + |ny| + |nz| times per cell face.

    Components
    ----------
    - how: How is a piece of land judged fit to build on?
    - how_parent: story_sim_matter_explorer_ground
    """
    inside = field > SURFACE
    logs = np.log(field).astype("f4")
    inward = np.stack([np.roll(logs, -1, a) - np.roll(logs, 1, a) for a in range(3)])
    inward /= np.linalg.norm(inward, axis=0) + 1e-12
    aligned = (inward * pull).sum(axis=0) / (np.linalg.norm(pull, axis=0) + 1e-30)
    crossings = sum((inside != np.roll(inside, -1, a)).astype("f4") for a in range(3))
    area = crossings / np.abs(inward).sum(axis=0).clip(1) * (box / len(field)) ** 2
    return area, aligned, inward


def best_place(amount: np.ndarray, box: float, across: float, near: np.ndarray | None = None, within: float = 0.0) -> tuple[np.ndarray, float]:
    """The centre of the cube `across` Mpc/h wide with the most of `amount`, over every position of the cube.

    With `near`, only cubes lying inside the cube `within` wide around it.

    Components
    ----------
    - how: How is a home for a civilization chosen?
    - how_parent: story_sim_matter_explorer_ground
    """
    grid = len(amount)
    cells = int(round(across / box * grid))
    total = uniform_filter(amount, cells, mode="wrap") * cells**3
    centre = (np.arange(grid) + (0.5 if cells % 2 else 0.0)) * box / grid
    if near is not None:
        for axis in range(3):
            off = np.abs((centre - near[axis] + box / 2) % box - box / 2) > (within - across) / 2
            total[tuple(off if a == axis else slice(None) for a in range(3))] = -1
    best = np.unravel_index(total.argmax(), total.shape)
    return centre[list(best)], float(total[best])


def flood(field: np.ndarray, pull: np.ndarray, area: np.ndarray, box: float, size: float, seconds: float, start: np.ndarray | None = None) -> np.ndarray:
    """Where drops of water `size` wide end up after `seconds` (Mpc/h), one row a drop.

    Without `start`, `DROPS` of them are let go evenly through all the open
    space. With it, they start from its rows: a place, and 1 if held there.
    Run by `flood.c`, over the whole box, which repeats: no water is lost at
    an edge. Time is sped up, so that the usual gravity on the ground is
    1 Mpc/h per second squared.

    Components
    ----------
    - how: How is the lowest land in the whole box filled?
    - how_parent: story_sim_matter_explorer_water
    """
    strength = np.linalg.norm(pull, axis=0)
    usual = float(np.median(strength[area > 0]))
    with tempfile.TemporaryDirectory() as made:
        np.stack([np.log(np.maximum(field, 1e-6) / SURFACE), *(pull / usual)], axis=-1).astype("f4").tofile(f"{made}/in")
        subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-fno-finite-math-only", "-fopenmp", "-o", f"{made}/flood", HERE / "flood.c", "-lm"], check=True)
        begin = []
        if start is not None:
            start.astype("f4").tofile(f"{made}/start")
            begin = [f"{made}/start"]
        count = DROPS if start is None else len(start)
        subprocess.run([f"{made}/flood", f"{made}/in", f"{made}/out", *map(str, (len(field), count, seconds, size, box)), *begin], check=True)
        return np.fromfile(f"{made}/out", "f4").reshape(-1, 4)[:, :3].astype(float) % box


def finer(drops: np.ndarray, field: np.ndarray, pull: np.ndarray, area: np.ndarray, box: float, spot: np.ndarray, turn: np.ndarray) -> np.ndarray:
    """The water around `spot` run again in drops `SPLIT` times narrower, from where the whole box's water came to rest.

    Each drop is split into SPLIT^3, which hold as much water. Those just
    outside the cube are held still, so that it stays as full as the whole
    box made it.

    Components
    ----------
    - how: How is water seen in more detail near the cities?
    - how_parent: story_sim_matter_explorer_water
    """
    half, wall = ZOOMS[1] / 2 + 0.1, 0.1
    out = np.abs(((drops - spot + box / 2) % box - box / 2) @ turn.T).max(axis=1)
    near = drops[out < half + wall]
    small = DROP / SPLIT
    offs = (np.stack(np.meshgrid(*[np.arange(SPLIT)] * 3, indexing="ij"), axis=-1).reshape(-1, 3) - (SPLIT - 1) / 2) * small
    many = (near[:, None] + offs).reshape(-1, 3) + np.random.default_rng(2).normal(0, small / 20, (len(near) * SPLIT**3, 3))
    held = np.repeat(out[out < half + wall] > half, SPLIT**3)
    order = np.lexsort((many // 0.1).T)  # near in space, near in memory
    print("finer water:", len(many), "drops", small, "wide,", held.sum(), "held")
    return flood(field, pull, area, box, small, FINER_SECONDS, np.column_stack([many % box, held])[order])


def sea(drops: list[tuple[np.ndarray, float]], box: float, spot: np.ndarray, across: float, turn: np.ndarray) -> str:
    """How full of water each cell of a view is, one byte a cell, compressed: drops blurred over about their own width.

    `drops` holds groups of them, each with the width of its drops.

    Components
    ----------
    - how: How do separate drops become one smooth surface?
    - how_parent: story_sim_matter_explorer_water
    """
    cell, full = across / ZOOM_GRID, 0
    for places, size in drops:
        blur = max(0.8 * size / cell, 0.8)
        pad = int(3 * blur) + 1
        grid = ZOOM_GRID + 2 * pad
        here = (((places - spot + box / 2) % box - box / 2) @ turn.T / cell + grid / 2).astype(int)
        here = here[((here >= 0) & (here < grid)).all(axis=1)]
        counts = np.bincount(np.ravel_multi_index(here.T, (grid,) * 3), minlength=grid**3).reshape((grid,) * 3).astype("f4")
        full += gaussian_filter(counts, blur, mode="constant")[pad:-pad, pad:-pad, pad:-pad] * np.pi / 6 * (size / cell) ** 3 / 0.6  # drops at rest fill 0.6 of space
    return base64.b64encode(gzip.compress(np.round(full.clip(0, 1) * 255).astype(np.uint8).transpose(2, 1, 0).tobytes(), mtime=0)).decode()


def deepest(drops: np.ndarray, box: float, place: np.ndarray, within: float) -> np.ndarray:
    """The middle of the place where most water lies, among drops in the cube `within` wide around `place`.

    Components
    ----------
    - how: How is the place where most water collects found?
    - how_parent: story_sim_matter_explorer_water
    """
    near = drops[(np.abs((drops - place + box / 2) % box - box / 2) < within / 2).all(axis=1)]
    around = max(cKDTree(drops, boxsize=box).query_ball_point(near, POOL_REACH), key=len)
    print("most water", len(around), "drops within", POOL_REACH, "Mpc/h; an even spread would put there", round(DROPS * 4.19 * POOL_REACH**3 / box**3, 1))
    first = drops[around[0]]
    return (first + ((drops[around] - first + box / 2) % box - box / 2).mean(axis=0)) % box


def upright(pull: np.ndarray, box: float, spot: np.ndarray, across: float) -> np.ndarray:
    """The directions of a cube around `spot` whose up is straight against the average gravity in it.

    Components
    ----------
    - how: How is a zoom turned the right way up?
    - how_parent: story_sim_matter_explorer_ground
    """
    line = np.linspace(-across / 2, across / 2, 9)
    where = np.stack(np.meshgrid(line, line, line, indexing="ij")).reshape(3, -1) + spot[:, None]
    up = -np.array([map_coordinates(part, where / box * part.shape[0] - 0.5, order=1, mode="grid-wrap").mean() for part in pull])
    up /= np.linalg.norm(up)
    side = np.eye(3)[np.abs(up).argmin()]
    east = np.cross(side, up) / np.linalg.norm(np.cross(side, up))
    return np.stack([east, np.cross(up, east), up])


def cities(field: np.ndarray, area: np.ndarray, aligned: np.ndarray, pull: np.ndarray, drops: np.ndarray, box: float, water: np.ndarray, turn: np.ndarray) -> list[tuple[str, np.ndarray]]:
    """Three dry, level places for a city near `water`, each good for another reason: by the shore, on the widest level ground, and up high.

    A place counts as level by the share of ground within 0.2 Mpc/h of it
    that is level. The three lie at least 0.5 Mpc/h apart, and nothing but
    sky is above them for 2 Mpc/h.

    Components
    ----------
    - how: How are sites near and far from the shore picked?
    - how_parent: story_sim_matter_explorer_cities
    """
    grid = len(area)
    cells = np.argwhere(area > 0)
    places = (cells + 0.5) * box / grid
    seen = ((places - water + box / 2) % box - box / 2) @ turn.T
    kept = (np.abs(seen) < ZOOMS[1] / 2 - 0.1).all(axis=1)
    cells, places, seen = cells[kept], places[kept], seen[kept]
    ground, straight = area[tuple(cells.T)], aligned[tuple(cells.T)]
    up = -pull[(slice(None), *cells.T)].T
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    # from the middle of the cell to the ground itself, along its up
    steps = np.linspace(-0.2, 0.2, 41)
    heights = np.stack([map_coordinates(field, ((places + up * t) / box * grid - 0.5).T, order=1, mode="grid-wrap") for t in steps], axis=1) > SURFACE
    leaves = heights[:, :-1] & ~heights[:, 1:]
    nearest = np.where(leaves, np.abs(steps[:-1]), np.inf).argmin(axis=1)
    places = places + up * steps[nearest][:, None]
    tree = cKDTree(drops, boxsize=box)
    shore, sea = tree.query(places)[0], tree.query_ball_point(places, 0.4, return_length=True)
    around = cKDTree(places, boxsize=box).query_ball_point(places, 0.2)
    level = np.array([(ground[i] * (straight[i] > LEVEL)).sum() for i in around])
    share = level / np.array([ground[i].sum() for i in around])
    fit = (straight > 0.93) & leaves.any(axis=1)
    for far in np.arange(0.2, 2, 0.07):
        above = ((places + up * far) / box * grid).astype(int) % grid
        fit &= ~(area[tuple(above.T)] > 0)
    chosen: list[tuple[str, np.ndarray]] = []
    for name, able, worth in (("Shore city", (shore > 0.1) & (shore < 0.3) & (sea > 60 * SPLIT**3), share),
                              ("Plain city", shore > 0.3, level),
                              ("Heights city", (shore > 0.3) & (share > 0.6), seen[:, 2])):
        free = fit & able & np.all([np.linalg.norm((places - c + box / 2) % box - box / 2, axis=1) > 0.5 for _, c in chosen] or [fit], axis=0)
        best = np.where(free, worth, -np.inf).argmax()
        print(name, seen[best].round(2), "level share", share[best].round(2), "nearest water", shore[best].round(2), "candidates", free.sum())
        chosen.append((name, places[best]))
    return chosen


def footing(field: np.ndarray, across: float, spot: np.ndarray, way: np.ndarray, pull: np.ndarray, box: float, tree: cKDTree, by_water: bool) -> tuple[np.ndarray, str]:
    """The place near `spot` where the whole footprint of a city stands flattest, stays dry and has open sky.

    `field` is the density in a cube `across` wide around `spot`, along the
    rows of `way`. A city by the water has its edge within 0.1 Mpc/h of it.

    Components
    ----------
    - how: How does a whole city get level, dry ground?
    - how_parent: story_sim_matter_explorer_cities
    """
    grid, cell = len(field), across / len(field)
    solid = field > SURFACE
    tops = solid[:, :, :-1] & ~solid[:, :, 1:]
    air = int(np.ceil(0.12 / cell))  # more than the tallest tower
    for up in range(1, air):
        tops &= ~np.concatenate([solid[:, :, 1 + up:], np.zeros((grid, grid, up), bool)], axis=2)
    away = np.where(tops, np.abs(np.arange(grid - 1) - grid / 2), np.inf)
    at, found = away.argmin(axis=2), np.isfinite(away.min(axis=2))
    x, y = np.meshgrid(np.arange(grid), np.arange(grid), indexing="ij")
    logs = np.log(np.maximum(field, 1e-3))
    high = at + logs[x, y, at] / np.maximum(logs[x, y, at] - logs[x, y, at + 1], 1e-6) - np.log(SURFACE) / np.maximum(logs[x, y, at] - logs[x, y, at + 1], 1e-6)
    out = -np.stack([part[x, y, at] for part in np.gradient(gaussian_filter(logs, 1))])
    places = (spot + (np.stack([x, y, high], axis=-1) + 0.5 - grid / 2) * cell @ way) % box
    down = np.einsum("ij,jxy->ixy", way, np.stack([map_coordinates(part, places.transpose(2, 0, 1) / box * pull.shape[1] - 0.5, order=1, mode="grid-wrap") for part in pull]))
    level = np.where(found, -(out * down).sum(axis=0) / np.linalg.norm(out, axis=0) / np.linalg.norm(down, axis=0), -1)
    water = tree.query(places.reshape(-1, 3))[0].reshape(grid, grid)
    reach = int(np.ceil(FOOTING / cell))
    disc = np.hypot(*np.mgrid[-reach:reach + 1, -reach:reach + 1]) <= reach
    least = lambda v: minimum_filter(v, footprint=disc, mode="constant", cval=-1)
    steepest, nearest, drop = least(level), least(water), (maximum_filter(high, footprint=disc) - minimum_filter(high, footprint=disc)) * cell
    worth = np.where((nearest > 0.03) & (drop < 0.8 * FOOTING) & ((nearest < 0.1) | (not by_water)), steepest, -1)
    best = np.unravel_index(worth.argmax(), worth.shape)
    return places[best], f"steepest {np.degrees(np.arccos(worth[best])):.0f} degrees over its footprint, {drop[best]:.3f} from lowest to highest, edge {nearest[best]:.3f} from water"


def wet(drops: np.ndarray, box: float, spot: np.ndarray, across: float, turn: np.ndarray, most: int = 6000) -> dict:
    """The drops lying in a view, at most `most` of them, in 65534ths of its width from its middle.

    Components
    ----------
    - how: How is the water carried inside a page?
    """
    here = ((drops - spot + box / 2) % box - box / 2) @ turn.T / across
    here = here[(np.abs(here) < 0.5).all(axis=1)]
    shown = np.random.default_rng(1).permutation(here)[:most]
    return {"all": len(here), "xyz": base64.b64encode(np.round(shown * 65534).astype("<i2").tobytes()).decode()}


def pull_around(pull: np.ndarray, box: float, spot: np.ndarray, across: float, turn: np.ndarray = np.eye(3)) -> dict:
    """Gravity on a lattice of points through a zoom, as bytes against the strongest pull there.

    Components
    ----------
    - how: How is gravity carried inside a page?
    """
    line = (np.linspace(-0.5, 0.5, LINE_GRID)) * across
    lattice = np.stack(np.meshgrid(line, line, line, indexing="ij"))
    where = (np.einsum("ji,jxyz->ixyz", turn, lattice) + spot[:, None, None, None]) / box * pull.shape[1] - 0.5
    here = np.einsum("ij,jxyz->ixyz", turn, np.stack([map_coordinates(part, where, order=1, mode="grid-wrap") for part in pull]))
    most = float(np.linalg.norm(here, axis=0).max())
    stored = np.round(here / most * 127).astype(np.int8)
    return {"most": most, "n": LINE_GRID, "xyz": base64.b64encode(stored.transpose(3, 2, 1, 0).tobytes()).decode()}


def outline(centre: np.ndarray, across: float, axes: np.ndarray, other: tuple, box: float) -> dict:
    """Where another cube lies in a view: its middle and half its sides, in widths of the view.

    Components
    ----------
    - how: How does a view show where the next one lies?
    """
    width, spot, turn = other
    middle = axes @ ((spot - centre + box / 2) % box - box / 2) / across
    return {"middle": middle.round(4).tolist(), "sides": (turn @ axes.T * width / across / 2).round(4).tolist()}


def packed(field: np.ndarray, span: tuple[float, float] = LOG_RANGE) -> str:
    """The logarithm of a density field, one byte a cell over `span`, compressed for the page.

    Components
    ----------
    - how: How is a density field carried inside a page?
    """
    low, high = span
    stored = np.round((np.clip(np.log10(np.maximum(field, 1e-6)), low, high) - low) / (high - low) * 255).astype(np.uint8)
    return base64.b64encode(gzip.compress(stored.transpose(2, 1, 0).tobytes(), mtime=0)).decode()


def main(directory: str, out: str, kept: str | None = None) -> None:
    """Measure the density, how each surface holds together, where water collects, and write the page.

    The water takes about 7 minutes. With `kept`, a .npz file, it is saved
    there, and read from there the next time.

    Components
    ----------
    - how: How are the measurements and figures put together?
    """
    points, box, _ = load(Path(directory))
    field = density(points, box)
    halos = field > HALO
    rows = []
    for power in np.arange(-1.2, 1.41, 0.1):
        inside = field > 10**power
        joined = largest_piece(inside)
        rows.append([round(float(power), 2), round(float(inside.mean()), 4), round(float((joined & halos).sum() / halos.sum()), 4)])
    reach = cKDTree(points, boxsize=box).query(points, k=[NEIGHBOURS], workers=-1)[0][:, 0]
    fine = density(points, box, PULL_GRID)
    pull = gravity(fine, box)
    area, aligned, inward = level_ground(fine, pull, box)
    good = np.where(aligned > LEVEL, area, 0)
    place, _ = best_place(good, box, ZOOMS[1])
    print("whole box: surface", area.sum().round(), "level share", (good.sum() / area.sum()).round(3), "held", (area[aligned > 0].sum() / area.sum()).round(3))
    saved = dict(np.load(kept)) if kept and Path(kept).exists() else {}
    drops = saved["drops"] if "drops" in saved else flood(fine, pull, area, box, DROP, SECONDS)
    water = deepest(drops, box, place, ZOOMS[1])
    turn = upright(pull, box, water, HALF)
    print("water", water.round(2), "is", np.linalg.norm((water - place + box / 2) % box - box / 2).round(2), "Mpc/h from the most level ground; up", turn[2].round(2))
    small = saved["small"] if "small" in saved else finer(drops, fine, pull, area, box, water, turn)
    if kept:
        np.savez(kept, drops=drops, small=small)
    # Every zoom is centred on the water. The two closest keep it low in the view, so they show its ground and the sky, not the far side.
    boxes = [(across, (water + rise * across * turn[2]) % box, turn, name) for across, rise, name in
             ((ZOOMS[0], 0, ""), (ZOOMS[1], 0, ""), (HALF, CLOSE_RISE, "One side"), (ZOOMS[2], CLOSE_RISE, "1 Mpc/h"))]
    towns = cities(fine, area, aligned, pull, small, box, water, turn)
    ways = [upright(pull, box, spot, 0.1) for _, spot in towns]
    tree = cKDTree(small, boxsize=box)
    for n, ((name, spot), way) in enumerate(zip(towns, ways)):  # onto the finer ground the page shows
        spot, told = footing(zoomed(points, reach, box, spot, 1.2, way), 1.2, spot, way, pull, box, tree, name == "Shore city")
        towns[n], ways[n] = (name, spot), upright(pull, box, spot, 0.1)
        print(name, told, "Mpc/h")
    boxes += [(CITY_VIEW, (spot + 0.03 * CITY_VIEW * way[2]) % box, way, name) for (name, spot), way in zip(towns, ways)]
    if kept:  # for render.py
        np.savez(kept, drops=drops, small=small, towns=np.array([spot for _, spot in towns]), ways=np.array(ways))
    built = lambda spot, across, axes: [{"name": name, **{k: v for k, v in outline(spot, across, axes, (0, town, axes), box).items() if k == "middle"}, "way": (way @ axes.T).round(4).tolist()} for (name, town), way in zip(towns, ways)]
    shift = GRID // 2 - np.round(water / box * GRID).astype(int)
    views = [{"across": box, "grid": GRID, "next": outline(water, box, np.eye(3), boxes[0][:3], box), "water": [0, 0, 0], "drops": wet(drops, box, water, box, np.eye(3), 12000), "cities": built(water, box, np.eye(3)), "inside": [r[1] for r in rows], "volume": packed(np.roll(field, shift, (0, 1, 2)))}]
    apart = np.abs(((drops - water + box / 2) % box - box / 2) @ turn.T).max(axis=1)
    all_water = [(small, DROP / SPLIT), (drops[apart >= ZOOMS[1] / 2 + 0.2], DROP)]  # the fine drops, and the rest from past where those reach
    for n, (across, centre, axes, name) in enumerate(boxes):
        part = zoomed(points, reach, box, centre, across, axes)
        span = LOG_RANGE if across > CITY_VIEW else CITY_RANGE  # finer steps up close, where coarse ones would show as ripples
        views.append({"across": across, "grid": ZOOM_GRID, "volume": packed(part, span), "range": span, "pull": pull_around(pull, box, centre, across, axes), "name": name,
                      "next": outline(centre, across, axes, boxes[n + 1][:3], box) if n < 3 else None,
                      "water": outline(centre, across, axes, (0, water, axes), box)["middle"], "sea": sea(all_water, box, centre, across, axes), "cities": built(centre, across, axes),
                      "inside": [round(float((part > 10 ** r[0]).mean()), 4) for r in rows]})
        if across == CITY_VIEW:
            views[-1]["wide"] = [{"across": wide, "volume": packed(zoomed(points, reach, box, centre, wide, axes), span), "sea": sea(all_water, box, centre, wide, axes),
                                  "pull": pull_around(pull, box, centre, wide, axes)} for wide in CITY_LAND]
    data = {"range": LOG_RANGE, "common": round(most_common(field), 3),
            "median": round(float(np.median(field)), 3), "rows": rows, "level": LEVEL, "surface": SURFACE, "drop": DROP, "detail": DETAIL, "scale": SCALE, "views": views}
    print({k: v for k, v in data.items() if k in ("common", "median")})
    Path(out).write_text((HERE / "template.html").read_text().replace("/*DATA*/", json.dumps(data)))


if __name__ == "__main__":
    main(*sys.argv[1:4])

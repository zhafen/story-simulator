"""Build the page that shows surfaces of constant density in the simulated dark matter.

    uv run --with h5py --with scipy --with matplotlib python apps/cosmic_web/build.py SNAPSHOT_DIR OUT.html

Components
----------
- how: How is the ground of the worlds outlined in the dark matter?
- how_parent: story_sim_density_surfaces
"""
from __future__ import annotations

import base64
import gzip
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, label, uniform_filter, map_coordinates
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from plot_cosmic_web import NEIGHBOURS, load  # noqa: E402

GRID = 128  # cells along the box: one per particle on average
HALO = 100  # times the average density: cells this dense count as halos
SURFACE = 2.0  # times the average density: the surface of the worlds
ZOOMS = (8.0, 3.0, 1.0)  # Mpc/h across, around the most level ground of that size
ZOOM_GRID, MARGIN = 96, 1.0  # cells across a zoom, Mpc/h of matter taken in around it
HALF = 2.0  # Mpc/h across the box that holds one side of the chosen piece
POOL_SIZES, POOL_REACH = (1.0, 0.8, 0.6), 0.05  # Mpc/h across to try around the water, and widths of the view within which drops are one pool
LEVEL = 0.9  # ground is level where gravity runs this close to straight into it (1 is exactly, 0.9 is 26 degrees off)
OMEGA, HUBBLE = 0.238, 0.73  # the simulation's matter density and h
PULL_GRID, LINE_GRID = 256, 32  # cells for solving gravity, and points across a zoom where the page has it
LOG_RANGE = (-2.0, 2.0)  # log10 of times the average, as stored in the page


def density(points: np.ndarray, box: float, grid: int = GRID) -> np.ndarray:
    """Density in each cell over the average, each particle blurred over its distance to its neighbours.

    Components
    ----------
    - how: How is the density in every part of the box measured?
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
    - how: How is the most common density found?
    """
    counts, edges = np.histogram(np.log10(field), np.arange(-3, 4, width))
    return float(10 ** (edges[gaussian_filter(counts.astype(float), 3).argmax()] + width / 2))


def largest_piece(inside: np.ndarray) -> np.ndarray:
    """The cells of the largest connected piece, joined across the box's edges, since the box repeats.

    Components
    ----------
    - how: How is it checked that a surface holds together?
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
    - how: How is gravity at any point of the box found?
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


def level_ground(field: np.ndarray, pull: np.ndarray, box: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Area of the worlds' surface in each cell, and how straight into the ground gravity points there.

    The second is the dot product of the directions of gravity and of the
    inward normal: 1 straight down, 0 along the ground, below 0 off it.
    The third is that inward normal. Area comes from the crossings of the surface between neighbouring
    cells: a patch is crossed |nx| + |ny| + |nz| times per cell face.

    Components
    ----------
    - how: How is it judged whether people could build on a piece of ground?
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
    - how: How is the best place for a civilization found?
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


def one_side(field: np.ndarray, area: np.ndarray, good: np.ndarray, inward: np.ndarray, pull: np.ndarray, box: float, place: np.ndarray, across: float) -> tuple[np.ndarray, np.ndarray]:
    """The centre and the directions of a cube, `HALF` wide, holding one side of the piece of the worlds around `place`.

    The side kept is the one with more level ground, of the two along the
    line that ground faces the most, cut through the middle of the
    piece's matter. The cube is then turned about the middle of its
    ground, once, so that up is straight against the average gravity
    there. Turning it again and again takes in other ground each time
    and wanders off.

    Components
    ----------
    - how: How is one side of a filament cut out as a map?
    """
    grid = len(field)
    away = [((np.arange(grid) + 0.5) * box / grid - c + box / 2) % box - box / 2 for c in place]
    near = np.ix_(*[np.abs(a) < across for a in away])
    where = np.stack(np.meshgrid(*[a[np.abs(a) < across] for a in away], indexing="ij"), axis=-1)
    outward, falls = (np.stack([component[near] for component in v], axis=-1) for v in (-inward, pull))
    piece = (np.abs(where) < across / 2).all(axis=-1)
    level, ground, matter = good[near] * piece, area[near], (field[near] > SURFACE) & piece
    up = np.linalg.eigh(np.einsum("xyz,xyzi,xyzj->ij", level, outward, outward))[1][:, -1]
    sides = [(level * (sign * (outward @ up) > 0.5)).sum() for sign in (1, -1)]
    up = up if sides[0] >= sides[1] else -up
    print("facing", up.round(2), "level ground each side", np.round(sides, 1))
    height = where @ up
    cut = np.median(height[matter])
    kept = level * (outward @ up > 0.5) * (height > cut)
    middle = (where * kept[..., None]).sum(axis=(0, 1, 2)) / kept.sum()
    rise = HALF / 2 - (middle @ up - cut)  # from the ground's middle to the cube's
    for step in range(2):
        centre = middle + rise * up
        side = np.eye(3)[np.abs(up).argmin()]
        east = np.cross(side, up) / np.linalg.norm(np.cross(side, up))
        turn = np.stack([east, np.cross(up, east), up])
        held = ground * (np.abs((where - centre) @ turn.T) < HALF / 2).all(axis=-1)
        mean = (falls * held[..., None]).sum(axis=(0, 1, 2)) / held.sum()
        against = -mean / np.linalg.norm(mean)
        print("up", up.round(3), "is off the average gravity on its ground by", np.degrees(np.arccos(against @ up)).round(1), "degrees")
        if step == 0:
            up = against
    return (place + centre) % box, turn


def pool(volume: str, pull: dict) -> np.ndarray:
    """The middle of the place where most water collects in a view, in widths of the view from its centre.

    The page's own water runs on it: drops start evenly through the open
    space. The place is the drop with the most others within `POOL_REACH`,
    averaged with them.

    Components
    ----------
    - how: How is the place where most water collects found?
    """
    level = (np.log10(SURFACE) - LOG_RANGE[0]) / (LOG_RANGE[1] - LOG_RANGE[0]) * 255
    given = {"volume": volume, "grid": ZOOM_GRID, "pull": pull["xyz"], "lattice": pull["n"], "level": level, "drops": 6000, "seconds": 45}
    ran = subprocess.run(["node", HERE / "collect.js"], input=json.dumps(given), capture_output=True, text=True, check=True)
    drops = json.loads(ran.stdout)
    states = [d["state"] for d in drops]
    print("water", {s: states.count(s) for s in sorted(set(states))})
    landed = np.array([d["p"] for d in drops if d["state"] in ("resting", "rolling")])
    near = cKDTree(landed).query_ball_point(landed, POOL_REACH)
    most = max(near, key=len)
    print("largest pool", len(most), "of", len(landed), "drops that stayed, at", landed[most].mean(axis=0).round(3))
    return landed[most].mean(axis=0)


def single_ground(part: np.ndarray) -> float:
    """The share of upright columns of a view that go from ground to sky exactly once.

    Components
    ----------
    - how: How is it told whether a view holds one ground or several?
    """
    inside = part > SURFACE
    return float(((inside[:, :, 1:] != inside[:, :, :-1]).sum(axis=2)[inside[:, :, 0] & ~inside[:, :, -1]] == 1).sum() / inside[:, :, 0].size)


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


def packed(field: np.ndarray) -> str:
    """The logarithm of a density field, one byte a cell, compressed for the page.

    Components
    ----------
    - how: How is a density field carried inside a page?
    """
    low, high = LOG_RANGE
    stored = np.round((np.clip(np.log10(np.maximum(field, 1e-6)), low, high) - low) / (high - low) * 255).astype(np.uint8)
    return base64.b64encode(gzip.compress(stored.transpose(2, 1, 0).tobytes(), mtime=0)).decode()


def main(directory: str, out: str) -> None:
    """Measure the density, how each surface holds together, and write the page.

    Components
    ----------
    - how: How are the density and its figures put in the page?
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
    centres = [place, place, best_place(good, box, ZOOMS[2], place, ZOOMS[1])[0]]
    for name, centre, across in zip(("8", "3", "1"), centres, ZOOMS):
        inside = np.ix_(*[np.abs(((np.arange(PULL_GRID) + 0.5) * box / PULL_GRID - c + box / 2) % box - box / 2) < across / 2 for c in centre])
        print(name, centre.round(2), "surface", area[inside].sum().round(1), "level", good[inside].sum().round(1), "share", (good[inside].sum() / area[inside].sum()).round(3))
    print("whole box: surface", area.sum().round(), "level share", (good.sum() / area.sum()).round(3), "held", (area[aligned > 0].sum() / area.sum()).round(3))
    half, turn = one_side(fine, area, good, inward, pull, box, place, ZOOMS[1])
    boxes = [(ZOOMS[0], centres[0], np.eye(3), ""), (ZOOMS[1], centres[1], np.eye(3), ""), (HALF, half, turn, "One side"), (ZOOMS[2], centres[2], np.eye(3), "")]
    halved = zoomed(points, reach, box, half, HALF, turn)
    water = half + pool(packed(halved), pull_around(pull, box, half, HALF, turn)) * HALF @ turn
    tries = []
    for size in POOL_SIZES:
        for rise in (0.0, 0.2):  # how far above the pool the middle is, in widths
            middle = (water + rise * size * turn[2]) % box
            tries.append((single_ground(zoomed(points, reach, box, middle, size, turn)), size, rise, middle))
            print("pool box", size, "raised", rise, "single ground", round(tries[-1][0], 3))
    _, size, _, middle = max(tries, key=lambda t: t[0])
    boxes.insert(3, (size, middle, turn, "Where water collects"))
    shift = GRID // 2 - np.round(place / box * GRID).astype(int)
    views = [{"across": box, "grid": GRID, "next": outline(place, box, np.eye(3), (ZOOMS[0], place, np.eye(3)), box), "inside": [r[1] for r in rows], "volume": packed(np.roll(field, shift, (0, 1, 2)))}]
    for n, (across, centre, axes, name) in enumerate(boxes):
        part = zoomed(points, reach, box, centre, across, axes)
        views.append({"across": across, "grid": ZOOM_GRID, "volume": packed(part), "pull": pull_around(pull, box, centre, across, axes), "name": name,
                      "next": outline(centre, across, axes, boxes[n + 1][:3], box) if n < 3 else None,
                      "inside": [round(float((part > 10 ** r[0]).mean()), 4) for r in rows]})
    data = {"range": LOG_RANGE, "common": round(most_common(field), 3),
            "median": round(float(np.median(field)), 3), "rows": rows, "level": LEVEL, "views": views}
    print({k: v for k, v in data.items() if k in ("common", "median")})
    Path(out).write_text((HERE / "template.html").read_text().replace("/*WATER*/", (HERE / "water.js").read_text()).replace("/*DATA*/", json.dumps(data)))


if __name__ == "__main__":
    main(*sys.argv[1:3])

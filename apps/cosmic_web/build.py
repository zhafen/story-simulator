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
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, label, map_coordinates
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from plot_cosmic_web import NEIGHBOURS, load  # noqa: E402

GRID = 128  # cells along the box: one per particle on average
HALO = 100  # times the average density: cells this dense count as halos
SURFACE = 2.0  # times the average density: the surface of the worlds
ZOOMS = (8.0, 3.0, 1.0)  # Mpc/h across, each around the same random spot
ZOOM_GRID, MARGIN, SEED = 96, 1.0, 1  # cells across a zoom, Mpc/h of matter taken in around it, the spot's draw
OMEGA, HUBBLE = 0.238, 0.73  # the simulation's matter density and h
PULL_GRID, ARROW_GRID = 256, 32  # cells for solving gravity, and points across a zoom where the page has it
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


def zoomed(points: np.ndarray, reach: np.ndarray, box: float, spot: np.ndarray, across: float) -> np.ndarray:
    """Density over the average in a cube `across` Mpc/h wide around `spot`, measured anew on finer cells.

    Each particle keeps the blur it has in the whole box, about the distance
    to its neighbours, so nothing finer than that shows up.

    Components
    ----------
    - how: How is a small part of the box seen in more detail?
    """
    cell = across / ZOOM_GRID
    pad = int(np.ceil(MARGIN / cell))
    grid = ZOOM_GRID + 2 * pad
    place = (points - spot + box / 2) % box - box / 2 + grid * cell / 2
    near = ((place >= 0) & (place < grid * cell)).all(axis=1)
    level = np.clip(np.round(2 * np.log2(reach[near] / cell)), -2, None).astype(int)
    flat = np.ravel_multi_index((place[near] / cell).astype(int).T, (grid,) * 3)
    total = np.zeros((grid,) * 3, "f4")
    for step in np.unique(level):
        counts = np.bincount(flat[level == step], minlength=grid**3).reshape((grid,) * 3).astype("f4")
        total += gaussian_filter(counts, 0.5 * 2 ** (step / 2), mode="constant", truncate=3)
    inner = slice(pad, pad + ZOOM_GRID)
    return total[inner, inner, inner] / (len(points) / box**3 * cell**3)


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


def pull_around(pull: np.ndarray, box: float, spot: np.ndarray, across: float) -> dict:
    """Gravity on a lattice of points through a zoom, as bytes against the strongest pull there.

    Components
    ----------
    - how: How is gravity carried inside a page?
    """
    line = (np.linspace(-0.5, 0.5, ARROW_GRID)) * across
    where = np.stack(np.meshgrid(*[(line + s) / box * pull.shape[1] - 0.5 for s in spot], indexing="ij"))
    here = np.stack([map_coordinates(part, where, order=1, mode="grid-wrap") for part in pull])
    most = float(np.linalg.norm(here, axis=0).max())
    stored = np.round(here / most * 127).astype(np.int8)
    return {"most": most, "n": ARROW_GRID, "xyz": base64.b64encode(stored.transpose(3, 2, 1, 0).tobytes()).decode()}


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
    pull = gravity(density(points, box, PULL_GRID), box)
    worlds = np.argwhere(largest_piece(field > SURFACE))
    for cell in np.random.default_rng(SEED).permutation(worlds):  # the first that is also inside when seen up close
        spot = (cell + 0.5) * box / GRID
        if zoomed(points, reach, box, spot, 3.0)[(ZOOM_GRID // 2,) * 3] > SURFACE:
            break
    around = reach[(np.abs((points - spot + box / 2) % box - box / 2) < 0.5).all(axis=1)]
    print("spot", spot.round(2), "density", field[tuple(cell)].round(2), "typical blur near it, Mpc/h", np.median(around).round(3))
    views = [{"across": box, "grid": GRID, "inside": [r[1] for r in rows], "volume": packed(np.roll(field, GRID // 2 - cell, (0, 1, 2)))}]
    for across in ZOOMS:
        part = zoomed(points, reach, box, spot, across)
        views.append({"across": across, "grid": ZOOM_GRID, "volume": packed(part), "pull": pull_around(pull, box, spot, across),
                      "inside": [round(float((part > 10 ** r[0]).mean()), 4) for r in rows]})
    print([(v["across"], v["inside"][15]) for v in views])
    data = {"range": LOG_RANGE, "common": round(most_common(field), 3),
            "median": round(float(np.median(field)), 3), "rows": rows, "views": views}
    print({k: v for k, v in data.items() if k in ("common", "median")})
    Path(out).write_text((HERE / "template.html").read_text().replace("/*DATA*/", json.dumps(data)))


if __name__ == "__main__":
    main(*sys.argv[1:3])

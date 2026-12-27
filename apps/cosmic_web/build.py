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
from scipy.ndimage import gaussian_filter, label
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from plot_cosmic_web import NEIGHBOURS, load  # noqa: E402

GRID = 128  # cells along the box: one per particle on average
HALO = 100  # times the average density: cells this dense count as halos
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
    low, high = LOG_RANGE
    stored = np.round((np.clip(np.log10(field), low, high) - low) / (high - low) * 255).astype(np.uint8)
    data = {"grid": GRID, "box": box, "range": LOG_RANGE, "common": round(most_common(field), 3),
            "median": round(float(np.median(field)), 3), "rows": rows,
            "volume": base64.b64encode(gzip.compress(stored.transpose(2, 1, 0).tobytes(), mtime=0)).decode()}
    print({k: v for k, v in data.items() if k != "volume"})
    Path(out).write_text((HERE / "template.html").read_text().replace("/*DATA*/", json.dumps(data)))


if __name__ == "__main__":
    main(*sys.argv[1:3])

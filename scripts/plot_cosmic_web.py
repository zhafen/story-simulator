"""Plot where the dark matter is in a simulated universe today: the framework the world is built on.

The snapshot is snapshot_033 of the yt project's sample data (OWLS, 128^3 dark
matter particles, 25 Mpc/h box, redshift 0), 269 MB, not kept in this repository:
https://yt-project.org/data/snapshot_033.tar.gz

    uv run --with h5py --with scipy --with matplotlib python scripts/plot_cosmic_web.py SNAPSHOT_DIR OUT.png

Components
----------
- how: How is a simulated dark matter distribution seen before worlds are made from it?
- how_parent: story_sim_cosmic_framework
"""
from __future__ import annotations

import sys
from pathlib import Path

import h5py
import matplotlib
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

CELLS = 700  # map cells along the box
NEIGHBOURS = 16  # each particle is spread over the distance to its 16th neighbour
SLAB = 5.0  # Mpc/h, the depth of the thin slice
SURFACE, INK, MUTED = "#0d0d0d", "#ffffff", "#c3c2b7"
ONE_HUE = LinearSegmentedColormap.from_list("blue", ["#0d0d0d", "#0d366b", "#256abf", "#6da7ec", "#cde2fb", "#ffffff"])


def load(directory: Path) -> tuple[np.ndarray, float, float]:
    """The dark matter positions (comoving Mpc/h), the box size and the redshift.

    Components
    ----------
    - how: How are dark matter positions read from a snapshot?
    """
    parts, box, redshift = [], 0.0, 0.0
    for file in sorted(Path(directory).rglob("*.hdf5")):
        with h5py.File(file) as f:
            parts.append(f["PartType1/Coordinates"][:].astype("f8"))
            box, redshift = float(f["Header"].attrs["BoxSize"]), float(f["Header"].attrs["Redshift"])
    return np.concatenate(parts) % box, box, redshift


def surface_density(xy: np.ndarray, reach: np.ndarray, box: float) -> np.ndarray:
    """Matter per cell seen along z, over the mean, each particle blurred over its own `reach`.

    Components
    ----------
    - how: How are scattered particles turned into a smooth map?
    """
    size, total = box / CELLS, np.zeros((CELLS, CELLS))
    level = np.clip(np.round(2 * np.log2(reach / size)), -2, 12).astype(int)
    for step in np.unique(level):
        counts, _, _ = np.histogram2d(*xy[level == step].T, bins=CELLS, range=[[0, box]] * 2)
        total += gaussian_filter(counts, 0.5 * 2 ** (step / 2), mode="wrap")
    return total / total.mean()


def main(directory: str, out: str) -> None:
    """Draw the whole box and a thin slice of it, one above the other.

    Components
    ----------
    - how: How are the whole box and one slice of it shown together?
    """
    points, box, redshift = load(Path(directory))
    reach = cKDTree(points, boxsize=box).query(points, k=[NEIGHBOURS], workers=-1)[0][:, 0]
    middle = np.abs(points[:, 2] - box / 2) < SLAB / 2
    fig, axes = plt.subplots(2, 1, figsize=(8, 15), facecolor=SURFACE, layout="constrained")
    for ax, keep, title in ((axes[0], slice(None), f"The whole box, {box:g} Mpc/h deep"),
                            (axes[1], middle, f"A slice through the middle, {SLAB:g} Mpc/h deep")):
        density = np.log10(np.maximum(surface_density(points[keep, :2], reach[keep], box), 1e-3))
        image = ax.imshow(density.T, origin="lower", extent=[0, box, 0, box], cmap=ONE_HUE,
                          vmin=np.percentile(density, 2), vmax=np.percentile(density, 99.9))
        ax.set_title(title, color=INK, loc="left", fontsize=14)
        ax.set_xlabel("x (Mpc/h)", color=MUTED)
        ax.set_ylabel("y (Mpc/h)", color=MUTED)
        ax.tick_params(colors=MUTED)
        for spine in ax.spines.values():
            spine.set_visible(False)
        bar = fig.colorbar(image, ax=ax, shrink=0.8, pad=0.02)
        bar.set_label("Matter along the line of sight, log10 of times the average", color=MUTED)
        bar.ax.tick_params(colors=MUTED)
        bar.outline.set_visible(False)
    fig.suptitle(f"Dark matter today (redshift {abs(redshift):.0f}): {len(points):,} particles, OWLS simulation",
                 color=INK, fontsize=15, x=0.02, ha="left")
    fig.savefig(out, dpi=130, facecolor=SURFACE)


if __name__ == "__main__":
    main(*sys.argv[1:3])

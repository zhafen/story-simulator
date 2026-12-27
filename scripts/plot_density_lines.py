"""Draw a 2D cut through the dark matter with lines of constant density: the surfaces of the worlds, seen edge on.

    uv run --with h5py --with scipy --with matplotlib python scripts/plot_density_lines.py SNAPSHOT_DIR OUT.png

Components
----------
- how: How are the worlds' surfaces seen in two dimensions?
- how_parent: story_sim_density_surfaces
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "apps/cosmic_web"), str(Path(__file__).resolve().parent)]
from build import density, most_common  # noqa: E402
from plot_cosmic_web import INK, MUTED, SURFACE, load  # noqa: E402


def main(directory: str, out: str) -> None:
    """Draw the same cut twice: at the most common density, and at twice the average.

    Components
    ----------
    - how: How do two choices of density compare on the same cut?
    """
    points, box, _ = load(Path(directory))
    field = density(points, box)
    grid = len(field)
    through = np.unravel_index((np.log10(field).sum(axis=(0, 1))).argmax(), (grid,))[0]
    cut, centres = np.log10(field[:, :, through]).T, (np.arange(grid) + 0.5) * box / grid
    fig, axes = plt.subplots(2, 1, figsize=(8, 15.4), facecolor=SURFACE, layout="constrained")
    common = most_common(field)
    for ax, level, title in ((axes[0], common, f"Most common density, {common:.2f} times the average"),
                             (axes[1], 2.0, "Twice the average density")):
        ax.set_facecolor(SURFACE)
        ax.contourf(centres, centres, cut, levels=[np.log10(level), 9], colors=["#184f95"])
        ax.contour(centres, centres, cut, levels=[np.log10(level)], colors=["#cde2fb"], linewidths=1.3, linestyles="solid")
        ax.set(aspect="equal", xlim=(0, box), ylim=(0, box))
        ax.set_title(f"{title}: {100 * (field > level).mean():.0f}% of space is inside", color=INK, loc="left", fontsize=14)
        ax.set_xlabel("x (Mpc/h)", color=MUTED)
        ax.set_ylabel("y (Mpc/h)", color=MUTED)
        ax.tick_params(colors=MUTED)
        for spine in ax.spines.values():
            spine.set_color("#383835")
    fig.suptitle(f"One cut at z = {centres[through]:.1f} Mpc/h. Blue: inside a world. Line: its surface. Black: open space.",
                 color=INK, fontsize=13, x=0.02, ha="left")
    fig.savefig(out, dpi=130, facecolor=SURFACE)


if __name__ == "__main__":
    main(*sys.argv[1:3])

"""Draw which colour the glowing ground has, region by region, all over the box.

    python apps/cosmic_web/regions.py > apps/cosmic_web/regions.json

Shore gets most of its light from ground within HOME_REACH of it, and all of that is cream. Beyond, each region's colour is drawn at
random from the World Viewer's seven. The same SEED always gives the same sky. Lengths are in Mpc/h, one of which is 5 km, and the box repeats.

Components
----------
- how: How is the colour of far-off light chosen?
- how_parent: story_sim_light_color_palette_regions
"""
import json

import numpy as np
from sky_clock import COLORS

BOX = 25.0
HOME, HOME_COLOR = (12.4497, 8.6936, 3.7913), "cream"  # Shore, as data/shore's shore_site has it
HOME_REACH = 10.0  # 50 km: 58% of the light that reaches Shore comes from within it
ACROSS = 5  # regions along each side of the box, so that each is about 25 km wide
SEED = 1


def draw(seed: int = SEED) -> list[dict]:
    """The middle and the colour of each region; a place belongs to the nearest middle.

    Components
    ----------
    - how: How is each region's colour picked?
    """
    rng, wide = np.random.default_rng(seed), BOX / ACROSS
    return [{"at": ((np.array(cell) + rng.random(3)) * wide).round(3).tolist(), "color": str(rng.choice(list(COLORS)))}
            for cell in np.ndindex(ACROSS, ACROSS, ACROSS)]


def color_at(places: np.ndarray, regions: list[dict] | None = None) -> np.ndarray:
    """The name of the colour of glowing ground at each place (Mpc/h).

    Components
    ----------
    - how: How is the colour of one place found?
    """
    regions, places = regions or draw(), np.atleast_2d(places)
    off = lambda middles: np.linalg.norm((places[:, None] - np.atleast_2d(middles) + BOX / 2) % BOX - BOX / 2, axis=-1)
    names = np.array([r["color"] for r in regions])[off([r["at"] for r in regions]).argmin(axis=1)]
    return np.where(off(HOME)[:, 0] < HOME_REACH, HOME_COLOR, names)


if __name__ == "__main__":
    print(json.dumps({"home": {"at": HOME, "reach": HOME_REACH, "color": HOME_COLOR}, "seed": SEED, "regions": draw()}))

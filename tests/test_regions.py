"""Which colour the glowing ground has, region by region."""
import json
import sys
from pathlib import Path

import numpy as np

APP = Path(__file__).parents[1] / "apps/cosmic_web"
sys.path.insert(0, str(APP))
import regions  # noqa: E402
import sky_clock  # noqa: E402


def test_the_draw_is_kept_and_uses_every_color():
    kept = json.loads((APP / "regions.json").read_text())
    assert kept["regions"] == regions.draw(kept["seed"])
    assert {r["color"] for r in kept["regions"]} == set(sky_clock.COLORS)
    assert regions.draw(2) != regions.draw(1)


def test_cream_around_shore_and_other_colors_beyond():
    ways = np.random.default_rng(0).normal(size=(500, 3))
    ways /= np.linalg.norm(ways, axis=1, keepdims=True)
    assert set(regions.color_at(regions.HOME + 9.9 * ways)) == {"cream"}
    assert len(set(regions.color_at(regions.HOME + 11.5 * ways))) > 3


def test_shore_is_darkest_around_midnight_but_never_black():
    noon, midnight = (sky_clock.light_at_shore(t) for t in (0, 43200))
    assert noon == 1
    assert .05 < midnight < .5

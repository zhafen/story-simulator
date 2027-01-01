"""The pace and brightness of Allsides's coloured bands."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "apps/cosmic_web"))
import sky_clock as sc  # noqa: E402


def test_shortest_light_takes_a_minute_and_cream_a_day():
    assert sc.period(sc.SHORTEST) == pytest.approx(60)
    assert sc.period(sc.wavelength(sc.COLORS["cream"])) == pytest.approx(86400)
    assert sc.wavelength("#ffffff") == pytest.approx((sc.SHORTEST + sc.LONGEST) / 2)


@pytest.mark.parametrize("color", sc.COLORS.values())
def test_spectrum_shows_its_color(color):
    nm, light = sc.spectrum(color)
    eye = sc._eye(nm)
    rgb = np.linalg.inv(sc._TO_XYZ) @ (eye @ light / eye.sum(axis=1) * sc._TO_XYZ.sum(axis=1))
    back = np.where(rgb <= .0031308, rgb * 12.92, 1.055 * np.abs(rgb) ** (1 / 2.4) - .055) * 255
    assert light.min() >= 0
    assert np.allclose(back, [int(color[i:i + 2], 16) for i in (1, 3, 5)], atol=.5)


def test_all_peak_together_then_part():
    assert all(now["brightness"] == pytest.approx(1) for now in sc.sky(sc.PEAK).values())
    half_a_day_on = sc.sky(sc.PEAK + 43200)
    assert half_a_day_on["cream"]["brightness"] == pytest.approx(sc.FAINTEST)
    assert half_a_day_on["white"]["brightness"] > .9

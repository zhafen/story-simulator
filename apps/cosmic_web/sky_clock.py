"""How bright each of Allsides's coloured bands is at a world time.

Every colour pulses at its own pace, set by its mean wavelength: a minute for the shortest light the eye sees, a day for cream, the
colour around Shore, and longer still, on the same log scale, past it. All of them peaked together when the player first came through the door.

    python apps/cosmic_web/sky_clock.py 2163290
"""
import functools
import math
import sys

import numpy as np

SHORTEST, LONGEST = 380.0, 750.0  # nm, the range of visible light
SHORTEST_PERIOD, DAY = 60.0, 86400.0  # seconds
DAY_COLOR = "cream"  # the colour that takes a day
PEAK = 0.0  # world time (s) when all colours peaked together
FAINTEST = 0.01  # of full brightness, so that the colours still show
COLORS = {"ice": "#a4dddb", "leaf": "#d0da91", "cream": "#e7d5b3", "yellow": "#e8c170", "apricot": "#da863e", "pink": "#df84a5",
          "white": "#ffffff"}
SHORE = {"cream": .64, "white": .07, "pink": .07, "leaf": .06, "yellow": .06, "ice": .05, "apricot": .03}  # share of Shore's light from each colour, with regions.py's draw
_TO_XYZ = np.array([[.4124564, .3575761, .1804375], [.2126729, .7151522, .0721750], [.0193339, .1191920, .9503041]])


def _eye(nm):
    """The eye's three responses to each wavelength (CIE 1931, as fitted by Wyman, Sloan and Shirley, 2013)."""
    def bump(mid, below, above):
        return np.exp(-.5 * ((nm - mid) * np.where(nm < mid, below, above)) ** 2)
    return np.array([1.056 * bump(599.8, .0264, .0323) + .362 * bump(442., .0624, .0374) - .065 * bump(501.1, .0490, .0382),
                     .821 * bump(568.8, .0213, .0247) + .286 * bump(530.9, .0613, .0322),
                     1.217 * bump(437., .0845, .0278) + .681 * bump(459., .0385, .0725)])


@functools.lru_cache
def spectrum(color: str):
    """(wavelengths, strengths) of the smoothest light that has this colour (#rrggbb) next to an even white."""
    nm = np.arange(SHORTEST, LONGEST + 1, 5.)
    rgb = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    rgb = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    eye = _eye(nm)
    eye = eye / eye.sum(axis=1, keepdims=True)  # an even spectrum is white
    target = _TO_XYZ @ rgb / _TO_XYZ.sum(axis=1)
    steps = np.diff(np.eye(len(nm)), axis=0)
    lit = np.ones(len(nm), bool)
    while True:  # least change from one wavelength to the next, with no light below nothing
        a, h = eye[:, lit], (steps.T @ steps)[np.ix_(lit, lit)]
        system = np.block([[h, a.T], [a, np.zeros((3, 3))]])
        found = np.linalg.solve(system, np.concatenate([np.zeros(lit.sum()), target]))[:lit.sum()]
        if found.min() >= -1e-9:
            break
        lit[np.flatnonzero(lit)[found < 0]] = False
    light = np.zeros(len(nm))
    light[lit] = found
    return nm, light


@functools.lru_cache
def wavelength(color: str) -> float:
    """Mean wavelength (nm) of a colour's light."""
    nm, light = spectrum(color)
    return float((nm * light).sum() / light.sum())


def period(nm: float) -> float:
    """Seconds from one peak to the next for light of this wavelength: even steps of wavelength multiply it alike."""
    return SHORTEST_PERIOD * (DAY / SHORTEST_PERIOD) ** ((nm - SHORTEST) / (wavelength(COLORS[DAY_COLOR]) - SHORTEST))


def sky(time: float) -> dict:
    """For each colour: its brightness (0 to 1), whether it is swelling, its period and the seconds to its next peak."""
    out = {}
    for name, color in COLORS.items():
        length = period(wavelength(color))
        phase = ((time - PEAK) / length) % 1
        out[name] = {"brightness": FAINTEST + (1 - FAINTEST) * (1 + math.cos(2 * math.pi * phase)) / 2, "swelling": phase > .5,
                     "period": length, "next_peak": (1 - phase) * length}
    return out


def light_at_shore(time: float) -> float:
    """How light it is in Shore, against the moment when all colours peak."""
    now = sky(time)
    return sum(share * now[name]["brightness"] for name, share in SHORE.items()) / sum(SHORE.values())


if __name__ == "__main__":
    for name, now in sorted(sky(float(sys.argv[1])).items(), key=lambda row: row[1]["period"]):
        print(f"{name:8s} {wavelength(COLORS[name]):5.1f} nm  every {now['period'] / 3600:6.1f} h  {now['brightness']:4.0%} "
              f"{'swelling' if now['swelling'] else 'fading':8s}  next peak in {now['next_peak'] / 3600:5.1f} h")
    print(f"Shore is at {light_at_shore(float(sys.argv[1])):.0%} of its fullest light")

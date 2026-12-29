"""Haze over the far land of the pictures, for render.py, and the land left out where nothing would show through it.

Things fade with distance as in the air on Earth, into the light the haze scatters, which is taken to be the same everywhere: the mean light of the scene.
What is approximate: the haze takes nothing from the light on its way to the ground or in reflections, and no spot lights up the haze around it.

Components
----------
- how: How does the far land fade, and where does the land end?
- how_parent: story_sim_box_edges_periodic
"""
from __future__ import annotations

import numpy as np

LEFT = 0.02  # how much still shows at the distance one can see
TINTS = {"light": (1.0, 1.0, 1.0), "blue": (0.45, 0.6, 0.8), "dark": (0.25, 0.27, 0.32)}  # how much of the mean light the haze throws on, in each colour


def clearness(distance, visibility: float, exp=np.exp):
    """How much of a thing shows at a distance, from 1 close by to LEFT at `visibility`.

    Components
    ----------
    - how: How much of a thing shows from far off?
    """
    return exp(distance * (np.log(LEFT) / visibility))


def within(corners: np.ndarray, faces: np.ndarray, eyes: np.ndarray, reach: float) -> tuple[np.ndarray, np.ndarray]:
    """The faces with a corner nearer than `reach` to any of the eyes, and which corners they use. The faces are numbered by those.

    Components
    ----------
    - how: How is land left out that nobody could see?
    """
    near = np.zeros(len(corners), bool)
    for eye in eyes:
        near |= ((corners - eye) ** 2).sum(axis=1) < reach**2
    faces = faces[near[faces].any(axis=1)]
    used = np.zeros(len(corners), bool)
    used[faces] = True
    return np.flatnonzero(used), (np.cumsum(used) - 1)[faces]

"""The land and seas of the whole simulated box, over and over in every direction, for render.py.

The box repeats, so what leaves by one face comes in by the opposite one. The box with the city in its middle is drawn in full, the copies
around it with half the cells, and those around them with a quarter. Copies of one detail fit together exactly, as they share the
corners on the faces between them. They go on for as far as one can see in the haze (haze.py). Without haze they go out to two copies
each way, where about one line of sight in 200 meets no land.

Components
----------
- how: How does the land go on past the faces of the box?
- how_parent: story_sim_box_edges_periodic
"""
from __future__ import annotations

import itertools

import numpy as np
from scipy.ndimage import convolve1d, label
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

STEPS = (1, 2, 4)  # cells of the box that one cell takes in: in the box around the city, in the copies next to it, and in all others


def thinned(field: np.ndarray, step: int, log: bool = True) -> np.ndarray:
    """Every `step`-th cell of a repeating field, and the first one again at the end. With `log`, each is the average around it, as a log, so that thin strands stay.

    Components
    ----------
    - how: How does far land get by with less detail?
    - how_parent: repeats.outline
    """
    if log and step > 1:
        weights = np.r_[0.5, np.ones(step - 1), 0.5] / step
        for axis in range(3):
            field = convolve1d(field, weights, axis=axis, mode="wrap")
    field = np.pad(field[::step, ::step, ::step], (0, 1), mode="wrap")
    return np.log(np.maximum(field, 1e-3)) if log else field


def outline(volume: np.ndarray, level: float, step: int) -> tuple[np.ndarray, np.ndarray]:
    """The corners, in cells of the full box, and the faces of the surface at `level` in a thinned field, turned to look out of where it is higher.

    Components
    ----------
    - how: How is the surface of a copy found, with edges that fit the next copy?
    """
    if not volume.min() < level < volume.max():
        return np.zeros((0, 3)), np.zeros((0, 3), int)
    corners, faces, *_ = marching_cubes(volume, level)
    return corners.astype("f8") * step, faces.astype("i8")[:, ::-1]


def spread(count: int) -> list[tuple[np.ndarray, int]]:
    """The copies out to `count` boxes each way as steps in boxes, with the detail each gets (a place in STEPS). Only those that come within that many boxes.

    Components
    ----------
    - how: How are the copies of the box chosen that are drawn?
    """
    steps = [np.array(v) for v in itertools.product(range(-count, count + 1), repeat=3)]
    return [(v, min(int(np.abs(v).max()), len(STEPS) - 1)) for v in steps if np.linalg.norm(np.maximum(np.abs(v) - 0.5, 0)) < count or not v.any()]


def seen(eyes: np.ndarray, reach: float) -> list[tuple[np.ndarray, int]]:
    """The copies with a part nearer than `reach` to any of the eyes, as `spread` gives them. All is in boxes, and the box around the city goes from 0 to 1.

    Components
    ----------
    - how: How are the copies chosen that show through the haze?
    - how_parent: repeats.spread
    """
    count = int(np.ceil(np.abs(eyes).max() + reach))
    steps = [np.array(v) for v in itertools.product(range(-count, count + 1), repeat=3)]
    off = lambda v: np.linalg.norm(np.maximum(np.maximum(v - eyes, eyes - v - 1), 0), axis=1).min()
    return [(v, min(int(np.abs(v).max()), len(STEPS) - 1)) for v in steps if off(v) < reach or not v.any()]


def sewn(corners: np.ndarray, faces: np.ndarray, coarser: dict[tuple[int, float], np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """A copy whose corners on some faces of the box are moved to the nearest corner of the coarser copy across it. Without what has shrunk to nothing.

    `coarser` has, for a direction and a place along it, the corners of the coarser copy there. All is in cells.

    Components
    ----------
    - how: How do copies of different detail meet without a slit?
    """
    corners = corners.copy()
    for (axis, place), there in coarser.items():
        here = np.flatnonzero(np.abs(corners[:, axis] - place) < 1e-3)
        if len(here) and len(there):
            far, nearest = cKDTree(there).query(corners[here])
            close = far < 2 * STEPS[-1]
            corners[here[close]] = there[nearest[close]]
    return corners, faces[size(corners, faces) > 1e-9]


def size(corners: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """The area of each face."""
    a, c, d = (corners[faces[:, k]] for k in range(3))
    return np.linalg.norm(np.cross(c - a, d - a), axis=1) / 2


def opened(corners: np.ndarray, faces: np.ndarray, half: float, rim: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A surface without what lies in the cube reaching `half` each way, sewn onto the edge, `rim`, of the finer one that fills the cube.

    Faces across the cube's sides stay, with their corners inside it moved to the nearest point of the rim, or straight out to the side where that is further off.

    Components
    ----------
    - how: How do the coarse land and the finer land around the city meet without a gap or a double?
    """
    corners, inside = corners.copy(), np.abs(corners).max(axis=1) < half
    faces = faces[~inside[faces].all(axis=1)]
    moved = np.unique(faces[inside[faces]])
    if len(moved):
        ends = np.linalg.norm(corners[faces[:, 0]] - corners[faces[:, 1]], axis=1)[inside[faces].any(axis=1)]
        side = np.abs(corners[moved]).argmax(axis=1)
        out = corners[moved].copy()
        out[np.arange(len(moved)), side] = np.sign(out[np.arange(len(moved)), side]) * half
        if len(rim):
            far, nearest = cKDTree(rim).query(corners[moved])
            close = far < 2 * np.median(ends)
            out[close] = rim[nearest[close]]
        corners[moved] = out
        faces = faces[size(corners, faces) > 1e-9]
    return corners, faces


def named_apart(marked: np.ndarray) -> tuple[np.ndarray, int]:
    """Each connected piece of the marked cells by a number from 1, joined across the faces of the box, and how many there are.

    Components
    ----------
    - how: How is a sea that crosses a face known to be one sea?
    - how_parent: render.still
    """
    names, count = label(marked)
    pairs = np.concatenate([np.stack([names.take(0, axis).ravel(), names.take(-1, axis).ravel()], axis=1) for axis in range(3)])
    pairs = pairs[(pairs > 0).all(axis=1)]
    joined = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), shape=(count + 1,) * 2), directed=False)[1]
    return joined[names], int(joined.max())

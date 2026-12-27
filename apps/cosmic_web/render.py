"""Path-trace what someone near a city would see, lit in each way under consideration.

    python apps/cosmic_web/render.py SNAPSHOT_DIR WATER.npz OUT_DIR [CITY 0-2] [SAMPLES]

Needs mitsuba, pyoidn, scikit-image, scipy, h5py and matplotlib. WATER.npz is the file build.py keeps.
Lengths are in km at build.py's default scale, where the finest hills are little over 1 km wide, in the city's own directions: z is up there.

Components
----------
- how: How is a first look at the worlds made?
- how_parent: story_sim_render
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import mitsuba as mi
import numpy as np
import pyoidn
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

mi.set_variant("llvm_ad_rgb")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as b  # noqa: E402

KM = b.SCALE  # km in one Mpc/h
SIZE = (960, 540)
GLOW = [1.6, 0.62, 0.2]  # of bare, steep ground
NEAR, FAR = 3.0, 12.0  # Mpc/h across the ground in full detail, and the coarser land beyond it


def mesh(name: str, corners: np.ndarray, faces: np.ndarray, bsdf: dict, glow: list[float] | None = None, smooth: bool = True, share: np.ndarray | None = None) -> dict:
    """A mesh for a Mitsuba scene, that gives off light if `glow` is given: all of it, or `share` of it at each corner.

    Components
    ----------
    - how: How is a surface handed to the renderer?
    """
    side = np.cross(corners[faces[:, 1]] - corners[faces[:, 0]], corners[faces[:, 2]] - corners[faces[:, 0]])
    normals = np.stack([np.bincount(faces.ravel(), np.repeat(side[:, k], 3), len(corners)) for k in range(3)], axis=1)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
    path = Path(tempfile.gettempdir()) / f"render_{name}.ply"
    head = ["ply", "format binary_little_endian 1.0", f"element vertex {len(corners)}", *(f"property float {k}" for k in ("x", "y", "z", "nx", "ny", "nz")),
            f"element face {len(faces)}", "property list uchar int vertex_indices", "end_header"]
    rows = np.empty(len(faces), [("n", "u1"), ("v", "<i4", 3)])
    rows["n"], rows["v"] = 3, faces
    path.write_bytes("\n".join(head).encode() + b"\n" + np.hstack([corners, normals]).astype("<f4").tobytes() + rows.tobytes())
    made = {"type": "ply", "filename": str(path), "face_normals": not smooth, "bsdf": bsdf}
    if not glow:
        return made
    if share is None:
        return made | {"emitter": {"type": "area", "radiance": {"type": "rgb", "value": glow}}}
    marked = mi.load_dict({"type": "ply", "filename": str(path)})
    marked.add_attribute("vertex_glow", mi.TensorXf((share[:, None] * np.array(glow)).astype("f4")))
    marked.write_ply(str(path))
    return made | {"emitter": {"type": "area", "radiance": {"type": "mesh_attribute", "name": "vertex_glow"}}}


def surface(volume: np.ndarray, level: float, across: float) -> tuple[np.ndarray, np.ndarray]:
    """The corners (km from the middle) and faces of the surface at `level` in a cube `across` Mpc/h wide.

    Components
    ----------
    - how: How is a surface of constant density turned into a mesh?
    """
    corners, faces, _, _ = marching_cubes(volume, level)
    return ((corners + 0.5) / len(volume) - 0.5) * across * KM, faces


def towers(ground, seed: int = 7) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Corners and faces of the towers of a city, and of their lit windows.

    Components
    ----------
    - how: How is a miniature city built?
    """
    rng = np.random.default_rng(seed)
    square = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
    corners, faces, panes, lit = [], [], [], []
    for i in range(-4, 5):
        for j in range(-4, 5):
            a, c = (np.array([i, j]) + rng.uniform(-0.17, 0.17, 2)) * 0.12
            far = np.hypot(a, c)
            if far > 0.5:
                continue
            wide, tall = rng.uniform(0.020, 0.034), (0.07 + 0.33 * np.exp(-((far / 0.26) ** 2))) * rng.uniform(0.65, 1.15)
            foot, n = ground(a, c), len(corners) * 8
            corners.append([[a + x * wide, c + y * wide, foot + z] for z in (-0.05, tall) for x, y in square])
            for k in range(4):
                m = (k + 1) % 4
                faces += [[n + k, n + m, n + 4 + m], [n + k, n + 4 + m, n + 4 + k]]
                p, q = square[k] * wide, square[m] * wide
                out = (p + q) / np.linalg.norm(p + q) * 0.0004
                for up in np.arange(0.012, tall - 0.008, 0.012):
                    for part in range(5):
                        if rng.random() < 0.45:
                            ends = [p + (q - p) * t + out + [a, c] for t in ((part + 0.2) / 5, (part + 0.8) / 5)]
                            v = len(panes)
                            panes += [[*e, foot + up + h] for h in (0, 0.006) for e in ends]
                            lit += [[v, v + 1, v + 3], [v, v + 3, v + 2]]
            faces += [[n + 4, n + 5, n + 6], [n + 4, n + 6, n + 7]]
    return np.array(corners).reshape(-1, 3), np.array(faces), np.array(panes), np.array(lit)


def void_sky(field: np.ndarray, box: float, spot: np.ndarray, way: np.ndarray) -> np.ndarray:
    """Light from the voids: for each direction, how much empty space lies that way before the first ground, as a picture of the sky.

    Components
    ----------
    - how: How bright are the voids from where someone stands?
    """
    up, round_ = np.meshgrid((np.arange(256) + 0.5) / 256 * np.pi, (np.arange(512) + 0.5) / 512 * 2 * np.pi, indexing="ij")
    # Mitsuba's sky has y up; it is turned to z up in the scene
    look = np.stack([np.sin(up) * np.sin(round_), np.cos(up), -np.sin(up) * np.cos(round_)], axis=-1)
    look = np.stack([look[..., 0], -look[..., 2], look[..., 1]], axis=-1) @ way
    clear, bright = np.ones(up.shape), np.zeros(up.shape)
    for far in np.arange(0.3, 12, 0.1):
        here = map_coordinates(field, ((spot + look * far) / box * len(field) - 0.5).transpose(2, 0, 1), order=1, mode="grid-wrap")
        clear *= np.clip((1.3 * b.SURFACE - here) / (0.6 * b.SURFACE), 0, 1)  # softly, so that the cells do not show
        bright += clear * np.clip((0.4 - here) / 0.3, 0, 1) * 0.1
    bright = b.gaussian_filter(bright, 2, mode=("nearest", "wrap"))
    return bright[..., None] / 6 * np.array([0.62, 0.80, 1.0])


def main(directory: str, kept: str, out: str, city: str = "0", samples: str = "128") -> None:
    """Render one city in each light.

    Components
    ----------
    - how: How are the ways of lighting compared?
    """
    points, box, _ = b.load(Path(directory))
    saved = np.load(kept)
    spot, way, small = saved["towns"][int(city)], saved["ways"][int(city)], saved["small"]
    reach = cKDTree(points, boxsize=box).query(points, k=[b.NEIGHBOURS], workers=-1)[0][:, 0]
    fine = b.density(points, box, b.PULL_GRID)
    pull = b.gravity(fine, box)
    log = lambda v: np.log(np.maximum(v, 1e-3) / b.SURFACE)
    b.ZOOM_GRID = 192  # finer than the page
    near, wide = (log(b.zoomed(points, reach, box, spot, across, way)) for across in (NEAR, FAR))
    land, faces = surface(near, 0, NEAR)
    away, distant = surface(wide, 0, FAR)
    distant = distant[(np.abs(away[distant].mean(axis=1)) > 0.49 * NEAR * KM).any(axis=1)]

    def split(corners: np.ndarray, faces: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The faces turned to look out of the ground, how bare each corner is (1 where steep against gravity, 0 where people could stand), and the faces with any bare corner."""
        side = np.cross(corners[faces[:, 1]] - corners[faces[:, 0]], corners[faces[:, 2]] - corners[faces[:, 0]])
        normal = np.stack([np.bincount(faces.ravel(), np.repeat(side[:, k], 3), len(corners)) for k in range(3)], axis=1)
        where = (spot + corners / KM @ way) / box * len(fine) - 0.5
        down = np.stack([map_coordinates(p, where.T, order=1, mode="grid-wrap") for p in pull], axis=1) @ way.T
        falls = (normal * down).sum(axis=1)
        level = np.abs(falls) / (np.linalg.norm(normal, axis=1) * np.linalg.norm(down, axis=1) + 1e-30)
        share = np.clip((0.75 - level) / 0.35, 0, 1) ** 2
        return (faces[:, ::-1] if falls.sum() > 0 else faces), share, (share[faces] > 0).any(axis=1)

    (faces, bareness, bare), (distant, steepness, steep) = split(land, faces), split(away, distant)
    heights = np.linspace(-0.6, 0.6, 1200)  # Mpc/h
    cells = lambda v: (v / NEAR + 0.5) * len(near) - 0.5
    column = lambda x, y: map_coordinates(near, [np.full(1200, cells(x / KM)), np.full(1200, cells(y / KM)), cells(heights)], order=1)
    
    def ground(x: float, y: float) -> float:
        """The height of the ground nearest to the city's own level, in km."""
        solid = column(x, y) > 0
        tops = (solid[:-1] & ~solid[1:]).nonzero()[0]
        return heights[tops[np.abs(heights[tops]).argmin()]] * KM if len(tops) else -0.6 * KM

    walls, sides, panes, lit = towers(ground)

    grid, wet_part = 400, 4.0  # Mpc/h
    water = np.zeros((grid,) * 3, "f4")
    apart = cKDTree(small, boxsize=box).query(saved["drops"], workers=-1)[0] > b.DROP  # where the fine drops do not reach
    for places, size in ((small, b.DROP / b.SPLIT), (saved["drops"][apart], b.DROP)):
        here = (((places - spot + box / 2) % box - box / 2) @ way.T / wet_part + 0.5) * grid
        here = here[((here >= 0) & (here < grid)).all(axis=1)].astype(int)
        water += b.gaussian_filter(np.bincount(np.ravel_multi_index(here.T, (grid,) * 3), minlength=grid**3).reshape((grid,) * 3).astype("f4"), max(1.0, 1.3 * size * grid / wet_part)) * np.pi / 6 * (size * grid / wet_part) ** 3 / 0.6
    sea = surface(water, 0.3, wet_part) if water.max() > 0.3 else None

    # look at the city across to the water, or to the land beyond, from a little above the ground
    aim = np.array([0.0, 1.0])
    if sea is not None:
        flatly = sea[0][np.linalg.norm(sea[0], axis=1) < 0.8 * KM][:, :2]
        if len(flatly):
            aim = flatly.mean(axis=0) / np.linalg.norm(flatly.mean(axis=0))
    stand = -aim * 1.9
    eye = [*stand, max(ground(*stand), ground(0, 0)) + 0.55]
    camera = {"type": "perspective", "fov": 48, "to_world": mi.ScalarTransform4f().look_at(origin=eye, target=[*(aim * 0.6), ground(0, 0) + 0.28], up=[0, 0, 1]),
              "film": {"type": "hdrfilm", "width": SIZE[0], "height": SIZE[1], "rfilter": {"type": "gaussian"}}, "sampler": {"type": "independent", "sample_count": int(samples)}}
    earth = {"type": "twosided", "b": {"type": "diffuse", "reflectance": {"type": "rgb", "value": [0.30, 0.25, 0.19]}}}
    stone = {"type": "twosided", "b": {"type": "diffuse", "reflectance": {"type": "rgb", "value": [0.55, 0.55, 0.57]}}}
    wet = {"type": "twosided", "b": {"type": "roughplastic", "alpha": 0.08, "diffuse_reflectance": {"type": "rgb", "value": [0.01, 0.05, 0.08]}}}
    sky = mi.Bitmap(void_sky(fine, box, spot, way).astype("f4"))
    for name in ("voids", "ground", "placed"):
        scene = {"type": "scene", "integrator": {"type": "aov", "aovs": "albedo:albedo,normal:sh_normal", "image": {"type": "path", "max_depth": 6}}, "camera": camera,
                 "level": mesh("level", land, faces[~bare], earth), "far": mesh("far", away, distant[~steep], earth),
                 "cliffs": mesh("cliffs", away, distant[steep], earth, GLOW if name == "ground" else None, share=steepness),
                 "bare": mesh("bare", land, faces[bare], earth, GLOW if name == "ground" else None, share=bareness),
                 "walls": mesh("walls", walls, sides, stone, smooth=False)}
        if sea is not None:
            scene["sea"] = mesh("sea", *sea, wet)
        if name == "voids":
            scene["sky"] = {"type": "envmap", "bitmap": sky, "to_world": mi.ScalarTransform4f().rotate([1, 0, 0], 90)}
        if name == "placed":
            scene["panes"] = mesh("panes", panes, lit, stone, [9, 6.2, 3.2])
        layers = np.array(mi.render(mi.load_dict(scene), seed=1)).astype("f4")
        image, albedo, normal = (np.ascontiguousarray(np.nan_to_num(layers[..., k:k + 3])) for k in (0, layers.shape[-1] - 6, layers.shape[-1] - 3))
        image = np.asarray(pyoidn.denoise(image, albedo=albedo.clip(0, 1), normal=normal, hdr=True))
        bright = np.percentile(image.mean(axis=-1), 97 if name != "placed" else 99.7)
        shown = image * 0.8 / max(bright, 1e-6)
        mi.util.write_bitmap(f"{out}/{name}.png", mi.TensorXf(shown / (1 + 0.35 * shown)))
        print(name, "97th percentile brightness", bright.round(4))


if __name__ == "__main__":
    main(*sys.argv[1:6])

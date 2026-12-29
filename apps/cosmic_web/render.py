"""Path-trace what someone near a city would see, lit in each way under consideration.

    python apps/cosmic_web/render.py SNAPSHOT_DIR WATER.npz OUT_DIR [CITY 0-2] [SAMPLES] [LIGHTS] [ROCK] [WIDTH] [WATERS] [VIEWS] [ANGLE] [AMOUNT] [VISIBILITY] [HAZE]

LIGHTS is a list out of voids, few, middle, many, mixed, ground, placed, gravity_high, gravity_low, hot and fast, with commas between.
The last four light the ground itself, where gravity is strongest or weakest, the gas hottest or the matter fastest, with as much light as the voids give the region.
The first five also give off the same total light and are shown at the same exposure, so only the pattern differs.
The exposure is the voids' own; without voids in the list, it comes from their pictures already in OUT_DIR.

WATER.npz may also be ocean.py's own water.npz, with Shore city moved to the ocean's coast. The views then look for the sea.
WATERS, with such a file, is a list out of clear, murky, deep and solid: how far one can see into the sea. All but clear also draw its surface perfectly
still, and add their name to the pictures'. VIEWS is a list out of near, wide and close, all of them by default.
ANGLE is for the light called along: how steeply, in degrees, matter may go into the ground or come out for the ground to glow; 6 by default.
AMOUNT is empty for as much light as the voids give, or midday: then all ground of the whole box gives off as much on average as the midday sun brings to
level ground on Earth, dark ground too. That works with ROCK, for all lights that glow at spots or by a measure. The pictures are then exposed for daylight, as in
world.html, windows are as bright as at night on Earth, and `+midday` is added to the light's name in the pictures' names.

VISIBILITY is how far one can see through the haze, in km: 150 by default. There 2% of a thing still shows, and what is further off is left out.
HAZE is its colour: dark by default, or blue, or light for the whole of the scene's mean light; blue and dark throw on less of it. With `off` for
VISIBILITY there is no haze, and the box is drawn twice more each way, which takes far more memory and time.
Light from the windows or the voids goes without the repeated land; the sky of the voids already holds what lies further off. Water beyond 30 km needs WATERS other than clear.

With ROCK, one of light_colors.py's, land and towers are of that rock, the spots have the World Viewer's colours, one for each
region of REGION km with the city's own cream, and the towers' windows are lit. The spots' light and the windows' are rendered
apart and added up, so OUT_DIR/ROCK_LIGHTS_VIEW.jpg can be made again by `developed` without rendering.

Needs mitsuba, pyoidn, scikit-image, scipy, h5py and matplotlib. WATER.npz is the file build.py keeps.
Lengths are in km at build.py's default scale, where the finest hills are little over 1 km wide, in the city's own directions: z is up there.

Components
----------
- how: How is a first look at the worlds made?
- how_parent: story_sim_render
"""
from __future__ import annotations

import itertools
import sys
import tempfile
from pathlib import Path

import drjit as dr
import h5py
import mitsuba as mi
import numpy as np
import pyoidn
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

mi.set_variant("llvm_ad_rgb")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as b  # noqa: E402
import haze  # noqa: E402
import light_colors as looks  # noqa: E402
import repeats  # noqa: E402

KM = b.SCALE  # km in one Mpc/h
SIZE = (960, 540)
# Glowing spots: how many over all the ground of the box, and how far each reaches, in Mpc/h
SPOTS = {"few": (90, 0.10), "middle": (900, 0.18), "many": (9000, 0.30)}
MIXES = {"mixed": ("few", "middle")}  # kinds of spots together: an equal part of the light and of its usual number of spots for each
FIELDS = {"gravity_high": ("gravity", 0.95), "gravity_low": ("gravity", 0.05), "hot": ("heat", 0.95), "fast": ("speed", 0.95), "rising": ("rising", 0.95), "vertical": ("vertical", 0.95), "through": ("through", 0.95), "along": ("along", 0.95)}  # ground that glows by itself where a measure is above, or for shares under a half below, what it is on this share of the whole box's ground
UNITS = {"gravity": "m/s^2", "heat": "K", "speed": "km/s", "rising": "km/s m/s^2 against gravity", "vertical": "km/s m/s^2 along gravity, up or down", "through": "km/s straight in or out", "along": "km/s along the ground"}
# Water: how far light gets through it before a third is left, in km, red dying out sooner, how much of what is stopped is thrown on rather than swallowed, and how much of the surface's own look shows
WATER = {"murky": (2.5, 0.2), "deep": (0.7, 0.4), "solid": (0.1, 0.75)}
STOPPED, THROWN = np.array([1.9, 1.05, 0.9]), [0.25, 0.74, 0.80]
FIRE = np.array([1.6, 0.62, 0.2]) / 0.8067  # their colour, on average 1
GLOW = [1.6, 0.62, 0.2]  # of bare, steep ground
CLAMP = 200  # the most one sample may bring, against how bright its surroundings are, or the brightness the picture is exposed for if that is more
WHITE = 20  # how bright turns fully white, where 0.8 is what the picture is exposed for
HOME, REGION = "cream", 72.0  # the colour of the spots around the city, and how far it is to the next colour, in km
WINDOW = np.array([1.9, 0.87, 0.23])  # the colour of the windows, on average 1: warmer than the cream of the spots
WINDOWS = 2.4  # how bright they are, where 0.8 is what the picture is exposed for
PANES = 300 * np.pi / b.MIDDAY  # how bright a lit window is at night, in cd/m^2, against white paper under the midday sun
EXPOSED = {"near": 2.7, "wide": 0.6, "close": 0.9}  # what each view of a rock is exposed for
NEAR, FAR = 3.0, 12.0  # Mpc/h across the ground in full detail, and the coarser land beyond it


def upward(corners: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """The direction each corner of a surface faces, averaged over the faces around it.

    Components
    ----------
    - how: How does coarse land look smooth?
    """
    side = np.cross(corners[faces[:, 1]] - corners[faces[:, 0]], corners[faces[:, 2]] - corners[faces[:, 0]])
    normals = np.stack([np.bincount(faces.ravel(), np.repeat(side[:, k], 3), len(corners)) for k in range(3)], axis=1)
    return normals / (np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12)


def mesh(name: str, corners: np.ndarray, faces: np.ndarray, bsdf: dict, glow: list[float] | None = None, smooth: bool = True, normals: np.ndarray | None = None) -> dict:
    """A mesh for a Mitsuba scene, that gives off light if `glow` is given.

    `normals` come from the whole surface where this is a piece of one, so that no seam shows.

    Components
    ----------
    - how: How is a surface handed to the renderer?
    """
    normals = upward(corners, faces) if normals is None else normals
    used, faces = np.unique(faces, return_inverse=True)
    corners, normals, faces = corners[used], normals[used], faces.reshape(-1, 3)
    path = Path(tempfile.gettempdir()) / f"render_{name}.ply"
    head = ["ply", "format binary_little_endian 1.0", f"element vertex {len(corners)}", *(f"property float {k}" for k in ("x", "y", "z", "nx", "ny", "nz")),
            f"element face {len(faces)}", "property list uchar int vertex_indices", "end_header"]
    rows = np.empty(len(faces), [("n", "u1"), ("v", "<i4", 3)])
    rows["n"], rows["v"] = 3, faces
    path.write_bytes("\n".join(head).encode() + b"\n" + np.hstack([corners, normals]).astype("<f4").tobytes() + rows.tobytes())
    made = {"type": "ply", "filename": str(path), "face_normals": not smooth, "bsdf": bsdf}
    return made | ({"emitter": {"type": "area", "radiance": {"type": "rgb", "value": glow}}} if glow else {})


def blended(name: str, corners: np.ndarray, faces: np.ndarray, share: np.ndarray, glow: np.ndarray, bsdf: dict) -> dict:
    """Ground that glows by `share` of `glow` at each corner, blended in between: right to look at, but Mitsuba samples it badly as a light.

    Components
    ----------
    - how: How does glowing ground look smooth in plain view?
    """
    made = mesh(name, corners, faces, bsdf)
    marked = mi.load_dict({"type": "ply", "filename": made["filename"]})
    marked.add_attribute("vertex_glow", mi.TensorXf((share[:, None] * np.asarray(glow))[np.unique(faces)].astype("f4")))
    marked.write_ply(made["filename"])
    return made | {"emitter": {"type": "area", "radiance": {"type": "mesh_attribute", "name": "vertex_glow"}}}


class Land(looks.Rock):
    """A rock as it looks from a distance: broad stains, and beds a few tens of metres thick that show faintly.

    Components
    ----------
    - how: How does the picked rock look from kilometres away?
    """

    def eval(self, si: mi.SurfaceInteraction3f, active: bool = True) -> mi.Color3f:
        """The colour at a place on the surface, with a km for a unit."""
        p = mi.Point3f(0.80 * si.p.x + 0.60 * si.p.y, -0.60 * si.p.x + 0.80 * si.p.y, si.p.z)
        p += 0.22 * mi.Vector3f(looks.cloudy(p * 1.9, 60), looks.cloudy(p * 1.9, 61), looks.cloudy(p * 1.9, 62)) + 0.05 * mi.Vector3f(looks.cloudy(p * 9, 63), looks.cloudy(p * 9, 64), 0)  # so that the noise's own grid does not show
        bed = p.z + 0.05 * looks.cloudy(p * 1.5, 50)
        beds = 0.6 * looks.cloudy(mi.Point3f(0, 0, bed * 22), 51) + 0.4 * looks.cloudy(mi.Point3f(0, 0, bed * 60), 52)
        across = mi.Point3f(0.77 * p.x + 0.64 * p.z, p.y, 0.77 * p.z - 0.64 * p.x)  # the same noise at a slant, to hide its grid
        return (0.5 * self.dry(p * 2.5) + 0.5 * self.dry(across * 1.7)) * (0.80 + 0.28 * beds + 0.12 * looks.cloudy(p * 45, 53))

    def to_string(self) -> str:
        """Its name."""
        return f"Land[{self.kind}]"


mi.register_texture("land", lambda props: Land(props))


def regions(places: np.ndarray, seed: int = 4) -> np.ndarray:
    """The colour of each spot: that of the region it is in, on average 1. The city is in the middle of a region of HOME's colour.

    Components
    ----------
    - how: How are the colours of the light spread over the land?
    """
    linear = lambda code: ((np.array(list(bytes.fromhex(code[1:]))) / 255 + 0.055) / 1.055) ** 2.4
    colours = {name: linear(code) / linear(code).mean() for name, code in looks.APOLLO.items()}
    rng, others = np.random.default_rng(seed), [name for name in colours if name != HOME]
    steps = [np.array(v) for v in np.ndindex(5, 5, 5)]
    middles = np.array([(v - 2) * REGION + (rng.uniform(-0.1, 0.1, 3) * REGION if (v != 2).any() else 0) for v in steps])
    names = [others[rng.integers(len(others))] if (v != 2).any() else HOME for v in steps]
    return np.array([colours[name] for name in names])[cKDTree(middles).query(places)[1]]


def named(light: str, water: str) -> str:
    """The name of a light and a water in the names of files.

    Components
    ----------
    - how: How are pictures of one light in different waters told apart?
    """
    return light if water in ("", "clear") else f"{light}-{water}"


def developed(out: str, name: str, windows: float = WINDOWS) -> None:
    """The picture of the spots' light and the windows' together, from what was kept of each.

    Components
    ----------
    - how: How are lit windows added to a picture?
    """
    rock, view, water = name.split("_")[0], name.split("_")[-1], name.split("_")[-2].partition("-")[2]
    spots, panes = np.load(f"{out}/{name}.npy"), np.load(f"{out}/{rock}_{named('windows', water)}_{view}.npy")
    midday = "+midday" in name
    shown = (np.pi * spots + panes * PANES if midday else spots * 0.8 / EXPOSED[view] + panes * windows).astype("f4")
    wide = shown.shape[0] / 60
    shown = 0.94 * shown + 0.06 * gaussian_filter(shown.clip(0, 30), (wide, wide, 0))  # the haze an eye sees around bright things
    shown = (1.2 * shown) ** 1.25 / ((1.2 * shown) ** 1.25 + 0.9) if midday else shown * (1 + shown / WHITE**2) / (1 + shown)
    mi.util.write_bitmap(f"{out}/{name}.png", mi.TensorXf(shown), write_async=False)
    Image.open(f"{out}/{name}.png").convert("RGB").save(f"{out}/{name}.jpg", quality=88, optimize=True)


def shot(scene: mi.Scene, plainly: mi.Scene, sensor: mi.Sensor, most: np.ndarray, count: int, seed: int, air: tuple | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """One picture out of `count` samples a pixel: the lights themselves, the light that lands on things, and how bright the latter would be without a limit.

    No sample may bring more landed light than `most` for its pixel, as a single very bright one would leave a speck no denoiser takes for noise.
    Lights in plain view are left alone, as they come out clean anyway, and are taken from `plainly`: the same scene, but with lights made to be looked at.
    No pixel shares samples with its neighbours, as the denoiser needs.
    `air` is the haze, if any: how far one can see, its light, and how far off the sky is taken to be. Each sample fades by how far off the first thing it meets is.

    Components
    ----------
    - how: How are bright specks kept out of the pictures?
    """
    across, down = SIZE
    sampler = mi.load_dict({"type": "independent"})
    sampler.seed(seed, across * down * count)
    pixel = dr.arange(mi.UInt32, across * down * count) // count
    place = (mi.Point2f(pixel % across, pixel // across) + sampler.next_2d()) / mi.Point2f(across, down)
    ray, _ = sensor.sample_ray(0, sampler.next_1d(), place, sampler.next_2d())
    same, again = sampler.clone(), sampler.clone()  # so that all paths start out alike, through the water too
    clean = lambda light: dr.select(dr.isfinite(light), light, 0)
    whole = clean(mi.load_dict({"type": "volpath", "max_depth": 8}).sample(scene, sampler, ray)[0])  # volpath, as it looks for lights through the water too
    look = mi.load_dict({"type": "volpath", "max_depth": 1})
    landed = dr.maximum(whole - clean(look.sample(scene, same, ray)[0]), 0)
    plain = clean(look.sample(plainly, again, ray)[0])
    if air:
        visibility, veil, sky = air
        shows = haze.clearness(dr.minimum(scene.ray_intersect_preliminary(ray).t, sky), visibility, dr.exp)
        landed, plain = landed * shows, plain * shows + mi.Color3f(*map(float, veil)) * (1 - shows)
    clamped = landed * dr.minimum(1, dr.gather(mi.Float, mi.Float(most.ravel().astype("f4")), pixel) / dr.maximum(dr.max(landed), 1e-9))  # by the brightest colour, so the hue stays
    sums = [dr.zeros(mi.Float, across * down) for _ in range(7)]
    for total, value in zip(sums, (*plain, *clamped, dr.mean(landed))):
        dr.scatter_add(total, value, pixel)
    dr.eval(sums)
    layers = [np.array(total).reshape(down, across) / count for total in sums]
    return np.stack(layers[:3], axis=-1), np.stack(layers[3:6], axis=-1), layers[6]


def mean_light(scene: mi.Scene, eyes: np.ndarray, count: int = 2**18, seed: int = 0) -> tuple[np.ndarray, float]:
    """The light that comes in at the `eyes`, averaged over all directions, and the share of directions with nothing there.

    Components
    ----------
    - how: How are the colour and brightness of the haze found?
    """
    sampler = mi.load_dict({"type": "independent"})
    sampler.seed(seed, count)
    at = mi.Float(eyes[np.arange(count) % len(eyes)].T.astype("f4").ravel())
    ray = mi.Ray3f(mi.Point3f(*(dr.gather(mi.Float, at, dr.arange(mi.UInt32, count) + k * count) for k in range(3))), mi.warp.square_to_uniform_sphere(sampler.next_2d()))
    light = mi.load_dict({"type": "volpath", "max_depth": 8}).sample(scene, sampler, ray)[0]
    light = dr.select(dr.isfinite(light), light, 0)
    return np.array(dr.mean(light, axis=1)).ravel(), 1 - float(np.array(scene.ray_test(ray)).mean())


def finer(corners: np.ndarray, faces: np.ndarray, chosen: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The mesh with each of the `chosen` faces cut into four.

    Components
    ----------
    - how: How do the edges of a glowing spot stay smooth on coarse land?
    """
    cut = faces[chosen]
    ends = np.sort(np.concatenate([cut[:, [0, 1]], cut[:, [1, 2]], cut[:, [2, 0]]]), axis=1)
    pairs, which = np.unique(ends, axis=0, return_inverse=True)
    ab, bc, ca = (which.reshape(-1) + len(corners)).reshape(3, -1)
    a, b_, c = cut.T
    four = np.concatenate([np.stack(t, axis=1) for t in ((a, ab, ca), (ab, b_, bc), (ca, bc, c), (ab, bc, ca))])
    return np.vstack([corners, corners[pairs].mean(axis=1)]), np.vstack([faces[~chosen], four])


def glowing(name: str, corners: np.ndarray, faces: np.ndarray, share: np.ndarray, glow: np.ndarray, bsdf: dict, least: float = 2**-6, cuts: int = 6) -> tuple[dict, dict]:
    """Meshes of ground that glows by `share` of `glow` at each corner, with the light each gives off and how far from the city it is.

    `glow` is one colour, or one for each corner. Each mesh is a step of one brightness and colour: Mitsuba samples a light that varies
    over a mesh as if all of it were as bright as its first face. Steps are
    split by distance from the city too, so that near ones can be looked for more often.
    All that glows by less than `least` is one step, and there are `cuts` steps to each doubling.

    Components
    ----------
    - how: How does a patch of land shine with soft edges?
    """
    size = np.linalg.norm(np.cross(corners[faces[:, 1]] - corners[faces[:, 0]], corners[faces[:, 2]] - corners[faces[:, 0]]), axis=1) / 2
    bright = share[faces].mean(axis=1)
    normals = upward(corners, faces)
    distance = np.linalg.norm(corners[faces].mean(axis=1), axis=1)
    shell = np.floor(1.5 * np.log2(np.maximum(distance, 1))).astype(int)
    glow = np.atleast_2d(np.asarray(glow, "f8"))
    _, first, which = np.unique((glow @ [1, np.sqrt(2), np.sqrt(3)]).round(9), return_index=True, return_inverse=True)
    kinds, which = glow[first], np.broadcast_to(which.reshape(-1), len(corners))[faces[:, 0]]
    steps = np.where(bright > 0, ((np.floor(cuts * np.log2(np.maximum(bright, least))).astype(int) + 200) * 20 + shell) * len(kinds) + which, -1)
    made, gives = {}, {}
    order = np.argsort(steps, kind="stable")
    for these in np.split(order, np.flatnonzero(np.diff(steps[order])) + 1):
        step = steps[these[0]]
        if step < 0:
            made[f"{name}_dark"] = mesh(f"{name}_dark", corners, faces[these], bsdf, normals=normals)
            continue
        whole = float(size[these].sum())
        level = float((size * bright)[these].sum() / whole) * kinds[which[these[0]]]
        key = f"{name}_{step}"
        made[key] = mesh(key, corners, faces[these], bsdf, level.tolist(), normals=normals)
        gives[key] = (np.pi * float(level.mean() * whole), float(distance[these].mean()))
    return made, gives


def surface(volume: np.ndarray, level: float, across: float) -> tuple[np.ndarray, np.ndarray]:
    """The corners (km from the middle) and faces of the surface at `level` in a cube `across` Mpc/h wide.

    Components
    ----------
    - how: How is land cut out of the density?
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


def void_power(sky: np.ndarray, side: float) -> float:
    """The light a sky sends into a cube `side` wide: its brightness from each direction times how large the cube looks from there.

    Components
    ----------
    - how: How much light do the voids give a region?
    """
    rows, columns = sky.shape[:2]
    up, round_ = np.meshgrid((np.arange(rows) + 0.5) / rows * np.pi, (np.arange(columns) + 0.5) / columns * 2 * np.pi, indexing="ij")
    looks = np.abs(np.sin(up) * np.sin(round_)) + np.abs(np.cos(up)) + np.abs(np.sin(up) * np.cos(round_))
    return float((sky.mean(axis=-1) * looks * np.sin(up)).sum() * np.pi / rows * 2 * np.pi / columns * side**2)


def scattered(ground: tuple[np.ndarray, np.ndarray], upto: np.ndarray, cell: float, count: int, seed: int) -> tuple[np.ndarray, float]:
    """`count` places at random on the `ground` of the whole box, every piece of it equally likely, and the area of that ground.

    `upto` is the area of all its faces up to and including each, in cells.

    Components
    ----------
    - how: How are the places of glowing spots chosen?
    """
    corners, faces = ground
    rng = np.random.default_rng(seed)
    which = (upto / upto[-1]).searchsorted(rng.random(count), side="right")
    u, v = rng.random((2, count, 1))
    u, v = np.where(u + v > 1, 1 - u, u), np.where(u + v > 1, 1 - v, v)
    a, c, d = (corners[faces[which, k]] for k in range(3))
    return (a + u * (c - a) + v * (d - a) + 0.5) * cell, float(upto[-1] * cell**2)


def aglow(corners: np.ndarray, centres: np.ndarray, reach: float, box: float | None = None) -> np.ndarray:
    """How brightly each corner glows, against the middle of a lone spot. Spots fade softly to nothing at `reach`, and add up where they meet. With `box`, all of it repeats after that length.

    Components
    ----------
    - how: How bright is a spot from the middle to the edge?
    """
    pairs = cKDTree(corners, boxsize=box).sparse_distance_matrix(cKDTree(centres, boxsize=box), reach, output_type="ndarray")
    return np.bincount(pairs["i"], (1 - (pairs["v"] / reach) ** 2) ** 2, len(corners))


def past(measure: np.ndarray, corners: np.ndarray, threshold: float, above: bool) -> np.ndarray:
    """How brightly each corner glows (in cells of `measure`): by how many times the measure there is past the threshold, on a log scale, and not at all short of it. The threshold is above nothing.

    Components
    ----------
    - how: How do gravity, heat or speed decide which ground glows?
    """
    here = map_coordinates(measure, corners.T, order=1, mode="grid-wrap")
    return np.maximum(np.log(np.maximum(here / threshold, 1e-30)) * (1 if above else -1), 0)


def averaged(directory: str, kind: str, box: float, grid: int) -> np.ndarray:
    """The heat of the gas in K, or the speed of the dark matter in km/s, or its velocity (three components), in each cell of the box.

    Each particle is blurred over the distance to its neighbours, as for the density. Heat is an average by mass. Speed is that of all matter
    in a cell together, against the box: particles that fly past each other cancel out.

    Components
    ----------
    - how: How hot, or how fast, is the matter in every part of the box?
    """
    group, wanted = ("PartType0", "Temperature") if kind == "heat" else ("PartType1", "Velocity")
    places, values, weights = [], [], []
    for file in sorted(Path(directory).rglob("*.hdf5")):
        with h5py.File(file) as f:
            part = f[group]
            places.append(part["Coordinates"][:].astype("f8") % box)
            values.append(part[wanted][:].reshape(len(places[-1]), -1) * float(f["Header"].attrs["ExpansionFactor"]) ** float(part[wanted].attrs["aexp-scale-exponent"]))
            weights.append(part["Mass"][:] if "Mass" in part else np.ones(len(places[-1])))
    places, values, weights = map(np.concatenate, (places, values, weights))
    reach = cKDTree(places, boxsize=box).query(places, k=[b.NEIGHBOURS], workers=-1)[0][:, 0]
    level = np.clip(np.round(2 * np.log2(reach / box * grid)), -2, 12).astype(int)
    flat = np.ravel_multi_index((places / box * grid).astype(int).T % grid, (grid,) * 3)
    sums = np.zeros((values.shape[1] + 1, *(grid,) * 3), "f4")
    for step in np.unique(level):
        these = level == step
        for total, much in zip(sums, (*(values * weights[:, None]).T, weights)):
            total += gaussian_filter(np.bincount(flat[these], much[these], grid**3).reshape((grid,) * 3).astype("f4"), 0.5 * 2 ** (step / 2), mode="wrap")
    held = sums[-1] > 1e-4 * sums[-1].mean()
    found = sums[:-1] / np.maximum(sums[-1], 1e-30)
    found = found if kind == "velocity" else np.linalg.norm(found, axis=0)
    return found if held.all() else found[(..., *distance_transform_edt(~held, return_distances=False, return_indices=True))]  # a cell with next to nothing in it is like the nearest one that has some


def still(drops: np.ndarray, field: np.ndarray, box: float, spot: np.ndarray, way: np.ndarray, level: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The surface of the seas in the region without the ripples the drops leave: where gravity's potential is that of the sea.
    Also by how much each cell of the whole box is under the level of the sea there, for the seas further off.

    The sea at the city stands at `level`, and each other at the highest water it holds. Under the ground the surface goes on for a bit, so
    that it meets the shore cleanly, and it is closed at the region's edge, as light must come out of water it went into.

    Components
    ----------
    - how: How does the sea get a smooth surface?
    """
    import ocean

    high, wet = ocean.heights(field, box), ocean.fullness(drops, b.DROP, field, box) > 0.5
    names, count = repeats.named_apart(wet & (field < b.SURFACE))
    sizes, middle = np.bincount(names.ravel(), minlength=count + 1), ((spot / box * len(field)).astype(int))
    names[sizes[names] < 200] = 0  # no sea, but a pond of a few cells
    levels = np.zeros(count + 1, "f4")
    for n in np.unique(names[names > 0]):
        levels[n] = np.percentile(high[names == n], 97)
    beside = names[np.ix_(*[np.arange(m - 12, m + 13) % len(field) for m in middle])]
    levels[np.bincount(beside[beside > 0]).argmax()] = level
    more, inner = 12, (slice(12, -12),) * 3  # cells: the box goes on past its faces
    round_ = np.pad(names, more, mode="wrap")
    far, (i, j, k) = distance_transform_edt(round_ == 0, return_indices=True)
    below = levels[round_[i, j, k]][inner] - high
    under = np.where(far[inner] < 2.5, below, -np.abs(high - level).mean()).astype("f4")
    grid = 300
    places = (np.moveaxis(np.indices((grid,) * 3, dtype="f4"), 0, -1) + 0.5) / grid * FAR - FAR / 2
    here = map_coordinates(under, ((spot + places.reshape(-1, 3) @ way) / box * len(field) - 0.5).T, order=1, mode="grid-wrap").reshape((grid,) * 3)
    here = np.pad(here[1:-1, 1:-1, 1:-1], 1, constant_values=-1e-6 * np.abs(here).max())
    corners, faces = surface(here, 0, FAR)
    a, c, d = (corners[faces[:, n]] for n in range(3))
    return corners, faces if (a * np.cross(c, d)).sum() > 0 else faces[:, ::-1], np.where(far[inner] < 2.5, below, -np.abs(below)).astype("f4")


def main(directory: str, kept: str, out: str, city: str = "0", samples: str = "128", lights: str = "voids,few,middle,many", rock: str = "", width: str = "960", waters: str = "clear", only: str = "near,wide,close", angle: str = "6", amount: str = "", visibility: str = "150", tint: str = "dark") -> None:
    """Render one city in each light, from near it and from further off.

    Components
    ----------
    - how: How are the ways of lighting compared?
    """
    global SIZE
    midday = amount == "midday"
    if midday and not rock:
        raise SystemExit("midday needs a rock")
    clear_to = np.inf if visibility == "off" else float(visibility)  # km
    SIZE = (int(width), int(width) * 9 // 16)
    points, box, _ = b.load(Path(directory))
    saved = np.load(kept)
    spot, way, small = saved["towns"][int(city)], saved["ways"][int(city)], saved["small"]
    reach = cKDTree(points, boxsize=box).query(points, k=[b.NEIGHBOURS], workers=-1)[0][:, 0]
    fine = b.density(points, box, b.PULL_GRID)
    pull = b.gravity(fine, box)
    log = lambda v: np.log(np.maximum(v, 1e-3) / b.SURFACE)
    b.ZOOM_GRID = 192  # finer than the page
    near = log(b.zoomed(points, reach, box, spot, NEAR, way))
    b.ZOOM_GRID = 256
    wide = log(b.zoomed(points, reach, box, spot, FAR, way))
    land, faces = surface(near, 0, NEAR)
    away, distant = surface(wide, 0, FAR)
    distant = distant[(np.abs(away[distant].mean(axis=1)) > 0.47 * NEAR * KM).any(axis=1)]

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
    apart = cKDTree(small, boxsize=box).query(saved["drops"], distance_upper_bound=1.001 * b.DROP, workers=-1)[0] > b.DROP  # where the fine drops do not reach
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
    target = [*(aim * 0.6), ground(0, 0) + 0.28]
    earth = {"type": "twosided", "b": {"type": "diffuse", "reflectance": {"type": "rgb", "value": [0.30, 0.25, 0.19]}}}
    stone = {"type": "twosided", "b": {"type": "diffuse", "reflectance": {"type": "rgb", "value": [0.55, 0.55, 0.57]}}}
    if rock:
        earth = {"type": "twosided", "b": {"type": "diffuse", "reflectance": {"type": "land", "kind": rock}}}
        stone = {"type": "twosided", "b": {"type": "diffuse", "reflectance": {"type": "rgb", "value": [0.64, 0.58, 0.48]}}}  # cut blocks, still clean
        if not all((Path(out) / f"{rock}_{named('windows', water)}_{view}.npy").exists() for water in waters.split(",") for view in only.split(",")):
            lights = "windows," + lights
    wet = {"type": "mask", "opacity": 0.35, "b": {"type": "twosided", "b": {"type": "roughplastic", "alpha": 0.08, "diffuse_reflectance": {"type": "rgb", "value": [0.01, 0.07, 0.11]}}}}  # lets most light through
    bitmap = void_sky(fine, box, spot, way).astype("f4")
    power = void_power(bitmap, FAR * KM)
    print(f"light into the region from the voids: {power:.0f}, from {bitmap.mean():.3f} on average")
    bodies = {"near": (land, faces), "far": (away, distant)}
    dark = mi.load_dict({"type": "scene", **{k: mesh(f"dark_{k}", *v, earth) for k, v in bodies.items()}, "walls": mesh("walls", walls, sides, stone, smooth=False)})

    def open_way(eye: np.ndarray, to: np.ndarray, slack: float) -> np.ndarray:
        """Whether nothing but water lies between `eye` and each of the places `to`."""
        away_ = to - eye
        far = np.linalg.norm(away_, axis=1)
        hit = dark.ray_intersect(mi.Ray3f(mi.Point3f(*(np.full(len(to), e, "f4") for e in eye)), mi.Vector3f(*(away_ / far[:, None]).T.astype("f4"))))
        return np.array(hit.t) > far - slack

    def in_frame(eye: np.ndarray, target: np.ndarray, fov: float, to: np.ndarray) -> np.ndarray:
        """Which of the places `to` lie inside the picture."""
        ahead = (target - eye) / np.linalg.norm(target - eye)
        right = np.cross(ahead, [0, 0, 1]) / np.linalg.norm(np.cross(ahead, [0, 0, 1]))
        x, y, z = (to - eye) @ right, (to - eye) @ np.cross(right, ahead), (to - eye) @ ahead
        wide_ = np.tan(np.radians(fov / 2))
        return (z > 0) & (np.abs(x) < z * wide_) & (np.abs(y) < z * wide_ * SIZE[1] / SIZE[0])

    half, start = (0.5 - 0.5 / len(wide)) * FAR * KM, np.round(spot / box * len(fine) - len(fine) / 2).astype(int)  # where the coarser land ends, and the first cell of the box around the city
    turned = lambda cells_: ((cells_ + 0.5 + start) / len(fine) * box - spot) @ way.T * KM
    celled = lambda corners: (corners / KM @ way + spot) / box * len(fine) - 0.5 - start
    boxed = lambda corners: (corners / KM @ way + spot) % box % box  # back to the box's own places

    def beyond(pieces: list[tuple], rim: np.ndarray, half: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """All copies of the box, given each detail's corners and faces: the corners, the faces, and which of the details' corners, one detail after another, each corner is."""
        starts = np.cumsum([0] + [len(corners) for corners, *_ in pieces])
        places, sides_, same, so_far, sewn = [], [], [], 0, {}
        in_cells, details = [celled(corners) for corners, *_ in pieces], {tuple(step): detail for step, detail in copied}
        for step, detail in copied:
            beside = {(axis, side * len(fine)): details.get(tuple(step + (2 * side - 1) * np.eye(3, dtype=int)[axis]), 0) for axis in range(3) for side in (0, 1)}
            beside = tuple((where, other) for where, other in beside.items() if other > detail)
            if (detail, beside) not in sewn:
                edges = {(axis, at): in_cells[other][np.abs(in_cells[other][:, axis] - at) < 1e-3] for (axis, at), other in beside}
                corners, these = repeats.sewn(in_cells[detail], pieces[detail][1], edges)
                sewn[detail, beside] = turned(corners), these
            corners, these = sewn[detail, beside]
            corners = corners + (step * box) @ way.T * KM
            if not step.any():
                corners, these = repeats.opened(corners, these, half, rim)
            mine = np.arange(starts[detail], starts[detail + 1], dtype="i4")
            if np.isfinite(clear_to):
                used, these = haze.within(corners, these, eyes, clear_to)
                corners, mine = corners[used], mine[used]
            places.append(corners.astype("f4"))
            sides_.append((these + so_far).astype("i4"))
            same.append(mine)
            so_far += len(corners)
        return np.concatenate(places), np.concatenate(sides_), np.concatenate(same)

    def lit_beyond(shine, cut) -> tuple[tuple, list[np.ndarray], np.ndarray]:
        """The copies' ground, how brightly each corner glows for each kind of light, and where the corner is in the box around the city. `cut` makes a detail's faces finer where need be.

        Coarser land glows as much on average as the land in full detail.
        """
        pieces = [cut(n, corners, sides_) for n, (corners, sides_, _) in enumerate(levels)]
        found, means = [shine(corners) for corners, _ in pieces], []
        for (corners, sides_), each_ in zip(pieces, found):
            size = np.linalg.norm(np.cross(corners[sides_[:, 1]] - corners[sides_[:, 0]], corners[sides_[:, 2]] - corners[sides_[:, 0]]), axis=1)
            means.append([(size * v[sides_].mean(axis=1)).sum() / size.sum() for v in each_])
        places, sides_, same = beyond(pieces, away[np.abs(away).max(axis=1) > half - 1e-3], half)
        glow_ = [np.concatenate([v[kind] * (means[0][kind] / m[kind] if m[kind] > 0 else 0) for v, m in zip(found, means)])[same].astype("f4") for kind in range(len(means[0]))]
        return (places, sides_), glow_, np.concatenate([corners for corners, _ in pieces])[same]

    further = {}  # how the copies' ground glows, for each light; made when it is drawn, as it takes much memory
    homes = {}  # where the corners of the copies are in the box around the city, for each light
    solid_faces = np.vstack([faces, distant + len(land)])
    every = np.vstack([land, away])
    used = np.unique(solid_faces)
    solid, facing = every[used], upward(every, solid_faces)[used]
    nearby = cKDTree(solid)
    all_ground = marching_cubes(np.log(np.pad(fine, (0, 1), mode="wrap") / b.SURFACE), 0)[:2]
    a, c, d = (all_ground[0][all_ground[1][:, k]] for k in range(3))
    upto = np.cumsum(np.linalg.norm(np.cross(c - a, d - a), axis=1) / 2, dtype="f8")
    faces_at = all_ground[0][all_ground[1]].mean(axis=1).T
    rooftops = walls[walls[:, 2] > np.median(walls[:, 2])]
    rooftops = rooftops[:: max(1, len(rooftops) // 60)]

    def draw(name: str, seed: int, parts: int = 1) -> tuple[np.ndarray, np.ndarray, str, np.ndarray]:
        """The spots of one draw (one in `parts` of them) that fall in the region, which way the ground faces there, a line about them, and where all the spots are in the box."""
        count = SPOTS[name][0]
        places, whole = scattered(all_ground, upto, box / len(fine), count, seed)
        places = places[::parts]
        here = ((places - spot + box / 2) % box - box / 2) @ way.T * KM
        here = here[(np.abs(here) < FAR * KM / 2).all(axis=1)]
        off, nearest = nearby.query(here)  # onto the ground as drawn, which differs a little from the whole box's
        return solid[nearest], facing[nearest], (f"{name}: seed {seed}, {len(places)} on {whole:.0f} (Mpc/h)^2 of ground, {len(here)} in the region, {(np.linalg.norm(here, axis=1) < 5).sum()} within 5 km; "
                                                 f"moved {np.median(off) if len(off) else 0:.2f} km onto the ground, at most {off.max(initial=0):.2f}"), places

    def reaches(places: np.ndarray, normals: np.ndarray, parts: int = 1) -> np.ndarray:
        """About how bright each spot makes the towers, in the units of the pictures, if they give off one in `parts` of the light."""
        gives = np.zeros(len(places))
        for n, (place, normal) in enumerate(zip(places, normals)):
            apart_ = rooftops - place
            far = np.linalg.norm(apart_, axis=1)
            leaves = np.abs(apart_ @ normal) / far * open_way(place + 0.05 * normal, rooftops, 0.02) * (apart_ @ normal > 0)
            gives[n] = (0.55 / np.pi * 0.5 * power / parts / len(places) / np.pi * leaves / far**2).mean()  # half, for how walls turn from it
        return gives

    centres = {name: draw(name, seed) for seed, name in enumerate(SPOTS)}
    # further off: of many places with a clear view of the city, the one that sees the most of the few spots
    rng, middle = np.random.default_rng(0), np.array([0, 0, ground(0, 0) + 0.3])
    views, best = {"near": (np.array(eye), np.array(target), 48)}, (-1, None)
    for _ in range(3000):
        turn, rise, far = rng.uniform(0, 2 * np.pi), rng.uniform(0.1, 1.0), rng.uniform(9, 22)
        e = far * np.array([np.cos(turn) * np.cos(rise), np.sin(turn) * np.cos(rise), np.sin(rise)])
        around = e + rng.normal(0, 1.0, (30, 3))
        if (map_coordinates(wide, ((around / KM / FAR + 0.5) * len(wide) - 0.5).T, order=1) > -0.3).any() or not open_way(e, middle[None], 0.6)[0]:
            continue
        spots = centres["few"][0][in_frame(e, middle, 65, centres["few"][0])]
        seen = open_way(e, spots, 0.5).sum() if len(spots) else 0
        if seen > best[0]:
            best = (seen, e)
    if best[1] is not None:
        views["wide"] = (best[1], middle, 65)

    # of the few, take the first draw with a spot that lights the city brightly and stands in the near picture or just beside it
    for seed in range(1, 1000):
        places, normals, line, all_places = draw("few", seed)
        gives = reaches(places, normals)
        if (in_frame(*views["near"][:2], 80, places) & (gives > 0.3)).any():
            best_one = gives.argmax()
            print(f"few: picked, not fair: the first of {seed} draws with a spot near the picture that lights the towers; it is {np.linalg.norm(places[best_one]):.1f} km off, for a brightness of about {gives[best_one]:.2f}")
            centres["few"] = (places, normals, line, all_places)
            break
    if rock:  # from the edge of the city, at its windows
        turn = np.radians(35)
        close = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]]) @ -aim * 0.95
        views["close"] = (np.array([*close, max(ground(*close), ground(0, 0)) + 0.13]), np.array([0, 0, ground(0, 0) + 0.17]), 50)
    if "drowned" in saved:  # by the ocean: of many places with a clear view of the city, the one that sees the most of the sea
        free = nearby.query(sea[0])[0] > 0.15
        waves, tilt = (v[free][:: max(1, free.sum() // 1500)] for v in (sea[0], upward(*sea)))
        for view, (least, most, low, high_, to_, seen_city) in {"near": (1.9, 2.8, 0.15, 0.6, 0.2, 0.3), "wide": (6, 12, 0.15, 1.0, 0.2, 0.6), "close": (0.95, 1.2, 0.1, 0.4, 0.2, 0.15)}.items():
            best, at_ = 0, np.array([0, 0, ground(0, 0) + to_])
            for _ in range(1500):
                turn, rise, far = rng.uniform(0, 2 * np.pi), rng.uniform(low, high_), rng.uniform(least, most)
                e = far * np.array([np.cos(turn) * np.cos(rise), np.sin(turn) * np.cos(rise), np.sin(rise)]) + [0, 0, ground(0, 0)]
                if nearby.query(e)[0] < 0.1 * min(far, 3) or map_coordinates(water, (e / KM / wet_part + 0.5)[:, None] * grid - 0.5, order=1)[0] > 0.1 or open_way(e, rooftops, 0.02).mean() < seen_city:
                    continue
                framed = in_frame(e, at_, views[view][2], waves)
                framed[framed] = open_way(e, waves[framed], 0.05) if framed.any() else False
                ways_ = waves[framed] - e
                share_ = float((np.abs((ways_ * tilt[framed]).sum(axis=1)) / np.linalg.norm(ways_, axis=1) ** 3).sum()) if framed.any() else 0.0
                if share_ > best:
                    best, views[view] = share_, (e, at_, views[view][2])
            print(f"{view} view: from {views[view][0].round(2)}, sea seen {best:.2f}")
    patterns = {name: {name: found} for name, found in centres.items()}
    for name, kinds in MIXES.items():
        if name not in lights.split(","):
            continue
        patterns[name] = {kind: draw(kind, list(SPOTS).index(kind), len(kinds)) for kind in kinds}
        # of the few, take the first draw with a spot in plain view in the near picture that lights the city, but doesn't drown it
        for seed in range(1, 10000):
            places, normals, line, all_places = draw("few", seed, len(kinds))
            shown = in_frame(*views["near"], places)
            if not shown.any():
                continue
            gives = reaches(places, normals, len(kinds))
            good = shown & (gives > 0.3) & (gives < 2) & open_way(views["near"][0], places + 0.05 * normals, 0.02)
            if good.any() and gives.max() < 2:
                best_one = np.where(good, gives, 0).argmax()
                print(f"{name}: picked, not fair: the first of {seed} draws with a bright spot in plain view that lights the towers; it is {np.linalg.norm(places[best_one]):.1f} km off, for a brightness of about {gives[best_one]:.2f}")
                patterns[name]["few"] = (places, normals, line, all_places)
                break
    shares, grounds, usual = {}, {}, {}  # usual: how much light each needs for the ground of the whole box to be as bright as at midday
    measures = {}
    for name in [name for name in lights.split(",") if name in FIELDS]:
        kind, part = FIELDS[name]
        if kind not in measures:
            if kind in ("rising", "vertical", "through", "along"):
                flow = averaged(directory, "velocity", box, len(fine))
                against = b.rising(flow, pull)
                measures |= {"rising": against, "vertical": np.abs(against), "through": np.abs(b.through(flow, fine)), "along": b.along(flow, fine)}
            else:
                measures[kind] = np.linalg.norm(pull, axis=0) if kind == "gravity" else averaged(directory, kind, box, len(fine))
        measure, land_ = measures[kind], np.diff(upto, prepend=0) / upto[-1]
        of_faces, own = map_coordinates(measure, faces_at, order=1, mode="grid-wrap"), map_coordinates(measure, (spot / box * len(fine) - 0.5)[:, None], order=1, mode="grid-wrap")[0]
        ranked = np.argsort(of_faces)
        threshold = of_faces[ranked[np.cumsum(land_[ranked]).searchsorted(part)]]
        if kind == "rising":
            threshold = max(threshold, b.least_rise(of_faces))
        limited = b.sliding(flow, fine, float(angle)) / threshold if kind == "along" else None
        patterns[name] = {name: (np.zeros((0, 3)), None, f"glows below {angle} degrees to the ground, as much as matter is fast along it; at the city it is {own:.3g} {UNITS[kind]}" if kind == "along" else f"glows past {threshold:.3g} {UNITS[kind]}; at the city it is {own:.3g}, more than on {100 * land_[of_faces < own].sum():.0f}% of the ground", None)}
        cells_of = lambda corners: (spot + corners / KM @ way) / box * len(fine) - 0.5
        glow_at = (lambda corners, limited=limited: map_coordinates(limited, cells_of(corners).T, order=1, mode="grid-wrap")) if kind == "along" else lambda corners, measure=measure, threshold=threshold, part=part: past(measure, cells_of(corners), threshold, part > 0.5)
        usual[name] = np.array([b.as_midday(np.maximum(map_coordinates(limited, faces_at, order=1, mode="grid-wrap"), 0) if kind == "along" else past(measure, faces_at.T, threshold, part > 0.5), land_)])
        grounds[name], shares[name] = dict(bodies), {}
        for k, (corners, sides_) in bodies.items():
            for _ in range(2 if k == "near" else 3):  # finer land where the glow begins, for a smooth edge
                lit_ = glow_at(corners)[sides_] > 0
                corners, sides_ = finer(corners, sides_, lit_.any(axis=1) & ~lit_.all(axis=1))
            grounds[name][k], shares[name][k] = (corners, sides_), [glow_at(corners)]
        def cut(n: int, corners: np.ndarray, sides_: np.ndarray, glow_at=glow_at) -> tuple[np.ndarray, np.ndarray]:
            """Finer where the glow begins, in the box around the city."""
            lit_ = glow_at(corners)[sides_] > 0
            return (corners, sides_) if n else finer(corners, sides_, lit_.any(axis=1) & ~lit_.all(axis=1))

        further[name] = (lambda corners, glow_at=glow_at: [glow_at(corners)], cut)
        close_by = np.linalg.norm(land[faces].mean(axis=1), axis=1)
        lit_near = (glow_at(land)[faces] > 0).any(axis=1)
        print(f"{name}: of the ground within 5 km {100 * lit_near[close_by < 5].mean():.0f}% glows, the nearest {close_by[lit_near].min(initial=np.inf):.1f} km off")
    for name, kinds in patterns.items():
        for _, _, line, _ in kinds.values():
            print(line if name in kinds else f"{name}, {line}")
        if name not in lights.split(",") or name in FIELDS:
            continue
        spots = [(places, SPOTS[kind][1] * KM) for kind, (places, *_) in kinds.items()]
        everywhere = [(all_places, SPOTS[kind][1]) for kind, (*_, all_places) in kinds.items()]

        def just_past(all_places: np.ndarray, reach_: float) -> np.ndarray:
            """The spots just outside the region, whose edges reach into it."""
            here = ((all_places - spot + box / 2) % box - box / 2) @ way.T * KM
            off = np.abs(here).max(axis=1) - FAR * KM / 2
            return here[(off >= 0) & (off < reach_)]

        grounds[name], shares[name] = {}, {}
        for k, (corners, sides_) in bodies.items():
            edge = (NEAR / 192 if k == "near" else FAR / 256) * KM
            while edge > 0.06 or any(edge > reach_ / 10 for _, reach_ in spots):
                chosen = np.zeros(len(sides_), bool)
                for places, reach_ in spots:
                    lit_ = (aglow(corners, places, 1.15 * reach_)[sides_] > 0).any(axis=1)
                    if edge <= reach_ / 10:  # finer still only close by
                        lit_ &= (np.linalg.norm(corners[sides_[:, 0]], axis=1) < 16) & (edge > 0.06)
                    chosen |= lit_
                corners, sides_ = finer(corners, sides_, chosen)
                edge /= 2
            grounds[name][k], shares[name][k] = (corners, sides_), [aglow(corners, np.vstack([places, just_past(all_places, reach_)]) if k == "far" else places, reach_) for (places, reach_), (all_places, _) in zip(spots, everywhere)]
        def shine(corners: np.ndarray, everywhere=everywhere) -> list[np.ndarray]:
            """The glow of the spots of the whole box, which repeat with it."""
            return [aglow(boxed(corners), all_places % box % box, reach_, box) for all_places, reach_ in everywhere]

        def cut(n: int, corners: np.ndarray, sides_: np.ndarray, everywhere=everywhere) -> tuple[np.ndarray, np.ndarray]:
            """Finer at spots that would fall between the corners, twice at most, and less so in the copies further off."""
            edge = box / len(fine) * repeats.STEPS[n]
            for _ in range(2):
                chosen = np.zeros(len(sides_), bool)
                for all_places, reach_ in everywhere:
                    if edge > (1.5 * reach_ if n else reach_ / 3):
                        chosen |= (aglow(boxed(corners), all_places % box % box, reach_ + edge, box)[sides_] > 0).any(axis=1)
                corners, sides_ = finer(corners, sides_, chosen) if chosen.any() else (corners, sides_)
                edge /= 2
            return corners, sides_

        further[name] = (shine, cut)
    if lights == "none":
        return
    views = {view: found for view, found in views.items() if view in only.split(",")}
    eyes = np.array([at_ for at_, *_ in views.values()])
    copied = repeats.spread(2) if np.isinf(clear_to) else repeats.seen(celled(eyes) / len(fine), clear_to / KM / box)
    levels = []  # the ground of a whole box in each detail
    for step in repeats.STEPS[: 1 + max((detail for _, detail in copied), default=0)]:
        corners, sides_ = repeats.outline(repeats.thinned(np.roll(fine, -start, (0, 1, 2)), step), np.log(b.SURFACE), step)
        levels.append((turned(corners), *split(turned(corners), sides_)[:2]))
    ground_beyond = None
    if "ground" in lights.split(","):
        pieces = [(corners, sides_) for corners, sides_, _ in levels]
        *ground_beyond, same = beyond(pieces, away[np.abs(away).max(axis=1) > half - 1e-3], half)
        steep_beyond = np.concatenate([v for *_, v in levels])[same]

    calm = None
    if waters != "clear":
        *calm, below = still(saved["drops"], fine, box, spot, way, float(saved["level"]))
        ended = tuple(calm)  # for lights that go without the copies
        # the sea goes on where it was closed
        edge = (0.5 - 1.5 / 300) * FAR * KM - 1e-6
        calm[1] = calm[1][~((calm[0][calm[1]] >= edge).all(axis=1) | (calm[0][calm[1]] <= -edge).all(axis=1)).any(axis=1)]
        pieces = []
        for step in repeats.STEPS[: len(levels)]:
            corners, sides_ = repeats.outline(repeats.thinned(np.roll(below, -start, (0, 1, 2)), step, log=False), 0, step)
            pieces.append((turned(corners), sides_))
        left = calm[0][np.unique(calm[1])]
        corners, sides_, _ = beyond(pieces, left[np.abs(left).max(axis=1) >= edge], edge)
        calm = [np.vstack([calm[0], corners]), np.vstack([calm[1], sides_ + len(calm[0])])]
    fit = lambda image, most: float(np.percentile(image.mean(axis=-1), most))
    exposure = {} if "voids" in lights else {view: fit(np.load(done), 97) for view in views if (done := Path(out) / f"voids_{view}.npy").exists()}
    glass = {"type": "diffuse", "reflectance": {"type": "rgb", "value": 0.08}}
    for name, water_ in itertools.product(lights.split(","), waters.split(",")):
        loaded = seen_as = scene = stood = share = glows = None  # the last scene goes before the next one is made
        if name in further and name not in homes:
            for last in homes:
                del grounds[last]["beyond"], shares[last]["beyond"]
            homes.clear()
            grounds[name]["beyond"], shares[name]["beyond"], homes[name] = lit_beyond(*further[name])
        scene = {"type": "scene", "walls": mesh("walls", walls, sides, stone, smooth=False)}
        if name in patterns or name == "ground":
            stood = grounds.get(name, bodies)
            share, colour, faintest = {"near": bareness, "far": steepness}, np.array(GLOW), 1.0
            if name == "ground":
                stood, share = stood | {"beyond": tuple(ground_beyond)}, share | {"beyond": steep_beyond}
            gives = {}
            if name in patterns:  # each kind of spot as bright as its part of the light needs
                sent = np.zeros(len(patterns[name]))
                for k, (corners, sides_) in ((k, v) for k, v in stood.items() if k != "beyond"):
                    size = np.linalg.norm(np.cross(corners[sides_[:, 1]] - corners[sides_[:, 0]], corners[sides_[:, 2]] - corners[sides_[:, 0]]), axis=1) / 2
                    sent += [np.pi * float((size * each_[sides_].mean(axis=1)).sum()) for each_ in shares[name][k]]
                peaks = power / len(sent) / sent
                if midday:  # each kind of spot gives half, or all, of it; a lone spot gives off a third of what it would if it were as bright all over as in the middle
                    whole = upto[-1] * (box / len(fine)) ** 2
                    peaks = (usual[name] if name in FIELDS else np.array([whole / (SPOTS[kind][0] // len(patterns[name]) * np.pi / 3 * SPOTS[kind][1] ** 2) / len(sent) for kind in patterns[name]])) / np.pi
                    share = {k: [np.minimum(v, 4) for v in each_] for k, each_ in shares[name].items()} if name in FIELDS else shares[name]
                    shares[name] = share
                colour, faintest = FIRE * peaks.max(), peaks.min() / peaks.max()
                share = {k: sum(each_ * peak / peaks.max() for each_, peak in zip(shares[name][k], peaks)) for k in stood}
            glows = dict.fromkeys(stood, colour)
            if rock and name in FIELDS:
                glows = {k: regions(homes[name] if k == "beyond" else corners) * peaks.max() for k, (corners, _) in stood.items()}
            elif rock:  # each place in the colour of the spot nearest to it
                places = np.concatenate([found[0] for found in patterns[name].values()])
                glows = {k: (regions(places) * peaks.max())[cKDTree(places).query(corners)[1]] for k, (corners, _) in stood.items() if k != "beyond"}
                places = np.concatenate([found[3] for found in patterns[name].values()])
                hues = regions(((places - spot + box / 2) % box - box / 2) @ way.T * KM)
                glows["beyond"] = (hues * peaks.max())[cKDTree(places % box % box, boxsize=box).query(boxed(homes[name]), workers=-1)[1]]
            if midday and name in patterns:  # as many lux in every colour
                glows = {k: v / (np.broadcast_to(v, (len(stood[k][0]), 3)) @ [0.2126, 0.7152, 0.0722])[:, None] * peaks.max() for k, v in glows.items()}
            for k, v in stood.items():
                pieces, given_ = glowing(k, *v, share[k], glows[k], earth, faintest * 2**-6, 2 if k == "beyond" else 6)
                scene |= pieces
                gives |= given_
        else:
            scene |= {k: mesh(k, *v, earth) for k, v in bodies.items()}
        plainly = {k: v for k, v in scene.items() if k in ("type", "walls")}
        if water_ != "clear":
            far, shine = WATER[water_]
            sea_ = {"type": "mask", "opacity": shine, "b": {"type": "twosided", "b": {"type": "roughplastic", "alpha": 0.08, "diffuse_reflectance": {"type": "rgb", "value": [0.02, 0.13, 0.17]}}}}
            scene["sea"] = plainly["sea"] = mesh("sea", *(calm if name in patterns or name == "ground" else ended), sea_) | {"interior": {"type": "homogeneous", "scale": float(STOPPED.max() / far), "sigma_t": {"type": "rgb", "value": (STOPPED / STOPPED.max()).tolist()}, "albedo": {"type": "rgb", "value": THROWN}}}
        elif sea is not None:
            scene["sea"] = plainly["sea"] = mesh("sea", *sea, wet)
        if rock:
            for n, much in enumerate((0.5, 1.0, 1.6)):  # some rooms are brighter than others
                some = lit.reshape(-1, 6)[np.random.default_rng(8).integers(3, size=len(lit) // 2) == n].reshape(-1, 3)
                scene[f"panes{n}"] = mesh(f"panes{n}", panes, some, glass, (WINDOW * much).tolist() if name == "windows" else None, smooth=False)
        if name == "voids":
            scene["sky"] = {"type": "envmap", "bitmap": mi.Bitmap(bitmap), "to_world": mi.ScalarTransform4f().rotate([1, 0, 0], 90)}
        if name == "placed":
            scene["panes"] = mesh("panes", panes, lit, stone, [9, 6.2, 3.2])
        fills = name in patterns or name in ("ground", "voids")  # windows and lamps are too few for the haze to glow by them
        if air_ := np.isfinite(clear_to) and fills and name != "voids":  # light from the haze where the land ends, to be set once the rest is known
            scene["haze"] = {"type": "constant", "radiance": {"type": "rgb", "value": [0.0, 0.0, 0.0]}}
        loaded = seen_as = mi.load_dict(scene)
        if name in patterns or name == "ground":
            seen_as = mi.load_dict(plainly | {k: blended(f"plain_{k}", *v, share[k], glows[k], earth) for k, v in stood.items()})
        if name in patterns:  # measured again, on what the renderer holds
            nothing = mi.SurfaceInteraction3f()
            nothing.wi = mi.Vector3f(0, 0, 1)
            lamps = [(float(np.array(shape.surface_area()).item()), float(np.array(shape.emitter().eval(nothing)).mean())) for shape in loaded.shapes() if shape.is_emitter()]
            given = sum(np.pi * area * level for area, level in lamps)
            for kind, peak in zip(patterns[name], peaks):
                if kind in SPOTS:
                    print(f"{name}: {kind} spots {2 * SPOTS[kind][1] * KM:.1f} km wide, {peak:.2f} at the middle of a lone one")
            print(f"{name}: lit ground {sum(area for area, _ in lamps):.0f} km^2, total light {given:.0f}, {given / power:.3f} of the voids'")
        veil = np.zeros(3)
        if np.isfinite(clear_to) and fills:
            veil, open_ = mean_light(loaded, eyes)
            if air_:
                knobs = mi.traverse(loaded)
                for _ in range(2):  # what the haze sends on lights the land too
                    knobs["haze.radiance.value"] = mi.Color3f(*map(float, veil))
                    knobs.update()
                    veil, _ = mean_light(loaded, eyes)
            print(f"{name}: the haze has the mean light {veil.round(4).tolist()}, and {100 * open_:.2f}% of all sight lines end in it alone")
        air = None if np.isinf(clear_to) else (clear_to, veil * haze.TINTS[tint], 0.5 * FAR * KM if name == "voids" else np.inf)
        for view, (at_, to_, fov) in views.items():
            for kind, (places, *_) in patterns.get(name, {}).items() if name not in FIELDS else ():
                framed = places[in_frame(at_, to_, fov, places)]
                seen = framed[open_way(at_, framed, SPOTS[kind][1] * KM)] if len(framed) else framed
                under = map_coordinates(water, ((seen / KM / wet_part + 0.5) * grid - 0.5).T, order=1) > 0.3 if len(seen) else np.zeros(0)
                print(f"  {view} view: {len(framed)} {kind} spots in the frame, {len(seen)} not behind land, {int(under.sum())} of those under water")
                if rock and len(seen):
                    print("    km off and colour:", [(round(float(far)), hue.round(2).tolist()) for far, hue in zip(np.linalg.norm(seen, axis=1), regions(seen))])
            camera = {"type": "perspective", "fov": fov, "to_world": mi.ScalarTransform4f().look_at(origin=list(map(float, at_)), target=list(map(float, to_)), up=[0, 0, 1]),
                      "film": {"type": "hdrfilm", "width": SIZE[0], "height": SIZE[1], "rfilter": {"type": "box"}}, "sampler": {"type": "independent", "sample_count": int(samples)}}
            sensor = mi.load_dict(camera)
            if name in patterns or name == "ground":  # look for each light by what it brings to the land in the picture
                knobs = mi.traverse(loaded)
                for key, (light, far) in gives.items():
                    knobs[f"{key}.emitter.sampling_weight"] = light / (far**2 + (3 if view == "near" else 15) ** 2)
                if air_:
                    knobs["haze.sampling_weight"] = open_ * sum(light / (far**2 + (3 if view == "near" else 15) ** 2) for light, far in gives.values())
                knobs.update()
            each = min(32, int(samples))
            # a first look finds how bright each place is, so that ground beside a spot keeps its light
            floor = np.full(SIZE[::-1], CLAMP * exposure.get(view, 1e9))
            first = shot(loaded, seen_as, sensor, floor, each, 0, air)[1].astype("f4")
            around = np.asarray(pyoidn.denoise(np.ascontiguousarray(first), hdr=True)).mean(axis=-1)
            if rock:
                floor = np.full(SIZE[::-1], CLAMP * max(float(np.percentile(around, 97)), 1e-3))
            limit = np.maximum(floor, CLAMP * around)
            shots = [shot(loaded, seen_as, sensor, limit, each, 1 + part, air) for part in range(int(samples) // each)]
            plain, landed, raw = (np.mean(layer, axis=0, dtype="f8").astype("f4") for layer in zip(*shots))
            layers = np.nan_to_num(np.array(mi.render(loaded, sensor=sensor, integrator=mi.load_dict({"type": "aov", "aovs": "albedo:albedo,normal:sh_normal"}), spp=32))).astype("f4")
            albedo, normal = (np.ascontiguousarray(layers[..., k]) for k in (slice(-6, -3), slice(-3, None)))
            lost = 1 - landed.mean(axis=-1).sum() / raw.sum()
            clear = (plain + landed).mean(axis=-1) < WHITE / 0.8 * exposure.get(view, 1e9)  # what isn't white in the picture
            lost_clear = 1 - landed.mean(axis=-1)[clear].sum() / raw[clear].sum()
            guides = {"albedo": np.asarray(pyoidn.denoise(albedo.clip(0, 1))), "normal": normal}
            if not rock:
                np.save(f"{out}/{name}_{view}_raw.npy", (plain + landed).astype("f4"))
            image = sum(np.asarray(pyoidn.denoise(part, **guides, hdr=True)) for part in (plain, landed))
            if rock:
                kept_as = f"{rock}_{named(name + ('+midday' if midday and name != 'windows' else ''), water_)}_{view}"
                np.save(f"{out}/{kept_as}.npy", image.astype("f4"))
                print(f"  {water_} {view} view: median {np.median(image.mean(axis=-1)):.4f}, clamping took {100 * lost:.2f}%", flush=True)
                if name != "windows":
                    developed(out, kept_as)
                continue
            if name not in patterns or view not in exposure:
                exposure[view] = fit(image, 97 if name != "placed" else 99.7)
            shown = image * 0.8 / max(exposure[view], 1e-6)
            mi.util.write_bitmap(f"{out}/{name}_{view}.png", mi.TensorXf(shown * (1 + shown / WHITE**2) / (1 + shown)))  # bright parts fade towards white rather than all being it
            np.save(f"{out}/{name}_{view}.npy", image.astype("f4"))
            print(f"  {view} view: median {np.median(image.mean(axis=-1)):.4f}, mean {image.mean():.4f}, exposed for {exposure[view]:.4f}, clamping took {100 * lost:.2f}% of the light that lands on things, {100 * lost_clear:.2f}% where the picture is not white", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:15])

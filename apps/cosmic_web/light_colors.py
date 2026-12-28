"""Path-trace a small made-up place of rock and water, in each rock and each colour of light under consideration.

    python apps/cosmic_web/light_colors.py OUT_DIR [SAMPLES] [COLOURS] [WIDTH] [ROCKS]

COLOURS is a list out of daylight, lamp, rainbow, palette, dark, plain and those in APOLLO, with commas between.
Dark is an even pale sky less the light the spots would give, as if they soaked light up: no real light can, but its effect is a plain subtraction.
Plain has no glowing spots, but a pale sky and a sun, to judge the rock by.
ROCKS is one out of granite, plain_granite, limestone, basalt and sandstone; each picture is OUT_DIR/ROCK_COLOUR.jpg.
Every colour but plain and dark gives off the same total light (the average of red, green and blue) and every picture is shown at the same exposure.
The place isn't cut from the simulation: it is a few smooth shapes run together, to curve like the ground there.
Needs mitsuba, pyoidn, scikit-image, scipy and pillow.

Components
----------
- how: How are materials and colours compared without the whole world?
- how_parent: story_sim_render_explorer
"""
from __future__ import annotations

import colorsys
import sys
import tempfile
import time
from pathlib import Path

import drjit as dr
import mitsuba as mi
import numpy as np
import pyoidn
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from skimage.measure import marching_cubes

mi.set_variant("llvm_ad_rgb")

LOW, HIGH, CELL = np.array([-9.0, -4.0, -2.2]), np.array([9.0, 17.0, 9.0]), 0.05  # the place, and how fine it is cut
WATER = 0.0  # height of the water
EYE, TARGET, FOV = [0.3, -3.3, 1.75], [0.1, 6.0, 1.85], 64
# Glowing spots: which way each lies from a point in the open, how far it reaches, and how bright its middle is.
# As in render.py's mixed light, one is very bright and the others 1.8 times wider with middles 32 times dimmer. There are more here than so small a view would have.
SPOTS = [([2.4, 2.2, 1.2], [0.75, 0.75, -0.6], 0.45, 160), ([-1.0, 5.0, 2.0], [-1.0, 0.35, 0.15], 0.81, 5), ([-0.6, 9.0, 2.5], [0.05, 1.0, -0.2], 0.81, 5)]
COLOURS = {  # in linear red, green and blue
    "daylight": [1.0, 0.98, 1.0],  # 6500 K
    "lamp": [1.0, 0.40, 0.095],  # a filament at 2700 K
}
EXPOSURE = 5.5  # the same in every picture, so a dark rock looks dark
HUES = [0.09, 0.62, 0.86]  # of the rainbow, one for each spot
PALETTE = ["#da863e", "#73bed3", "#df84a5"]  # bright colours of Apollo, the palette of the World Viewer, one for each spot
APOLLO = {"ice": "#a4dddb", "leaf": "#d0da91", "cream": "#e7d5b3", "yellow": "#e8c170", "apricot": "#da863e", "pink": "#df84a5", "white": "#ebede9"}  # the brightest of each of its ramps, for all spots alike


def shape(points: list[np.ndarray]) -> np.ndarray:
    """How far each place is above the rock (below 0 is inside), roughly.

    Components
    ----------
    - how: How are smooth curves like the simulated ground's made up?
    """
    x, y, z = points

    def join(a: np.ndarray, b: np.ndarray, soft: float) -> np.ndarray:
        """The two shapes run together."""
        h = np.clip(0.5 + 0.5 * (b - a) / soft, 0, 1)
        return b + (a - b) * h - soft * h * (1 - h)

    def ball(at: tuple, size: tuple) -> np.ndarray:
        """An ellipsoid."""
        away = np.sqrt(sum(((p - q) / s) ** 2 for p, q, s in zip(points, at, size)))
        return (away - 1) * min(size)

    def rod(a: tuple, b: tuple, thick: float) -> np.ndarray:
        """A rounded pillar from `a` to `b`."""
        a, b = np.array(a, "f4"), np.array(b, "f4")
        along = np.clip(sum((p - q) * d for p, q, d in zip(points, a, b - a)) / ((b - a) ** 2).sum(), 0, 1)
        return np.sqrt(sum((p - q - along * d) ** 2 for p, q, d in zip(points, a, b - a))) - thick

    floor = 0.42 + 0.16 * np.sin(0.7 * x + 1) * np.cos(0.5 * y) - 1.35 * np.exp(-(((x + 0.3) / 3.9) ** 2 + ((y - 2.7) / 4.0) ** 2) ** 2)
    out = (z - floor) * 0.9
    for at, size in (((-5.2, 6.5, 0), (2.6, 3.0, 2.3)), ((5.6, 8.5, 0), (3.0, 3.2, 2.6)), ((3.6, 2.8, -0.4), (1.5, 1.3, 1.25)), ((-0.5, 13.5, -0.5), (5.5, 2.6, 2.7)), ((-3.6, 1.2, -0.5), (1.3, 1.2, 1.2))):
        out = join(out, ball(at, size), 0.9)
    for a, b, thick in (((-4.0, 5.2, 0), (-3.1, 5.8, 3.4), 0.62), ((-3.1, 5.8, 3.4), (-0.2, 6.8, 5.3), 0.72), ((-0.2, 6.8, 5.3), (4.2, 7.6, 5.0), 0.95), ((4.2, 7.6, 5.0), (5.4, 8.2, 1.0), 0.75)):
        out = join(out, rod(a, b, thick), 0.8)
    out = join(out, ball((1.5, 5.5, 6.6), (4.6, 3.4, 1.7)), 1.0)
    return join(out, ball((1.1, 6.6, 4.4), (0.75, 0.75, 1.0)), 0.7)


def rock() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Corners, faces and directions of the rock's surface, and the volume it is cut from.

    Components
    ----------
    - how: How does the smooth ground get the uneven skin of weathered granite?
    """
    size = np.round((HIGH - LOW) / CELL).astype(int)
    axes = np.meshgrid(*(LOW[k] + (np.arange(size[k]) * CELL).astype("f4") for k in range(3)), indexing="ij")
    volume = shape(axes).astype("f4")
    rng = np.random.default_rng(3)
    for wide, deep in ((14, 0.10), (5, 0.030), (1.6, 0.010)):
        bumps = gaussian_filter(rng.standard_normal(size).astype("f4"), wide, mode="wrap")
        volume += deep * bumps / bumps.std()
    corners, faces, normals, _ = marching_cubes(volume, 0)
    corners = corners * CELL + LOW
    slope = np.stack([map_coordinates(g, ((corners - LOW) / CELL).T, order=1) for g in np.gradient(volume)], axis=1)
    slope /= np.linalg.norm(slope, axis=1, keepdims=True) + 1e-9
    a, b, c = (corners[faces[:, k]] for k in range(3))
    if (np.cross(b - a, c - a) * slope[faces[:, 0]]).sum() < 0:
        faces = faces[:, ::-1]
    return corners, faces, slope, volume


def landed(volume: np.ndarray, start: list[float], way: list[float]) -> np.ndarray:
    """Where a line from `start` along `way` first meets the rock.

    Components
    ----------
    - how: How do glowing spots end up on the surface?
    """
    steps = np.array(start) + np.arange(0, 14, 0.02)[:, None] * np.array(way) / np.linalg.norm(way)
    inside = map_coordinates(volume, ((steps - LOW) / CELL).T, order=1, cval=1.0) < 0
    if inside[0] or not inside.any():
        raise ValueError(f"no rock ahead of {start} along {way}")
    return steps[inside.argmax()]


def mixed(p: mi.UInt32) -> mi.UInt32:
    """Whole numbers shuffled beyond recognition.

    Components
    ----------
    - how: How does the renderer draw the same random grains every time?
    """
    p = (p ^ (p >> 16)) * mi.UInt32(0x45D9F3B)
    p = (p ^ (p >> 16)) * mi.UInt32(0x45D9F3B)
    return p ^ (p >> 16)


def chance(cell: mi.Point3i, salt: int) -> mi.Float:
    """A number between 0 and 1 that belongs to a cell of space.

    Components
    ----------
    - how: How do neighbouring grains come to differ?
    """
    n = mixed(mi.UInt32(cell.x) * 73856093 ^ mixed(mi.UInt32(cell.y) * 19349663 ^ mixed(mi.UInt32(cell.z) * 83492791 ^ mi.UInt32(salt))))
    return mi.Float(n >> 8) / (1 << 24)


def cloudy(p: mi.Point3f, salt: int) -> mi.Float:
    """Smooth noise between 0 and 1.

    Components
    ----------
    - how: How does the granite get broad stains?
    """
    low = dr.floor(p)
    t = p - low
    t = t * t * (3 - 2 * t)
    cell, total = mi.Point3i(low), mi.Float(0)
    for i in range(8):
        k = mi.Point3i(i & 1, i >> 1 & 1, i >> 2 & 1)
        w = dr.select(k == 1, t, 1 - t)
        total += chance(cell + k, salt) * w.x * w.y * w.z
    return total


def grain(p: mi.Point3f, salt: int) -> mi.Float:
    """A number for the grain a place is in, the same all over the grain.

    Components
    ----------
    - how: How is rock divided into crystals?
    """
    cell, nearest, which = mi.Point3i(dr.floor(p)), mi.Float(1e9), mi.Float(0)
    for i in range(27):
        other = cell + mi.Point3i(i % 3 - 1, i // 3 % 3 - 1, i // 9 - 1)
        middle = mi.Point3f(other) + mi.Point3f(chance(other, salt), chance(other, salt + 1), chance(other, salt + 2))
        far = dr.squared_norm(p - middle)
        closer = far < nearest
        nearest, which = dr.select(closer, far, nearest), dr.select(closer, chance(other, salt + 3), which)
    return which


class Rock(mi.Texture):
    """The colour of a rock at every place, darker where wet, less what the water above takes from the light.

    Components
    ----------
    - how: How does the ground show the material picked?
    """

    def __init__(self, props: mi.Properties) -> None:
        mi.Texture.__init__(self, props)
        self.kind = props["kind"]

    def dry(self, p: mi.Point3f) -> mi.Color3f:
        """The colour out of the water."""
        stain = cloudy(p * mi.Point3f(1.3, 1.3, 0.5), 30) * 0.6 + cloudy(p * mi.Point3f(5, 5, 1.2), 31) * 0.4
        if self.kind == "plain_granite":  # one solid colour, the average of the grains
            return mi.Color3f(0.43, 0.41, 0.395)
        if self.kind == "granite":  # pale feldspar, grey quartz, black mica and some pink
            out = mi.Color3f(0)
            for size, salt, part in ((0.030, 10, 0.6), (0.075, 20, 0.4)):  # fine grains and coarse ones
                kind = grain(p / size, salt)
                out += part * dr.select(kind < 0.13, mi.Color3f(0.06, 0.06, 0.065), dr.select(kind < 0.42, mi.Color3f(0.34, 0.34, 0.35),
                                        dr.select(kind < 0.58, mi.Color3f(0.55, 0.43, 0.38), mi.Color3f(0.60, 0.58, 0.55))))
            return out * (0.72 + 0.5 * stain)
        if self.kind == "limestone":  # cream, with grey streaks where water ran down
            streak = cloudy(p * mi.Point3f(4, 4, 0.7), 40)
            return dr.lerp(mi.Color3f(0.66, 0.58, 0.45), mi.Color3f(0.42, 0.40, 0.36), dr.clip((streak - 0.5) * 2, 0, 1)) * (0.88 + 0.24 * stain)
        if self.kind == "basalt":  # nearly black, a little rusty in places
            return dr.lerp(mi.Color3f(0.052, 0.052, 0.056), mi.Color3f(0.095, 0.072, 0.055), dr.clip((stain - 0.55) * 4, 0, 1)) * (0.8 + 0.4 * cloudy(p * 30, 41))
        layer = p.z + 0.25 * cloudy(p * 0.6, 42) + 0.10 * p.x  # sandstone: tilted, wavy layers of orange, red and tan
        band = 0.6 * cloudy(mi.Point3f(0, 0, layer * 5), 43) + 0.4 * cloudy(mi.Point3f(0, 0, layer * 17), 44)
        return dr.lerp(mi.Color3f(0.40, 0.145, 0.065), mi.Color3f(0.66, 0.40, 0.23), dr.clip(band * 1.8 - 0.4, 0, 1)) * (0.85 + 0.3 * stain)

    def eval(self, si: mi.SurfaceInteraction3f, active: bool = True) -> mi.Color3f:
        """The colour at a place on the surface."""
        deep = WATER - si.p.z
        wet = dr.select((deep > -0.03) & (self.kind != "plain_granite"), 0.62, 1.0)
        return self.dry(si.p) * wet * dr.exp(-dr.maximum(deep, 0) * 2 * mi.Color3f(1.1, 0.35, 0.22))  # down and up again

    def mean(self) -> mi.Float:
        """About how pale it is."""
        return mi.Float(0.4)

    def to_string(self) -> str:
        """Its name."""
        return f"Rock[{self.kind}]"


class Glow(mi.Texture):
    """Light that fades softly from the middle of a spot to its edge.

    Components
    ----------
    - how: How does one patch of rock shine, brightest in the middle?
    """

    def __init__(self, props: mi.Properties) -> None:
        mi.Texture.__init__(self, props)
        self.middle, self.reach, self.colour = mi.Point3f(props["middle"]), float(props["reach"]), mi.Color3f(props["colour"])
        self.most = float(np.max(np.array(props["colour"])))

    def eval(self, si: mi.SurfaceInteraction3f, active: bool = True) -> mi.Color3f:
        """The light at a place on the surface."""
        return self.colour * dr.maximum(1 - dr.squared_norm(si.p - self.middle) / self.reach**2, 0) ** 3

    def mean(self) -> mi.Float:
        """About how bright it is."""
        return dr.mean(self.colour) / 3

    def max(self) -> float:
        """The brightest it gets."""
        return self.most

    def to_string(self) -> str:
        """Its name."""
        return "Glow[]"


class Mirrored(mi.Texture):
    """The part of the light that water reflects: little from above, nearly all at a shallow angle.

    Components
    ----------
    - how: How can water show both the land above and the bottom below?
    """

    def __init__(self, props: mi.Properties) -> None:
        mi.Texture.__init__(self, props)

    def eval_1(self, si: mi.SurfaceInteraction3f, active: bool = True) -> mi.Float:
        """The part reflected towards where the ray came from."""
        return 0.02 + 0.98 * (1 - dr.minimum(dr.abs(si.wi.z), 1)) ** 5

    def eval(self, si: mi.SurfaceInteraction3f, active: bool = True) -> mi.Color3f:
        """The same, for each colour."""
        return mi.Color3f(self.eval_1(si, active))

    def mean(self) -> mi.Float:
        """About how much."""
        return mi.Float(0.1)

    def to_string(self) -> str:
        """Its name."""
        return "Mirrored[]"


for name_, kind_ in (("rock", Rock), ("glow", Glow), ("mirrored", Mirrored)):
    mi.register_texture(name_, lambda props, kind=kind_: kind(props))


def solid(name: str, corners: np.ndarray, faces: np.ndarray, normals: np.ndarray, more: dict) -> dict:
    """A smooth mesh for the scene.

    Components
    ----------
    - how: How is a made-up shape handed to the renderer?
    """
    used, faces = np.unique(faces, return_inverse=True)
    made = mi.Mesh(name, faces=mi.TensorXu(faces.reshape(-1, 3).astype("u4")), positions=mi.TensorXf(corners[used].astype("f4")),
                   normals=mi.TensorXf(normals[used].astype("f4")), texcoords=mi.TensorXf(np.zeros((0, 2), "f4")))
    path = str(Path(tempfile.gettempdir()) / f"light_colors_{name}.ply")
    made.write_ply(path)
    return {"type": "ply", "filename": path, **more}


def pool() -> dict:
    """The water, with ripples too low to see but for how they bend what it mirrors.

    Components
    ----------
    - how: How is still water kept from looking like glass?
    """
    n = 700
    rng = np.random.default_rng(5)
    waves = sum(deep * (w := gaussian_filter(rng.standard_normal((n, n)), wide, mode="wrap")) / w.std() for wide, deep in ((9, 0.0030), (3.5, 0.0007)))
    x, y = (np.linspace(LOW[k], HIGH[k], n) for k in range(2))
    dx, dy = np.gradient(waves, x, y)
    grid = np.stack(np.meshgrid(x, y, indexing="ij"), axis=-1).reshape(-1, 2)
    corners = np.column_stack([grid, WATER + waves.ravel()])
    normals = np.column_stack([-dx.ravel(), -dy.ravel(), np.ones(n * n)])
    i = np.arange(n * n).reshape(n, n)
    a, b, c, d = (v.ravel() for v in (i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]))
    mirror = {"type": "twosided", "b": {"type": "roughconductor", "material": "none", "alpha": 0.02}}
    return solid("pool", corners, np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]), normals / np.linalg.norm(normals, axis=1, keepdims=True),
                 {"bsdf": {"type": "mask", "opacity": {"type": "mirrored"}, "b": mirror}})


def main(out: str, samples: str = "256", colours: str = "daylight,lamp,rainbow", width: str = "1280", rocks: str = "granite") -> None:
    """Render the place in each rock and colour.

    Components
    ----------
    - how: How are the pictures kept comparable?
    """
    size = (int(width), int(width) * 9 // 16)
    corners, faces, normals, volume = rock()
    water = pool()
    middles = [landed(volume, start, way) for start, way, _, _ in SPOTS]
    centres, where = corners[faces].mean(axis=1), np.full(len(faces), -1)
    for k, (middle, (_, _, reach, _)) in enumerate(zip(middles, SPOTS)):
        where[np.linalg.norm(centres - middle, axis=1) < reach + 2 * CELL] = k
    print(f"{len(faces)} faces of rock; spots at", [np.round(m, 1).tolist() for m in middles], flush=True)
    sensor = mi.load_dict({"type": "perspective", "fov": FOV, "to_world": mi.ScalarTransform4f().look_at(origin=EYE, target=TARGET, up=[0, 0, 1]),
                           "film": {"type": "hdrfilm", "width": size[0], "height": size[1], "rfilter": {"type": "box"}}, "sampler": {"type": "independent"}})
    for kind, name in ((k, c) for k in rocks.split(",") for c in colours.split(",")):
        start = time.time()
        stone = {"type": "twosided", "b": {"type": "principled", "base_color": {"type": "rock", "kind": kind}, "roughness": 0.6, "specular": 0.35}}
        still = {"type": "scene", "rock": solid("rock", corners, faces[where < 0], normals, {"bsdf": stone}), "pool": water}
        patches = [solid(f"spot{k}", corners, faces[where == k], normals, {"bsdf": stone}) for k in range(len(SPOTS))]
        if name == "palette" or name in APOLLO:
            codes = PALETTE if name == "palette" else [APOLLO[name]] * len(SPOTS)
            tints = [np.array([((c + 0.055) / 1.055) ** 2.4 for c in np.array(list(bytes.fromhex(code[1:]))) / 255]) for code in codes]
        elif name == "dark":
            tints = [np.ones(3)] * len(SPOTS)
        else:
            tints = [np.array(COLOURS[name]) if name in COLOURS else np.array(colorsys.hsv_to_rgb(hue, 0.88, 1)) ** 1.6 for hue in HUES]
        lights = {f"spot{k}": patch | {"emitter": {"type": "area", "radiance": {"type": "glow", "middle": mi.ScalarPoint3f(*middle), "reach": reach, "colour": mi.ScalarColor3f(*(tint / tint.mean() * bright))}}}
                  for k, (patch, middle, (_, _, reach, bright), tint) in enumerate(zip(patches, middles, SPOTS, tints))}
        if name == "plain":
            lights = {f"spot{k}": patch for k, patch in enumerate(patches)} | {"sky": {"type": "constant", "radiance": {"type": "rgb", "value": 0.09}},
                      "sun": {"type": "directional", "direction": [0.55, 0.65, -0.75], "irradiance": {"type": "rgb", "value": 0.62}}}
        takes = [(1, lights)]
        if name == "dark":
            takes = [(1, {f"spot{k}": patch for k, patch in enumerate(patches)} | {"sky": {"type": "constant", "radiance": {"type": "rgb", "value": 0.3}}}), (-1, lights)]
        image = 0
        for sign, lit in takes:
            scene = mi.load_dict(still | lit)
            layers = np.nan_to_num(np.array(mi.render(scene, sensor=sensor, integrator=mi.load_dict({"type": "aov", "aovs": "albedo:albedo,normal:sh_normal"}), spp=64)))[..., -6:].astype("f4")
            guides = {"albedo": np.ascontiguousarray(layers[..., :3].clip(0, 1)), "normal": np.ascontiguousarray(layers[..., 3:])}
            each, total = 16, 0
            parts = max(1, int(samples) // each)
            for seed in range(parts):
                part = np.nan_to_num(np.array(mi.render(scene, sensor=sensor, integrator=mi.load_dict({"type": "volpath", "max_depth": 9}), spp=each, seed=seed)))[..., :3]
                total = total + np.minimum(part, 60)  # a single bright speck may not outshine a spot
            image = image + sign * np.asarray(pyoidn.denoise(np.ascontiguousarray((total / parts).astype("f4")), **guides, hdr=True))
        shown = image * EXPOSURE
        shown = 0.93 * shown + 0.07 * gaussian_filter(shown.clip(-30, 30), (size[1] / 28, size[1] / 28, 0))  # the haze an eye sees around bright things
        shown = np.maximum(shown, 0)
        shown = shown * (1 + shown / 36) / (1 + shown)  # bright parts fade towards white
        mi.util.write_bitmap(f"{out}/{kind}_{name}.png", mi.TensorXf(shown.clip(0, 1).astype("f4")), write_async=False)
        Image.open(f"{out}/{kind}_{name}.png").convert("RGB").save(f"{out}/{kind}_{name}.jpg", quality=88, optimize=True)
        print(f"{kind}, {name}: {time.time() - start:.0f} s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:6])

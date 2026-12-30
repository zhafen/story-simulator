"""Cut a body's views out of a drawn picture on white paper (a `picture` row), for pages to draw smooth at any size.

The stored file is only read, never changed: cropping, making the paper
see-through and scaling all happen here, each time a page is built.

Components
----------
- how: How does a drawing on white paper become a figure that can stand anywhere?
- how_parent: story_sim_world_viewer
"""

from __future__ import annotations

import base64
import io
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).parent.parent
PAPER = 246  # a pixel whose darkest channel is at least this is paper: pale skin and cream lines are well under it
EDGE = 4  # px next to the paper that may be a blend of it and the figure
REACH = 24  # px, how far out along a thin strand the colour of its thicker part is carried
SEAM = 32  # the share of a texture blended over its edge is one in this many
TALL = 512  # px, the height a front view is embedded at


def near(mask: np.ndarray) -> np.ndarray:
    """The mask grown by one pixel to all eight sides.

    Components
    ----------
    - how: How are the pixels right beside the paper found?
    - how_parent: scripts.character_pictures.cut_out
    """
    m = np.pad(mask, 1)
    m = m[:-2] | m[1:-1] | m[2:]
    return m[:, :-2] | m[:, 1:-1] | m[:, 2:]


def spread(rgb: np.ndarray, known: np.ndarray) -> np.ndarray:
    """The colours of the known pixels carried outward to all others that they can reach in REACH steps, each step the mean of the known neighbours'.

    Components
    ----------
    - how: How is the figure's own colour found where paper is mixed in?
    - how_parent: scripts.character_pictures.cut_out
    """
    colour, weight = np.pad(rgb * known[..., None], ((1, 1), (1, 1), (0, 0))), np.pad(known.astype(float), 1)
    for _ in range(REACH):
        y, x = np.nonzero((weight == 0) & np.pad(near(weight[1:-1, 1:-1] > 0), 1))
        around = [(y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        total, count = sum(colour[a] for a in around), sum(weight[a] for a in around)
        colour[y, x], weight[y, x] = total / count[:, None], 1.0
    return np.where(weight[1:-1, 1:-1, None] > 0, colour[1:-1, 1:-1], rgb)


def cut_out(img: Image.Image) -> Image.Image:
    """The figure alone, trimmed: paper see-through, also in gaps closed in by curls or elbows, and no pale fringe.

    Along the edge each pixel is taken for a blend of paper and the figure's
    colour just inside, and gets that colour with the blend's share as its opacity.

    Components
    ----------
    - how: How is the paper taken away without a pale line around the figure?
    """
    rgb = np.asarray(img.convert("RGB")).astype(float)
    paper = rgb.min(axis=2) >= PAPER
    white = np.median(rgb[paper], axis=0) if paper.any() else np.array([255.0] * 3)
    band = paper
    for _ in range(EDGE):
        band = near(band)
    own = spread(rgb, ~band)
    full = white - own
    share = ((white - rgb) * full).sum(axis=2) / np.maximum((full ** 2).sum(axis=2), 1)
    alpha = np.where(band, np.clip((share - .06) / .88, 0, 1), 1.0) * ~paper
    out = Image.fromarray(np.dstack([np.where(band[..., None], own, rgb), alpha * 255]).round().clip(0, 255).astype("uint8"), "RGBA")
    return out.crop(out.getchannel("A").point(lambda a: 255 * (a > 60)).getbbox())


@lru_cache(maxsize=None)
def views(file: str, front: str, side: str | None = None, back: str | None = None, faces: str | None = None) -> dict[str, Image.Image] | None:
    """A picture's views by name (front, side, back), all at one scale, the side facing right; None when the file isn't there.

    Components
    ----------
    - how: How are the front, side and back taken from one drawing?
    """
    if not (ROOT / file).is_file():
        print(f"no picture at {file}: drawing without it", file=sys.stderr)
        return None
    sheet = Image.open(ROOT / file)
    cut = {k: cut_out(sheet.crop(tuple(int(v) for v in box.split()))) for k, box in (("front", front), ("side", side), ("back", back)) if box}
    if "side" in cut and faces == "left":
        cut["side"] = cut["side"].transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    k = min(1.0, TALL / cut["front"].height)
    return {name: v.resize((round(v.width * k), round(v.height * k)), Image.Resampling.LANCZOS) for name, v in cut.items()}


def picture_views(comps: dict) -> dict[str, Image.Image] | None:
    """An entity's views from its `picture` row, or None when it has none that can be read.

    Components
    ----------
    - how: How are the drawn sides of an entity looked up?
    - how_parent: scripts.build_world_viewer.look
    """
    row = comps.get("picture")
    return views(row["file"], row["front"], row.get("side"), row.get("back"), row.get("faces")) if row else None


@lru_cache(maxsize=None)
def texture_tile(file: str) -> Image.Image | None:
    """A texture's image, ready to repeat: a narrow strip of each far edge is blended into the near one; None when the file isn't there.

    Components
    ----------
    - how: How does a drawn material repeat without a seam?
    """
    if not (ROOT / file).is_file():
        print(f"no texture at {file}: drawing without it", file=sys.stderr)
        return None
    a = np.asarray(Image.open(ROOT / file).convert("RGB")).astype(float)
    for _ in range(2):  # left to right, then, turned over, top to bottom
        n = a.shape[1] // SEAM
        share = (np.arange(n) / n)[None, :, None]
        a = np.concatenate([a[:, -n:] * (1 - share) + a[:, :n] * share, a[:, n:-n]], axis=1).swapaxes(0, 1)
    return Image.fromarray(a.round().astype("uint8")).resize((TALL, TALL), Image.Resampling.LANCZOS)


def webp_uri(img: Image.Image) -> str:
    """An image as a WebP data URI: a tenth of a PNG's size for a drawing with soft edges.

    Components
    ----------
    - how: How are drawn figures kept small inside a page?
    - how_parent: scripts.build_world_viewer.look
    """
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=94, method=4)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()

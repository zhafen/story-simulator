"""Build a phone-friendly world viewer page: every place in a save, with tappable objects.

Reads the save's current state (save_dir/world/). Each entity whose
`object` type is `place` and that has `position` and `dimensions` becomes
a scene; the scene's objects are the other entities whose position lies
inside that footprint. A scene's picture is a hand-drawn PNG when one is
given (--art PLACE=PNG@X,Y[,TILT], where X,Y is the pixel of the place
footprint's north-west corner at --ppm pixels per metre, and TILT, for
art drawn in a 3/4 view, is how many pixels per metre of an object's
height it rises up the picture), otherwise the
place's sprites drawn by render_top_down. Tapping an object shows its
registry description.

Usage: uv run python scripts/build_world_viewer.py SAVE_DIR OUT.html \
    [--art PLACE=PNG@X,Y[,TILT] ...] [--ppm 16]

Components
----------
- how: How does a phone viewer learn what each object in a place is?
- how_parent: story_sim_world_viewer
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import re
import sys
from pathlib import Path

import yaml
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from render_top_down import current_components, sprite_image  # noqa: E402

area = lambda fp: (fp[2] - fp[0]) * (fp[3] - fp[1])  # square metres of a footprint
TEMPLATE = Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html"


def footprint(comps: dict) -> tuple[float, float, float, float] | None:
    """Return (west, south, east, north) in metres for an entity with position, or None.

    Components
    ----------
    - how: How is an entity's ground rectangle found from position and dimensions?
    """
    pos = comps.get("position")
    if not pos:
        return None
    dims = comps.get("dimensions")
    if dims:
        w, h = float(dims["x"]), float(dims["y"])
    elif "sprite" in comps:  # a body: its sprite's own size at 16 px per metre
        img = sprite_image(comps["sprite"])
        w, h = img.width / 16, img.height / 16
    else:
        w = h = 1.0
    x, y = float(pos["x"]), float(pos["y"])
    return x - w / 2, y - h / 2, x + w / 2, y + h / 2


def drawn_scene(place: tuple, members: dict, ppm: int) -> tuple[Image.Image, int, int]:
    """Draw a place from its members' sprites; return the image and the footprint's NW pixel.

    Components
    ----------
    - how: How is a place without hand-drawn art pictured?
    - how_parent: story_sim_world_viewer
    """
    w0, s0, e0, n0 = place
    pad = ppm
    canvas = Image.new("RGBA", (round((e0 - w0) * ppm) + 2 * pad, round((n0 - s0) * ppm) + 2 * pad), "white")
    for comps in sorted(members.values(), key=lambda c: -area(footprint(c))):
        if "sprite" not in comps:
            continue
        w, s, e, n = footprint(comps)
        img = sprite_image(comps["sprite"]).resize((max(1, round((e - w) * ppm)), max(1, round((n - s) * ppm))), Image.NEAREST)
        canvas.alpha_composite(img, (pad + round((w - w0) * ppm), pad + round((n0 - n) * ppm)))
    return canvas, pad, pad


def describe(alias: str, comps: dict, gods: set[str] = frozenset()) -> dict:
    """Return the name, one-line facts and description paragraphs shown for an entity.

    The name is the one a description opens with ("The Knot Stone: ..."),
    else the alias read as a possessive ("owzek_shelf_anhes" becomes
    "Anhes's shelf", "anhes_room" becomes "Anhes's room").

    Components
    ----------
    - how: How is a tapped entity summed up for the viewer?
    """
    meta = [str((comps.get("object") or {}).get("type") or "entity")]
    if comps.get("gender"):
        meta.append(f"{comps['gender'].get('value')}, {comps['gender'].get('pronouns')}")
    pos = comps.get("position")
    if pos:
        meta.append(f"at {float(pos['x']):g}, {float(pos['y']):g} m")
    dims = comps.get("dimensions")
    if dims:
        meta.append(" × ".join(f"{float(dims[k]):g}" for k in ("x", "y", "z") if k in dims) + " m")
    desc = comps.get("description")
    text = str((desc.get("value") if isinstance(desc, dict) else desc) or "No description yet.")
    named = re.match(r"The ([^:.,]{2,30}):", text)
    words = alias.split("_")
    if named:
        name = named.group(1)
        name = name[0].upper() + name[1:]
    elif len(words) > 1 and words[-1] in gods:
        name = f"{words[-1].capitalize()}'s {' '.join(words[1:-1] if words[0] in gods else words[:-1])}"
    elif len(words) > 1 and words[0] in gods:
        name = f"{words[0].capitalize()}'s {' '.join(words[1:])}"
    else:
        name = " ".join(words).capitalize()
    return {"name": name, "meta": " · ".join(meta), "text": text}


def build(save_dir: Path, art: dict[str, tuple[Path, int, int, float]], ppm: int) -> list[dict]:
    """Return one scene per place: picture, and each object's rectangle in picture pixels.

    Components
    ----------
    - how: How is a save split into places and the objects inside each place?
    """
    world = current_components(save_dir)
    for f in sorted((save_dir / "world").glob("*.yaml")):  # descriptions are often plain values, not dicts
        for alias, rows in (yaml.safe_load(f.read_text()) or {}).items():
            for row in rows if isinstance(rows, list) else []:
                if isinstance(row, dict) and "description" in row and alias in world:
                    d = row["description"]
                    world[alias]["description"] = d.get("value") if isinstance(d, dict) else d
    gods = {a for a, c in world.items() if (c.get("object") or {}).get("type") == "god"}
    scenes, pictures = [], []
    for alias, comps in world.items():
        if (comps.get("object") or {}).get("type") != "place" or not comps.get("dimensions"):
            continue
        place = footprint(comps)
        members = {
            a: c for a, c in world.items()
            if a != alias and (c.get("object") or {}).get("type") not in ("place", "event")
            and c.get("position") and place[0] <= float(c["position"]["x"]) <= place[2]
            and place[1] <= float(c["position"]["y"]) <= place[3]
        }
        if alias in art:
            path, x0, y0, tilt = art[alias]
            img = Image.open(path).convert("RGBA")
        else:
            img, x0, y0 = drawn_scene(place, members, ppm)
            tilt = 0.0
        buf = io.BytesIO()
        img.save(buf, "PNG")
        items = []
        for a, c in members.items():
            w, s, e, n = footprint(c)
            rise = tilt * float((c.get("dimensions") or {}).get("z", 0))
            rect = [x0 + (w - place[0]) * ppm, y0 + (place[3] - n) * ppm - rise, x0 + (e - place[0]) * ppm, y0 + (place[3] - s) * ppm]
            items.append({"id": a, "rect": [round(v, 1) for v in rect], "edge": area((w, s, e, n)) >= 0.9 * area(place), **describe(a, c, gods)})
        items.sort(key=lambda i: (i["rect"][2] - i["rect"][0]) * (i["rect"][3] - i["rect"][1]))
        scenes.append({"id": alias, **describe(alias, comps, gods), "w": img.width, "h": img.height,
                       "img": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), "items": items})
        pictures.append((img, x0, y0, place))
    scenes.sort(key=lambda sc: sc["name"])
    return [overview(scenes, pictures, world, gods, ppm)] + scenes if scenes else []


def overview(scenes: list[dict], pictures: list[tuple], world: dict, gods: set[str], ppm: int) -> dict:
    """Return a scene of the whole world: every place's picture at its true position, each a way in.

    Components
    ----------
    - how: How does the viewer show all the places at once and lead into each one?
    """
    fps = [place for _, _, _, place in pictures]
    bx0, by0 = min(f[0] for f in fps) - 1.5, min(f[1] for f in fps) - 1.5
    bx1, by1 = max(f[2] for f in fps) + 1.5, max(f[3] for f in fps) + 1.5
    canvas = Image.new("RGBA", (round((bx1 - bx0) * ppm), round((by1 - by0) * ppm)), "white")
    for img, x0, y0, place in sorted(pictures, key=lambda p: -area(p[3])):
        pic = img.copy()
        px = pic.load()  # Relere's white around the place shows through to its neighbours
        for yy in range(pic.height):
            for xx in range(pic.width):
                if px[xx, yy][:3] == (255, 255, 255):
                    px[xx, yy] = (0, 0, 0, 0)
        canvas.alpha_composite(pic, (round((place[0] - bx0) * ppm - x0), round((by1 - place[3]) * ppm - y0)))
    items = []
    for sc, (_, _, _, place) in zip(scenes, pictures):
        rect = [(place[0] - bx0) * ppm, (by1 - place[3]) * ppm, (place[2] - bx0) * ppm, (by1 - place[1]) * ppm]
        items.append({"id": sc["id"], "goto": sc["id"], "rect": [round(v, 1) for v in rect], "edge": False,
                      "name": sc["name"], "meta": sc["meta"], "text": sc["text"]})
    buf = io.BytesIO()
    canvas.save(buf, "PNG")
    return {"id": "relere", "name": "All of Relere", "meta": "the gods' home, seen from above",
            "text": "Every place in Relere at its true position. Tap a place to go in.",
            "w": canvas.width, "h": canvas.height,
            "img": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), "items": items}


def main() -> None:
    """Write the viewer page for SAVE_DIR to OUT.html.

    Components
    ----------
    - how: How is the world viewer built from the command line?
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("save_dir", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--art", action="append", default=[], help="PLACE=PNG@X,Y[,TILT]")
    parser.add_argument("--ppm", type=int, default=16, help="pixels per metre")
    args = parser.parse_args()
    art = {}
    for spec in args.art:
        place, rest = spec.split("=", 1)
        path, xy = rest.rsplit("@", 1)
        x, y, *tilt = xy.split(",")
        art[place] = (Path(path), int(x), int(y), float(tilt[0]) if tilt else 0.0)
    data = json.dumps(build(args.save_dir, art, args.ppm)).replace("</", "<\\/")
    args.out.write_text(TEMPLATE.read_text().replace("/*DATA*/null", data))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()

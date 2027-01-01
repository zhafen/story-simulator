"""Build a phone-first world viewer page: a save's whole history on one time slider, as a scene, chat and events.

One slider at the top runs over every world time a history row was
recorded at (save_dir/world_history/), squeezing long quiet gaps so busy
stretches get the room, with the current event under it and a tick for
each event's start and end; play runs world time at 1x, 4x or 16x real
time, and the step buttons jump between event starts and ends. Its tabs:
the Scene; the Story, the narration as told to the player, with its pictures, coloured by whether the player's character was there; the whole conversation as chat bubbles (spoken lines read from
check-in outcomes by world_viewer_timeline.py, cut-off lines as cut), and
every event, each opening to the history rows it wrote
(world_viewer_timeline.owning_event), filterable by entity, component and
text, with rows no event can claim in one Unplaced card; both lists show
everything, oldest first, and scroll to the slider's time; and Data, the
registry as of the slider's time, drawn by emc2p's shared registry data
viewer (emc2p.entity_graph.data_viewer_js, the same code as the topics
page's World registry tab) under this page's style; and Debug, how long
each step, answer and function call of the simulation took
(world_viewer_debug.py); and Workflow, each event's path through the
steps of the event loop (story_simulator/workflow_graph.py). The Scene, a 3/4 view,
draws every entity with a position on one map, looking down
--angle degrees from straight down: floor depth foreshortened by
cos(angle), heights lifted ppm * sin(angle) px per metre. A place with
hand-drawn art (--art PLACE=PNG@X,Y, X,Y being the pixel of the place
footprint's north-west corner in the art) is drawn from it, with the
gods standing in it from their registry sprites; a body with a `picture`
row from its drawing (character_pictures.py), smooth at any zoom; everything else from
its position and dimensions, and the Towers from the code they stand for
(--towers, a built infrastructure-tower page, measured by
relere_towers.py). The latest encounter's fighters move with the slider,
the view following the player until panned or zoomed (Recenter on player
snaps back); the map's numbers sit in a legend under it, never on the drawing.

Usage: uv run python scripts/build_world_viewer.py SAVE_DIR OUT.html \
    [--art PLACE=PNG@X,Y ...] [--towers TOWER.html] [--ppm 16] [--angle 40]

Components
----------
- how: How does a phone viewer show a save's world and its history over time?
- how_parent: story_sim_world_viewer
"""

from __future__ import annotations

import argparse
import base64
import gzip
import html
import io
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path

import emc2p
import yaml
from emc2p.entity_graph import data_viewer_js
from PIL import Image

from story_simulator.workflow_graph import graph

sys.path.insert(0, str(Path(__file__).parent))
from character_pictures import picture_views, texture_tile, webp_uri  # noqa: E402
from relere_towers import layout, tower_data  # noqa: E402
from render_top_down import current_components, load_yaml, sprite_image  # noqa: E402
from viewer_map import TAB, maps  # noqa: E402
from world_viewer_debug import debug_view  # noqa: E402
from world_viewer_timeline import chat_lines, current_value_types, kept_from_player, player_view, registry_log, without_offense  # noqa: E402

ROOT = Path(__file__).parent.parent
TEMPLATE = ROOT / "apps" / "world_viewer" / "template.html"

# The Workflow tab's code, put into the template.
WORKFLOW_TAB = TEMPLATE.with_name("workflow_tab.js")
# Where component types are defined: emc2p's own, then this project's (which win).
DEFINITIONS = [Path(emc2p.__file__).parent / "builtins" / "components.yaml", Path(__file__).parent.parent / "manifest" / "builtins.yaml"]
INK, GOLD = "#10141f", "#e8c170"
SPRITE_FEET = 14.0  # px: a pixel sprite is centred on its spot, so its feet are half of its 28 px lower
SLATE, LEAF = "#4e5a63", "#6a9c5b"  # hung slate; a tree's crown
WALK = 0.25  # m/s: anything slower is a body shuffling or settling, which turns nobody round
BODIES = ("god", "player", "enemy", "person", "world soul")  # object types drawn and listed by their sprites
STONE = ["#ebede9", "#c7cfcc", "#a8b5b2", "#819796", "#577277", "#394a50"]  # Apollo greys, light to dark


def footprint(comps: dict) -> tuple[float, float, float, float] | None:
    """Return (west, south, east, north) in metres for an entity with position, or None.

    Components
    ----------
    - how: How is an entity's ground rectangle found from position and dimensions?
    - how_parent: scripts.build_world_viewer.build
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


def drawing_layer(alias: str, world: dict) -> int:
    """Return the layer an entity is drawn in, higher in front: its `drawing_layer`, or 1 for a body, or its parent's, or 0.

    Components
    ----------
    - how: How do characters end up in front of houses and furniture on the map?
    - how_parent: scripts.build_world_viewer.build
    """
    seen: set[str] = set()
    while alias in world and alias not in seen:
        seen.add(alias)
        c = world[alias]
        if (value := (c.get("drawing_layer") or {}).get("value")) is not None:
            return int(value)
        if (c.get("object") or {}).get("type") in BODIES:
            return 1
        alias = c.get("parent")
    return 0


def look(alias: str, comps: dict, plan: Plan) -> dict | None:
    """How a body is drawn: its image, its size and how far its feet are below its spot, in map pixels; None without a look.

    A `picture` comes before a `sprite`. It is as tall as the body, in the
    drawing's own proportions, so hair may be wider than the body's footprint;
    a thing wider than tall is instead drawn as wide as it is.

    Components
    ----------
    - how: How are a body's image and size chosen?
    - how_parent: scripts.character_pictures
    """
    if drawn := picture_views(comps):
        thing = (comps.get("object") or {}).get("type") not in BODIES
        key, front = f"pic:{comps['picture']['file'] if thing else alias}:front", drawn["front"]  # alike things share theirs
        plan.pics.setdefault(key, webp_uri(front))
        dims = comps.get("dimensions") or {}
        wide, tall = float(dims.get("x") or 0), float(dims.get("z") or 1.8)
        h = (tall if tall >= wide else wide * front.height / front.width) * plan.ppm
        return {"img": key, "iw": round(h * front.width / front.height, 2), "ih": round(h, 2), "feet": plan.feet}
    if "sprite" in comps:
        img = sprite_image(comps["sprite"])
        return {"img": png_uri(img), "iw": img.width, "ih": img.height}
    return None


def feet_off(img: Image.Image) -> float:
    """How far right of an image's middle its feet are, in its own pixels: the mean of what is drawn in its lowest rows.

    Components
    ----------
    - how: How is it found where a figure stands in a view with hair or a hand to one side?
    - how_parent: scripts.build_world_viewer.turnaround
    """
    a = img.convert("RGBA").getchannel("A").point(lambda v: 255 * (v > 60))
    if not (box := a.getbbox()):
        return 0.0
    low = a.crop((0, box[3] - max(1, (box[3] - box[1]) // 25), a.width, box[3]))
    xs = [i % a.width for i, v in enumerate(low.tobytes()) if v]
    return sum(xs) / len(xs) + .5 - a.width / 2


def looks(alias: str, rows: list[dict], comps: dict, plan: Plan, now: float | None = None, ref: float | None = None) -> list[list]:
    """A body's pictures over time, as [time, views (`turnaround`)], in time order; empty when it has had only one.

    The first holds from the start, and the page fades each into the next.
    What held at `ref` counts from then, and none is later than `now`.

    Components
    ----------
    - how: How is somebody shown changing clothes or hair as time goes by?
    - how_parent: scripts.character_pictures
    """
    had = {float(p.get("time") or 0): p for p in (r["picture"] for r in rows if isinstance(r.get("picture"), dict)) if now is None or float(p.get("time") or 0) <= now + 1e-3}
    past = [t for t in sorted(had) if ref is not None and t <= ref][:-1]
    kept = [(t, p) for t, p in sorted(had.items()) if t not in past]
    if len(kept) < 2:
        return []
    return [[t, turnaround(f"{alias}@{t:g}", comps | {"picture": p}, plan)] for t, p in kept]


def turnaround(alias: str, comps: dict, plan: Plan) -> list[list]:
    """A body's views, for its card and for the way it faces: [label, image, 1 if shown mirrored, shift]; empty when only its front is known.

    A label's first word is the way (`facing_view`). The shift, a share of
    the front view's width, puts a view's feet where the front view's are.

    Components
    ----------
    - how: How are the front, both sides and the back put on a card?
    - how_parent: scripts.character_pictures
    """
    if drawn := picture_views(comps):
        for name, img in drawn.items():
            plan.pics.setdefault(f"pic:{alias}:{name}", webp_uri(img))
        shown = (("front", "front", 0), ("side", "left side (the right side mirrored)", 1), ("side", "right side", 0), ("back", "back", 0))
        off, wide = {name: feet_off(img) for name, img in drawn.items()}, drawn["front"].width
        return [[label, f"pic:{alias}:{name}", flip, round((off["front"] - off[name] * (-1 if flip else 1)) / wide, 4)] for name, label, flip in shown if name in drawn]
    sp = comps.get("sprite") or {}
    if not sp.get("side"):
        return []
    sides = {k: sprite_image({"palette": sp["palette"], "pixels": sp[f]}) for f, k in (("pixels", "front"), ("left", "left side"), ("side", "right side"), ("back", "back")) if sp.get(f)}
    front = sides["front"]
    return [[k, png_uri(img), 0, round(feet_off(front) - feet_off(img)) / front.width] for k, img in sides.items()]  # by whole pixels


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
        meta.append(f"at {float(pos['x']):g}, {float(pos['y']):g} m" + (f", {float(pos['z']):g} m up" if float(pos.get("z") or 0) else ""))
    dims = comps.get("dimensions")
    if dims and any(dims.get(k) is not None for k in ("x", "y", "z")):
        meta.append(" × ".join(f"{float(dims[k]):g}" for k in ("x", "y", "z") if dims.get(k) is not None) + " m")
    elif dims:
        meta.append("dropped, no size")
    desc = comps.get("description")
    text = str((desc.get("value") if isinstance(desc, dict) else desc) or "No description yet.")
    named = re.match(r"(?:The )?([^:.,]{2,45}):", text)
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


class Plan:
    """Metres to map pixels in the 3/4 view: x east, y north, z up.

    The view looks down at `angle` degrees from straight down (never 0: a
    plan alone reads as a flat map), so the floor's north-south depth is
    foreshortened by cos(angle) and heights lift by ppm * sin(angle) px per metre.

    Components
    ----------
    - how: How do metres in the world become pixels in a 3/4 view?
    """

    def __init__(self, west: float, north: float, ppm: int, angle: float):
        self.west, self.north, self.ppm = west, north, ppm
        self.k, self.tilt = math.cos(math.radians(angle)), ppm * math.sin(math.radians(angle))
        self.feet = SPRITE_FEET  # px on the map from a body's spot down to its feet, unless every body has a picture (`build`)
        self.pics: dict[str, str] = {}  # the drawn figures used so far, each carried in the page once

    def X(self, x: float) -> float:
        return (x - self.west) * self.ppm

    def Y(self, y: float, z: float = 0.0) -> float:
        return (self.north - y) * self.ppm * self.k - z * self.tilt

    def rect(self, fp: tuple, z0: float = 0.0, h: float = 0.0) -> list[float]:
        """Picture rectangle covering a footprint's top and south face, from height z0 to z0 + h."""
        w, s, e, n = fp
        return [round(v, 1) for v in (self.X(w), self.Y(n, z0 + h), self.X(e), self.Y(s, z0))]

    def box(self, fp: tuple, z0: float, h: float, top: str, side: str, outline: str | None = INK) -> list[dict]:
        """A 3/4-view box as two polygons: its south face, then its top."""
        w, s, e, n = fp
        front = [self.X(w), self.Y(s, z0), self.X(e), self.Y(s, z0), self.X(e), self.Y(s, z0 + h), self.X(w), self.Y(s, z0 + h)]
        lid = [self.X(w), self.Y(s, z0 + h), self.X(e), self.Y(s, z0 + h), self.X(e), self.Y(n, z0 + h), self.X(w), self.Y(n, z0 + h)]
        out = [poly(lid, top, outline)]
        return ([poly(front, side, outline)] if h > 0 else []) + out


def poly(points: list[float], fill: str | None, stroke: str | None = None, width: float = 1.0) -> dict:
    """One drawable: a closed polygon (fill) or, with fill None, an open line, in map pixels.

    Components
    ----------
    - how: How is a shape handed to the page for drawing?
    - how_parent: scripts.build_world_viewer.Plan
    """
    pts = [round(v, 1) for v in points]
    return {"p": pts, "f": fill, "s": stroke, "w": width,
            "b": [min(pts[0::2]), min(pts[1::2]), max(pts[0::2]), max(pts[1::2])]}


def png_uri(img: Image.Image) -> str:
    """Return an image as a PNG data URI, to embed in the page.

    Components
    ----------
    - how: How are pictures carried inside a single page?
    - how_parent: scripts.build_world_viewer.build
    """
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def place_layer(plan: Plan, alias: str, fp: tuple, art: tuple, members: dict, gods: set[str], world: dict) -> list[dict]:
    """Draw a place from its hand-drawn art, then its gods from their sprites; return the drawables.

    Pure white in the art is Relere's own floor around the place, so it is
    made see-through to let neighbouring places show.

    Components
    ----------
    - how: How are hand-drawn places and the gods standing in each place put on the map?
    - how_parent: scripts.build_world_viewer.build
    """
    path, x0, y0 = art
    img = Image.open(path).convert("RGBA")
    px = img.load()
    for yy in range(img.height):
        for xx in range(img.width):
            if px[xx, yy][:3] == (255, 255, 255):
                px[xx, yy] = (0, 0, 0, 0)
    left, top = plan.X(fp[0]) - x0, plan.Y(fp[3]) - y0 * plan.k  # the art's floor is drawn unforeshortened: squash it
    out = [{"img": png_uri(img), "x": round(left, 1), "y": round(top, 1), "iw": img.width, "ih": img.height, "sy": round(plan.k, 4)}]
    for god in sorted((m for m in members if m in gods and ("sprite" in world[m] or "picture" in world[m])), key=lambda m: -float(world[m]["position"]["y"])):
        out += shape_layer(plan, god, world[god], {})
    return out


def small_round(comps: dict) -> bool:
    """Whether an entity is a loose stone or ball (by its description: `made_of` is not carried this far).

    Components
    ----------
    - how: Which things are drawn small and round?
    - how_parent: scripts.build_world_viewer.shape_layer
    """
    dims = comps.get("dimensions") or {}
    return (comps.get("object") or {}).get("type") == "object" and re.search(r"\b(stone|ball)\b", str(comps.get("description")).lower()) is not None and max(float(dims.get("x") or 1), float(dims.get("y") or 1)) < .2


def small_rect(plan: "Plan", comps: dict) -> tuple[float, float, float, float]:
    """Return a loose stone's or ball's rectangle on the map, its height counted from the ground the bodies' feet stand on.

    Those feet may be lower on the map than the spot itself (`SPRITE_FEET`).

    Components
    ----------
    - how: How does a stone lie at somebody's feet, and a ball float beside their shoulders?
    - how_parent: scripts.build_world_viewer.shape_layer
    """
    p, rad = comps["position"], 1.6
    x, y = plan.X(float(p["x"])), plan.Y(float(p["y"]), float(p.get("z") or 0)) + plan.feet
    return x - rad, y - rad, x + rad, y + rad


def shape_layer(plan: Plan, alias: str, comps: dict, tablets: dict) -> list[dict]:
    """Draw an entity with no art from what it is: a god's sprite, the great tablet, the Towers from the code, floors, stairs, grounds, boxes.

    Components
    ----------
    - how: How is an entity without hand-drawn art pictured from the entity's size and kind?
    - how_parent: scripts.build_world_viewer.build
    """
    kind = (comps.get("object") or {}).get("type")
    if kind in BODIES and (drawn := look(alias, comps, plan)) and "feet" in drawn:  # a drawn figure stands on its spot, over a soft shadow
        x, y, w = plan.X(float(comps["position"]["x"])), plan.Y(float(comps["position"]["y"])) + plan.feet, drawn.pop("iw")
        return [{"img": drawn["img"], "x": round(x - w / 2, 2), "y": round(y - drawn["ih"], 2), "iw": w, "ih": drawn["ih"], "who": alias}]
    if kind not in BODIES and (drawn := look(alias, comps, plan) if "picture" in comps else None):  # a drawn thing fills its ground from its near edge up
        x, y, w = plan.X(float(comps["position"]["x"])), plan.Y(footprint(comps)[1], float(comps["position"].get("z") or 0)), drawn["iw"]
        return [{"img": drawn["img"], "x": round(x - w / 2, 2), "y": round(y - drawn["ih"], 2), "iw": w, "ih": drawn["ih"], "thing": 1}]
    if kind in BODIES and "sprite" in comps:  # a body stands with its sprite centred over its position
        sp, p = sprite_image(comps["sprite"]), comps["position"]
        return [{"img": png_uri(sp), "x": round(plan.X(float(p["x"])) - sp.width // 2, 1),
                 "y": round(plan.Y(float(p["y"])) - sp.height // 2, 1), "iw": sp.width, "ih": sp.height, "who": alias}]
    fp = footprint(comps)
    if small_round(comps):
        w, n, e, s = small_rect(plan, comps)
        return [poly([v for k in range(12) for v in ((w + e) / 2 + (e - w) / 2 * math.cos(k * math.pi / 6), (n + s) / 2 + (s - n) / 2 * math.sin(k * math.pi / 6))], STONE[3], INK)]
    z0 = float(comps["position"].get("z") or 0)
    h = float((comps.get("dimensions") or {}).get("z") or 0)
    w, s, e, n = fp
    if kind == "tablet" and "sprite" in comps:  # one with its own picture: that is its south face, and all that is drawn
        x, y = plan.X(w), plan.Y(s, z0 + h)
        return [{"img": png_uri(sprite_image(comps["sprite"])), "x": round(x, 1), "y": round(y, 1), "iw": round(plan.X(e) - x, 1), "ih": round(plan.Y(s, z0) - y, 1)}]
    if kind == "tablet":  # the great tablet: its south face, an engraved frame, and its top
        out = plan.box(fp, z0, h, STONE[2], STONE[3])
        m = 6.0
        out.append(poly([plan.X(w + m), plan.Y(s, m), plan.X(e - m), plan.Y(s, m), plan.X(e - m), plan.Y(s, h - m),
                         plan.X(w + m), plan.Y(s, h - m), plan.X(w + m), plan.Y(s, m)], None, STONE[4], 3))
        return out
    if kind == "floor":
        return floor_layer(plan, fp, z0, h)
    if kind == "stair":
        return stair_layer(plan, fp, z0, h)
    if kind == "towers":
        return []  # drawn tablet by tablet
    if kind == "tower":
        t = tablets.get(alias.removeprefix("towers_").replace("_", "-"))
        proud = (w, s, e, min(n, s + 2.0))  # only the part standing out of its recess in the great tablet shows
        r = .6  # the recess's shadow around it on the great tablet's face
        out = [poly([plan.X(w - r), plan.Y(s + 2, z0), plan.X(e + r), plan.Y(s + 2, z0), plan.X(e + r), plan.Y(s + 2, z0 + h + r),
                     plan.X(w - r), plan.Y(s + 2, z0 + h + r)], STONE[5])]
        out += plan.box(proud, z0, h, STONE[0], STONE[1])
        if t:
            for tier in t["tiers"][1:]:  # a plate line at the foot of each upper tier
                out.append(poly([plan.X(w), plan.Y(s, t["z"] + tier["z"]), plan.X(e), plan.Y(s, t["z"] + tier["z"])], None, STONE[3], 3))
            for sp in t["spires"]:  # each file's spire carved in the face, the outline of its text from the top down
                x, top, step = sp["x"], sp["z"] + sp["h"], sp["h"] / len(sp["shape"])
                pts = [plan.X(x), plan.Y(s, top)]
                for k, sw in enumerate(sp["shape"]):
                    pts += [plan.X(x + max(sw, .05)), plan.Y(s, top - k * step), plan.X(x + max(sw, .05)), plan.Y(s, top - (k + 1) * step)]
                pts += [plan.X(x), plan.Y(s, sp["z"])]
                out.append(poly(pts, STONE[4] if "/tests/" not in "/" + sp["f"].split("/", 1)[1] else STONE[5]))
        return out
    if alias.endswith("_thread"):
        return [poly([plan.X((w + e) / 2), plan.Y(s), plan.X((w + e) / 2), plan.Y(n)], None, GOLD, 2)]
    if kind == "place" and h <= .1:  # flat grounds: a path, the reading ground, the salvage yard
        if "salvage" in alias:
            out = [poly(plan.box(fp, 0, 0, "#c09473", "#c09473")[0]["p"], "#c09473", "#7a4841")]
            rnd = random.Random(alias)
            for _ in range(9):  # stacks of old beams and worn things, kept by kind
                cx, cy, bw, bd = rnd.uniform(w + 1.5, e - 1.5), rnd.uniform(s + 1.5, n - 1.5), rnd.uniform(1, 2.2), rnd.uniform(.5, 1)
                out += plan.box((cx - bw / 2, cy - bd / 2, cx + bw / 2, cy + bd / 2), 0, rnd.uniform(.3, .9), rnd.choice(["#be772b", "#7a4841", "#d7b594"]), "#4d2b32")
            return out
        if "reading" in alias:
            r = (e - w) / 2 - 2
            ring = [v for k in range(40) for v in (plan.X((w + e) / 2 + r * math.cos(k * .157)), plan.Y((s + n) / 2 + r * math.sin(k * .157)))]
            return [poly(plan.box(fp, 0, 0, STONE[1], STONE[1])[0]["p"], STONE[1], STONE[2]), poly(ring, None, STONE[2], 2)]
        ground = comps["sprite"]["palette"].split()[0].split("=")[1] if "sprite" in comps else STONE[1]  # bare earth, say
        return [poly(plan.box(fp, 0, 0, ground, ground)[0]["p"], ground, None)]
    if kind == "water":  # its surface alone, in its own colour
        return [poly(plan.box(fp, z0 + h, 0, "", "")[0]["p"], comps["sprite"]["palette"].split()[0].split("=")[1] if "sprite" in comps else "#4f8fba", None)]
    if alias.endswith("_tree"):
        return tree_layer(plan, fp, z0, h)
    if "slate" in alias:
        return slate_layer(plan, fp, z0, h)
    sprite = comps.get("sprite")
    colours = [c.split("=")[1] for c in sorted(sprite["palette"].split())] if sprite else [STONE[1]]
    return plan.box(fp, z0, h, colours[0], colours[1] if len(colours) == 2 and len(sprite["pixels"]) == 1 else STONE[3])  # a plain box: its top, its side


def textured(plan: Plan, comps: dict, shapes: list[dict]) -> list[dict]:
    """An entity's shapes with its `texture`, if it has one, over each filled one: which image, and how large one repeat of it is on the map.

    A face that looks up is foreshortened as the ground is, the south face
    under it as heights are; the last of `Plan.box`'s shapes is the top.

    Components
    ----------
    - how: How do ground, sea and boards get a drawn surface instead of one flat colour?
    - how_parent: scripts.build_world_viewer.shape_layer
    """
    row = comps.get("texture")
    if not row or not (tile := texture_tile(row["file"])):
        return shapes
    key, wide = f"tex:{row['file']}", float(row["width"])
    plan.pics.setdefault(key, webp_uri(tile))
    tall = wide * tile.height / tile.width
    return [d | {"tx": key, "tw": round(wide * plan.ppm, 2), "th": round(tall * (plan.ppm * plan.k if d is shapes[-1] else plan.tilt), 2)} if d.get("f") else d for d in shapes]


def placed_after(comps: dict, place: dict) -> bool:
    """Whether an entity's position was recorded later than its place's, so the place's hand-drawn art can't show it.

    Components
    ----------
    - how: How does the map tell what a place's hand-drawn art already pictures from what was put there later?
    - how_parent: scripts.build_world_viewer.build
    """
    return float(comps["position"].get("time") or 0) > float(place["position"].get("time") or 0)


def tree_layer(plan: Plan, fp: tuple, z0: float, h: float) -> list[dict]:
    """Draw a tree: a pale grey trunk up the middle of its footprint and a round green crown over its top part.

    Components
    ----------
    - how: How is a tree drawn from its footprint (the crown's spread) and its height?
    - how_parent: scripts.build_world_viewer.shape_layer
    """
    w, s, e, n = fp
    cx, cy, r = (w + e) / 2, (s + n) / 2, (e - w) / 2
    out = plan.box((cx - .2, cy - .2, cx + .2, cy + .2), z0, h * .75, STONE[0], STONE[2])
    zc = z0 + h - min(r, h / 2) * .6  # the crown's middle, below the top
    ring = [v for k in range(32) for v in (plan.X(cx + r * math.cos(k * math.pi / 16)),
                                           plan.Y(cy, zc) - r * plan.ppm * .75 * math.sin(k * math.pi / 16))]
    return out + [poly(ring, LEAF, INK)]


def slate_layer(plan: Plan, fp: tuple, z0: float, h: float) -> list[dict]:
    """Draw slates hung on a wall: a dark band at least 0.25 m thick (a wall-face panel is otherwise a hairline seen from above), chalk lines between its columns.

    Components
    ----------
    - how: How are slates hung on a wall face kept visible in a view that looks north from above?
    - how_parent: scripts.build_world_viewer.shape_layer
    """
    w, s, e, n = fp
    if e - w < .25:
        e = w + .25
    out = plan.box((w, s, e, n), z0, h, SLATE, SLATE)
    cols = 6 if n - s > e - w else 1
    for k in range(1, cols):
        y = s + (n - s) * k / cols
        out.append(poly([plan.X(w), plan.Y(y, z0 + h), plan.X(e), plan.Y(y, z0 + h)], None, STONE[0], 1))
    return out


def floor_layer(plan: Plan, fp: tuple, z0: float, h: float) -> list[dict]:
    """Draw a walkable floor: a stone gallery slab, its top a ledge, with a parapet along its open south edge.

    Components
    ----------
    - how: How is a walkable ledge along a tier drawn to read as a floor?
    - how_parent: scripts.build_world_viewer.shape_layer
    """
    w, s, e, n = fp
    out = plan.box(fp, z0, h, STONE[0], STONE[3])
    out += plan.box((w, s, e, s + .3), z0 + h, 1.1, STONE[1], STONE[2])
    return out


def stair_layer(plan: Plan, fp: tuple, z0: float, h: float) -> list[dict]:
    """Draw a switchback stair: its stairwell's face crossed by flights of 16 steps, turning every 2.88 m.

    Components
    ----------
    - how: How is a stair between floors drawn at the steps' own scale?
    - how_parent: scripts.build_world_viewer.shape_layer
    """
    w, s, e, n = fp
    out = plan.box(fp, z0, h, STONE[1], STONE[3])
    flight, land = 2.88, 1.5
    for k in range(int(h // flight)):
        a, b = (w + land, e - land) if k % 2 == 0 else (e - land, w + land)
        zz = z0 + k * flight
        out.append(poly([plan.X(a), plan.Y(s, zz), plan.X(b), plan.Y(s, zz + flight)], None, STONE[5], 2))
    return out


def retired(comps: dict) -> bool:
    """Return whether an entity was dropped from the world: its current dimensions row has no size.

    The registry keeps everything, so a thing that no longer stands keeps
    its last position but has its size cleared.

    Components
    ----------
    - how: How is a dropped entity kept off the map but still findable?
    - how_parent: scripts.build_world_viewer.build
    """
    dims = comps.get("dimensions")
    return isinstance(dims, dict) and all(dims.get(k) is None for k in ("x", "y", "z"))


def cleared(rows: list[dict]) -> tuple[float, dict] | None:
    """Return when an entity was dropped from the world and the last size it had, or None if it still stands or never had one.

    Components
    ----------
    - how: How does the replay still show a thing at the moments before it was cleared away?
    - how_parent: scripts.build_world_viewer.build
    """
    sizes = sorted((r["dimensions"] for r in rows if isinstance(r.get("dimensions"), dict)), key=lambda d: float(d.get("time") or 0))
    last = next((d for d in reversed(sizes) if d.get("x") is not None), None)
    if not last or sizes[-1].get("x") is not None:
        return None
    return float(sizes[-1].get("time") or 0), last


def raw_rows(directory: Path, offense: bool = False) -> dict[str, list[dict]]:
    """Return every entity's component rows, in file order, from all the EC yaml files in `directory`.

    Other characters' offense is taken out (`without_offense`), unless `offense` is set.

    Components
    ----------
    - how: How are an entity's repeated rows (involved entities, a position's history) read from a save?
    - how_parent: scripts.build_world_viewer.encounter
    """
    out: dict[str, list[dict]] = {}
    for f in sorted(directory.glob("*.yaml")):
        for alias, rows in (load_yaml(f) or {}).items():
            if isinstance(rows, list):
                out.setdefault(alias, []).extend(r for r in rows if isinstance(r, dict))
    return out if offense else without_offense(out)


def split_retracted(history: dict[str, list[dict]], save_dir: Path) -> tuple[dict[str, list[dict]], dict[str, list[dict]]]:
    """Return the history rows still in force and those retracted, as save_dir/retracted.json (written by each export) lists them.

    A row is matched on its entity, component and fields, and, among an
    entity's rows that read the same, on which one it is in file order (`n`).

    Components
    ----------
    - how: How does the viewer tell what was taken back from what still holds?
    - how_parent: scripts.build_world_viewer.timeline
    """
    listed = save_dir / "retracted.json"
    entries = json.loads(listed.read_text()) if listed.is_file() else []
    number = lambda v: int(v) if isinstance(v, float) and v.is_integer() else v
    key = lambda alias, comp, fields: (alias, comp, json.dumps({k: number(v) for k, v in fields.items()}, sort_keys=True, default=str))
    gone_keys = {(*key(e["alias"], e["component"], e["fields"]), e["n"]) for e in entries}
    if not gone_keys:
        return history, {}
    live, gone, seen = {}, {}, Counter()
    for alias, rows in history.items():
        live[alias] = []
        for row in rows:
            (comp, v), *_ = row.items()
            k = key(alias, comp, v if isinstance(v, dict) else {"value": v})
            (gone.setdefault(alias, []) if (*k, seen[k]) in gone_keys else live[alias]).append(row)
            seen[k] += 1
    return live, gone


def hold_until_teleports(track: list[list[float]], times: list[float]) -> list[list[float]]:
    """Return `track` with a point just before each teleport, so the page doesn't glide from one place to the other.

    The page draws straight lines between a track's points. A body that
    teleports stands still while it charges, so it is kept where it was
    until 1 µs before the new position.

    Components
    ----------
    - how: How does the viewer show a teleport as a jump instead of a glide?
    - how_parent: scripts.build_world_viewer.encounter
    """
    held = []
    for point in track:
        if held and any(abs(point[0] - t) < 1e-3 for t in times):
            held.append([point[0] - 1e-6, *held[-1][1:-3], 0.0, 0.0, 0.0])
        held.append(point)
    return held


def teleports(who: str, history: dict[str, list[dict]]) -> list[float]:
    """Return when each teleport of `who` was over: the ends of their completed events named `<who>_teleport_<n>`.

    Components
    ----------
    - how: How does the viewer know which moves were teleports?
    - how_parent: scripts.build_world_viewer.hold_until_teleports
    """
    out = []
    for alias, rows in history.items():
        if "_teleport_" not in alias or not any(r.get("involved_entity") == who for r in rows):
            continue
        ev = [r["event"] for r in rows if isinstance(r.get("event"), dict) and r["event"].get("start_time") is not None]
        states = [r["event_state"] for r in rows if isinstance(r.get("event_state"), dict)]
        if ev and states and max(states, key=lambda v: float(v.get("time") or 0)).get("value") == "complete":
            out.append(float(ev[-1]["start_time"]) + float(ev[-1].get("duration") or 0))
    return out


def until(track: list[list[float]], now: float | None) -> list[list[float]]:
    """Cut a fighter's track at `now`; a walk under way ends in a point where the fighter is by then, on the straight line.

    Components
    ----------
    - how: How does the viewer show somebody mid-walk without giving away where they are going?
    - how_parent: scripts.build_world_viewer.encounter
    """
    if now is None or not track or track[-1][0] <= now + 1e-3:
        return track
    past = [p for p in track if p[0] <= now + 1e-3]
    if past and past[-1][0] < now:
        a, b = past[-1], track[len(past)]
        u = (now - a[0]) / (b[0] - a[0])
        past.append([now, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u, *a[3:]])
    return past


# World time from which using magic shows (docs/combat/rules.md); what others cast before it was hidden, and stays so.
MAGIC_SHOWS_FROM = 637.7555


def casting(who: str, history: dict[str, list[dict]]) -> list[list[float]]:
    """Return the [start, end] of each time `who` casts or channels magic: its events named for a teleport, a cast, a rise or a flight.

    One that was broken off ends when it was marked interrupted.

    Components
    ----------
    - how: How does the viewer know when someone is using magic?
    - how_parent: scripts.build_world_viewer.encounter
    """
    spans = []
    for alias, rows in history.items():
        if not re.search(r"_(teleport|cast|flight)_\d+$|_rise$", alias) or not any(r.get("involved_entity") == who for r in rows) or not alias.startswith(f"{who}_"):
            continue
        ev = [r["event"] for r in rows if isinstance(r.get("event"), dict) and r["event"].get("start_time") is not None]
        if ev:
            begins = float(ev[-1]["start_time"])
            broken = [float(r["event_state"]["time"]) for r in rows if isinstance(r.get("event_state"), dict) and r["event_state"].get("value") == "interrupted"]
            spans.append([begins, min([begins + float(ev[-1].get("duration") or 0), *broken])])
    return spans


def encounter(save_dir: Path, world: dict, bodies: set[str], items: list[dict], plan: Plan) -> dict | None:
    """Return the latest encounter's timeline for the page's time slider, or None if the save has none.

    An encounter is an event that other events (its check-ins) name as an
    involved entity, such as a sparring bout. Its fighters are the bodies
    it involves that have position rows recorded after it starts; their
    tracks come from the save's full history (save_dir/world_history/),
    one point per recorded position with the velocity recorded with it
    (and one just before each completed event named `<who>_teleport_<n>`),
    from the last position at or before the start to the latest recorded
    time. Each fighter's `character_energy` rows (store and binding, J) come from the
    same history, for the energy bars; the latest of either kind of row
    sets the end. Fighters are ordered by y at the start, lowest first.
    Each check-in is marked at its end time (start_time + duration).
    Each contact between fighters (their `collision` rows, one per body,
    joined on time and point of contact) becomes one hit: its time, point,
    strike energy and the damage each fighter took, for the impact icon
    and flashes.

    Components
    ----------
    - how: How does the viewer replay an encounter from its first moment to its latest?
    - how_parent: scripts.build_world_viewer.build
    """
    rows = raw_rows(save_dir / "world")
    involved = {a: [r["involved_entity"] for r in rs if isinstance(r.get("involved_entity"), str)] for a, rs in rows.items()}
    events = {a for a, c in world.items() if (c.get("object") or {}).get("type") == "event" and (c.get("event") or {}).get("start_time") is not None}
    hosts = [e for e in events if any(e in involved.get(o, []) for o in events)]
    if not hosts:
        return None
    host = max(hosts, key=lambda e: float(world[e]["event"]["start_time"]))
    start = float(world[host]["event"]["start_time"])
    # Taken-back rows are told apart before anything is blanked, since they are matched on their fields.
    # Only the times of a cast or push go in the page, up to now: never what it is or where it goes.
    magic, _ = split_retracted(raw_rows(save_dir / "world_history", offense=True), save_dir)
    history = without_offense(magic)
    now = world_now(history)  # a pause taken back hasn't happened
    fighters = []
    joined = sorted(a for a in bodies if a not in involved[host] and (
        (world[a].get("object") or {}).get("type") == "enemy" or first_placed(history.get(a, [])) > start))  # or arrived since
    for a in [*involved[host], *joined]:
        if a not in bodies or not (drawn := look(a, world[a], plan)):
            continue
        pos = {float(r["position"]["time"]): r["position"] for r in history.get(a, []) if "position" in r and r["position"].get("time") is not None}
        vel = {float(r["velocity"]["time"]): r["velocity"] for r in history.get(a, []) if "velocity" in r and r["velocity"].get("time") is not None}
        times = sorted(t for t in pos if t > start)
        if not times:
            continue
        before = [t for t in pos if t <= start]
        times = ([max(before)] if before else []) + times
        track = []
        for t in times:
            v = vel[max((tv for tv in vel if tv <= t), default=None)] if any(tv <= t for tv in vel) else {}
            track.append([max(t, start), float(pos[t]["x"]), float(pos[t]["y"]),
                          float(v.get("x") or 0), float(v.get("y") or 0), float(v.get("z") or 0)])
        track = hold_until_teleports(track, teleports(a, history))
        track = until(track, now)
        if not track:
            continue
        casts = sorted([t0, min(t1, now if now is not None else t1)] for t0, t1 in casting(a, magic)
                       if t1 > start and (now is None or t0 <= now + 1e-3) and (a == "player" or t0 >= MAGIC_SHOWS_FROM))
        name = next((i["name"] for i in items if i["id"] == a), a)
        # Sorted on time alone: rows tied on time keep the export's write order, so the later (corrected) one wins.
        energy = sorted(([float(r["character_energy"]["time"]), None if (s := r["character_energy"].get("store")) is None else float(s), float(r["character_energy"]["binding"])]
                         for r in history.get(a, []) if "character_energy" in r and r["character_energy"].get("time") is not None
                         and (now is None or float(r["character_energy"]["time"]) <= now + 1e-3)),
                        key=lambda r: r[0])
        mass = float((world[a].get("mass") or {}).get("value") or 75)
        fighters.append({"id": a, "name": name, "mass": mass, **drawn, "track": track, "casts": casts,
                         "from": 0.0 if before else track[0][0],  # not in the world before this
                         **({"gone": gone[0]} if (gone := cleared(history.get(a, []))) else {}),  # nor from this on
                         "energy": [[max(t, start), st, b] for k, (t, st, b) in enumerate(energy)
                                    if t > start or k + 1 == len(energy) or energy[k + 1][0] > start]})
    if not fighters:
        return None
    # The fighter further south (lower y at the start) is drawn on the left of the energy bars.
    fighters.sort(key=lambda f: f["track"][0][2])
    end = max(max(f["track"][-1][0], f["energy"][-1][0] if f["energy"] else start) for f in fighters)
    checks = []
    for e in sorted(events):
        if host not in involved.get(e, []):
            continue
        ev = world[e]["event"]
        t = float(ev["start_time"]) + float(ev.get("duration") or 0)
        who = [f["name"] for f in fighters if f["id"] in involved[e]]
        if start <= t <= end + 1e-9:
            checks.append({"t": round(t, 6), "who": who, "state": (world[e].get("event_state") or {}).get("value")})
    hits: dict[tuple, dict] = {}
    for f in fighters:
        for r in history.get(f["id"], []):
            c = r.get("collision")
            if not isinstance(c, dict) or c.get("time") is None or not start <= float(c["time"]) <= end + 1e-9:
                continue
            key = tuple(round(float(c.get(k) or 0), 4 if k == "time" else 3) for k in ("time", "x", "y", "z"))
            h = hits.setdefault(key, {"t": key[0], "x": key[1], "y": key[2], "z": key[3], "energy": 0.0, "dmg": {}})
            h["energy"] = max(h["energy"], float(c.get("energy") or 0))
            h["dmg"][f["id"]] = float(c.get("damage") or 0)
    ground = next((a for a in involved[host] if (world.get(a, {}).get("object") or {}).get("type") == "place"), None)
    return {"id": host, "start": start, "end": end, "ground": ground, "fighters": fighters, "checks": checks,
            "hits": [hits[k] for k in sorted(hits)]}


# What a page says and looks like unless its save's viewer.yaml sets it otherwise: the first world's.
PAGE = {"title": "Relere", "about": "the gods' home", "background": "#fff"}


def settings(save_dir: Path) -> dict[str, str]:
    """Return the save's viewer settings by key: the `config` rows in save_dir/viewer.yaml, the last of each winning.

    Components
    ----------
    - how: How does each world's page get its own title and look?
    - how_parent: scripts.build_world_viewer.build
    """
    f = Path(save_dir) / "viewer.yaml"
    rows = (load_yaml(f) or {}).get("world_viewer", []) if f.is_file() else []
    return {r["config"]["key"]: r["config"]["value"] for r in rows if r.get("config")}


def story_pictures(save_dir: Path, story: list[dict], ref: float | None = None) -> None:
    """Add to each passage of `story` the pictures of its moments: the `story_picture` rows in save_dir/viewer.yaml.

    A passage tells what happened up to its time, so a picture goes to the
    first passage at its moment or later. One from before `ref` shows nowhere.

    Components
    ----------
    - how: How do pictures get into the told story where they belong?
    - how_parent: scripts.build_world_viewer.timeline
    """
    f = Path(save_dir) / "viewer.yaml"
    rows = [r["story_picture"] for rs in (load_yaml(f) or {}).values() for r in rs if r.get("story_picture")] if f.is_file() else []
    made = load_yaml(ROOT / "data" / "assets" / "catalog.yaml") if rows else {}
    for p in sorted(rows, key=lambda p: float(p["time"])):
        t = float(p["time"])
        if (passage := next((s for s in story if s["t"] >= t - 1e-4), None)) and (ref is None or t >= ref):
            img = Image.open(ROOT / next(r["asset"]["file"] for r in made[p["asset"]] if "asset" in r)).convert("RGB")
            img.thumbnail((1920, 1920), Image.LANCZOS)
            passage.setdefault("pics", []).append({"src": webp_uri(img), "alt": p["alt"], "w": img.width, "h": img.height})


def mark_unseen(story: list[dict], player: list[dict], begin: float = float("-inf")) -> None:
    """Mark the passages of `story` that the player's character wasn't there for: its body was out of the world all through them.

    A body that leaves has its size cleared, and gets it back on return. A
    passage tells what happened since the one before it (the first, since `begin`).

    Components
    ----------
    - how: How does the story tell apart what the player's character witnessed?
    - how_parent: scripts.build_world_viewer.timeline
    """
    sizes = sorted((float(r["dimensions"].get("time") or 0), r["dimensions"].get("x") is not None) for r in player if isinstance(r.get("dimensions"), dict))
    for passage in story:
        here = next((there for t, there in reversed(sizes) if t <= begin), True)
        if not here and not any(there for t, there in sizes if begin < t <= passage["t"]):
            passage["unseen"] = True
        begin = passage["t"]


def reference_time(save_dir: Path) -> float | None:
    """Return the world time the page starts from: the `reference_time` setting, or None for all of it.

    Components
    ----------
    - how: How is the earliest moment the viewer shows chosen?
    - how_parent: scripts.build_world_viewer.build
    """
    value = settings(save_dir).get("reference_time")
    return None if value is None else float(value)


def encounter_since(enc: dict, ref: float) -> dict:
    """Return the encounter begun at `ref`: everyone enters where they were then, and its clock counts from there.

    Components
    ----------
    - how: How does the replay begin partway through an encounter?
    - how_parent: scripts.build_world_viewer.reference_time
    """
    ref = max(enc["start"], ref)

    def latest(rows: list[list], walk: bool = False) -> list[list]:
        rows = rows[max((i for i, r in enumerate(rows) if r[0] <= ref), default=0):]
        if not rows or rows[0][0] >= ref:
            return rows
        first = [ref, *rows[0][1:]]
        if walk and len(rows) > 1:  # between two places the page walks a fighter evenly
            u = (ref - rows[0][0]) / (rows[1][0] - rows[0][0])
            first[1:3] = [a + (b - a) * u for a, b in zip(rows[0][1:3], rows[1][1:3])]
        return [first, *rows[1:]]

    fighters = [f | {"track": latest(f["track"], True), "energy": latest(f["energy"]), "casts": [[max(a, ref), b] for a, b in f["casts"] if b > ref]}
                for f in enc["fighters"]]
    return enc | {"start": ref, "end": max(enc["end"], ref), "fighters": fighters,
                  "checks": [c for c in enc["checks"] if c["t"] >= ref], "hits": [h for h in enc["hits"] if h["t"] >= ref]}


def history_since(history: dict[str, list[dict]], ref: float, current: list[str]) -> dict[str, list[dict]]:
    """Return the rows from `ref` on, with what still held then: untimed rows, and the latest earlier row of each `current` type.

    Events over before `ref` go entirely, with their outcomes.

    Components
    ----------
    - how: What does the viewer still know of the time before its first moment?
    - how_parent: scripts.build_world_viewer.reference_time
    """
    when = lambda c, v: (v.get("start_time") if c in ("speech", "event") else v.get("time")) if isinstance(v, dict) else None
    out = {}
    for alias, rows in history.items():
        ev = [r["event"] for r in rows if isinstance(r.get("event"), dict) and r["event"].get("start_time") is not None]
        if ev and float(ev[-1]["start_time"]) < ref and float(ev[-1]["start_time"]) + float(ev[-1].get("duration") or 0) <= ref + 1e-6:
            continue
        before = {}  # each current-value type's latest row before ref
        for r in rows:
            for c, v in r.items():
                if (t := when(c, v)) is not None and float(t) <= ref and c in current and float(t) >= float(when(c, before[c][c]) if c in before else t):
                    before[c] = r
        out[alias] = [r for r in rows if all((t := when(c, v)) is None or float(t) >= ref or c == "event" or before.get(c) is r for c, v in r.items())]
    return out


def energy_rows(history: dict[str, list[dict]]) -> dict[str, list[list]]:
    """Return each entity's `character_energy` rows as [time, store, binding, capacity], sorted on time.

    A row with no time sorts first (it holds from the start); a missing
    store or binding is None (a thing that only has binding energy), and
    capacity is the row's own `capacity` field if it records one, else
    None (the page then takes the highest store recorded so far as the cap).
    Rows tied on time keep the export's write order, so the later
    (corrected) one wins.

    Components
    ----------
    - how: How does the scene show the player's and the selected target's energy at the slider's time?
    - how_parent: scripts.build_world_viewer.build
    """
    num = lambda v: None if v is None else float(v)
    out = {}
    for a, rs in history.items():
        rows = [[num(c.get("time")), num(c.get("store")), num(c.get("binding")), num(c.get("capacity"))]
                for r in rs if isinstance(c := r.get("character_energy"), dict)]
        if rows:
            out[a] = sorted(rows, key=lambda r: -1e18 if r[0] is None else r[0])
    return out


def equipment_rows(history: dict[str, list[dict]]) -> dict[str, list[list]]:
    """Return each entity's `equipment` rows as [time, distance, equipped_to], sorted on time.

    A row with no time sorts first (it holds from the start). Rows tied on
    time keep the export's write order, so the later (corrected) one wins.

    Components
    ----------
    - how: How does the scene show the attack distance of the weapon in hand at the slider's time?
    - how_parent: scripts.build_world_viewer.build
    """
    num = lambda v: None if v is None else float(v)
    out = {}
    for a, rs in history.items():
        rows = [[num(c.get("time")), num(c.get("distance")), c.get("equipped_to")]
                for r in rs if isinstance(c := r.get("equipment"), dict)]
        if rows:
            out[a] = sorted(rows, key=lambda r: -1e18 if r[0] is None else r[0])
    return out


def component_definitions(files: list[Path]) -> dict[str, dict]:
    """Return each component type's description and fields, by name, from component-definition files.

    Later files win. A definition is a list of rows, possibly nested under
    category keys (whose own rows sit under `data`); its name is its
    `alias` if it has one, else its key. A type with no fields of its own
    shows its parent type's.

    Components
    ----------
    - how: How does the Data tab explain a selected component type?
    - how_parent: scripts.build_world_viewer.build
    """
    out: dict[str, dict] = {}

    def read(key: str, node: object) -> None:
        """Collect the definition at `node` and any nested under it."""
        if isinstance(node, dict):
            for k, v in node.items():
                read(key if k == "data" else k, v)
        elif isinstance(node, list):
            row: dict = {}
            for r in node:
                row |= r if isinstance(r, dict) else {}
            if "description" in row:
                out[row.get("alias", key)] = {"description": row["description"], "parent": row.get("parent"), "fields": row.get("field") or {}}

    for f in files:
        read("", load_yaml(f))
    for d in out.values():
        up = out.get(d.pop("parent"))
        d["fields"] = d["fields"] or (up or {}).get("fields", {})
    return out


def world_now(history: dict[str, list[dict]]) -> float | None:
    """Return the time the world has reached: the latest event it paused on for an answer, or None if it never has.

    Components
    ----------
    - how: How does the viewer tell what has happened from what is only planned?
    - how_parent: scripts.build_world_viewer.timeline
    """
    return max((float(r["pending_resolution"]["time"]) for rs in history.values() for r in rs
                if isinstance(r.get("pending_resolution"), dict) and r["pending_resolution"].get("time") is not None), default=None)


def happened(history: dict[str, list[dict]], now: float | None) -> dict[str, list[dict]]:
    """Return the history without what lies ahead of `now`: rows stamped later, lines not begun and events not over.

    The player's own events stay, so the check-in being waited on shows.
    Others' events interrupted before they were over never showed, so they
    stay out for good, and so do the outcomes of their owners' check-ins
    meanwhile, which tell of them. The description of another's check-in is
    a note to that character alone. Interrupted check-ins may stay.

    Components
    ----------
    - how: How does the viewer keep lines not yet said and moves not yet made off the page?
    - how_parent: scripts.build_world_viewer.timeline
    """
    if now is None:
        return history
    ahead = lambda v: isinstance(v, dict) and any(isinstance(v.get(f), (int, float)) and v[f] > now + 1e-3 for f in ("time", "start_time"))
    out, hidden = {}, []  # hidden: (who, from, until) of each event kept off the page
    for alias, rows in history.items():
        ev = [r["event"] for r in rows if isinstance(r.get("event"), dict) and r["event"].get("start_time") is not None]
        begins, ends = (float(ev[-1]["start_time"]), float(ev[-1]["start_time"]) + float(ev[-1].get("duration") or 0)) if ev else (now, now)
        mine = any(r.get("involved_entity") == "player" for r in rows)
        states = [r["event_state"] for r in rows if isinstance(r.get("event_state"), dict)]
        state = max(states, key=lambda v: float(v.get("time") or 0), default={})
        cut = ev and state.get("value") == "interrupted" and "_check_in_" not in alias and float(state.get("time") or begins) < ends
        if begins <= now + 1e-3 and (mine or (ends <= now + 1e-3 and not cut)):
            out[alias] = [r for r in rows if not any(ahead(v) for v in r.values())]
        elif ev and "_check_in_" not in alias:
            until = float(state.get("time") or begins) if cut else now
            hidden += [(r["involved_entity"], begins, until) for r in rows if isinstance(r.get("involved_entity"), str)]
    for alias, rows in out.items():
        who, check_in, _ = alias.partition("_check_in_")
        if not check_in or who == "player":
            continue
        ev = [r["event"] for r in rows if isinstance(r.get("event"), dict) and r["event"].get("start_time") is not None]
        t = float(ev[-1]["start_time"]) + float(ev[-1].get("duration") or 0) if ev else None
        tells = t is not None and any(who == w and a - 1e-3 <= t <= b + 1e-3 for w, a, b in hidden)
        out[alias] = [r for r in rows if "description" not in r and not (tells and "outcome" in r)]
    return out


def on_map(plan: "Plan", point: list) -> list:
    """Turn a track's point (`moves`) into map pixels: [time, x, y, ground y, and the speed of each or None].

    Ground y is where the spot under it is, which tells what stands in front.

    Components
    ----------
    - how: How are a moving thing's recorded places put on the map?
    - how_parent: scripts.build_world_viewer.build
    """
    t, x, y, z, vx, vy, vz = point
    speed = [None] * 3 if vx is None else [vx * plan.ppm, plan.Y(vy, vz) - plan.Y(0), plan.Y(vy) - plan.Y(0)]
    return [t, *(round(v, 3) for v in (plan.X(x), plan.Y(y, z), plan.Y(y))), *(v if v is None else round(v, 3) for v in speed)]


def first_placed(rows: list[dict]) -> float:
    """Return the time of an entity's earliest recorded position, 0 if none has a time.

    Components
    ----------
    - how: How does the map leave out a thing at moments before it existed?
    - how_parent: scripts.build_world_viewer.build
    """
    return min((float(r["position"].get("time") or 0) for r in rows if isinstance(r.get("position"), dict)), default=0.0)


def moves(rows: list[dict], now: float | None = None, jumps: list[float] = ()) -> list[list]:
    """Return an entity's recorded places as [time, x, y, z, vx, vy, vz], in time order, none later than `now`.

    The velocity is the one recorded at that same time, else None each. A
    move still under way at `now` ends in a point where the thing is by
    then, so neither its goal nor its arrival is carried; so does one that
    flies on past its last row at the speed recorded there. Rows tied on time
    keep the export's write order: the later (corrected) one wins. `jumps`
    are the ends of teleports, which are no way travelled.

    Components
    ----------
    - how: How does the viewer show a thing in flight without giving away where it will land?
    - how_parent: scripts.build_world_viewer.build
    """
    at = lambda kind: {float(r[kind].get("time") or 0): [float(r[kind].get(k) or 0) for k in "xyz"] for r in rows if isinstance(r.get(kind), dict)}
    pos, vel = at("position"), at("velocity")
    track = hold_until_teleports([[t, *pos[t], *vel.get(t, [None] * 3)] for t in sorted(pos)], jumps)
    if now is None or not track:
        return track
    past = [p for p in track if p[0] <= now + 1e-3]
    if past and past[-1][0] < now and (len(past) < len(track) or any(past[-1][4:])):
        past.append([now, *place_at(track, now), None, None, None])
    return past


def place_at(track: list[list], t: float) -> list[float]:
    """Return where a thing with this track (`moves`) is at time t.

    Between two places it moves with constant acceleration, from the speed
    recorded at the first (from rest if that is 0, evenly if none is
    recorded). Two equal places are a rest, so a move needs a row where and
    when it starts. After its last place it flies on at the speed recorded
    there. The page does the first of these sums too (template.html, `moverAt`).

    Components
    ----------
    - how: How does the viewer know where a thing is between two recorded places?
    - how_parent: scripts.build_world_viewer.moves
    """
    i = max((k for k, p in enumerate(track) if p[0] <= t), default=0)
    a, b = track[i], track[i + 1] if i + 1 < len(track) else None
    if t <= a[0] or (b and a[1:4] == b[1:4]):
        return a[1:4]
    if b is None:
        return [p + (v or 0) * (t - a[0]) for p, v in zip(a[1:4], a[4:])]
    u, span = t - a[0], b[0] - a[0]
    out = []
    for k in (1, 2, 3):
        gap = b[k] - a[k]
        v = gap / span if a[k + 3] is None else a[k + 3]
        out.append(a[k] + v * u + (gap - v * span) * (u / span) ** 2)
    return out


def walk(who: str, history: dict[str, list[dict]], now: float | None) -> list[list]:
    """Return a body's track (`moves`), evenly and straight between its recorded places, as an encounter's fighters go.

    Components
    ----------
    - how: How does the map show somebody on their way outside a fight?
    - how_parent: scripts.build_world_viewer.moves
    """
    return moves([r for r in history.get(who, []) if "velocity" not in r], now, teleports(who, history))


def thing_track(comps: dict, rows: list[dict], now: float | None) -> list[list]:
    """Return a thing's track (`moves`): it glides where a velocity was recorded as it set off, and else jumps to each new place.

    Without one, somebody carried it there at a time nobody wrote down. A
    loose stone or ball is thrown, so it flies either way.

    Components
    ----------
    - how: How are homes, shrines and furniture shown where they were at each moment?
    - how_parent: scripts.build_world_viewer.moves
    """
    track = moves(rows)
    carried = [q[0] for p, q in zip(track, track[1:]) if p[4] is None and p[1:4] != q[1:4]]
    return moves(rows, now, [] if small_round(comps) else carried)


def within(inner: tuple, outer: tuple) -> bool:
    """Whether one ground rectangle (`footprint`) lies inside another.

    Components
    ----------
    - how: How is it told that a thing stands in a house?
    - how_parent: scripts.build_world_viewer.build
    """
    return outer[0] <= inner[0] and outer[1] <= inner[1] and inner[2] <= outer[2] and inner[3] <= outer[3]


def facing_view(x: float, y: float) -> str:
    """Return which view shows somebody facing x metres east and y metres north: front (south), back (north), left (west) or right (east).

    Components
    ----------
    - how: How does a direction on the ground become one of four views?
    - how_parent: scripts.build_world_viewer.turns
    """
    return ("right" if x > 0 else "left") if abs(x) >= abs(y) else "back" if y > 0 else "front"


def turns(track: list[list], rows: list[dict], now: float | None = None, ref: float | None = None) -> list[list]:
    """Return which view of a body shows from when on, as [time, view (`facing_view`)], in time order; before the first it is the front.

    Setting off somewhere turns a body that way, and it stays so after it
    stops. A recorded `facing` turns it from its own time on, until it next
    sets off, or, recorded as it sets off, all the way (somebody backing
    away). None is later than `now`, and what held at `ref` counts from then.

    Components
    ----------
    - how: How is it decided which way somebody is seen to face at each moment?
    - how_parent: scripts.build_world_viewer.build
    """
    out = [[a[0], facing_view(b[1] - a[1], b[2] - a[2])] for a, b in zip(track, track[1:])
           if b[0] - a[0] > 1e-3 and math.hypot(b[1] - a[1], b[2] - a[2]) >= WALK * (b[0] - a[0])]
    for f in (r["facing"] for r in rows if isinstance(r.get("facing"), dict)):
        t, x, y = (float(f.get(k) or 0) for k in ("time", "x", "y"))
        if (x or y) and (now is None or t <= now + 1e-3):
            out.append([t, facing_view(x, y)])
    out = [list(r) for r in sorted(dict(out).items())]  # at one time the recorded one, put in last, wins
    if ref is not None:
        out = [[ref, v] for t, v in out if t <= ref][-1:] + [r for r in out if r[0] > ref]
    return [r for k, r in enumerate(out) if k == 0 or r[1] != out[k - 1][1]]


def build(save_dir: Path, art: dict[str, tuple[Path, int, int]], tower_page: Path | None, ppm: int, angle: float) -> dict:
    """Return the whole map (drawables in drawing order, every entity's tappable rectangle and description) and the timeline.

    The timeline is what the page's slider moves through: every world time
    a history row was recorded at or a spoken line began, the conversation,
    the events, and every history row itself (compressed).

    Components
    ----------
    - how: How is a save turned into one map where every entity can be found?
    """
    world = current_components(save_dir)
    for f in sorted((save_dir / "world").glob("*.yaml")):  # descriptions and parents are often plain values, not dicts
        for alias, rows in (load_yaml(f) or {}).items():
            for row in rows if isinstance(rows, list) else []:
                for part in ("description", "parent", "drawing_layer") if isinstance(row, dict) and alias in world else ():
                    if part in row:
                        d = row[part]
                        world[alias][part] = (d if isinstance(d, dict) else {"value": d}) if part == "drawing_layer" else d.get("value") if isinstance(d, dict) else d
    kept = without_offense(split_retracted(raw_rows(save_dir / "world_history", offense=True), save_dir)[0])
    now = world_now(kept)
    for a, c in world.items():  # a move under way shows as far as it has got
        ahead = now is not None and c.get("position") and float(c["position"].get("time") or 0) > now + 1e-3
        flying = c.get("position") and any(float((c.get("velocity") or {}).get(k) or 0) for k in "xyz")
        if ahead or flying:
            if track := walk(a, kept, now) if (c.get("object") or {}).get("type") in BODIES else thing_track(c, kept.get(a, []), now):
                c["position"] = dict(zip(("time", "x", "y", "z"), track[-1][:4]))
            else:
                del c["position"]
    tablets = layout(tower_data(tower_page)) if tower_page else {}
    gods = {a for a, c in world.items() if (c.get("object") or {}).get("type") == "god"}
    bodies = {a for a, c in world.items() if (c.get("object") or {}).get("type") in BODIES}
    walks = {a: walk(a, kept, now) for a in bodies}
    walked = {a for a, track in walks.items() if any(p[1:4] != q[1:4] for p, q in zip(track, track[1:]))}
    held = lambda c: bool((c.get("equipment") or {}).get("equipped_to"))  # it is with whoever holds it, not where it was picked up
    ref = reference_time(save_dir)
    # What was cleared away during the replay is still there before that: with its last size, and the time it goes.
    gone = {a: g for a, c in world.items() if c.get("position") and retired(c) and (g := cleared(kept.get(a, []))) and g[0] > (ref or 0)}
    placed = {a: c | {"dimensions": gone[a][1]} if a in gone else c for a, c in world.items()
              if c.get("position") and (a in gone or not retired(c)) and not held(c)}
    fps = {a: footprint(c) for a, c in placed.items()}
    tops = {a: float(c["position"].get("z") or 0) + float((c.get("dimensions") or {}).get("z") or 0) for a, c in placed.items()}
    west, east = min(f[0] for f in fps.values()) - 6, max(f[2] for f in fps.values()) + 6
    plan = Plan(west, 0, ppm, angle)
    if (standing := bodies & placed.keys()) and all(picture_views(world[a]) for a in standing):
        plan.feet = 0.0  # drawn figures stand on their spots; beside a pixel sprite they stand as low as it does
    north = max(fps[a][3] + tops[a] * plan.tilt / (ppm * plan.k) for a in fps) + 6  # tall things rise up the picture past their north edge
    south = min(f[1] for f in fps.values()) - 6
    plan.north = north
    layers = {a: drawing_layer(a, world) for a in placed}
    inside = {}  # each entity that a hand-drawn place already pictures, and that place
    for p in art:
        w, s, e, n = fps[p]
        for a, f in fps.items():
            if a != p and a not in art and w <= (f[0] + f[2]) / 2 <= e and s <= (f[1] + f[3]) / 2 <= n:
                if a in walked or (a not in bodies and placed_after(placed[a], placed[p])):
                    continue  # it comes and goes, or was put there after the place was drawn, so isn't in its art: drawn by itself
                if a in bodies and layers[a] != layers[p] and ("sprite" in world[a] or "picture" in world[a]):
                    continue  # it stands in another layer than the art
                inside[a] = p
    items0 = [{"id": a, **describe(a, c, gods)} for a, c in world.items()]
    enc = encounter(save_dir, world, bodies, items0, plan)
    if enc and ref is not None:
        enc = encounter_since(enc, ref)
    moving = {f["id"] for f in enc["fighters"]} if enc else set()  # drawn by the page at the slider's time
    drawn = [a for a in placed if a not in inside and a not in moving]
    pictured = {a: t for a in drawn if a not in bodies and (t := float((placed[a].get("picture") or {}).get("time") or 0)) > max(ref or 0, first_placed(kept.get(a, [])))}  # drawn once it was finished
    flat = lambda a: tops[a] <= .1 and placed[a].get("dimensions") and not small_round(placed[a])
    z0s = {a: float(placed[a]["position"].get("z") or 0) for a in drawn}
    for f in enc["fighters"] if enc else []:
        f["l"] = layers.get(f["id"], 1)
    under = lambda a: [fps[b][1] for b in drawn if b != a and layers[b] == layers[a] and .1 < tops[b] and abs(tops[b] - z0s[a]) < .01  # what it stands on, a teapot's table
                       and fps[b][0] <= (fps[a][0] + fps[a][2]) / 2 <= fps[b][2] and fps[b][1] <= (fps[a][1] + fps[a][3]) / 2 <= fps[b][3]]
    order = sorted(drawn, key=lambda a: (layers[a], not flat(a), -min([fps[a][1], *under(a)]), z0s[a]))  # flat grounds first, then north to south, hung things last, each layer over the one below
    # What the page moves with the slider: whoever walks, and every thing that has been elsewhere since the page's start. Drawn at its last place, and shifted from there.
    tracks = {a: walks[a] if a in walked else thing_track(placed[a], kept.get(a, []), now) for a in drawn if a in walked or a not in bodies}
    since = enc["start"] if enc else ref or 0
    movers = {a: [on_map(plan, p) for p in track] for a, track in tracks.items() if a not in art and track and (
        a in walked or (enc and small_round(placed[a])) or any(p[1:4] != q[1:4] and q[0] > since for p, q in zip(track, track[1:])))}
    ground = lambda a, t: footprint(placed[a] | {"position": dict(zip("xyz", place_at(tracks[a], t)))})
    moments = {a: [p[0] for p in tracks[a]] if a in movers else [] for a in tracks}
    # Whether a thing ever stands in a house; the page tells when (`hidden`).
    indoors = lambda a: any(within(fps[a], fps[h]) or any(within(ground(a, t), ground(h, t)) for t in {*moments[a], *moments[h]}) for h in pictured)
    foot = lambda a: {"foot": [round(v, 1) for v in (plan.X(fps[a][0]), plan.Y(fps[a][3]), plan.X(fps[a][2]), plan.Y(fps[a][1]))]}
    scene, begun = [], []
    for a in order:
        if a in art:
            scene += [d | {"l": layers[a]} for d in place_layer(plan, a, fps[a], art[a], [m for m, p in inside.items() if p == a and m not in moving], bodies, world)]
        else:
            shapes = textured(plan, placed[a], shape_layer(plan, a, placed[a], tablets))
            if a in pictured:  # its plain shape until its picture
                sizes = [r["dimensions"] for r in kept.get(a, []) if "dimensions" in r and float(r["dimensions"].get("time") or 0) < pictured[a]]
                size = max(sizes, key=lambda d: float(d.get("time") or 0), default=placed[a].get("dimensions"))
                bare = textured(plan, placed[a], shape_layer(plan, a, {k: v for k, v in placed[a].items() if k != "picture"} | {"dimensions": size}, tablets))
                shapes = [d | {"t0": pictured[a], "house": a, **foot(a)} for d in shapes]
                begun += [d | {"t0": first_placed(kept.get(a, [])), "t1": pictured[a], **({"m": a} if a in movers else {})} for d in bare]
            elif (whole := placed[a].get("parent")) in pictured:  # its whole's picture shows it from then on
                shapes = [d | {"t0": first_placed(kept.get(a, [])), "t1": pictured[whole]} for d in shapes]
            elif (born := first_placed(kept.get(a, []))) > (0 if a in walked else ref or 0):
                shapes = [d | {"t0": born} for d in shapes]  # the page draws it from then on
            if a in movers:
                shapes = [d | {"m": a} for d in shapes]
            if a not in bodies and a not in pictured and placed[a].get("parent") not in pictured and not flat(a) and indoors(a):
                shapes = [d | foot(a) for d in shapes]  # in a house that is up, it is seen only while somebody is in there
            if a in gone:
                shapes = [d | {"t1": gone[a][0]} for d in shapes]  # and until then
            if shapes and not enc and not flat(a):  # the ground it stands on, for the page to draw somebody walking behind it first
                g = round(plan.Y(float(placed[a]["position"]["y"]) if a in bodies else min([fps[a][1], *under(a)])), 1)
                shapes = [d | {"g": g} if k == 0 or a in movers else d for k, d in enumerate(shapes)]
            scene += [d | {"l": layers[a]} for d in shapes]
    level = next((i for i, d in enumerate(scene) if d["l"] > 0 or d["l"] == 0 and "g" in d), len(scene))
    scene[level:level] = [d | {"l": 0} for d in begun]  # what was begun lies on the ground, under all that stands
    items = []
    for a, c in placed.items():
        z0 = float(c["position"].get("z") or 0)
        if a in bodies and (drawn := look(a, c, plan)):
            x, y, w, h = plan.X(float(c["position"]["x"])), plan.Y(float(c["position"]["y"])), drawn["iw"], drawn["ih"]
            foot = y + drawn.get("feet", h / 2)
            rect = [round(v, 1) for v in (x - w / 2, foot - h, x + w / 2, foot)]
        elif small_round(c):
            rect = [round(v, 1) for v in small_rect(plan, c)]
        else:
            rect = plan.rect(fps[a], z0, tops[a] - z0)
        kind = (c.get("object") or {}).get("type")
        item = {"id": a, "rect": rect, "kind": kind, "thin": a.endswith("_thread"),
                "pos": [float(c["position"]["x"]), float(c["position"]["y"])], **describe(a, c, gods), **({"gone": gone[a][0]} if a in gone else {})}
        if a in bodies and (sides := turnaround(a, c, plan)):  # shown in its card
            item["views"] = sides
            if had := looks(a, kept.get(a, []), c, plan, now, ref):
                item["looks"] = had  # which picture the map shows, from when on
            if ways := turns(walks[a], kept.get(a, []), now, ref):
                item["turns"] = ways  # which of them the map shows, from when on
        items.append(item)
    for a, c in world.items():  # things with no place on the map can still be found and read
        if a not in placed and (c.get("object") or {}).get("type") not in (None, "event", "player"):
            items.append({"id": a, "rect": None, "kind": (c.get("object") or {}).get("type"), **describe(a, c, gods)})
    items.sort(key=lambda i: i["name"])
    used = {t for rs in kept.values() for r in rs for t in r}
    here = bodies & placed.keys() - gone.keys()
    followed = "player" if "player" in world and ("player" in here or not here) else min(here, default=None)  # whom the scene keeps in the middle
    around = maps(kept, settings(save_dir).get("map"), moves(kept.get(followed, []), now))
    return {**({"maps": around} if around else {}), **{k: settings(save_dir).get(k, v) for k, v in PAGE.items()}, "follow": followed, "w": round(plan.X(east)), "h": round(plan.Y(south)), "ppm": ppm, "scene": scene, "items": items, "pics": plan.pics,
            "movers": movers, "plan": {"west": west, "north": north, "tilt": round(plan.tilt, 4), "k": round(plan.k, 4)}, "encounter": enc,
            "energy": energy_rows(kept), "equipment": equipment_rows(kept),
            "definitions": {t: d for t, d in component_definitions(DEFINITIONS).items() if t in used}, **timeline(save_dir, world, items0, enc, ref)}


def timeline(save_dir: Path, world: dict, items: list[dict], enc: dict | None, ref: float | None = None) -> dict:
    """Return the slider's key times, the conversation by thread, the events, the compressed history rows, the narration, the current-value types, the debug log and the workflow it is read against.

    Every line is in one thread, the encounter's ground ("Sparring ground"),
    until lines record their topic; a thread is just an id and a name, so
    per-topic threads only need each line's `thread` set. Whispers show
    only when the player sends or receives them (player_view). Retracted
    lines, events and rows are carried too, marked, for the page to grey
    out; they set no key time and are no part of the state at any time.
    With `ref`, nothing from before that time shows (history_since).

    Components
    ----------
    - how: How does the viewer step through a save's history, its conversation and its events?
    - how_parent: scripts.build_world_viewer.build
    """
    raw = raw_rows(save_dir / "world_history", offense=True)
    whole = split_retracted(raw, save_dir)
    blanked = [without_offense(part) for part in whole]
    now = world_now(blanked[0])  # a pause taken back hasn't happened
    history, gone = ({a: [r for r in rs if not any(kept_from_player(a, c, v) for c, v in r.items())] for a, rs in happened(part, now).items()}
                     for part in blanked)
    collapse = current_value_types(raw_rows(save_dir / "world"), history)
    if ref is not None:
        history, gone = history_since(history, ref, collapse), history_since(gone, ref, [])
    places = {id(r): i for i, r in enumerate(r for part in (history, gone) for rs in part.values() for r in rs)}  # as registry_log lists them
    shown = {id(f): places[id(b)] for full, part in zip(whole, blanked) for a, rs in part.items() for f, b in zip(full[a], rs) if id(b) in places and f == b}
    names = {i["id"]: i["name"] for i in items}
    start = enc["start"] if enc else 0.0
    ground = (enc or {}).get("ground") or "conversation"
    speakers = {a: names[a] for a, c in world.items() if (c.get("object") or {}).get("type") in BODIES and c["object"]["type"] != "enemy" and a in names}
    spoke = ref is None or any("speech" in r for rs in history.values() for r in rs)
    chat = player_view(chat_lines(history, world, speakers, start), speakers) if spoke else []
    said = {a: spoken for a, rs in gone.items() if (spoken := [r for r in rs if "speech" in r])}
    taken_back = player_view(chat_lines(said, world, speakers, start), speakers) if said else []
    keys = {round(float(v["time"]), 4) for rs in history.values() for r in rs for v in r.values() if isinstance(v, dict) and v.get("time") is not None}
    keys |= {round(c["t"], 4) for c in chat}
    chat = sorted(chat + [line | {"retracted": True} for line in taken_back], key=lambda c: c["t"])
    for line in chat:
        line["thread"] = ground
    told = sorted((r["narration"] for rs in history.values() for r in rs if isinstance(r.get("narration"), dict)),
                  key=lambda n: (float(n["time"]), int(n.get("revision") or 0)))
    story = [{"t": t, "text": text} for t, text in {float(n["time"]): str(n["text"]) for n in told}.items()]  # a passage's last edit
    mark_unseen(story, history.get("player", []), *([ref] if ref is not None else []))
    story_pictures(save_dir, story, ref)
    events = []
    timed = lambda rs: any(isinstance(r.get("event"), dict) and r["event"].get("start_time") is not None for r in rs)
    dropped = {a: rs for a, rs in gone.items() if timed(rs) and not timed(history.get(a, []))}
    for a, rs in [*history.items(), *dropped.items()]:
        ev = [r["event"] for r in rs if isinstance(r.get("event"), dict) and r["event"].get("start_time") is not None]
        if ev:
            m = re.match(r"(.+)_check_in_(\d+)$", a)
            label = f"{names.get(m.group(1), m.group(1).capitalize())}'s check-in {m.group(2)}" if m else names.get(a, a.replace("_", " ").capitalize())
            events.append({"id": a, "t": float(ev[-1]["start_time"]), "dur": float(ev[-1].get("duration") or 0), "label": label,
                           **({"retracted": True} if a in dropped else {})})
    last = max(keys, default=0.0)  # a long event (a four-hour morning) shouldn't stretch the slider past the record
    keys |= {round(e["t"] + e["dur"], 4) for e in events if not e.get("retracted") and e["t"] + e["dur"] <= last}
    if now is not None:  # the slider ends where the world has got to
        keys = {k for k in keys if k < now} | {round(now, 4)}
    if ref is not None:
        keys = {k for k in keys if k > ref} | {round(ref, 4)}
    events.sort(key=lambda e: (e["t"] + e["dur"], e["id"]))
    return {"keys": sorted(keys), "chat": chat, "story": story, "threads": [{"id": ground, "name": names.get(ground, "Conversation")}],
            "events": events, "log": registry_log(history, gone), "debug": debug_view(save_dir, raw, shown, since=ref), "workflow": graph(),
            "collapse": collapse}


def parse_art(specs: list[str]) -> dict[str, tuple[Path, int, int]]:
    """Turn --art PLACE=PNG@X,Y strings into {place: (png, x, y)}.

    Components
    ----------
    - how: How are the hand-drawn places named on the command line?
    - how_parent: scripts.build_world_viewer.main
    """
    art = {}
    for spec in specs:
        place, rest = spec.split("=", 1)
        path, xy = rest.rsplit("@", 1)
        x, y = xy.split(",")[:2]
        art[place] = (Path(path), int(x), int(y))
    return art


def arg_parser() -> argparse.ArgumentParser:
    """Return the command line's parser, shared with the sim's automatic rebuild (STORY_SIM_VIEWER_ARGS).

    Components
    ----------
    - how: How does the sim's rebuild take the same options as the command line?
    - how_parent: scripts.build_world_viewer.main
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("save_dir", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--art", action="append", default=[], help="PLACE=PNG@X,Y")
    parser.add_argument("--towers", type=Path, help="a built infrastructure-tower page (emc2p apps/infra_tower/build.py)")
    parser.add_argument("--ppm", type=int, default=16, help="pixels per metre of floor")
    parser.add_argument("--angle", type=float, default=40, help="degrees the view tips from straight down (10-80)")
    return parser


def write_viewer(save_dir: Path, out: Path, towers: Path | None = None, art: dict[str, tuple[Path, int, int]] | None = None,
                 ppm: int = 16, angle: float = 40) -> dict:
    """Write the viewer page for save_dir to out, every tab (Scene, Chat, Events, Data, Workflow, Debug) at once; return what it shows.

    The page is written to a temporary file beside `out` and moved into
    place, so a reader never sees half a page. Returns the latest world
    time on the slider and the number of history rows the Events tab carries, which is
    how a caller can tell one build from the next without git.

    Components
    ----------
    - how: How is the whole viewer page written from a save in one call?
    - how_parent: scripts.build_world_viewer.main
    """
    if not 10 <= angle <= 80:
        raise ValueError("angle must be 10-80 degrees: 0 is a flat plan, 90 a side view")
    out = Path(out)
    page = build(Path(save_dir), art or {}, Path(towers) if towers else None, ppm, angle)
    data = json.dumps(page, separators=(",", ":")).replace("</", "<\\/")
    tmp = out.with_name(f".{out.name}.tmp")
    # The Map tab's code goes only into pages that have a map.
    template = TEMPLATE.read_text().replace("<h1>Relere</h1>", f"<h1>{html.escape(page['title'])}</h1>", 1)
    tab = TAB.read_text() if page.get("maps") else ""
    tmp.write_text(template.replace("/*DATA_VIEWER*/", data_viewer_js(), 1).replace("/*MAP_TAB*/\n", tab, 1).replace("/*WORKFLOW_TAB*/", WORKFLOW_TAB.read_text(), 1).replace("/*DATA*/null", data))
    tmp.replace(out)
    rows = len(json.loads(gzip.decompress(base64.b64decode(page["log"]))))
    return {"world_time": max(page["keys"], default=0.0), "rows": rows, "bytes": out.stat().st_size}


def main() -> None:
    """Write the viewer page for SAVE_DIR to OUT.html.

    Components
    ----------
    - how: How is the world viewer built from the command line?
    """
    parser = arg_parser()
    args = parser.parse_args()
    if not 10 <= args.angle <= 80:
        parser.error("--angle must be 10-80 degrees: 0 is a flat plan, 90 a side view")
    write_viewer(args.save_dir, args.out, args.towers, parse_art(args.art), args.ppm, args.angle)
    print(f"wrote {args.out} ({args.out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()

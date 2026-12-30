"""Put a save's flat maps on its World Viewer page, with where the scene is on them.

A save whose viewer.yaml names an entity under `map` gets a Map tab: one map
per `flat_map` row on it. A place in the scene is turned to the larger place's
coordinates by the world's `local_frame`, then to the page by the places the
map's file lists near it.

Components
----------
- how: How does a visitor see where a scene lies in the wider land?
- how_parent: story_sim_world_viewer
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from story_simulator.local_frame import LocalFrame  # noqa: E402

TAB = ROOT / "apps" / "world_viewer" / "map_tab.js"


def on_page(drawn: dict, frame: LocalFrame, places: list[tuple]) -> list[list[float] | None]:
    """Where places in the larger place are on a drawn map, in km from its middle; None for one the map doesn't show.

    The listed places around it say how the page lies there: a flat sheet is
    fitted through them, leaving out any that a cut in the page has moved away.

    Components
    ----------
    - how: How is a spot found in a drawing without a straight grid?
    - how_parent: scripts.viewer_map
    """
    known, page = np.array([frame.inward(p) for p in drawn["places"]]) / 1000, np.array(drawn["page"])
    apart = drawn["radius"] / 45  # km, how thickly the places are listed
    found = []
    for place in places:
        here = np.array(frame.inward(place)) / 1000
        far = np.linalg.norm(known - here, axis=1)
        near = np.argsort(far)[:10]
        if far[near[0]] > 2 * apart:
            found.append(None)
            continue
        near = near[(np.linalg.norm(page[near] - page[near[0]], axis=1) < 4 * apart) & (far[near] < 3 * apart)]
        weight = 1 / (far[near] + apart / 20)
        if len(near) < 4:
            at = weight @ page[near] / weight.sum()
        else:  # ridge, so that places in one plane don't tip the sheet
            off = known[near] - weight @ known[near] / weight.sum()
            mean = weight @ page[near] / weight.sum()
            slope = np.linalg.solve(off.T * weight @ off + 1e-4 * apart**2 * weight.sum() * np.eye(3), off.T * weight @ (page[near] - mean))
            at = mean + (here - weight @ known[near] / weight.sum()) @ slope
        found.append([round(float(v), 3) for v in at])
    return found


def maps(kept: dict[str, list[dict]], named: str | None, track: list[list]) -> list[dict]:
    """The maps on the entity `named`, each with its drawing and [time, x, y] on the page for every step of `track` ([time, x, y, z, ...] in the scene's metres).

    Without a track, the scene's middle is marked. Empty when no map is named.

    Components
    ----------
    - how: How are the drawings to show, and the player's spot in each, chosen from a save?
    - how_parent: scripts.viewer_map
    """
    if not named:
        return []
    of = lambda who, kind: [r[kind] for r in kept.get(who, []) if isinstance(r.get(kind), dict)]
    rows, around = of(named, "flat_map"), LocalFrame.of(of(named, "local_frame")[-1])
    (site,) = (LocalFrame.of(of(who, "local_frame")[-1]) for who in kept if of(who, "local_frame") and not of(who, "flat_map"))  # the world's own: the one that isn't a map's
    steps = track or [[0.0, 0.0, 0.0, 0.0]]
    boxed = [site.outward(tuple(s[1:4])) for s in steps]
    shown = []
    for row in rows:
        drawn = json.loads((ROOT / row["file"]).read_text())
        here = [[s[0], *(at or [None, None])] for s, at in zip(steps, on_page(drawn, around, boxed))]
        here = [h for n, h in enumerate(here) if n in (0, len(here) - 1) or h[1:] != here[n - 1][1:] or h[1:] != here[n + 1][1:]]
        shown.append({k: drawn[k] for k in ("radius", "edge", "city", "names", "ways", "image")} | {"steepest": row.get("steepest"), "here": here})
    return shown

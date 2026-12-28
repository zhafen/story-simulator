"""Build one page that shows any mix of the choices the test renders were made with, with an empty space where no render exists.

    python apps/cosmic_web/build_explorer.py OUT.html [--back LABEL=HREF]

Only pictures already in docs/images are shown; nothing is rendered. A new render of the arch and pool goes in
docs/images/renders/ROCK_LIGHT.jpg and shows up at the next build.

Components
----------
- how: How are the test renders and choices put in one file?
- how_parent: story_sim_render_explorer
"""
from __future__ import annotations

import base64
import itertools
import json
import sys
from pathlib import Path

IMAGES = Path(__file__).resolve().parents[2] / "docs" / "images"
# Each scene: its name, a note, its choices (a name, then what each option is called), and where a mix's picture may be
SCENES = [
    {"name": "Arch and pool", "note": "A small made-up place, not cut from the simulation. Plain light is an even sky and a sun; the others are one very bright spot and two wide, dim ones, as different in strength as in the mixed spots of Shore city but closer together. Pale blue to off-white are the brightest colours of Apollo, the World Viewer's palette. In dark light the spots take light away from an even, bright sky.",
     "choices": [["Rock", {"granite": "Speckled granite", "granite_plain": "Unspeckled granite", "limestone": "Limestone", "basalt": "Basalt", "sandstone": "Sandstone"}],
                 ["Light", {"plain": "Plain light", "daylight": "Daylight", "lamp": "Classic lamp", "rainbow": "Rainbow", "palette": "World Viewer colours",
                           "ice": "Pale blue", "leaf": "Pale green", "cream": "Cream", "yellow": "Yellow", "apricot": "Apricot", "pink": "Pink", "white": "Off-white", "dark": "Dark light"}]]},
    {"name": "Shore city", "note": "A place cut from the simulation, with ground of plain brown earth and no lit windows.",
     "choices": [["Light from", {"voids": "The voids", "few": "A few bright spots", "middle": "Middling spots", "mixed": "Bright and small spots mixed", "many": "Many dim spots"}],
                 ["View", {"near": "Close up", "wide": "From far off"}]]},
]


def picture(scene: str, first: str, second: str) -> str | None:
    """The picture of one mix as a data URI, or None when it was never rendered.

    Components
    ----------
    - how: How is a mix of choices matched to a render?
    """
    if scene == "Shore city":
        places = [f"city_light/{first}_{second}.jpg"]
    else:
        places = [f"renders/{first}_{second}.jpg"] + [f"rocks/{first}_render.jpg"] * (second == "plain") + [f"light_color/{second}.jpg"] * (first == "granite")
    found = next((IMAGES / p for p in places if (IMAGES / p).exists()), None)
    return found and "data:image/jpeg;base64," + base64.b64encode(found.read_bytes()).decode()


def main(out: str, *more: str) -> None:
    """Write the page.

    Components
    ----------
    - how: How are mixes without a render kept visible?
    """
    scenes = []
    for scene in SCENES:
        (one, firsts), (two, seconds) = scene["choices"]
        pictures = {f"{a}|{b}": src for a, b in itertools.product(firsts, seconds) if (src := picture(scene["name"], a, b))}
        scenes.append({"name": scene["name"], "note": scene["note"], "choices": [[one, list(firsts.items())], [two, list(seconds.items())]], "pictures": pictures})
        print(f"{scene['name']}: {len(pictures)} of {len(firsts) * len(seconds)} rendered")
    back = more[1].split("=", 1) if more[:1] == ("--back",) else None
    page = Path(__file__).with_name("explorer.html").read_text()
    Path(out).write_text(page.replace("/*DATA*/null", json.dumps({"scenes": scenes, "back": back}).replace("<", "\\u003c")))


if __name__ == "__main__":
    main(*sys.argv[1:])

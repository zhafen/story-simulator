"""Build one page that shows any mix of the choices the test renders were made with, with an empty space where no render exists.

    python apps/cosmic_web/build_explorer.py OUT.html [--back LABEL=HREF]

Only pictures already in docs/images are shown; nothing is rendered. A new render of the arch and pool goes in
docs/images/renders/ROCK_LIGHT.jpg and shows up at the next build. Photos of each rock in nature, with
their credits, are listed in rock_photos.json. The pictures live on this page alone, to keep the Commons small.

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
    {"name": "Shore city, new site", "note": "Shore city moved to the coast of the new ocean, which is 4.3 km deep on average, like the Pacific. It stands on limestone 120 to 410 m above the sea, with lit windows. The water is the \"deep\" one: a third of the light is left after 0.7 km, so the seabed shows only in the shallows. The first pictures here had clearer water. The spots are bright and small ones mixed, all cream within 32 km. In the other looks the ground itself glows, where the simulation's gas is hottest, its matter fastest or its gravity strongest: the top 5% of all ground, brighter the further past that it is. All looks have the same total light.",
     "choices": [["Look", {"mixed": "Cream spots", "hot": "Light where the gas is hot", "fast": "Light where matter moves fast", "gravity_high": "Light where gravity is strong"}],
                 ["View", {"near": "Close up", "close": "At the city's edge", "wide": "From far off"}]]},
    {"name": "Shore city", "note": "The first site, now 8.8 km under the new ocean, with the small lake it had. A place cut from the simulation. In limestone, the spots are bright and small ones mixed, cream as far as the city can see and in other World Viewer colours beyond, and the city's windows are lit. With light from gravity, the 5% of the simulation's ground with the strongest or the weakest gravity glows instead of the spots, brighter the further past that it is. The others are the first tries: plain brown earth, orange light and no lit windows.",
     "choices": [["Look", {"limestone": "Limestone, cream spots and lit windows", "gravity_high": "Limestone, light where gravity is strong", "gravity_low": "Limestone, light where gravity is weak", "voids": "The voids", "few": "A few bright spots", "middle": "Middling spots", "mixed": "Bright and small spots mixed", "many": "Many dim spots"}],
                 ["View", {"near": "Close up", "close": "At the city's edge", "wide": "From far off"}]]},
]


PICKED = "This draw of the spots was picked for a bright one near the city; most have none so close."
NOTES = {f"{light}|{view}": PICKED for light in ("limestone", "few", "mixed") for view in ("near", "close", "wide")} | {f"gravity_low|{view}": "No ground near the city glows here: the nearest is 24 km off, as cities stand where gravity is strong." for view in ("near", "close", "wide")}  # what to know about a Shore city picture
NEW_NOTES = {f"{look}|{view}": note for look, note in {
    "mixed": PICKED,
    "hot": "Glows where the gas is hotter than about 430,000 K. The city stands on such ground, at 530,000 K.",
    "fast": "Glows where matter moves faster than 205 km/s; at the city it is 181 km/s. Little of that is near the city, so it is dark by design.",
    "gravity_high": "Most of the ground that glows here is under the sea, and this water swallows much of its light, so it is dark by design."}.items() for view in ("near", "close", "wide")}


def uri(path: Path) -> str:
    """A JPEG as a data URI.

    Components
    ----------
    - how: How does a picture travel inside a page?
    """
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode()


def picture(scene: str, first: str, second: str) -> str | None:
    """The picture of one mix as a data URI, or None when it was never rendered.

    Components
    ----------
    - how: How is a mix of choices matched to a render?
    """
    if scene == "Shore city, new site":
        places = [f"city_light/ocean_{first}_{second}.jpg"]
    elif scene == "Shore city":
        places = [f"city_light/{first}_{second}.jpg"]
    else:
        places = [f"renders/{first}_{second}.jpg"] + [f"rocks/{first}_render.jpg"] * (second == "plain") + [f"light_color/{second}.jpg"] * (first == "granite")
    found = next((IMAGES / p for p in places if (IMAGES / p).exists()), None)
    return found and uri(found)


def main(out: str, *more: str) -> None:
    """Write the page.

    Components
    ----------
    - how: How are mixes without a render kept visible?
    """
    photos = {rock: [photo | {"src": uri(IMAGES / photo["file"])} for photo in some]
              for rock, some in json.loads(Path(__file__).with_name("rock_photos.json").read_text()).items()}
    photos["granite_plain"] = photos["granite"]
    scenes = []
    for scene in SCENES:
        (one, firsts), (two, seconds) = scene["choices"]
        pictures = {f"{a}|{b}": src for a, b in itertools.product(firsts, seconds) if (src := picture(scene["name"], a, b))}
        scenes.append({"name": scene["name"], "note": scene["note"], "choices": [[one, list(firsts.items())], [two, list(seconds.items())]], "pictures": pictures,
                       "notes": {"Shore city": NOTES, "Shore city, new site": NEW_NOTES}.get(scene["name"], {}), "photos": photos if scene["name"] == "Arch and pool" else {}})
        print(f"{scene['name']}: {len(pictures)} of {len(firsts) * len(seconds)} rendered")
    back = more[1].split("=", 1) if more[:1] == ("--back",) else None
    page = Path(__file__).with_name("explorer.html").read_text()
    Path(out).write_text(page.replace("/*DATA*/null", json.dumps({"scenes": scenes, "back": back}).replace("<", "\\u003c")))


if __name__ == "__main__":
    main(*sys.argv[1:])

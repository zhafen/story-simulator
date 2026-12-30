"""The catalogue of the game's images: which model made each, what uses it, and drawing the ones still missing.

The catalogue is EC data (data/assets/catalog.yaml), loaded into a registry
of its own and filtered there; the image files stay in docs/images.

    uv run python scripts/assets.py list [--model gemini] [--save data/shore]
    uv run python scripts/assets.py draw [NAME ...]

`draw` sends the prompt of every catalogued Gemini image that has no file yet
to its model and saves the picture. The key is the network's (or GEMINI_API_KEY).

Components
----------
- how: How are the game's images catalogued with the model that made them?
- how_parent: story_sim_illustration
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from emc2p.registrar import Registrar

sys.path.insert(0, str(Path(__file__).parent))
from render_top_down import current_components  # noqa: E402

ROOT = Path(__file__).parent.parent
CATALOG = ROOT / "data" / "assets" / "catalog.yaml"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


def catalog(model: str = "") -> pd.DataFrame:
    """The catalogued images whose model's name starts with `model`, one row each: name, file, kind, model, prompt, references, shape.

    An image no model made has no model, and is only listed when none is asked for.

    Components
    ----------
    - how: How are the images by one model picked out?
    """
    registry = Registrar.from_manifest([str(ROOT / "manifest" / "builtins.yaml"), str(CATALOG)]).registry
    ids = registry.get("entity_id").execute()
    names = dict(zip(ids["value"], ids["display_alias"]))
    made = registry.get("model_output").execute()[["entity_id", "model", "prompt", "references", "shape"]]
    rows = registry.get("asset").execute()[["entity_id", "file", "kind"]].merge(made, on="entity_id", how="left")
    rows.insert(0, "name", rows.pop("entity_id").map(names))
    rows = rows.astype(object).where(rows.notna(), "")
    return rows[rows["model"].str.startswith(model)].sort_values(["kind", "name"], ignore_index=True)


def users(save: Path) -> dict[str, list[str]]:
    """Which entities of a save show each image file now.

    Components
    ----------
    - how: How is it found which images a world uses?
    """
    used: dict[str, list[str]] = {}
    for alias, comps in current_components(save).items():
        for part in ("picture", "texture"):
            if part in comps:
                used.setdefault(comps[part]["file"], []).append(alias)
    return used


def draw(row: dict) -> str:
    """Ask the image's model for it with its catalogued prompt, and save it; return how that went.

    Components
    ----------
    - how: How is a catalogued image drawn by Gemini?
    """
    shown = [{"inlineData": {"mimeType": "image/png", "data": base64.b64encode((ROOT / f).read_bytes()).decode()}} for f in row["references"].split()]
    body = {"contents": [{"parts": [{"text": row["prompt"]}, *shown]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": row["shape"] or "1:1"}}}
    ask = urllib.request.Request(GEMINI.format(row["model"]), json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": os.environ.get("GEMINI_API_KEY", "from-the-network")})
    try:
        with urllib.request.urlopen(ask, timeout=280) as answer:
            parts = json.load(answer)["candidates"][0]["content"]["parts"]
        picture = next(p["inlineData"]["data"] for p in parts if "inlineData" in p)
    except (OSError, KeyError, StopIteration) as e:
        return f"{row['name']}: FAILED {e!r}"
    (ROOT / row["file"]).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / row["file"]).write_bytes(base64.b64decode(picture))
    return f"{row['name']}: drawn"


def main() -> None:
    """List the catalogue, or draw what it still lacks.

    Components
    ----------
    - how: How is the catalogue used from the command line?
    """
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--model", default="", help="only images by models whose name starts with this")
    ls.add_argument("--save", type=Path, help="only what this save shows now, and by which entities")
    sub.add_parser("draw").add_argument("names", nargs="*")
    args = ap.parse_args()
    if args.do == "list":
        rows, used = catalog(args.model), users(args.save) if args.save else None
        for r in rows.to_dict("records"):
            if used is None or r["file"] in used:
                print(f"{r['kind']:10}{r['model'] or '(no model)':26}{r['file']}", *([] if (ROOT / r["file"]).exists() else [" NOT DRAWN YET"]), *([" <-", *used[r["file"]]] if used else []))
        if used and not args.model and (missing := used.keys() - set(rows["file"])):
            print("NOT CATALOGUED:", *sorted(missing))
        return
    todo = [r for r in catalog("gemini-").to_dict("records")
            if r["prompt"] and (r["name"] in args.names if args.names else not (ROOT / r["file"]).exists())]
    with ThreadPoolExecutor(3) as pool:  # more at once run into the rate limit
        for line in pool.map(draw, todo):
            print(line, flush=True)


if __name__ == "__main__":
    main()

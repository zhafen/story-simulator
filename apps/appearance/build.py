"""Write the page for browsing a person's possible looks, as one self-contained HTML file.

    uv run python apps/appearance/build.py OUT.html [--name Settler] [--seed 125]

The six looks shown first are drawn here from the seed, and printed in words
so they can be read out; the page draws the later ones itself.

Components
----------
- how: How is the page for browsing new faces made?
- how_parent: story_sim_appearance_page
"""
import argparse
import html
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from story_simulator.appearance import DATA, describe, draw_look, to_code  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--name", default="Settler", help="whose looks these are")
    ap.add_argument("--seed", type=int, default=125, help="seed of the six looks shown first (125 gives six different heads of hair)")
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)
    looks = [draw_look(rng) for _ in range(6)]
    data = json.dumps({"name": args.name, "looks": looks, **DATA}).replace("</", "<\\/")
    page = (HERE / "template.html").read_text().replace("__NAME__", html.escape(args.name)).replace("__DATA__", data)
    args.out.write_text(page)
    for i, look in enumerate(looks, 1):
        print(f"{i}. {describe(look)}\n   {to_code(look)}")

"""Measure Relere's Towers from the code: one stone tablet per repository, carved with one spire per Python file.

Reads the data an infrastructure-tower page embeds (emc2p's
apps/infra_tower/build.py writes it as ``const D = {...}``) and lays each
repository out at the Towers' scale: a character is 2.5 cm wide (a
typical 72-character line is 1.8 m long) and a line is 5 cm tall (two
character widths). A spire is as wide as its file's longest line and as
tall as its line count; each tier holds the files of one import depth
side by side, as tall as its tallest spire; a tablet is as wide as its
widest tier. Repositories importing no other form the bottom level, and
each level stands on the one below, its tablets side by side, centred.

Usage: uv run python scripts/relere_towers.py TOWER.html

Components
----------
- how: How are the Towers' sizes derived from the code?
- how_parent: story_sim_illacc_scenario
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

CHAR, LINE = 0.025, 0.05  # metres per character of width, per line of height
SIDE_GAP = 2.0  # metres between tablets standing side by side


def tower_data(path: Path) -> dict:
    """Return the ``const D`` JSON object embedded in an infrastructure-tower page.

    Components
    ----------
    - how: How is the code's file-by-file layout read from a built tower page?
    """
    text = path.read_text()
    start = text.index("const D = ") + len("const D = ")
    return json.JSONDecoder().raw_decode(text[start:])[0]


def layout(data: dict) -> dict[str, dict]:
    """Return each repository's tablet in metres: x centre, base height, width, height, tiers and spires.

    Spires are ``{f, x, z, w, h, lines, shape}``: left edge and base, width
    and height, and per-slice widths in metres from the top down.
    Within a tier the longest file stands in the middle and the rest
    alternate outwards, as on the tower page.

    Components
    ----------
    - how: How are files placed on a repository's tablet?
    """
    repos = list(dict.fromkeys(f["f"].split("/")[0] for f in data["files"]))
    tablets = {}
    for repo in repos:
        files = [f for f in data["files"] if f["f"].split("/")[0] == repo]
        tiers, z = [], 0.0
        for k in sorted({f["floor"] for f in files}):
            by_size = sorted((f for f in files if f["floor"] == k), key=lambda f: -f["lines"])
            left, right = [], []
            for j, f in enumerate(by_size[1:]):
                (right if j % 2 else left).append(f)
            row = [*reversed(left), by_size[0], *right]
            width = sum(max(f["shape"]) * CHAR for f in row)
            height = max(f["lines"] for f in row) * LINE
            tiers.append({"floor": k, "z": z, "w": width, "h": height, "row": row})
            z += height
        tablets[repo] = {"repo": repo, "w": max(t["w"] for t in tiers), "h": z, "tiers": tiers,
                         "level": (data.get("levels") or {}).get(repo, 0), "files": len(files),
                         "lines": sum(f["lines"] for f in files)}
    base = 0.0
    for level in sorted({t["level"] for t in tablets.values()}):
        row = [t for t in tablets.values() if t["level"] == level]
        total = sum(t["w"] for t in row) + SIDE_GAP * (len(row) - 1)
        x = -total / 2
        for t in row:
            t["x"], t["z"] = x + t["w"] / 2, base
            x += t["w"] + SIDE_GAP
        base += max(t["h"] for t in row)
    for t in tablets.values():
        t["spires"] = []
        for tier in t["tiers"]:
            x = t["x"] - tier["w"] / 2
            for f in tier.pop("row"):
                w = max(f["shape"]) * CHAR
                t["spires"].append({"f": f["f"], "x": round(x, 3), "z": round(t["z"] + tier["z"], 3), "w": round(w, 3),
                                    "h": round(f["lines"] * LINE, 3), "lines": f["lines"],
                                    "shape": [round(s * CHAR, 3) for s in f["shape"]]})
                x += w
    return tablets


def main() -> None:
    """Print the Towers' sizes measured from a built infrastructure-tower page.

    Components
    ----------
    - how: How are the Towers' current sizes checked from the command line?
    """
    tablets = layout(tower_data(Path(sys.argv[1])))
    for t in tablets.values():
        print(f"{t['repo']}: level {t['level']}, {t['files']} files, {t['lines']} lines, "
              f"{t['w']:.1f} m wide x {t['h']:.1f} m tall, centre x {t['x']:.1f} m, base {t['z']:.1f} m, "
              f"{len(t['tiers'])} tiers")
    top = max(t["z"] + t["h"] for t in tablets.values())
    levels = {}
    for t in tablets.values():
        levels.setdefault(t["level"], []).append(t)
    for level, row in sorted(levels.items()):
        print(f"level {level}: {max(t['x'] + t['w'] / 2 for t in row) - min(t['x'] - t['w'] / 2 for t in row):.1f} m wide")
    print(f"total {top:.1f} m tall; tallest spire {max(s['h'] for t in tablets.values() for s in t['spires']):.1f} m")


if __name__ == "__main__":
    main()

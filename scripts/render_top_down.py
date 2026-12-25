"""Render a world save top-down as a pixel image: each entity's sprite at its position.

Reads the save's current state (save_dir/world/, the collapsed export of
the registry) and, for every entity with both `sprite` and `position`,
stretches the sprite over the entity's footprint (`dimensions` x by y,
centered on position; one meter square without dimensions). Larger
footprints are drawn first, so furniture lands on top of the room that
holds it. The background is Relere's white, with a faint one-meter grid.

Usage: uv run python scripts/render_top_down.py SAVE_DIR OUT.png [--ppm 16]

Components
----------
- how: How is a world drawn as a top-down pixel image?
- how_parent: story_sim_world_viewer
"""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # libyaml's C parser, ~10x faster on a long save


def load_yaml(path: Path):
    """Parse one EC yaml file with the fastest safe loader available.

    A long save's history is megabytes of yaml, and the pure-Python
    parser takes seconds over it; libyaml's gives the same data.

    Components
    ----------
    - how: How is a save's yaml read quickly enough to rebuild the viewer every turn?
    - how_parent: scripts.render_top_down.current_components
    """
    return yaml.load(path.read_text(), Loader=YAML_LOADER)


def current_components(save_dir: Path) -> dict[str, dict[str, dict]]:
    """Return each entity's latest row of every component type, from save_dir/world/.

    Components
    ----------
    - how: How is the latest state of each entity read from a save?
    """
    entities: dict[str, dict[str, dict]] = {}
    for f in sorted((save_dir / "world").glob("*.yaml")):
        for alias, rows in (load_yaml(f) or {}).items():
            if not isinstance(rows, list):
                continue
            comps = entities.setdefault(alias, {})
            for row in rows:
                if isinstance(row, dict):
                    for name, value in row.items():
                        comps[name] = value if isinstance(value, dict) else {}
    return entities


def sprite_image(sprite: dict) -> Image.Image:
    """Turn a sprite component's pixels and palette into an RGBA image.

    Components
    ----------
    - how: How does a sprite's text become pixels?
    """
    palette = dict(pair.split("=", 1) for pair in sprite["palette"].split())
    rows = sprite["pixels"].split()
    img = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, key in enumerate(row):
            if key != ".":
                img.putpixel((x, y), Image.new("RGB", (1, 1), palette[key]).getpixel((0, 0)) + (255,))
    return img


def render(save_dir: Path, ppm: int) -> Image.Image:
    """Draw every entity with a sprite and a position onto one top-down image.

    Components
    ----------
    - how: How are sprites laid out at entity positions?
    """
    placed = []
    for alias, comps in current_components(save_dir).items():
        if "sprite" in comps and "position" in comps:
            dims = comps.get("dimensions") or {"x": 1.0, "y": 1.0}
            placed.append((comps["position"], float(dims["x"]), float(dims["y"]), comps["sprite"]))
    if not placed:
        raise SystemExit("no entity has both sprite and position")
    x0 = min(p["x"] - w / 2 for p, w, h, _ in placed) - 1
    x1 = max(p["x"] + w / 2 for p, w, h, _ in placed) + 1
    y0 = min(p["y"] - h / 2 for p, w, h, _ in placed) - 1
    y1 = max(p["y"] + h / 2 for p, w, h, _ in placed) + 1
    canvas = Image.new("RGBA", (round((x1 - x0) * ppm), round((y1 - y0) * ppm)), "white")
    draw = ImageDraw.Draw(canvas)
    for gx in range(int(x0), int(x1) + 1):
        draw.line([((gx - x0) * ppm, 0), ((gx - x0) * ppm, canvas.height)], fill="#f2f2f2")
    for gy in range(int(y0), int(y1) + 1):
        draw.line([(0, (y1 - gy) * ppm), (canvas.width, (y1 - gy) * ppm)], fill="#f2f2f2")
    for pos, w, h, sprite in sorted(placed, key=lambda t: -t[1] * t[2]):
        img = sprite_image(sprite).resize((max(1, round(w * ppm)), max(1, round(h * ppm))), Image.NEAREST)
        left = round((pos["x"] - w / 2 - x0) * ppm)
        top = round((y1 - (pos["y"] + h / 2)) * ppm)
        canvas.alpha_composite(img, (left, top))
    return canvas


def main() -> None:
    """Render SAVE_DIR to OUT.png.

    Components
    ----------
    - how: How is the top-down renderer run from the command line?
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("save_dir", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--ppm", type=int, default=16, help="pixels per meter")
    args = parser.parse_args()
    render(args.save_dir, args.ppm).convert("RGB").save(args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()

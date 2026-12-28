"""Tests that a world with no player, fight, talk or event gets a World Viewer page of its own.

Components
----------
- how: How is it checked that a world in which nothing has happened yet can be looked at?
- how_parent: story_sim_project_tooling_tests
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_world_viewer import PAGE, Plan, settings, shape_layer, write_viewer  # noqa: E402

WORLD = """
field:
- object: {type: place}
- position: {x: 0, y: 0, z: 0, time: 0.0}
- dimensions: {x: 80, y: 80, z: 0, time: 0.0}
- sprite: {palette: "g=#958979", pixels: g}
walker:
- object: {type: person}
- position: {x: 0, y: 0, z: 1.0, time: 0.0}
- sprite: {palette: "a=#111111", pixels: "aa aa"}
"""


def build(tmp_path: Path) -> tuple[str, dict]:
    """The page of a save with a bare field and one person, and the data in it."""
    for part in ("world", "world_history"):
        (tmp_path / part).mkdir()
        (tmp_path / part / "session.yaml").write_text(WORLD)
    write_viewer(tmp_path, tmp_path / "page.html")
    page = (tmp_path / "page.html").read_text()
    return page, json.loads(re.search(r"const D=(.*?);\nconst \$", page, re.S)[1])


def test_a_page_takes_its_title_and_look_from_the_save(tmp_path):
    (tmp_path / "viewer.yaml").write_text("world_viewer:\n- config: {key: title, value: A & B}\n- config: {key: background, value: '#123456'}\n")
    assert settings(tmp_path) == {"title": "A & B", "background": "#123456"}
    page, data = build(tmp_path)
    assert "<h1>A &amp; B</h1>" in page
    assert (data["title"], data["about"], data["background"]) == ("A & B", PAGE["about"], "#123456")


def test_a_world_in_which_nothing_happened_shows_its_ground_and_the_person_on_it(tmp_path):
    _, data = build(tmp_path)
    assert data["title"] == "Relere" and data["follow"] == "walker" and data["encounter"] is None
    assert data["keys"] == [0.0] and not data["chat"] and not data["events"]
    ground, body = data["scene"]
    assert ground["f"] == "#958979" and body["img"].startswith("data:image/png")


def test_water_is_drawn_as_a_flat_surface_that_ends_at_the_shore():
    plan = Plan(-40, 40, 16, 40)
    water = {"object": {"type": "water"}, "position": {"x": 0, "y": 20, "z": -3.2}, "dimensions": {"x": 80, "y": 40, "z": 3}, "sprite": {"palette": "w=#4f8fba", "pixels": "w"}}
    surface, = shape_layer(plan, "sea", water, {})
    assert (surface["f"], surface["s"]) == ("#4f8fba", None)
    assert surface["b"] == [0, round(plan.Y(40, -.2), 1), 80 * 16, round(plan.Y(0, -.2), 1)]


def test_each_save_has_its_own_port_and_files():
    def which(**env):
        return subprocess.run([sys.executable, ROOT / "scripts/playthrough/which.py"], env={**os.environ, "STORY_SAVE": "", "STORY_PORT": "", "SP": "/tmp/sp", **env}, capture_output=True, text=True)

    assert which().stdout.split()[1:] == ["STORY_SAVE=data/allsides", "STORY_PORT=8799", "OUR=/tmp/sp/"]
    assert which(STORY_SAVE="data/shore").stdout.split()[1:] == ["STORY_SAVE=data/shore", "STORY_PORT=8798", "OUR=/tmp/sp/shore_"]
    assert which(STORY_SAVE="data/other").returncode != 0


def test_a_tablet_with_a_picture_shows_only_that_on_its_south_face():
    plan = Plan(-40, 40, 16, 40)
    tablet = {"object": {"type": "tablet"}, "position": {"x": 3, "y": -5, "z": 0}, "dimensions": {"x": 2, "y": .4, "z": 2.2}, "sprite": {"palette": "n=#a8ca58", "pixels": "n"}}
    face, = shape_layer(plan, "tablet", tablet, {})
    assert (face["x"], face["iw"]) == (round(plan.X(2), 1), 32)
    assert face["y"] == round(plan.Y(-5.2, 2.2), 1) and face["y"] + face["ih"] == round(plan.Y(-5.2), 1)

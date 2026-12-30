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

import pytest
import yaml
from PIL import Image, ImageDraw

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_world_viewer import PAGE, Plan, settings, shape_layer, write_viewer  # noqa: E402
from character_pictures import cut_out, picture_views  # noqa: E402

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


PICTURE = """
- picture: {file: docs/images/characters/player.png, front: 15 40 526 950, side: 527 40 1003 950, back: 1004 40 1530 950}
- dimensions: {x: 0.45, y: 0.3, z: 1.8, time: 0.0}
"""


def test_somebody_with_a_picture_stands_smooth_on_their_spot_as_tall_as_their_body(tmp_path, monkeypatch):
    monkeypatch.setitem(globals(), "WORLD", WORLD + PICTURE.lstrip())
    _, data = build(tmp_path)
    ground, body = data["scene"]
    walker = next(i for i in data["items"] if i["id"] == "walker")
    assert body["img"] == "pic:walker:front" and data["pics"][body["img"]].startswith("data:image/webp")
    assert body["ih"] == 1.8 * 16 and body["iw"] > .45 * 16  # hair wider than the body
    plan = Plan(-46, 0, 16, 40)
    assert body["x"] + body["iw"] / 2 == pytest.approx(plan.X(0), abs=.02)
    assert body["y"] + body["ih"] == pytest.approx((data["plan"]["north"]) * 16 * data["plan"]["k"], abs=.05)  # feet at y = 0
    assert walker["rect"][3] == pytest.approx(body["y"] + body["ih"], abs=.06)
    assert [(v[1], v[2]) for v in walker["views"]] == [("pic:walker:front", 0), ("pic:walker:side", 1), ("pic:walker:side", 0), ("pic:walker:back", 0)]


def test_a_thing_with_a_picture_is_drawn_by_it_as_tall_or_as_wide_as_the_thing():
    plan = Plan(-40, 40, 16, 40)
    thing = {"object": {"type": "shrine"}, "position": {"x": 3, "y": -5, "z": 0}, "picture": {"file": "docs/images/characters/player.png", "front": "15 40 526 950"}}
    post, = shape_layer(plan, "post", thing | {"dimensions": {"x": .3, "y": .4, "z": 1.3}}, {})
    ring, = shape_layer(plan, "ring", thing | {"dimensions": {"x": 2.8, "y": 2, "z": .35}}, {})
    assert post["ih"] == pytest.approx(1.3 * 16, abs=.01) and ring["iw"] == pytest.approx(2.8 * 16, abs=.01)
    assert post["y"] + post["ih"] == pytest.approx(plan.Y(-5.2), abs=.02) and ring["x"] + ring["iw"] / 2 == pytest.approx(plan.X(3), abs=.02)


def test_a_picture_that_is_gone_leaves_the_sprite(tmp_path, monkeypatch):
    monkeypatch.setitem(globals(), "WORLD", WORLD + PICTURE.lstrip().replace("player.png", "nobody.png"))
    _, data = build(tmp_path)
    assert data["scene"][1]["img"].startswith("data:image/png") and data["pics"] == {}


def test_beside_a_pixel_sprite_a_drawn_figure_stands_as_low(tmp_path, monkeypatch):
    other = "other:\n- object: {type: person}\n- position: {x: 3, y: 0, z: 1.0, time: 0.0}\n- sprite: {palette: 'a=#111111', pixels: '" + " ".join(["aa"] * 28) + "'}\n"
    monkeypatch.setitem(globals(), "WORLD", WORLD + PICTURE.lstrip() + other)
    _, data = build(tmp_path)
    feet = {d["img"][:4]: d["y"] + d["ih"] for d in data["scene"][1:]}
    assert feet["pic:"] == pytest.approx(feet["data"], abs=.1)


def test_the_paper_goes_and_the_figure_stays():
    img = Image.new("RGB", (60, 60), "#fdfdfd")
    draw = ImageDraw.Draw(img)
    draw.rectangle((10, 10, 49, 49), "#fadac2")  # pale skin
    draw.rectangle((25, 25, 34, 34), "#fdfdfd")  # a gap closed in
    draw.line((15, 15, 45, 15), "#eedfc2")  # a cream line
    draw.line((10, 9, 49, 9), "#fcecE0")  # half paper, half skin
    cut = cut_out(img)
    a = cut.getchannel("A")
    assert a.getpixel((20, cut.height - 21)) == 0 and a.getpixel((5, cut.height - 3)) == 255 and a.getpixel((10, cut.height - 35)) == 255
    edge = cut.getpixel((20, 0))
    assert 60 < edge[3] < 200 and edge[:3] == (250, 218, 194)  # the skin's colour, not a pale one


def test_the_saved_pictures_have_their_views():
    for f in ("scenario.yaml", "world/session.yaml", "world_history/session.yaml"):
        rows = yaml.safe_load((ROOT / "data/shore" / f).read_text())
        for who in ("player", "settler"):
            drawn = picture_views({"picture": next(r["picture"] for r in rows[who] if "picture" in r)})
            assert set(drawn) == {"front", "side", "back"} and all(abs(v.height - 512) < 12 for v in drawn.values())

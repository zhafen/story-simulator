"""Tests that a world with no player, fight, talk or event gets a World Viewer page of its own.

Components
----------
- how: How is it checked that a world in which nothing has happened yet can be looked at?
- how_parent: story_sim_project_tooling_tests
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from PIL import Image, ImageDraw

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_world_viewer import PAGE, Plan, drawing_layer, mark_unseen, settings, shape_layer, story_pictures, turns, walk, write_viewer  # noqa: E402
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


def test_somebody_is_shown_in_the_picture_of_each_moment(tmp_path, monkeypatch):
    later = PICTURE.lstrip().split("\n")[0].replace("player.png", "base.png").replace("950}", "950, time: 5.0}")
    monkeypatch.setitem(globals(), "WORLD", WORLD + PICTURE.lstrip().replace("950}", "950, time: 0.0}") + later + "\n- position: {x: 0, y: 0, z: 1, time: 6.0}\n")
    _, data = build(tmp_path)
    looks = next(i for i in data["items"] if i["id"] == "walker")["looks"]
    assert [t for t, _ in looks] == [0.0, 5.0] and looks[0][1][0][1] != looks[1][1][0][1]
    assert all(v[1] in data["pics"] for _, views in looks for v in views)


HOUSE = """
house:
- object: {type: home}
- position: {x: 6, y: 0, z: 0, time: 2.0}
- dimensions: {x: 5, y: 4, z: .1, time: 2.0}
- dimensions: {x: 5, y: 4, z: 4, time: 9.0}
- picture: {file: docs/images/characters/player.png, front: 15 40 526 950, time: 9.0}
post:
- object: {type: timber}
- parent: house
- position: {x: 4, y: 0, z: 0, time: 4.0}
- dimensions: {x: .1, y: .1, z: 3, time: 4.0}
stack:
- object: {type: timber}
- sprite: {palette: "a=#be772b b=#884b2b", pixels: a}
- position: {x: 12, y: 0, z: 0, time: 3.0}
- dimensions: {x: 2, y: 1, z: 1, time: 3.0}
- dimensions: {time: 8.0}
"""


def test_a_house_is_there_from_when_it_was_begun_and_pictured_once_it_was_finished(tmp_path, monkeypatch):
    monkeypatch.setitem(globals(), "WORLD", WORLD.rstrip() + HOUSE)
    _, data = build(tmp_path)
    when = [(d.get("t0"), d.get("t1")) for d in data["scene"]]
    assert {(2.0, 9.0), (9.0, None), (4.0, 9.0), (3.0, 8.0)} <= set(when)  # its floor, its picture, a post of it, and the used-up stack
    assert "#884b2b" in {d.get("f") for d in data["scene"]}  # wooden sides


def moved(x0: float, x1: float, y: float = 0, set_off: float = 20.0, speed: str = "1") -> str:
    """Rows of a thing that glides east from x0 to x1."""
    return (f"- position: {{x: {x0}, y: {y}, z: 0, time: {set_off}}}\n- velocity: {{x: {speed}, y: 0, z: 0, time: {set_off}}}\n"
            f"- position: {{x: {x1}, y: {y}, z: 0, time: 24.0}}\n- velocity: {{x: 0, y: 0, z: 0, time: 24.0}}\n")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node to run the page's own functions")
def test_a_home_what_is_in_it_and_a_shrine_are_where_they_were_at_each_moment(tmp_path, monkeypatch):
    """Before, during and after a move: the floor it was built on, its parts, its picture, its ground and a stool in it, by the page's own sums."""
    house, post, stack = HOUSE.strip().replace("\npost:", "\n|post:").replace("\nstack:", "\n|stack:").split("|")
    stool = "stool:\n- object: {type: seat}\n- position: {x: 7, y: 0, z: 0, time: 10.0}\n- dimensions: {x: .4, y: .4, z: .5, time: 10.0}\n"
    shrine = "shrine:\n- object: {type: shrine}\n- position: {x: 0, y: -5, z: 0}\n- dimensions: {x: 1, y: 1, z: .5}\n"
    saw = "saw:\n- object: {type: tool}\n- position: {x: 1, y: 3, z: 0, time: 1.0}\n- position: {x: 9, y: 3, z: 0, time: 21.0}\n- dimensions: {x: .5, y: .2, z: .3, time: 1.0}\n"
    monkeypatch.setitem(globals(), "WORLD", WORLD + house + moved(6, 10) + post + moved(4, 8) + stack + "\n" + stool + moved(7, 11) + shrine + moved(0, 4, -5) + saw)
    page, data = build(tmp_path)
    assert set(data["movers"]) == {"house", "post", "stool", "shrine", "saw"}  # not the ground, nor the stack that stayed
    assert {(d["t0"], d.get("t1")) for d in data["scene"] if d.get("m") in ("house", "post")} == {(2.0, 9.0), (9.0, None), (4.0, 9.0)}
    part = lambda a, b: page[page.index(a):page.index(b, page.index(a))]
    script = (f"const D={json.dumps({k: data[k] for k in ('movers', 'scene')})};const MOV={{}},out=[];" + part("const moverAt=", "const away=") + part("const footAt=", "function draw()")
              + "for(const t of [3,15,22,30]){for(const [id,tr] of Object.entries(D.movers))MOV[id]={end:tr[tr.length-1],at:moverAt(tr,t)};"
              "out.push([Object.fromEntries(Object.entries(MOV).map(([k,m])=>[k,m.at[0]])),...['house','stool'].map(a=>footAt(D.scene.find(d=>d.m===a&&d.foot)))])}"
              "console.log(JSON.stringify(out))")
    seen = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    metres = lambda px: px / data["ppm"] + data["plan"]["west"]
    for (at, home, seat), shift, sawn in zip(seen, (0, 0, 2, 4), (1, 1, 9, 9)):
        assert {k: round(metres(x), 2) for k, x in at.items()} == {"house": 6 + shift, "post": 4 + shift, "stool": 7 + shift, "shrine": shift, "saw": sawn}  # the saw was carried there
        assert [round(metres(x), 1) for x in home[::2]] == [3.5 + shift, 8.5 + shift]
        assert home[0] < seat[0] and seat[2] < home[2] and home[1] < seat[1] and seat[3] < home[3]


def test_the_view_follows_whoever_is_left_once_the_player_has_gone(tmp_path, monkeypatch):
    monkeypatch.setitem(globals(), "WORLD", WORLD.rstrip() + "\n- dimensions: {time: 5.0}\nother:\n- object: {type: person}\n- position: {x: 2, y: 0, z: 0, time: 0.0}\n- dimensions: {x: .5, y: .3, z: 1.8, time: 0.0}\n- sprite: {palette: 'a=#be772b', pixels: a}\n")
    _, data = build(tmp_path)
    assert data["follow"] == "other"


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


def test_a_body_turns_the_way_it_goes_and_a_recorded_facing_turns_it_where_it_stands():
    track = [[0.0, 0, 0], [1.0, 0, 0], [2.0, 3, 1], [5.0, 3, 1], [6.0, 3, 4], [7.0, 0, 4], [8.0, 0, 0], [12.0, .1, 0]]
    assert turns(track, []) == [[1.0, "right"], [5.0, "back"], [6.0, "left"], [7.0, "front"]]  # and no shuffle turns it
    faces = [{"facing": {"time": t, "x": x, "y": y}} for t, x, y in ((3.0, 0, -1), (6.0, 1, 0), (9.0, 0, 2))]
    assert turns(track, faces) == [[1.0, "right"], [3.0, "front"], [5.0, "back"], [6.0, "right"], [7.0, "front"], [9.0, "back"]]  # backs away from 6 to 7
    assert turns(track, faces, now=8.0)[-1] == [7.0, "front"]
    assert turns(track, faces, ref=4.0)[:2] == [[4.0, "front"], [5.0, "back"]]


def test_a_teleport_turns_nobody():
    row = lambda t, x: {"position": {"time": t, "x": x, "y": 0, "z": 1}}
    history = {"ann": [row(0.0, 0), row(5.0, 9)], "ann_teleport_1": [{"event": {"start_time": 4.0, "duration": 1.0}}, {"involved_entity": "ann"}, {"event_state": {"time": 5.0, "value": "complete"}}]}
    assert turns(walk("ann", history, None), []) == []
    del history["ann_teleport_1"]
    assert turns(walk("ann", history, None), []) == [[0.0, "right"]]


@pytest.mark.parametrize("figure", ["picture", "sprite"])
def test_somebody_walking_is_drawn_from_their_side_at_that_time_on_the_same_feet(tmp_path, monkeypatch, figure):
    sides = "- sprite: {palette: 'a=#111111 b=#222222', pixels: 'aaaa .aa.', side: 'bb.. bb..', left: '..bb ..bb'}\n"
    steps = "- position: {x: 4, y: 0, z: 1.0, time: 3.0}\n- position: {x: 4, y: 0, z: 1.0, time: 5.0}\n- facing: {x: 0, y: 1, time: 5.0}\n"
    monkeypatch.setitem(globals(), "WORLD", WORLD + (PICTURE.lstrip() if figure == "picture" else sides) + steps)
    page, data = build(tmp_path)
    ground, body = data["scene"]
    who = next(i for i in data["items"] if i["id"] == "walker")
    assert body["who"] == body["m"] == "walker" and [p[0] for p in data["movers"]["walker"]] == [0.0, 3.0, 5.0]
    assert who["turns"] == [[0.0, "right"], [5.0, "back"]]
    views = {v[0].split()[0]: v for v in who["views"]}
    if figure == "sprite":
        assert "back" not in views  # so the page keeps to the front
        assert (views["right"][3], views["left"][3]) == (.25, -.25)  # a pixel over, to stand where the front does
        assert page.count(views["right"][1]) == 1
    else:
        assert views["left"][1] == views["right"][1] and (views["left"][2], views["right"][2]) == (1, 0)
        assert page.count(data["pics"]["pic:walker:side"]) == 1


WALL = "wall:\n- object: {type: wall}\n- position: {x: 2, y: -2, z: 0, time: 0.0}\n- dimensions: {x: 2, y: 1, z: 2, time: 0.0}\n"


@pytest.mark.parametrize("walks", [True, False])
@pytest.mark.parametrize("row, in_front", [("", True), ("- drawing_layer: {value: 0, time: 0.0}\n", False), ("- drawing_layer: 0\n", False)])
def test_somebody_behind_something_that_stands_is_drawn_over_it_unless_a_row_says_otherwise(tmp_path, monkeypatch, walks, row, in_front):
    """The page draws a moving body before what is in a higher layer (`l`) or, in its own layer, stands further south (`g`)."""
    step = "- position: {x: 4, y: 0, z: 1.0, time: 3.0}\n" if walks else ""
    monkeypatch.setitem(globals(), "WORLD", WORLD + step + row + WALL)
    page, data = build(tmp_path)
    body, = (d for d in data["scene"] if d.get("who") == "walker")
    wall = next(d for d in data["scene"] if "g" in d and "who" not in d)
    assert wall["g"] > body["g"] and ("m" in body) == walks
    assert (body["l"], wall["l"]) == (int(in_front), 0)
    assert (data["scene"].index(body) > data["scene"].index(wall)) == in_front
    assert "actors[0].l<d.l||(!E&&actors[0].l===d.l&&d.g>actors[0].g)" in page


def test_a_row_puts_a_thing_over_people_and_what_is_worn_goes_with_its_wearer(tmp_path, monkeypatch):
    hat = "hat:\n- object: {type: object}\n- parent: walker\n- position: {x: 0, y: 0, z: 1.8, time: 0.0}\n- dimensions: {x: .3, y: .3, z: .2, time: 0.0}\n"
    friend = "friend:\n- object: {type: person}\n- position: {x: 0, y: 3, z: 1.0, time: 0.0}\n- sprite: {palette: 'b=#222222', pixels: 'bb bb'}\n"
    monkeypatch.setitem(globals(), "WORLD", WORLD + hat + friend + WALL + "- drawing_layer: {value: 2, time: 0.0}\n")
    _, data = build(tmp_path)
    layers = [d["l"] for d in data["scene"]]
    assert layers == sorted(layers) and set(layers) == {0, 1, 2}
    assert [d["who"] for d in data["scene"] if "who" in d] == ["friend", "walker"]  # the farther one first
    assert drawing_layer("hat", {"hat": {"parent": "ann"}, "ann": {"object": {"type": "person"}, "drawing_layer": {"value": 3}}}) == 3


@pytest.mark.slow
def test_a_recorded_facing_keeps_its_history_and_moves_nothing(tmp_path):
    from unittest.mock import MagicMock

    from emc2p.registrar import Registrar
    from story_simulator import core

    registrar, session = Registrar(), MagicMock()
    registrar.update(input_dirs=[str(ROOT / "manifest")])
    core.registrar_sessions.set_registrar(session, registrar, export_dir=tmp_path)
    write = lambda text: core.registrar_sessions.update_registry(session, text)
    write("ann:\n- object: {type: person}\n- position: {x: 1, y: 2, z: 1, time: 0.0}\n- facing: {x: 0, y: 1, time: 1.0}\n")
    write("ann:\n- facing: {x: 1, y: 0, time: 2.0}\n")
    rows = lambda part: [r for f in (tmp_path / part).glob("*.yaml") for r in yaml.safe_load(f.read_text())["ann"]]
    ways = lambda part: [(r["facing"]["x"], r["facing"]["y"]) for r in rows(part) if "facing" in r]
    assert ways("world") == [(1, 0)] and sorted(ways("world_history")) == [(0, 1), (1, 0)]
    assert len([r for r in rows("world_history") if "position" in r]) == 1


def test_the_story_marks_what_the_player_was_away_for():
    size = lambda t, x: {"dimensions": {"time": t, "x": x}}
    player = [size(None, .45), size(20.5, None), size(90.0, .45)]
    story = [{"t": t, "text": ""} for t in (1.0, 21.0, 50.0, 80.0, 95.0, 99.0)]
    mark_unseen(story, player)
    assert [s["t"] for s in story if s.get("unseen")] == [50.0, 80.0]  # it left during 21 and was back during 95
    late = [{"t": 80.0, "text": ""}]
    mark_unseen(late, player, 60.0)  # a page that begins while it is away
    assert late[0]["unseen"]
    alone = [{"t": 1.0, "text": ""}]
    mark_unseen(alone, [])
    assert "unseen" not in alone[0]


def test_a_picture_goes_under_the_passage_that_tells_its_moment(tmp_path):
    (tmp_path / "viewer.yaml").write_text("sight:\n- story_picture: {time: 2.5, asset: player_picture, alt: Somebody}\n")
    story = [{"t": t, "text": ""} for t in (1.0, 3.0, 4.0)]
    story_pictures(tmp_path, story)
    assert [len(s.get("pics", [])) for s in story] == [0, 1, 0]
    assert story[1]["pics"][0]["alt"] == "Somebody" and story[1]["pics"][0]["src"].startswith("data:image/webp")
    fresh = [{"t": 3.0, "text": ""}]
    story_pictures(tmp_path, fresh, 2.8)
    assert "pics" not in fresh[0]

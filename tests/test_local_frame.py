"""Tests that a scene's own metres and the larger place around it stay one and the same.

Components
----------
- how: How are a scene's middle and directions tested against the save's sourced values?
- how_parent: story_sim_project_tooling_tests
"""

import json
import re
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_world_viewer import write_viewer  # noqa: E402
from viewer_map import on_page  # noqa: E402

from story_simulator.local_frame import LocalFrame  # noqa: E402

FILES = ("scenario.yaml", "world/session.yaml", "world_history/session.yaml")
dot = lambda a, b: sum(p * q for p, q in zip(a, b))


def rows(who: str, kind: str, file: str = FILES[1]) -> list[dict]:
    """The rows of one component on one of Shore's entities."""
    return [r[kind] for r in yaml.safe_load((ROOT / "data/shore" / file).read_text())[who] if kind in r]


@pytest.mark.parametrize("who", ["shore_site", "shore_city_map"])
def test_a_frame_has_right_angles_and_is_the_same_in_every_file(who):
    (row,), *others = (rows(who, "local_frame", f) for f in FILES)
    assert all(copies and all(copy == row for copy in copies) for copies in others)  # the history keeps taken-back copies too
    frame = LocalFrame.of(row)
    axes = frame.east, frame.north, frame.up
    for n, a in enumerate(axes):
        for m, b in enumerate(axes):
            assert dot(a, b) == pytest.approx(float(n == m), abs=1e-12)
    e, n = frame.east, frame.north
    assert (e[1] * n[2] - e[2] * n[1], e[2] * n[0] - e[0] * n[2], e[0] * n[1] - e[1] * n[0]) == pytest.approx(frame.up)  # right-handed


def test_the_frame_says_what_the_sourced_values_say():
    frame, told = LocalFrame.of(rows("shore_site", "local_frame")[0]), {r["quantity"]: r["text"] for r in rows("shore_site", "reference_value")}
    for quantity, value in {"Middle of the shoreline in the simulation box": frame.origin, "Direction of x (east-like)": frame.east,
                            "Direction of y (north-like)": frame.north, "Direction of z (up)": frame.up}.items():
        assert [float(v) for v in told[quantity].split(",")] == pytest.approx(value, abs=1.1e-5)
    assert told["Scale"] == f"1 Mpc/h = {frame.metres_per_unit / 1000:g} km"


def test_places_go_out_and_back_also_over_the_edge_of_the_box():
    frame = LocalFrame.of(rows("shore_site", "local_frame")[0])
    for place in ((0, 0, 0), (1.5, -8, 1.0), (-300, 4000, 55)):
        assert frame.inward(frame.outward(place)) == pytest.approx(place, abs=1e-6)
    assert frame.outward((0, 0, 5000)) == pytest.approx([o + u for o, u in zip(frame.origin, frame.up)])
    edge = LocalFrame((24.9, 0.1, 5), (0, 1, 0), (0, 0, 1), 5000, 25)
    assert edge.east == (1, 0, 0)
    out = edge.outward((1000, -1000, 0))
    assert out == pytest.approx((0.1, 24.9, 5)) and edge.inward(out) == pytest.approx((1000, -1000, 0))


def test_a_spot_is_found_on_the_page_between_the_places_a_map_lists():
    around = LocalFrame((0, 0, 0), (0, 1, 0), (0, 0, 1), 5000)
    grid = [(x / 10, y / 10) for x in range(-6, 7) for y in range(-6, 7)]
    page = [(5 * x + 1, 5 * y + (9 if x > 0.35 else 0)) for x, y in grid]  # moved over, and cut apart in the east
    drawn = {"radius": 22.5, "places": [(x, y, 0) for x, y in grid], "page": page}
    found = on_page(drawn, around, [(0.03, 0.12, 0), (0.33, 0, 0), (0, 0, 2)])
    assert found[0] == pytest.approx((1.15, 0.6), abs=0.02)
    assert found[1] == pytest.approx((2.65, 0), abs=0.1)
    assert found[2] is None


def page_of(save: Path, out: Path) -> tuple[str, dict]:
    """The page of a save, and the data in it."""
    write_viewer(save, out)
    text = out.read_text()
    return text, json.loads(re.search(r"const D=(.*?);\nconst \$", text, re.S)[1])


def test_shore_has_a_map_with_the_player_on_it(tmp_path):
    text, data = page_of(ROOT / "data/shore", tmp_path / "page.html")
    assert "t-place" in text and len(re.sub(r"data:image/[^\"\\\\]+", "", text)) < 1_500_000  # besides the pictures
    assert [(m["radius"], m["steepest"]) for m in data["maps"]] == [(16.0, 45.0), (3.0, 45.0)]
    for m in data["maps"]:
        _, x, y = m["here"][0]
        assert 0.6 < (x * x + y * y) ** 0.5 < 0.8 and y > 0  # Shore lies 740 m from the city, toward the water


def test_a_save_that_names_no_map_has_no_such_tab(tmp_path):
    for part in ("world", "world_history"):
        (tmp_path / part).mkdir()
        (tmp_path / part / "session.yaml").write_text((ROOT / "data/shore" / part / "session.yaml").read_text())
    text, data = page_of(tmp_path, tmp_path / "page.html")
    assert "maps" not in data and "t-place" not in text and "MAP_TAB" not in text

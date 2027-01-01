"""The world explorer's data: packing, and where water goes when seas rise."""
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("skimage")
pytest.importorskip("h5py")
pytest.importorskip("matplotlib")
sys.path[:0] = [str(Path(__file__).parents[1] / "apps/cosmic_web"), str(Path(__file__).parents[1] / "scripts")]
import build as b  # noqa: E402
import build_world as w  # noqa: E402


def test_packing_loses_nothing():
    values = np.random.default_rng(0).integers(0, 65535, (8, 6, 4)).astype("u2")
    assert (w.unpacked(w.packed(values, (0, 0, 1)), "u2", values.shape, (0, 0, 1)) == values).all()
    small = values.astype("u1")
    assert (w.unpacked(w.packed(small, (2,)), "u1", small.shape, (2,)) == small).all()


def test_steps_come_back_within_half_a_step():
    values = np.linspace(-226.5, 9.3, 1000)
    whole, (low, size) = w.steps(values, 65535)
    assert np.abs(low + whole * size - values).max() <= size / 2 * 1.001


def test_a_place_goes_to_the_middle_and_back():
    box, middle = 25.0, np.array([9.8, 11.9, 8.3])
    town = np.array([9.148, 23.9, 15.449])
    at = np.array(w.told(town, np.eye(3), middle, box)["at"])
    assert (np.abs(at) <= box / 2).all()
    assert np.allclose((at + middle) % box, town, atol=1e-4)


def two_basins():
    """Two valleys, floors at 0 and 2, with a pass at 5 between them on one side and walls of 9 elsewhere; and a dry hollow behind a sill at 7."""
    line = np.array([9, 4, 0, 4, 5, 3, 2, 6, 7, 6.5, 8, 9], float)
    high = np.broadcast_to(line[:, None, None], (12, 12, 12)).copy()
    return high, np.ones(high.shape, bool), (high <= 2.5)


def test_seas_know_their_pass_and_what_lies_behind_a_sill():
    high, free, water = two_basins()
    whose, behind, levels, passes = w.seas(high, free, water, 10)
    assert len(levels) == 2
    assert passes[0, 1] == passes[1, 0] == 5
    assert whose[2, 0, 0] != whose[6, 0, 0]
    assert behind[9, 0, 0] == pytest.approx(0.5)  # the hollow at 6.5 floods only when the sea is over 7
    assert behind[1, 0, 0] == 0


def test_matter_flowing_away_from_a_lump_rises_and_matter_falling_in_does_not():
    grid, box = 32, 8.0
    off = (np.moveaxis(np.indices((grid,) * 3), 0, -1) + 0.5) * box / grid - box / 2
    far = np.linalg.norm(off, axis=-1)
    pull = b.gravity(1 + 50 * np.exp(-(far**2) / 0.5), box)
    away = np.moveaxis(off / far[..., None], -1, 0) * 100
    near = (far > 0.5) & (far < 2.5)
    out, into = b.rising(away, pull)[near], b.rising(-away, pull)[near]
    assert (out > 0).all() and (into < 0).all()
    assert np.allclose(np.abs(out), np.abs(into))  # rising or falling, the absolute value is the same
    assert np.allclose(out, 100 * np.linalg.norm(pull, axis=0)[near], rtol=0.05)  # whole vectors, not directions


def test_only_rising_matter_glows_however_much_ground_is_asked_for():
    values = np.concatenate([-np.arange(1, 98.0), [1.0, 2.0, 3.0]])  # 3% rises, the top 5% would reach into what falls
    assert np.quantile(values, 0.95) < 0 < b.least_rise(values) < 1


def test_only_flow_through_the_ground_counts_and_in_or_out_are_opposite():
    slope = np.exp(-np.arange(16) / 4)[:, None, None] * np.ones((16, 16, 16))  # flat ground with up along the first axis
    inner = (slice(1, -1),) * 3  # the box repeats, so its first and last layers have a cliff between them
    flow = lambda *v: np.broadcast_to(np.array(v, float)[:, None, None, None], (3, 16, 16, 16))
    assert np.allclose(b.through(flow(0, 30, -40), slope), 0, atol=1e-4)
    assert np.allclose(b.through(flow(50, 30, -40), slope)[inner], 50, rtol=1e-5)
    assert np.allclose(b.through(flow(-50, 0, 0), slope)[inner], -50, rtol=1e-5)


def test_only_flow_along_the_ground_counts_whichever_way_it_goes():
    slope = np.exp(-np.arange(16) / 4)[:, None, None] * np.ones((16, 16, 16))
    inner = (slice(1, -1),) * 3
    flow = lambda *v: np.broadcast_to(np.array(v, float)[:, None, None, None], (3, 16, 16, 16))
    assert np.allclose(b.along(flow(0, 30, -40), slope), 50, rtol=1e-5)
    assert np.allclose(b.along(flow(0, -30, 40), slope), 50, rtol=1e-5)
    assert np.allclose(b.along(flow(50, 0, 0), slope)[inner], 0, atol=0.1)
    assert np.allclose(b.along(flow(-50, 30, -40), slope)[inner], 50, rtol=1e-4)


def test_flow_along_the_ground_is_the_cross_product_with_the_way_out():
    x, y, z = (np.indices((16, 16, 16)) - 7.5) * 1.0
    way, flow = np.array([2, -1, 2]) / 3, np.array([10.0, 70.0, -20.0])
    tilted, inner = np.exp(-(way[0] * x + way[1] * y + way[2] * z) / 4), (slice(1, -1),) * 3
    seen = b.along(np.broadcast_to(flow[:, None, None, None], (3, 16, 16, 16)), tilted)[inner]
    assert np.allclose(seen, np.linalg.norm(np.cross(flow, way)), rtol=1e-4)


def tilt(degrees, speed=80.0):
    """Flow over flat ground at this angle to it, and that ground without the cliff where the box repeats."""
    slope = np.exp(-np.arange(16) / 4)[:, None, None] * np.ones((16, 16, 16))
    v = speed * np.array([np.sin(np.radians(degrees)), np.cos(np.radians(degrees)), 0])
    return np.broadcast_to(v[:, None, None, None], (3, 16, 16, 16)), slope


def test_only_flow_flatter_than_the_largest_angle_lights_the_ground():
    seen = lambda degrees, most, speed=80.0: float(b.sliding(*tilt(degrees, speed), most)[8, 8, 8])
    along = lambda degrees: 80 * np.cos(np.radians(degrees))
    assert seen(30, 45) == pytest.approx(along(30), rel=1e-4) == seen(-30, 45)
    assert seen(60, 45) == seen(46, 45) == 0
    assert 0 < seen(43, 45) < along(43)  # the edge is soft
    assert seen(0, 0) == seen(20, 0) == 0
    assert seen(0, 45) == pytest.approx(80, rel=1e-4)
    assert seen(80, 90) == pytest.approx(along(80), rel=1e-3)
    assert seen(90, 90) == pytest.approx(0, abs=1e-2)
    assert seen(30, 45, 160) == pytest.approx(2 * seen(30, 45), rel=1e-4)  # twice as fast is twice as bright
    assert seen(30, 45, 0) == 0


def test_the_page_blends_slants_to_the_right_angle_on_bent_ground():
    grid = 48
    off = np.moveaxis(np.indices((grid,) * 3), 0, -1) - grid / 2 + 0.5
    far = np.linalg.norm(off, axis=-1)
    ball = b.SURFACE * np.exp(4 - far)  # a small ball, whose ground bends within a few cells
    flow = np.broadcast_to(np.array([0.0, 0.0, 50.0])[:, None, None, None], (3, *ball.shape))
    kept = w.slants(flow, ball)
    way = np.random.default_rng(0).normal(size=(500, 3))
    way /= np.linalg.norm(way, axis=1)[:, None]
    seen = w.map_coordinates(kept, (4 * way + grid / 2 - 0.5).T, order=1)
    assert np.abs(np.degrees(np.arcsin(np.clip(seen, -1, 1)) - np.arcsin(way[:, 2]))).mean() < 3
    assert abs(np.polyfit(way[:, 2], seen, 1)[0] - 1) < 0.02


@pytest.mark.parametrize("kind", ["along", "through", "rising", "vertical", "heat"])
def test_all_ground_is_as_bright_as_midday_on_average_however_much_glows(kind):
    rng = np.random.default_rng(1)
    area, measure = rng.uniform(0.2, 1.8, 50_000), rng.lognormal(0, 0.7, 50_000)
    turned = np.degrees(np.arcsin(rng.random(50_000)))
    lit = {}
    for asked in (15, 30, 45, 60) if kind == "along" else (0.02, 0.05, 0.1, 0.2):
        glow = measure * np.clip((asked - turned) / b.FADE, 0, 1) if kind == "along" else np.maximum(np.log(measure / np.quantile(measure, 1 - asked)), 0)
        given = np.minimum(glow, 4) * b.as_midday(glow, area)
        assert (given * area).sum() / area.sum() == pytest.approx(1)
        lit[asked] = (area[glow > 0].sum() / area.sum(), given[glow > 0].mean())
    shares, brightness = zip(*lit.values())
    assert list(shares) == sorted(shares) and list(brightness) == sorted(brightness, reverse=True)
    assert np.allclose(np.multiply(shares, brightness), 1, rtol=0.05)  # half as much lit ground is twice as bright


def test_dark_ground_stays_dark_at_midday():
    assert b.as_midday(np.zeros(5), np.ones(5)) == 0


def test_the_page_uses_the_same_midday():
    page = (Path(b.__file__).parent / "world.html").read_text()
    assert f"MIDDAY={b.MIDDAY:.0e}".replace("e+05", "e5") in page


def test_the_page_opens_with_the_settings_the_user_chose():
    page = (Path(b.__file__).parent / "world.html").read_text()
    usual = page[page.index("const USUAL=") : page.index("let S=fresh()")]
    for part in ("level:-1.5712", "share:.0069", "angle:6", "scale:5", "reach:.7", 'source:"along"', "bright:.617", "midday:true", "exposure:1", "rock:LIMESTONE", 'color:MIXED', "own:[]",
                 "city:null", "windows:true", "fill:.32", "at:[-.6366,-4.1901,7.0647]", "dir:unit([-.2801,-.9127,.2976])", "dist:23.2771", "cut:0", "up:unit([-.7894,-.1912,.5833])"):
        assert part in usual
    assert w.LOWERED == -1.5712


def hill(degrees, way):
    """The logarithm of density in a cube 1 wide, over flat ground through its middle that slopes this much against `way`'s up."""
    at = (np.moveaxis(np.indices((64,) * 3), 0, -1) + 0.5) / 64 - 0.5
    out = np.cos(np.radians(degrees)) * way[2] + np.sin(np.radians(degrees)) * way[0]
    return -at @ out


@pytest.mark.parametrize("degrees", [0, 6, 25])
def test_how_level_a_citys_ground_is_goes_by_the_citys_own_up(degrees):
    way = np.array([[0.6, 0, 0.8], [0, 1, 0], [-0.8, 0, 0.6]])
    slope, relief = w.lie(hill(degrees, way), 1.0, way, 0.1)
    assert slope == pytest.approx(degrees, abs=0.6)
    assert relief == pytest.approx(0.2 * np.tan(np.radians(degrees)), abs=0.006)


def test_shore_city_is_near_the_users_pick_and_the_page_looks_over_it_to_the_strait():
    import ocean

    assert np.linalg.norm(ocean.SITE - ocean.WANTED) * b.SCALE < 3
    assert 0.5 < np.linalg.norm(ocean.SITE - ocean.HOMES) * b.SCALE < 0.7  # half the city inland of the houses
    away = ocean.WATCHED - ocean.SITE
    assert 10 < np.linalg.norm(away - 25 * np.round(away / 25)) * b.SCALE < 20
    page = (Path(b.__file__).parent / "world.html").read_text()
    assert "to=c.watched&&add(c.watched,c.at,-1)" in page


def test_ground_between_hides_a_place_and_ground_beside_the_line_does_not():
    wall = lambda p: np.where((np.abs(p[:, 0] - 0.5) < 0.05) & (p[:, 1] < 0.3), 1.0, -1.0)
    places = np.array([[1.0, 0, 0], [1.0, 1.0, 0], [0.4, 0, 0]])
    assert w.in_sight(wall, np.zeros(3), places).tolist() == [False, True, True]


def ask_page(question, *names):
    """What the page's own functions of these names answer to a question."""
    if not shutil.which("node"):
        pytest.skip("needs node")
    page = (Path(b.__file__).parent / "world.html").read_text()
    basics = page[page.index("const add=") : page.index("const turn=")] + page[page.index("const COLORS=") : page.index("let S=fresh()")]
    found = [next(line for line in page.splitlines() if line.startswith(f"const {name}=")) for name in names]
    answer = subprocess.run(["node", "-e", "const BOX=25,HALF=12.5,LEVEL=.9;" + basics + "\n".join(found) + f"\nconsole.log(JSON.stringify({question}))"], capture_output=True, text=True, check=True)
    return json.loads(answer.stdout)


@pytest.mark.parametrize("degrees, kind", [(0, 2), (20, 2), (30, 1), (89, 1), (91, 0), (180, 0)])
def test_gravity_lines_stand_out_of_the_ground_against_the_pull_or_along_it_where_it_pulls_one_off(degrees, kind):
    out = [math.sin(math.radians(degrees)), 0, math.cos(math.radians(degrees))]
    line = ask_page(f"leaning([0,0,1],{json.dumps(out)})", "leaning")
    assert line == {"way": [0, 0, 1 if kind else -1], "kind": kind}
    assert np.dot(line["way"], out) > 0


def test_gravity_lines_mean_the_same_as_in_the_dark_matter_explorer():
    folder = Path(b.__file__).parent
    page, other = (folder / "world.html").read_text(), (folder / "template.html").read_text()
    assert f"LEVEL={b.LEVEL}".replace("0.", ".") in page
    drawn = page[page.index("KINDS[3]=") :]
    colours = [[float(v) for v in part.split(",")] for part in re.findall(r"vec3\(([\d.,]+)\)", drawn[: drawn.index("\n")])]
    listed = re.search(r"strokeStyle=\['(#\w+)','(#\w+)','(#\w+)'\]\[a\.kind\]", other).groups()
    for colour, name in zip(colours, listed, strict=True):
        assert name in page
        assert np.allclose(np.multiply(colour, 255), [int(name[i : i + 2], 16) for i in (1, 3, 5)], atol=0.6)


def restored(kept):
    page = (Path(b.__file__).parent / "world.html").read_text()
    body = page[page.index("const restore=") : page.index("const save=")]
    return ask_page(f"(()=>{{let S=fresh();{body};restore({json.dumps(kept)});return S;}})()")


def test_the_gravity_switch_is_off_at_first_and_kept():
    assert restored(None)["gravity"] is False
    assert restored({"sea": {}})["gravity"] is False
    assert restored({"sea": {}, "gravity_lines": True})["gravity"] is True
    assert "gravity_lines:S.gravity" in (Path(b.__file__).parent / "world.html").read_text()


def test_the_person_is_the_base_body_and_as_tall_as_a_person():
    sys.path.insert(0, str(Path(b.__file__).parents[2] / "scripts/sprite_drafts"))
    import base_template as body

    page = (Path(b.__file__).parent / "world.html").read_text()
    views = json.loads(page[page.index("const VIEWS=") + 12 :].split(";\n")[0])
    for ours, theirs in zip(views, (body.FRONT, body.SIDE, body.BACK), strict=True):
        assert [row.rstrip() for row in ours.split("/")] == [row.replace(".", " ").rstrip() for row in theirs.splitlines()]
    dyes = dict(re.findall(r'(\w):"(#\w+)"', page[page.index("const DYES=") :].split(";\n")[0]))
    assert dyes == dict(part.split("=") for part in body.PALETTE.split())
    rows = [i for i, row in enumerate(body.FRONT.splitlines()) if row.strip(".")]
    assert rows[-1] - rows[0] + 1 == 26 and rows[-1] == 27  # the drawing's soles are on its last row
    tall = float(re.search(r"const TALL=([\d.]+),HEAD=26,VOXEL=TALL/1000/HEAD;", page).group(1))
    assert tall == 1.8


@pytest.mark.parametrize("slope", [0, 0.05, 0.2])
def test_the_person_stands_with_both_feet_on_the_ground(slope):
    page = (Path(b.__file__).parent / "world.html").read_text()
    code = page[page.index("const footing=") : page.index("const embody=")]
    ground = f"land=p=>{slope}*p[0]+.01-p[2],S={{scale:5}},VOXEL=.0018/26;"
    feet = ask_page(f"(()=>{{const {ground}{code};const p=placed([2,3,.0101+2*{slope}],[0,0,1],[0,1,0]);return [-4,4].flatMap(x=>[-2,3].map(y=>(p[2]-(.01+{slope}*(p[0]+x*VOXEL/5)))*5e6));}})()")
    assert max(feet) == pytest.approx(0, abs=1)  # millimeters over the ground, at the corners of the boots
    assert min(feet) == pytest.approx(-8 * 1800 / 26 * slope, abs=1)


def test_the_city_stands_there_at_first_and_the_choice_of_a_person_is_kept():
    assert restored(None)["shows"] == restored({"sea": {}, "city": {"shows": "tree"}})["shows"] == "city"
    kept = {"sea": {}, "city": {"shows": "person"}, "camera": {"looks_at_from_middle": [1, 2, 3], "eye_direction": [0, 0, 1], "up": [0, 1, 0], "distance": 0.00116}}
    assert restored(kept)["shows"] == "person"
    assert restored(kept)["camera"]["dist"] == 0.00116
    assert restored(kept | {"city": {}})["camera"]["dist"] == 0.05


def lines_by_the_shore():
    """Where the page puts lines on ground that rises to the right out of a level sea, with gravity straight down."""
    page = (Path(b.__file__).parent / "world.html").read_text()
    code = page[page.index("const onWater=") : page.index("const waves=")] + page[page.index("const root=") : page.index("const grown=")]
    code += next(line for line in page.splitlines() if line.startswith("const sizeOf="))
    code += "\n" + "\n".join(next(line for line in page.splitlines() if line.startswith(f"const {name}=")) for name in ("keyOf", "grad")) + "\n"
    ground = next(line.split("//")[0] for line in page.splitlines() if line.startswith("const onGround="))
    world = "const CELL=BOX/128,land=p=>.3*p[0]-p[2]+.003,sea=p=>.5*(.2-p[2]),phi=p=>p[2];"
    seek = """const s=G.stalks={sets:Array.from({length:FINEST+1},()=>new Map())},out=[];
    for(let k=3;k<7;k++)for(let i=0;i<4000;i++){const p=[(i*.8191)%1*4-1.5,(i*.6711)%1*4-2,(i*.5498)%1-.4];
     for(const [onto,holds,skin] of [[onGround,dry,land],[onWater,afloat,sea]]){const q=onto(p);if(holds(q))root(q,k,out,skin);}}return out;"""
    return ask_page(f"(()=>{{const G={{}};{world}{code};{ground};{seek}}})()", "leaning")


def test_gravity_lines_stand_on_the_water_and_not_under_it():
    lines = lines_by_the_shore()
    water, ground = [q for q in lines if q[8]], [q for q in lines if not q[8]]
    assert len(water) > 50 and len(ground) > 50
    assert max(abs(q[2] - 0.2) for q in water) < 1e-3
    assert all(q[2] >= 0.2 - 1e-9 for q in ground)  # none on the seabed
    assert all(0.3 * q[0] + 0.003 <= q[2] for q in water)  # none within the land
    assert all(q[7] == 2 and q[4:7] == pytest.approx([0, 0, 1]) for q in water)  # a settled sea is level


def test_gravity_lines_neither_double_nor_leave_a_gap_at_the_shore():
    lines = np.array([q[:4] for q in lines_by_the_shore()], float)
    shore = lines[(abs(lines[:, 0] - (0.2 - 0.003) / 0.3) < 0.3) & (abs(lines[:, 1]) < 1.5)]
    apart = np.linalg.norm(shore[:, None, :3] - shore[None, :, :3], axis=-1) + 9 * np.eye(len(shore))
    finest = lines[:, 3].min()
    assert apart.min() >= 0.75 * finest
    assert apart.min(axis=1).max() < 3 * finest

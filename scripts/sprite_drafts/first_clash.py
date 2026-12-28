"""The first clash of the Allsides sparring bout, as a pixel-art illustration.

Bout time t = 2.533 s on Relere's sparring ground: the player's 100 J kick
at Owzek's legs meets Owzek's lifted, turned-out shin, 0.75 m apart centre
to centre, and each loses 18.75 J of binding energy. The two fighters are
the player's and Owzek's registry sprites (flat chibi, Apollo palette, no
outlines, parts split by a darker mid-tone, eyes only and never a mouth)
redrawn at 4 px per sprite pixel in fighting poses, seen side-on from a
little above (a 3/4 view, never top-down), with the sparring ground behind
them: raked packed earth, the white plank edge, the pale beam frames at the
corners, the bench with Owzek's stool, strongbox and red ledger, the
Towers' mountain to the north, and the three other gods watching from
their edges (Anhes north, Instes west, Dolris east, from their own
sprites). Drawn at 320 x 180 logical pixels and upscaled x4 nearest
neighbour.

Run with the project venv from the repository root:
``uv run python scripts/sprite_drafts/first_clash.py``; writes
``docs/combat/art/first_clash.png`` (and ``first_clash_1x.png``).

Components
----------
- how: How does the first clash of the sparring bout look?
- how_parent: base_fight
"""
import math
import os
import sys

import yaml
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
from render_top_down import sprite_image  # noqa: E402

W, H, SCALE = 320, 180, 4
OUT = os.path.join(ROOT, "docs", "combat", "art", "first_clash.png")
WORLD = os.path.join(ROOT, "data", "allsides", "world", "session.yaml")

# Apollo (lospec) colours used here, by name.
A = {
    "navy0": "#172038", "navy1": "#253a5e", "navy2": "#3c5e8b", "blue": "#4f8fba", "sky": "#73bed3", "pale": "#a4dddb",
    "brown0": "#4d2b32", "brown1": "#7a4841", "brown2": "#ad7757", "tan": "#c09473", "sand": "#d7b594", "cream": "#e7d5b3",
    "rust0": "#341c27", "rust1": "#602c2c", "ochre": "#be772b", "brass": "#de9e41", "gold": "#e8c170",
    "red": "#a53030", "plumred": "#752438",
    "ink": "#090a14", "g0": "#151d28", "g1": "#202e37", "g2": "#394a50", "g3": "#577277", "g4": "#819796",
    "g5": "#a8b5b2", "g6": "#c7cfcc", "white": "#ebede9",
}

# The fighters' own sprite palettes (data/allsides/world/session.yaml).
PLAYER = {"k": "#2b2d3a", "h": "#577277", "s": "#c7cfcc", "e": "#090a14", "c": "#a8b5b2", "d": "#819796", "b": "#394a50",
          "bd": "#202e37"}  # bd: the trousers' darker mid-tone, splitting the two legs
OWZEK = {"s": "#819796", "t": "#577277", "e": "#090a14", "c": "#253a5e", "d": "#172038", "w": "#4d2b32", "g": "#de9e41",
         "r": "#a53030", "q": "#752438", "wd": "#341c27"}  # wd: the plum's darker mid-tone


def quad(d, p0, p1, w0, w1, fill):
    """Fill a limb: a four-sided band from p0 (w0 wide) to p1 (w1 wide)."""
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0) or 1
    nx, ny = -(y1 - y0) / L, (x1 - x0) / L
    pts = [(x0 + nx * w0 / 2, y0 + ny * w0 / 2), (x1 + nx * w1 / 2, y1 + ny * w1 / 2),
           (x1 - nx * w1 / 2, y1 - ny * w1 / 2), (x0 - nx * w0 / 2, y0 - ny * w0 / 2)]
    d.polygon([(round(x), round(y)) for x, y in pts], fill=fill)


def rect(d, x0, y0, x1, y1, fill):
    """Fill the pixels x0..x1-1, y0..y1-1."""
    d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=fill)


# ---------------------------------------------------------------- background
def sky(d):
    """Flat Apollo bands from deep navy overhead down to pale at the horizon, stepped with a dither row."""
    bands = [(0, "navy1"), (14, "navy2"), (30, "blue"), (44, "sky"), (56, "pale")]
    for i, (y, c) in enumerate(bands):
        y1 = bands[i + 1][0] if i + 1 < len(bands) else 70
        rect(d, 0, y, W, y1, A[c])
        if i:  # a checker row where two bands meet
            prev = A[bands[i - 1][1]]
            for x in range(0, W, 2):
                d.point((x + (y % 2), y), fill=prev)


def mountain(d):
    """The Towers' mountain, 500 m north (right), with its cut face and the three stone tablets."""
    far = [(210, 70), (236, 40), (248, 44), (262, 24), (282, 34), (300, 28), (320, 40), (320, 70)]
    d.polygon(far, fill=A["g4"])
    near = [(220, 70), (240, 50), (250, 52), (262, 36), (286, 46), (304, 42), (320, 50), (320, 70)]
    d.polygon(near, fill=A["g3"])
    rect(d, 236, 46, 284, 70, A["g2"])  # the cut face
    for x, h in ((242, 14), (256, 18), (271, 12)):  # the tablets, oldest in the middle
        rect(d, x, 64 - h, x + 8, 64, A["g6"])
        rect(d, x, 64 - h, x + 8, 64 - h + 1, A["white"])
        rect(d, x + 7, 64 - h + 1, x + 8, 64, A["g5"])
    # the Towers road running off toward them
    d.polygon([(255, 70), (265, 70), (280, 76), (266, 76)], fill=A["cream"])
    # Relere's white floor and the rooms far off to the south (left)
    rect(d, 0, 62, 120, 70, A["white"])
    for x, w, h in ((8, 22, 8), (40, 16, 6), (70, 26, 9)):
        rect(d, x, 70 - h, x + w, 70, A["g6"])
        rect(d, x, 70 - h, x + w, 71 - h, A["white"])


def ground(d):
    """Raked packed earth from the far plank to the bottom of the frame, with rake lines and old footprints."""
    rect(d, 0, 70, W, H, A["tan"])
    rect(d, 0, 70, W, 78, A["sand"])
    # the far white plank edge
    rect(d, 0, 76, W, 79, A["white"])
    rect(d, 0, 79, W, 80, A["g5"])
    # rake lines, wider apart as they come nearer
    y, gap = 84, 4
    while y < H:
        for x in range(0, W, 1):
            if (x // (6 + gap)) % 2 == 0 or gap < 6:
                d.point((x, y), fill=A["brown2"])
        y += gap
        gap += 1
    # footprints from the approach, kept by the earth
    for x, yy in ((40, 150), (58, 154), (76, 148), (94, 153), (112, 149), (232, 150), (250, 154), (268, 149)):
        rect(d, x, yy, x + 6, yy + 2, A["brown1"])
        rect(d, x + 1, yy + 2, x + 5, yy + 3, A["brown1"])
    # the near plank, at the bottom
    rect(d, 0, 172, W, 176, A["white"])
    rect(d, 0, 176, W, 177, A["g5"])
    rect(d, 0, 177, W, H, A["tan"])


def frame(d, x, y, s):
    """A waist-high pale beam frame at a corner: posts and a top rail, open on every side (s = scale)."""
    wood, dark = A["cream"], A["tan"]
    rect(d, x, y - 14 * s, x + 2 * s, y, wood)
    rect(d, x + 18 * s, y - 14 * s, x + 20 * s, y, wood)
    rect(d, x + 6 * s, y - 16 * s, x + 8 * s, y - 2 * s, wood)  # the back post
    rect(d, x + 24 * s, y - 16 * s, x + 26 * s, y - 2 * s, wood)
    rect(d, x, y - 16 * s, x + 26 * s, y - 14 * s, wood)
    rect(d, x, y - 14 * s, x + 26 * s, y - 13 * s, dark)
    rect(d, x + 2 * s - 1, y - 13 * s, x + 2 * s, y, dark)


def bench(d):
    """The bench at the south edge (left), with Owzek's stool, strongbox and red ledger set down for the bout."""
    x, y = 20, 92
    rect(d, x, y, x + 40, y + 3, A["cream"])
    rect(d, x, y + 3, x + 40, y + 4, A["tan"])
    for px in (x + 2, x + 35):
        rect(d, px, y + 4, px + 3, y + 10, A["sand"])
    # the red ledger on the bench
    rect(d, x + 14, y - 3, x + 24, y, OWZEK["r"])
    rect(d, x + 14, y - 1, x + 24, y, OWZEK["q"])
    rect(d, x + 22, y - 3, x + 24, y - 1, A["cream"])
    # the stool
    sx = x + 46
    rect(d, sx, y + 1, sx + 10, y + 3, A["brown2"])
    rect(d, sx + 1, y + 3, sx + 3, y + 10, A["brown1"])
    rect(d, sx + 7, y + 3, sx + 9, y + 10, A["brown1"])
    # the strongbox, brass bound
    bx = x + 60
    rect(d, bx, y + 1, bx + 14, y + 10, A["brown1"])
    rect(d, bx, y + 1, bx + 14, y + 3, A["brown2"])
    rect(d, bx + 6, y + 4, bx + 8, y + 7, A["brass"])
    rect(d, bx, y + 1, bx + 1, y + 10, A["brass"])
    rect(d, bx + 13, y + 1, bx + 14, y + 10, A["brass"])


def gods_watching(img):
    """Anhes (north edge, right), Instes (west edge, far, with a rake) and Dolris (east edge, near, from behind)."""
    world = yaml.safe_load(open(WORLD))
    sprites = {g: next(c["sprite"] for c in world[g] if "sprite" in c) for g in ("anhes", "instes", "dolris")}

    def place(god, view, x, y, s):
        sp = dict(sprites[god])
        sp["pixels"] = sp[view]
        im = sprite_image(sp)
        im = im.resize((im.width * s, im.height * s), Image.NEAREST)
        img.alpha_composite(im, (x, y - im.height))
        return im

    d = ImageDraw.Draw(img)
    # Instes far off on the west edge, facing us, rake in hand
    d.line([(106, 62), (106, 84)], fill=A["brown1"])
    d.line([(103, 62), (109, 62)], fill=A["brown1"])
    place("instes", "pixels", 86, 84, 1)
    # Anhes at the north edge, turned toward the fighters
    place("anhes", "left", 282, 102, 2)
    # Dolris on the near (east) edge, seen from behind, cut by the frame
    place("dolris", "back", 6, 196, 3)


# ---------------------------------------------------------------- fighters
def fist(d, x, y, skin, shade, facing):
    """A 7 x 7 fist, edged in the darker mid-tone, with its knuckle line in the darker mid-tone, on the side it faces."""
    d.rounded_rectangle([x - 1, y - 1, x + 7, y + 7], radius=2, fill=shade)  # split from what is behind it
    d.rounded_rectangle([x, y, x + 6, y + 6], radius=1, fill=skin)
    kx = x + 6 if facing > 0 else x
    d.line([(kx, y + 1), (kx, y + 5)], fill=shade)
    d.line([(x + 1, y + 6), (x + 5, y + 6)], fill=shade)


def player(d):
    """The player, facing right: weight on the standing leg, the other leg driven out at Owzek's shin, guard up."""
    P = PLAYER
    # far arm (rear guard), behind the torso: only the fist by the chin shows, drawn later
    # standing (far) leg, knee a little bent, foot pointing right
    quad(d, (131, 128), (127, 140), 11, 10, P["bd"])
    quad(d, (127, 140), (128, 149), 10, 9, P["bd"])
    rect(d, 122, 148, 138, 151, P["bd"])
    rect(d, 121, 151, 139, 154, P["k"])
    # torso, leaning back from the kick: shirt with the d fold lines
    d.polygon([(123, 96), (145, 95), (148, 128), (125, 129)], fill=P["c"])
    d.polygon([(128, 95), (140, 95), (137, 99), (131, 99)], fill=P["d"])  # collar fold
    d.line([(128, 102), (129, 127)], fill=P["d"], width=2)
    d.line([(141, 102), (143, 127)], fill=P["d"], width=2)
    # hips, trousers
    d.polygon([(124, 125), (148, 124), (150, 136), (126, 137)], fill=P["b"])
    # kicking (near) leg: thigh and shin straight out, rising a little, to the foot at Owzek's shin
    quad(d, (142, 131), (158, 129), 12, 11, P["b"])
    quad(d, (158, 129), (171, 126), 11, 9, P["b"])
    d.line([(142, 126), (144, 136)], fill=P["bd"])  # where the leg leaves the hip
    # the foot: sole toward Owzek, toes up, a dark sole like the sprite's
    d.polygon([(167, 120), (173, 119), (174, 132), (167, 131)], fill=P["b"])
    rect(d, 173, 118, 176, 133, P["k"])
    # head, side view facing right: hair behind and on top, face in front, one eye, brow, no mouth
    hx, hy = 112, 52
    d.rounded_rectangle([hx, hy, hx + 38, hy + 40], radius=12, fill=P["h"])
    d.rounded_rectangle([hx + 17, hy + 12, hx + 39, hy + 43], radius=7, fill=P["s"])
    rect(d, hx + 17, hy + 30, hx + 24, hy + 43, P["s"])
    rect(d, hx + 14, hy + 34, hx + 17, hy + 40, P["s"])  # jaw under the hair
    rect(d, hx + 31, hy + 16, hx + 38, hy + 18, P["d"])  # brow
    rect(d, hx + 32, hy + 21, hx + 35, hy + 31, P["e"])  # the eye
    rect(d, hx + 32, hy + 21, hx + 33, hy + 22, A["white"])
    rect(d, hx + 21, hy + 42, hx + 31, hy + 45, P["s"])  # neck
    rect(d, hx + 21, hy + 44, hx + 31, hy + 45, P["d"])
    # rear fist, by the chin
    fist(d, 147, 89, P["s"], P["d"], 1)
    # lead (near) arm: upper arm down from the shoulder, forearm rising to the fist held forward
    quad(d, (134, 100), (146, 108), 9, 8, P["c"])
    quad(d, (146, 108), (157, 91), 8, 7, P["c"])
    d.line([(136, 104), (145, 110)], fill=P["d"])
    d.line([(147, 111), (153, 101)], fill=P["d"])
    fist(d, 154, 84, P["s"], P["d"], 1)


def owzek(d):
    """Owzek, facing left: planted on the back foot, front leg lifted and shin turned out to meet the kick, guard up."""
    O = OWZEK
    # standing (far) leg under the coat: plum trouser, bare foot pointing left
    quad(d, (203, 128), (205, 149), 11, 10, O["wd"])
    rect(d, 196, 148, 212, 152, O["s"])
    rect(d, 196, 152, 212, 154, O["t"])
    # lifted (near) leg, drawn first so the coat skirt hangs over the hip: thigh up and forward to the
    # knee, shin turned out and angled down to meet the kick
    quad(d, (198, 128), (186, 111), 13, 12, O["w"])
    quad(d, (186, 111), (182, 136), 11, 10, O["w"])
    d.line([(181, 112), (177, 135)], fill=O["wd"])  # the shin's outer edge, turned to meet the foot
    d.line([(181, 107), (190, 107)], fill=O["wd"])  # the top of the knee
    # the bare foot, turned out under the shin
    d.polygon([(174, 135), (187, 135), (189, 140), (172, 140)], fill=O["s"])
    rect(d, 172, 140, 189, 141, O["t"])
    # the long ink-blue sleeveless coat, its skirt over the hip and swinging back off the lifted leg
    d.polygon([(186, 96), (208, 95), (212, 120), (219, 141), (200, 143), (194, 132), (189, 118)], fill=O["c"])
    d.line([(189, 118), (194, 132)], fill=O["d"], width=2)  # the skirt's front edge over the thigh
    d.line([(194, 132), (200, 142)], fill=O["d"], width=2)
    d.line([(203, 100), (213, 140)], fill=O["d"], width=2)  # the back fold
    # the plum tunic at the open front, the coat's dark edge and its brass clasps
    d.polygon([(186, 97), (190, 97), (190, 116), (188, 116)], fill=O["w"])
    d.line([(191, 97), (191, 117)], fill=O["d"], width=2)
    for y in (100, 107, 114):
        rect(d, 191, y, 195, y + 3, O["g"])
    # the brass chain, one link per promise, slung across the chest
    for i, (x, y) in enumerate([(193, 97), (195, 100), (197, 103), (199, 106), (202, 108), (205, 109)]):
        rect(d, x, y, x + 2, y + 2, O["g"] if i % 2 == 0 else A["ochre"])
    # head: bald slate grey, facing left, one eye, brow, ear shade, no mouth
    hx, hy = 179, 52
    d.rounded_rectangle([hx, hy, hx + 36, hy + 42], radius=15, fill=O["s"])
    rect(d, hx + 2, hy + 16, hx + 9, hy + 18, O["t"])  # brow
    rect(d, hx + 3, hy + 21, hx + 6, hy + 31, O["e"])  # the eye
    rect(d, hx + 5, hy + 21, hx + 6, hy + 22, A["white"])
    rect(d, hx + 21, hy + 22, hx + 24, hy + 31, O["t"])  # the ear
    rect(d, hx + 11, hy + 41, hx + 22, hy + 44, O["s"])  # neck
    rect(d, hx + 11, hy + 43, hx + 22, hy + 44, O["t"])
    # (the rear fist, by the chin on the far side, is hidden from here by the face and the lead arm)
    # lead (near) arm: plum sleeve from the shoulder, forearm rising to the fist held forward
    quad(d, (201, 98), (191, 102), 10, 9, O["wd"])
    quad(d, (191, 102), (177, 89), 9, 8, O["wd"])
    quad(d, (201, 98), (191, 101), 8, 7, O["w"])
    quad(d, (191, 101), (177, 89), 7, 6, O["w"])
    fist(d, 170, 81, O["s"], O["t"], -1)


# ---------------------------------------------------------------- the hit
def impact(d, cx, cy):
    """The shin-on-foot hit: a white star in gold and brass, with short burst rays."""
    for ang in range(0, 360, 30):
        r0, r1 = (9, 21) if ang % 60 == 0 else (8, 13)
        a = math.radians(ang + 15)
        d.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
               fill=A["white"] if ang % 60 == 0 else A["gold"], width=1)

    def star(r, ri, fill):
        pts = []
        for i in range(16):
            rr = r if i % 2 == 0 else ri
            a = math.radians(i * 22.5)
            pts.append((round(cx + rr * math.cos(a)), round(cy + rr * math.sin(a))))
        d.polygon(pts, fill=fill)

    star(6, 3, A["brass"])
    star(4, 2, A["gold"])
    rect(d, cx - 1, cy - 1, cx + 2, cy + 2, A["white"])


def motion(d):
    """Speed lines behind the kicking leg, and the recoil of Owzek's knocked-back shin."""
    for y, x0, x1 in ((126, 112, 136), (131, 104, 130), (138, 108, 134), (143, 116, 138)):
        rect(d, x0, y, x1, y + 1, A["white"])
    for y, x0, x1 in ((112, 218, 236), (120, 222, 242), (128, 224, 238)):
        rect(d, x0, y, x1, y + 1, A["white"])
    # the shin's arc back
    for i, (x, y) in enumerate([(166, 150), (170, 153), (175, 155), (181, 156)]):
        rect(d, x, y, x + 3, y + 1, A["g6"])


# ---------------------------------------------------------------- lettering
FONT = {  # 3 x 5
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001010010",
    "8": "111101111101111", "9": "111101111001111", ".": "000000000000010", "-": "000000111000000",
    "=": "000111000111000", " ": "000000000000000", "J": "001001001101111", "S": "111100111001111",
    "T": "111010010010010", "F": "111100110100100", "I": "111010010010111", "R": "110101110101101",
    "C": "111100100100111", "L": "100100100100111", "A": "010101111101101", "H": "101101111101101",
    "t": "010111010010011", "s": "000111110011111", "W": "101101101111101",
}


def text(d, x, y, s, fill, edge=None, k=1):
    """Write s in the 3 x 5 font at k px per dot, ringed one pixel round in edge (battle-number style)."""
    offsets = [(ox, oy) for ox in (-1, 0, 1) for oy in (-1, 0, 1) if ox or oy] if edge else []
    for (ox, oy), col in [(o, edge) for o in offsets] + [((0, 0), fill)]:
        cx = x
        for ch in s:
            for i, b in enumerate(FONT[ch]):
                if b == "1":
                    px, py = cx + (i % 3) * k + ox, y + (i // 3) * k + oy
                    rect(d, px, py, px + k, py + k, col)
            cx += 4 * k


def lettering(d):
    """The title, the bout time, and each fighter's lost binding energy, in battle-number style."""
    rect(d, 6, 6, 104, 24, A["navy0"])
    rect(d, 6, 6, 104, 7, A["white"])
    rect(d, 6, 23, 104, 24, A["white"])
    text(d, 11, 10, "FIRST CLASH", A["gold"], A["rust0"], k=2)
    text(d, 236, 8, "t = 2.53 s", A["white"], A["navy0"], k=2)
    text(d, 98, 36, "-18.75 J", A["white"], A["plumred"], k=2)
    text(d, 182, 36, "-18.75 J", A["white"], A["plumred"], k=2)


def draw():
    """Compose the whole scene and return the 1x image."""
    img = Image.new("RGBA", (W, H), A["tan"])
    d = ImageDraw.Draw(img)
    sky(d)
    mountain(d)
    ground(d)
    frame(d, 8, 88, 1)
    frame(d, 286, 88, 1)
    bench(d)
    gods_watching(img)
    d = ImageDraw.Draw(img)
    # ground shadows under both fighters
    d.ellipse([112, 150, 150, 156], fill=A["brown2"])
    d.ellipse([186, 150, 216, 156], fill=A["brown2"])
    motion(d)
    player(d)
    owzek(d)
    impact(d, 176, 126)
    lettering(d)
    frame(d, 292, 186, 3)  # the near corner frame, cut by the edge
    return img


def main():
    img = draw()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT.replace(".png", "_1x.png"))
    img.resize((W * SCALE, H * SCALE), Image.NEAREST).save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()

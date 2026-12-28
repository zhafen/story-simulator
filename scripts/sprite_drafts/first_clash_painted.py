"""The first clash of the Allsides sparring bout, as a painterly vector illustration.

The same moment as ``first_clash.py`` (bout time t = 2.533 s on Relere's
sparring ground): the player's kick at Owzek's legs meets Owzek's lifted,
turned-out shin, 0.75 m apart centre to centre, and each loses 18.75 J of
binding energy. Where that version is pixel art, this one is a layered SVG
in the manner of animated-film concept art: gradients and soft shading on
every form, a warm low sun behind the fighters giving them a rim light, a
cool fill from the front, a blurred (depth-of-field) background and
foreground, and a bright burst where foot meets shin.

The fighters are posed from joint positions in metres (side-on, seen from a
little above, never top-down) at natural adult proportions, so the real
spacing holds: the player stands at x = 0, Owzek at x = 0.75 m. Faces carry
eyes and brows only, never a mouth. Colours are the fighters' and watchers'
own sprite palettes (data/allsides/world/session.yaml); the watchers are the
three other gods at their edges (Instes far west with a rake, Anhes at the
north edge, Dolris on the near edge, from behind), and the background is the
sparring ground: raked earth, white plank edges, pale beam frames, the
bench with Owzek's stool, strongbox and red ledger, the Towers' mountain
with its three tablets, and Relere's white floor.

Run from the repository root:
``uv run python scripts/sprite_drafts/first_clash_painted.py``; writes
``docs/combat/art/first_clash_painted.svg`` and renders the 1600 x 900
``first_clash_painted.png`` beside it with headless Chrome.

Components
----------
- how: How does the first clash of the sparring bout look, painted?
- how_parent: base_fight
"""
import math
import os
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT_SVG = os.path.join(ROOT, "docs", "combat", "art", "first_clash_painted.svg")
OUT_PNG = os.path.join(ROOT, "docs", "combat", "art", "first_clash_painted.png")
W, H = 1600, 900

# metres -> pixels: the player's centre at X0, the ground under the fighters at Y0
S, X0, Y0 = 365.0, 600.0, 830.0
LIGHT = (0.75, -0.66)  # screen-space direction toward the sun (up and to the right, behind Owzek)

# Sprite palettes (data/allsides/world/session.yaml), with painted shade/light steps added.
PLAYER = {"skin": ("#8f9c9b", "#c7cfcc", "#eef1ec"), "hair": ("#2c3b40", "#577277", "#8aa3a3"),
          "shirt": ("#6f7f80", "#a8b5b2", "#e3e7e1"), "trou": ("#1f2a30", "#394a50", "#6a7e80"),
          "shoe": ("#14151d", "#2b2d3a", "#5a5d70"), "eye": "#090a14"}
OWZEK = {"skin": ("#4b5a5c", "#819796", "#c4d0cc"), "coat": ("#0e1527", "#253a5e", "#4f6f9c"),
         "plum": ("#2a1420", "#5a2f48", "#8e5272"), "brass": ("#8a5a1c", "#de9e41", "#ffe2a0"), "eye": "#090a14"}

_defs = []
_uid = [0]


def uid(prefix):
    _uid[0] += 1
    return f"{prefix}{_uid[0]}"


def P(x, y):
    """A point in metres (x right, y up from the ground) as SVG pixels."""
    return (X0 + x * S, Y0 - y * S)


def f(v):
    return f"{v:.1f}"


def pts(seq):
    return " ".join(f"{f(x)},{f(y)}" for x, y in seq)


def shade_grad(a, b, w, cols, rim="#ffd9a0", rim_on=True):
    """A gradient across the segment a->b (pixels), dark on the side away from the sun, rim-lit on the side toward it."""
    (x0, y0), (x1, y1) = a, b
    L = math.hypot(x1 - x0, y1 - y0) or 1
    nx, ny = -(y1 - y0) / L, (x1 - x0) / L
    if nx * LIGHT[0] + ny * LIGHT[1] < 0:
        nx, ny = -nx, -ny
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    gid = uid("g")
    dark, mid, light = cols
    stops = [(0, dark), (0.42, mid), (0.78, mid), (0.93, light)]
    stops.append((1.0, rim if rim_on else light))
    s = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    _defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{f(mx - nx * w / 2)}" '
                 f'y1="{f(my - ny * w / 2)}" x2="{f(mx + nx * w / 2)}" y2="{f(my + ny * w / 2)}">{s}</linearGradient>')
    return gid


def capsule(a, b, wa, wb):
    """A tapered limb from a (wa wide) to b (wb wide), rounded at both ends, as an SVG path."""
    (x0, y0), (x1, y1) = a, b
    L = math.hypot(x1 - x0, y1 - y0) or 1
    nx, ny = -(y1 - y0) / L, (x1 - x0) / L
    ra, rb = wa / 2, wb / 2
    p1 = (x0 + nx * ra, y0 + ny * ra)
    p2 = (x1 + nx * rb, y1 + ny * rb)
    p3 = (x1 - nx * rb, y1 - ny * rb)
    p4 = (x0 - nx * ra, y0 - ny * ra)
    return (f"M{f(p1[0])},{f(p1[1])} L{f(p2[0])},{f(p2[1])} A{f(rb)},{f(rb)} 0 0 0 {f(p3[0])},{f(p3[1])} "
            f"L{f(p4[0])},{f(p4[1])} A{f(ra)},{f(ra)} 0 0 0 {f(p1[0])},{f(p1[1])} Z")


def limb(a, b, wa, wb, cols, rim="#ffd9a0", extra=""):
    """A shaded limb between two points given in metres, widths in metres."""
    pa, pb = P(*a), P(*b)
    gid = shade_grad(pa, pb, max(wa, wb) * S, cols, rim)
    return f'<path d="{capsule(pa, pb, wa * S, wb * S)}" fill="url(#{gid})" {extra}/>'


def poly_m(seq):
    """A polygon/path's point list from metres."""
    return pts([P(x, y) for x, y in seq])


def smooth_path(seq, close=True):
    """A Catmull-Rom spline through points in metres, as an SVG path of cubic beziers."""
    p = [P(x, y) for x, y in seq]
    n = len(p)
    d = f"M{f(p[0][0])},{f(p[0][1])}"
    rng = range(n) if close else range(n - 1)
    for i in rng:
        p0 = p[(i - 1) % n] if (close or i > 0) else p[i]
        p1 = p[i]
        p2 = p[(i + 1) % n]
        p3 = p[(i + 2) % n] if (close or i + 2 < n) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{f(c1[0])},{f(c1[1])} {f(c2[0])},{f(c2[1])} {f(p2[0])},{f(p2[1])}"
    return d + (" Z" if close else "")


def lin(gid, x1, y1, x2, y2, stops, units="userSpaceOnUse"):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"' + (f' stop-opacity="{op}"' if op is not None else "") + "/>"
                for o, c, op in [(st + (None,))[:3] for st in stops])
    _defs.append(f'<linearGradient id="{gid}" gradientUnits="{units}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
                 f"{s}</linearGradient>")
    return gid


def rad(gid, cx, cy, r, stops, fx=None, fy=None, extra=""):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"' + (f' stop-opacity="{op}"' if op is not None else "") + "/>"
                for o, c, op in [(st + (None,))[:3] for st in stops])
    fxy = f' fx="{fx}" fy="{fy}"' if fx is not None else ""
    units = "" if "gradientUnits" in extra else ' gradientUnits="userSpaceOnUse"'
    _defs.append(f'<radialGradient id="{gid}"{units} cx="{cx}" cy="{cy}" r="{r}"{fxy} {extra}>'
                 f"{s}</radialGradient>")
    return gid


# ---------------------------------------------------------------- background
def sky():
    lin("sky", 0, 0, 0, 470, [(0, "#1d3552"), (0.35, "#3f6f93"), (0.68, "#9cc7cf"), (0.88, "#f2dcb0"),
                              (1, "#ffe6b8")])
    rad("sun", 1330, 330, 520, [(0, "#fff4d6", 0.95), (0.18, "#ffe2a6", 0.6), (0.5, "#f6c27e", 0.18),
                                (1, "#f6c27e", 0)])
    out = [f'<rect width="{W}" height="{H}" fill="url(#sky)"/>']
    # a few long soft clouds
    for cx, cy, rx, ry, op in ((260, 150, 260, 26, 0.35), (720, 95, 340, 22, 0.25), (1150, 200, 300, 20, 0.3),
                               (460, 250, 220, 14, 0.3)):
        out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#fff3dc" opacity="{op}" '
                   f'filter="url(#blur12)"/>')
    out.append(f'<rect width="{W}" height="{H}" fill="url(#sun)"/>')
    return out


def far_scene():
    """The Towers' mountain to the north (right), Relere's white floor to the south (left); hazy and blurred."""
    lin("mtnFar", 0, 220, 0, 470, [(0, "#8fa6b4"), (1, "#c9d3cf")])
    lin("mtnNear", 0, 280, 0, 470, [(0, "#6f8792"), (1, "#a9b8b5")])
    lin("cut", 0, 330, 0, 460, [(0, "#4f6670"), (1, "#7d9295")])
    lin("tablet", 0, 0, 1, 0, [(0, "#d8dedb"), (0.7, "#f4f2ea"), (1, "#fff5dc")], units="objectBoundingBox")
    out = ['<g filter="url(#blur3)">']
    out.append('<path d="M780,470 C860,420 900,360 960,330 C1010,300 1040,250 1090,215 C1120,195 1150,205 1180,230 '
               'C1210,250 1240,220 1280,200 C1330,175 1380,215 1420,240 C1480,270 1540,250 1600,265 L1600,470 Z" '
               'fill="url(#mtnFar)"/>')
    out.append('<path d="M860,470 C930,440 980,400 1030,380 C1080,360 1110,320 1160,300 C1200,285 1230,305 1260,320 '
               'C1300,340 1340,315 1390,305 C1450,295 1500,330 1600,320 L1600,470 Z" fill="url(#mtnNear)"/>')
    # the cut face with the three tablets, oldest (tallest) in the middle
    out.append('<path d="M1050,462 L1060,352 L1250,346 L1262,462 Z" fill="url(#cut)"/>')
    for x, h in ((1085, 70), (1138, 88), (1196, 62)):
        out.append(f'<rect x="{x}" y="{440 - h}" width="34" height="{h}" rx="3" fill="url(#tablet)"/>')
        out.append(f'<rect x="{x}" y="{440 - h}" width="34" height="4" rx="2" fill="#fffbea"/>')
    # the Towers road
    out.append('<path d="M1120,470 L1150,470 L1215,505 L1170,505 Z" fill="#efe1c4" opacity="0.8"/>')
    # Relere's white floor and the far rooms to the south (left)
    lin("floorW", 0, 420, 0, 470, [(0, "#f6f3ea"), (1, "#e4e2d8")])
    out.append('<path d="M0,438 L640,446 L640,472 L0,472 Z" fill="url(#floorW)"/>')
    for x, w, h in ((30, 120, 52), (190, 80, 38), (320, 150, 60), (520, 70, 30)):
        out.append(f'<rect x="{x}" y="{446 - h}" width="{w}" height="{h}" fill="#e9ece6"/>')
        out.append(f'<rect x="{x}" y="{446 - h}" width="{w}" height="6" fill="#fffdf4"/>')
        out.append(f'<rect x="{x + w - 14}" y="{446 - h}" width="14" height="{h}" fill="#cdd6d3"/>')
    out.append("</g>")
    # haze over the horizon
    lin("haze", 0, 380, 0, 500, [(0, "#ffe9c4", 0), (0.6, "#ffe9c4", 0.45), (1, "#ffe9c4", 0)])
    out.append(f'<rect x="0" y="380" width="{W}" height="120" fill="url(#haze)"/>')
    return out


def ground():
    lin("earth", 0, 465, 0, 900, [(0, "#e7caa0"), (0.25, "#d6ad7f"), (0.7, "#c09168"), (1, "#a87652")])
    rad("pool", 760, 700, 620, [(0, "#ffe3b0", 0.35), (1, "#ffe3b0", 0)], extra='gradientTransform="matrix(1 0 0 0.35 0 455)"')
    out = [f'<rect x="0" y="465" width="{W}" height="{H - 465}" fill="url(#earth)"/>']
    # the far white plank edge
    out.append('<g filter="url(#blur2)"><path d="M0,478 L1600,474 L1600,486 L0,490 Z" fill="#f7f1e2"/>'
               '<path d="M0,490 L1600,486 L1600,491 L0,495 Z" fill="#b89a78"/></g>')
    # rake lines, further apart as they come nearer, softly drawn
    out.append('<g stroke="#9a6c49" stroke-linecap="round" fill="none">')
    y, gap, k = 505, 9, 0
    while y < 900:
        op = 0.18 + 0.12 * min(1, (y - 505) / 300)
        sw = 1.2 + (y - 505) / 160
        wob = 2 + (y - 505) / 120
        d = f"M-10,{f(y)}"
        for xx in range(0, 1650, 110):
            d += f" Q{xx + 55},{f(y + (wob if (xx // 110 + k) % 2 else -wob))} {xx + 110},{f(y)}"
        blur = ' filter="url(#blur2)"' if y < 600 else ""
        out.append(f'<path d="{d}" stroke-width="{f(sw)}" opacity="{f(op)}"{blur}/>')
        y += gap
        gap *= 1.12
        k += 1
    out.append("</g>")
    out.append(f'<rect x="0" y="465" width="{W}" height="{H - 465}" fill="url(#pool)"/>')
    # old footprints from the approach
    for x, y, s in ((300, 760, 1.0), (360, 790, 1.05), (420, 748, 0.95), (470, 782, 1.0), (1040, 770, 1.0),
                    (1100, 800, 1.05), (1160, 762, 1.0)):
        out.append(f'<ellipse cx="{x}" cy="{y}" rx="{f(16 * s)}" ry="{f(5 * s)}" fill="#8f5f3f" opacity="0.35"/>')
        out.append(f'<ellipse cx="{x + 1}" cy="{y - 2}" rx="{f(13 * s)}" ry="{f(3 * s)}" fill="#5f3a26" opacity="0.25"/>')
    return out


def beam_frame(x, y, s, blur):
    """A waist-high pale beam frame at a corner: four posts and a top rail, open on every side."""
    if not any('id="wood"' in d for d in _defs):
        lin("wood", 0, 0, 1, 0, [(0, "#c9a77f"), (0.5, "#efdcb9"), (1, "#fff1d2")], units="objectBoundingBox")
    w, h, d = 150 * s, 90 * s, 46 * s
    t = 10 * s
    out = [f'<g filter="url(#{blur})">']
    # back posts, then rails, then front posts
    for px, py in ((x + d, y - d * 0.5), (x + w + d, y - d * 0.5)):
        out.append(f'<rect x="{f(px)}" y="{f(py - h)}" width="{f(t)}" height="{f(h)}" fill="url(#wood)" opacity="0.9"/>')
    out.append(f'<path d="M{f(x)},{f(y - h)} L{f(x + d)},{f(y - h - d * 0.5)} L{f(x + w + d + t)},{f(y - h - d * 0.5)} '
               f'L{f(x + w + t)},{f(y - h)} Z" fill="#f4e4c4"/>')
    out.append(f'<path d="M{f(x)},{f(y - h)} L{f(x + w + t)},{f(y - h)} L{f(x + w + t)},{f(y - h + t)} '
               f'L{f(x)},{f(y - h + t)} Z" fill="#d9bc93"/>')
    for px in (x, x + w):
        out.append(f'<rect x="{f(px)}" y="{f(y - h)}" width="{f(t)}" height="{f(h)}" fill="url(#wood)"/>')
    out.append("</g>")
    return out


def bench():
    """The bench at the south edge (left) with Owzek's stool, strongbox and red ledger set down for the bout."""
    out = ['<g filter="url(#blur3)">']
    x, y = 150, 590
    out.append(f'<ellipse cx="{x + 110}" cy="{y + 46}" rx="150" ry="10" fill="#7a4f35" opacity="0.35"/>')
    out.append(f'<path d="M{x},{y} L{x + 220},{y - 6} L{x + 232},{y + 4} L{x + 10},{y + 12} Z" fill="#f3e2c0"/>')
    out.append(f'<path d="M{x + 10},{y + 12} L{x + 232},{y + 4} L{x + 232},{y + 12} L{x + 10},{y + 20} Z" fill="#c8a57c"/>')
    for px in (x + 22, x + 206):
        out.append(f'<rect x="{px}" y="{y + 14}" width="10" height="30" fill="#d9bc93"/>')
    # the red ledger on the bench
    out.append(f'<path d="M{x + 60},{y - 4} L{x + 104},{y - 7} L{x + 108},{y - 1} L{x + 64},{y + 2} Z" fill="#c23b3b"/>')
    out.append(f'<path d="M{x + 64},{y + 2} L{x + 108},{y - 1} L{x + 108},{y + 3} L{x + 64},{y + 6} Z" fill="#7d2020"/>')
    # Owzek's stool
    sx, sy = 420, 610
    out.append(f'<ellipse cx="{sx + 30}" cy="{sy + 4}" rx="34" ry="9" fill="#8a5a3c"/>')
    out.append(f'<ellipse cx="{sx + 30}" cy="{sy}" rx="34" ry="9" fill="#b98055"/>')
    for px in (sx + 6, sx + 50):
        out.append(f'<rect x="{px}" y="{sy + 4}" width="7" height="36" fill="#7a4a30"/>')
    # the strongbox, brass-bound
    bx, by = 500, 612
    out.append(f'<rect x="{bx}" y="{by}" width="70" height="40" rx="4" fill="#6b3f2a"/>')
    out.append(f'<rect x="{bx}" y="{by}" width="70" height="12" rx="4" fill="#8b5536"/>')
    for px in (bx + 8, bx + 56):
        out.append(f'<rect x="{px}" y="{by}" width="6" height="40" fill="#de9e41"/>')
    out.append(f'<rect x="{bx + 30}" y="{by + 16}" width="10" height="10" fill="#ffd27a"/>')
    out.append("</g>")
    return out


def figure_simple(x, base, h, cols, facing, extra=None, blur="blur3"):
    """A watcher seen from a distance: robe, head, hair, eyes only (no mouth); h is their height in pixels."""
    skin, robe, robe_d = cols["skin"], cols["robe"], cols["robe_d"]
    u = h / 10.0
    out = [f'<g filter="url(#{blur})">']
    out.append(f'<ellipse cx="{f(x)}" cy="{f(base)}" rx="{f(u * 2.2)}" ry="{f(u * 0.4)}" fill="#6e4630" opacity="0.4"/>')
    # legs/feet
    out.append(f'<rect x="{f(x - u * 0.9)}" y="{f(base - u * 3)}" width="{f(u * 0.7)}" height="{f(u * 3)}" '
               f'fill="{cols.get("legs", robe_d)}"/>')
    out.append(f'<rect x="{f(x + u * 0.2)}" y="{f(base - u * 3)}" width="{f(u * 0.7)}" height="{f(u * 3)}" '
               f'fill="{cols.get("legs", robe_d)}"/>')
    # robe/body
    gid = uid("rb")
    lin(gid, 0, 0, 1, 0, [(0, robe_d), (0.6, robe), (1, cols.get("robe_l", robe))], units="objectBoundingBox")
    hem = cols.get("hem", 3.2)
    out.append(f'<path d="M{f(x - u * 1.3)},{f(base - u * 7.3)} Q{f(x)},{f(base - u * 7.8)} {f(x + u * 1.3)},'
               f'{f(base - u * 7.3)} L{f(x + u * 1.6)},{f(base - u * hem)} L{f(x - u * 1.6)},{f(base - u * hem)} Z" '
               f'fill="url(#{gid})"/>')
    # arms
    out.append(f'<path d="M{f(x - u * 1.3)},{f(base - u * 7.1)} L{f(x - u * 1.7)},{f(base - u * 4.4)}" stroke="{robe_d}" '
               f'stroke-width="{f(u * 0.6)}" stroke-linecap="round"/>')
    out.append(f'<path d="M{f(x + u * 1.3)},{f(base - u * 7.1)} L{f(x + u * 1.7)},{f(base - u * 4.4)}" stroke="{robe}" '
               f'stroke-width="{f(u * 0.6)}" stroke-linecap="round"/>')
    for sx in (-1.7, 1.7):
        out.append(f'<circle cx="{f(x + u * sx)}" cy="{f(base - u * 4.3)}" r="{f(u * 0.33)}" fill="{skin}"/>')
    # neck, head
    out.append(f'<rect x="{f(x - u * 0.3)}" y="{f(base - u * 8.3)}" width="{f(u * 0.6)}" height="{f(u * 1.0)}" fill="{skin}"/>')
    out.append(f'<ellipse cx="{f(x)}" cy="{f(base - u * 8.9)}" rx="{f(u * 0.8)}" ry="{f(u * 0.95)}" fill="{skin}"/>')
    if extra:
        out.extend(extra(x, base, u))
    # eyes, turned toward the fighters
    ex = facing * u * 0.25
    for dx in (-0.3, 0.3):
        out.append(f'<ellipse cx="{f(x + ex + dx * u)}" cy="{f(base - u * 8.85)}" rx="{f(u * 0.1)}" ry="{f(u * 0.16)}" '
                   f'fill="#14101a"/>')
    out.append("</g>")
    return out


def watchers():
    out = []

    # Instes, far off on the west edge, rake in hand: cream skin, rust-red hair, green work clothes
    def instes_extra(x, base, u):
        return [(f'<path d="M{f(x - u * 0.85)},{f(base - u * 9.0)} Q{f(x)},{f(base - u * 10.4)} {f(x + u * 0.85)},'
                f'{f(base - u * 9.0)} L{f(x + u * 0.8)},{f(base - u * 8.6)} Q{f(x)},{f(base - u * 9.3)} '
                f'{f(x - u * 0.8)},{f(base - u * 8.6)} Z" fill="#a53030"/>'),
                (f'<path d="M{f(x + u * 2.2)},{f(base - u * 10.5)} L{f(x + u * 2.2)},{f(base)}" stroke="#7a4a30" '
                f'stroke-width="{f(u * 0.25)}"/>'),
                (f'<path d="M{f(x + u * 1.3)},{f(base - u * 10.5)} L{f(x + u * 3.1)},{f(base - u * 10.5)}" stroke="#7a4a30" '
                f'stroke-width="{f(u * 0.3)}"/>')]
    out += figure_simple(330, 560, 150, {"skin": "#e7d5b3", "hair": "#a53030", "robe": "#468232", "robe_d": "#25562e",
                                          "robe_l": "#a8ca58", "legs": "#4d2b32", "hem": 4.0}, 1, instes_extra,
                         blur="blur4")

    # Anhes at the north edge (right), turned toward the fighters: warm brown skin, indigo hair with a gold streak,
    # a knee-length violet-indigo robe
    def anhes_extra(x, base, u):
        return [(f'<path d="M{f(x - u * 0.9)},{f(base - u * 8.8)} Q{f(x - u * 0.2)},{f(base - u * 10.4)} {f(x + u * 0.9)},'
                f'{f(base - u * 9.0)} L{f(x + u * 0.85)},{f(base - u * 8.7)} Q{f(x)},{f(base - u * 9.4)} '
                f'{f(x - u * 0.85)},{f(base - u * 8.3)} Z" fill="#1e1d39"/>'),
                (f'<path d="M{f(x - u * 0.1)},{f(base - u * 9.75)} Q{f(x - u * 0.4)},{f(base - u * 9.3)} '
                f'{f(x - u * 0.6)},{f(base - u * 9.0)}" stroke="#e8c170" stroke-width="{f(u * 0.22)}" fill="none" '
                f'stroke-linecap="round"/>')]
    out += figure_simple(1340, 640, 300, {"skin": "#884b2b", "hair": "#1e1d39", "robe": "#402751", "robe_d": "#24163a",
                                           "robe_l": "#7a5294", "legs": "#24163a", "hem": 2.6}, -1, anhes_extra,
                         blur="blur3")
    return out


def dolris_foreground():
    """Dolris on the near (east) edge, from behind, big, dark against the light and out of focus."""
    rad("dolHead", 120, 640, 120, [(0, "#d7b594"), (0.7, "#ad7757"), (1, "#7a4b34")], fx=170, fy=600)
    lin("dolBody", 0, 0, 1, 0, [(0, "#1f3550"), (0.55, "#3c5e8b"), (0.85, "#4f8fba"), (1, "#a4dddb")],
        units="objectBoundingBox")
    out = ['<g filter="url(#blur7)" transform="translate(-40 190) scale(0.82)">']
    out.append('<path d="M-60,900 L-40,800 C-20,760 40,742 120,740 C200,742 262,762 286,800 L310,900 Z" '
               'fill="url(#dolBody)"/>')
    out.append('<path d="M60,742 C90,770 150,770 180,742" stroke="#a4dddb" stroke-width="6" fill="none" opacity="0.7"/>')
    out.append('<rect x="92" y="700" width="56" height="50" rx="20" fill="#ad7757"/>')
    out.append('<ellipse cx="120" cy="640" rx="86" ry="98" fill="url(#dolHead)"/>')
    # wine-red hair pulled back into one round bun
    out.append('<path d="M36,640 C30,560 80,530 120,530 C170,530 212,565 206,640 C190,610 150,596 120,598 '
               'C86,598 50,612 36,640 Z" fill="#752438"/>')
    out.append('<path d="M38,642 C40,700 70,724 92,728 C70,690 60,660 66,620 Z" fill="#5a1b2c"/>')
    out.append('<path d="M202,642 C200,700 170,724 148,728 C170,690 180,660 174,620 Z" fill="#752438"/>')
    out.append('<ellipse cx="120" cy="636" rx="84" ry="80" fill="#6a2133"/>')
    out.append('<path d="M60,600 C90,630 100,680 96,712 M120,580 C126,630 124,680 120,716 M178,600 C152,632 146,680 146,712" '
               'stroke="#8a2f45" stroke-width="5" fill="none" opacity="0.7"/>')
    out.append('<circle cx="120" cy="566" r="40" fill="#752438"/>')
    out.append('<path d="M150,546 A40,40 0 0 1 152,590" stroke="#d0607a" stroke-width="7" fill="none" opacity="0.8"/>')
    out.append("</g>")
    return out


# ---------------------------------------------------------------- fighters
def eye(cx, cy, facing, size, col):
    """One almond eye with a catch-light and a brow above it; no mouth is ever drawn."""
    rx, ry = size * 0.5, size * 0.8
    return [f'<ellipse cx="{f(cx)}" cy="{f(cy)}" rx="{f(rx)}" ry="{f(ry)}" fill="{col}"/>',
            (f'<circle cx="{f(cx + facing * rx * 0.3)}" cy="{f(cy - ry * 0.4)}" r="{f(size * 0.18)}" fill="#ffffff" '
            f'opacity="0.9"/>')]


def head(cx, cy, r, facing, skin, hair=None, ear=True):
    """A 3/4-to-profile head facing `facing` (+1 right): skull, jaw, ear, eyes and brows, never a mouth."""
    out = []
    X, Y = P(cx, cy)
    R = r * S
    gid = uid("hd")
    rad(gid, f(X + 0.45 * R), f(Y - 0.35 * R), f(R * 1.6), [(0, skin[2]), (0.35, skin[1]), (0.8, skin[0]), (1, skin[0])],
        fx=f(X + R * 0.6), fy=f(Y - R * 0.5))
    # skull + face, with the jaw and chin forward in the facing direction
    fx = facing
    d = (f"M{f(X - fx * R * 0.95)},{f(Y - R * 0.1)} "
         f"C{f(X - fx * R * 1.0)},{f(Y - R * 1.05)} {f(X + fx * R * 0.6)},{f(Y - R * 1.25)} {f(X + fx * R * 0.92)},{f(Y - R * 0.45)} "
         f"C{f(X + fx * R * 1.02)},{f(Y - R * 0.15)} {f(X + fx * R * 1.08)},{f(Y + R * 0.05)} {f(X + fx * R * 1.0)},{f(Y + R * 0.3)} "
         f"C{f(X + fx * R * 0.98)},{f(Y + R * 0.75)} {f(X + fx * R * 0.6)},{f(Y + R * 1.05)} {f(X + fx * R * 0.2)},{f(Y + R * 1.05)} "
         f"C{f(X - fx * R * 0.3)},{f(Y + R * 1.02)} {f(X - fx * R * 0.8)},{f(Y + R * 0.6)} {f(X - fx * R * 0.95)},{f(Y - R * 0.1)} Z")
    out.append(f'<path d="{d}" fill="url(#{gid})"/>')
    # cheek shadow under the cheekbone, cool fill
    out.append(f'<ellipse cx="{f(X + fx * R * 0.35)}" cy="{f(Y + R * 0.55)}" rx="{f(R * 0.45)}" ry="{f(R * 0.3)}" '
               f'fill="{skin[0]}" opacity="0.35" filter="url(#blur4)"/>')
    if hair:
        hd = (f"M{f(X - fx * R * 1.0)},{f(Y + R * 0.15)} "
              f"C{f(X - fx * R * 1.12)},{f(Y - R * 1.1)} {f(X + fx * R * 0.5)},{f(Y - R * 1.45)} {f(X + fx * R * 0.95)},{f(Y - R * 0.55)} "
              f"C{f(X + fx * R * 0.55)},{f(Y - R * 0.75)} {f(X + fx * R * 0.1)},{f(Y - R * 0.6)} {f(X - fx * R * 0.25)},{f(Y - R * 0.35)} "
              f"C{f(X - fx * R * 0.45)},{f(Y - R * 0.05)} {f(X - fx * R * 0.55)},{f(Y + R * 0.15)} {f(X - fx * R * 0.6)},{f(Y + R * 0.45)} "
              f"C{f(X - fx * R * 0.8)},{f(Y + R * 0.45)} {f(X - fx * R * 0.95)},{f(Y + R * 0.35)} {f(X - fx * R * 1.0)},{f(Y + R * 0.15)} Z")
        hg = uid("hr")
        rad(hg, f(X + R * 0.3), f(Y - R * 0.9), f(R * 1.5), [(0, hair[2]), (0.4, hair[1]), (1, hair[0])])
        out.append(f'<path d="{hd}" fill="url(#{hg})"/>')
    if ear:
        ex, ey = X - fx * R * 0.25, Y + R * 0.05
        out.append(f'<ellipse cx="{f(ex)}" cy="{f(ey)}" rx="{f(R * 0.16)}" ry="{f(R * 0.24)}" fill="{skin[1]}"/>')
        out.append(f'<ellipse cx="{f(ex + fx * R * 0.03)}" cy="{f(ey)}" rx="{f(R * 0.08)}" ry="{f(R * 0.14)}" '
                   f'fill="{skin[0]}" opacity="0.7"/>')
    # brow ridge + one eye seen (near), the far eye just at the edge of the face
    bx, by = X + fx * R * 0.62, Y - R * 0.22
    out.append(f'<path d="M{f(bx - fx * R * 0.28)},{f(by - R * 0.02)} Q{f(bx)},{f(by - R * 0.14)} {f(bx + fx * R * 0.3)},'
               f'{f(by + R * 0.04)}" stroke="{skin[0]}" stroke-width="{f(R * 0.11)}" fill="none" stroke-linecap="round"/>')
    out += eye(bx + fx * R * 0.02, by + R * 0.2, fx, R * 0.17, "#0b0c14")
    out += eye(X + fx * R * 0.97, by + R * 0.19, fx, R * 0.1, "#0b0c14")
    # rim light along the back-of-head/top edge toward the sun
    out.append(f'<path d="{d}" fill="none" stroke="#ffe0a8" stroke-width="{f(R * 0.08)}" opacity="0.85" '
               f'clip-path="url(#rimclip)" />')
    return out


def rimline(path_d, w=3.0, op=0.85, col="#ffe1a6"):
    return f'<path d="{path_d}" fill="none" stroke="{col}" stroke-width="{w}" opacity="{op}" filter="url(#blur1)"/>'


def chain(joints, widths, cols, rim="#ffd9a0"):
    """One smooth limb (e.g. thigh + shin) through joints in metres, widths in metres, shaded as a single form."""
    p = [P(x, y) for x, y in joints]
    w = [v * S / 2 for v in widths]
    n = len(p)
    normals = []
    for i in range(n):
        a = p[max(i - 1, 0)]
        b = p[min(i + 1, n - 1)]
        L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        normals.append((-(b[1] - a[1]) / L, (b[0] - a[0]) / L))
    left = [(p[i][0] + normals[i][0] * w[i], p[i][1] + normals[i][1] * w[i]) for i in range(n)]
    right = [(p[i][0] - normals[i][0] * w[i], p[i][1] - normals[i][1] * w[i]) for i in range(n)]

    def spline(q):
        d = ""
        for i in range(len(q) - 1):
            p0 = q[max(i - 1, 0)]
            p1, p2 = q[i], q[i + 1]
            p3 = q[min(i + 2, len(q) - 1)]
            c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
            c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
            d += f" C{f(c1[0])},{f(c1[1])} {f(c2[0])},{f(c2[1])} {f(p2[0])},{f(p2[1])}"
        return d

    rb, ra = w[-1], w[0]
    d = (f"M{f(left[0][0])},{f(left[0][1])}" + spline(left)
         + f" A{f(rb)},{f(rb)} 0 0 0 {f(right[-1][0])},{f(right[-1][1])}" + spline(right[::-1])
         + f" A{f(ra)},{f(ra)} 0 0 0 {f(left[0][0])},{f(left[0][1])} Z")
    gid = shade_grad(p[0], p[-1], max(widths) * S * 1.15, cols, rim)
    return f'<path d="{d}" fill="url(#{gid})"/>'


def fist(x, y, facing, skin, r=0.05):
    """A closed fist in 3/4: a rounded block with its knuckle ridge toward `facing`."""
    X, Y = P(x, y)
    R = r * S
    g = uid("fs")
    rad(g, f(X + R * 0.5), f(Y - R * 0.6), f(R * 1.6), [(0, skin[2]), (0.45, skin[1]), (1, skin[0])])
    out = [(f'<rect x="{f(X - R)}" y="{f(Y - R * 1.05)}" width="{f(2 * R)}" height="{f(2.1 * R)}" rx="{f(R * 0.7)}" '
           f'fill="url(#{g})" transform="rotate({-12 * facing} {f(X)} {f(Y)})"/>')]
    kx = X + facing * R * 0.55
    out.append(f'<path d="M{f(kx)},{f(Y - R * 0.7)} Q{f(kx + facing * R * 0.2)},{f(Y)} {f(kx)},{f(Y + R * 0.7)}" '
               f'stroke="{skin[0]}" stroke-width="2" fill="none" opacity="0.6"/>')
    out.append(f'<path d="M{f(X - R * 0.6)},{f(Y + R * 0.25)} L{f(X + R * 0.5 * facing)},{f(Y + R * 0.25)}" '
               f'stroke="{skin[0]}" stroke-width="1.6" opacity="0.45"/>')
    return out


def torso_shape(points, cols, gx0, gx1, gy=1.2):
    g = uid("tor")
    a, b = P(gx0, gy), P(gx1, gy)
    lin(g, f(a[0]), f(a[1]), f(b[0]), f(b[1]), [(0, cols[0]), (0.45, cols[1]), (0.85, cols[1]), (1, cols[2])])
    return f'<path d="{smooth_path(points)}" fill="url(#{g})"/>'


# Contact: the player's instep meets the front of Owzek's shin here (metres).
CONTACT = (0.565, 0.50)


def player():
    """The player, facing right: weight on the far (standing) leg, the near leg driven out at Owzek's shin."""
    C = PLAYER
    out = []
    # far arm, swung back and down for balance
    out.append(chain([(-0.12, 1.40), (-0.27, 1.23), (-0.38, 1.07)], [0.11, 0.082, 0.066], C["shirt"]))
    out.append(chain([(-0.32, 1.15), (-0.38, 1.07), (-0.41, 1.03)], [0.058, 0.055, 0.05], C["skin"]))
    out += fist(-0.425, 1.005, 1, C["skin"], 0.042)
    # far (standing) leg, knee a little bent
    out.append(chain([(-0.04, 0.93), (-0.10, 0.50), (-0.12, 0.11)], [0.17, 0.115, 0.08], C["trou"]))
    sh = uid("sh")
    lin(sh, 0, 0, 0, 1, [(0, C["shoe"][2]), (0.4, C["shoe"][1]), (1, C["shoe"][0])], units="objectBoundingBox")
    out.append(f'<path d="{smooth_path([(-0.20, 0.0), (-0.20, 0.07), (-0.15, 0.13), (-0.08, 0.10), (0.03, 0.05), (0.06, 0.0)])}" '
               f'fill="url(#{sh})"/>')
    # torso: chest and back, leaning back off the kick, then the hips
    torso = [(-0.17, 1.47), (-0.06, 1.50), (0.04, 1.45), (0.08, 1.30), (0.07, 1.10), (0.08, 0.94), (-0.13, 0.92),
             (-0.155, 1.12), (-0.185, 1.33)]
    out.append(torso_shape(torso, C["shirt"], -0.21, 0.09))
    for seq in ([(-0.01, 1.38), (0.02, 1.22), (0.03, 1.02)], [(-0.12, 1.30), (-0.10, 1.10)], [(0.06, 1.0), (-0.12, 0.98)]):
        out.append(f'<path d="{smooth_path(seq, close=False)}" stroke="{C["shirt"][0]}" stroke-width="3" fill="none" '
                   f'opacity="0.45" filter="url(#blur1)"/>')
    out.append(torso_shape([(-0.14, 0.97), (0.08, 0.98), (0.10, 0.86), (-0.12, 0.84)], C["trou"], -0.15, 0.1, 0.9))
    # a darker belt sash and the tunic's collar
    out.append(f'<path d="{smooth_path([(-0.135, 0.99), (0.075, 1.0), (0.078, 0.955), (-0.135, 0.945)])}" fill="{C["trou"][0]}" '
               f'opacity="0.8"/>')
    out.append(f'<path d="{smooth_path([(-0.13, 1.47), (-0.06, 1.44), (0.02, 1.46)], close=False)}" stroke="{C["shirt"][0]}" '
               f'stroke-width="5" fill="none" stroke-linecap="round" opacity="0.7"/>')
    # neck and head
    out.append(chain([(-0.085, 1.45), (-0.08, 1.56)], [0.10, 0.085], C["skin"]))
    out += head(-0.075, 1.645, 0.108, 1, C["skin"], C["hair"])
    # near (kicking) leg: hip -> knee -> ankle in one form, out at Owzek's shin
    ax, ay = CONTACT[0] - 0.075, CONTACT[1] + 0.012
    out.append(chain([(0.02, 0.93), (0.30, 0.71), (ax, ay)], [0.175, 0.12, 0.085], C["trou"]))
    sh2 = uid("sh")
    lin(sh2, 0, 0, 0, 1, [(0, C["shoe"][2]), (0.5, C["shoe"][1]), (1, C["shoe"][0])], units="objectBoundingBox")
    cx, cy = CONTACT
    foot = [(ax - 0.03, ay + 0.045), (ax + 0.04, ay + 0.035), (cx, cy + 0.01), (cx + 0.005, cy - 0.02),
            (ax + 0.04, ay - 0.04), (ax - 0.02, ay - 0.04)]
    out.append(f'<path d="{smooth_path(foot)}" fill="url(#{sh2})"/>')
    # near arm: guard up by the chin, shoulder cap over the torso
    out.append(chain([(-0.05, 1.41), (0.05, 1.23), (0.11, 1.38)], [0.115, 0.088, 0.07], C["shirt"]))
    out.append(chain([(0.09, 1.33), (0.12, 1.40)], [0.062, 0.058], C["skin"]))
    out += fist(0.13, 1.435, 1, C["skin"], 0.048)
    return out


def owzek():
    """Owzek, facing left: planted on the far (back) foot, hands up, near knee lifted, shin turned out to meet the kick."""
    C = OWZEK
    out = []
    cg = uid("coat")
    a, b = P(0.70, 1.0), P(1.10, 1.0)
    lin(cg, f(a[0]), f(a[1]), f(b[0]), f(b[1]), [(0, C["coat"][0]), (0.5, C["coat"][1]), (0.9, C["coat"][1]),
                                                (1, C["coat"][2])])
    # back panel of the long coat, swinging out behind the planted leg
    back_panel = [(0.80, 1.46), (0.97, 1.45), (1.01, 1.10), (1.07, 0.72), (1.16, 0.40), (1.03, 0.35), (0.92, 0.38),
                  (0.84, 0.48), (0.80, 0.95)]
    out.append(f'<path d="{smooth_path(back_panel)}" fill="url(#{cg})"/>')
    out.append(f'<path d="{smooth_path([(1.16, 0.40), (1.03, 0.35), (0.92, 0.38), (0.84, 0.48)], close=False)}" '
               f'stroke="{C["brass"][1]}" stroke-width="3" fill="none" opacity="0.8"/>')
    out.append(f'<path d="{smooth_path([(1.01, 1.10), (1.07, 0.72), (1.16, 0.40)], close=False)}" '
               f'stroke="{C["plum"][2]}" stroke-width="4" fill="none" opacity="0.55"/>')
    # far arm (plum sleeve) up in guard, behind the torso
    out.append(chain([(0.93, 1.41), (0.84, 1.23), (0.78, 1.46)], [0.09, 0.075, 0.062], C["plum"]))
    out += fist(0.772, 1.50, -1, C["skin"], 0.046)
    # far (back, planted) leg, knee bent under the weight
    out.append(chain([(0.86, 0.93), (0.91, 0.49), (0.95, 0.10)], [0.18, 0.12, 0.085], C["plum"]))
    bf = uid("bf")
    lin(bf, 0, 0, 0, 1, [(0, C["skin"][2]), (0.35, C["skin"][1]), (1, C["skin"][0])], units="objectBoundingBox")
    out.append(f'<path d="{smooth_path([(1.01, 0.0), (1.00, 0.07), (0.95, 0.12), (0.89, 0.07), (0.80, 0.035), (0.77, 0.0)])}" '
               f'fill="url(#{bf})"/>')
    # torso (plum tunic)
    torso = [(0.77, 1.48), (0.93, 1.50), (0.99, 1.32), (0.95, 0.95), (0.75, 0.93), (0.74, 1.20)]
    out.append(torso_shape(torso, C["plum"], 0.73, 0.99))
    # the coat's front, sleeveless, open down the chest
    cg2 = uid("coat")
    a, b = P(0.72, 1.1), P(1.0, 1.1)
    lin(cg2, f(a[0]), f(a[1]), f(b[0]), f(b[1]), [(0, C["coat"][0]), (0.35, C["coat"][1]), (0.85, C["coat"][1]),
                                                 (1, C["coat"][2])])
    coat = [(0.78, 1.50), (0.86, 1.49), (0.92, 1.50), (0.99, 1.43), (1.00, 1.20), (0.97, 0.95), (0.90, 0.92),
            (0.84, 0.94), (0.76, 0.96), (0.745, 1.12), (0.755, 1.32)]
    out.append(f'<path d="{smooth_path(coat)}" fill="url(#{cg2})"/>')
    # the armhole: plum showing at the shoulder
    X, Y = P(0.865, 1.42)
    out.append(f'<ellipse cx="{f(X)}" cy="{f(Y)}" rx="18" ry="26" fill="{C["plum"][1]}" transform="rotate(-20 {f(X)} {f(Y)})"/>')
    out.append(f'<ellipse cx="{f(X)}" cy="{f(Y)}" rx="18" ry="26" fill="none" stroke="{C["brass"][1]}" stroke-width="2" '
               f'opacity="0.7" transform="rotate(-20 {f(X)} {f(Y)})"/>')
    # lapel edge and the brass clasps down it
    out.append(f'<path d="{smooth_path([(0.79, 1.48), (0.775, 1.30), (0.765, 1.10), (0.77, 0.95)], close=False)}" '
               f'stroke="{C["coat"][2]}" stroke-width="3" fill="none" opacity="0.7"/>')
    for y in (1.38, 1.28, 1.18, 1.08, 0.98):
        x = 0.782 - (1.38 - y) * 0.03
        X, Y = P(x, y)
        out.append(f'<rect x="{f(X - 7)}" y="{f(Y - 4)}" width="14" height="8" rx="2" fill="{C["brass"][1]}"/>')
        out.append(f'<rect x="{f(X - 5)}" y="{f(Y - 3)}" width="9" height="2.5" rx="1" fill="{C["brass"][2]}"/>')
    # the brass chain slung across the chest, a link per promise
    for i in range(15):
        t = i / 14
        x = 0.95 - 0.17 * t
        y = 1.46 - 0.34 * t + 0.06 * math.sin(t * math.pi)
        X, Y = P(x, y)
        rot = -55 + 25 * t
        out.append(f'<ellipse cx="{f(X)}" cy="{f(Y)}" rx="6" ry="3.6" transform="rotate({rot:.0f} {f(X)} {f(Y)})" '
                   f'fill="none" stroke="{C["brass"][1] if i % 2 else C["brass"][2]}" stroke-width="2.4"/>')
    # neck and head (bald, slate)
    out.append(chain([(0.865, 1.46), (0.858, 1.57)], [0.105, 0.09], C["skin"]))
    out += head(0.85, 1.655, 0.108, -1, C["skin"], None)
    X, Y = P(0.87, 1.735)
    out.append(f'<ellipse cx="{f(X)}" cy="{f(Y)}" rx="18" ry="6" fill="#e6efe9" opacity="0.5" '
               f'transform="rotate(18 {f(X)} {f(Y)})" filter="url(#blur2)"/>')
    # the coat's near skirt, swung back off the lifted knee (behind the leg)
    skirt = [(0.80, 0.97), (0.93, 0.94), (0.96, 0.70), (0.93, 0.44), (0.84, 0.40), (0.80, 0.55), (0.78, 0.80)]
    out.append(f'<path d="{smooth_path(skirt)}" fill="url(#{cg2})"/>')
    out.append(f'<path d="{smooth_path([(0.93, 0.44), (0.84, 0.40)], close=False)}" stroke="{C["brass"][1]}" '
               f'stroke-width="3" fill="none" opacity="0.8"/>')
    out.append(f'<path d="{smooth_path([(0.78, 0.80), (0.80, 0.55), (0.84, 0.40)], close=False)}" stroke="{C["coat"][2]}" '
               f'stroke-width="2.5" fill="none" opacity="0.6"/>')
    # near leg, lifted: thigh forward and up (turned out toward us, so foreshortened), knee high,
    # trouser rolled to just below the knee, the bare shin turned outward to face the kick
    knee = (0.635, 0.86)
    ankle = (0.605, 0.40)
    out.append(chain([(0.81, 0.94), (0.72, 0.90), knee], [0.18, 0.165, 0.13], C["plum"]))
    hem = (0.627, 0.74)
    out.append(chain([knee, hem], [0.13, 0.115], C["plum"]))
    out.append(chain([hem, (0.615, 0.56), ankle], [0.098, 0.092, 0.07], C["skin"]))
    # the shin bone's front edge, catching the burst's light
    a1, a2 = P(0.585, 0.70), P(0.574, 0.44)
    out.append(f'<path d="M{f(a1[0])},{f(a1[1])} Q{f(a1[0] - 4)},{f((a1[1] + a2[1]) / 2)} {f(a2[0])},{f(a2[1])}" '
               f'stroke="#f1f6ee" stroke-width="3.5" stroke-linecap="round" opacity="0.75"/>')
    # the rolled hem band
    X, Y = P(*hem)
    out.append(f'<ellipse cx="{f(X)}" cy="{f(Y)}" rx="{f(0.066 * S)}" ry="{f(0.024 * S)}" fill="{C["plum"][0]}" '
               f'transform="rotate(-4 {f(X)} {f(Y)})"/>')
    out.append(f'<ellipse cx="{f(X)}" cy="{f(Y - 3)}" rx="{f(0.064 * S)}" ry="{f(0.018 * S)}" fill="{C["plum"][2]}" '
               f'opacity="0.7" transform="rotate(-4 {f(X)} {f(Y)})"/>')
    # bare foot, flexed and turned out, toes down and forward
    lf = uid("lf")
    lin(lf, 0, 0, 1, 0, [(0, C["skin"][0]), (0.55, C["skin"][1]), (1, C["skin"][2])], units="objectBoundingBox")
    foot = [(0.575, 0.43), (0.64, 0.43), (0.655, 0.38), (0.62, 0.33), (0.545, 0.30), (0.52, 0.32), (0.55, 0.37)]
    out.append(f'<path d="{smooth_path(foot)}" fill="url(#{lf})"/>')
    # near arm: plum sleeve out of the armhole, fist up before the face
    out.append(chain([(0.85, 1.42), (0.735, 1.24), (0.695, 1.41)], [0.115, 0.09, 0.072], C["plum"]))
    out += fist(0.69, 1.45, -1, C["skin"], 0.05)
    return out


def impact():
    """Foot meets shin: a hot white core, a gold bloom, shards, a shock ring and kicked-up dust."""
    cx, cy = P(*CONTACT)
    rad("bloom", f(cx), f(cy), 150, [(0, "#ffffff", 1), (0.07, "#fff6d8", 0.9), (0.25, "#ffd27a", 0.4),
                                       (0.6, "#ff9a3c", 0.15), (1, "#ff9a3c", 0)])
    out = [f'<circle cx="{f(cx)}" cy="{f(cy)}" r="150" fill="url(#bloom)" style="mix-blend-mode:screen"/>']
    # shock ring, seen a little from above
    out.append(f'<ellipse cx="{f(cx)}" cy="{f(cy)}" rx="92" ry="30" fill="none" stroke="#ffd98a" stroke-width="1.6" '
               f'opacity="0.25" transform="rotate(-80 {f(cx)} {f(cy)})"/>')
    # star shards
    rays = []
    for i, (ang, ln, w) in enumerate(((-90, 120, 7), (-60, 80, 5), (-25, 140, 8), (10, 90, 5), (35, 110, 6),
                                       (70, 70, 4), (100, 115, 6), (140, 85, 5), (170, 130, 7), (205, 75, 4),
                                       (235, 95, 5), (260, 60, 4))):
        a = math.radians(ang)
        tip = (cx + math.cos(a) * ln * 0.55, cy + math.sin(a) * ln * 0.55)
        n = (-math.sin(a) * w * 0.6, math.cos(a) * w * 0.6)
        b1 = (cx + n[0] + math.cos(a) * 6, cy + n[1] + math.sin(a) * 6)
        b2 = (cx - n[0] + math.cos(a) * 6, cy - n[1] + math.sin(a) * 6)
        rays.append(f'<polygon points="{pts([b1, tip, b2])}" fill="#fff8e2" opacity="0.92"/>')
    out.append('<g filter="url(#glow)">' + "".join(rays) + "</g>")
    out.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="11" fill="#ffffff" filter="url(#glow)"/>')
    # sparks flung off along curved paths
    for ang, ln in ((-120, 170), (-40, 190), (20, 160), (150, 175), (200, 150), (-150, 140), (60, 150)):
        a = math.radians(ang)
        x1, y1 = cx + math.cos(a) * 70, cy + math.sin(a) * 70
        x2, y2 = cx + math.cos(a) * ln * 0.85, cy + math.sin(a) * ln * 0.85 + 10
        out.append(f'<path d="M{f(x1)},{f(y1)} L{f(x2)},{f(y2)}" stroke="#ffe7a8" stroke-width="2.2" '
                   f'stroke-linecap="round" opacity="0.8"/>')
        out.append(f'<circle cx="{f(x2)}" cy="{f(y2)}" r="2.6" fill="#fff7dc"/>')
    return out


def motion_and_dust():
    out = []
    # speed lines trailing the kicking leg (behind it, toward the player)
    for i, (y, x0, x1) in enumerate(((0.80, 0.02, 0.24), (0.70, 0.10, 0.34), (0.60, 0.18, 0.42), (0.52, 0.26, 0.48),
                                     (0.45, 0.32, 0.50))):
        a, b = P(x0 - 0.10, y - 0.05), P(x1 - 0.08, y - 0.18)
        out.append(f'<path d="M{f(a[0])},{f(a[1])} L{f(b[0])},{f(b[1])}" stroke="#fff4dc" stroke-width="3" '
                   f'stroke-linecap="round" opacity="{0.35 + 0.08 * i:.2f}" filter="url(#blur1)"/>')
    # dust kicked up under the clash and at the planted feet
    rad("dust", 0.5, 0.5, 0.5, [(0, "#f2d9b0", 0.75), (1, "#f2d9b0", 0)], extra='gradientUnits="objectBoundingBox"')
    for x, y, r in ((0.55, 0.05, 70), (0.70, 0.03, 90), (0.95, 0.02, 60), (-0.10, 0.02, 55), (0.40, 0.04, 50)):
        X, Y = P(x, y)
        out.append(f'<ellipse cx="{f(X)}" cy="{f(Y - 10)}" rx="{r}" ry="{f(r * 0.38)}" fill="#f0d6ad" opacity="0.35" '
                   f'filter="url(#blur7)"/>')
    for i in range(26):
        X, Y = P(0.45 + (i * 37 % 41) / 100, 0.02 + (i * 13 % 17) / 100)
        out.append(f'<circle cx="{f(X)}" cy="{f(Y)}" r="{1.5 + (i % 3)}" fill="#f6e2c0" opacity="0.6"/>')
    return out


def shadows():
    out = []
    rad("shadow", 0.5, 0.5, 0.5, [(0, "#4a2c1c", 0.55), (1, "#4a2c1c", 0)], extra='gradientUnits="objectBoundingBox"')
    for x, rx in ((-0.06, 0.32), (0.88, 0.30), (0.55, 0.18)):
        X, Y = P(x, 0)
        # cast slightly toward the viewer and left, away from the low sun behind
        out.append(f'<ellipse cx="{f(X - 30)}" cy="{f(Y + 8)}" rx="{f(rx * S)}" ry="{f(rx * S * 0.16)}" '
                   f'fill="url(#shadow)"/>')
    return out


def lettering():
    out = []
    out.append('<g font-family="Georgia, \'DejaVu Serif\', serif" fill="#fff6e4">')
    out.append('<text x="64" y="92" font-size="44" letter-spacing="6" font-style="italic" opacity="0.95" '
               'filter="url(#textshadow)">First clash</text>')
    out.append('<text x="66" y="128" font-size="20" letter-spacing="3" opacity="0.8" filter="url(#textshadow)">'
               "RELERE · THE SPARRING GROUND · t = 2.53 s</text>")
    a = P(-0.24, 1.66)
    b = P(1.01, 1.66)
    for (x, y), anchor in ((a, "end"), (b, "start")):
        out.append(f'<text x="{f(x)}" y="{f(y)}" font-size="30" text-anchor="{anchor}" font-weight="bold" '
                   f'fill="#ffe3e0" filter="url(#textshadow)">−18.75 J</text>')
    out.append("</g>")
    return out


def filters():
    out = []
    for name, sd in (("blur1", 0.8), ("blur2", 1.6), ("blur3", 2.6), ("blur4", 3.6), ("blur7", 7), ("blur12", 12)):
        out.append(f'<filter id="{name}" x="-30%" y="-30%" width="160%" height="160%">'
                   f'<feGaussianBlur stdDeviation="{sd}"/></filter>')
    out.append('<filter id="glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="4" '
               'result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/>'
               '</feMerge></filter>')
    out.append('<filter id="textshadow" x="-10%" y="-30%" width="120%" height="160%"><feDropShadow dx="0" dy="2" '
               'stdDeviation="3" flood-color="#1a1020" flood-opacity="0.6"/></filter>')
    # the fighters' rim light: a warm edge on whichever side faces the sun, from the alpha offset away from it
    out.append('<filter id="rim" x="-10%" y="-10%" width="120%" height="120%">'
               '<feOffset in="SourceAlpha" dx="-3" dy="2.5" result="off"/>'
               '<feComposite in="SourceAlpha" in2="off" operator="out" result="edge"/>'
               '<feGaussianBlur in="edge" stdDeviation="1.2" result="edgeb"/>'
               '<feFlood flood-color="#ffd890" flood-opacity="0.8"/>'
               '<feComposite in2="edgeb" operator="in" result="rimc"/>'
               '<feOffset in="SourceAlpha" dx="5" dy="-4" result="off2"/>'
               '<feComposite in="SourceAlpha" in2="off2" operator="out" result="edge2"/>'
               '<feGaussianBlur in="edge2" stdDeviation="2" result="edge2b"/>'
               '<feFlood flood-color="#7fb4d6" flood-opacity="0.22"/>'
               '<feComposite in2="edge2b" operator="in" result="fillc"/>'
               '<feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="fillc"/><feMergeNode in="rimc"/></feMerge>'
               '</filter>')
    out.append('<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" '
               'baseFrequency="0.9" numOctaves="2" seed="7"/><feColorMatrix type="saturate" values="0"/>'
               '<feComponentTransfer><feFuncA type="table" tableValues="0 0.06"/></feComponentTransfer></filter>')
    return out


def build():
    _defs.clear()
    body = []
    body += sky()
    body += far_scene()
    body += ground()
    body += beam_frame(40, 640, 0.9, "blur3")
    body += bench()
    body += watchers()
    body += beam_frame(1420, 690, 1.1, "blur3")
    body += shadows()
    body += ['<g filter="url(#rim)">'] + player() + ["</g>"]
    body += ['<g filter="url(#rim)">'] + owzek() + ["</g>"]
    body += motion_and_dust()
    body += impact()
    body += dolris_foreground()
    # the near beam post at the bottom right, out of focus
    body.append('<g filter="url(#blur7)"><rect x="1490" y="600" width="40" height="320" fill="#e8d2ad"/>'
                '<rect x="1490" y="600" width="12" height="320" fill="#c4a37a"/>'
                '<rect x="1380" y="610" width="240" height="34" fill="#f1dfbd"/></g>')
    # light shafts from the low sun, a warm wash and a vignette
    lin("shaft", 0, 0, 1, 0, [(0, "#fff0cf", 0), (0.5, "#fff0cf", 0.16), (1, "#fff0cf", 0)], units="objectBoundingBox")
    for x, w, rot in ((1050, 90, 24), (1180, 60, 28), (900, 50, 20)):
        body.append(f'<rect x="{x}" y="-100" width="{w}" height="1100" fill="url(#shaft)" '
                    f'transform="rotate({rot} 1330 330)" filter="url(#blur12)"/>')
    rad("vig", 800, 470, 980, [(0, "#000000", 0), (0.62, "#000000", 0), (1, "#120a14", 0.55)])
    body.append(f'<rect width="{W}" height="{H}" fill="url(#vig)"/>')
    body.append(f'<rect width="{W}" height="{H}" filter="url(#grain)" opacity="0.9"/>')
    body += lettering()
    # rim clip used by heads: just a full-frame clip (kept simple)
    _defs.append(f'<clipPath id="rimclip"><rect width="{W}" height="{H}"/></clipPath>')
    defs = "<defs>" + "".join(filters()) + "".join(_defs) + "</defs>"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            + defs + "\n" + "\n".join(body) + "\n</svg>\n")


def render(svg_path, png_path):
    """Screenshot the SVG at 1600 x 900 with headless Chrome."""
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--allow-file-access-from-files", f"--user-data-dir={tmp}/prof",
                        f"--window-size={W},{H}", f"--screenshot={png_path}", f"file://{svg_path}"],
                       check=True, capture_output=True, timeout=120)


def main():
    svg = build()
    os.makedirs(os.path.dirname(OUT_SVG), exist_ok=True)
    with open(OUT_SVG, "w") as fh:
        fh.write(svg)
    render(OUT_SVG, OUT_PNG)
    print(OUT_SVG)
    print(OUT_PNG)


if __name__ == "__main__":
    main()

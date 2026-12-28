"""The first clash of the Allsides sparring bout, as an anime impact frame.

The same moment as ``first_clash.py`` and ``first_clash_painted.py`` (bout
time t = 2.533 s): the player's kick at Owzek's legs meets Owzek's lifted,
turned-out shin. Where those versions show the whole scene, this one is a
single tight, low-angle impact frame in the manner of an anime key frame:
no scenery and no watchers, just the two legs cropped hard by the frame on
a strong diagonal -- the player's grey trouser leg and wrapped foot driving
in from the lower left, Owzek's plum-trousered shin and bare slate-grey foot
dropping from the upper right under the flare of their ink-blue coat with
its brass clasps and chain -- and a white impact flash where foot meets
shin, with a shockwave ring, sharp sparks, radial speed lines, flat cel
shading with hard-edged shadows, thick ink outlines, halftone screen tone
and an impact onomatopoeia. A slanted inset strip shows Owzek's eyes (eyes
and brows only, never a mouth).

Run from the repository root:
``uv run python scripts/sprite_drafts/first_clash_anime.py``; writes
``docs/combat/art/first_clash_anime.svg`` and renders the 1600 x 900
``first_clash_anime.png`` beside it with headless Chrome.

Components
----------
- how: How does the first clash of the sparring bout look as an anime frame?
- how_parent: base_fight
"""
import math
import os
import random
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT_SVG = os.path.join(ROOT, "docs", "combat", "art", "first_clash_anime.svg")
OUT_PNG = os.path.join(ROOT, "docs", "combat", "art", "first_clash_anime.png")

W, H = 1600, 900
INK = "#0c0a1c"
IX, IY = 912, 445  # impact point

# palette
BG_DEEP = "#140f33"
BG_MID = "#2a1a55"
PLUM = "#6e2a5c"
PLUM_SH = "#3f1438"
PLUM_HI = "#a04f86"
COAT = "#1f3470"
COAT_SH = "#111c44"
COAT_HI = "#3a5aa8"
BRASS = "#e8b64a"
BRASS_SH = "#9a6a1c"
SLATE = "#7d8794"
SLATE_SH = "#4a5260"
SLATE_HI = "#b9c2cc"
GREY = "#8c929b"
GREY_SH = "#555b66"
GREY_HI = "#c9ced5"
WRAP = "#d9dce0"
WRAP_SH = "#9aa0a8"
ACCENT = "#ff5a2a"
GOLD = "#ffd76a"


def f(x):
    return f"{x:.1f}"


def path(points, close=True):
    d = "M " + " L ".join(f"{f(x)},{f(y)}" for x, y in points)
    return d + (" Z" if close else "")


def smooth(points, close=True, tension=0.5):
    """Catmull-Rom spline through points as an SVG path."""
    n = len(points)
    pts = points[:]
    d = f"M {f(pts[0][0])},{f(pts[0][1])}"
    rng = range(n) if close else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if (close or i > 0) else pts[i]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if (close or i + 2 < n) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) * tension / 3, p1[1] + (p2[1] - p0[1]) * tension / 3)
        c2 = (p2[0] - (p3[0] - p1[0]) * tension / 3, p2[1] - (p3[1] - p1[1]) * tension / 3)
        d += f" C {f(c1[0])},{f(c1[1])} {f(c2[0])},{f(c2[1])} {f(p2[0])},{f(p2[1])}"
    return d + (" Z" if close else "")


def limb(centre, widths):
    """Outline points of a tapered limb along a centreline polyline."""
    left, right = [], []
    n = len(centre)
    for i, (x, y) in enumerate(centre):
        a = centre[max(i - 1, 0)]
        b = centre[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln, dx / ln
        wl, wr = widths[i] if isinstance(widths[i], tuple) else (widths[i], widths[i])
        left.append((x + nx * wl, y + ny * wl))
        right.append((x - nx * wr, y - ny * wr))
    return left + right[::-1]


def shape(d, fill, stroke=INK, sw=7, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round" {extra}/>'


def defs():
    return f"""<defs>
  <radialGradient id="bg" cx="{IX / W:.3f}" cy="{IY / H:.3f}" r="0.9">
    <stop offset="0" stop-color="#ffffff"/>
    <stop offset="0.07" stop-color="#ffe9b0"/>
    <stop offset="0.18" stop-color="{ACCENT}"/>
    <stop offset="0.34" stop-color="{PLUM}"/>
    <stop offset="0.6" stop-color="{BG_MID}"/>
    <stop offset="1" stop-color="{BG_DEEP}"/>
  </radialGradient>
  <radialGradient id="flash" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="#ffffff"/>
    <stop offset="0.55" stop-color="#ffffff"/>
    <stop offset="0.8" stop-color="#fff2c4" stop-opacity="0.85"/>
    <stop offset="1" stop-color="#ffd76a" stop-opacity="0"/>
  </radialGradient>
  <pattern id="dots" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(30)">
    <circle cx="6" cy="6" r="2.3" fill="{INK}"/>
  </pattern>
  <pattern id="dotsW" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(30)">
    <circle cx="5" cy="5" r="1.6" fill="#ffffff"/>
  </pattern>
  <radialGradient id="toneMask" cx="{IX / W:.3f}" cy="{IY / H:.3f}" r="0.8">
    <stop offset="0.25" stop-color="#000"/>
    <stop offset="1" stop-color="#fff"/>
  </radialGradient>
  <mask id="edgeTone"><rect width="{W}" height="{H}" fill="url(#toneMask)"/></mask>
  <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
    <feGaussianBlur stdDeviation="14"/>
  </filter>
</defs>"""


def speed_lines(rng):
    out = []
    for i in range(150):
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(260, 520)
        r1 = 1900
        wdt = rng.uniform(0.004, 0.018)
        p0 = (IX + math.cos(a) * r0, IY + math.sin(a) * r0)
        p1 = (IX + math.cos(a - wdt) * r1, IY + math.sin(a - wdt) * r1)
        p2 = (IX + math.cos(a + wdt) * r1, IY + math.sin(a + wdt) * r1)
        col = "#ffffff" if rng.random() < 0.7 else GOLD
        op = rng.uniform(0.25, 0.75)
        out.append(f'<path d="{path([p0, p1, p2])}" fill="{col}" opacity="{op:.2f}"/>')
    # dark focus lines at the frame edges
    for i in range(90):
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(620, 900)
        wdt = rng.uniform(0.006, 0.02)
        p0 = (IX + math.cos(a) * r0, IY + math.sin(a) * r0)
        p1 = (IX + math.cos(a - wdt) * 1900, IY + math.sin(a - wdt) * 1900)
        p2 = (IX + math.cos(a + wdt) * 1900, IY + math.sin(a + wdt) * 1900)
        out.append(f'<path d="{path([p0, p1, p2])}" fill="{INK}" opacity="0.85"/>')
    return "\n".join(out)


def owzek_leg():
    """Owzek's raised knee and turned-out shin, dropping from upper right."""
    out = []
    # coat flare behind the leg: ink-blue cloth sweeping off the top right
    coat = [(1610, -10), (1610, 520), (1540, 610), (1470, 560), (1420, 640),
            (1340, 560), (1250, 480), (1245, 320), (1270, 160), (1300, -10)]
    out.append(shape(smooth(coat, tension=0.35), COAT, sw=8))
    coat_sh = [(1610, 300), (1610, 520), (1540, 610), (1470, 560), (1420, 640),
               (1340, 560), (1300, 470), (1420, 420), (1520, 330)]
    out.append(f'<path d="{smooth(coat_sh, tension=0.4)}" fill="{COAT_SH}"/>')
    # coat lining folds
    out.append(f'<path d="M 1440,40 Q 1420,300 1420,600" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>')
    out.append(f'<path d="M 1450,60 Q 1460,320 1540,590" fill="none" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>')
    out.append(f'<path d="M 1300,60 Q 1275,220 1270,440" fill="none" stroke="{COAT_HI}" stroke-width="6" stroke-linecap="round"/>')
    # brass trim along the hem
    out.append(f'<path d="M 1250,480 L 1340,560 L 1420,640 L 1470,560 L 1540,610" fill="none" stroke="{BRASS}" stroke-width="7" stroke-linejoin="round"/>')

    # thigh from top (off-frame) to knee, then shin down to the ankle
    thigh = limb([(1260, -60), (1180, 80), (1090, 190)], [92, 86, 78])
    out.append(shape(smooth(thigh, tension=0.3), PLUM, sw=8))
    shin_c = [(1100, 175), (1040, 290), (975, 410), (930, 520), (905, 590)]
    shin = limb(shin_c, [(74, 74), (70, 66), (62, 56), (52, 46), (44, 40)])
    out.append(shape(smooth(shin, tension=0.3), PLUM, sw=8))
    # hard cel shadow on the far (right) side of thigh and shin
    sh = [(1270, -60), (1340, -60), (1250, 120), (1160, 230), (1080, 360), (1000, 500),
          (950, 600), (935, 560), (990, 440), (1060, 300), (1140, 170), (1230, 30)]
    out.append(f'<path d="{smooth(sh, tension=0.3)}" fill="{PLUM_SH}"/>')
    # trouser crease highlights
    out.append(f'<path d="M 1065,215 Q 1020,300 980,370" fill="none" stroke="{PLUM_HI}" stroke-width="9" stroke-linecap="round"/>')
    out.append(f'<path d="M 1200,-20 Q 1150,80 1100,150" fill="none" stroke="{PLUM_HI}" stroke-width="9" stroke-linecap="round"/>')
    # white rim light on the edge facing the flash (left side)
    rim = limb(shin_c, [(64, 0), (60, 0), (52, 0), (42, 0), (34, 0)])[:len(shin_c)]
    out.append(f'<path d="{smooth(rim, close=False, tension=0.3)}" fill="none" stroke="#ffffff" stroke-width="7" stroke-linecap="round"/>')
    trim = limb([(1260, -60), (1180, 80), (1090, 190)], [82, 76, 68])[:3]
    out.append(f'<path d="{smooth(trim, close=False, tension=0.3)}" fill="none" stroke="#ffd9c4" stroke-width="6" stroke-linecap="round"/>')
    # rolled trouser cuff
    cuff = limb([(950, 545), (925, 600)], [52, 52])
    out.append(shape(smooth(cuff, tension=0.2), PLUM, sw=7))
    # bare ankle and foot, sole turned out, toes hooked back
    ankle = [(866, 580), (950, 592), (970, 640), (968, 692), (934, 718), (862, 738),
             (790, 760), (734, 764), (720, 742), (752, 716), (812, 686), (848, 650), (854, 612)]
    out.append(shape(smooth(ankle, tension=0.4), SLATE, sw=7))
    out.append(f'<path d="{smooth([(970, 640), (968, 692), (934, 718), (862, 738), (790, 760), (734, 764), (760, 742), (850, 716), (930, 690), (950, 650)], close=True, tension=0.4)}" fill="{SLATE_SH}"/>')
    out.append(f'<path d="M 866,610 Q 860,650 820,690" fill="none" stroke="#ffffff" stroke-width="6" stroke-linecap="round"/>')
    out.append(f'<circle cx="928" cy="626" r="7" fill="{SLATE_HI}"/>')
    # toe separations
    for tx, ty in [(752, 728), (772, 722), (792, 714)]:
        out.append(f'<path d="M {tx},{ty} q 2,14 -4,26" fill="none" stroke="{INK}" stroke-width="3.5" stroke-linecap="round"/>')

    # brass chain swinging from the coat
    chain = []
    for i in range(14):
        t = i / 13
        x = 1252 + 160 * t + 40 * math.sin(t * math.pi)
        y = 330 + 250 * t - 60 * math.sin(t * math.pi * 0.9)
        chain.append((x, y))
    for i, (x, y) in enumerate(chain):
        rot = 35 if i % 2 else -35
        out.append(f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="15" ry="8" transform="rotate({rot} {f(x)} {f(y)})" fill="none" stroke="{INK}" stroke-width="9"/>')
        out.append(f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="15" ry="8" transform="rotate({rot} {f(x)} {f(y)})" fill="none" stroke="{BRASS}" stroke-width="4.5"/>')
    # brass clasps on the coat edge
    for cx, cy in [(1250, 330), (1268, 200), (1296, 70)]:
        out.append(f'<rect x="{cx - 20}" y="{cy - 13}" width="40" height="26" rx="6" fill="{BRASS}" stroke="{INK}" stroke-width="5"/>')
        out.append(f'<rect x="{cx - 20}" y="{cy + 2}" width="40" height="11" rx="5" fill="{BRASS_SH}"/>')
    return "\n".join(out)


def player_leg():
    """The player's kicking leg, from off-frame lower left, foot into the shin."""
    out = []
    centre = [(-120, 1000), (60, 860), (250, 730), (440, 625), (610, 540), (750, 478)]
    leg = limb(centre, [(130, 120), (118, 110), (100, 94), (96, 88), (66, 62), (56, 52)])
    out.append(shape(smooth(leg, tension=0.25), GREY, sw=9))
    # hard shadow on the underside
    under = limb(centre, [(0, 120), (0, 112), (0, 96), (0, 80), (0, 64), (0, 54)])
    sh = [p for p in under]
    out.append(f'<path d="{smooth(sh, tension=0.25)}" fill="{GREY_SH}"/>')
    # cut a lit band back over the shadow edge (cel step)
    band = limb([(x, y - 18) for x, y in centre], [(60, 0), (54, 0), (46, 0), (38, 0), (30, 0), (24, 0)])
    out.append(f'<path d="{smooth(band, tension=0.25)}" fill="{GREY_HI}" opacity="0.55"/>')
    # fabric folds behind the knee and at the shin
    out.append(f'<path d="M 300,760 q 40,-30 90,-30" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>')
    out.append(f'<path d="M 520,650 q 30,-30 70,-30" fill="none" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>')
    out.append(f'<path d="M 120,640 Q 330,560 600,470" fill="none" stroke="#ffffff" stroke-width="6" stroke-linecap="round" opacity="0.8"/>')
    # wrapped foot: instep driving into the shin, toes pointed
    foot = [(700, 430), (760, 412), (840, 404), (900, 414), (928, 436), (905, 458),
            (840, 482), (770, 524), (720, 530)]
    out.append(shape(smooth(foot, tension=0.4), WRAP, sw=8))
    out.append(f'<path d="{smooth([(720, 530), (770, 524), (840, 482), (905, 458), (885, 478), (820, 508), (760, 538)], close=True, tension=0.4)}" fill="{WRAP_SH}"/>')
    # wrap bands
    for x in (750, 790, 830):
        out.append(f'<path d="M {x},{418 - (x - 750) * 0.1:.0f} q 12,40 -6,{100 - (x - 750) * 0.55:.0f}" fill="none" stroke="{WRAP_SH}" stroke-width="5" stroke-linecap="round"/>')
    out.append(f'<path d="M 750,422 Q 830,402 900,418" fill="none" stroke="#ffffff" stroke-width="6" stroke-linecap="round"/>')
    # trouser hem over the ankle
    hem = limb([(680, 510), (730, 488)], [64, 60])
    out.append(shape(smooth(hem, tension=0.2), GREY_SH, sw=8))
    # motion trails behind the leg
    for i, (dy, ln) in enumerate([(-80, 380), (-30, 520), (40, 460), (110, 300)]):
        x0, y0 = 160 + i * 20, 520 + dy + i * 10
        out.append(f'<path d="M {x0},{y0} l {ln},{-ln * 0.45:.0f}" stroke="#ffffff" stroke-width="{10 - i * 2}" stroke-linecap="round" opacity="0.7"/>')
    return "\n".join(out)


def impact_back(rng):
    """The starburst behind the two legs, so both stay readable over it."""
    out = []
    out.append(f'<circle cx="{IX}" cy="{IY}" r="220" fill="#fff4c8" opacity="0.6" filter="url(#glow)"/>')
    # jagged starburst
    pts = []
    for i in range(36):
        a = i / 36 * 2 * math.pi
        r = 260 if i % 2 == 0 else 80
        r *= rng.uniform(0.75, 1.25)
        pts.append((IX + math.cos(a) * r * 1.25, IY + math.sin(a) * r * 0.9))
    out.append(f'<path d="{path(pts)}" fill="#ffffff" stroke="{INK}" stroke-width="6" stroke-linejoin="miter"/>')
    inner = []
    for i in range(24):
        a = i / 24 * 2 * math.pi + 0.1
        r = 140 if i % 2 == 0 else 55
        r *= rng.uniform(0.8, 1.2)
        inner.append((IX + math.cos(a) * r * 1.2, IY + math.sin(a) * r * 0.9))
    out.append(f'<path d="{path(inner)}" fill="{GOLD}"/>')
    out.append(f'<ellipse cx="{IX}" cy="{IY}" rx="70" ry="52" fill="#ffffff"/>')
    return "\n".join(out)


def impact_front(rng):
    """Contact flare, shockwave rings and sparks over the legs."""
    out = []
    # thin four-point flare exactly at the contact
    fl = [(IX - 150, IY + 20), (IX - 8, IY - 6), (IX, IY - 120), (IX + 8, IY - 6),
          (IX + 150, IY - 20), (IX + 8, IY + 6), (IX, IY + 120), (IX - 8, IY + 6)]
    out.append(f'<circle cx="{IX}" cy="{IY}" r="34" fill="#ffffff" opacity="0.9" filter="url(#glow)"/>')
    out.append(f'<path d="{path(fl)}" fill="#ffffff"/>')
    out.append(f'<circle cx="{IX}" cy="{IY}" r="14" fill="#ffffff"/>')
    # shockwave rings, tilted with the diagonal
    out.append(f'<ellipse cx="{IX}" cy="{IY}" rx="330" ry="120" transform="rotate(-28 {IX} {IY})" fill="none" stroke="#ffffff" stroke-width="10" opacity="0.9"/>')
    out.append(f'<ellipse cx="{IX}" cy="{IY}" rx="400" ry="150" transform="rotate(-28 {IX} {IY})" fill="none" stroke="#ffffff" stroke-width="3" stroke-dasharray="60 30 10 30" opacity="0.7"/>')
    # sharp sparks
    for i in range(18):
        # fly out into the open: up and up-left over the foot, and right/down-right past the shin
        a = rng.choice([rng.uniform(-2.9, -1.75), rng.uniform(-0.55, 1.1), rng.uniform(-2.9, -1.4)])
        r0 = rng.uniform(140, 220)
        r1 = r0 + rng.uniform(80, 260)
        w = rng.uniform(5, 12)
        x0, y0 = IX + math.cos(a) * r0, IY + math.sin(a) * r0
        x1, y1 = IX + math.cos(a) * r1, IY + math.sin(a) * r1
        nx, ny = -math.sin(a) * w, math.cos(a) * w
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        col = rng.choice(["#ffffff", "#ffffff", GOLD, ACCENT])
        out.append(f'<path d="{path([(x0, y0), (mx + nx, my + ny), (x1, y1), (mx - nx, my - ny)])}" fill="{col}" stroke="{INK}" stroke-width="2.5"/>')
    return "\n".join(out)


def onomatopoeia():
    """A big slanted DOKK! with ink outline and a red-orange drop shadow."""
    txt = "DOKK!"
    base = (f'font-family="Impact, Anton, \'Arial Black\', sans-serif" font-weight="900" '
            f'font-size="160" font-style="italic" letter-spacing="-6"')
    g = f'<g transform="translate(1110 850) rotate(-12) skewX(-10)">'
    g += f'<text x="14" y="14" {base} fill="{ACCENT}" stroke="{INK}" stroke-width="26" stroke-linejoin="round">{txt}</text>'
    g += f'<text x="0" y="0" {base} fill="none" stroke="{INK}" stroke-width="26" stroke-linejoin="round">{txt}</text>'
    g += f'<text x="0" y="0" {base} fill="#ffffff" stroke="#ffffff" stroke-width="6" stroke-linejoin="round">{txt}</text>'
    g += f'<text x="0" y="0" {base} fill="url(#dots)" opacity="0.25">{txt}</text>'
    g += "</g>"
    return g


def eye_inset():
    """A slanted strip across the upper right with Owzek's calm, narrowed eyes."""
    strip = [(14, 14), (660, 14), (610, 190), (14, 250)]
    clip = f'<clipPath id="strip"><path d="{path(strip)}"/></clipPath>'
    out = [f'<defs>{clip}</defs>']
    out.append(f'<path d="{path([(p[0] + 12, p[1] + 12) for p in strip])}" fill="{INK}"/>')
    out.append(f'<g clip-path="url(#strip)">')
    out.append(f'<rect x="0" y="0" width="680" height="260" fill="{SLATE}"/>')
    # hard shadow under the brow ridge and down the far side of the face
    out.append(f'<path d="M 0,0 L 680,0 L 680,70 Q 340,60 0,110 Z" fill="{SLATE_SH}"/>')
    out.append(f'<path d="M 520,0 L 680,0 L 680,260 L 570,260 Z" fill="{SLATE_SH}"/>')
    out.append(f'<path d="M 40,250 Q 300,170 640,150" fill="none" stroke="{SLATE_HI}" stroke-width="6"/>')
    out.append(f'<rect x="0" y="0" width="680" height="260" fill="url(#dots)" opacity="0.18"/>')
    for cx, cy, s in [(185, 135, 1), (430, 118, -1)]:
        # brow: heavy, level, set low
        bx = [(cx - 95 * s, cy - 40), (cx + 85 * s, cy - 58), (cx + 95 * s, cy - 44), (cx - 90 * s, cy - 26)]
        out.append(f'<path d="{path(bx)}" fill="{INK}"/>')
        # eye: narrow almond, bright gold iris, ink pupil
        eye = f"M {cx - 80 * s},{cy} Q {cx},{cy - 34} {cx + 80 * s},{cy - 12} Q {cx + 10 * s},{cy + 22} {cx - 80 * s},{cy} Z"
        out.append(f'<path d="{eye}" fill="#f4f1ea" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>')
        ex = cx + 14 * s
        out.append(f'<clipPath id="e{cx}"><path d="{eye}"/></clipPath>')
        out.append(f'<g clip-path="url(#e{cx})"><circle cx="{ex}" cy="{cy - 6}" r="24" fill="{BRASS}" stroke="{INK}" stroke-width="4"/>'
                   f'<circle cx="{ex}" cy="{cy - 6}" r="11" fill="{INK}"/>'
                   f'<rect x="{cx - 90}" y="{cy - 40}" width="180" height="22" fill="{INK}" opacity="0.45"/></g>')
        out.append(f'<circle cx="{ex - 9 * s}" cy="{cy - 14}" r="5" fill="#ffffff"/>')
        out.append(f'<path d="{eye}" fill="none" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>')
    out.append('</g>')
    out.append(f'<path d="{path(strip)}" fill="none" stroke="{INK}" stroke-width="8"/>')
    out.append(f'<path d="{path(strip)}" fill="none" stroke="#ffffff" stroke-width="3"/>')
    return "\n".join(out)


def build():
    rng = random.Random(7)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
             defs(),
             f'<rect width="{W}" height="{H}" fill="url(#bg)"/>',
             speed_lines(rng),
             f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity="0.35" mask="url(#edgeTone)"/>',
             impact_back(rng),
             owzek_leg(),
             player_leg(),
             impact_front(random.Random(11)),
             onomatopoeia(),
             eye_inset(),
             # letterbox frame
             f'<rect x="0" y="0" width="{W}" height="{H}" fill="none" stroke="{INK}" stroke-width="28"/>',
             '</svg>']
    return "\n".join(parts)


def render(svg_path, png_path):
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

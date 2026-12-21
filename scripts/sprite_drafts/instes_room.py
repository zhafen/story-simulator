"""Instes's hexagonal room in a 3/4 view (from a little in front and above), 16 px per metre, Apollo palette.

Flat sides east and west; a new gap eaten in the west face opens onto the commons, the older one is
on the south-east face. The room only: the world viewer stands Instes in it from the registry.
"""
import math, random
from room3q import Room, hx, INK, ellipse
Rc = 2 * math.sqrt(3); Ti = .3 / math.cos(math.radians(30)); R = Room(6.0, 2 * Rc)
FLOOR, EARTH, CAP, BROKEN = hx('#ebede9'), hx('#ad7757'), hx('#d7b594'), hx('#7a4841')
V = lambda r, i: (r * math.cos(math.radians(30 + 60 * i)), r * math.sin(math.radians(30 + 60 * i)))
R.flat([V(Rc - Ti, i) for i in range(6)], FLOOR)
rnd = random.Random(7)                                                   # sawdust from the gnawed gaps and the Mound
for sx, sy, n in ((-2.2, 0, 14), (1.2, -2.1, 10), (0, 0, 10)):
    for _ in range(n): R.img.putpixel((round(R.X(sx + rnd.uniform(-.8, .8))), round(R.Y(sy + rnd.uniform(-.8, .8)))), CAP + (255,))
lerp = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
gaps = {2: (.5 - .9 / Rc, .5 + .9 / Rc), 4: (.5 - .75 / Rc, .5 + .75 / Rc)}   # new west gap onto the commons; older south-east gap
draws = []
for i in range(6):
    o0, o1, n0, n1 = V(Rc, i), V(Rc, i + 1), V(Rc - Ti, i), V(Rc - Ti, i + 1)
    spans = [(0, gaps[i][0]), (gaps[i][1], 1)] if i in gaps else [(0, 1)]
    for a, b in spans:
        quad = [lerp(o0, o1, a), lerp(o0, o1, b), lerp(n0, n1, b), lerp(n0, n1, a)]
        draws.append((min(p[1] for p in quad), lambda q=quad: R.block(q, 1.2, CAP, EARTH)))
    for t in gaps.get(i, ()):
        x, y = lerp(lerp(o0, o1, t), lerp(n0, n1, t), .5)
        draws.append((y - .01, lambda x=x, y=y: R.box(x, y, .22, .22, 1.25, BROKEN)))   # broken ends
def stack():
    R.box(0, 2.2, 1.6, .8, .6, BROKEN)
    for k in range(3): R.draw.line([R.X(-.75), R.Y(1.95 + k * .25, .6), R.X(.75), R.Y(1.95 + k * .25, .6)], fill=hx('#c09473'))   # beam seams
def scaffold():
    for x in (2.15, 2.55):
        for y in (1.2, -.2): R.box(x, y, .08, .08, 2.0, hx('#be772b'))
    R.box(2.35, .5, .6, 1.5, .05, hx('#d0da91'), z0=1.2)
def mound():
    R.cone(0, 0, .7, .2, 2.2, hx('#884b2b'))
    for a, z in ((-.25, .5), (.2, 1.0), (-.05, 1.5), (.3, .3)): R.draw.rectangle([R.X(a), R.Y(-.5, z), R.X(a) + 1, R.Y(-.5, z) + 1], fill=hx('#4d2b32'))
draws += [(2.2, stack), (1.2, scaffold), (0.01, mound),
          (-1.1, lambda: (R.box(1.2, -1.7, .5, 1.2, .4, hx('#577277')), R.box(1.2, -1.7, .3, .95, .0, hx('#a8ca58'), z0=.4))),
          (-1.55, lambda: (R.cyl(-.5, -2.0, .95, .45, .2, hx('#25562e')), R.cyl(-1.15, -2.0, .25, .18, .1, hx('#75a743'))))]
for _, f in sorted(draws, key=lambda t: -t[0]): f()
print(R.save('instes_room'))

"""Instes's hexagonal room in a 3/4 view (from a little in front and above), 16 px per metre, Apollo palette."""
import math, random
from room3q import Room, hx, INK, ellipse
exec(open('instes_apollo.py').read().split("\nif __name__")[0])   # instes()
Rc = 2 * math.sqrt(3); Ti = .3 / math.cos(math.radians(30)); R = Room(2 * Rc, 6.0)
FLOOR, EARTH, CAP, BROKEN = hx('#ebede9'), hx('#ad7757'), hx('#d7b594'), hx('#7a4841')
V = lambda r, i: (r * math.cos(math.radians(60 * i)), r * math.sin(math.radians(60 * i)))
R.flat([V(Rc - Ti, i) for i in range(6)], FLOOR)
rnd = random.Random(7)                                                   # sawdust from the gnawed gap and the Mound
for sx, sy, n in ((2.1, 1.2, 14), (0, 0, 10)):
    for _ in range(n): R.img.putpixel((round(R.X(sx + rnd.uniform(-.9, .9))), round(R.Y(sy + rnd.uniform(-.9, .9)))), CAP + (255,))
lerp = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
gaps = {0: (.5 - .75 / Rc, .5 + .75 / Rc), 4: (.5 - .5 / Rc, .5 + .5 / Rc)}   # north-east gap she has eaten; south entrance
draws = []
for i in range(6):
    o0, o1, n0, n1 = V(Rc, i), V(Rc, i + 1), V(Rc - Ti, i), V(Rc - Ti, i + 1)
    spans = [(0, gaps[i][0]), (gaps[i][1], 1)] if i in gaps else [(0, 1)]
    for a, b in spans:
        quad = [lerp(o0, o1, a), lerp(o0, o1, b), lerp(n0, n1, b), lerp(n0, n1, a)]
        draws.append((sum(p[1] for p in quad) / 4, lambda q=quad: R.block(q, 1.2, CAP, EARTH)))
    if i == 0:
        for t in gaps[0]:
            x, y = lerp(lerp(o0, o1, t), lerp(n0, n1, t), .5)
            draws.append((y - .01, lambda x=x, y=y: R.box(x, y, .22, .22, 1.25, BROKEN)))   # broken ends
def stack():
    R.box(-2.2, 0, .8, 1.6, .6, BROKEN)
    for k in range(3): R.draw.rectangle([R.X(-2.55 + k * .27), R.Y(-.8, .45), R.X(-2.55 + k * .27) + 2, R.Y(-.8, .45) + 3], fill=hx('#c09473'))   # end-grain
def scaffold():
    for x in (-1.2, .2):
        for y in (2.55, 2.15): R.box(x, y, .08, .08, 2.0, hx('#be772b'))
    R.box(-.5, 2.35, 1.5, .6, .05, hx('#d0da91'), z0=1.2)
def mound():
    R.cone(0, 0, .7, .2, 2.2, hx('#884b2b'))
    for a, z in ((-.25, .5), (.2, 1.0), (-.05, 1.5), (.3, .3)): R.draw.rectangle([R.X(a), R.Y(-.5, z), R.X(a) + 1, R.Y(-.5, z) + 1], fill=hx('#4d2b32'))
draws += [(2.35, scaffold), (1.2, lambda: (R.box(1.7, 1.2, 1.2, .5, .4, hx('#577277')), R.box(1.7, 1.2, .95, .3, .0, hx('#a8ca58'), z0=.4))),
          (0.0, stack), (0.01, mound), (-1.4, lambda: R.sprite(instes(), -.3, -1.4)),
          (-1.6, lambda: (R.cyl(1.2, -1.6, .95, .45, .2, hx('#25562e')), R.cyl(1.85, -1.6, .25, .18, .1, hx('#75a743'))))]
for _, f in sorted(draws, key=lambda t: -t[0]): f()
print(R.save('instes_room'))

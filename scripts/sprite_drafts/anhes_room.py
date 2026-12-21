"""Anhes's round room in a 3/4 view (from a little in front and above), 16 px per metre, Apollo palette."""
import math
from room3q import Room, hx, INK, ellipse, K
exec(open('anhes_apollo.py').read().split('\nv=[')[0])     # anhes()
FLOOR, EDGE, GOLDL, GOLDD = hx('#ebede9'), hx('#c7cfcc'), hx('#e8c170'), hx('#de9e41')
ROBE, HAIR, WOOD, WEAVE, MAT = hx('#402751'), hx('#1e1d39'), hx('#7a4841'), hx('#be772b'), hx('#7a367b')
Rr = 4.0; R = Room(8, 8)
R.flat(ellipse(0, 0, Rr, Rr, 96), FLOOR, outline=EDGE)
south = -math.pi / 2                                                     # gold spiral inlaid in the floor, Gap to centre
R.draw.line([(R.X((Rr - .25 - (Rr - .8) * f) * math.cos(south - 4 * math.pi * f)), R.Y((Rr - .25 - (Rr - .8) * f) * math.sin(south - 4 * math.pi * f))) for f in [i / 399 for i in range(400)]], fill=GOLDL)
gap = 1.2 / Rr; posts = [south + gap / 2 + k * (2 * math.pi - gap) / 23 for k in range(24)]
pt = lambda a: ((Rr - .1) * math.cos(a), (Rr - .1) * math.sin(a))
draws = []                                                               # (north-south order, how to draw)
for k, a in enumerate(posts):
    x, y = pt(a)
    draws.append((y, lambda x=x, y=y: R.box(x, y, .12, .12, 2.0, GOLDL, GOLDD)))
    if k < 23:                                                           # the thread at shoulder height, to the next post
        x2, y2 = pt(posts[k + 1])
        draws.append(((y + y2) / 2 - .01, lambda x=x, y=y, x2=x2, y2=y2: R.draw.line([R.X(x), R.Y(y, 1.5), R.X(x2), R.Y(y2, 1.5)], fill=GOLDD)))
def loom():
    for x in (-.95, .95): R.box(x, 3.4, .1, .5, 1.8, WOOD)
    for z in (.25, 1.65): R.box(0, 3.4, 2.0, .1, .1, WOOD, z0=z)
    for x in [i * .15 - .75 for i in range(11)]: R.draw.line([R.X(x), R.Y(3.4, .35), R.X(x), R.Y(3.4, 1.62)], fill=GOLDD)
draws += [(3.4, loom),
          (3.1, lambda: (R.cyl(1.5, 3.1, .3, .3, .5, WEAVE), R.flat(ellipse(1.5, 3.1, .15, .15, 12), GOLDL) if False else R.block(ellipse(1.5, 3.1, .16, .16, 12), .0, GOLDL, z0=.5))),
          (0.0, lambda: R.block([(-(Rr - .3) * math.cos(t), (Rr - .3) * math.sin(t)) for t in [-.38 + .76 * i / 20 for i in range(21)]] +
                                [(-(Rr - .8) * math.cos(t), (Rr - .8) * math.sin(t)) for t in [.38 - .76 * i / 20 for i in range(21)]], .45, WOOD)),   # Gathering Bench
          (0.01, lambda: (R.box(3.125, 0, 1.0, 2.0, .05, MAT), R.box(3.125, .7, .8, .4, .08, hx('#a23e8c'), z0=.05))),   # Sleeping Mat and pillow
          (0.02, lambda: R.cyl(0, 0, .5, .5, .4, ROBE)),                                                                    # Knot Stone
          (-1.0, lambda: R.sprite(anhes(ROBE, HAIR), 0, -1.0))]
for _, f in sorted(draws, key=lambda t: -t[0]): f()
print(R.save('anhes_room'))

"""Dolris's room in a 3/4 view (from a little in front and above), 16 px per metre, Apollo palette.

The room faces north onto the commons: entrance in the north wall, rug inside it, specimen shelves
along the south wall. The room only: the world viewer stands Dolris in it from the registry.
"""
from room3q import Room, hx, INK
R = Room(6, 5); FLOOR, GRID, WALL = hx('#ebede9'), hx('#c7cfcc'), hx('#577277'); T = .2
R.flat([(-3, 2.5), (3, 2.5), (3, -2.5), (-3, -2.5)], FLOOR)
for gx in range(-2, 3): R.draw.line([R.X(gx), R.Y(2.5) + 1, R.X(gx), R.Y(-2.5) - 1], fill=GRID)      # 1 m floor tiles
for gy in range(-2, 3): R.draw.line([R.X(-3) + 1, R.Y(gy), R.X(3) - 1, R.Y(gy)], fill=GRID)
R.box(-1.8, 2.5 - T / 2, 2.4, T, 1, WALL); R.box(1.8, 2.5 - T / 2, 2.4, T, 1, WALL)    # north wall, either side of the door
R.flat([(-.75, 2.3), (.75, 2.3), (.75, 1.3), (-.75, 1.3)], hx('#a4dddb'))              # rug inside the door
R.box(-2.4, 2.05, .8, .5, .5, hx('#73bed3'))                                           # tag chest
R.box(-3 + T / 2, 0, T, 5, 1, WALL); R.box(3 - T / 2, 0, T, 5, 1, WALL)               # west and east walls
R.box(-2.35, 0, .9, 2, .4, hx('#a4dddb')); R.box(-2.35, .75, .7, .35, .1, hx('#ebede9'), z0=.4)   # cot and pillow
R.box(0, 0, 1.6, .9, .9, hx('#4f8fba'))                                               # weighing table
R.box(0, 0, .06, .06, .6, hx('#394a50'), z0=.9); R.box(0, 0, .8, .06, .05, hx('#394a50'), z0=1.45)   # great balance
for x in (-.4, .4): R.block([(x + .14 * c, s * .1) for c, s in ((1, 0), (.7, .7), (0, 1), (-.7, .7), (-1, 0), (-.7, -.7), (0, -1), (.7, -.7))], .04, hx('#a4dddb'), z0=1.15)
R.box(2.5, -1.3, .6, 1.2, .75, hx('#577277'))                                         # writing desk
R.box(1.95, -1.3, .4, .4, .45, hx('#752438'))                                         # stool
R.box(0, -2.1, 5.6, .4, 1.8, hx('#202e37'))                                           # specimen shelves, tags on the front
for k in range(8):
    for z in (.5, 1.2): R.draw.rectangle([R.X(-2.45 + k * .7), R.Y(-2.3, z), R.X(-2.45 + k * .7) + 1, R.Y(-2.3, z) + 1], fill=hx('#c7cfcc'))
R.box(0, -2.5 + T / 2, 6, T, 1, WALL)                                                 # south wall
print(R.save('dolris_room'))

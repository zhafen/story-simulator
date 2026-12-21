"""The commons in a 3/4 view (from a little in front and above), 16 px per metre, Apollo palette.

An open 20 m square of Relere's white floor between the gods' rooms, edged in pale stone, with the
table for four at its centre and Dolris's weighing stone beside it to the south.
"""
from room3q import Room, hx, ellipse
R = Room(20, 20)
FLOOR, EDGE, SEAM = hx('#ebede9'), hx('#c7cfcc'), hx('#dfe2de')
R.flat([(-10, 10), (10, 10), (10, -10), (-10, -10)], FLOOR, outline=EDGE)
for k in range(-8, 9, 2):                                                             # 2 m flagstones
    R.draw.line([R.X(k), R.Y(10) + 1, R.X(k), R.Y(-10) - 1], fill=EDGE if k == 0 else SEAM)
    R.draw.line([R.X(-10) + 1, R.Y(k), R.X(10) - 1, R.Y(k)], fill=EDGE if k == 0 else SEAM)
for x, y in ((0, .95), (-.95, 0), (.95, 0)):                                          # four stools, one a side (south one in front)
    R.cyl(x, y, .2, .16, .45, hx('#c7cfcc'))
R.box(0, 0, 1.2, 1.2, .75, hx('#ebede9'), hx('#a8b5b2'))                              # the commons table
R.cyl(0, -.95, .2, .16, .45, hx('#c7cfcc'))
R.cyl(0, -3, 1.0, .8, .4, hx('#819796'), hx('#577277'), n=48)                         # Dolris's weighing stone
R.block(ellipse(0, -3, .55, .42, 24), .0, hx('#a4dddb'), z0=.4)
print(R.save('commons'))

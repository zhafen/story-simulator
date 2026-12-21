"""Owzek's counting-house in a 3/4 view (from a little in front and above), 16 px per metre, Apollo palette.

The hall runs north to south on the west side of the commons, 6 m by 18 m: its long east wall opens
onto the commons, the door is in the north wall, and just inside the door stands the debt shelf, with
Dolris's blank tag on it and Anhes's gold thread running from it out through the door. Only the north
wall is drawn at full height; the others are cut away so the floor shows. The room only: the world
viewer stands Owzek in it from the registry.
"""
from room3q import Room, hx, INK
R = Room(6, 18)
WHITE, PLANK, SHADE = hx('#ebede9'), hx('#c7cfcc'), hx('#a8b5b2')
CREAM, BRASS, RED, BLUE, NAVY, SLATE = hx('#e7d5b3'), hx('#de9e41'), hx('#752438'), hx('#253a5e'), hx('#172038'), hx('#819796')
GOLD, SKY = hx('#e8c170'), hx('#73bed3')
R.flat([(-3, 9), (3, 9), (3, -9), (-3, -9)], WHITE)                                   # plank floor, boards running north-south
for k in range(1, 12): R.draw.line([R.X(-3 + k * .5), R.Y(9) + 1, R.X(-3 + k * .5), R.Y(-9) - 1], fill=PLANK)
for j in range(36):
    for k in range(12):
        if (j + k * 5) % 7 == 0: R.draw.line([R.X(-3 + k * .5) + 1, R.Y(9 - j * .5), R.X(-3 + (k + 1) * .5) - 1, R.Y(9 - j * .5)], fill=PLANK)
R.draw.line([R.X(0), R.Y(9), R.X(0), R.Y(7.0)], fill=GOLD)                          # Anhes's gold thread, shelf to door
T, H = .2, 3.5
R.box(-1.875, 9 - T / 2, 2.25, T, H, WHITE, PLANK); R.box(1.875, 9 - T / 2, 2.25, T, H, WHITE, PLANK)   # north wall, either side of the door
for z in [i * .55 + .3 for i in range(6)]:
    for x0, x1 in ((-3, -.75), (.75, 3)): R.draw.line([R.X(x0) + 1, R.Y(8.8, z), R.X(x1) - 1, R.Y(8.8, z)], fill=SHADE)
R.draw.rectangle([R.X(1.5), R.Y(8.8, 1.8), R.X(2.25), R.Y(8.8, 1.3)], fill=RED, outline=INK)   # the sign
R.cyl(-1.125, 7.875, .35, .3, .5, SLATE)                                              # stool
R.box(1.125, 7.875, .75, .75, .6, SLATE, hx('#577277')); R.draw.rectangle([R.X(1.06), R.Y(7.5, .35), R.X(1.19), R.Y(7.5, .25)], fill=BRASS)   # strongbox
cut = .3                                                                              # cut-away height of the other walls
R.box(-3 + T / 2, -4.875, T, 8.25, cut, WHITE, PLANK); R.box(-3 + T / 2, 4.875, T, 8.25, cut, WHITE, PLANK)   # west wall, opening in the middle
R.box(3 - T / 2, 4.875, T, 8.25, cut, WHITE, PLANK); R.box(3 - T / 2, -4.875, T, 8.25, cut, WHITE, PLANK)   # east wall, open onto the commons
for x, y in ((-2.625, 4.125), (2.625, 4.125)):                                        # shelves, north half (Instes west, Anhes east)
    R.box(x, y, .75, 6.75, 2.0, CREAM, hx('#be772b'))
    for k in range(1, 9): R.draw.line([R.X(x - .3), R.Y(y + 3.375 - k * .75, 2.0), R.X(x + .3), R.Y(y + 3.375 - k * .75, 2.0)], fill=hx('#c09473'))
R.box(0, 6.8, 1.5, .4, 1.2, WHITE, PLANK)                                             # the debt shelf, front to the door
for z in (.4, .8): R.draw.line([R.X(-.7), R.Y(6.6, z), R.X(.7), R.Y(6.6, z)], fill=SHADE)
R.draw.rectangle([R.X(-.05), R.Y(7.0, 1.2) - 2, R.X(.05) + 1, R.Y(7.0, 1.2)], fill=hx('#ebede9'), outline=INK)   # Dolris's blank tag, hung over the top
R.box(0, 0, 1.5, 3.0, .9, BLUE, NAVY)                                                 # ledger-desk, open red ledger
R.draw.rectangle([R.X(-.4), R.Y(.55, .9), R.X(.4), R.Y(-.55, .9)], fill=RED, outline=INK)
R.draw.rectangle([R.X(-.3), R.Y(.45, .9), R.X(.3), R.Y(.03, .9)], fill=CREAM); R.draw.rectangle([R.X(-.3), R.Y(-.03, .9), R.X(.3), R.Y(-.45, .9)], fill=CREAM)
for x, y in ((-2.625, -4.125), (2.625, -4.125)):                                      # shelves, south half (Owzek west, Dolris east)
    R.box(x, y, .75, 6.75, 2.0, CREAM, hx('#be772b'))
    for k in range(1, 9): R.draw.line([R.X(x - .3), R.Y(y + 3.375 - k * .75, 2.0), R.X(x + .3), R.Y(y + 3.375 - k * .75, 2.0)], fill=hx('#c09473'))
R.box(-1.875, -9 + T / 2, 2.25, T, cut, WHITE, PLANK); R.box(1.875, -9 + T / 2, 2.25, T, cut, WHITE, PLANK)   # south wall, opening in the middle
print(R.save('owzek_counting_house'))

"""The base character's fight sprite: a boxing guard, front, left, right and back.

The player character is the base character (``base_template``), so the
fight sprite is that body in a ready stance: guard up, knees bent, feet
apart. Each view copies the matching base view's head rows unchanged
(hair, eyes, brows; no mouth) and keeps its style: no outlines, parts
separated by the darker mid-tone ``d``, the Apollo greys of
``base_template.PALETTE``, ``k`` only at the soles. Front and back hold
both fists up before the chest, just under the chin (from behind only the
raised forearms and elbows show), over a widened stance. The sides stand
side-on: lead fist forward at chin height, rear fist by the chin, lead
foot forward; left is right mirrored. Run from any directory: writes ``base_fight.png``
(the base front / left / right / back on the top row, the fight views
below, at 8x) and prints each fight view's ``palette``/``pixels`` text.

Components
----------
- how: How does the base character stand ready to spar?
- how_parent: base_template
"""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import base_template  # noqa: E402
from render_top_down import sprite_image  # noqa: E402

PALETTE = base_template.PALETTE
W, H = 20, 28


def _head(view, rows=15):
    """Return the first ``rows`` rows of a base view (head and neck), copied unchanged."""
    return view.strip('\n').split('\n')[:rows]


# Front: head and neck as the base. The fists (3 x 2 px of skin) are held
# up before the chest, just under the chin, each boxed by its sleeve and a d
# line at the wrist and along the inner edge; the elbows tuck in below them
# (the d fold under each fist). Legs splayed over a widened stance.
FIGHT_FRONT = '\n'.join(_head(base_template.FRONT) + """\
.....ccdssssdcc.....
...csssdccccdsssc...
...csssdccccdsssc...
...cdddccccccdddc...
...ccdccccccccdcc...
....cdccccccccdc....
.....cccccccccc.....
.....cccccccccc.....
......bbbbbbbb......
.....bbbbbbbbbb.....
.....bbbb..bbbb.....
....bbbb....bbbb....
....kkkk....kkkk....""".split('\n'))

# Right (facing east): side-on guard. The lead (far) fist is out past the
# face at chin height (3 x 3 px), its forearm dropping back to the elbow;
# the rear (near) fist is held just under the chin, before the chest, its
# sleeve straight down to the elbow. Lead leg forward with the shin upright
# over the foot, rear leg slanting back; the soles stay level.
# Left is the right view mirrored (the base has no separate left side
# either); the base body is symmetric, so the mirror loses nothing.
FIGHT_RIGHT = '\n'.join(_head(base_template.SIDE, 14) + """\
........sssssss.sss.
.........cccd...sss.
........cccdsss.sss.
........cccdsssdcc..
........cccdccdcc...
........cccdccdc....
........cdccdc......
........cdccdc......
........cccccc......
........bbbbb.......
.......bbbbbbb......
......bbb...bbb.....
.....bbb....bbb.....
.....kkk....kkkkk...""".split('\n'))

# Back: head as the base back. The fists are hidden by the body from behind;
# the raised forearms show as sleeves rising inward from elbows tucked out
# at the sides (the d fold at each elbow), over the same widened stance.
FIGHT_BACK = '\n'.join(_head(base_template.BACK) + """\
.....cccccccccc.....
...ccccdccccdcccc...
...ccccdccccdcccc...
...cdddccccccdddc...
...ccdccccccccdcc...
....cdccccccccdc....
.....cccccccccc.....
.....cccccccccc.....
......bbbbbbbb......
.....bbbbbbbbbb.....
.....bbbb..bbbb.....
....bbbb....bbbb....
....kkkk....kkkk....""".split('\n'))


def mirrored(rows):
    """Flip sprite rows left for right."""
    return '\n'.join(line[::-1] for line in rows.strip('\n').split('\n'))


FIGHT_LEFT = mirrored(FIGHT_RIGHT)

VIEWS = ('front', 'left', 'right', 'back')
ROWS = [
    ('base', (base_template.FRONT, mirrored(base_template.SIDE), base_template.SIDE, base_template.BACK)),
    ('fight', (FIGHT_FRONT, FIGHT_LEFT, FIGHT_RIGHT, FIGHT_BACK)),
]


def sheet(path=os.path.join(HERE, 'base_fight.png')):
    """Lay out the base views over the fight views at 8x, labelled."""
    big, gap, label = 8, 20, 16
    cw, ch = W * big + gap, H * big + gap + label
    img = Image.new('RGB', (gap + cw * len(VIEWS), gap + ch * len(ROWS)), '#ebede9')
    dr = ImageDraw.Draw(img)
    for r, (name, views) in enumerate(ROWS):
        for c, rows in enumerate(views):
            lines = rows.strip('\n').split('\n')
            assert len(lines) == H and all(len(line) == W for line in lines), (name, VIEWS[c])
            x, y = gap + c * cw, gap + r * ch
            sp = sprite_image({'palette': PALETTE, 'pixels': rows}).resize((W * big, H * big), Image.NEAREST)
            img.paste(sp, (x, y + label), sp)
            dr.text((x, y), f'{name} {VIEWS[c]}', fill='#10141f')
    img.save(path)
    return path


if __name__ == '__main__':
    for view, rows in zip(VIEWS, ROWS[1][1]):
        print(f'# fight ({view})')
        print('palette: ' + PALETTE)
        print(rows)
        print()
    print('wrote', sheet())

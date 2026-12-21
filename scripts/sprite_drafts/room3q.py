"""Shared helpers for drawing rooms in a 3/4 view (from a little in front and above), 16 px per metre.

The floor is laid out as a plan (16 px per metre both ways, north up). Anything with height is
lifted up the picture by K px per metre of height, and shows its south-facing front below its top,
like Owzek's counting-house. Draw back to front (north first) so nearer things cover farther ones.
"""
import math
from PIL import Image, ImageDraw
PPM, K = 16, 11                       # px per metre on the floor; px per metre of height
INK = (0x10, 0x14, 0x1f)
hx = lambda s: tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
class Room:
    def __init__(s, w, d, top=48, side=24, bottom=24):
        s.w, s.d, s.mx, s.my = w, d, side, top
        s.img = Image.new('RGBA', (round(w * PPM) + 2 * side, round(d * PPM) + top + bottom), (255, 255, 255, 255))
        s.draw = ImageDraw.Draw(s.img)
    def X(s, x): return s.mx + (x + s.w / 2) * PPM          # room-centred metres -> px
    def Y(s, y, z=0): return s.my + (s.d / 2 - y) * PPM - z * K
    def P(s, pts, z=0): return [(s.X(x), s.Y(y, z)) for x, y in pts]
    def flat(s, pts, fill, outline=INK):
        s.draw.polygon(s.P(pts), fill=fill, outline=outline)
    def block(s, pts, h, top, side=None, outline=True, z0=0.0):
        """Extrude a floor polygon (metres) from height z0 up by h metres: front faces in side colour, top in top colour."""
        layer = Image.new('RGBA', s.img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
        side = side or tuple(max(0, int(c * .72)) for c in top)
        for k in range(round(h * K) + 1):
            d.polygon([(s.X(x), s.Y(y, z0) - k) for x, y in pts], fill=side + (255,))
        d.polygon(s.P(pts, z0 + h), fill=top + (255,), outline=INK + (255,) if outline else None)
        if outline: _outline(layer)
        s.img.alpha_composite(layer)
    def box(s, x, y, w, d, h, top, side=None, z0=0.0):
        s.block([(x - w / 2, y + d / 2), (x + w / 2, y + d / 2), (x + w / 2, y - d / 2), (x - w / 2, y - d / 2)], h, top, side, z0=z0)
    def cone(s, x, y, r0, r1, h, top, side=None):
        """A round spire narrowing from radius r0 at the floor to r1 at height h."""
        layer = Image.new('RGBA', s.img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
        side = side or tuple(max(0, int(c * .72)) for c in top); n = round(h * K)
        for k in range(n + 1):
            r = r0 + (r1 - r0) * k / n
            d.polygon([(s.X(a), s.Y(b) - k) for a, b in ellipse(x, y, r, r * .8)], fill=(top if k == n else side) + (255,))
        _outline(layer); s.img.alpha_composite(layer)
    def cyl(s, x, y, rx, ry, h, top, side=None, n=40):
        s.block(ellipse(x, y, rx, ry, n), h, top, side)
    def sprite(s, sp, x, y):
        """Stand a character sprite with its centre over (x, y), as the viewer expects."""
        s.img.alpha_composite(sp, (round(s.X(x)) - sp.width // 2, round(s.Y(y)) - sp.height // 2))
    def save(s, stem):
        rgb = s.img.convert('RGB'); rgb.save(stem + '_1x.png'); rgb.resize((rgb.width * 3, rgb.height * 3), Image.NEAREST).save(stem + '.png')
        return (s.mx, s.my)                   # pixel of the footprint's north-west corner, for the viewer
def ellipse(x, y, rx, ry, n=40):
    return [(x + rx * math.cos(2 * math.pi * i / n), y + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]
def _outline(layer):
    a = layer.load(); W, H = layer.size; src = layer.copy().load()
    for x in range(W):
        for y in range(H):
            if src[x, y][3] == 0 and any(0 <= x + i < W and 0 <= y + j < H and src[x + i, y + j][3] for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                a[x, y] = INK + (255,)

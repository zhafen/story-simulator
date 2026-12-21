"""All four gods side by side, front view, on Relere white: a cast lineup at 8x."""
from PIL import Image, ImageDraw
def load(path, cut):
    g = {}; exec(open(path).read().split(cut)[0], g); return g
o = load('ff_flat_apollo.py', '\nv2=[')['owzek']('C')
a = load('anhes_apollo.py', '\nv=[')
a = a['anhes'](a['hx']('#402751'), a['hx']('#1e1d39'))
d = load('dolris_apollo.py', '\nif __name__')['dolris']()
i = load('instes_apollo.py', '\nif __name__')['instes']()
SC, GAP, W, H = 8, 40, 20, 28
cast = [('Owzek', o), ('Anhes', a), ('Dolris', d), ('Instes', i)]
img = Image.new('RGB', (len(cast) * (W * SC + GAP) + GAP, H * SC + 2 * GAP), '#ebede9'); dr = ImageDraw.Draw(img)
dr.rectangle([0, H * SC + GAP - 6, img.width, img.height], fill='#c7cfcc')            # a floor line for them to stand on
for n, (name, sp) in enumerate(cast):
    x = GAP + n * (W * SC + GAP); big = sp.resize((W * SC, H * SC), Image.NEAREST); img.paste(big, (x, GAP), big)
    dr.text((x + W * SC // 2 - 3 * len(name), H * SC + GAP + 10), name, fill='#10141f')
img.save('cast_lineup.png')

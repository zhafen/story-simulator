"""Anhes in the Apollo palette: flat chibi field sprites (20 x 28 px), front-view colour variants."""
from PIL import Image, ImageDraw
exec(open('ff_flat_apollo.py').read().split('v=[')[0])   # S, layer, W, H, O, EY
hx=lambda s:tuple(int(s[i:i+2],16) for i in (1,3,5))
SKIN=hx('#884b2b'); GOLD=hx('#e8c170')
def anhes(robe,hair):
    cx,hy,r=10,9.5,6.2
    out=Image.new('RGBA',(W,H),(0,0,0,0)); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    parts=[lambda t:t.rect(7,23,8,26,SKIN), lambda t:t.rect(11,23,12,26,SKIN),          # bare legs and feet
           lambda t:t.poly([(6.5,15),(13.5,15),(14.5,22),(5.5,22)],robe),               # knee-length robe
           lambda t:t.rect(4,16,5,19,SKIN), lambda t:t.rect(14,16,15,19,SKIN)]          # arms
    def head(t):
        t.ell(cx,hy,r,r*.95,SKIN)
        t.ell(cx,hy,r+.4,r*.95+.4,hair,clip=lambda x,y:y<hy-r*.55)                     # short cropped cap
        t.poly([(3.7,hy-r*.6),(5,hy-r*.6),(4.8,hy),(3.8,hy+.5)],hair)                  # short sides
        t.poly([(16.3,hy-r*.6),(15,hy-r*.6),(15.2,hy),(16.2,hy+.5)],hair)
    parts.append(head)
    for p in parts: out.alpha_composite(layer(p))
    for x,y in ((11,4),(11,5),(12,5),(12,6)): P(x,y,GOLD)                               # single gold streak at the front
    for x in range(6,14): P(x,19,GOLD)                                                  # gold cord at the waist
    P(9,20,GOLD); P(9,21,GOLD); P(10,20,GOLD)                                           # knot and hanging end
    P(14,17,GOLD); P(15,17,GOLD)                                                        # thread loop on his left wrist
    for ex in (8,11):
        for y in (8,9,10,11): P(ex,y,EY)
    return out
v=[('A  indigo #253a5e',anhes(hx('#253a5e'),hx('#253a5e'))),
   ('B  violet-indigo robe #402751',anhes(hx('#402751'),hx('#1e1d39'))),
   ('C  deep indigo #1e1d39',anhes(hx('#1e1d39'),hx('#1e1d39')))]
SC=10; pad=30
sheet=Image.new('RGB',(len(v)*(W*SC+pad)+pad,H*SC+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v):
    x=pad+n*(W*SC+pad); big=img.resize((W*SC,H*SC),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*SC+14),sm); d.text((x+50,H*SC+40),name,fill='black')
sheet.save('anhes_apollo.png')

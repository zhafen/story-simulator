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
           lambda t:t.rect(4,16,5,20,SKIN), lambda t:t.rect(14,16,15,20,SKIN)]          # arms
    def head(t):
        t.ell(cx,hy,r,r*.95,SKIN)
        t.ell(cx,hy,r+.4,r*.95+.4,hair,clip=lambda x,y:y<hy-r*.55)                     # short cropped cap
        t.poly([(3.7,hy-r*.6),(5,hy-r*.6),(4.8,hy),(3.8,hy+.5)],hair)                  # short sides
        t.poly([(16.3,hy-r*.6),(15,hy-r*.6),(15.2,hy),(16.2,hy+.5)],hair)
    parts.append(head)
    for p in parts: out.alpha_composite(layer(p))
    for x,y in ((11,4),(11,5),(12,5),(12,6)): P(x,y,GOLD)                               # single gold streak at the front
    for x in range(6,14): P(x,19,GOLD)                                                  # gold cord at the waist
    for x,y in ((9,20),(10,20),(9,21),(10,21)): P(x,y,GOLD)                           # knot centred at the front, ends hanging straight down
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

# --- chosen: B, violet-indigo robe; turnaround ---
ROBE,HAIR=hx('#402751'),hx('#1e1d39')
def anhes_back():
    cx,hy,r=10,9.5,6.2
    out=Image.new('RGBA',(W,H),(0,0,0,0)); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    parts=[lambda t:t.rect(7,23,8,26,SKIN), lambda t:t.rect(11,23,12,26,SKIN),
           lambda t:t.poly([(6.5,15),(13.5,15),(14.5,22),(5.5,22)],ROBE),
           lambda t:t.rect(4,16,5,20,SKIN), lambda t:t.rect(14,16,15,20,SKIN),
           lambda t:(t.ell(cx,hy,r,r*.95,SKIN), t.ell(cx,hy,r+.4,r*.95+.4,HAIR,clip=lambda x,y:y<hy+r*.55))]  # hair covers the back of the head
    for p in parts: out.alpha_composite(layer(p))
    for x in range(6,14): P(x,19,GOLD)                     # cord runs round the back
    P(4,17,GOLD); P(5,17,GOLD)                             # his left wrist is on the viewer's left from behind
    return out
def anhes_side(loop=False):
    # facing right; loop=True for the left-facing view, where his left wrist is the near one
    cx,hy,r=10,9.5,6.2
    out=Image.new('RGBA',(W,H),(0,0,0,0)); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    parts=[lambda t:t.rect(8,23,9,26,SKIN), lambda t:t.rect(10,23,12,26,SKIN),
           lambda t:t.poly([(7.5,15),(12.5,15),(13.5,22),(6.5,22)],ROBE),
           lambda t:t.rect(9,16,10,20,SKIN),                                     # near arm hanging at the side
           lambda t:(t.ell(cx,hy,r,r*.95,SKIN), t.ell(cx,hy,r+.4,r*.95+.4,HAIR,clip=lambda x,y:y<hy-r*.55 or (x<cx-1 and y<hy+r*.5)))]
    for p in parts: out.alpha_composite(layer(p))
    if loop:                                                  # the streak is on his left, so only the left-facing view shows it
        for x,y in ((13,4),(14,5),(14,6)): P(x,y,GOLD)
    for x in (7,12,13): P(x,19,GOLD)                     # cord, passing behind the near arm
    P(13,20,GOLD); P(13,21,GOLD)                              # cord end hanging at the front
    if loop: P(9,18,GOLD); P(10,18,GOLD)
    for y in (8,9,10,11): P(14,y,EY)                          # one eye toward the front
    return out
v2=[('front',anhes(ROBE,HAIR)),('side (right)',anhes_side()),('back',anhes_back()),('side (left)',anhes_side(True).transpose(Image.FLIP_LEFT_RIGHT))]
sheet=Image.new('RGB',(len(v2)*(W*SC+pad)+pad,H*SC+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v2):
    x=pad+n*(W*SC+pad); big=img.resize((W*SC,H*SC),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*SC+14),sm); d.text((x+50,H*SC+40),name,fill='black')
sheet.save('anhes_turnaround.png')

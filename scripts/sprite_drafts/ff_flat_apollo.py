from PIL import Image, ImageDraw
import math
W,H=20,28
O=(0x2b,0x2d,0x3a); SK=(0xd9,0xdd,0xe8); HA=(0x8a,0x92,0xaa); CL=(0xb9,0xc0,0xd4); EY=(0x0b,0x0d,0x12)
class S:
    def __init__(s): s.i=Image.new('RGBA',(W,H),(0,0,0,0)); s.d=ImageDraw.Draw(s.i)
    def ell(s,cx,cy,rx,ry,c,clip=None):
        for x in range(W):
            for y in range(H):
                if ((x+.5-cx)/rx)**2+((y+.5-cy)/ry)**2<=1 and (clip is None or clip(x,y)): s.i.putpixel((x,y),c+(255,))
    def poly(s,p,c): s.d.polygon(p,fill=c+(255,))
    def rect(s,x0,y0,x1,y1,c): s.d.rectangle([x0,y0,x1,y1],fill=c+(255,))
    def outline(s):
        src=s.i.copy().load()
        for x in range(W):
            for y in range(H):
                if src[x,y][3]==0 and any(0<=x+a<W and 0<=y+b<H and src[x+a,y+b][3] and src[x+a,y+b][:3]!=O for a,b in((1,0),(-1,0),(0,1),(0,-1))): s.i.putpixel((x,y),O+(255,))
    def inner(s,pts):
        for p in pts: s.i.putpixel(p,O+(255,))
def spike(s,cx,cy,r,ang,l,w):
    a=math.radians(ang); ux,uy=math.sin(a),-math.cos(a); px,py=-uy,ux; bx,by=cx+ux*r*.6,cy+uy*r*.6
    s.poly([(bx+px*w,by+py*w),(bx-px*w,by-py*w),(cx+ux*(r+l),cy+uy*(r+l))],HA)
def layer(draw_fn):
    t=S(); draw_fn(t); t.outline(); return t.i
def fig(hair='spiky',outfit='tunic'):
    cx,hy=10,9.5; r=6.2
    out=Image.new('RGBA',(W,H),(0,0,0,0))
    parts=[]
    if outfit!='robe':
        parts.append(lambda t:(t.rect(7,21,8,24,CL),t.rect(6,24,8,25,HA)))
        parts.append(lambda t:(t.rect(11,21,12,24,CL),t.rect(11,24,13,25,HA)))
    if hair=='long': parts.append(lambda t:t.poly([(3.5,8),(16.5,8),(16,19),(4,19)],HA))
    if hair=='pony': parts.append(lambda t:t.poly([(14,5),(18,8),(17.5,16),(15,13)],HA))
    if outfit=='tunic': parts.append(lambda t:t.poly([(6.5,15),(13.5,15),(14,21.5),(6,21.5)],CL))
    if outfit=='robe': parts.append(lambda t:t.poly([(6.5,15),(13.5,15),(15,25),(5,25)],CL))
    if outfit=='cloak':
        parts.append(lambda t:t.poly([(6.5,15),(13.5,15),(14,21.5),(6,21.5)],CL))
        parts.append(lambda t:t.poly([(4,15),(8,15),(7.5,22),(3.5,22)],HA))
        parts.append(lambda t:t.poly([(16,15),(12,15),(12.5,22),(16.5,22)],HA))
    if outfit!='cloak':
        parts.append(lambda t:t.rect(4,16,5,19,SK)); parts.append(lambda t:t.rect(14,16,15,19,SK))
    def head(t):
        t.ell(cx,hy,r,r*.95,SK)
        styles={'spiky':[(-60,3,2),(-30,4,2),(0,5,2),(30,4,2),(60,3,2)],'swept':[(-30,3,2),(0,4,2),(30,5,2),(60,5,2),(90,3,1.6)],'long':[(-20,2,2.5),(20,2,2.5)],'pony':[(-30,2,2.5),(10,3,2.5),(45,2,2.2)]}
        for a,l,w in styles[hair]: spike(t,cx,hy,r,a,l,w)
        t.ell(cx,hy,r+.4,r*.95+.4,HA,clip=lambda x,y:y<hy-r*.72)
        for bx,l in ((-2,1),(1.5,1.2)): t.poly([(cx+bx-1.2,hy-r*.75),(cx+bx+1.2,hy-r*.75),(cx+bx+.4,hy-r*.75+l)],HA)
        if hair!='long':
            t.poly([(3.6,hy-r*.7),(5.0,hy-r*.7),(4.8,hy+.5),(4.2,hy+2.5),(3.6,hy+1)],HA)
            t.poly([(16.4,hy-r*.7),(15.0,hy-r*.7),(15.2,hy+.5),(15.8,hy+2.5),(16.4,hy+1)],HA)
        if hair=='long': t.poly([(3.6,7),(4.6,7),(4.6,14),(3.6,15)],HA); t.poly([(16.4,7),(15.4,7),(15.4,14),(16.4,15)],HA)
    parts.append(head)
    for p in parts: out.alpha_composite(layer(p))
    for ex in (8,11):
        for y in (8,9,10,11): out.putpixel((ex,y),EY+(255,))
    return out
v=[('A spiky, tunic',fig('spiky','tunic')),('B swept, tunic',fig('swept','tunic')),('C long hair, robe',fig('long','robe')),('D ponytail, cloak',fig('pony','cloak'))]
SC=12; pad=30
sheet=Image.new('RGB',(len(v)*(W*SC+pad)+pad,H*SC+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v):
    x=pad+n*(W*SC+pad); big=img.resize((W*SC,H*SC),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*SC+14),sm); d.text((x+50,H*SC+40),name,fill='black')
sheet.save('/tmp/claude-0/s/438791994833/scratchpad/ff_flat.png')

# --- Owzek draft (greyscale) ---
SLATE=(0x8a,0x93,0x9b); COAT=(0x1f,0x2a,0x5c); TUN=(0xef,0xe6,0xcf); BR=(0xc9,0x97,0x3a); LED=(0x7a,0x1f,0x2b)
def owzek(var='A'):
    cx,hy=10,9.5; r=6.2
    out=Image.new('RGBA',(W,H),(0,0,0,0)); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    hem = 21 if var=='E' else 24
    parts=[lambda t:t.rect(6,25,8,26,SLATE), lambda t:t.rect(11,25,13,26,SLATE)]
    if var=='E': parts+= [lambda t:t.rect(7,21,8,24,TUN), lambda t:t.rect(11,21,12,24,TUN)]
    if var=='D': parts.append(lambda t:t.poly([(6.5,15),(13.5,15),(16,24),(4,24)],COAT))
    else: parts.append(lambda t,h=hem:t.poly([(6.5,15),(13.5,15),(14.5,h),(5.5,h)],COAT))
    if var in('A','B','D','E'): parts.append(lambda t:t.rect(15,18,17,21,LED))
    if var=='C':
        parts+= [lambda t:t.rect(4,16,5,19,SLATE), lambda t:t.rect(14,16,15,19,SLATE), lambda t:t.rect(7,17,12,21,LED),
                 lambda t:t.rect(5,19,7,20,SLATE), lambda t:t.rect(12,19,14,20,SLATE)]
    elif var=='D':
        parts+= [lambda t:t.rect(4,13,5,17,SLATE), lambda t:t.rect(14,16,15,19,SLATE)]
    else:
        parts+= [lambda t:t.rect(4,16,5,19,SLATE), lambda t:t.rect(14,16,15,19,SLATE)]
    parts.append(lambda t:t.ell(cx,hy,r,r*.95,SLATE))
    for p in parts: out.alpha_composite(layer(p))
    if var in ('A','D','E'):
        for y in range(16,hem): P(9,y,TUN); P(10,y,TUN)
        for y in range(17,hem-1,2): P(10,y,BR)
    if var=='B':
        for y in range(17,hem,2): P(9,y,BR); P(10,y,BR)
    if var=='E':
        for x,y in ((7,16),(7,17),(8,18),(8,19),(9,20),(11,20),(11,19),(12,18),(12,17),(12,16)): P(x,y,BR)
    elif var!='C':
        for x,y in ((7,17),(8,18),(11,18),(12,17)): P(x,y,BR)
    else:
        for x,y in ((9,23),(10,23)): P(x,y,BR)   # clasps down the coat front; the ledger and its outline hide all but the lowest (row 23)
    if var=='D':
        for x,y in ((4,12),(4,11),(5,10)): P(x,y,BR)
    elif var=='C': P(13,18,BR); P(13,17,BR)
    else:
        for x,y in ((4,20),(4,21),(3,22)): P(x,y,BR)
    for ex in (8,11):
        for y in (8,9,10,11): P(ex,y,EY)
    return out
O=(0x10,0x14,0x1f); EY=(0x10,0x14,0x1f)
SLATE=(0x81,0x97,0x96); COAT=(0x25,0x3a,0x5e); TUN=(0xe7,0xd5,0xb3); BR=(0xde,0x9e,0x41); LED=(0x75,0x24,0x38)

def owzek_back():
    cx,hy=10,9.5; r=6.2
    out=Image.new('RGBA',(W,H),(0,0,0,0))
    parts=[lambda t:t.rect(6,25,8,26,SLATE), lambda t:t.rect(11,25,13,26,SLATE),
           lambda t:t.poly([(6.5,15),(13.5,15),(14.5,24),(5.5,24)],COAT),
           lambda t:t.rect(4,16,5,19,SLATE), lambda t:t.rect(14,16,15,19,SLATE),
           lambda t:t.ell(cx,hy,r,r*.95,SLATE)]
    for p in parts: out.alpha_composite(layer(p))
    for y in range(16,24): out.putpixel((10,y),O+(255,))   # back seam of the coat
    for x in (5,14): out.putpixel((x,20),LED+(255,))        # ledger corners peeking past the arms
    return out
def owzek_side(stylus=False):
    # facing right; stylus=True for the left-facing view, where the left hand and its stylus are the near ones
    cx,hy=10,9.5; r=6.2
    out=Image.new('RGBA',(W,H),(0,0,0,0))
    parts=[lambda t:t.rect(7,25,9,26,SLATE), lambda t:t.rect(10,25,12,26,SLATE),
           lambda t:t.poly([(7.5,15),(12.5,15),(13.5,24),(6.5,24)],COAT),
           lambda t:t.rect(13,17,14,21,LED),                        # ledger held out in front
           lambda t:t.rect(10,16,11,19,SLATE), lambda t:t.rect(11,19,13,20,SLATE),  # near arm reaching to the ledger
           lambda t:t.ell(cx,hy,r,r*.95,SLATE)]
    for p in parts: out.alpha_composite(layer(p))
    for y in (8,9,10,11): out.putpixel((14,y),EY+(255,))    # one eye slit toward the front
    if stylus:
        for y in (15,16): out.putpixel((13,y),BR+(255,))   # brass stylus in the near (left) hand, poking up past the ledger
    out.putpixel((12,23),BR+(255,))                          # lowest clasp, row 23 as in front; the arm and its outline hide the rest
    return out
v2=[('front',owzek('C')),('side',owzek_side()),('back',owzek_back()),('side (left)',owzek_side(True).transpose(Image.FLIP_LEFT_RIGHT))]
SC=10; pad=30
sheet=Image.new('RGB',(len(v2)*(W*SC+pad)+pad,H*SC+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v2):
    x=pad+n*(W*SC+pad); big=img.resize((W*SC,H*SC),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*SC+14),sm); d.text((x+50,H*SC+40),name,fill='black')
sheet.save('owzek_turnaround.png')
names=[('A  as chosen','A'),('B  closed coat, brass clasps','B'),('C  ledger held in front','C'),('D  flared coat, stylus raised','D'),('E  short coat, long chain','E')]
v=[(n,owzek(k)) for n,k in names]
SC=10; pad=30
sheet=Image.new('RGB',(len(v)*(W*SC+pad)+pad,H*SC+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v):
    x=pad+n*(W*SC+pad); big=img.resize((W*SC,H*SC),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*SC+14),sm); d.text((x+50,H*SC+40),name,fill='black')
sheet.save('owzek_variants_apollo.png')

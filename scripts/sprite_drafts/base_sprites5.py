from PIL import Image, ImageDraw
C={'o':(0x2b,0x2d,0x3a),'s':(0xb9,0xc0,0xd4),'h':(0x40,0x28,0x59),'t':(0x9a,0xa2,0xb8),'e':(0x0b,0x0d,0x12)}
W,H=44,52
def new(): return Image.new('RGBA',(W,H),(0,0,0,0))
def ell(img,cx,cy,rx,ry,k,clip=None):
    px=img.load()
    for x in range(W):
        for y in range(H):
            if ((x-cx)/rx)**2+((y-cy)/ry)**2<=1 and (clip is None or clip(x,y)): px[x,y]=C[k]+(255,)
def outline(img):
    px=img.load(); src=img.copy().load()
    for x in range(W):
        for y in range(H):
            if src[x,y][3]==0 and any(0<=x+a<W and 0<=y+b<H and src[x+a,y+b][3] for a,b in((1,0),(-1,0),(0,1),(0,-1))):
                px[x,y]=C['o']+(255,)
def eyes(img,cx,cy,h,gap):
    cy=int(cy)
    px=img.load()
    for ex in (cx-gap,cx+gap):
        for y in range(cy,cy+h): px[ex,y]=C['e']+(255,)
def fig(rx=11,ry=14,sep='line',arms='nub',feet=(4.2,2.8),hair='cap',tone=False,eye_h=6):
    i=new(); cx,cy=22,25
    fy=cy+ry+1.5
    ell(i,cx-5,fy,*feet,'s'); ell(i,cx+5,fy,*feet,'s')
    if arms=='nub': ell(i,cx-rx-1.5,cy+3,3.2,2.6,'s'); ell(i,cx+rx+1.5,cy+3,3.2,2.6,'s')
    if arms=='out': ell(i,cx-rx-1.5,cy+5,3.6,2.4,'s'); ell(i,cx+rx+1.5,cy+5,3.6,2.4,'s')
    ell(i,cx,cy,rx,ry,'s')
    sy=cy+3
    if tone: ell(i,cx,cy,rx,ry,'t',clip=lambda x,y:((x-cx)/(rx*1.4))**2+((y-(sy+ry*1.1))/(ry*1.1))**2<=1)
    top=cy-ry
    if hair=='cap': ell(i,cx,cy,rx+0.5,ry+0.5,'h',clip=lambda x,y:((x-cx)/(rx*1.25))**2+((y-(top-ry*0.55))/(ry*1.0))**2<=1)
    if hair=='fringe': ell(i,cx,cy,rx+0.5,ry+0.5,'h',clip=lambda x,y:((x-cx+4)/(rx*1.3))**2+((y-(top-ry*0.5))/(ry*1.0))**2<=1)
    if hair=='bob':
        ell(i,cx,cy,rx+0.5,ry+0.5,'h',clip=lambda x,y:((x-cx)/(rx*1.25))**2+((y-(top-ry*0.55))/(ry*1.0))**2<=1 or (((abs(x-cx)-rx)/3.2)**2+((y-(cy-5))/7)**2<=1))
    outline(i)
    if False:
        px=i.load()
        for x in range(W):
            if ((x-cx)/rx)**2+((sy-cy)/ry)**2<1: px[x,sy]=C['o']+(255,)
    eyes(i,cx,top+7,eye_h,4)
    return i
v=[('A',fig(sep=None)),('B',fig(sep=None,tone=True)),('C',fig(arms='out',feet=(5,3.2),tone=True,sep=None)),
   ('D',fig(rx=12.5,ry=13,sep=None,tone=True,hair='fringe')),('E',fig(rx=10,ry=14.5,hair='bob',tone=True,sep=None))]
S=6; pad=30
sheet=Image.new('RGB',(len(v)*(W*S+pad)+pad,H*S+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v):
    x=pad+n*(W*S+pad); big=img.resize((W*S,H*S),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W,H),Image.NEAREST); sheet.paste(sm,(x,H*S+16),sm); d.text((x+60,H*S+40),name,fill='black')
sheet.save('base_sprites5.png')

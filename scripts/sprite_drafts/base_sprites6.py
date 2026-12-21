from PIL import Image, ImageDraw
import math
C={'o':(0x2b,0x2d,0x3a),'s':(0xb9,0xc0,0xd4),'h':(0x40,0x28,0x59),'H':(0x5e,0x40,0x80),'t':(0x7d,0x86,0xa0),'e':(0x0b,0x0d,0x12)}
W,H=48,60
def new(): return Image.new('RGBA',(W,H),(0,0,0,0))
def ell(img,cx,cy,rx,ry,k):
    px=img.load()
    for x in range(W):
        for y in range(H):
            if ((x-cx)/rx)**2+((y-cy)/ry)**2<=1: px[x,y]=C[k]+(255,)
def poly(img,ps,k): ImageDraw.Draw(img).polygon(ps,fill=C[k]+(255,))
def outline(img):
    px=img.load(); src=img.copy().load()
    for x in range(W):
        for y in range(H):
            if src[x,y][3]==0 and any(0<=x+a<W and 0<=y+b<H and src[x+a,y+b][3] for a,b in((1,0),(-1,0),(0,1),(0,-1))):
                px[x,y]=C['o']+(255,)
def eyes(img,cx,cy,h,gap):
    px=img.load()
    for ex in (cx-gap,cx+gap):
        for y in range(cy,cy+h): px[ex,y]=C['e']+(255,)
def spike(img,cx,cy,r,ang,length,width,k='h'):
    # a spike rooted on a circle of radius r around (cx,cy), pointing outward at ang (deg, 0=up, + clockwise)
    a=math.radians(ang); ux,uy=math.sin(a),-math.cos(a); px_,py_=-uy,ux
    bx,by=cx+ux*r*0.7,cy+uy*r*0.7
    length*=0.7
    poly(img,[(bx+px_*width,by+py_*width),(bx-px_*width,by-py_*width),(cx+ux*(r+length),cy+uy*(r+length))],k)
def hair(img,cx,cy,r,style):
    if style=='up':
        for ang,l in [(-70,7),(-45,10),(-20,12),(5,13),(30,11),(55,9),(78,6)]: spike(img,cx,cy,r,ang,l,4.2)
    if style=='swept':
        for ang,l in [(-60,6),(-30,9),(0,11),(25,13),(50,13),(75,11),(100,7)]: spike(img,cx,cy,r,ang+8,l,4.2)
    if style=='wild':
        for ang,l in [(-95,6),(-70,10),(-40,8),(-15,13),(15,10),(40,14),(70,9),(95,6)]: spike(img,cx,cy,r,ang,l,3.8)
    if style=='soft':
        for ang,l in [(-60,5),(-30,7),(0,8),(30,7),(60,5)]: spike(img,cx,cy,r,ang,l,5)
    # cap over top of head
    px=img.load()
    for x in range(W):
        for y in range(H):
            if (x-cx)**2+(y-cy)**2<=(r+0.6)**2 and y<cy-r*0.35: px[x,y]=C['h']+(255,)
    # bangs: points hanging over forehead
    for bx,l in [(-7,3),(-2.5,4),(2.5,3.5),(7,2.5)]:
        poly(img,[(cx+bx-2.5,cy-r*0.45),(cx+bx+2.5,cy-r*0.45),(cx+bx+1,cy-r*0.45+l)],'h')
def fig(style='up',head_r=10,body=(7,5.5),gap=4,eye_h=6,feet=(3.6,2.6),arms='nub'):
    i=new(); cx=24; hy=25
    by=hy+head_r+body[1]-1.5
    ell(i,cx-4,by+body[1]+0.5,*feet,'s'); ell(i,cx+4,by+body[1]+0.5,*feet,'s')
    if arms=='nub': ell(i,cx-body[0]-1.5,by-0.5,3,2.2,'s'); ell(i,cx+body[0]+1.5,by-0.5,3,2.2,'s')
    if arms=='down': ell(i,cx-body[0]-0.5,by+1.5,2.2,3.2,'s'); ell(i,cx+body[0]+0.5,by+1.5,2.2,3.2,'s')
    ell(i,cx,by,*body,'t')
    ell(i,cx,hy,head_r,head_r,'s')
    hair(i,cx,hy,head_r,style)
    outline(i)
    eyes(i,cx,hy,eye_h,gap)
    return i
v=[('A swept up',fig('up')),('B swept to side',fig('swept')),('C wild',fig('wild',arms='down')),
   ('D soft spikes, bigger head',fig('soft',head_r=11,body=(6,4.5))),('E swept up, bigger body',fig('up',head_r=9.5,body=(8,6.5),arms='down'))]
S=6; pad=30
sheet=Image.new('RGB',(len(v)*(W*S+pad)+pad,H*S+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v):
    x=pad+n*(W*S+pad); big=img.resize((W*S,H*S),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W,H),Image.NEAREST); sheet.paste(sm,(x,H*S+16),sm); d.text((x+60,H*S+40),name,fill='black')
sheet.save('base_sprites6.png')

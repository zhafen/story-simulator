from PIL import Image, ImageDraw
C={'o':(0x2b,0x2d,0x3a),'s':(0xb9,0xc0,0xd4),'h':(0x40,0x28,0x59),'t':(0x9a,0xa2,0xb8),'e':(0x0b,0x0d,0x12),'f':(0x5a,0x60,0x70)}
W,H=28,32
def new(): return Image.new('RGBA',(W,H),(0,0,0,0))
def ell(img,cx,cy,rx,ry,fill):
    px=img.load(); ins=lambda x,y:((x-cx)/rx)**2+((y-cy)/ry)**2<=1
    for x in range(W):
        for y in range(H):
            if ins(x,y):
                edge=not all(ins(x+a,y+b) for a,b in((1,0),(-1,0),(0,1),(0,-1)))
                px[x,y]=C['o' if edge else fill]+(255,)
def poly(img,ps,k): ImageDraw.Draw(img).polygon(ps,fill=C[k]+(255,))
def pts(img,ps,k):
    px=img.load()
    for x,y in ps:
        if 0<=x<W and 0<=y<H: px[x,y]=C[k]+(255,)
def eyes(img,cx,cy,h=4,gap=2,brow=None):
    for ex in (cx-gap-1,cx+gap+1): pts(img,[(ex,y) for y in range(cy,cy+h)],'e')
    if brow=='T':
        for ex in (cx-gap-1,cx+gap+1): pts(img,[(ex-1,cy),(ex+1,cy)],'e')
    if brow=='angry':
        pts(img,[(cx-gap-3,cy-2),(cx-gap-2,cy-1),(cx-gap-1,cy-1),(cx+gap+1,cy-1),(cx+gap+2,cy-1),(cx+gap+3,cy-2)],'e')
import random
def spikes(img,base_y,x0,x1,n,height,k='h',lean=0):
    r=random.Random(n*31+height); step=(x1-x0)/n
    for i in range(n):
        a=x0+i*step-1; b=a+step+2; hh=height*r.uniform(0.55,1.0)
        poly(img,[(a,base_y),(b,base_y),((a+b)/2+lean*r.uniform(0.5,1.5),base_y-hh)],k)
def outline(img):
    px=img.load(); src=img.copy().load(); O=C['o']+(255,)
    for x in range(W):
        for y in range(H):
            if src[x,y][3]==0 and any(0<=x+a<W and 0<=y+b<H and src[x+a,y+b][3] and src[x+a,y+b][:3]!=C['o'] for a,b in((1,0),(-1,0),(0,1),(0,-1))):
                px[x,y]=O
def band(img,cy,x0,x1):  # line separating head from body
    pts(img,[(x,cy) for x in range(x0,x1)],'o')
def stub(img,x,y,w=3,h=3,k='s'):
    for xx in range(x,x+w):
        for yy in range(y,y+h): pts(img,[(xx,yy)],k)
    pts(img,[(x,y),(x+w-1,y),(x,y+h-1),(x+w-1,y+h-1)],'o')
v=[]
def fig(name, hair_h=3, hair_n=9, sep='line', arms='stub', feet=(2.6,1.8), rx=7.4, ry=9.4, body_rx=None, brow='T', tone='s'):
    i=new(); cy=19.5
    fy=min(30, int(cy+ry)+1)
    ell(i,11,fy,feet[0],feet[1],'s'); ell(i,17,fy,feet[0],feet[1],'s')
    if arms=='stub': stub(i,int(14-rx)-1,20,2,4); stub(i,int(14+rx)+0,20,2,4)
    if arms=='down':
        poly(i,[(14-rx+1,19),(14-rx-3,24),(14-rx-1,25),(14-rx+2,21)],'s'); poly(i,[(14+rx-1,19),(14+rx+3,24),(14+rx+1,25),(14+rx-2,21)],'s')
    ell(i,14,cy,rx,ry,'s')
    if body_rx: ell(i,14,cy+4.5,body_rx,ry-4.2,'t')
    if sep=='line': band(i,22,int(14-rx)+1,int(14+rx))
    if sep=='color':
        px=i.load()
        for x in range(W):
            for y in range(22,H):
                if px[x,y][:3]==C['s'] and ((x-14)/rx)**2+((y-cy)/ry)**2<1: px[x,y]=C['t']+(255,)
    top=int(cy-ry)+2
    px=i.load(); hairline=top+(2 if hair_h<5 else 3)
    for x in range(W):
        for y in range(H):
            inside=((x-14)/(rx+0.6))**2+((y-cy)/(ry+0.6))**2<=1
            if inside and y<=hairline - (1 if hair_h>=5 and x>15 else 0): px[x,y]=C['h']+(255,)
    eyes(i,14,top+3,4,2,brow=brow); outline(i); v.append((name,i))
fig('A  as sketched')
fig('B  body by colour', sep='color')
fig('C  arms out, bigger feet', arms='down', feet=(3.2,2.2))
fig('D  wider body', rx=8.2, ry=9.0, sep='color')
fig('E  messy hair, slim', hair_h=5, hair_n=11, rx=6.8, ry=9.6, sep='line')
S=10; pad=30
sheet=Image.new('RGB',(len(v)*(W*S+pad)+pad,H*S+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v):
    x=pad+n*(W*S+pad); big=img.resize((W*S,H*S),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*S+14),sm); d.text((x+40,H*S+40),name,fill='black')
sheet.save('base_sprites4.png')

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
# 1: big spiky hair, head-body blob with band, stub arms, oval feet
i=new(); ell(i,9.5,28,3.8,2.8,'s'); ell(i,18.5,28,3.8,2.8,'s')
stub(i,3,19); stub(i,22,19)
ell(i,14,19,9.2,8.2,'s'); band(i,22,7,21)
spikes(i,13,5,23,6,8,lean=1); poly(i,[(5,13),(23,13),(22,15),(6,15)],'h')
eyes(i,14,15,4,2); outline(i); v.append(('1',i))
# 2: small, messy short hair, T eyes, arm raised
i=new(); ell(i,11,27,2.4,1.8,'s'); ell(i,17,27,2.4,1.8,'s')
poly(i,[(21,18),(26,15),(26,18),(22,21)],'s'); stub(i,4,20)
ell(i,14,20,7.6,7.2,'s')
spikes(i,15,7,21,7,3); poly(i,[(7,15),(21,15),(20,16),(8,16)],'h')
eyes(i,14,17,4,1,brow='T'); outline(i); v.append(('2',i))
# 3: swept spiky hair with fringe, band body, dark round feet
i=new(); ell(i,9.5,28,3.8,2.8,'f'); ell(i,18.5,28,3.8,2.8,'f')
stub(i,3,20,3,2); stub(i,22,20,3,2)
ell(i,14,19,9.2,8.2,'s'); band(i,24,7,21)
spikes(i,12,4,24,5,8,lean=3); poly(i,[(4,12),(26,10),(24,15),(5,16)],'h')
pts(i,[(6,16),(7,17),(9,16),(10,17)],'h')
eyes(i,14,16,4,2); outline(i); v.append(('3',i))
# 4: short spiky crew cut, T eyes, oblong body, small arms, small feet
i=new(); ell(i,11,29,2.6,1.8,'s'); ell(i,17,29,2.6,1.8,'s')
stub(i,5,20,2,4); stub(i,21,20,2,4)
ell(i,14,19.5,7.4,9.4,'s'); band(i,22,8,20)
spikes(i,12,7,21,7,4); poly(i,[(7,12),(21,12),(21,14),(7,14)],'h')
eyes(i,14,14,4,2,brow='T'); outline(i); v.append(('4',i))
# 5: flowing hair, angry brow, separate round body, arms, splayed feet
i=new(); poly(i,[(7,29),(11,26),(12,29)],'s'); poly(i,[(21,29),(17,26),(16,29)],'s')
pts(i,[(7,29),(8,29),(9,29),(10,29),(11,29),(12,29),(16,29),(17,29),(18,29),(19,29),(20,29),(21,29)],'o')
ell(i,14,22.5,6.4,4.8,'t')
poly(i,[(8,21),(3,24),(4,25),(8,23)],'s'); poly(i,[(20,21),(25,24),(24,25),(20,23)],'s')
ell(i,14,12,7.4,6.8,'s')
poly(i,[(6,9),(22,9),(26,3),(19,6),(14,2),(10,6),(3,4)],'h'); poly(i,[(6,9),(7,16),(9,9)],'h'); poly(i,[(22,9),(21,16),(19,9)],'h')
eyes(i,14,11,4,2,brow='angry'); outline(i); v.append(('5',i))
S=10; pad=30
sheet=Image.new('RGB',(len(v)*(W*S+pad)+pad,H*S+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v):
    x=pad+n*(W*S+pad); big=img.resize((W*S,H*S),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*S+14),sm); d.text((x+70,H*S+40),name,fill='black')
sheet.save('base_sprites3.png')

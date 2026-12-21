from PIL import Image, ImageDraw
C={'o':(0x2b,0x2d,0x3a),'s':(0xb9,0xc0,0xd4),'h':(0x40,0x28,0x59),'t':(0x7d,0x86,0xa0),'e':(0x0b,0x0d,0x12),'l':(0xe8,0xeb,0xf5)}
W,H=24,32
def new(): return Image.new('RGBA',(W,H),(0,0,0,0))
def ell(img,cx,cy,rx,ry,fill,outline=True):
    px=img.load(); ins=lambda x,y:((x-cx)/rx)**2+((y-cy)/ry)**2<=1
    for x in range(W):
        for y in range(H):
            if ins(x,y):
                edge=not all(ins(x+a,y+b) for a,b in((1,0),(-1,0),(0,1),(0,-1)))
                px[x,y]=C['o' if edge and outline else fill]+(255,)
def pts(img,ps,k):
    px=img.load()
    for x,y in ps:
        if 0<=x<W and 0<=y<H: px[x,y]=C[k]+(255,)
def line(img,a,b,k,w=1):
    d=ImageDraw.Draw(img); d.line([a,b],fill=C[k]+(255,),width=w)
def rect(img,x0,y0,x1,y1,k):
    for x in range(x0,x1+1): pts(img,[(x,y) for y in range(y0,y1+1)],k)
def eyes(img,cx,cy,h=3,gap=2):
    for ex in (cx-gap-1,cx+gap+1): pts(img,[(ex,y) for y in range(cy,cy+h)],'e')
def hl(img,x,y): pts(img,[(x,y),(x+1,y),(x,y+1)],'l')

v=[]
# 1 no body: head with stub arms and stub feet, tuft hair
i=new(); ell(i,11.5,15,8.4,8.4,'s')
rect(i,1,15,3,17,'o'); rect(i,2,16,2,16,'s'); rect(i,20,15,22,17,'o'); rect(i,21,16,21,16,'s')
for x0 in (6,14): rect(i,x0,23,x0+3,25,'o'); rect(i,x0+1,24,x0+2,24,'s')
pts(i,[(11,6),(12,6),(11,5),(10,4),(12,4),(13,5),(11,7),(12,7)],"h"); eyes(i,11,11,4); hl(i,7,10)
v.append(('1',i))
# 2 squished oval torso, stick limbs, bowl cut
i=new(); ell(i,11.5,19.5,6.4,3.4,'t')
line(i,(5,19),(2,23),'o'); line(i,(18,19),(21,23),'o')
line(i,(9,22),(8,28),'o'); line(i,(14,22),(15,28),'o'); pts(i,[(7,28),(16,28)],'o')
ell(i,11.5,10,7.4,7.4,'s')
for y in range(3,7):
    for x in range(4,20):
        if ((x-11.5)/7.4)**2+((y-10)/7.4)**2<=1: pts(i,[(x,y)],'h')
pts(i,[(5,7),(18,7)],'h'); eyes(i,11,8,4); 
v.append(('2',i))
# 3 snowman: small round body, stub limbs, spiky hair
i=new(); ell(i,11.5,21,5.4,4.4,'t')
rect(i,4,20,6,21,'o'); rect(i,17,20,19,21,'o')
for x0 in (8,13): rect(i,x0,25,x0+2,27,'o'); rect(i,x0+1,26,x0+1,26,'t')
ell(i,11.5,11,7.4,7.4,'s')
pts(i,[(7,4),(8,3),(9,4),(10,3),(11,2),(12,3),(13,4),(14,3),(15,4),(16,5)],'h'); pts(i,[(x,4) for x in range(8,16)]+[(x,5) for x in range(7,17)],'h')
eyes(i,11,9,4); hl(i,7,8)
v.append(('3',i))
# 4 trapezoid tunic body, line limbs, side-part hair
i=new()
for k,y in enumerate(range(17,25)): rect(i,8-k//3,y,15+k//3,y,'t')
pts(i,[(x,24) for x in range(6,18)],'o')
line(i,(7,18),(3,23),'o'); line(i,(16,18),(20,23),'o')
line(i,(9,25),(9,29),'o'); line(i,(14,25),(14,29),'o'); pts(i,[(8,29),(15,29)],'o')
ell(i,11.5,10,7.4,7.4,'s')
for y in range(3,8):
    for x in range(4,20):
        if ((x-11.5)/7.4)**2+((y-10)/7.4)**2<=1 and (y<5 or x<11-(y-5)*2): pts(i,[(x,y)],'h')
eyes(i,12,9,4)
v.append(('4',i))
# 5 big head, tiny body, thin legs with feet, ponytail
i=new(); rect(i,9,20,14,22,'t'); pts(i,[(9,22),(14,22)],'o')
line(i,(8,20),(5,23),'o'); line(i,(15,20),(18,23),'o')
line(i,(10,23),(10,28),'o'); line(i,(13,23),(13,28),'o'); pts(i,[(9,28),(14,28)],'o')
pts(i,[(19,5),(20,5),(20,6),(21,6),(21,7),(21,8),(22,9),(22,10),(21,11)],"h")
ell(i,11.5,10.5,8.4,8.4,'s')
for y in range(2,6):
    for x in range(3,21):
        if ((x-11.5)/8.4)**2+((y-10.5)/8.4)**2<=1: pts(i,[(x,y)],'h')
eyes(i,11,9,5); hl(i,6,8)
v.append(('5',i))
S=10; pad=30
sheet=Image.new('RGB',(len(v)*(W*S+pad)+pad,H*S+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v):
    x=pad+n*(W*S+pad); big=img.resize((W*S,H*S),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*S+14),sm); d.text((x+60,H*S+40),name,fill='black')
sheet.save('base_sprites2.png')

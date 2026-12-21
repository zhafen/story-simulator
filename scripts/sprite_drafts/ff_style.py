from PIL import Image, ImageDraw
import math
W,H=28,38
def hx(s): return tuple(int(s[i:i+2],16) for i in (1,3,5))
class Spr:
    def __init__(s): s.img=Image.new('RGBA',(W,H),(0,0,0,0)); s.mat={}
    def put(s,x,y,c,m):
        if 0<=x<W and 0<=y<H: s.img.putpixel((x,y),c+(255,)); s.mat[(x,y)]=m
    def shade_ell(s,cx,cy,rx,ry,ramp,m,clip=None):
        for x in range(W):
            for y in range(H):
                dx,dy=(x+0.5-cx)/rx,(y+0.5-cy)/ry
                if dx*dx+dy*dy<=1 and (clip is None or clip(x,y)):
                    l=-(dx*0.55+dy*0.75)          # light from upper left
                    t=0 if l>0.55 else 1 if l>-0.05 else 2 if l>-0.6 else 3
                    s.put(x,y,hx(ramp[min(t,len(ramp)-1)]),m)
    def poly(s,pts,ramp,m,lightdir=(-0.55,-0.75)):
        tmp=Image.new('L',(W,H),0); ImageDraw.Draw(tmp).polygon(pts,fill=255)
        cx=sum(p[0] for p in pts)/len(pts); cy=sum(p[1] for p in pts)/len(pts)
        for x in range(W):
            for y in range(H):
                if tmp.getpixel((x,y)):
                    l=-((x-cx)*lightdir[0]*-1+(y-cy)*lightdir[1]*-1)/4
                    t=1 if l>-0.2 else 2
                    if (x-cx)*0.5+(y-cy) < -2: t=0
                    s.put(x,y,hx(ramp[t]),m)
    def outline(s,ramps):
        src=dict(s.mat)
        for x in range(W):
            for y in range(H):
                if (x,y) in src: continue
                ns=[src[(x+a,y+b)] for a,b in((1,0),(-1,0),(0,1),(0,-1)) if (x+a,y+b) in src]
                if ns: s.img.putpixel((x,y),hx(ramps[ns[0]][-1])+(255,))
def spike(s,cx,cy,r,ang,length,width,ramp,m):
    a=math.radians(ang); ux,uy=math.sin(a),-math.cos(a); px,py=-uy,ux
    bx,by=cx+ux*r*0.65,cy+uy*r*0.65
    s.poly([(bx+px*width,by+py*width),(bx-px*width,by-py*width),(cx+ux*(r+length),cy+uy*(r+length))],ramp,m)
def figure(hair, hairstyle, skin, cloth, boots, extra=None, head_r=7.2, body=(5.2,4.4)):
    R={'hair':hair,'skin':skin,'cloth':cloth,'boots':boots}
    if extra: R['extra']=extra[0]
    s=Spr(); cx,hy=14,16.5; by=hy+head_r+body[1]-1.2
    for fx in (-3,3): s.shade_ell(cx+fx,by+body[1]+0.6,2.6,1.9,boots,'boots')
    for ax in (-1,1): s.shade_ell(cx+ax*(body[0]+0.9),by,1.9,1.6,skin,'skin')
    s.shade_ell(cx,by,*body,cloth,'cloth')
    if extra: extra[1](s,cx,by,hy,head_r)
    s.shade_ell(cx,hy,head_r,head_r*0.95,skin,'skin')
    for ang,l,w in hairstyle: spike(s,cx,hy,head_r,ang,l,w,hair,'hair')
    s.shade_ell(cx,hy,head_r+0.5,head_r*0.95+0.5,hair,'hair',clip=lambda x,y:y<hy-head_r*0.25)
    for bx,l in ((-4,3),(-1,4),(2,3),(5,2)):
        s.poly([(cx+bx-1.8,hy-head_r*0.3),(cx+bx+1.8,hy-head_r*0.3),(cx+bx+0.8,hy-head_r*0.3+l)],hair,'hair')
    s.outline(R)
    for ex in (cx-3,cx+2):
        for y in range(int(hy)+1,int(hy)+4): s.img.putpixel((ex,y),(16,16,24,255))
    return s.img
UP=[(-65,4,2.6),(-35,6,2.6),(-8,7,2.6),(18,7,2.6),(45,6,2.6),(72,4,2.4)]
SWEEP=[(-40,4,2.6),(-10,6,2.6),(20,8,2.6),(50,9,2.6),(80,8,2.4),(105,5,2.2)]
SOFT=[(-50,3,3),(-20,4,3),(10,4,3),(40,3,3)]
WILD=[(-100,4,2.2),(-70,6,2.4),(-40,5,2.4),(-12,8,2.4),(15,6,2.4),(42,8,2.4),(72,6,2.4),(100,4,2.2)]
def scarf(s,cx,by,hy,r):
    s.shade_ell(cx,by-3.6,5.6,1.6,['#ff8f7a','#e2451b','#a52a12','#4a1206'],'extra')
    s.poly([(cx+3,by-3),(cx+6,by+3),(cx+4,by+3)],['#ff8f7a','#e2451b','#a52a12','#4a1206'],'extra')
def cape(s,cx,by,hy,r):
    s.shade_ell(cx,by+0.5,6.6,5.2,['#7fd18a','#3f9a52','#25643a','#0e2a17'],'extra')
SKIN=['#fbe3cf','#f0c4a4','#cf9474','#5a3424']
GREY=['#e8ebf5','#b9c0d4','#8a92aa','#2b2d3a']
v=[('1  purple hair, teal tunic',figure(['#9a7fc0','#6a4a96','#402859','#1c0f2b'],UP,SKIN,['#8fd0e8','#3f8fb0','#275f77','#0f2633'],['#9a8060','#6a5030','#3e2c18','#1a1108'])),
   ('2  silver hair, red scarf',figure(['#ffffff','#c9cfe0','#8a92aa','#2b2d3a'],SWEEP,SKIN,['#a9b4ff','#5a6cd6','#34409a','#141a40'],['#6a5030','#4a3420','#2c1e10','#120a04'],extra=(['#ff8f7a','#e2451b','#a52a12','#4a1206'],scarf))),
   ('3  dark hair, green cape',figure(['#6a6f86','#3a3f55','#22263a','#0a0c14'],WILD,SKIN,['#f0e6c8','#d0c090','#a08a5a','#3e321a'],['#7a5a3a','#5a3e26','#3a2616','#180e06'],extra=(['#7fd18a','#3f9a52','#25643a','#0e2a17'],cape))),
   ('4  auburn hair, blue coat',figure(['#ffb070','#d0702a','#8a3e12','#3a1606'],SOFT,SKIN,['#7aa8ff','#3a64d0','#22408a','#0c1838'],['#5a5a6a','#3a3a48','#22222c','#0a0a10'],head_r=7.8,body=(4.8,4.0))),
   ('5  slate skin, ink-blue coat',figure(['#7a60a8','#4a3478','#2c1c4c','#120a20'],UP,GREY,['#6a8ad8','#2c4aa0','#1a2c66','#0a1230'],['#c9a24a','#9a7428','#6a4c14','#2a1c06']))]
S=10; pad=30
sheet=Image.new('RGB',(len(v)*(W*S+pad)+pad,H*S+80),'white'); d=ImageDraw.Draw(sheet)
for n,(name,img) in enumerate(v):
    x=pad+n*(W*S+pad); big=img.resize((W*S,H*S),Image.NEAREST); sheet.paste(big,(x,10),big)
    sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*S+14),sm); d.text((x+62,H*S+40),name,fill='black')
sheet.save('ff_style.png')

"""Instes's hexagonal room at person scale (16 px per metre), seen from above, Apollo palette."""
import math
from PIL import Image, ImageDraw
exec(open('instes_apollo.py').read().split("\nif __name__")[0])   # instes(), hx, W, H, O
INK=O; PPM=16; M=24; Rc=2*math.sqrt(3); FW,FH=2*Rc,6.0                    # circumradius 3.46 m, 6 m flat to flat
img=Image.new('RGB',(round(FW*PPM)+2*M,round(FH*PPM)+2*M),hx('#ffffff')); d=ImageDraw.Draw(img)
X=lambda x:M+(x+FW/2)*PPM; Y=lambda y:M+(FH/2-y)*PPM
hexp=lambda R:[(X(R*math.cos(math.radians(a))),Y(R*math.sin(math.radians(a)))) for a in range(0,360,60)]
T=0.3/math.cos(math.radians(30))
d.polygon(hexp(Rc),fill=hx('#ad7757'),outline=INK)
d.polygon(hexp(Rc-T/2),outline=hx('#d7b594'))                                   # paler cap line
FLOOR=hx('#ebede9')
d.polygon(hexp(Rc-T),fill=FLOOR,outline=INK)
d.rectangle([X(-.5),Y(-2.6),X(.5),Y(-3.0)],fill=FLOOR)                 # entrance, middle of the south side
for x in (X(-.5),X(.5)): d.line([x,Y(-2.65),x,Y(-3)],fill=INK)
mx,my=3*math.cos(math.radians(30)),3*math.sin(math.radians(30)); ux,uy=-.5,math.sqrt(3)/2; nx,ny=uy,-ux   # north-east side: midpoint, along, outward
gap=[(mx+ux*.75+nx*.08,my+uy*.75+ny*.08),(mx-ux*.75+nx*.08,my-uy*.75+ny*.08),(mx-ux*.75-nx*.45,my-uy*.75-ny*.45),(mx+ux*.75-nx*.45,my+uy*.75-ny*.45)]
d.polygon([(X(a),Y(b)) for a,b in gap],fill=FLOOR)                      # the gap she has eaten away
for s in (1,-1):
    a,b=mx+s*ux*.85,my+s*uy*.85; d.ellipse([X(a)-2,Y(b)-2,X(a)+2,Y(b)+2],fill=hx('#7a4841'),outline=INK)   # broken wall ends
import random; rnd=random.Random(7)                                              # sawdust drifting from the gnawed gap and the Mound
for cx_,cy_,n in ((mx-.5,my-.3,14),(0,0,10)):
    for _ in range(n):
        a,b=cx_+rnd.uniform(-.9,.9),cy_+rnd.uniform(-.9,.9); img.putpixel((round(X(a)),round(Y(b))),hx('#d7b594'))
box=lambda x,y,w,h,**k:d.rectangle([X(x-w/2),Y(y+h/2),X(x+w/2)-1,Y(y-h/2)-1],**k)
box(-2.2,0,.8,1.6,fill=hx('#7a4841'),outline=INK)                               # salvage stack: three beams, end-grain north
for k in range(3):
    x0=X(-2.6)+k*4+1; d.line([x0+3,Y(.8),x0+3,Y(-.8)-1],fill=INK); d.rectangle([x0,Y(.8),x0+2,Y(.8)+2],fill=hx('#c09473'))
box(1.7,1.2,1.2,.5,fill=hx('#577277'),outline=INK); box(1.7,1.2,.9,.25,fill=hx('#a8ca58'))   # mixing trough
box(-.5,2.35,1.5,.6,outline=INK); box(-.5,2.35,1.3,.2,fill=hx('#d0da91'),outline=INK)        # scaffold: plank and poles
for x in (-1.15,.15):
    for y in (2.55,2.15): d.rectangle([X(x)-1,Y(y)-1,X(x)+1,Y(y)+1],fill=hx('#be772b'),outline=INK)
d.ellipse([X(1.2-.95),Y(-1.6+.45),X(1.2+.95),Y(-1.6-.45)],fill=hx('#25562e'),outline=INK)   # sleeping hollow
d.ellipse([X(1.85)-4,Y(-1.6)-3,X(1.85)+4,Y(-1.6)+3],fill=hx('#75a743'),outline=INK)
d.ellipse([X(-.7),Y(.7),X(.7),Y(-.7)],fill=hx('#884b2b'),outline=INK)                       # the Mound, with tunnel holes
for a,b in ((-.25,.25),(.2,.1),(-.05,-.3),(.3,-.25)): d.rectangle([X(a)-1,Y(b)-1,X(a),Y(b)],fill=hx('#4d2b32'))
s=instes(); img.paste(s,(round(X(-.3))-10,round(Y(-1.4))-14),s)
img.save('instes_room_1x.png'); img.resize((img.width*3,img.height*3),Image.NEAREST).save('instes_room.png')

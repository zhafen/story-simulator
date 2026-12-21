"""Anhes's round room at person scale (16 px per metre), seen from above, Apollo palette."""
import math
from PIL import Image, ImageDraw
exec(open('anhes_apollo.py').read().split('\nv=[')[0])     # anhes(), hx, W, H, O
INK=O; FLOOR=hx('#ebede9'); EDGE=hx('#c7cfcc'); GOLDL=hx('#e8c170'); GOLDD=hx('#de9e41')
ROBE,HAIR=hx('#402751'),hx('#1e1d39'); WOOD=hx('#7a4841'); WEAVE=hx('#be772b'); MAT=hx('#7a367b')
PPM=16; R=4*PPM; M=24; SZ=2*R+2*M; C=SZ//2
img=Image.new('RGB',(SZ,SZ),hx('#ffffff')); d=ImageDraw.Draw(img)
pt=lambda r,a:(C+r*math.cos(a),C-r*math.sin(a))          # a in radians, 0 = east, pi/2 = north
d.ellipse([C-R,C-R,C+R,C+R],fill=FLOOR,outline=EDGE)
# gold spiral inlaid in the floor, from the Gap (south) to the centre
south=-math.pi/2; turns=2.0; pts=[]
for i in range(400):
    f=i/399; pts.append(pt(R-4-(R-4-9)*f, south-2*math.pi*turns*f))
d.line(pts,fill=GOLDL,width=1)
# Thread Ring: 24 posts, a 1.2 m gap centred on the south
gap=1.2*PPM/R; posts=[south+gap/2+k*(2*math.pi-gap)/23 for k in range(24)]
arc=[pt(R-1,south+gap/2+(2*math.pi-gap)*f/300) for f in range(301)]
d.line(arc,fill=GOLDD,width=1)
for a in posts:
    x,y=pt(R-1,a); d.rectangle([x-1,y-1,x+1,y+1],fill=GOLDL,outline=INK)
# Loom against the north edge: 2 x 0.5 m frame with warp threads
lx0,ly0=C-16,C-R+4; d.rectangle([lx0,ly0,lx0+32,ly0+8],fill=WOOD,outline=INK)
d.rectangle([lx0+3,ly0+2,lx0+29,ly0+6],fill=FLOOR)
for x in range(lx0+5,lx0+29,3): d.line([x,ly0+2,x,ly0+6],fill=GOLDD)
# Thread Basket east of the loom
bx,by=lx0+32+8,ly0+9; d.ellipse([bx-5,by-5,bx+5,by+5],fill=WEAVE,outline=INK); d.ellipse([bx-2,by-2,bx+2,by+2],fill=GOLDL)
# Gathering Bench: a curved band along the west edge, 3 m long, 0.5 m deep
span=3*PPM/(R-8); band=[pt(R-4,math.pi-span/2+span*f/60) for f in range(61)]+[pt(R-12,math.pi+span/2-span*f/60) for f in range(61)]
d.polygon(band,fill=WOOD,outline=INK)
# Sleeping Mat at the east edge, 1 x 2 m
d.rectangle([C+R-22,C-16,C+R-6,C+16],fill=MAT,outline=INK); d.rectangle([C+R-20,C-14,C+R-8,C-8],fill=hx('#a23e8c'),outline=INK)
# Knot Stone at the centre, 1 m across, where the spiral ends
d.ellipse([C-8,C-8,C+8,C+8],fill=ROBE,outline=INK)
# Anhes, standing just south of the stone
a=anhes(ROBE,HAIR); img.paste(a,(C-10,C+6),a)
img.save('anhes_room_1x.png'); img.resize((SZ*3,SZ*3),Image.NEAREST).save('anhes_room.png')

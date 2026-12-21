"""Dolris's room at person scale (16 px per metre), seen from above, Apollo palette."""
from PIL import Image, ImageDraw
exec(open('dolris_apollo.py').read().split("\nif __name__")[0])   # dolris(), hx, W, H, O
INK=O; PPM=16; M=24; RW,RD=6,5
img=Image.new('RGB',(RW*PPM+2*M,RD*PPM+2*M),hx('#ffffff')); d=ImageDraw.Draw(img)
X=lambda x:round(M+(x+RW/2)*PPM); Y=lambda y:round(M+(RD/2-y)*PPM)      # room-centred metres, north up
box=lambda x,y,w,h,**k:d.rectangle([X(x-w/2),Y(y+h/2),X(x+w/2)-1,Y(y-h/2)-1],**k)
WALL=hx('#577277'); T=0.2
d.rectangle([X(-3),Y(2.5),X(3)-1,Y(-2.5)-1],fill=WALL,outline=INK)
FLOOR=hx('#ebede9'); GRID=hx('#c7cfcc')
d.rectangle([X(-3+T),Y(2.5-T),X(3-T)-1,Y(-2.5+T)-1],fill=FLOOR,outline=INK)
for gx in range(-2,3): d.line([X(gx),Y(2.5-T)+1,X(gx),Y(-2.5+T)-2],fill=GRID)         # 1 m floor tiles
for gy in range(-2,3): d.line([X(-3+T)+1,Y(gy),X(3-T)-2,Y(gy)],fill=GRID)
d.rectangle([X(-.6),Y(-2.5+T)-1,X(.6)-1,Y(-2.5)-1],fill=FLOOR)                          # entrance gap, south
for x in (X(-.6)-1,X(.6)): d.line([x,Y(-2.5+T)-1,x,Y(-2.5)],fill=INK)
box(0,2.1,5.6,.4,fill=hx('#202e37'),outline=INK)                                # specimen shelves
for k in range(8): d.rectangle([X(-2.5+k*.7)+2,Y(2.1)-1,X(-2.5+k*.7)+3,Y(2.1)],fill=hx('#c7cfcc'))
box(2.5,1.3,.6,1.2,fill=hx('#577277'),outline=INK)                              # writing desk
box(1.95,1.3,.4,.4,fill=hx('#752438'),outline=INK)                              # stool
box(-2.35,0,.9,2,fill=hx('#a4dddb'),outline=INK)                                # cot
box(-2.35,.75,.7,.35,fill=hx('#ebede9'),outline=INK)                            # pillow end
box(-2.4,-2.05,.8,.5,fill=hx('#73bed3'),outline=INK)                            # tag chest
box(0,-1.8,1.5,1,fill=hx('#a4dddb'),outline=INK)                                # rug
box(0,0,1.6,.9,fill=hx('#4f8fba'),outline=INK)                                  # weighing table
d.line([X(-.4),Y(0),X(.4),Y(0)],fill=hx('#394a50'),width=2)                     # great balance: beam and pans
for x in (-.4,.4): d.ellipse([X(x)-3,Y(0)-3,X(x)+3,Y(0)+3],fill=hx('#a4dddb'),outline=INK)
s=dolris(); img.paste(s,(X(1.0)-10,Y(-1.0)-14),s)                               # Dolris, south-east of the table
img.save('dolris_room_1x.png'); img.resize((img.width*3,img.height*3),Image.NEAREST).save('dolris_room.png')

"""Owzek's counting-house at person scale (16 px per metre), in a 3/4 JRPG view, Apollo palette."""
from PIL import Image, ImageDraw
exec(open('ff_flat_apollo.py').read().split('v2=[')[0])   # Owzek sprites and palette
hx=lambda s:tuple(int(s[i:i+2],16) for i in (1,3,5))
INK=O; WHITE=hx('#ebede9'); PLANK=hx('#c7cfcc'); SHADE=hx('#a8b5b2'); CREAM=TUN; BRASS=BR; RED=LED; BLUE=COAT; GREY=SLATE
PPM=16; HW,HD=18*PPM,6*PPM          # hall 18 x 6 m floor
WALL=40                              # north wall face height in px (3/4 view)
T=4                                  # wall thickness seen from above
M=24                                 # margin
img=Image.new('RGB',(HW+2*M,HD+WALL+2*M+T),hx('#ffffff')); d=ImageDraw.Draw(img)
fx,fy=M,M+WALL                       # floor origin (top-left)
# floor planks
d.rectangle([fx,fy,fx+HW-1,fy+HD-1],fill=WHITE)
for y in range(fy+8,fy+HD,8): d.line([fx,y,fx+HW-1,y],fill=PLANK)
for row,y in enumerate(range(fy,fy+HD,8)):
    for x in range(fx+(row%3)*16,fx+HW,48): d.line([x,y,x,y+7],fill=PLANK)
# north wall face with white planks, and its top edge
d.rectangle([fx,fy-WALL,fx+HW-1,fy-1],fill=PLANK)
for y in range(fy-WALL+6,fy,6): d.line([fx,y,fx+HW-1,y],fill=SHADE)
d.rectangle([fx,fy-WALL-T,fx+HW-1,fy-WALL-1],fill=WHITE)
# north opening (x 8.25-9.75 m)
ox0,ox1=fx+int(8.25*PPM),fx+int(9.75*PPM)
d.rectangle([ox0,fy-WALL-T,ox1,fy-1],fill=WHITE)
# side and south walls, seen from above
d.rectangle([fx-T,fy-WALL-T,fx-1,fy+HD+T-1],fill=WHITE); d.rectangle([fx+HW,fy-WALL-T,fx+HW+T-1,fy+HD+T-1],fill=WHITE)
d.rectangle([fx-T,fy+HD,fx+HW+T-1,fy+HD+T-1],fill=WHITE)
# openings: west door and east opening (y 2.25-3.75 m), south opening
for x0 in (fx-T,fx+HW): d.rectangle([x0,fy+int(2.25*PPM),x0+T-1,fy+int(3.75*PPM)],fill=PLANK)
d.rectangle([ox0,fy+HD,ox1,fy+HD+T-1],fill=PLANK)
# outlines of the wall mass
for r in ([fx-T,fy-WALL-T,fx+HW+T-1,fy+HD+T-1],): d.rectangle(r,outline=INK)
d.rectangle([fx,fy,fx+HW-1,fy+HD-1],outline=INK)
d.line([fx,fy-WALL-1,fx+HW-1,fy-WALL-1],fill=INK)
for x in (ox0,ox1): d.line([x,fy-WALL-T,x,fy-1],fill=INK)
d.rectangle([ox0+1,fy-WALL,ox1-1,fy-1],fill=hx('#ffffff')); d.line([ox0,fy-1,ox1,fy-1],fill=WHITE)
# shelves: north ones on the wall face (cream boards, empty), south ones from above
def shelf_face(x0,x1):
    for k,y in enumerate((fy-WALL+8,fy-WALL+18,fy-WALL+28)):
        d.rectangle([x0,y,x1,y+2],fill=CREAM,outline=INK)
    d.line([x0,fy-WALL+8,x0,fy-1],fill=INK); d.line([x1,fy-WALL+8,x1,fy-1],fill=INK)
shelf_face(fx+int(1.5*PPM),fx+int(8.25*PPM)-4); shelf_face(fx+int(9.75*PPM)+4,fx+int(16.5*PPM))
for x0,x1 in ((1.5,8.25),(9.75,16.5)):
    d.rectangle([fx+int(x0*PPM),fy+HD-12,fx+int(x1*PPM)-4*(x0<9),fy+HD-1],fill=CREAM,outline=INK)
    for x in range(fx+int(x0*PPM)+12,fx+int(x1*PPM)-6,12): d.line([x,fy+HD-12,x,fy+HD-1],fill=INK)
# ledger-desk at the centre: 3 x 1.5 m top, small front face; open red ledger
cx,cy=fx+HW//2,fy+HD//2
dx0,dy0,dx1,dy1=cx-24,cy-14,cx+24,cy+6
d.rectangle([dx0,dy0,dx1,dy1],fill=BLUE,outline=INK); d.rectangle([dx0,dy1,dx1,dy1+6],fill=hx('#172038'),outline=INK)
d.rectangle([cx-11,dy0+4,cx+11,dy0+15],fill=RED,outline=INK); d.rectangle([cx-9,dy0+6,cx-1,dy0+13],fill=CREAM); d.rectangle([cx+1,dy0+6,cx+9,dy0+13],fill=CREAM)
# stool and strongbox by the west door, sign on the west wall
d.ellipse([fx+10,fy+int(4.4*PPM),fx+22,fy+int(4.4*PPM)+10],fill=GREY,outline=INK)
d.rectangle([fx+10,fy+int(.9*PPM),fx+24,fy+int(.9*PPM)+12],fill=GREY,outline=INK); d.rectangle([fx+10,fy+int(.9*PPM)+12,fx+24,fy+int(.9*PPM)+16],fill=hx('#577277'),outline=INK)
d.rectangle([fx+16,fy+int(.9*PPM)+5,fx+18,fy+int(.9*PPM)+7],fill=BRASS)
d.rectangle([fx+1,fy+int(1.5*PPM),fx+3,fy+int(2.1*PPM)],fill=BRASS,outline=INK)
# Owzek, standing south of the desk, ledger raised (sprite is 1.8 m ~ 28 px)
o=owzek('C'); img.paste(o,(cx-10,dy1+4),o)
img.save('owzek_lodging_1x.png')
img.resize((img.width*3,img.height*3),Image.NEAREST).save('owzek_lodging.png')

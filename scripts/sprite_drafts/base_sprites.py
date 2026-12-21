from PIL import Image, ImageDraw, ImageFont
OUT='#2b2d3a'; BODY='#b9c0d4'; LIGHT='#e8ebf5'; DARK='#8a92aa'; EYE='#0b0d12'; SH='#d9dde8'
def body(n, rx, ry, cy=None, shade=False, base=False, eyes=(3,1)):
    img=Image.new('RGBA',(n,n),(0,0,0,0)); px=img.load()
    cx=(n-1)/2; cy=cy if cy is not None else (n-1)/2
    if base:
        for x in range(n):
            for y in range(n):
                if ((x-cx)/(rx*0.9))**2+((y-(cy+ry-0.5))/1.6)**2<=1: px[x,y]=(0xd9,0xdd,0xe8,255)
    inside=lambda x,y:((x-cx)/rx)**2+((y-cy)/ry)**2<=1
    for x in range(n):
        for y in range(n):
            if inside(x,y):
                edge=not all(inside(x+dx,y+dy) for dx,dy in((1,0),(-1,0),(0,1),(0,-1)))
                c=OUT if edge else BODY
                if shade and not edge:
                    d=((x-(cx-rx*.5))/rx)**2+((y-(cy-ry*.62))/ry)**2
                    c=LIGHT if d<0.025 else (DARK if ((x-cx)/rx)**2+((y-cy)/ry)**2>0.55 and y>cy else BODY)
                px[x,y]=tuple(int(c[i:i+2],16) for i in (1,3,5))+(255,)
    h,gap=eyes; ey=int(cy-ry*0.25)
    for ex in (int(cx-gap-1), int(cx+gap+1)):
        for y in range(ey-h//2, ey-h//2+h): px[ex,y]=(0x0b,0x0d,0x12,255)
    return img
N=24
variants=[('A  plain round',body(N,9.4,9.4,eyes=(5,2))),
 ('B  shaded sphere',body(N,9.4,9.4,shade=True,eyes=(5,2))),
 ('C  squat, grounded',body(N,10.6,8.2,cy=12.5,base=True,shade=True,eyes=(5,2))),
 ('D  tall egg',body(N,7.8,10.4,shade=True,eyes=(5,2))),
 ('E  tiny, big eyes',body(N,7.6,7.6,cy=13,shade=True,eyes=(6,1)))]
S=11; pad=24; W=len(variants)*(N*S+pad)+pad
sheet=Image.new('RGB',(W,N*S+70),'white'); d=ImageDraw.Draw(sheet)
for i,(name,img) in enumerate(variants):
    x=pad+i*(N*S+pad)
    sheet.paste(img.resize((N*S,N*S),Image.NEAREST),(x,20),img.resize((N*S,N*S),Image.NEAREST))
    small=img.resize((48,48),Image.NEAREST); sheet.paste(small,(x,N*S+30),small)
    d.text((x+56,N*S+38),name,fill='black')
sheet.save('base_sprites.png')

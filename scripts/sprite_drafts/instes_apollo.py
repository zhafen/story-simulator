"""Instes in the Apollo palette: flat chibi field sprite (20 x 28 px), front, sides and back."""
from PIL import Image, ImageDraw
exec(open('ff_flat_apollo.py').read().split('\nv=[')[0])   # S, layer, W, H, O
hx=lambda s:tuple(int(s[i:i+2],16) for i in (1,3,5))
SKIN=hx('#e7d5b3'); HAIR=hx('#a53030'); EYE=hx('#341c27'); SMOCK=hx('#468232'); LIME=hx('#a8ca58')
BOOT=hx('#4d2b32'); BLADE=hx('#c7cfcc'); HANDLE=hx('#884b2b')
cx,hy,r=10,9.5,6.2
def _new(): return Image.new('RGBA',(W,H),(0,0,0,0))
def instes():
    out=_new(); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    parts=[lambda t:t.rect(7,22,8,23,SKIN), lambda t:t.rect(11,22,12,23,SKIN),                # shins
           lambda t:t.rect(6,24,8,26,BOOT), lambda t:t.rect(11,24,13,26,BOOT),                # boots
           lambda t:t.poly([(6.5,15),(13.5,15),(14.5,22),(5.5,22)],SMOCK),                    # knee-length smock
           lambda t:(t.rect(4,16,5,19,SMOCK),t.rect(4,20,5,20,SKIN)),                         # sleeves to the wrist, hands
           lambda t:(t.rect(14,16,15,19,SMOCK),t.rect(14,20,15,20,SKIN)),
           lambda t:(t.ell(cx,hy,r,r*.95,SKIN),
                     t.ell(cx,hy,r+.4,r*.95+.4,HAIR,clip=lambda x,y:y<7 or ((x<5 or x>14) and y<hy+3)))]  # blunt bob, straight fringe
    for p in parts: out.alpha_composite(layer(p))
    for x in range(8,12): P(x,15,LIME)                                    # collar
    for x in range(6,14): P(x,21,LIME)                                    # hem band
    for x,y in ((4,21),(4,22)): P(x,y,HANDLE)                             # trowel in her right hand (viewer's left)
    for x,y in ((3,23),(4,23),(5,23),(4,24)): P(x,y,BLADE)
    for ex in (8,11):
        for y in (8,9,10,11): P(ex,y,EYE)                                      # dot eyes
    return out
def instes_side(trowel=True):
    # facing right: the near side is her right, which holds the trowel; the left-facing view has the empty hand near
    out=_new(); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    parts=[lambda t:t.rect(8,22,9,23,SKIN), lambda t:t.rect(10,22,11,23,SKIN),
           lambda t:t.rect(8,24,10,26,BOOT), lambda t:t.rect(10,24,13,26,BOOT),
           lambda t:t.poly([(7.5,15),(12.5,15),(13.5,22),(6.5,22)],SMOCK),
           lambda t:(t.rect(9,16,10,19,SMOCK),t.rect(9,20,10,20,SKIN)),
           lambda t:(t.ell(cx,hy,r,r*.95,SKIN),
                     t.ell(cx,hy,r+.4,r*.95+.4,HAIR,clip=lambda x,y:y<7 or (x<cx-1 and y<hy+3)))]
    for p in parts: out.alpha_composite(layer(p))
    for x in range(10,13): P(x,15,LIME)
    for x in (7,8,11,12,13): P(x,21,LIME)                                 # hem band, behind the near arm's hand
    if trowel:
        for x,y in ((11,20),(12,20)): P(x,y,HANDLE)
        for x,y in ((13,19),(13,20),(14,20)): P(x,y,BLADE)
    for y in (8,9,10,11): P(14,y,EYE)
    return out
def instes_back():
    out=_new(); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    parts=[lambda t:t.rect(7,22,8,23,SKIN), lambda t:t.rect(11,22,12,23,SKIN),
           lambda t:t.rect(6,24,8,26,BOOT), lambda t:t.rect(11,24,13,26,BOOT),
           lambda t:t.poly([(6.5,15),(13.5,15),(14.5,22),(5.5,22)],SMOCK),
           lambda t:(t.rect(4,16,5,19,SMOCK),t.rect(4,20,5,20,SKIN)),
           lambda t:(t.rect(14,16,15,19,SMOCK),t.rect(14,20,15,20,SKIN)),
           lambda t:(t.ell(cx,hy,r,r*.95,SKIN), t.ell(cx,hy,r+.4,r*.95+.4,HAIR,clip=lambda x,y:y<hy+3))]
    for p in parts: out.alpha_composite(layer(p))
    for x in range(8,12): P(x,15,LIME)
    for x in range(6,14): P(x,21,LIME)
    for x,y in ((15,21),(15,22)): P(x,y,HANDLE)                           # from behind, her right hand is on the viewer's right
    for x,y in ((14,23),(15,23),(16,23),(15,24)): P(x,y,BLADE)
    return out
if __name__=='__main__':
    v=[('front',instes()),('side (right)',instes_side()),('back',instes_back()),('side (left)',instes_side(False).transpose(Image.FLIP_LEFT_RIGHT))]
    SC,pad=10,30
    sheet=Image.new('RGB',(len(v)*(W*SC+pad)+pad,H*SC+80),'white'); d=ImageDraw.Draw(sheet)
    for n,(name,img) in enumerate(v):
        x=pad+n*(W*SC+pad); big=img.resize((W*SC,H*SC),Image.NEAREST); sheet.paste(big,(x,10),big)
        sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*SC+14),sm); d.text((x+50,H*SC+40),name,fill='black')
    sheet.save('instes_turnaround.png')

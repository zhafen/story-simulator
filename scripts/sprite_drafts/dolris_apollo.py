"""Dolris in the Apollo palette: flat chibi field sprite (20 x 28 px), front, sides and back."""
from PIL import Image, ImageDraw
exec(open('ff_flat_apollo.py').read().split('\nv=[')[0])   # S, layer, W, H, O
hx=lambda s:tuple(int(s[i:i+2],16) for i in (1,3,5))
SKIN=hx('#d7b594'); HAIR=hx('#752438'); EYE=hx('#19332d'); DRESS=hx('#468232'); PALE=hx('#a8ca58')
BOOT=hx('#19332d'); SLATE_=hx('#394a50')
cx,hy,r=10,9.5,6.2
def _new(): return Image.new('RGBA',(W,H),(0,0,0,0))
def _bun(t): t.ell(cx,2.5,3.0,1.9,HAIR)                                   # high round bun, outlined on its own
def _head(t,clip):
    t.ell(cx,hy,r,r*.95,SKIN); t.ell(cx,hy,r+.4,r*.95+.4,HAIR,clip=clip)
def dolris():
    out=_new(); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    parts=[lambda t:t.rect(7,22,8,23,SKIN), lambda t:t.rect(11,22,12,23,SKIN),
           lambda t:t.rect(6,24,8,26,BOOT), lambda t:t.rect(11,24,13,26,BOOT),
           lambda t:t.poly([(6.5,15),(13.5,15),(14,22),(6,22)],DRESS),                  # straight knee-length dress
           lambda t:(t.rect(4,16,5,20,DRESS),t.rect(4,21,5,21,SKIN)),                    # long sleeves, hands
           lambda t:(t.rect(14,16,15,20,DRESS),t.rect(14,21,15,21,SKIN)),
           _bun, lambda t:_head(t,lambda x,y:y<6.5 or ((x<4.5 or x>15.5) and y<hy))]           # hair pulled up and back
    for p in parts: out.alpha_composite(layer(p))
    for x in range(6,14): P(x,19,PALE)                                                   # sash
    for x in range(6,14): P(x,21,PALE)                                                   # hem
    for x in (4,5,14,15): P(x,20,PALE)                                                   # cuffs
    P(4,22,SLATE_)                                                                        # hand balance in her right hand (viewer's left)
    for x in range(2,7): P(x,23,SLATE_)
    for x in (2,6): P(x,24,PALE)
    for ex in (8,11):
        for y in (9,10): P(ex,y,EYE)
    P(9,12,EYE); P(10,12,EYE)                                                            # small level mouth
    return out
def dolris_side(balance=True):
    # facing right: near side is her right, which holds the balance
    out=_new(); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    parts=[lambda t:t.rect(8,22,9,23,SKIN), lambda t:t.rect(10,22,11,23,SKIN),
           lambda t:t.rect(8,24,10,26,BOOT), lambda t:t.rect(10,24,13,26,BOOT),
           lambda t:t.poly([(7.5,15),(12.5,15),(13,22),(7,22)],DRESS),
           lambda t:(t.rect(9,16,10,20,DRESS),t.rect(9,21,10,21,SKIN)),
           _bun, lambda t:_head(t,lambda x,y:y<6.5 or (x<cx-1 and y<hy))]
    for p in parts: out.alpha_composite(layer(p))
    for x in (7,8,11,12): P(x,19,PALE)                                                   # sash, behind the near arm
    for x in (7,8,11,12): P(x,21,PALE)
    P(9,20,PALE); P(10,20,PALE)                                                          # cuff
    if balance:
        P(11,21,SLATE_)
        for x in range(11,16): P(x,22,SLATE_)
        for x in (11,15): P(x,23,PALE)
    for y in (9,10): P(14,y,EYE)
    P(14,12,EYE)
    return out
def dolris_back():
    out=_new(); P=lambda x,y,c: out.putpixel((x,y),c+(255,))
    parts=[lambda t:t.rect(7,22,8,23,SKIN), lambda t:t.rect(11,22,12,23,SKIN),
           lambda t:t.rect(6,24,8,26,BOOT), lambda t:t.rect(11,24,13,26,BOOT),
           lambda t:t.poly([(6.5,15),(13.5,15),(14,22),(6,22)],DRESS),
           lambda t:(t.rect(4,16,5,20,DRESS),t.rect(4,21,5,21,SKIN)),
           lambda t:(t.rect(14,16,15,20,DRESS),t.rect(14,21,15,21,SKIN)),
           _bun, lambda t:_head(t,lambda x,y:y<hy+1.5)]                                        # pulled-up hair, nape showing
    for p in parts: out.alpha_composite(layer(p))
    for x in range(6,14): P(x,19,PALE)
    for x in range(6,14): P(x,21,PALE)
    for x in (4,5,14,15): P(x,20,PALE)
    P(15,22,SLATE_)                                                                       # from behind, her right hand is on the viewer's right
    for x in range(13,18): P(x,23,SLATE_)
    for x in (13,17): P(x,24,PALE)
    return out
if __name__=='__main__':
    v=[('front',dolris()),('side (right)',dolris_side()),('back',dolris_back()),('side (left)',dolris_side(False).transpose(Image.FLIP_LEFT_RIGHT))]
    SC,pad=10,30
    sheet=Image.new('RGB',(len(v)*(W*SC+pad)+pad,H*SC+80),'white'); d=ImageDraw.Draw(sheet)
    for n,(name,img) in enumerate(v):
        x=pad+n*(W*SC+pad); big=img.resize((W*SC,H*SC),Image.NEAREST); sheet.paste(big,(x,10),big)
        sm=img.resize((W*2,H*2),Image.NEAREST); sheet.paste(sm,(x,H*SC+14),sm); d.text((x+50,H*SC+40),name,fill='black')
    sheet.save('dolris_turnaround.png')

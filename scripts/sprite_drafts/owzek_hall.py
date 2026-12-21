S=30; P=40; W=24; H=8
def r(x0,x1,y0,y1,fill,label):
    X=P+x0*S; Y=P+(H-y1)*S; w=(x1-x0)*S; h=(y1-y0)*S
    return f'<rect x="{X}" y="{Y}" width="{w}" height="{h}" fill="{fill}" stroke="#333"/><text x="{X+w/2}" y="{Y+h/2+4}" font-size="11" text-anchor="middle">{label}</text>'
items=[r(10,14,3,5,'#e8d9b0','Ledger-desk'),r(1,2,2,3,'#ddd','Stool'),r(1,2,5,6,'#bbb','Box'),
 r(2,11,7,8,'#cfe3f5','Shelf: Anhes'),r(13,22,7,8,'#cfe3f5','Shelf: Dolris'),
 r(2,11,0,1,'#cfe3f5','Shelf: Instes'),r(13,22,0,1,'#cfe3f5','Shelf: Owzek')]
def wall(x0,y0,x1,y1): return f'<line x1="{P+x0*S}" y1="{P+(H-y0)*S}" x2="{P+x1*S}" y2="{P+(H-y1)*S}" stroke="#000" stroke-width="4"/>'
walls=[wall(0,8,11,8),wall(13,8,24,8),wall(0,0,11,0),wall(13,0,24,0),wall(0,0,0,3),wall(0,5,0,8),wall(24,0,24,3),wall(24,5,24,8),
 f'<line x1="{P}" y1="{P+(H-7)*S}" x2="{P}" y2="{P+(H-6)*S}" stroke="#c33" stroke-width="8"/>']
labels=[(P-35,P+4*S+4,'Door'),(P+12*S,P-12,'Bridge opening'),(P+12*S,P+H*S+22,'Bridge opening'),(P+W*S+5,P+4*S+4,'Opening'),(P+16,P+1.5*S+4,'Sign')]
t=''.join(f'<text x="{x}" y="{y}" font-size="11" {"text-anchor=\"middle\"" if "Bridge" in s else ""}>{s}</text>' for x,y,s in labels)
grid=''.join(f'<line x1="{P+i*S}" y1="{P}" x2="{P+i*S}" y2="{P+H*S}" stroke="#eee"/>' for i in range(W+1))+''.join(f'<line x1="{P}" y1="{P+j*S}" x2="{P+W*S}" y2="{P+j*S}" stroke="#eee"/>' for j in range(H+1))
svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{2*P+W*S+50}" height="{2*P+H*S+10}" font-family="sans-serif"><rect width="100%" height="100%" fill="#fff"/>{grid}{"".join(items)}{"".join(walls)}{t}<text x="{P}" y="{2*P+H*S}" font-size="11">Owzek\'s counting-house, top-down. 1 square = 1 pace. 24 x 8 paces.</text></svg>'
open('owzek_hall.svg','w').write(svg)

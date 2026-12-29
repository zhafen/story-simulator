// ---------- The Map tab, only on pages of saves that name a map (scripts/viewer_map.py): drawn maps of the land around, with where the scene is.
// Lengths on a map are km from its middle, x to the right and y up; the picture is a circle, and everything else is drawn over it so it stays sharp.
{const M=D.maps,steep=M[0].steepest,css=document.createElement('style');
css.textContent=`.tabs{grid-template-columns:repeat(7,1fr)}
@media(max-width:520px){.tabs{gap:3px}.tabs button{font-size:12.5px}#pwrap .zoom{flex-direction:row}}
#pwrap{position:relative;height:min(72vh,900px,max(420px,100vw + 70px));border-radius:10px;overflow:hidden;background:var(--deep);touch-action:none;cursor:grab;user-select:none;-webkit-user-select:none}
#pwrap.drag{cursor:grabbing}#pmap{display:block;width:100%;height:100%}
#preach{position:absolute;left:8px;top:8px;display:flex;gap:4px}
#preach button{min-height:44px;padding:0 12px;border-radius:10px;border:2px solid var(--deep);background:var(--card);font-weight:700;font-size:14px;box-shadow:0 2px 6px #0006}
#preach button[aria-pressed=true]{background:var(--ink);color:var(--deep)}
#pbtns{display:grid;grid-template-columns:1fr 1fr;gap:8px}
#pkey{list-style:none;margin:8px 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:4px 14px;font-size:14px}
#pkey li{display:flex;align-items:center;gap:8px}#pkey i{flex:none;width:26px;height:16px;border-radius:3px}
#pnotes{margin:8px 0;padding:0 0 0 18px;font-size:14px;color:var(--soft)}#pnotes li{margin:3px 0}`;
document.head.append(css);
const tb=document.createElement('button');tb.id='t-place';tb.textContent='Map';for(const [k,v] of [['role','tab'],['aria-controls','p-place'],['aria-selected','false']])tb.setAttribute(k,v);
$('t-map').after(tb);tabs.splice(1,0,'place');
const sec=document.createElement('section');sec.id='p-place';sec.hidden=true;sec.setAttribute('role','tabpanel');sec.setAttribute('aria-labelledby','t-place');
const key=(bg,t)=>'<li><i style="background:'+bg+'"></i>'+t+'</li>';
sec.innerHTML='<div id="pwrap"><canvas id="pmap" role="img" aria-label="A map of the land around, with where the scene is"></canvas>'+
 '<div id="preach" role="group" aria-label="How much to show">'+M.map((m,i)=>'<button data-i="'+i+'">'+m.radius+' km</button>').join('')+'</div>'+
 '<div class="zoom" role="group" aria-label="Zoom"><button id="pin" aria-label="Zoom in">+</button><button id="pout" aria-label="Zoom out">−</button><button id="pall" class="txt" aria-label="Show the whole map">All</button></div></div>'+
 '<div id="pbtns"><button class="wide" id="phere" type="button"></button><button class="wide" id="pscene" type="button">Open the scene</button></div>'+
 '<ul id="pkey">'+key('linear-gradient(90deg,#f0e2c2,#c4a072)','land, higher where darker')+key('linear-gradient(90deg,#b0d6c9,#468c94)','water, deeper where darker')+key('#fff3a0','ground that glows')+
 key('repeating-linear-gradient(90deg,#704a3a 0 3px,#f7f3ea 3px 7px)','cliff: strokes thick at the top, longer if higher')+
 key('radial-gradient(circle,#b2342c 0 2.5px,transparent 3px) 0 0/8px 16px,#f7f3ea','shortest way from the city')+key('#f7f3ea','blank: too steep, cut off, or further')+'</ul>'+
 '<ul id="pnotes"><li>Each place is as far from the city as the shortest way there is long, by land or boat'+(steep?', going round ground steeper than '+steep+'°':'')+'. Those distances are true.</li>'+
 '<li>Directions are approximate, and so are sizes far out. North is only a convention: toward the water.</li><li>A way that looks bent over open water runs straight there: the bend comes from laying the land flat.</li>'+
 '<li>The simulation shows nothing smaller than about 900 m, so small cliffs are missing.</li></ul>';
$('p-map').after(sec);
const pw=$('pwrap'),pc=$('pmap'),px=pc.getContext('2d'),who=D.follow==='player'?'You are here':D.follow?byId[D.follow].name+' is here':'The scene';
for(const m of M){m.el=new Image();m.el.onload=()=>paint();m.el.src=m.image}
let i=0,k=0,cx=0,cy=0,w=0,h=0,r=1,flight=null;  // which map, px per km, the km in the middle of the view, its size
const fit=()=>Math.min(w,h)/2/M[i].radius*.99,most=()=>60*fit();
const hereAt=()=>{const l=M[i].here;let n=0;while(n<l.length-1&&l[n+1][0]<=T)n++;const a=l[n],b=l[n+1];if(a[1]===null)return null;
 if(!b||b[1]===null||T<=a[0])return [a[1],a[2]];const f=(T-a[0])/(b[0]-a[0]);return [a[1]+(b[1]-a[1])*f,a[2]+(b[2]-a[2])*f]};
function paint(){if(!w||tab!=='place')return;const m=M[i],R=m.radius;k=Math.max(fit()*.9,Math.min(most(),k));const d=Math.hypot(cx,cy);if(d>R){cx*=R/d;cy*=R/d}
 const X=x=>w/2+(x-cx)*k,Y=y=>h/2-(y-cy)*k,line=(l,f)=>{for(const p of l)f(X(p[0]),Y(p[1]))};
 px.setTransform(r,0,0,r,0,0);px.fillStyle='#10141f';px.fillRect(0,0,w,h);
 px.save();px.beginPath();px.arc(X(0),Y(0),R*k,0,7);px.fillStyle='#f7f3ea';px.fill();px.clip();px.imageSmoothingQuality='high';
 const half=R/m.edge*k;if(m.el.complete&&m.el.width)px.drawImage(m.el,X(0)-half,Y(0)-half,2*half,2*half);px.restore();
 const put=[],taken=[...pw.querySelectorAll('.zoom,#preach')].map(e=>[e.offsetLeft,e.offsetTop,e.offsetLeft+e.offsetWidth,e.offsetTop+e.offsetHeight]);
 // Names, the most important first: one that would lie over another or a button tries its other sides, then is left out.
 const say=(text,x,y,o={})=>{const s=o.size||14,ls=text.split('\n'),gap=o.gap||0;px.font=(o.bold?'700 ':o.sea?'italic ':'')+s+'px system-ui,sans-serif';const tw=Math.max(...ls.map(t=>px.measureText(t).width)),th=ls.length*s*1.25;
  for(const [ax,ay] of o.sides||[[0,0]]){const x0=x-tw/2+ax*(tw/2+gap),y0=y-th/2+ay*(th/2+gap),b=[x0-2,y0-1,x0+tw+2,y0+th+1];
   if(b[0]<2||b[1]<2||b[2]>w-2||b[3]>h-2||[...put,...taken].some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]))continue;
   put.push(b);px.textAlign='center';px.textBaseline='middle';px.lineJoin='round';px.lineWidth=4;px.strokeStyle=o.sea?'#2f6a72':'#f7f3ea';px.fillStyle=o.fill||'#3e342c';
   ls.forEach((t,n)=>{const q=[x0+tw/2,y0+s*1.25*(n+.5)];px.strokeText(t,...q);px.fillText(t,...q)});return true}return false};
 const dot=(x,y,s,f)=>{px.beginPath();px.arc(x,y,s,0,7);px.fillStyle=f;px.fill();px.lineWidth=2;px.strokeStyle='#fff';px.stroke();put.push([x-s,y-s,x+s,y+s])};
 const every=[.1,.2,.5,1,2,5,10].find(v=>v*k>=62)||10;  // rings of equal travel
 px.setLineDash([4,6]);px.lineWidth=1;px.strokeStyle='#584e4699';for(let n=1;n*every<R;n++){px.beginPath();px.arc(X(0),Y(0),n*every*k,0,7);px.stroke()}px.setLineDash([]);
 px.fillStyle='#b2342c';for(const v of m.ways){let rest=0,last=null;line([...v.line].reverse(),(x,y)=>{if(last){const l=Math.hypot(x-last[0],y-last[1]);for(;rest<l;rest+=8){const a=rest/l;px.beginPath();px.arc(last[0]+(x-last[0])*a,last[1]+(y-last[1])*a,1.9,0,7);px.fill()}rest-=l}last=[x,y]})}
 px.beginPath();px.arc(X(0),Y(0),m.city*k,0,7);px.lineWidth=2;px.strokeStyle='#b2342c';px.stroke();if(m.city*k<8)dot(X(0),Y(0),5,'#b2342c');
 const all=[[1,0],[-1,0],[0,-1],[0,1],[1,-1],[1,1],[-1,1],[-1,-1]],at=hereAt();
 if(at){const x=X(at[0]),y=Y(at[1]);px.beginPath();px.moveTo(x,y);px.bezierCurveTo(x-4,y-9,x-9,y-12,x-9,y-18);px.arc(x,y-18,9,Math.PI,0);px.bezierCurveTo(x+9,y-12,x+4,y-9,x,y);px.closePath();
  px.fillStyle='#de9e41';px.fill();px.lineWidth=2;px.strokeStyle='#10141f';px.stroke();px.beginPath();px.arc(x,y-18,3,0,7);px.fillStyle='#10141f';px.fill();put.push([x-10,y-28,x+10,y]);
  say(who,x,y-18,{bold:1,gap:13,sides:[[1,0],[0,-1],[-1,0]]})}
 say('Shore city',X(0),Y(0),{bold:1,gap:m.city*k<8?9:Math.min(m.city*k+6,90),sides:[[-1,0],[0,1],[1,1],[-1,1],[1,0]]});
 for(const n of m.names)if(n.dot)dot(X(n.at[0]),Y(n.at[1]),5,'#283c46');
 for(const n of m.names){const x=X(n.at[0]),y=Y(n.at[1]);if(x<0||x>w||y<0||y>h)continue;
  n.dot?say(n.text,x,y,{bold:1,gap:8,sides:all.slice(1).concat([all[0]])}):say(n.text,x,y,n.sea?{sea:1,size:15,fill:'#fff'}:{size:13,fill:'#826e62'})}
 for(const v of m.ways){const e=v.line[0],x=X(e[0]),y=Y(e[1]);if(x<0||x>w||y<0||y>h)continue;if(v.over)dot(x,y,4,'#b2342c');say(v.km+' km'+(v.over?'\n('+v.over+' over cliffs)':''),x,y,{bold:1,size:13,fill:'#b2342c',gap:9,sides:[[0,1],[-1,0],[1,0],[0,-1],[-1,1],[1,1],[-1,-1]]})}
 for(let n=1;n*every<R;n++){const q=n*every,a=1.36;say(+q.toFixed(1)+' km',X(q*Math.cos(a)),Y(-q*Math.sin(a)),{size:12})}}
function size(){const b=pw.getBoundingClientRect();if(!b.width)return;const f=w?k/fit():1;w=b.width;h=b.height;r=devicePixelRatio||1;pc.width=Math.round(w*r);pc.height=Math.round(h*r);k=f*fit();paint()}
function choose(n){cancelAnimationFrame(flight);i=n;cx=cy=0;if(w)k=fit();for(const b of $('preach').children)b.setAttribute('aria-pressed',+b.dataset.i===n);paint()}
function fly(tk,tx,ty){cancelAnimationFrame(flight);const k0=k,x0=cx,y0=cy,t0=performance.now(),dur=reduce?0:500;
 const step=t=>{const f=dur?Math.max(0,Math.min(1,(t-t0)/dur)):1,e=f<.5?2*f*f:1-(2-2*f)**2/2;k=k0*(tk/k0)**e;cx=x0+(tx-x0)*e;cy=y0+(ty-y0)*e;paint();if(f<1)flight=requestAnimationFrame(step)};flight=requestAnimationFrame(step)}
function zoom(f,x=w/2,y=h/2){cancelAnimationFrame(flight);const mx=cx+(x-w/2)/k,my=cy-(y-h/2)/k;k=Math.max(fit()*.9,Math.min(most(),k*f));cx=mx-(x-w/2)/k;cy=my+(y-h/2)/k;paint()}
$('preach').onclick=e=>{const b=e.target.closest('button');if(b)choose(+b.dataset.i)};
$('pin').onclick=()=>zoom(2);$('pout').onclick=()=>zoom(.5);$('pall').onclick=()=>fly(fit(),0,0);
$('phere').textContent='Show where '+(D.follow==='player'?'you are':'the scene is');$('phere').onclick=()=>{if(i!==M.length-1&&M[M.length-1].here.some(p=>p[1]!==null))choose(M.length-1);const a=hereAt();if(a)fly(Math.max(k,4*fit()),...a)};
$('pscene').onclick=()=>showTab('map');
const go=document.createElement('button');go.className='wide';go.type='button';go.id='tomap';go.textContent='Where this is: open the map';go.onclick=()=>showTab('place');$('recenter').after(go);
const on=new Map();let two=null;const spot=e=>{const b=pw.getBoundingClientRect();return [e.clientX-b.left,e.clientY-b.top]};
pw.addEventListener('pointerdown',e=>{if(e.target.closest('button'))return;pw.setPointerCapture(e.pointerId);cancelAnimationFrame(flight);on.set(e.pointerId,spot(e));pw.classList.add('drag');if(on.size===2){const [a,b]=[...on.values()];two=Math.hypot(a[0]-b[0],a[1]-b[1])}});
pw.addEventListener('pointermove',e=>{if(!on.has(e.pointerId))return;const mid=()=>{const v=[...on.values()].slice(0,2);return [v.reduce((s,p)=>s+p[0],0)/v.length,v.reduce((s,p)=>s+p[1],0)/v.length]},a=mid();on.set(e.pointerId,spot(e));const b=mid();
 cx-=(b[0]-a[0])/k;cy+=(b[1]-a[1])/k;if(on.size>1){const [p,q]=[...on.values()],d=Math.hypot(p[0]-q[0],p[1]-q[1]);if(two>0&&d>0)zoom(d/two,...b);two=d}else paint()});
for(const n of ['pointerup','pointercancel'])pw.addEventListener(n,e=>{on.delete(e.pointerId);if(!on.size)pw.classList.remove('drag')});
pw.addEventListener('wheel',e=>{e.preventDefault();zoom(Math.exp(-e.deltaY*(e.deltaMode?.05:.0018)),...spot(e))},{passive:false});
pw.tabIndex=0;pw.addEventListener('keydown',e=>{const a={ArrowLeft:[-60,0],ArrowRight:[60,0],ArrowUp:[0,60],ArrowDown:[0,-60]}[e.key];if(e.target!==pw)return;
 if(a){cx+=a[0]/k;cy+=a[1]/k;paint();e.preventDefault()}else if(e.key==='+'||e.key==='=')zoom(1.5);else if(e.key==='-')zoom(1/1.5)});
new ResizeObserver(size).observe(pw);listeners.push(paint);choose(0);
}

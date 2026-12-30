// ---------- Workflow: the event loop as a graph (D.workflow, story_simulator/workflow_graph.py) with one event's path through it
// (each step's `path`, scripts/world_viewer_debug.py) lit up, and the events below, from the Debug tab's data. It draws whatever graph it is given.
const renderWorkflow=(()=>{const G=D.workflow,box=$('p-workflow'),NODE=Object.fromEntries(G.nodes.map(n=>[n.id,n])),RUNS=(DBG?DBG.steps:[]).filter(s=>s.path.length);
const css=document.createElement('style');css.textContent=`
#wfg{position:relative;margin:0 auto;width:100%;max-width:620px}
#wfg svg{position:absolute;inset:0;pointer-events:none;overflow:visible}
#wfg path{fill:none;stroke:#5a77a8;stroke-width:1.5}#wfg .has path:not(.on):not(.tip){stroke-dasharray:3 4}
#wfg .has path.on{stroke:var(--brass);stroke-width:3;stroke-dasharray:none}
.wfn{position:absolute;min-height:48px;padding:5px 6px;border:2px solid var(--line);border-radius:10px;background:var(--card);font-size:13.5px;line-height:1.2;font-weight:600;text-align:center;overflow-wrap:break-word;scroll-margin:calc(var(--toph,190px) + 16px) 0 calc(var(--wfp,200px) + 12px)}
.wfn small{display:block;margin-top:2px;font-weight:400;font-size:12px;color:var(--soft);font-variant-numeric:tabular-nums}
#wfg.has .wfn:not(.on){background:transparent;border-style:dashed;color:var(--soft);font-weight:400}
.wfn.on{border-color:var(--brass)}
.wfn[aria-pressed=true]{outline:3px solid var(--ink);outline-offset:2px}
.wfn.on[aria-pressed=true]{background:var(--brass);color:var(--deep)}.wfn.on[aria-pressed=true] small{color:var(--deep)}
.wfn i{position:absolute;left:-7px;top:-9px;min-width:20px;padding:0 5px;border-radius:10px;background:var(--brass);color:var(--deep);border:1px solid var(--deep);font:700 12px/18px var(--px)}
.wfl{position:absolute;font-size:12px;line-height:1.15;color:var(--soft);pointer-events:none;background:var(--bg);padding:0 2px}
.wfl.on{color:var(--ink);font-weight:600}
#wfp{position:sticky;bottom:0;z-index:3;background:var(--deep);border:2px solid var(--card);border-radius:12px 12px 0 0;margin:14px 0 0;padding:8px 10px calc(8px + env(safe-area-inset-bottom,0px));font-size:14px;max-height:52vh;overflow-y:auto}
#wfp .nav{display:grid;grid-template-columns:44px 1fr 44px;gap:8px;align-items:center;text-align:center}
#wfp .nav button{height:44px;border-radius:10px;border:2px solid var(--line);background:var(--card);font-weight:700}#wfp .nav button:disabled{opacity:.35}
#wfp .nav b{color:var(--brass);overflow-wrap:anywhere}#wfp .nav span{display:block;font-size:12px;color:var(--soft);font-variant-numeric:tabular-nums}
#wfp .nav+.nav{margin-top:6px}#wfp .nav+.nav b{color:var(--ink)}
#wfp p{margin:6px 0 0;overflow-wrap:anywhere}#wfp summary{min-height:44px;display:flex;align-items:center;cursor:pointer;color:var(--brass);font-weight:600}
#wfp summary::before{content:"▸";width:16px}#wfp details[open]>summary::before{content:"▾"}
#wfp .more2{display:flex;flex-wrap:wrap;gap:0 18px}#wfp .more2 details[open]{flex-basis:100%}
#wfp .stop{color:var(--ink);font-weight:600}
.wfe{display:block;width:100%;min-height:44px;text-align:left;border:2px solid transparent;color:var(--ink);scroll-margin:calc(var(--toph,190px) + 8px) 0 8px}
.wfe[aria-current=true]{border-color:var(--brass)}.wfe[aria-current=true] .hd b::before{content:"▶ ";color:var(--brass)}
.wfe.later{opacity:.5}
#wfp .wfe{background:var(--card);margin:0 0 4px;padding:6px 10px}
@media(min-width:900px){#wfv{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:20px;align-items:start}#wfp{top:calc(var(--toph,190px) + 10px);bottom:auto;border-radius:12px;margin:0;max-height:calc(100vh - var(--toph,190px) - 20px)}}`;
document.head.append(css);
const person=id=>byId[id]?byId[id].name:id.charAt(0).toUpperCase()+id.slice(1).replace(/_/g,' '),turn=a=>/^(.+)_check_in_(\d+)$/.exec(a);
const title=a=>{const m=turn(a);return m?person(m[1])+'’s check-in '+m[2]:person(a)};
const WHO={human:'the player',host:'the host'},asked=w=>{const [n,more]=w.split(' (');return (WHO[n]||n.replace(/_/g,' '))+(more?' ('+more:'')};
const live=s=>s===DBG.steps[0]&&s.path.some(p=>(p.wait||[]).some(w=>w[1]==null));  // the newest event, still waiting: where the world stands
const waits=(s,p)=>(p.wait||[]).map(([w,ms])=>ms!=null?'Waited '+dur(ms)+' for '+asked(w)+'.':live(s)?'⏸ Paused here, waiting for '+asked(w)+'.':'Stopped here for '+asked(w)+'; no answer was recorded.');
// Why somebody was asked: aliases in it become names.
const reasons=w=>w.split('; ').map(r=>r==='wake'?'the check-in was asked for, or set by news':r==='replay'?'they had been asked at this check-in before':r.replace(/^contact with (.+)$/,(_,a)=>'contact with '+person(a)).replace(/^(\w+)( said something| came into sight| left sight| ended)$/,(_,a,b)=>person(a)+b)).join('; ');
let ev=null,at=0,node=null,seen=null,drawn=0,hid=true;  // the event shown, its step, the node tapped, the slider's time it was chosen for, the graph's width
// ----- Layout: a row per longest way from the start; edges to the next row run down, longer ones in lanes at the right, returning ones at the left.
const OUT={};for(const n of G.nodes)OUT[n.id]=[];
const E=G.edges.filter(e=>NODE[e.from]&&NODE[e.to]).map(e=>({...e}));for(const e of E)OUT[e.from].push(e);
{const state={},walk=id=>{state[id]=1;for(const e of OUT[id]){if(e.back)continue;if(state[e.to]===1)e.back=true;else if(!state[e.to])walk(e.to)}state[id]=2};for(const n of G.nodes)if(!state[n.id])walk(n.id)}  // a loop nobody marked
const depth={};for(const n of G.nodes)depth[n.id]=0;
for(let k=0,go=true;go&&k<=G.nodes.length;k++){go=false;for(const e of E)if(!e.back&&depth[e.to]<depth[e.from]+1){depth[e.to]=depth[e.from]+1;go=true}}
const ROWS_=[];for(const d of [...new Set(Object.values(depth))].sort((a,b)=>a-b)){const l=G.nodes.filter(n=>depth[n.id]===d).map(n=>n.id);for(let k=0;k<l.length;k+=3)ROWS_.push(l.slice(k,k+3))}
const rowOf={};ROWS_.forEach((r,i)=>r.forEach(id=>rowOf[id]=i));
for(const e of E){e.up=rowOf[e.to]<=rowOf[e.from];e.near=!e.up&&rowOf[e.to]===rowOf[e.from]+1}
const lanes=up=>{const used=[];for(const e of E.filter(e=>!e.near&&e.up===up).sort((a,b)=>Math.abs(rowOf[a.to]-rowOf[a.from])-Math.abs(rowOf[b.to]-rowOf[b.from]))){
  const a=Math.min(rowOf[e.from],rowOf[e.to]),b=Math.max(rowOf[e.from],rowOf[e.to]);let k=0;while((used[k]||[]).some(([c,d])=>a<=d&&c<=b))k++;(used[k]=used[k]||[]).push([a,b]);e.lane=k}return used.length};
const LEFT=lanes(true),RIGHT=lanes(false),LANE=9;
function layout(){const g=$('wfg'),w=g.clientWidth;if(!w||w===drawn)return;drawn=w;const x0=LEFT*LANE+8,x1=w-RIGHT*LANE-8,room=x1-x0,pos={},els={};
 for(const b of g.querySelectorAll('.wfn'))els[b.dataset.n]=b;
 const labels=new Map([...g.querySelectorAll('.wfl')].map(l=>[E[l.dataset.e],l]));let y=12;
 ROWS_.forEach((r,i)=>{const nw=r.length===1?Math.min(230,room*.56):(room-(r.length-1)*10)/r.length,into=E.filter(e=>e.near&&rowOf[e.to]===i&&e.label);
  // The labels over a row's nodes make the gap above it.
  let gap=i?20:0;for(const e of into){const l=labels.get(e);l.style.width=l.style.maxWidth='';l.style.maxWidth=(r.length===1?120:nw)+'px';gap=Math.max(gap,l.offsetHeight+22)}y+=gap;
  let x=r.length===1?(x0+x1-nw)/2:x0,h=0;for(const id of r){const b=els[id];b.style.width=nw+'px';b.style.height='';b.style.left=x+'px';b.style.top=y+'px';pos[id]={x,y,w:nw};x+=nw+10}
  h=Math.max(...r.map(id=>els[id].offsetHeight+(els[id].querySelector('small').textContent?0:16)));for(const id of r){els[id].style.height=h+'px';pos[id].h=h}y+=h});
 g.style.height=y+10+'px';g.querySelector('svg').setAttribute('viewBox','0 0 '+w+' '+(y+10));g.querySelector('svg').style.cssText='width:'+w+'px;height:'+(y+10)+'px';
 const port={};  // edges at one side of a node keep apart
 const side=(id,s)=>{const k=id+s,n=port[k]=(port[k]||0)+1;return (n%2?1:-1)*Math.floor(n/2)*9};
 g.querySelectorAll('path:not(.tip)').forEach(p=>{const e=E[p.dataset.e],a=pos[e.from],b=pos[e.to],l=labels.get(e),head=g.querySelector('.tip[data-e="'+p.dataset.e+'"]'),
   tip=(x,y,d)=>{head.setAttribute('d','M'+(x-(d?d*6:4))+' '+(y-(d?4:6))+'L'+x+' '+y+'L'+(x-(d?d*6:-4))+' '+(y+(d?4:-6)))};  // the arrow's head, a path of its own so that it is never dashed
  if(e.near){const ax=a.x+a.w/2,bx=b.x+b.w/2,ay=a.y+a.h,by=b.y-1,my=ay+8;p.setAttribute('d','M'+ax+' '+ay+'V'+my+'H'+bx+'V'+by);tip(bx,by);
   if(l){l.style.left=bx-l.offsetWidth/2+'px';l.style.top=by-8-l.offsetHeight+'px'}return}
  const right=!e.up,lx=right?x1+8+e.lane*LANE:x0-8-e.lane*LANE,edge=(n,id)=>{const r=ROWS_[rowOf[id]];return id===(right?r[r.length-1]:r[0])};
  const from=edge(a,e.from),to=edge(b,e.to),fy=from?a.y+a.h/2+side(e.from,right):a.y+a.h+8,ty=to?b.y+b.h/2+side(e.to,right):b.y-8;
  const fx=from?(right?a.x+a.w:a.x):a.x+a.w/2,tx=to?(right?b.x+b.w+1:b.x-1):b.x+b.w/2;
  p.setAttribute('d','M'+fx+' '+(from?fy:a.y+a.h)+(from?'':'V'+fy)+'H'+lx+'V'+ty+'H'+tx+(to?'':'V'+(b.y-1)));if(to)tip(tx,ty,right?-1:1);else tip(tx,b.y-1);
  // Its label goes where a row has one node only, and so room beside it.
  if(l){const s=ROWS_[rowOf[e.from]].length===1?[a,fy]:[b,ty],free=right?x1-s[0].x-s[0].w:s[0].x-x0;l.style.maxWidth=Math.max(40,free-2)+'px';l.style.textAlign=right?'right':'left';
   l.style.left=(right?x1-l.offsetWidth:x0)+'px';l.style.top=(s[1]===fy&&s[0]===a||ty===s[1]?s[1]+4:s[1])+'px'}})}
// ----- What is chosen.
const flat=(s,p)=>(p.at||[]).map(i=>i.reduce((o,k)=>o.kids[k],s));
const through=id=>RUNS.filter(s=>s.path.some(p=>p.node===id));
const row=(s,max)=>'<button type="button" class="card wfe'+(s.t!=null&&s.t>T+1e-4?' later':'')+'" data-run="'+RUNS.indexOf(s)+'"'+(s===ev?' aria-current="true"':'')+'>'+dbgHead(live(s)?{...s,status:'waiting for '+asked(s.path.flatMap(p=>p.wait||[]).find(w=>w[1]==null)[0])}:s.status==='waiting'||s.status==='paused'?{...s,status:'never finished'}:s,max,title(s.event))+'</button>';
const longest=()=>Math.max(1,...RUNS.map(s=>s.ms));
function build(){if(!RUNS.length)box.innerHTML='<p class="muted">No event has been logged on this save yet, so this shows only the steps an event goes through.</p>';
 box.insertAdjacentHTML('beforeend','<div id="wfv"><div id="wfg" role="group" aria-label="The steps of the event loop"><svg aria-hidden="true">'+E.map((e,i)=>'<path data-e="'+i+'"/><path class="tip" data-e="'+i+'"/>').join('')+'</svg>'+
  E.map((e,i)=>e.label?'<span class="wfl" data-e="'+i+'">'+esc(e.label)+'</span>':'').join('')+G.nodes.map(n=>'<button type="button" class="wfn" data-n="'+esc(n.id)+'"></button>').join('')+'</div><div id="wfp" role="group" aria-label="The event and step chosen"></div></div>'+
  (RUNS.length?'<h3 class="muted" id="wfh"></h3><div id="wfl"></div>':''));
 new ResizeObserver(()=>{if(tab==='workflow')layout()}).observe($('wfg'));
}
function paint(){const g=$('wfg'),path=ev?ev.path:[],now=node||(path[at]&&path[at].node);g.classList.toggle('has',!!ev);
 g.querySelector('svg').classList.toggle('has',!!ev);
 for(const b of g.querySelectorAll('.wfn')){const id=b.dataset.n,n=NODE[id],hits=path.map((p,i)=>[p,i]).filter(([p])=>p.node===id),ms=hits.reduce((a,[p])=>a+(p.ms||0),0),w=hits.flatMap(([p])=>p.wait||[]),open=w.some(x=>x[1]==null),err=hits.some(([p])=>p.error);
  const time=!hits.length||!hits.some(([p])=>p.at)?'':open?'⏸ '+(live(ev)?'waiting for '+asked(w[w.length-1][0]):'no answer'):err?'⚠ broke off':(w.length?'⏸ '+dur(w.reduce((a,x)=>a+x[1],0)):dur(ms));
  b.className='wfn'+(hits.length?' on':'');b.setAttribute('aria-pressed',id===now);
  b.innerHTML=(hits.length?'<i>'+hits.map(([,i])=>i+1).join(',')+'</i>':'')+esc(n.label)+'<small>'+esc(time)+'</small>'}
 const lit=new Set(path.slice(1).map((p,i)=>path[i].node+' '+p.node));g.querySelectorAll('[data-e]').forEach(p=>{const e=E[p.dataset.e];p.classList.toggle('on',lit.has(e.from+' '+e.to))});
 for(const p of g.querySelectorAll('path.on'))p.parentNode.append(p);  // over the others
 drawn=0;layout();panel(now);
 if($('wfl')){const max=longest();$('wfh').textContent='Call history: '+(DBG.total>DBG.steps.length?'the latest ':'all ')+RUNS.length+' events, newest first. Tap one to see its path.';$('wfl').innerHTML=RUNS.map(s=>row(s,max)).join('')}}
function panel(id){const n=NODE[id],p=$('wfp'),path=ev?ev.path:[],k=ev?RUNS.indexOf(ev):-1,open=[...p.querySelectorAll('details')].filter(d=>d.open).map(d=>d.dataset.k),here=path.filter(s=>s.node===id),btn=(a,l,t,off)=>'<button type="button" data-go="'+a+'" aria-label="'+l+'" title="'+l+'"'+(off?' disabled':'')+'>'+t+'</button>';
 let h='';
 if(ev){h='<div class="nav">'+btn('older','Event before','⏮',k===RUNS.length-1)+'<div><b>'+esc(title(ev.event))+'</b><span>'+(ev.t==null?'':'world '+fmt(ev.t)+' s · ')+'ran '+dur(ev.ms)+(ev.wait?' · waited '+dur(ev.wait):'')+'</span></div>'+btn('newer','Event after','⏭',k===0)+'</div>'+
   '<div class="nav">'+btn('back','Step before','←',at===0&&!node)+'<div aria-live="polite"><b>'+esc(n.label)+'</b><span>'+(here.length?'step '+(path.indexOf(here.includes(path[at])?path[at]:here[0])+1)+' of '+path.length:'not reached by this event')+'</span></div>'+btn('on','Step after','→',at===path.length-1&&!node)+'</div>'}
 else h=(RUNS.length?'<p class="muted">No logged event by this time. Move the slider on, or tap an event below.</p>':'')+(n?'<p><b>'+esc(n.label)+'</b></p>':'<p class="muted">Tap a step to see what it does.</p>');
 if(n){h+='<p>'+esc(n.how)+(n.note?' <span class="muted">'+esc(n.note)+'</span>':'')+(n.group?' <span class="muted">Done by: '+esc(n.group)+'.</span>':'')+'</p>';
  for(const s of here){const w=waits(ev,s);h+='<p class="stop">'+(s.error?'⚠ It broke off here ('+esc(s.error)+'). ':'')+(s.at?(s.ms>=.5||!w.length?'Took '+dur(s.ms)+'. ':'')+esc(w.join(' ')):'Passed through; no time is logged for it.')+'</p>'+(s.why?'<p>Why asked: '+esc(reasons(s.why))+'.</p>':'')}
  const spans=here.flatMap(s=>flat(ev,s)),top=spans.filter(x=>!spans.some(y=>y!==x&&(y.kids||[]).includes(x)));
  h+='<div class="more2">';
  if(ev&&ev.next&&here.includes(path[path.length-1]))h+='<details data-k="next"><summary>'+ev.next.length+' check-in'+(ev.next.length===1?'':'s')+' scheduled by this event</summary><div>'+ev.next.map(([a,t])=>'<div class="ln"><span>'+esc(title(a))+'</span><b>world '+fmt(t)+' s</b></div>').join('')+'</div></details>';
  if(top.length)h+='<details data-k="ran"><summary>What ran here</summary><div>'+top.map(x=>spanHtml(x,Math.max(1,...top.map(q=>q.ms||0)))).join('')+'</div></details>';
  const all=through(id);if(RUNS.length)h+='<details data-k="all"><summary>'+all.length+' of '+RUNS.length+' events passed here</summary><div>'+(open.includes('all')?all.map(s=>row(s,longest())).join(''):'')+'</div></details>';h+='</div>'}
 p.innerHTML=h;for(const d of p.querySelectorAll('details')){d.open=open.includes(d.dataset.k)}}
// The step in view, clear of the top bar and the panel.
const reveal=()=>{document.documentElement.style.setProperty('--wfp',innerWidth<900?$('wfp').offsetHeight+'px':'0px');const b=$('wfg').querySelector('[aria-pressed=true]');if(b)b.scrollIntoView({block:'nearest'})};
function choose(s,k=null){ev=s;node=null;const i=s.path.findIndex(p=>(p.wait||[]).some(w=>w[1]==null));at=k??(i<0?0:i);  // a paused event opens where it waits
 if(s.t!=null){stop();seen=null;setT(s.t)}seen=T;paint();reveal()}
function step(d){const p=ev.path;if(node){node=null}else at+=d;
 at=Math.max(0,Math.min(p.length-1,at));paint();reveal()}
const go={older:()=>choose(RUNS[RUNS.indexOf(ev)+1]),newer:()=>choose(RUNS[RUNS.indexOf(ev)-1]),back:()=>step(-1),on:()=>step(1)};
box.addEventListener('click',e=>{const r=e.target.closest('[data-run]'),n=e.target.closest('[data-n]'),g=e.target.closest('[data-go]');
 if(r){for(const d of $('wfp').querySelectorAll('details'))d.open=false;choose(RUNS[r.dataset.run]);const c=$('wfg').querySelector('[aria-pressed=true]');if(c)c.focus({preventScroll:true})}
 else if(n){const i=ev?ev.path.findIndex(p=>p.node===n.dataset.n):-1;if(i<0)node=n.dataset.n;else{node=null;at=i}paint();reveal()}
 else if(g){go[g.dataset.go]();const b=$('wfp').querySelector('[data-go="'+g.dataset.go+'"]');(b.disabled?$('wfp').querySelector('[data-go]:not(:disabled)')||b:b).focus({preventScroll:true})}});
box.addEventListener('toggle',e=>{const d=e.target;if(d.dataset&&d.dataset.k==='all'&&d.open&&!d.querySelector('.wfe'))d.lastElementChild.innerHTML=through(node||ev&&ev.path[at].node).map(s=>row(s,longest())).join('')},true);
box.addEventListener('keydown',e=>{const d={ArrowRight:'on',ArrowLeft:'back'}[e.key];if(!d||!ev||!e.target.closest('#wfv'))return;e.preventDefault();step(d==='on'?1:-1);
 if(!e.target.closest('#wfp')||!document.activeElement.isConnected||document.activeElement===document.body)$('wfg').querySelector('[aria-pressed=true]').focus({preventScroll:true})});
// The slider picks the last event by its time.
listeners.push(()=>{if(tab!=='workflow')hid=true});
return ()=>{if(!box.firstChild)build();const opened=jump&&(hid||T===seen);hid=false;follow();if(opened&&ev&&at>0)reveal()};
function follow(){if(T===seen){if(drawn!==$('wfg').clientWidth)layout();return}
 if(seen===null&&ev&&ev.t!=null&&Math.abs(ev.t-T)<1e-4)return;  // set by choose, which paints
 const s=RUNS.find(s=>s.t!=null&&s.t<=T+1e-4)||null,first=seen===null;seen=T;if(s===ev&&!first){const l=$('wfl');if(l)for(const b of l.children)b.classList.toggle('later',RUNS[b.dataset.run].t>T+1e-4);return}
 ev=s;node=null;const i=s?s.path.findIndex(p=>(p.wait||[]).some(w=>w[1]==null)):0;at=Math.max(0,i);paint()}})();

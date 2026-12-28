const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();
await Promise.all([[1000,1000],[390,844]].map(async([w,h])=>{const p=await b.newPage({viewport:{width:w,height:h}});const e=[];p.on('pageerror',x=>e.push(x.message));p.on('console',m=>m.type()==='error'&&e.push(m.text()));
await p.goto('file://'+process.argv[2]);await p.waitForTimeout(2000);
for(let i=0,n=await p.locator('#tabs > button').count();i<n;i++){const tab=p.locator('#tabs > button').nth(i),n=await tab.textContent();await tab.click({timeout:5000});await p.waitForTimeout(900);await p.screenshot({path:`cm_${w}_${i}.png`});
console.log(w,n,await p.$$eval('.chip',c=>c.filter(x=>x.offsetParent).slice(0,7).map(x=>x.textContent)),'overflow',await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth))}
console.log(w,'errors',e)}));await b.close()})()

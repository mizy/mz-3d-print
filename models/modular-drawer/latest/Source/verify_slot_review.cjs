const {chromium}=require(process.env.PLAYWRIGHT_PATH||'playwright');
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(process.argv[2]),url=pathToFileURL(path.join(root,'index.html')).href,
 sum=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const expected={assembly:6,two_bay:11,side:1,front:1,rear:1,paddle:1};
(async()=>{const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,headless:true,args:['--enable-unsafe-webgpu',...(process.env.CAD_SOFTWARE_GPU?['--use-angle=swiftshader','--enable-unsafe-swiftshader']:[])]});
try{
 const p=await browser.newPage({viewport:{width:1440,height:940}}),errs=[],net=[];
 p.on('pageerror',e=>errs.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))net.push(r.url())});
 await p.route(/^https?:\/\//,r=>r.abort());
 await p.goto(url);
 const d=JSON.parse(await p.locator('#cad-data').textContent());
 const counts=expected;
 const modelKeys=Object.keys(counts);
 assert.deepEqual(Object.keys(d.parts),modelKeys);
 const hashes=[...Object.values(d.parts),...Object.values(d.print??{})];
 assert.equal(await p.locator('#filelist a').count(),hashes.length);
 for(const v of hashes)assert.equal(sum(path.join(root,v.href)),v.sha256);
 for(const s of await p.locator('a[href]').evaluateAll(links=>links.map(a=>a.getAttribute('href')))){
  if(s.startsWith('#'))assert(await p.locator(s).count(),s);
  else assert(fs.existsSync(path.join(root,s)),s);
 }
 assert.equal(await p.locator('#upper-print,#upper-sheets,#strength,#kuromi').count(),0);
 
 assert.equal(await p.locator('#sources a[href$=".3mf"]').count(),0);
 assert.match(await p.locator('#print').innerText(),/不对应本版/);
 const cv=p.locator('#scene'),visible=async n=>p.waitForFunction(n=>document.querySelector('#scene').dataset.visibleParts===n,String(n),{timeout:50000});
 await visible(6); assert.equal(await p.locator('#part').inputValue(),'assembly');
 assert.equal(await cv.getAttribute('data-renderer'),'webgpu');assert(await p.locator('#navCube .cube-region').count()>10);
 await p.waitForFunction(()=>document.querySelector('#scene').dataset.displayMode==='edges'&&Number(document.querySelector('#scene').dataset.edgeMeshes)>0);
 assert.deepEqual(await p.locator('#part option').evaluateAll(o=>o.map(x=>x.value)),modelKeys);
 for(const id of modelKeys){
  await p.locator('#part').selectOption(id);
  await p.waitForFunction(h=>document.querySelector('#view-file a')?.getAttribute('href')===h,d.parts[id].href);
  await visible(counts[id]);
 }
 await p.locator('#part').selectOption('rear');
 await p.waitForFunction(h=>document.querySelector('#view-file a')?.getAttribute('href')===h,d.parts.rear.href);await visible(1);
 await p.locator('button[data-camera="back"]').click();
 await cv.scrollIntoViewIfNeeded();await p.waitForTimeout(450);
 const r=await cv.boundingBox();let hit=false;
 for(const [fx,fy] of [[.5,.5],...[.6,.4,.55,.45,.65,.35,.7,.3].flatMap(y=>[.5,.4,.6,.35,.65,.3,.7].map(x=>[x,y]))]){
  const xy=[r.x+r.width*fx,r.y+r.height*fy];await p.mouse.move(...xy);await p.waitForTimeout(100);
  if(!await cv.getAttribute('data-hovered-part'))continue;
  await p.mouse.click(...xy);await p.waitForFunction(()=>document.querySelector('#scene').dataset.selectedPart==='0');
  await p.mouse.click(...xy,{button:'right'});await p.getByRole('menuitem',{name:'隐藏此部件'}).waitFor({timeout:6000});
  await p.keyboard.press('Escape');hit=true;break;
 }
 assert(hit,'rear face not selectable');
 for(const b of await p.locator('button[data-show]').all()){
  const id=await b.getAttribute('data-show');await b.click();
  await p.waitForFunction(h=>document.querySelector('#view-file a')?.getAttribute('href')===h,d.parts[id].href);
  await visible(counts[id]);
 }
 assert.doesNotMatch(await p.locator('main').innerText(),/试验记录|WebGPU|mz-3d-viewer/);
 assert.equal(await p.locator('#styles').count(),0);
 let viewCount=0;
 const axes={side:[1,2],side_top:[1,0],front:[0,2],rear_end:[0,2],top:[0,1]};
 assert.equal(d.panels.length,4);
 for(const part of d.panels){
  const el=p.locator('#sheet-'+part.id);
  assert.equal(await el.locator('svg').count(),part.views.length);
  assert.equal(await el.locator('svg').evaluateAll(e=>new Set(e.map(x=>x.dataset.mmScale)).size),1);
  assert.equal(await el.locator('.anchor-label').count(),part.anchor.length);
  for(const v of part.views){axes[v.key].forEach((a,i)=>assert(Math.abs(v.extent[i]-part.extent[a])<.00002));assert(v.layers[0].length);viewCount++}
 }
 assert.equal(viewCount,14);
 await p.locator('#hidden').uncheck();assert(await p.locator('#sheets').evaluate(x=>x.classList.contains('hide-hidden')));
 await p.setViewportSize({width:390,height:840});assert(await p.locator('main').evaluate(n=>n.scrollWidth<=n.clientWidth+3));
 assert.deepEqual(errs,[]);assert.deepEqual(net,[]);
 const fallback=await browser.newPage();
 await fallback.addInitScript(()=>Object.defineProperty(navigator,'gpu',{configurable:true,value:undefined}));
 await fallback.goto(url);assert.equal(await fallback.locator('#sheets .sheet').count(),4);
 console.log('PASS',modelKeys.length,'models,',viewCount,'equal-scale STEP projections, exact downloads, offline WebGPU/fallback, hover/select/context menu, NavCube and mobile.');
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1});

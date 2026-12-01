const {chromium}=require(process.env.PLAYWRIGHT_PATH||'playwright');
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(process.argv[2]||'.');
const url=pathToFileURL(path.join(root,'index.html')).href;
(async()=>{const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,headless:true,args:['--enable-unsafe-webgpu',...(process.env.CAD_SOFTWARE_GPU?['--use-angle=swiftshader','--enable-unsafe-swiftshader']:[])]});
try{
 const p=await browser.newPage({viewport:{width:1440,height:940}}),errs=[],net=[];
 p.on('pageerror',e=>errs.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))net.push(r.url())});
 await p.route(/^https?:\/\//,r=>r.abort());
 await p.goto(url);const d=JSON.parse(await p.locator('#cad-data').textContent());
 assert.equal(d.groups.length,3);assert.equal(Object.keys(d.parts).length,6);
 for(const model of Object.values(d.parts)){
  const actual=crypto.createHash('sha256').update(fs.readFileSync(path.join(root,model.href))).digest('hex');
  assert.equal(actual,model.sha256);
 }
 assert.equal(await p.locator('#sheets svg').count(),3);
 const scene=p.locator('#scene');await p.waitForFunction(()=>document.querySelector('#scene').dataset.visibleParts==='1',null,{timeout:60000});
 assert.equal(await scene.getAttribute('data-renderer'),'webgpu');
 await p.waitForFunction(()=>document.querySelector('#scene').dataset.displayMode==='edges'&&Number(document.querySelector('#scene').dataset.edgeMeshes)>0);
 assert(await p.locator('#navCube .cube-region').count()>10);
 for(const [id,m] of Object.entries(d.parts)){
  await p.locator('#part').selectOption(id);
  await p.waitForFunction(h=>document.querySelector('#view-file a')?.getAttribute('href')===h,m.href);
  assert.equal(await p.locator('#sheets svg').evaluateAll(nodes=>new Set(nodes.map(x=>x.dataset.mmScale)).size),1);
  assert.equal(await p.locator('#sheets .leader').count(),m.href.includes('/Latest/')?3:0);
 }
 for(const h of await p.locator('a[href]').evaluateAll(links=>links.map(a=>a.getAttribute('href')))){
  if(h.startsWith('#'))assert(await p.locator(h).count(),h);
  else assert(fs.existsSync(path.join(root,h)),h);
 }
 assert.doesNotMatch(await p.locator('main').innerText(),/WebGPU|mz-3d-viewer|四偏心轮/);
 await p.setViewportSize({width:390,height:844});
 assert(await p.locator('main').evaluate(n=>n.scrollWidth<=n.clientWidth+3));
 assert.deepEqual(errs,[]);assert.deepEqual(net,[]);
 const no=await browser.newPage();await no.addInitScript(()=>Object.defineProperty(navigator,'gpu',{configurable:true,value:undefined}));await no.goto(url);
 assert.equal(await no.locator('#sheets svg').count(),3);
 console.log('PASS 6 checked STEP sources, offline model switching, projections and links, NavCube, mobile, and non-GPU fallback');
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1});

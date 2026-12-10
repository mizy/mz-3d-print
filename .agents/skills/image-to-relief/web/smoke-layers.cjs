/* Real browser edits and verifies the exact downloadable bytes, not a mock server. */
const {chromium}=require(process.env.PLAYWRIGHT_PATH||'playwright');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const origin=new URL(process.argv[3]||'http://127.0.0.1:8766').origin;
const digest=b=>crypto.createHash('sha256').update(b).digest('hex');

(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME,
    args:['--enable-unsafe-webgpu','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try{
    const page=await browser.newPage({viewport:{width:1250,height:990}});
    const errors=[];page.on('pageerror',e=>errors.push(e.message));
    await page.goto(origin);
    await page.locator('#file').setInputFiles(process.argv[2]);
    const [generated]=await Promise.all([page.waitForResponse(r=>r.url().includes('/predict?'),{timeout:120000}),
      page.getByRole('button',{name:'生成浮雕'}).click()]);
    assert.equal(generated.status(),201);
    const receipt=async() => {
      const stl=await page.locator('#download').getAttribute('href');
      assert.match(stl,/^\/result\/[0-9a-f]{32}\/relief\.stl$/);
      const key=stl.split('/')[2], root='/result/'+key+'/relief';
      return {stl,edit:'/edit/'+key,layers:root+'.layers.bin',qa:root+'.json',
              ...await page.request.get(origin+root+'.json').then(r=>r.json())};
    };
    await page.locator('#layer-editor').waitFor({state:'visible',timeout:75000});
    const first=await receipt();
    assert.equal(await page.locator('#viewer').getAttribute('data-mesh-loaded'),'true');
    const raw=await (await page.request.get(origin+first.layers)).body();
    const [w,h]=first.grid_xy;
    assert.equal(raw.length,w*h);
    const idx=Math.floor(h/2)*w+Math.floor(w/2);
    const source=raw[idx], newBand=source===7?0:7;
    await page.getByText('逐层查看与调整',{exact:true}).click();
    await page.locator('#layer-source').selectOption(String(source));
    await page.locator('#layer-dest').selectOption(String(newBand));
    await page.locator('#layer-tool').selectOption('brush');
    const tap=async()=> {
      const map=page.locator('#layer-map');
      await map.scrollIntoViewIfNeeded();
      const box=await map.boundingBox();
      await map.click({position:{x:box.width*.5,y:box.height*.5}});
    };
    await tap();
    const save=page.locator('#layer-save');
    assert(await save.isEnabled());
    assert.equal(await page.locator('#download').getAttribute('href'),first.stl);
    await page.locator('#layer-undo').click();
    assert(!(await save.isEnabled()));
    await tap();
    assert(await save.isEnabled(),'second brush mark changed draft');
    const [revised]=await Promise.all([page.waitForResponse(r=>r.url().endsWith(first.edit),{timeout:90000}),
      save.click()]);
    assert.equal(revised.status(),201);
    await page.waitForFunction(stl=>document.querySelector('#download').getAttribute('href')!==stl,first.stl);
    const second=await receipt();
    const [edited,bytes,report]=await Promise.all([
      page.request.get(origin+second.layers).then(r=>r.body()),
      page.request.get(origin+second.stl).then(r=>r.body()),
      page.request.get(origin+second.qa).then(r=>r.json())
    ]);
    assert.notEqual(first.sha256,second.sha256);
    assert.equal(second.sha256,digest(bytes));
    assert.equal(report.editing.original_sha256,first.sha256);
    assert.equal(report.editing.edited_samples_this_save,edited.reduce((n,v,i)=>n+Number(v!==raw[i]),0));
    assert.equal(edited[idx],newBand);
    assert.deepEqual(first.bounds_mm.slice(0,2),second.bounds_mm.slice(0,2));
    const bad=await page.request.post(origin+second.edit,{headers:{Origin:origin,'X-Relief-Local':'1'},data:Buffer.alloc(raw.length,8)});
    assert.equal(bad.status(),400);
    const foreign=await page.request.post(origin+second.edit,{headers:{Origin:'https://example.invalid','X-Relief-Local':'1'},data:edited});
    assert.equal(foreign.status(),403);
    await save.waitFor({state:'visible'});
    await page.waitForFunction(()=>!document.querySelector('#layer-reset').disabled);
    assert.equal(await page.locator('#viewer').getAttribute('data-mesh-loaded'),'true');
    await page.getByRole('button',{name:'恢复原始分层'}).click();
    assert(await save.isEnabled());
    const [restored]=await Promise.all([page.waitForResponse(r=>r.url().endsWith(second.edit),{timeout:90000}),save.click()]);
    assert.equal(restored.status(),201);
    await page.waitForFunction(stl=>document.querySelector('#download').getAttribute('href')!==stl,second.stl);
    const third=await receipt();
    assert.deepEqual(await page.request.get(origin+third.layers).then(r=>r.body()),raw);
    assert.deepEqual(third.bounds_mm,first.bounds_mm);
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({edited:report.editing.edited_samples_this_save,sha256:second.sha256,closed:report.closed_oriented_mesh}));
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

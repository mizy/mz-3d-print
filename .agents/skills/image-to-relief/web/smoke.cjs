/* Run against ./relief web, with an actual calibration PNG or user fixture. */
const {chromium} = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
async function main() {
  const fixture = process.argv[2];
  const origin = new URL(process.argv[3] || 'http://127.0.0.1:8766').origin;
  const browser = await chromium.launch({executablePath:process.env.CHROME,
    headless:true,args:['--enable-unsafe-webgpu','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const errors = [], external = [];
    const page = await browser.newPage({viewport:{width:1200,height:850}});
    page.on('pageerror', err => errors.push(err.message));
    page.on('console', msg => { if(msg.type()==='error' && /shader|WGSL|WebGPU|pipeline|TSL/i.test(msg.text())) errors.push(msg.text()); });
    await page.route('**/*',route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      external.push(route.request().url()); return route.abort();
    });
    await page.goto(origin);
    await page.locator('#file').setInputFiles(fixture);
    const [response] = await Promise.all([page.waitForResponse(r=>r.url().startsWith(origin+'/predict?')),
      page.getByRole('button',{name:'生成浮雕'}).click()]);
    assert.equal(response.status(),201);
    await page.waitForFunction(()=>document.querySelector('#viewer').dataset.meshLoaded==='true',{}, {timeout:30000});
    assert.equal(await page.locator('#viewer').getAttribute('data-renderer'),'webgpu');
    const stlPath = await page.locator('#download').getAttribute('href');
    const qaPath = await page.locator('#qa').getAttribute('href');
    const result = await (await page.request.get(origin + qaPath)).json();
    const fetched = await page.request.get(origin + stlPath);
    const bytes = await fetched.body();
    assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),result.sha256);
    assert.equal(bytes.length,84+50*bytes.readUInt32LE(80));
    assert.equal(bytes.readUInt32LE(80),result.triangles);
    const rejected=await page.request.post(origin+'/predict',{headers:{Origin:'https://example.invalid','X-Relief-Local':'1'},data:'test'});
    assert.equal(rejected.status(),403);
    assert.equal(await page.locator('#viewer').getAttribute('data-display-mode'),'height');
    assert(await page.locator('#height-legend').isVisible());
    assert.match(await page.locator('#height-high').innerText(), /mm$/);
    await page.locator('#fit').click();
    const captures = new Map();
    async function capture(mode) {
      await page.waitForFunction(m=>document.querySelector('#viewer').dataset.displayMode===m,mode);
      await page.waitForTimeout(180);
      const png = await page.locator('#viewer').screenshot({
        ...(process.env.RELIEF_SCREENSHOT ? {path:process.env.RELIEF_SCREENSHOT.replace(/(\.png)?$/, '-' + mode + '.png')} : {})});
      captures.set(mode, crypto.createHash('sha256').update(png).digest('hex'));
    }
    await capture('height');
    await page.getByRole('button',{name:'等高线',exact:true}).click();
    assert(await page.locator('#contour-legend').isVisible());
    assert(!(await page.locator('#height-legend').isVisible()));
    await capture('contour');
    await page.locator('#step').selectOption({index:0});
    assert.match(await page.locator('#step option:checked').innerText(),/mm/);
    await page.getByRole('button',{name:'实体',exact:true}).click();
    await capture('solid');
    const originalSolid = captures.get('solid');
    await page.getByRole('button',{name:'换光向',exact:true}).click();
    assert.equal(await page.locator('#relight').getAttribute('aria-pressed'),'true');
    await capture('solid');
    assert.notEqual(captures.get('solid'), originalSolid, 'opposed grazing light should change shading');
    await page.getByRole('button',{name:'线框',exact:true}).click();
    await capture('wireframe');
    assert.equal(new Set(captures.values()).size,4,'modes must render differently');
    await page.getByRole('button',{name:'斜视',exact:true}).click();
    await page.getByRole('button',{name:'正视',exact:true}).click();
    assert.equal(await page.locator('#download').getAttribute('href'),stlPath);
    const after=await page.request.get(origin+stlPath);
    assert.equal(crypto.createHash('sha256').update(await after.body()).digest('hex'),result.sha256);
    assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
    console.log(JSON.stringify({bounds_mm:result.bounds_mm,triangles:result.triangles,sha256:result.sha256,renderer:'mz-3d-viewer/WebGPU',externalRequests:external.length}));
  } finally { await browser.close(); }
}
main().catch(error=>{ console.error(error); process.exitCode=1; });

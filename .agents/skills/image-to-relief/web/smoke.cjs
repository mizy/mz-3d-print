/* Run against ./relief web, with an actual calibration PNG or user fixture. */
const {chromium} = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
async function main() {
  const fixture = process.argv[2];
  const origin = process.argv[3] || 'http://127.0.0.1:8766';
  const browser = await chromium.launch({executablePath:process.env.CHROME,
    headless:true,args:['--enable-unsafe-webgpu','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const errors = [], external = [];
    const page = await browser.newPage({viewport:{width:1200,height:850}});
    page.on('pageerror', err => errors.push(err.message));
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
    await page.locator('#fit').click();
    await page.locator('#edges').click();
    assert.equal(await page.locator('#edges').getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('#download').getAttribute('href'),stlPath);
    if (process.env.RELIEF_SCREENSHOT) await page.screenshot({path:process.env.RELIEF_SCREENSHOT});
    assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
    console.log(JSON.stringify({bounds_mm:result.bounds_mm,triangles:result.triangles,sha256:result.sha256,renderer:'mz-3d-viewer/WebGPU',externalRequests:external.length}));
  } finally { await browser.close(); }
}
main().catch(error=>{ console.error(error); process.exitCode=1; });

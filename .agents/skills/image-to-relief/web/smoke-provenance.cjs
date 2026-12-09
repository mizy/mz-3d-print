/* Real browser / real STL; mock prediction timing and failure, not the renderer.
   Arguments: first PNG, second PNG, second STL, second receipt, [origin]. */
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { basename } = require('node:path');
const { createHash } = require('node:crypto');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

async function main() {
  const [a, b, mesh, receipt, address] = process.argv.slice(2);
  const origin = new URL(address || 'http://127.0.0.1:8766').origin;
  const qa = JSON.parse(readFileSync(receipt));
  assert.equal(sha(readFileSync(b)), qa.input_sha256);
  assert.equal(sha(readFileSync(mesh)), qa.sha256);
  const png = readFileSync(b);
  const browser = await chromium.launch({ executablePath: process.env.CHROME, headless: true,
    args: ['--enable-unsafe-webgpu','--use-angle=swiftshader','--enable-unsafe-swiftshader'] });
  try {
    for (const fallback of [false, true]) {
      const page = await browser.newPage();
      try {
        const hashes = [], releases = [], errors = [];
        let count = 0;
        page.on('pageerror', error => errors.push(error.message));
        await page.addInitScript(() => {
          const revoke = URL.revokeObjectURL.bind(URL);
          window.revokedImages = [];
          URL.revokeObjectURL = url => { window.revokedImages.push(url); revoke(url); };
        });
        if (fallback) await page.route('**/viewer.js', route => route.abort());
        await page.route('**/predict?*', async route => {
          hashes.push(sha(route.request().postDataBuffer()));
          const n = ++count;
          if (n === 2) await new Promise(resolve => releases.push(resolve));
          if (n === 3) return route.fulfill({ status: 422, json: { error: '测试失败' } });
          const root = '/test-result/' + n;
          return route.fulfill({ status: 201, json: {
            stl: root + '/mesh.stl', height: root + '/height.png', preview: root + '/shade.png',
            qa: root + '/qa.json', bounds_mm: qa.bounds_mm, reference_z_mm: qa.native_mapping?.nominal_plane_z_mm ?? qa.base_mm
          } });
        });
        await page.route('**/test-result/**', route => {
          const path = new URL(route.request().url()).pathname;
          const name = path.split('/').pop();
          if (name === 'mesh.stl') return route.fulfill({ path: mesh, contentType: 'model/stl' });
          if (name === 'qa.json') return route.fulfill({ json: qa });
          return route.fulfill({ body: png, contentType: 'image/png' });
        });
        await page.goto(origin);
        const picker = page.locator('#file'), button = page.locator('#generate');
        const ready = () => page.waitForFunction(() => !document.querySelector('#generate').disabled);
        const noArtifacts = async () => {
          for (const id of ['download', 'height', 'qa']) {
            assert.equal(await page.locator('#' + id).getAttribute('href'), null);
          }
          assert(!(await page.locator('#comparison').isVisible()));
          assert(!(await page.locator('#viewer').isVisible()));
        };
        // First put a real, matching result on screen. A new submit must hide it.
        await picker.setInputFiles(b);
        await button.click();
        await ready();
        assert(await page.locator('#download').isVisible());
        const original = await page.locator('#source').getAttribute('src');
        await picker.setInputFiles(a);
        assert(await page.evaluate(url => window.revokedImages.includes(url), original));
        await button.click();
        await page.waitForFunction(() => document.querySelector('#generate').disabled);
        await noArtifacts();
        await picker.setInputFiles(b);
        for (let i = 0; i < 250 && !releases.length; ++i) await new Promise(r => setTimeout(r, 20));
        assert.equal(releases.length, 1, 'second request must be held before releasing');
        releases.pop()();
        await ready();
        await noArtifacts();
        assert.equal(await page.locator('#result-source').textContent(), '');
        await button.click();
        await ready();
        assert.match(await page.locator('#status').textContent(), /测试失败/);
        await noArtifacts();
        await button.click();
        await ready();
        assert.match(await page.locator('#result-source').textContent(), /浮雕实验模型/);
        assert((await page.locator('#result-source').textContent()).includes(basename(b)));
        assert.equal(await page.locator('#source').getAttribute('src'), await page.locator('#result-original').getAttribute('src'));
        assert.deepEqual(hashes, [qa.input_sha256, sha(readFileSync(a)), qa.input_sha256, qa.input_sha256]);
        assert.equal(await page.locator('#download').getAttribute('href'), '/test-result/4/mesh.stl');
        const delivered = await page.evaluate(async () => {
          const response = await fetch(document.querySelector('#download').href);
          const hash = await crypto.subtle.digest('SHA-256', await response.arrayBuffer());
          return [...new Uint8Array(hash)].map(i => i.toString(16).padStart(2, '0')).join('');
        });
        assert.equal(delivered, qa.sha256);
        assert.equal(await page.locator('#viewer').getAttribute('data-mesh-loaded'), String(!fallback));
        if (!fallback) assert.equal(await page.locator('#viewer').getAttribute('data-renderer'), 'webgpu');
        assert.deepEqual(errors, []);
        console.log((fallback ? 'fallback' : 'WebGPU') + ': pending / new input / failure / retry / matching STL passed');
      } finally { await page.close(); }
    }
  } finally { await browser.close(); }
}
main().catch(error => { console.error(error); process.exitCode = 1; });

const byId = id => document.getElementById(id);
const form = byId('form'), file = byId('file'), canvas = byId('viewer');
const status = byId('status'), generate = byId('generate'), source = byId('source');
const fallback = byId('placeholder');
const modes = [...document.querySelectorAll('[data-mode]')];
const heightLegend = byId('height-legend'), contourLegend = byId('contour-legend'), step = byId('step');
let viewer, viewerLib, inputUrl, requestInFlight = false;
let mode = 'height', modeToken = 0, lightSign = 1;
const lightControls = byId('light-controls');
const number = x => Number(x.toFixed(3));
const signed = x => (number(x) > 0 ? '+' : '') + number(x) + ' mm';

function update(text, error=false) {
  status.textContent = text;
  status.dataset.error = error ? 'true' : 'false';
}
file.addEventListener('change', () => {
  if (inputUrl) URL.revokeObjectURL(inputUrl);
  source.hidden = !file.files.length;
  if (file.files.length) {
    inputUrl = URL.createObjectURL(file.files[0]);
    source.src = inputUrl;
  }
});
function setInspectionLabels(range) {
  byId('height-low').textContent = signed(range.lo);
  byId('height-high').textContent = signed(range.hi);
  step.replaceChildren();
  for (const interval of [range.step / 2, range.step, range.step * 2, range.step * 5]) {
    step.add(new Option(number(interval) + ' mm', interval, interval === range.step, interval === range.step));
  }
}
async function setMode(next) {
  if (requestInFlight && canvas.dataset.meshLoaded !== 'true') return;
  const token = ++modeToken;
  await viewerLib.reliefMode(viewer, next, Number(step.value), lightSign);
  if (token !== modeToken) return;
  mode = next;
  canvas.dataset.displayMode = next;
  for (const b of modes) b.setAttribute('aria-pressed', String(b.dataset.mode === mode));
  heightLegend.hidden = mode !== 'height';
  lightControls.hidden = mode !== 'solid';
  contourLegend.hidden = mode !== 'contour';
}
for (const b of modes) b.onclick = () => setMode(b.dataset.mode).catch(() => update('无法切换显示，请重新生成后再试。',true));
step.onchange = () => setMode(mode).catch(() => update('无法更新等高线间距。',true));
byId('relight').onclick = async () => {
  lightSign *= -1;
  try {
    await setMode('solid');
    byId('relight').setAttribute('aria-pressed',String(lightSign < 0));
  } catch {
    update('无法更新光向。',true);
  }
};
byId('front').onclick = () => viewer?.stage.setStandardView('front');
byId('tilt').onclick = () => viewer?.stage.setViewDirection([.45,-.65,1.7]);
byId('fit').onclick = () => viewer?.stage.fitToActive();

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (generate.disabled || !file.files.length) return;
  const image = file.files[0];
  if (image.size > 20 * 1024 * 1024) return update('图片大小应在 20 MB 以内。', true);
  const params = new URLSearchParams();
  for (const [key, val] of new FormData(form)) if (key !== 'file') params.set(key, val);
  requestInFlight = true;
  generate.disabled = true;
  generate.textContent = '正在预测…';
  update('正在本机预测高度和生成浮雕网格。');
  try {
    const res = await fetch('/predict?' + params, {method:'POST', headers:{'X-Relief-Local':'1'}, body:image});
    const result = await res.json();
    if (!res.ok) throw Error(result.error ?? '预测失败');
    for (const key of ['download','height','qa']) {
      byId(key).href = result[key === 'download' ? 'stl' : key];
      byId(key).hidden = false;
    }
    byId('comparison').hidden = false;
    byId('shade').src = result.preview;
    const line = result.bounds_mm.map(n => Number(n.toFixed(2))).join(' × ') + ' mm · 封闭网格';
    try {
      canvas.dataset.meshLoaded = 'false';
      byId('controls').hidden = true;
      heightLegend.hidden = true;
      contourLegend.hidden = true;
      lightControls.hidden = true;
      canvas.hidden = false;
      fallback.hidden = true;
      if (!viewer) {
        viewerLib = await import('/viewer.js');
        viewer = await viewerLib.createModelViewer(canvas,{edges:false,background:0xe8eade});
        viewer.stage.setGridVisible(false);
        viewer.stage.setProjection('orthographic');
      }
      const response = await fetch(result.stl);
      if (!response.ok) throw Error('STL unavailable');
      const stl = new File([await response.blob()], 'relief.stl', {type:'model/stl'});
      viewerLib.releaseReliefInspection(viewer);
      viewer.clear();
      await viewer.load(stl);
      let reference = result.reference_z_mm;
      if (!Number.isFinite(reference)) {
        const check = await fetch(result.qa);
        if (!check.ok) throw Error('Geometry receipt unavailable');
        const qa = await check.json();
        reference = qa.native_mapping?.nominal_plane_z_mm ?? qa.base_mm;
      }
      const range = viewerLib.prepareReliefInspection(viewer,reference);
      setInspectionLabels(range);
      viewer.stage.setStandardView('front',false);
      canvas.dataset.renderer = viewer.backend;
      requestInFlight = false;
      await setMode(mode);
      canvas.dataset.meshLoaded = 'true';
      byId('controls').hidden = false;
      const span = range.hi - range.lo;
      update(line + ' · 表面起伏 ' + number(span) + ' mm');
    } catch (error) {
      console.warn('Relief preview unavailable:', error);
      canvas.hidden = true;
      fallback.hidden = false;
      fallback.textContent = '此浏览器暂时无法显示 3D。STL 和对照图仍可下载。';
      byId('controls').hidden = true;
      heightLegend.hidden = true;
      contourLegend.hidden = true;
      lightControls.hidden = true;
      update(line);
    }
  } catch (error) {
    update(error.message || '生成失败，请重试。',true);
  } finally {
    requestInFlight = false;
    generate.textContent = '生成浮雕';
    generate.disabled = false;
  }
});

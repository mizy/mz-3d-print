import {bindLayerEditor} from '/layer-editor.js';
const byId = id => document.getElementById(id);
const form = byId('form'), file = byId('file'), canvas = byId('viewer');
const status = byId('status'), generate = byId('generate'), source = byId('source');
const fallback = byId('placeholder');
const modes = [...document.querySelectorAll('[data-mode]')];
const heightLegend = byId('height-legend'), contourLegend = byId('contour-legend'), step = byId('step');
let viewer, viewerLib, inputUrl, requestInFlight = false, selection = 0;
const resultSource = byId('result-source'), resultInput = byId('result-input');
const resultLinks = ['download', 'height', 'qa'];
let mode = 'height', modeToken = 0, lightSign = 1;
const lightControls = byId('light-controls'), zoom = byId('height-zoom');
const number = x => Number(x.toFixed(3));
const signed = x => (number(x) > 0 ? '+' : '') + number(x) + ' mm';

function update(text, error=false) {
  status.textContent = text;
  status.dataset.error = error ? 'true' : 'false';
}
function clearResult() {
  ++modeToken;
  editor.clear();
  for (const key of resultLinks) {
    byId(key).hidden = true;
    byId(key).removeAttribute('href');
  }
  for (const id of ['comparison', 'controls', 'height-legend', 'contour-legend', 'light-controls', 'viewer', 'result-input', 'level-scale', 'height-zoom-controls']) {
    byId(id).hidden = true;
  }
  byId('comparison').open = false;
  byId('shade').removeAttribute('src');
  byId('result-original').removeAttribute('src');
  resultSource.textContent = '';
  canvas.dataset.meshLoaded = 'false';
  zoom.value = canvas.dataset.heightScale = '1';
  fallback.hidden = false;
  fallback.textContent = file.files.length ? '生成后，在这里查看模型。' : '选图后，在这里查看模型。';
}
file.addEventListener('change', () => {
  ++selection;
  clearResult();
  if (inputUrl) URL.revokeObjectURL(inputUrl);
  source.removeAttribute('src');
  inputUrl = file.files.length ? URL.createObjectURL(file.files[0]) : undefined;
  source.hidden = !inputUrl;
  if (inputUrl) source.src = inputUrl;
  update(requestInFlight ? '上一张仍在处理，完成后可以生成新图片。' : '');
});
function setInspectionLabels(range) {
  byId('height-low').textContent = signed(range.lo);
  byId('height-high').textContent = signed(range.hi);
  step.replaceChildren();
  for (const interval of [range.step / 2, range.step, range.step * 2, range.step * 5]) {
    step.add(new Option(number(interval) + ' mm', interval, interval === range.step, interval === range.step));
  }
}
function setLevelScale(data) {
  if (!data) return;
  byId('level-gap').textContent = '每档 ' + number(data.step_mm) + ' mm · 浅灰为未使用档';
  byId('level-ticks').replaceChildren(...data.heights_mm.map((height,i) => {
    const item = document.createElement('li');
    item.style.setProperty('--level-hue', String(214 - 170*i/7));
    item.dataset.empty = String(data.samples_per_level[i] === 0);
    item.textContent = number(height);
    item.title = '第 ' + (i+1) + ' 档 · 距平底 ' + number(height) + ' mm';
    return item;
  }));
  byId('level-scale').hidden = false;
}
async function setMode(next) {
  if (!viewer || canvas.dataset.meshLoaded !== 'true') return;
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
zoom.onchange = async () => {
  if (!viewer || canvas.dataset.meshLoaded !== 'true') return;
  const factor = Number(zoom.value);
  try {
    const first = canvas.dataset.heightScale === '1' && factor > 1;
    viewerLib.setReliefHeightScale(viewer,factor);
    if (first) viewer.stage.setViewDirection([.45,-.65,1.7]);
    viewer.stage.fitToActive();
    await setMode(mode);
    canvas.dataset.heightScale = String(factor);
  } catch {
    update('无法放大预览，STL 不受影响。',true);
  }
};
byId('front').onclick = () => viewer?.stage.setStandardView('front');
byId('tilt').onclick = () => viewer?.stage.setViewDirection([.45,-.65,1.7]);
byId('fit').onclick = () => viewer?.stage.fitToActive();

async function renderResult(result,current) {
    for (const key of resultLinks) {
      byId(key).href = result[key === 'download' ? 'stl' : key];
      byId(key).hidden = false;
    }
    byId('comparison').hidden = false;
    byId('shade').src = result.preview;
    setLevelScale(result.height_levels);
    const line = result.bounds_mm.map(n => Number(n.toFixed(2))).join(' × ') + ' mm · 封闭网格';
    try {
      canvas.dataset.meshLoaded = 'false';
      byId('controls').hidden = true;
      heightLegend.hidden = true;
      contourLegend.hidden = true;
      lightControls.hidden = true;
      if (viewer) {
        viewerLib.releaseReliefInspection(viewer);
        viewer.clear();
      }
      canvas.hidden = false;
      fallback.hidden = true;
      if (!viewer) {
        viewerLib = await import('/viewer.js');
        viewer = await viewerLib.createModelViewer(canvas,{edges:false,background:0xe8eade});
        viewer.stage.setGridVisible(false);
        viewer.stage.setProjection('orthographic');
      }
      if (!current()) return;
      const response = await fetch(result.stl);
      if (!response.ok) throw Error('STL unavailable');
      const stl = new File([await response.blob()], 'relief.stl', {type:'model/stl'});
      if (!current()) return;
      await viewer.load(stl);
      if (!current()) return;
      let reference = result.reference_z_mm;
      if (!Number.isFinite(reference)) {
        const check = await fetch(result.qa);
        if (!check.ok) throw Error('Geometry receipt unavailable');
        const qa = await check.json();
        reference = qa.native_mapping?.nominal_plane_z_mm ?? qa.base_mm;
      }
      if (!current()) return;
      const range = viewerLib.prepareReliefInspection(viewer,reference,result.base_mm,result.height_levels?.step_mm);
      setInspectionLabels(range);
      zoom.value = canvas.dataset.heightScale = '1';
      viewer.stage.setStandardView('front',false);
      canvas.dataset.renderer = viewer.backend;
      canvas.dataset.meshLoaded = 'true';
      await setMode(mode);
      if (!current()) return;
      byId('controls').hidden = false;
      byId('height-zoom-controls').hidden = false;
      const span = range.hi - range.lo;
      update(line + ' · 表面起伏 ' + number(span) + ' mm');
    } catch (error) {
      if (!current()) return;
      canvas.dataset.meshLoaded = 'false';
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
}

const editor=bindLayerEditor(byId('layer-editor'), async result=>{
  const revision=selection;
  const current=()=>revision===selection;
  generate.disabled=true;
  requestInFlight=true;
  try {
    await renderResult(result,current);
  } finally {
    requestInFlight=false;
    generate.disabled=false;
  }
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (generate.disabled || !file.files.length) return;
  const image = file.files[0], revision = ++selection, originalUrl = inputUrl;
  const current = () => revision === selection;
  clearResult();
  if (image.size > 20 * 1024 * 1024) return update('图片大小应在 20 MB 以内。', true);
  const params = new URLSearchParams();
  for (const [key, val] of new FormData(form)) if (key !== 'file') params.set(key, val);
  const modelLabel = form.elements.model.selectedOptions[0].textContent.trim();
  requestInFlight = true;
  generate.disabled = true;
  generate.textContent = '正在预测…';
  update('正在本机预测高度和生成浮雕网格。');
  try {
    const res = await fetch('/predict?' + params, {method:'POST', headers:{'X-Relief-Local':'1'}, body:image});
    const result = await res.json();
    if (!current()) return;
    if (!res.ok) throw Error(result.error ?? '预测失败');
    resultSource.textContent = '本次输入：' + image.name + ' · ' + modelLabel;
    byId('result-original').src = originalUrl;
    resultInput.hidden = false;
    await renderResult(result,current);
    if (current()) await editor.load(result,current).catch(() =>
      update('STL 可下载，但未能载入分层编辑图。',true));
  } catch (error) {
    if (current()) update(error.message || '生成失败，请重试。',true);
  } finally {
    requestInFlight = false;
    generate.textContent = '生成浮雕';
    generate.disabled = false;
    if (!current()) update(file.files.length ? '可以生成新选的图片。' : '');
  }
});

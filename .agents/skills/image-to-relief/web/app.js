const byId = id => document.getElementById(id);
const form = byId('form'), file = byId('file'), canvas = byId('viewer');
const status = byId('status'), generate = byId('generate'), source = byId('source');
const fallback = byId('placeholder');
let viewer, inputUrl, edges = false;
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
byId('fit').onclick = () => viewer?.stage.fitToActive();
byId('edges').onclick = async () => {
  if (!viewer) return;
  edges = !edges;
  try { await viewer.stage.setDisplayStyle(edges ? 'edges' : 'solid'); }
  catch { edges = false; }
  byId('edges').setAttribute('aria-pressed', String(edges));
};
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (generate.disabled || !file.files.length) return;
  const image = file.files[0];
  if (image.size > 20 * 1024 * 1024) return update('图片大小应在 20 MB 以内。', true);
  const params = new URLSearchParams();
  for (const [key, val] of new FormData(form)) if (key !== 'file') params.set(key, val);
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
      canvas.hidden = false;
      fallback.hidden = true;
      if (!viewer) {
        const {createModelViewer} = await import('/viewer.js');
        viewer = await createModelViewer(canvas,{edges:false,background:0xe8eade});
        viewer.stage.setGridVisible(false);
        viewer.stage.setProjection('orthographic');
      }
      const response = await fetch(result.stl);
      if (!response.ok) throw Error('STL unavailable');
      const stl = new File([await response.blob()], 'relief.stl', {type:'model/stl'});
      viewer.clear();
      await viewer.load(stl);
      canvas.dataset.renderer = viewer.backend;
      canvas.dataset.meshLoaded = 'true';
      byId('controls').hidden = false;
      update(line);
    } catch {
      canvas.hidden = true;
      fallback.hidden = false;
      fallback.textContent = '此浏览器暂时无法显示 3D。STL 和对照图仍可下载。';
      byId('controls').hidden = true;
      update(line);
    }
  } catch (error) {
    update(error.message || '生成失败，请重试。',true);
  } finally {
    generate.textContent = '生成浮雕';
    generate.disabled = false;
  }
});

"""Render the offline project guide from the current frame STEP data."""
import gzip,hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]); src=Path(__file__).parent
approved=root/'Top-Drop-Review'
source=json.loads(gzip.decompress((approved/'QA'/'review-data.json.gz').read_bytes()))
labels={
 'frame':'单格骨架总装', 'two_bay':'双格骨架总装 · 共用中侧板',
 'side':'通用侧板', 'front':'前梁', 'rear':'后板',
 'paddle':'抽屉限位拨片', 'key':'实心燕尾键',
}
parts={}
for k,title in labels.items():
 p=source['parts'][k]
 f=approved/'STEP'/p['name']
 assert hashlib.sha256(f.read_bytes()).hexdigest()==p['sha256'],f
 parts['assembly' if k=='frame' else k]=dict(p,title=title,href='Top-Drop-Review/STEP/'+p['name'])
panels=[dict(p,title=labels[p['id']]) for p in source['panels'] if p['id'] in labels]
menu=[dict(id=k,mesh=k,title=title) for k,title in labels.items() if k!='frame']
frame_mf=root/'Print/Top_Drop_Single_Bay_Frame_P1S_PETG_UNSLICED.3mf'
print_data={'top_drop_frame':dict(title='单格骨架 3MF（12 件，不含抽屉）',href='Print/'+frame_mf.name,sha256=hashlib.sha256(frame_mf.read_bytes()).hexdigest())}
d=dict(parts=parts,panels=panels,trays=menu,print=print_data)
runtime=(src/'mz-viewer.runtime.js').read_text()
a='let r=[...i.panels,...i.trays??[],...i.handles??[]];for(let M of r)e.add(new Option(M.title+"\\uFF08\\u5355\\u4EF6\\uFF09",M.id));'
b='let r=i.trays??[];for(let M of r)e.add(new Option(M.title,M.id));'
assert runtime.count(a)==1
runtime=runtime.replace(a,b).replace('四偏心轮 · 关合总成','单格骨架总装')
# Keep viewer metadata and generic help out of the drawer review UI.
runtime=runtime.replace('+" mm \\xB7 mz-3d-viewer / "+a.backend.toUpperCase()','+" mm"')
runtime=runtime.replace('"\\u60AC\\u505C\\u9AD8\\u4EAE \\xB7 \\u5355\\u51FB\\u9009\\u4E2D \\xB7 \\u53F3\\u952E\\u64CD\\u4F5C"','""')
runtime=runtime.replace('t.dataset.error="true",t.textContent="3D \\u9700\\u8981\\u652F\\u6301 WebGPU \\u7684\\u6D4F\\u89C8\\u5668\\u548C\\u56FE\\u5F62\\u52A0\\u901F\\uFF1B\\u4E09\\u89C6\\u56FE\\u4E0E STEP \\u4ECD\\u7136\\u53EF\\u7528\\u3002"+(s instanceof Error?" "+s.message:"")','t.dataset.error="true",t.textContent="暂时无法显示 3D 模型，仍可查看三视图和 STEP。"')
template=(src/'slot-template.html').read_text()
out=template.replace('<!-- DATA_SLOT -->',json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')).replace('<!-- MZ_VIEWER_SLOT -->',runtime).replace('<!-- TOP_DROP_SLOT -->',(approved/'Source'/'review.inc').read_text())
assert all(x not in out for x in ('<!-- TOP_DROP_SLOT -->','<!-- DATA_SLOT -->','<!-- MZ_VIEWER_SLOT -->'))
(root/'index.html').write_text(out)
print('PASS',len(parts),'current models,',sum(len(p['views']) for p in panels),'orthographic views')

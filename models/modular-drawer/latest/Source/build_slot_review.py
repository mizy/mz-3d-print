"""Render the offline project guide from the current frame STEP data."""
import gzip,hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]); src=Path(__file__).parent
approved=root/'Integrated-Tenon'
source=json.loads(gzip.decompress((approved/'QA'/'review-data.json.gz').read_bytes()))
labels={
 'frame':'单格骨架总装', 'two_bay':'双格骨架总装 · 共用中侧板',
 'side':'通用侧板 · 双面槽', 'front':'前梁 · 一体榫', 'rear':'后板 · 一体榫',
 'paddle':'抽屉限位拨片',
}
parts={}
for k,title in labels.items():
 p=source['parts'][k]
 f=approved/'STEP'/p['name']
 assert hashlib.sha256(f.read_bytes()).hexdigest()==p['sha256'],f
 parts['assembly' if k=='frame' else k]=dict(p,title=title,href='Integrated-Tenon/STEP/'+p['name'])
panels=[dict(p,title=labels[p['id']]) for p in source['panels'] if p['id'] in labels]
menu=[dict(id=k,mesh=k,title=title) for k,title in labels.items() if k!='frame']
d=dict(parts=parts,panels=panels,trays=menu)
runtime=(src/'mz-viewer.runtime.js').read_text()
template=(src/'slot-template.html').read_text()
out=template.replace('<!-- DATA_SLOT -->',json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')).replace('<!-- MZ_VIEWER_SLOT -->',runtime).replace('<!-- TOP_DROP_SLOT -->',(approved/'Source'/'review.inc').read_text())
assert all(x not in out for x in ('<!-- TOP_DROP_SLOT -->','<!-- DATA_SLOT -->','<!-- MZ_VIEWER_SLOT -->'))
(root/'index.html').write_text(out)
print('PASS',len(parts),'current models,',sum(len(p['views']) for p in panels),'orthographic views')

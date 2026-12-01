"""Strict orthographic readback for the latest HTML review."""
import json,sys
from pathlib import Path
import FreeCAD as A,Part,TechDraw as T
from report_geometry import views,bbox,to_view
p=Path(sys.argv[1]);q=Part.read(str(p))
assert q.isValid() and len(q.Solids)==1
vs=views(q,['front','top','side'],include_tangent=True)
meta=json.loads(p.with_suffix('.json').read_text())
assert {v['key']:v['extent'] for v in vs}=={
 'front':[143.,86.],'top':[143.,231.4],'side':[231.4,86.]}
for target,desc,pt in (
 ('front','Hello Kitty 一体凸刻',(85.6,-1.4,55)),
 ('top','前面沿 Y 凸起 1.4 mm',(85.6,-1.4,55)),
 ('side','两侧围板高 74 mm',(0.48,112,74)),
 ('side','原后挡高 86 mm',(71.5,229.52,86)),
 ('side','无孔平底 2.8 mm',(71.5,115,2.8)),
):
 v=next(v for v in vs if v['key']==target)
 at=to_view(pt,v); assert all(-1e-5<=x<=u+1e-5 for x,u in zip(at,v['extent'])),(target,at,v['extent'])
 v.setdefault('lead',[]).append([desc,at])
out=p.with_name('hello-kitty-views.json');out.write_text(json.dumps(vs,ensure_ascii=False,separators=(',',':')))
print('PASS three orthographic projections from readback STEP, 143×86 / 143×231.4 / 231.4×86 mm; extent matches exact analytic transformed bounds.',flush=True)

"""Re-read STEP, check and produce one offline project review page."""
import sys, json, hashlib
from pathlib import Path
sys.path.insert(0,"/Applications/FreeCAD.app/Contents/Resources/lib")
import FreeCAD as A, Part
root=Path(__file__).resolve().parent.parent
repo=root.parents[2]
other=repo/'models/modular-drawer/latest/Source'
sys.path.insert(0,str(other))
from report_geometry import views,bbox,size,encode_solid
V=A.Vector
audit=json.loads((root/'QA/geometry.json').read_text())
parts={}
names={'B':'B｜双夔','D':'D｜三星堆 · 栖枝','BO':'B｜双夔菱锦 · 镂空','DO':'D｜三星堆栖枝鸟 · 镂空','BOset':'B｜镂空装配','DOset':'D｜镂空装配','divider':'通用挡片','Bset':'B｜装配参考','Dset':'D｜装配参考'}
qmap={}
for key in ('B','D','BO','DO','divider'):
 m=audit[key]; p=root/'STEP'/m['file']; q=Part.read(str(p))
 assert q.isValid() and len(q.Solids)==1 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
 qmap[key]=q
for k in ('B','D','BO','DO'):
 q=qmap[k]; plate=qmap['divider'].copy();plate.translate(V(0,audit['slot']['centers_y_mm'][2],0))
 assert q.common(plate).Volume<1e-7
 m=audit[k+'set']; p=root/'STEP'/m['file']; qset=Part.read(str(p))
 assert qset.isValid() and len(qset.Solids)==2 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
 expected=(q,plate)
 assert all(any(abs(s.Volume-e.Volume)<.002 and all(abs(a-b)<.012 for a,b in zip(bbox(s),bbox(e))) for s in qset.Solids) for e in expected)
 qmap[k+'set']=qset
sections=[]
def plot(v):
 w,h=v['extent']; scale=1.35; ox=43; oy=375
 def path(coords):
  return 'M'+'L'.join(f'{ox+x*scale:.3f} {oy-y*scale:.3f}' for x,y in coords)
 def dim(x,y,x1,y1,t,vertical=False):
  midx,midy=(x+x1)/2,(y+y1)/2
  rotate=f' transform="rotate(-90 {midx} {midy})"' if vertical else ''
  return f'<path d="M{x} {y} L{x1} {y1}" class="dim"/><text x="{midx}" y="{midy-4}" text-anchor="middle"{rotate}>{t:g}</text>'
 out='<svg viewBox="0 0 420 410" aria-label="'+v['title']+'">'
 for layer,edges in zip(('vis','hid'),v['layers']):
  for line in edges:
   if len(line)>1:out+=f'<path class="{layer}" d="{path(line)}"/>'
 for x,y,r in v['visible_full_circles']:
  out+=f'<circle class="vis" cx="{ox+x*scale}" cy="{oy-y*scale}" r="{r*scale}"/>'
 xr,yt=ox+w*scale,oy-h*scale
 out+=f'<path class="ext" d="M{ox} {oy}v18 M{xr} {oy}v18 M{ox} {oy}h-17 M{ox} {yt}h-17"/>'
 out+=dim(ox,oy+16,xr,oy+16,w)+dim(25,oy,25,yt,h,True)
 return out+'</svg>'
for k,q in qmap.items():
 m=audit[k];bb=bbox(q);ext=size(bb);center=[(bb[i]+bb[i+1])/2 for i in (0,2,4)]
 params=json.loads((root/'Source/parameters.json').read_text())
 def style(face):
  base=(113,132,91) if k.startswith('D') else (88,106,71) if k.startswith('B') else (159,154,130)
  # Tone-on-tone lighting aid only, keyed to actual geometry, not a printed color layer.
  c=face.CenterOfMass
  e=params['relief']
  added=max(0,e-c.y,abs(c.x)-(params['width']/2-e))
  lift=min(20,round(added/e*20)) if k!='divider' else 0
  return .12,tuple(v+lift for v in base)
 packets=[encode_solid(s,center,.02,.12,'drawer',style) for s in q.Solids]
 parts[k]=dict(name=m['file'],href='STEP/'+m['file'],nSolids=len(q.Solids),title=names[k],extent=ext,quantum=.02,meshes=packets)
 if k not in ('B','D','BO','DO','divider'):continue
 proj=views(q,('front','top','side'),include_tangent=True)
 for v in proj:
  expected={'front':[ext[0],ext[2]],'top':ext[:2],'side':ext[1:]}[v['key']]
  assert all(abs(a-b)<.012 for a,b in zip(v['extent'],expected)),(k,v['key'],expected,v['extent'])
 units=' / '.join(f'{x:g}' for x in ext)
 sections.append(f'<section><h2>{names[k]}</h2><p>真实 STEP 回读包络：{units} mm · <a href="STEP/{m["file"]}">下载 STEP</a></p><div class="views">'+
 ''.join(f'<figure><figcaption>{v["title"]} <small>{v["axes"]}</small></figcaption>{plot(v)}</figure>' for v in proj)+'</div></section>')
data={'parts':{'assembly':parts['B'],**{k:v for k,v in parts.items() if k!='B'}},'trays':[dict(id=k,mesh=k,title=names[k]) for k in ('D','BO','DO','divider','Bset','Dset','BOset','DOset')]}
model_info=''.join(sections)
runtime_file=other/'mz-viewer.runtime.js'
runtime_bytes=runtime_file.read_bytes()
viewer=json.loads((other/'mz-viewer-runtime.json').read_text())
assert viewer['library']=='@mizy/mz-3d-viewer' and hashlib.sha256(runtime_bytes).hexdigest()==viewer['sha256']
runtime=runtime_bytes.decode('utf-8')
p=root/'Source'/'review-template.html'
out=p.read_text().replace('/* INJECT DATA */',json.dumps(data,separators=(',',':'),ensure_ascii=False)).replace('/* INJECT VIEWER */',runtime).replace('<!-- INJECT VIEWS -->',model_info)
assert 'INJECT' not in p.read_text().replace('/* INJECT DATA */','').replace('/* INJECT VIEWER */','').replace('<!-- INJECT VIEWS -->','') and '<script' in out
(root/'index.html').write_text(out)
audit['review']={'projection':'FreeCAD TechDraw HLR from the delivered STEP, orthographic, common 1.35 px/mm','validated':['front','top','side'],'views_total':len(sections)*3,'assembly_step_solids_each':2}
(root/'QA'/'geometry.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

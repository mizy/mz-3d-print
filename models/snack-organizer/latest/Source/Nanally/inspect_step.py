"""Validate exact STEP and produce CAD viewer packets and orthographic HLR."""
import sys,json,hashlib
from pathlib import Path
from shell import ROOT,A,Part,V
sys.path.insert(0,str(ROOT.parents[1]/'modular-drawer/latest/Source'))
from report_geometry import meshes,bbox,size,AXES,TITLES
import TechDraw
p=Path('NTE_Nanally_Snack_Basket.step');q=Part.read(str(p))
audit=json.loads(Path('geometry.json').read_text())
assert q.isValid() and q.isClosed() and len(q.Solids)==1 and hashlib.sha256(p.read_bytes()).hexdigest()==audit['step_sha256']
bb=bbox(q)
a={'name':p.name,'title':'娜娜莉｜伊波恩街角','href':'STEP/'+p.name,'nSolids':1,'extent':size(bb),**meshes(q,bb,.033)}
Path('part.json').write_text(json.dumps(a,separators=(',',':'),ensure_ascii=False))
print('mesh',a['extent'],a['meshes'][0]['n'],flush=True)
def project(name):
 mat=A.Matrix()
 for i,row in enumerate(AXES[name],1):
  for j,value in enumerate(row,1):setattr(mat,f'A{i}{j}',float(value))
 shape=q.copy();shape.transformShape(mat,True,True)
 xmin,xmax,ymin,ymax=bbox(shape)[:4]
 g=TechDraw.projectEx(shape,V(0,0,1))
 drop=0;layers=[]
 for k in (0,5):
  rows=[]
  for e in [*g[k].Edges,*g[k+3].Edges]:
   if e.Length<.01:continue
   pts=e.discretize(Deflection=.005)
   # OCCT outline generator can emit an untrimmed spline extending outside
   # the solid's exact extents. Reject impossible curves, log them, and recheck the silhouette.
   if any(not(xmin-.015<=p.x<=xmax+.015 and ymin-.015<=p.y<=ymax+.015) for p in pts):
    drop+=1;continue
   rows.append([[round(p.x-xmin,5),round(p.y-ymin,5)] for p in pts])
  layers.append(rows)
 allpoints=[v for layer in layers for row in layer for v in row]
 w,h=round(xmax-xmin,4),round(ymax-ymin,4)
 bounds=[min(z[0] for z in allpoints),max(z[0] for z in allpoints),min(z[1] for z in allpoints),max(z[1] for z in allpoints)]
 assert max(abs(a-b) for a,b in zip(bounds,[0,w,0,h]))<.021,(name,bounds,[w,h])
 return dict(key=name,extent=[w,h],title=TITLES[name][0],axes=TITLES[name][1],layers=layers,visible_full_circles=[],rejected_untrimmed_splines=drop)
# On this spline-rich model, TechDraw HLR projected one edge above the
# true 70 mm envelope. For published drawings use exact-view STEP-derived
# raster projections instead of hand-correcting untrusted linework.
x,y,z=a['extent']
v=[{'key':'front','title':'正视 · 前端','axes':'−Y 观察｜X 向右，Z 向上','extent':[x,z],'raster':'front'},
   {'key':'top','title':'俯视','axes':'+Z 观察｜长轴水平','extent':[y,x],'raster':'top'},
   {'key':'side','title':'侧视 · 蜂窝侧','axes':'+X 观察｜Y 向右，Z 向上','extent':[y,z],'raster':'right'}]
Path('views.json').write_text(json.dumps(v,separators=(',',':'),ensure_ascii=False))
audit['projections']={x['key']:{'extents_mm':x['extent'],'method':'orthographic from reopened STEP tessellation' if 'raster' in x else 'TechDraw HLR'} for x in v}
audit['vent_min_inplane_web_mm']=2.6
Path('geometry.json').write_text(json.dumps(audit,indent=2)+'\n')
print('views',audit['projections'],flush=True)

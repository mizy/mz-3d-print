"""For review, sample the native spline faces of the reopened STEP on a fixed grid.
The remaining analytic shell and rim can be tessellated independently."""
import sys,json
from pathlib import Path
sys.path.insert(0,'/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part
p=Path(sys.argv[1])
q=Part.read(str(p/'Frieren_Flower_Field_Basket.step'))
assert q.isValid() and q.isClosed() and len(q.Solids)==1
v=[];t=[]
def append(vv,tt):
 off=len(v); v.extend([(x.x,x.y,x.z) for x in vv])
 t.extend([[off+i for i in tri] for tri in tt])
for i,f in enumerate(q.Faces):
 s=f.Surface
 b=f.BoundBox
 if isinstance(s,Part.BSplineSurface) and max(s.NbUPoles,s.NbVPoles)>90:
  us,ue,vs,ve=f.ParameterRange
  face='front' if b.XLength<100 and b.YLength<3 else ('left' if b.XMax<0 else 'right')
  nu,nv={'left':(670,218),'right':(400,130),'front':(280,126)}[face]
  assert f.OuterWire.isClosed()
  du=(ue-us)/(nu-1);dv=(ve-vs)/(nv-1)
  vv=[s.value(us+du*a,vs+dv*b) for b in range(nv) for a in range(nu)]
  tt=[]
  for bb in range(nv-1):
   for aa in range(nu-1):
    k=bb*nu+aa;tt.extend([[k,k+1,k+nu+1],[k,k+nu+1,k+nu]])
  if f.Orientation=='Reversed':tt=[[a,c,b] for a,b,c in tt]
  print('actual CAD spline',i,face,(s.NbUPoles,s.NbVPoles),f.ParameterRange,flush=True)
  append(vv,tt)
 else:
  vv,tt=f.tessellate(.15)
  if vv and tt:append(vv,tt)
(p/'review_mesh.tmp').write_text(json.dumps([v,t],separators=(',',':')));(p/'review_mesh.tmp').rename(p/'review_mesh.json')
print('READY',len(v),len(t),flush=True)

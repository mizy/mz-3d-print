"""@entry Create editable B-rep relief patches using clamped tensor-product splines."""
import sys,json,time,math
from pathlib import Path
sys.path.insert(0,'/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part
V=A.Vector
p=Path(sys.argv[1]); sys.path.insert(0,str(Path(sys.argv[2])/'Source'))
from step_units import ensure_mm
q=Part.read(str(p/'Frieren_Basket_Shell.step'))
def knots(n):
 count=n-2; k=[a/(count-1) for a in range(count)]; m=[4]+[1]*(count-2)+[4]
 expanded=[a for a,b in zip(k,m) for _ in range(b)]
 return k,m,[sum(expanded[i+1:i+4])/3 for i in range(n)]
def edge(a,b):return Part.makeLine(a,b)
def planar(ps):return Part.Face(Part.makePolygon(ps+[ps[0]]))
def plate(field,mapper):
 height=field["height"]; u,um,x=(field[k] for k in ("uKnots","uMult","uGreville")); v,vm,y=(field[k] for k in ("vKnots","vMult","vGreville"))
 s=Part.BSplineSurface()
 s.buildFromPolesMultsKnots([[mapper(a,b,height[i][j]+.015) for j,b in enumerate(y)] for i,a in enumerate(x)],um,vm,u,v,False,False,3,3)
 front=s.toShape()
 xy=[(0,0),(1,0),(1,1),(0,1)]
 fs=[mapper(a,b,.015) for a,b in xy]; bs=[mapper(a,b,-.19) for a,b in xy]
 sides=[planar([fs[i],fs[(i+1)%4],bs[(i+1)%4],bs[i]]) for i in range(4)]
 sol=Part.makeSolid(Part.makeShell([front,*sides,planar(bs)]))
 if sol.Volume<0:sol.reverse()
 assert sol.isValid() and sol.isClosed() and sol.Volume>0,(sol.isValid(),sol.isClosed(),sol.Volume)
 return sol
def pos(face,u,v,d):
 return {'left':lambda:V(-49.2-d,244.-u*237.,3.05+63.95*v),'right':lambda:V(49.2+d,7.+u*237.,3.05+63.95*v),'front':lambda:V(-43.4+86.8*u,.8-d,3.05+37.95*v)}[face]()
maps=json.loads((p/'freeform_maps.json').read_text())
for face in ('left','front','right'):
 a=plate(maps[face],lambda u,v,d:pos(face,u,v,d)); print(face,'plate valid',a.Volume,len(a.Faces),flush=True)
 start=time.time(); q=q.fuse(a).removeSplitter();print('fused',face,time.time()-start,q.Volume,len(q.Solids),q.isValid(),flush=True)
 assert len(q.Solids)==1 and q.isValid()
from corners import stems
for branch in stems():
 assert branch.common(q).Volume>0.5
 q=q.fuse(branch).removeSplitter()
 assert q.isValid() and len(q.Solids)==1
print('Both wraparound stems connected',q.Volume,flush=True)
base=Part.read(str(p/'Frieren_Basket_Shell.step'))
b=q.optimalBoundingBox(False,False)
bounds=[getattr(b,k+s) for k in 'XYZ' for s in ('Min','Max')]
assert max(abs(x-y) for x,y in zip(bounds,[-50,50,0,250,0,70]))<.015,bounds
audit={'front_title_removed':True,'facial_features':'piecewise vector surface levels with focused knot density','portrait_mm_per_source_pixel_xy':[.220,.220],'solid_count':len(q.Solids),'bounds_xyz_mm':bounds,'volume_mm3':q.Volume,'substrate_volume_mm3':base.Volume,
       'mouth_width_mm':49,'mouth_depth_mm':24,'slices_run':False,'actual_print_test':False}
out=p/'Frieren_Flower_Field_Basket.step';q.exportStep(str(out));raw=out.read_bytes()
old=b'LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT($,.METRE.)'
new=b'LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.)'
if old in raw and new not in raw:out.write_bytes(raw.replace(old,new))
rt=Part.read(str(out));assert rt.isValid() and len(rt.Solids)==1 and abs(q.Volume-rt.Volume)<.001*q.Volume

import hashlib
audit['step_sha256']=hashlib.sha256(out.read_bytes()).hexdigest()
audit['step_readback_volume_mm3']=rt.Volume
(p/'geometry.json').write_text(json.dumps(audit,indent=2)+'\n')
print('STEP verified',rt.Volume,flush=True)
v,t=q.tessellate(.080);(p/'actual_mesh.tmp').write_text(json.dumps([[(a.x,a.y,a.z) for a in v],t],separators=(',',':'))); (p/'actual_mesh.tmp').rename(p/'actual_mesh.json')
print('READY',len(v),len(t),flush=True)

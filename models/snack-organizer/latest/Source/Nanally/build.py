"""Signed 250×100×70mm basket with three shallow in-envelope B-rep relief fields."""
from pathlib import Path
import sys,json,hashlib,time
from shell import ROOT,Part,A,V,box,shape,valid,build
sys.path.insert(0,str(ROOT.parents[1]/'modular-drawer/latest/Source'))
from step_units import ensure_mm
q=build(); shellvol=q.Volume
def surf(f,mapper):
 u,um,x=(f[k] for k in ("uKnots","uMult","uGreville")); v,vm,y=(f[k] for k in ("vKnots","vMult","vGreville"))
 s=Part.BSplineSurface()
 s.buildFromPolesMultsKnots([[mapper(a,b,d+.015) for b,d in zip(y,f['height'][i])] for i,a in enumerate(x)],um,vm,u,v,False,False,3,3)
 a=[(0,0),(1,0),(1,1),(0,1)]
 t=[mapper(x,y,.015) for x,y in a]; b=[mapper(x,y,-.19) for x,y in a]
 def f(p):return Part.Face(Part.makePolygon([*p,p[0]]))
 q=Part.makeSolid(Part.makeShell([s.toShape(),f(b),*[f([t[i],t[(i+1)%4],b[(i+1)%4],b[i]]) for i in range(4)]]))
 if q.Volume<0:q.reverse()
 return valid(q)
def xy(k,u,v,d):
 if k=='left':return V(-49.2-d,243.-u*236.,3.4+63.6*v)
 if k=='front':return V(-41.+u*82.,.8-d,3.4+38.0*v)
 return V(49.2+d,7.+u*236.,3.4+63.6*v)
maps=json.loads(Path('maps.json').read_text())
for k in ['left','right','front']:
 st=time.monotonic();old=q.Volume
 a=surf(maps[k],lambda u,v,d:xy(k,u,v,d))
 q=valid(q.fuse(a).removeSplitter())
 print(k,len(q.Faces),q.Volume-old,'s',time.monotonic()-st,flush=True)
corner=[(3.2,0),(3.2,1.9),(0,5.1),(-3.2,1.9),(-3.2,-1.9),(0,-4.1),(3.2,-1.9)]
corner.pop(0)
holes=[]
for z,centers in [(57,[33,42,51]),(47,[37.5,46.5])]:
 for u in centers+[250-e for e in centers]:
  part=shape([(u+y,z+h) for y,h in corner],lambda y,h:V(47.8,y,h),V(2.8,0,0))
  vol=q.common(part).Volume
  assert 30<vol<75,(u,z,vol)
  holes.append((u,z,part))
before=q.Volume
q=valid(q.cut([v for _,_,v in holes]).removeSplitter())
print('vents',len(holes),before-q.Volume,flush=True)
out=Path('NTE_Nanally_Snack_Basket.step');q.exportStep(str(out));ensure_mm(out,q)
r=valid(Part.read(str(out))); assert abs(r.Volume-q.Volume)<.002*q.Volume
b=r.optimalBoundingBox(False,False);bb=[getattr(b,k+s) for k in "XYZ" for s in ("Min","Max")]
assert -52 < bb[0] < -50.35 and max(abs(v-w) for v,w in zip(bb[1:],[50,0,250,0,70]))<.025,bb
assert all(abs(r.common(p).Volume)<1e-5 for _,_,p in holes)
# Closed floor, unobstructed central opening and no opposite-side breakthrough.
assert r.common(box(-40,10,.5,80,230,1)).Volume>18399.9
assert r.common(box(-7,0,51,14,2.24,19)).Volume<.1
for y,z,_ in holes:
 assert r.common(box(-49.3,y-1,z-1,1.12,2,2)).Volume>3.5
q0=orig=Part.read(str(ROOT/'STEP/Frieren_Flower_Field_Basket.step'))
audit={'source':'Frieren 70 mm approved format; analytic shell reconstructed from reference section','step_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'solid_count':len(r.Solids),'bounds_xyz_mm':bb,'substrate_volume_mm3':shellvol,'volume_mm3':r.Volume,'prior_volume_mm3':orig.Volume,'mouth_width_mm':49,'mouth_drop_mm':24,'floor_mm':2.8,'nominal_straight_wall_mm':.96,'max_portrait_projection_mm':round(-49.2-bb[0],4),'body_footprint_mm':[250,100,70],'actual_max_width_mm':round(bb[1]-bb[0],4),'vents':[[y,z] for y,z,_ in holes],'vent_width_mm':6.4,'vent_roof_angle_deg_from_horizontal':45,'vent_min_nominal_vertical_web_mm':.8,'vent_roof_clearance_to_rim_mm':7.9,'slicing_performed':False,'physical_test':False}
Path('geometry.json').write_text(json.dumps(audit,indent=2)+'\n')
verts,tri=r.tessellate(.025)
Path('actual_mesh.json').write_text(json.dumps([[(p.x,p.y,p.z) for p in verts],tri],separators=(',',':')))
print('readback',r.Volume,bb,len(verts),len(tri),flush=True)

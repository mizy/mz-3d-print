from pathlib import Path
import FreeCAD as A, Part,sys,json
V=A.Vector
r=Part.read(sys.argv[1]).Solids
d=r[-1]; c=d.CenterOfMass
def box(a,b,c,x,y,z):return Part.makeBox(x-a,y-b,z-c,V(a,b,c))
def vol(a,b):
 p,q=a.BoundBox,b.BoundBox
 if any(min(getattr(p,k+'Max'),getattr(q,k+'Max'))-max(getattr(p,k+'Min'),getattr(q,k+'Min'))<1e-7 for k in 'XYZ'):return 0
 return a.common(b).Volume
slab=box(24,-140,83,172,246,107)
upper=[q.common(slab) for q in [*r[:2],*r[4:6]]]
# thin lines of contact and clearance against the upper frame; lower rail support from Y5.
rim=d.common(box(24,0,78,172,239,97))
out={'drawer_center_mm':[c.x,c.y,c.z],'volume_mm3':d.Volume,'mass_if_dense_petg_kg':d.Volume*1.27e-6,'forward_pivot_y_mm':5,'rows':[]}
for travel in [60,85,100,111]:
 line=[]
 for deg in [0,.25,.5,1,2,3,4,5,6,8,10,12,16,20]:
  q=rim.translated(V(0,-travel,0)); q.rotate(V(0,5,10),V(1,0,0),deg)
  volumes=[round(vol(q,b),6) for b in upper]
  line.append([deg,*volumes])
  if any(v>.0001 for v in volumes):break
 out['rows'].append({'travel_mm':travel,'center_to_support_mm':c.y-travel-5,'upper_intersection':line})
 print(out['rows'][-1],flush=True)
Path(sys.argv[2] if len(sys.argv)>2 else 'tipping.json').write_text(json.dumps(out,indent=2))

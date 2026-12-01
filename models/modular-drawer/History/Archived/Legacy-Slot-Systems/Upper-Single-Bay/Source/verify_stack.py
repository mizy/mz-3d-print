import sys,json
from pathlib import Path
import FreeCAD as A, Part
from collections import Counter
V=A.Vector
q,u=map(Path,sys.argv[1:3])
def get(p,n):return Part.read(str(p/(n+'.step'))).Solids
def bb(s):return s.optimalBoundingBox(False,False)
def c(a,b):
 x,y=a.BoundBox,b.BoundBox
 if any(min(getattr(x,k+'Max'),getattr(y,k+'Max'))-max(getattr(x,k+'Min'),getattr(y,k+'Min'))<1e-6 for k in 'XYZ'):return 0
 return a.common(b).Volume
def box(x,y,z,x1,y1,z1):return Part.makeBox(x1-x,y1-y,z1-z,V(x,y,z))
lower=get(q,'00_Two_Bay_Slot_Frame');floorlive=get(q,'00_Slot_Frame_Assembly')
# The latest floor-build bottom keeper has an unobstructed exit when placed on the lower row.
failure=max(c(floorlive[12].translated(V(0,0,95)),b) for b in lower)
left=get(u,'00_Slot_Frame_Assembly')
pitches=[]
for off in [0,154.7]:
 up=[s.translated(V(off,0,100)) for s in left]
 cases=[(i,j,c(a,b)) for i,a in enumerate(up) for j,b in enumerate(lower)]
 m=max(v for i,j,v in cases); assert m<.001,[x for x in cases if x[2]>.001]
 pitches.append(dict(offset=off,min_z=100,max_z=202.7,overlap_mm3=m))
# Bottom of every plain keeper is at the tall end of its pocket (top access).
for i in (12,13,14,15):
 b=bb(left[i]);assert abs(b.ZMax-9.66)<1e-5
for i in (16,17):assert abs(bb(left[i]).ZMax-99.86)<1e-5
# Independent read-back drop from directly above into the rear lower approach,
# then slide from 6 mm back in its trough; rear and two sides stay assembled.
for j in (8,9):
 key=left[j]
 obs=[s for i,s in enumerate(left) if i not in (j,j+6)]
 cases=[max(c(key.translated(V(0,-6,d)),s) for s in obs) for d in (0,.25,.5,1,1.5,2,3,5,7,10)]
 assert max(cases)<.001,cases
data=dict(lower_reference='current floor plan 35-solid STEP, not a physical scan',stack_pitch_mm=100,stack=pitches,
 former_bottom_keeper_direct_exit_collision_mm3=failure,keeper_maxz_local_mm=[bb(k).ZMax for k in left[12:]],
 parts=[dict(id=i+1,valid=s.isValid(),volume_mm3=s.Volume,shells=len(s.Shells),surface_types=dict(Counter(type(f.Surface).__name__ for f in s.Faces)),
 bounds_mm=[getattr(bb(s),z+a) for z in 'XYZ' for a in ('Min','Max')]) for i,s in enumerate(left)])
assert all(r['valid'] and r['shells']==1 for r in data['parts'])
print(json.dumps(data,indent=2))

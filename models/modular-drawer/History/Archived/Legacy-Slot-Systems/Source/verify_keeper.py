"""Read exported STEP; compare bearing cut, slabs, and sample tool access."""
from pathlib import Path
import sys,json
import FreeCAD as A, Part
from itertools import combinations
V=A.Vector
before,after=map(Path,sys.argv[1:3])
def obj(p,n):return Part.read(str(p/(n+'.step')))
def box(x,y,z,X,Y,Z):return Part.makeBox(X-x,Y-y,Z-z,V(x,y,z))
def ov(a,b):
 p,q=a.BoundBox,b.BoundBox
 if any(min(getattr(p,k+'Max'),getattr(q,k+'Max'))-max(getattr(p,k+'Min'),getattr(q,k+'Min'))<=1e-7 for k in 'XYZ'):return 0.
 return a.common(b).Volume
def diff(a,b):return max(a.cut(b).Volume,b.cut(a).Volume)
def bounds(q):
 b=q.optimalBoundingBox(False,False);return [getattr(b,k+e) for k in 'XYZ' for e in ('Min','Max')]
parts=['01_Universal_Side_Panel','02_Front_Beam','03_Rear_Board','04_Drawer_Stop_Paddle','05_Dovetail_Slide_Key','08_Hello_Kitty_Drawer']
r={}
legacy=box(0,0,1.49,200,250,98.51)
for n in parts:
 a,b=obj(before,n),obj(after,n)
 assert max(abs(i-j) for i,j in zip(bounds(a),bounds(b)))<.0001,n
 d=diff(a.common(legacy),b.common(legacy));assert d<.001,(n,d)
 r[n]=dict(delta_inside_mm3=d,volume_delta_mm3=b.Volume-a.Volume)
# Independent optical-operation space in two fully assembled adjacent bays
t=obj(after,'00_Two_Bay_Slot_Frame').Solids
rr=obj(after,'00_Closed_Assembly').Solids
assert max(ov(a,b) for a,b in combinations(t,2))<.001
t=t+rr[-1:]+[rr[-1].translated(V(154.7,0,0))]
def probe(x,y,z,dy,dz):
 return box(x+5.4,min(y+dy*3.23,y+dy*4.23),min(z-dz*7,z+dz*.85),x+6.39,max(y+dy*3.23,y+dy*4.23),max(z-dz*7,z+dz*.85))
q=[];stack=[];t0=rr[:4]
shelf=box(0,0,-12,400,250,0)
for x,y,z,dy,dz in [(28.95,5,0,1,1),(28.95,245,0,-1,1),(25.3,245,100,-1,-1)]:
 for off in (0,154.7):
  p=probe(x,y,z,dy,dz)
  for i,tool in enumerate([p,p.mirror(V(97.65,0,0),V(1,0,0))]):
   tool=tool.translated(V(off,0,0))
   forbidden=[(k,ov(tool,g)) for k,g in enumerate(t) if k not in (12,13,14,15,16,17,29,30,31,32,33,34)]
   m=max(v for _,v in forbidden); assert m<.001,(x,y,z,off,i,forbidden)
   q.append(dict(y=y,z=z,right=bool(i),bay_offset=off,rigid_tool_clearance_overlap_mm3=m))
   if not off and not i:
    if z==0:stack.append(dict(z=z,y=y,shelf_tool_overlap_mm3=ov(tool,shelf)))
    else:stack.append(dict(z=z,y=y,stack_tool_overlap_mm3=max(ov(tool,h.translated(V(0,0,100))) for h in t0)))
(Path(sys.argv[3])).write_text(json.dumps(dict(unchanged_core=r,tool_probes=q,known_restricted_access=stack),indent=2)+'\n')

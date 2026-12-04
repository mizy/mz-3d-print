"""Extract actual stock CAD mesh with four round corners, leaving the connection unchanged."""
from pathlib import Path
import sys,json,math
import FreeCAD, Part
from FreeCAD import Vector as V
latest,out=map(Path,sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
orig=latest/'Top-Cover/STEP/Repeating_Short_Slot_Top_Cover.step'
ref=latest/'Top-Cover/Patterns/Reference/Approved_ABC_Concepts.png'
W,D,H,R=154.3,240.,4.2,4.6
PITCH=154.7
def preparation():
 q=Part.read(str(orig));assert q.isValid() and len(q.Solids)==1
 q.rotate(V(),V(1,0,0),180)
 b=q.optimalBoundingBox(False,False);q.translate(V(-b.XMin,-b.YMin,-b.ZMin))
 sheet=Part.makeBox(W,D-2*R,H+2,V(0,R,-1)).fuse(Part.makeBox(W-2*R,D,H+2,V(R,0,-1)))
 for x in (R,W-R):
  for y in (R,D-R):
   sheet=sheet.fuse(Part.makeCylinder(R,H+2,V(x,y,-1)))
 q2=q.common(sheet.removeSplitter()).removeSplitter()
 assert q2.isValid() and len(q2.Solids)==1
 assert abs(q.Volume-q2.Volume-(4-math.pi)*R*R*H)<1e-5
 cut=q.cut(q2)
 assert len(cut.Solids)==4 and cut.isValid()
 for s in cut.Solids:
  bb=s.BoundBox;assert bb.XLength<R+1e-5 and bb.YLength<R+1e-5
 return q2

base=preparation()
v,f=base.tessellate(.025)
(out/'rounded_base_mesh.json').write_text(json.dumps(dict(v=[[p.x,p.y,p.z] for p in v],f=f)))
print('CAD corners verified; four isolated cuts, no socket changes')

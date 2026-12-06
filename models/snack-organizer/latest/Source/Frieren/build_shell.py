# @entry clean art from current signed 70 mm Rem shell; preserve print geometry
import sys,json
from pathlib import Path
sys.path.insert(0,'/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part
V=A.Vector
latest=Path(sys.argv[1]); out=Path(sys.argv[2])
sys.path.insert(0,str(latest/'Source'))
from step_units import ensure_mm
orig=Part.read(str(latest/'STEP/Rem_B_Snack_Bin.step'))
def bx(x,y,z,dx,dy,dz):return Part.makeBox(dx,dy,dz,V(x,y,z))
core=bx(-49.2,.8,2.799,98.4,249.8,68.3)
baseplate=bx(-51,-1,-.1,102,252,2.9)
clip=core.fuse(baseplate).removeSplitter()
q=orig.common(clip).removeSplitter()
assert q.isValid() and len(q.Solids)==1, (q.isValid(),len(q.Solids))
assert abs(orig.common(bx(-48,2.5,0,96,245,72)).Volume-q.common(bx(-48,2.5,0,96,245,72)).Volume)<.05
v,t=q.tessellate(.024)
(out/'shell.json').write_text(json.dumps([[(p.x,p.y,p.z) for p in v],t],separators=(',',':')))
q.exportStep(str(out/'Frieren_Basket_Shell.step'))
ensure_mm(out/'Frieren_Basket_Shell.step',q)
print(q.Volume,orig.Volume,len(v),len(t))

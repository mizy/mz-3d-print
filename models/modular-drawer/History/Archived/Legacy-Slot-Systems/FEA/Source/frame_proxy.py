from pathlib import Path
import sys
import FreeCAD as A, Part
from step_units import ensure_mm
V=A.Vector
def bridge(x,y,z,sy,sz):
 pp=[(-3.77,-.83),(-3.77,.83),(3.77,.83),(3.77,-.83)]
 p=[V(x+a,y+sy*3.85,z+sz*b) for a,b in pp]
 return Part.Face(Part.makePolygon(p+p[:1])).extrude(V(0,sy*1.50,0))
p=Part.read(sys.argv[1]).Solids[:4]
g=[bridge(xx,y,z,dz,sg) for x,y,z,dz,sg in [(28.95,5,5,1,1),(28.95,245,5,-1,1),(25.3,245,95,-1,-1)] for xx in (x,195.3-x)]
q=p[0].fuse(p[1:]+g,1e-6).removeSplitter()
assert q.isValid() and len(q.Solids)==1,(q.isValid(),len(q.Solids))
f=Path(sys.argv[2]);q.exportStep(str(f));ensure_mm(f,q)

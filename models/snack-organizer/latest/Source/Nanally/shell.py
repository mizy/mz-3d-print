"""Reconstruct the accepted 70 mm basket substrate before ornamenting."""
import sys
from pathlib import Path
sys.path.insert(0,'/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part
V=A.Vector
ROOT=Path.home()/'projects/mz-3d-print/models/snack-organizer/latest'
def box(x,y,z,dx,dy,dz): return Part.makeBox(dx,dy,dz,V(x,y,z))
def roundbox(x,y,z,w,l,h,r):
 q=box(x,y,z,w,l,h)
 return q.makeFillet(r,[e for e in q.Edges if e.BoundBox.ZLength>h*.99])
def shape(points,where,depth):
 pts=[where(*p) for p in points]
 return Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(depth)
def bez(ps):
 c=Part.BezierCurve(); c.setPoles(ps); return c.toShape()
def mouth():
 p=lambda x,z:V(x,-1,z)
 a,b=24.5,24.5*.46*.95
 pts=[p(-a,70),p(0,46),p(a,70),p(a,71),p(-a,71)]
 return Part.Face(Part.Wire([bez([pts[0],p(-.7*a,70),p(-b,46),pts[1]]),
 bez([pts[1],p(b,46),p(.7*a,70),pts[2]]),
 *[Part.makeLine(pts[i],pts[j]) for i,j in ((2,3),(3,4),(4,0))]])).extrude(V(0,6,0))
def valid(q):
 assert q.isValid() and len(q.Solids)==1 and q.isClosed()
 return q
def build():
 orig=Part.read(str(ROOT/'STEP/Frieren_Flower_Field_Basket.step'))
 b=roundbox(-50,0,0,100,250,2.8,5)
 a=roundbox(-49.2,.8,2.79,98.4,248.4,67.21,5)
 inner=roundbox(-48.24,2.24,2.8,96.48,246.0,64.35,4.04)
 lip=roundbox(-47.55,2.45,67.14,95.1,245.10,3.86,3.35)
 q=valid(b.fuse(a.cut(inner.fuse(lip))).removeSplitter())
 # Reuse the audited interior ribs and rear art from the source STEP, with
 # individual extraction domains not touching the original art on the other walls.
 rear=orig.common(box(-44.15,247.7,3,88.3,2.4,64.5)).removeSplitter()
 print('rear',rear.Volume,len(rear.Solids),flush=True)
 # Keep exact signature from the original through its separate face region.
 # Only remove material where the original rear wall is absent.
 if rear.Volume>4200:
  blank=box(-43,248.7,7,86,1.41,25)
  mark=blank.cut(rear)
  # signature cuts start at the actual rear plane (249.2), not 250.
  q=valid(q.cut(mark).removeSplitter())
 # Low-profile ribs on the two long walls and back; no internal divider grooves.
 profile=[(0,2.795),(2.24,8),(2.24,62),(0,67.15),(-.04,67.15),(-.04,2.795)]
 ribs=[]
 for s in [-1,1]:
  for y in [25,65,105,145,185,225]:
   ribs.append(shape(profile,lambda u,z:V(s*(48.24-u),y-.825,z),V(0,1.65,0)))
 for x in [-28,0,28]:
  ribs.append(shape(profile,lambda u,z:V(x-.825,248.24-u,z),V(1.65,0,0)))
 for x in [-32,0,32]:
  ribs.append(shape(profile,lambda u,z:V(x-.825,2.24+u,z),V(1.65,0,0)))
 q=valid(q.fuse(ribs).cut(mouth()).removeSplitter())
 sys.path.insert(0,str(ROOT/'Source/Frieren'))
 from rim import rim
 q=valid(q.fuse(rim()).removeSplitter())
 return q
if __name__=='__main__':
 q=build();q.exportBrep('base.brep')
 print('shell ready',q.Volume,len(q.Faces),flush=True)

"""Connect low floral stems across the two curved front corners."""
from math import sqrt
import FreeCAD as A,Part
V=A.Vector
def stems():
 r=4.92; cx=44.2; cy=5.8; z=6.2
 def linear(a,b):return Part.makeLine(a,b)
 def bez(a,b,c,d):
  f=Part.BezierCurve();f.setPoles([a,b,c,d]);return f.toShape()
 for side in [-1.,1.]:
  a=V(side*(cx+r),cy,z);mid=V(side*(cx+r/sqrt(2)),cy-r/sqrt(2),z);b=V(side*cx,cy-r,z)
  start=V(side*(cx+r-.46),19,8.2);end=V(side*33.5,cy-r+.47,6.7)
  w=Part.Wire([bez(start,V(start.x,14.3,8.2),V(a.x,10.1,z),a),
                Part.Arc(a,mid,b).toShape(),
                bez(b,V(side*40,b.y,z),V(side*36.2,end.y,6.7),end)])
  profile=Part.Wire([Part.makeCircle(.44,start,V(0,-1,0))])
  solid=w.makePipeShell([profile],True,False)
  assert solid.isValid() and solid.isClosed() and solid.Volume>0
  yield solid

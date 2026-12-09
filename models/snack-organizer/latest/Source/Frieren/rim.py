"""Shallow front bead follows the original 49 mm x 24 mm opening;
no change to the opening or outer envelope."""
import FreeCAD as A, Part
V=A.Vector
def rim():
 def vec(a):return V(a[0],.84,a[1]-.72)
 def edge(ps):
  c=Part.BezierCurve();c.setPoles([vec(p) for p in ps]);return c.toShape()
 a=24.5;b=a*.46*.95
 left=[(-a,70),(-.7*a,70),(-b,46),(0,46)]
 right=[(0,46),(b,46),(.7*a,70),(a,70)]
 start=(-42,70);end=(42,70)
 wire=Part.Wire([Part.makeLine(vec(start),vec(left[0])),edge(left),edge(right),Part.makeLine(vec(right[-1]),vec(end))])
 prof=Part.Wire([Part.makeCircle(.53,vec(start),V(1,0,0))])
 return wire.makePipeShell([prof],True,False)

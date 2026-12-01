from pathlib import Path
from itertools import combinations
import FreeCAD as A, Part,sys,json
V=A.Vector
root=Path(sys.argv[1]);step=root/'STEP'
f=Part.read(str(step/'00_Slot_Frame_Assembly.step')).Solids
two=Part.read(str(step/'00_Two_Bay_Slot_Frame.step')).Solids
assert len(f)==18 and len(two)==35
def mv(p,x=0,y=0,z=0):return p.translated(V(x,y,z))
def c(a,b):
 aa,bb=a.BoundBox,b.BoundBox
 if any(min(getattr(v,k+'Max') for v in (aa,bb))-max(getattr(v,k+'Min') for v in (aa,bb))<1e-7 for k in 'XYZ'):return 0
 return a.common(b).Volume
assert max(c(a,b) for a,b in combinations(two,2))<.001
fit=[]
for i,(x,y,z,dy,dz) in enumerate(((28.95,5,0,1,1),(28.95,245,0,-1,1),(25.3,245,100,-1,-1))):
 k,g=f[6+i*2],f[12+i*2]
 rest=[q for j,q in enumerate(f) if j!=12+i*2]
 withdrawal=[c(mv(k,y=-dy*.55),mv(g,z=-dz*zp)) for zp in (0,.14,.50,1.0,2.0,3.0,4.,4.3,4.7,5.)]
 gd=[max(c(mv(g,z=-dz*t),q) for q in rest) for t in (0,.14,.5,1.,2.,3.,4.,5.,6.)]
 assert min(withdrawal[:2])>.003 and max(gd)<.001,(i,withdrawal,gd)
 if dz==1:
  shelf=Part.makeBox(360,255,10,V(5,0,-10))
  assert c(g,shelf)<.001 and c(mv(g,z=-.14),shelf)<.001 and c(mv(g,z=-.20),shelf)>.02,i
 fit.append(dict(q=['front','rear lower','rear upper'][i],center=[x,y,z],straight_withdrawal_samples_mm3=gd,
 key_pull_when_keeper_shifted_mm3=withdrawal))
print(json.dumps(fit,indent=2))

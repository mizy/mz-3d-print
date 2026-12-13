"""Sample the real exterior B-spline from the exact exported STEP."""
import sys,json,hashlib
from pathlib import Path
from shell import Part
p=Path('NTE_Nanally_Snack_Basket.step'); audit=json.loads(Path('geometry.json').read_text())
assert hashlib.sha256(p.read_bytes()).hexdigest()==audit['step_sha256']
r=Part.read(str(p));assert len(r.Solids)==1 and r.isValid() and r.isClosed()
surfs=[f for f in r.Faces if isinstance(f.Surface,Part.BSplineSurface) and f.Area>10000 and f.CenterOfMass.x< -46 and f.BoundBox.YLength>225]
assert len(surfs)==1,len(surfs)
f=surfs[0];lo,hi,bot,top=f.ParameterRange;c=f.Surface
a=c.value(lo,bot);b=c.value(hi,bot);d=c.value(lo,top)
D=63.6*670/187
assert abs(abs(b.y-a.y)-D)<.001 and abs(abs(d.z-a.z)-63.6)<.001,(a,b,d)
W,H=670,187
def at(u,v):
 # Images run left to right along negative Y and top to bottom along negative Z.
 if b.y>a.y:u=1-u
 if d.z>a.z:v=1-v
 return round(-49.2-c.value(lo+u*(hi-lo),bot+v*(top-bot)).x,5)
rows=[[at(x/(W-1),y/(H-1)) for x in range(W)] for y in range(H)]
Path('step-height.json').write_text(json.dumps(rows,separators=(',',':')))
print('verified', [('min',min(map(min,rows))),('max',max(map(max,rows)))],flush=True)

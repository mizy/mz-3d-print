"""Read back released drawer and retained universal guide geometry through sampled travel/offsets."""
import sys,json
from pathlib import Path
import FreeCAD as A,Part
V=A.Vector
root=Path(sys.argv[1]); drawer=Path(sys.argv[2])
base=Part.read(str(root))
raw=Part.read(str(drawer)).Solids[0]
basket=raw.translated(V(26.15,8,10))
walls=base.Solids[:2]
assert len(walls)==2 and max(s.BoundBox.XLength for s in walls)<30
eps=1e-6
def topfaces(s,z):
    return [f for f in s.Faces if isinstance(f.Surface,Part.Plane) and abs(f.CenterOfMass.z-z)<eps and f.BoundBox.ZLength<eps]
bottom=topfaces(basket,10)
tops=[topfaces(s,10) for s in walls]
assert bottom and all(tops)
def guide(dx,dy):
    o=basket.translated(V(dx,dy,0))
    b=box=o.BoundBox
    contacts=[]
    for wall,roof in zip(walls,tops):
        g=wall.BoundBox
        v=0.0 if not b.intersect(g) else o.common(wall).Volume
        area=sum(f.translated(V(dx,dy,0)).common(t).Area for f in bottom for t in roof)
        contacts += [[round(v,8),round(area,4)]]
    return contacts
gaps=[0,-.50,.50,-.85,.85]
travels=[0,-1,-5,-15,-30,-60,-90,-110]
samples=[]
for dy in travels:
    for dx in gaps:
        gt=guide(dx,dy); assert all(overlap<.001 and support>0 for overlap,support in gt),(dx,dy,gt)
        samples.append([dx,dy,*gt])
out=dict(guide_width_mm=144.7,body_width_mm=143.,travel_x_offsets_mm=gaps,travel_y_offsets_mm=travels,samples=samples,
    scope="Retained side plates only, exclude front/rear/paddles; shim/print fit not estimated. Coincident support areas in mm² and overlap volumes in mm³.")
drawer.with_name('hello-kitty-rail-fit.json').write_text(json.dumps(out,indent=2)+'\n')
print('PASS',len(samples),'poses from exact STEP; closed X0 rail support mm²',samples[0][2:],'min support mm²',min(min(a[1] for a in r[2:]) for r in samples),flush=True)

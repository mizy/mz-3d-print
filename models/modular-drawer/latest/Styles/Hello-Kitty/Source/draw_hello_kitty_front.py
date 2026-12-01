"""Review-only front preview drawn from the actual STEP's projected edges and face elevations."""
import json,sys
from pathlib import Path
import FreeCAD,Part
from PIL import Image,ImageDraw
p=Path(sys.argv[1])
q=Part.read(str(p))
view=json.loads(p.with_name('hello-kitty-views.json').read_text())[0]
assert view['key']=='front'
a=11; sx=1573; sy=946
im=Image.new('RGB',(sx+80,sy+80),'#e4edf2');d=ImageDraw.Draw(im)
def xy(x,z):return (40+x*a,40+sy-z*a)
f=[f for f in q.Faces if isinstance(f.Surface,Part.Plane) and f.BoundBox.YLength<1e-6 and f.CenterOfMass.y<1e-8]
layer={0.0:'#d6e3ef',-.72:'#fffdf8',-1.05:'#3b3645',-1.14:'#38333e',-1.02:'#f5c44d',-1.18:'#f05b86',-1.4:'#d92b5b'}
for surf in sorted(f,key=lambda f:f.CenterOfMass.y,reverse=True):
    y=round(surf.CenterOfMass.y,2)
    if y not in layer:continue
    v,ts=surf.tessellate(.015 if y<0 else .10)
    for tri in ts:
        d.polygon([xy(v[i].x,v[i].z) for i in tri],fill=layer[y])
for e in view['layers'][0]:
    if len(e)>1:d.line([xy(x,z) for x,z in e],fill='#675b69',width=1)
im.resize((1200,745),Image.Resampling.LANCZOS).save(p.with_name('hello-kitty-front.png'))

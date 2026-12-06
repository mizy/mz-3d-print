"""@entry Normalize the STEP length unit and independently reopen the delivered CAD."""
import sys,hashlib,json
from pathlib import Path
sys.path.insert(0,'/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD,Part
p=Path(sys.argv[1]); f=p/'Frieren_Flower_Field_Basket.step'
old=b'LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT($,.METRE.)'; new=b'LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.)'
raw=f.read_bytes()
if old in raw and new not in raw: f.write_bytes(raw.replace(old,new))
q=Part.read(str(f))
print('read',q.isValid(),len(q.Solids),q.Volume,flush=True)
b=q.optimalBoundingBox(False,False)
bbox=[round(getattr(b,k+s),6) for k in 'XYZ' for s in ('Min','Max')]
print(bbox,flush=True)
assert q.isValid() and len(q.Solids)==1 and 124500<q.Volume<124750
assert max(abs(a-b) for a,b in zip(bbox,[-50.,50.,0.,250.,0.,70.]))<.016
g={'step_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'solid_count':1,'bounds_xyz_mm':bbox,'volume_mm3':q.Volume,'wall_mm':{'side':.96,'front':1.44,'rear':.96},'floor_mm':2.8,'mouth_width_mm':49,'mouth_depth_mm':24,'supports_tested':False,'slice_run':False}
(p/'geometry.json').write_text(json.dumps(g,indent=2)+'\n')

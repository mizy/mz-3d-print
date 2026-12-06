import cadquery as cq,json,hashlib
from pathlib import Path
D=Path(__file__).parent;import sys
out=D/(sys.argv[1] if len(sys.argv)>1 else 'candidate');oldfile=Path('/Users/miaozhuang/Projects/mz-3d-print/models/filament-spool-chanel/Models/ChanelLight/CHANEL_PARKING_A_SELF_SUPPORT_ROOF_TRIAL.step')
old=cq.importers.importStep(str(oldfile)).val().Solids();old=sorted(old,key=lambda s:s.Center().x);old=[s.translate((110 if i==0 else -110,0,0)) for i,s in enumerate(old)];parts={};rows=[]
for i,part in enumerate(['wide','narrow']):
 newsolids=sorted(cq.importers.importStep(str(out/'LV_OFFICIAL_SELF_SUPPORT_A.step')).val().Solids(),key=lambda s:s.Center().x);b=newsolids[i].translate((110 if i==0 else -110,0,0));a=old[i];parts[part]=b
 import math
 pads=[]
 for sx in [-1,1]:
  for sy in [-1,1]:
   aa=math.sqrt(96**2-15**2);x,y=(sx*aa,sy*15) if part=='wide' else (sx*15,sy*aa);pads.append(cq.Solid.makeCylinder(3.1,4,cq.Vector(x,y,0)))
 ringmask=cq.Solid.makeCylinder(101,4).cut(cq.Solid.makeCylinder(95,4)).fuse(*pads)
 masks={'full_core_and_key':cq.Solid.makeCylinder(44.5,45),'rolling_ring_A_and_full_hole_pads':ringmask}
 for name,m in masks.items():
  x=a.intersect(m);y=b.intersect(m);dv=x.cut(y).Volume()+y.cut(x).Volume();rows.append({'part':part,'region':name,'symmetric_difference_mm3':dv});print(rows[-1],flush=True);assert dv<1e-3
(out/'protected_regions_actual_step.json').write_text(json.dumps(rows,indent=2));asm=[]
for H,ang in [(72,51),(70,51),(68,51),(66.4,51),(66.4,8),(66.4,3),(66.4,0)]:
 pn=parts['narrow'].rotate((0,0,0),(1,0,0),180).rotate((0,0,0),(0,0,1),ang).translate((0,0,H));v=parts['wide'].intersect(pn);asm.append({'H':H,'theta':ang,'intersection_mm3':sum(s.Volume() for s in v.Solids())});print(asm[-1],flush=True)
(out/'assembly_checks_actual_step.json').write_text(json.dumps(asm,indent=2))

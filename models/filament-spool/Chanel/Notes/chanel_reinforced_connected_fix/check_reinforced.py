import cadquery as cq,json,math
from pathlib import Path
D=Path(__file__).parent;out=D/'reinforced_rev2';f=out/'CHANEL_REINFORCED_CONNECTED_SELF_SUPPORT_A.step';ss=sorted(cq.importers.importStep(str(f)).val().Solids(),key=lambda s:s.Center().x);rows=[]
for i,s in enumerate(ss):
 part=['wide','narrow'][i];s=s.translate((110 if i==0 else -110,0,0));holes=[]
 for sx in [-1,1]:
  for sy in [-1,1]:
   a=math.sqrt(96**2-15**2);x,y=(sx*a,sy*15) if part=='wide' else (sx*15,sy*a);holes.append(cq.Solid.makeCylinder(1.75001,2,cq.Vector(x,y,-.1)))
 # Full 360-degree annular proof, not isolated point contact / not merely one-solid count.
 for name,ri,ro in [('full_circumferential_path',93.75,94.1),('outer_original_gap_except_original_holes',94.1,94.9),('outer_overlap',95.1,95.7),('inner_skin_bond',44.6,45.8)]:
  for z in [.05,.25,.45,.65,.85,1.05,1.25,1.45]:
   mask=cq.Solid.makeCylinder(ro,.1,cq.Vector(0,0,z)).cut(cq.Solid.makeCylinder(ri,.1,cq.Vector(0,0,z)));mask=mask.cut(*holes);missing=mask.cut(s).Volume();row={'part':part,'region':name,'z_interval':[z,z+.1],'annulus_mm':[ri,ro],'mask_volume_mm3':mask.Volume(),'missing_material_mm3':missing};rows.append(row);print(row,flush=True);assert missing<1e-4
 # Original core and all geometry above bond height should be unchanged.
 oldfile=Path('/Users/miaozhuang/Projects/mz-3d-print/models/filament-spool-chanel/Models/ChanelLight/CHANEL_PARKING_A_SELF_SUPPORT_ROOF_TRIAL.step')
 old=sorted(cq.importers.importStep(str(oldfile)).val().Solids(),key=lambda s:s.Center().x)[i].translate((110 if i==0 else -110,0,0))
 for name,mask in [('core',cq.Solid.makeCylinder(44,45)),('above_flange',cq.Solid.makeCylinder(101,45,cq.Vector(0,0,3.61)))]:
  a=old.intersect(mask);b=s.intersect(mask);delta=a.cut(b).Volume()+b.cut(a).Volume();row={'part':part,'protected_region':name,'symmetric_difference_mm3':delta};rows.append(row);print(row,flush=True);assert delta<1e-4
(out/'continuous_connection_validation.json').write_text(json.dumps(rows,indent=2))

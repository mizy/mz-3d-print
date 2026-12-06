import cadquery as cq,json
from pathlib import Path
from build_official import load
from light_flange import build_light_flange
D=Path(__file__).parent;q=json.loads((D/'light_parameters.json').read_text());p,f=load(D/'parameters.json');l=q['light_flange'];l['motif_size']=13.;l['local_bridge_width']=1.3;l['rib_width']=4.4;f['outer_radius']=101.;s=build_light_flange('wide',f,l);cq.exporters.export(s,str(D/'parameter_variant_flange.step'));b=cq.importers.importStep(str(D/'parameter_variant_flange.step')).val();v,t=b.tessellate(.01,.1)
import trimesh,numpy as np
m=trimesh.Trimesh(vertices=np.array([[x.x,x.y,x.z] for x in v]),faces=np.array(t),process=True);r={'config_changes':{'motif_size':13,'local_bridge_width':1.3,'rib_width':4.4,'outer_radius':101},'valid':b.isValid(),'solids':len(b.Solids()),'bbox':[b.BoundingBox().xlen,b.BoundingBox().ylen,b.BoundingBox().zlen],'volume':b.Volume(),'mesh_watertight':m.is_watertight,'mesh_winding_consistent':m.is_winding_consistent};assert r['valid'] and r['solids']==1 and r['mesh_watertight'];(D/'parameter_variant_validation.json').write_text(json.dumps(r,indent=2));print(r)

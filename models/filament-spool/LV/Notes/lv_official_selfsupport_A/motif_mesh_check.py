import cadquery as cq,numpy as np,trimesh,json
from lv_motif import motif
for n in ['logo','pointed','diamond','circle']:
 s=motif(n,12,5);p=cq.Workplane('XY').rect(18,18).extrude(.4).val().cut(s);v,f=p.tessellate(.005,.05);m=trimesh.Trimesh(vertices=np.array([[q.x,q.y,q.z] for q in v]),faces=f,process=True);print(n,'plate',p.isValid(),len(p.Solids()),'mesh',m.is_watertight,len(m.faces),'minedge',min(e.Length() for e in p.Edges()),flush=True)

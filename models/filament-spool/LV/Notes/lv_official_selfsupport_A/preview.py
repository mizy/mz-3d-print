import cadquery as cq,numpy as np,matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from pathlib import Path
D=Path(__file__).parent;import sys
out=D/(sys.argv[1] if len(sys.argv)>1 else 'candidate');fig=plt.figure(figsize=(14,7),facecolor='#f7f5f1')
for i,part in enumerate(['wide','narrow']):
 s=cq.importers.importBrep(str(out/(part+'.brep'))).val();v,f=s.tessellate(.035,.12);v=np.array([[p.x,p.y,p.z] for p in v]);tri=v[np.array(f)];n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-12);L=np.array([-.3,-.5,1]);L/=np.linalg.norm(L);col=np.array([.74,.56,.32])*(.4+.6*np.abs(n@L))[:,None]
 ax=fig.add_subplot(1,2,i+1,projection='3d');ax.add_collection3d(Poly3DCollection(tri,facecolors=col,edgecolors='none'));ax.set(xlim=(-102,102),ylim=(-102,102),zlim=(0,43));ax.set_box_aspect([204,204,70]);ax.view_init(65,-70);ax.set_axis_off();ax.set_title(part+' / actual native CAD')
fig.suptitle('LV FOUR-MOTIF / OFFICIAL-INTERFACE / SELF-SUPPORT A',fontsize=17);fig.text(.5,.04,'8 uninterrupted ribs + local stencil links. No new strength simulation or physical fit certification.',ha='center');fig.savefig(out/'preview.png',dpi=160)

from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
import sys
B=Path(sys.argv[1]);clean=Path(sys.argv[2]);clean.mkdir(parents=True,exist_ok=True)
def unit(v):return np.asarray(v)/np.linalg.norm(v)
def draw(ax,x,t,c,cam,vmax,label,draw_load=None,cmap='viridis'):
 d=unit(cam); u=unit(np.cross([0,0,1],d)); v=np.cross(d,u)
 xy=x @ np.array([u,v]).T
 ti=xy[t]; order=np.argsort((x@d)[t].mean(axis=1))
 norm=Normalize(0,vmax,clip=True)
 q=PolyCollection(ti[order],array=c[t].mean(axis=1)[order],clim=[0,vmax],cmap=cmap,edgecolors='face',linewidths=.23,antialiased=False)
 ax.add_collection(q);ax.autoscale();ax.set_aspect('equal');ax.set_axis_off()
 if draw_load is not None:
  i=draw_load
  ax.scatter(*xy[i].T,c='#e64a3b',s=4,alpha=.7,edgecolors='none',zorder=2)
 sm=plt.cm.ScalarMappable(norm,cmap); cb=plt.gcf().colorbar(sm,ax=ax,shrink=.75,pad=.025);cb.set_label(label,fontsize=9)
for name,cam,scale in [
 ('keeper-axial',[1,-2,1],10),('new-axial-2.87',[1,-2,1],10),
 ('new-press',[2,3,4],1),('frame-before',[1,-1,1.3],20),('frame-revised',[1,-1,1.3],20)]:
 data=np.load(B/f'{name}.npz')
 p,t,disp,vm,L=[data[k] for k in ('xyz','tri','disp','vm','loads')]
 f,ax=plt.subplots(1,2,figsize=(10.5,4.3),layout='constrained')
 exposure=max(float(np.quantile(vm,.99)),1e-5)
 draw(ax[0],p,t,vm,cam,exposure,'MPa · P99 display cap',L,'magma')
 ax[0].set_title('von Mises on undeformed geometry')
 mag=np.linalg.norm(disp,axis=1)
 draw(ax[1],p+disp*scale,t,mag,cam,float(mag.max()),'mm · true displacement')
 ax[1].set_title(f'Elastic displacement (shape ×{scale})')
 f.savefig(clean/f'{name}.png',dpi=140,bbox_inches='tight',facecolor='white');plt.close(f)

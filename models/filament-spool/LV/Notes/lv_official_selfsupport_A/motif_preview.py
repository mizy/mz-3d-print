from lv_motif import motif
import cadquery as cq,matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
fig,axs=plt.subplots(1,4,figsize=(12,3))
for ax,n in zip(axs,['logo','pointed','diamond','circle']):
 s=motif(n,12,4);section=cq.Workplane(obj=s).section(1).val()
 for w in section.Wires():
  pts,_=w.sample(.02);ax.plot([p.x for p in pts],[p.y for p in pts],color='black',lw=1)
 ax.set_aspect('equal');ax.set_title(n);ax.set(xlim=(-7,7),ylim=(-7,7))
fig.savefig(Path(__file__).parent/'motifs.png',dpi=160)

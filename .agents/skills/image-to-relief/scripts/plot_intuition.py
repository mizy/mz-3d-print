"""Render held-out height and correction panels on fixed physical-equivalent scales."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('panels',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    fonts=[Path('/System/Library/Fonts/STHeiti Medium.ttc'),Path('/System/Library/Fonts/PingFang.ttc')]
    for font in fonts:
        if font.exists():
            font_manager.fontManager.addfont(str(font))
            plt.rcParams['font.family']=font_manager.FontProperties(fname=font).get_name()
            break
    plt.rcParams['axes.unicode_minus']=False
    with np.load(a.panels,allow_pickle=False) as d:
        ids=np.flatnonzero(d['view']=='whole')
        fig,axes=plt.subplots(len(ids),6,figsize=(15.5,6.4),squeeze=False,layout='constrained')
        titles=['输入图（模拟打光）','真实高度','第一眼 · 粗形','修正量（红抬蓝降）','最终预测','同位置高度剖面']
        for row,i in enumerate(ids):
            rgb=d['rgb'][i].transpose(1,2,0);z=d['truth'][i];b=d['coarse'][i];y=d['final'][i];delta=d['delta'][i]
            vmax=max(float(np.abs(a).max()) for a in [z,b,y])
            dmax=max(.02,float(np.abs(delta).max()))
            candidates=np.arange(z.shape[0]//4,z.shape[0]*3//4)
            cut=int(candidates[np.abs(np.diff(z[candidates],axis=1)).sum(axis=1).argmax()])
            ax=axes[row]
            ax[0].imshow(rgb)
            for j,v in [(1,z),(2,b),(4,y)]:
                im=ax[j].imshow(v,cmap='coolwarm',vmin=-vmax,vmax=vmax,interpolation='nearest')
            corr=ax[3].imshow(delta,cmap='coolwarm',vmin=-dmax,vmax=dmax,interpolation='nearest')
            fig.colorbar(im,ax=ax[4],orientation='horizontal',shrink=.86,pad=.06)
            fig.colorbar(corr,ax=ax[3],orientation='horizontal',shrink=.86,pad=.06)
            for j in (0,1,2,4):
                ax[j].axhline(cut,lw=.9,color='#111827',alpha=.8,ls='--')
            for v,label,color,lw in [(z,'真实','#151f30',1.8),(b,'粗形','#007098',1.2),
                                      (y,'最终','#ca431a',1.4)]:
                ax[5].plot(v[cut],label=label,color=color,lw=lw)
            ax[5].legend(loc='best',fontsize=8);ax[5].grid(alpha=.22)
            ax[5].set_ylim(-vmax*1.1,vmax*1.1)
            ax[5].set_xlabel('像素位置');ax[5].set_ylabel('训练标尺（mm）')
            for j,t in enumerate(titles):
                ax[j].set_title(t,fontsize=11,pad=6)
                if j<5: ax[j].set_xticks([]);ax[j].set_yticks([])
            ax[0].set_ylabel('双夔纹样' if str(d['name'][i])=='kui' else '美乐蒂',fontsize=12)
        fig.suptitle('单图浮雕 · 第一眼猜形，再回看修正    |    两件整件留出，未参加训练',fontsize=17)
        fig.savefig(a.output,dpi=150)
if __name__=='__main__':
    main()

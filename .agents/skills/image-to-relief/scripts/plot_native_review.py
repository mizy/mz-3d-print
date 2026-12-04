"""Plot original-image model comparison (no ground-truth claim for illustrations)."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager,FontProperties
import numpy as np
from PIL import Image

def field(d,key,size):
    return np.asarray(Image.fromarray(d[key]).resize(size,Image.Resampling.BILINEAR))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    a=p.parse_args()
    font=Path('/System/Library/Fonts/STHeiti Medium.ttc')
    if font.exists():
        fontManager.addfont(str(font))
        plt.rcParams['font.family']=FontProperties(fname=font).get_name()
    plt.rcParams['axes.unicode_minus']=False
    fig,ax=plt.subplots(2,4,figsize=(13.8,6.4),layout='constrained')
    for i,(name,title) in enumerate((('kui','双夔 B'),('melody','美乐蒂 A'))):
        with np.load(a.old/(name+'.npz'),allow_pickle=False) as old,np.load(a.new/(name+'.npz'),allow_pickle=False) as new:
            rgb=new['rgb'].transpose(1,2,0)
            h,w=rgb.shape[:2]
            # Compare the same predefined detail area at native pixel coordinates.
            crop=(slice(h//5,h*4//5),slice(w//4,w*3//4))
            ax[i,0].imshow(rgb[crop])
            for j,z in enumerate((field(old,'height',(w,h)),new['height']),1):
                im=ax[i,j].imshow(z[crop],cmap='coolwarm',vmin=-.5,vmax=.5)
            q=ax[i,3].imshow(new['correction'][crop],cmap='coolwarm',vmin=-.17,vmax=.17)
            fig.colorbar(im,ax=ax[i,2],orientation='horizontal',shrink=.85,pad=.05)
            fig.colorbar(q,ax=ax[i,3],orientation='horizontal',shrink=.85,pad=.05)
            for a_,s in zip(ax[i],(title+' · 原图局部','旧版高度 · 72px 输入','新版高度 · 原图输入','新版局部修正')):
                a_.set_title(s,fontsize=12);a_.set_xticks([]);a_.set_yticks([])
    fig.suptitle('原图局部对照  |  同位置、同高度色标  |  红抬蓝降（相对值）',fontsize=17)
    fig.savefig(a.new/'原图局部-修复前后.png',dpi=150)

if __name__=='__main__':
    main()

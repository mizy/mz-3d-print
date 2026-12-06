"""Recover the relief body first, then model local surface slopes; no hand-traced motifs."""
import numpy as np
from scipy.ndimage import (gaussian_filter, map_coordinates, percentile_filter, label,
 binary_fill_holes, maximum_filter, minimum_filter,distance_transform_edt)
from scipy.fft import fft2,ifft2,fftfreq
from depth_trial import features, render, recover, smooth
from pathlib import Path
from PIL import Image,ImageDraw
import sys
def reconstruct(src,setting=.5):
 g,floor,diff,p,detail=features(src)
 # Frontlit highlight thresholds miss dark sides; expand into the stable low
 # contrast shoulders and only fill closed regions too small to be open background.
 threshold=max(.014,p[0]*.45)
 near=smooth(threshold,p[1],diff)
 mask=near>.16
 mask=minimum_filter(maximum_filter(mask,7),7)
 ids,n=label(binary_fill_holes(mask)&~mask); count=np.bincount(ids.ravel())
 mask|=(ids>0)&(count[ids]<430)
 dist=distance_transform_edt(mask)
 field=(.58*smooth(0,4,dist)+.55*smooth(1.0,16,dist))*(1+.12*setting)
 # Preserve the curvature of broad petals, but gate shadow ridges off the background.
 base=gaussian_filter(field,.72)
 m=smooth(.35,3.1,dist)
 stable=smooth(.68,4.6,dist)
 luma=gaussian_filter(g,.65)
 a=gaussian_filter(luma*mask,4.5)/np.maximum(.025,gaussian_filter(mask.astype(float),4.5))
 b=gaussian_filter(luma*mask,15)/np.maximum(.025,gaussian_filter(mask.astype(float),15))
 # Reconstruct the directional slope residual with two length bands. It can be
 # negative inside a petal, but cannot carve out its entire volume.
 p0=(luma-a)*m; p1=(a-b)*stable
 def inv(arr,screen,reg):
  a=np.pad(np.clip(arr,-.10,.10),22)
  dy=2*np.pi*fftfreq(a.shape[0])[:,None];dx=2*np.pi*fftfreq(a.shape[1])[None,:]
  k=.81*dy+.58*dx
  t=np.real(ifft2(-1j*k*fft2(a)/(k*k+reg*(dx*dx+dy*dy)+screen*screen)))
  return t[22:-22,22:-22]
 h1=inv(p0,.13,.35); h2=inv(p1,.09,.29)
 corr=(.24*h1/max(1e-3,np.percentile(abs(h1[dist>1]),93))+
       .27*h2/max(1e-3,np.percentile(abs(h2[dist>1]),94)))
 corr=np.clip(corr,-.31,.44)*m
 high=(gaussian_filter(near,.48)-gaussian_filter(near,1.25))*m
 h=np.clip(base+corr*(.8+setting*.5)+.11*high,0,1.40)
 return h
def preview(ref,out):
 spec={'A':((33,64,749,472),(204,123,431,304),(177,194,155)),
       'B':((795,65,1511,472),(83,33,310,214),(128,166,153)),
       'C':((33,554,749,961),(279,98,506,279),(228,204,172))}
 collage=Image.new('RGB',(1120,3*245),(229,223,206))
 for row,(k,(crop,zoom,color)) in enumerate(spec.items()):
  rgb=ref.crop(crop); before= np.load(out/(k+'_heights.npz'))['before']
  result=reconstruct(rgb,.72)
  np.save(out/(k+'_refined.npy'),result)
  draw=ImageDraw.Draw(collage)
  for i,(img,title) in enumerate(((rgb,k+' / Source'),(render(before,color=color),'Prior relief'),(render(result,color=color),'Depth / same light'),(render(result,True,color),'Depth / reverse light'))):
   collage.paste(img.crop(zoom).resize((278,219),Image.Resampling.LANCZOS),(i*280,row*245+23))
   draw.text((6+i*280,row*245+6),title,fill=(32,31,27))
 collage.save(out/'refined.jpg',quality=88)
if __name__=='__main__':preview(Image.open(sys.argv[1]),Path(sys.argv[2]))

"""Single-image relative-depth trial. Not a metric scan. Uses anchored directional shape-from-shading."""
from pathlib import Path
import sys
from PIL import Image,ImageDraw
import numpy as np
from scipy.ndimage import (gaussian_filter, percentile_filter, map_coordinates, distance_transform_edt, maximum_filter, minimum_filter, binary_fill_holes, label, shift)
from scipy.fft import fft2, ifft2, fftfreq
from scipy.special import erf

def smooth(a,b,x):
 t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)

def features(rgb):
 g=gaussian_filter(np.asarray(rgb.convert('RGB'))/255@np.array([.24,.67,.09]),.7)
 coarse=gaussian_filter(percentile_filter(g[::3,::3],27,size=21),2.7)
 xx,yy=np.indices(g.shape,dtype=float)
 floor=map_coordinates(coarse,[xx/3,yy/3],order=1,mode='nearest')
 diff=g-floor
 p=np.percentile(diff,[44,94,99])
 detail=smooth(max(.011,p[0]*.75),p[1],diff)
 return g,floor,diff,p,detail

def form_mask(detail,threshold):
 mask=detail>threshold
 mask=minimum_filter(maximum_filter(mask,size=5),size=5)
 holes,nh=label(binary_fill_holes(mask)&~mask); counts=np.bincount(holes.ravel())
 mask|=(holes>0)&(counts[holes]<120)
 return mask,distance_transform_edt(mask)

def recover(rgb):
 g,floor,diff,p,detail=features(rgb)
 mask0,dist0=form_mask(detail,.22)
 raw=.56*smooth(0,4.0,dist0)+.44*detail
 prior=gaussian_filter(raw,.88)
 clean=gaussian_filter(raw,.48)
 err=clean-gaussian_filter(clean,1.35)
 prev=np.clip(clean+smooth(.075,.27,np.maximum(clean,prior))*np.clip(1.10*err,-.12,.12),0,1)*1.03
 # Soft raised volumes from silhouette, not from brightness. Distance-to-edge
 # stops the petals from going dark/concave just because they are shadowed.
 mask,dist=form_mask(detail,.17)
 h=0.80*(1-np.exp(-(dist/3.7)**.93))
 h=gaussian_filter(h,.60)
 # Offset and hard cast-shadow components have no corresponding local height.
 # Estimate a robust lighting residual and integrate slopes with a screen.
 signal=gaussian_filter(g,.65)
 local=gaussian_filter(signal*mask,5)/np.maximum(.02,gaussian_filter(mask.astype(float),5))
 r=(signal-local)*smooth(.75,2.8,dist)
 r=np.clip(r,-.063,.063)
 yd,xd=.78,.62 # image light from upper left
 def invert(r,direction=(yd,xd),screen=.095,laplacian=.30):
  ar=np.pad(r,20,mode='edge');ky=2*np.pi*fftfreq(ar.shape[0])[:,None]; kx=2*np.pi*fftfreq(ar.shape[1])[None,:]
  kd=direction[0]*ky+direction[1]*kx
  dz=np.real(ifft2(-1j*kd*fft2(ar)/(kd*kd+laplacian*(kx*kx+ky*ky)+screen**2)))
  return dz[20:-20,20:-20]
 pol=invert(r)
 grad_scale=np.percentile(np.abs(pol[dist>1.3]),96)
 vol=smooth(0.65,2.4,dist)
 # Medium slope correction models facet/belly, while the very fine source
 # profile is kept only where there is an actual raised region.
 phi=np.clip(pol/max(.009,grad_scale),-1.7,1.7)*vol
 micro=(detail-gaussian_filter(detail,1.45))*smooth(1.0,3.0,dist)
 vv=np.clip(h+.26*phi+.10*micro,0,1.22)
 ww=np.clip(h+.38*phi+.095*micro,0,1.38)
 return prev,vv,ww,dist
def render(h,flip=False,color=(177,194,155)):
 # Re-light all geometries in exactly the same way, without painting source shadows.
 # h array is the geometry, sampled at ~0.35 mm in printed coordinates.
 gx,gy=np.gradient(gaussian_filter(h,.38),.365,.327)
 L=np.array((.71,.48,.66))
 if flip: L[:2]*=-1
 L=L/np.linalg.norm(L)
 n=np.sqrt(1+gx*gx+gy*gy)
 v=np.clip((L[2]+L[0]*gx+L[1]*gy)/n,0,1)
 normals=.34+.63*v
 # local ambient occlusion (not derived from the image).
 occ=np.maximum(gaussian_filter(h,3)-h-.10,0)
 rgb=np.clip((normals-.28*occ)[:,:,None]*color,0,255).astype(np.uint8)
 return Image.fromarray(rgb)

def preview(ref,out):
 spec={'A':((33,64,749,472),(204,123,431,304),(177,194,155)),
       'B':((795,65,1511,472),(83,33,310,214),(128,166,153)),
       'C':((33,554,749,961),(279,98,506,279),(228,204,172))}
 collage=Image.new('RGB',(1200,3*252),(229,223,206))
 for row,(k,(inner,crop,color)) in enumerate(spec.items()):
  rgb=ref.crop(inner); before,best,deep,st=recover(rgb)
  np.savez_compressed(out/(k+'_heights.npz'),before=before,depth=best,deep=deep,dist=st,crop=crop)
  images=[rgb,render(before,color=color),render(best,color=color),render(deep,color=color),render(best,True,color)]
  for i,im in enumerate(images):
   tile=im.crop(crop).resize((238,198),Image.Resampling.LANCZOS)
   collage.paste(tile,(i*240,row*252+25))
  draw=ImageDraw.Draw(collage)
  for i,title in enumerate((k+' / ref','Current geometry','Depth solve 1','Depth solve 2','Depth 1 / reverse light')):
   draw.text((6+i*240,row*252+7),title,fill=(35,32,27))
 collage.save(out/'trial_compare.jpg',quality=90)

if __name__=='__main__':preview(Image.open(sys.argv[1]),Path(sys.argv[2]))

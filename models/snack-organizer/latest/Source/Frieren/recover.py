"""@entry Recover a restrained relief from the approved image with local neural prior."""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter as g, distance_transform_edt
from scipy import fft
import sys
p=Path(sys.argv[1]); im=Image.open(sys.argv[2]).convert("RGB")
for name,crop,extent,limit in [
 ("side",(41,533,1394,774),(238.,62.),1.32),
 ("front",(1463,631,1885,774),(91.,35.),.71)]:
 raw=Image.open(p/f'{name}.height.png'); w,h=raw.size
 src=np.array(im.crop(crop).resize((w,h),Image.Resampling.LANCZOS))/255.
 L=src@np.array([.2126,.7152,.0722]); L=g(L,.65)
 dx=extent[0]/(w-1); dz=extent[1]/(h-1)
 prior=np.array(raw,dtype=float)/65535
 # Subtract slowly varying tilt from the plane and reject low-amplitude background haze.
 prior=np.maximum(prior-g(prior,36 if name=='side' else 40)*.36-.075,0.)
 prior=np.clip(prior/(np.percentile(prior,99.8)+1e-6),0,1)
 # Directional irradiance inversion. Anti-ringing regularization; the neural
 # prior carries the broad form, the image phase carries eyes, mouth and hair.
 signal=(L-g(L,(13,18)))
 signal=(signal-np.sign(signal)*np.minimum(abs(signal),.0025))
 pad=36; D=np.pad(signal,pad,mode='reflect')
 dy,du=np.meshgrid(2*np.pi*fft.fftfreq(D.shape[0],dz),2*np.pi*fft.rfftfreq(D.shape[1],dx),indexing='ij')
 k=1j*(.44*du+.67*dy)
 H=fft.irfft2(np.conj(k)*fft.rfft2(D)/(abs(k)**2+.255*(du**2+dy**2)+.085),s=D.shape)[pad:-pad,pad:-pad]
 strength=np.clip(g(np.abs(signal),2.1)*40,0,1)
 # Flat background is pinned; blend only within or close to actual features.
 mask=np.clip((g(np.maximum(strength,np.clip(prior*1.8,0,1)),2)-.06)*2,0,1)
 yy,xx=np.mgrid[0:h,0:w]
 taper=np.minimum.reduce([xx/12,(w-1-xx)/12,yy/8,(h-1-yy)/7,np.ones((h,w))])
 for mult in (2.,3.4):
  z=np.clip((prior**1.4*(.72 if name=='side' else .53)+H*mult)*mask,0,limit)
  z=(g(z,.6)*taper).astype('float32')
  np.save(p/f'{name}-{mult}.npy',z)
  gy,gx=np.gradient(g(z,.85),dz,dx)
  lig=(.85+.57*gx+.72*gy)/np.sqrt(1+gx**2+gy**2)
  shadow=np.clip((g(z,4.)-z)*.43,0,.25)
  render=np.clip((.48+.58*lig-shadow)[:,:,None]*np.array([223,213,185]),0,255).astype('uint8')
  Image.fromarray(render).save(p/f'{name}-{mult}.png')

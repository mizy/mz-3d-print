"""Image -> local normals -> registered height, without artwork paths/landmarks.
The only coordinates are orthographic panel crop, wall extents, and margin.
Shading is approximate and must pass the visible geometry review separately.
"""
import hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter, distance_transform_edt, binary_closing, label
from scipy.fft import fft2,ifft2,fftfreq
P=Path('.')
n=np.load('normals.npy')
source=np.asarray(Image.open('source.png').convert('RGB'))/255
rgb=source@np.array([.2126,.7152,.0722])
I=rgb**2.2
H,W=I.shape
xu,yu=np.meshgrid(np.arange(W),np.arange(H))
edge=np.minimum.reduce([xu,W-1-xu,yu,H-1-yu])
window=np.clip((edge-4)/9,0,1)
# Separately remove long-range camera/background tilt, not face positions.
pxx,pyy=-n[...,0]/np.maximum(n[...,2],.40),n[...,1]/np.maximum(n[...,2],.40)
flat=gaussian_filter(I,2)
mask=(edge>14)&(n[...,2]>.82)&(flat>.13)&(flat<.87)
D=np.column_stack([np.ones(mask.sum()),n[mask]])
kv=np.linalg.lstsq(D,flat[mask],rcond=None)[0]; light=kv[1:].copy()
if np.linalg.norm(light[:2])<.09: light[:2]=[.34,-.40]
# For a traveling image gradient, the learned normals supply slope direction.
# A limited signed, directional photometric residual recovers sharp original
# edges otherwise attenuated by the learned normals predictor.
X=2*np.pi*fftfreq(W)[None,:];Y=2*np.pi*fftfreq(H)[:,None]
den=X**2+Y**2
dir=(-light[0]*X+light[1]*Y)/max(np.linalg.norm(light[:2]),.09)
sig=gaussian_filter(I,.82)-gaussian_filter(I,8.8)
pred=np.sum(n*light[None,None,:],axis=-1)
pd=gaussian_filter(pred,.82)-gaussian_filter(pred,8.8)
residual=np.clip((sig-pd)*1.65,-.17,.17)*window
gx=np.clip(pxx,-1.45,1.45)*window
gy=np.clip(pyy,-1.45,1.45)*window
rhs=-1j*(X*fft2(gx)+Y*fft2(gy))
arr={}
for name,lam in [('normal',0),('image',2.10)]:
 h=ifft2((rhs-lam*1j*dir*fft2(residual))/(den+lam*dir**2+.0014)).real
 h-=gaussian_filter(h,(29,62))
 a=np.hypot(gx,gy)
 e=np.hypot(*np.gradient(gaussian_filter(I,1.0)))
 signal=gaussian_filter(np.sqrt(a*a+8*e*e),4.0)
 q=np.quantile(signal[edge>14],.23)
 support=np.clip((signal-q*.75)/(.22+q),0,1)
 support=gaussian_filter(np.maximum(support,gaussian_filter(support,9)),3.5)*window
 # Separate background plane from protrusions; don't fit to per-feature masks.
 bias=np.median(h[(support<.21)&(edge>14)]) if ((support<.21)&(edge>14)).sum()>100 else np.quantile(h[edge>10],.33)
 h=(h-bias).clip(0)*support
 h=gaussian_filter(h,.67)
 h=h/max(np.quantile(h[edge>10],.99),.001)*2.12
 h=np.minimum(h,2.24)*window
 arr[name]=h
def view(h):
 sy,sx=np.gradient(h,.340,.352)
 norm=np.stack([-sx,sy,np.ones_like(sx)],-1)
 norm=norm/np.linalg.norm(norm,axis=-1,keepdims=True)
 l=np.array([-.59,.51,.625]);out=np.clip(.28+.72*(norm@l),.12,1)
 return np.uint8(out**.78*255)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',18)
out=Image.new('RGB',(1160,950),'#f8f7f4'); d=ImageDraw.Draw(out)
d.text((30,16),'NANALLY / SOURCE-REGISTERED CONVERSION',font=font,fill='#263130')
for row,(k,label) in enumerate([('source','Original, orthographic crop'),('normal','Neural normals only'),('image','Neural normals + input-image lighting details'),('overlay','Contour check: red = source edges, cyan = converted relief')]):
 y=61+218*row
 if k=='source':im=Image.open('source.png').convert('RGB')
 elif k=='overlay':
  def edges(z,q):
   e=np.hypot(*np.gradient(gaussian_filter(z,.75))); thr=np.quantile(e[edge>8],q)
   return (e>=thr)&(edge>8)
  s=edges(I,.895); b=edges(view(arr['image']).astype(float),.895)
  out2=np.zeros((H,W,3),np.uint8)+57;out2[s]=[255,98,104];out2[b]=[58,229,247];out2[s&b]=[232,232,232]
  im=Image.fromarray(out2)
 else: im=Image.fromarray(view(arr[k])).convert('RGB')
 d.text((30,y-23),label,font=font,fill='#23313c')
 out.paste(im.resize((734,205),Image.Resampling.LANCZOS),(30,y))
 face_box=(round(W*.44),0,round(W*.78),H)
 out.paste(im.crop(face_box).resize((282,205),Image.Resampling.LANCZOS),(804,y))
out.save('image-direct-review.jpg',quality=94,optimize=True)
np.savez_compressed('candidates.npz',**arr)
payload={'source_sha256':hashlib.sha256(P.joinpath('source.png').read_bytes()).hexdigest(),'input_crop_xyxy':[62,655,732,842],'normal_model':'prs-eth/marigold-normals-v1-1 local','no_manual_art_paths':True,'light_least_squares':light.tolist()}
P.joinpath('source-provenance.json').write_text(json.dumps(payload,indent=2)+'\n')

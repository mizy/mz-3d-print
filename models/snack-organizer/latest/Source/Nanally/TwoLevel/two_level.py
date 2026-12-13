"""Flat face/hair tiers driven by masks from the approved image, with engraved-only cues."""
import json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter,grey_closing,binary_closing,binary_fill_holes,binary_dilation,binary_erosion,label,distance_transform_edt
masks=np.load('sam-masks.npz')
src=Image.open('source.png').convert('RGB')
I=np.asarray(src.convert('L'),float)/255
H,W=I.shape
selection=json.loads(Path('chosen.json').read_text())
def pick(kind):
 mid=selection.get(kind)
 if mid is None:return np.zeros(I.shape,bool)
 return masks[kind][mid]>0
def main(A):
 c,n=label(A,np.ones((3,3)))
 t=np.bincount(c.ravel());t[0]=0
 return c==t.argmax()
def clean(A,min_area=10):
 c,n=label(A,np.ones((3,3)));a=np.bincount(c.ravel());a[0]=0
 return a[c]>=min_area
def smoothstep(x):
 g=np.clip(x,0,1);return g*g*(3-2*g)
def interp(m,width):
 d=distance_transform_edt(m)-distance_transform_edt(~m)
 return smoothstep((d+.5*width)/width)
lens=pick('eye_and_lens')|pick('far_lens')
sure_hair=(masks['hair'][selection['hair']]>2.75) | (masks['far_hair'][selection['far_hair']]>3.0)
seed=(pick('face')&~sure_hair)|lens
face=main(binary_fill_holes(binary_closing(seed,iterations=4)))
face=gaussian_filter(face.astype(float),1.65)>.50
char=clean(binary_fill_holes(binary_closing(pick('character'),iterations=1)),50)
hair=clean((pick('hair')|pick('far_hair')|pick('ears')),20)
# Protect the forehead selection even if the holistic mask excludes a stray lock.
contact=gaussian_filter((char|hair|face).astype(float),1.3)>.48
hair=clean((hair|char)&~face,15)
assert 1500 < face.sum() < 12500 and 4000<hair.sum()<45000,(face.sum(),hair.sum())
hf=1.04
hh=1.84
prev=np.load('form-first-height.npy')
assert face.shape==prev.shape
t=interp(contact,9.0)
# Two material levels, with steepness limited only near boundaries.
# Face classification offsets the hair plane and overrides its old shadow geometry.
f=interp(face,8.0)
base=(hh*(1-f)+hf*f)
innerface=binary_erosion(face,iterations=7)&binary_erosion(contact,iterations=7)
innerhair=binary_erosion(hair,iterations=7)&binary_erosion(contact,iterations=7)
q=gaussian_filter(I,.61)
ridge=np.zeros(I.shape)
for r in (1,2,3):
 y,x=np.indices((2*r+1,2*r+1))
 ridge=np.maximum(ridge,grey_closing(q,footprint=(x-r)**2+(y-r)**2<=r*r)-q)
ink=np.clip((ridge-.024)/.094,0,1)
# Broad smooth shadow washes and pinhole texture are not contours.
seed=ink>.22;c,n=label(seed,np.ones((3,3)));a=np.bincount(c.ravel());a[0]=0
ink*=a[c]>=6
ink*=np.clip((distance_transform_edt(contact)-1)/3,0,1)
ink=gaussian_filter(ink,.55)
face_engrave=.23
hair_engrave=.20
engrave=ink*(face_engrave*f+hair_engrave*(1-f))
h=base-engrave
out=np.maximum(0,h*t+prev*(1-t))
# Boundary ramp supplied here, never apportion a different height based on shade.
for key,mask,height,depth in [('face',innerface,hf,face_engrave),('hair',innerhair,hh,hair_engrave)]:
 assert np.max(out[mask])<=height+1e-4,(key,np.max(out[mask]),height)
 assert np.min(out[mask])>=height-depth-.001,(key,np.min(out[mask]),height-depth)
np.savez_compressed('tier-audit-fields.npz',face=face,hair=hair,innerface=innerface,innerhair=innerhair,line=ink,prev=prev,h=out)
np.save('two-tier-height.npy',out)
print(dict(approved_mask_pixels={'face':int(face.sum()),'hair':int(hair.sum())},nominal_mm={'face':hf,'hair':hh},engraving_cap_mm={'face':face_engrave,'hair':hair_engrave}),flush=True)
def shade(h,sgn):
 y,x=np.gradient(h,.34,.34);n=np.stack([-x,y,np.ones_like(x)],-1)
 n/=np.linalg.norm(n,axis=-1,keepdims=True)
 v=np.clip(.31+.69*(n@np.array([sgn*.54,.49,.683])),.1,1)
 return Image.fromarray(np.uint8(v**.79*255)).convert('RGB')
p=np.array(src);p[face]=(p[face]*.48+np.array([253,172,108])*.52).astype('uint8');p[hair]=(p[hair]*.48+np.array([83,185,240])*.52).astype('uint8')
v=[('Source image',src),('Detected regions: face (orange), hair (blue)',Image.fromarray(p)),('Old continuous inference',shade(prev,-1)),('Two-level solid, same light',shade(out,-1)),('Two-level solid, opposite light',shade(out,1))]
board=Image.new('RGB',(1230,1220),'#f7f6f2');d=ImageDraw.Draw(board);font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',19)
for k,(name,img) in enumerate(v):
 y=46+k*231
 d.text((24,y-23),name,font=font,fill='#282e2b')
 board.paste(img.resize((780,218),Image.Resampling.LANCZOS),(24,y))
 board.paste(img.crop((325,20,514,165)).resize((389,209),Image.Resampling.LANCZOS),(820,y))
board.save('two-level-preview.jpg',quality=94,optimize=True)

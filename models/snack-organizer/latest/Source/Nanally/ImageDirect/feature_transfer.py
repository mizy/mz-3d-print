"""Transfer visible ridges from signed intensity contrast of the approved image.
No hand-specified eyes, face outline, hair strokes or artwork control points."""
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter,grey_closing,label,binary_dilation,distance_transform_edt
source=np.asarray(Image.open('source.png').convert('RGB'))/255
I=source@np.array([.2126,.7152,.0722])
H,W=I.shape
X,Y=np.meshgrid(np.arange(W),np.arange(H)); edge=np.minimum.reduce([X,W-1-X,Y,H-1-Y])
v0=np.load('candidates.npz')['image']
I0=gaussian_filter(I,.58)
g=np.zeros_like(I)
# Multi-radius dark top-hat. Rim, mottled backdrop, isolated noise suppressed.
for rr in (2,4,7):
 a,b=np.meshgrid(np.arange(-rr,rr+1),np.arange(-rr,rr+1))
 g=np.maximum(g,grey_closing(I0,footprint=a*a+b*b<=rr*rr)-I0)
 g[edge<9]=0
g0=np.clip((g-.017)/.18,0,1)
seed=(g0>.26)
labels,n=label(seed,np.ones((3,3)))
sizes=np.bincount(labels.ravel()); sizes[0]=0
keep=sizes[labels]>=8
signal=np.maximum(g0*keep,gaussian_filter(g0*keep,1.0))
# Raised support under dark lines allows grooves without cutting original wall.
envelope=gaussian_filter(binary_dilation(keep,iterations=3).astype(float),4.3)
base=np.maximum(v0,.51*np.clip(envelope*2.5,0,1))
c=np.clip(base-.58*signal,0,2.24)*np.clip((edge-7)/9,0,1)
c=gaussian_filter(c,.48)
np.save('source_contour_height.npy',c)
def shade(h):
 y,x=np.gradient(h,.340,.352)
 norm=np.stack([-x,y,np.ones_like(x)],-1)
 norm/=np.linalg.norm(norm,axis=-1,keepdims=True)
 l=np.array([-.53,.62,.578]); v=np.clip(.26+.72*norm@l,.13,1)
 return np.uint8(v**.77*255)
cols=970; board=Image.new('RGB',(cols,985),'#f7f6f3');d=ImageDraw.Draw(board)
f=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',18)
data=[('Approved orthographic source',Image.open('source.png').convert('RGB')),('Automatically extracted dark contours',Image.fromarray(np.uint8((1-signal)*255)).convert('RGB')),
      ('Image-derived physical surface, shaded',Image.fromarray(shade(c)).convert('RGB')),
      ('Source contours overlaid on the derived surface',Image.fromarray(shade(c)).convert('RGB'))]
for i,(title,img) in enumerate(data):
 if i==3:
  a=np.array(img);a[keep,:]=(a[keep,:]*.55+np.array([219,54,46])*.45).astype('uint8')
  img=Image.fromarray(a)
 y=50+i*224;d.text((24,y-28),title,font=f,fill='#263236')
 box=(round(W*.43),4,round(W*.78),H-2)
 board.paste(img.resize((681,190)),(24,y)); img=img.crop(box);board.paste(img.resize((228,177)),(717,y+5))
board.save('shape-check.jpg',quality=94,optimize=True)

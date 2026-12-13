"""Shape-first bench: use automatically sourced recesses and broad inferred mass.
This experimental route deliberately removes hallucinated fine normal ridges."""
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter,grey_closing,binary_dilation,binary_closing,binary_fill_holes,label,distance_transform_edt
s=Image.open('source.png').convert('RGB');I=np.asarray(s.convert('L'),dtype=float)/255.;W,H=s.size
X,Y=np.meshgrid(np.arange(W),np.arange(H));edge=np.minimum.reduce([X,Y,W-1-X,H-1-Y])
iso=np.zeros_like(I)
for r in [2,4,7]:
 yy,xx=np.indices((r*2+1,r*2+1));iso=np.maximum(iso,grey_closing(gaussian_filter(I,.64),footprint=(xx-r)**2+(yy-r)**2<=r*r)-gaussian_filter(I,.64))
ink=np.maximum(0,(iso-.023)/.175)
ink[edge<5]=0
m=ink>.25;l,_=label(m,structure=np.ones((3,3)));cts=np.bincount(l.ravel());cts[0]=0;m=cts[l]>=8;ink=ink*m
active=(gaussian_filter(binary_dilation(m,iterations=5).astype(float),6.5)>.20)&(edge>5)
active=binary_fill_holes(binary_closing(active,iterations=8))|active
inward=distance_transform_edt(active)
body=gaussian_filter(np.load('candidates.npz')['normal'],5.5)
span=np.clip(inward/10,0,1)
lift=.63*span
out=.67*body+lift
# Drop/ring geometry exactly on detected line placement; suppress dark albedo noise.
line=gaussian_filter(np.minimum(ink,.94),.74)
pad=gaussian_filter(binary_dilation(m,iterations=2).astype(float),1.8)
out=np.maximum(out,.455*pad)-.65*line
out=np.clip(out,0,2.23)*np.clip((edge-3)/9,0,1)
out=gaussian_filter(out,.42)
np.save('form-first-height.npy',out)
def draw(h):
 y,x=np.gradient(h,.34,.34)
 n=np.stack([-x,y,np.ones_like(x)],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True)
 return Image.fromarray(np.uint8(np.clip(.32+.67*(n@np.array([-.47,.62,.626])),.10,1)**.74*255)).convert('RGB')
board=Image.new('RGB',(960,690),'#f8f7f4');d=ImageDraw.Draw(board)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',17)
for i,(t,img) in enumerate([('Approved source',s),('Previous fully automatic surface',draw(np.load('source_contour_height.npy'))),('Shape-first / original-source contours + only low-frequency inferred form',draw(out))]):
 y=40+i*213;d.text((20,y-27),t,font=font,fill='#233032')
 board.paste(img.resize((660,183)),(20,y));board.paste(img.crop((329,21,512,157)).resize((243,178)),(700,y))
board.save('form-first.jpg',quality=94)

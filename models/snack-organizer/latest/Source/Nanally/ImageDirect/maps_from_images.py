"""Create CAD-control fields from approved crop/already generated image fields.
All art is image sourced; only planar placement and uniform scales set here.
"""
import numpy as np,json,hashlib
from PIL import Image
from scipy.ndimage import gaussian_filter,distance_transform_edt,binary_closing,binary_fill_holes,label,map_coordinates
from pathlib import Path
H,W=187,670
left=np.load('source_contour_height.npy')
assert left.shape==(H,W)
# Reverse: reuse the two storefront fragments from the same approved source
# and the official pink-on-charcoal badge as color segmentation, not a redraw.
right=np.zeros_like(left)
def mount(field,src,cx,cy,w,height):
 im=Image.fromarray(np.float32(src)).resize((w,height),Image.Resampling.BILINEAR)
 x=cx-w//2;y=cy-height//2
 field[y:y+height,x:x+w]=np.maximum(field[y:y+height,x:x+w],np.asarray(im))
def pad_window(a,b=6):
 yy,xx=np.indices(a.shape)
 e=np.minimum.reduce([xx,a.shape[1]-1-xx,yy,a.shape[0]-1-yy])
 return a*np.clip(e/b,0,1)
for x0,x1,xc in [(38,151,193),(514,650,492)]:
 tile=left[29:163,x0:x1]
 mount(right,pad_window(tile)*.52,xc,102,round((x1-x0)*.94),126)
badge=np.array(Image.open('emblem-crop.png').convert('RGB'))/255
pink=(badge[...,0]-badge[...,1]>.17)&(badge[...,0]-badge[...,2]>.045)
pink=binary_closing(pink,iterations=2)
holes=binary_fill_holes(pink)&~pink
l,n=label(holes);sz=np.bincount(l.ravel());sz[0]=0
interior=binary_fill_holes(l==sz.argmax())
assert 3000<interior.sum()<18000,interior.sum()
inner=distance_transform_edt(interior)
ring=np.exp(-(inner-2.2)**2/4.6)*interior
badge_h=(.30+.32*np.sin(np.pi/2*np.clip(inner/7,0,1)))*interior
badge_h=np.maximum(badge_h,.67*ring)
badge_h=np.maximum(0,badge_h-.40*pink*interior)
yy,xx=np.where(interior);crop=badge_h[max(0,yy.min()-4):yy.max()+5,max(0,xx.min()-4):xx.max()+5]
mount(right,gaussian_filter(crop,.8),335,102,113,round(113*crop.shape[0]/crop.shape[1]))
right=np.clip(right,0,.77)
# Exact concept paw, convert measured local intensity variation into an embossed
# footprint set uniformly along the characterized image edges.
small=np.array(Image.open('concept.png').convert('L').crop((868,742,929,793)),dtype=float)/255
front=np.zeros_like(left)
v=gaussian_filter(small,1.05)-gaussian_filter(small,6)
paw=np.clip((v-.008)/.11,0,1)*.70
mount(front,gaussian_filter(pad_window(paw,10),.8),335,95,97,59)
def knots(n):
 k=np.linspace(0,1,n-2).tolist();m=[4]+[1]*(n-4)+[4];e=np.repeat(k,m)
 return k,m,[float(np.mean(e[i+1:i+4])) for i in range(n)]
def stencil(img,nx,ny,xm,ym,maxslope=.84):
 # Enforce a gradual ledge on the print axis without moving artwork laterally.
 u,um,gu=knots(nx);v,vm,gv=knots(ny)
 rr,cc=np.meshgrid((1-np.array(gv))*(H-1),np.array(gu)*(W-1))
 out=np.maximum(map_coordinates(img,[rr,cc],order=1),0)
 for i in range(1,ny):out[:,i]=np.minimum(out[:,i],out[:,i-1]+maxslope*ym*(gv[i]-gv[i-1]))
 out[[0,-1],:]=0;out[:,[0,-1]]=0
 return dict(height=np.round(out,4).tolist(),uKnots=u,uMult=um,uGreville=gu,vKnots=v,vMult=vm,vGreville=gv)
Path('maps.json').write_text(json.dumps({'left':stencil(left,343,95,228,63.6),'right':stencil(right,245,72,236,63.6),'front':stencil(front,145,58,82,38)},separators=(',',':')))
p=json.loads(Path('source-provenance.json').read_text())
p.update({'only_artwork_inputs':['approved orthographic design image','official badge crop from character reference'],'artwork_mesh_front_sources':'The approved concept paw directly converted from crop.','reverse_stores':'Reused left and right source-image storefront patches; badge derived via pink-border segmentation in official illustration.', 'main_wall_isotropic_mm_per_pixel':63.6/187,'badge_source_sha256':hashlib.sha256(Path('official.jpg').read_bytes()).hexdigest()})
Path('source-provenance.json').write_text(json.dumps(p,indent=2)+'\n')

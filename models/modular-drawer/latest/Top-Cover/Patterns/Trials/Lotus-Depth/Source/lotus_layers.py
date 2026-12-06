"""Seeded, image-edge-fitted layered depth trial for one A lotus; coordinates are source pixels."""
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np
from scipy.ndimage import map_coordinates,gaussian_filter, distance_transform_edt
from depth_trial import smooth,render
import sys
# Interior seeds, approximate size/orientation, baseline height and belly rise.
# They do not prescribe contours: identical extraction looks for luminance edges
# around each seed in the approved image. Larger heights are a design hypothesis.
SEEDS=[(272,128,14.1,10.9,-90,.46,.42),
 (252,132,13.4,7.3,52,.45,.36),(292,131,14.0,7.6,-55,.45,.37),
 (243,145,19.4,7.4,35,.56,.43),(300,146,19.0,8.0,-39,.56,.44),
 (245,159,21.0,6.7,12,.56,.43),(297,160,20.1,6.9,-12,.56,.44),
 (256,171.5,17.5,7.4,-33,.64,.45),(287.0,172.5,16.7,7.5,30,.64,.47),
 (271.5,145.0,15.0,12.4,-90,.64,.41),(272.0,151.5,16.5,12.0,-90,.92,.54)]
def fit(g,seed):
 x,y,a,b,angle,base,bulge=seed
 angle=np.deg2rad(angle); s,c=np.sin(angle),np.cos(angle)
 theta=np.linspace(0,2*np.pi,192,endpoint=False)
 rr=np.linspace(.64,1.38,41)
 u=a*np.cos(theta);v=b*np.sin(theta)
 X=c*u-s*v;Y=s*u+c*v
 def at(r):return map_coordinates(g,[y+Y[:,None]*r,x+X[:,None]*r],order=1,mode='nearest')
 inside=at(rr-.09);out=at(rr+.09);center=at(rr)
 deriv=inside-out
 # Strong negative transitions are the strongest evidence. Positive transitions
 # and a dark contour trough are secondary evidence on shaded faces.
 cost=-(np.maximum(deriv,0)+.32*np.maximum(-deriv,0)+.24*np.maximum((inside+out)/2-center,0))
 cost+=.19*(rr[None,:]-1)**2
 L,N=cost.shape
 prev=np.full((L,N),-1,dtype=np.int16)
 link=(np.arange(N)[:,None]-np.arange(N)[None,:])**2*.0011
 start=int(np.argmin(cost[0]+cost[-1]+.12*(rr-1)**2))
 d=cost[0]+link[start]*1.5
 for k in range(1,L):
  matrix=d[:,None]+link
  prev[k]=np.argmin(matrix,axis=0)
  d=cost[k]+matrix.min(axis=0)
 states=np.empty(L,dtype=int);states[-1]=np.argmin(d+link[start]*1.5)
 for k in range(L-1,0,-1):states[k-1]=prev[k,states[k]]
 radius=gaussian_filter(rr[states],2.7,mode='wrap')
 return radius

def compose(image,old,new):
 g=gaussian_filter(np.asarray(image.convert('RGB'))/255@np.array([.24,.67,.09]),.74)
 H,W=g.shape;y,x=np.indices(g.shape,dtype=float)
 hstack=[]; masks=[]
 for idx,seed in enumerate(SEEDS):
  sx,sy,a,b,angle,step,bulge=seed;angle=np.deg2rad(angle)
  s,c=np.sin(angle),np.cos(angle);u=((x-sx)*c+(y-sy)*s)/a;v=(-(x-sx)*s+(y-sy)*c)/b
  radius=fit(g,seed)
  t=np.mod(np.arctan2(v,u),2*np.pi)*len(radius)/(2*np.pi)
  r=np.hypot(u,v)/np.interp(t,np.arange(len(radius)+1),np.r_[radius,radius[0]])
  # A coherent convex petal with a sidewall, rather than its highlights making
  # the edge a protruding ridge. The front petal hides the lower set.
  h=(step+bulge*np.clip(1-r*r,0,1)**.70)*(1-smooth(.89,1.04,r))
  # Keep actual fine image structure as a restrained relief signal.
  residual=gaussian_filter(g,.45)-gaussian_filter(g,2.0)
  # Preserve the little seed-crown contours on the back of the middle petal,
  # rather than printing the bright outline as if it alone were a ridge.
  gain=1.65 if idx==9 else .77
  h=np.maximum(0,h+gain*np.clip(residual,-.08,.08)*(1-smooth(.67,.95,r)))
  masks.append(r<1.02);hstack.append(h)
 union=np.any(masks,axis=0)
 field=np.max(hstack,axis=0)
 mix=gaussian_filter(union.astype(float),1.9)
 w=smooth(.016,.68,mix)
 # Replace only within the source-registered trial flower. Preserve the
 # untouched surrounding field including the reference vines.
 h=gaussian_filter(new*(1-w)+field*w,.43)
 return h, union
if __name__=='__main__':
 out=Path(sys.argv[2]);a=Image.open(sys.argv[1]);rgb=a.crop((33,64,749,472));before=np.load(out/'A_heights.npz')['before'];new=np.load(out/'A_refined.npy')
 depth,mask=compose(rgb,before,new);np.save(out/'A_lotus_layered.npy',depth)
 crop=(213,111,322,193)
 pilot=Image.new('RGB',(1120,245),(230,224,211));D=ImageDraw.Draw(pilot)
 for i,(im,caption) in enumerate(((rgb,'Approved image'),(render(before),'Current STL heightfield'),(render(depth),'Layered depth'),(render(depth,True),'Layered / reverse light'))):
  pilot.paste(im.crop(crop).resize((279,210),Image.Resampling.LANCZOS),(i*280,25));D.text((i*280+5,7),caption,fill='black')
 pilot.save(out/'A_layered_compare.jpg',quality=92)

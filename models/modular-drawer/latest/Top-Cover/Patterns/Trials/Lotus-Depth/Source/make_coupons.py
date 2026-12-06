"""Crop two reliefs at full-scale XY; sample the current release STL directly for comparison."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
from PIL import Image,ImageDraw
from scipy.spatial import Delaunay
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import map_coordinates
from depth_trial import render
out,prior,ref=map(Path,sys.argv[1:]);src=Image.open(ref)
depth=np.load(out/'A_lotus_layered.npy')
# Comes from the exact frame width and source crop used in the released lid.
inner=3.05; s0,s1=716,408
dx,dy=(240-2*inner)/(s0-1),(154.3-2*inner)/(s1-1)
u0,v0,u1,v1=211,110,323,194
W=(u1-u0)*dx;D=(v1-v0)*dy
x=np.linspace(0,W,round(W/.22)+1);y=np.linspace(0,D,round(D/.22)+1)
xx,yy=np.meshgrid(x,y); U=xx/dx+u0;V=yy/dy+v0
source_stl=prior/'A_Lotus_Scroll_Image_Relief_Top_Cover.stl'
dt=[('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')]
m=np.memmap(source_stl,dtype=dt,offset=84,mode='r')['v'].reshape(-1,3)
a=(m[:,0]>=inner+v0*dy-1)&(m[:,0]<=inner+v1*dy+1)&(m[:,1]>=inner+u0*dx-1)&(m[:,1]<=inner+u1*dx+1)&(m[:,2]>=4.20-1e-5)
m=np.unique(m[a],axis=0)
s=LinearNDInterpolator(m[:,[1,0]],m[:,2])(np.c_[xx.ravel()+inner+u0*dx, yy.ravel()+inner+v0*dy])-4.2
assert not np.isnan(s).any()
old=s.reshape(xx.shape).clip(0)
new=map_coordinates(depth,[V,U],order=1,mode='nearest')
# Coupons have identical base dimensions and remain planar underneath.
def solid(name,h):
 nx,ny=len(x),len(y)
 xy=np.c_[xx.ravel(),yy.ravel()]; n=len(xy)
 vv=np.r_[np.c_[xy,1.6+h.ravel()],[[W*.5,D*.5,0.]]]
 ids=np.arange(n).reshape(ny,nx)
 ring=[*ids[0,:],*ids[1:,-1],*ids[-1,-2::-1],*ids[-2:0:-1,0]]
 ring=np.array(ring); rr=np.roll(ring,-1)
 vv=np.r_[vv,np.c_[xy[ring],np.zeros(len(ring))]]
 bl=n+1+np.arange(len(ring));br=np.roll(bl,-1)
 a=ids[:-1,:-1].ravel();b=ids[:-1,1:].ravel();c=ids[1:,:-1].ravel();d=ids[1:,1:].ravel()
 f=np.vstack([np.c_[a,b,d],np.c_[a,d,c],np.c_[ring,bl,br],np.c_[ring,br,rr],np.c_[br,bl,np.full(len(ring),n)]])
 p=out/name
 q=vv[f].astype('<f4');normal=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
 l=np.linalg.norm(normal,axis=1);assert min(l)>1e-8
 buf=np.zeros(len(q),dtype=dt);buf['n']=normal/l[:,None];buf['v']=q
 with p.open('wb') as fp:fp.write(b'Lotus depth sample / mm'.ljust(80));fp.write(np.array([len(f)],dtype='<u4').tobytes());fp.write(buf.tobytes())
 r=np.fromfile(p,dtype=dt,offset=84)['v']
 v,ix=np.unique(r.reshape(-1,3),axis=0,return_inverse=True); t=ix.reshape(-1,3)
 from scipy.sparse import coo_matrix
 from scipy.sparse.csgraph import connected_components
 e=np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]))
 ee,id,cnt=np.unique(np.sort(e,axis=1),axis=0,return_inverse=True,return_counts=True)
 assert np.all(cnt==2) and np.all(np.bincount(id,weights=(e[:,1]>e[:,0]))==1)
 assert connected_components(coo_matrix((np.ones(len(ee)),(ee[:,0],ee[:,1])),shape=(len(v),len(v))),directed=False)[0]==1
 assert np.allclose(np.ptp(v,axis=0)[:2],(W,D))
 # Read back the STL surface itself; no old render or texture used in the proof.
 val=np.empty(len(vv));val[f.ravel()]=r.reshape(-1,3)[:,2]
 assert min(val)==0
 return val[:n].reshape(h.shape)-1.6,dict(file=name,size_mm=np.ptp(v,axis=0).tolist(),relief_peak_mm=float(h.max()),triangles=len(t),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),closed=True)
A,a=solid('01_Lotus_Current_1to1_Coupon.stl',old)
B,b=solid('02_Lotus_Layered_Depth_1to1_Coupon.stl',new)
p=Image.new('RGB',(1216,570),(233,229,219));dr=ImageDraw.Draw(p)
auto=lambda im:im.resize((300,237),Image.Resampling.LANCZOS)
confirmed=src.crop((33+u0,64+v0,33+u1,64+v1))
slots=[confirmed,render(A),render(B),render(B,True)]
names=['Confirmed artwork','Current STL readback','Layered STL readback','Layered STL / reverse light']
for i,im in enumerate(slots):
 x0=i*304;dr.text((x0+7,7),names[i],fill=(44,39,32));p.paste(auto(im),(x0+2,26))
# Same center section, physically in mm: conveys new support under the previously hollow dark center.
k=np.argmin(abs(x-(272-u0)*dx))
y0=540
dr.text((19,291),'Vertical section through the center petal  |  horizontal axis: image vertical direction (mm)',fill=(47,38,30))
dr.line((70,510,1190,510),fill='#88847f',width=1)
for h,c,n in ((A,'#8c9380','Current'),(B,'#276348','Layered')):
 rr=h[:,k]
 pts=np.c_[70+1110*y/D,510-120*rr]; dr.line([tuple(a) for a in pts],fill=c,width=3)
for h in (0,.5,1.0,1.5):
 t=510-120*h
 dr.text((24,t-5),f'{h:.1f}',fill='#333333');dr.line((60,t,69,t),fill='#65605b',width=1)
dr.text((102,318),'Gray: current relief',fill='#737c65');dr.text((280,318),'Green: layered trial',fill='#276348')
p.save(out/'Lotus_Depth_STL_Comparison.jpg',quality=92)
center_idx=np.argmin(abs(y-(151.5-v0)*dy))
result=dict(a=a,b=b,center_old_mm=float(A[center_idx,k]),center_new_mm=float(B[center_idx,k]),orig_source_sha=hashlib.sha256(source_stl.read_bytes()).hexdigest())
(out/'coupon_validation.json').write_text(json.dumps(result,indent=2)+'\n');print(result)

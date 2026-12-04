"""Adapt the approved generated B STL's relief face to the common functional top cover."""
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from PIL import Image
import hashlib,json,re,base64,sys
latest,out=map(Path,sys.argv[1:3])
p=latest/'Top-Cover/Patterns'
W,D,H,M=154.3,240.,4.2,3.8
dt=[('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')]
f0=p/'Trials/Paired-Kui-Previous/B_Paired_Kui_Brocade_Image_Relief_Top_Cover.stl'
f1=out/'B_Paired_Kui_Brocade_Generated_3D_Top_Cover.stl'
source=Path(sys.argv[3]); N=490
ref=np.fromfile(out/'raster.bin',np.float32).reshape(2,911,1401)[0,::-1,::-1][22:889,34:1367].copy()
# Preserve the original three-dimensional surface variation. Areas where the
# source is perforated get the common lid floor underneath, not a through hole.
bad=ref< -1
z=np.where(bad,0,np.maximum(0,ref-.00305)*180)
# Tiny sub-cell filter bridges sampling jitter only; no illumination inversion.
z=gaussian_filter(z,.55)
z=np.minimum(z,1.76)
def smooth(t):t=np.clip(t,0,1);return t*t*(3-2*t)
def distance(x,y):
 a=np.abs(x-W/2)-(W/2-4.6);b=np.abs(y-D/2)-(D/2-4.6)
 return 4.6-np.hypot(np.maximum(a,0),np.maximum(b,0))-np.minimum(np.maximum(a,b),0)
def surface(xy,old):
 x,y=xy.T
 u=(y-M)/(D-2*M)*(z.shape[1]-1);v=(W-M-x)/(W-2*M)*(z.shape[0]-1)
 tex=map_coordinates(z,[v,u],order=1,mode='nearest')
 d=distance(x,y)
 t=smooth((d-M)/1.05)
 return old*(1-t)+(H+tex)*t
a=np.fromfile(f0,dtype=dt,offset=84)
raw=a['v'][N:].reshape(-1,3); v,index=np.unique(raw,axis=0,return_inverse=True)
assert np.all(raw[:,2]>=H-1e-5) and len(v)==len(np.unique(v[:,:2],axis=0))
d=distance(v[:,0],v[:,1])
b=a.copy(); b['v'][N:,:,2]=surface(v[:,:2],v[:,2])[index].reshape(-1,3)
c=b['v'][N:]; normals=np.cross(c[:,1]-c[:,0],c[:,2]-c[:,0]); lens=np.linalg.norm(normals,axis=1);assert min(lens)>0
b['n'][N:]=normals/lens[:,None]
with f1.open('wb') as fp:
 fp.write(b'Paired Kui cover / user generated STL face / mm'.ljust(80));fp.write(np.array([len(b)],dtype='<u4').tobytes());fp.write(b.tobytes())
a2=np.fromfile(f1,dtype=dt,offset=84)
assert np.array_equal(a2[:N],a[:N]) and np.array_equal(a2['v'][:,:,:2],a['v'][:,:,:2])
assert np.array_equal(a2['v'][N:,:,2].reshape(-1)[d[index]<=M],raw[:,2][d[index]<=M])
vertices,ids=np.unique(a2['v'].reshape(-1,3),axis=0,return_inverse=True);ids=ids.reshape(-1,3)
edges=np.concatenate([ids[:,[0,1]],ids[:,[1,2]],ids[:,[2,0]]])
ed,inv,cnt=np.unique(np.sort(edges,axis=1),axis=0,return_inverse=True,return_counts=True)
assert np.all(cnt==2) and np.all(np.bincount(inv,weights=edges[:,0]<edges[:,1])==1)
assert connected_components(coo_matrix((np.ones(len(ed)),(ed[:,0],ed[:,1])),shape=(len(vertices),)*2),directed=False)[0]==1
ext=np.ptp(vertices,axis=0).round(4).astype(float).tolist()
assert np.allclose(ext[:2],[W,D],1e-5)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
master_proof=json.loads((p/'QA/validation.json').read_text())
B=master_proof['B']; B.update(file=f1.name,sha256=sha(f1),bounds_mm=[round(t,3) for t in ext],geometry_source='user supplied image-to-3D STL, +Y surface',generated_source_sha256=sha(source),unchanged_bottom_triangles=N,mesh_projection_open_fraction=round(float(bad.mean()),4),rim_exact_through_mm=M)
B.pop('upper_decile_edge_gradient_gain_on_relief_heightfield',None);B.pop('levels',None)
tri=vertices[ids].astype(np.float64)
B['volume_mm3']=round(float(np.einsum('ij,ij->i',tri[:,0],np.cross(tri[:,1],tri[:,2])).sum()/6),3)
(out/'validation.json').write_text(json.dumps(master_proof,indent=2,ensure_ascii=False)+'\n')
# Reconstruct heights from the actual delivered STL's original regular interior.
from scipy.interpolate import RegularGridInterpolator
rr=a2['v'][N:].reshape(-1,3)
zz=np.empty(len(v),np.float32);zz[index]=rr[:,2]
x,y=v[:,:2].T
# Only use dense rectangular samples; add sparse exact old rim in its own band.
inter=d>6
xx,xc=np.unique(x[inter],return_counts=True);yy,yc=np.unique(y[inter],return_counts=True)
grid=np.full((len(xx),len(yy)),np.nan)
grid[np.searchsorted(xx,x[inter]),np.searchsorted(yy,y[inter])]=zz[inter]
missing=~np.isfinite(grid)
grid[missing]=H
GI=RegularGridInterpolator((xx,yy),grid,bounds_error=False,fill_value=H)
sample_x=np.linspace(W,0,920);sample_y=np.linspace(0,D,1420)
rx,ry=np.meshgrid(sample_x,sample_y,indexing='ij')
q=np.column_stack([rx.ravel(),ry.ravel()]); render=GI(q).reshape(rx.shape)
# Fill the 6mm border with actual-design rounded rim + same texture samples.
oldrim=H+.96*smooth(distance(*q.T)/1.04)*(1-smooth((distance(*q.T)-1.44)/(2.6-1.44)))
render=np.where(distance(rx,ry)>7,render,surface(q,oldrim).reshape(rx.shape))
gx,gy=np.gradient(render,W/919,D/1419)
light=np.clip((.80+.58*gx+.38*gy)/np.sqrt(1+gx*gx+gy*gy),0,1)
rgb=np.uint8(np.clip((.27+.62*light+.14*np.clip(render-H,0,1.5))[:,:,None]*np.array([146,187,171]),0,255))
Image.fromarray(np.dstack((rgb,np.uint8(distance(rx,ry)>=0)*255))).save(out/'B_generated_model_top.png')
# Regenerate viewer payload keeping the known functional underside. Preview grid
# samples exported geometry at the interior and uses the exact same rim function.
pv=np.load(Path(sys.argv[4])/'B_preview.npz')
vp=pv['v'].copy(); fp=pv['f']
ii=vp[:,2]>=H-1e-5; coords=vp[ii,:2]; d1=distance(*coords.T)
vp[ii,2]=np.where(d1>7,GI(coords),surface(coords,vp[ii,2]))
np.savez_compressed(out/'B_generated_preview.npz',v=vp,f=fp)
print(B,flush=True)

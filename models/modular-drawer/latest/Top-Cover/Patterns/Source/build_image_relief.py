"""Image-first rounded top cover. Run via FreeCAD Python: latest output.
Closed STL retains the exact stock mesh beneath the top face and uses image-derived relief above it.
"""
from pathlib import Path
import sys,hashlib,json,math
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter,percentile_filter, map_coordinates,distance_transform_edt, maximum_filter, minimum_filter, binary_fill_holes, label
from scipy.spatial import Delaunay
from scipy.sparse import coo_matrix,csgraph
latest,out=map(Path,sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
orig=latest/'Top-Cover/STEP/Repeating_Short_Slot_Top_Cover.step'
ref=latest/'Top-Cover/Patterns/Reference/Approved_ABC_Concepts.png'
W,D,H,R=154.3,240.,4.2,4.6
PITCH=154.7
def mesh_top(base,step,refine=None):
 v=np.array(base['v']);f=np.array(base['f'],dtype=np.int32)
 v,mp=np.unique(np.round(v,7),axis=0,return_inverse=True);f=mp[f]
 assert np.all(np.diff(np.sort(f,axis=1),axis=1)>0)
 f=f[~np.all(np.isclose(v[f,2],H),axis=1)]
 e=np.sort(np.concatenate((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]])),axis=1)
 ed,c=np.unique(e,axis=0,return_counts=True)
 bound=np.unique(ed[c==1]);assert np.allclose(v[bound,2],H) and np.all(c<=2)
 v,back=np.unique(f,return_inverse=True); f=back.reshape(f.shape)
 old=np.array(base['v'])
 old=np.unique(np.round(old,7),axis=0)[v]
 bidx=np.searchsorted(v,bound)
 boundary=old[bidx,:2]
 def grid(h):
  x,y=np.meshgrid(np.linspace(h,W-h,round((W-2*h)/h)+1),np.linspace(h,D-h,round((D-2*h)/h)+1))
  return np.column_stack((x.ravel(),y.ravel()))
 p=grid(step)
 if refine:
  dense=grid(refine)
  d=distance(p)
  p=np.vstack((p[d<=5.0],dense[distance(dense)>5.0]))

 hull=Delaunay(boundary)
 p=p[hull.find_simplex(p)>=0]
 p=p[distance(p)>.17]
 pts=np.vstack((boundary,p))
 ftop=Delaunay(pts).simplices
 ids=np.r_[bidx,np.arange(len(old),len(old)+len(p))]
 ftop=ids[ftop]
 # Scipy triangular simplices are counterclockwise in the XY plane.
 assert len(ftop)>0 and set(ftop.ravel()).issuperset(bidx)
 vf=np.vstack((old,np.column_stack((p,np.full(len(p),H)))))
 fi=np.vstack((f,ftop))
 return vf,fi,len(f),len(old)
def distance(p):
 # Signed distance, positive inside the analytic R4.6 footprint.
 x=np.abs(p[:,0]-W/2)-(W/2-R); y=np.abs(p[:,1]-D/2)-(D/2-R)
 return R-np.hypot(np.maximum(x,0),np.maximum(y,0))-np.minimum(np.maximum(x,y),0)
def smooth(a,b,t):
 t=np.clip((t-a)/(b-a),0,1);return t*t*(3-2*t)
def heights(src):
 rgb=np.asarray(src.convert('RGB'))/255
 g=rgb@np.array([.24,.67,.09])
 g=gaussian_filter(g,.7)
 # Dark material floor estimated locally so the panel-wide studio-light gradient does not become geometry.
 # Use a broad lower-quantile illumination field and recover the interiors of
 # connected forms. Do not convert the strongest highlight alone into a ridge.
 small=g[::3,::3]
 coarse=gaussian_filter(percentile_filter(small,27,size=21),2.7)
 xx,yy=np.indices(g.shape,dtype=float)
 floor=map_coordinates(coarse,[xx/3,yy/3],order=1,mode='nearest')
 diff=g-floor
 p=np.percentile(diff,[44,94,99])
 detail=smooth(max(.011,p[0]*.75),p[1],diff)
 mask=detail>.22
 mask=minimum_filter(maximum_filter(mask,size=5),size=5)
 ids,n=label(binary_fill_holes(mask)&~mask); cnt=np.bincount(ids.ravel())
 mask|=(ids>0)&(cnt[ids]<160)
 dist=distance_transform_edt(mask)
 bulk=smooth(0,4.0,dist)
 profile=.56*bulk+.44*detail
 baseline=gaussian_filter(profile,.88)
 # Edge-limited local contrast on height data, not on rendered pixels.
 # The cap suppresses ringing; the gate keeps shallow background grain flat.
 clean=gaussian_filter(profile,.48)
 residual=clean-gaussian_filter(clean,1.35)
 gate=smooth(.075,.27,np.maximum(clean,baseline))
 depth=np.clip(clean+gate*np.clip(1.10*residual,-.12,.12),0,1)
 mask_edge=(baseline>.18)&(baseline<.82)
 oldgrad=np.hypot(*np.gradient(baseline)); newgrad=np.hypot(*np.gradient(depth))
 edge_gain=float(np.percentile(newgrad[mask_edge],90)/np.percentile(oldgrad[mask_edge],90))
 assert edge_gain>1.12
 return depth,baseline,p,edge_gain

FRAME=2.6
INNER=FRAME+0.45
def rise(p,depth,baseline):
 x,y=p.T; u=(y-INNER)/(D-2*INNER);v=(x-INNER)/(W-2*INNER)
 tex=map_coordinates(depth,[v*(depth.shape[0]-1),u*(depth.shape[1]-1)],order=1,mode='nearest')
 d=distance(p)
 old=map_coordinates(baseline,[v*(depth.shape[0]-1),u*(depth.shape[1]-1)],order=1,mode='nearest')
 tex=old+smooth(FRAME+.001,3.9,d)*(tex-old)
 # Raised rim: rounded ridge with eased shoulders, rather than a square lip.
 rim=.96*smooth(0,1.04,d)*(1-smooth(1.44,FRAME,d))
 return rim+1.03*tex*smooth(FRAME-.12,INNER+.28,d)
def stl_write(path,v,f):
 c=v[f].astype('<f4'); n=np.cross(c[:,1]-c[:,0],c[:,2]-c[:,0]);lens=np.linalg.norm(n,axis=1);assert min(lens)>1e-9
 buf=np.zeros(len(c),dtype=[('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')])
 buf['n']=n/lens[:,None];buf['v']=c
 with path.open('wb') as fp:
  fp.write(b'Rounded top cover: filtered relief from approved source image'.ljust(80,b' '));fp.write(np.array([len(c)],dtype='<u4').tobytes());fp.write(buf.tobytes())
def verify_stl(path,old_v,old_f):
 buf=np.fromfile(path,dtype=[('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')],offset=84)
 v,f=np.unique(buf['v'].reshape(-1,3),axis=0,return_inverse=True);f=f.reshape(-1,3)
 e=np.concatenate((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]))
 ed,inv,c=np.unique(np.sort(e,axis=1),axis=0,return_inverse=True,return_counts=True)
 assert np.all(c==2),np.unique(c,return_counts=True)
 assert np.all(np.bincount(inv,weights=(e[:,1]>e[:,0]).astype(float))==1)
 n,_=csgraph.connected_components(coo_matrix((np.ones(len(ed)),(ed[:,0],ed[:,1])),shape=(len(v),len(v))),directed=False)
 assert n==1
 bounds=np.ptp(v,axis=0);assert np.allclose(bounds[:2],[W,D],atol=1e-4) and 5.10<float(bounds[2])<5.25
 vol=float(np.einsum('ij,ij->i',buf['v'][:,0].astype(float),np.cross(buf['v'][:,1].astype(float),buf['v'][:,2].astype(float)).astype(float)).sum()/6)
 assert vol>0
 assert np.array_equal(buf['v'][:len(old_f)],old_v[old_f].astype('<f4'))
 return dict(triangles=len(f),vertices=len(v),connected_components=n,boundary_edges=0,bounds_mm=[round(float(x),3) for x in bounds],volume_mm3=round(vol,2),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),stock_underside_exact_tessellation=True)
def render(png,v,f,basecolor):
 from scipy.interpolate import LinearNDInterpolator
 v=v[np.unique(f)]
 x,y=np.meshgrid(np.linspace(0,W,510),np.linspace(0,D,794),indexing='ij')
 a=np.column_stack((x.ravel(),y.ravel()))
 # Linear interpolation of the same Delaunay XY domain as the exported STL.
 m=LinearNDInterpolator(v[:,:2],v[:,2],fill_value=H)(a).reshape(x.shape)
 gx,gy=np.gradient(gaussian_filter(m,.48),W/509,D/793)
 norm=np.sqrt(1+gx*gx+gy*gy)
 light=np.clip((.85+.72*gx+.66*gy)/norm,0,1)
 h=(m-H)
 tone=np.clip(.39+.51*light+.30*h,.15,1.2)
 rgb=np.clip(tone[:,:,None]*np.array(basecolor)[None,None,:],0,255).astype(np.uint8)
 alpha=np.uint8(distance(a).reshape(x.shape)>0)*255
 Image.fromarray(np.dstack((rgb,alpha))).save(png)
 return m
base=json.loads((out/'rounded_base_mesh.json').read_text())
print('Rounded base CAD mesh loaded',flush=True)
# Search mesh winding and verify closed oriented manifold after STL readback.
vf,fi,nlo,nold=mesh_top(base,.36,refine=.26)
np.savez_compressed(out/'invariant_base.npz',v=vf[:nold],f=fi[:nlo])
print('mesh layout',vf.shape,fi.shape,nlo,nold,flush=True)
refimg=Image.open(ref)
spec={'A':((33,64,749,472),(25,55,757,480),(177,194,155),'Lotus_Scroll'),
      'B':((795,65,1511,472),(787,56,1519,480),(128,166,153),'Paired_Kui_Brocade'),
      'C':((33,554,749,961),(25,545,757,970),(228,204,172),'Swallows_Clouds')}
rows={}
vp,fp,lowp,oldp=mesh_top(base,.53)
assert lowp==nlo and oldp==nold
from scipy.interpolate import LinearNDInterpolator

for k,(inner,outer,srgb,name) in spec.items():
 depth,baseline,levels,edge_gain=heights(refimg.crop(inner))
 vf[nold:,2]=H+rise(vf[nold:,:2],depth,baseline)
 stem=k+'_'+name+'_Image_Relief_Top_Cover'
 part=out/(stem+'.stl');stl_write(part,vf,fi)
 r=verify_stl(part,vf[:nold],fi[:nlo]);r['upper_decile_edge_gradient_gain_on_relief_heightfield']=round(edge_gain,4);r['interior_grid_step_mm']=.26
 print(k,r,flush=True)
 refimg.crop(outer).resize((794,510),Image.Resampling.LANCZOS).save(out/(k+'_approved_crop.jpg'),quality=92)
 # Read exact vertex coordinates from completed binary STL (then use the known
 # matching topology to render and make the lightweight WebGPU preview).
 raw=np.fromfile(part,dtype=[('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')],offset=84)
 actual=np.empty_like(vf);actual[fi.ravel()]=raw['v'].reshape(-1,3)
 render(out/(k+'_model_top.png'),actual,fi[nlo:],srgb)
 old_dir=Path(sys.argv[3]) if len(sys.argv)>3 else None
 if old_dir:
  from PIL import ImageOps
  coords={'A':(224,135,456,320),'B':(64,62,296,247),'C':(303,102,535,287)}[k]
  for folder,name in ((old_dir,'before'),(out,'after')):
   im=Image.open(folder/(k+'_model_top.png')).crop(coords)
   im=im.resize((464,370),Image.Resampling.LANCZOS).convert('RGB')
   im.save(out/(k+'_detail_'+name+'.jpg'),quality=95)

 surf=actual[np.unique(fi[nlo:])]
 v2=vp.copy();v2[oldp:,2]=LinearNDInterpolator(surf[:,:2],surf[:,2],fill_value=H)(v2[oldp:,:2])
 np.savez_compressed(out/(k+'_preview.npz'),v=v2,f=fp,rgb=np.array(srgb))
 rows[k]=dict(r,file=part.name,source_inner_px=inner,source_crop_px=outer,levels=levels.tolist(),radius_mm=R,rim_width_mm=FRAME,rim_rise_mm=.96,source_sha256=hashlib.sha256(ref.read_bytes()).hexdigest(),base_sha256=hashlib.sha256(orig.read_bytes()).hexdigest())
(out/'validation.json').write_text(json.dumps(rows,indent=2)+'\n')

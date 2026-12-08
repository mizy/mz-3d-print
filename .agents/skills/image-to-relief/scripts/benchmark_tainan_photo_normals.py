"""Unsigned matching test for a fixed broad geometry band. No mm scale."""
import argparse,hashlib,csv,json
import numpy as np
from pathlib import Path
from scipy.ndimage import gaussian_filter,map_coordinates
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('release_root',type=Path)
ap.add_argument('prediction_dir',type=Path)
ap.add_argument('--registration',type=Path,default=Path(__file__).resolve().parents[1]/'benchmarks/tainan-photo-registration-v1.json')
args=ap.parse_args()
d=args.release_root
pred_dir=args.prediction_dir
hash_file=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
pins={x['relative_path']:x['sha256'] for x in csv.DictReader((d/'checksums_sha256.csv').open(encoding='utf-8-sig'))}
geom='data/projected_point_cloud_roi/target_relief_roi.npz'
aff='results/affine_12/affine_report.json'
for path in (geom,aff):
 assert hash_file(d/path)==pins[path]
reg=json.loads(args.registration.read_text())
pred=json.loads((pred_dir/'marigold-prediction.json').read_text())
with np.load(d/geom,allow_pickle=False) as a: xy=a['pixel_xy']; pca=a['pca']
A=np.array(json.loads((d/aff).read_text())['affine_matrix'])
H,W=1600,900
y,x=np.mgrid[:H,:W];hom=np.stack([x,y,np.ones_like(x)],axis=-1)
ids=np.ravel_multi_index((xy[:,1],xy[:,0]),(H,W))
count=np.bincount(ids,minlength=H*W).reshape(H,W)
z=np.bincount(ids,weights=pca[:,2],minlength=H*W).reshape(H,W)/np.maximum(1,count)
known=count>0
def masked_gauss(a,m,s):
 return gaussian_filter(np.where(m,a,0.),s)/np.maximum(gaussian_filter(m.astype(float),s),1e-7)
def band(a,m):
 return masked_gauss(a,m,25)-masked_gauss(a,m,80)
b=band(z,known)
gy,gx=np.gradient(b)
truth=np.stack([gx,gy],axis=-1)
mag=np.linalg.norm(truth,axis=-1)
support=gaussian_filter(known.astype(float),25)>.14
support[:80]=False;support[-80:]=False;support[:,:80]=False;support[:,-80:]=False
supers=[]
warped={}
for k,row in reg['frames'].items():
 original=d/'data/rti_images'/f'{k}.JPG'; path=pred_dir/f'{k}_marigold.npy'
 assert hash_file(original)==pins[f'data/rti_images/{k}.JPG']==row['sha256']==pred['files'][k]['original_sha256']
 assert hash_file(path)==pred['files'][k]['prediction_sha256']
 n=np.load(path,allow_pickle=False); assert n.shape==(1350,900,3)
 shrink=np.diag([*(np.array(row['comparison_size'])/row['original_size']),1])
 M=shrink@np.asarray(row['ref_to_original_oriented'])@A
 c=hom@M.T; fx=c[:,:,0]/c[:,:,2];fy=c[:,:,1]/c[:,:,2]
 nh,nw=n.shape[:2]
 n=np.stack([map_coordinates(n[:,:,i],[fy,fx],order=1,mode='constant',cval=0) for i in range(3)],-1)
 fxy,fxx=np.gradient(fx);fyy,fyx=np.gradient(fy)
 valid=(fx>0)&(fx<nw-1)&(fy>0)&(fy<nh-1)&(n[:,:,2]>.35)
 inframe=(fx>15)&(fx<nw-15)&(fy>15)&(fy<nh-15)
 # OpenGL X right, Y up; photo pixel y increases downward.
 px=-n[:,:,0]/np.maximum(.35,n[:,:,2]); py=n[:,:,1]/np.maximum(.35,n[:,:,2])
 roi_dx=px*fxx+py*fyx
 roi_dy=px*fxy+py*fyy
 supers.append(inframe)
 warped[k]=(np.stack([band(roi_dx,valid),band(roi_dy,valid)],-1),valid)
for s in supers:support&=s
support&=mag>=np.quantile(mag[support],.8)
def summary(a,b):
 aa=np.square(a).sum();bb=np.square(b).sum();ab=(a*b).sum()
 cos=float(ab/np.sqrt(aa*bb)) if aa>0 else 0.
 return {'global_signed_cosine':cos,'unsigned_global_cosine':abs(cos),'relative_rmse_after_oracle_global_scale_sign':float(np.linalg.norm(a*(ab/max(aa,1e-30))-b)/np.linalg.norm(b))}
r={'recipe':pred,'geometry_sha256':pins[geom],'affine_report_sha256':pins[aff],
   'fixed_support_pixels':int(support.sum()),'band_as_gaussian_sigmas_roi_px':[25,80],'results':{}}
for k,(p,v) in warped.items():
 r['results'][k]=dict(summary(p[support],truth[support]),original_normal_valid_fraction=float(v[support].mean()))
k,q=list(warped)
r['two_capture_consistency']=summary(warped[k][0][support],warped[q][0][support])
print(json.dumps(r,indent=2,allow_nan=False))

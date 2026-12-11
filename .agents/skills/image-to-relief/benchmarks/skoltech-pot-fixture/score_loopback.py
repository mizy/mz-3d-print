"""Skoltech3D held-object benchmark. Run from the local fixture data directory."""
from pathlib import Path
import struct, hashlib, json, sys
import numpy as np
from PIL import Image
DT=np.dtype([('normal','<f4',3),('xyz','<f4',(3,3)),('attr','<u2')])
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from relief import height_field, quantize_height_field

fixture = Path(__file__).resolve().parent
manifest = json.loads((fixture / 'manifest.json').read_text())
for entry in manifest['files']:
    path = Path(entry['output'])
    assert path.stat().st_size == entry['bytes'], path
    assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256'], path
cfg = json.loads((fixture / 'locked-config.json').read_text())
assert tuple(cfg) == tuple(manifest['views'])
out={}
for view,c in cfg.items():
 p=Path(view+'-depth.png')
 with Image.open(p) as im:
  assert im.mode=='RGBA'
  a=np.array(im.crop(c['box'])).view('<f4')[...,0].astype(float)
 sel=np.zeros_like(a,dtype=bool);x0,y0,x1,y1=c['interior'];sel[y0:y1,x0:x1]=True
 valid=sel&np.isfinite(a)&(a>0)
 assert valid.sum()>=.9*sel.sum()
 y,x=np.indices(a.shape,dtype=float)
 x=(2*x/(a.shape[1]-1))-1;y=(2*y/(a.shape[0]-1))-1
 F=np.stack([np.ones_like(x),x,y,x*x,x*y,y*y,x*x*x,y*y*y],-1)
 def detrend(z,mask):
  good=mask.copy()
  for _ in range(5):
   r=z-F@np.linalg.lstsq(F[good],z[good],rcond=None)[0]
   res=r[mask];med=np.median(res);mad=np.median(abs(res-med))
   good=mask&(abs(r-med)<=max(3*mad,1e-9))
  return r
 ref=detrend(-a*1000,valid)
 H,W=a.shape
 y,x=np.indices((H,W))
 def score(z):
  axes=[]
  for axis in (0,1):
   r,m,s=(item.T if axis==0 else item for item in (ref,z,valid))
   d=8
   rgrad=r[:,d:]-r[:,:-d];mgrad=m[:,d:]-m[:,:-d]
   eligible=np.lib.stride_tricks.sliding_window_view(s,d+1,axis=1).all(-1)&(abs(rgrad)>=.4)
   signs=[]
   for sign in (-1,1):
    val=mgrad[eligible&(rgrad*sign>0)]*sign
    signs.append({'total':len(val),'right':int(sum(val>1e-7)),'reverse':int(sum(val< -1e-7)),'ties':int(sum(abs(val)<=1e-7))})
   axes+=signs
  assert all(q['total'] for q in axes)
  return dict(balanced_direction=float(np.mean([q['right']/q['total'] for q in axes])),ties=float(sum(q['ties'] for q in axes)/sum(q['total'] for q in axes)),counts=axes,pearson=float(np.corrcoef(ref[valid],z[valid])[0,1]))
 reports={}
 for path in sorted(Path('loopback').glob(view+'-*.stl')):
  j=json.loads(path.with_suffix('.json').read_text())
  with path.open('rb') as g:
   b=g.read(); n,=struct.unpack_from('<I',b,80); s=hashlib.sha256(b).hexdigest()
  assert s==j['sha256'] and len(b)==84+50*n and j['triangles']==n
  tri=np.frombuffer(b,dtype=DT,offset=84)['xyz'].astype('float64')
  verts,inv=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
  inv=inv.reshape(-1,3)
  edges=np.concatenate([inv[:,[0,1]],inv[:,[1,2]],inv[:,[2,0]]])
  _, ei, ec=np.unique(np.sort(edges,axis=1),axis=0,return_inverse=True,return_counts=True)
  assert (ec==2).all() and (np.bincount(ei,weights=edges[:,0]<edges[:,1])==1).all()
  z=verts[:,2]
  assert abs(z.min())<1e-6 and z[z>0].min()>=1.6-1e-6
  pr=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,2]*.5
  top=pr>0
  assert (tri[pr<0,:,2]==0).all()
  t=tri[top]
  xx=np.unique(t[:,:,0]); yy=np.unique(t[:,:,1]);w=len(xx);h=len(yy)
  assert len(t)==2*(w-1)*(h-1)
  xi=np.searchsorted(xx,t[:,:,0]);yi=np.searchsorted(yy,t[:,:,1])
  grid=np.full((h,w),np.nan);grid[yi,xi]=t[:,:,2];assert np.isfinite(grid).all() and np.array_equal(grid[yi,xi],t[:,:,2])
  levels=(grid-1.6)/.2
  assert j['grid_xy']==[w,h] and j['height_levels']['levels']==8
  assert np.allclose(levels,np.rint(levels),atol=2e-6) and levels.min()>=-1e-6 and levels.max()<=7+1e-6
  assert np.bincount(np.rint(levels).astype('intp').ravel(),minlength=8).tolist()==j['height_levels']['samples_per_level']
  assert abs(pr[top].sum()-85*85*H/W)<.001
  assert np.all(np.ptp(xi,axis=1)==1) and np.all(np.ptp(yi,axis=1)==1)
  # Verify exported diagonal joins (right-bottom→left-top in each XY cell).
  rx=xi-xi.min(axis=1,keepdims=True);ry=yi-yi.min(axis=1,keepdims=True)
  assert np.all((rx+ry==1).sum(axis=1)==2)
  # Map original image centers to top-surface XY. Image first row maps to max Y.
  u=np.clip((x+.5)*w/W-.5,0,w-1); vv=np.clip((H-y-.5)*h/H-.5,0,h-1)
  i=np.minimum(np.floor(u).astype('intp'),w-2); k=np.minimum(np.floor(vv).astype('intp'),h-2)
  du=u-i;dv=vv-k
  a,b,c,e=grid[k,i],grid[k,i+1],grid[k+1,i],grid[k+1,i+1]
  field=np.where(du+dv<=1,a+(b-a)*du+(c-a)*dv,e+(b-e)*(1-dv)+(c-e)*(1-du))
  span=np.ptp(t[:,:,2],axis=1)
  reports[path.stem]={'sha256':s,'bounds_mm':np.ptp(verts,axis=0).tolist(),'grid':[w,h],'flat_xy_top_fraction':float(pr[top][span<1e-6].sum()/pr[top].sum()),'max_triangle_z_span_mm':float(span.max()),'raw':score(field),'detrended':score(detrend(field,valid))}
  record=reports[path.stem]
  original=Path(path.stem.rsplit('-',1)[0]+'.png')
  submitted=Path('loopback')/original.name
  with Image.open(original) as source, Image.open(submitted) as rgb:
   assert np.array_equal(np.array(source.convert('RGB').crop(cfg[view]['box'])), np.array(rgb.convert('RGB')))
  assert hashlib.sha256(submitted.read_bytes()).hexdigest()==j['input_sha256']
  record.update(input_sha256=j['input_sha256'], model_sha256=j['model_sha256'], source_photo_sha256=hashlib.sha256(original.read_bytes()).hexdigest())
  if path.stem.endswith('-depth'):
   rawpath=Path(path.stem.removesuffix('-depth')+'-frozen.npy')
   raw=np.load(rawpath,allow_pickle=False)
   assert raw.shape==(H,W) and np.isfinite(raw).all()
   mapped=height_field(raw,grid.shape,False,1.,1.6,1.4)
   expect,qa=quantize_height_field(mapped,1.6,1.4,8,1.6)
   assert np.allclose(qa['input_window_mm'],j['height_levels']['input_window_mm'],atol=1e-7,rtol=0)
   assert np.allclose(expect,grid,atol=2e-7,rtol=0)
   a,b,c,e=mapped[k,i],mapped[k,i+1],mapped[k+1,i],mapped[k+1,i+1]
   continuous=np.where(du+dv<=1,a+(b-a)*du+(c-a)*dv,e+(b-e)*(1-dv)+(c-e)*(1-du))
   record.update(frozen_array_sha256=hashlib.sha256(rawpath.read_bytes()).hexdigest(), frozen_detrended=score(detrend(raw,valid)), continuous_raw=score(continuous), continuous_detrended=score(detrend(continuous,valid)), exact_export_tier_reproduction=True)
 out[view]={'scan_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'stl':reports}
 assert len(reports)==6
 for name,r in reports.items():
  print(name, {k:[round(r[k][i]*100,2) for i in ('balanced_direction','ties')] for k in ('frozen_detrended','continuous_detrended','detrended','raw') if k in r}, flush=True)
Path('report-loopback.json').write_text(json.dumps(out,indent=2))

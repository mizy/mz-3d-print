"""Read exact relief STL stages against fixed Hannover scanned groove profiles."""
from pathlib import Path
import argparse
import tempfile,hashlib,json
import numpy as np
from relief import height_field,signed_height_field,write_stl,STL
from benchmark_hannover_signed_profiles import FIXTURE,MIN_DEPTH_MM
def eight_levels(z):
 # Frozen 2026-12-11 web mapping: P2/P98, min/max fallback, 8 levels.
 # This intentionally doesn't read current production defaults.
 z = np.asarray(z, dtype=np.float64)
 lo,hi = np.percentile(z,(2,98))
 if hi-lo <= 1e-6:
  lo,hi = float(z.min()),float(z.max())
 nominal = np.linspace(1.6,3.0,8)
 if hi-lo <= 1e-6:
  return np.full(z.shape,nominal[0],dtype=np.float64)
 bins = np.floor(np.clip((z-lo)/(hi-lo),0.,1.)*7+.5).astype(np.intp)
 return nominal[bins]

def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def probes(f,s):
 bands=[np.arange(lo,hi+1) for lo,hi in f['windows']]
 for y in range(f['rows'][0],f['rows'][1]+1):
  center=round(f['center_x_at_y_zero']+y*f['center_delta_per_y'])
  b=[x+center for x in bands]; m=[np.isfinite(s[y,k])&(s[y,k]>0) for k in b]
  if any(v.mean()<.9 for v in m):continue
  l,c,r=[k[v] for k,v in zip(b,m)]
  x=np.r_[l,c,r]; tag=(x<c.min())|(x>c.max());d=np.column_stack((np.ones(len(x)),x-x.mean()))
  def row(field): 
   vals=field[y,x]; return float(np.median((vals-d@(np.linalg.pinv(d[tag])@vals[tag]))[~tag]))
  if row(s)<-MIN_DEPTH_MM: yield (y,x,tag,d,row(s))
def calc(a,qs,lo):
 vals=[]
 for y,x,tag,d,_ in qs:
  v=a[y,x]; vals.append(float(np.median((v-d@(np.linalg.pinv(d[tag])@v[tag]))[~tag])))
 v=np.asarray(vals);return dict(below_negative_gate=int((v<-lo).sum()),above_positive_gate=int((v>lo).sum()),within_gate=int((abs(v)<=lo).sum()),median=float(np.median(v)))
def main():
 parser = argparse.ArgumentParser(description=__doc__)
 parser.add_argument('cache_root',type=Path,help='existing benchmark .runtime directory')
 parser.add_argument('report',type=Path)
 args = parser.parse_args()
 R = args.cache_root
 result={'scope':'two scanned steel specimens; not print-scale metric truth; original frozen masks; direct STL readback only; compare sign, use +/-0.001 mm numerical deadband for STL','fixtures_sha256':sha(FIXTURE),'results':{}}
 with tempfile.TemporaryDirectory() as tmp:
  for fixture in json.loads(FIXTURE.read_text()):
   stem=fixture['stem']; name=fixture['group']; s=R/'hannover-signed-profiles-v1'
   lab=s/(stem+'-mm.npy'); native=R/'hannover-native-default-20261209'/(stem+'.npz')
   frozen=s/(stem+'-depth.npy'); scan=np.load(lab,allow_pickle=False);H,W=scan.shape
   qs=list(probes(fixture,scan)); assert qs
   width=40.; dep=width*H/W; g=512/max(width,dep); shape=tuple(max(3,round(v*g)) for v in (dep,width))
   result['results'][name]={'profiles':len(qs),'median_scan_mm':float(np.median([x[-1] for x in qs])),'scan_sha256':sha(lab),'branches':{}}
   for method,p in [('native',native),('frozen',frozen)]:
    if method=='native':
     with np.load(p,allow_pickle=False) as dat: a=dat['height'].copy()
    else: a=np.load(p,allow_pickle=False)
    if method=='native':z,_=signed_height_field(a,shape,False,1.6,1.4)
    else:z=height_field(a,shape,False,1,1.6,1.4)
    item={'raw':calc(a,qs,1e-9),'prediction_sha256':sha(p)}
    result['results'][name]['branches'][method]=item
    for stage,zv in [('continuous',z),('eight',eight_levels(z))]:
     file=Path(tmp)/f'{method}-{stage}-{name}.stl';qa=write_stl(file,zv,width,dep)
     assert qa['sha256']==sha(file)
     geom=np.fromfile(file,dtype=STL,offset=84)['vertex']
     top=geom[(geom[:,:,2]>0).all(1)]
     xxx=np.unique(top[:,:,0]); yyy=np.unique(top[:,:,1]); nx=len(xxx); ny=len(yyy)
     assert top.shape[0]==2*(nx-1)*(ny-1) and geom[:,:,2].min()==0
     xi=np.searchsorted(xxx,top[:,:,0]); yi=np.searchsorted(yyy,top[:,:,1])
     grid=np.full((ny,nx),np.nan); grid[yi,xi]=top[:,:,2]
     assert np.isfinite(grid).all() and np.array_equal(grid[yi,xi],top[:,:,2])
     assert np.all((((xi-xi.min(1)[:,None])+(yi-yi.min(1)[:,None]))==1).sum(1)==2)
     re=np.zeros((H,W),dtype=np.float64)
     for y,x,_,_,_ in qs:
      uu=np.clip((x+.5)*(nx-1)/W,0,nx-1); vv=np.clip((H-y-.5)*(ny-1)/H,0,ny-1)
      i=np.minimum(np.floor(uu).astype(int),nx-2); k=min(int(vv),ny-2);du=uu-i;dv=vv-k
      p0,p1,p2,p3=grid[k,i],grid[k,i+1],grid[k+1,i],grid[k+1,i+1]
      re[y,x]=np.where(du+dv<=1,p0+(p1-p0)*du+(p2-p0)*dv,p3+(p1-p3)*(1-dv)+(p2-p3)*(1-du))
     item[stage]={'stl_sha256':qa['sha256'],'scores':calc(re,qs,.001)}
    print(name,method,item,flush=True)
 args.report.write_text(json.dumps(result,indent=2)+'\n')


if __name__ == "__main__":
 main()

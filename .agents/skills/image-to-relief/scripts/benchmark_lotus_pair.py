"""Replay a calibrated two-photo control, not single-image inference."""
from pathlib import Path
import argparse
from PIL import Image
from scipy.io import loadmat
import numpy as np, json, hashlib
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("data", type=Path, help="directory containing the six pinned Lotus-R files")
raw = parser.parse_args().data
fixture = json.loads((Path(__file__).resolve().parents[1] / "benchmarks" /
                      "lotus-pair-observability-v1.json").read_text())
for name, expected in fixture["files"].items():
    if digest(raw / name) != expected:
        raise SystemExit(f"Input hash mismatch: {name}")
ids=(30,39)
imgs=[loadmat(raw / f'{i:03d}.mat')['img'].astype('float64') for i in ids]
normal=loadmat(raw / 'Normal_gt.mat')['Normal_gt'].astype('float64')
valid=np.asarray(Image.open(raw / 'mask.png'),bool)&(normal[...,2]>.45)
p,q=np.loadtxt(raw / 'light_directions.txt')[np.array(ids)-1]
a,b=np.loadtxt(raw / 'light_intensities.txt')[np.array(ids)-1]
assert min(a.min(),b.min())>0
def box(u): return np.asarray(Image.fromarray(u.astype('float32')).resize((448,448),Image.Resampling.BOX),dtype='float64')
pimg,qimg=[np.stack([box(v[...,i]) for i in range(3)],axis=-1) for v in (imgs[0]/a,imgs[1]/b)]
valid=box(valid)>.995
profiles=fixture['profiles_strength_sign_x_y']
D,S=p-q,p+q
def score(P,Q):
 R=(P-Q)/np.maximum(P+Q,1e-9)
 denom=R*S[1]-D[1]
 g=np.divide(D[2]-R*S[2],denom,out=np.full(R.shape,np.nan),where=np.abs(denom)>1e-8)
 valid2=(valid&(P>0)&(Q>0)&(np.abs(R)<.8)&np.isfinite(g)).T; g=g.T
 def vote(x,y,s):
  data=[]
  for dy in (-2,0,2):
   for dx in (-2,0,2):
    yy=np.floor((np.arange(x+dx-2,x+dx+3)+.5)*448/1216).astype(int)
    xx=np.floor((np.arange(y+dy-24,y+dy+25)+.5)*448/1216).astype(int)
    inds=np.ix_(yy,xx)
    if not valid2[inds].all(): return 'invalid'
    w=g[inds].mean(0)
    data.extend([s*np.trapezoid(w[:25]),-s*np.trapezoid(w[24:])])
  return 'correct' if min(data)>0 else 'inverted' if max(data)<0 else 'uncertain'
 out={}
 for _,s,x,y in profiles:
  counts=out.setdefault(str(s),dict(correct=0,inverted=0,uncertain=0,invalid=0))
  counts[vote(x,y,s)]+=1
 return out
pa,qa=pimg.mean(-1),qimg.mean(-1)
results = {
    'real_mean': score(pa, qa),
    'swapped_no_light_metadata_change': score(qa, pa),
    'same_image': score(pa, pa),
}
print(json.dumps(results, indent=2))
if results != fixture['expected']:
    raise SystemExit("Observed counts differ from the frozen replay")

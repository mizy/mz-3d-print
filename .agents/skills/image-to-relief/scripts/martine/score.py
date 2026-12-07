"""Single-camera photographic portrait benchmark; no fitting to the subject."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path
import numpy as np
from benchmark_native import predict, model, input_rgb, load_model
from benchmark_prior import AutoModelForDepthEstimation, features
import torch
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('fixture',type=Path);p.add_argument('output',type=Path)
a=p.parse_args()
folder=a.fixture
def digest(path):
 with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
src={n:digest(folder/n) for n in ('gt.ply','003.exr','mask-003.png','rgb-003.png','mvs-d8-camera.json')}
expected_src={'gt.ply':'4c24ec550a4c271d5ce68e69e6634eaa4f5d496eed7f4b9a33950fd3ad549058',
'003.exr':'3e2ffe20bd4fe843be8d2ba4e5506c29017b6333607350a2ba559fe10f72314b',
'mask-003.png':'ec7bf6314fed9c7e8cd0f6b45c2792a6e7433678964c7b8fa665cba259f14e3b',
'rgb-003.png':'f0f403123cc6ed79451e908120f887f9f631b69a000c40c49c1f69db702c1d98',
'mvs-d8-camera.json':'d8b1609d680b0fb026d8239ad367772007a21dd9c11cf078654a77d0742dcc3e'}
if src != expected_src: raise ValueError('Fixture and decoded input must match the hashed source bytes')
registration=json.loads((folder/'registration-003.json').read_text())
if registration['silhouette_iou']<.98:raise ValueError('Reference geometry is not registered')
patch=(332,72,844,584)
subprocess.run([os.environ['RELIEF_IMAGE_PYTHON'],'-c',
 'from PIL import Image;import sys;Image.open(sys.argv[1]).convert("RGB").crop(tuple(map(int,sys.argv[3:]))).save(sys.argv[2])',
 str(folder/'rgb-003.png'),str(folder/'portrait-crop.png'),*map(str,patch)],check=True)
with np.load(folder/'exact-003.npz',allow_pickle=False) as f:
 z,valid=f['depth_mm'],f['valid']
assert z.shape==valid.shape==(797,1196)
x0,y0,x1,y1=patch
v=valid[y0:y1,x0:x1].copy();raw=-z[y0:y1,x0:x1].copy()
l,h=np.percentile(raw[v],[1,99]); truth=(raw-(l+h)*.5)*(1.2/(h-l))
# Only central pixels with four valid neighbours; do not include depth discontinuities at the silhouette.
v[0,:]=v[-1,:]=False;v[:,0]=v[:,-1]=False
interior=v & np.roll(v,1,0) & np.roll(v,-1,0) & np.roll(v,1,1) & np.roll(v,-1,1)
R={'face_core':(546,314,632,400),'beard':(575,422,636,477),'helmet':(480,192,558,273)}
root=Path(__file__).resolve()
root=next(q for q in root.parents if (q/'checkpoints'/'native-coarse.safetensors').exists())
co=root/'checkpoints/native-coarse.safetensors';de=root/'checkpoints/native-detail.safetensors'
depth=root/'.runtime/model'
torch.set_num_threads(4)
rgb=input_rgb(folder/'portrait-crop.png',512)
now=predict(load_model(str(co)),[model(de,digest(co))],rgb[None])[0][0]
net=AutoModelForDepthEstimation.from_pretrained(str(depth),local_files_only=True,use_safetensors=True,trust_remote_code=False).eval()
params=root/'benchmarks/real-scan-depth-prior-v1.json'
d=features(rgb,net,'cpu')@np.array(json.loads(params.read_text())['fit']['weights_mm'])
methods={'web_native':now,'frozen_depth_prior':d,'flat':np.zeros((512,512))}
g=np.stack(np.gradient(truth))
scores={}
for key,(a0,b0,a1,b1) in R.items():
 m=np.zeros_like(v);m[b0-y0:b1-y0,a0-x0:a1-x0]=True;m &= interior & np.isfinite(g).all(0)
 assert m.sum()>250
 edge=m&(np.linalg.norm(g,axis=0)>=np.quantile(np.linalg.norm(g,axis=0)[m],.8))
 ref=g[:,edge]
 out={'pixels':int(m.sum()),'truth_contrast_p90_p10_mm':float(np.ptp(np.percentile(truth[m],[10,90]))),'models':{}}
 for name,pred in methods.items():
  assert pred.shape==truth.shape and np.isfinite(pred).all()
  err=pred[m]-truth[m];pg=np.stack(np.gradient(pred))[:,edge]
  length=np.linalg.norm(ref,axis=0)*np.linalg.norm(pg,axis=0)
  orientation=(ref*pg).sum(0)/np.maximum(length,1e-15)
  out['models'][name]=dict(centered_mae_mm=float(abs(err-np.median(err)).mean()),
   edge_gradient_mae_mm_per_px=float(abs(ref-pg).mean()),
   top20pct_edge_direction_cosine=float(orientation.mean()) if (length>1e-15).any() else None)
 scores[key]=out
report=dict(source='https://doi.org/10.7910/DVN/2BEPEH', dataset_version=4, license='CC BY 4.0',
 group='Martine warrior_head (whole-object held out; never used to tune)',frame='MVS d8 photo 003; independent scan z-buffer',
 scope='Photo under one light. Independently measured camera-axis depth globally mapped to a 1.2 mm percentile relief span, not an absolute original-size depth prediction.',
 source_sha256=src, projection_sha256=digest(folder/'exact-003.npz'), registration=registration,
 crop_xyxy=patch,rois_full_frame_xyxy=R, scan_p01_p99_span_original_mm=float(h-l),
 model_sha256={k:digest(v) for k,v in [('coarse',co),('detail',de),('depth_model',depth/'model.safetensors'),('prior_calibration',params)]},results=scores)
with a.output.open('x') as f:json.dump(report,f,indent=2,allow_nan=False);f.write('\n')

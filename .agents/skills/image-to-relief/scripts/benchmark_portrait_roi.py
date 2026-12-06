import argparse
from pathlib import Path
import json
import numpy as np
import torch
from benchmark_native import digest, model, predict
from benchmark_scan import depth_control
from intuition_relief import input_rgb,load_model
parser = argparse.ArgumentParser(description="Fixed projected portrait ROI benchmark")
for arg in ('scan','roi','coarse','detail','depth_model','output'):
    parser.add_argument(arg,type=Path)
args=parser.parse_args()
if args.output.exists():
    parser.error('Choose a new output')
torch.set_num_threads(4)
scan=args.scan
spec=json.loads(args.roi.read_text())
info=json.loads((scan/'manifest.json').read_text())
if info['split']!='external_holdout' or info['input_kind']!='real_scan_synthetic_relighting':
    parser.error('Expected an independent, scan-derived relighting fixture')
if info['scan_sha256']!=spec['scan_sha256'] or info['facing']!=spec['source_face']:
    parser.error('The ROI geometry reference does not match this scan')
if digest(scan/'height.npz')!=spec['height_sha256']:
    parser.error('The ROI sampling lattice does not match this scan')
with np.load(scan/'height.npz',allow_pickle=False) as f:d,valid=f['height_mm'],f['valid']
assert list(d.shape)==spec['shape_yx']
g=np.stack(np.gradient(d))
valid=torch.nn.functional.max_pool2d(torch.from_numpy((~valid).astype(np.float32))[None,None],9,1,4)[0,0].numpy()==0
images=sorted(scan.glob('lighting-*.png'))
if len(images)!=4:
    parser.error('Expected four fixed light exposures')
x=np.stack([input_rgb(p,max(d.shape)) for p in images])
arch=digest(args.coarse)
native=predict(load_model(str(args.coarse)),[model(args.detail,arch)],x)[0]
v2=depth_control(x,args.depth_model,info['p01_p99_relief_span_mm'])
results={}
for name,(x0,y0,x1,y1) in spec['regions_xyxy'].items():
    if not (0<=x0<x1<=d.shape[1] and 0<=y0<y1<=d.shape[0]):
        raise ValueError(f'Invalid ROI: {name}')
    mask=np.zeros_like(valid)
    mask[y0:y1,x0:x1]=True
    mask&=valid
    assert mask.sum()>250
    edges=mask&(np.linalg.norm(g,axis=0)>.015)
    r=dict(samples=int(mask.sum()),edge_samples=int(edges.sum()),
           truth_centered_span_mm=float(np.ptp(np.percentile(d[mask],[10,90]))))
    for m,ys in [('native',native),('depth_v2',v2),('flat',np.zeros_like(native))]:
        rr=[]
        for z in ys:
            e=(z-d)[mask]; p=np.stack(np.gradient(z))
            a=dict(centered_mae_mm=float(np.abs(e-np.median(e)).mean()),
                   contrast_p90_p10_mm=float(np.ptp(np.percentile(z[mask],[10,90]))))
            if edges.any():a['slope_mae_mm_per_px']=float(np.abs(p[:,edges]-g[:,edges]).mean())
            rr.append(a)
        r[m]={k:float(np.mean([a[k] for a in rr])) for k in rr[0]}
    results[name]=r
report=dict(scope=spec['scope'],fixture_sha256=digest(scan/'height.npz'),roi_sha256=digest(args.roi),
            checkpoint_sha256={'native_coarse':arch, 'native_detail':digest(args.detail), 'depth_v2':digest(args.depth_model/'model.safetensors')},
            input_sha256=[digest(p) for p in images],results=results)
with args.output.open('x') as f:
    f.write(json.dumps(report,indent=2)+'\n')

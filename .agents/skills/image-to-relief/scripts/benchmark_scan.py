"""Benchmark local single-image predictions against a held-out real scan."""
import argparse
from pathlib import Path
import json
import os
import numpy as np

import torch
from torch.nn import functional as F

from benchmark_native import digest, model, predict
from intuition_relief import input_rgb, load_model


def scores(predictions, depth, hit):
    near_hole=F.max_pool2d(torch.from_numpy((~hit).astype(np.float32))[None,None],9,1,4)[0,0].numpy()>0
    valid=hit & ~near_hole
    def get_grad(z):
        return np.gradient(z)
    tgt=np.stack(get_grad(depth))
    edge=valid & (np.linalg.norm(tgt,axis=0)>.015)
    if not edge.any() or valid.sum()<30:
        raise ValueError('Insufficient trustworthy depth and slope points')
    rows=[]; centered=[]
    for z in predictions:
        p=z[valid]; truth=depth[valid]; e=p-truth
        center=float(np.median(e))
        centered.append(z-center)
        rows.append({
          'centered_mae_mm':float(np.abs(e-center).mean()),
          'edge_slope_mae_mm_per_px':float(np.abs(np.stack(get_grad(z))-tgt)[:,edge].mean()),
          'correlation':float(np.corrcoef(p,truth)[0,1]) if np.std(p)>1e-8 else 0.})
    return dict(by_lighting=rows, lighting_std_mm=float(np.stack(centered)[:,valid].std(axis=0).mean()),
                mean_over_lights={k:float(np.mean([r[k] for r in rows])) for k in rows[0]},
                valid_samples=int(valid.sum()), slope_samples=int(edge.sum()))


@torch.inference_mode()
def depth_control(x, model_dir, span):
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                      HF_HUB_DISABLE_TELEMETRY='1')
    from transformers import AutoModelForDepthEstimation
    net = AutoModelForDepthEstimation.from_pretrained(
        str(model_dir),local_files_only=True,trust_remote_code=False,use_safetensors=True).eval()
    h,w = x.shape[-2:]
    dims=tuple(max(14,round(d*518/max(h,w)/14)*14) for d in (h,w))
    x=F.interpolate(torch.from_numpy(x),dims,mode='bicubic',antialias=True,align_corners=False).clamp(0,1)
    x=(x-x.new_tensor([.485,.456,.406])[None,:,None,None])/x.new_tensor([.229,.224,.225])[None,:,None,None]
    ys=[]
    for a in x:
        d=net(pixel_values=a[None]).predicted_depth
        d=F.interpolate(d[:,None],(h,w),mode='bicubic',align_corners=False)[0,0].numpy()
        lo,hi=np.percentile(d,[2,98])
        ys.append(np.clip((d-lo)/max(1e-8,hi-lo),0,1)*span)
    return np.asarray(ys)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('fixture','coarse','baseline','candidate','output'):
        p.add_argument(name,type=Path)
    p.add_argument("--depth-model-dir",type=Path,help="Optional local Depth Anything V2 control; use percentiles as in STL export")
    a=p.parse_args()
    torch.set_num_threads(4)
    c=digest(a.coarse)
    base=load_model(str(a.coarse))
    nets=[model(w,c) for w in (a.baseline,a.candidate)]
    with np.load(a.fixture/'height.npz',allow_pickle=False) as f:
        depth,valid=f['height_mm'],f['valid']
    info=json.loads((a.fixture/'manifest.json').read_text())
    if info['input_kind']!='real_scan_synthetic_relighting' or info['split']!='external_holdout':
        p.error('Need an independent real scan fixture')
    images=sorted(a.fixture.glob('lighting-*.png'))
    if len(images)!=4:
        p.error('Need the four prespecified individual light exposures')
    x=np.stack([input_rgb(path,max(depth.shape)) for path in images])
    if x.shape[-2:] != depth.shape:
        p.error('Image and scan projection must have the same lattice')
    vals=predict(base,nets,x)
    report=dict(
        method='real-surface-v1',
        note='The mesh comes from a real scan; input images are synthetic relighting of a scaled front height field, not registered photographs.',
        fixture=info,
        calibration_sha256={w.name:digest(w) for w in [a.fixture/'height.npz',*images]},
        checkpoint_sha256=dict(coarse=c,baseline=digest(a.baseline),candidate=digest(a.candidate)),
        profiles={k:scores(z,depth,valid) for k,z in zip(('baseline','candidate'),vals)})
    report['profiles']['flat_control']=scores(np.zeros_like(vals[0]),depth,valid)
    if a.depth_model_dir:
        y=depth_control(x,a.depth_model_dir,info['p01_p99_relief_span_mm'])
        report['profiles']['depth_anything_v2_control']=scores(y,depth,valid)
        report['checkpoint_sha256']['depth_anything_v2_control']=digest(a.depth_model_dir/'model.safetensors')
    with a.output.open('x') as f:
        f.write(json.dumps(report,indent=2)+'\n')
    print(a.output)


if __name__=='__main__':
    main()

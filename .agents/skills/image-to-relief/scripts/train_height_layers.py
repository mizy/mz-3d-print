"""Train direct bands and a matched continuous control; evaluate independent geometry."""
import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch
from safetensors.torch import save_file
from torch.nn import functional as F

from height_layer_net import ARCH, HeightLayerNet, LEVELS, combine_layers, layer_loss
from intuition_relief import input_rgb
from train_mesh_relief import assets, geometry_patch, relight
from train_single import scenes


def normalized(z, valid=None):
    valid = np.isfinite(z) if valid is None else valid & np.isfinite(z)
    lo,hi = np.percentile(z[valid],(2,98))
    if hi-lo < 1e-6: lo,hi = np.min(z[valid]),np.max(z[valid])
    return np.where(valid,np.clip((z-lo)/max(1e-6,hi-lo),0,1),0).astype(np.float32)


def calibrated(z):
    # Preserve the common reference of paint / cut / raised fixtures across
    # different lighting. Do not independently stretch a nearly flat control.
    return np.clip((z+.38)/.86,0,1).astype(np.float32)


def ids(z):
    return np.floor(z*(LEVELS-1)+.5).astype(np.int64).clip(0,LEVELS-1)


def metrics(z, p, m=None):
    z = z.ravel() if m is None else z[m]
    p = p.ravel() if m is None else p[m]
    err = np.abs(z-p)
    ious = []
    for threshold in range(1,LEVELS):
        u,v = z>=threshold,p>=threshold
        if np.any(u|v):
            ious.append(float(np.sum(u&v)/np.sum(u|v)))
    return {'mae_bands':float(err.mean()),'exact':float((err==0).mean()),
            'predicted_band_histogram':np.bincount(p,minlength=8).tolist(),
            'within_one':float((err<=1).mean()),'nested_mean_iou':float(np.mean(ious)) if ious else None}


@torch.inference_mode()
def outputs(net, control, x):
    rgb=torch.from_numpy(np.stack(x))
    layers, _, _=combine_layers(net(rgb))
    return layers.numpy(), ids(control(rgb)[:,0].sigmoid().numpy())


def grouped_rows(data, rng, n, held=False):
    for i in range(n):
        name, cat, geom = data[i % len(data)]
        z = geometry_patch(geom,rng,i if held else None)
        u = normalized(z)
        for angle in ((-2.25,1.05) if held else (None,)):
            yield cat,name, relight(z,rng,angle),u


@torch.inference_mode()
def evaluate(net,control,held,real):
    synth = {}
    for cat in ('pattern','character'):
        rows=list(grouped_rows([r for r in held if r[1]==cat],np.random.default_rng(712),8,True))
        truth=ids(np.stack([r[3] for r in rows]))
        a,b=outputs(net,control,[r[2] for r in rows])
        synth[cat]={'frames':len(rows),'objects':sorted({r[1] for r in rows}),
                    'direct':metrics(truth,a),'continuous':metrics(truth,b)}
    paint, groove, ridge = {k:[] for k in ('direct','continuous')}, [], []
    for family in ('wave','ring'):
        for i in range(12):
            cases=list(scenes(891011+19*i,family,True))
            a,b=outputs(net,control,[row[1] for row in cases])
            center=cases[1][3]
            if not center.any():continue
            m=torch.from_numpy(center.astype(np.float32))[None,None]
            pool=lambda k:F.max_pool2d(m,k,1,k//2)[0,0].numpy()>0
            side=pool(11)&~pool(7)
            if not side.any():continue
            contrast=lambda x:float(x[center].mean()-x[side].mean())
            for key,p in [('direct',a),('continuous',b)]:
                paint[key].append(float(np.mean(p[1]!=p[0])))
            groove.append([contrast(a[2])<-.15,contrast(b[2])<-.15])
            ridge.append([contrast(a[4])>.15,contrast(b[4])>.15])
    real_rows={}
    for path in sorted(real.glob('*/registered.npz')) if real else ():
        with np.load(path,allow_pickle=False) as f:
            z=f['height_relative']; m=f['valid'].astype(bool)&np.isfinite(z)
        image=input_rgb(path.with_name('photo.png'),max(z.shape))
        if image.shape[1:]!=z.shape:raise ValueError(f'Misaligned shape: {path}')
        # Keep one full-photo view. Metric targets are the independent registered
        # surfaces; no real stone photo participates in training.
        x=F.interpolate(torch.from_numpy(image)[None],scale_factor=.5,mode='bilinear',
                        align_corners=False,antialias=True)
        small=x[0].numpy()
        a,b=outputs(net,control,[small])
        y=ids(normalized(z,m))[::2,::2]
        mask=m[::2,::2]
        real_rows[path.parent.name]={'direct':metrics(y,a[0],mask),'continuous':metrics(y,b[0],mask)}
    return {'relit_whole_object_holdout':synth, 'synthetic_controls':{
        'columns':['direct','continuous'],'n':len(groove),
        'groove_correct':np.asarray(groove).sum(0).tolist(),'ridge_correct':np.asarray(ridge).sum(0).tolist(),
        'paint_only_changed_fraction':{k:float(np.mean(v)) for k,v in paint.items()}},
        'real_scan_photos_same_site':real_rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('labels',type=Path); p.add_argument('run',type=Path)
    p.add_argument('--steps',type=int,default=240)
    p.add_argument('--real',type=Path)
    p.add_argument('--balance',action='store_true',help='Use train-only frequency and geometric edge weights for both heads')
    a=p.parse_args()
    if a.steps<1:p.error('steps must be positive')
    a.run.mkdir(parents=True)
    torch.set_num_threads(4);torch.manual_seed(64021)
    data=assets(a.labels); rng=np.random.default_rng(64021)
    net=HeightLayerNet()
    control=HeightLayerNet(continuous=True)
    # Identical starting feature weights and batches; only the output head
    # and its objective differ.
    control.load_state_dict({**control.state_dict(),**{k:v for k,v in net.state_dict().items()
                                                       if not k.startswith('head.')}})
    opt=torch.optim.AdamW([*net.parameters(),*control.parameters()],lr=.0018)
    for i in range(a.steps):
        rows=[(x,u) for _,_,x,u in grouped_rows(data['train'][i%len(data['train']):] +
              data['train'][:i%len(data['train'])],rng,4)]
        rows += [(x,calibrated(z)) for _,x,z,_,_ in scenes(int(rng.integers(2**32)),('spline','ring','wave')[i%3])]
        x=torch.from_numpy(np.stack([r[0] for r in rows]))
        y=np.stack([r[1] for r in rows])
        target=torch.from_numpy(y)
        bands=torch.from_numpy(ids(y))
        c=control(x)[:,0].sigmoid()
        if a.balance:
            freq=bands.flatten().bincount(minlength=8).clamp_min(1).float()
            weight=freq[bands].rsqrt()
            local_hi=F.max_pool2d(target[:,None],5,1,2)[:,0]
            local_lo=-F.max_pool2d(-target[:,None],5,1,2)[:,0]
            weight=weight*(1+3*(local_hi-local_lo).clamp(0,.5))
            l=layer_loss(net(x),bands,weight)
            r=(F.smooth_l1_loss(c,target,beta=.08,reduction='none')*weight).sum()/weight.sum()
        else:
            l=layer_loss(net(x),bands)
            r=F.smooth_l1_loss(c,target,beta=.08)
        opt.zero_grad(); (l+r).backward();opt.step()
        if (i+1)%max(1,a.steps//4)==0:print(i+1,round(float(l.detach()),4),round(float(r.detach()),4),flush=True)
    report={'seed':64021,'steps':a.steps,'architecture':ARCH,'balanced':a.balance,
            'holdout_not_used_to_tune':True,'train_meshes':[r[0] for r in data['train']],
            'results':evaluate(net.eval(),control.eval(),data['holdout'],a.real),
            'promotion':'none: experimental head; compare independently to established production baselines'}
    save_file(net.state_dict(),a.run/'direct.safetensors',metadata={'architecture':ARCH})
    save_file(control.state_dict(),a.run/'continuous.safetensors')
    (a.run/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    main()

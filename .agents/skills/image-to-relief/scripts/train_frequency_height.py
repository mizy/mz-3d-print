"""Matched RGB versus explicit frequency inputs; train and export an experimental comparison."""
import argparse
import json
import os
from pathlib import Path
import numpy as np
import torch
from safetensors.torch import save_file
from torch.nn import functional as F

from benchmark_layer_halo import cases, analyze
from frequency_height import ARCH, FrequencyHeight, bands
from height_layer_net import layer_loss, combine_layers
from train_height_layers import calibrated, grouped_rows, ids, evaluate
from train_single import SIZE, scenes
from train_mesh_relief import assets


class DirectHead(torch.nn.Module):
    def __init__(self,model):
        super().__init__()
        self.model=model

    def forward(self,x):
        return self.model(x)[0]


class AsContinuousControl(torch.nn.Module):
    # Return a scalar whose existing rounding exactly reproduces the raw-RGB
    # eight-band control's argmax, so that both use the same scorer.
    def __init__(self,model):
        super().__init__()
        self.model=model

    def forward(self,x):
        b=combine_layers(self.model(x)[0])[0][:,None].float()
        return torch.logit(b/7,eps=.0001)


def geometry_loss(maps,truth):
    ref=torch.cat(bands(truth[:,None]),1)
    fine=(maps-ref).abs().mean((-2,-1)).mean(0)
    return (fine*torch.tensor([1.,1.5,2.],device=fine.device)).sum()


def controlled_examples(rng, identifiable=False):
    # Random open ribbons, not the fixed circular benchmark. Paired frames
    # share geometry and camera; only the lighting or glow changes.
    y,x=np.meshgrid(np.linspace(-1,1,SIZE),np.linspace(-1,1,SIZE),indexing='ij')
    dx=x-rng.uniform(-.24,.24);dy=y-rng.uniform(-.22,.22)
    phi=np.arctan2(dy,dx)
    radius=rng.uniform(.29,.59)+rng.uniform(.04,.14)*np.cos(2*phi+rng.uniform(-3,3))
    edge=np.exp(-.5*((np.hypot(dx,dy)-radius)/rng.uniform(.065,.14))**2)
    edge*=np.clip((np.cos(phi+rng.uniform(-3,3))+.52)*3,0,1)
    gain=rng.uniform(.17,.31);angle=rng.uniform(-3,3)
    tint=rng.uniform(.55,.78,3)
    if identifiable:
        angle=.30+rng.uniform(-.34,.34)
    for amplitude, glow, azimuth in ((0,0,angle),(0,gain,angle),
                                     (gain,0,angle),(gain,0,angle+np.pi),
                                     (-gain,0,angle),(-gain,0,angle+np.pi)):
        z=amplitude*edge
        gy,gx=np.gradient(z,5/(SIZE-1))
        if identifiable:
            # Use two elevations, not an opposite azimuth. Keep lighting in
            # the same band of directions for both signed geometries.
            elevation=.63 if azimuth==angle else .88
            cosine=(np.sin(elevation)-np.cos(elevation)*(np.cos(angle)*gx+np.sin(angle)*gy))/np.sqrt(1+gx*gx+gy*gy)
        else:
            cosine=(.68-.74*np.cos(azimuth)*gx-.74*np.sin(azimuth)*gy)/np.sqrt(1+gx*gx+gy*gy)
        rgb=tint[None,None,:]*(.26+.74*np.maximum(cosine[...,None],0))+glow*edge[...,None]
        yield np.float32(rgb.clip(0,1).transpose(2,0,1)),calibrated(z)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('labels',type=Path);p.add_argument('run',type=Path)
    p.add_argument('--real',type=Path);p.add_argument('--steps',type=int,default=300)
    p.add_argument('--controlled',action='store_true')
    a=p.parse_args()
    if a.steps<1:p.error('Use positive steps')
    a.run.mkdir(parents=True)
    torch.set_num_threads(4);torch.manual_seed(91362)
    rng=np.random.default_rng(91362)
    light_rng=np.random.default_rng(741103)
    data=assets(a.labels)
    f=FrequencyHeight(True)
    raw=FrequencyHeight(False)
    raw.load_state_dict(f.state_dict())
    opt=torch.optim.AdamW([*f.parameters(),*raw.parameters()],lr=.0012)
    for i in range(a.steps):
        perm=i%len(data['train'])
        rows=[(x,u) for _,_,x,u in grouped_rows(data['train'][perm:]+data['train'][:perm],rng,4)]
        rows += [(x,calibrated(z)) for _,x,z,_,_ in scenes(int(rng.integers(2**32)),('spline','ring','wave')[i%3])]
        if a.controlled and i%2==0:
            rows=rows[:3]+list(controlled_examples(light_rng))
        x=torch.from_numpy(np.stack([r[0] for r in rows]))
        y=torch.from_numpy(np.stack([r[1] for r in rows]))
        q=torch.from_numpy(ids(y.numpy()))
        counts=q.flatten().bincount(minlength=8).clamp_min(1).float()
        w=counts[q].pow(-.75 if a.controlled else -.5)
        out=[m(x) for m in (f,raw)]
        loss=sum(layer_loss(z,q,w)+3*geometry_loss(m,y) for z,m in out)
        opt.zero_grad();loss.backward();opt.step()
        if (i+1)%max(1,a.steps//4)==0:print(i+1,float(loss.detach()),flush=True)

    result=evaluate(DirectHead(f.eval()),AsContinuousControl(raw.eval()),data['holdout'],a.real)
    check=list(cases())
    x=torch.from_numpy(np.stack([r[3] for r in check]))
    with torch.inference_mode():
        halo={k:analyze(check,combine_layers(m(x)[0])[0].numpy()) for k,m in (
            ('frequency',f),('raw_rgb',raw))}
    for key,m in [('frequency',f),('raw_rgb',raw)]:
        save_file(m.state_dict(),a.run/(key+'.safetensors'),
                  metadata={'architecture':ARCH,'split':str(m.split),'steps':str(a.steps)})
    report={'architecture':ARCH,'controlled_and_reweighted':a.controlled,'seed':91362,'steps':a.steps,
            'comparison_key':{'direct':'frequency bands','continuous':'raw RGB control with the same height-map branches and eight-band head (not a continuous output)'},
            'results':result,'isolated_halo':halo,'promotion':'none'}
    (a.run/'report.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

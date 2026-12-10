"""Fixed synthetic light/appearance controls for the frozen eight-layer network."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import torch
from safetensors import safe_open
from safetensors.torch import load_file

from height_layer_net import ARCH, HeightLayerNet


def cases(size=96):
    u = np.linspace(-1, 1, size)
    y,x = np.meshgrid(u,u,indexing='ij')
    for variant,(cx,cy,r) in enumerate(((0.,0.,.55),(-.20,.10,.47),(.17,.14,.58))):
        dist = np.hypot(x-cx,y-cy)-r
        ring = np.exp(-.5*(dist/.065)**2)
        crest = np.abs(dist)<.032
        shoulder0, shoulder1 = (dist<-.12)&(dist>-.19), (dist>.12)&(dist<.19)
        # Fixed background, diffuse response, exposure and deterministic sensor noise.
        tint = np.array([.61,.65,.70],dtype=np.float64)
        noise = np.random.default_rng(9542+variant).normal(0,.0012,(size,size,3))
        groups = (('flat',0.,0.),('halo',0.,.26),('ridge',.26,0.),('groove',-.26,0.))
        for name,amplitude,appearance in groups:
            z=amplitude*ring
            dy,dx=np.gradient(z,8/(size-1))
            nz=1/np.sqrt(1+dx*dx+dy*dy)
            for azimuth in (.3,.3+np.pi):
                # Only azimuth changes between the two inputs for each object state.
                lx,ly=.78*np.cos(azimuth),.78*np.sin(azimuth)
                diffuse = (.625 - lx*dx - ly*dy)*nz
                rgb = tint[None,None,:]*(.30+.70*np.maximum(0,diffuse[...,None]))
                rgb += appearance*ring[...,None] + noise
                rgb = np.clip(rgb,0,1).astype(np.float32).transpose(2,0,1).copy()
                yield variant,name,azimuth,rgb,z,crest,shoulder0,shoulder1


def decode(p):
    """Mode and lower median in fixed order; cumulative occupancy stays nested."""
    return {'mode':p.argmax(1),
            'median':(p.cumsum(1)[:,:-1] < .5).sum(1)}


def profile(q,center,left,right):
    c,l,r=(float(q[m].mean()) for m in (center,left,right))
    # Both shoulders must clear the center. A one-sided high edge is not a groove.
    return {'ridge': c-max(l,r), 'groove':min(l,r)-c,
            'contrast':c-(l+r)/2}


def analyze(rows, labels):
    output={}
    for v in sorted({r[0] for r in rows}):
        d={}
        for j,(var,name,a,_,z,c,l,r) in enumerate(rows):
            if v!=var:continue
            light=0 if a<1 else 1
            d[name,light] = labels[j]
            if name in ('ridge','groove'):
                sign=profile(labels[j],c,l,r)
                output.setdefault(name,[]).append({**sign,
                    'correct':bool(sign[name] >= .5),'case':[v,light]})
            if name=='halo':
                changed=(labels[j]!=d['flat',light])
                output.setdefault('halo',[]).append({
                    'ring_changed_fraction':float(changed[c].mean()),
                    'all_changed_fraction':float(changed.mean()),'case':[v,light]})
        for name in ('ridge','groove'):
            a,b=d[name,0],d[name,1]
            output.setdefault('same_geometry_drift',[]).append({
                'name':name,'case':v,'changed_fraction':float(np.mean(a!=b)),
                'band_mae':float(np.abs(a-b).mean())})
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('weights',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    if a.output.exists():p.error('Choose a new report path')
    with safe_open(a.weights,framework='pt',device='cpu') as f:
        if (f.metadata() or {}).get('architecture')!=ARCH:
            p.error('Expected direct-layer weights')
    torch.set_num_threads(4)
    rows=list(cases())
    model=HeightLayerNet().eval()
    model.load_state_dict(load_file(a.weights))
    with torch.inference_mode():
        probs=model(torch.from_numpy(np.stack([r[3] for r in rows]))).softmax(1)
        labels={key:value.cpu().numpy() for key,value in decode(probs).items()}
    results={key:analyze(rows,pred) for key,pred in labels.items()}
    report={'frozen_architecture':ARCH,'weights_sha256':sha256(a.weights.read_bytes()).hexdigest(),
            'kind':'script-generated controls only; not human portrait or real depth validation',
            'image_count':len(rows),'fixed_pair':'light azimuth only; separate fixed-light glow',
            'tolerance_bands':.5,'results':results,'promotion':'none'}
    a.output.write_text(json.dumps(report,indent=2)+'\n')
    for k,r in results.items():
        print(k,{name:sum(q['correct'] for q in r[name]) for name in ('ridge','groove')},
              'halo',float(np.mean([q['ring_changed_fraction'] for q in r['halo']])),
              'drift',float(np.mean([q['band_mae'] for q in r['same_geometry_drift']])))


if __name__=='__main__':
    main()

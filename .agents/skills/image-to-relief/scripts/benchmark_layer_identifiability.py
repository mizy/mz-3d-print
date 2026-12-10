"""Audit exact RGB collisions and separately score light-controlled geometry."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import torch
from safetensors.torch import load_file

from benchmark_layer_halo import cases, decode, profile
from frequency_height import FrequencyHeight
from train_frequency_height import controlled_examples


def ambiguous_groups(pairs):
    groups=defaultdict(set)
    for x,y in pairs:
        h=lambda a:sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
        groups[h(x)].add(h(y))
    return sum(len(ys)>1 for ys in groups.values())


def fixed_light_rows():
    n=96
    u=np.linspace(-1,1,n)
    y,x=np.meshgrid(u,u,indexing='ij')
    for v,(cx,cy,r) in enumerate(((0.,0.,.55),(-.20,.10,.47),(.17,.14,.58))):
        dist=np.hypot(x-cx,y-cy)-r
        ring=np.exp(-.5*(dist/.065)**2)
        masks=(np.abs(dist)<.032, (dist<-.12)&(dist>-.19),(dist>.12)&(dist<.19))
        tint=np.array([.61,.65,.70])
        noise=np.random.default_rng(9542+v).normal(0,.0012,(n,n,3))
        for exposure,e in enumerate((.61,.93)):
            # Same direction, exposure and appearance for opposite geometries;
            # second condition varies elevation but does not reverse the light.
            az=.30
            lx,ly=np.cos(e)*np.cos(az),np.cos(e)*np.sin(az)
            for kind, amplitude, brightness in (('flat',0,0),('halo',0,.26),
                                               ('ridge',.26,0),('groove',-.26,0)):
                z=amplitude*ring
                zy,zx=np.gradient(z,8/(n-1))
                diffuse=(np.sin(e)-lx*zx-ly*zy)/np.sqrt(1+zx*zx+zy*zy)
                rgb=tint[None,None,:]*(.30+.70*np.maximum(diffuse[...,None],0))
                rgb=np.clip(rgb+brightness*ring[...,None]+noise,0,1).astype(np.float32).transpose(2,0,1)
                yield v,exposure,kind,rgb,z,masks


def score(rows, labels):
    collected=defaultdict(list)
    for (v,e,kind,_,__,masks),band in zip(rows,labels):
        if kind=='flat':
            flat=band
        elif kind=='halo':
            collected[kind].append(float(np.mean(band[masks[0]]!=flat[masks[0]])))
        else:
            collected[kind].append(float(profile(band,*masks)[kind]))
    return {'halo_changed_core_fraction':float(np.mean(collected['halo'])),
            'signed_case_counts':{k:len(collected[k]) for k in ('ridge','groove')},
            'signed_pass_counts':{k:int(np.sum(np.asarray(collected[k])>=.5)) for k in ('ridge','groove')},
            'signed_profile_bands':{k:collected[k] for k in ('ridge','groove')}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path);p.add_argument('weights',nargs='+',type=Path)
    args=p.parse_args()
    torch.set_num_threads(4)
    paired=list(cases())
    exact=ambiguous_groups((x,z) for _,_,_,x,z,*_ in paired)
    training=[r for seed in range(20) for r in controlled_examples(np.random.default_rng(389077+seed))]
    rows=list(fixed_light_rows())
    if ambiguous_groups((x,z) for _,_,_,x,z,_ in rows):
        raise RuntimeError('Conflicting signed control')
    images=torch.from_numpy(np.stack([r[3] for r in rows]))
    results={}
    for weights in args.weights:
        model=FrequencyHeight().eval()
        model.load_state_dict(load_file(weights))
        with torch.inference_mode():
            probs=model(images)[0].softmax(1)
        results[weights.stem]={'sha256':sha256(weights.read_bytes()).hexdigest(),
            'fixed_light':{k:score(rows,v.numpy()) for k,v in decode(probs).items()}}
    report={'previous_mirrored_fixture':{'identical_rgb_groups_with_opposite_height':exact,
              'signed_count':12,'upper_bound_on_deterministic_signed_passes':12-exact},
            'training_probe':{'examples':len(training),'identical_rgb_groups_with_opposite_height':ambiguous_groups(training)},
            'fixed_light':{'images':len(rows),'contradictory_rgb_groups':0,
              'description':'Synthetic fixed near-upper-left light, two elevations, same appearance for opposite geometries.'},
            'frozen_results':results,'promotion':'none'}
    with args.output.open('x') as f:
        f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':
    main()

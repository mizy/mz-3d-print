"""Test whether a same-geometry consistency loss helps without flattening real features."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import torch
from safetensors.torch import load_file, save_file
from torch.nn import functional as F

from benchmark_layer_halo import analyze, cases
from frequency_height import ARCH, FrequencyHeight
from height_layer_net import combine_layers, layer_loss
from train_frequency_height import AsContinuousControl, DirectHead, controlled_examples, geometry_loss
from train_height_layers import evaluate, grouped_rows, ids
from train_mesh_relief import assets


def paired_loss(logits):
    p=logits[-6:].softmax(1)
    # Compare soft nested masks for (flat, apparent glow), (ridge light A/B)
    # and (groove light A/B), not across different geometries.
    above=p.flip(1).cumsum(1).flip(1)[:,1:]
    return (above[::2]-above[1::2]).abs().mean()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('labels','start','run'):p.add_argument(name,type=Path)
    p.add_argument('--steps',type=int,default=384)
    p.add_argument('--real',type=Path)
    a=p.parse_args()
    if a.steps<1:p.error('Expected positive steps')
    a.run.mkdir(parents=True)
    torch.set_num_threads(4);torch.manual_seed(712301)
    rng=np.random.default_rng(712301)
    data=assets(a.labels)
    proposed, control = FrequencyHeight(),FrequencyHeight()
    for m in (proposed,control):m.load_state_dict(load_file(a.start))
    opt=torch.optim.AdamW([*proposed.parameters(),*control.parameters()],lr=.00065)
    decay=torch.optim.lr_scheduler.CosineAnnealingLR(opt,a.steps,eta_min=.00018)
    for i in range(a.steps):
        train=data['train'];j=i%len(train)
        rows=[(x,u) for _,_,x,u in grouped_rows(train[j:]+train[:j],rng,3)]
        rows.extend(controlled_examples(rng))
        x=torch.from_numpy(np.stack([r[0] for r in rows]))
        y=torch.from_numpy(np.stack([r[1] for r in rows]))
        labels=torch.from_numpy(ids(y.numpy()))
        weights=labels.flatten().bincount(minlength=8).clamp_min(1).float()[labels].pow(-.75)
        outputs=[m(x) for m in (proposed,control)]
        loss=sum(layer_loss(logits,labels,weights)+3*geometry_loss(maps,y) for logits,maps in outputs)
        loss=loss+.9*paired_loss(outputs[0][0])
        opt.zero_grad();loss.backward();opt.step();decay.step()
        if (i+1)%max(1,a.steps//4)==0:print(i+1,float(loss.detach()),flush=True)
    r=evaluate(DirectHead(proposed.eval()),AsContinuousControl(control.eval()),data['holdout'],a.real)
    rows=list(cases())
    x=torch.from_numpy(np.stack([entry[3] for entry in rows]))
    with torch.inference_mode():
        halo={key:analyze(rows,combine_layers(m(x)[0])[0].numpy()) for key,m in (
            ('pair_consistency',proposed),('matched_no_pair_loss',control))}
    report={'seed':712301,'steps':a.steps,'initial_sha256':sha256(a.start.read_bytes()).hexdigest(),
            'comparison_key':{'direct':'paired consistency','continuous':'same frequency architecture and samples, no paired consistency'},
            'results':r,'isolated_controls':halo,'promotion':'not automatic'}
    for key,m in [('paired',proposed),('control',control)]:
        save_file(m.state_dict(),a.run/(key+'.safetensors'),metadata={'architecture':ARCH,'split':'True'})
    (a.run/'report.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

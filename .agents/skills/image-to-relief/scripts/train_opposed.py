"""Train the experimental opposite-light relief residual CNN locally."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import torch
from safetensors import safe_open
from safetensors.torch import load_file, save_file
from torch import nn
from torch.nn import functional as F
from opposed_data import CLASSES, opposite_scene
from train_detail import DETAIL_MM, SIZE, X, Y, render

ID='opposed-cnn-v1'


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.entry=nn.Conv2d(13,20,5,padding=2)
        self.blocks=nn.ModuleList(nn.Conv2d(20,20,3,padding=d,dilation=d) for d in (1,2,4,2,1))
        self.out=nn.Conv2d(20,1,1)

    def forward(self,pair,angle):
        a,b=pair.unbind(1)
        half=(a+b)/2
        change=(a-b)/(a+b+.12)
        c=angle.cos().view(-1,1,1,1)
        s=angle.sin().view(-1,1,1,1)
        # Feed the original exposures and direction-aware differences; the learned
        # residual head, not a brightness-to-height rule, predicts metric detail.
        feat=torch.cat((a,b,half,change*c, (change*s).mean(1,keepdim=True)),1)
        v=F.silu(self.entry(feat))
        for block in self.blocks:
            v=v+.55*F.silu(block(v))
        return self.out(v)[:,0]


def pack(rows):
    return tuple(torch.from_numpy(np.stack(v).astype(t,copy=False))
                 for v,t in zip(zip(*rows),(np.float32,np.float32,bool,np.float32)))


def data(seed, family, held=False, flat=False):
    return opposite_scene(seed,X,Y,render,family=family,held_light=held,flat=flat)


def load_real(directory):
    rows=[]
    for file in sorted(directory.glob('*.npz')):
        with np.load(file,allow_pickle=False) as z:
            a,b,d=z['first_rgb'],z['opposite_rgb'],z['detail_mm']
            angle=float(z['first_light_deg'])
            if a.shape!=(SIZE,SIZE,3) or b.shape!=a.shape or a.dtype!=np.uint8 or b.dtype!=np.uint8:
                raise ValueError(f'{file}: expected co-registered 72x72 uint8 RGB pair')
            if d.shape!=(SIZE,SIZE) or not np.isfinite(d).all() or abs(d).max()>DETAIL_MM or not math.isfinite(angle):
                raise ValueError(f'{file}: invalid signed mm heights or light direction')
            mask=z['focus_mask'].astype(bool) if 'focus_mask' in z else np.abs(d)>.02
            if mask.shape!=d.shape:
                raise ValueError(f'{file}: focus mask must match the height map')
            rows.append((np.stack([a,b]).transpose(0,3,1,2).astype(np.float32)/255,
                         d.astype(np.float32),mask,np.deg2rad(angle)))
    if not rows:
        raise ValueError(f'No paired samples: {directory}')
    return rows


@torch.inference_mode()
def evaluate(net, seed, real=None, n=40):
    result={}
    for sector in (False,True):
        for j,family in enumerate(('wave','ring')):
            for flat in (False,True):
                groups=[data(seed+10000*j+1000*int(flat)+i,family,sector,flat) for i in range(n)]
                for k,name in enumerate(CLASSES):
                    frames,z,m,angle=pack([g[k] for g in groups])
                    pred=torch.cat([net(frames[i:i+8],angle[i:i+8]) for i in range(0,n,8)])*DETAIL_MM
                    center=(pred*m).sum((1,2))/m.sum((1,2))
                    target=(z*m).sum((1,2))/m.sum((1,2))
                    key=f'{("held" if sector else "seen")}/{family}/{("flat" if flat else "curved")}/{name}'
                    result[key]={'n':n,'center_mean_mm':float(center.mean()),
                                 'target_mean_mm':float(target.mean()),
                                 'false_center_p95_mm':float(np.quantile(center.abs().numpy(),.95)) if k<2 else None,
                                 'false_pixel_p95_mm':float(np.quantile(pred[m].abs().numpy(),.95)) if k<2 else None,
                                 'recess_over_0_03':float((center<-.03).float().mean()) if k>=2 else None,
                                 'feature_mae_mm':float((pred-z)[m].abs().mean())}
    if real:
        x,z,m,a=pack(real)
        y=torch.cat([net(x[i:i+8],a[i:i+8]) for i in range(0,len(x),8)])*DETAIL_MM
        result['real_paired_heldout']={'n':len(x),'mae_mm':float((y-z).abs().mean()),
                                     'feature_mae_mm':float((y-z)[m].abs().mean()) if m.any() else None}
    return result


def train(a):
    report=a.checkpoint.with_suffix('.validation.json')
    if a.checkpoint.exists() or report.exists():
        raise FileExistsError('Choose a new checkpoint name')
    rt=rv=[]
    if a.real_train or a.real_val:
        if not a.real_train or not a.real_val or a.real_train.resolve()==a.real_val.resolve():
            raise ValueError('Separate real train/validation folders are required')
        if {p.name for p in a.real_train.glob('*.npz')} & {p.name for p in a.real_val.glob('*.npz')}:
            raise ValueError('Duplicate real paired-data names across splits')
        rt,rv=load_real(a.real_train),load_real(a.real_val)
    torch.manual_seed(a.seed)
    rng=np.random.default_rng(a.seed)
    net=Net()
    if a.init: net.load_state_dict(load_file(a.init))
    opt=torch.optim.AdamW(net.parameters(),lr=a.lr)
    for step in range(a.steps):
        rows=[]
        for _ in range(a.batch//4):
            rows+=data(int(rng.integers(2**32)),'spline',flat=bool(rng.random()<.5))
        if rt: rows += [rt[int(rng.integers(len(rt)))] for _ in range(max(1,a.batch//2))]
        x,z,m,angle=pack(rows)
        y=net(x,angle)
        z=z/DETAIL_MM
        pos=F.smooth_l1_loss(y,z,reduction='none',beta=.08)
        local=(pos*m).sum((1,2))/m.sum((1,2)).clamp(min=1)
        delta=y-z
        loss=.55*local.mean()+.45*pos.mean()
        loss+=.19*((delta[:,1:]-delta[:,:-1]).abs().mean()+(delta[:,:,1:]-delta[:,:,:-1]).abs().mean())
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if (step+1) % max(1,a.steps//4)==0: print(step+1,round(loss.item(),5),flush=True)
    results=evaluate(net.eval(),a.seed+9827,rv)
    a.checkpoint.parent.mkdir(parents=True,exist_ok=True)
    save_file(net.state_dict(),a.checkpoint,metadata={'architecture':ID})
    with report.open('x') as f:
        json.dump({'seed':a.seed,'steps':a.steps,'real_train':len(rt),'sets':results},f,indent=2)
    print(report)


@torch.inference_mode()
def infer(a):
    with safe_open(a.checkpoint,framework='pt',device='cpu') as f:
        if (f.metadata() or {}).get('architecture')!=ID:
            raise ValueError('An opposed-light checkpoint is required')
    arr=np.load(a.images,allow_pickle=False)
    if arr.dtype!=np.uint8 or arr.ndim!=4 or arr.shape[0]!=2 or arr.shape[-1]!=3 or min(arr.shape[1:3])<2:
        raise ValueError('Need two registered RGB images of identical dimensions')
    net=Net().eval()
    net.load_state_dict(load_file(a.checkpoint))
    h,w=arr.shape[1:3]
    size=tuple(max(2,min(896,round(q*min(1.0,3.55*a.width_mm/w,640/max(h,w))))) for q in (h,w))
    x=torch.from_numpy(arr.transpose(0,3,1,2).copy()).float()/255
    if size!=(h,w): x=F.interpolate(x,size=size,mode='bilinear',align_corners=False,antialias=True)
    x=F.pad(x,(16,16,16,16),mode='replicate')
    z=(net(x[None],torch.tensor([np.deg2rad(a.angle_deg)],dtype=torch.float32))[0,16:-16,16:-16]*DETAIL_MM).numpy()
    if not np.isfinite(z).all(): raise ValueError('Nonfinite residual')
    with a.output.open('xb') as f:
        np.save(f,np.clip(z,-DETAIL_MM,DETAIL_MM),allow_pickle=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    t=sub.add_parser('train')
    t.add_argument('checkpoint',type=Path); t.add_argument('--steps',type=int,default=1600)
    t.add_argument('--batch',type=int,default=8); t.add_argument('--seed',type=int,default=32)
    t.add_argument('--lr',type=float,default=.0025); t.add_argument('--init',type=Path)
    t.add_argument('--real-train',type=Path); t.add_argument('--real-val',type=Path)
    q=sub.add_parser('predict')
    q.add_argument('images',type=Path); q.add_argument('output',type=Path); q.add_argument('checkpoint',type=Path)
    q.add_argument('angle_deg',type=float); q.add_argument('width_mm',type=float)
    a=p.parse_args(); torch.set_num_threads(4)
    if a.cmd=='train':
        if a.checkpoint.suffix!='.safetensors' or a.steps<1 or a.batch<4 or a.batch%4 or not 0<a.lr<.1:
            p.error('Need .safetensors checkpoint, positive steps and batch divisible by 4')
        train(a)
    else:
        if not math.isfinite(a.angle_deg) or not 0<a.width_mm<float('inf'):
            p.error('Need finite angle and positive width')
        infer(a)


if __name__=='__main__':
    main()

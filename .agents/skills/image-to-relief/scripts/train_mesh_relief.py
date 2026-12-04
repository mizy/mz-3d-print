"""Fine-tune the single-image model with signed heights from full held-out meshes."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F
from safetensors.torch import load_file, save_file

from train_single import ARCH, ReliefNet, SCALE, SIZE, X, Y, scenes


def assets(directory):
    sets = {'train': [], 'holdout': []}
    seen = {}
    for name in sorted(directory.glob('*.npz')):
        with np.load(name,allow_pickle=False) as s:
            split, cat = str(s['split']), str(s['category'])
            g, sha = str(s['group']),str(s['source_sha256'])
            for key in ('group:'+g, 'sha:'+sha):
                if key in seen and seen[key]!=split:
                    raise ValueError(f'Train/validation leakage: {key}')
                seen[key]=split
            sets[split].append((name.stem,cat,s['height_mm']))
    if any({x[1] for x in rows}!={'pattern','character'} for rows in sets.values()):
        raise ValueError('Require character and pattern assets in both splits')
    return sets


def geometry_patch(field,rng,index=None):
    h,w = field.shape
    n = min(h,w)
    width = max(SIZE,min(n,round(n*rng.uniform(.22,1.02) if index is None else n*(.48,.70,1)[index%3])))
    best,zspan = None,-1
    for _ in range(5):
        y,x = rng.integers(h-width+1),rng.integers(w-width+1)
        z = field[y:y+width,x:x+width].copy()
        span=np.quantile(z,.97)-np.quantile(z,.03)
        if span>zspan:
            best,zspan=z,span
    return F.interpolate(torch.from_numpy(best.copy())[None,None],(SIZE,SIZE),
                         mode='bilinear',align_corners=False,antialias=True)[0,0].numpy()


def relight(height,rng,angle=None,paint=True):
    angle = rng.uniform(-np.pi,np.pi) if angle is None else angle
    el = rng.uniform(.22,1.12)
    a,b,c = np.cos(angle)*np.cos(el),np.sin(angle)*np.cos(el),np.sin(el)
    dy,dx = np.gradient(height,20/(SIZE-1))
    den = np.sqrt(1 + dx*dx + dy*dy)
    lambert = np.maximum(0,(c-a*dx-b*dy)/den)
    # Geometric self-shadow in the orthographic hit field, checked along the light ray.
    yy,xx = np.mgrid[:SIZE,:SIZE]
    shadow=np.zeros_like(height,bool)
    for step in (2,4,7,11):
        xn=xx+round(step*np.cos(angle)); yn=yy+round(step*np.sin(angle))
        ok=(xn>=0)&(xn<SIZE)&(yn>=0)&(yn<SIZE)
        shadow |= ok & (height[yn.clip(0,SIZE-1),xn.clip(0,SIZE-1)] >
                       height + step*(20/(SIZE-1))*np.tan(el)+.01)
    power = rng.uniform(10,56)
    half = np.array([a,b,1+c]); half /= np.linalg.norm(half)
    spec=np.maximum(0,(half[2]-half[0]*dx-half[1]*dy)/den)**power
    base=np.clip(rng.uniform(.31,.80)+rng.uniform(0,.091)*np.sin(
        rng.uniform(3,39)*X + rng.uniform(-28,28)*Y+rng.uniform(-np.pi,np.pi)),.1,1)
    if paint and rng.random() < .55:
        u=X*np.cos(angle)+Y*np.sin(angle)-rng.uniform(-.35,.35)
        v=Y*np.cos(angle)-X*np.sin(angle)
        base *= 1-rng.uniform(.08,.53)*np.exp(-((u-.22*np.cos(v*4))/rng.uniform(.021,.105))**2)
    amb = rng.uniform(.12,.62)
    lit = base*(amb+(1-amb)*lambert*np.where(shadow,.12,1))+spec*rng.uniform(.0,.21)*(~shadow)
    rgb=np.clip(lit[:,:,None]*rng.uniform(.62,1.19,3)+rng.normal(0,.006,(SIZE,SIZE,3)),0,1)
    return np.float32(rgb**rng.uniform(.48,1.12)).transpose(2,0,1)


def metric(p,z):
    e=p-z
    def diff(a):return np.diff(a,axis=-1),np.diff(a,axis=-2)
    dx,dy=diff(z); ex,ey=diff(e)
    high=(np.abs(dx)>.015,np.abs(dy)>.015)
    edge=np.r_[np.abs(ex)[high[0]],np.abs(ey)[high[1]]]
    corr=np.corrcoef(p.ravel(),z.ravel())[0,1] if p.std()>0 and z.std()>0 else 0.
    return np.array([abs(e).mean(), abs(e-e.mean()).mean(), edge.mean() if edge.size else 0., corr])


@torch.inference_mode()
def evaluate(v1,v2,held):
    res, panels = {},[]
    for f,(name,cat,field) in enumerate(held):
        values=[]
        for k in range(18):
            crop=geometry_patch(field,np.random.default_rng(1749+f*71+k),k)
            x=np.stack([relight(crop,np.random.default_rng(829+k*31+j),a,j%2==0)
                        for j,a in enumerate((-2.6,-1.1,.45,2.15))])
            prior=v1(torch.from_numpy(x)).numpy()*SCALE
            next_=v2(torch.from_numpy(x)).numpy()*SCALE
            values.extend([[metric(a,crop),metric(b,crop)] for a,b in zip(prior,next_)])
            if k==4:
                panels.append((name,cat,x[0],crop,prior[0],next_[0]))
        res[name]={'category':cat,'images':len(values),'v1':np.mean(values,0)[0].tolist(),
                   'v2':np.mean(values,0)[1].tolist()}
    return res,panels


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for label in ('labels','baseline','checkpoint'):
        p.add_argument(label,type=Path)
    p.add_argument('--steps',type=int,default=1250)
    a=p.parse_args()
    if a.steps<1: p.error('Expected positive steps')
    outs=[a.checkpoint,a.checkpoint.with_suffix('.validation.json'),a.checkpoint.with_suffix('.panels.npz')]
    if any(f.exists() for f in outs): raise FileExistsError('Choose new checkpoint basename')
    torch.set_num_threads(4)
    torch.manual_seed(991)
    rng=np.random.default_rng(1991)
    data=assets(a.labels); net=ReliefNet()
    state=load_file(a.baseline); net.load_state_dict(state)
    v1=ReliefNet().eval();v1.load_state_dict(state)
    opt=torch.optim.AdamW(net.parameters(),lr=.0015)
    classes=[[r for r in data['train'] if r[1]==c] for c in ('pattern','character')]
    for i in range(a.steps):
        rows=[]
        for cl in classes:
            for _ in range(4):
                field=cl[rng.integers(len(cl))][2]
                z=geometry_patch(field,rng)
                z=np.ascontiguousarray(np.rot90(z,int(rng.integers(4)))*rng.uniform(.65,1.14))
                rows.append((relight(z,rng),z))
        syn=list(scenes(int(rng.integers(2**32)),'spline'))
        for k in rng.choice(len(syn),3,replace=False):
            rows.append((syn[k][1],syn[k][2]))
        x,z=[torch.from_numpy(np.stack(r)) for r in zip(*rows)]
        z=z/SCALE
        y=net(x)
        target_dx,target_dy=torch.diff(z,dim=2),torch.diff(z,dim=1)
        dx,dy=torch.diff(y,dim=2)-target_dx,torch.diff(y,dim=1)-target_dy
        loss=F.smooth_l1_loss(y,z,beta=.08)+.25*((dx.abs()*(1+3*target_dx.abs())).mean()+
                                                 (dy.abs()*(1+3*target_dy.abs())).mean())
        opt.zero_grad(set_to_none=True);loss.backward();opt.step()
        if (i+1)%max(1,a.steps//5)==0: print(i+1,'/',a.steps,round(float(loss.detach()),4),flush=True)
    report,panels=evaluate(v1,net.eval(),data['holdout'])
    save_file(net.state_dict(),outs[0],metadata={'architecture':ARCH,'training':'mesh-relit-v2'})
    outs[1].write_text(json.dumps({'steps':a.steps,'train_assets':[(x[0],x[1]) for x in data['train']],
        'holdout':report,'columns':['height_mae_mm','centered_height_mae_mm','edge_slope_error_mm_per_pixel',
                                  'height_correlation']},indent=2))
    np.savez_compressed(outs[2],**{k:np.stack(t) for k,t in
        zip(('name','category','rgb','truth_mm','v1_mm','v2_mm'),zip(*panels))})
    print(outs[1],flush=True)

if __name__ == '__main__':
    main()

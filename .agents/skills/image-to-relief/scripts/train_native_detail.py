"""Train a frozen-coarse native detail branch, without using review images."""
import argparse
from hashlib import sha256
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from safetensors.torch import load_file, save_file
from intuition_relief import load_model
from intuition_native import ARCH,Local,global_stage,smooth
from train_mesh_relief import assets

N=56
Y,X=np.mgrid[:N,:N].astype(np.float32)-(N-1)/2

def shape(rng):
    ang=rng.uniform(0,np.pi)
    u=np.cos(ang)*X+np.sin(ang)*Y; v=-np.sin(ang)*X+np.cos(ang)*Y
    u-=rng.uniform(-11,11);v-=rng.uniform(-11,11)
    if rng.random()<.63:
        c=rng.uniform(-4,4)*np.cos(v*rng.uniform(.10,.33))+rng.uniform(-.35,.35)*v
        d=np.hypot(u-c,np.maximum(np.abs(v)-rng.uniform(11,28),0))
    else:
        d=np.abs(np.hypot(u,v)-rng.uniform(7,27))
    r=d/rng.uniform(2.3,10.8)
    return np.float32(np.maximum(0,np.cos(np.minimum(r,1)*np.pi/2))**rng.uniform(1.2,3))

def photo(z,rng,albedo,ang=None):
    a=rng.uniform(-np.pi,np.pi) if ang is None else ang
    elev=rng.uniform(.24,1.0); sb=np.sin(elev)
    dx0,dy0=np.cos(a),np.sin(a);dx,dy=dx0*np.cos(elev),dy0*np.cos(elev)
    zy,zx=np.gradient(z,rng.uniform(.10,.33))
    n0=(sb-dx*zx-dy*zy)/np.sqrt(1+zx*zx+zy*zy)
    shadow=np.zeros(z.shape,bool)
    grid=np.arange(N)
    for k in (2,5,9):
        xi=np.clip(grid+round(k*dx0),0,N-1)
        yi=np.clip(grid+round(k*dy0),0,N-1)
        shadow|=z[yi[:,None],xi[None,:]]>z+k*.17*np.tan(elev)
    amb=rng.uniform(.19,.63)
    radiance=albedo*(amb+(1-amb)*np.maximum(n0,0)*np.where(shadow,.12,1))[...,None]
    radiance=np.maximum(0,radiance*rng.uniform(.8,1.2))
    rgb=np.clip(radiance**rng.uniform(.46,.85)+rng.normal(0,.008,(N,N,3)),0,1)
    return rgb.transpose(2,0,1).astype(np.float32)

def lines(rng):
    s=shape(rng); z0=rng.uniform(0,.27)*np.exp(-((X-rng.uniform(-12,12))**2+Y**2)/360)
    pigment=rng.uniform(.30,.88,3)*(1+rng.uniform(0,.05)*np.sin(.28*X+.2*Y))[...,None]
    depth=rng.uniform(.10,.36)
    a=rng.uniform(-np.pi,np.pi)
    return [ (photo(z0+sign*depth*s,rng,pigment*(1-k*s[...,None]),a+j*np.pi),
               z0+sign*depth*s,s)
             for j in (0,1) for sign,k in ((-1,0),(-1,rng.uniform(.12,.54)),(0,rng.uniform(.20,.70)),(1,0)) ]

def mesh(rng,fields,i):
    z=fields[i%len(fields)]; h,w=z.shape
    side=min(h,w,int(rng.integers(34,140)))
    j,k=rng.integers(h-side+1),rng.integers(w-side+1)
    cut=z[j:j+side,k:k+side].copy()
    z=F.interpolate(torch.from_numpy(cut)[None,None],(N,N),mode='bilinear',align_corners=False,antialias=True)[0,0].numpy()
    z=np.ascontiguousarray(np.rot90(z,int(rng.integers(4)))*rng.uniform(.6,1.2))
    rgb=photo(z,rng,rng.uniform(.3,.8,3)*np.ones((N,N,1)))
    edge=np.hypot(*np.gradient(z))
    return rgb,z,np.clip(edge/.075,0,1)

def illustration(rng):
    # Synthetic layered color artwork: independent shapes, not any review character.
    z=np.zeros((N,N),np.float32); rgb=np.broadcast_to(rng.uniform(.84,1.,3),(N,N,3)).copy()
    sal=np.zeros_like(z); modes=(.3,.55,.9)
    for i in range(int(rng.integers(4,10))):
        u=X-rng.uniform(-28,28);v=Y-rng.uniform(-27,27)
        limit=((u/rng.uniform(4,23))**2 + (v/rng.uniform(3,21))**2)
        m=np.clip((1.08-limit)*14,0,1)
        if i<3 or rng.random()<.64:
            z=np.where(m>.5,rng.uniform(.02,.42)*(modes[i%3]+.35*(1-np.minimum(1,limit))),z)
        color=rng.uniform(.12,.98,3);rgb=rgb*(1-m[...,None])+color*m[...,None]
        sal=np.maximum(sal,np.hypot(*np.gradient(m)))
    return rgb.transpose(2,0,1).astype(np.float32),z,np.clip(sal*2,0,1)

def flank_profile(field, mask):
    # Broad local context, not unrelated background, defines the groove shoulder.
    center = (mask >= .72).float()
    inside = (mask >= .08).float()
    shoulder = F.max_pool2d(inside, 13, stride=1, padding=6) - inside
    average = lambda w: (field*w).sum((-2,-1)) / w.sum((-2,-1)).clamp_min(1)
    return average(center)-average(shoulder)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('labels','coarse','output'):p.add_argument(n,type=Path)
    p.add_argument('--steps',type=int,default=680)
    p.add_argument('--profile-focus',action='store_true')
    p.add_argument('--start',type=Path,help='Warm start from a matching detail checkpoint')
    a=p.parse_args()
    if a.steps<1 or a.output.exists():p.error('Provide a new output and positive steps')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(4);torch.manual_seed(4309)
    rng=np.random.default_rng(4309)
    base=load_model(str(a.coarse)).requires_grad_(False)
    data=assets(a.labels)
    fields=[r[2] for r in data['train']]
    net=Local()
    weights_from_parts=sha256(a.coarse.read_bytes()).hexdigest()
    if a.start:
        from safetensors import safe_open
        with safe_open(a.start, framework="pt", device="cpu") as f:
            meta = f.metadata() or {}
        if meta.get("architecture") != ARCH or meta.get("coarse_sha256") != weights_from_parts:
            p.error("Warm start does not match architecture and coarse weights")
        net.load_state_dict(load_file(a.start))
    opt=torch.optim.AdamW(net.parameters(),lr=.0015)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,a.steps,.0003)
    for i in range(a.steps):
        rows=lines(rng)
        rows.extend((mesh(rng,fields,i),mesh(rng,fields,i+3),illustration(rng)))
        x,z,m=map(lambda v:torch.from_numpy(np.asarray(v,np.float32)),zip(*rows))
        z=z[:,None]/.65;m=m[:,None]
        with torch.no_grad(): c=global_stage(base,x)
        d=net(x,c,x.mean((-2,-1)))
        target=z-c
        target=target-smooth(target)
        e=d-target
        loss=(F.smooth_l1_loss(d,target,beta=.04,reduction='none')*(1+9*m)).mean()
        loss=loss+.27*sum((torch.diff(e,dim=t).abs()*(1+8*torch.diff(z,dim=t).abs())).mean() for t in (-1,-2))
        loss=loss+.5*((e[:8]*m[:8]).sum((-2,-1))/m[:8].sum((-2,-1)).clamp_min(1)).abs().mean()
        loss=loss+.09*(d[:4]-d[4:8]).abs().mean()
        if a.profile_focus:
            # Equal attention to paint/non-geometric, groove and ridge. The network
            # still receives each illumination as an independent single image.
            loss=loss+2.2*F.smooth_l1_loss(
                flank_profile((c+d)[:8],m[:8]),flank_profile(z[:8],m[:8]),beta=.045)
        opt.zero_grad(set_to_none=True);loss.backward();opt.step();sched.step()
        if (i+1)%max(1,a.steps//5)==0:print(i+1,float(loss.detach()),flush=True)
    save_file(net.eval().state_dict(),a.output,metadata={'architecture':ARCH,
        'coarse_sha256':weights_from_parts,'steps':str(a.steps),'seed':'4309',
        'objective':'profile-focus' if a.profile_focus else 'v2',
        'start_sha256':sha256(a.start.read_bytes()).hexdigest() if a.start else '',
        'assets':','.join(x[0] for x in data['train'])})
if __name__=='__main__':
    main()

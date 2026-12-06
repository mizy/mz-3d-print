"""Train a signed local residual and geometric-edge gate over a frozen depth prior."""
import argparse
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path

os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from safetensors.torch import save_file
from transformers import AutoModelForDepthEstimation

from benchmark_prior import features
from intuition_relief import conv
from train_mesh_relief import assets, geometry_patch, relight
from train_native_detail import shape as local_shape, N, X, Y

ARCH = "frozen-depth-gated-detail-v1"


def low(z, win=13):
    return F.avg_pool2d(z, win, 1, win//2, count_include_pad=False)


class GatedDetail(nn.Module):
    def __init__(self):
        super().__init__()
        self.body = nn.Sequential(conv(8,24), conv(24,24,2), conv(24,24,4),
                                  conv(24,24,2), conv(24,16))
        self.head = nn.Conv2d(16,2,1)

    def forward(self, rgb, prior):
        gray = (rgb * rgb.new_tensor([.2126,.7152,.0722])[None,:,None,None]).sum(1,keepdim=True)
        gx = F.pad(gray, (1,1,0,0), mode="replicate")[...,2:] - F.pad(gray,(1,1,0,0),mode="replicate")[...,:-2]
        gy = F.pad(gray, (0,0,1,1), mode="replicate")[:,:,2:,:] - F.pad(gray,(0,0,1,1),mode="replicate")[:,:,:-2,:]
        c = prior - prior.mean((-2,-1),keepdims=True)
        raw, gate = self.head(self.body(torch.cat((rgb-.5, c*4, gx*4, gy*4,
                                                  (gray-low(gray))*4, low(gray)-.5),1))).chunk(2,1)
        residual = .38*torch.tanh(raw)*torch.sigmoid(gate)
        return prior + residual - low(residual), gate


def sha(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def prepare_inputs(path, args):
    if path.is_file():
        with np.load(path, allow_pickle=False) as d:
            if (str(d["depth_sha256"]) != sha(args.model/"model.safetensors") or
                    str(d["prior_fit_sha256"]) != sha(args.prior_fit) or
                    int(d["seed"]) != args.seed or int(d["groups"]) != args.groups or
                    str(d["training_labels"]) != training_label_hash(args.labels)):
                raise ValueError("Cached training data identifies different inputs")
            return tuple(d[k] for k in ("rgb", "prior", "height", "center", "shoulder", "geometry"))
    rng = np.random.default_rng(args.seed)
    ds = assets(args.labels)["train"]
    rgb, zs, centers, shoulders, geometry = [], [], [], [], []
    for i in range(args.groups):
        s = local_shape(rng)
        halo0 = torch.from_numpy((s>.07).astype(np.float32))[None,None]
        outer = F.max_pool2d(halo0,13,1,6)[0,0].numpy()
        shoulder = outer-halo0[0,0].numpy()
        center = s>.68
        if center.sum() < 3 or shoulder.sum() < 3:
            continue
        b = rng.uniform(.0,.18)*np.exp(-((X-rng.uniform(-12,12))**2+(Y+rng.uniform(-12,12))**2)/220)
        amp = rng.uniform(.07,.36)
        light = rng.uniform(-np.pi,np.pi)
        # Match panel, illumination and camera across flat/paint/actual geometry variants.
        surface = rng.uniform(.4,.77,3)*(1+rng.uniform(0,.08)*np.sin(.14*X+.12*Y))[...,None]
        pitch, elevation, ambient = rng.uniform(.12,.30), rng.uniform(.28,.91), rng.uniform(.18,.65)
        gamma, pigment = rng.uniform(.52,.90), rng.uniform(.18,.66)
        for sign, colored in ((0,True),(-1,False),(-1,True),(1,False)):
            z=b+sign*amp*s
            amb=ambient
            for az in (light,light+np.pi):
                gy,gx=np.gradient(z,pitch)
                dx,dy=np.cos(az),np.sin(az)
                shade=np.maximum(0,(np.sin(elevation)-np.cos(elevation)*(dx*gx+dy*gy)) / np.sqrt(1+gx*gx+gy*gy))
                shadow=np.zeros_like(s,bool)
                idx=np.arange(N)
                for k in (2,4,7,12):
                    xx=np.clip(idx+round(k*dx),0,N-1)
                    yy=np.clip(idx+round(k*dy),0,N-1)
                    shadow |= z[yy[:,None],xx[None,:]] > z + k*pitch*np.tan(elevation)+.002
                shade=amb+(1-amb)*shade*np.where(shadow,.18,1.)
                albedo=surface*(1-colored*pigment*s[...,None])
                im=np.clip((albedo*shade[...,None])**gamma+rng.normal(0,.004,(N,N,3)),0,1)
                rgb.append(im.transpose(2,0,1)); zs.append(z)
                centers.append(center); shoulders.append(shoulder)
                geometry.append(s if sign else np.zeros_like(s))
    for i in range(args.groups*2):
        field=ds[i%len(ds)][2]
        z=geometry_patch(field,rng)
        v=relight(z,rng)
        out=F.interpolate(torch.from_numpy(v)[None],(N,N),mode="bilinear",align_corners=False)[0].numpy()
        z=F.interpolate(torch.from_numpy(z)[None,None],(N,N),mode="bilinear",align_corners=False)[0,0].numpy()
        rgb.append(out); zs.append(z)
        centers.append(np.zeros((N,N),bool)); shoulders.append(np.zeros((N,N),bool))
        geometry.append(np.clip(np.hypot(*np.gradient(z))/.085,0,1))
    rgb, zs, centers, shoulders, geometry = (np.asarray(a,np.float32) for a in (rgb,zs,centers,shoulders,geometry))
    w=np.asarray(json.loads(args.prior_fit.read_text())["fit"]["weights_mm"],np.float32)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    net = AutoModelForDepthEstimation.from_pretrained(str(args.model),local_files_only=True,
            use_safetensors=True,trust_remote_code=False).eval().to(device)
    priors=[]
    for i,x in enumerate(rgb):
        priors.append(features(x,net,device)@w)
        if (i+1)%250==0:
            print("freeze prior",i+1,"/",len(rgb),flush=True)
    prior=np.stack(priors)
    with path.open("xb") as f:
        np.savez_compressed(f,rgb=rgb,prior=prior,height=zs,center=centers,shoulder=shoulders,geometry=geometry,
                            seed=args.seed,groups=args.groups,training_labels=training_label_hash(args.labels),
                            depth_sha256=sha(args.model/"model.safetensors"),prior_fit_sha256=sha(args.prior_fit))
    return rgb, prior, zs, centers, shoulders, geometry


def training_label_hash(directory):
    names = sorted(row[0] for row in assets(directory)["train"])
    return sha256("".join(sha(directory/(key+".npz")) for key in names).encode()).hexdigest()


def profile(z, center, shoulder):
    mean = lambda w: (z*w).sum((-2,-1))/w.sum((-2,-1)).clamp_min(1)
    return mean(center)-mean(shoulder)


def train(args):
    torch.set_num_threads(4)
    torch.manual_seed(args.seed)
    rng=np.random.default_rng(args.seed)
    rgb,prior,z,center,shoulder,geom = prepare_inputs(args.cache,args)
    prior,z,center,shoulder,geom = (a[:,None] for a in (prior,z,center,shoulder,geom))
    net=GatedDetail()
    opt=torch.optim.AdamW(net.parameters(),lr=.0015)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,args.steps,.0002)
    rendered_line_count=len(z)-args.groups*2
    if args.paired_objective and (rendered_line_count<8 or rendered_line_count%8):
        raise ValueError("Expected opposite-light pairs with shared geometry")
    for i in range(args.steps):
        if args.paired_objective:
            pair=rng.integers(0,rendered_line_count//8,1)[0]*8
            ids=np.r_[np.arange(pair,pair+8),rng.integers(0,len(z),8)]
        else:
            ids=rng.integers(0,len(z),16)
        x,c,y,m,s,g=(torch.from_numpy(a[ids]) for a in (rgb,prior,z,center,shoulder,geom))
        pred,edge=net(x,c)
        # Learn local detail only: signed differences across a real shoulder and slopes.
        ph=pred-low(pred); yh=y-low(y)
        loss=(F.smooth_l1_loss(ph,yh,reduction="none",beta=.025)*(1+6*g)).mean()
        loss+=.32*sum(F.l1_loss(torch.diff(ph,dim=k),torch.diff(yh,dim=k)) for k in (-1,-2))
        loss+=.050*(F.binary_cross_entropy_with_logits(edge,g,reduction="none")*(1+4*g)).mean()
        active=(m.sum((-2,-1))>0)
        if active.any():
            loss+=.90*F.smooth_l1_loss(profile(pred,m,s)[active],profile(y,m,s)[active],beta=.045)
        if args.paired_objective:
            # The first eight rows are four variants of the same geometry,
            # independently observed under opposite light. No pair at inference.
            samples=profile(pred[:8],m[:8],s[:8]).reshape(4,2)
            goal=profile(y[:8],m[:8],s[:8]).reshape(4,2)
            loss+=.36*F.smooth_l1_loss(samples[:,0],samples[:,1],beta=.03)
            loss+=.70*F.smooth_l1_loss(samples[0],goal[0],beta=.025)
        opt.zero_grad(set_to_none=True);loss.backward(); opt.step();sched.step()
        if (i+1)%100==0:
            print("train",i+1,round(float(loss.detach()),6),flush=True)
    save_file(net.eval().state_dict(),args.output_weights,metadata={
        "architecture":ARCH,"prior_fit_sha256":sha(args.prior_fit),"depth_sha256":sha(args.model/"model.safetensors"),
        "training_labels":training_label_hash(args.labels),"objective":"paired" if args.paired_objective else "independent","steps":str(args.steps),"groups":str(args.groups),"seed":str(args.seed)})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("labels","model","prior_fit","cache","output_weights"):
        p.add_argument(key,type=Path)
    p.add_argument("--steps",type=int,default=700)
    p.add_argument("--groups",type=int,default=120)
    p.add_argument("--seed",type=int,default=74329)
    p.add_argument("--paired-objective",action="store_true",help="Penalize changing predictions under opposite lighting during training")
    a=p.parse_args()
    if a.steps<1 or a.groups<4 or a.output_weights.exists():
        p.error("Use a new safetensors output, positive steps and at least 4 groups")
    train(a)


if __name__=="__main__":
    main()

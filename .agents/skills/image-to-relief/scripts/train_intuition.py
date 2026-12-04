"""Train both an inspectable two-pass model and a same-data CNN control."""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from safetensors.torch import save_file, load_file

from intuition_relief import ARCH, IntuitionNet, low
from train_mesh_relief import assets, geometry_patch, metric, relight
from train_single import ReliefNet, SIZE, SCALE, scenes

def tensor(x):
    return torch.from_numpy(np.asarray(x,dtype=np.float32))

def whole(field):
    h,w=field.shape
    s=SIZE/max(h,w)
    hh,ww=max(1,round(h*s)),max(1,round(w*s))
    z=F.interpolate(tensor(field)[None,None],(hh,ww),mode='bilinear',align_corners=False,
                    antialias=True)
    t,l=(SIZE-hh)//2,(SIZE-ww)//2
    return F.pad(z,(l,SIZE-ww-l,t,SIZE-hh-t))[0,0].numpy()

def diff(z):
    return (torch.diff(z,dim=-1),torch.diff(z,dim=-2))

def shape_loss(pred,gt):
    return F.smooth_l1_loss(pred,gt,beta=.06)+.40*sum(
        ((p-g).abs()*(1+3*g.abs())).mean() for p,g in zip(diff(pred),diff(gt)))

@torch.inference_mode()
def evaluate(net,control,prior,held):
    results,panels={},[]
    for f,(name,cat,field) in enumerate(held):
        values=[]; consistency=[]
        examples=[geometry_patch(field,np.random.default_rng(1749+f*71+k),k) for k in range(18)]
        for k,z in enumerate([*examples,whole(field)]):
            x=np.stack([relight(z,np.random.default_rng(829+k*31+j),a,j%2==0)
                        for j,a in enumerate((-2.6,-1.1,.45,2.15))])
            a,d,y,r=net(tensor(x))
            pred=[v.numpy()*SCALE for v in (prior(tensor(x)),control(tensor(x)),a,y)]
            consistency.append([np.std(v,axis=0).mean() for v in pred])
            values.extend([[metric(v[j],z) for v in pred] for j in range(4)])
            if k in (4,18):
                panels.append((name,('crop' if k==4 else 'whole'),x[0],z,*(v[0] for v in pred),
                               d[0].numpy()*SCALE,r[0].numpy()*SCALE))
        results[name]={'category':cat,'crop_images':72,'whole_images':4,
          'crop_metrics':np.mean(values[:-4],0).tolist(),'whole_metrics':np.mean(values[-4:],0).tolist(),
          'lighting_variation_std_mm':np.mean(consistency,0).tolist()}
    return results,panels

@torch.inference_mode()
def line_checks(models):
    # Measure center versus both nearby shoulders; absolute surface offset is not groove depth.
    out={}
    for family in ('ring','wave'):
        values={k:[] for k in ('paint','groove','painted_groove','ridge')}
        for i in range(16):
            rows=list(scenes(719210+i,family,True))
            x=tensor([r[1] for r in rows]); coarse,_,final,_=models[-1](x)
            pred=[v.numpy()*SCALE for v in (models[0](x),models[1](x),coarse,final)]
            for j,(name,_,z,mask,base) in enumerate(rows):
                if name not in values or not mask.any(): continue
                m=tensor(mask)[None,None]
                band=(F.max_pool2d(m,11,1,5)[0,0].numpy()>0)&(F.max_pool2d(m,7,1,3)[0,0].numpy()==0)
                if band.any():
                    values[name].append([float((p-base)[mask].mean()-(p-base)[band].mean())
                                         for p in [z,*(v[j] for v in pred)]])
        out[family]={k:{'n':len(v),'signed_mm':np.mean(v,0).tolist(),
            'sign_or_paint_pass':(np.abs(np.asarray(v)[:,1:])<.03 if k=='paint' else
                ((1 if k=='ridge' else -1)*np.asarray(v)[:,1:]>.03)).mean(0).tolist()} for k,v in values.items()}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('labels','baseline','run'): p.add_argument(name,type=Path)
    p.add_argument('--steps',type=int,default=900);p.add_argument('--seed',type=int,default=7321)
    a=p.parse_args()
    if a.steps<1: p.error('Expected positive steps')
    a.run.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(4)
    torch.manual_seed(a.seed)
    rng=np.random.default_rng(a.seed)
    data=assets(a.labels)
    train=[[r[2] for r in data['train'] if r[1]==c] for c in ('pattern','character')]
    device='mps' if torch.backends.mps.is_available() else 'cpu'
    net=IntuitionNet().to(device)
    # Both architectures start from random initialization for a same-data comparison.
    ctrl=ReliefNet().to(device)
    opt=torch.optim.AdamW([*net.parameters(),*ctrl.parameters()],lr=.0016)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,a.steps,eta_min=.00025)
    for i in range(a.steps):
        rows=[];targets=[];pairs=[]
        for group in train:
            for j in range(2):
                field=group[rng.integers(len(group))]
                z=whole(field) if (i+j)%3==0 else geometry_patch(field,rng)
                z=np.ascontiguousarray(z*rng.uniform(.70,1.15))
                pairs.append(len(rows))
                rows.extend([relight(z,rng),relight(z,rng)]);targets.extend([z,z])
        for family in ('spline',):
            for _,rgb,z,_,_ in scenes(int(rng.integers(2**32)),family):
                rows.append(rgb);targets.append(z)
        x,z=tensor(rows).to(device),tensor(targets).to(device)/SCALE
        idx=torch.as_tensor(pairs,device=device)
        coarse,delta,pred,risk=net(x)
        control=ctrl(x)
        stable=lambda h: (h[idx]-h[idx+1]).abs().mean()
        # The coarse stage is directly supervised against low-band geometry, not RGB.
        rough_target=low(z[:,None])[:,0]
        risk_target=(pred.detach()-z).abs()
        loss=shape_loss(pred,z)+.65*shape_loss(coarse,rough_target)+.15*stable(coarse)+.08*stable(pred)
        loss=loss+.12*F.smooth_l1_loss(risk,risk_target,beta=.08)
        loss=loss+shape_loss(control,z)+.08*stable(control)
        opt.zero_grad(set_to_none=True);loss.backward();opt.step();schedule.step()
        if (i+1)%max(1,a.steps//6)==0: print(i+1,'/',a.steps,round(float(loss.detach()),4),flush=True)
    net=net.cpu().eval();ctrl=ctrl.cpu().eval()
    prior=ReliefNet().eval();prior.load_state_dict(load_file(a.baseline))
    report,panels=evaluate(net,ctrl,prior,data['holdout'])
    save_file(net.state_dict(),a.run/'intuition.safetensors',metadata={'architecture':ARCH})
    save_file(ctrl.state_dict(),a.run/'control.safetensors',metadata={'architecture':'single-relief-cnn-v1'})
    np.savez_compressed(a.run/'panels.npz',**{k:np.stack(t) for k,t in zip(
      ('name','view','rgb','truth','v2','control','coarse','final','delta','risk'),zip(*panels))})
    info={'architecture':ARCH,'params':sum(p.numel() for p in net.parameters()),'control_params':sum(p.numel() for p in ctrl.parameters()),
          'training_device':device,'steps':a.steps,'seed':a.seed,'train_shapes':[(x[0],x[1]) for x in data['train']],
          'model_order':['mesh-v2','same-data CNN','coarse only','intuition final'],
          'metric_order':['mae_mm','centered_mae_mm','edge_slope_error_mm_per_px','correlation'],
          'test_is_synthetic_relighting':True,'holdout':report,'line_cases':line_checks((prior,ctrl,net))}
    (a.run/'validation.json').write_text(json.dumps(info,indent=2)+'\n')
    print(json.dumps(report),flush=True)

if __name__=='__main__':
    main()

"""Train or run a small local CNN that predicts signed relief detail, not brightness."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import torch
from safetensors.torch import load_file, save_file
from torch import nn
from torch.nn import functional as F
from paired_relief import make_pair

SIZE = 72
DETAIL_MM = 0.32
AX = np.linspace(-1, 1, SIZE, dtype=np.float32)
X, Y = np.meshgrid(AX, AX)


def model():
    layers = []
    c = 3
    for dilation in (1, 1, 2, 4, 2, 1):
        layers += [nn.Conv2d(c, 16, 3, padding=dilation, dilation=dilation), nn.SiLU()]
        c = 16
    return nn.Sequential(*layers, nn.Conv2d(c, 1, 1))


def image_style(rng, lighting):
    theta = (rng.uniform(0,2*np.pi) if lighting=='any' else
             -3*np.pi/4 + rng.uniform(-.36,.36))
    elevation = rng.uniform(.27, .85)
    return (np.cos(theta) * np.cos(elevation), np.sin(theta) * np.cos(elevation),
            np.sin(elevation), rng.uniform(.55, 1.2, 3),
            rng.uniform(.26, .58), rng.uniform(.65, 1.5))


def render(z, pigment, rng, style):
    lx, ly, lz, tint, ambient, gamma = style
    gy, gx = np.gradient(z, 20 / (SIZE - 1))
    normal = (lz - lx * gx - ly * gy) / np.sqrt(1 + gx * gx + gy * gy)
    value = pigment * (ambient + (1 - ambient) * np.maximum(0, normal))
    value = np.clip(value[..., None] * tint + rng.normal(0, .007, (*z.shape, 3)), 0, 1)
    return (value ** gamma).transpose(2, 0, 1).astype(np.float32)


def scene(rng, heldout=False, category=None, flat=False, lighting='any'):
    theta = rng.uniform(0, 2 * np.pi)
    u, v = np.cos(theta)*X + np.sin(theta)*Y, -np.sin(theta)*X + np.cos(theta)*Y
    u = u - rng.uniform(-.20, .20)
    v = v - rng.uniform(-.22, .22)
    # Hold out a distinct curve family for evaluation, not just different seeds.
    center = (rng.uniform(-.25,.25)*np.sin(5*v) if heldout
              else rng.uniform(-.62,.62)*v*v + rng.uniform(-.30,.30)*v)
    width = rng.uniform(.038,.088)
    profile = np.exp(-.5*((u-center)/width)**2 - .5*(v/rng.uniform(.30,.61))**8)
    ridge = np.exp(-((X-rng.uniform(-.4,.4))**2/.48 + (Y-rng.uniform(-.35,.35))**2/.63))
    base = np.zeros_like(X) if flat else rng.uniform(.05, 1.0)*ridge
    grain = rng.uniform(0,.035)*np.sin(rng.uniform(9,29)*u+rng.uniform(-16,16)*v)
    pigment = np.clip(rng.uniform(.42,.9) + grain, .15, .98)
    category = int(rng.integers(4)) if category is None else category
    depth = rng.uniform(.14, DETAIL_MM)
    detail = (depth * profile * (-1 if category == 0 else 1) if category in (0,1)
              else np.zeros_like(X))
    if category == 2:
        pigment *= 1-rng.uniform(.22,.76)*profile
    elif category in (0,1) and rng.random() < .55:
        pigment *= 1-rng.uniform(.0,.52)*profile
    # Randomize material/lighting independently of whether the line is actually carved.
    return render(base+detail, pigment, rng, image_style(rng, lighting)), (detail / DETAIL_MM)[None].astype(np.float32), profile > .67


def real_examples(directory):
    # Input pairs: registered RGB uint8 HWC and signed measured detail_mm on identical pixels.
    for path in sorted(directory.glob('*.npz')):
        with np.load(path, allow_pickle=False) as data:
            rgb, detail = data['rgb'], data['detail_mm']
            if rgb.dtype != np.uint8 or rgb.shape != (SIZE, SIZE, 3) or detail.shape != (SIZE, SIZE):
                raise ValueError(f'{path}: expected registered {SIZE} × {SIZE} RGB and signed millimetre detail')
            if not np.isfinite(detail).all() or np.max(np.abs(detail)) > DETAIL_MM:
                raise ValueError(f'{path}: detail_mm must be finite and between ±{DETAIL_MM} mm')
            yield rgb.transpose(2,0,1).astype(np.float32)/255, np.float32(detail[None]/DETAIL_MM)


def batches(rows, size):
    for i in range(0,len(rows),size):
        batch = rows[i:i+size]
        yield torch.tensor(np.stack([a for a,b in batch])), torch.tensor(np.stack([b for a,b in batch]))


@torch.inference_mode()
def validate_pairs(net, seed, lighting):
    sets = {}
    for family_index,family in enumerate(('wave','ring')):
        for flat in (False, True):
            rows = [make_pair(seed+10000*family_index+1000*int(flat)+i,X,Y,image_style,render,
                              DETAIL_MM,family=family,lighting=lighting,flat=flat) for i in range(40)]
            for c,label in enumerate(('groove','ridge','paint','plain')):
                src,tgt,mask = (np.stack(v) for v in zip(*(r[c] for r in rows)))
                pred = np.concatenate([net(torch.tensor(src[j:j+8]))[:,0].numpy()
                                       for j in range(0,len(src),8)])*DETAIL_MM
                target = tgt[:,0]*DETAIL_MM
                means=(pred*mask).sum((1,2))/mask.sum((1,2))
                desired=(target*mask).sum((1,2))/mask.sum((1,2))
                sets[f'{family}/{"flat" if flat else "curved"}/{label}'] = {
                    'n':len(rows), 'mean_signed_mm':float(means.mean()),
                    'mean_target_mm':float(desired.mean()),
                    'p95_abs_feature_mm':float(np.percentile(np.abs(pred[mask]),95)),
                    'p95_case_abs_center_mm':float(np.percentile(np.abs(means),95)),
                    'signed_hit_rate_over_0_03mm':float(np.mean(means*np.sign(desired)>.03)) if c<2 else None,
                }
    return sets


@torch.inference_mode()
def validate(net, seed, real_val, lighting):
    rng = np.random.default_rng(seed)
    result = {}
    for category, label in enumerate(('groove','ridge','flat_painted_stripe','plain_flat')):
        src, target, masks = zip(*(scene(rng, True, category, flat=category>=2, lighting=lighting) for _ in range(40)))
        pred = net(torch.tensor(np.stack(src)))[:, 0].cpu().numpy()*DETAIL_MM
        true = np.asarray(target)[:,0]*DETAIL_MM
        masks = np.asarray(masks)
        vals = (pred*masks).sum((1,2))/masks.sum((1,2))
        wanted = (true*masks).sum((1,2))/masks.sum((1,2))
        result[label] = dict(n=len(vals), mean_signed_mm=float(vals.mean()),
                             mean_target_mm=float(wanted.mean()),
                             mae_feature_mm=float(np.abs(pred[masks]-true[masks]).mean()),
                             p95_abs_feature_mm=float(np.percentile(np.abs(pred[masks]),95)),
                             signed_hit_rate_over_0_03mm=float(np.mean(vals*np.sign(wanted)>.03)) if category<2 else None)
    if real_val:
        errors = [torch.abs(net(x)-y).sum().item() for x,y in batches(real_val,8)]
        result['real_heldout'] = dict(n=len(real_val), mae_mm=sum(errors)*DETAIL_MM/(len(real_val)*SIZE*SIZE))
    return result


def train(args):
    val_dir = args.real_val
    if args.real_train and (not val_dir or args.real_train.resolve() == val_dir.resolve()):
        raise ValueError('Use a separate --real-val directory for real paired data')
    real_train = list(real_examples(args.real_train)) if args.real_train else []
    real_val = list(real_examples(val_dir)) if val_dir else []
    if (args.real_train and not real_train) or (val_dir and not real_val):
        raise ValueError('A provided paired-data directory contains no .npz records')
    if args.real_train and {p.name for p in args.real_train.glob('*.npz')} & {p.name for p in val_dir.glob('*.npz')}:
        raise ValueError('Duplicate paired-data filenames across splits')
    report = args.weights.with_suffix('.validation.json')
    if args.weights.exists() or report.exists():
        raise FileExistsError('Choose a new checkpoint filename')
    torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)
    net = model()
    if args.init:
        net.load_state_dict(load_file(args.init))
    opt = torch.optim.AdamW(net.parameters(), lr=args.lr)
    for step in range(args.steps):
        rows = []
        groups = 0
        if args.dataset=='paired':
            groups = args.batch//4 if not real_train else max(1,args.batch//8)
            for _ in range(groups):
                rows.extend(make_pair(int(rng.integers(2**32)),X,Y,image_style,render,DETAIL_MM,
                                      lighting=args.lighting,flat=bool(rng.random()<.35)))
        for j in range(len(rows),args.batch):
            if not real_train or rng.random()<.5:
                rows.append(scene(rng, category=(step*args.batch+j)%4, lighting=args.lighting))
            else:
                rgb, target = real_train[int(rng.integers(len(real_train)))]
                rows.append((rgb,target,abs(target[0])>.10))
        x,y = next(batches([r[:2] for r in rows], len(rows)))
        focus = torch.tensor(np.stack([r[2] for r in rows]))[:,None]
        pred = net(x)
        point_error = F.smooth_l1_loss(pred,y,reduction='none',beta=.10)
        # Each real groove/ridge or painted stripe gets equal weight, regardless of its pixel coverage.
        local = (point_error*focus).sum((1,2,3))/focus.sum((1,2,3)).clamp(min=1)
        local_weight = .65 if groups else .70
        loss = local_weight*local.mean() + (1-local_weight)*point_error.mean()
        if groups:
            # On the exact same motif, the center must be lower only when carved.
            centers = (pred*focus).sum((1,2,3))/focus.sum((1,2,3)).clamp(min=1)
            centers = centers[:groups*4].reshape(groups,4)
            # Direct paint supervision suppresses false grooves; ordering alone would not.
            loss += .22*centers[:,2].abs().mean()
            loss += .10*F.relu(.16-centers[:,2]+centers[:,0]).mean()
        loss += .3*((pred[...,1:]-pred[...,:-1])-(y[...,1:]-y[...,:-1])).abs().mean()
        loss += .3*((pred[...,1:,:]-pred[...,:-1,:])-(y[...,1:,:]-y[...,:-1,:])).abs().mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if (step+1) % max(1,args.steps//4) == 0:
            print(f'{step+1}/{args.steps} loss={loss.item():.5f}', flush=True)
    qa = dict(kind='prototype', seed=args.seed, steps=args.steps, real_train=len(real_train),
              lighting=args.lighting, dataset=args.dataset,
              validation=validate(net.eval(), args.seed+9827, real_val, args.lighting))
    if args.lighting!='any':
        qa['lighting_out_of_domain'] = validate(net, args.seed+9827, [], 'any')
    if args.dataset=='paired':
        qa['paired_heldout'] = validate_pairs(net, args.seed+30511, args.lighting)
        if args.lighting!='any':
            qa['paired_heldout_unknown_light'] = validate_pairs(net, args.seed+30511, 'any')
    args.weights.parent.mkdir(parents=True, exist_ok=True)
    save_file(net.state_dict(), args.weights, metadata={'architecture':'detail-cnn-v1', 'detail_mm':str(DETAIL_MM), 'lighting':args.lighting, 'dataset':args.dataset})
    with report.open('x') as f:
        json.dump(qa, f, indent=2)
    print(json.dumps(qa))


@torch.inference_mode()
def predict(args):
    net = model().eval()
    net.load_state_dict(load_file(args.weights))
    rgb = np.load(args.input, allow_pickle=False)
    if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[-1] != 3:
        raise ValueError('Expected uint8 RGB H × W × 3')
    h,w = rgb.shape[:2]
    scale = min(1,args.resolution/max(h,w))
    x = torch.tensor(rgb.transpose(2,0,1).copy()).float()[None]/255
    if scale<1:
        x = F.interpolate(x,size=(max(2,round(h*scale)),max(2,round(w*scale))),
                          mode='bilinear',align_corners=False,antialias=True)
    x = F.pad(x,(16,16,16,16),mode='replicate')
    detail = net(x)[0,0,16:-16,16:-16].numpy()*DETAIL_MM
    if not np.isfinite(detail).all():
        raise ValueError('Non-finite model output')
    with args.output.open('xb') as f:
        np.save(f,np.clip(detail,-DETAIL_MM,DETAIL_MM),allow_pickle=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--threads',type=int,default=4)
    sub = parser.add_subparsers(dest='mode',required=True)
    p = sub.add_parser('train')
    p.add_argument('weights',type=Path)
    p.add_argument('--steps',type=int,default=900)
    p.add_argument('--batch',type=int,default=8)
    p.add_argument('--seed',type=int,default=19)
    p.add_argument('--lr',type=float,default=.002)
    p.add_argument('--real-train',type=Path)
    p.add_argument('--real-val',type=Path)
    p.add_argument('--init',type=Path)
    p.add_argument('--dataset',choices=['original','paired'],default='original')
    p.add_argument('--lighting',choices=['any','upper-left'],default='upper-left')
    p = sub.add_parser('predict')
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('weights',type=Path)
    p.add_argument('--resolution',type=int,default=256)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error('--threads must be positive')
    torch.set_num_threads(args.threads)
    if args.mode=='train':
        if min(args.steps,args.batch)<1 or not math.isfinite(args.lr) or args.lr<=0 or args.weights.suffix!='.safetensors':
            parser.error('Positive steps, batch, learning rate and a .safetensors output are required')
        if args.dataset=='paired' and (args.batch<4 or args.batch%4):
            parser.error('Paired batches must be a multiple of 4')
        train(args)
    else:
        if not 64<=args.resolution<=640:
            parser.error('--resolution must be in 64..640')
        predict(args)


if __name__=='__main__':
    main()

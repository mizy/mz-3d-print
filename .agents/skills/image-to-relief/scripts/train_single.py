"""Train a single RGB -> signed (millimetre) shallow height model."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from safetensors import safe_open
from safetensors.torch import load_file, save_file
from torch import nn
from torch.nn import functional as F

from paired_relief import geometry
from train_detail import SIZE, X, Y, render

ARCH = 'single-relief-cnn-v1'
SCALE = 0.65
PIXELS_MM = (SIZE - 1) / 20
CLASSES = ('plain', 'paint', 'groove', 'painted_groove', 'ridge')


class ReliefNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.entry = nn.Conv2d(3, 20, 5, padding=2)
        self.blocks = nn.ModuleList(nn.Conv2d(20, 20, 3, padding=d, dilation=d)
                                    for d in (1, 2, 3, 5, 3, 2, 1))
        self.exit = nn.Conv2d(20, 1, 1)

    def forward(self, rgb):
        v = F.silu(self.entry(rgb))
        for layer in self.blocks:
            v = v + .55 * F.silu(layer(v))
        return self.exit(v)[:, 0]


def scenes(seed, family, held_light=False):
    rng = np.random.default_rng(seed)
    base, pigment, line = geometry(rng, X, Y, family, flat=rng.random() < .6)
    base *= rng.uniform(.15, .43)
    angle = rng.uniform(-np.pi / 4, np.pi / 4) + (-np.pi / 4 if held_light else -3*np.pi / 4)
    if not held_light and rng.random() < .30:
        angle += np.pi
    altitude = rng.uniform(.35, .83)
    style = (np.cos(angle)*np.cos(altitude), np.sin(angle)*np.cos(altitude), np.sin(altitude),
             rng.uniform(.60, 1.16, 3), rng.uniform(.20, .55), rng.uniform(.74, 1.26))
    depth, ink = rng.uniform(.12, .31), rng.uniform(.14, .67)
    seed_noise = int(rng.integers(2**32))
    for i, name in enumerate(CLASSES):
        detail = line * (depth if i == 4 else -depth if i in (2, 3) else 0)
        gt = np.float32(base + detail)
        painted = pigment * (1 - ink * line) if i in (1, 3) else pigment
        frame = render(gt, painted, np.random.default_rng(seed_noise), style)
        yield name, frame, gt, line > .60, base


def batch(rows):
    return [torch.from_numpy(np.stack(items)) for items in zip(*(r[1:4] for r in rows))]


@torch.inference_mode()
def evaluate(net):
    results = {}
    sample_rows = []
    for j, family in enumerate(('wave', 'ring')):
        for alternate in (False, True):
            groups = [list(scenes(910101 + i + 300*j, family, alternate)) for i in range(40)]
            for k, name in enumerate(CLASSES):
                rows = [g[k] for g in groups]
                x, gt, m = batch(rows)
                pred = torch.cat([net(v) for v in x.split(10)]).numpy() * SCALE
                target, mask, base = gt.numpy(), m.numpy(), np.stack([r[4] for r in rows])
                center = np.array([(p-b)[a].mean() for p,b,a in zip(pred,base,mask)])
                target_center = np.array([(p-b)[a].mean() for p,b,a in zip(target,base,mask)])
                sign = 1 if name == 'ridge' else -1
                results[f'{family}/{"alternate" if alternate else "similar"}/{name}'] = {
                    'n': len(rows), 'mean_signed_mm': float(center.mean()),
                    'mean_target_mm': float(target_center.mean()),
                    'mean_height_mae_mm': float(abs(pred-target).mean()),
                    'feature_mae_mm': float(abs(pred-target)[mask].mean()),
                    'abs_center_p95_mm': float(np.quantile(abs(center), .95)) if k < 2 else None,
                    'sign_hit_over_0_03': float((sign*center > .03).mean()) if k >= 2 else None,
                }
                if family == 'ring' and not alternate:
                    sample_rows.append((x[0].numpy(), target[0], pred[0], mask[0]))
    return results, sample_rows


def train(a):
    a.checkpoint.parent.mkdir(parents=True, exist_ok=True)
    report = a.checkpoint.with_suffix('.validation.json')
    samples = a.checkpoint.with_suffix('.heldout.npz')
    if any(p.exists() for p in (a.checkpoint, report, samples)):
        raise FileExistsError('Choose a new checkpoint basename')
    rng = np.random.default_rng(a.seed)
    torch.manual_seed(a.seed)
    net = ReliefNet()
    opt = torch.optim.AdamW(net.parameters(), lr=.002)
    for i in range(a.steps):
        x, y, mask = batch([row for _ in range(2) for row in scenes(
            int(rng.integers(1<<32)), 'spline')])
        y = y / SCALE
        p = net(x)
        err = F.smooth_l1_loss(p, y, reduction='none', beta=.06)
        delta = p-y
        loss = err.mean() + .9*(err*mask).sum()/mask.sum().clamp(min=1)
        loss += .22*((delta[:,1:]-delta[:,:-1]).abs().mean() +
                     (delta[:,:,1:]-delta[:,:,:-1]).abs().mean())
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if (i+1) % max(1, a.steps//4) == 0:
            print(i+1, round(float(loss.detach()), 5), flush=True)
    scores, samples_data = evaluate(net.eval())
    save_file(net.state_dict(), a.checkpoint, metadata={'architecture': ARCH})
    report.write_text(json.dumps({'seed': a.seed, 'steps': a.steps,
                                  'loss': 'signed-height + feature + gradient', 'groups': scores},indent=2))
    np.savez_compressed(samples, **{k:np.stack(v) for k,v in
        zip(('rgb','truth_mm','pred_mm','mask'), zip(*samples_data))}, names=np.array(CLASSES))
    print(report, flush=True)


@torch.inference_mode()
def predict(a):
    with safe_open(a.checkpoint, framework='pt', device='cpu') as f:
        if (f.metadata() or {}).get('architecture') != ARCH:
            raise ValueError('A single-image relief checkpoint is required')
    net = ReliefNet().eval()
    net.load_state_dict(load_file(a.checkpoint))
    rgb = np.load(a.image, allow_pickle=False)
    if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[-1] != 3:
        raise ValueError('Expected exactly one RGB image')
    h,w = rgb.shape[:2]
    x = torch.from_numpy(rgb.transpose(2,0,1).copy())[None].float()/255
    factor = min(1., max(2.,a.width_mm*PIXELS_MM)/w, 1024/max(h,w))
    shape = tuple(max(2, round(v*factor)) for v in (h,w))
    if shape != (h,w):
        x = F.interpolate(x,size=shape,mode='bilinear',align_corners=False,antialias=True)
    radius, tile = 19, 160  # 2 + sum(dilations) = 19; exact halo, no blend seams
    padded = F.pad(x,(radius,)*4,mode='replicate')
    height = np.empty(shape, np.float32)
    for y in range(0,shape[0],tile):
        for x0 in range(0,shape[1],tile):
            hh,ww = min(tile,shape[0]-y), min(tile,shape[1]-x0)
            part = net(padded[:,:,y:y+hh+2*radius,x0:x0+ww+2*radius])
            height[y:y+hh,x0:x0+ww] = part[0,radius:radius+hh,radius:radius+ww].numpy()*SCALE
    if not np.isfinite(height).all():
        raise ValueError('Non-finite prediction')
    with a.output.open('xb') as f:
        np.save(f, height, allow_pickle=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest='cmd',required=True)
    t = subs.add_parser('train')
    t.add_argument('checkpoint',type=Path); t.add_argument('--steps',type=int,default=1200)
    t.add_argument('--seed',type=int,default=79)
    q = subs.add_parser('predict')
    q.add_argument('image',type=Path);q.add_argument('output',type=Path)
    q.add_argument('checkpoint',type=Path);q.add_argument('width_mm',type=float)
    a = p.parse_args()
    torch.set_num_threads(4)
    if a.checkpoint.suffix != '.safetensors':
        p.error('Expected a .safetensors checkpoint')
    if a.cmd == 'train':
        if a.steps <= 0:
            p.error('Expected positive training steps')
        train(a)
    else:
        if not 0 < a.width_mm < float('inf'):
            p.error('Expected positive finite width')
        predict(a)


if __name__=='__main__':
    main()

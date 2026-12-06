"""Compare two native relief checkpoints on fixed held-out geometry and light."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F
from safetensors import safe_open
from safetensors.torch import load_file
from intuition_relief import load_model, input_rgb, SCALE
from intuition_native import ARCH, Local, global_stage, tiled
from train_mesh_relief import assets, geometry_patch, relight, metric


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def model(path, coarse):
    with safe_open(path, framework='pt', device='cpu') as f:
        meta = f.metadata() or {}
    if meta.get('architecture') != ARCH or meta.get('coarse_sha256') != coarse:
        raise ValueError('Incompatible detail checkpoint')
    out = Local().eval()
    out.load_state_dict(load_file(path))
    return out


@torch.inference_mode()
def predict(base, nets, x):
    x = torch.from_numpy(x)
    c = global_stage(base, x)
    return [(c+tiled(n, x, c)).squeeze(1).numpy()*SCALE for n in nets]


def profile(z, label, labels):
    center = labels == label
    m = torch.from_numpy(center.astype(np.float32))[None,None]
    outer = F.max_pool2d(m, 23, 1, 11)[0,0].numpy() > 0
    inner = F.max_pool2d(m, 11, 1, 5)[0,0].numpy() > 0
    flank = outer & ~inner & (labels == 0)
    return float(z[center].mean() - z[flank].mean())


def score_board(base, nets, board):
    with np.load(board/'truth.npz',allow_pickle=False) as o:
        truth, labels = o['detail_mm'], o['focus_labels']
    names = ['blank','paint','groove','painted_groove']
    scores = {}
    for lighting in ('first','opposite'):
        y = predict(base, nets, input_rgb(board/f'{lighting}.png', max(labels.shape))[None])
        fields = [truth, y[0][0], y[1][0]]
        if any(z.shape != labels.shape for z in fields):
            raise ValueError('Expected precisely registered board inputs')
        scores[lighting] = {
            name: dict(zip(('truth','baseline','candidate'), [profile(z,k,labels) for z in fields]))
            for k,name in enumerate(names,1)}
    return scores


def score_holdout(base,nets,held):
    out = {}
    for idx, (name,category,field) in enumerate(held):
        rows = []
        for k in range(18):
            z = geometry_patch(field,np.random.default_rng(1749+idx*71+k),k)
            x = np.stack([relight(z,np.random.default_rng(829+k*31+j),a,j%2==0)
                          for j,a in enumerate((-2.6,-1.1,.45,2.15))])
            y = predict(base,nets,x)
            rows.extend([[metric(p,z) for p in sample] for sample in zip(*y)])
        out[name] = dict(category=category, images=len(rows),
                         **dict(zip(('baseline','candidate'),np.mean(rows,axis=0).tolist())))
    return out


def verdict(board, holdout):
    physical = [items[k] for items in board.values() for k in ('groove','painted_groove')]
    paint = [items['paint'] for items in board.values()]
    err = lambda name: float(np.mean([abs(row[name]-row['truth']) for row in physical]))
    return {
        'baseline_profile_mae_mm':err('baseline'),
        'candidate_profile_mae_mm':err('candidate'),
        'profile_improved_at_least_0_01_mm':err('candidate') <= err('baseline')-.01,
        'all_grooves_below_minus_0_03_mm':all(row['candidate']<=-.03 for row in physical),
        'paint_abs_below_0_02_mm':all(abs(row['candidate'])<=.02 for row in paint),
        'no_holdout_centered_mae_regression_over_0_005_mm':all(
            v['candidate'][1] <= v['baseline'][1]+.005 for v in holdout.values()),
        'no_holdout_edge_regression_over_0_003_mm_per_px':all(
            v['candidate'][2] <= v['baseline'][2]+.003 for v in holdout.values())}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for label in ('labels','calibration','coarse','baseline','candidate','output'):
        p.add_argument(label,type=Path)
    a=p.parse_args()
    if a.output.exists():p.error('Choose a new benchmark output')
    torch.set_num_threads(4)
    c=digest(a.coarse)
    base=load_model(str(a.coarse))
    nets=[model(w,c) for w in (a.baseline,a.candidate)]
    board=score_board(base,nets,a.calibration)
    subsets=assets(a.labels)
    held=score_holdout(base,nets,subsets['holdout'])
    acceptance=verdict(board,held)
    passed=all(x for x in acceptance.values() if isinstance(x,bool))
    report=dict(
        suite='native-one-image-v1', synthetic_only=True,
        note='The same underlying board is independently presented as one RGB image at each light. No image here was used for training.',
        checkpoint_sha256=dict(coarse=c,baseline=digest(a.baseline),candidate=digest(a.candidate)),
        calibration_sha256={key:digest(a.calibration/key) for key in ('truth.npz','first.png','opposite.png')},
        holdout_labels_sha256={r[0]:digest(a.labels/(r[0]+'.npz')) for r in subsets['holdout']},
        metric_order=['mae_mm','centered_mae_mm','edge_slope_error_mm_per_px','correlation'],
        calibration_profiles_mm=board, whole_object_holdout=held, acceptance=acceptance,
        passed_candidate_gate=passed)
    with a.output.open('x') as f:
        f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(acceptance,indent=2))


if __name__=='__main__':
    main()

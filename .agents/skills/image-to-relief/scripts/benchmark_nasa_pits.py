"""Score fixed metric profiles (evaluation tiles, not end-to-end full-disk inference)."""
import argparse
import json
from pathlib import Path
import numpy as np

METHODS=('truth','flat','native','frozen_prior','gated','guard')
CUT=.03


def profile_stats(pred, true, pits, stable, dark):
    if not (pred.shape == true.shape == pits.shape == stable.shape == dark.shape):
        raise ValueError("Profile fields and masks must share the same sampling grid")
    if not stable.any() or not dark.any() or not (pits > 0).any():
        raise ValueError("A tile needs pits, a reference plane, and dark controls")
    selected = stable | dark | (pits > 0)
    if not (np.isfinite(pred[selected]).all() and np.isfinite(true[selected]).all()):
        raise ValueError("Nonfinite height in scored region")
    pred=pred-np.median(pred[stable])
    true=true-np.median(true[stable])
    cuts=[]
    for n in np.unique(pits[pits>0]):
        m=pits==n
        cuts.append([float(np.median(true[m])),float(np.median(pred[m]))])
    ctrl=pred[dark]
    return dict(profiles_mm=cuts, dark_count=int(dark.sum()),
                dark_false_negative=int((ctrl<=-CUT).sum()),
                dark_abs_p95_mm=float(np.percentile(abs(ctrl),95)))


def main():
    from benchmark_gated_detail import setup, sha
    from benchmark_gradient_guard import gradient_guard
    from intuition_relief import input_rgb
    p=argparse.ArgumentParser(description=__doc__)
    for a in ('fixture','labels','model','fit','weights','native_coarse','native_detail','output'):
        p.add_argument(a,type=Path)
    a=p.parse_args()
    if a.output.exists(): p.error('Choose a new output')
    manifest=json.loads((a.fixture/'manifest.json').read_text())
    if manifest.get('scope')!='external_holdout_only':
        p.error('Independent holdout required')
    predict=setup(a)
    rows=[]
    for tile in manifest['tiles']:
        name=tile['name']
        with np.load(a.fixture/(name+'.npz'),allow_pickle=False) as d:
            y,pits,flat,dark=[d[k] for k in ('height_mm','pits','stable','dark')]
        image=a.fixture/(name+'.png')
        rgb=input_rgb(image,y.shape[0])
        output=predict(rgb)
        guarded=gradient_guard(*output[1:])[0]
        rows.append(dict(name=name, image_sha256=sha(image), fixture_sha256=sha(a.fixture/(name+'.npz')),
                    method={key:profile_stats(z,y,pits,flat,dark) for key,z in
                            zip(METHODS,(y,np.zeros_like(y),*output,guarded))}))
    summary={}
    for key in METHODS:
        metrics=[row['method'][key] for row in rows]
        z=np.concatenate([m['profiles_mm'] for m in metrics])
        summary[key]=dict(pits=int(len(z)),median_truth_mm=float(np.median(z[:,0])),
                          median_predicted_mm=float(np.median(z[:,1])),
                          profile_mae_mm=float(np.mean(abs(z[:,0]-z[:,1]))),
                          fraction_detected_at_30um=float(np.mean(z[:,1]<=-CUT)),
                          false_cut_rate_dark_flat=sum(m['dark_false_negative'] for m in metrics)/sum(m['dark_count'] for m in metrics))
    with a.output.open('x') as f:
        f.write(json.dumps(dict(method='NASA optical texture local-crop assay; raw nominal predicted mm before STL scaling',
                           manifest_sha256=sha(a.fixture/'manifest.json'),
                           checkpoint_sha256={k:sha(getattr(a,k)) for k in ('fit','weights','native_coarse','native_detail')},
                           summary=summary,rows=rows),indent=2)+'\n')
    print(json.dumps(summary, indent=2))
if __name__=='__main__': main()

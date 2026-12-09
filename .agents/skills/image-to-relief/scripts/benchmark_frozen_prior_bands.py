"""Apply the preselected prior scale to real coarse-solid and steel-groove controls."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy.ndimage import uniform_filter

from benchmark_hannover_signed_profiles import FIXTURE, compare

ROOT = FIXTURE.parents[1]
# Existing training-group winner in real-scan-prior-scale-v1.json, not tuned here.
SCALE = 13 / 72


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def load(p, expected):
    if sha(p) != expected:
        raise ValueError(f'Unexpected source digest for {p.name}')
    return np.load(p, allow_pickle=False)


def bands(a):
    if a.ndim != 2 or not np.isfinite(a).all():
        raise ValueError('Expected finite 2D disparity')
    k = max(3, 2*round((a.shape[1]*SCALE-1)/2)+1)
    a = a.astype(np.float64, copy=False)
    low = uniform_filter(a, size=k, mode='constant') / uniform_filter(
        np.ones_like(a), size=k, mode='constant')
    return k, {'raw': a, 'coarse': low, 'detail': a-low}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('eth', type=Path)
    ap.add_argument('hannover', type=Path)
    ap.add_argument('checkpoint', type=Path)
    ap.add_argument('output', type=Path)
    args = ap.parse_args()
    eth_pin = json.loads((ROOT/'benchmarks/eth3d-relief-panel-v1.json').read_text())
    han_pin = json.loads((ROOT/'benchmarks/hannover-signed-profiles-v1.json').read_text())
    scale_pin = ROOT/'benchmarks/real-scan-prior-scale-v1.json'
    model_sha = sha(args.checkpoint)
    scale_receipt = json.loads(scale_pin.read_text())
    if not (scale_receipt['selected_mode']=='relative-18pct' and
            model_sha==scale_receipt['depth_model_sha256']==han_pin['weights_sha256']==
            eth_pin['frozen_depth_anything']['checkpoint_sha256']):
        raise ValueError('Model or locked training-only scale mismatch')
    n, unit = bands(np.full((40,60),1.0))
    assert n % 2 == 1
    np.testing.assert_array_equal(unit['coarse'],1.)
    np.testing.assert_array_equal(unit['detail'],0.)
    ramp = np.tile(np.arange(60,dtype=float),(40,1))
    _, rb = bands(ramp)
    np.testing.assert_allclose(rb['coarse'][n:-n,n:-n],ramp[n:-n,n:-n],atol=1e-10)
    report = {
        'checkpoint_sha256': model_sha, 'training_scale_evidence_sha256': sha(scale_pin),
        'window_fraction_of_image_width': SCALE, 'retrained': False, 'polarity_changed': False,
        'geometry_scope': 'One raised-dominated stone panel plus two distinct steel specimens; no absolute relief calibration or STL promotion.',
        'sources': ['https://www.eth3d.net/datasets','https://doi.org/10.25835/pngok8op'],
        'hannover': {},
    }
    for f in json.loads(FIXTURE.read_text()):
        pin = han_pin['results'][f['group']]
        stem = f['stem']
        src, scan, rgb = [args.hannover/f'{stem}{s}.npy' for s in ('-depth','-mm','')]
        depth = load(src, pin['prediction_sha256'])
        picture = load(rgb, f['hashes'][0])
        z = np.load(scan, allow_pickle=False)
        k, vals = bands(depth)
        fixture = {'window_px': k, 'coarse_label_scope': 'Relative geometry, no fitted scaling',
                   'scan_npy_sha256': sha(scan), 'prediction_npy_sha256': sha(src), 'results': {}}
        for name, arr in vals.items():
            b = compare(f, z, arr, picture)
            control = b['readouts']['scan']
            if not (b['scored_profiles']==pin['scored_profiles'] and
                    control==pin['readouts']['scan'] and
                    np.isclose(b['scan_core_median_mm'],pin['scan_core_median_mm'])):
                raise ValueError('Frozen scan-only selection and oracle changed')
            fixture['results'][name] = b['readouts']['disparity']
        if fixture['results']['raw'] != pin['readouts']['disparity']:
            raise ValueError('Hannover raw positive control changed')
        fixture.update(scored_profiles=pin['scored_profiles'], scan_oracle=pin['readouts']['scan'])
        report['hannover'][f['group']] = fixture

    src = args.eth/'frozen-depth-anything.npy'
    orig = load(src, eth_pin['frozen_depth_anything']['prediction_array_sha256'])
    k, vals = bands(orig)
    stone = {'window_px': k, 'input_prediction_sha256': sha(src), 'results': {}}
    with tempfile.TemporaryDirectory(prefix='eth3d-scale-') as tmp:
        for name, arr in vals.items():
            pred = Path(tmp)/f'{name}.npy'
            output = Path(tmp)/f'{name}.json'
            np.save(pred, arr.astype(np.float32), allow_pickle=False)
            subprocess.run([sys.executable, str(ROOT/'scripts/benchmark_eth3d_relief.py'),
                            str(args.eth), str(output), '--prediction', str(pred),
                            '--weights', str(args.checkpoint)], check=True, stdout=subprocess.DEVNULL)
            result = json.loads(output.read_text())
            for key in ('photo_sha256','depth_sha256','cameras_sha256','images_sha256','usable_panel_pixels'):
                if result[key] != eth_pin[key]:
                    raise ValueError(f'Changed independent stone fixture: {key}')
            measured = result['frozen_depth_anything']
            stone['results'][name] = {key: measured[key] for key in
                ('pearson_after_background_subtraction','true_raised','true_recessed',
                 'raised_recall','always_raised_agreement')}
    if not np.isclose(stone['results']['raw']['pearson_after_background_subtraction'],
                      eth_pin['frozen_depth_anything']['pearson_after_background_subtraction'],atol=1e-9):
        raise ValueError('ETH3D raw control changed')
    report['eth3d'] = stone
    with args.output.open('x') as out:
        out.write(json.dumps(report, indent=2, allow_nan=False)+'\n')


if __name__=='__main__':
    main()

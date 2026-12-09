"""Isolate reading-frame context from groove magnification; no fitted polarity."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from benchmark_hannover_signed_profiles import compare, FIXTURE, MIN_DEPTH_MM

ROOT = FIXTURE.parents[1]
MARGIN = (32, 24)


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def crop_bounds(f):
    h, w = f['shape']
    y0, y1 = f['rows']
    axis = [round(f['center_x_at_y_zero'] + y*f['center_delta_per_y']) for y in range(y0, y1+1)]
    x0 = max(0, min(axis)+f['windows'][0][0]-MARGIN[0])
    x1 = min(w, max(axis)+f['windows'][-1][1]+MARGIN[0]+1)
    # Keep parity with round() in the original diagonal window definition.
    x0 = x0 - x0 % 2
    return x0, max(0, y0-MARGIN[1]), x1, min(h, y1+MARGIN[1]+1)


def checked(p, expected):
    if sha(p) != expected:
        raise ValueError(f'Source hash mismatch: {p.name}')
    return np.load(p, allow_pickle=False)


def tested_model(p, expect):
    return sha(p/'model.safetensors')==expect and sha(p/'config.json')=='c56698d3643dde1f83ea2212759e6b31a22b8f827246a36dd007ee8a22b3ff75'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path)
    p.add_argument('model',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--inference-python',default=sys.executable)
    p.add_argument('--device',choices=['mps','cpu'],default='mps')
    args=p.parse_args()
    fixtures=json.loads(FIXTURE.read_text())
    prior=json.loads((ROOT/'benchmarks/hannover-signed-profiles-v1.json').read_text())
    if not tested_model(args.model,prior['weights_sha256']):
        raise ValueError('Use the frozen Depth Anything V2 Small checkpoint')
    report={
        'source': 'https://doi.org/10.25835/pngok8op',
        'weights_sha256': prior['weights_sha256'], 'fixture_sha256': sha(FIXTURE),
        'model_config_sha256': sha(args.model/'config.json'), 'device': args.device,
        'crop_padding_xy_original_px': MARGIN, 'reference_min_cut_mm': MIN_DEPTH_MM,
        'scope': 'Pre-existing profile windows define an oracle crop. RGB alone enters each inference. Scale/context interventions supplement whole-frame controls; not a production cropper.',
        'results': {},
    }
    for f in fixtures:
        key, stem=f['group'],f['stem']
        paths=[args.data/(stem+s+'.npy') for s in ('','-mm','-depth')]
        rgb=checked(paths[0],f['hashes'][0])
        scan=np.load(paths[1],allow_pickle=False)
        expected=prior['results'][key]
        base=checked(paths[2],expected['prediction_sha256'])
        h,w=f['shape']
        x,y,xx,yy=crop_bounds(f)
        crop=rgb[y:yy,x:xx].copy()
        matched=round(720*max(crop.shape[:2])/max(h,w))
        views={'full_720': (rgb,720,False), 'full_1024': (rgb,1024,False),
               'crop_matched_scale': (crop,matched,True), 'crop_720':(crop,720,True)}
        row={'crop_xyxy': [x,y,xx,yy], 'source_rgb_sha256':sha(paths[0]),
             'scan_sha256':sha(paths[1]),'frozen_full_720_prediction_sha256':sha(paths[2]),
             'scored_profiles':expected['scored_profiles'],'cases':{}}
        with tempfile.TemporaryDirectory(prefix='groove-context-') as tmp:
            for view,(im,size,is_crop) in views.items():
                if view=='full_720':
                    native=base
                else:
                    inp,out=[Path(tmp)/f'{view}-{stem}.npy' for stem in ('rgb','pred')]
                    np.save(inp,im,allow_pickle=False)
                    subprocess.run([args.inference_python,str(ROOT/'scripts/infer.py'),
                        str(inp),str(out),str(args.model),args.device,str(size)],check=True)
                    native=np.load(out,allow_pickle=False)
                if native.shape != im.shape[:2] or not np.isfinite(native).all():
                    raise ValueError('Unexpected output grid or invalid prediction')
                if is_crop:
                    # Only values within the crop are used by compare(). Prove every
                    # scoring window is within that crop; never use a padding region.
                    for sy in range(f['rows'][0],f['rows'][1]+1):
                        at=round(f['center_x_at_y_zero']+sy*f['center_delta_per_y'])
                        assert y<=sy<yy and x<=at+f['windows'][0][0]<=at+f['windows'][-1][1]<xx
                    pred=np.zeros((h,w),dtype=native.dtype)
                    pred[y:yy,x:xx]=native
                else:
                    pred=native
                measured=compare(f,scan,pred,rgb)
                if (measured['scored_profiles']!=expected['scored_profiles'] or
                    measured['readouts']['scan']!=expected['readouts']['scan'] or
                    not np.isclose(measured['scan_core_median_mm'],expected['scan_core_median_mm'])):
                    raise ValueError('Measured scan or support changed')
                sign=measured['readouts']['disparity']
                if view=='full_720' and sign!=expected['readouts']['disparity']:
                    raise ValueError('Frozen full-frame baseline changed')
                scale=size/max(im.shape[:2])
                internal=np.array([max(14,round(k*scale/14)*14) for k in im.shape[:2]])
                row['cases'][view]={
                    'input_resolution_hw': internal.tolist(),
                    'input_scale_xy':(internal[::-1]/np.asarray(im.shape[:2][::-1])).tolist(),
                    'prediction_array_sha256':hashlib.sha256(native.tobytes()).hexdigest(), **sign}
        report['results'][key]=row
    with args.output.open('x') as f:
        f.write(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()

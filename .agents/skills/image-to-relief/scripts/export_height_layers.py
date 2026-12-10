"""Compose a flat-back STL directly from an experimental network's eight layer masks."""
import argparse
import json
from pathlib import Path

import numpy as np
from relief import write_stl


def compose(masks, base_mm, relief_mm):
    masks=np.asarray(masks)
    if (masks.ndim!=3 or masks.shape[0]!=8 or min(masks.shape[1:])<3 or
        masks.dtype!=np.bool_ or not masks[0].all() or np.any(masks[1:] & ~masks[:-1])):
        raise ValueError('Require eight nested boolean support masks on a solid base')
    heights=np.linspace(base_mm,base_mm+relief_mm,8)
    bands=masks.sum(axis=0)-1
    # The mesh XY convention flips image rows; no resizing or re-quantizing.
    return heights[bands][::-1], np.bincount(bands.ravel(),minlength=8)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('prediction',type=Path)
    p.add_argument('stl',type=Path)
    p.add_argument('--width-mm',type=float,default=85)
    p.add_argument('--base-mm',type=float,default=1.6)
    p.add_argument('--relief-mm',type=float,default=1.4)
    a=p.parse_args()
    if (a.stl.suffix.lower()!='.stl' or
        not all(np.isfinite(v) and v>0 for v in (a.width_mm,a.base_mm,a.relief_mm))):
        p.error('Expected a new STL and positive finite dimensions')
    with np.load(a.prediction,allow_pickle=False) as f:
        if str(f['architecture']) not in ('direct-height-layers-v1','frequency-to-eight-height-v1'):
            p.error('Expected a direct layer prediction')
        z,counts=compose(f['support_masks'],a.base_mm,a.relief_mm)
        if not np.array_equal(f['support_masks'].sum(axis=0)-1,f['band']):
            p.error('Layer masks do not match winning bands')
    width=a.width_mm
    report=write_stl(a.stl,z,width,width*z.shape[0]/z.shape[1])
    report['samples_per_layer']=counts.tolist()
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()

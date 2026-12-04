"""One image -> signed height in millimetres; optional no-renormalization STL."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageOps

from relief import ROOT, preview, resize, sha, write_stl


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('image', type=Path)
    p.add_argument('output', type=Path, help='New .npy signed float32 height map')
    p.add_argument('--width-mm', type=float, required=True)
    p.add_argument('--base-mm', type=float, default=1.6)
    p.add_argument('--crop', type=int, nargs=4)
    p.add_argument('--weights', type=Path, default=ROOT/'.runtime/single-relief-v1.safetensors')
    p.add_argument('--stl', action='store_true')
    p.add_argument('--samples', type=int, help='STL grid samples on long edge; default uses native prediction grid')
    a = p.parse_args()
    if a.output.suffix.lower() != '.npy' or not all(math.isfinite(v) and v > 0 for v in (a.width_mm,a.base_mm)):
        p.error('Need .npy output and positive finite width/base dimensions')
    if a.samples is not None and not (a.stl and 3 <= a.samples <= 1024):
        p.error('--samples requires --stl and must be 3..1024')
    if not a.weights.is_file():
        p.error(f'Missing checkpoint {a.weights}; run relief train-single or specify --weights')
    vis, meta = (a.output.with_suffix(s) for s in ('.preview.png','.json'))
    stl = a.output.with_suffix('.stl')
    outputs = [a.output, vis, meta]+([stl] if a.stl else [])
    if any(o.exists() for o in outputs):
        p.error('Choose a new output basename')
    with Image.open(a.image) as img:
        im = ImageOps.exif_transpose(img).convert('RGB')
        if a.crop:
            l,t,r,b = a.crop
            if not (0 <= l < r <= im.width and 0 <= t < b <= im.height):
                p.error('Crop must lie inside the image')
            im = im.crop((l,t,r,b))
        if min(im.size) < 2:
            p.error('Image/crop is too small')
        rgb = np.asarray(im)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.single-',dir=a.output.parent) as temp:
        temp = Path(temp)
        img, field, image_preview, info, model = [temp/f'file{s}' for s in
            ('.rgb.npy','.npy','.png','.json','.stl')]
        np.save(img,rgb,allow_pickle=False)
        subprocess.run([os.environ.get('RELIEF_INFERENCE_PYTHON',sys.executable),
                        str(ROOT/'scripts/train_single.py'),'predict',str(img),str(field),
                        str(a.weights),str(a.width_mm)],check=True)
        z = np.load(field,allow_pickle=False)
        depth = a.width_mm * rgb.shape[0] / rgb.shape[1]
        report = {'model':'single-relief-cnn-v1','weight_sha256':sha(a.weights),
                  'image_sha256':sha(a.image),'crop_ltrb':a.crop,'source_px':list(rgb.shape[:2][::-1]),
                  'grid_xy':list(z.shape[::-1]),'units':'mm relative to nominal blank; positive raised',
                  'size_xy_mm':[a.width_mm,depth], 'signed_min_max_mm':[float(z.min()),float(z.max())]}
        mesh_height = z
        if a.samples:
            f = a.samples / max(z.shape)
            mesh_height = resize(z,tuple(max(3,round(v*f)) for v in z.shape))
        if a.base_mm+float(mesh_height.min()) <= 0:
            p.error('Increase slab thickness to preserve a positive base under the deepest recess')
        top = np.ascontiguousarray((a.base_mm + mesh_height)[::-1])
        if a.stl:
            report['stl'] = write_stl(model,top,a.width_mm,depth)
            report['stl'].update(base_mm=a.base_mm,grid_xy=list(top.shape[::-1]))
        preview(top,a.width_mm,depth,image_preview)
        info.write_text(json.dumps(report,indent=2)+'\n')
        # Exclusive links avoid replacing a concurrent export.
        linked = []
        try:
            for t,o in zip([field,image_preview,info]+([model] if a.stl else []),outputs):
                os.link(t,o)
                linked.append(o)
        except OSError:
            for o in linked:
                o.unlink()
            raise
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()

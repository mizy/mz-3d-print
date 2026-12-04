"""Run the experimental opposite-light CNN on a flat blank and emit a closed STL."""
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
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('first',type=Path)
    p.add_argument('opposite',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--weights',type=Path,required=True)
    p.add_argument('--first-light-deg',type=float,required=True,
                   help='Angle in the image: 0 right, 90 down, 180 left, -90 up')
    p.add_argument('--width-mm',type=float,required=True)
    p.add_argument('--base-mm',type=float,default=1.6,help='Nominal thickness of unengraved flat blank')
    p.add_argument('--crop',nargs=4,type=int)
    p.add_argument('--samples',type=int,default=256)
    a=p.parse_args()
    if a.output.suffix.lower()!='.stl' or not 32<=a.samples<=1024:
        p.error('Use a new .stl and --samples in 32..1024')
    if a.first.resolve()==a.opposite.resolve() or sha(a.first)==sha(a.opposite):
        p.error('Two genuinely distinct, co-registered photos under opposite lights are required')
    if not (0<a.width_mm<float('inf') and .32<a.base_mm<float('inf') and math.isfinite(a.first_light_deg)):
        p.error('Positive width, base greater than 0.32 mm and finite angle are required')
    if not a.weights.is_file():
        p.error('Missing local opposed-light weights')
    out=[a.output.with_suffix(s) for s in ('.preview.png','.json')]+[a.output]
    if any(x.exists() for x in out):
        p.error('One or more output files exist; choose a new name')

    def read(path, fullsize=None):
        with Image.open(path) as raw:
            im=ImageOps.exif_transpose(raw)
            size=im.size
            if fullsize is not None and size!=fullsize:
                p.error('The two photos must match at full size before applying a shared crop')
            if a.crop:
                l,t,r,b=a.crop
                if not (0<=l<r<=im.width and 0<=t<b<=im.height):
                    p.error('Crop is outside the images')
                im=im.crop(a.crop)
            cropped=im.size
            if min(cropped)<2 or max(cropped)/min(cropped)>20:
                p.error('Bad cropped dimensions')
            rgba=im.convert('RGBA')
            rgba.thumbnail((1600,1600),Image.Resampling.LANCZOS)
            return np.asarray(Image.alpha_composite(Image.new('RGBA',rgba.size,'white'),rgba).convert('RGB')),size,cropped

    first,size,(w_px,h_px)=read(a.first)
    second,_,_=read(a.opposite,size)
    if np.array_equal(first,second):
        p.error('Decoded cropped images are identical; provide real opposite-light captures')
    w=a.width_mm
    d=w*h_px/w_px
    scale=a.samples/max(w,d)
    shape=tuple(max(3,round(v*scale)) for v in (d,w))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.opposed-',dir=a.output.parent) as temp:
        temp=Path(temp)
        np.save(temp/'images.npy',np.stack((first,second)),allow_pickle=False)
        try:
            subprocess.run([os.environ.get('RELIEF_INFERENCE_PYTHON',sys.executable),
                            str(ROOT/'scripts/train_opposed.py'),'predict',str(temp/'images.npy'),
                            str(temp/'pred.npy'),str(a.weights),str(a.first_light_deg),str(w)],check=True)
        except subprocess.CalledProcessError as exc:
            raise SystemExit(f'Opposite-light inference failed ({exc.returncode}); no STL written.')
        residual=np.load(temp/'pred.npy',allow_pickle=False)
        if residual.ndim!=2 or not np.isfinite(residual).all():
            raise ValueError('Invalid neural output')
        z=np.ascontiguousarray(a.base_mm+resize(residual,shape)[::-1])
        qa=write_stl(temp/a.output.name,z,w,d)
        preview(z,w,d,temp/out[0].name)
        qa.update(backend='opposed-cnn-v1',base_mm=a.base_mm,first_light_deg=a.first_light_deg,
                  checkpoint=sha(a.weights),inputs=[sha(a.first),sha(a.opposite)],crop=a.crop,
                  signed_relief_mm=[float(z.min()-a.base_mm),float(z.max()-a.base_mm)],
                  assumed_blank='flat',registration='same-size aligned images supplied by user')
        (temp/out[1].name).write_text(json.dumps(qa, indent=2)+'\n')
        created=[]
        try:
            for dest in out:
                os.link(temp/dest.name,dest)
                created.append(dest)
        except OSError:
            for dest in created:
                dest.unlink()
            raise
    print(json.dumps(qa, indent=2))


if __name__=='__main__':
    main()

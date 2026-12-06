"""Freeze physical masks before any model inference; input from NASA NTRS 20240002767."""
import argparse
from hashlib import file_digest
from pathlib import Path
import json
import numpy as np
from scipy import ndimage as ndi
import tifffile
from PIL import Image


def mask_metrics(z, image, safe):
    valid = safe & np.isfinite(z)
    mask = valid & (z <= -.03)
    # Reserve a 24-pixel tile guard band for contextual controls and edge effects.
    interior = np.zeros(z.shape, bool)
    interior[24:-24, 24:-24] = True
    ids, nf = ndi.label(mask, np.ones((3, 3), bool))
    ls = np.arange(1, nf+1)
    area = np.bincount(ids.ravel(), minlength=nf+1)[1:]
    not_interior = np.unique(ids[~interior])
    chosen = ls[(area >= 24) & ~np.isin(ls, not_interior)]
    pits = np.where(np.isin(ids, chosen), ids, 0).astype('int32')
    # A location must remain within one measurement quantum of the reference plane
    # and be at least three pixels away from a measured depression or invalid pixel.
    stable = valid & (np.abs(z) <= .01)
    stable &= ndi.distance_transform_edt(~(mask | ~valid)) >= 3
    gray = image.astype('int16').sum(2)//3
    ring = stable & (ndi.distance_transform_edt(pits == 0) <= 24)
    dark = np.zeros_like(stable)
    # Match on observed gray level with fixed 8-level bins. Never infer truth from brightness.
    for bin_ in np.unique(gray[pits > 0]//8):
        dark |= ring & (gray//8 == bin_)
    return pits, stable, dark


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    for name, expected in {
        "disk_profilometry_top_height_image.tif": "4caa67328996c0e9ad2d4a1734d696040496394501675207770716c385bafceb",
        "disk_profilometry_top_optical_image.tif": "323f2dfa19c9cc5cb2e93a1b2fb06cf6925c3dea532f5800a0f08274c653299a",
        "height.csv": "2cee595f5cd2396aa0314b732567a47f6478ef813f3d71c951b3cdfe208de07f",
    }.items():
        with (a.src / name).open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != expected:
                p.error(f"Unexpected NASA source bytes: {name}")
    h=tifffile.imread(a.src/'disk_profilometry_top_height_image.tif')
    c=np.asarray(Image.open(a.src/'disk_profilometry_top_optical_image.tif').convert('RGB'))
    if h.shape != c.shape[:2] or h.shape != (3259,3195) or h.dtype.kind != 'f':
        raise ValueError('Expected raw registered NASA height and optical TIFF pair')
    if 'Unit,mm' not in (a.src/'height.csv').read_text(encoding='utf-8-sig'):
        raise ValueError('Height units must be millimeters')
    a.out.mkdir(exist_ok=False)
    tiles=[]
    C=256
    for y in range(1629-4*C,1629+4*C,C):
        for x in range(1597-4*C,1597+4*C,C):
            X,Y=np.meshgrid(np.arange(x,x+C),np.arange(y,y+C))
            safe=(X-1597)**2+(Y-1629)**2 < 1150**2
            z=h[y:y+C,x:x+C]; rgb=c[y:y+C,x:x+C]
            pits,stable,dark=mask_metrics(z,rgb,safe)
            n=np.unique(pits).size-1
            if n==0 or dark.sum()<32:
                continue
            name=f'x{x}-y{y}'
            Image.fromarray(rgb).save(a.out/(name+'.png'))
            np.savez_compressed(a.out/(name+'.npz'),height_mm=z,pits=pits,stable=stable,dark=dark)
            tiles.append(dict(name=name,crop_xywh=[x,y,C,C],pits=n,dark=int(dark.sum())))
    # Full centered 2304px ROI reports survival after a fixed 9x resampling;
    # do not conflate native tile results with the full-disk presentation.
    C2=2304
    x0,y0=1597-C2//2,1629-C2//2
    X,Y=np.meshgrid(np.arange(x0,x0+C2),np.arange(y0,y0+C2))
    safe=(X-1597)**2+(Y-1629)**2 < 1150**2
    z=h[y0:y0+C2,x0:x0+C2]; valid=np.isfinite(z)&safe
    rb=lambda v:v.reshape(256,9,256,9)
    count=rb(valid).sum((1,3))
    sum_=rb(np.where(valid,z,0)).sum((1,3))
    full=np.divide(sum_,count,out=np.full_like(sum_,np.nan),where=count>=77)
    native_pit=(z<=-.03)&valid
    block_support=rb(native_pit).sum((1,3))
    manifest=dict(source='https://ntrs.nasa.gov/citations/20240002767',scope='external_holdout_only',input_kind='measured optical texture, single RGB per inference',independent_objects=1,
                  source_xy_mm_per_pixel=.0074,vertical_quantum_mm=.01,pit_cutoff_mm=-.03,
                  native_crop_physical_width_mm=1.8944,tiles=tiles,
                  full_centered_roi=dict(crop_xywh=[x0,y0,C2,C2],sampled_grid=[256,256],
                    sampling='9x9 box; require 77 valid pixels; assay geometrical survival only',
                    sample_pitch_mm=.0666,highres_pit_pixels=int(native_pit.sum()),
                    sampled_cells_touched_by_pit=int((block_support>0).sum()),
                    touched_cells_retaining_depth_le_minus_003=int(((block_support>0)&(full<=-.03)).sum())))
    (a.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(len(tiles),'tiles',sum(m['pits'] for m in tiles),'pits',manifest['full_centered_roi'])
if __name__=='__main__': main()

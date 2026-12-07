"""One local relative-depth test with two separately captured lights, not a metric scan."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

SOURCE = "https://github.com/digitalepigraphy/RosettaStone/tree/941cd2d72156b41e569810aa4c9acd5f2a5531c5"
HASHES = {
    "Heightmap.png": "793ce23c0ef6ab1524e0f5809e98812a3f22cc4bb0bdf26c6aa93097f8fab43f",
    "ImageLeft.png": "27c8e84fa3f760358090297892ed96d68c54daf370edcd483b6c44fd8d5023bb",
    "ImageRight.png": "0cfaf0877482ca0a0d675e5351c7e67d4ba8cfa73930758a75556b40fc8f80d2",
}
BOX = (3800, 2550, 4824, 3574)  # interior crop, chosen by photo before prediction
N = 512
LIGHTS = ("ImageLeft", "ImageRight")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def corr(a, b):
    a, b = a.ravel().astype(float), b.ravel().astype(float)
    a, b = a-a.mean(), b-b.mean()
    den = np.linalg.norm(a)*np.linalg.norm(b)
    return float(a@b/den) if den else None


def gradient_xy(a, sigma=1.):
    dy, dx = np.gradient(gaussian_filter(a, sigma))
    return dx, dy


def sign_acc(a, b, mask):
    return float((np.sign(a[mask]) == np.sign(b[mask])).mean())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path, help="Local, exact BM_EA_24_part1 PNG files")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--prepare", action="store_true", help="Write local camera crops")
    group.add_argument("--score", type=Path, metavar="REPORT", help="Read native predictions, write JSON")
    a = p.parse_args()
    folder=a.directory
    for name, expected in HASHES.items():
        if digest(folder/name)!=expected:
            p.error(f"Different dataset bytes: {name}")
    h=np.asarray(Image.open(folder/"Heightmap.png").convert("RGB").crop(BOX),dtype=np.float32)
    # Upstream Depthmap-to-3D viewer uses HSL lightness, not a calibrated RGB depth packing.
    href=np.round((h.max(axis=-1)+h.min(axis=-1))*.5)
    photos={side:Image.open(folder/(side+".png")).convert("RGB").crop(BOX) for side in LIGHTS}
    if a.prepare:
        for side,im in photos.items():
            im.resize((N,N),Image.Resampling.LANCZOS).save(folder/(side+"-crop.png"))
        return
    d1,d2=[np.asarray(im.convert("L"),dtype=np.float32) for im in photos.values()]
    dl=(d1-d2)/(d1+d2+10)
    dl-=gaussian_filter(dl,8)
    hp=href-gaussian_filter(href,8)
    dx,_=gradient_xy(hp,2)
    subset=np.s_[16:-16:3,16:-16:3]
    target=href.reshape(N,2,N,2).mean((1,3))
    window=np.s_[12:-12,12:-12]
    tx,ty=(e[window] for e in gradient_xy(target))
    masks=[np.abs(dim)>=np.quantile(np.abs(dim),.8) for dim in (tx,ty)]
    out = {
      "source": SOURCE,
      "credit": "Amin, Barmpoutis, Berti, Bozia, Hensel and Naether; Depth map of the Rosetta Stone (2018), doi:10.17613/t1e2-0w02.",
      "source_terms": "CC BY-NC-SA 4.0. Local evaluation only; no dataset images or trained derivatives distributed.",
      "scope": "Real captured lighting; relative photometric reconstruction of the same object, not independent measured depth. No millimetres or promotion.",
      "fixture_sha256": HASHES,
      "crop_xyxy": BOX,
      "photo_difference_crosscheck_x_slope_corr": corr(dx[subset],dl[subset]),
      "per_light": {},
    }
    pred=[]
    for side,original in photos.items():
        reference_rgb=original.resize((N,N),Image.Resampling.LANCZOS)
        npz=folder/(side+"-native.npz")
        with np.load(npz,allow_pickle=False) as f:
            field, rgb=f["height"],f["rgb"]
        source_rgb=np.asarray(reference_rgb,dtype=np.float32).transpose(2,0,1)/255
        if field.shape!=(N,N) or not np.isfinite(field).all() or not np.allclose(source_rgb,rgb,atol=1e-6):
            p.error(f"Wrong prediction geometry or input RGB: {side}")
        gx,gy=(e[window] for e in gradient_xy(field))
        out["per_light"][side]={"prediction_sha256":digest(npz),
            "x_slope_corr":corr(gx,tx),"y_slope_corr":corr(gy,ty),
            "signed_accuracy_top_20pct_x_slope":sign_acc(gx,tx,masks[0]),
            "signed_accuracy_top_20pct_y_slope":sign_acc(gy,ty,masks[1])}
        pred.append((gx,gy))
    out["between_lights"]={"x_slope_corr":corr(pred[0][0],pred[1][0]),
                           "y_slope_corr":corr(pred[0][1],pred[1][1])}
    with a.score.open("x") as stream:
        stream.write(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()

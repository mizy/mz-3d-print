"""Prepare individual real illuminations and registered scan normals from DiLiGenT-Pi."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.io import loadmat

CAPTURES = ("001","018","030")
OBJECTS = ("Astro","Bagua-R")
SOURCE = "https://photometricstereo.github.io/diligentpi.html"
DATASET = "https://www.kaggle.com/datasets/zaiyanyang/diligent-pi"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def box(a, size):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize(size,Image.Resampling.BOX))


def camera_curl_check(n, valid):
    """Check the y-axis convention by integrability, independently of any predictor."""
    gx=-n[...,0]/n[...,2].clip(.2,1)
    gy=n[...,1]/n[...,2].clip(.2,1)
    f=valid[1:-1,1:-1]&valid[:-2,1:-1]&valid[2:,1:-1]&valid[1:-1,:-2]&valid[1:-1,2:]
    dx=gx[2:,1:-1]-gx[:-2,1:-1]; dy=gy[1:-1,2:]-gy[1:-1,:-2]
    return dict(camera_y_up=float(np.median(abs(dx-dy)[f])),
                alternate_camera_y_down=float(np.median(abs(dx+dy)[f])))


def opposite_pairs(directions, names, anchors=("018","030")):
    norms=np.linalg.norm(directions,axis=1)
    if np.any(~np.isfinite(norms)) or np.any(norms<=0):
        raise ValueError("Invalid light directions")
    unit=directions/norms[:,None]
    pairs=[]
    for key in anchors:
        target=unit[names.index(key)]*[-1,-1,1]
        similarity=unit@target
        i=int(np.argmax(similarity))
        angle=float(np.degrees(np.arccos(np.clip(similarity[i],-1,1))))
        if names[i] in anchors or angle>5 or any(p["opposite"]==names[i] for p in pairs):
            raise ValueError("Expected a distinct near-opposite light for each capture")
        pairs.append(dict(anchor=key,opposite=names[i],angle_to_mirrored_deg=angle))
    return pairs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--opposite-lights",action="store_true")
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    results=[]
    for name in OBJECTS:
        source=a.source/name
        normal=loadmat(source/"Normal_gt.mat")["Normal_gt"].astype(np.float32)
        valid=np.asarray(Image.open(source/"mask.png"),dtype=bool)&(normal[...,2]>.35)
        if normal.shape[:2]!=valid.shape or not valid.any() or not np.isfinite(normal[valid]).all():
            raise ValueError("Expected a registered normals and mask pair")
        diag=camera_curl_check(normal,valid)
        if not diag["camera_y_up"]<diag["alternate_camera_y_down"]:
            raise ValueError("Normals do not match documented RGB axes")
        rows,cols=valid.shape
        s=448/max(rows,cols)
        size=(round(cols*s),round(rows*s))
        valid2=box(valid,size)>.995
        n2=np.stack([box(np.where(valid,n,0),size) for n in normal.transpose(2,0,1)],-1)
        n2=n2/np.maximum(np.linalg.norm(n2,axis=-1,keepdims=True),1e-6)
        d=a.output/name; d.mkdir()
        np.savez_compressed(d/"scan-normal.npz",normal=n2,valid=valid2)
        dirs=np.loadtxt(source/"light_directions.txt")
        names=[Path(x).stem for x in (source/"filenames.txt").read_text().split()]
        if len(dirs)!=len(names):
            raise ValueError("Unexpected light metadata")
        pairs=opposite_pairs(dirs,names) if a.opposite_lights else []
        frames=[]
        for key in (*CAPTURES,*(p["opposite"] for p in pairs)):
            path=source/f"{key}.mat"
            raw=loadmat(path)["img"].astype(np.float32)
            if raw.shape!=normal.shape or not np.isfinite(raw).all():
                raise ValueError("RGB is not registered to scan normals")
            # One uniform exposure gain and display gamma per real capture. No relighting
            # and no per-pixel use of the depth labels.
            gain=max(1e-5,float(np.percentile(raw[valid],98)))
            rgb=np.uint8(np.clip((raw/gain).clip(0,1)**(1/2.2)*255+.5,0,255))
            photo=d/f"{key}.png"
            Image.fromarray(rgb).resize(size,Image.Resampling.LANCZOS).save(photo)
            frames.append(dict(exposure=key,rgb_sha256=digest(path),local_photo_sha256=digest(photo),
                               direction_camera=dirs[names.index(key)].tolist(),exposure_clip=gain))
        results.append(dict(object=name,group="DiLiGenT-Pi held out",frames=frames,
                       **({"opposite_pairs":pairs} if pairs else {}),
                       original_normal_sha256=digest(source/"Normal_gt.mat"),
                       native_mask_sha256=digest(source/"mask.png"),
                       evaluated_normal_sha256=digest(d/"scan-normal.npz"),
                       camera_curl_check=diag,valid_pixels=int(valid2.sum()),grid_xy=size))
    manifest=dict(source=SOURCE,download=DATASET,split="external_holdout_only",
                  input_kind="real registered single light photographs",
                  license_reported_by_distribution="CC BY-SA 4.0",
                  note="Uses measured normals, not absolute depth. No downloaded pixel or scan assets are included in the repository.",
                  objects=results)
    (a.output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("Prepared",sum(len(o["frames"]) for o in results),"single-photo evaluations across",len(results),"held-out objects",flush=True)


if __name__=="__main__":
    main()

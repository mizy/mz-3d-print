"""Prepare the RRD Borobudur publication's registered grayscale pairs locally."""
import argparse
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile

import numpy as np
from PIL import Image

SOURCE = "https://pmc.ncbi.nlm.nih.gov/articles/PMC7900221/"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--count",type=int,default=10)
    a=p.parse_args()
    if not 1<=a.count<=30:
        p.error("Select 1–30 distinct photos")
    a.output.mkdir(parents=True,exist_ok=False)
    groups=defaultdict(dict)
    written=[]
    with ZipFile(a.archive) as z:
        for info in z.infolist():
            name=PurePosixPath(info.filename)
            if len(name.parts)!=3 or not re.fullmatch(r"Boro_\d+",name.parent.name):
                continue
            if name.name.lower()=="registered.jpg":
                groups[name.parent.name]["depth"]=info
            elif re.fullmatch(r"P\d+\.JPG",name.name,flags=re.I):
                groups[name.parent.name].setdefault("photo",[]).append(info)
        seen=set()
        for group in sorted(groups,key=lambda n:int(n.split("_")[-1])):
            row=groups[group]
            if "depth" not in row or len(row.get("photo",[]))!=1:
                continue
            names=[row["photo"][0],row["depth"]]
            if any(not 0<n.file_size<25_000_000 for n in names):
                raise ValueError("Unexpected member size")
            photo_bytes, depth_bytes=[z.read(n) for n in names]
            h=sha256(photo_bytes).hexdigest()
            if h in seen:
                continue
            with Image.open(BytesIO(photo_bytes)) as x, Image.open(BytesIO(depth_bytes)) as d:
                if x.size!=d.size or d.mode!="L" or x.getexif().get(274,1)!=1:
                    continue
                # Uncertain border, white holes and black frame excluded before downsample.
                w,h0=x.size
                crop=tuple(round(v*k) for v,k in zip((w,h0,w,h0),(.12,.12,.88,.88)))
                data=np.asarray(d.crop(crop),np.float32)
                mask=(data>3)&(data<244)
                size=(448,round(448*data.shape[0]/data.shape[1]))
                roi=Image.fromarray(mask.astype(np.float32)).resize(size,Image.Resampling.BOX)
                area=np.asarray(roi)
                pix=Image.fromarray(np.where(mask,data,np.float32(0))).resize(size,Image.Resampling.BOX)
                y=np.asarray(pix)/np.maximum(area,1e-6)
                valid=area>=.995
                if valid.mean()<.65:
                    continue
                lo,hi=np.percentile(y[valid],[2,98])
                if hi-lo<8:
                    continue
                # Darker features are nearer in the provided map (checked against protruding stone profiles).
                # The published processed JPEG is not a reliable source of absolute millimetres.
                label=np.where(valid,1-np.clip((y-lo)/(hi-lo),0,1),0).astype(np.float32)
                out=a.output/group
                out.mkdir()
                # Photographs are decoded/cropped only, not used for fitting.
                x.crop(crop).convert("RGB").resize(size,Image.Resampling.LANCZOS).save(out/"photo.png")
                np.savez_compressed(out/"registered.npz",height_relative=label,valid=valid)
            seen.add(h)
            written.append(dict(id=group,group="RRD Borobudur external only",source_photo=names[0].filename,
                        source_depth=names[1].filename,photo_sha256=h,
                        registered_depth_sha256=sha256(depth_bytes).hexdigest(),
                        resolution=[w,h0],crop=crop,coverage=float(valid.mean()),
                        source_range_8bit=[float(lo),float(hi)]))
            if len(written)==a.count:
                break
    if len(written)!=a.count:
        raise ValueError(f"Only {len(written)} usable distinct photographs")
    manifest=dict(source=SOURCE, archive_sha256=sha256(a.archive.read_bytes()).hexdigest(),
             split="external_holdout_only",input_kind="registered_real_photo",
             target="relative, dark is nearer; mask imputed/padded values; no metric depth claim",
             samples=written)
    (a.output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(f"{len(written)} distinct published RGB/depth pairs selected",flush=True)


if __name__=="__main__":
    main()

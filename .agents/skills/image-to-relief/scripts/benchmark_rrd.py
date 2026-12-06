"""Compare single-image relief models on real RGB with registered relative depth."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from benchmark_gated_detail import context, run, sha
from benchmark_native import input_rgb, model, predict
from intuition_relief import load_model


def scores(z,y,valid):
    omit=F.max_pool2d(torch.from_numpy((~valid).astype(np.float32))[None,None],7,1,3)[0,0].numpy()>0
    valid=valid&~omit
    d=np.gradient(y)
    edge=valid&(np.hypot(*d)>.016)
    if valid.sum()<1000 or edge.sum()<100:
        raise ValueError("Insufficient foreground or aligned slopes")
    lo,hi=np.percentile(z[valid],[2,98])
    span=float(hi-lo)
    corr=0. if span<1e-7 or z[valid].std()<1e-8 else float(np.corrcoef(z[valid],y[valid])[0,1])
    z2=np.clip((z-lo)/max(hi-lo,1e-6),0,1)
    dz=np.stack(np.gradient(z2))[:,edge].ravel()
    dy=np.stack(d)[:,edge].ravel()
    de=abs(dy)>.01
    return dict(correlation=corr, edge_gradient_signed_agreement=float(np.mean(dz[de]*dy[de]>0)),
                relative_normalized_centered_mae=float(np.mean(abs((z2-y)[valid]-np.median((z2-y)[valid])))),
                predicted_height_p02_p98_mm=span,valid_points=int(valid.sum()))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("fixture","model","fit","weights","native_coarse","native_detail","output"):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    if a.output.exists():
        p.error("Choose a new output path")
    torch.set_num_threads(4)
    manifest=json.loads((a.fixture/"manifest.json").read_text())
    if manifest["input_kind"]!="registered_real_photo":
        raise ValueError("Expected registered real photos")
    ctx=context(a.model,a.fit,a.weights)
    coarse=load_model(str(a.native_coarse))
    detail=model(a.native_detail,sha(a.native_coarse))
    out={}
    names=["native","frozen_prior","gated_candidate","flat"]
    for case in manifest["samples"]:
        path=a.fixture/case["id"]
        with np.load(path/"registered.npz",allow_pickle=False) as f:
            y,valid=f["height_relative"],f["valid"]
        rgb=input_rgb(path/"photo.png",max(y.shape))
        if rgb.shape[-2:]!=y.shape:
            raise ValueError("Unexpected RGB/geometry alignment")
        z=predict(coarse,[detail],rgb[None])[0][0]
        pred=run(rgb,*ctx)
        out[case["id"]]={k:scores(f,y,valid) for k,f in zip(names,[z,*pred,np.zeros_like(z)])}
    aggregate={n:{k:float(np.mean([r[n][k] for r in out.values()])) for k in
                   ("correlation","edge_gradient_signed_agreement","relative_normalized_centered_mae","predicted_height_p02_p98_mm")}
               for n in names}
    report=dict(
        protocol="real-registered-RRD-v1",archive_sha256=manifest["archive_sha256"],
        source=manifest["source"],holdout_only=True,
        note="Outdoor real photographs registered to grayscale scan depth, not treated as millimetre truth.",
        checkpoint_sha256={k:sha(getattr(a,k)) for k in ("fit","weights","native_coarse","native_detail")},
        aggregate=aggregate, samples=manifest["samples"], per_photo=out)
    with a.output.open("x") as f:
        f.write(json.dumps(report,indent=2)+"\n")
    print(json.dumps(aggregate,indent=2),flush=True)


if __name__=="__main__":
    main()

"""Select a physical smoothing support using only training-group cross-validation."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from benchmark_prior import AutoModelForDepthEstimation, features
from benchmark_native import digest, input_rgb, model as native_model, predict as native_predict, profile
from benchmark_scan import scores
from intuition_relief import load_model
from train_mesh_relief import assets, geometry_patch, relight

MODES = ("fixed-13px", "relative-18pct", "physical-3.4mm", "physical-1.7mm")


def support(mode, cols, width_mm):
    if mode == "fixed-13px":
        return 13
    if mode == "relative-18pct":
        samples = cols*13/72
    else:
        mm = 3.4 if mode == "physical-3.4mm" else 1.7
        samples = mm*(cols-1)/width_mm+1
    return max(3,2*round((samples-1)/2)+1)


def split(depth, mode, width_mm):
    k=support(mode,depth.shape[1],width_mm)
    a=torch.from_numpy(depth)[None,None]
    lo=F.avg_pool2d(a,k,1,k//2,count_include_pad=False)[0,0].numpy()
    return np.stack((lo,depth-lo),-1)


def fit(rows, mode):
    acc=np.zeros((2,2),np.float64)
    tgt=np.zeros(2,np.float64)
    for depth,y,width in rows:
        a=split(depth,mode,width).reshape(-1,2)
        a=a-a.mean(0)
        b=y.ravel()-y.mean()
        acc+=a.T@a/max(1,len(a))
        tgt+=a.T@b/max(1,len(a))
    return np.linalg.solve(acc+.003*len(rows)*np.eye(2),tgt).clip(0,1.5)


def error(rows, mode, coeff):
    summary=[]
    for depth,y,width in rows:
        z=split(depth,mode,width)@coeff
        e=z-y
        summary.append([np.abs(e-np.median(e)).mean(),
                        np.abs(np.gradient(e)).mean()])
    return np.mean(summary,axis=0)


@torch.inference_mode()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("labels","model","calibration","output"):
        p.add_argument(key,type=Path)
    p.add_argument("--scan",type=Path,action="append",required=True)
    p.add_argument("--native-coarse",type=Path,required=True)
    p.add_argument("--native-detail",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():
        p.error("Choose a new report path")
    torch.set_num_threads(4)
    device="mps" if torch.backends.mps.is_available() else "cpu"
    model=AutoModelForDepthEstimation.from_pretrained(str(a.model),local_files_only=True,
            trust_remote_code=False,use_safetensors=True).eval().to(device)
    normalized=lambda x:features(x,model,device).sum(-1)
    native_coarse=load_model(str(a.native_coarse))
    native_detail=native_model(a.native_detail,digest(a.native_coarse))
    native=lambda x:native_predict(native_coarse,[native_detail],x[None])[0][0]
    def resize(x,n):
        return F.interpolate(torch.from_numpy(x)[None],(n,n),mode="bilinear",align_corners=False)[0].numpy()
    groups={}
    for i,(name,_,field) in enumerate(assets(a.labels)["train"]):
        rows=[]
        for j in range(5):
            y=geometry_patch(field,np.random.default_rng(91687+i*41+j))
            for k,(width,n) in enumerate(((12.,56),(20.,72),(33.,104))):
                rng=np.random.default_rng(82011+i*91+j*10+k)
                x=resize(relight(y*20/width,rng,(-.9,1.4,2.9)[(j+k)%3]),n)
                rows.append((normalized(x),resize(y[None],n)[0],width))
        groups[name]=rows
        print("train-only render bank",name,flush=True)
    selection={}
    for mode in MODES:
        per_group=[]
        for held,rows in groups.items():
            others=[r for k,v in groups.items() if k!=held for r in v]
            per_group.append(error(rows,mode,fit(others,mode)))
        m=np.mean(per_group,axis=0)
        selection[mode]={"centered_mae_mm":float(m[0]),"slope_mae_mm_per_px":float(m[1]),
                         "selection_score":float(m[0]+.7*m[1])}
    chosen=min(selection,key=lambda mode:selection[mode]["selection_score"])
    variants=list(dict.fromkeys(("fixed-13px",chosen)))
    weights={k:fit([r for rows in groups.values() for r in rows],k) for k in variants}
    out=dict(method="scale-ablation-train-only-v1",selected_mode=chosen,
        training_object_sha256={name:digest(a.labels/f"{name}.npz") for name in groups},
        depth_model_sha256=digest(a.model/"model.safetensors"),cv=selection,
        locked_fit={k:v.tolist() for k,v in weights.items()},
        control_sha256={"native_coarse":digest(a.native_coarse),"native_detail":digest(a.native_detail)},
        calibration_truth_sha256=digest(a.calibration/"truth.npz"),calibration={},museum={})
    with np.load(a.calibration/"truth.npz",allow_pickle=False) as f:
        labels,y,width=f["focus_labels"],f["detail_mm"],float(f["board_width_mm"])
    for light in ("first","opposite"):
        rgb=input_rgb(a.calibration/f"{light}.png",max(y.shape))
        d=normalized(rgb)
        out["calibration"][light]={mode:{k:profile(z,i,labels)
            for i,k in enumerate(("blank","paint","groove","painted_groove"),1)}
            for mode,z in {"truth":y,"native_control":native(rgb),"plain_depth_control":1.2*d,
                           **{m:split(d,m,width)@weights[m] for m in variants}}.items()}
    for fixture in a.scan:
        info=json.loads((fixture/"manifest.json").read_text())
        if info["split"]!="external_holdout":
            p.error("Expected an external holdout")
        with np.load(fixture/"height.npz",allow_pickle=False) as f:
            y,mask=f["height_mm"],f["valid"]
        inputs=[input_rgb(fixture/f"lighting-{k}.png",max(y.shape)) for k in range(4)]
        raw=[normalized(x) for x in inputs]
        out["museum"][info["object_id"]]=dict(group=info["holdout_group"],height_sha256=digest(fixture/"height.npz"),
            native_control=scores([native(x) for x in inputs],y,mask),
            plain_depth_control=scores([d*info["p01_p99_relief_span_mm"] for d in raw],y,mask),
            **{m:scores([split(d,m,info["width_mm"])@weights[m] for d in raw],y,mask) for m in variants})
    with a.output.open("x") as f:
        f.write(json.dumps(out,indent=2)+"\n")
    print(chosen,selection,flush=True)


if __name__ == "__main__":
    main()

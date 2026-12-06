"""Score signed relief slope directions against independent metrology normals."""
import argparse
import json
from pathlib import Path

import numpy as np

def slope_fields(z,n,valid):
    if z.shape!=valid.shape or n.shape!=(*z.shape,3):
        raise ValueError("Profiles must use the same registered grid")
    gt=n[..., :2]*np.array([-1,+1],np.float32)/n[...,2,None].clip(.2,1)
    dy,dx=np.gradient(z)
    p=np.stack((dx,dy),axis=-1)
    edge=np.linalg.norm(gt,axis=-1)>.12
    inner=np.zeros_like(valid)
    inner[1:-1,1:-1]=valid[1:-1,1:-1]&valid[:-2,1:-1]&valid[2:,1:-1]&valid[1:-1,:-2]&valid[1:-1,2:]
    edge &= inner
    ng=np.linalg.norm(gt[edge],axis=-1)
    if len(ng)<50:
        raise ValueError("Insufficient reliable slopes for evaluation")
    pp=p[edge]
    norm=np.linalg.norm(pp,axis=-1)
    cosine=(gt[edge]*pp).sum(-1)/np.maximum(ng*norm,1e-9)
    coverage=norm>1e-5
    return cosine,coverage


def score(z,n,valid):
    cosine,coverage=slope_fields(z,n,valid)
    return dict(gradient_cosine_mean=float(np.mean(np.where(coverage,cosine,0))),
                signed_gradient_agreement=float(np.mean((cosine>0)&coverage)),
                active_predicted_slope_fraction=float(np.mean(coverage)),
                valid_edge_pixels=int(len(cosine)))


def paired_score(first,second,n,valid):
    a,active_a=slope_fields(first,n,valid)
    b,active_b=slope_fields(second,n,valid)
    correct_a=(a>0)&active_a
    correct_b=(b>0)&active_b
    return dict(both_correct=float(np.mean(correct_a&correct_b)),
                one_correct=float(np.mean(correct_a^correct_b)),
                neither_correct=float(np.mean(~(correct_a|correct_b))))


def main():
    from benchmark_gated_detail import setup, sha
    from benchmark_gradient_guard import gradient_guard
    from benchmark_native import input_rgb

    p=argparse.ArgumentParser(description=__doc__)
    for name in ("fixture","labels","model","fit","weights","native_coarse","native_detail","output"):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    if a.output.exists():
        p.error("Choose an unused path")
    parts=setup(a)
    catalog=json.loads((a.fixture/"manifest.json").read_text())
    if catalog["split"]!="external_holdout_only":
        p.error("Expected independently held-out metrology")
    report=dict(method="real-photo-scan-normal-directions-v1",fixture=catalog,
                checkpoint_sha256={k:sha(getattr(a,k)) for k in ("fit","weights","native_coarse","native_detail")},
                depth_model_sha256=sha(a.model/"model.safetensors"),results={})
    methods=("baseline","frozen_prior","gated","guard")
    for o in catalog["objects"]:
        d=a.fixture/o["object"]
        normal_path=d/"scan-normal.npz"
        if sha(normal_path)!=o["evaluated_normal_sha256"]:
            raise ValueError("Normals fixture differs from its recorded hash")
        with np.load(normal_path,allow_pickle=False) as f:
            n,valid=f["normal"],f["valid"]
        result={}; height_by_exposure={}
        for frame in o["frames"]:
            photo=d/(frame["exposure"]+".png")
            if sha(photo)!=frame["local_photo_sha256"]:
                raise ValueError("Photo fixture differs from its recorded hash")
            maps=parts(input_rgb(photo,max(valid.shape)))
            guard,_=gradient_guard(maps[1],maps[2])
            fields=dict(zip(methods,[*maps,guard]))
            result[frame["exposure"]]={k:score(z,n,valid) for k,z in fields.items()}
            if o.get("opposite_pairs"):
                height_by_exposure[frame["exposure"]]=fields
        report["results"][o["object"]]=result
        if o.get("opposite_pairs"):
            report["method"]="real-photo-scan-normal-opposite-lights-v2"
            report.setdefault("paired_results",{})[o["object"]]=[
                {**pair,"scores":{k:paired_score(height_by_exposure[pair["anchor"]][k],
                                                  height_by_exposure[pair["opposite"]][k],n,valid)
                                   for k in methods}}
                for pair in o["opposite_pairs"]
            ]
    report["mean_capture_agreement"]={k:float(np.mean([r[k]["signed_gradient_agreement"]
                for o in report["results"].values() for r in o.values()])) for k in methods}
    if "paired_results" in report:
        report["mean_pair_both_correct"]={
            k:float(np.mean([row["scores"][k]["both_correct"]
                             for rows in report["paired_results"].values() for row in rows]))
            for k in methods}
    with a.output.open("x") as f:
        f.write(json.dumps(report,indent=2)+"\n")
    print(report["mean_capture_agreement"],flush=True)


if __name__=="__main__":
    main()

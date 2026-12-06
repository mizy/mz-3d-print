"""Evaluate gated relief against the pinned prior, calibration, and scan baselines."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from safetensors import safe_open
from safetensors.torch import load_file

from benchmark_native import model, predict, profile, verdict
from benchmark_prior import features
from benchmark_scan import scores
from intuition_relief import input_rgb, load_model
from train_gated_detail import ARCH, GatedDetail, AutoModelForDepthEstimation, sha, training_label_hash
from train_mesh_relief import assets, geometry_patch, metric, relight


def context(model_dir, fit_path, weights, expected_training_hash=None):
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    depth = AutoModelForDepthEstimation.from_pretrained(
        str(model_dir), use_safetensors=True, local_files_only=True, trust_remote_code=False
    ).eval().to(device)
    with safe_open(weights, framework="pt", device="cpu") as f:
        meta=f.metadata() or {}
    if any(meta.get(k)!=v for k,v in {
            "architecture":ARCH, "prior_fit_sha256":sha(fit_path),
            "depth_sha256":sha(model_dir/"model.safetensors")}.items()):
        raise ValueError("Checkpoint does not match the frozen prior")
    if expected_training_hash and meta.get("training_labels")!=expected_training_hash:
        raise ValueError("Training corpus does not match the declared held-out split")
    gate=GatedDetail().eval()
    gate.load_state_dict(load_file(weights))
    beta=np.asarray(json.loads(fit_path.read_text())["fit"]["weights_mm"],np.float32)
    return depth, gate, beta, device


@torch.inference_mode()
def run(x, depth, gate, beta, device):
    prior=features(x,depth,device)@beta
    y, _ = gate(torch.from_numpy(x)[None],torch.from_numpy(prior)[None,None])
    return [prior, y[0,0].numpy()]


def setup(args):
    torch.set_num_threads(4)
    ctx=context(args.model,args.fit,args.weights,training_label_hash(args.labels))
    coarse=load_model(str(args.native_coarse))
    old=model(args.native_detail,sha(args.native_coarse))

    def parts(x):
        old_height=predict(coarse,[old],x[None])[0][0]
        return [old_height,*run(x,*ctx)]
    return parts


def compare(args):
    parts=setup(args)
    fields=("baseline","prior","candidate")
    report = dict(
        architecture=ARCH,
        checkpoint_sha256={k:sha(getattr(args,k)) for k in ("weights","fit","native_coarse","native_detail")},
        depth_sha256=sha(args.model/"model.safetensors"),
        synthetic_input_notice="All quantitative input RGBs here are synthetic relighting. SMK depth comes from real scans.",
        calibration_profiles_mm={}, whole_object_holdout={}, museum_scan_holdout={})
    with np.load(args.calibration/"truth.npz",allow_pickle=False) as t:
        y, labels=t["detail_mm"], t["focus_labels"]
    board_names=("blank","paint","groove","painted_groove")
    if args.surfaces:
        args.surfaces.mkdir(parents=True,exist_ok=False)
    for light in ("first","opposite"):
        result=parts(input_rgb(args.calibration/f"{light}.png",max(y.shape)))
        if args.surfaces:
            np.savez_compressed(args.surfaces/f"{light}.npz", **dict(zip(fields,result)))
        report["calibration_profiles_mm"][light]={
            name:{method:profile(a,k,labels) for method,a in zip(("truth",*fields),(y,*result))}
            for k,name in enumerate(board_names,1)}
    for i,(name,category,field) in enumerate(assets(args.labels)["holdout"]):
        out=[]
        for j in range(18):
            y=geometry_patch(field,np.random.default_rng(1749+i*71+j),j)
            for l,az in enumerate((-2.6,-1.1,.45,2.15)):
                x=relight(y,np.random.default_rng(829+j*31+l),az,l%2==0)
                out.append([metric(z,y) for z in parts(x)])
        report["whole_object_holdout"][name]=dict(category=category,images=len(out),
            **dict(zip(fields,np.mean(out,axis=0).tolist())))
        print("heldout",name,flush=True)
    for scan_dir in args.scan:
        info=json.loads((scan_dir/"manifest.json").read_text())
        if info["split"]!="external_holdout" or info["input_kind"]!="real_scan_synthetic_relighting":
            raise ValueError("Benchmark requires separately held out real scan geometry")
        with np.load(scan_dir/"height.npz",allow_pickle=False) as f:
            y,valid=f["height_mm"],f["valid"]
        out=[parts(input_rgb(scan_dir/f"lighting-{i}.png",max(y.shape))) for i in range(4)]
        report["museum_scan_holdout"][info["object_id"]]=dict(
            fixture_sha256=sha(scan_dir/"height.npz"),group=info["holdout_group"],
            **{k:scores(a,y,valid) for k,a in zip(fields,np.asarray(out).swapaxes(0,1))})
    m=verdict(report["calibration_profiles_mm"],report["whole_object_holdout"])
    if args.scan:
        for metric_name, tolerance in (("centered_mae_mm",.005),("edge_slope_mae_mm_per_px",.003)):
            m["museum_no_regression_vs_frozen_prior_"+metric_name]=all(
                z["candidate"]["mean_over_lights"][metric_name] <= z["prior"]["mean_over_lights"][metric_name]+tolerance
                for z in report["museum_scan_holdout"].values())
    report["acceptance"]=m
    report["promote_candidate"]=bool(args.scan) and all(v for v in m.values() if isinstance(v,bool))
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for a in ("labels","calibration","model","fit","weights","native_coarse","native_detail","output"):
        p.add_argument(a,type=Path)
    p.add_argument("--scan",type=Path,action="append",default=[])
    p.add_argument("--surfaces",type=Path,help="Optional new directory with two calibration predictions in mm")
    a=p.parse_args()
    if a.output.exists():
        p.error("Choose a new benchmark output")
    report=compare(a)
    with a.output.open("x") as f:
        f.write(json.dumps(report,indent=2)+"\n")
    print(report["acceptance"],flush=True)


if __name__=="__main__":
    main()

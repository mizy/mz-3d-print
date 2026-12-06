"""Test a locked edge-sign guard against matched relief controls."""
import argparse
import json
from pathlib import Path

import numpy as np

from benchmark_gated_detail import setup, sha
from benchmark_native import input_rgb, profile, verdict
from benchmark_rrd import scores as rrd_scores
from benchmark_scan import scores as scan_scores
from train_mesh_relief import assets, geometry_patch, metric, relight

QUANTILE = .80
KEEP = .30
MAX_SWEEPS = 128
EPS = 5e-6


def guards(prior):
    gx, gy = np.diff(prior, axis=1), np.diff(prior, axis=0)
    threshold=max(1e-5,float(np.quantile(np.r_[abs(gx).ravel(),abs(gy).ravel()],QUANTILE)))
    patterns=[]
    for axis,g in ((1,gx),(0,gy)):
        g=g.T if axis==0 else g
        for parity in (0,1):
            d=g[:,parity::2]
            patterns.append((axis,parity,np.sign(d)*(abs(d)>=threshold),KEEP*abs(d)))
    return patterns


def max_sign_violation(z, patterns):
    result=0.
    for axis,parity,sign,b in patterns:
        view=z.T if axis==0 else z
        delta=view[:,parity+1::2] - view[:,parity:view.shape[1]-1:2]
        error=np.where(sign!=0,b-sign*delta,0)
        result=max(result,float(error.max(initial=0)))
    return result


def gradient_guard(prior, candidate):
    """Dykstra projections onto disjoint edge halfspaces on one integrable height field."""
    if prior.shape!=candidate.shape or prior.ndim!=2 or min(prior.shape)<2:
        raise ValueError("Expected two aligned 2-D height fields")
    if not np.isfinite(prior).all() or not np.isfinite(candidate).all():
        raise ValueError("Nonfinite marginal candidate")
    patterns=guards(prior)
    out=candidate.astype(np.float32,copy=True)
    dual=[np.zeros_like(s) for _,_,s,_ in patterns]
    if max_sign_violation(out,patterns)<=EPS:
        return out,False
    for j in range(MAX_SWEEPS):
        movement=0.
        for i,(axis,parity,sign,b) in enumerate(patterns):
            view=out.T if axis==0 else out
            left=view[:,parity:view.shape[1]-1:2];right=view[:,parity+1::2]
            correction=dual[i]
            yleft=left-correction; yright=right+correction
            d=np.where(sign!=0, np.maximum(0,b-sign*(yright-yleft))*sign*.5,0.)
            movement=max(movement,float(abs(d+correction).max(initial=0)))
            left[:]=yleft-d; right[:]=yright+d
            dual[i]=-d
        if j%8==7 and movement<=EPS and max_sign_violation(out,patterns)<=EPS:
            return out,False
    # If projection has not converged, damp the residual toward the feasible prior.
    # Report this event; it can suppress detail and must be visible in the benchmark.
    ratio=1.
    for axis,parity,sign,b in patterns:
        c=np.diff(out,axis=axis);p=np.diff(prior,axis=axis)
        if axis==0:c=c.T;p=p.T
        c,p=sign*c[:,parity::2],sign*p[:,parity::2]
        bad=(sign!=0)&(c<b)
        if bad.any():
            ratio=min(ratio,float(((p[bad]-b[bad])/(p[bad]-c[bad])).min()))
    if ratio<1.:
        out=(prior+(out-prior)*max(0.,ratio)*.9999).astype(np.float32)
        if max_sign_violation(out,patterns)>EPS:
            raise RuntimeError("Gradient guard numerical postcondition failed")
        return out,True
    if max_sign_violation(out,patterns)>EPS:
        raise RuntimeError("Gradient guard numerical postcondition failed")
    return out,False


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("labels","calibration","model","fit","weights","native_coarse","native_detail","rrd","output"):
        p.add_argument(k,type=Path)
    p.add_argument("--scan",type=Path,action="append",required=True)
    a=p.parse_args()
    if a.output.exists():
        p.error("Choose an unused report path")
    parts=setup(a); methods=("baseline","prior","unconstrained","candidate")
    fallback=0; cases=0
    def estimate(x):
        nonlocal fallback,cases
        y=parts(x)
        field,used_fallback=gradient_guard(y[1],y[2])
        fallback+=int(used_fallback);cases+=1
        return [*y,field]
    report=dict(
        method="locked-gradient-guard-v1", parameters=dict(quantile=QUANTILE,retain=KEEP,max_sweeps=MAX_SWEEPS,tol=EPS),
        checkpoint_sha256={k:sha(getattr(a,k)) for k in ("fit","weights","native_coarse","native_detail")},
        depth_model_sha256=sha(a.model/"model.safetensors"),
        calibration_profiles_mm={},whole_object_holdout={},museum={},real_photo={})
    with np.load(a.calibration/"truth.npz",allow_pickle=False) as t:
        y,labels=t["detail_mm"],t["focus_labels"]
    for light in ("first","opposite"):
        maps=estimate(input_rgb(a.calibration/f"{light}.png",max(y.shape)))
        report["calibration_profiles_mm"][light]={
            k:{n:profile(z,i,labels) for n,z in zip(("truth",*methods),[y,*maps])}
            for i,k in enumerate(("blank","paint","groove","painted_groove"),1)}
    for i,(name,category,field) in enumerate(assets(a.labels)["holdout"]):
        out=[]
        for j in range(18):
            y=geometry_patch(field,np.random.default_rng(1749+i*71+j),j)
            for l,az in enumerate((-2.6,-1.1,.45,2.15)):
                x=relight(y,np.random.default_rng(829+j*31+l),az,l%2==0)
                out.append([metric(z,y) for z in estimate(x)])
        report["whole_object_holdout"][name]=dict(category=category,images=len(out),
                                                **dict(zip(methods,np.mean(out,axis=0).tolist())))
        print("complete synthetic relight",name,flush=True)
    for d in a.scan:
        m=json.loads((d/"manifest.json").read_text())
        if m["split"]!="external_holdout" or m["input_kind"]!="real_scan_synthetic_relighting":
            p.error("Museum data must be external holdout")
        with np.load(d/"height.npz",allow_pickle=False) as f:
            y,valid=f["height_mm"],f["valid"]
        out=[estimate(input_rgb(d/f"lighting-{i}.png",max(y.shape))) for i in range(4)]
        report["museum"][m["object_id"]]=dict(group=m["holdout_group"],height_sha256=sha(d/"height.npz"),
            **{k:scan_scores(z,y,valid)["mean_over_lights"] for k,z in zip(methods,np.asarray(out).swapaxes(0,1))})
    manifest=json.loads((a.rrd/"manifest.json").read_text())
    if manifest["input_kind"]!="registered_real_photo":
        p.error("Expected real registered photographs")
    report["real_photo_archive_sha256"]=manifest["archive_sha256"]
    for case in manifest["samples"]:
        d=a.rrd/case["id"]
        with np.load(d/"registered.npz",allow_pickle=False) as f:
            y,valid=f["height_relative"],f["valid"]
        maps=estimate(input_rgb(d/"photo.png",max(y.shape)))
        report["real_photo"][case["id"]]={k:rrd_scores(z,y,valid) for k,z in zip(methods,maps)}
    metrics=("correlation","edge_gradient_signed_agreement","relative_normalized_centered_mae")
    mean={k:{m:float(np.mean([r[k][m] for r in report["real_photo"].values()])) for m in metrics} for k in methods}
    report["real_photo_aggregate"]=mean
    report["solver_cases"]=cases
    report["fallback_cases"]=fallback
    acceptance=verdict(report["calibration_profiles_mm"],report["whole_object_holdout"])
    acceptance["museum_no_regression_vs_frozen_prior"]=all(
        r["candidate"]["centered_mae_mm"]<=r["prior"]["centered_mae_mm"]+.005 and
        r["candidate"]["edge_slope_mae_mm_per_px"]<=r["prior"]["edge_slope_mae_mm_per_px"]+.003
        for r in report["museum"].values())
    acceptance["real_photo_no_2pp_edge_regression_vs_frozen_prior"]=(mean["candidate"]["edge_gradient_signed_agreement"] >=
        mean["prior"]["edge_gradient_signed_agreement"]-.02)
    report["acceptance"]=acceptance
    report["promote_candidate"]=all(v for v in acceptance.values() if isinstance(v,bool))
    with a.output.open("x") as f:
        f.write(json.dumps(report,indent=2)+"\n")
    print(mean,acceptance,flush=True)


if __name__=="__main__":
    main()

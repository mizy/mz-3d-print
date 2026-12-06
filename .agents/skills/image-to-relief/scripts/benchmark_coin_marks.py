"""Test whether a single-photo predictor sees authored grooves under varying light."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

FRAMES=(1,9,12,18,36,54)
METHODS=("native","frozen_prior","gated","guard")
SOURCE="https://doi.org/10.5281/zenodo.7585220"


def sha(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def dilate_disk(mask,radius):
    h,w=mask.shape
    p=np.pad(mask,radius)
    out=np.zeros_like(mask)
    for y in range(-radius,radius+1):
        for x in range(-radius,radius+1):
            if x*x+y*y<=radius*radius:
                out|=p[radius+y:radius+y+h,radius+x:radius+x+w]
    return out


def masks(before,after,r0,r1):
    delta=after-before
    face=(r0<.9)&(r1<.9)&np.isfinite(delta)
    groove=face&(delta<-.001)
    control=face&(abs(delta)<.00001)&dilate_disk(groove,12)&~dilate_disk(groove,3)
    if min(groove.sum(),control.sum())<50 or np.any(face&(delta>.001)):
        raise ValueError("Expected incisions and adjacent unchanged face in the source geometry")
    return delta,groove,control


def score(before,after,groove,control):
    delta=after-before
    delta-=np.median(delta[control])
    neg=-delta[groove]
    ref=-delta[control]
    ref_sorted=np.sort(ref)
    less=np.searchsorted(ref_sorted,neg,side="left")
    leq=np.searchsorted(ref_sorted,neg,side="right")
    return dict(incision_more_negative_auc=float(np.mean((less+leq)/(2*len(ref)))),
                groove_fraction_negative=float(np.mean(neg>.005)),
                control_false_groove_fraction=float(np.mean(ref>.005)),
                median_groove_prediction_delta_mm=float(np.median(-neg)),
                control_abs_prediction_delta_p95_mm=float(np.percentile(abs(ref),95)))


def main():
    from benchmark_gated_detail import setup
    from benchmark_gradient_guard import gradient_guard
    from intuition_relief import input_rgb

    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("source","raycasts","labels","model","fit","weights","native_coarse","native_detail","output"):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    if a.output.exists():
        parser.error("Choose a new output")
    scenes=("Before","After")
    paths=[a.raycasts/f"{s}.npz" for s in scenes]
    with np.load(paths[0],allow_pickle=False) as b, np.load(paths[1],allow_pickle=False) as c:
        if str(b["camera"])!=str(c["camera"]):
            raise ValueError("Before and after must use an identical camera and light set")
        camera=json.loads(str(b["camera"]))
        delta,groove,control=masks(b["height_scene"],c["height_scene"],b["radius_scene"],c["radius_scene"])
    infer=setup(a)
    report=dict(method="paired-authored-synthetic-coin-incisions-v1",
        source=SOURCE,author="David A. Lewis",license="CC BY 4.0",split="external_holdout_only",
        input_kind="original author-simulated RGB; one image per inference",
        shape="one coin scene before/after; evaluation pairs never passed to the predictor together",
        camera=camera,scene_truth_units="fraction of coin diameter (not physical millimeters)",
        groove_pixels=int(groove.sum()),adjacent_unchanged_pixels=int(control.sum()),
        median_groove_diameter_fraction=float(np.median(delta[groove])/2),
        raycast_sha256={s:sha(p) for s,p in zip(scenes,paths)},
        source_blend_sha256={s:sha(a.source/f"Coin-Like {s}"/f"Coin-Like {s}.blend") for s in scenes},
        checkpoint_sha256={k:sha(getattr(a,k)) for k in ("fit","weights","native_coarse","native_detail")},
        depth_model_sha256=sha(a.model/"model.safetensors"),results={})
    for f in FRAMES:
        inputs=[a.source/f"Coin-Like {s}"/"Renders"/f"Image-{f:02}.png" for s in scenes]
        fields=[]
        for p in inputs:
            maps=infer(input_rgb(p,max(delta.shape)))
            if any(z.shape!=delta.shape or not np.isfinite(z).all() for z in maps):
                raise ValueError("RGB and raycast must share the same frame grid")
            guarded,_=gradient_guard(*maps[1:])
            fields.append([*maps,guarded])
        report["results"][str(f)]=dict(rgb_sha256={s:sha(p) for s,p in zip(scenes,inputs)},
            methods={k:score(u,v,groove,control) for k,u,v in zip(METHODS,*fields)})
    rows=report["results"].values()
    report["mean_across_lights"]={k:{metric:float(np.mean([row["methods"][k][metric] for row in rows]))
        for metric in next(iter(rows))["methods"][k]} for k in METHODS}
    with a.output.open("x") as f:
        f.write(json.dumps(report,indent=2)+"\n")
    print(report["mean_across_lights"],flush=True)


if __name__=="__main__":
    main()

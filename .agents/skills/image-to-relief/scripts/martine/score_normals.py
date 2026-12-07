"""Compare a frozen single-image normals model to registered portrait slopes."""
import argparse
import hashlib
import json
import os
from pathlib import Path

os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                  HF_HUB_DISABLE_TELEMETRY="1", PYTORCH_ENABLE_MPS_FALLBACK="1")
from diffusers import MarigoldNormalsPipeline
import numpy as np
from PIL import Image
import torch

MODEL = "prs-eth/marigold-normals-v1-1"
REVISION = "09cfdd258cb281fa006cf1afcd2284376d16687d"
CROP = (332, 72, 844, 584)
HERE = Path(__file__).resolve()
FIXTURE = HERE.parents[2] / "benchmarks" / "martine-warrior-normal-fixtures-v1.json"

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def verify(directory, paths):
    for name, sha in paths.items():
        if digest(directory / name) != sha:
            raise ValueError(f"Unexpected fixture or checkpoint bytes: {name}")

def sphere_check(inference):
    edge = (np.arange(256) - 127.5) / 98
    x, y = np.meshgrid(edge, -edge)
    foreground = x*x + y*y < 1
    z = np.sqrt(np.maximum(1-x*x-y*y, 0))
    target = np.stack([x, y, z], -1)
    light = np.array([-.37, .42, .83])
    light /= np.linalg.norm(light)
    rgb = np.uint8(np.where(foreground, .18+.7*np.maximum(target@light, 0), .12)**(1/2.2)*255)
    p = inference(Image.fromarray(rgb).convert("RGB"))
    hemi = []
    for axis, coords in enumerate((x, y)):
        m = foreground & (z > .5) & (abs(coords) > .3)
        hemi.append([float(np.median(p[...,axis][m & (coords > 0)])),
                     float(np.median(p[...,axis][m & (coords < 0)]))])
    central = float(np.median(p[...,2][foreground & (z > .65)]))
    if not (all(a > 0 > b for a,b in hemi) and central > .45):
        raise ValueError("Normal convention failed a synthetic sphere prior to inspecting test data")
    return {"opposite_hemisphere_medians": hemi, "center_normal_z": central}

def direction_scores(pred, depth, valid, regions):
    x, y, x1, y1 = CROP
    valid = valid[y:y1, x:x1].copy()
    height = -depth[y:y1, x:x1].copy()
    assert pred.shape == (512, 512, 3) and np.isfinite(pred).all()
    lo, hi = np.percentile(height[valid], [1, 99])
    height = (height - (lo+hi)*.5) * (1.2/(hi-lo))
    valid[0,:] = valid[-1,:] = valid[:,0] = valid[:,-1] = False
    inside = (valid & np.roll(valid, 1, 0) & np.roll(valid, -1, 0)
              & np.roll(valid, 1, 1) & np.roll(valid, -1, 1))
    target = np.stack(np.gradient(height))[::-1] # +X pixel right, +Y pixel down
    slope = np.stack((-pred[...,0], pred[...,1])) # normals X-right, Y-up; /Nz cancels in cosine
    magnitude = np.linalg.norm(target, axis=0)
    out = {}
    for name, (a,b,c,d) in regions.items():
        m = np.zeros_like(inside)
        m[b-y:d-y,a-x:c-x] = True
        m &= inside & np.isfinite(magnitude)
        e = m & (magnitude >= np.quantile(magnitude[m], .8))
        u, v = target[:,e], slope[:,e]
        norm = np.linalg.norm(u,axis=0)*np.linalg.norm(v,axis=0)
        cosine = (u*v).sum(0)/np.maximum(norm, 1e-10)
        # Back-facing predictions are not eligible positive slopes.
        cosine = np.where(pred[...,2][e] > 0, cosine, 0)
        out[name] = {"strong_edge_direction_cosine": float(cosine.mean()),
                     "positive_direction_fraction": float((cosine > 0).mean()),
                     "strong_edge_pixels": int(e.sum())}
    return out

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose an unused report path")
    spec = json.loads(FIXTURE.read_text())
    verify(args.checkpoint, spec["checkpoint_weights_sha256"])
    verify(args.fixture, spec["source_sha256"])
    torch.set_num_threads(3)
    if not torch.backends.mps.is_available():
        parser.error("This pinned fp16 benchmark uses MPS on Apple Silicon")
    pipe = MarigoldNormalsPipeline.from_pretrained(
        args.checkpoint,variant="fp16",torch_dtype=torch.float16,
        local_files_only=True,use_safetensors=True).to("mps")
    pipe.set_progress_bar_config(disable=True)
    def inference(img):
        seed = torch.Generator(device="cpu").manual_seed(371)
        with torch.inference_mode():
            return pipe(img,processing_resolution=448,num_inference_steps=4,
                        ensemble_size=1,generator=seed,match_input_resolution=True,
                        output_type="np").prediction[0].astype(np.float32)
    axis = sphere_check(inference)
    results = {}
    for tag, regions in spec["rois"].items():
        stats = json.loads((args.fixture/f"registration-{tag}.json").read_text())
        if stats["silhouette_iou"] < .98:
            raise ValueError(f"Reference scan failed registration: {tag}")
        photo = Image.open(args.fixture/f"rgb-{tag}.png").convert("RGB").crop(CROP)
        with np.load(args.fixture/f"exact-{tag}.npz", allow_pickle=False) as f:
            row = direction_scores(inference(photo), f["depth_mm"], f["valid"], regions)
        results[tag] = {"registration": stats, "regions": row}
    report = {"model":MODEL, "revision":REVISION, "device":"mps", "seed":371,
              "resolution":448, "inference_steps":4, "ensemble_size":1, "axis_check":axis,
              "scope":"Single-image signed direction only; three photos of the same whole-object holdout. No metric width/depth fit or STL evaluation.",
              "results":results}
    with args.output.open("x") as f:
        f.write(json.dumps(report,indent=2,allow_nan=False)+"\n")

if __name__ == "__main__":
    main()

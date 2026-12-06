"""Bounded pilot: fit a millimetre projection of neural depth, training meshes only."""
import argparse
import os
import json
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F

os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')
from transformers import AutoModelForDepthEstimation
from train_mesh_relief import assets,geometry_patch,relight
from benchmark_scan import scores
from benchmark_native import profile, input_rgb, digest
@torch.inference_mode()
def features(rgb, net, device):
    x=torch.from_numpy(np.ascontiguousarray(rgb)); h,w=x.shape[-2:]
    shape=tuple(max(14,round(z*392/max(h,w)/14)*14) for z in (h,w))
    x=F.interpolate(x[None],shape,mode='bicubic',align_corners=False,antialias=True).clamp(0,1)
    x=(x-x.new_tensor([.485,.456,.406])[None,:,None,None])/x.new_tensor([.229,.224,.225])[None,:,None,None]
    d=net(pixel_values=x.to(device)).predicted_depth.cpu()
    d=F.interpolate(d[:,None],(h,w),mode='bicubic',align_corners=False)
    lo,hi=np.percentile(d.numpy(),[2,98])
    a=(d-lo).div(max(1e-6,hi-lo)).clamp(0,1)
    smooth=F.avg_pool2d(a,13,1,6,count_include_pad=False)
    return np.stack((smooth[0,0].numpy(),(a-smooth)[0,0].numpy()),-1)

def centered(x,m):
    return x-x[m].mean(axis=0)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("labels", "model", "calibration", "output"):
        p.add_argument(key, type=Path)
    p.add_argument("--scan", type=Path, action="append", required=True)
    p.add_argument("--device", choices=["auto", "cpu", "mps"], default="auto")
    a = p.parse_args()
    if a.output.exists():
        p.error("Choose an unused output file")
    torch.set_num_threads(4)
    device = a.device if a.device != "auto" else ("mps" if torch.backends.mps.is_available() else "cpu")
    net = AutoModelForDepthEstimation.from_pretrained(
        str(a.model), local_files_only=True, trust_remote_code=False, use_safetensors=True
    ).to(device).eval()
    get_features = lambda rgb: features(rgb, net, device)
    train = assets(a.labels)["train"]
    rows, targets = [], []
    for j, (name, category, field) in enumerate(train):
        for k in range(4):
            y = geometry_patch(field, np.random.default_rng(91687+j*41+k))
            for light, az in enumerate((-.9, 1.4, 2.9)):
                x = get_features(relight(y, np.random.default_rng(82011+j*91+k*10+light), az))
                valid = np.ones_like(y, dtype=bool)
                rows.append(centered(x, valid).reshape(-1, 2))
                targets.append(centered(y, valid).ravel())
        print("fit only", name, flush=True)
    A, y = np.concatenate(rows), np.concatenate(targets)
    beta = np.linalg.solve(A.T@A + .003*len(A)*np.eye(2), A.T@y).clip(0, 1.5)
    result = {
        "method": "depth-anything-frequency-calibration-v1",
        "device": device,
        "fit": {
            "weights_mm": beta.tolist(), "train_only": [n for n, *_ in train],
            "train_label_sha256": {n:digest(a.labels/(n+".npz")) for n, *_ in train},
            "train_image_count": len(rows), "depth_sha256": digest(a.model/"model.safetensors"),
        },
        "scans": {}, "calibration_profiles_truth_prediction_mm": {}
    }
    for fixture in a.scan:
        info = json.loads((fixture/"manifest.json").read_text())
        if info["split"] != "external_holdout" or info["input_kind"] != "real_scan_synthetic_relighting":
            p.error("This benchmark expects a separate external scan group")
        with np.load(fixture/"height.npz", allow_pickle=False) as f:
            y, valid = f["height_mm"], f["valid"]
        images = [fixture/f"lighting-{k}.png" for k in range(4)]
        pred = np.stack([get_features(input_rgb(image, max(y.shape)))@beta for image in images])
        result["scans"][info["object_id"]] = dict(
            scan_sha256=info["scan_sha256"], **scores(pred, y, valid))
    with np.load(a.calibration/"truth.npz", allow_pickle=False) as f:
        labels, y = f["focus_labels"], f["detail_mm"]
    for light in ("first", "opposite"):
        pred = get_features(input_rgb(a.calibration/f"{light}.png", max(y.shape)))@beta
        result["calibration_profiles_truth_prediction_mm"][light] = {
            name: [profile(y, k, labels), profile(pred, k, labels)]
            for k, name in enumerate(("blank", "paint", "groove", "painted_groove"), 1)}
    with a.output.open("x") as f:
        f.write(json.dumps(result, indent=2)+"\n")
    print(a.output)


if __name__ == "__main__":
    main()

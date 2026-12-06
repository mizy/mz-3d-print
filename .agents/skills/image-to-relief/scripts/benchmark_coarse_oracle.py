"""Separate coarse geometry error from the local head. Oracle rows use true depth."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from benchmark_native import digest, input_rgb, model, profile
from benchmark_nasa_pits import profile_stats
from benchmark_scan import scores
from intuition_native import global_stage, tiled, up
from intuition_relief import SCALE, load_model


def coarse_oracle(height, baseline):
    """Match the trained 72-pixel scale and baseline DC; exclude invalid heights."""
    hw = baseline.shape[-2:]
    height = torch.as_tensor(np.ascontiguousarray(height), dtype=baseline.dtype)[None, None]
    valid = torch.isfinite(height)
    if height.shape[-2:] != hw or not valid.any():
        raise ValueError("Oracle requires registered, at least partially valid geometry")
    mean = height[valid].mean()
    target = tuple(max(8, round(s * 72 / max(hw))) for s in hw)
    num = F.interpolate(torch.where(valid, (height - mean) / SCALE, 0.), size=target, mode="area")
    den = F.interpolate(valid.float(), size=target, mode="area")
    centered = up(num / den.clamp_min(1e-6), hw)
    return centered - centered.mean() + baseline.mean()


@torch.inference_mode()
def parts(image, height, coarse, detail):
    x = torch.from_numpy(input_rgb(image, max(height.shape)))[None]
    predicted = global_stage(coarse, x)
    oracle = coarse_oracle(height, predicted)
    residual = tiled(detail, x, predicted)
    oracle_residual = tiled(detail, x, oracle)
    rows = {
        "native": predicted + residual,
        "oracle_only": oracle,
        "oracle_conditioned": oracle + oracle_residual,
        "oracle_recombined": oracle + residual,
    }
    return {k: (v * SCALE)[0, 0].numpy() for k, v in rows.items()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("scan", "roi", "board", "nasa", "coarse", "detail", "output"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    if a.output.exists():
        p.error("Choose an unused output")
    torch.set_num_threads(4)
    base_sha = digest(a.coarse)
    base, detail = load_model(str(a.coarse)), model(a.detail, base_sha)
    spec = json.loads(a.roi.read_text())
    info = json.loads((a.scan / "manifest.json").read_text())
    if (info["split"] != "external_holdout" or info["input_kind"] != "real_scan_synthetic_relighting"
            or info["scan_sha256"] != spec["scan_sha256"] or info["facing"] != spec["source_face"]
            or digest(a.scan / "height.npz") != spec["height_sha256"]):
        p.error("ROI spec and held-out scan do not match")
    with np.load(a.scan / "height.npz", allow_pickle=False) as f:
        y, valid = f["height_mm"], f["valid"]
    images = sorted(a.scan.glob("lighting-*.png"))
    if len(images) != 4 or list(y.shape) != spec["shape_yx"]:
        p.error("Expected four fixed relights on the registered raster")
    scan_parts = [parts(image, y, base, detail) for image in images]
    out = {
        "scope": "Oracle rows use actual coarse geometry, not single-image predictions. No fitting or model promotion.",
        "coarse_sha256": base_sha, "detail_sha256": digest(a.detail),
        "fixture_sha256": {
            "portrait": spec["height_sha256"],
            "roi": digest(a.roi),
            "portrait_lights": [digest(image) for image in images],
            "calibration": digest(a.board / "truth.npz"),
            "calibration_lights": [digest(a.board / (light + ".png")) for light in ("first", "opposite")],
            "pits_manifest": digest(a.nasa / "manifest.json"),
        },
        "portrait": {}, "board": {}, "nasa": {},
    }
    for k in scan_parts[0]:
        ys = np.stack([item[k] for item in scan_parts])
        row = scores(ys, y, valid)["mean_over_lights"]
        row["roi_contrast_mm"] = {}
        for label, (x0, y0, x1, y1) in spec["regions_xyxy"].items():
            w = valid[y0:y1, x0:x1]
            if not w.any():
                raise ValueError(f"Empty portrait ROI: {label}")
            row["roi_contrast_mm"][label] = float(np.mean([
                np.ptp(np.percentile(z[y0:y1, x0:x1][w], [10, 90])) for z in ys]))
        out["portrait"][k] = row
    with np.load(a.board / "truth.npz", allow_pickle=False) as f:
        y, labels = f["detail_mm"], f["focus_labels"]
    for light in ("first", "opposite"):
        fields = {"truth": y, **parts(a.board / (light + ".png"), y, base, detail)}
        out["board"][light] = {k: {
            name: profile(z, i, labels)
            for i, name in enumerate(("blank", "paint", "groove", "painted_groove"), 1)
        } for k, z in fields.items()}
    samples = {}
    for tile in json.loads((a.nasa / "manifest.json").read_text())["tiles"]:
        name = tile["name"]
        with np.load(a.nasa / (name + ".npz"), allow_pickle=False) as f:
            refs = [f[key] for key in ("height_mm", "pits", "stable", "dark")]
        for k, z in parts(a.nasa / (name + ".png"), refs[0], base, detail).items():
            samples.setdefault(k, []).append(profile_stats(z, *refs))
    for k, rows in samples.items():
        v = np.concatenate([row["profiles_mm"] for row in rows])
        out["nasa"][k] = {
            "pits_total": int(len(v)), "pits_detected": int((v[:, 1] <= -.03).sum()),
            "mae_mm": float(np.mean(np.abs(v[:, 1] - v[:, 0]))),
            "dark_false_cuts": sum(r["dark_false_negative"] for r in rows) / sum(r["dark_count"] for r in rows),
        }
    with a.output.open("x") as f:
        f.write(json.dumps(out, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()

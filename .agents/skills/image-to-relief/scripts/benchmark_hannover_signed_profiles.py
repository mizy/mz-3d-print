"""Report local notch/groove sign after subtracting affine shoulder tilt."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from benchmark_hannover_notch import auc, obtain

FIXTURE = Path(__file__).resolve().parents[1] / "benchmarks/hannover-signed-profile-fixtures-v1.json"
MIN_DEPTH_MM = 0.010


def compare(fixture, scan, pred, rgb):
    shape = tuple(fixture["shape"])
    if scan.shape != shape or pred.shape != shape or rgb.shape != (*shape, 3):
        raise ValueError("input and registered scan grids differ")
    if rgb.dtype != np.uint8 or not np.isfinite(pred).all():
        raise ValueError("invalid camera RGB or prediction")
    # A valid scan pixel must be measured, even though its absolute height datum is arbitrary.
    gray = rgb @ np.array([.2126, .7152, .0722])
    scores = dict(scan=scan, disparity=pred, negative_disparity=-pred, brightness=gray)
    vals = {k: [] for k in scores}
    grouped_auc = {k: [] for k in scores}
    measured = []
    bands = tuple(np.arange(a, b+1) for a, b in fixture["windows"])
    if len(bands) != 3 or not (bands[0].max() < bands[1].min() <= bands[1].max() < bands[2].min()):
        raise ValueError("profile bands must be ordered and disjoint")
    y0, y1 = fixture["rows"]
    for y in range(y0, y1+1):
        center = round(fixture["center_x_at_y_zero"] + y*fixture["center_delta_per_y"])
        boxes = [center+b for b in bands]
        if y < 0 or y >= shape[0] or any(b.min() < 0 or b.max() >= shape[1] for b in boxes):
            raise ValueError("profile outside the camera grid")
        masks = [np.isfinite(scan[y,b]) & (scan[y,b] > 0) for b in boxes]
        if min(m.mean() for m in masks) < .9:
            continue
        left, core, right = (b[m] for b,m in zip(boxes, masks))
        x = np.concatenate((left, core, right))
        is_core = (x >= core.min()) & (x <= core.max())
        # A least-squares line is fit on BOTH shoulders ONLY. Its evaluated profile
        # is subtracted from each instrument/readout independently; no model-to-scan fit.
        shoulder = ~is_core
        design = np.column_stack((np.ones_like(x), x-x.mean()))
        pinv = np.linalg.pinv(design[shoulder])
        residuals = {
            k: a[y,x]-design@(pinv@a[y,x][shoulder]) for k,a in scores.items()
        }
        truth = float(np.median(residuals["scan"][is_core]))
        if truth >= -MIN_DEPTH_MM:
            continue
        measured.append(truth)
        for k, profile in residuals.items():
            vals[k].append(float(np.median(profile[is_core])))
            grouped_auc[k].append(auc(-profile, is_core))
    if not measured:
        raise ValueError("no profiles in the fixture reach measured depth threshold")
    return {"scored_profiles":len(measured), "scan_core_median_mm":float(np.median(measured)),
            "readouts":{k:{"correct_negative_core_count":int(np.count_nonzero(np.array(v)<0)),
                           "mean_within_profile_auc":float(np.mean(grouped_auc[k]))} for k,v in vals.items()}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("report", type=Path, nargs="?")
    p.add_argument("--acquire", action="store_true")
    p.add_argument("--weights", type=Path)
    a = p.parse_args()
    fixtures = json.loads(FIXTURE.read_text())
    if a.acquire:
        a.data.mkdir(parents=True, exist_ok=True)
        for f in fixtures:
            obtain(f,a.data)
        return
    if a.report is None or a.weights is None:
        p.error("score requires report path and --weights")
    results = {}
    for f in fixtures:
        paths = [a.data/(f["stem"]+suffix+".npy") for suffix in ("-mm","-depth","")]
        results[f["group"]] = compare(f, *(np.load(path,allow_pickle=False) for path in paths))
        with paths[1].open("rb") as prediction:
            results[f["group"]]["prediction_sha256"] = hashlib.file_digest(prediction, "sha256").hexdigest()
    with a.weights.open("rb") as weights:
        digest = hashlib.file_digest(weights, "sha256").hexdigest()
    report = {"source":"https://doi.org/10.25835/pngok8op", "minimum_scan_depth_mm":MIN_DEPTH_MM,
              "model":"Depth Anything V2 Small; single RGB input; requested 720 px",
              "weights_sha256":digest,
              "scope":"Two separate steel specimens, local noncommercial research. Profiles within each specimen are correlated. Negation is an oracle-direction diagnostic, not an inference change or a raised-feature/paint regression test.",
              "results":results}
    a.report.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
